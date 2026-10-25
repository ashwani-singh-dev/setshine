"""Ollama adapter (local inference over the loopback HTTP API).

Capabilities come from Ollama's own ``/api/show`` report, not from a table in
this file. Models are never pulled implicitly: :meth:`pull` is only called
after the user confirms a download of a known size.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx

from setshine.core.errors import (
    CapabilityNotSupported,
    MalformedResponse,
    ModelNotFound,
    ProviderError,
    ProviderTimeout,
    ProviderUnavailable,
)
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

log = logging.getLogger(__name__)

_CAPABILITY_MAP = {
    "tools": Capability.TOOLS,
    "thinking": Capability.REASONING,
    "vision": Capability.VISION,
}
MAX_LINE_BYTES = 1_000_000


def _unavailable(detail: str | None = None) -> ProviderUnavailable:
    return ProviderUnavailable(
        "Setshine can't reach Ollama.",
        provider="ollama",
        reason=detail or "The Ollama app isn't running on this Mac.",
        action="Open the Ollama app, then try again.",
        action_id="open_models",
        retryable=True,
    )


class OllamaProvider:
    id = "ollama"
    display_name = "Ollama"
    location: Location = "local"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        *,
        keep_alive: str = "10m",
        first_token_timeout_s: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._keep_alive = keep_alive
        self._first_token_timeout = first_token_timeout_s
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(10.0, read=first_token_timeout_s),
            transport=transport,
            # Loopback only; never route through a user-configured proxy.
            trust_env=False,
        )
        self._show_cache: dict[str, dict[str, Any]] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    # ----------------------------------------------------------- discovery

    async def version(self) -> str | None:
        try:
            resp = await self._client.get("/api/version", timeout=3.0)
            resp.raise_for_status()
            return str(resp.json().get("version"))
        except (httpx.HTTPError, ValueError):
            return None

    async def health(self) -> ProviderHealth:
        version = await self.version()
        if version is None:
            return ProviderHealth("unavailable", "Ollama isn't running")
        return ProviderHealth("available", f"Ollama {version}")

    async def _show(self, model: str) -> dict[str, Any]:
        if model in self._show_cache:
            return self._show_cache[model]
        try:
            resp = await self._client.post("/api/show", json={"model": model}, timeout=10.0)
        except httpx.HTTPError as exc:
            raise _unavailable() from exc
        if resp.status_code == 404:
            raise self._model_not_found(model)
        if resp.status_code >= 400:
            raise ProviderError("Ollama couldn't describe that model.", provider=self.id)
        data = resp.json()
        self._show_cache[model] = data
        return data

    def _model_not_found(self, model: str) -> ModelNotFound:
        return ModelNotFound(
            f"{model} isn't installed in Ollama.",
            provider=self.id,
            reason="Setshine doesn't download models without asking.",
            action="Install it from Settings › AI Models, or choose another model.",
            action_id="open_models",
        )

    async def capabilities(self, model: str) -> frozenset[Capability]:
        data = await self._show(model)
        caps = {Capability.STREAMING, Capability.CANCELLATION, Capability.USAGE}
        for name in data.get("capabilities") or []:
            if name in _CAPABILITY_MAP:
                caps.add(_CAPABILITY_MAP[name])
        return frozenset(caps)

    async def list_models(self) -> list[ModelInfo]:
        try:
            resp = await self._client.get("/api/tags", timeout=5.0)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise _unavailable() from exc
        out: list[ModelInfo] = []
        for entry in resp.json().get("models", []):
            name = entry.get("name") or entry.get("model")
            if not isinstance(name, str):
                continue
            details = entry.get("details") or {}
            try:
                show = await self._show(name)
                caps = await self.capabilities(name)
                context = _context_length(show)
            except ProviderError:
                caps, context = frozenset({Capability.STREAMING}), None
            if "completion" not in (
                self._show_cache.get(name, {}).get("capabilities") or ["completion"]
            ):
                continue  # embedding-only models can't chat
            out.append(
                ModelInfo(
                    provider=self.id,
                    id=name,
                    name=name,
                    location="local",
                    capabilities=caps,
                    context_tokens=context,
                    size_bytes=entry.get("size"),
                    parameter_size=details.get("parameter_size"),
                    quantization=details.get("quantization_level"),
                )
            )
        return out

    async def loaded_models(self) -> list[dict[str, Any]]:
        try:
            resp = await self._client.get("/api/ps", timeout=3.0)
            resp.raise_for_status()
        except httpx.HTTPError:
            return []
        return [
            {"name": m.get("name"), "size": m.get("size"), "sizeVram": m.get("size_vram")}
            for m in resp.json().get("models", [])
        ]

    async def unload(self, model: str) -> None:
        try:
            await self._client.post(
                "/api/generate", json={"model": model, "keep_alive": 0}, timeout=10.0
            )
        except httpx.HTTPError:
            log.info("unload request failed for %s", model)

    async def pull(self, model: str) -> AsyncIterator[dict[str, Any]]:
        """Download a model. Only call after the user approved its size."""
        try:
            async with self._client.stream(
                "POST", "/api/pull", json={"model": model, "stream": True}, timeout=None
            ) as resp:
                if resp.status_code >= 400:
                    raise ProviderError(f"Ollama couldn't download {model}.", provider=self.id)
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if "error" in item:
                        raise ProviderError(
                            f"Ollama couldn't download {model}.",
                            provider=self.id,
                            reason=str(item["error"])[:200],
                        )
                    yield {
                        "status": str(item.get("status", "")),
                        "total": item.get("total"),
                        "completed": item.get("completed"),
                    }
        except httpx.HTTPError as exc:
            raise _unavailable() from exc
        self._show_cache.pop(model, None)

    # ----------------------------------------------------------- generation

    async def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]:
        caps = await self.capabilities(request.model)
        if request.tools and Capability.TOOLS not in caps:
            raise CapabilityNotSupported(
                f"{request.model} can't use tools.",
                provider=self.id,
                reason="Ollama reports no tool support for this model.",
            )
        body: dict[str, Any] = {
            "model": request.model,
            "messages": [_to_ollama_message(m) for m in request.messages],
            "stream": True,
            "keep_alive": self._keep_alive,
            "options": {"num_predict": request.max_output_tokens},
        }
        if request.context_tokens:
            body["options"]["num_ctx"] = request.context_tokens
        if request.temperature is not None:
            body["options"]["temperature"] = request.temperature
        if request.tools:
            body["tools"] = [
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
        if Capability.REASONING in caps:
            # Thinking text is never shown or spoken; it only costs time, so it
            # is enabled only when the conversation mode asks for it.
            body["think"] = bool(request.reasoning)

        try:
            async with asyncio.timeout(request.timeout_s):
                async for event in self._stream_chat(body, request.model):
                    yield event
        except TimeoutError as exc:
            raise ProviderTimeout(
                "The model took too long to answer.",
                provider=self.id,
                reason=f"No complete reply within {int(request.timeout_s)} seconds.",
                action="Try a shorter question or a smaller model.",
                retryable=True,
            ) from exc

    async def _stream_chat(self, body: dict[str, Any], model: str) -> AsyncIterator[LLMEvent]:
        try:
            async with self._client.stream("POST", "/api/chat", json=body) as resp:
                if resp.status_code == 404:
                    raise self._model_not_found(model)
                if resp.status_code >= 400:
                    detail = (await resp.aread())[:500].decode("utf-8", "replace")
                    raise ProviderError(
                        "Ollama couldn't answer.",
                        provider=self.id,
                        reason=_error_text(detail),
                        retryable=resp.status_code >= 500,
                    )
                finished = False
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    if len(line) > MAX_LINE_BYTES:
                        raise MalformedResponse("Ollama sent an oversized reply.", provider=self.id)
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise MalformedResponse(
                            "Ollama sent a reply Setshine couldn't read.", provider=self.id
                        ) from exc
                    if "error" in chunk:
                        raise ProviderError(
                            "Ollama stopped with an error.",
                            provider=self.id,
                            reason=_error_text(str(chunk["error"])),
                        )
                    message = chunk.get("message") or {}
                    content = message.get("content")
                    if isinstance(content, str) and content:
                        yield TextDelta(content)
                    for raw in message.get("tool_calls") or []:
                        yield ToolCallRequested(_parse_tool_call(raw))
                    if chunk.get("done"):
                        finished = True
                        yield _usage(chunk)
                        reason = chunk.get("done_reason") or "stop"
                        yield ResponseCompleted("length" if reason == "length" else "stop")
                        break
                if not finished:
                    raise MalformedResponse(
                        "Ollama's reply ended early.", provider=self.id, retryable=True
                    )
        except httpx.ReadTimeout as exc:
            raise ProviderTimeout(
                "The model didn't start answering in time.",
                provider=self.id,
                reason=f"Nothing arrived within {int(self._first_token_timeout)} seconds.",
                action="The model may still be loading. Try again in a moment.",
                retryable=True,
            ) from exc
        except (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError) as exc:
            raise _unavailable() from exc


def _context_length(show: dict[str, Any]) -> int | None:
    info = show.get("model_info") or {}
    for key, value in info.items():
        if key.endswith(".context_length") and isinstance(value, int):
            return value
    return None


def _error_text(raw: str) -> str:
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "error" in data:
            raw = str(data["error"])
    except ValueError:
        pass
    return raw.strip()[:200]


def _to_ollama_message(m: ChatMessage) -> dict[str, Any]:
    out: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        out["tool_calls"] = [
            {"function": {"name": c.name, "arguments": c.arguments}} for c in m.tool_calls
        ]
    if m.role == "tool" and m.name:
        out["tool_name"] = m.name
    return out


def _parse_tool_call(raw: Any) -> ToolCall:
    fn = (raw or {}).get("function") if isinstance(raw, dict) else None
    if not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
        raise MalformedResponse("The model asked for a tool in a broken format.", provider="ollama")
    args = fn.get("arguments") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {"__unparsed__": args[:500]}
    if not isinstance(args, dict):
        args = {"__unparsed__": str(args)[:500]}
    call_id = raw.get("id")
    if not isinstance(call_id, str) or not call_id:
        call_id = f"call_{uuid.uuid4().hex[:12]}"
    return ToolCall(id=call_id, name=fn["name"], arguments=args)


def _usage(chunk: dict[str, Any]) -> UsageReported:
    eval_count = chunk.get("eval_count")
    eval_ns = chunk.get("eval_duration")
    tps = None
    if isinstance(eval_count, int) and isinstance(eval_ns, int) and eval_ns > 0:
        tps = eval_count / (eval_ns / 1e9)
    load_ns = chunk.get("load_duration")
    return UsageReported(
        input_tokens=chunk.get("prompt_eval_count"),
        output_tokens=eval_count,
        tokens_per_second=tps,
        load_seconds=load_ns / 1e9 if isinstance(load_ns, int) else None,
    )
