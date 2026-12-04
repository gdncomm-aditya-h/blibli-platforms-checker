from __future__ import annotations

from . import results as results_mod
from .render_md import esc


def render_jira(data: dict) -> str:
    run = data.get("run", {})
    summary = data.get("summary", {})
    steps = data.get("steps", [])
    out = [f"**Platform parity check: {esc(run.get('title') or run.get('ticket') or 'run')}**", ""]
    if not steps:
        out.append("No steps were run.")
        return "\n".join(out) + "\n"
    needs_attention = [s for s in steps if s.get("verdict") not in ("MATCH", "N/A")]
    if needs_attention:
        out.append(f"{len(needs_attention)} of {len(steps)} steps need attention.")
    elif summary.get("MATCH", 0) == 0:
        out.append("Nothing was compared: every step applies to fewer than two platforms.")
    else:
        out.append("All steps match across platforms.")
    out += ["", "| Verdict | Count |", "|---|---|"]
    out += [f"| {verdict} | {count} |" for verdict, count in summary.items()]
    skipped = results_mod.not_value_compared(data)
    if skipped:
        out += ["", "Not value-compared: " + "; ".join(f"{esc(i)} {esc(n)}" for i, n in skipped)]
    for step in needs_attention:
        out += ["", f"**{esc(step['id'])} · {step.get('verdict')}** · {esc(step['action'])}"]
        for diff in step.get("diffs", []):
            if not diff.get("allowed"):
                out.append(f"- {esc(diff['aspect'])}: {esc(diff['detail'])}")
    out += ["", "Full report with screenshots is attached."]
    return "\n".join(out) + "\n"
