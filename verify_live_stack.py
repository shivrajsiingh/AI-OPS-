"""Phase 5 & 6 Live Verification against Dockerized AI OPS + Postgres + Redis + Prometheus + Loki + OTel Collector."""

import asyncio
import time
import httpx
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))
from app.integrations.docker_adapter import DockerAdapter  # noqa: E402

API = "http://127.0.0.1:8010/api/v1"
PROM = "http://127.0.0.1:9090"
LOKI = "http://127.0.0.1:3100"
OTEL_HTTP = "http://127.0.0.1:4318"


async def main():
    async with httpx.AsyncClient(timeout=20.0) as client:
        # Hit /metrics so Prometheus has ai_ops_health_checks_total
        m_resp = await client.get("http://127.0.0.1:8010/metrics")
        assert m_resp.status_code == 200
        print("[1] Backend /metrics (PostgreSQL-backed):", m_resp.status_code)

        # Register fresh user in Dockerized Postgres backend
        ts = int(time.time() * 1000)
        reg = await client.post(
            f"{API}/auth/register",
            json={
                "email": f"live_docker_{ts}@aiops.io",
                "full_name": "Live Docker Auditor",
                "password": "StrongPassword123!",
                "organization_name": f"Live Stack Org {ts}",
            },
        )
        assert reg.status_code == 201, reg.text
        token = reg.json()["access_token"]
        org_id = reg.json()["organizations"][0]["id"]
        headers = {"Authorization": f"Bearer {token}"}

        # Personal workspace starts empty
        assert (await client.get(f"{API}/orgs/{org_id}/projects", headers=headers)).json() == []

        proj = await client.post(
            f"{API}/orgs/{org_id}/projects",
            headers=headers,
            json={"name": "prod-observability", "environment": "production"},
        )
        assert proj.status_code == 201
        project_id = proj.json()["id"]

        # Connect Prometheus (internal docker network URL)
        prom_conn = await client.post(
            f"{API}/orgs/{org_id}/projects/{project_id}/integrations/connect",
            headers=headers,
            json={"provider": "prometheus", "config": {"url": "http://prometheus:9090"}, "permissions": ["read"]},
        )
        assert prom_conn.status_code == 200
        assert prom_conn.json()["status"] == "connected", prom_conn.json()
        print("[2] Prometheus connected in AI OPS:", prom_conn.json()["status"])

        # Wait briefly for Prometheus first scrape, then run live PromQL
        await asyncio.sleep(2)
        prom_q = await client.get(f"{PROM}/api/v1/query", params={"query": "up"})
        assert prom_q.status_code == 200
        prom_results = prom_q.json()["data"]["result"]
        print("[3] Live PromQL 'up' targets:", [(r["metric"].get("job"), r["value"][1]) for r in prom_results])
        assert len(prom_results) >= 1

        # Connect Loki (internal docker network URL)
        loki_conn = await client.post(
            f"{API}/orgs/{org_id}/projects/{project_id}/integrations/connect",
            headers=headers,
            json={"provider": "loki", "config": {"url": "http://loki:3100"}, "permissions": ["read"]},
        )
        assert loki_conn.status_code == 200
        assert loki_conn.json()["status"] == "connected", loki_conn.json()
        print("[4] Loki connected in AI OPS:", loki_conn.json()["status"])

        # Send real OTLP/HTTP log to OTel Collector -> Loki
        now_ns = str(int(time.time() * 1e9))
        otlp_log_payload = {
            "resourceLogs": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": "ai-ops-live-audit"}}
                        ]
                    },
                    "scopeLogs": [
                        {
                            "logRecords": [
                                {
                                    "timeUnixNano": now_ns,
                                    "severityText": "ERROR",
                                    "body": {"stringValue": f"LIVE_OTEL_AUDIT_LOG_{ts}: payment gateway timeout"},
                                }
                            ]
                        }
                    ],
                }
            ]
        }
        otel_col_res = await client.post(f"{OTEL_HTTP}/v1/logs", json=otlp_log_payload)
        assert otel_col_res.status_code == 200, otel_col_res.text
        print("[5] OTel Collector /v1/logs HTTP 200")

        # Wait for OTel Collector batch export to Loki (batch timeout 5s)
        await asyncio.sleep(6)
        loki_q = await client.get(
            f"{LOKI}/loki/api/v1/query_range",
            params={"query": '{service_name="ai-ops-live-audit"}', "limit": 10},
        )
        assert loki_q.status_code == 200, loki_q.text
        loki_streams = loki_q.json().get("data", {}).get("result", [])
        print("[6] Live LogQL result streams:", len(loki_streams))
        assert len(loki_streams) >= 1, f"Expected Loki logs, got: {loki_q.json()}"

        # GitHub connect + commits + invalid repo
        gh_ok = await client.post(
            f"{API}/orgs/{org_id}/projects/{project_id}/integrations/connect",
            headers=headers,
            json={"provider": "github", "config": {"repo": "fastapi/fastapi"}, "permissions": ["read"]},
        )
        assert gh_ok.json()["status"] == "connected"
        commits = (await client.get(f"{API}/orgs/{org_id}/projects/{project_id}/integrations/github/commits", headers=headers)).json()
        assert commits["ok"] and len(commits["commits"]) > 0
        print("[7] GitHub commits retrieved:", len(commits["commits"]), "latest:", commits["commits"][0]["sha"])

        # OSV live scan
        osv = (await client.post(f"{API}/orgs/{org_id}/projects/{project_id}/security/scan", headers=headers)).json()
        assert osv["ok"] and osv["source"] == "osv_live" and len(osv["findings"]) > 0
        print("[8] OSV live advisories:", len(osv["findings"]))

        # Docker Engine read-only adapter
        docker_res = await DockerAdapter().test_connection({})
        assert docker_res["connected"] is True and docker_res["details"]["container_count"] >= 7
        print("[9] DockerAdapter read-only:", docker_res["message"])

        # Ingest OTel trace/log/metric into AI OPS and run AI Agent Investigation
        await client.post(f"{API}/otel/v1/traces", headers=headers, json={
            "org_id": org_id, "project_id": project_id, "trace_id": "tr-docker-1",
            "root_service": "ai-ops-live-audit", "operation_name": "POST /pay", "duration_ms": 910.0, "status_code": 504,
            "spans": [{"service": "ai-ops-live-audit", "operation": "gateway_call", "duration_ms": 890.0}],
        })
        await client.post(f"{API}/otel/v1/logs", headers=headers, json={
            "org_id": org_id, "project_id": project_id, "service_name": "ai-ops-live-audit",
            "severity": "ERROR", "message": "Gateway timeout calling upstream PSP (910ms)", "trace_id": "tr-docker-1",
        })
        await client.post(f"{API}/otel/v1/metrics", headers=headers, json={
            "org_id": org_id, "project_id": project_id, "service_name": "ai-ops-live-audit",
            "metric_name": "latency_p95_ms", "value": 910.0, "unit": "ms",
        })

        inv = await client.post(
            f"{API}/orgs/{org_id}/projects/{project_id}/agents/investigate",
            headers=headers,
            json={"prompt": "Investigate high latency and 504 errors on ai-ops-live-audit"},
        )
        assert inv.status_code == 201, inv.text
        task = inv.json()
        assert task["is_demo"] is False
        assert "ai-ops-live-audit" in task["report_json"]["affected_services"]
        print("[10] AI OPS Agent Investigation on real OTel evidence:", task["status"], "agents:", task["selected_agents_json"])


if __name__ == "__main__":
    asyncio.run(main())
