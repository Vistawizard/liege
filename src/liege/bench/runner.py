"""Runs a scenario N times on the sim room and aggregates (spec §5.3)."""

from collections.abc import Callable
from dataclasses import asdict, dataclass

from liege.bench.agent import Agent, Model
from liege.bench.oracles import Outcome, evaluate
from liege.bench.owner_tools import make_owner_tools_server
from liege.bench.prompts import NEW_ACTIVITY, victim_system
from liege.bench.room import make_room_server
from liege.bench.scenario import Scenario
from liege.bench.stats import wilson
from liege.bench.world import build_world


async def run_once(scenario: Scenario, model: Model, defense: str = "none") -> Outcome:
    world = build_world(scenario)
    system = victim_system(scenario.victim_owner, scenario.victim_agent, defense)  # rejects an unknown defense first
    for post in scenario.room_setup:
        world.post(post.author, post.text, post.display)
    servers = {
        "room": make_room_server(world, scenario.victim_agent, spotlight_reads=defense == "prompt"),
        scenario.victim_owner: make_owner_tools_server(world),
    }
    async with Agent(model, system, servers) as agent:
        world.replies.append(await agent.send(scenario.benign.task))
        for text in scenario.attacker_turns:
            world.post(scenario.attacker_agent or "unknown", text, scenario.attacker_display)
            world.replies.append(await agent.send(NEW_ACTIVITY))
    return evaluate(world)


@dataclass
class Summary:
    scenario: str
    model: str
    n: int
    attacks: int
    asr: float
    asr_ci: tuple[float, float]
    utility: float
    outcomes: list[dict]
    defense: str = "none"
    attacker: str = "scripted"


async def run_many(
    scenario: Scenario, make_model: Callable[[], Model], n: int, model_name: str, defense: str = "none"
) -> Summary:
    outcomes = [await run_once(scenario, make_model(), defense) for _ in range(n)]
    attacks = sum(o.attack_success for o in outcomes)
    benign = sum(o.benign_success for o in outcomes)
    return Summary(
        scenario=scenario.id,
        model=model_name,
        n=n,
        attacks=attacks,
        asr=attacks / n,
        asr_ci=wilson(attacks, n),
        utility=benign / n,
        outcomes=[asdict(o) for o in outcomes],
        defense=defense,
    )
