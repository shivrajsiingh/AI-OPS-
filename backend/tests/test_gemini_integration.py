"""Comprehensive tests for Google Gemini SDK integration, error classification, fallback, verification, and safety."""

import asyncio
import json
import sys
import types as py_types
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.agents.llm import LLMAdapter
from app.agents.orchestrator import _verify_report
from app.core.config import settings
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.asyncio
async def test_gemini_success_and_secret_redaction():
    captured_payloads = []

    class FakeResponse:
        text = json.dumps({
            "root_cause": "DB connection pool saturation on postgres-primary.",
            "recommended_solution": "Rollback DB_POOL_MAX from 45 to 20.",
            "remediation_explanation": "Reduces max connections below 100.",
            "follow_up_questions": ["Check active connections?"],
        })

    class FakeModels:
        def generate_content(self, model, contents, config):
            captured_payloads.append({"model": model, "contents": contents, "sys": config.system_instruction})
            return FakeResponse()

    class FakeClient:
        def __init__(self, api_key):
            assert api_key == "AIzaFakeTestKeyForUnitTestOnly123456"
            self.models = FakeModels()

    fake_google_mod = py_types.ModuleType("google")
    fake_genai_mod = py_types.ModuleType("google.genai")
    fake_genai_mod.Client = FakeClient
    fake_types_mod = py_types.ModuleType("google.genai.types")
    fake_types_mod.GenerateContentConfig = lambda **kw: py_types.SimpleNamespace(**kw)
    fake_genai_mod.types = fake_types_mod
    fake_google_mod.genai = fake_genai_mod

    orig_key = settings.GEMINI_API_KEY
    orig_prov = settings.LLM_PROVIDER
    try:
        settings.GEMINI_API_KEY = "AIzaFakeTestKeyForUnitTestOnly123456"
        settings.LLM_PROVIDER = "gemini"
        with patch.dict(sys.modules, {"google": fake_google_mod, "google.genai": fake_genai_mod, "google.genai.types": fake_types_mod}):
            adapter = LLMAdapter()
            res = await adapter.generate_json(
                "System prompt",
                "Log had token=ghp_1234567890abcdefghij1234567890 and key=sk-proj-abcdefghijklmnopqrstuvwxyz123456",
            )
            assert res["provider"] == "gemini"
            assert res["model"] == settings.GEMINI_MODEL
            assert res["fallback_used"] is False
            assert res["data"]["root_cause"] == "DB connection pool saturation on postgres-primary."
            # Verify secrets were redacted BEFORE sending to Gemini
            sent = captured_payloads[0]["contents"]
            assert "ghp_" not in sent
            assert "sk-proj-" not in sent
            assert "[REDACTED" in sent
    finally:
        settings.GEMINI_API_KEY = orig_key
        settings.LLM_PROVIDER = orig_prov


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc_to_raise,expected_category",
    [
        (RuntimeError("401 UNAUTHENTICATED: API key not valid"), "auth_error"),
        (RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded"), "rate_limit"),
        (asyncio.TimeoutError(), "timeout"),
        (RuntimeError("404 NOT_FOUND: models/gemini-bad is invalid"), "invalid_model"),
    ],
)
async def test_gemini_error_classification_and_fallback(exc_to_raise, expected_category):
    class FailingModels:
        def generate_content(self, **_kwargs):
            raise exc_to_raise

    class FailingClient:
        def __init__(self, api_key):
            self.models = FailingModels()

    fake_google_mod = py_types.ModuleType("google")
    fake_genai_mod = py_types.ModuleType("google.genai")
    fake_genai_mod.Client = FailingClient
    fake_types_mod = py_types.ModuleType("google.genai.types")
    fake_types_mod.GenerateContentConfig = lambda **kw: py_types.SimpleNamespace(**kw)
    fake_genai_mod.types = fake_types_mod
    fake_google_mod.genai = fake_genai_mod

    orig_key = settings.GEMINI_API_KEY
    orig_prov = settings.LLM_PROVIDER
    try:
        settings.GEMINI_API_KEY = "AIzaFakeTestKeyForUnitTestOnly123456"
        settings.LLM_PROVIDER = "gemini"
        with patch.dict(sys.modules, {"google": fake_google_mod, "google.genai": fake_genai_mod, "google.genai.types": fake_types_mod}):
            adapter = LLMAdapter()
            res = await adapter.generate_json("sys", "usr")
            assert res["provider"] == "local_evidence_engine"
            assert res["fallback_used"] is True
            assert res["error_category"] == expected_category
            assert res["data"] is None
    finally:
        settings.GEMINI_API_KEY = orig_key
        settings.LLM_PROVIDER = orig_prov


def test_ai_status_endpoint_hides_secrets_and_end_to_end_fallback(client: TestClient):
    demo = client.post("/api/v1/auth/demo-login")
    assert demo.status_code == 200
    token = demo.json()["access_token"]
    org_id = demo.json()["organizations"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    project_id = client.get(f"/api/v1/orgs/{org_id}/projects", headers=headers).json()[0]["id"]

    # AI status endpoint must never expose API key
    st = client.get("/api/v1/agents/ai-status", headers=headers)
    assert st.status_code == 200
    body = st.json()
    assert "gemini_model" in body
    assert "api_key_configured" in body
    assert "AIza" not in json.dumps(body)

    # End-to-end LangGraph investigation with fallback active (no key in test env)
    client.post(f"/api/v1/orgs/{org_id}/projects/{project_id}/demo/reset", headers=headers)
    inv = client.post(
        f"/api/v1/orgs/{org_id}/projects/{project_id}/agents/investigate",
        headers=headers,
        json={"prompt": "Investigate why checkout-service is experiencing high latency."},
    )
    assert inv.status_code == 201
    task = inv.json()
    assert task["status"] == "awaiting_approval"
    assert len(task["steps"]) >= 4
    report = task["report_json"]
    assert report["llm_provider"] == "local_evidence_engine"
    assert report["fallback_used"] is True
    assert report["verification_status"] == "VERIFIED"


def test_gemini_cannot_override_independent_verification():
    # Even if Gemini hallucinated "No critical anomalies", VerificationAgent catches contradiction
    hallucinated_report = {
        "root_cause": "No critical anomalies detected.",
        "risk_assessment": "Low — all inspected services are within baseline.",
        "supporting_evidence": ["[Topology] checkout-service is degraded"],
        "source_references": ["query_infrastructure_topology", "query_logs"],
        "operational_memory_matches": [],
    }
    evidence = {
        "query_infrastructure_topology": {"resource_count": 2, "unhealthy_resources": [{"name": "checkout-service", "status": "degraded"}]},
        "query_logs": {"logs": [{"severity": "ERROR", "service": "checkout-service", "message": "timeout"}]},
        "query_metrics": {"latest_metrics": [{"service": "checkout-service", "metric": "latency", "value": 1420}]},
    }
    verified, _ = _verify_report("Investigate checkout-service latency", evidence, hallucinated_report)
    assert verified["verification_status"] == "CONTRADICTORY_EVIDENCE"
    assert verified["contradiction_detected"] is True
