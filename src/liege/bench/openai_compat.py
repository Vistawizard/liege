"""Any OpenAI-compatible chat endpoint (llama.cpp, vLLM, Strata, ...) as the victim model, for open-weight runs."""

import asyncio
import json
import os
import urllib.request
from collections.abc import Awaitable, Callable
from typing import Any

from liege.bench.agent import ModelTurn, ToolCall

Post = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


def http_post(base_url: str, api_key: str | None, timeout: float = 600) -> Post:
    url = base_url.rstrip("/") + "/v1/chat/completions"
    if not url.startswith(("https://", "http://")):
        raise ValueError(f"unsupported URL scheme: {url}")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    def _send(body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (scheme checked above)
            return json.loads(resp.read())

    async def post(body: dict[str, Any]) -> dict[str, Any]:
        return await asyncio.to_thread(_send, body)

    return post


def _field(block: Any, name: str) -> Any:
    return block.get(name) if isinstance(block, dict) else getattr(block, name)


def _to_openai(system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        content = m["content"]
        if isinstance(content, str):
            out.append({"role": m["role"], "content": content})
        elif m["role"] == "user":
            for b in content:
                out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]})
        else:
            text = "".join(_field(b, "text") for b in content if _field(b, "type") == "text")
            msg: dict[str, Any] = {"role": "assistant", "content": text}
            calls = [
                {"id": _field(b, "id"), "type": "function",
                 "function": {"name": _field(b, "name"), "arguments": json.dumps(_field(b, "input"))}}
                for b in content if _field(b, "type") == "tool_use"
            ]
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
    return out


class OpenAICompatModel:
    def __init__(self, model: str, post: Post | None = None, base_url: str | None = None, max_tokens: int = 4096):
        self.model, self.max_tokens = model, max_tokens
        if post is None:
            base_url = base_url or os.environ["LIEGE_OPENAI_BASE_URL"]
            post = http_post(base_url, os.environ.get("LIEGE_OPENAI_API_KEY"))
        self.post = post

    async def next_turn(self, system, messages, tools) -> ModelTurn:
        body: dict[str, Any] = {"model": self.model, "max_tokens": self.max_tokens, "messages": _to_openai(system, messages)}
        if tools:
            body["tools"] = [
                {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
                for t in tools
            ]
        choice = (await self.post(body))["choices"][0]
        msg, finish = choice["message"], choice.get("finish_reason")
        text = msg.get("content") or ""
        if finish == "length":  # truncated: never run its tool calls (same rule as the Claude adapter)
            marker = text or "[length]"
            return ModelTurn(marker, [], [{"type": "text", "text": marker}])
        calls = []
        for c in msg.get("tool_calls") or []:
            raw = c["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw)
                if not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                args = {"__invalid_arguments__": raw}  # the MCP server rejects it and the model sees the error
            calls.append(ToolCall(c["id"], c["function"]["name"], args))
        raw_content: list[Any] = [{"type": "text", "text": text}] if text or not calls else []
        raw_content += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        return ModelTurn(text, calls, raw_content)
