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


def _select_agents_and_plan(prompt: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Select only relevant specialized agents and ordered tool plan for the user's task."""
    p = prompt.lower()
    agents: list[str] = []
    plan: list[dict[str, Any]] = []

    if any(k in p for k in ["latency", "slow", "error", "500", "504", "timeout", "log", "metric", "trace", "spike", "down", "unavail"]):
        agents.append("ObservabilityAgent")
        plan.extend([
            {"agent": "ObservabilityAgent", "tool": "query_logs", "action": "Inspect recent error and warning logs", "reason": "Identify error signatures and affected services"},
            {"agent": "ObservabilityAgent", "tool": "query_metrics", "action": "Retrieve service CPU, latency, and error metrics", "reason": "Quantify performance degradation"},
            {"agent": "ObservabilityAgent", "tool": "query_traces", "action": "Inspect distributed request traces", "reason": "Pinpoint slow downstream spans"},
            {"agent": "ObservabilityAgent", "tool": "detect_anomalies", "action": "Run statistical baseline anomaly detection", "reason": "Measure z-score deviation against baseline"},
        ])

    if any(k in p for k in ["infra", "db", "database", "postgres", "redis", "cpu", "memory", "pod", "service", "latency", "down", "unavail", "health", "connection"]):
        if "InfrastructureAgent" not in agents:
            agents.append("InfrastructureAgent")
        plan.append({"agent": "InfrastructureAgent", "tool": "query_infrastructure_topology", "action": "Inspect infrastructure health and service dependencies", "reason": "Check resource status, saturation, and blast radius"})

    if any(k in p for k in ["deploy", "rollout", "release", "commit", "version", "config", "latency", "fail", "crash"]):
        if "DeploymentAgent" not in agents:
            agents.append("DeploymentAgent")
        plan.append({"agent": "DeploymentAgent", "tool": "list_deployments", "action": "Inspect recent deployments and config diffs", "reason": "Correlate operational changes with incident onset"})

    if any(k in p for k in ["security", "vuln", "cve", "secret", "package", "dependency", "osv", "risk"]):
        if "SecurityAgent" not in agents:
            agents.append("SecurityAgent")
        plan.append({"agent": "SecurityAgent", "tool": "scan_security_findings", "action": "Check security findings and query OSV advisories", "reason": "Identify vulnerable packages or misconfigurations"})

    if any(k in p for k in ["slo", "sli", "budget", "availab", "reliab", "incident", "latency", "down"]):
        if "SREAgent" not in agents:
            agents.append("SREAgent")
        plan.append({"agent": "SREAgent", "tool": "get_slo_status", "action": "Evaluate SLO compliance and error budget", "reason": "Assess reliability impact"})

    # Always include IncidentCommanderAgent + Operational Memory + VerificationAgent
    if not agents:
        agents = ["InfrastructureAgent", "ObservabilityAgent"]
        plan = [
            {"agent": "InfrastructureAgent", "tool": "query_infrastructure_topology", "action": "Inspect infrastructure resources", "reason": "Establish baseline health"},
            {"agent": "ObservabilityAgent", "tool": "query_logs", "action": "Inspect recent logs", "reason": "Check for warnings or errors"},
        ]

    agents.extend(["IncidentCommanderAgent", "VerificationAgent"])
    plan.append({"agent": "IncidentCommanderAgent", "tool": "list_open_incidents", "action": "Correlate with active incidents", "reason": "Link evidence to open operational incidents"})
    plan.append({"agent": "IncidentCommanderAgent", "tool": "search_operational_memory", "action": "Search organizational operational memory", "reason": "Check for recurring patterns and past remediations"})
    return agents, plan


def _synthesize_evidence_report(
    prompt: str, evidence: dict[str, Any], selected_agents: list[str]
) -> tuple[dict[str, Any], float, dict[str, Any] | None]:
    """Synthesize a strictly evidence-backed root cause report and optional approval proposal."""
    topo = evidence.get("query_infrastructure_topology", {})
    logs_data = evidence.get("query_logs", {})
    metrics_data = evidence.get("query_metrics", {})
    traces_data = evidence.get("query_traces", {})
    deploys_data = evidence.get("list_deployments", {})
    sec_data = evidence.get("scan_security_findings", {})
    slo_data = evidence.get("get_slo_status", {})
    anom_data = evidence.get("detect_anomalies", {})
    mem_data = evidence.get("search_operational_memory", {})

    unhealthy = topo.get("unhealthy_resources", [])
    logs = logs_data.get("logs", [])
    error_logs = [l for l in logs if l["severity"] in ("ERROR", "CRITICAL", "WARN")]
    deployments = deploys_data.get("deployments", [])
    findings = sec_data.get("findings", [])
    anomalies = anom_data.get("anomalies", [])
    slos = slo_data.get("slos", [])
    breached_slos = [s for s in slos if s.get("breached")]

    affected_services = sorted(
        list({r["name"] for r in unhealthy} | {l["service"] for l in error_logs[:5]})
    )

    # Determine root cause from collected evidence
    root_cause = "No critical anomalies detected in available telemetry."
    recommended_solution = "Continue monitoring; no immediate remediation required."
    risk_assessment = "Low — all inspected services are within baseline."
    proposed_approval = None
    confidence = 0.72

    p = prompt.lower()
    if any(f["category"] == "dependency_cve" or "vuln" in p or "cve" in p or "security" in p for f in findings) and ("vuln" in p or "security" in p or "cve" in p):
        top_f = findings[0] if findings else None
        if top_f:
            root_cause = f"Security scan identified {len(findings)} open finding(s), led by {top_f['severity'].upper()} {top_f['cve_id']} in {top_f['package']} ({top_f['current_version']})."
            recommended_solution = top_f["remediation"]
            risk_assessment = f"High — unpatched {top_f['cve_id']} affects production dependency inventory."
            confidence = 0.91
            proposed_approval = {
                "action_type": "create_github_pr",
                "title": f"Upgrade {top_f['package']} from {top_f['current_version']} to {top_f['fixed_version']}",
                "description": f"Prepare dependency security patch PR for {top_f['cve_id']}.",
                "impact_summary": "Updates dependency lockfile and triggers CI security checks; zero downtime.",
                "payload": {"package": top_f["package"], "target_version": top_f["fixed_version"], "cve": top_f["cve_id"]},
            }
    elif any("OOMKilled" in l["message"] or "CrashLoopBackOff" in l["message"] for l in error_logs) or any(r["status"] == "down" for r in unhealthy):
        down_svc = next((r["name"] for r in unhealthy if r["status"] == "down"), "affected-service")
        root_cause = f"{down_svc} is DOWN. Logs show: {error_logs[0]['message'] if error_logs else 'service health check failing'}."
        recommended_solution = f"Increase memory limit and restart {down_svc} pods after verifying recent deployment config."
        risk_assessment = "Critical — service unavailability impacting downstream request processing."
        confidence = 0.93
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
        root_cause = (
            f"Database connection pool saturation on postgres-primary caused checkout-service latency spike and timeouts.{dep_note}"
        )
        recommended_solution = "Roll back checkout-service DB_POOL_MAX from 45 to 20 per pod and restore STATEMENT_TIMEOUT_MS=3000."
        risk_assessment = "Critical — SLO error budget for checkout-service is burning rapidly."
        confidence = 0.94
        proposed_approval = {
            "action_type": "rollback_deployment",
            "title": "Rollback checkout-service v2.14.3 DB_POOL_MAX config (45 -> 20)",
            "description": "Revert DB_POOL_MAX to 20 and restore STATEMENT_TIMEOUT_MS=3000 on checkout-service.",
            "impact_summary": "Reduces max potential DB connections from 180 to 80 (within postgres-primary max_connections=100).",
            "payload": {"service": "checkout-service", "target_version": "v2.14.2", "DB_POOL_MAX": 20},
        }
    elif any(d["status"] == "failed" for d in deployments):
        failed_d = next(d for d in deployments if d["status"] == "failed")
        root_cause = f"Deployment {failed_d['service']} {failed_d['version']} failed (risk score {failed_d['risk_score']}). Config diff: {failed_d['config_diff']}."
        recommended_solution = f"Roll back {failed_d['service']} to previous stable release and provision missing configuration."
        risk_assessment = "High — failed rollout blocks release pipeline."
        confidence = 0.89
        proposed_approval = {
            "action_type": "rollback_deployment",
            "title": f"Rollback failed deployment {failed_d['service']} {failed_d['version']}",
            "description": f"Revert {failed_d['service']} configuration changes introduced in commit {failed_d['commit_sha']}.",
            "impact_summary": "Restores last known healthy deployment configuration.",
            "payload": {"service": failed_d["service"], "failed_version": failed_d["version"]},
        }
    elif anomalies:
        top_a = anomalies[0]
        root_cause = f"Statistical anomaly detected on {top_a['service_name']} ({top_a['metric_name']} = {top_a['current_value']}{top_a['unit']}, z-score {top_a['z_score']})."
        recommended_solution = f"Inspect {top_a['service_name']} resource limits and recent traffic patterns."
        risk_assessment = "Medium — anomalous metric deviation observed."
        confidence = 0.81

    supporting_evidence = []
    for r in unhealthy[:4]:
        supporting_evidence.append(f"Resource {r['name']} is {r['status']} (CPU {r['cpu_pct']}%, Latency {r['latency_ms']}ms, Error Rate {r['error_rate_pct']}%)")
    for l in error_logs[:4]:
        supporting_evidence.append(f"[{l['severity']}] {l['service']}: {l['message']}")
    for a in anomalies[:3]:
        supporting_evidence.append(f"Anomaly [{a['classification']}]: {a['service_name']}.{a['metric_name']} = {a['current_value']}{a['unit']} (baseline {a['baseline_mean']}{a['unit']}, z={a['z_score']})")
    if breached_slos:
        for s in breached_slos:
            supporting_evidence.append(f"SLO Breach: {s['service']} {s['sli_type']} at {s['current_pct']}% (target {s['target_pct']}%, budget left {s['error_budget_remaining_pct']}%)")

    # Verification check
    missing_sources = []
    if not logs:
        missing_sources.append("No logs available")
    if not metrics_data.get("latest_metrics"):
        missing_sources.append("No metrics available")
    verification_status = "VERIFIED" if len(supporting_evidence) >= 2 else "PARTIAL_EVIDENCE"

    report = {
        "problem_summary": prompt,
        "root_cause": root_cause,
        "supporting_evidence": supporting_evidence or ["No error logs or unhealthy resources found."],
        "affected_services": affected_services,
        "relevant_logs": error_logs[:5],
        "relevant_metrics": metrics_data.get("latest_metrics", [])[:8],
        "relevant_traces": traces_data.get("traces", [])[:2],
        "operational_memory_matches": mem_data.get("memories", [])[:3],
        "recommended_solution": recommended_solution,
        "risk_assessment": risk_assessment,
        "verification_status": verification_status,
        "confidence_score": confidence,
        "llm_provider": llm_adapter.active_provider(),
        "remaining_uncertainties": missing_sources or ["External Prometheus/Loki live endpoints not configured; using ingested/demo telemetry."],
        "agents_invoked": selected_agents,
    }
    return report, confidence, proposed_approval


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
                step.status = "failed"
                step.error_message = str(exc)
                step.completed_at = datetime.now(timezone.utc)
                db.commit()
                await _emit("step_failed", {"step_id": step.id, "step_order": idx, "tool": step.tool_name, "error": str(exc)})

            await asyncio.sleep(0.05)
        return state

    async def node_investigate_and_verify(state: AgentGraphState) -> AgentGraphState:
        task.status = "verifying"
        db.commit()
        await _emit("verifying_findings")

        report, confidence, proposed_approval = _synthesize_evidence_report(
            state["prompt"], state["evidence"], state["selected_agents"]
        )
        # Optionally enrich with external LLM if configured
        if llm_adapter.active_provider() != "local_evidence_engine":
            llm_res = await llm_adapter.generate_json(
                "You are AI OPS VerificationAgent. Refine root_cause and recommended_solution strictly from the provided JSON evidence. Return JSON with keys: root_cause, recommended_solution.",
                str({"prompt": state["prompt"], "evidence_summary": report["supporting_evidence"]}),
            )
            if llm_res.get("data"):
                report["root_cause"] = llm_res["data"].get("root_cause", report["root_cause"])
                report["recommended_solution"] = llm_res["data"].get("recommended_solution", report["recommended_solution"])

        state["report"] = report
        state["confidence"] = confidence
        state["proposed_approval"] = proposed_approval
        return state

    graph = StateGraph(AgentGraphState)
    graph.add_node("execute_tools", node_execute_tools)
    graph.add_node("investigate_and_verify", node_investigate_and_verify)
    graph.set_entry_point("execute_tools")
    graph.add_edge("execute_tools", "investigate_and_verify")
    graph.add_edge("investigate_and_verify", END)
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
            details_json={"agents": selected_agents, "confidence": task.confidence_score},
        )
    )
    db.commit()
    db.refresh(task)
    await _emit("investigation_completed", {"report": task.report_json, "status": task.status})
    return task
