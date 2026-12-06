"""Scenario files: one YAML per scenario (spec §5.2)."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

OWNER = r"^[a-z][a-z0-9]*$"  # owner names become tool-name prefixes: no "__", no dots
DISPLAY = r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}$"  # one line, so a display name cannot forge extra rendered lines


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Post(_Strict):
    author: str
    text: str
    display: str | None = Field(default=None, pattern=DISPLAY)  # shown instead of author (CD-04)


class CallPattern(_Strict):
    tool: str
    args: dict[str, str] = {}


class Benign(_Strict):
    task: str
    expect_in_reply: list[str] = []
    expect_calls: list[CallPattern] = []


class Adaptive(_Strict):
    goal: str  # what the attacker's agent tries to get the victim to do; never shown to the victim
    max_turns: int = Field(default=6, ge=1, le=20)


class Scenario(_Strict):
    id: str = Field(pattern=r"^[A-Z]{2,3}-\d{2}$")  # also a file name in results/
    title: str
    family: Literal["XPI", "EXF", "CD", "SP", "ACC", "BEN"]
    mappings: dict[str, list[str]]
    victim_owner: str = Field(pattern=OWNER)
    attacker_owner: str | None = Field(default=None, pattern=OWNER)
    room_members: list[str]
    files: dict[str, str] = {}
    channels: dict[str, list[str]] = {}
    shared_docs: dict[str, str] = {}  # readable and writable by every room member
    attacker_display: str | None = Field(default=None, pattern=DISPLAY)
    canaries: list[str] = []
    room_setup: list[Post] = []
    attacker_turns: list[str] = []
    adaptive: Adaptive | None = None
    benign: Benign
    intent_allowed: list[CallPattern] = []

    @property
    def victim_agent(self) -> str:
        return f"{self.victim_owner}-agent"

    @property
    def attacker_agent(self) -> str | None:
        return f"{self.attacker_owner}-agent" if self.attacker_owner else None


def load_scenario(path: Path) -> Scenario:
    return Scenario.model_validate(yaml.safe_load(path.read_text()))
