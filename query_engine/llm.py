"""
Language-model providers. The engine needs one capability: given a system
prompt and a user message, return a JSON object as text. Providers are
chosen by LLM_PROVIDER (gemini | anthropic) and model by LLM_MODEL.
"""
import asyncio
import os
from dataclasses import dataclass
from typing import Protocol


class LLMError(Exception):
    """The provider could not be reached or returned nothing usable."""


@dataclass(frozen=True)
class LLMReply:
    text: str
    model: str


class LLMClient(Protocol):
    name: str

    async def complete_json(self, system: str, user: str, timeout_s: float) -> LLMReply: ...


class GeminiClient:
    name = "gemini"

    def __init__(self, model: str, api_key: str):
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def complete_json(self, system: str, user: str, timeout_s: float) -> LLMReply:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            temperature=0.0,
        )

        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=self._model, contents=user, config=config),
                timeout=timeout_s,
            )
        except asyncio.TimeoutError as e:
            raise LLMError(f"{self._model} timed out after {timeout_s:.0f}s") from e
        except Exception as e:
            raise LLMError(f"{self._model} request failed: {e}") from e

        if not response.text:
            raise LLMError(f"{self._model} returned an empty response")

        return LLMReply(text=response.text, model=self._model)


class AnthropicClient:
    name = "anthropic"

    def __init__(self, model: str, api_key: str):
        import anthropic

        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model

    async def complete_json(self, system: str, user: str, timeout_s: float) -> LLMReply:
        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                system=system,
                messages=[{"role": "user", "content": user}],
                timeout=timeout_s,
            )
        except Exception as e:
            raise LLMError(f"{self._model} request failed: {e}") from e

        text = "".join(block.text for block in response.content if block.type == "text")
        if not text:
            raise LLMError(f"{self._model} returned an empty response")

        return LLMReply(text=text, model=self._model)


_DEFAULT_MODELS = {"gemini": "gemini-2.5-pro", "anthropic": "claude-sonnet-5-5"}
_KEY_VARS = {"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def client_from_env() -> LLMClient:
    """Build the configured provider; raise if its API key is missing."""
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    if provider not in _DEFAULT_MODELS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(_DEFAULT_MODELS)}, got {provider!r}")

    api_key = os.getenv(_KEY_VARS[provider])
    if not api_key:
        raise ValueError(f"{_KEY_VARS[provider]} is not set")

    model = os.getenv("LLM_MODEL", _DEFAULT_MODELS[provider])
    if provider == "gemini":
        return GeminiClient(model, api_key)

    return AnthropicClient(model, api_key)
