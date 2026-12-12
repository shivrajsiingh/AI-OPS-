# AI OPS — Autonomous AI Operations & Infrastructure Intelligence Platform

**AI OPS** is a full-stack, multi-tenant Autonomous AI Operations Platform designed to help engineering teams monitor, investigate, correlate evidence across, and propose approval-gated remediations for operational problems.

> *"Describe an operational problem. AI OPS investigates the evidence, coordinates tools, identifies the root cause, proposes a solution, and verifies the outcome."*

---

## 1. Project Overview

AI OPS unifies infrastructure topology, observability telemetry (logs, metrics, distributed traces), incident lifecycle management, deployment intelligence, dependency vulnerability scanning, SRE error budgets, and multi-agent AI reasoning into a single command center.

Rather than behaving like a generic chatbot, AI OPS orchestrates specialized **LangGraph** agents backed by **Google Gemini (`gemini-3.5-flash-lite`)** (with an automatic deterministic `local_evidence_engine` fallback) to execute real diagnostic tools, correlate evidence, and pass every report through an independent `VerificationAgent` before proposing human-approved actions.

---

## 2. Problem Statement

Modern engineering teams spend excessive time context-switching between separate tools during incidents—checking logs in one system, metrics and traces in another, deployment history in Git, vulnerability advisories in security scanners, and past postmortems in docs. Unstructured LLM assistants often hallucinate root causes without grounding in telemetry or execute unsafe actions without human oversight.

AI OPS addresses this by providing:
- **Evidence-grounded investigations**: Every agent conclusion cites actual tool outputs collected during the run.
- **Independent verification**: `VerificationAgent` validates claims against evidence (`VERIFIED`, `PARTIAL_EVIDENCE`, `INSUFFICIENT_EVIDENCE`, `CONTRADICTORY_EVIDENCE`) and cannot be overridden by the LLM.
- **Human-in-the-loop safety**: Consequential remediation actions always require explicit RBAC-enforced approval.
- **Honest data boundaries**: Live external APIs, persisted application telemetry, and isolated synthetic `DEMO DATA` are strictly separated and clearly labelled.

---

## 3. Key Features

