"""Operational schemas for incidents, deployments, security, SRE, approvals, integrations, and memory."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = ""
    severity: str = Field(default="high", pattern="^(critical|high|medium|low)$")
    affected_services: list[str] = []


class IncidentStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(OPEN|INVESTIGATING|IDENTIFIED|REMEDIATION_PENDING|RESOLVED|CLOSED)$"
    )
    root_cause: Optional[str] = None
    suggested_remediation: Optional[str] = None
    note: Optional[str] = None


class IncidentEventOut(BaseModel):
    id: str
    event_type: str
    actor: str
    summary: str
    details_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentOut(BaseModel):
    id: str
    org_id: str
    project_id: str
    title: str
    description: str
    severity: str
    status: str
    affected_services_json: list[str]
    root_cause: str
    suggested_remediation: str
    detected_at: datetime
    resolved_at: Optional[datetime]
    is_demo: bool
    events: list[IncidentEventOut] = []

    model_config = {"from_attributes": True}


class DeploymentOut(BaseModel):
    id: str
    service_name: str
    version: str
    commit_sha: str
    commit_message: str
    author: str
    environment: str
    status: str
    risk_score: int
    config_diff_json: dict[str, Any]
    provider: str
    is_demo: bool
    deployed_at: datetime

    model_config = {"from_attributes": True}


class SecurityFindingOut(BaseModel):
    id: str
    title: str
    category: str
    severity: str
    package_name: str
    current_version: str
    fixed_version: str
    cve_id: str
    description: str
    redacted_evidence: str
    remediation: str
    status: str
    is_demo: bool
    detected_at: datetime

    model_config = {"from_attributes": True}


class SLOTargetCreate(BaseModel):
    service_name: str = Field(min_length=1, max_length=128)
    sli_type: str = Field(default="availability", pattern="^(availability|latency_p95|error_rate)$")
    target_pct: float = Field(ge=50.0, le=100.0)
    window_days: int = Field(default=30, ge=1, le=90)


class SLOTargetOut(BaseModel):
    id: str
    service_name: str
    sli_type: str
    target_pct: float
    current_pct: float
    error_budget_remaining_pct: float
    window_days: int
    is_demo: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    comment: str = ""


class ApprovalRequestOut(BaseModel):
    id: str
    org_id: str
    project_id: str
    task_id: Optional[str]
    incident_id: Optional[str]
    action_type: str
    title: str
    description: str
    impact_summary: str
    payload_json: dict[str, Any]
    status: str
    requested_by: str
    reviewed_by: str
    execution_result_json: dict[str, Any]
    created_at: datetime
    reviewed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class IntegrationConnectRequest(BaseModel):
    provider: str = Field(pattern="^(github|prometheus|loki|opentelemetry|docker|osv)$")
    config: dict[str, Any] = {}
    permissions: list[str] = ["read"]


class IntegrationOut(BaseModel):
    id: str
    provider: str
    display_name: str
    status: str
    permissions_json: list[str]
    config_json: dict[str, Any]
    last_synced_at: Optional[datetime]
    error_detail: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemoryCreate(BaseModel):
    memory_type: str = Field(default="investigation_finding", max_length=64)
    title: str = Field(min_length=2, max_length=255)
    content: str = Field(min_length=3)
    tags: list[str] = []


class MemoryOut(BaseModel):
    id: str
    org_id: str
    project_id: str
    memory_type: str
    title: str
    content: str
    tags_json: list[str]
    source_task_id: Optional[str]
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}
