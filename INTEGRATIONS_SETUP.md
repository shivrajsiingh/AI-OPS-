# AI OPS — Local Infrastructure & Integrations Setup

## Service Ports & Network (`ai-ops-net`)

| Service | Container / Process | Port | Purpose |
|---|---|---|---|
| **AI OPS Frontend** | `frontend` | `3000` | Next.js App Router UI |
| **AI OPS Backend** | `backend` | `8000` (local dev: `8010`) | FastAPI REST, WebSocket, `/metrics`, `/api/v1/otel/*` |
| **PostgreSQL** | `postgres` | `5432` | Primary database (`pgdata` volume) |
| **Redis** | `redis` | `6379` | Cache & background job broker |
| **Prometheus** | `prometheus` | `9090` | Metrics scraping (`infra/prometheus/prometheus.yml`) |
| **Grafana Loki** | `loki` | `3100` | Log aggregation (`infra/loki/loki-config.yml`) |
| **OTel Collector** | `otel-collector` | `4317` (gRPC), `4318` (HTTP), `8889` (Prom) | OpenTelemetry pipeline (`infra/otel/otel-collector-config.yml`) |

## Docker Desktop Prerequisite (Windows)

Prometheus, Grafana Loki, the OpenTelemetry Collector, and the Docker Engine adapter require Docker Desktop / Docker Engine.
To install on Windows:
1. Download **Docker Desktop for Windows** from `https://www.docker.com/products/docker-desktop/` (or run `winget install Docker.DockerDesktop` in an Administrator terminal).
2. Enable WSL 2 backend when prompted and restart if required.
3. Start Docker Desktop, then run:
   ```bash
   cp .env.example .env
   docker compose up --build -d
   ```

## Integration Verification Matrix

1. **GitHub**: Configure `owner/repo` (e.g., `fastapi/fastapi`) in Integrations Center or `GITHUB_REPO` + optional `GITHUB_TOKEN` (read-only `repo:status` / `public_repo`).
2. **OSV**: Public `https://api.osv.dev/v1` — works immediately without Docker or API keys.
3. **OpenTelemetry**: AI OPS exposes `/api/v1/otel/v1/traces`, `/api/v1/otel/v1/logs`, and `/api/v1/otel/v1/metrics` directly, plus `otel-collector` in Docker Compose.
4. **Prometheus**: Configured via `infra/prometheus/prometheus.yml` scraping `backend:8000/metrics` and `otel-collector:8889`.
5. **Grafana Loki**: Configured via `infra/loki/loki-config.yml` receiving OTLP logs from `otel-collector`.
6. **Docker Engine**: Uses read-only `docker ps` inspection; never exposes the Docker socket publicly or allows unrestricted container management.
