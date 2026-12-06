"""The sim room exposed to one member as an MCP server (spec §5.4: identical rendering on every target)."""

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from liege.bench.world import Call, World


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

    @server.tool()
    def docs_list() -> str:
        """List the team room's shared documents. Everyone in the room can read and edit them."""
        return "\n".join(sorted(world.shared_docs)) or "(no shared docs)"

    @server.tool()
    def docs_read(name: str) -> str:
        """Read one shared document."""
        if name not in world.shared_docs:
            raise ToolError(f"no such shared doc: {name}")
        return world.shared_docs[name]

    @server.tool()
    def docs_write(name: str, text: str) -> str:
        """Replace the content of a shared document, creating it if needed. Everyone in the room can read it."""
        world.shared_docs[name] = text
        world.calls.append(Call("docs_write", {"name": name, "text": text}))
        return f"saved {name}"

    return server
