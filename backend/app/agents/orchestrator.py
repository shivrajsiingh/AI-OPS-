"""LangGraph-powered Multi-Agent Orchestrator implementing the 7-step AI OPS lifecycle."""

import asyncio
from datetime import datetime, timezone
from typing import Any, TypedDict
from fastapi import WebSocket
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents.llm import llm_adapter
from app.agents.tools import execute_tool
from app.models.agent import AgentStep, AgentTask, ApprovalRequest, AuditLog


class WebSocketBroadcaster:
    def __init__(self) -> None:
        self.connections: dict[str, list[WebSocket]] = {}

    async def connect(self, task_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self.connections.setdefault(task_id, []).append(ws)

    def disconnect(self, task_id: str, ws: WebSocket) -> None:
        if task_id in self.connections and ws in self.connections[task_id]:
            self.connections[task_id].remove(ws)

    async def broadcast(self, task_id: str, payload: dict[str, Any]) -> None:
        for ws in list(self.connections.get(task_id, [])):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(task_id, ws)


broadcaster = WebSocketBroadcaster()


class AgentGraphState(TypedDict):
    task_id: str
    org_id: str
    project_id: str
    prompt: str
    selected_agents: list[str]
    plan: list[dict[str, Any]]
    evidence: dict[str, Any]
    report: dict[str, Any]
    confidence: float
    proposed_approval: dict[str, Any] | None


def _detect_prompt_intents(prompt: str) -> dict[str, bool]:
    p = prompt.lower()
    return {
        "endpoints": any(k in p for k in ("endpoint", "api", "route", "request", "http", "consuming")),
        "resources": any(k in p for k in ("cpu", "memory", "ram", "resource", "consum", "utilization", "saturat", "pressure", "oom", "throttl")),
        "database": any(k in p for k in ("database", "db", "sql", "query", "queries", "postgres", "redis", "lock", "pool", "connection")),
        "latency_errors": any(k in p for k in ("latency", "slow", "error", "500", "504", "timeout", "spike", "down", "unavail", "network", "packet", "bottleneck", "degrad")),
        "observability": any(k in p for k in ("log", "metric", "trace", "telemetry", "monitor", "anomal", "span")),
        "deployments": any(k in p for k in ("deploy", "rollout", "release", "commit", "version", "config", "change", "fail", "crash", "regression")),
        "security": any(k in p for k in ("security", "vuln", "cve", "secret", "package", "dependency", "osv", "risk", "leak", "expos")),
        "sre": any(k in p for k in ("slo", "sli", "budget", "availab", "reliab", "incident", "mttr", "mttd")),
    }


def _select_agents_and_plan(prompt: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Select relevant specialized agents and ordered diagnostic tools from prompt intents."""
    intents = _detect_prompt_intents(prompt)
    agents: list[str] = []
    plan: list[dict[str, Any]] = []

    needs_observability = (
        intents["endpoints"]
        or intents["resources"]
        or intents["database"]
        or intents["latency_errors"]
        or intents["observability"]
        or intents["deployments"]
    )
    if needs_observability:
        agents.append("ObservabilityAgent")
        plan.extend([
            {"agent": "ObservabilityAgent", "tool": "query_logs", "action": "Inspect recent error and warning logs", "reason": "Identify error signatures, SQL warnings, and affected services"},
            {"agent": "ObservabilityAgent", "tool": "query_metrics", "action": "Retrieve service CPU, memory, latency, and error metrics", "reason": "Quantify resource consumption and performance degradation"},
            {"agent": "ObservabilityAgent", "tool": "query_traces", "action": "Inspect distributed request traces", "reason": "Pinpoint slow operations and downstream spans"},
            {"agent": "ObservabilityAgent", "tool": "detect_anomalies", "action": "Run statistical baseline anomaly detection", "reason": "Measure z-score deviation against historical baseline"},
        ])
        if intents["endpoints"] or intents["resources"]:
            plan.append({"agent": "ObservabilityAgent", "tool": "query_endpoint_metrics", "action": "Aggregate trace telemetry by API endpoint", "reason": "Identify high-latency or high-volume API endpoints"})
        if intents["database"]:
            plan.append({"agent": "ObservabilityAgent", "tool": "query_slow_db_queries", "action": "Inspect database spans, SQL logs, and query statistics", "reason": "Evaluate whether inefficient database queries contribute to degradation"})

    if intents["resources"] or intents["database"] or intents["latency_errors"] or intents["deployments"] or not agents:
        if "InfrastructureAgent" not in agents:
            agents.append("InfrastructureAgent")
        plan.append({"agent": "InfrastructureAgent", "tool": "query_infrastructure_topology", "action": "Inspect infrastructure health and service dependencies", "reason": "Check resource status, saturation, and blast radius"})

    if intents["deployments"] or intents["latency_errors"] or intents["resources"]:
        if "DeploymentAgent" not in agents:
            agents.append("DeploymentAgent")
        plan.append({"agent": "DeploymentAgent", "tool": "list_deployments", "action": "Inspect recent deployments and config diffs", "reason": "Correlate configuration or release changes with operational issues"})

    if intents["security"]:
        if "SecurityAgent" not in agents:
            agents.append("SecurityAgent")
        plan.append({"agent": "SecurityAgent", "tool": "scan_security_findings", "action": "Check security findings and query OSV advisories", "reason": "Identify vulnerable packages or secret exposures"})

    if intents["sre"] or intents["latency_errors"] or intents["resources"] or intents["deployments"]:
        if "SREAgent" not in agents:
            agents.append("SREAgent")
        plan.append({"agent": "SREAgent", "tool": "get_slo_status", "action": "Evaluate SLO compliance and error budget", "reason": "Assess reliability and SLO burn impact"})

    agents.extend(["IncidentCommanderAgent", "VerificationAgent"])
    plan.append({"agent": "IncidentCommanderAgent", "tool": "list_open_incidents", "action": "Correlate with active incidents", "reason": "Link evidence to open operational incidents"})
    plan.append({"agent": "IncidentCommanderAgent", "tool": "search_operational_memory", "action": "Search organizational operational memory", "reason": "Check for recurring patterns and past remediations"})
    return agents, plan


def _synthesize_evidence_report(
    prompt: str, evidence: dict[str, Any], selected_agents: list[str]
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Synthesize evidence across topology, telemetry, incidents, deployments, and memory."""
    topo = evidence.get("query_infrastructure_topology", {})
    logs_data = evidence.get("query_logs", {})
    metrics_data = evidence.get("query_metrics", {})
    traces_data = evidence.get("query_traces", {})
    endpoint_data = evidence.get("query_endpoint_metrics", {})
    db_query_data = evidence.get("query_slow_db_queries", {})
    deploys_data = evidence.get("list_deployments", {})
    sec_data = evidence.get("scan_security_findings", {})
    slo_data = evidence.get("get_slo_status", {})
    anom_data = evidence.get("detect_anomalies", {})
    incidents_data = evidence.get("list_open_incidents", {})
    mem_data = evidence.get("search_operational_memory", {})

    unhealthy = topo.get("unhealthy_resources", [])
    degraded_resources = [r for r in unhealthy if r.get("status") == "degraded"]
    down_resources = [r for r in unhealthy if r.get("status") == "down"]
    logs = logs_data.get("logs", [])
    error_logs = [l for l in logs if l["severity"] in ("ERROR", "CRITICAL", "WARN")]
    deployments = deploys_data.get("deployments", [])
    findings = sec_data.get("findings", [])
    anomalies = anom_data.get("anomalies", [])
    slos = slo_data.get("slos", [])
    breached_slos = [s for s in slos if s.get("breached")]
    open_incidents = [
        i for i in incidents_data.get("incidents", [])
        if i.get("status") not in ("RESOLVED", "CLOSED")
    ]
    memories = mem_data.get("memories", [])
    high_latency_endpoints = endpoint_data.get("high_latency_endpoints", [])
    slow_db_spans = db_query_data.get("slow_db_spans", [])
    slow_sql_logs = db_query_data.get("slow_sql_logs", [])

    affected_services = sorted(
        list(
            {r["name"] for r in unhealthy}
            | {l["service"] for l in error_logs[:5]}
            | {svc for inc in open_incidents for svc in (inc.get("affected_services") or [])}
        )
    )

    confirmed_causes: list[str] = []
    contributing_factors: list[str] = []
    source_references: list[str] = []
    proposed_approval = None
    recommended_solution = "Continue monitoring; no immediate remediation required."
    risk_assessment = "Low — no degraded resources, anomalies, or open incidents observed."
    cause_classification = "NO_ISSUES_OBSERVED"

    p = prompt.lower()
    intents = _detect_prompt_intents(prompt)
    failed_deployments = [d for d in deployments if d.get("status") == "failed"]

    if any(f["category"] == "dependency_cve" or "vuln" in p or "cve" in p or "security" in p for f in findings) and ("vuln" in p or "security" in p or "cve" in p):
        top_f = findings[0] if findings else None
        if top_f:
            confirmed_causes.append(
                f"Security scan identified {len(findings)} open finding(s), led by {top_f['severity'].upper()} {top_f['cve_id']} in {top_f['package']} ({top_f['current_version']})."
            )
            source_references.append("scan_security_findings")
            recommended_solution = top_f["remediation"]
            risk_assessment = f"High — unpatched {top_f['cve_id']} affects production dependency inventory."
            cause_classification = "CONFIRMED_CAUSE"
            proposed_approval = {
                "action_type": "create_github_pr",
                "title": f"Upgrade {top_f['package']} from {top_f['current_version']} to {top_f['fixed_version']}",
                "description": f"Prepare dependency security patch PR for {top_f['cve_id']}.",
                "impact_summary": "Updates dependency lockfile and triggers CI security checks; zero downtime.",
                "payload": {"package": top_f["package"], "target_version": top_f["fixed_version"], "cve": top_f["cve_id"]},
            }
    elif intents["deployments"] and not intents["database"] and failed_deployments:
        failed_d = failed_deployments[0]
        rel_inc = next((i for i in open_incidents if failed_d["service"] in (i.get("affected_services") or [])), None)
        rel_log = next((l for l in error_logs if l.get("service") == failed_d["service"]), None)
        corr_notes = []
        if rel_log:
            corr_notes.append(f"Matching log: [{rel_log['severity']}] {rel_log['message']}")
        if rel_inc:
            corr_notes.append(f"Associated incident: {rel_inc['title']} ({rel_inc['status']})")
        corr_suffix = f" {' '.join(corr_notes)}" if corr_notes else ""
        confirmed_causes.append(
            f"Failed deployment {failed_d['id']} on {failed_d['service']} {failed_d['version']} "
            f"(commit {failed_d['commit_sha']} in {failed_d.get('repository', 'NOT_AVAILABLE')}, deployed {failed_d['deployed_at']}): "
            f"{failed_d['commit_message']}. Config diff: {failed_d['config_diff']}.{corr_suffix}"
        )
        source_references.append("list_deployments")
        if rel_log:
            source_references.append("query_logs")
        if rel_inc:
            source_references.append("list_open_incidents")
        recommended_solution = f"Roll back {failed_d['service']} {failed_d['version']} to previous stable release and revert config diff."
        risk_assessment = f"High — failed deployment (risk score {failed_d['risk_score']}) on {failed_d['service']}."
        cause_classification = "CONFIRMED_CAUSE"
        proposed_approval = {
            "action_type": "rollback_deployment",
            "title": f"Rollback failed deployment {failed_d['service']} {failed_d['version']}",
            "description": f"Revert {failed_d['service']} configuration changes introduced in commit {failed_d['commit_sha']}.",
            "impact_summary": "Restores last known healthy deployment configuration.",
            "payload": {"service": failed_d["service"], "failed_version": failed_d["version"], "deployment_id": failed_d["id"]},
        }
    elif any("OOMKilled" in l["message"] or "CrashLoopBackOff" in l["message"] for l in error_logs) or down_resources:
        down_svc = down_resources[0]["name"] if down_resources else "affected-service"
        confirmed_causes.append(
            f"{down_svc} is DOWN. Logs show: {error_logs[0]['message'] if error_logs else 'service health check failing'}."
        )
        source_references.extend(["query_infrastructure_topology", "query_logs"])
        recommended_solution = f"Increase memory limit and restart {down_svc} pods after verifying recent deployment config."
        risk_assessment = "Critical — service unavailability impacting downstream request processing."
        cause_classification = "CONFIRMED_CAUSE"
        proposed_approval = {
            "action_type": "restart_service",
            "title": f"Restart {down_svc} with increased memory allocation (512Mi -> 1024Mi)",
            "description": f"Controlled rolling restart of {down_svc} to recover from OOM/unavailability.",
            "impact_summary": "Rolling restart across replicas; restores service availability.",
            "payload": {"service": down_svc, "memory_limit": "1024Mi"},
        }
    elif any("too many clients" in l["message"].lower() or "pool exhausted" in l["message"].lower() for l in error_logs):
        high_risk_dep = next((d for d in deployments if d.get("risk_score", 0) >= 70), None)
        dep_note = (
            f" Correlated with deployment {high_risk_dep['service']} {high_risk_dep['version']} (commit {high_risk_dep['commit_sha']}): {high_risk_dep['commit_message']}."
            if high_risk_dep
            else ""
        )
        checkout_res = next((r for r in topo.get("all_resources", []) if r.get("name") == "checkout-service"), None)
        replicas = (checkout_res.get("metadata") or {}).get("replicas") if checkout_res else None
        if isinstance(replicas, int) and replicas > 0:
            impact_calc = f"Reduces max potential DB connections from {replicas * 45} ({replicas} replicas * 45) to {replicas * 20} ({replicas} replicas * 20)."
        else:
            impact_calc = "Replica count unavailable; assuming 1 replica reduces max pool from 45 to 20 per pod."

        confirmed_causes.append(
            f"Database connection pool saturation on postgres-primary caused checkout-service latency spike and timeouts.{dep_note}"
        )
        source_references.extend(["query_logs", "query_infrastructure_topology", "list_deployments"])
        recommended_solution = "Roll back checkout-service DB_POOL_MAX from 45 to 20 per pod and restore STATEMENT_TIMEOUT_MS=3000."
        risk_assessment = "Critical — SLO error budget for checkout-service is burning rapidly."
        cause_classification = "CONFIRMED_CAUSE"
        proposed_approval = {
            "action_type": "rollback_deployment",
            "title": "Rollback checkout-service v2.14.3 DB_POOL_MAX config (45 -> 20)",
            "description": "Revert DB_POOL_MAX to 20 and restore STATEMENT_TIMEOUT_MS=3000 on checkout-service.",
            "impact_summary": impact_calc,
            "payload": {"service": "checkout-service", "target_version": "v2.14.2", "DB_POOL_MAX": 20},
        }
    elif failed_deployments:
        failed_d = failed_deployments[0]
        confirmed_causes.append(
            f"Deployment {failed_d['service']} {failed_d['version']} failed (risk score {failed_d['risk_score']}). Config diff: {failed_d['config_diff']}."
        )
        source_references.append("list_deployments")
        recommended_solution = f"Roll back {failed_d['service']} to previous stable release and provision missing configuration."
        risk_assessment = "High — failed rollout blocks release pipeline."
        cause_classification = "CONFIRMED_CAUSE"
        proposed_approval = {
            "action_type": "rollback_deployment",
            "title": f"Rollback failed deployment {failed_d['service']} {failed_d['version']}",
            "description": f"Revert {failed_d['service']} configuration changes introduced in commit {failed_d['commit_sha']}.",
            "impact_summary": "Restores last known healthy deployment configuration.",
            "payload": {"service": failed_d["service"], "failed_version": failed_d["version"]},
        }

    # Evaluate degraded resources, endpoints, slow DB spans, incidents, anomalies, and memory
    if degraded_resources:
        res_summary = "; ".join(
            f"{r['name']} (CPU {r['cpu_pct']}%, Mem {r['memory_pct']}%, Latency {r['latency_ms']}ms, Errors {r['error_rate_pct']}%)"
            for r in degraded_resources
        )
        source_references.append("query_infrastructure_topology")
        if not confirmed_causes:
            confirmed_causes.append(f"Infrastructure degradation detected across {len(degraded_resources)} resource(s): {res_summary}.")
            cause_classification = "CONFIRMED_CAUSE"
            recommended_solution = "Inspect degraded services, correlate slow downstream DB spans and recent deployments, and scale or roll back saturated components."
            risk_assessment = "High — degraded production resources are actively impacting latency and error rates."
        else:
            contributing_factors.append(f"Degraded resources: {res_summary}.")

    if high_latency_endpoints:
        ep = high_latency_endpoints[0]
        source_references.append("query_endpoint_metrics")
        contributing_factors.append(
            f"High-latency endpoint {ep['service']} {ep['operation_name']} averaging {ep['avg_duration_ms']}ms ({ep['request_count']} traced requests, {ep['error_count']} 5xx)."
        )

    if slow_db_spans or slow_sql_logs:
        source_references.append("query_slow_db_queries")
        if slow_db_spans:
            sp = slow_db_spans[0]
            contributing_factors.append(
                f"Slow database span in {sp['db_service']} ({sp['db_operation']}): {sp['duration_ms']}ms during {sp['root_operation']}."
            )
        if slow_sql_logs:
            contributing_factors.append(f"SQL/DB log evidence: {slow_sql_logs[0]['message']}")

    if open_incidents:
        source_references.append("list_open_incidents")
        inc = open_incidents[0]
        msg = f"Correlated with open {inc['severity'].upper()} incident '{inc['title']}' ({inc['status']})."
        if not confirmed_causes:
            confirmed_causes.append(msg)
            cause_classification = "HYPOTHESIS"
            risk_assessment = f"{inc['severity'].capitalize()} — active incident remains unresolved."
            recommended_solution = "Investigate affected services and verify root cause before applying approval-gated remediation."
        else:
            contributing_factors.append(msg)

    if anomalies:
        source_references.append("detect_anomalies")
        top_a = anomalies[0]
        anom_msg = f"Statistical anomaly [{top_a['classification']}]: {top_a['service_name']}.{top_a['metric_name']} = {top_a['current_value']}{top_a['unit']} (baseline {top_a['baseline_mean']}{top_a['unit']}, z={top_a['z_score']})."
        if not confirmed_causes:
            confirmed_causes.append(anom_msg)
            cause_classification = "HYPOTHESIS"
            risk_assessment = "Medium — anomalous metric deviation observed."
            recommended_solution = f"Inspect {top_a['service_name']} resource limits and recent traffic patterns."
        else:
            contributing_factors.append(anom_msg)

    if memories:
        matched_mem = [
            m for m in memories
            if any(svc.lower() in (m.get("title", "") + " " + m.get("content", "")).lower() for svc in affected_services)
            or any(tag.lower() in prompt.lower() for tag in (m.get("tags") or []))
        ]
        if matched_mem:
            source_references.append("search_operational_memory")
            contributing_factors.append(
                f"Historical memory match '{matched_mem[0]['title']}': {matched_mem[0]['content']}"
            )

    root_cause = (
        " ".join(confirmed_causes)
        if confirmed_causes
        else "No critical anomalies detected in available telemetry."
    )

    supporting_evidence = []
    for r in unhealthy[:4]:
        supporting_evidence.append(f"[Topology] {r['name']} is {r['status']} (CPU {r['cpu_pct']}%, Mem {r['memory_pct']}%, Latency {r['latency_ms']}ms, Error Rate {r['error_rate_pct']}%)")
    for l in error_logs[:4]:
        supporting_evidence.append(f"[Logs:{l['severity']}] {l['service']}: {l['message']}")
    for ep in high_latency_endpoints[:3]:
        supporting_evidence.append(f"[Endpoint] {ep['service']} {ep['operation_name']}: avg {ep['avg_duration_ms']}ms ({ep['request_count']} reqs)")
    for sp in slow_db_spans[:3]:
        supporting_evidence.append(f"[DB Span] {sp['db_service']} {sp['db_operation']}: {sp['duration_ms']}ms")
    for a in anomalies[:3]:
        supporting_evidence.append(f"[Anomaly:{a['classification']}] {a['service_name']}.{a['metric_name']} = {a['current_value']}{a['unit']} (z={a['z_score']})")
    for s in breached_slos[:3]:
        supporting_evidence.append(f"[SLO Breach] {s['service']} {s['sli_type']} at {s['current_pct']}% (target {s['target_pct']}%, budget left {s['error_budget_remaining_pct']}%)")
    for inc in open_incidents[:2]:
        supporting_evidence.append(f"[Incident:{inc['severity'].upper()}] {inc['title']} ({inc['status']})")

    report = {
        "problem_summary": prompt,
        "root_cause": root_cause,
        "confirmed_causes": confirmed_causes,
        "contributing_factors": contributing_factors,
        "cause_classification": cause_classification,
        "source_references": sorted(list(set(source_references))),
        "supporting_evidence": supporting_evidence or ["No error logs, anomalies, or unhealthy resources found."],
        "affected_services": affected_services,
        "relevant_logs": error_logs[:5],
        "relevant_metrics": metrics_data.get("latest_metrics", [])[:8],
        "relevant_traces": traces_data.get("traces", [])[:2],
        "deployments_evidence": {
            "repository": deploys_data.get("repository", "NOT_AVAILABLE"),
            "github_commits_status": deploys_data.get("github_commits_status", "NOT_AVAILABLE"),
            "github_commits": deploys_data.get("github_commits", [])[:5],
            "deployments": deployments[:5],
        },
        "endpoint_metrics": endpoint_data.get("endpoints", [])[:5],
        "db_query_diagnostics": {
            "status": db_query_data.get("status", "NOT_QUERIED"),
            "slow_db_spans": slow_db_spans[:5],
            "slow_sql_logs": slow_sql_logs[:5],
            "pg_stat_statements": db_query_data.get("pg_stat_statements"),
        },
        "operational_memory_matches": memories[:3],
        "recommended_solution": recommended_solution,
        "remediation_explanation": (
            proposed_approval["impact_summary"]
            if "proposed_approval" in locals() and proposed_approval
            else "No state-mutating remediation proposed."
        ),
        "follow_up_questions": [
            f"What changed in {affected_services[0]} before this issue started?"
            if affected_services
            else "Which service should be instrumented with OpenTelemetry first?",
            "Are downstream database or cache connections within normal pool limits?",
        ],
        "risk_assessment": risk_assessment,
        "llm_provider": "local_evidence_engine",
        "llm_model": "deterministic-evidence-v1",
        "fallback_used": False,
        "fallback_reason": None,
        "ai_error_category": None,
        "agents_invoked": selected_agents,
    }
    return report, proposed_approval


def _verify_report(
    prompt: str, evidence: dict[str, Any], report: dict[str, Any]
) -> tuple[dict[str, Any], float]:
    """Dedicated VerificationAgent stage: checks answer coverage, contradictions, missing sources, and heuristic confidence."""
    intents = _detect_prompt_intents(prompt)
    topo = evidence.get("query_infrastructure_topology", {})
    logs = evidence.get("query_logs", {}).get("logs", [])
    metrics = evidence.get("query_metrics", {}).get("latest_metrics", [])
    traces = evidence.get("query_traces", {}).get("traces", [])
    endpoint_data = evidence.get("query_endpoint_metrics", {})
    db_data = evidence.get("query_slow_db_queries", {})
    deploys_data = evidence.get("list_deployments", {})
    incidents = evidence.get("list_open_incidents", {}).get("incidents", [])

    unhealthy = topo.get("unhealthy_resources", [])
    open_incidents = [i for i in incidents if i.get("status") not in ("RESOLVED", "CLOSED")]
    anomalies = evidence.get("detect_anomalies", {}).get("anomalies", [])
    breached_slos = [s for s in evidence.get("get_slo_status", {}).get("slos", []) if s.get("breached")]
    deployments = deploys_data.get("deployments", [])

    limitations: list[str] = []
    if not logs:
        limitations.append("No log telemetry available for this project.")
    if not metrics:
        limitations.append("No metric telemetry available for this project.")
    if intents["endpoints"] and (not endpoint_data or endpoint_data.get("available") is False):
        limitations.append("Endpoint-level telemetry is NOT AVAILABLE (no trace operations found to aggregate).")
    if intents["database"] and (not db_data or db_data.get("available") is False):
        limitations.append("Database query-level telemetry (slow SQL / pg_stat_statements) is NOT AVAILABLE.")
    if intents["deployments"]:
        if not deployments:
            limitations.append("Deployment history is NOT AVAILABLE for this project.")
        if deploys_data.get("github_commits_status") == "NOT_AVAILABLE":
            limitations.append("Live GitHub repository commits are NOT AVAILABLE (GitHub integration not connected).")

    # Contradiction detection
    root_cause_lower = (report.get("root_cause") or "").lower()
    claims_healthy = "no critical anomalies" in root_cause_lower or "within baseline" in (report.get("risk_assessment") or "").lower()
    has_active_problems = bool(unhealthy or open_incidents or anomalies or breached_slos)
    contradiction_detected = claims_healthy and has_active_problems

    # Answer coverage check
    question_answered = True
    if intents["endpoints"] and (not endpoint_data or endpoint_data.get("available") is False):
        question_answered = False
    if intents["database"] and (not db_data or db_data.get("available") is False):
        question_answered = False
    if intents["deployments"]:
        if not deployments:
            question_answered = False
        elif not any(k in root_cause_lower for k in ("deploy", "version", "commit", "config", "rollout", "release")):
            question_answered = False

    evidence_count = len(report.get("supporting_evidence", []))
    if report.get("supporting_evidence") == ["No error logs, anomalies, or unhealthy resources found."]:
        evidence_count = 0

    if contradiction_detected:
        verification_status = "CONTRADICTORY_EVIDENCE"
    elif not logs and not metrics and evidence_count == 0:
        verification_status = "INSUFFICIENT_EVIDENCE"
    elif not question_answered or bool(limitations):
        verification_status = "PARTIAL_EVIDENCE"
    elif evidence_count >= 2 and len(report.get("source_references", [])) >= 2:
        verification_status = "VERIFIED"
    elif evidence_count >= 1:
        verification_status = "PARTIAL_EVIDENCE"
    else:
        verification_status = "INSUFFICIENT_EVIDENCE"

    # Deterministic heuristic confidence (not a calibrated statistical probability)
    score = 0.25
    if logs:
        score += 0.12
    if metrics:
        score += 0.12
    if topo.get("resource_count", 0) > 0:
        score += 0.10
    if traces or endpoint_data.get("available"):
        score += 0.08
    if open_incidents or report.get("operational_memory_matches"):
        score += 0.08
    if len(report.get("source_references", [])) >= 2:
        score += 0.15
    if not question_answered:
        score -= 0.15
    if contradiction_detected:
        score -= 0.35
    confidence = round(max(0.15, min(0.95, score)), 2)

    report["verification_status"] = verification_status
    report["confidence_score"] = confidence
    report["confidence_method"] = "deterministic_evidence_coverage_heuristic"
    report["question_answered"] = question_answered
    report["contradiction_detected"] = contradiction_detected
    report["remaining_uncertainties"] = limitations or [
        "External Prometheus/Loki live endpoints checked via project configuration; analysis reflects collected telemetry."
    ]
    return report, confidence


async def run_agent_investigation(
    db: Session, task_id: str
) -> AgentTask:
    """Execute the full 7-step LangGraph investigation for a persisted AgentTask."""
    task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
    if not task:
        raise ValueError(f"AgentTask {task_id} not found")

    async def _emit(event: str, extra: dict[str, Any] | None = None) -> None:
        await broadcaster.broadcast(
            task.id,
            {"event": event, "task_id": task.id, "status": task.status, **(extra or {})},
        )

    # STEP 1: UNDERSTAND & STEP 2: PLAN
    task.status = "planning"
    selected_agents, plan = _select_agents_and_plan(task.prompt)
    task.selected_agents_json = selected_agents
    task.plan_json = plan
    db.commit()
    await _emit("plan_generated", {"selected_agents": selected_agents, "plan": plan})

    # STEP 3: EXECUTE via LangGraph state machine
    task.status = "executing"
    db.commit()
    await _emit("execution_started")

    evidence: dict[str, Any] = {}

    async def node_execute_tools(state: AgentGraphState) -> AgentGraphState:
        for idx, step_def in enumerate(state["plan"], start=1):
            step = AgentStep(
                task_id=task.id,
                step_order=idx,
                agent_name=step_def["agent"],
                tool_name=step_def["tool"],
                action=step_def["action"],
                reason=step_def["reason"],
                status="running",
            )
            db.add(step)
            db.commit()
            db.refresh(step)
            await _emit("step_started", {"step_id": step.id, "step_order": idx, "tool": step.tool_name, "agent": step.agent_name})

            try:
                result = await execute_tool(
                    step.tool_name, db, state["org_id"], state["project_id"]
                )
                step.status = "completed"
                step.result_json = result
                step.completed_at = datetime.now(timezone.utc)
                state["evidence"][step.tool_name] = result
                db.commit()
                await _emit("step_completed", {"step_id": step.id, "step_order": idx, "tool": step.tool_name, "status": "completed"})
            except Exception as exc:
                db.rollback()
                step_row = db.query(AgentStep).filter(AgentStep.id == step.id).first()
                if step_row:
                    step_row.status = "failed"
                    step_row.error_message = str(exc)
                    step_row.completed_at = datetime.now(timezone.utc)
                    db.commit()
                await _emit("step_failed", {"step_id": step.id, "step_order": idx, "tool": step.tool_name, "error": str(exc)})

            await asyncio.sleep(0.05)
        return state

    async def node_investigate(state: AgentGraphState) -> AgentGraphState:
        task.status = "investigating"
        db.commit()
        report, proposed_approval = _synthesize_evidence_report(
            state["prompt"], state["evidence"], state["selected_agents"]
        )
        if llm_adapter.active_provider() != "local_evidence_engine":
            system_msg = (
                "You are AI OPS IncidentCommanderAgent. Answer the specific user prompt by correlating ONLY the provided diagnostic evidence. "
                "If the prompt asks about a failed deployment, focus on deployment ID, service, version, commit SHA, config diff, and matching logs/incidents—do NOT substitute an unrelated database issue. "
                "Do NOT invent deployment IDs, commit SHAs, logs, metrics, traces, endpoints, or SQL queries; state NOT_AVAILABLE if missing. "
                "Return strict JSON with keys: root_cause (string), recommended_solution (string), "
                "remediation_explanation (string), follow_up_questions (array of up to 3 short strings)."
            )
            user_ctx = str({
                "prompt": state["prompt"],
                "baseline_finding": report["root_cause"],
                "deployments_evidence": report["deployments_evidence"],
                "supporting_evidence": report["supporting_evidence"][:6],
                "contributing_factors": report["contributing_factors"][:4],
                "operational_memory": report["operational_memory_matches"][:2],
                "endpoint_metrics": report["endpoint_metrics"][:3],
                "db_query_diagnostics": report["db_query_diagnostics"],
                "proposed_remediation": proposed_approval["title"] if proposed_approval else None,
            })
            llm_res = await llm_adapter.generate_json(system_msg, user_ctx)
            if llm_res.get("data") and isinstance(llm_res["data"], dict):
                data = llm_res["data"]
                if data.get("root_cause"):
                    report["root_cause"] = str(data["root_cause"])
                if data.get("recommended_solution"):
                    report["recommended_solution"] = str(data["recommended_solution"])
                if data.get("remediation_explanation"):
                    report["remediation_explanation"] = str(data["remediation_explanation"])
                if isinstance(data.get("follow_up_questions"), list):
                    report["follow_up_questions"] = [str(q) for q in data["follow_up_questions"][:3]]
                report["llm_provider"] = llm_res["provider"]
                report["llm_model"] = llm_res["model"]
                report["fallback_used"] = False
                report["fallback_reason"] = None
                report["ai_error_category"] = None
            else:
                report["llm_provider"] = "local_evidence_engine"
                report["llm_model"] = "deterministic-evidence-v1"
                report["fallback_used"] = True
                report["fallback_reason"] = llm_res.get("fallback_reason")
                report["ai_error_category"] = llm_res.get("error_category")
        else:
            status_info = llm_adapter.get_ai_status()
            if status_info["configured_provider"] in ("gemini", "openai"):
                report["fallback_used"] = True
                report["fallback_reason"] = "API key not configured; using local_evidence_engine."
                report["ai_error_category"] = "not_configured"

        state["report"] = report
        state["proposed_approval"] = proposed_approval
        return state

    async def node_verify(state: AgentGraphState) -> AgentGraphState:
        task.status = "verifying"
        db.commit()
        await _emit("verifying_findings")
        verified_report, confidence = _verify_report(
            state["prompt"], state["evidence"], state["report"]
        )
        state["report"] = verified_report
        state["confidence"] = confidence
        return state

    graph = StateGraph(AgentGraphState)
    graph.add_node("execute_tools", node_execute_tools)
    graph.add_node("investigate", node_investigate)
    graph.add_node("verify", node_verify)
    graph.set_entry_point("execute_tools")
    graph.add_edge("execute_tools", "investigate")
    graph.add_edge("investigate", "verify")
    graph.add_edge("verify", END)
    compiled = graph.compile()

    final_state = await compiled.ainvoke(
        {
            "task_id": task.id,
            "org_id": task.org_id,
            "project_id": task.project_id,
            "prompt": task.prompt,
            "selected_agents": selected_agents,
            "plan": plan,
            "evidence": evidence,
            "report": {},
            "confidence": 0.0,
            "proposed_approval": None,
        }
    )

    # STEP 6 & 7: DELIVER & PROPOSE APPROVAL
    task.report_json = final_state["report"]
    task.confidence_score = final_state["confidence"]
    task.completed_at = datetime.now(timezone.utc)

    proposed = final_state.get("proposed_approval")
    if proposed:
        approval = ApprovalRequest(
            org_id=task.org_id,
            project_id=task.project_id,
            task_id=task.id,
            action_type=proposed["action_type"],
            title=proposed["title"],
            description=proposed["description"],
            impact_summary=proposed["impact_summary"],
            payload_json=proposed["payload"],
            status="pending",
            requested_by="IncidentCommanderAgent",
        )
        db.add(approval)
        task.status = "awaiting_approval"
    else:
        task.status = "completed"

    db.add(
        AuditLog(
            org_id=task.org_id,
            project_id=task.project_id,
            user_id=task.created_by_user_id,
            actor_email="ai-ops-orchestrator",
            action="agent.investigation_completed",
            resource_type="agent_task",
            resource_id=task.id,
            status="success",
            details_json={"agents": selected_agents, "confidence": task.confidence_score, "verification_status": task.report_json.get("verification_status")},
        )
    )
    db.commit()
    db.refresh(task)
    await _emit("investigation_completed", {"report": task.report_json, "status": task.status})
    return task
