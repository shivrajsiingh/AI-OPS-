"""Authentication and Judge Demo Mode login endpoints."""

import re
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit_log
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.user import Organization, OrganizationMember, Project, User
from app.schemas.auth import (
    LoginRequest,
    OnboardingStateOut,
    OnboardingUpdateRequest,
    OrganizationOut,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.demo_service import ensure_demo_workspace

router = APIRouter(prefix="/auth", tags=["auth"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "org"


def _user_orgs(db: Session, user_id: str) -> list[OrganizationOut]:
    rows = (
        db.query(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.org_id == Organization.id)
        .filter(OrganizationMember.user_id == user_id)
        .all()
    )
    return [
        OrganizationOut(
            id=org.id,
            name=org.name,
            slug=org.slug,
            is_demo=org.is_demo,
            role=role,
            created_at=org.created_at,
        )
        for org, role in rows
    ]


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    org_name = payload.organization_name or f"{payload.full_name.split()[0]}'s Workspace"
    base_slug = _slugify(org_name)
    slug = base_slug
    counter = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    org = Organization(name=org_name, slug=slug, is_demo=False)
    db.add(org)
    db.flush()

    db.add(OrganizationMember(org_id=org.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        org_id=org.id,
        user_id=user.id,
        actor_email=user.email,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
    )

    token = create_access_token(user.id, {"email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        organizations=_user_orgs(db, user.id),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    orgs = _user_orgs(db, user.id)
    if orgs:
        record_audit_log(
            db,
            org_id=orgs[0].id,
            user_id=user.id,
            actor_email=user.email,
            action="auth.login",
            resource_type="user",
            resource_id=user.id,
        )
    token = create_access_token(user.id, {"email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        organizations=orgs,
    )


@router.post("/demo-login", response_model=TokenResponse)
def demo_login(
    new_user: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if not settings.DEMO_MODE_ENABLED:
        raise HTTPException(status_code=403, detail="Demo mode is disabled")
    ws = ensure_demo_workspace(db)
    if new_user:
        demo_email = f"demo_{uuid.uuid4().hex[:8]}@ai-ops.demo"
        user = User(
            email=demo_email,
            full_name="Demo Evaluator",
            password_hash=hash_password("DemoJudge2026!"),
            is_active=True,
            demo_onboarding_status="not_started",
            demo_onboarding_step=0,
        )
        db.add(user)
        db.flush()
        db.add(OrganizationMember(org_id=ws["org"].id, user_id=user.id, role="owner"))
        db.commit()
        db.refresh(user)
    else:
        user = ws["user"]

    orgs = _user_orgs(db, user.id)
    token = create_access_token(user.id, {"email": user.email, "demo": True})
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        organizations=orgs,
    )


def _is_demo_user(db: Session, user_id: str) -> bool:
    return (
        db.query(Organization)
        .join(OrganizationMember, OrganizationMember.org_id == Organization.id)
        .filter(OrganizationMember.user_id == user_id, Organization.is_demo == True)
        .first()
        is not None
    )


@router.get("/onboarding", response_model=OnboardingStateOut)
def get_onboarding_state(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not _is_demo_user(db, current_user.id):
        return OnboardingStateOut(eligible=False, status="not_applicable", current_step=0)
    return OnboardingStateOut(
        eligible=True,
        status=current_user.demo_onboarding_status or "not_started",
        current_step=current_user.demo_onboarding_step or 0,
    )


@router.patch("/onboarding", response_model=OnboardingStateOut)
def update_onboarding_state(
    payload: OnboardingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not _is_demo_user(db, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo onboarding is only available for demo users",
        )
    current_user.demo_onboarding_status = payload.status
    current_user.demo_onboarding_step = payload.current_step
    db.commit()
    db.refresh(current_user)
    return OnboardingStateOut(
        eligible=True,
        status=current_user.demo_onboarding_status,
        current_step=current_user.demo_onboarding_step,
    )


@router.get("/me")
def me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "user": UserOut.model_validate(current_user),
        "organizations": _user_orgs(db, current_user.id),
    }
