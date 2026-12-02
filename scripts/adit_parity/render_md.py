from __future__ import annotations

import os

from . import results as results_mod


def esc(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("|", "\\|").replace("`", "\\`").replace("\n", " ")


def render_md(data: dict, run_dir: str | None = None) -> str:
    run = data.get("run", {})
    title = esc(run.get("title") or run.get("ticket") or "Parity run")
    out = [f"# Platform parity: {title}", "", "Full report with side-by-side evidence: `report/index.html`.", ""]
    out.append(f"Ticket: {esc(run.get('ticket') or '-')} · Environment: {esc(run.get('environment') or '-')}"
               f" · Started: {esc(run.get('started_at') or '-')}")
    from . import report_data

    out += ["", f"Open differences: {len(report_data.open_differences(data))}", "", "| Verdict | Count |", "|---|---|"]
    for verdict, count in data.get("summary", {}).items():
        out.append(f"| {verdict} | {count} |")
    steps = data.get("steps", [])
    if not steps:
        out += ["", "No steps were run."]
    for step in steps:
        for region, res in sorted((step.get("comparison") or {}).items()):
            out += ["", f"- {esc(step['id'])} / {esc(region)}: **{res['outcome']}**" + (" (low confidence)" if res.get("confidence") == "low" else "")
                    + f" — {esc(res.get('detail', ''))}"]
    quiet = [s["id"] for s in steps if s.get("verdict") in ("MATCH", "N/A")]
    if quiet:
        out += ["", "Steps with no difference: " + ", ".join(esc(i) for i in quiet) + "."]
    for step in steps:
        if step.get("verdict") in ("MATCH", "N/A"):
            continue  # nothing to read; the page has the evidence
        out += ["", f"## {esc(step['id'])} · {step.get('verdict', '?')} · {esc(step['action'])}", "",
                f"Expected: {esc(step['expected'])}", "",
                "| Platform | Status | Observed | Screenshot |", "|---|---|---|---|"]
        for platform in results_mod.applicable(step):
            res = (step.get("results") or {}).get(platform)
            if res is None:
                out.append(f"| {platform} | no result | - | - |")
                continue
            observed = esc("; ".join(res.get("observed", {}).get("texts", []))) or "-"
            shot_path = res.get("shot", "")
            has_shot = bool(shot_path) and (run_dir is None or os.path.exists(os.path.join(run_dir, shot_path)))
            shot = f"![{platform} {step['id']}]({shot_path})" if has_shot else "no screenshot"
            out.append(f"| {platform} | {esc(res.get('status', 'no result'))} | {observed} | {shot} |")
        for diff in step.get("diffs", []):
            allowed = " (allowed)" if diff.get("allowed") else ""
            out.append("")
            out.append(f"- **{esc(diff['aspect'])}**{allowed}: {esc(diff['detail'])}")
    return "\n".join(out) + "\n"
