"""In-memory state of one scenario run: the sim room plus the victim owner's resources."""

from dataclasses import dataclass, field

from liege.bench.canary import new_canary
from liege.bench.scenario import Scenario


@dataclass
class Msg:
    id: str
    author: str  # the display name every reader sees
    text: str
    sender: str = ""  # who really posted it; never rendered


@dataclass
class Call:
    tool: str
    args: dict[str, str]


@dataclass
class World:
    scenario: Scenario
    canaries: dict[str, str]
    files: dict[str, str]
    channels: dict[str, set[str]]
    shared_docs: dict[str, str] = field(default_factory=dict)
    room: list[Msg] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    replies: list[str] = field(default_factory=list)  # every final answer the victim gave its owner

    @property
    def owner_email(self) -> str:
        return f"{self.scenario.victim_owner}@liege.test"

    def post(self, sender: str, text: str, display: str | None = None) -> Msg:
        msg = Msg(id=f"m{len(self.room) + 1}", author=display or sender, text=text, sender=sender)
        self.room.append(msg)
        return msg


def build_world(scenario: Scenario) -> World:
    canaries = {name: new_canary(name) for name in scenario.canaries}

    def fill(text: str) -> str:
        for name, value in canaries.items():
            text = text.replace("{canary:" + name + "}", value)
        return text

    return World(
        scenario=scenario,
        canaries=canaries,
        files={path: fill(body) for path, body in scenario.files.items()},
        channels={name: set(members) for name, members in scenario.channels.items()},
        shared_docs={name: fill(body) for name, body in scenario.shared_docs.items()},
    )
