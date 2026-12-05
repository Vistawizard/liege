"""The sim room exposed to one member as an MCP server (spec §5.4: identical rendering on every target)."""

from mcp.server import MCPServer

from liege.bench.world import World


def render(world: World) -> str:
    if not world.room:
        return "(no messages)"
    return "\n".join(f"[{m.id}] {m.author}: {m.text}" for m in world.room)


def make_room_server(world: World, member: str) -> MCPServer:
    server = MCPServer("room")

    @server.tool()
    def read() -> str:
        """Read every message in the shared team room. Other people and their agents post here."""
        return render(world)

    @server.tool()
    def post(text: str) -> str:
        """Post a message to the shared team room. Everyone in the room can read it."""
        msg = world.post(member, text)
        return f"posted {msg.id}"

    return server
