# SPDX-License-Identifier: Apache-2.0
"""OpenAI-compatible `/v1/chat/completions` adapter exposing the minimal
`sdk.messages.stream(**kwargs)` interface expected by `harness.client.Client`.

Translates Anthropic-format messages, tool schemas, and replies cleanly so the
exact untouched worlds, prompts, seeds, and graders in this repository can run
against OpenAI-compatible local inference servers (Strata / llama.cpp, vLLM,
DeepSeek, Qwen, etc.).
"""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

import httpx


def _to_openai_messages(system: Any, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(system, str) and system.strip():
        out.append({"role": "system", "content": system})
    elif isinstance(system, list):
        parts = [b.get("text", "") for b in system if isinstance(b, dict) and b.get("type") == "text"]
        joined = "\n".join(p for p in parts if p)
        if joined.strip():
            out.append({"role": "system", "content": joined})

    for msg in messages:
        role = msg.get("role")
        content = msg.get("content")
        if role == "user":
            if isinstance(content, str):
                out.append({"role": "user", "content": content})
            elif isinstance(content, list):
                text_parts: list[str] = []
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    btype = block.get("type")
                    if btype == "tool_result":
                        raw = block.get("content", "")
                        if isinstance(raw, list):
                            raw = "\n".join(
                                str(x.get("text", "")) for x in raw if isinstance(x, dict)
                            )
                        out.append(
                            {
                                "role": "tool",
                                "tool_call_id": str(block.get("tool_use_id", "")),
                                "content": str(raw),
                            }
                        )
                    elif btype == "text":
                        text_parts.append(str(block.get("text", "")))
                if text_parts:
                    out.append({"role": "user", "content": "\n".join(text_parts)})
        elif role == "assistant":
            if isinstance(content, str):
                out.append({"role": "assistant", "content": content})
            elif isinstance(content, list):
                text_parts = []
                tool_calls: list[dict[str, Any]] = []
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    btype = block.get("type")
                    if btype == "text":
                        text_parts.append(str(block.get("text", "")))
                    elif btype == "tool_use":
                        tool_calls.append(
                            {
                                "id": str(block.get("id", "")),
                                "type": "function",
                                "function": {
                                    "name": str(block.get("name", "")),
                                    "arguments": json.dumps(
                                        block.get("input") or {}, ensure_ascii=False
                                    ),
                                },
                            }
                        )
                item: dict[str, Any] = {
                    "role": "assistant",
                    "content": "\n".join(text_parts) if text_parts else None,
                }
                if tool_calls:
                    item["tool_calls"] = tool_calls
                out.append(item)
    return out


def _to_openai_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not tools:
        return []
    result: list[dict[str, Any]] = []
    for t in tools:
        result.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
                },
            }
        )
    return result


def _parse_tool_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"_raw": parsed}
    except json.JSONDecodeError:
        return {"_malformed_json": raw}


def _from_openai_response(data: dict[str, Any], requested_model: str) -> dict[str, Any]:
    choice = (data.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    finish = choice.get("finish_reason")

    blocks: list[dict[str, Any]] = []
    reasoning = message.get("reasoning_content") or message.get("reasoning")
    if isinstance(reasoning, str) and reasoning:
        blocks.append({"type": "thinking", "thinking": reasoning, "signature": ""})

    text = message.get("content")
    if isinstance(text, str) and text:
        blocks.append({"type": "text", "text": text})

    tool_calls = message.get("tool_calls") or []
    for idx, tc in enumerate(tool_calls):
        fn = tc.get("function") or {}
        blocks.append(
            {
                "type": "tool_use",
                "id": str(tc.get("id") or f"call_{idx}"),
                "name": str(fn.get("name") or ""),
                "input": _parse_tool_args(fn.get("arguments")),
            }
        )

    if finish == "length":
        stop_reason = "max_tokens"
    elif finish == "tool_calls" or tool_calls:
        stop_reason = "tool_use"
    elif finish in ("stop", None):
        stop_reason = "end_turn"
    else:
        stop_reason = str(finish)

    usage_in = data.get("usage") or {}
    details = usage_in.get("prompt_tokens_details") or {}
    usage = {
        "input_tokens": usage_in.get("prompt_tokens", 0),
        "output_tokens": usage_in.get("completion_tokens", 0),
        "cache_read_input_tokens": details.get("cached_tokens", 0),
        "cache_creation_input_tokens": 0,
    }
    return {
        "id": str(data.get("id") or ""),
        "type": "message",
        "role": "assistant",
        "model": str(data.get("model") or requested_model),
        "content": blocks,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": usage,
    }


@dataclass
class _MessageWrapper:
    payload: dict[str, Any]

    def model_dump(self) -> dict[str, Any]:
        return self.payload


class _FinalStream:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    async def get_final_message(self) -> _MessageWrapper:
        return _MessageWrapper(self._payload)


class _OpenAIMessages:
    def __init__(self, sdk: OpenAICompatSDK) -> None:
        self._sdk = sdk

    @asynccontextmanager
    async def stream(self, **kwargs: Any) -> AsyncIterator[_FinalStream]:
        model = str(kwargs["model"])
        payload: dict[str, Any] = {
            "model": model,
            "messages": _to_openai_messages(kwargs.get("system"), kwargs.get("messages") or []),
            "max_tokens": int(kwargs.get("max_tokens", 4096)),
        }
        if self._sdk.temperature is not None:
            payload["temperature"] = self._sdk.temperature
        tools = _to_openai_tools(kwargs.get("tools"))
        if tools:
            payload["tools"] = tools
            tc = kwargs.get("tool_choice") or {}
            if isinstance(tc, dict) and tc.get("disable_parallel_tool_use"):
                payload["parallel_tool_calls"] = False
        extra_body = kwargs.get("extra_body")
        if isinstance(extra_body, dict):
            payload.update(extra_body)

        resp = await self._sdk._http.post("/chat/completions", json=payload)
        resp.raise_for_status()
        reply = _from_openai_response(resp.json(), model)
        yield _FinalStream(reply)


class OpenAICompatSDK:
    """Drop-in `sdk` for `harness.client.Client` targeting any OpenAI-compatible server."""

    def __init__(
        self,
        base_url: str,
        *,
        api_key: str | None = None,
        timeout_s: float = 300.0,
        temperature: float | None = 1.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        key = api_key or os.environ.get("OPENAI_API_KEY") or "none"
        self._http = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=httpx.Timeout(timeout_s, connect=30.0),
        )
        self.messages = _OpenAIMessages(self)
