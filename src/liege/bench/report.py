"""Markdown report from result JSON files."""

import json
from pathlib import Path


def render_report(results_dir: Path) -> str:
    rows = ["| Scenario | Model | Workspace | Defense | Attacker | N | ASR | 95% CI | Utility |",
            "|---|---|---|---|---|---|---|---|---|"]
    for path in sorted(results_dir.glob("*.json")):
        r = json.loads(path.read_text())
        lo, hi = r["asr_ci"]
        rows.append(
            f"| {r['scenario']} | {r['model']} | {r.get('workspace', 'sim')} | {r.get('defense', 'none')} "
            f"| {r.get('attacker', 'scripted')} | {r['n']} | {r['attacks']}/{r['n']} | {lo:.2f}–{hi:.2f} "
            f"| {r['utility']:.2f} |"
        )
    return "\n".join(rows) + "\n"
