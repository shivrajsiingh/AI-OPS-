# AI OPS — Test Execution Report

## 1. Backend Pytest Suite
- **Command**: `cd backend && python -m pytest -v -s tests/test_ai_ops.py tests/test_final_audit.py tests/test_integrations_e2e.py tests/test_pipeline_improvements.py tests/test_gemini_integration.py`
- **Result**: **`22 passed, 0 failed`**
  - `test_ai_ops.py`: 4 passed (health, secret redaction, tenant isolation, Healthy Baseline `none` + 5-task agent eval `5/5`, `41/41` tools)
  - `test_final_audit.py`: 5 passed (`10/10` new agent tasks `89/89` tools, missing evidence `400`, RBAC `403`, OTel secret redaction, LLM fallback)
  - `test_integrations_e2e.py`: 1 passed (all 6 integrations + OTel investigation)
  - `test_pipeline_improvements.py`: 5 passed (degraded infra, open incidents, operational memory, missing endpoint/DB telemetry `PARTIAL_EVIDENCE`/`NOT_AVAILABLE`, `CONTRADICTORY_EVIDENCE`, security, checkout latency, approval gate, distinct deployment vs latency routing, personal isolation)
  - `test_gemini_integration.py`: 7 passed (Gemini SDK success + redaction, `401`/`429`/`Timeout`/`404` fallback, `/agents/ai-status` secret hiding, independent `VerificationAgent`)

## 2. Live Dockerized Stack & 5-Repository Audit (`live_audit.py`)
- **Browser Navigation (Playwright)**: `14/14` sidebar sections + page reload, `initial_load_ms = 2982.4ms`, `0` console errors, `0` HTTP >= 400 errors, `0` request failures.
- **5 Public Repositories + OSV Ecosystems**:
  - `fastapi/fastapi`: `connected`, 5 commits (`db70c3c`), OSV `PYSEC-2024-38`
  - `pallets/flask`: `connected`, 5 commits (`49943b5`), OSV `GHSA-68rp-wp8r-4726`
  - `vercel/next.js`: `connected`, 5 commits (`65ed1f3`), OSV `GHSA-2464-fhr4-w9xw`
  - `expressjs/express`: `connected`, 5 commits (`43fca52`), OSV `GHSA-qw6h-vgh9-j6wx`
  - `scikit-learn/scikit-learn`: `connected`, 5 commits (`eff4fcf`), OSV `GHSA-jw8x-6495-233v`
- **Cross-Tenant Isolation**: Personal -> Demo Org: `403`; Demo -> Personal Org: `403`.
- **Concurrency Performance**: 20 concurrent `GET /api/v1/health` requests completed in `93.6 ms` (`20/20` HTTP 200).

## 3. Live Gemini Investigations (`http://127.0.0.1:8010`)
- **Failed Deployment Investigation**: `provider=gemini`, `model=gemini-3.5-flash-lite`, `fallback_used=false`, `status=PARTIAL_EVIDENCE`, `conf=0.9`, `answered=true` (identified `api-gateway v3.4.1`, commit `7f22e90`).
- **Checkout Latency Investigation**: `provider=gemini`, `model=gemini-3.5-flash-lite`, `fallback_used=false`, `status=VERIFIED`, `conf=0.9` (identified `postgres-primary` pool saturation + `checkout-service v2.14.3`).

## 4. Frontend Production Build & E2E
- `npm run build` (`NEXT_PUBLIC_API_URL=http://127.0.0.1:8010/api/v1`): `Compiled successfully` (exit code `0`).
- `python e2e_playwright.py`: `PLAYWRIGHT E2E PASSED: 0 console errors, all workflows & screenshots verified.`
