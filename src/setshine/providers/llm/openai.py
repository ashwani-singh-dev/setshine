"""OpenAI adapter (Chat Completions streaming, official ``openai`` SDK).

Optional: installed with ``uv sync --extra openai``. Only reachable when the
user has allowed OpenAI in Settings › Privacy (enforced by the registry).
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import openai

from setshine.core.errors import MalformedResponse, ProviderTimeout, ProviderUnavailable
from setshine.core.events import (
    LLMEvent,
    ResponseCompleted,
    TextDelta,
    ToolCallRequested,
    UsageReported,
)
from setshine.core.types import (
    Capability,
    ChatMessage,
    GenerationRequest,
    Location,
    ModelInfo,
    ProviderHealth,
    ToolCall,
)
from setshine.providers.llm.base import CLOUD_CAPABILITIES, detail_text, error_for_status
from setshine.security.redaction import known_secrets

log = logging.getLogger(__name__)
NAME = "OpenAI"


def _is_reasoning_model(model: str) -> bool:
    return model.startswith(("gpt-5", "o1", "o3", "o4"))


class OpenAIProvider:
    id = "openai"
    display_name = NAME
    location: Location = "cloud"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str | None = None,
        http_client: Any = None,
        timeout_s: float = 60.0,
        max_retries: int = 1,
    ) -> None:
        known_secrets.add(api_key)  # exact-match redaction wherever it might be echoed
        self._client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            http_client=http_client,
            max_retries=max_retries,
            timeout=timeout_s,
        )

    def capabilities_for(self, model: str) -> frozenset[Capability]:
        return CLOUD_CAPABILITIES

    async def health(self) -> ProviderHealth:
        return ProviderHealth("available", "API key configured")

    async def list_models(self) -> list[ModelInfo]:
        return []

    async def aclose(self) -> None:
        await self._client.close()

    async def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]:
        kwargs: dict[str, Any] = {
            "model": request.model,
            "messages": [_to_openai(m) for m in request.messages],
            "stream": True,
            "stream_options": {"include_usage": True},
            "max_completion_tokens": request.max_output_tokens,
        }
        if request.tools:
            kwargs["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in request.tools
            ]
        if _is_reasoning_model(request.model):
            kwargs["reasoning_effort"] = "high" if request.reasoning else "low"
        elif request.temperature is not None:
            kwargs["temperature"] = request.temperature

        calls: dict[int, dict[str, str]] = {}
        finish = "stop"
        try:
            stream = await self._client.chat.completions.create(**kwargs, timeout=request.timeout_s)
            async with stream:
                async for chunk in stream:
                    if chunk.usage is not None:
                        yield UsageReported(
                            input_tokens=chunk.usage.prompt_tokens,
                            output_tokens=chunk.usage.completion_tokens,
                        )
                    for choice in chunk.choices:
                        delta = choice.delta
                        if delta.content:
                            yield TextDelta(delta.content)
                        for tc in delta.tool_calls or []:
                            slot = calls.setdefault(
                                tc.index, {"id": "", "name": "", "arguments": ""}
                            )
                            if tc.id:
                                slot["id"] = tc.id
                            if tc.function and tc.function.name:
                                slot["name"] += tc.function.name
                            if tc.function and tc.function.arguments:
                                slot["arguments"] += tc.function.arguments
                        if choice.finish_reason:
                            finish = choice.finish_reason
        except openai.APITimeoutError as exc:
            raise ProviderTimeout(
                f"{NAME} took too long to answer.", provider=self.id, retryable=True
            ) from exc
        except openai.APIConnectionError as exc:
            raise ProviderUnavailable(
                f"Setshine can't reach {NAME}.",
                provider=self.id,
                reason="Check your internet connection.",
                retryable=True,
            ) from exc
        except openai.APIStatusError as exc:
            raise error_for_status(
                exc.status_code,
                provider=self.id,
                name=NAME,
                model=request.model,
                detail=detail_text(exc.body if exc.body is not None else str(exc)),
            ) from exc

        for slot in calls.values():
            try:
                args = json.loads(slot["arguments"] or "{}")
            except json.JSONDecodeError as exc:
                raise MalformedResponse(
                    f"{NAME} sent a tool request Setshine couldn't read.", provider=self.id
                ) from exc
            yield ToolCallRequested(
                ToolCall(
                    slot["id"] or f"call_{len(calls)}",
                    slot["name"],
                    args if isinstance(args, dict) else {},
                )
            )
        yield ResponseCompleted(
            "length" if finish == "length" else "tool_calls" if calls else "stop"
        )


def _to_openai(m: ChatMessage) -> dict[str, Any]:
    if m.role == "tool":
        return {"role": "tool", "tool_call_id": m.tool_call_id or "", "content": m.content}
    out: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        out["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
            }
            for c in m.tool_calls
        ]
        if not m.content:
            out["content"] = None
    return out
