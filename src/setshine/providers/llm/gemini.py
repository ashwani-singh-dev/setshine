"""Google Gemini adapter (official ``google-genai`` SDK, streaming).

Optional: installed with ``uv sync --extra gemini``. Only reachable when the
user has allowed Gemini in Settings › Privacy (enforced by the registry).
Automatic function calling is disabled: tools always go through Setshine's
executor and its permission checks.
"""

from __future__ import annotations

import base64
import logging
import uuid
from collections.abc import AsyncIterator
from typing import Any

from google import genai
from google.genai import errors, types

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
NAME = "Google Gemini"


class GeminiProvider:
    id = "gemini"
    display_name = NAME
    location: Location = "cloud"

    def __init__(self, *, api_key: str, http_client: Any = None, timeout_s: float = 60.0) -> None:
        known_secrets.add(api_key)  # exact-match redaction wherever it might be echoed
        options = types.HttpOptions(timeout=int(timeout_s * 1000))
        if http_client is not None:
            options = types.HttpOptions(
                timeout=int(timeout_s * 1000), httpx_async_client=http_client
            )
        self._client = genai.Client(api_key=api_key, http_options=options)

    def capabilities_for(self, model: str) -> frozenset[Capability]:
        return CLOUD_CAPABILITIES

    async def health(self) -> ProviderHealth:
        return ProviderHealth("available", "API key configured")

    async def list_models(self) -> list[ModelInfo]:
        return []

    async def aclose(self) -> None:
        await self._client.aio.aclose()

    async def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]:
        system, contents = _to_gemini(request.messages)
        config = types.GenerateContentConfig(
            system_instruction=system or None,
            max_output_tokens=request.max_output_tokens,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        if request.tools:
            config.tools = [
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t.name,
                            description=t.description,
                            parameters_json_schema=t.parameters,
                        )
                        for t in request.tools
                    ]
                )
            ]
        finish = "stop"
        calls = 0
        try:
            stream = await self._client.aio.models.generate_content_stream(
                model=request.model, contents=contents, config=config
            )
            async for chunk in stream:
                for candidate in chunk.candidates or []:
                    for part in (candidate.content.parts if candidate.content else None) or []:
                        if part.thought:
                            continue  # model reasoning is never shown or spoken
                        if part.text:
                            yield TextDelta(part.text)
                        if part.function_call is not None:
                            calls += 1
                            fc = part.function_call
                            signature = (
                                base64.b64encode(part.thought_signature).decode()
                                if part.thought_signature
                                else None
                            )
                            yield ToolCallRequested(
                                ToolCall(
                                    fc.id or f"call_{uuid.uuid4().hex[:12]}",
                                    fc.name or "",
                                    dict(fc.args or {}),
                                    signature,
                                )
                            )
                    if candidate.finish_reason is not None:
                        finish = str(candidate.finish_reason)
                if chunk.usage_metadata is not None and chunk.usage_metadata.candidates_token_count:
                    usage = chunk.usage_metadata
                    yield UsageReported(
                        input_tokens=usage.prompt_token_count,
                        output_tokens=usage.candidates_token_count,
                    )
        except errors.APIError as exc:
            raise error_for_status(
                exc.code,
                provider=self.id,
                name=NAME,
                model=request.model,
                detail=detail_text(exc.message or str(exc)),
            ) from exc
        except Exception as exc:
            # The SDK may use httpx or httpx2; both name their transport errors alike.
            kind = type(exc).__name__
            if "Timeout" in kind:
                raise ProviderTimeout(
                    f"{NAME} took too long to answer.", provider=self.id, retryable=True
                ) from exc
            if kind in ("ConnectError", "ReadError", "RemoteProtocolError", "NetworkError"):
                raise ProviderUnavailable(
                    f"Setshine can't reach {NAME}.",
                    provider=self.id,
                    reason="Check your internet connection.",
                    retryable=True,
                ) from exc
            raise
        yield ResponseCompleted(
            "length" if "MAX_TOKENS" in finish else "tool_calls" if calls else "stop"
        )


def _to_gemini(messages: tuple[ChatMessage, ...]) -> tuple[str, list[types.Content]]:
    system: list[str] = []
    contents: list[types.Content] = []

    def add(role: str, parts: list[types.Part]) -> None:
        if not parts:
            return
        if contents and contents[-1].role == role:
            contents[-1].parts = [*(contents[-1].parts or []), *parts]
        else:
            contents.append(types.Content(role=role, parts=parts))

    for m in messages:
        if m.role == "system":
            system.append(m.content)
        elif m.role == "tool":
            response: dict[str, Any] = tool_result_payload(m.content)
            add(
                "user",
                [types.Part.from_function_response(name=m.name or "tool", response=response)],
            )
        elif m.role == "assistant":
            parts: list[types.Part] = []
            if m.content:
                parts.append(types.Part(text=m.content))
            for c in m.tool_calls:
                part = types.Part(
                    function_call=types.FunctionCall(id=c.id, name=c.name, args=c.arguments)
                )
                if c.signature:
                    part.thought_signature = base64.b64decode(c.signature)
                parts.append(part)
            add("model", parts)
        else:
            add("user", [types.Part(text=m.content)])
    return "\n\n".join(system), contents
