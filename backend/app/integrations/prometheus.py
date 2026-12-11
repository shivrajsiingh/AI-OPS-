"""Real Prometheus HTTP API integration adapter."""

from typing import Any
import httpx

from app.integrations.base import BaseIntegrationAdapter


class PrometheusAdapter(BaseIntegrationAdapter):
    provider = "prometheus"
    display_name = "Prometheus"

    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        url = (config.get("url") or "").strip().rstrip("/")
        if not url:
            return {
                "connected": False,
                "status": "not_configured",
                "message": "Prometheus URL not configured.",
                "details": {},
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(f"{url}/-/ready")
                if resp.status_code == 200:
                    return {
                        "connected": True,
                        "status": "connected",
                        "message": f"Prometheus ready at {url}",
                        "details": {"url": url},
                    }
                return {
                    "connected": False,
                    "status": "error",
                    "message": f"Prometheus returned HTTP {resp.status_code}",
                    "details": {},
                }
        except Exception as exc:
            return {
                "connected": False,
                "status": "error",
                "message": f"Failed to reach Prometheus: {exc}",
                "details": {},
            }

    async def query(self, url: str, promql: str) -> dict[str, Any]:
        if not url:
            return {"ok": False, "error": "Prometheus NOT CONFIGURED", "data": []}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"{url.rstrip('/')}/api/v1/query", params={"query": promql}
                )
                if resp.status_code == 200:
                    return {"ok": True, "data": resp.json().get("data", {})}
                return {"ok": False, "error": f"Prometheus HTTP {resp.status_code}", "data": []}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "data": []}
