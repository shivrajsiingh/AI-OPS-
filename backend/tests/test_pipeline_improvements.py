"""Regression tests for Phase 1-4 AI OPS investigation pipeline improvements."""

import time
import pytest
from fastapi.testclient import TestClient

from app.agents.orchestrator import _select_agents_and_plan, _synthesize_evidence_report, _verify_report
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_1_degraded_infra_and_2_open_incidents_and_3_memory_and_4_custom_prompt(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)

    # Test 4: Custom API endpoint & DB query prompt selects relevant tools
    custom_prompt = (
        "Identify which API endpoints are consuming the most resources and investigate "
        "whether inefficient database queries are contributing to the problem."
    )
    inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": custom_prompt},
    )
    assert inv.status_code == 201
    task = inv.json()
    tools_run = {s["tool_name"] for s in task["steps"]}
    assert "query_endpoint_metrics" in tools_run
    assert "query_slow_db_queries" in tools_run
    assert "query_infrastructure_topology" in tools_run
    assert "list_open_incidents" in tools_run
    assert "search_operational_memory" in tools_run

    report = task["report_json"]
    # Test 1: Must NOT claim healthy / no critical anomalies
    assert "No critical anomalies" not in report["root_cause"]
    assert "within baseline" not in report["risk_assessment"].lower()
    # Test 2 & 3: Open incidents & operational memory influence reasoning
    assert "list_open_incidents" in report["source_references"] or any("incident" in c.lower() for c in report["contributing_factors"])
    assert any("memory" in c.lower() for c in report["contributing_factors"])
    assert report["verification_status"] == "VERIFIED"
    assert report["confidence_method"] == "deterministic_evidence_coverage_heuristic"


def test_5_missing_endpoint_metrics_and_6_missing_db_query_telemetry(client: TestClient):
    ts = int(time.time() * 1000)
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"pipe_{ts}@aiops.io",
            "full_name": "Pipeline Tester",
            "password": "StrongPassword123!",
            "organization_name": f"Pipeline Org {ts}",
        },
    )
    token = reg.json()["access_token"]
    org_id = reg.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "no-traces-svc", "environment": "production"},
    ).json()["id"]

    # Ingest ONLY a metric (no traces, no DB spans, no logs)
    client.post(
        "/api/v1/otel/v1/metrics",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "service_name": "billing-api",
            "metric_name": "cpu_pct",
            "value": 92.0,
            "unit": "%",
        },
    )

    inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Which API endpoints have high CPU and are slow SQL queries causing it?"},
    )
    assert inv.status_code == 201
    report = inv.json()["report_json"]
    # Test 5 & 8: Unanswered question / missing endpoint metrics cannot be VERIFIED
    assert report["verification_status"] in ("PARTIAL_EVIDENCE", "INSUFFICIENT_EVIDENCE")
    assert report["question_answered"] is False
    # Test 6: Missing DB query telemetry reported honestly
    assert report["db_query_diagnostics"]["status"] == "NOT_AVAILABLE"
    assert any("NOT AVAILABLE" in u for u in report["remaining_uncertainties"])


def test_7_contradictory_evidence_cannot_be_verified():
    # Direct unit test of _verify_report contradiction guard
    fake_report = {
        "root_cause": "No critical anomalies detected in available telemetry.",
        "risk_assessment": "Low — all inspected services are within baseline.",
        "supporting_evidence": ["[Topology] svc-a is degraded"],
        "source_references": ["query_infrastructure_topology", "query_logs"],
        "operational_memory_matches": [],
    }
    fake_evidence = {
        "query_infrastructure_topology": {
            "resource_count": 2,
            "unhealthy_resources": [{"name": "svc-a", "status": "degraded"}],
        },
        "query_logs": {"logs": [{"severity": "ERROR", "service": "svc-a", "message": "timeout"}]},
        "query_metrics": {"latest_metrics": [{"service": "svc-a", "metric": "cpu", "value": 90}]},
    }
    verified, conf = _verify_report("Check svc-a health", fake_evidence, fake_report)
    assert verified["verification_status"] == "CONTRADICTORY_EVIDENCE"
    assert verified["contradiction_detected"] is True
    assert conf < 0.6


def test_9_security_and_10_checkout_latency_and_11_approval_and_12_isolation(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)

    # Test 9: Security investigation
    sec_inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Scan dependencies for critical CVE vulnerabilities"},
    )
    assert sec_inv.status_code == 201
    assert "CVE-2023-45803" in sec_inv.json()["report_json"]["root_cause"]

    # Test 10 & 11: Checkout latency investigation proposes approval without auto-executing
    lat_inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate why checkout-service is experiencing high latency."},
    )
    assert lat_inv.status_code == 201
    assert lat_inv.json()["status"] == "awaiting_approval"
    assert "postgres-primary" in lat_inv.json()["report_json"]["root_cause"]

    # Test 12: Personal workspace remains isolated (0 projects on new registration)
    ts = int(time.time() * 1000)
    pers = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"iso_{ts}@aiops.io",
            "full_name": "Iso User",
            "password": "StrongPassword123!",
            "organization_name": f"Iso Org {ts}",
        },
    )
    p_token = pers.json()["access_token"]
    p_org = pers.json()["organizations"][0]["id"]
    assert client.get(
        f"/api/v1/orgs/{p_org}/projects",
        headers={"Authorization": f"Bearer {p_token}"},
    ).json() == []


def test_distinct_investigations_no_generic_reuse(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)

    # 1. Failed deployment prompt must identify api-gateway v3.4.1 (NOT checkout DB pool)
    dep_prompt = (
        "Investigate the recent failed deployment affecting the project. Retrieve actual deployment history, "
        "repository commits, configuration changes, service health metrics, relevant logs, distributed traces "
        "and related incidents. Identify which deployment or configuration change is associated with the failure."
    )
    dep_inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": dep_prompt},
    )
    assert dep_inv.status_code == 201
    dep_task = dep_inv.json()
    assert "DeploymentAgent" in dep_task["selected_agents_json"]
    dep_report = dep_task["report_json"]
    assert "api-gateway" in dep_report["root_cause"]
    assert "v3.4.1" in dep_report["root_cause"]
    assert dep_report["deployments_evidence"]["deployments"][0]["commit_sha"] != ""
    # GitHub not connected in baseline demo -> PARTIAL_EVIDENCE (not blindly VERIFIED)
    assert dep_report["verification_status"] == "PARTIAL_EVIDENCE"
    assert dep_report["question_answered"] is True

    # 2. Checkout latency prompt still identifies postgres-primary & dynamic replica count (4 * 45 = 180)
    lat_inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate why checkout-service is experiencing high latency and DB pool saturation."},
    )
    assert lat_inv.status_code == 201
    assert "postgres-primary" in lat_inv.json()["report_json"]["root_cause"]
    approvals = client.get(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/approvals", headers=headers
    ).json()
    assert any("4 replicas" in a["impact_summary"] for a in approvals)
