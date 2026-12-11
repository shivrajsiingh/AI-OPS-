"""Real Grafana Loki HTTP API integration adapter."""

from typing import Any
import httpx

from app.integrations.base import BaseIntegrationAdapter


class LokiAdapter(BaseIntegrationAdapter):
    provider = "loki"
    display_name = "Grafana Loki"

    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        url = (config.get("url") or "").strip().rstrip("/")
        if not url:
            return {
                "connected": False,
                "status": "not_configured",
                "message": "Grafana Loki URL not configured.",
                "details": {},
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(f"{url}/ready")
                if resp.status_code == 200:
                    return {
                        "connected": True,
                        "status": "connected",
                        "message": f"Grafana Loki ready at {url}",
                        "details": {"url": url},
                    }
                return {
                    "connected": False,
                    "status": "error",
                    "message": f"Loki returned HTTP {resp.status_code}",
                    "details": {},
                }
        except Exception as exc:
            return {
                "connected": False,
                "status": "error",
                "message": f"Failed to reach Loki: {exc}",
                "details": {},
            }

    async def query_range(self, url: str, logql: str, limit: int = 50) -> dict[str, Any]:
        if not url:
            return {"ok": False, "error": "Loki NOT CONFIGURED", "streams": []}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"{url.rstrip('/')}/loki/api/v1/query_range",
                    params={"query": logql, "limit": limit},
                )
                if resp.status_code == 200:
                    return {"ok": True, "streams": resp.json().get("data", {}).get("result", [])}
                return {"ok": False, "error": f"Loki HTTP {resp.status_code}", "streams": []}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "streams": []}
