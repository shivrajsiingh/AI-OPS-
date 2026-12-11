"""Organization and Project management endpoints with strict tenant isolation."""

import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_org_membership, record_audit_log
from app.database.session import get_db
from app.models.user import Organization, OrganizationMember, Project, User
from app.schemas.auth import OrganizationCreate, OrganizationOut, ProjectCreate, ProjectOut

router = APIRouter(prefix="/orgs", tags=["organizations"])


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "item"


@router.get("", response_model=list[OrganizationOut])
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.org_id == Organization.id)
        .filter(OrganizationMember.user_id == current_user.id)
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


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base_slug = _slugify(payload.name)
    slug = base_slug
    idx = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        slug = f"{base_slug}-{idx}"
        idx += 1

    org = Organization(name=payload.name, slug=slug, is_demo=False)
    db.add(org)
    db.flush()
    db.add(OrganizationMember(org_id=org.id, user_id=current_user.id, role="owner"))
    db.add(
        Project(
            org_id=org.id,
            name="default-service",
            slug="default-service",
            environment="production",
            description="Initial project",
            is_demo=False,
        )
    )
    db.commit()
    db.refresh(org)

    record_audit_log(
        db,
        org_id=org.id,
        user_id=current_user.id,
        actor_email=current_user.email,
        action="organization.created",
        resource_type="organization",
        resource_id=org.id,
    )
    return OrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        is_demo=org.is_demo,
        role="owner",
        created_at=org.created_at,
    )


@router.get("/{org_id}/projects", response_model=list[ProjectOut])
def list_projects(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_org_membership(org_id, current_user, db, min_role="viewer")
    projects = db.query(Project).filter(Project.org_id == org_id).order_by(Project.created_at.asc()).all()
    return [ProjectOut.model_validate(p) for p in projects]


@router.post("/{org_id}/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    org_id: str,
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_org_membership(org_id, current_user, db, min_role="engineer")
    base_slug = _slugify(payload.name)
    slug = base_slug
    idx = 1
    while db.query(Project).filter(Project.org_id == org_id, Project.slug == slug).first():
        slug = f"{base_slug}-{idx}"
        idx += 1

    project = Project(
        org_id=org_id,
        name=payload.name,
        slug=slug,
        environment=payload.environment,
        description=payload.description,
        repo_url=payload.repo_url,
        is_demo=False,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    record_audit_log(
        db,
        org_id=org_id,
        project_id=project.id,
        user_id=current_user.id,
        actor_email=current_user.email,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
    )
    return ProjectOut.model_validate(project)
