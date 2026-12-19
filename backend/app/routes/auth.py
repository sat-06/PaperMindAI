"""Authentication and user profile routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
    VisitorSessionRequest,
)
from app.services.auth_service import auth_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    user, token = await auth_service.register_user(db, payload)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user, token = await auth_service.authenticate_user(db, payload)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/visitor",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def visitor_session(payload: VisitorSessionRequest, db: AsyncSession = Depends(get_db)):
    """Register or authenticate an isolated anonymous browser visitor session."""
    user, token = await auth_service.authenticate_or_register_visitor(db, payload)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    updated = await auth_service.update_profile(db, current_user, payload)
    return UserResponse.model_validate(updated)
