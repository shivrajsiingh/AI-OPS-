# AI OPS — System Architecture

## Overview

**AI OPS** is an Autonomous AI Operations & Infrastructure Intelligence Platform built with a modular, multi-tenant architecture:

- **Frontend (`frontend/`)**: Next.js 14 (App Router), TypeScript, Tailwind CSS, TanStack Query, Zustand, Apache ECharts (`echarts-for-react`), React Flow (`reactflow`), Lucide Icons.
- **Backend (`backend/`)**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, LangGraph, `structlog` (with secret redaction), `httpx`, `fpdf2`.
- **Database**: PostgreSQL (production via Docker Compose) with SQLite local development fallback (`ai_ops.db`).
- **AI Engine (`backend/app/agents/`)**:
  - `orchestrator.py`: LangGraph `StateGraph` orchestrator implementing the 7-step lifecycle (`UNDERSTAND -> PLAN -> EXECUTE -> INVESTIGATE -> VERIFY -> DELIVER -> APPROVAL`).
  - Specialized Agents: `InfrastructureAgent`, `ObservabilityAgent`, `DeploymentAgent`, `SecurityAgent`, `SREAgent`, `IncidentCommanderAgent`, `VerificationAgent`. Only relevant agents are invoked per prompt.
  - `llm.py`: Provider-independent adapter supporting Gemini (`GEMINI_API_KEY`), OpenAI-compatible (`OPENAI_API_KEY` + `OPENAI_BASE_URL`), and an offline-capable `local_evidence_engine` that synthesizes strictly from collected tool outputs.
  - `tools.py`: Real executable tools querying database telemetry, statistical anomaly baselines, operational memory, and live external APIs (OSV, GitHub, Prometheus, Loki when configured).
- **Multi-Tenancy & RBAC**:
  - Organizations (`organizations`), Memberships (`organization_members` with `owner | admin | engineer | viewer`), Projects (`projects`).
  - Every operational table is scoped by `org_id` and `project_id`, enforced in `app/api/deps.py`.
- **Judge Demo Mode (`backend/app/services/demo_service.py`)**:
  - Isolated `AetherPay Demo Org` / `aetherpay-prod` project with clearly labelled `DEMO DATA` and an isolated Chaos Simulation engine.
