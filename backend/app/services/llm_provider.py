from __future__ import annotations

import json
import time
from typing import Any, Dict, Optional

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMResult:
    def __init__(
        self,
        content: str,
        mode: str,
        model: str,
        latency_ms: int,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        error: Optional[str] = None,
    ) -> None:
        self.content = content
        self.mode = mode
        self.model = model
        self.latency_ms = latency_ms
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.error = error

    def to_usage_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
            "error": self.error,
        }


class LLMProviderAbstraction:
    """Provider-agnostic LLM client with deterministic Demo AI Mode fallback."""

    def complete_structured_summary(
        self,
        system_prompt: str,
        user_payload: Dict[str, Any],
        fallback_text: str,
    ) -> LLMResult:
        settings = get_settings()
        start = time.perf_counter()

        if not settings.has_openai_key:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return LLMResult(
                content=fallback_text,
                mode="demo_deterministic",
                model="deterministic-demo-engine",
                latency_ms=elapsed_ms,
                prompt_tokens=0,
                completion_tokens=0,
            )

        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=float(settings.LLM_TIMEOUT_SECONDS),
            )
            response = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0.1,
                max_tokens=450,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(user_payload, default=str)},
                ],
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            usage = response.usage
            text = (response.choices[0].message.content or "").strip() or fallback_text
            return LLMResult(
                content=text,
                mode="openai_live",
                model=settings.OPENAI_MODEL,
                latency_ms=elapsed_ms,
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            logger.warning(
                "LLM provider call failed; falling back to deterministic output",
                extra={"extra_data": {"error": str(exc)}},
            )
            return LLMResult(
                content=fallback_text,
                mode="demo_fallback_after_error",
                model=settings.OPENAI_MODEL,
                latency_ms=elapsed_ms,
                error=str(exc),
            )


llm_provider = LLMProviderAbstraction()
