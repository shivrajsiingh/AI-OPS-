"""Comprehensive backend API, tenant isolation, approval workflow, and agent evaluation tests."""

import time
import pytest
from fastapi.testclient import TestClient

from app.core.logging import redact_secrets
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "AI OPS"


def test_secret_redaction():
    sample = "token=ghp_1234567890abcdefghij1234567890 key=sk-proj-abcdefghijklmnopqrstuvwxyz123456"
    redacted = redact_secrets(sample)
    assert "ghp_" not in redacted
    assert "sk-proj-" not in redacted
    assert "[REDACTED_SECRET]" in redacted


def test_register_login_and_tenant_isolation(client: TestClient):
    ts = int(time.time() * 1000)
    r1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"alice_{ts}@test-aiops.io",
            "full_name": "Alice Engineer",
            "password": "StrongPassword123!",
            "organization_name": f"Alice Org {ts}",
        },
    )
    assert r1.status_code == 201
    alice_token = r1.json()["access_token"]
    alice_org_id = r1.json()["organizations"][0]["id"]

    r2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"bob_{ts}@test-aiops.io",
            "full_name": "Bob Engineer",
            "password": "StrongPassword123!",
            "organization_name": f"Bob Org {ts}",
        },
    )
    assert r2.status_code == 201
    bob_token = r2.json()["access_token"]

    # Bob must not access Alice's org
    forbidden = client.get(
        f"/api/v1/orgs/{alice_org_id}/projects",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert forbidden.status_code == 403

    # Alice can create a project in her org
    proj_res = client.post(
        f"/api/v1/orgs/{alice_org_id}/projects",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"name": "billing-api", "environment": "production"},
    )
    assert proj_res.status_code == 201
    assert proj_res.json()["slug"] == "billing-api"

    # Invalid login fails
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": f"alice_{ts}@test-aiops.io", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401


def test_demo_mode_chaos_and_agent_evaluation(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    projects = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()
    project_id = projects[0]["id"]

    # Reset demo
    reset_res = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset",
        headers=headers,
    )
    assert reset_res.status_code == 200

    # Healthy Baseline ("none") must report HEALTHY and 0 active incidents
    none_res = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/chaos",
        headers=headers,
        json={"scenario": "none"},
    )
    assert none_res.status_code == 200
    ov_none = client.get(f"/api/v1/orgs/{org_id}/projects/{project_id}/overview", headers=headers).json()
    assert ov_none["overall_status"] == "HEALTHY"
    assert ov_none["kpis"]["active_incidents"] == 0
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)

    # 5 Repeatable Agent Evaluation Tasks
    eval_scenarios = [
        ("none", None),
        ("high_latency", "Investigate why checkout-service is experiencing high latency."),
        ("failed_deployment", "Investigate the recent failed deployment and config diff."),
        ("db_connection_failure", "Investigate database connection failures on postgres-primary."),
        ("dependency_vulnerability", "Scan dependencies for critical security vulnerabilities via OSV."),
        ("service_unavailable", "Investigate why payment-worker service is unavailable."),
    ]

    completed_count = 0
    total_tools = 0
    succeeded_tools = 0
    t_start = time.time()

    for chaos_name, prompt in eval_scenarios:
        if prompt is None:
            continue
        if chaos_name != "high_latency":
            c_res = client.post(
                f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/chaos",
                headers=headers,
                json={"scenario": chaos_name},
            )
            assert c_res.status_code == 200

        inv = client.post(
            f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
            headers=headers,
            json={"prompt": prompt},
        )
        assert inv.status_code == 201
        task = inv.json()
        assert task["status"] in ("completed", "awaiting_approval")
        assert len(task["steps"]) >= 3
        assert task["report_json"]["root_cause"]
        assert task["report_json"]["verification_status"] in ("VERIFIED", "PARTIAL_EVIDENCE")
        completed_count += 1
        for st in task["steps"]:
            total_tools += 1
            if st["status"] == "completed":
                succeeded_tools += 1

    elapsed = round(time.time() - t_start, 2)
    assert completed_count == 5
    assert succeeded_tools == total_tools
    print(
        f"\n[AGENT EVAL] tasks={completed_count}/5, tool_success={succeeded_tools}/{total_tools}, elapsed={elapsed}s"
    )

    # Reset to high_latency and test Approval Workflow
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)
    inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate why checkout-service is experiencing high latency."},
    )
    assert inv.json()["status"] == "awaiting_approval"

    approvals = client.get(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/approvals", headers=headers
    ).json()
    pending = [a for a in approvals if a["status"] == "pending"]
    assert len(pending) >= 1

    dec = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/approvals/{pending[0]['id']}/decision",
        headers=headers,
        json={"decision": "approve", "comment": "Approved in pytest"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "executed"
    assert dec.json()["execution_result_json"]["executed"] is True

    # Audit log check
    audits = client.get(f"/api/v1/orgs/{org_id}/audit-logs", headers=headers).json()
    assert any(a["action"] == "remediation.approve" for a in audits)

    # Operational memory CRUD
    mem_create = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/memory",
        headers=headers,
        json={"title": "Test Pattern", "content": "Test content", "tags": ["test"]},
    )
    assert mem_create.status_code == 201
    mem_id = mem_create.json()["id"]
    mem_del = client.delete(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/memory/{mem_id}", headers=headers
    )
    assert mem_del.status_code == 204
