from __future__ import annotations


def esc(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("|", "\\|").replace("`", "\\`").replace("\n", " ")


def render_md(data: dict) -> str:
    run = data.get("run", {})
    title = esc(run.get("title") or run.get("ticket") or "Parity run")
    out = [f"# Platform parity: {title}", ""]
    out.append(f"Ticket: {esc(run.get('ticket') or '-')} · Environment: {esc(run.get('environment') or '-')}"
               f" · Started: {esc(run.get('started_at') or '-')}")
    out += ["", "| Verdict | Count |", "|---|---|"]
    for verdict, count in data.get("summary", {}).items():
        out.append(f"| {verdict} | {count} |")
    steps = data.get("steps", [])
    if not steps:
        out += ["", "No steps were run."]
    for step in steps:
        out += ["", f"## {esc(step['id'])} · {step.get('verdict', '?')} · {esc(step['action'])}", "",
                f"Expected: {esc(step['expected'])}", "",
                "| Platform | Status | Observed | Screenshot |", "|---|---|---|---|"]
        for platform in step.get("applies_to", []):
            res = step.get("results", {}).get(platform)
            if res is None:
                out.append(f"| {platform} | no result | - | - |")
                continue
            observed = esc("; ".join(res.get("observed", {}).get("texts", []))) or "-"
            shot = f"![{platform} {step['id']}]({res['shot']})" if res.get("shot") else "-"
            out.append(f"| {platform} | {res['status']} | {observed} | {shot} |")
        for diff in step.get("diffs", []):
            allowed = " (allowed)" if diff.get("allowed") else ""
            out.append("")
            out.append(f"- **{esc(diff['aspect'])}**{allowed}: {esc(diff['detail'])}")
    return "\n".join(out) + "\n"
