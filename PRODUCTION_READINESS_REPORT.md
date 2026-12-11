# AI OPS — Production Readiness Report

| Dimension | Assessment | Notes |
|---|---|---|
| **Security** | **Ready for Controlled Staging** | PBKDF2-SHA256, HS256 JWT, RBAC, tenant isolation, secret redaction, no Docker socket mount. Needs API rate limiting and Next.js patch update before public internet exposure. |
| **Reliability** | **Good** | PostgreSQL savepoint isolation, graceful Gemini fallback to `local_evidence_engine`, all 7 Docker containers healthy. |
| **Scalability** | **Moderate** | Stateless FastAPI + PostgreSQL + Redis. Background tasks currently run inline/async in request lifecycle rather than dedicated Celery workers. |
| **Observability** | **Good** | `/metrics` scraped by Prometheus, OTel Collector → Loki pipeline verified, OTLP/HTTP ingestion persisted in DB. |
| **AI Reliability** | **High** | Live `gemini-3.5-flash-lite` + independent `VerificationAgent` (`VERIFIED`, `PARTIAL_EVIDENCE`, `INSUFFICIENT_EVIDENCE`, `CONTRADICTORY_EVIDENCE`). |
| **Data Correctness** | **Good** | Personal vs Demo strictly isolated; Healthy Baseline (`none`) fixed to resolve demo incidents. One static field remains (`mttd_minutes = 2.4`). |
| **Deployment & Reproducibility** | **Verified Locally** | `docker compose up --build -d` verified with 7 containers (`postgres`, `redis`, `prometheus`, `loki`, `otel-collector`, `backend`, `frontend`). Note: host port `8000` was occupied on this machine, so Compose maps `8010:8000`. |
