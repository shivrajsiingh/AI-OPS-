"""Agent investigation and chaos simulation schemas."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class AgentTaskCreate(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    incident_id: Optional[str] = None


class AgentStepOut(BaseModel):
    id: str
    step_order: int
    agent_name: str
    tool_name: str
    action: str
    reason: str
    status: str
    result_json: dict[str, Any]
    error_message: str
    started_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class AgentTaskOut(BaseModel):
    id: str
    org_id: str
    project_id: str
    prompt: str
    status: str
    selected_agents_json: list[str]
    plan_json: list[dict[str, Any]]
    report_json: dict[str, Any]
    confidence_score: float
    is_demo: bool
    created_at: datetime
    completed_at: Optional[datetime]
    steps: list[AgentStepOut] = []

    model_config = {"from_attributes": True}


class ChaosTriggerRequest(BaseModel):
    scenario: str = Field(
        pattern="^(none|high_latency|failed_deployment|db_connection_failure|dependency_vulnerability|service_unavailable|resource_pressure)$"
    )
