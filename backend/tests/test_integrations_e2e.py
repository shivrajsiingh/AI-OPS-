"""Independent verification tests for all 6 AI OPS integrations."""

import time
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_all_six_integrations_and_otel_investigation(client: TestClient):
    ts = int(time.time() * 1000)
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"int_audit_{ts}@aiops.io",
            "full_name": "Integration Auditor",
            "password": "StrongPassword123!",
            "organization_name": f"Integration Org {ts}",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    org_id = reg.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = client.post(
        f"/api/v1/orgs/{org_id}/projects",
        headers=headers,
        json={"name": "live-telemetry-app", "environment": "production"},
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    # 1. GITHUB: Connect real public repo and fetch real commits
    gh_bad = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "github", "config": {"repo": "nonexistent-owner-xyz/nonexistent-repo-xyz"}, "permissions": ["read"]},
    )
    assert gh_bad.status_code == 200
    assert gh_bad.json()["status"] == "error"

    # Verify token redaction even when GitHub rejects an invalid token
    gh_bad_tok = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "github", "config": {"repo": "fastapi/fastapi", "token": "ghp_secret_must_be_redacted_123456"}, "permissions": ["read"]},
    )
    assert gh_bad_tok.status_code == 200
    assert gh_bad_tok.json()["config_json"]["token"] == "***REDACTED***"

    gh_ok = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "github", "config": {"repo": "fastapi/fastapi"}, "permissions": ["read"]},
    )
    assert gh_ok.status_code == 200
    assert gh_ok.json()["status"] == "connected"

    commits = client.get(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/github/commits",
        headers=headers,
    )
    assert commits.status_code == 200
    assert commits.json()["ok"] is True
    assert len(commits.json()["commits"]) > 0

    # 2. OSV: Live vulnerability scan
    osv_scan = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/security/scan",
        headers=headers,
    )
    assert osv_scan.status_code == 200
    assert osv_scan.json()["ok"] is True
    assert osv_scan.json()["source"] == "osv_live"
    assert len(osv_scan.json()["findings"]) > 0

    # 3. PROMETHEUS: /metrics endpoint + honest unconfigured/unreachable check
    prom_metrics = client.get("/metrics")
    assert prom_metrics.status_code == 200
    assert "ai_ops_health_checks_total" in prom_metrics.text

    prom_err = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "prometheus", "config": {"url": "http://127.0.0.1:59991"}},
    )
    assert prom_err.status_code == 200
    assert prom_err.json()["status"] == "error"

    # 4. LOKI: Honest unconfigured/unreachable check
    loki_err = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "loki", "config": {"url": "http://127.0.0.1:59992"}},
    )
    assert loki_err.status_code == 200
    assert loki_err.json()["status"] == "error"

    # 5. DOCKER: Honest host check (not_configured when Docker CLI unavailable)
    docker_res = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/integrations/connect",
        headers=headers,
        json={"provider": "docker", "config": {}},
    )
    assert docker_res.status_code == 200
    assert docker_res.json()["status"] in ("connected", "not_configured")

    # 6. OPENTELEMETRY: Ingest traces, logs, and metrics, verify retrieval + AI OPS investigation
    assert client.post(
        "/api/v1/otel/v1/traces",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "trace_id": "tr-otel-live-99",
            "root_service": "orders-gateway",
            "operation_name": "POST /v1/orders",
            "duration_ms": 842.0,
            "status_code": 500,
            "spans": [{"service": "orders-gateway", "operation": "db_write", "duration_ms": 810.0}],
        },
    ).status_code == 200

    assert client.post(
        "/api/v1/otel/v1/logs",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "service_name": "orders-gateway",
            "severity": "ERROR",
            "message": "Database write timeout after 800ms on orders-gateway",
            "trace_id": "tr-otel-live-99",
        },
    ).status_code == 200

    assert client.post(
        "/api/v1/otel/v1/metrics",
        headers=headers,
        json={
            "org_id": org_id,
            "project_id": project_id,
            "service_name": "orders-gateway",
            "metric_name": "latency_p95_ms",
            "value": 842.0,
            "unit": "ms",
        },
    ).status_code == 200

    obs = client.get(f"/api/v1/orgs/{org_id}/projects/{project_id}/observability", headers=headers).json()
    assert len(obs["logs"]) == 1
    assert len(obs["traces"]) == 1
    assert len(obs["metrics"]) == 1

    # Run AI OPS investigation using the collected OTel evidence
    inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate high latency and 500 errors on orders-gateway"},
    )
    assert inv.status_code == 201
    report = inv.json()["report_json"]
    assert "orders-gateway" in report["affected_services"]
    assert len(report["relevant_logs"]) == 1
