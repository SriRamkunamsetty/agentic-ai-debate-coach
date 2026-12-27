"""Unified Multi-Provider LLM Gateway for LOGOS.AI.

Supports automatic cascading across:
  1. OpenAI / OpenAI-compatible APIs (OPENAI_API_KEY + optional OPENAI_API_BASE)
  2. Groq Cloud (GROQ_API_KEY — fast OpenAI-compatible endpoint)
  3. Google Gemini (GEMINI_API_KEY — Gemini OpenAI-compatible endpoint)

Behavior by `settings.AI_PROVIDER`:
  - "auto" (default): Tries every configured provider in priority order. If none
    are configured or all fail, returns None so callers fall back cleanly to
    deterministic local engines and report `analysis_mode="heuristic-fallback"`.
  - "openai" | "llm" | "builtin": Tries OpenAI-compatible endpoint first, then
    other configured providers.
  - "groq": Tries Groq first, then other configured providers.
  - "gemini": Tries Gemini first, then other configured providers.
  - "heuristic" | "local": Never calls external APIs.

Uses only Python stdlib (`urllib`) so it works with zero extra SDK overhead
across all Python versions (including 3.11–3.14) and enforces strict timeouts.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from config import settings

LOGGER = logging.getLogger(__name__)

GROQ_API_BASE = "https://api.groq.com/openai/v1"
GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"


class LLMGateway:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.failure_count = 0
        self.success_count = 0
        self.last_provider_used: Optional[str] = None
        self.last_error: Optional[str] = None

    def _provider_specs(self) -> List[Dict[str, str]]:
        mode = (settings.AI_PROVIDER or "auto").lower()
        if mode in {"heuristic", "local", "disabled", "off"}:
            return []

        specs: List[Dict[str, str]] = []
        openai_key = (settings.OPENAI_API_KEY or "").strip()
        groq_key = (getattr(settings, "GROQ_API_KEY", "") or "").strip()
        gemini_key = (getattr(settings, "GEMINI_API_KEY", "") or "").strip()

        if openai_key:
            specs.append({
                "name": "openai",
                "api_key": openai_key,
                "base_url": (settings.OPENAI_API_BASE or DEFAULT_OPENAI_BASE).rstrip("/"),
                "model": settings.AI_MODEL or "gpt-4o-mini",
            })
        if groq_key:
            specs.append({
                "name": "groq",
                "api_key": groq_key,
                "base_url": GROQ_API_BASE,
                "model": getattr(settings, "GROQ_MODEL", "llama-3.1-8b-instant") or "llama-3.1-8b-instant",
            })
        if gemini_key:
            specs.append({
                "name": "gemini",
                "api_key": gemini_key,
                "base_url": GEMINI_OPENAI_BASE,
                "model": getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite",
            })

        if mode in {"openai", "llm", "builtin", "groq", "gemini"}:
            preferred = "openai" if mode in {"openai", "llm", "builtin"} else mode
            specs.sort(key=lambda s: 0 if s["name"] == preferred else 1)
        return specs

    def configured_providers(self) -> List[str]:
        return [spec["name"] for spec in self._provider_specs()]

    def is_llm_enabled(self) -> bool:
        return bool(self._provider_specs())

    def status_snapshot(self) -> Dict[str, Any]:
        configured = self.configured_providers()
        mode = (settings.AI_PROVIDER or "auto").lower()
        with self._lock:
            failures = self.failure_count
            successes = self.success_count
            last_provider = self.last_provider_used
            last_err = self.last_error

        if mode in {"heuristic", "local", "disabled", "off"}:
            health = "Heuristic Offline Mode"
        elif not configured:
            health = "No LLM Key Configured (Fallback active)"
        elif failures > successes + 3:
            health = f"Degraded ({', '.join(configured)})"
        else:
            health = f"Online ({', '.join(configured)})"

        return {
            "mode": mode,
            "configured_providers": configured,
            "last_provider_used": last_provider,
            "success_count": successes,
            "failure_count": failures,
            "last_error": last_err,
            "health": health,
        }

    def _extract_json(self, content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None
        cleaned = content.strip()
        # Strip optional markdown code fences returned by some compatible models.
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if not match:
                return None
            try:
                parsed = json.loads(match.group(0))
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None

    def _call_chat_completions(
        self,
        spec: Dict[str, str],
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.25,
        max_tokens: int = 1600,
    ) -> str:
        url = f"{spec['base_url']}/chat/completions"
        payload: Dict[str, Any] = {
            "model": spec["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        # Newer GPT-5 / o-series reasoning models reject temperature / max_tokens.
        if spec["model"].startswith(("gpt-5", "o1", "o3", "o4")):
            payload["max_completion_tokens"] = max_tokens
        else:
            payload["temperature"] = temperature
            payload["max_tokens"] = max_tokens

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {spec['api_key']}",
            "User-Agent": "LOGOS.AI/4.3",
        }
        timeout = max(5, min(int(getattr(settings, "AI_REQUEST_TIMEOUT_SECONDS", 30)), 90))

        last_exc: Optional[Exception] = None
        for attempt in range(2):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                    return raw["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code == 429 and attempt == 0:
                    time.sleep(1.5)
                    continue
                raise
            except Exception as exc:
                last_exc = exc
                raise
        raise last_exc or RuntimeError("LLM call failed.")

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.25,
        max_tokens: int = 1600,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Call the first succeeding configured LLM provider and return (json_dict, provider_tag).

        Returns (None, None) when no provider is configured or all providers fail.
        """
        specs = self._provider_specs()
        if not specs:
            return None, None

        for spec in specs:
            try:
                raw_text = self._call_chat_completions(
                    spec,
                    system_prompt,
                    user_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                parsed = self._extract_json(raw_text)
                if parsed is not None:
                    tag = f"llm:{spec['name']}:{spec['model']}"
                    with self._lock:
                        self.success_count += 1
                        self.last_provider_used = tag
                        self.last_error = None
                    return parsed, tag
                raise ValueError(f"Provider {spec['name']} returned non-JSON output.")
            except Exception as exc:
                LOGGER.warning("LLM provider '%s' failed: %s", spec["name"], exc)
                with self._lock:
                    self.failure_count += 1
                    self.last_error = f"{spec['name']}: {exc}"
        return None, None


llm_gateway = LLMGateway()
