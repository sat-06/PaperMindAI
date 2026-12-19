"""Authentication and profile schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    institution: str | None = Field(default=None, max_length=200)
    research_focus: str | None = Field(default=None, max_length=200)
    preferred_language: str = Field(default="en-IN", max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VisitorSessionRequest(BaseModel):
    visitor_id: str = Field(min_length=32, max_length=64)
    visitor_secret: str = Field(min_length=32, max_length=256)
    preferred_language: str = Field(default="en-IN", max_length=20)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    institution: str | None = Field(default=None, max_length=200)
    research_focus: str | None = Field(default=None, max_length=200)
    preferred_language: str | None = Field(default=None, max_length=20)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    institution: str | None = None
    research_focus: str | None = None
    preferred_language: str
    is_active: bool
    is_admin: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse
