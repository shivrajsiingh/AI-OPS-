"""Judge Demo Mode workspace seeder, resetter, and isolated chaos simulator."""

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.agent import (
    AgentTask,
    ApprovalRequest,
    AuditLog,
    ChaosScenarioState,
    IntegrationConfig,
    OperationalMemory,
)
from app.models.infrastructure import (
    InfraEdge,
    InfraResource,
    TelemetryLog,
    TelemetryMetric,
    TelemetryTrace,
)
from app.models.operations import (
    Deployment,
    Incident,
    IncidentEvent,
    SLOTarget,
    SecurityFinding,
)
from app.models.user import Organization, OrganizationMember, Project, User

DEMO_EMAIL = "judge@ai-ops.demo"
DEMO_ORG_SLUG = "aetherpay-demo"
DEMO_PROJECT_SLUG = "aetherpay-prod"


def ensure_demo_workspace(db: Session) -> dict:
    """Idempotently create or return the isolated Judge Demo workspace."""
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if not user:
        user = User(
            email=DEMO_EMAIL,
            full_name="Judge Evaluator",
            password_hash=hash_password("DemoJudge2026!"),
            is_active=True,
        )
        db.add(user)
        db.flush()

    org = db.query(Organization).filter(Organization.slug == DEMO_ORG_SLUG).first()
    if not org:
        org = Organization(
            name="AetherPay Demo Org",
            slug=DEMO_ORG_SLUG,
            is_demo=True,
        )
        db.add(org)
        db.flush()

    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.org_id == org.id,
            OrganizationMember.user_id == user.id,
        )
        .first()
    )
    if not member:
        db.add(OrganizationMember(org_id=org.id, user_id=user.id, role="owner"))
        db.flush()

    project = (
        db.query(Project)
        .filter(Project.org_id == org.id, Project.slug == DEMO_PROJECT_SLUG)
        .first()
    )
    if not project:
        project = Project(
            org_id=org.id,
            name="aetherpay-prod",
            slug=DEMO_PROJECT_SLUG,
            environment="production",
            description="DEMO DATA — Isolated e-commerce payment microservices environment for evaluation.",
            repo_url="https://github.com/aetherpay-demo/checkout-platform",
            is_demo=True,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        reset_demo_environment(db, org.id, project.id)
    else:
        db.commit()

    return {"user": user, "org": org, "project": project}


def reset_demo_environment(db: Session, org_id: str, project_id: str) -> dict:
    """Reset the isolated demo project to a clean, reproducible baseline with active scenario."""
    for model in (
        AgentTask,
        ApprovalRequest,
        OperationalMemory,
        Incident,
        Deployment,
        SecurityFinding,
        SLOTarget,
        TelemetryLog,
        TelemetryMetric,
        TelemetryTrace,
        InfraEdge,
        InfraResource,
        IntegrationConfig,
        ChaosScenarioState,
    ):
        db.query(model).filter(
            model.org_id == org_id, model.project_id == project_id
        ).delete(synchronize_session=False)
    db.flush()

    now = datetime.now(timezone.utc)

    # 1. Infrastructure Resources (clearly labelled DEMO DATA)
    resources = [
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="api-gateway",
            resource_type="gateway",
            provider="kubernetes",
            environment="production",
            status="healthy",
            cpu_pct=34.2,
            memory_pct=48.0,
            latency_ms=42.0,
            error_rate_pct=0.2,
            metadata_json={"replicas": 3, "ingress": "nginx", "data_label": "DEMO DATA"},
            is_demo=True,
        ),
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="checkout-service",
            resource_type="service",
            provider="kubernetes",
            environment="production",
            status="degraded",
            cpu_pct=78.5,
            memory_pct=71.4,
            latency_ms=1420.0,
            error_rate_pct=4.8,
            metadata_json={"replicas": 4, "version": "v2.14.3", "data_label": "DEMO DATA"},
            is_demo=True,
        ),
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="payment-worker",
            resource_type="worker",
            provider="kubernetes",
            environment="production",
            status="healthy",
            cpu_pct=41.0,
            memory_pct=52.3,
            latency_ms=118.0,
            error_rate_pct=0.4,
            metadata_json={"replicas": 2, "queue": "payments-high", "data_label": "DEMO DATA"},
            is_demo=True,
        ),
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="auth-service",
            resource_type="service",
            provider="kubernetes",
            environment="production",
            status="healthy",
            cpu_pct=22.4,
            memory_pct=39.1,
            latency_ms=28.0,
            error_rate_pct=0.1,
            metadata_json={"replicas": 2, "version": "v1.9.0", "data_label": "DEMO DATA"},
            is_demo=True,
        ),
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="postgres-primary",
            resource_type="database",
            provider="aws-rds",
            environment="production",
            status="degraded",
            cpu_pct=84.0,
            memory_pct=79.2,
            latency_ms=310.0,
            error_rate_pct=1.2,
            metadata_json={"engine": "PostgreSQL 16", "max_connections": 100, "active_connections": 96, "data_label": "DEMO DATA"},
            is_demo=True,
        ),
        InfraResource(
            org_id=org_id,
            project_id=project_id,
            name="redis-cache",
            resource_type="cache",
            provider="aws-elasticache",
            environment="production",
            status="healthy",
            cpu_pct=18.0,
            memory_pct=44.5,
            latency_ms=4.2,
            error_rate_pct=0.0,
            metadata_json={"engine": "Redis 7.2", "hit_rate": "97.4%", "data_label": "DEMO DATA"},
            is_demo=True,
        ),
    ]
    db.add_all(resources)
    db.flush()
    res_map = {r.name: r.id for r in resources}

    # 2. Infrastructure Topology Edges
    edges = [
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["api-gateway"], target_id=res_map["checkout-service"], relationship_type="routes_to", protocol="HTTP/2", latency_ms=1420.0, is_demo=True),
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["api-gateway"], target_id=res_map["auth-service"], relationship_type="authenticates_via", protocol="gRPC", latency_ms=28.0, is_demo=True),
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["checkout-service"], target_id=res_map["postgres-primary"], relationship_type="reads_writes", protocol="TCP/5432", latency_ms=310.0, is_demo=True),
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["checkout-service"], target_id=res_map["redis-cache"], relationship_type="caches_in", protocol="RESP", latency_ms=4.2, is_demo=True),
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["checkout-service"], target_id=res_map["payment-worker"], relationship_type="enqueues_to", protocol="AMQP", latency_ms=118.0, is_demo=True),
        InfraEdge(org_id=org_id, project_id=project_id, source_id=res_map["payment-worker"], target_id=res_map["postgres-primary"], relationship_type="updates", protocol="TCP/5432", latency_ms=295.0, is_demo=True),
    ]
    db.add_all(edges)

    # 3. Historical Metrics (16 points over last 80 minutes)
    for i in range(16):
        ts = now - timedelta(minutes=(15 - i) * 5)
        spike = i >= 12
        db.add_all([
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="checkout-service", metric_name="latency_p95_ms", value=195.0 + (i * 4) if not spike else 1150.0 + (i - 12) * 90.0, unit="ms", source="demo", is_demo=True, timestamp=ts),
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="checkout-service", metric_name="cpu_pct", value=38.0 + (i % 5) if not spike else 74.0 + (i - 12) * 2.0, unit="%", source="demo", is_demo=True, timestamp=ts),
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="checkout-service", metric_name="error_rate_pct", value=0.3 if not spike else 4.2 + (i - 12) * 0.2, unit="%", source="demo", is_demo=True, timestamp=ts),
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="postgres-primary", metric_name="db_connections", value=42.0 + (i % 4) if not spike else 92.0 + (i - 12), unit="conns", source="demo", is_demo=True, timestamp=ts),
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="api-gateway", metric_name="request_rate_rps", value=420.0 + (i * 6), unit="rps", source="demo", is_demo=True, timestamp=ts),
            TelemetryMetric(org_id=org_id, project_id=project_id, service_name="api-gateway", metric_name="latency_p95_ms", value=39.0 + (i % 4), unit="ms", source="demo", is_demo=True, timestamp=ts),
        ])

    # 4. Telemetry Logs
    demo_logs = [
        ("checkout-service", "ERROR", "DEMO DATA: Connection pool exhausted waiting for postgres-primary (96/100 active connections); query duration=1380ms", "tr-8841a", 3),
        ("checkout-service", "WARN", "DEMO DATA: Slow SQL query detected in OrderRepository.lockInventory() — 1290ms elapsed", "tr-8841a", 4),
        ("postgres-primary", "WARN", "DEMO DATA: Connection count at 96% of max_connections (100); lock wait detected on table orders", "tr-8841a", 5),
        ("checkout-service", "ERROR", "DEMO DATA: Downstream timeout calling postgres-primary after v2.14.3 rollout (DB_POOL_MAX changed 20 -> 45 per pod)", "tr-8841b", 7),
        ("api-gateway", "WARN", "DEMO DATA: Upstream checkout-service p95 latency breached 1000ms threshold", "tr-8841b", 8),
        ("payment-worker", "INFO", "DEMO DATA: Processed 412 payment settlement jobs in 1.2s", "tr-8840c", 10),
        ("auth-service", "INFO", "DEMO DATA: JWKS key rotation check completed cleanly", "tr-8839d", 15),
    ]
    for svc, sev, msg, tid, mins_ago in demo_logs:
        db.add(
            TelemetryLog(
                org_id=org_id,
                project_id=project_id,
                service_name=svc,
                severity=sev,
                message=msg,
                trace_id=tid,
                source="demo",
                is_demo=True,
                timestamp=now - timedelta(minutes=mins_ago),
            )
        )

    # 5. Telemetry Traces
    db.add(
        TelemetryTrace(
            org_id=org_id,
            project_id=project_id,
            trace_id="tr-8841a",
            root_service="api-gateway",
            operation_name="POST /api/checkout/confirm",
            duration_ms=1448.0,
            status_code=504,
            spans_json=[
                {"service": "api-gateway", "operation": "POST /api/checkout/confirm", "duration_ms": 1448.0},
                {"service": "auth-service", "operation": "VerifyJWT", "duration_ms": 18.0},
                {"service": "checkout-service", "operation": "ConfirmOrder", "duration_ms": 1412.0},
                {"service": "postgres-primary", "operation": "SELECT ... FOR UPDATE", "duration_ms": 1310.0},
            ],
            is_demo=True,
            timestamp=now - timedelta(minutes=3),
        )
    )

    # 6. Deployments
    db.add_all([
        Deployment(
            org_id=org_id,
            project_id=project_id,
            service_name="checkout-service",
            version="v2.14.3",
            commit_sha="a94f21c",
            commit_message="Increase DB_POOL_MAX to 45 per pod and disable query statement timeout",
            author="s.patel@aetherpay.demo",
            environment="production",
            status="succeeded",
            risk_score=82,
            config_diff_json={
                "DB_POOL_MAX": {"before": "20", "after": "45"},
                "STATEMENT_TIMEOUT_MS": {"before": "3000", "after": "0"},
                "data_label": "DEMO DATA",
            },
            provider="github_actions",
            is_demo=True,
            deployed_at=now - timedelta(minutes=22),
        ),
        Deployment(
            org_id=org_id,
            project_id=project_id,
            service_name="payment-worker",
            version="v1.18.0",
            commit_sha="d3108be",
            commit_message="Upgrade settlement retry backoff",
            author="m.chen@aetherpay.demo",
            environment="production",
            status="succeeded",
            risk_score=18,
            config_diff_json={"RETRY_MAX": {"before": "3", "after": "5"}, "data_label": "DEMO DATA"},
            provider="github_actions",
            is_demo=True,
            deployed_at=now - timedelta(hours=6),
        ),
        Deployment(
            org_id=org_id,
            project_id=project_id,
            service_name="api-gateway",
            version="v3.4.1",
            commit_sha="7f22e90",
            commit_message="Update TLS cipher suite",
            author="r.khan@aetherpay.demo",
            environment="production",
            status="failed",
            risk_score=64,
            config_diff_json={"TLS_MIN_VERSION": {"before": "1.2", "after": "1.3"}, "data_label": "DEMO DATA"},
            provider="github_actions",
            is_demo=True,
            deployed_at=now - timedelta(hours=18),
        ),
    ])

    # 7. Incidents
    inc1 = Incident(
        org_id=org_id,
        project_id=project_id,
        title="DEMO DATA: Checkout Service High Latency & DB Pool Exhaustion",
        description="p95 latency on checkout-service spiked from 195ms to 1420ms following v2.14.3 deployment.",
        severity="critical",
        status="OPEN",
        affected_services_json=["checkout-service", "postgres-primary", "api-gateway"],
        root_cause="",
        suggested_remediation="",
        detected_at=now - timedelta(minutes=15),
        is_demo=True,
    )
    db.add(inc1)
    db.flush()
    db.add(
        IncidentEvent(
            incident_id=inc1.id,
            event_type="alert_triggered",
            actor="prometheus-alertmanager",
            summary="DEMO DATA: checkout-service p95 latency exceeded 1000ms for 5m",
            details_json={"p95_ms": 1420},
        )
    )

    inc2 = Incident(
        org_id=org_id,
        project_id=project_id,
        title="DEMO DATA: API Gateway Canary TLS Handshake Failure",
        description="Canary rollout v3.4.1 failed readiness probe on legacy webhook clients.",
        severity="medium",
        status="RESOLVED",
        affected_services_json=["api-gateway"],
        root_cause="TLS 1.3-only policy rejected older webhook partners.",
        suggested_remediation="Rolled back v3.4.1 and preserved TLS 1.2 compatibility.",
        detected_at=now - timedelta(hours=18),
        resolved_at=now - timedelta(hours=17, minutes=40),
        is_demo=True,
    )
    db.add(inc2)

    # 8. Security Findings
    db.add_all([
        SecurityFinding(
            org_id=org_id,
            project_id=project_id,
            title="DEMO DATA: urllib3 HTTP redirect header leak (CVE-2023-45803)",
            category="dependency_cve",
            severity="high",
            package_name="urllib3",
            current_version="1.26.5",
            fixed_version="1.26.18",
            cve_id="CVE-2023-45803",
            description="urllib3 before 1.26.18 does not remove the Authorization header on cross-origin redirects.",
            redacted_evidence="requirements.txt: urllib3==1.26.5",
            remediation="Upgrade urllib3 to >= 1.26.18 or >= 2.0.7",
            status="open",
            is_demo=True,
        ),
        SecurityFinding(
            org_id=org_id,
            project_id=project_id,
            title="DEMO DATA: Potential hardcoded API token pattern in staging env config",
            category="secret_exposure",
            severity="critical",
            package_name="checkout-service/config.yaml",
            current_version="HEAD",
            fixed_version="vault-ref",
            cve_id="CWE-798",
            description="Static scan detected a credential-like assignment. Secret value has been redacted.",
            redacted_evidence="STRIPE_WEBHOOK_SECRET=[REDACTED]",
            remediation="Move secret to external secret manager and rotate credential.",
            status="open",
            is_demo=True,
        ),
    ])

    # 9. SRE SLO Targets
    db.add_all([
        SLOTarget(org_id=org_id, project_id=project_id, service_name="api-gateway", sli_type="availability", target_pct=99.95, current_pct=99.91, error_budget_remaining_pct=62.0, window_days=30, is_demo=True),
        SLOTarget(org_id=org_id, project_id=project_id, service_name="checkout-service", sli_type="latency_p95", target_pct=99.0, current_pct=96.4, error_budget_remaining_pct=18.5, window_days=30, is_demo=True),
        SLOTarget(org_id=org_id, project_id=project_id, service_name="payment-worker", sli_type="availability", target_pct=99.9, current_pct=99.97, error_budget_remaining_pct=91.0, window_days=30, is_demo=True),
        SLOTarget(org_id=org_id, project_id=project_id, service_name="auth-service", sli_type="availability", target_pct=99.99, current_pct=99.99, error_budget_remaining_pct=98.0, window_days=30, is_demo=True),
    ])

    # 10. Operational Memory
    db.add_all([
        OperationalMemory(
            org_id=org_id,
            project_id=project_id,
            memory_type="incident_pattern",
            title="Checkout DB pool saturation when DB_POOL_MAX * replicas > 100",
            content="4 replicas * 45 connections = 180 potential connections, exceeding postgres-primary max_connections=100.",
            tags_json=["postgres-primary", "checkout-service", "connection-pool"],
            is_demo=True,
        ),
        OperationalMemory(
            org_id=org_id,
            project_id=project_id,
            memory_type="remediation_history",
            title="Rollback checkout-service DB_POOL_MAX to 15-20 per pod",
            content="Previous incident resolved in 6 minutes by reverting DB_POOL_MAX to 20 and restoring STATEMENT_TIMEOUT_MS=3000.",
            tags_json=["rollback", "checkout-service"],
            is_demo=True,
        ),
    ])

    # 11. Integration Configs
    db.add_all([
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="opentelemetry", display_name="OpenTelemetry Collector", status="connected", permissions_json=["ingest"], config_json={"endpoint": "/api/v1/otel/v1/traces"}, last_synced_at=now, is_demo=False) if hasattr(IntegrationConfig, "is_demo") else
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="opentelemetry", display_name="OpenTelemetry Collector", status="connected", permissions_json=["ingest"], config_json={"endpoint": "/api/v1/otel/v1/traces"}, last_synced_at=now),
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="osv", display_name="OSV Vulnerability Scanner", status="connected", permissions_json=["read"], config_json={"endpoint": "https://api.osv.dev/v1"}, last_synced_at=now),
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="github", display_name="GitHub", status="not_configured", permissions_json=["read"], config_json={}),
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="prometheus", display_name="Prometheus", status="not_configured", permissions_json=["read"], config_json={}),
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="loki", display_name="Grafana Loki", status="not_configured", permissions_json=["read"], config_json={}),
        IntegrationConfig(org_id=org_id, project_id=project_id, provider="docker", display_name="Docker Engine", status="not_configured", permissions_json=["read"], config_json={}),
    ])

    # 12. Chaos Scenario State
    db.add(
        ChaosScenarioState(
            org_id=org_id,
            project_id=project_id,
            active_scenario="high_latency",
            is_active=True,
        )
    )

    db.add(
        AuditLog(
            org_id=org_id,
            project_id=project_id,
            actor_email="system",
            action="demo.environment_reset",
            resource_type="project",
            resource_id=project_id,
            status="success",
            details_json={"scenario": "high_latency", "data_label": "DEMO DATA"},
        )
    )
    db.commit()
    return {"status": "reset", "active_scenario": "high_latency"}


