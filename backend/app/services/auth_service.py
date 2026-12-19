"""Authentication and user profile service."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    VisitorSessionRequest,
)


class AuthService:
    async def register_user(self, db: AsyncSession, payload: RegisterRequest) -> tuple[User, str]:
        email = payload.email.strip().lower()
        existing = await db.execute(select(User).where(func.lower(User.email) == email))
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        # First registered user can optionally be elevated only via DB/CLI; default is regular user
        user = User(
            email=email,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            institution=payload.institution.strip() if payload.institution else None,
            research_focus=payload.research_focus.strip() if payload.research_focus else None,
            preferred_language=payload.preferred_language or "en-IN",
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        token = create_access_token(subject=user.id, extra_claims={"email": user.email})
        return user, token

    async def authenticate_user(self, db: AsyncSession, payload: LoginRequest) -> tuple[User, str]:
        email = payload.email.strip().lower()
        result = await db.execute(select(User).where(func.lower(User.email) == email))
        user = result.scalar_one_or_none()
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated.",
            )
        token = create_access_token(subject=user.id, extra_claims={"email": user.email})
        return user, token

    async def authenticate_or_register_visitor(
        self, db: AsyncSession, payload: VisitorSessionRequest
    ) -> tuple[User, str]:
        """Create or verify an isolated anonymous visitor identity and issue a scoped JWT."""
        try:
            normalized_id = str(uuid.UUID(payload.visitor_id.strip()))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="visitor_id must be a valid UUID.",
            ) from exc

        visitor_email = f"visitor-{normalized_id}@visitor.papermind.local"
        result = await db.execute(select(User).where(func.lower(User.email) == visitor_email))
        user = result.scalar_one_or_none()

        if user is None:
            existing_id = (
                await db.execute(select(User.id).where(User.id == normalized_id))
            ).scalar_one_or_none()
            user_id = str(uuid.uuid4()) if existing_id is not None else normalized_id
            user = User(
                id=user_id,
                email=visitor_email,
                full_name=f"Visitor {normalized_id[:8]}",
                password_hash=hash_password(payload.visitor_secret),
                preferred_language=payload.preferred_language or "en-IN",
            )
            db.add(user)
            try:
                await db.commit()
                await db.refresh(user)
            except IntegrityError:
                await db.rollback()
                user = (
                    await db.execute(
                        select(User).where(func.lower(User.email) == visitor_email)
                    )
                ).scalar_one_or_none()
                if user is None or not verify_password(payload.visitor_secret, user.password_hash):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid visitor session credentials.",
                    )
        else:
            if not verify_password(payload.visitor_secret, user.password_hash):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid visitor session credentials.",
                )
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Visitor session is deactivated.",
                )

        token = create_access_token(
            subject=user.id,
            extra_claims={
                "email": user.email,
                "visitor_id": normalized_id,
                "is_visitor": True,
            },
        )
        return user, token

    async def update_profile(
        self, db: AsyncSession, user: User, payload: UpdateProfileRequest
    ) -> User:
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.institution is not None:
            user.institution = payload.institution.strip() or None
        if payload.research_focus is not None:
            user.research_focus = payload.research_focus.strip() or None
        if payload.preferred_language is not None:
            user.preferred_language = payload.preferred_language
        await db.commit()
        await db.refresh(user)
        return user


auth_service = AuthService()
