"""Anthropic adapter (Messages API streaming, official ``anthropic`` SDK).

Optional: installed with ``uv sync --extra anthropic``. Only reachable when the
user has allowed Anthropic in Settings › Privacy (enforced by the registry).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

import anthropic

from setshine.core.errors import ProviderTimeout, ProviderUnavailable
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
from setshine.providers.llm.base import (
    CLOUD_CAPABILITIES,
    detail_text,
    error_for_status,
    tool_result_payload,
)
from setshine.security.redaction import known_secrets

log = logging.getLogger(__name__)
NAME = "Anthropic"


class AnthropicProvider:
    id = "anthropic"
    display_name = NAME
    location: Location = "cloud"

    def __init__(
        self,
        *,
        api_key: str,
        http_client: Any = None,
        timeout_s: float = 60.0,
        max_retries: int = 1,
    ) -> None:
        known_secrets.add(api_key)  # exact-match redaction wherever it might be echoed
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key, http_client=http_client, max_retries=max_retries, timeout=timeout_s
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
        system, messages = _to_anthropic(request.messages)
        kwargs: dict[str, Any] = {
            "model": request.model,
            "max_tokens": request.max_output_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
        if request.tools:
            kwargs["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.parameters}
                for t in request.tools
            ]
        try:
            async with self._client.messages.stream(**kwargs, timeout=request.timeout_s) as stream:
                async for event in stream:
                    if event.type == "text":
                        yield TextDelta(event.text)
                final = await stream.get_final_message()
        except anthropic.APITimeoutError as exc:
            raise ProviderTimeout(
                f"{NAME} took too long to answer.", provider=self.id, retryable=True
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderUnavailable(
                f"Setshine can't reach {NAME}.",
                provider=self.id,
                reason="Check your internet connection.",
                retryable=True,
            ) from exc
        except anthropic.APIStatusError as exc:
            raise error_for_status(
                exc.status_code,
                provider=self.id,
                name=NAME,
                model=request.model,
                detail=detail_text(exc.body if exc.body is not None else str(exc)),
            ) from exc

        calls = [b for b in final.content if isinstance(b, anthropic.types.ToolUseBlock)]
        for block in calls:
            args = block.input if isinstance(block.input, dict) else {}
            yield ToolCallRequested(ToolCall(block.id, block.name, args))
        if final.usage is not None:
            yield UsageReported(
                input_tokens=final.usage.input_tokens, output_tokens=final.usage.output_tokens
            )
        reason = final.stop_reason
        yield ResponseCompleted(
            "length" if reason == "max_tokens" else "tool_calls" if calls else "stop"
        )


def _to_anthropic(messages: tuple[ChatMessage, ...]) -> tuple[str, list[dict[str, Any]]]:
    """System text plus alternating user/assistant messages with content blocks."""
    system_parts: list[str] = []
    out: list[dict[str, Any]] = []

    def add(role: str, blocks: list[dict[str, Any]]) -> None:
        if not blocks:
            return
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": blocks})

    for m in messages:
        if m.role == "system":
            system_parts.append(m.content)
        elif m.role == "tool":
            payload = tool_result_payload(m.content)
            add(
                "user",
                [
                    {
                        "type": "tool_result",
                        "tool_use_id": m.tool_call_id or "",
                        "content": [{"type": "text", "text": _compact(payload)}],
                    }
                ],
            )
        elif m.role == "assistant":
            blocks: list[dict[str, Any]] = []
            if m.content:
                blocks.append({"type": "text", "text": m.content})
            for c in m.tool_calls:
                blocks.append(
                    {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
                )
            add("assistant", blocks)
        else:
            add("user", [{"type": "text", "text": m.content}])
    if out and out[0]["role"] != "user":
        out.insert(
            0, {"role": "user", "content": [{"type": "text", "text": "(conversation continues)"}]}
        )
    return "\n\n".join(system_parts), out


def _compact(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False)