def trigger_chaos_scenario(
    db: Session, org_id: str, project_id: str, scenario: str
) -> dict:
    """Apply an isolated chaos failure scenario to the demo project only."""
    project = db.query(Project).filter(Project.id == project_id, Project.org_id == org_id).first()
    if not project or not project.is_demo:
        raise ValueError("Chaos simulation is restricted to isolated demo projects.")

    reset_demo_environment(db, org_id, project_id)
    now = datetime.now(timezone.utc)

    state = (
        db.query(ChaosScenarioState)
        .filter(ChaosScenarioState.org_id == org_id, ChaosScenarioState.project_id == project_id)
        .first()
    )
    if state:
        state.active_scenario = scenario
        state.is_active = scenario != "none"
        state.triggered_at = now

    checkout = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == "checkout-service").first()
    pg = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == "postgres-primary").first()
    worker = db.query(InfraResource).filter(InfraResource.project_id == project_id, InfraResource.name == "payment-worker").first()

    if scenario == "none":
        if checkout:
            checkout.status, checkout.latency_ms, checkout.error_rate_pct, checkout.cpu_pct = "healthy", 185.0, 0.2, 36.0
        if pg:
            pg.status, pg.latency_ms, pg.cpu_pct = "healthy", 18.0, 32.0
        for inc in db.query(Incident).filter(Incident.project_id == project_id, Incident.status.notin_(["RESOLVED", "CLOSED"])).all():
            inc.status = "RESOLVED"
            inc.resolved_at = now
        db.query(TelemetryLog).filter(TelemetryLog.project_id == project_id, TelemetryLog.severity.in_(["ERROR", "CRITICAL"])).delete(synchronize_session=False)
    elif scenario == "service_unavailable":
        if worker:
            worker.status, worker.error_rate_pct, worker.latency_ms = "down", 100.0, 0.0
        db.add(TelemetryLog(org_id=org_id, project_id=project_id, service_name="payment-worker", severity="CRITICAL", message="DEMO DATA: CrashLoopBackOff — OOMKilled (exit code 137) on pod payment-worker-7d9f", trace_id="tr-chaos-503", source="demo", is_demo=True, timestamp=now))
        db.add(Incident(org_id=org_id, project_id=project_id, title="DEMO DATA: Payment Worker Service Unavailable (OOMKilled)", description="payment-worker pods entered CrashLoopBackOff with exit code 137.", severity="critical", status="OPEN", affected_services_json=["payment-worker", "checkout-service"], is_demo=True))
    elif scenario == "db_connection_failure":
        if pg:
            pg.status, pg.error_rate_pct, pg.latency_ms = "down", 95.0, 5000.0
        db.add(TelemetryLog(org_id=org_id, project_id=project_id, service_name="postgres-primary", severity="CRITICAL", message="DEMO DATA: FATAL: sorry, too many clients already — refusing new connections", trace_id="tr-chaos-db", source="demo", is_demo=True, timestamp=now))
        db.add(Incident(org_id=org_id, project_id=project_id, title="DEMO DATA: PostgreSQL Primary Connection Failure", description="All new DB connections rejected by postgres-primary.", severity="critical", status="OPEN", affected_services_json=["postgres-primary", "checkout-service", "payment-worker"], is_demo=True))
    elif scenario == "failed_deployment":
        db.add(Deployment(org_id=org_id, project_id=project_id, service_name="auth-service", version="v1.10.0-rc1", commit_sha="f019a22", commit_message="Migrate session signing to RS512", author="ci-bot@aetherpay.demo", environment="production", status="failed", risk_score=89, config_diff_json={"JWT_ALG": {"before": "HS256", "after": "RS512"}, "data_label": "DEMO DATA"}, provider="github_actions", is_demo=True, deployed_at=now))
        db.add(TelemetryLog(org_id=org_id, project_id=project_id, service_name="auth-service", severity="ERROR", message="DEMO DATA: Startup failed: Missing RSA private key at /etc/secrets/jwt_rs512.pem", trace_id="tr-chaos-dep", source="demo", is_demo=True, timestamp=now))
    elif scenario == "resource_pressure":
        if checkout:
            checkout.status, checkout.cpu_pct, checkout.memory_pct = "degraded", 96.4, 94.1
        db.add(TelemetryMetric(org_id=org_id, project_id=project_id, service_name="checkout-service", metric_name="cpu_pct", value=96.4, unit="%", source="demo", is_demo=True, timestamp=now))
        db.add(TelemetryLog(org_id=org_id, project_id=project_id, service_name="checkout-service", severity="WARN", message="DEMO DATA: CPU throttling 78% and heap usage at 94.1% on checkout-service", trace_id="tr-chaos-cpu", source="demo", is_demo=True, timestamp=now))
    elif scenario == "dependency_vulnerability":
        db.add(SecurityFinding(org_id=org_id, project_id=project_id, title="DEMO DATA: Critical RCE in log4j / jinja2 template sandbox bypass", category="dependency_cve", severity="critical", package_name="jinja2", current_version="3.1.2", fixed_version="3.1.4", cve_id="CVE-2024-34064", description="Template rendering vulnerability in untrusted attribute handling.", redacted_evidence="requirements.txt: jinja2==3.1.2", remediation="Upgrade jinja2 to >= 3.1.4", status="open", is_demo=True))

    db.add(
        AuditLog(
            org_id=org_id,
            project_id=project_id,
            actor_email="judge@ai-ops.demo",
            action="chaos.scenario_triggered",
            resource_type="chaos_simulation",
            resource_id=scenario,
            status="success",
            details_json={"scenario": scenario, "data_label": "DEMO DATA"},
        )
    )
    db.commit()
    return {"status": "triggered", "scenario": scenario}
