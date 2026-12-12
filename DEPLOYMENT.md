# AI OPS — Deployment & Production Readiness

## 1. Local Development Startup (Without Docker)

### Backend (FastAPI)
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### Frontend (Next.js)
```powershell
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8010/api/v1"
npm run build
npx next start -p 3000
```

Open `http://127.0.0.1:3000` and click **Launch One-Click Demo Workspace** or register a new account.

## 2. Production Deployment (Docker Compose)

1. Copy `.env.example` to `.env` and set strong secrets (`JWT_SECRET_KEY`, `GEMINI_API_KEY` or `OPENAI_API_KEY` if desired).
2. Run:
```bash
docker compose up --build -d
```
3. Services exposed:
   - Frontend: `http://localhost:3000`
   - Backend API & OpenAPI Docs: `http://localhost:8010/docs`
   - Health Check: `http://localhost:8010/api/v1/health`
   - PostgreSQL 16: `localhost:5432`
   - Redis 7: `localhost:6379`
   - Prometheus: `http://localhost:9090`
   - Grafana Loki: `http://localhost:3100`
   - OpenTelemetry Collector: `localhost:4317` (gRPC), `localhost:4318` (HTTP), `localhost:8889` (metrics)

> Note: Inside Docker Compose (`ai-ops-net`), host port `8010` maps to container port `8000` (`8010:8000`). Set `GEMINI_API_KEY` (and optional `GEMINI_MODEL=gemini-3.5-flash-lite`) in `.env` for live Gemini reasoning; if unset, AI OPS automatically falls back to `local_evidence_engine`.

## 3. Security Notes
- Never commit `.env` files or API tokens.
- Integration secrets are redacted before persistence in `config_json` and never returned to the browser.
- All consequential remediation actions require explicit human approval via `/approvals/{id}/decision`.
