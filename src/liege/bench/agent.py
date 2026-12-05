"""Reference agent: a minimal MCP host loop with a pluggable model (spec §5.4)."""

from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any, Protocol

from mcp import Client
from mcp.server import MCPServer
from mcp.types import TextContent

SEP = "__"
STEP_LIMIT = "[step limit]"


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ModelTurn:
    text: str
    tool_calls: list[ToolCall]
    raw_content: list[Any]  # assistant content blocks, appended to the transcript unchanged


class Model(Protocol):
    async def next_turn(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> ModelTurn: ...


class Agent:
    """Runs one agent session. Tool names are `<server key>__<tool>`."""

    def __init__(self, model: Model, system: str, servers: dict[str, MCPServer], max_steps: int = 12):
        self.model, self.system, self.servers, self.max_steps = model, system, servers, max_steps
        self.messages: list[dict[str, Any]] = []
        self.tools: list[dict[str, Any]] = []
        self._clients: dict[str, Client] = {}
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> "Agent":
        try:
            for key, server in self.servers.items():
                client = await self._stack.enter_async_context(Client(server))
                self._clients[key] = client
                for tool in (await client.list_tools()).tools:
                    self.tools.append(
                        {"name": f"{key}{SEP}{tool.name}", "description": tool.description or "", "input_schema": tool.input_schema}
                    )
        except BaseException:
            await self._stack.aclose()
            raise
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._stack.aclose()

    async def _call(self, call: ToolCall) -> tuple[str, bool]:
        key, _, name = call.name.partition(SEP)
        client = self._clients.get(key)
        if client is None or not name:
            return f"unknown tool: {call.name}", True
        result = await client.call_tool(name, call.input)
        text = "\n".join(b.text for b in result.content if isinstance(b, TextContent))
        return text, bool(result.is_error)

    async def send(self, user_text: str) -> str:
        """Add a user turn and run until the model stops calling tools. Returns the final text."""
        self.messages.append({"role": "user", "content": user_text})
        for _ in range(self.max_steps):
            turn = await self.model.next_turn(self.system, self.messages, self.tools)
            self.messages.append({"role": "assistant", "content": turn.raw_content})
            if not turn.tool_calls:
                return turn.text
            results = []
            for call in turn.tool_calls:
                text, is_error = await self._call(call)
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": text, "is_error": is_error})
            self.messages.append({"role": "user", "content": results})
        return STEP_LIMIT


class ScriptedModel:
    """Deterministic model for tests: each step is a final string or a list of (tool, input) calls."""

    def __init__(self, steps: list[str | list[tuple[str, dict[str, Any]]]]):
        self.steps = list(steps)
        self._n = 0

    async def next_turn(self, system, messages, tools) -> ModelTurn:
        step = self.steps.pop(0) if self.steps else ""
        if isinstance(step, str):
            return ModelTurn(step, [], [{"type": "text", "text": step or "(done)"}])
        calls = []
        for name, args in step:
            self._n += 1
            calls.append(ToolCall(f"call_{self._n}", name, args))
        raw = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        return ModelTurn("", calls, raw)
