"""Real GitHub REST API integration adapter."""

from typing import Any
import httpx

from app.core.logging import redact_secrets
from app.integrations.base import BaseIntegrationAdapter


class GitHubAdapter(BaseIntegrationAdapter):
    provider = "github"
    display_name = "GitHub"
    base_url = "https://api.github.com"

    def _headers(self, token: str = "") -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "AI-OPS-Platform/1.0",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        repo = (config.get("repo") or "").strip()
        token = (config.get("token") or "").strip()
        if not repo and not token:
            return {
                "connected": False,
                "status": "not_configured",
                "message": "Provide a GitHub repository (owner/repo) or personal access token.",
                "details": {},
            }
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                if repo:
                    resp = await client.get(
                        f"{self.base_url}/repos/{repo}",
                        headers=self._headers(token),
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        return {
                            "connected": True,
                            "status": "connected",
                            "message": f"Connected to GitHub repository {data.get('full_name')}",
                            "details": {
                                "full_name": data.get("full_name"),
                                "default_branch": data.get("default_branch"),
                                "visibility": data.get("visibility"),
                                "open_issues": data.get("open_issues_count"),
                            },
                        }
                    return {
                        "connected": False,
                        "status": "error",
                        "message": f"GitHub API returned HTTP {resp.status_code}",
                        "details": {"error": redact_secrets(resp.text[:300])},
                    }
                else:
                    resp = await client.get(
                        f"{self.base_url}/user", headers=self._headers(token)
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        return {
                            "connected": True,
                            "status": "connected",
                            "message": f"Authenticated as GitHub user {data.get('login')}",
                            "details": {"login": data.get("login")},
                        }
                    return {
                        "connected": False,
                        "status": "error",
                        "message": f"GitHub authentication failed (HTTP {resp.status_code})",
                        "details": {},
                    }
        except httpx.TimeoutException:
            return {
                "connected": False,
                "status": "error",
                "message": "GitHub API request timed out",
                "details": {},
            }
        except Exception as exc:
            return {
                "connected": False,
                "status": "error",
                "message": redact_secrets(str(exc)),
                "details": {},
            }

    async def fetch_recent_commits(
        self, repo: str, token: str = "", limit: int = 5
    ) -> dict[str, Any]:
        if not repo:
            return {"ok": False, "error": "Repository not configured", "commits": []}
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(
                    f"{self.base_url}/repos/{repo}/commits",
                    params={"per_page": limit},
                    headers=self._headers(token),
                )
                if resp.status_code != 200:
                    return {
                        "ok": False,
                        "error": f"GitHub HTTP {resp.status_code}",
                        "commits": [],
                    }
                commits = [
                    {
                        "sha": c.get("sha", "")[:7],
                        "message": (c.get("commit", {}).get("message") or "").split("\n")[0],
                        "author": c.get("commit", {}).get("author", {}).get("name", "unknown"),
                        "date": c.get("commit", {}).get("author", {}).get("date", ""),
                    }
                    for c in resp.json()
                ]
                return {"ok": True, "commits": commits}
        except Exception as exc:
            return {"ok": False, "error": redact_secrets(str(exc)), "commits": []}
