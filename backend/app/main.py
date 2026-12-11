"""AI OPS FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

from app.agents.orchestrator import broadcaster
from app.api.v1 import agents, auth, operations, orgs, otel
from app.core.config import settings
from app.core.logging import configure_logging, logger
from app.database.session import SessionLocal, init_db
from app.services.demo_service import ensure_demo_workspace


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    if settings.DEMO_MODE_ENABLED:
        db = SessionLocal()
        try:
            ensure_demo_workspace(db)
        finally:
            db.close()
    logger.info("ai_ops_started", environment=settings.ENVIRONMENT)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Autonomous AI Operations & Infrastructure Intelligence Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(orgs.router, prefix=settings.API_V1_PREFIX)
app.include_router(operations.router, prefix=settings.API_V1_PREFIX)
app.include_router(agents.router, prefix=settings.API_V1_PREFIX)
app.include_router(otel.router, prefix=settings.API_V1_PREFIX)


@app.get("/health")
@app.get(f"{settings.API_V1_PREFIX}/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "demo_mode": settings.DEMO_MODE_ENABLED,
    }


AI_OPS_HEALTH_CHECKS = Counter(
    "ai_ops_health_checks_total", "Total health check requests"
)


@app.get("/metrics")
def prometheus_metrics():
    AI_OPS_HEALTH_CHECKS.inc()
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.websocket("/ws/investigations/{task_id}")
async def investigation_ws(websocket: WebSocket, task_id: str):
    await broadcaster.connect(task_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        broadcaster.disconnect(task_id, websocket)
