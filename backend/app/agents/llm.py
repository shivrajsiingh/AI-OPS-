"""Provider-independent LLM adapter supporting Gemini, OpenAI-compatible, and local evidence synthesis."""

import json
from typing import Any
import httpx

from app.core.config import settings
from app.core.logging import redact_secrets


class LLMAdapter:
    def active_provider(self) -> str:
        if settings.LLM_PROVIDER == "gemini" and settings.GEMINI_API_KEY:
            return "gemini"
        if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            return "openai"
        if settings.LLM_PROVIDER == "auto":
            if settings.GEMINI_API_KEY:
                return "gemini"
            if settings.OPENAI_API_KEY:
                return "openai"
        return "local_evidence_engine"

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        provider = self.active_provider()
        if provider == "gemini":
            return await self._call_gemini(system_prompt, user_prompt)
        if provider == "openai":
            return await self._call_openai(system_prompt, user_prompt)
        return {"provider": "local_evidence_engine", "raw": None}

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return {"provider": "gemini", "data": json.loads(text)}
        except Exception as exc:
            return {"provider": "local_evidence_engine", "error": redact_secrets(str(exc)), "data": None}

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
                return {"provider": "openai", "data": json.loads(text)}
        except Exception as exc:
            return {"provider": "local_evidence_engine", "error": redact_secrets(str(exc)), "data": None}


llm_adapter = LLMAdapter()
