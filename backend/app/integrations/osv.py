"""Real OSV (Open Source Vulnerabilities) API integration adapter."""

from typing import Any
import httpx

from app.integrations.base import BaseIntegrationAdapter


class OSVAdapter(BaseIntegrationAdapter):
    provider = "osv"
    display_name = "OSV Vulnerability Scanner"
    api_url = "https://api.osv.dev/v1"

    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    f"{self.api_url}/query",
                    json={"package": {"name": "urllib3", "ecosystem": "PyPI"}, "version": "1.26.5"},
                )
                if resp.status_code == 200:
                    vulns = resp.json().get("vulns", [])
                    return {
                        "connected": True,
                        "status": "connected",
                        "message": f"Connected to OSV API (verified probe returned {len(vulns)} advisories)",
                        "details": {"endpoint": self.api_url},
                    }
                return {
                    "connected": False,
                    "status": "error",
                    "message": f"OSV API returned HTTP {resp.status_code}",
                    "details": {},
                }
        except Exception as exc:
            return {
                "connected": False,
                "status": "error",
                "message": f"OSV API unreachable: {exc}",
                "details": {},
            }

    async def scan_packages(self, packages: list[dict[str, str]]) -> dict[str, Any]:
        """Query OSV batch endpoint for a list of {name, version, ecosystem}."""
        if not packages:
            return {"ok": True, "findings": [], "source": "osv"}
        queries = [
            {
                "package": {"name": p["name"], "ecosystem": p.get("ecosystem", "PyPI")},
                "version": p["version"],
            }
            for p in packages
        ]
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    f"{self.api_url}/querybatch",
                    json={"queries": queries},
                )
                if resp.status_code != 200:
                    return {
                        "ok": False,
                        "error": f"OSV API HTTP {resp.status_code}",
                        "findings": [],
                    }
                results = resp.json().get("results", [])
                findings = []
                for pkg, res in zip(packages, results):
                    vulns = res.get("vulns", [])
                    for v in vulns[:3]:
                        findings.append(
                            {
                                "package": pkg["name"],
                                "version": pkg["version"],
                                "ecosystem": pkg.get("ecosystem", "PyPI"),
                                "id": v.get("id", ""),
                                "summary": v.get("summary") or "Vulnerability reported in OSV",
                            }
                        )
                return {"ok": True, "findings": findings, "source": "osv_live"}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "findings": []}
