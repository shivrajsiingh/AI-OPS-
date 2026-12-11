"""Integration adapter registry."""

from app.integrations.base import BaseIntegrationAdapter
from app.integrations.docker_adapter import DockerAdapter
from app.integrations.github import GitHubAdapter
from app.integrations.loki import LokiAdapter
from app.integrations.osv import OSVAdapter
from app.integrations.prometheus import PrometheusAdapter


class OpenTelemetryAdapter(BaseIntegrationAdapter):
    provider = "opentelemetry"
    display_name = "OpenTelemetry Collector"

    async def test_connection(self, config: dict) -> dict:
        return {
            "connected": True,
            "status": "connected",
            "message": "OTLP/HTTP ingestion endpoint active at /api/v1/otel/v1/traces",
            "details": {"endpoint": "/api/v1/otel/v1/traces"},
        }


ADAPTERS: dict[str, BaseIntegrationAdapter] = {
    "github": GitHubAdapter(),
    "osv": OSVAdapter(),
    "prometheus": PrometheusAdapter(),
    "loki": LokiAdapter(),
    "docker": DockerAdapter(),
    "opentelemetry": OpenTelemetryAdapter(),
}


def get_adapter(provider: str) -> BaseIntegrationAdapter | None:
    return ADAPTERS.get(provider)
