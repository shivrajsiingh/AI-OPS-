# AI OPS — Autonomous AI Operations & Infrastructure Intelligence Platform

**AI OPS** is an enterprise-grade Autonomous AI Operations Platform that helps engineering teams monitor, investigate, predict, and resolve operational problems across their software infrastructure.

> *"Describe an operational problem. AI OPS investigates the evidence, coordinates tools, identifies the root cause, proposes a solution, and verifies the outcome."*

## Key Capabilities

- **Autonomous Multi-Agent Engine (LangGraph)**:
  - 7-step lifecycle: `UNDERSTAND -> PLAN -> EXECUTE -> INVESTIGATE -> VERIFY -> DELIVER -> APPROVAL`.
  - Specialized agents (`InfrastructureAgent`, `ObservabilityAgent`, `DeploymentAgent`, `SecurityAgent`, `SREAgent`, `IncidentCommanderAgent`, `VerificationAgent`) invoked selectively based on task intent.
  - Provider-independent LLM adapter (`Gemini`, `OpenAI-compatible`, and offline `local_evidence_engine`).
- **Command Center & Observability**:
  - Real-time KPIs, Apache ECharts latency/CPU telemetry, OpenTelemetry OTLP/HTTP trace & log ingestion, Prometheus & Grafana Loki adapters.
- **Infrastructure Digital Twin**:
  - Interactive React Flow service dependency topology with health indicators, incident overlays, and resource inspector.
- **Incident, Deployment & Security Intelligence**:
  - Full incident lifecycle (`OPEN` to `CLOSED`), deployment config diff & blast-radius impact analysis, live OSV (`api.osv.dev`) vulnerability scanning, and automatic secret redaction.
- **Approval-Gated Autonomous Remediation & Audit Center**:
  - Explicit human approval required before consequential actions, post-action verification, and immutable audit trail.
- **Judge Demo Mode & Isolated Chaos Simulator**:
  - One-click isolated demo workspace (`AetherPay Demo Org` / `aetherpay-prod`) with 6 controlled failure scenarios and one-click reset.

## Quick Start

### 1. Backend
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### 2. Frontend
```powershell
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8010/api/v1"
npm run build
npx next start -p 3000
```

### 3. Docker Compose (Production)
```bash
cp .env.example .env
docker compose up --build -d
```

## Documentation
- [ARCHITECTURE.md](./ARCHITECTURE.md)
- [DEPLOYMENT.md](./DEPLOYMENT.md)
- [FEATURE_STATUS.md](./FEATURE_STATUS.md)

## Testing
- **Backend & Agent Evaluation**: `cd backend && python -m pytest -v -s tests/test_ai_ops.py`
- **End-to-End Playwright**: `python e2e_playwright.py`
