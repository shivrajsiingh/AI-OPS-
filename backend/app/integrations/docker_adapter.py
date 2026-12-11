"""Local Docker Engine inspection adapter."""

import asyncio
import json
from typing import Any

from app.integrations.base import BaseIntegrationAdapter


class DockerAdapter(BaseIntegrationAdapter):
    provider = "docker"
    display_name = "Docker Engine"

    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker",
                "ps",
                "--format",
                "{{json .}}",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5.0)
            if proc.returncode == 0:
                lines = [l for l in stdout.decode().splitlines() if l.strip()]
                containers = [json.loads(l) for l in lines]
                return {
                    "connected": True,
                    "status": "connected",
                    "message": f"Docker Engine accessible ({len(containers)} running containers)",
                    "details": {"container_count": len(containers)},
                }
            return {
                "connected": False,
                "status": "not_configured",
                "message": stderr.decode().strip() or "Docker daemon unavailable",
                "details": {},
            }
        except FileNotFoundError:
            return {
                "connected": False,
                "status": "not_configured",
                "message": "Docker CLI not installed on host",
                "details": {},
            }
        except Exception as exc:
            return {
                "connected": False,
                "status": "error",
                "message": str(exc),
                "details": {},
            }
