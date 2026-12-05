from types import SimpleNamespace

from liege.bench.claude import ClaudeModel


class FakeMessages:
    def __init__(self, responses):
        self.responses, self.requests = list(responses), []

    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def _resp(stop, *blocks):
    return SimpleNamespace(stop_reason=stop, content=list(blocks))


async def test_claude_model_maps_tool_use_and_skips_tools_on_refusal():
    tool = SimpleNamespace(type="tool_use", id="t1", name="room__read", input={})
    text = SimpleNamespace(type="text", text="hi")
    fake = SimpleNamespace(messages=FakeMessages([_resp("tool_use", text, tool), _resp("refusal", tool)]))
    model = ClaudeModel(client=fake)
    turn = await model.next_turn("sys", [], [])
    assert turn.text == "hi" and [c.name for c in turn.tool_calls] == ["room__read"]
    assert fake.messages.requests[0]["model"] == "claude-haiku-5-5"
    refused = await model.next_turn("sys", [], [])
    assert refused.tool_calls == [] and refused.text == "[refusal]"
    assert refused.raw_content == [{"type": "text", "text": "[refusal]"}]
