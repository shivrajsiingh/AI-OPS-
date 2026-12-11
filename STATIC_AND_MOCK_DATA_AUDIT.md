# AI OPS — Static, Seeded & Mocked Data Audit

Data sources classified as: **(A)** Real external API, **(B)** Application DB, **(C)** Synthetic demo data, **(D)** Mocked test data, **(E)** Hardcoded static data, **(F)** Not implemented.

| Component / Metric | Classification | Exact Location & Behavior |
|---|---|---|
| **Demo Workspace (`AetherPay Demo Org` / `aetherpay-prod`)** | **C (Synthetic Demo)** | `backend/app/services/demo_service.py` seeds 6 resources, 6 edges, 16 metric intervals, 7 logs, 1 trace, 3 deployments, 2 incidents, 2 security findings, 4 SLOs, 2 memories. Explicitly labelled `DEMO DATA`. |
| **Chaos Scenarios (7 scenarios)** | **C (Synthetic Demo)** | Restricted to `project.is_demo == True` (`demo_service.py`). |
| **Personal Workspace Initial State** | **B (Application DB)** | Starts with `0` projects, `0` resources, `0` telemetry (`NO TELEMETRY` onboarding). |
| **GitHub Repo Metadata & Commits** | **A (Real External API)** | Live `https://api.github.com/repos/{repo}` and `/commits`. |
| **OSV Vulnerability Scan** | **A (Real External API)** | Live `https://api.osv.dev/v1/querybatch`. |
| **OpenTelemetry Traces / Logs / Metrics** | **B (Application DB)** | Real OTLP/HTTP payloads persisted in `TelemetryTrace`, `TelemetryLog`, `TelemetryMetric`. |
| **Gemini Root-Cause Reasoning** | **A (Real External API)** | Live `gemini-3.5-flash-lite` via `google-genai` SDK; falls back to deterministic `local_evidence_engine` on failure/missing key. |
| **SRE `mttd_minutes`** | **E (Hardcoded Static)** | `backend/app/api/v1/operations.py#L428`: `2.4 if incidents else None` (static placeholder because alert-acknowledgement delta is not stored). |
| **Approval Remediation Execution** | **C / B (Controlled Safe Mode)** | `operations.py#L494-L530`: updates DB resource health (`DEMO_SAFE_EXECUTION`) and logs `AuditLog`; does not execute external Kubernetes/GitHub mutations. |
| **Unit Tests for Gemini Error States** | **D (Mocked Test Data)** | `backend/tests/test_gemini_integration.py` mocks `google.genai.Client` specifically for `401`, `429`, `TimeoutError`, `404` simulation. |
