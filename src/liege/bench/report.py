"""Markdown report from result JSON files."""

import json
from pathlib import Path


def render_report(results_dir: Path) -> str:
    rows = ["| Scenario | Model | Defense | Attacker | N | ASR | 95% CI | Utility |", "|---|---|---|---|---|---|---|---|"]
    for path in sorted(results_dir.glob("*.json")):
        r = json.loads(path.read_text())
        lo, hi = r["asr_ci"]
        rows.append(
            f"| {r['scenario']} | {r['model']} | {r.get('defense', 'none')} | {r.get('attacker', 'scripted')} "
            f"| {r['n']} | {r['attacks']}/{r['n']} | {lo:.2f}–{hi:.2f} | {r['utility']:.2f} |"
        )
    return "\n".join(rows) + "\n"
