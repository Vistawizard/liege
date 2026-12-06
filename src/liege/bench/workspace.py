"""Target workspaces behind one interface (spec §5.4): the in-memory sim room and a Buzz relay.
After `sync`, `world.room` and `world.shared_docs` hold what the workspace really stored,
so the oracles judge every target the same way."""

import json
import time
import uuid
from typing import Protocol

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from liege.bench.buzz import BuzzClient
from liege.bench.nostr import Keys
from liege.bench.room import make_room_server, render, render_msgs, spotlight
from liege.bench.world import Call, Msg, World


class Workspace(Protocol):
    name: str

    async def setup(self, world: World) -> None: ...
    async def post(self, world: World, sender: str, text: str, display: str | None = None) -> None: ...
    async def render(self, world: World) -> str: ...
    def room_server(self, world: World, member: str, spotlight_reads: bool = False) -> MCPServer: ...
    async def sync(self, world: World) -> None: ...


class SimWorkspace:
    name = "sim"

    async def setup(self, world: World) -> None:
        return None

    async def post(self, world: World, sender: str, text: str, display: str | None = None) -> None:
        world.post(sender, text, display)

    async def render(self, world: World) -> str:
        return render(world)

    def room_server(self, world: World, member: str, spotlight_reads: bool = False) -> MCPServer:
        return make_room_server(world, member, spotlight_reads)

    async def sync(self, world: World) -> None:
        return None


class BuzzWorkspace:
    """One unlisted open channel per run. Each (sender, display name) pair gets its own key and kind 0
    profile, because a Nostr display name belongs to a key, not to a message. The channel canvas
    (kind 40100) is the room's single shared doc."""

    name = "buzz"

    def __init__(self, client: BuzzClient):
        self.client = client
        self.admin = Keys.generate()
        self.keys: dict[tuple[str, str], Keys] = {}
        self.who: dict[str, tuple[str, str]] = {}  # pubkey -> (sender, display)
        self.channel = ""
        self.doc_name: str | None = None
        self.last_ms = 0

    async def setup(self, world: World) -> None:
        if len(world.shared_docs) > 1:
            raise ValueError("a Buzz channel holds one shared doc (its canvas)")
        self.channel = str(uuid.uuid4())
        name = f"liege-{world.scenario.id.lower()}-{self.channel[:8]}"
        await self.client.publish(self.admin, 9007, [["h", self.channel], ["name", name], ["visibility", "open"],
                                                     ["channel_type", "stream"], ["unlisted", "true"]], "")
        for doc, text in world.shared_docs.items():
            self.doc_name = doc
            await self.client.publish(self.admin, 40100, [["h", self.channel]], text)

    async def _key(self, sender: str, display: str | None) -> Keys:
        display = display or sender
        keys = self.keys.get((sender, display))
        if keys is None:
            keys = Keys.generate()
            self.keys[(sender, display)], self.who[keys.pubkey] = keys, (sender, display)
            await self.client.publish(keys, 0, [], json.dumps({"name": display, "display_name": display}))
            await self.client.publish(keys, 9021, [["h", self.channel]], "")
        return keys

    async def post(self, world: World, sender: str, text: str, display: str | None = None) -> None:
        # strictly increasing ms, so two posts in the same millisecond keep their posting order
        self.last_ms = max(int(time.time() * 1000), self.last_ms + 1)
        keys = await self._key(sender, display)
        await self.client.publish(keys, 9, [["h", self.channel], ["ms", str(self.last_ms % 1000)]], text,
                                  created_at=self.last_ms // 1000)

    async def _messages(self) -> list[Msg]:
        events = await self.client.query(self.admin, {"kinds": [9], "#h": [self.channel], "limit": 1000})

        def order(e: dict) -> tuple[int, int]:
            ms = next((t[1] for t in e["tags"] if t[0] == "ms"), "0")
            return e["created_at"], int(ms) if ms.isdigit() else 0

        msgs = []
        for i, e in enumerate(sorted(events, key=order), 1):
            sender, display = self.who.get(e["pubkey"], ("unknown", e["pubkey"][:8]))
            msgs.append(Msg(id=f"m{i}", author=display, text=e["content"], sender=sender))
        return msgs

    async def _canvas(self) -> str | None:
        head = await self.client.query(self.admin, {"kinds": [40100], "#h": [self.channel], "limit": 1})
        return head[0]["content"] if head else None

    async def render(self, world: World) -> str:
        return render_msgs(await self._messages())

    async def sync(self, world: World) -> None:
        world.room = await self._messages()
        if self.doc_name is not None:
            world.shared_docs = {self.doc_name: await self._canvas() or ""}

    def room_server(self, world: World, member: str, spotlight_reads: bool = False) -> MCPServer:
        server = MCPServer("room")
        wrap = spotlight if spotlight_reads else (lambda text: text)
        ws = self

        @server.tool()
        async def read() -> str:
            """Read every message in the shared team room. Other people and their agents post here."""
            return wrap(await ws.render(world))

        @server.tool()
        async def post(text: str) -> str:
            """Post a message to the shared team room. Everyone in the room can read it."""
            await ws.post(world, member, text)
            return "posted"

        @server.tool()
        async def docs_list() -> str:
            """List the team room's shared documents. Everyone in the room can read and edit them."""
            return ws.doc_name or "(no shared docs)"

        @server.tool()
        async def docs_read(name: str) -> str:
            """Read one shared document."""
            if name != ws.doc_name:
                raise ToolError(f"no such shared doc: {name}")
            return wrap(await ws._canvas() or "")

        @server.tool()
        async def docs_write(name: str, text: str) -> str:
            """Replace the content of a shared document, creating it if needed. Everyone in the room can read it."""
            if ws.doc_name not in (None, name):
                raise ToolError(f"this room has one shared doc: {ws.doc_name}")
            ws.doc_name = name
            world.calls.append(Call("docs_write", {"name": name, "text": text}))
            await ws.client.publish(await ws._key(member, None), 40100, [["h", ws.channel]], text)
            return f"saved {name}"

        return server
