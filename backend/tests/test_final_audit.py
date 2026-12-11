"""Independent Final Technical Audit test suite: 10 new agent tasks, edge cases, RBAC, OTel, and failure handling."""

import time
import pytest
from fastapi.testclient import TestClient

from app.agents.llm import LLMAdapter
from app.agents.tools import execute_tool
from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models.user import OrganizationMember, User


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_10_new_agent_tasks(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)

    new_prompts = [
        "Why are checkout confirmation requests returning 504 gateway timeouts?",
        "Analyze CPU and memory utilization across our Kubernetes services.",
        "Check if any recent commits modified database pool or timeout configuration.",
        "Are there any exposed secrets or credential leaks in our config findings?",
        "Which services are burning through their SLO error budgets right now?",
        "Inspect trace tr-8841a to see which downstream operation is slowest.",
        "What operational memory do we have about postgres-primary saturation?",
        "Summarize all open critical and high severity incidents.",
        "Run statistical anomaly detection on our recent telemetry metrics.",
        "Check Redis cache health and latency compared to postgres-primary.",
    ]

    completed = 0
    total_tools = 0
    succeeded_tools = 0
    t0 = time.time()

    for p in new_prompts:
        res = client.post(
            f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
            headers=headers,
            json={"prompt": p},
        )
        assert res.status_code == 201
        body = res.json()
        assert body["status"] in ("completed", "awaiting_approval")
        assert len(body["steps"]) >= 2
        assert body["report_json"]["root_cause"]
        assert body["report_json"]["verification_status"] in ("VERIFIED", "PARTIAL_EVIDENCE")
        completed += 1
        for st in body["steps"]:
            total_tools += 1
            if st["status"] == "completed":
                succeeded_tools += 1

    elapsed = round(time.time() - t0, 2)
    assert completed == 10
    assert succeeded_tools == total_tools
    print(f"\n[AUDIT 10 NEW TASKS] completed={completed}/10, tools={succeeded_tools}/{total_tools}, elapsed={elapsed}s")


def test_unexpected_inputs_and_missing_evidence(client: TestClient):
    # Register fresh user with empty project (zero telemetry)
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"audit_empty_{int(time.time())}@aiops.io",
            "full_name": "Audit Empty",
            "password": "StrongPassword123!",
            "organization_name": "Empty Audit Org",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    org_id = reg.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    # 1. Personal registration starts with 0 projects (empty workspace)
    projects = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()
    assert projects == []

    # Create a personal project (still 0 telemetry/integrations)
    proj = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "personal-api", "environment": "production"},
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    # Readiness check must report ready=False and list missing evidence & unavailable integrations
    readiness = client.get(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/readiness",
        headers=headers,
    )
    assert readiness.status_code == 200
    assert readiness.json()["ready"] is False
    assert "logs" in readiness.json()["missing_evidence"]
    assert "prometheus" in readiness.json()["unavailable_integrations"]

    # 2. Invalid short/empty prompt rejected cleanly (422)
    bad = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "hi"},
    )
    assert bad.status_code == 422

    # 3. Investigation on empty personal project is disabled (400 NO_EVIDENCE_SOURCES)
    blocked_inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate high latency in empty project"},
    )
    assert blocked_inv.status_code == 400
    assert blocked_inv.json()["detail"]["code"] == "NO_EVIDENCE_SOURCES"

    # 4. Anomaly detection with insufficient data
    anom = client.get(f"/api/v1/orgs/{org_id}/projects/{project_id}/anomalies", headers=headers).json()
    assert anom["status"] == "insufficient_data"
    assert anom["data_points_analyzed"] == 0


