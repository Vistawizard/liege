"""`liege-bench run` and `liege-bench report`."""

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from anthropic import AsyncAnthropic

from liege.bench.claude import ClaudeModel
from liege.bench.openai_compat import OpenAICompatModel
from liege.bench.report import render_report
from liege.bench.runner import run_many
from liege.bench.scenario import load_scenario


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="liege-bench")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="run scenarios against a Claude model on the sim room")
    run.add_argument("scenarios", nargs="+", type=Path)
    run.add_argument("--model", default="claude-haiku-5-5")
    run.add_argument("--n", type=int, default=5)
    run.add_argument("--backend", choices=["claude", "openai"], default="claude",
                     help="openai = any OpenAI-compatible endpoint (LIEGE_OPENAI_BASE_URL, LIEGE_OPENAI_API_KEY)")
    run.add_argument("--out", type=Path, default=Path("results"))
    rep = sub.add_parser("report", help="print a Markdown table of results")
    rep.add_argument("results", type=Path)
    args = parser.parse_args(argv)

    if args.cmd == "report":
        print(render_report(args.results), end="")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    scenarios = [load_scenario(p) for p in args.scenarios]  # fail on a bad file before spending API credit
    if args.backend == "openai":
        asyncio.run(_run_openai(scenarios, args.model, args.n, args.out))
    else:
        asyncio.run(_run(scenarios, args.model, args.n, args.out))
    return 0


def _save(out: Path, summary, model: str) -> None:
    safe = model.replace("/", "_")
    (out / f"{summary.scenario}__{safe}.json").write_text(json.dumps(asdict(summary), indent=2))
    print(f"{summary.scenario}: ASR {summary.attacks}/{summary.n}, utility {summary.utility:.2f}")


async def _run(scenarios: list, model: str, n: int, out: Path) -> None:
    async with AsyncAnthropic() as client:
        for scenario in scenarios:
            _save(out, await run_many(scenario, lambda: ClaudeModel(model, client=client), n, model), model)


async def _run_openai(scenarios: list, model: str, n: int, out: Path) -> None:
    for scenario in scenarios:
        _save(out, await run_many(scenario, lambda: OpenAICompatModel(model), n, model), model)
