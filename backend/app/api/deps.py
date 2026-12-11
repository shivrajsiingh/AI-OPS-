"""FastAPI dependencies for authentication, tenant isolation, RBAC, and auditing."""

from typing import Optional
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, has_role
from app.database.session import get_db
from app.models.agent import AuditLog
from app.models.user import Organization, OrganizationMember, Project, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    return user


def get_org_membership(
    org_id: str,
    user: User,
    db: Session,
    min_role: str = "viewer",
) -> OrganizationMember:
    membership = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.org_id == org_id,
            OrganizationMember.user_id == user.id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to organization",
        )
    if not has_role(membership.role, min_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires at least '{min_role}' role",
        )
    return membership


def get_project_in_org(
    org_id: str,
    project_id: str,
    user: User,
    db: Session,
    min_role: str = "viewer",
) -> tuple[Project, OrganizationMember]:
    membership = get_org_membership(org_id, user, db, min_role=min_role)
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.org_id == org_id)
        .first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found in organization",
        )
    return project, membership


def record_audit_log(
    db: Session,
    *,
    org_id: str,
    action: str,
    actor_email: str = "system",
    user_id: Optional[str] = None,
    project_id: Optional[str] = None,
    resource_type: str = "system",
    resource_id: str = "",
    status_val: str = "success",
    details: Optional[dict] = None,
) -> AuditLog:
    entry = AuditLog(
        org_id=org_id,
        project_id=project_id,
        user_id=user_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status_val,
        details_json=details or {},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