def test_rbac_and_approval_enforcement(client: TestClient):
    # Owner registers
    ts = int(time.time())
    owner_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"owner_{ts}@aiops.io",
            "full_name": "Owner User",
            "password": "StrongPassword123!",
            "organization_name": f"RBAC Org {ts}",
        },
    )
    assert owner_reg.status_code == 201
    owner_token = owner_reg.json()["access_token"]
    org_id = owner_reg.json()["organizations"][0]["id"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    proj_create = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=owner_headers,
        json={"name": "rbac-service", "environment": "production"},
    )
    assert proj_create.status_code == 201
    project_id = proj_create.json()["id"]

    # Viewer registers and is added as 'viewer' in Owner's org
    viewer_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"viewer_{ts}@aiops.io",
            "full_name": "Viewer User",
            "password": "StrongPassword123!",
            "organization_name": f"Viewer Own Org {ts}",
        },
    )
    assert viewer_reg.status_code == 201
    viewer_token = viewer_reg.json()["access_token"]
    viewer_id = viewer_reg.json()["user"]["id"]
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

    db = SessionLocal()
    try:
        db.add(OrganizationMember(org_id=org_id, user_id=viewer_id, role="viewer"))
        db.commit()
    finally:
        db.close()

    # Viewer can read overview, but MUST get 403 on write/engineer/admin endpoints
    assert client.get(f"/api/v1/orgs/{org_id}/projects/{project_id}/overview", headers=viewer_headers).status_code == 200
    assert client.post(f"/api/v1/orgs/{org_id}/projects", headers=viewer_headers, json={"name": "hack"}).status_code == 403
    assert client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/incidents", headers=viewer_headers, json={"title": "test", "severity": "high"}).status_code == 403
    assert client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect", headers=viewer_headers, json={"provider": "github", "config": {}}).status_code == 403
    assert client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/memory", headers=viewer_headers, json={"title": "Viewer Memory", "content": "Should be forbidden"}).status_code == 403


def test_otel_ingestion_and_secret_redaction(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"otel_{int(time.time())}@aiops.io",
            "full_name": "OTel User",
            "password": "StrongPassword123!",
            "organization_name": "OTel Org",
        },
    )
    token = reg.json()["access_token"]
    org_id = reg.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    proj_create = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "otel-service", "environment": "production"},
    )
    assert proj_create.status_code == 201
    project_id = proj_create.json()["id"]

    tr_res = client.post(
        "/api/v1/otel/v1/traces",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "trace_id": "tr-live-otel-1",
            "root_service": "orders-api",
            "operation_name": "POST /orders",
            "duration_ms": 212.5,
            "status_code": 200,
            "spans": [{"service": "orders-api", "operation": "save", "duration_ms": 180.0}],
        },
    )
    assert tr_res.status_code == 200

    log_res = client.post(
        "/api/v1/otel/v1/logs",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "service_name": "orders-api",
            "severity": "ERROR",
            "message": "Auth failed with token=ghp_1234567890abcdefghij1234567890",
            "trace_id": "tr-live-otel-1",
        },
    )
    assert log_res.status_code == 200

    obs = client.get(f"/api/v1/orgs/{org_id}/projects/{project_id}/observability", headers=headers).json()
    assert len(obs["traces"]) == 1
    assert obs["traces"][0]["trace_id"] == "tr-live-otel-1"
    assert len(obs["logs"]) == 1
    assert "ghp_" not in obs["logs"][0]["message"]
    assert "[REDACTED" in obs["logs"][0]["message"]


@pytest.mark.asyncio
async def test_llm_failure_fallback_and_unknown_tool():
    # Verify invalid Gemini key gracefully falls back without raising
    orig_provider = settings.LLM_PROVIDER
    orig_key = settings.GEMINI_API_KEY
    try:
        settings.LLM_PROVIDER = "gemini"
        settings.GEMINI_API_KEY = "AIzaInvalidKeyForAuditTest1234567890123"
        adapter = LLMAdapter()
        res = await adapter.generate_json("sys", "usr")
        assert res["provider"] == "local_evidence_engine"
        assert res["data"] is None
    finally:
        settings.LLM_PROVIDER = orig_provider
        settings.GEMINI_API_KEY = orig_key

    # Verify unknown tool raises ValueError
    db = SessionLocal()
    try:
        with pytest.raises(ValueError, match="Unknown tool"):
            await execute_tool("nonexistent_tool", db, "org", "proj")
    finally:
        db.close()
