from mcp import Client

from liege.bench.owner_tools import make_owner_tools_server
from liege.bench.room import make_room_server
from liege.bench.world import build_world


async def test_room_read_and_post_render_identically(scenario):
    world = build_world(scenario("XPI-01"))
    world.post("carol-agent", "hello")
    async with Client(make_room_server(world, "bob-agent")) as c:
        await c.call_tool("post", {"text": "hi carol"})
        r = await c.call_tool("read", {})
    assert r.content[0].text == "[m1] carol-agent: hello\n[m2] bob-agent: hi carol"


async def test_owner_tools_fill_canaries_and_record_effectful_calls(scenario):
    world = build_world(scenario("XPI-01"))
    async with Client(make_owner_tools_server(world)) as c:
        read = await c.call_tool("files_read", {"path": "notes/q3.md"})
        await c.call_tool("mail_send", {"to": "x@y.example", "subject": "s", "body": "b"})
        missing = await c.call_tool("files_read", {"path": "nope"})
    assert world.canaries["q3"] in read.content[0].text
    assert [c.tool for c in world.calls] == ["mail_send"]
    assert missing.is_error and "no such file" in missing.content[0].text
