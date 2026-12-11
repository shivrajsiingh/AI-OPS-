"""AI Agent Investigation, Judge Demo Reset, and Chaos Simulation endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_agent_investigation
from app.api.deps import get_current_user, get_project_in_org, record_audit_log
from app.database.session import get_db
from app.models.agent import AgentTask
from app.models.user import User
from app.schemas.agent import AgentTaskCreate, AgentTaskOut, ChaosTriggerRequest
from app.services.demo_service import reset_demo_environment, trigger_chaos_scenario

router = APIRouter(tags=["agents"])


@router.post(
    "/orgs/{org_id}/projects/{project_id}/agents/investigate",
    response_model=AgentTaskOut,
    status_code=status.HTTP_201_CREATED,
)
async def start_investigation(
    org_id: str,
    project_id: str,
    payload: AgentTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db, min_role="viewer")
    task = AgentTask(
        org_id=org_id,
        project_id=project_id,
        created_by_user_id=current_user.id,
        prompt=payload.prompt,
        status="understanding",
        is_demo=project.is_demo,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    record_audit_log(
        db,
        org_id=org_id,
        project_id=project_id,
        user_id=current_user.id,
        actor_email=current_user.email,
        action="agent.investigation_started",
        resource_type="agent_task",
        resource_id=task.id,
        details={"prompt": payload.prompt[:200]},
    )

    completed_task = await run_agent_investigation(db, task.id)
    return AgentTaskOut.model_validate(completed_task)


@router.get("/orgs/{org_id}/projects/{project_id}/agents/tasks", response_model=list[AgentTaskOut])
def list_agent_tasks(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    tasks = (
        db.query(AgentTask)
        .filter(AgentTask.org_id == org_id, AgentTask.project_id == project_id)
        .order_by(AgentTask.created_at.desc())
        .limit(25)
        .all()
    )
    return [AgentTaskOut.model_validate(t) for t in tasks]


@router.get("/orgs/{org_id}/projects/{project_id}/agents/tasks/{task_id}", response_model=AgentTaskOut)
def get_agent_task(
    org_id: str,
    project_id: str,
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    task = (
        db.query(AgentTask)
        .filter(AgentTask.id == task_id, AgentTask.org_id == org_id, AgentTask.project_id == project_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Agent task not found")
    return AgentTaskOut.model_validate(task)


@router.post("/orgs/{org_id}/projects/{project_id}/demo/reset")
def reset_demo(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    if not project.is_demo:
        raise HTTPException(status_code=400, detail="Reset is only allowed on demo projects")
    return reset_demo_environment(db, org_id, project_id)


@router.post("/orgs/{org_id}/projects/{project_id}/demo/chaos")
def trigger_chaos(
    org_id: str,
    project_id: str,
    payload: ChaosTriggerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    if not project.is_demo:
        raise HTTPException(status_code=400, detail="Chaos simulation is restricted to demo projects")
    return trigger_chaos_scenario(db, org_id, project_id, payload.scenario)