- **Autonomous Multi-Agent Engine (LangGraph)**: 7-step lifecycle (`UNDERSTAND -> PLAN -> EXECUTE -> INVESTIGATE -> VERIFY -> DELIVER -> APPROVAL`) with 7 specialized agents (`InfrastructureAgent`, `ObservabilityAgent`, `DeploymentAgent`, `SecurityAgent`, `SREAgent`, `IncidentCommanderAgent`, `VerificationAgent`) and 12 diagnostic tools.
- **Command Center & Observability**: KPI overview, Apache ECharts latency/CPU visualizations, OpenTelemetry OTLP/HTTP trace/log/metric ingestion, statistical z-score anomaly detection, and Prometheus/Grafana Loki integration.
- **Infrastructure Digital Twin**: Interactive React Flow service dependency graph with incident overlays, latency edges, and resource inspector.
- **Incident, Deployment & Security Intelligence**: Full incident lifecycle (`OPEN` → `CLOSED`), deployment config diffs and blast-radius impact analysis, GitHub metadata & commit retrieval, live **OSV** (`api.osv.dev`) vulnerability scanning, and automatic secret redaction.
- **SRE Intelligence**: SLI/SLO tracking, error budget burn, and MTTR calculation from real timestamps. *(See [Known Limitations](#13-known-limitations) regarding `mttd_minutes`.)*
- **Operational Memory, Audit Center & Analytics**: Org-isolated operational memory queried by agents, immutable audit trail, and CSV/PDF report exports (`fpdf2`).
- **Approval-Gated Remediation**: Human approval workflow with RBAC (`owner`, `admin`, `engineer`, `viewer`), audit logging, and post-action verification.
- **Judge Demo Mode & Interactive 12-Step Onboarding**: One-click isolated demo workspace (`AetherPay Demo Org` / `aetherpay-prod`), 7 isolated chaos scenarios, and a persistent first-time guided tour exclusive to Demo Mode.

---

## 4. System Architecture

```mermaid
flowchart LR
    User["Engineer / Judge Browser"] --> FE["Next.js 14 Frontend\n(Port 3000)"]
    FE -->|REST API / JWT| BE["FastAPI Backend\n(Host 8010 -> 8000)"]

    subgraph DataLayer["Data & Messaging"]
        PG[("PostgreSQL 16\n(Port 5432)")]
        RD[("Redis 7\n(Port 6379)")]
    end

    subgraph AIEngine["Multi-Agent Engine (LangGraph)"]
        ORCH["Orchestrator\n(7 Specialized Agents)"]
        LLM["Gemini 3.5 Flash-Lite\n(+ local_evidence_engine fallback)"]
        VER["Independent\nVerificationAgent"]
        ORCH --> LLM --> VER
    end

    subgraph ObsStack["Observability Stack (Docker)"]
        OTEL["OTel Collector\n(4317 / 4318 / 8889)"]
        PROM["Prometheus\n(Port 9090)"]
        LOKI["Grafana Loki\n(Port 3100)"]
        OTEL --> LOKI
        PROM -->|scrapes /metrics| BE
        PROM -->|scrapes :8889| OTEL
    end

    subgraph External["External APIs (Read-Only)"]
        GH["GitHub REST API"]
        OSV["OSV API (api.osv.dev)"]
    end

    BE --> PG
    BE --> RD
    BE --> ORCH
    BE --> PROM
    BE --> LOKI
    BE --> GH
    BE --> OSV
```

For deeper architectural details, see [ARCHITECTURE.md](./ARCHITECTURE.md).

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 14 (App Router), TypeScript, Tailwind CSS, TanStack Query, Zustand, Apache ECharts, React Flow, Framer Motion, Lucide Icons |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, `httpx`, `structlog`, `fpdf2` |
| **AI Engine** | LangGraph, `google-genai` SDK (`gemini-3.5-flash-lite`), OpenAI-compatible adapter, deterministic `local_evidence_engine` fallback |
| **Database & Cache** | PostgreSQL 16 (Docker/production), SQLite local fallback (`ai_ops.db`), Redis 7 |
| **Observability** | OpenTelemetry Collector (`0.109.0`), Prometheus (`v2.54.1`), Grafana Loki (`3.2.0`) |
| **Testing** | Pytest, Playwright (headless Chromium) |

---

## 6. Installation and Setup

### Prerequisites
- **Docker Desktop** (recommended for full 7-service stack)
- **Optional**: Google Gemini API key (`GEMINI_API_KEY`) for live AI reasoning *(AI OPS works offline using `local_evidence_engine` if omitted)*
- **Optional (for non-Docker local dev)**: Python 3.11+, Node.js 22+

### Step 1: Configure Environment
```bash
cp .env.example .env
```
Edit `.env` to set your own `JWT_SECRET_KEY` and, optionally, `GEMINI_API_KEY` (never commit `.env`).

### Step 2: Start with Docker Compose
```bash
docker compose up --build -d
```

### Step 3: Open AI OPS
Open **`http://localhost:3000`** in your browser.

### Local Development (Without Docker)
```powershell
# Backend
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010

# Frontend (new terminal)
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8010/api/v1"
npm run build
npx next start -p 3000
```

---

## 7. Docker Deployment Instructions

`docker-compose.yml` launches **7 services** on the isolated `ai-ops-net` bridge network:

| Service | Container | Host Port(s) | Purpose |
|---|---|---|---|
| **Frontend** | `ai-ops-frontend-1` | `3000` | Next.js App Router UI |
| **Backend** | `ai-ops-backend-1` | `8010 -> 8000` | FastAPI REST, OpenAPI (`/docs`), `/metrics`, `/api/v1/otel/*` |
| **PostgreSQL 16** | `ai-ops-postgres-1` | `5432` | Primary database (`pgdata` volume) |
| **Redis 7** | `ai-ops-redis-1` | `6379` | Cache & broker |
| **Prometheus** | `ai-ops-prometheus-1` | `9090` | Metrics scraping (`promdata` volume) |
| **Grafana Loki** | `ai-ops-loki-1` | `3100` | Log aggregation (`lokidata` volume) |
| **OTel Collector** | `ai-ops-otel-collector-1` | `4317`, `4318`, `8889` | OTLP gRPC/HTTP ingestion & metrics exporter |

**Verify running containers:**
```bash
docker compose ps
```
**Troubleshooting:**
- Backend API health check: `http://localhost:8010/api/v1/health`
- Interactive API docs: `http://localhost:8010/docs`
- AI engine status (never exposes API keys): `http://localhost:8010/api/v1/agents/ai-status`
- Host port `8000` is mapped to `8010` (`8010:8000`) to avoid local port conflicts.
- If `GEMINI_API_KEY` is missing or rate-limited, investigations automatically use `local_evidence_engine` and clearly display the active engine in the UI.

See [DEPLOYMENT.md](./DEPLOYMENT.md) and [INTEGRATIONS_SETUP.md](./INTEGRATIONS_SETUP.md) for full details.

---

## 8. Demo Login and First-Time User Guide

1. Open **`http://localhost:3000`**.
2. Click **Launch One-Click Demo Workspace** (logs into the isolated `AetherPay Demo Org` / `aetherpay-prod` workspace as the demo evaluator account).
3. On first login, the **Welcome to AI OPS** screen appears with three options:
   - **Start Guided Tour** — Interactive 12-step tour covering every major section with `Previous`, `Next`, `Skip Step`, `Skip Tour`, keyboard navigation (`←`/`→`/`Esc`), and sidebar spotlighting.
   - **Skip Tour** — Dismisses onboarding immediately (persisted per user in the backend so returning users are not prompted again).
   - **Explore Platform** — Closes the welcome screen and opens the Command Center.
4. Reopen the tour anytime via **Guided Tour** in the top bar (Demo Mode only).
5. **Try the Chaos Simulator** in the Command Center: trigger `High Latency`, `Failed Deployment`, `DB Connection Failure`, `Dependency CVE`, `Service Down (OOM)`, `Resource Pressure`, or `Healthy Baseline`, then click **Investigate with AI OPS**.
6. **Personal Workspaces**: Register a standard account via **Create Account** to start with an intentionally empty workspace (`No infrastructure connected yet.`) with zero demo data and zero demo onboarding.

---

## 9. Integrations and Actual Capabilities

Every integration was audited across connectivity, auth, querying, data retrieval, persistence, display, and AI agent availability (full details in [INTEGRATION_VERIFICATION.md](./INTEGRATION_VERIFICATION.md)):

| Integration | Status | Actual Capability Verified |
|---|---|---|
| **GitHub** (`api.github.com`) | **REAL AND VERIFIED** | Retrieves repo metadata & commits (verified across 5 public repos: `fastapi/fastapi`, `pallets/flask`, `vercel/next.js`, `expressjs/express`, `scikit-learn/scikit-learn`); tokens masked as `***REDACTED***`. |
| **OSV** (`api.osv.dev/v1`) | **REAL AND VERIFIED** | Live vulnerability batch scans (`PYSEC-*`, `GHSA-*`) across PyPI & npm ecosystems. |
| **OpenTelemetry** (`/api/v1/otel/v1/*` + Collector `4318`) | **REAL AND VERIFIED** | Ingests, persists, displays, and exposes traces, logs, and metrics to AI agents. |
| **Prometheus** (`prometheus:9090`) | **REAL AND VERIFIED** | Scrapes `ai-ops-backend:8000/metrics`, `otel-collector:8889`, and `prometheus:9090`; PromQL `up` verified (`3` targets up). UI checks readiness; ad-hoc PromQL not yet proxied in UI. |
| **Grafana Loki** (`loki:3100`) | **REAL AND VERIFIED** | Receives OTLP logs via `otel-collector`; LogQL `query_range` verified directly. UI checks readiness; ad-hoc LogQL not yet proxied in UI. |
| **Docker Engine** (`DockerAdapter`) | **REAL (Host) / NOT CONFIGURED (Container)** | Read-only `docker ps` verified on host (`7` containers). Socket is **intentionally not mounted** inside the backend container for least privilege. |
| **Google Gemini** (`gemini-3.5-flash-lite`) | **REAL AND VERIFIED** | Live reasoning via `google-genai` SDK (`fallback_used=false`), with automatic fallback to `local_evidence_engine`. |

---

## 10. Real Data vs Synthetic Demo Data

| Data Source | Classification | Notes |
|---|---|---|
| `AetherPay Demo Org` / `aetherpay-prod` & 7 chaos scenarios | **Synthetic (`DEMO DATA`)** | Explicitly labelled in UI; isolated from personal workspaces (`project.is_demo == True`). |
| Personal workspace initial state | **Application DB (Empty)** | Starts with `0` projects, `0` resources, and `0` telemetry (`NO TELEMETRY`). |
| GitHub repository metadata & commits | **Real External API** | Live `api.github.com` requests. |
| OSV vulnerability advisories | **Real External API** | Live `api.osv.dev/v1/querybatch` requests. |
| OpenTelemetry traces, logs & metrics | **Application DB** | Real OTLP/HTTP payloads persisted in `TelemetryTrace`, `TelemetryLog`, `TelemetryMetric`. |
| Gemini root-cause reasoning | **Real External API** | Live `gemini-3.5-flash-lite` (with deterministic `local_evidence_engine` fallback). |
| Remediation execution | **Controlled Safe / Demo Mode** | Updates DB resource health and logs `AuditLog`; does not mutate external Kubernetes/GitHub clusters without write tokens. |
| SRE `mttd_minutes` | **Static Placeholder** | Hardcoded `2.4` when incidents exist (`operations.py#L428`). |

See [STATIC_AND_MOCK_DATA_AUDIT.md](./STATIC_AND_MOCK_DATA_AUDIT.md) for the complete breakdown.

---

## 11. Testing Results

From [TEST_EXECUTION_REPORT.md](./TEST_EXECUTION_REPORT.md) and the subsequent onboarding verification run (`fcfbbd9`):

- **Backend Pytest Suite**:
  - Core independent audit suite: **`22 passed, 0 failed`** (`test_ai_ops.py`, `test_final_audit.py`, `test_integrations_e2e.py`, `test_pipeline_improvements.py`, `test_gemini_integration.py`).
  - Latest full suite including `test_onboarding.py`: **`23 passed, 0 failed`** (`60.37s`).
- **Docker Stack**: **`7` containers verified healthy/running** (`postgres`, `redis`, `prometheus`, `loki`, `otel-collector`, `backend`, `frontend`).
- **Browser Audit (Playwright)**: **`14/14` sidebar sections** verified with **`0` console errors**, **`0` HTTP >= 400 errors**, and **`0` request failures** (`initial_load_ms = 2982.4ms`).
- **Live Gemini Integration**: Verified (`provider=gemini`, `model=gemini-3.5-flash-lite`, `fallback_used=false`) for both failed deployment (`PARTIAL_EVIDENCE`) and checkout latency (`VERIFIED`) investigations.
- **Cross-Tenant Isolation**: Personal → Demo Org rejected (`403`); Demo → Personal Org rejected (`403`).
- **Demo Onboarding E2E (`verify_onboarding_e2e.py`)**: **`10/10` scenarios passed** with `0` console errors.
- **Multi-Repo Audit**: `5/5` public repositories verified with distinct OSV advisories (`fastapi/fastapi`, `pallets/flask`, `vercel/next.js`, `expressjs/express`, `scikit-learn/scikit-learn`).

**Run tests locally:**
```bash
# Backend pytest suite
cd backend && python -m pytest -v tests/

# End-to-end Playwright suite (with app running on localhost:3000)
python e2e_playwright.py
python verify_onboarding_e2e.py
```

---

## 12. Screenshots

All screenshots below are genuine captures from the running application (zero mockups).

### First-Time Demo Welcome & Onboarding
![Welcome to AI OPS Demo Onboarding](./screenshots/onboarding_01_welcome.png)
*Full-screen first-time welcome experience shown exclusively in Demo Mode.*

### Command Center (`DEMO DATA`)
![Command Center](./screenshots/01_command_center.png)
*Operational overview with KPIs, isolated Chaos Simulator, Apache ECharts latency/CPU chart, and SLO error budgets.*

### AI Agent Workspace (Live Gemini)
![Live Gemini Investigation](./screenshots/09_live_gemini_investigation.png)
*Multi-agent LangGraph investigation using live `gemini-3.5-flash-lite` (`GEMINI READY`), tool-call inspector, and independent verification status.*

### Infrastructure & Digital Twin
![Infrastructure Topology](./screenshots/03_infrastructure_topology.png)
*Interactive React Flow service dependency graph, incident overlays, and resource inventory.*

### Empty Personal Workspace Isolation
![Personal Workspace Empty State](./screenshots/04_personal_empty_workspace.png)
*Personal accounts start cleanly with `No infrastructure connected yet.` and zero demo data leakage.*

### Integrations Center
![Integrations Center](./screenshots/06_integrations_center.png)
*Honest `CONNECTED` vs `NOT_CONFIGURED` status badges and least-privilege permission visibility.*

---

## 13. Known Limitations

Per [FEATURE_COMPLETENESS_MATRIX.md](./FEATURE_COMPLETENESS_MATRIX.md) (17 evaluated features):

- **`10 PASS`** | **`6 PARTIAL`** | **`1 MOCKED`** (`Judge Demo & Chaos Mode`, intentionally synthetic `DEMO DATA`). *(Note: [AUDIT_REPORT.md](./AUDIT_REPORT.md) summarizes Core Application as `11 PASS / 17 total`, while the detailed matrix marks `Remediation & Approvals` as `PARTIAL` because external GitHub PR / Kubernetes write execution is not enabled without write tokens.)*
- **Static `mttd_minutes = 2.4`**: `GET .../sre` returns a hardcoded `2.4` placeholder when incidents exist because detection-to-alert acknowledgement timestamps are not yet stored (`operations.py#L428`). `MTTR` *is* calculated dynamically from `resolved_at - detected_at`.
- **`PARTIAL` features in the matrix**:
  1. **Observability Center**: OTLP ingestion works end-to-end; UI does not yet proxy ad-hoc PromQL/LogQL queries.
  2. **Infrastructure & Digital Twin**: Containerized backend intentionally lacks host Docker socket access (`NOT_CONFIGURED` inside container).
  3. **Deployment & Change Impact**: Manual/demo records + GitHub commit retrieval; no live GitHub Actions webhook listener.
  4. **Security Center (OSV)**: Requires explicit package lists; does not yet auto-parse `package.json`/`requirements.txt` from GitHub repos.
  5. **SRE & Predictive Anomalies**: Real z-score anomalies & SLO budgets, but static `mttd_minutes = 2.4`.
  6. **Remediation & Approvals**: Approval-gated safe/demo DB execution and audit trail verified; does not open external GitHub PRs or mutate live Kubernetes clusters without write tokens.
- **Remediation execution**: Updates DB/demo state with audit trail; does not open external GitHub PRs or mutate live Kubernetes clusters without write tokens.
- **Background jobs**: No dedicated Celery worker queue yet; investigations execute inline async.
- **Public production hardening**: Add API rate limiting, override the dev `JWT_SECRET_KEY` fallback, and upgrade `next@14.2.15` before public internet exposure.

---

## 14. Security and Environment Configuration

- **Authentication**: PBKDF2-HMAC-SHA256 password hashing (`120,000` iterations, random salt) and HS256 JWT tokens.
- **RBAC & Multi-Tenancy**: Enforced on every API endpoint (`owner`, `admin`, `engineer`, `viewer`); cross-org access returns `403`.
- **Secret Redaction**: `redact_secrets()` masks `ghp_*`, `github_pat_*`, `sk-*`, `AIza*`, and `password/secret/token/api_key=...` across logs, OTel ingestion, operational memory, `IntegrationConfig`, and outbound Gemini prompts.
- **Least Privilege**: Docker socket is not mounted into the backend container.
- **Environment Template**: Copy [`.env.example`](./.env.example) to `.env`. Never commit `.env`, API keys, or tokens.

Key environment variables (see [`.env.example`](./.env.example)):

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL URL in Docker/prod, SQLite fallback (`sqlite:///./ai_ops.db`) locally |
| `JWT_SECRET_KEY` | Secret used to sign HS256 JWT tokens (set a strong random value in production) |
| `AI_PROVIDER` | Primary AI engine (`gemini`, `openai`, `auto`, or `local`) |
| `AI_FALLBACK_PROVIDER` | Fallback engine (`local_evidence_engine`) |
| `GEMINI_API_KEY` | Optional Google Gemini API key (never exposed to frontend or logs) |
| `GEMINI_MODEL` | Gemini model name (default: `gemini-3.5-flash-lite`) |
| `GITHUB_TOKEN` | Optional read-only GitHub token for private repos / higher rate limits |
| `PROMETHEUS_URL` / `LOKI_URL` | Internal or external observability endpoints |

See [SECURITY_AUDIT.md](./SECURITY_AUDIT.md) for the complete security review.

---

## 15. Future Scope

- Auto-parse dependency manifests (`requirements.txt`, `package.json`) directly from connected GitHub repositories for one-click OSV scans.
- Proxy ad-hoc PromQL and LogQL queries in the Observability Center UI and allow AI agents to run them dynamically.
- Replace static `mttd_minutes = 2.4` with real alert-to-acknowledgement timestamp tracking.
- Add dedicated Celery background workers and WebSocket live streaming in the UI.
- Add vector-embedding retrieval for Operational Memory and PagerDuty/Slack alerting webhooks.
- Add API rate limiting and upgrade Next.js prior to public multi-tenant hosting.

---

## Documentation & Audit Reports

- [AUDIT_REPORT.md](./AUDIT_REPORT.md) — Executive summary and final audit verdict
- [FEATURE_COMPLETENESS_MATRIX.md](./FEATURE_COMPLETENESS_MATRIX.md) — All 17 features (`10 PASS`, `6 PARTIAL`, `1 MOCKED`)
- [BUGS_AND_FIXES.md](./BUGS_AND_FIXES.md) — Defect root causes and fixes (`BUG-01` to `BUG-08`)
- [INTEGRATION_VERIFICATION.md](./INTEGRATION_VERIFICATION.md) — 7-stage integration audit
- [SECURITY_AUDIT.md](./SECURITY_AUDIT.md) — Security controls and remaining gaps
- [STATIC_AND_MOCK_DATA_AUDIT.md](./STATIC_AND_MOCK_DATA_AUDIT.md) — Real vs synthetic vs static data classification
- [TEST_EXECUTION_REPORT.md](./TEST_EXECUTION_REPORT.md) — Pytest, live audit, Gemini, and Playwright results
- [PRODUCTION_READINESS_REPORT.md](./PRODUCTION_READINESS_REPORT.md) — Staging/production readiness matrix
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System architecture overview
- [DEPLOYMENT.md](./DEPLOYMENT.md) — Local & Docker deployment guide
- [INTEGRATIONS_SETUP.md](./INTEGRATIONS_SETUP.md) — Local observability stack ports & setup
- [FEATURE_STATUS.md](./FEATURE_STATUS.md) — Feature transparency summary
