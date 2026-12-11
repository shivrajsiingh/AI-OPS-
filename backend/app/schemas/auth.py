"""Authentication, organization, and project schemas."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    organization_name: Optional[str] = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str
    is_demo: bool
    role: str = "owner"
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: str
    org_id: str
    name: str
    slug: str
    environment: str
    description: str
    repo_url: str
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    organizations: list[OrganizationOut] = []


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    environment: str = Field(default="production", pattern="^(production|staging|development)$")
    description: str = ""
    repo_url: str = ""


class OnboardingStateOut(BaseModel):
    eligible: bool
    status: str
    current_step: int


class OnboardingUpdateRequest(BaseModel):
    status: str = Field(pattern="^(not_started|in_progress|completed|skipped)$")
    current_step: int = Field(default=0, ge=0, le=12)
