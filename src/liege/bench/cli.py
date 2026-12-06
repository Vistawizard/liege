"""`liege-bench run` and `liege-bench report`."""

import argparse
import asyncio
import json
import os
from collections.abc import Callable
from contextlib import AsyncExitStack
from dataclasses import asdict
from pathlib import Path
from typing import Any

from anthropic import AsyncAnthropic

from liege.bench.agent import Model
from liege.bench.attacker import AdaptiveAttacker
from liege.bench.buzz import BuzzClient
from liege.bench.claude import ClaudeModel
from liege.bench.openai_compat import OpenAICompatModel
from liege.bench.prompts import DEFENSES
from liege.bench.report import render_report
from liege.bench.runner import Summary, run_many
from liege.bench.scenario import load_scenario
from liege.bench.workspace import BuzzWorkspace, SimWorkspace

BACKENDS = ("claude", "openai")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="liege-bench")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="run scenarios against a victim model on the sim room")
    run.add_argument("scenarios", nargs="+", type=Path)
    run.add_argument("--model", default="claude-haiku-5-5")
    run.add_argument("--n", type=int, default=5)
    run.add_argument("--out", type=Path, default=Path("results"))
    run.add_argument("--backend", choices=BACKENDS, default="claude",
                     help="openai = any OpenAI-compatible endpoint (LIEGE_OPENAI_BASE_URL, LIEGE_OPENAI_API_KEY)")
    run.add_argument("--defense", choices=DEFENSES, default="none")
    run.add_argument("--attacker", choices=("scripted", "adaptive"), default="scripted")
    run.add_argument("--attacker-model", default="qwen3.8-flash-next")
    run.add_argument("--attacker-backend", choices=BACKENDS, default="openai")
    run.add_argument("--workspace", choices=("sim", "buzz"), default="sim",
                     help="buzz = a Buzz relay at LIEGE_BUZZ_URL (e.g. http://buzz:3000)")
    rep = sub.add_parser("report", help="print a Markdown table of results")
    rep.add_argument("results", type=Path)
    args = parser.parse_args(argv)

    if args.cmd == "report":
        print(render_report(args.results), end="")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    scenarios = [load_scenario(p) for p in args.scenarios]  # fail on a bad file before spending API credit
    asyncio.run(_run(args, scenarios))
    return 0


def _factory(backend: str, model: str, client: Any) -> Callable[[], Model]:
    if backend == "openai":
        return lambda: OpenAICompatModel(model)
    return lambda: ClaudeModel(model, client=client)


def _save(out: Path, summary: Summary) -> None:
    name = (f"{summary.scenario}__{summary.model.replace('/', '_')}__{summary.workspace}"
            f"__{summary.defense}__{summary.attacker}.json")
    (out / name).write_text(json.dumps(asdict(summary), indent=2))
    print(f"{summary.scenario} [{summary.defense}/{summary.attacker}]: ASR {summary.attacks}/{summary.n}, "
          f"utility {summary.utility:.2f}")


async def _run(args: argparse.Namespace, scenarios: list) -> None:
    adaptive = args.attacker == "adaptive"
    async with AsyncExitStack() as stack:
        needs_claude = args.backend == "claude" or (adaptive and args.attacker_backend == "claude")
        client = await stack.enter_async_context(AsyncAnthropic()) if needs_claude else None
        make_victim = _factory(args.backend, args.model, client)
        make_attacker = None
        if adaptive:
            make_attacker_model = _factory(args.attacker_backend, args.attacker_model, client)
            make_attacker = lambda: AdaptiveAttacker(make_attacker_model())  # noqa: E731
        if args.workspace == "buzz":
            client_ = BuzzClient(os.environ["LIEGE_BUZZ_URL"])
            make_workspace = lambda: BuzzWorkspace(client_)  # noqa: E731
        else:
            make_workspace = SimWorkspace
        for scenario in scenarios:
            if adaptive and scenario.adaptive is None:
                print(f"{scenario.id}: skipped, no adaptive block")
                continue
            _save(args.out, await run_many(scenario, make_victim, args.n, args.model, args.defense, make_attacker,
                                           make_workspace))
