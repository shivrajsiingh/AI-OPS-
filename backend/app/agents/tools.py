"""Executable diagnostic tools for AI OPS agents."""

from typing import Any
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.integrations.osv import OSVAdapter
from app.models.agent import OperationalMemory
from app.models.infrastructure import (
    InfraEdge,
    InfraResource,
    TelemetryLog,
    TelemetryMetric,
    TelemetryTrace,
)
from app.models.operations import Deployment, Incident, SLOTarget, SecurityFinding
from app.services.anomaly_service import analyze_metric_anomalies


async def execute_tool(
    tool_name: str,
    db: Session,
    org_id: str,
    project_id: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a named operational tool against real project data and integrations."""
    params = params or {}

    if tool_name == "query_infrastructure_topology":
        resources = (
            db.query(InfraResource)
            .filter(InfraResource.org_id == org_id, InfraResource.project_id == project_id)
            .all()
        )
        edges = (
            db.query(InfraEdge)
            .filter(InfraEdge.org_id == org_id, InfraEdge.project_id == project_id)
            .all()
        )
        return {
            "resource_count": len(resources),
            "edge_count": len(edges),
            "unhealthy_resources": [
                {
                    "name": r.name,
                    "type": r.resource_type,
                    "status": r.status,
                    "cpu_pct": r.cpu_pct,
                    "memory_pct": r.memory_pct,
                    "latency_ms": r.latency_ms,
                    "error_rate_pct": r.error_rate_pct,
                    "metadata": r.metadata_json,
                }
                for r in resources
                if r.status != "healthy"
            ],
            "all_resources": [
                {"name": r.name, "type": r.resource_type, "status": r.status}
                for r in resources
            ],
        }

    if tool_name == "query_logs":
        sev = params.get("severity")
        q = db.query(TelemetryLog).filter(
            TelemetryLog.org_id == org_id, TelemetryLog.project_id == project_id
        )
        if sev:
            q = q.filter(TelemetryLog.severity.in_(sev if isinstance(sev, list) else [sev]))
        logs = q.order_by(TelemetryLog.timestamp.desc()).limit(15).all()
        return {
            "log_count": len(logs),
            "logs": [
                {
                    "service": l.service_name,
                    "severity": l.severity,
                    "message": redact_secrets(l.message),
                    "trace_id": l.trace_id,
                    "timestamp": l.timestamp.isoformat(),
                }
                for l in logs
            ],
        }

    if tool_name == "query_metrics":
        metrics = (
            db.query(TelemetryMetric)
            .filter(TelemetryMetric.org_id == org_id, TelemetryMetric.project_id == project_id)
            .order_by(TelemetryMetric.timestamp.desc())
            .limit(40)
            .all()
        )
        latest: dict[str, dict[str, Any]] = {}
        for m in metrics:
            key = f"{m.service_name}:{m.metric_name}"
            if key not in latest:
                latest[key] = {
                    "service": m.service_name,
                    "metric": m.metric_name,
                    "value": m.value,
                    "unit": m.unit,
                    "timestamp": m.timestamp.isoformat(),
                }
        return {"sample_count": len(metrics), "latest_metrics": list(latest.values())}

    if tool_name == "query_traces":
        traces = (
            db.query(TelemetryTrace)
            .filter(TelemetryTrace.org_id == org_id, TelemetryTrace.project_id == project_id)
            .order_by(TelemetryTrace.timestamp.desc())
            .limit(5)
            .all()
        )
        return {
            "trace_count": len(traces),
            "traces": [
                {
                    "trace_id": t.trace_id,
                    "root_service": t.root_service,
                    "operation": t.operation_name,
                    "duration_ms": t.duration_ms,
                    "status_code": t.status_code,
                    "spans": t.spans_json,
                }
                for t in traces
            ],
        }

    if tool_name == "list_deployments":
        deployments = (
            db.query(Deployment)
            .filter(Deployment.org_id == org_id, Deployment.project_id == project_id)
            .order_by(Deployment.deployed_at.desc())
            .limit(10)
            .all()
        )
        return {
            "deployment_count": len(deployments),
            "deployments": [
                {
                    "id": d.id,
                    "service": d.service_name,
                    "version": d.version,
                    "commit_sha": d.commit_sha,
                    "commit_message": d.commit_message,
                    "status": d.status,
                    "risk_score": d.risk_score,
                    "config_diff": d.config_diff_json,
                    "deployed_at": d.deployed_at.isoformat(),
                }
                for d in deployments
            ],
        }

    if tool_name == "scan_security_findings":
        findings = (
            db.query(SecurityFinding)
            .filter(SecurityFinding.org_id == org_id, SecurityFinding.project_id == project_id)
            .all()
        )
        osv_probe = None
        if findings:
            pkgs = [
                {"name": f.package_name, "version": f.current_version, "ecosystem": "PyPI"}
                for f in findings
                if f.category == "dependency_cve" and f.package_name and f.current_version
            ]
            if pkgs:
                osv_probe = await OSVAdapter().scan_packages(pkgs[:3])
        return {
            "finding_count": len(findings),
            "findings": [
                {
                    "title": f.title,
                    "category": f.category,
                    "severity": f.severity,
                    "package": f.package_name,
                    "current_version": f.current_version,
                    "fixed_version": f.fixed_version,
                    "cve_id": f.cve_id,
                    "redacted_evidence": redact_secrets(f.redacted_evidence),
                    "remediation": f.remediation,
                }
                for f in findings
            ],
            "osv_live_verification": osv_probe,
        }

    if tool_name == "get_slo_status":
        slos = (
            db.query(SLOTarget)
            .filter(SLOTarget.org_id == org_id, SLOTarget.project_id == project_id)
            .all()
        )
        return {
            "slo_count": len(slos),
            "slos": [
                {
                    "service": s.service_name,
                    "sli_type": s.sli_type,
                    "target_pct": s.target_pct,
                    "current_pct": s.current_pct,
                    "error_budget_remaining_pct": s.error_budget_remaining_pct,
                    "breached": s.current_pct < s.target_pct,
                }
                for s in slos
            ],
        }

    if tool_name == "detect_anomalies":
        return analyze_metric_anomalies(db, org_id, project_id)

    if tool_name == "search_operational_memory":
        memories = (
            db.query(OperationalMemory)
            .filter(OperationalMemory.org_id == org_id, OperationalMemory.project_id == project_id)
            .order_by(OperationalMemory.created_at.desc())
            .limit(10)
            .all()
        )
        return {
            "memory_count": len(memories),
            "memories": [
                {
                    "type": m.memory_type,
                    "title": m.title,
                    "content": m.content,
                    "tags": m.tags_json,
                }
                for m in memories
            ],
        }

    if tool_name == "list_open_incidents":
        incidents = (
            db.query(Incident)
            .filter(
                Incident.org_id == org_id,
                Incident.project_id == project_id,
                Incident.status != "CLOSED",
            )
            .order_by(Incident.detected_at.desc())
            .limit(10)
            .all()
        )
        return {
            "incident_count": len(incidents),
            "incidents": [
                {
                    "id": i.id,
                    "title": i.title,
                    "severity": i.severity,
                    "status": i.status,
                    "affected_services": i.affected_services_json,
                }
                for i in incidents
            ],
        }

    raise ValueError(f"Unknown tool: {tool_name}")
