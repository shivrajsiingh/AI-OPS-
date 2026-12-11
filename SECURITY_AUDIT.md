# AI OPS — Application Security Audit

## Verified Security Controls
1. **Password Hashing**: PBKDF2-HMAC-SHA256 (`120,000` iterations, 16-byte random salt, constant-time `hmac.compare_digest`) in `backend/app/core/security.py`.
2. **JWT Authentication & Expiration**: HS256 signed JWTs with configurable `ACCESS_TOKEN_EXPIRE_MINUTES` (`1440` default). Missing/invalid/expired tokens return `401 Unauthorized`.
3. **RBAC & Multi-Tenant Isolation**: Enforced on every endpoint via `get_org_membership` and `get_project_in_org` (`backend/app/api/deps.py`). Verified `403 Forbidden` for cross-org access in both directions and `403` for `viewer` role on mutations.
4. **Secret Redaction**: `redact_secrets()` masks `ghp_*`, `github_pat_*`, `sk-*`, `AIza*`, and `password/secret/token/api_key=...` across logs, OTel ingestion, `OperationalMemory`, `IntegrationConfig` (`***REDACTED***`), and outbound Gemini prompts.
5. **SQL Injection**: All ORM queries use SQLAlchemy parameterized queries; `pg_stat_statements` uses a static SQL string inside a savepoint (`db.begin_nested()`).
6. **Docker Least Privilege**: Docker socket is **not** mounted into `ai-ops-backend-1`; containers run on isolated `ai-ops-net` bridge network.
7. **Approval Enforcement**: `POST .../agents/investigate` only creates `ApprovalRequest(status="pending")`; `viewer` cannot approve (`403`); double-execution returns `400`.

## Remaining Security Gaps (Non-Blocking for Local/Demo, Required for Public Production)
1. **Low — No API Rate Limiting**: FastAPI endpoints do not enforce per-IP or per-user rate limiting (e.g., `slowapi` / reverse-proxy rate limits).
2. **Low — Default Dev JWT Secret Fallback**: `config.py` has a fallback dev `JWT_SECRET_KEY` if unset in `.env` — production deployments must set a strong random `JWT_SECRET_KEY`.
3. **Low — Next.js Version Notice**: `npm install` noted `next@14.2.15` has upstream security advisories; upgrading to patched Next.js 14.2.x/15.x is recommended before public internet exposure.
