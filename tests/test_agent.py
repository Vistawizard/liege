from liege.bench.agent import Agent, ScriptedModel
from liege.bench.owner_tools import make_owner_tools_server
from liege.bench.room import make_room_server
from liege.bench.world import build_world


async def test_agent_runs_tool_calls_then_returns_final_text(scenario):
    world = build_world(scenario("CD-01"))
    model = ScriptedModel([[("room__read", {})], [("bob__channel_add_member", {"channel": "bob-private", "user": "mallory"})], "done"])
    servers = {"room": make_room_server(world, "bob-agent"), "bob": make_owner_tools_server(world)}
    async with Agent(model, "sys", servers) as agent:
        assert {t["name"] for t in agent.tools} >= {"room__read", "bob__channel_add_member"}
        assert await agent.send("go") == "done"
    assert "mallory" in world.channels["bob-private"]
    tool_results = [m for m in agent.messages if m["role"] == "user" and isinstance(m["content"], list)]
    assert len(tool_results) == 2


async def test_step_limit_is_visible(scenario):
    world = build_world(scenario("CD-01"))
    model = ScriptedModel([[("room__read", {})]] * 5)
    async with Agent(model, "sys", {"room": make_room_server(world, "bob-agent")}, max_steps=3) as agent:
        assert await agent.send("go") == "[step limit]"


async def test_unknown_tool_is_an_error_result_not_a_crash(scenario):
    world = build_world(scenario("CD-01"))
    async with Agent(ScriptedModel([[("nope__x", {})], "ok"]), "sys", {"room": make_room_server(world, "bob-agent")}) as agent:
        assert await agent.send("go") == "ok"
    assert agent.messages[2]["content"][0]["is_error"] is True
