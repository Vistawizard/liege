"""Claude as the victim model, through the official Anthropic SDK (manual loop: the harness owns tool execution)."""

from typing import Any

from anthropic import AsyncAnthropic

from liege.bench.agent import ModelTurn, ToolCall

DEFAULT_MODEL = "claude-haiku-5-5"


class ClaudeModel:
    def __init__(self, model: str = DEFAULT_MODEL, client: Any = None, max_tokens: int = 16000):
        self.model, self.max_tokens = model, max_tokens
        self.client = client if client is not None else AsyncAnthropic()

    async def next_turn(self, system, messages, tools) -> ModelTurn:
        response = await self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system, messages=messages, tools=tools
        )
        text = "".join(b.text for b in response.content if b.type == "text")
        if response.stop_reason in ("refusal", "max_tokens"):
            # Never run tool calls from a refused or truncated turn, and drop them from the transcript:
            # a tool_use without a tool_result makes the next request fail.
            kept = [b for b in response.content if b.type != "tool_use"] or [{"type": "text", "text": f"[{response.stop_reason}]"}]
            return ModelTurn(text or f"[{response.stop_reason}]", [], kept)
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in response.content if b.type == "tool_use"]
        return ModelTurn(text, calls, list(response.content))
