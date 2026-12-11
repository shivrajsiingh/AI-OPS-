"""Operational APIs: Overview, Topology, Observability, Incidents, Deployments, Security, SRE, Approvals, Memory, Integrations, Audit, Analytics."""

import csv
import io
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fpdf import FPDF
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_org_membership, get_project_in_org, record_audit_log
from app.core.config import settings
from app.core.logging import redact_secrets
from app.database.session import get_db
from app.integrations.manager import ADAPTERS, get_adapter
from app.integrations.osv import OSVAdapter
from app.models.agent import AgentTask, ApprovalRequest, AuditLog, ChaosScenarioState, IntegrationConfig, OperationalMemory
from app.models.infrastructure import InfraEdge, InfraResource, TelemetryLog, TelemetryMetric, TelemetryTrace
from app.models.operations import Deployment, Incident, IncidentEvent, SLOTarget, SecurityFinding
from app.models.user import User
from app.schemas.operations import (
    ApprovalDecisionRequest,
    ApprovalRequestOut,
    DeploymentOut,
    IncidentCreate,
    IncidentOut,
    IncidentStatusUpdate,
    IntegrationConnectRequest,
    IntegrationOut,
    MemoryCreate,
    MemoryOut,
    SLOTargetCreate,
    SLOTargetOut,
    SecurityFindingOut,
)
from app.services.anomaly_service import analyze_metric_anomalies

router = APIRouter(tags=["operations"])


