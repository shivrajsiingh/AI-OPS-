"""OpenTelemetry-compatible OTLP/HTTP trace & log ingestion endpoints."""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_in_org
from app.core.logging import redact_secrets
from app.database.session import get_db
from app.models.infrastructure import TelemetryLog, TelemetryMetric, TelemetryTrace
from app.models.user import User

router = APIRouter(prefix="/otel", tags=["opentelemetry"])


class OTLPTraceIngest(BaseModel):
    org_id: str
    project_id: str
    trace_id: str
    root_service: str
    operation_name: str
    duration_ms: float
    status_code: int = 200
    spans: list[dict[str, Any]] = []


class OTLPLogIngest(BaseModel):
    org_id: str
    project_id: str
    service_name: str
    severity: str = "INFO"
    message: str
    trace_id: str = ""


class OTLPMetricIngest(BaseModel):
    org_id: str
    project_id: str
    service_name: str
    metric_name: str
    value: float
    unit: str = ""


@router.post("/v1/traces")
def ingest_trace(
    payload: OTLPTraceIngest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(payload.org_id, payload.project_id, current_user, db, min_role="engineer")
    trace = TelemetryTrace(
        org_id=payload.org_id,
        project_id=payload.project_id,
        trace_id=payload.trace_id,
        root_service=payload.root_service,
        operation_name=payload.operation_name,
        duration_ms=payload.duration_ms,
        status_code=payload.status_code,
        spans_json=payload.spans,
        is_demo=project.is_demo,
    )
    db.add(trace)
    db.commit()
    return {"status": "ingested", "trace_id": payload.trace_id}


@router.post("/v1/logs")
def ingest_log(
    payload: OTLPLogIngest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(payload.org_id, payload.project_id, current_user, db, min_role="engineer")
    log = TelemetryLog(
        org_id=payload.org_id,
        project_id=payload.project_id,
        service_name=payload.service_name,
        severity=payload.severity.upper(),
        message=redact_secrets(payload.message),
        trace_id=payload.trace_id,
        source="otel",
        is_demo=project.is_demo,
    )
    db.add(log)
    db.commit()
    return {"status": "ingested"}


@router.post("/v1/metrics")
def ingest_metric(
    payload: OTLPMetricIngest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(payload.org_id, payload.project_id, current_user, db, min_role="engineer")
    metric = TelemetryMetric(
        org_id=payload.org_id,
        project_id=payload.project_id,
        service_name=payload.service_name,
        metric_name=payload.metric_name,
        value=payload.value,
        unit=payload.unit,
        source="otel",
        is_demo=project.is_demo,
    )
    db.add(metric)
    db.commit()
    return {"status": "ingested", "metric_name": payload.metric_name}
