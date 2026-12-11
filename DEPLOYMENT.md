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
   - Backend API & OpenAPI Docs: `http://localhost:8000/docs`
   - Health Check: `http://localhost:8000/api/v1/health`
   - PostgreSQL: `localhost:5432`
   - Redis: `localhost:6379`

## 3. Security Notes
- Never commit `.env` files or API tokens.
- Integration secrets are redacted before persistence in `config_json` and never returned to the browser.
- All consequential remediation actions require explicit human approval via `/approvals/{id}/decision`.