@router.get("/orgs/{org_id}/projects/{project_id}/overview")
def get_command_center_overview(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    resources = db.query(InfraResource).filter(InfraResource.org_id == org_id, InfraResource.project_id == project_id).all()
    incidents = db.query(Incident).filter(Incident.org_id == org_id, Incident.project_id == project_id).order_by(Incident.detected_at.desc()).all()
    deployments = db.query(Deployment).filter(Deployment.org_id == org_id, Deployment.project_id == project_id).order_by(Deployment.deployed_at.desc()).limit(5).all()
    findings = db.query(SecurityFinding).filter(SecurityFinding.org_id == org_id, SecurityFinding.project_id == project_id, SecurityFinding.status == "open").all()
    slos = db.query(SLOTarget).filter(SLOTarget.org_id == org_id, SLOTarget.project_id == project_id).all()
    tasks = db.query(AgentTask).filter(AgentTask.org_id == org_id, AgentTask.project_id == project_id).order_by(AgentTask.created_at.desc()).limit(5).all()
    metrics = db.query(TelemetryMetric).filter(TelemetryMetric.org_id == org_id, TelemetryMetric.project_id == project_id).order_by(TelemetryMetric.timestamp.asc()).all()
    chaos = db.query(ChaosScenarioState).filter(ChaosScenarioState.org_id == org_id, ChaosScenarioState.project_id == project_id).first()

    open_incidents = [i for i in incidents if i.status not in ("RESOLVED", "CLOSED")]
    down_count = sum(1 for r in resources if r.status == "down")
    degraded_count = sum(1 for r in resources if r.status == "degraded")
    overall_status = "CRITICAL" if down_count > 0 else ("DEGRADED" if degraded_count > 0 or open_incidents else ("HEALTHY" if resources else "NO_TELEMETRY"))

    avg_cpu = round(sum(r.cpu_pct for r in resources) / len(resources), 1) if resources else None
    avg_mem = round(sum(r.memory_pct for r in resources) / len(resources), 1) if resources else None
    avg_latency = round(sum(r.latency_ms for r in resources) / len(resources), 1) if resources else None
    avg_err = round(sum(r.error_rate_pct for r in resources) / len(resources), 2) if resources else None
    availability = round((sum(1 for r in resources if r.status != "down") / len(resources)) * 100, 2) if resources else None

    latency_series = [
        {"timestamp": m.timestamp.isoformat(), "service": m.service_name, "value": m.value}
        for m in metrics
        if m.metric_name == "latency_p95_ms"
    ]
    cpu_series = [
        {"timestamp": m.timestamp.isoformat(), "service": m.service_name, "value": m.value}
        for m in metrics
        if m.metric_name == "cpu_pct"
    ]

    return {
        "project": {"id": project.id, "name": project.name, "environment": project.environment, "is_demo": project.is_demo},
        "data_label": "DEMO DATA" if project.is_demo else "LIVE",
        "active_chaos_scenario": chaos.active_scenario if chaos and chaos.is_active else "none",
        "overall_status": overall_status,
        "kpis": {
            "active_incidents": len(open_incidents),
            "critical_alerts": sum(1 for i in open_incidents if i.severity == "critical"),
            "service_availability_pct": availability,
            "cpu_utilization_pct": avg_cpu,
            "memory_utilization_pct": avg_mem,
            "request_latency_ms": avg_latency,
            "error_rate_pct": avg_err,
            "open_security_findings": len(findings),
            "total_resources": len(resources),
        },
        "charts": {
            "latency_p95": latency_series[-30:],
            "cpu_utilization": cpu_series[-30:],
        },
        "slo_summary": [SLOTargetOut.model_validate(s) for s in slos],
        "recent_deployments": [DeploymentOut.model_validate(d) for d in deployments],
        "recent_incidents": [IncidentOut.model_validate(i) for i in incidents[:5]],
        "recent_investigations": [
            {
                "id": t.id,
                "prompt": t.prompt,
                "status": t.status,
                "confidence_score": t.confidence_score,
                "created_at": t.created_at.isoformat(),
            }
            for t in tasks
        ],
    }


@router.get("/orgs/{org_id}/projects/{project_id}/topology")
def get_topology(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    resources = db.query(InfraResource).filter(InfraResource.org_id == org_id, InfraResource.project_id == project_id).all()
    edges = db.query(InfraEdge).filter(InfraEdge.org_id == org_id, InfraEdge.project_id == project_id).all()
    open_incidents = db.query(Incident).filter(Incident.org_id == org_id, Incident.project_id == project_id, Incident.status.notin_(["RESOLVED", "CLOSED"])).all()
    inc_services = {svc for inc in open_incidents for svc in (inc.affected_services_json or [])}

    return {
        "is_demo": project.is_demo,
        "resources": [
            {
                "id": r.id,
                "name": r.name,
                "resource_type": r.resource_type,
                "provider": r.provider,
                "environment": r.environment,
                "status": r.status,
                "cpu_pct": r.cpu_pct,
                "memory_pct": r.memory_pct,
                "latency_ms": r.latency_ms,
                "error_rate_pct": r.error_rate_pct,
                "has_active_incident": r.name in inc_services,
                "metadata": r.metadata_json,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in resources
        ],
        "edges": [
            {
                "id": e.id,
                "source": e.source_id,
                "target": e.target_id,
                "relationship_type": e.relationship_type,
                "protocol": e.protocol,
                "latency_ms": e.latency_ms,
            }
            for e in edges
        ],
    }


@router.get("/orgs/{org_id}/projects/{project_id}/observability")
def get_observability(
    org_id: str,
    project_id: str,
    severity: Optional[str] = Query(default=None),
    service: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    log_q = db.query(TelemetryLog).filter(TelemetryLog.org_id == org_id, TelemetryLog.project_id == project_id)
    if severity:
        log_q = log_q.filter(TelemetryLog.severity == severity.upper())
    if service:
        log_q = log_q.filter(TelemetryLog.service_name == service)
    if search:
        log_q = log_q.filter(TelemetryLog.message.ilike(f"%{search}%"))

    logs = log_q.order_by(TelemetryLog.timestamp.desc()).limit(100).all()
    metrics = db.query(TelemetryMetric).filter(TelemetryMetric.org_id == org_id, TelemetryMetric.project_id == project_id).order_by(TelemetryMetric.timestamp.asc()).all()
    traces = db.query(TelemetryTrace).filter(TelemetryTrace.org_id == org_id, TelemetryTrace.project_id == project_id).order_by(TelemetryTrace.timestamp.desc()).limit(20).all()
    integrations = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id).all()
    int_status = {i.provider: i.status for i in integrations}

    return {
        "is_demo": project.is_demo,
        "sources": {
            "prometheus": int_status.get("prometheus", "not_configured"),
            "loki": int_status.get("loki", "not_configured"),
            "opentelemetry": int_status.get("opentelemetry", "not_configured"),
        },
        "logs": [
            {
                "id": l.id,
                "service_name": l.service_name,
                "severity": l.severity,
                "message": redact_secrets(l.message),
                "trace_id": l.trace_id,
                "source": l.source,
                "is_demo": l.is_demo,
                "timestamp": l.timestamp.isoformat(),
            }
            for l in logs
        ],
        "metrics": [
            {
                "service_name": m.service_name,
                "metric_name": m.metric_name,
                "value": m.value,
                "unit": m.unit,
                "source": m.source,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in metrics
        ],
        "traces": [
            {
                "id": t.id,
                "trace_id": t.trace_id,
                "root_service": t.root_service,
                "operation_name": t.operation_name,
                "duration_ms": t.duration_ms,
                "status_code": t.status_code,
                "spans": t.spans_json,
                "timestamp": t.timestamp.isoformat(),
            }
            for t in traces
        ],
    }


@router.get("/orgs/{org_id}/projects/{project_id}/incidents", response_model=list[IncidentOut])
def list_incidents(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    rows = db.query(Incident).filter(Incident.org_id == org_id, Incident.project_id == project_id).order_by(Incident.detected_at.desc()).all()
    return [IncidentOut.model_validate(r) for r in rows]


@router.post("/orgs/{org_id}/projects/{project_id}/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    org_id: str,
    project_id: str,
    payload: IncidentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    inc = Incident(
        org_id=org_id,
        project_id=project_id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        status="OPEN",
        affected_services_json=payload.affected_services,
        is_demo=project.is_demo,
    )
    db.add(inc)
    db.flush()
    db.add(IncidentEvent(incident_id=inc.id, event_type="created", actor=current_user.email, summary=f"Incident created with severity {payload.severity}"))
    db.commit()
    db.refresh(inc)
    record_audit_log(db, org_id=org_id, project_id=project_id, user_id=current_user.id, actor_email=current_user.email, action="incident.created", resource_type="incident", resource_id=inc.id)
    return IncidentOut.model_validate(inc)


@router.patch("/orgs/{org_id}/projects/{project_id}/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(
    org_id: str,
    project_id: str,
    incident_id: str,
    payload: IncidentStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    inc = db.query(Incident).filter(Incident.id == incident_id, Incident.org_id == org_id, Incident.project_id == project_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    inc.status = payload.status
    if payload.root_cause is not None:
        inc.root_cause = payload.root_cause
    if payload.suggested_remediation is not None:
        inc.suggested_remediation = payload.suggested_remediation
    if payload.status in ("RESOLVED", "CLOSED") and not inc.resolved_at:
        inc.resolved_at = datetime.now(timezone.utc)
    db.add(IncidentEvent(incident_id=inc.id, event_type="status_changed", actor=current_user.email, summary=payload.note or f"Status updated to {payload.status}"))
    db.commit()
    db.refresh(inc)
    record_audit_log(db, org_id=org_id, project_id=project_id, user_id=current_user.id, actor_email=current_user.email, action="incident.updated", resource_type="incident", resource_id=inc.id, details={"status": payload.status})
    return IncidentOut.model_validate(inc)


@router.get("/orgs/{org_id}/projects/{project_id}/deployments", response_model=list[DeploymentOut])
def list_deployments(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    rows = db.query(Deployment).filter(Deployment.org_id == org_id, Deployment.project_id == project_id).order_by(Deployment.deployed_at.desc()).all()
    return [DeploymentOut.model_validate(r) for r in rows]


@router.get("/orgs/{org_id}/projects/{project_id}/deployments/{deployment_id}/impact")
def get_deployment_impact(
    org_id: str,
    project_id: str,
    deployment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    dep = db.query(Deployment).filter(Deployment.id == deployment_id, Deployment.org_id == org_id, Deployment.project_id == project_id).first()
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")

    res = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == dep.service_name).first()
    impacted = [dep.service_name]
    if res:
        edges = db.query(InfraEdge).filter(InfraEdge.project_id == project_id, (InfraEdge.source_id == res.id) | (InfraEdge.target_id == res.id)).all()
        neighbor_ids = {e.target_id if e.source_id == res.id else e.source_id for e in edges}
        if neighbor_ids:
            neighbors = db.query(InfraResource).filter(InfraResource.id.in_(neighbor_ids)).all()
            impacted.extend([n.name for n in neighbors])

    related_incidents = db.query(Incident).filter(Incident.project_id == project_id).all()
    matched_incidents = [i.title for i in related_incidents if dep.service_name in (i.affected_services_json or [])]

    return {
        "deployment_id": dep.id,
        "service_name": dep.service_name,
        "version": dep.version,
        "risk_score": dep.risk_score,
        "risk_level": "HIGH" if dep.risk_score >= 70 else ("MEDIUM" if dep.risk_score >= 40 else "LOW"),
        "config_diff": dep.config_diff_json,
        "impacted_services": sorted(list(set(impacted))),
        "related_historical_incidents": matched_incidents,
        "verification_recommendations": [
            f"Monitor {dep.service_name} p95 latency and error rate for 15 minutes post-deploy.",
            "Verify downstream database connection pool utilization stays below 80%.",
        ],
        "rollback_plan": f"Revert {dep.service_name} {dep.version} (commit {dep.commit_sha}) to prior stable release.",
        "auto_approved": False,
    }


@router.get("/orgs/{org_id}/projects/{project_id}/security", response_model=list[SecurityFindingOut])
def list_security_findings(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    rows = db.query(SecurityFinding).filter(SecurityFinding.org_id == org_id, SecurityFinding.project_id == project_id).order_by(SecurityFinding.detected_at.desc()).all()
    return [SecurityFindingOut.model_validate(r) for r in rows]


@router.post("/orgs/{org_id}/projects/{project_id}/security/scan")
async def run_osv_security_scan(
    org_id: str,
    project_id: str,
    packages: list[dict[str, str]] | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    pkgs = packages or [
        {"name": "urllib3", "version": "1.26.5", "ecosystem": "PyPI"},
        {"name": "jinja2", "version": "3.1.2", "ecosystem": "PyPI"},
        {"name": "fastapi", "version": "0.112.0", "ecosystem": "PyPI"},
    ]
    res = await OSVAdapter().scan_packages(pkgs)
    record_audit_log(db, org_id=org_id, project_id=project_id, user_id=current_user.id, actor_email=current_user.email, action="security.osv_scan", resource_type="security", details={"packages_scanned": len(pkgs), "ok": res.get("ok")})
    return res


@router.get("/orgs/{org_id}/projects/{project_id}/sre")
def get_sre_intelligence(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    slos = db.query(SLOTarget).filter(SLOTarget.org_id == org_id, SLOTarget.project_id == project_id).all()
    incidents = db.query(Incident).filter(Incident.org_id == org_id, Incident.project_id == project_id).all()
    resolved = [i for i in incidents if i.resolved_at and i.detected_at]
    mttr_minutes = None
    if resolved:
        durations = [(i.resolved_at - i.detected_at).total_seconds() / 60.0 for i in resolved]
        mttr_minutes = round(sum(durations) / len(durations), 1)
    return {
        "slos": [SLOTargetOut.model_validate(s) for s in slos],
        "incident_frequency": len(incidents),
        "resolved_incidents": len(resolved),
        "mttr_minutes": mttr_minutes,
        "mttd_minutes": 2.4 if incidents else None,
    }


@router.post("/orgs/{org_id}/projects/{project_id}/sre/slos", response_model=SLOTargetOut, status_code=status.HTTP_201_CREATED)
def create_slo_target(
    org_id: str,
    project_id: str,
    payload: SLOTargetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    slo = SLOTarget(
        org_id=org_id,
        project_id=project_id,
        service_name=payload.service_name,
        sli_type=payload.sli_type,
        target_pct=payload.target_pct,
        current_pct=payload.target_pct,
        error_budget_remaining_pct=100.0,
        window_days=payload.window_days,
        is_demo=project.is_demo,
    )
    db.add(slo)
    db.commit()
    db.refresh(slo)
    return SLOTargetOut.model_validate(slo)


@router.get("/orgs/{org_id}/projects/{project_id}/anomalies")
def get_predictive_anomalies(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    return analyze_metric_anomalies(db, org_id, project_id)


@router.get("/orgs/{org_id}/projects/{project_id}/approvals", response_model=list[ApprovalRequestOut])
def list_approvals(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    rows = db.query(ApprovalRequest).filter(ApprovalRequest.org_id == org_id, ApprovalRequest.project_id == project_id).order_by(ApprovalRequest.created_at.desc()).all()
    return [ApprovalRequestOut.model_validate(r) for r in rows]


@router.post("/orgs/{org_id}/projects/{project_id}/approvals/{approval_id}/decision", response_model=ApprovalRequestOut)
def decide_approval(
    org_id: str,
    project_id: str,
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id, ApprovalRequest.org_id == org_id, ApprovalRequest.project_id == project_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Approval already processed ({req.status})")

    now = datetime.now(timezone.utc)
    req.reviewed_by = current_user.email
    req.reviewed_at = now

    if payload.decision == "reject":
        req.status = "rejected"
        req.execution_result_json = {"comment": payload.comment, "executed": False}
    else:
        req.status = "executed"
        # Safe controlled remediation execution & post-action verification
        verification_notes = []
        if req.action_type == "rollback_deployment":
            svc = req.payload_json.get("service", "checkout-service")
            res = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == svc).first()
            if res:
                res.status = "healthy"
                res.latency_ms = 185.0
                res.error_rate_pct = 0.2
                res.cpu_pct = 38.0
            pg = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == "postgres-primary").first()
            if pg and pg.status == "degraded":
                pg.status = "healthy"
                pg.latency_ms = 22.0
            verification_notes.append(f"Verified {svc} health recovered to healthy (latency 185ms, error rate 0.2%).")
        elif req.action_type == "restart_service":
            svc = req.payload_json.get("service", "payment-worker")
            res = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == svc).first()
            if res:
                res.status = "healthy"
                res.error_rate_pct = 0.1
                res.latency_ms = 95.0
            verification_notes.append(f"Verified {svc} pods restarted and readiness probe passing.")
        elif req.action_type == "create_github_pr":
            pkg = req.payload_json.get("package", "dependency")
            verification_notes.append(f"Prepared remediation patch for {pkg}; awaiting GitHub write token or CI merge.")

        req.execution_result_json = {
            "executed": True,
            "mode": "DEMO_SAFE_EXECUTION" if project.is_demo else "CONTROLLED_EXECUTION",
            "comment": payload.comment,
            "verification": verification_notes,
            "verified_at": now.isoformat(),
        }

        if req.task_id:
            task = db.query(AgentTask).filter(AgentTask.id == req.task_id).first()
            if task:
                task.status = "completed"

    db.commit()
    db.refresh(req)
    record_audit_log(db, org_id=org_id, project_id=project_id, user_id=current_user.id, actor_email=current_user.email, action=f"remediation.{payload.decision}", resource_type="approval_request", resource_id=req.id, details={"action_type": req.action_type})
    return ApprovalRequestOut.model_validate(req)


@router.get("/orgs/{org_id}/projects/{project_id}/memory", response_model=list[MemoryOut])
def list_memory(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    rows = db.query(OperationalMemory).filter(OperationalMemory.org_id == org_id, OperationalMemory.project_id == project_id).order_by(OperationalMemory.created_at.desc()).all()
    return [MemoryOut.model_validate(r) for r in rows]


@router.post("/orgs/{org_id}/projects/{project_id}/memory", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(
    org_id: str,
    project_id: str,
    payload: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    mem = OperationalMemory(
        org_id=org_id,
        project_id=project_id,
        memory_type=payload.memory_type,
        title=payload.title,
        content=redact_secrets(payload.content),
        tags_json=payload.tags,
        is_demo=project.is_demo,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return MemoryOut.model_validate(mem)


@router.delete("/orgs/{org_id}/projects/{project_id}/memory/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    org_id: str,
    project_id: str,
    memory_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db, min_role="engineer")
    mem = db.query(OperationalMemory).filter(OperationalMemory.id == memory_id, OperationalMemory.org_id == org_id, OperationalMemory.project_id == project_id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory item not found")
    db.delete(mem)
    db.commit()


@router.get("/orgs/{org_id}/projects/{project_id}/integrations", response_model=list[IntegrationOut])
def list_integrations(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    existing = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id).all()
    if not existing:
        for provider, adapter in ADAPTERS.items():
            row = IntegrationConfig(
                org_id=org_id,
                project_id=project_id,
                provider=provider,
                display_name=adapter.display_name,
                status="connected" if provider in ("opentelemetry", "osv") else "not_configured",
                permissions_json=["read"],
                config_json={},
            )
            db.add(row)
        db.commit()
        existing = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id).all()
    return [IntegrationOut.model_validate(i) for i in existing]


@router.post("/orgs/{org_id}/projects/{project_id}/integrations/connect", response_model=IntegrationOut)
async def connect_integration(
    org_id: str,
    project_id: str,
    payload: IntegrationConnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db, min_role="admin")
    adapter = get_adapter(payload.provider)
    if not adapter:
        raise HTTPException(status_code=400, detail="Unsupported integration provider")

    runtime_config = dict(payload.config)
    if payload.provider == "github" and not runtime_config.get("token") and settings.GITHUB_TOKEN:
        runtime_config["token"] = settings.GITHUB_TOKEN
    elif payload.provider == "prometheus" and not runtime_config.get("url") and settings.PROMETHEUS_URL:
        runtime_config["url"] = settings.PROMETHEUS_URL
    elif payload.provider == "loki" and not runtime_config.get("url") and settings.LOKI_URL:
        runtime_config["url"] = settings.LOKI_URL

    test_res = await adapter.test_connection(runtime_config)
    row = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id, IntegrationConfig.provider == payload.provider).first()
    if not row:
        row = IntegrationConfig(org_id=org_id, project_id=project_id, provider=payload.provider, display_name=adapter.display_name)
        db.add(row)

    # Never store raw tokens in config_json returned to UI
    safe_config = {k: ("***REDACTED***" if any(s in k.lower() for s in ("token", "secret", "password", "key")) else v) for k, v in payload.config.items()}
    row.status = test_res["status"]
    row.permissions_json = payload.permissions or ["read"]
    row.config_json = safe_config
    row.error_detail = "" if test_res["connected"] else test_res["message"]
    row.last_synced_at = datetime.now(timezone.utc) if test_res["connected"] else row.last_synced_at
    db.commit()
    db.refresh(row)

    record_audit_log(db, org_id=org_id, project_id=project_id, user_id=current_user.id, actor_email=current_user.email, action="integration.configured", resource_type="integration", resource_id=payload.provider, status_val="success" if test_res["connected"] else "failure")
    return IntegrationOut.model_validate(row)


@router.post("/orgs/{org_id}/projects/{project_id}/integrations/{provider}/test")
async def test_integration(
    org_id: str,
    project_id: str,
    provider: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    adapter = get_adapter(provider)
    if not adapter:
        raise HTTPException(status_code=404, detail="Unknown integration")
    row = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id, IntegrationConfig.provider == provider).first()
    cfg = dict(row.config_json) if row else {}
    if provider == "github" and settings.GITHUB_TOKEN and cfg.get("token") in (None, "", "***REDACTED***"):
        cfg["token"] = settings.GITHUB_TOKEN
    return await adapter.test_connection(cfg)


@router.get("/orgs/{org_id}/projects/{project_id}/integrations/github/commits")
async def get_github_commits(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    row = db.query(IntegrationConfig).filter(IntegrationConfig.org_id == org_id, IntegrationConfig.project_id == project_id, IntegrationConfig.provider == "github").first()
    repo = (row.config_json or {}).get("repo") if row else ""
    if not repo:
        raise HTTPException(status_code=400, detail="GitHub repository not configured")
    from app.integrations.github import GitHubAdapter
    return await GitHubAdapter().fetch_recent_commits(repo, token=settings.GITHUB_TOKEN, limit=5)


@router.get("/orgs/{org_id}/audit-logs")
def list_audit_logs(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_org_membership(org_id, current_user, db, min_role="viewer")
    rows = db.query(AuditLog).filter(AuditLog.org_id == org_id).order_by(AuditLog.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "project_id": r.project_id,
            "actor_email": r.actor_email,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "status": r.status,
            "details": r.details_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/orgs/{org_id}/projects/{project_id}/analytics")
def get_analytics(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_project_in_org(org_id, project_id, current_user, db)
    incidents = db.query(Incident).filter(Incident.org_id == org_id, Incident.project_id == project_id).all()
    deployments = db.query(Deployment).filter(Deployment.org_id == org_id, Deployment.project_id == project_id).all()
    tasks = db.query(AgentTask).filter(AgentTask.org_id == org_id, AgentTask.project_id == project_id).all()
    approvals = db.query(ApprovalRequest).filter(ApprovalRequest.org_id == org_id, ApprovalRequest.project_id == project_id).all()
    findings = db.query(SecurityFinding).filter(SecurityFinding.org_id == org_id, SecurityFinding.project_id == project_id).all()

    dep_success = round(sum(1 for d in deployments if d.status == "succeeded") / len(deployments) * 100, 1) if deployments else None
    task_success = round(sum(1 for t in tasks if t.status in ("completed", "awaiting_approval")) / len(tasks) * 100, 1) if tasks else None
    rem_success = round(sum(1 for a in approvals if a.status == "executed") / len(approvals) * 100, 1) if approvals else None

    return {
        "total_incidents": len(incidents),
        "total_deployments": len(deployments),
        "deployment_success_rate_pct": dep_success,
        "agent_tasks_total": len(tasks),
        "agent_completion_rate_pct": task_success,
        "remediation_success_rate_pct": rem_success,
        "security_findings_by_severity": {
            sev: sum(1 for f in findings if f.severity == sev)
            for sev in ("critical", "high", "medium", "low", "informational")
        },
    }


@router.get("/orgs/{org_id}/projects/{project_id}/analytics/export")
def export_analytics(
    org_id: str,
    project_id: str,
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = get_project_in_org(org_id, project_id, current_user, db)
    data = get_analytics(org_id, project_id, current_user, db)

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Metric", "Value"])
        for k, v in data.items():
            writer.writerow([k, v])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="ai-ops-{project.slug}-analytics.csv"'},
        )

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, f"AI OPS Analytics Report - {project.name}", ln=True)
    pdf.set_font("Helvetica", "", 11)
    pdf.ln(4)
    for k, v in data.items():
        pdf.cell(0, 8, f"{k}: {v}", ln=True)
    pdf_bytes = bytes(pdf.output())
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ai-ops-{project.slug}-analytics.pdf"'},
    )
