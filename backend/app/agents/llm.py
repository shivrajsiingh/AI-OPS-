"""Provider-independent LLM adapter using the official Google Gen AI SDK with automatic local fallback."""

import asyncio
import json
from typing import Any
import httpx

from app.core.config import settings
from app.core.logging import redact_secrets

MAX_EXTERNAL_PAYLOAD_CHARS = 4000


def _classify_gemini_error(exc: Exception) -> tuple[str, str]:
    """Classify Gemini API exceptions into safe, user-readable categories."""
    msg = redact_secrets(str(exc))
    low = msg.lower()
    if isinstance(exc, asyncio.TimeoutError) or "timeout" in low or "timed out" in low:
        return "timeout", "Gemini API request timed out; fell back to local_evidence_engine."
    if "401" in low or "403" in low or "api key" in low or "permission" in low or "unauthenticated" in low:
        return "auth_error", "Gemini authentication failed (invalid or unauthorized API key)."
    if "429" in low or "quota" in low or "resource_exhausted" in low or "rate" in low:
        return "rate_limit", "Gemini API rate limit or free-tier quota exceeded."
    if "404" in low or "not found" in low or "model" in low and ("invalid" in low or "unsupported" in low):
        return "invalid_model", f"Configured Gemini model '{settings.GEMINI_MODEL}' is invalid or unavailable."
    return "network_error", f"Gemini API error: {msg[:180]}"


class LLMAdapter:
    def active_provider(self) -> str:
        pref = (settings.LLM_PROVIDER or settings.AI_PROVIDER or "gemini").lower()
        if pref == "local":
            return "local_evidence_engine"
        if pref == "gemini" and settings.GEMINI_API_KEY:
            return "gemini"
        if pref == "openai" and settings.OPENAI_API_KEY:
            return "openai"
        if pref == "auto":
            if settings.GEMINI_API_KEY:
                return "gemini"
            if settings.OPENAI_API_KEY:
                return "openai"
        return settings.AI_FALLBACK_PROVIDER or "local_evidence_engine"

    def get_ai_status(self) -> dict[str, Any]:
        active = self.active_provider()
        configured = (settings.AI_PROVIDER or settings.LLM_PROVIDER or "gemini").lower()
        key_present = bool(settings.GEMINI_API_KEY)
        return {
            "configured_provider": configured,
            "active_provider": active,
            "fallback_provider": settings.AI_FALLBACK_PROVIDER or "local_evidence_engine",
            "model": settings.GEMINI_MODEL if active == "gemini" else (settings.OPENAI_MODEL if active == "openai" else "deterministic-evidence-v1"),
            "gemini_model": settings.GEMINI_MODEL,
            "api_key_configured": key_present,
            "status": "ready" if active in ("gemini", "openai") else ("fallback_active" if configured == "gemini" and not key_present else "local_only"),
        }

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        safe_system = redact_secrets(system_prompt)
        safe_user = redact_secrets(user_prompt)[:MAX_EXTERNAL_PAYLOAD_CHARS]
        provider = self.active_provider()
        if provider == "gemini":
            return await self._call_gemini(safe_system, safe_user)
        if provider == "openai":
            return await self._call_openai(safe_system, safe_user)
        return {
            "provider": "local_evidence_engine",
            "model": "deterministic-evidence-v1",
            "fallback_used": (settings.AI_PROVIDER or "").lower() == "gemini",
            "fallback_reason": "GEMINI_API_KEY not configured." if not settings.GEMINI_API_KEY else None,
            "error_category": "not_configured" if not settings.GEMINI_API_KEY else None,
            "data": None,
        }

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        try:
            from google import genai
            from google.genai import types

            def _invoke() -> str:
                client = genai.Client(api_key=settings.GEMINI_API_KEY)
                response = client.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
                return response.text or "{}"

            text = await asyncio.wait_for(
                asyncio.to_thread(_invoke),
                timeout=settings.GEMINI_TIMEOUT_SECONDS,
            )
            parsed = json.loads(text)
            return {
                "provider": "gemini",
                "model": settings.GEMINI_MODEL,
                "fallback_used": False,
                "fallback_reason": None,
                "error_category": None,
                "data": parsed,
            }
        except Exception as exc:
            err_cat, err_msg = _classify_gemini_error(exc)
            return {
                "provider": "local_evidence_engine",
                "model": "deterministic-evidence-v1",
                "fallback_used": True,
                "fallback_reason": err_msg,
                "error_category": err_cat,
                "data": None,
            }

    async def _call_openai(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
        payload = {
            "model": settings.OPENAI_MODEL,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
                return {
                    "provider": "openai",
                    "model": settings.OPENAI_MODEL,
                    "fallback_used": False,
                    "fallback_reason": None,
                    "error_category": None,
                    "data": json.loads(text),
                }
        except Exception as exc:
            return {
                "provider": "local_evidence_engine",
                "model": "deterministic-evidence-v1",
                "fallback_used": True,
                "fallback_reason": redact_secrets(str(exc))[:180],
                "error_category": "network_error",
                "data": None,
            }


llm_adapter = LLMAdapter()
