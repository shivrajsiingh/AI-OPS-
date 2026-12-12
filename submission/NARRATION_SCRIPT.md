# AI OPS — Hackathon Demo Narration Script

**Event**: Edvinci AI Hackathon 2026  
**Voice**: `en-US-AndrewNeural` (neural TTS via `edge-tts`)  
**Total Duration**: `170.4s` (2m 50s)  

---

### EDVINCI AI HACKATHON 2026 (`00:00 – 00:14`)
> Meet AI OPS, an Autonomous AI Operations Platform for the Edvinci AI Hackathon 2026. Describe a problem, and AI OPS investigates real evidence, identifies root causes, proposes a fix, and verifies every claim.

### 01 · AUTH & DEMO ACCESS (`00:14 – 00:28`)
> AI OPS enforces multi-tenant authentication and role-based access control. Personal workspaces start completely empty with zero demo data, while judges can launch an isolated one-click demo workspace with preloaded microservices and chaos scenarios.

### 02 · COMMAND CENTER (`00:28 – 00:41`)
> The Command Center surfaces overall health, active incidents, service availability, latency, error rate, and SLO error budgets in one unified view. Notice the explicit DEMO DATA badge distinguishing synthetic chaos scenarios from live telemetry.

### 03 · DIGITAL TWIN & INFRASTRUCTURE (`00:41 – 00:56`)
> In Infrastructure and Digital Twin, an interactive React Flow dependency map highlights degraded services like checkout-service and postgres-primary. Selecting a node opens the resource inspector with live CPU, memory, latency, error rate, and replica metadata.

### 04 · AI AGENT WORKSPACE (`00:56 – 01:09`)
> Now let us run a real multi-agent investigation powered by Google Gemini 3.5 Flash-Lite, with an automatic deterministic local fallback if the API is ever unavailable. We ask why checkout-service is experiencing high latency.

### 05 · MULTI-AGENT EXECUTION (`01:09 – 01:25`)
> Our LangGraph orchestrator dynamically selects specialized agents and executes nine real diagnostic tools across logs, metrics, traces, anomalies, topology, deployments, SLOs, open incidents, and operational memory — completing in three point five seconds.

### 06 · VERIFIED GEMINI REPORT (`01:25 – 01:41`)
> Gemini identifies the root cause: postgres-primary connection pool saturation caused by checkout-service version 2.14.3, which raised DB_POOL_MAX from 20 to 45 per pod. An independent VerificationAgent confirms the report as VERIFIED with ninety percent confidence.

### 07 · OBSERVABILITY CENTER (`01:41 – 01:57`)
> The Observability Center correlates structured logs, metrics, and OpenTelemetry distributed traces. Here you can see the slow database query inside checkout-confirm and the 1,448-millisecond HTTP 504 trace waterfall pointing straight to postgres-primary.

### 08 · INCIDENT INTELLIGENCE (`01:57 – 02:08`)
> Incident Intelligence tracks operational problems through a full lifecycle from OPEN to CLOSED, capturing severity, affected services, timelines, and correlated AI root-cause findings.

### 09 · APPROVAL-GATED REMEDIATION (`02:08 – 02:22`)
> Safety is built into every workflow. AI OPS never executes consequential changes automatically. Proposed rollbacks wait in pending status until an authorized engineer explicitly approves or rejects the action, with every decision logged to the immutable Audit Center.

### 10 · INTEGRATIONS & HONESTY (`02:22 – 02:36`)
> Finally, the Integrations Center connects GitHub, OSV vulnerability scanning, Prometheus, Grafana Loki, Docker Engine, and OpenTelemetry with least-privilege access, redacted secrets, and honest NOT_CONFIGURED badges whenever a source is not connected.

### SUMMARY (`02:36 – 02:50`)
> Built on FastAPI, LangGraph, Next.js 14, PostgreSQL, Gemini, and OpenTelemetry — verified with 23 passing backend tests and 7 healthy Docker containers. Explore the code on GitHub. Thank you for watching.
