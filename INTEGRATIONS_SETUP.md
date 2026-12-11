# AI OPS — Local Infrastructure & Integrations Setup

## Service Ports & Network (`ai-ops-net`)

| Service | Container | Port | Status | Purpose |
|---|---|---|---|---|
| **AI OPS Frontend** | `ai-ops-frontend-1` | `3000` | Up | Next.js App Router UI |
| **AI OPS Backend** | `ai-ops-backend-1` | `8010->8000` | Up (healthy) | FastAPI REST, WebSocket, `/metrics`, `/api/v1/otel/*` |
| **PostgreSQL 16** | `ai-ops-postgres-1` | `5432` | Up (healthy) | Primary database (`pgdata` volume) |
| **Redis 7** | `ai-ops-redis-1` | `6379` | Up (healthy) | Cache & background job broker |
| **Prometheus** | `ai-ops-prometheus-1` | `9090` | Up (healthy) | Metrics scraping (`infra/prometheus/prometheus.yml`, `promdata` volume) |
| **Grafana Loki** | `ai-ops-loki-1` | `3100` | Up (healthy) | Log aggregation (`infra/loki/loki-config.yml`, `lokidata` volume) |
| **OTel Collector** | `ai-ops-otel-collector-1` | `4317`, `4318`, `8889` | Up | OpenTelemetry pipeline (`infra/otel/otel-collector-config.yml`) |

## Verified Integration Status

1. **GitHub** (`REAL AND VERIFIED`): Connects to `api.github.com`, retrieves repository metadata and commits (`fastapi/fastapi`), handles 404 errors, and masks tokens as `***REDACTED***`.
2. **OSV** (`REAL AND VERIFIED`): Live `https://api.osv.dev/v1/querybatch` dependency vulnerability scanning returning real `GHSA-*` advisories.
3. **OpenTelemetry** (`REAL AND VERIFIED`): OTLP/HTTP Collector (`4318`) + AI OPS endpoints (`/api/v1/otel/v1/traces`, `/logs`, `/metrics`) ingesting real traces, logs, and metrics.
4. **Prometheus** (`REAL AND VERIFIED`): Scraping `ai-ops-backend:8000/metrics`, `otel-collector:8889`, and `prometheus:9090`; live PromQL `up` verified all 3 targets (`1`).
5. **Grafana Loki** (`REAL AND VERIFIED`): Receiving OTLP logs from `otel-collector` (`http://loki:3100/otlp`); live LogQL `{service_name="ai-ops-live-audit"}` verified.
6. **Docker Engine** (`REAL AND VERIFIED` on host): Read-only `docker ps` inspection via `DockerAdapter` (`7 running containers`). Note: inside the containerized `backend` service, the Docker socket is intentionally **not** mounted to avoid exposing Docker Engine; `DockerAdapter` is verified directly from the host.

## Startup Command

```powershell
$env:PATH = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;" + $env:PATH
docker compose config --quiet
docker compose up --build -d
```
