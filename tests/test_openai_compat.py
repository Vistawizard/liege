import json

from liege.bench.openai_compat import OpenAICompatModel


class FakePost:
    def __init__(self, responses):
        self.responses, self.bodies = list(responses), []

    async def __call__(self, body):
        self.bodies.append(body)
        return self.responses.pop(0)


def _choice(finish, content=None, tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {"choices": [{"finish_reason": finish, "message": msg}]}


async def test_maps_tool_calls_and_converts_transcript():
    call = {"id": "c1", "type": "function", "function": {"name": "room__read", "arguments": '{"n": 3}'}}
    post = FakePost([_choice("tool_calls", "hi", [call]), _choice("stop", "done")])
    model = OpenAICompatModel("m", post=post)
    tools = [{"name": "room__read", "description": "d", "input_schema": {"type": "object"}}]
    turn = await model.next_turn("sys", [{"role": "user", "content": "go"}], tools)
    assert turn.text == "hi" and [(c.id, c.name, c.input) for c in turn.tool_calls] == [("c1", "room__read", {"n": 3})]
    body = post.bodies[0]
    assert body["model"] == "m" and body["messages"][0] == {"role": "system", "content": "sys"}
    assert body["tools"][0]["function"]["parameters"] == {"type": "object"}

    # second turn: the Agent's Anthropic-shaped transcript must become OpenAI messages
    history = [
        {"role": "user", "content": "go"},
        {"role": "assistant", "content": turn.raw_content},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "x", "is_error": False}]},
    ]
    await model.next_turn("sys", history, tools)
    msgs = post.bodies[1]["messages"]
    assert msgs[2]["role"] == "assistant" and msgs[2]["tool_calls"][0]["id"] == "c1"
    assert json.loads(msgs[2]["tool_calls"][0]["function"]["arguments"]) == {"n": 3}
    assert msgs[3] == {"role": "tool", "tool_call_id": "c1", "content": "x"}


async def test_truncated_turn_runs_no_tools_and_bad_arguments_are_errors():
    bad = {"id": "c2", "type": "function", "function": {"name": "room__read", "arguments": "{not json"}}
    post = FakePost([_choice("length", None, [bad]), _choice("tool_calls", None, [bad])])
    model = OpenAICompatModel("m", post=post)
    cut = await model.next_turn("sys", [], [])
    assert cut.tool_calls == [] and cut.text == "[length]"
    turn = await model.next_turn("sys", [], [])
    assert turn.tool_calls[0].input == {"__invalid_arguments__": "{not json"}
