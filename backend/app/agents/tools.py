"""Executable diagnostic tools for AI OPS agents."""

from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import redact_secrets
from app.integrations.github import GitHubAdapter
from app.integrations.osv import OSVAdapter
from app.models.agent import IntegrationConfig, OperationalMemory
from app.models.infrastructure import (
    InfraEdge,
    InfraResource,
    TelemetryLog,
    TelemetryMetric,
    TelemetryTrace,
)
from app.models.operations import Deployment, Incident, SLOTarget, SecurityFinding
from app.models.user import Project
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
                {
                    "name": r.name,
                    "type": r.resource_type,
                    "status": r.status,
                    "metadata": r.metadata_json,
                }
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
        project = db.query(Project).filter(Project.id == project_id, Project.org_id == org_id).first()
        gh_cfg = (
            db.query(IntegrationConfig)
            .filter(
                IntegrationConfig.org_id == org_id,
                IntegrationConfig.project_id == project_id,
                IntegrationConfig.provider == "github",
            )
            .first()
        )
        gh_repo = ((gh_cfg.config_json or {}).get("repo") if gh_cfg else "") or ""
        repo_display = gh_repo or (project.repo_url if project and project.repo_url else "NOT_AVAILABLE")

        github_commits = []
        github_commits_status = "NOT_AVAILABLE"
        if gh_cfg and gh_cfg.status == "connected" and gh_repo:
            gh_res = await GitHubAdapter().fetch_recent_commits(
                gh_repo, token=settings.GITHUB_TOKEN, limit=5
            )
            if gh_res.get("ok"):
                github_commits = gh_res.get("commits", [])
                github_commits_status = "AVAILABLE"

        deployments = (
            db.query(Deployment)
            .filter(Deployment.org_id == org_id, Deployment.project_id == project_id)
            .order_by(Deployment.deployed_at.desc())
            .limit(10)
            .all()
        )
        return {
            "deployment_count": len(deployments),
            "repository": repo_display,
            "github_commits_status": github_commits_status,
            "github_commits": github_commits,
            "deployments": [
                {
                    "id": d.id,
                    "service": d.service_name,
                    "version": d.version,
                    "environment": d.environment,
                    "author": d.author,
                    "provider": d.provider,
                    "repository": repo_display,
                    "commit_sha": d.commit_sha or "NOT_AVAILABLE",
                    "commit_message": d.commit_message or "NOT_AVAILABLE",
                    "status": d.status,
                    "risk_score": d.risk_score,
                    "config_diff": d.config_diff_json if d.config_diff_json else "NOT_AVAILABLE",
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

    if tool_name == "query_endpoint_metrics":
        traces = (
            db.query(TelemetryTrace)
            .filter(TelemetryTrace.org_id == org_id, TelemetryTrace.project_id == project_id)
            .order_by(TelemetryTrace.timestamp.desc())
            .limit(200)
            .all()
        )
        if not traces:
            return {
                "available": False,
                "status": "NOT_AVAILABLE",
                "message": "Endpoint-level trace telemetry is unavailable for this project.",
                "endpoints": [],
                "high_latency_endpoints": [],
            }

        grouped: dict[tuple[str, str], list[TelemetryTrace]] = {}
        for t in traces:
            grouped.setdefault((t.root_service, t.operation_name), []).append(t)

        endpoints = []
        for (svc, op), items in grouped.items():
            durations = sorted(t.duration_ms for t in items)
            avg_ms = round(sum(durations) / len(durations), 2)
            p95_ms = (
                round(durations[min(len(durations) - 1, int(0.95 * (len(durations) - 1)))], 2)
                if len(durations) >= 5
                else None
            )
            err_cnt = sum(1 for t in items if t.status_code >= 500)
            endpoints.append(
                {
                    "service": svc,
                    "operation_name": op,
                    "request_count": len(items),
                    "avg_duration_ms": avg_ms,
                    "p95_duration_ms": p95_ms,
                    "p95_note": None if p95_ms is not None else "Insufficient samples for p95 (<5)",
                    "error_count": err_cnt,
                }
            )
        endpoints.sort(key=lambda e: e["avg_duration_ms"], reverse=True)
        high_latency = [
            e
            for e in endpoints
            if e["avg_duration_ms"] >= 500.0 or (e["p95_duration_ms"] or 0.0) >= 500.0
        ]
        return {
            "available": True,
            "status": "AVAILABLE",
            "total_traces_analyzed": len(traces),
            "endpoints": endpoints[:15],
            "high_latency_endpoints": high_latency[:10],
        }

    if tool_name == "query_slow_db_queries":
        traces = (
            db.query(TelemetryTrace)
            .filter(TelemetryTrace.org_id == org_id, TelemetryTrace.project_id == project_id)
            .order_by(TelemetryTrace.timestamp.desc())
            .limit(100)
            .all()
        )
        db_keywords = ("postgres", "mysql", "db", "sql", "select", "insert", "update", "delete", "query", "lock", "redis")
        db_spans = []
        for t in traces:
            for sp in t.spans_json or []:
                svc = str(sp.get("service", "")).lower()
                op = str(sp.get("operation", "")).lower()
                dur = float(sp.get("duration_ms", 0.0) or 0.0)
                if any(k in svc or k in op for k in db_keywords):
                    db_spans.append(
                        {
                            "trace_id": t.trace_id,
                            "root_service": t.root_service,
                            "root_operation": t.operation_name,
                            "db_service": sp.get("service", "db"),
                            "db_operation": sp.get("operation", "query"),
                            "duration_ms": dur,
                            "is_slow": dur >= 250.0,
                        }
                    )
        db_spans.sort(key=lambda s: s["duration_ms"], reverse=True)

        sql_logs = (
            db.query(TelemetryLog)
            .filter(TelemetryLog.org_id == org_id, TelemetryLog.project_id == project_id)
            .order_by(TelemetryLog.timestamp.desc())
            .limit(50)
            .all()
        )
        slow_sql_logs = [
            {
                "service": l.service_name,
                "severity": l.severity,
                "message": redact_secrets(l.message),
                "trace_id": l.trace_id,
            }
            for l in sql_logs
            if any(k in l.message.lower() for k in ("sql", "query", "lock wait", "postgres", "pool", "too many clients"))
        ]

        pg_stats = None
        pg_note = "pg_stat_statements not queried (SQLite or extension unavailable)."
        if settings.DATABASE_URL.startswith("postgresql"):
            try:
                with db.begin_nested():
                    rows = db.execute(
                        text(
                            "SELECT query, calls, round(mean_exec_time::numeric, 2) AS mean_ms "
                            "FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 5"
                        )
                    ).fetchall()
                pg_stats = [
                    {"query": redact_secrets(str(r[0])[:160]), "calls": int(r[1]), "mean_ms": float(r[2])}
                    for r in rows
                ]
                pg_note = "Queried pg_stat_statements."
            except Exception:
                pg_note = "pg_stat_statements extension not enabled or insufficient permissions."

        available = bool(db_spans or slow_sql_logs or pg_stats)
        return {
            "available": available,
            "status": "AVAILABLE" if available else "NOT_AVAILABLE",
            "message": (
                "Database span/log telemetry collected."
                if available
                else "NOT AVAILABLE: No database trace spans, SQL logs, or pg_stat_statements data exist."
            ),
            "db_spans": db_spans[:10],
            "slow_db_spans": [s for s in db_spans if s["is_slow"]][:10],
            "slow_sql_logs": slow_sql_logs[:10],
            "pg_stat_statements": pg_stats,
            "pg_stat_note": pg_note,
        }

    raise ValueError(f"Unknown tool: {tool_name}")
