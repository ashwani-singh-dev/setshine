"""Every language-model adapter must behave the same way for the engine.

Real SDKs, fake servers: responses are recorded wire formats served through
mock HTTP transports, so no network access or paid credits are needed.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Sequence
from typing import Any

import httpx
import httpx2
import pytest

from setshine.core.errors import (
    AuthenticationFailed,
    CapabilityNotSupported,
    MalformedResponse,
    ModelNotFound,
    ProviderError,
    ProviderUnavailable,
    RateLimited,
)
from setshine.core.events import ResponseCompleted, TextDelta, ToolCallRequested, UsageReported
from setshine.core.types import ChatMessage, GenerationRequest, ToolCall, ToolSpec
from setshine.providers.llm.anthropic import AnthropicProvider
from setshine.providers.llm.gemini import GeminiProvider
from setshine.providers.llm.ollama import OllamaProvider
from setshine.providers.llm.openai import OpenAIProvider

TOOL = ToolSpec("get_current_time", "Get the time.", {"type": "object", "properties": {}})
REQ = GenerationRequest(
    model="m",
    messages=(ChatMessage("system", "be brief"), ChatMessage("user", "hi")),
    max_output_tokens=50,
    timeout_s=10,
)


async def collect(provider: Any, request: GenerationRequest = REQ) -> list[Any]:
    return [e async for e in provider.stream(request)]


def sse(events: Sequence[tuple[str | None, Any]]) -> bytes:
    out = []
    for name, data in events:
        body = data if isinstance(data, str) else json.dumps(data)
        out.append((f"event: {name}\n" if name else "") + f"data: {body}\n\n")
    return "".join(out).encode()


# ───────────────────────────────────────── Ollama (NDJSON)

SHOW = {
    "capabilities": ["completion", "tools", "thinking"],
    "model_info": {"x.context_length": 32768},
}


def ollama(
    chat: Callable[[httpx.Request], httpx.Response], show: dict | None = None
) -> OllamaProvider:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/show":
            return httpx.Response(200, json=show or SHOW)
        if req.url.path == "/api/chat":
            return chat(req)
        return httpx.Response(404)

    return OllamaProvider(transport=httpx.MockTransport(handler))


def ndjson(*objs: dict) -> bytes:
    return "\n".join(json.dumps(o) for o in objs).encode()


async def test_ollama_streams_text_usage_and_completion() -> None:
    sent: dict = {}

    def chat(req: httpx.Request) -> httpx.Response:
        sent.update(json.loads(req.content))
        return httpx.Response(
            200,
            content=ndjson(
                {"message": {"content": "Hel"}, "done": False},
                {"message": {"content": "lo", "thinking": "hidden"}, "done": False},
                {
                    "done": True,
                    "done_reason": "stop",
                    "eval_count": 10,
                    "eval_duration": 500_000_000,
                    "prompt_eval_count": 4,
                    "load_duration": 1,
                },
            ),
        )

    events = await collect(ollama(chat))
    assert "".join(e.text for e in events if isinstance(e, TextDelta)) == "Hello"
    usage = next(e for e in events if isinstance(e, UsageReported))
    assert usage.tokens_per_second == pytest.approx(20.0)
    assert isinstance(events[-1], ResponseCompleted)
    assert sent["think"] is False  # reasoning off unless requested, sent only to thinking models
    assert sent["options"]["num_predict"] == 50 and sent["stream"] is True


async def test_ollama_tool_calls_are_parsed_and_tools_require_capability() -> None:
    def chat(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=ndjson(
                {
                    "message": {
                        "content": "",
                        "tool_calls": [{"function": {"name": "get_current_time", "arguments": {}}}],
                    },
                    "done": False,
                },
                {"done": True, "done_reason": "stop"},
            ),
        )

    events = await collect(ollama(chat), GenerationRequest(**{**REQ.__dict__, "tools": (TOOL,)}))
    call = next(e for e in events if isinstance(e, ToolCallRequested)).call
    assert call.name == "get_current_time" and call.id.startswith("call_")
    no_tools = ollama(chat, {"capabilities": ["completion"]})
    with pytest.raises(CapabilityNotSupported):
        await collect(no_tools, GenerationRequest(**{**REQ.__dict__, "tools": (TOOL,)}))


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(404, json={"error": "model not found"}), ModelNotFound),
        (httpx.Response(200, content=b"{not json"), MalformedResponse),
        (
            httpx.Response(200, content=ndjson({"message": {"content": "a"}, "done": False})),
            MalformedResponse,
        ),
        (httpx.Response(200, content=ndjson({"error": "out of memory"})), ProviderError),
        (httpx.Response(500, json={"error": "boom"}), ProviderError),
    ],
)
async def test_ollama_failures_map_to_typed_errors(response: httpx.Response, error: type) -> None:
    with pytest.raises(error):
        await collect(ollama(lambda req: response))


async def test_ollama_unreachable_is_reported_plainly() -> None:
    def refuse(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    provider = OllamaProvider(transport=httpx.MockTransport(refuse))
    with pytest.raises(ProviderUnavailable) as err:
        await collect(provider)
    assert "Ollama" in err.value.title and err.value.action
    assert (await provider.health()).status == "unavailable"


async def test_ollama_cancellation_stops_the_stream() -> None:
    class Slow(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self):
            yield ndjson({"message": {"content": "a"}, "done": False}) + b"\n"
            await asyncio.sleep(10)
            yield b""

        async def aclose(self) -> None:
            Slow.closed = True

    provider = ollama(lambda req: httpx.Response(200, stream=Slow()))

    async def consume() -> None:
        async for _ in provider.stream(REQ):
            pass

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert Slow.closed


# ───────────────────────────────────────── cloud SDKs (SSE)


def client(handler: Callable[[httpx2.Request], httpx2.Response]) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(transport=httpx2.MockTransport(handler))


def openai_ok(req: httpx2.Request) -> httpx2.Response:
    base = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "m"}
    chunks = [
        {
            **base,
            "choices": [
                {
                    "index": 0,
                    "delta": {"role": "assistant", "content": "Hel"},
                    "finish_reason": None,
                }
            ],
        },
        {**base, "choices": [{"index": 0, "delta": {"content": "lo"}, "finish_reason": None}]},
        {
            **base,
            "choices": [
                {
                    "index": 0,
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_a",
                                "type": "function",
                                "function": {"name": "get_current_time", "arguments": "{"},
                            }
                        ]
                    },
                    "finish_reason": None,
                }
            ],
        },
        {
            **base,
            "choices": [
                {
                    "index": 0,
                    "delta": {"tool_calls": [{"index": 0, "function": {"arguments": "}"}}]},
                    "finish_reason": "tool_calls",
                }
            ],
        },
        {
            **base,
            "choices": [],
            "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12},
        },
    ]
    return httpx2.Response(
        200,
        headers={"content-type": "text/event-stream"},
        content=sse([*((None, c) for c in chunks), (None, "[DONE]")]),
    )


def anthropic_ok(req: httpx2.Request) -> httpx2.Response:
    body = sse(
        [
            (
                "message_start",
                {
                    "type": "message_start",
                    "message": {
                        "id": "msg_1",
                        "type": "message",
                        "role": "assistant",
                        "content": [],
                        "model": "m",
                        "stop_reason": None,
                        "stop_sequence": None,
                        "usage": {"input_tokens": 5, "output_tokens": 1},
                    },
                },
            ),
            (
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "text", "text": ""},
                },
            ),
            (
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "text_delta", "text": "Hel"},
                },
            ),
            (
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "text_delta", "text": "lo"},
                },
            ),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            (
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": 1,
                    "content_block": {
                        "type": "tool_use",
                        "id": "toolu_a",
                        "name": "get_current_time",
                        "input": {},
                    },
                },
            ),
            (
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": 1,
                    "delta": {"type": "input_json_delta", "partial_json": "{}"},
                },
            ),
            ("content_block_stop", {"type": "content_block_stop", "index": 1}),
            (
                "message_delta",
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": "tool_use", "stop_sequence": None},
                    "usage": {"output_tokens": 7},
                },
            ),
            ("message_stop", {"type": "message_stop"}),
        ]
    )
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=body)


def gemini_ok(req: httpx2.Request) -> httpx2.Response:
    chunks = [
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "Hel"}]}, "index": 0}]},
        {"candidates": [{"content": {"role": "model", "parts": [{"text": "lo"}]}, "index": 0}]},
        {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {
                                "functionCall": {"name": "get_current_time", "args": {}},
                                "thoughtSignature": "c2lnbmF0dXJl",
                            }
                        ],
                    },
                    "finishReason": "STOP",
                    "index": 0,
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 5,
                "candidatesTokenCount": 7,
                "totalTokenCount": 12,
            },
        },
    ]
    return httpx2.Response(
        200, headers={"content-type": "text/event-stream"}, content=sse([(None, c) for c in chunks])
    )


def make(name: str, handler: Callable[[httpx2.Request], httpx2.Response]) -> Any:
    http = client(handler)
    if name == "openai":
        return OpenAIProvider(api_key="sk-test-key-123456", http_client=http, max_retries=0)
    if name == "anthropic":
        return AnthropicProvider(api_key="sk-ant-test-123456", http_client=http, max_retries=0)
    return GeminiProvider(api_key="AIza-test-key", http_client=http)


OK = {"openai": openai_ok, "anthropic": anthropic_ok, "gemini": gemini_ok}


@pytest.mark.parametrize("name", ["openai", "anthropic", "gemini"])
async def test_cloud_adapters_share_one_event_contract(name: str) -> None:
    events = await collect(
        make(name, OK[name]), GenerationRequest(**{**REQ.__dict__, "tools": (TOOL,)})
    )
    assert "".join(e.text for e in events if isinstance(e, TextDelta)) == "Hello"
    calls = [e.call for e in events if isinstance(e, ToolCallRequested)]
    assert [c.name for c in calls] == ["get_current_time"] and calls[0].arguments == {}
    completed = [e for e in events if isinstance(e, ResponseCompleted)]
    assert len(completed) == 1 and events[-1] is completed[0]
    assert completed[0].finish_reason == "tool_calls"
    assert any(isinstance(e, UsageReported) and e.output_tokens == 7 for e in events)
    if name == "gemini":
        assert calls[0].signature == "c2lnbmF0dXJl"  # echoed back on the next request


def error_body(name: str, status: int, message: str) -> dict:
    if name == "anthropic":
        return {"type": "error", "error": {"type": "error", "message": message}}
    if name == "gemini":
        return {"error": {"code": status, "message": message, "status": "ERR"}}
    return {"error": {"message": message, "type": "error", "code": None}}


@pytest.mark.parametrize("name", ["openai", "anthropic", "gemini"])
@pytest.mark.parametrize(
    ("status", "message", "error"),
    [
        (401, "invalid api key", AuthenticationFailed),
        (404, "model not found", ModelNotFound),
        (429, "You exceeded your current quota", RateLimited),
        (503, "overloaded", ProviderUnavailable),
    ],
)
async def test_cloud_errors_map_to_typed_errors(
    name: str, status: int, message: str, error: type
) -> None:
    def handler(req: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json=error_body(name, status, message))

    with pytest.raises(error) as err:
        await collect(make(name, handler))
    assert err.value.provider == name
    if status == 429:
        assert "credit" in err.value.title  # quota exhaustion is named, not retried


@pytest.mark.parametrize("name", ["openai", "anthropic"])
async def test_api_keys_never_appear_in_errors(name: str) -> None:
    def handler(req: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            400, json=error_body(name, 400, "bad key sk-test-key-123456 in request")
        )

    with pytest.raises(ProviderError) as err:
        await collect(make(name, handler))
    assert "sk-test-key-123456" not in json.dumps(err.value.to_payload())


async def test_tool_history_round_trips_to_each_wire_format() -> None:
    seen: dict[str, dict] = {}

    def recorder(name: str) -> Callable[[httpx2.Request], httpx2.Response]:
        def handler(req: httpx2.Request) -> httpx2.Response:
            seen[name] = json.loads(req.content)
            return OK[name](req)

        return handler

    call = ToolCall("call_a", "get_current_time", {}, "c2lnbmF0dXJl")
    request = GenerationRequest(
        model="m",
        messages=(
            ChatMessage("system", "s"),
            ChatMessage("user", "time?"),
            ChatMessage("assistant", "", tool_calls=(call,)),
            ChatMessage(
                "tool",
                '{"status": "succeeded", "result": {"time": "9:00"}}',
                tool_call_id="call_a",
                name="get_current_time",
            ),
        ),
        tools=(TOOL,),
        timeout_s=10,
    )
    for name in ("openai", "anthropic", "gemini"):
        await collect(make(name, recorder(name)), request)
    assert seen["openai"]["messages"][-1] == {
        "role": "tool",
        "tool_call_id": "call_a",
        "content": '{"status": "succeeded", "result": {"time": "9:00"}}',
    }
    assert seen["anthropic"]["messages"][-1]["content"][0]["type"] == "tool_result"
    gem_parts = [p for c in seen["gemini"]["contents"] for p in c["parts"]]
    assert any("functionResponse" in p for p in gem_parts)
    assert any(p.get("thoughtSignature") == "c2lnbmF0dXJl" for p in gem_parts)
