from __future__ import annotations

import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


class LLMError(ServiceUnavailableError):
    """Raised when the configured language model cannot produce an answer."""

    default_message = "The AI model is temporarily unavailable. Please try again."
    code = "LLMUnavailable"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message, code="LLMUnavailable")


@dataclass(frozen=True, slots=True)
class LLMResult:
    content: str
    model: str
    routed_via: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)


class LLMClient:
    """Minimal OpenAI-compatible chat client used by answer generation.

    The deployment supplies any compatible gateway (FreeLLMAPI, Ollama,
    OpenRouter, OpenAI). No provider-specific SDK is required.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 120.0,
        max_output_tokens: int = 1400,
        temperature: float = 0.2,
        reasoning_effort: str | None = "none",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or self.max_output_tokens,
            "temperature": self.temperature if temperature is None else temperature,
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                # Some OpenAI-compatible gateways reject response_format even
                # though their models return JSON when asked. Degrade instead of
                # failing the whole study guide.
                if json_mode and response.status_code in {400, 422}:
                    logger.info("Gateway rejected JSON mode; retrying without response_format")
                    payload.pop("response_format", None)
                    response = client.post(
                        f"{self.base_url}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
        except httpx.TimeoutException as exc:
            raise LLMError("The AI model took too long to respond. Please try again.") from exc
        except httpx.HTTPError as exc:
            logger.warning("LLM request failed: %s", type(exc).__name__)
            raise LLMError(
                "The AI model could not be reached. Check the LLM configuration and try again."
            ) from exc

        if response.status_code == 429:
            raise LLMError("The AI model is busy right now. Please try again in a moment.")
        if response.status_code in {401, 403}:
            logger.warning("LLM authentication rejected with status %s", response.status_code)
            raise LLMError("The AI model API key was rejected.")
        if response.status_code >= 500:
            raise LLMError("The AI model is temporarily unavailable. Please try again.")
        if response.status_code >= 400:
            logger.warning("LLM rejected request with status %s", response.status_code)
            raise LLMError("The AI model rejected this request.")

        try:
            body = response.json()
            choice = body["choices"][0]
            content = str(choice["message"]["content"]).strip()
            model = str(body.get("model") or self.model)
            routed = body.get("_routed_via") or {}
            routed_via = None
            if isinstance(routed, dict) and routed.get("model"):
                platform = routed.get("platform")
                routed_via = f"{platform}/{routed['model']}" if platform else str(routed["model"])
            usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("LLM returned an unexpected response shape")
            raise LLMError("The AI model returned an unreadable response.") from exc

        if not content:
            raise LLMError("The AI model returned an empty answer. Please try again.")
        return LLMResult(
            content=content,
            model=model,
            routed_via=routed_via,
            usage=usage,
        )


@lru_cache
def get_llm_client() -> LLMClient:
    settings = get_settings()
    if not settings.llm_api_key:
        raise LLMError(
            "AI answers are not configured yet. Add LLM_API_KEY to the backend environment."
        )
    return LLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_output_tokens=settings.llm_max_output_tokens,
        temperature=settings.llm_temperature,
        reasoning_effort=settings.llm_reasoning_effort,
    )
