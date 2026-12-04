from __future__ import annotations

import os

from . import results as results_mod


def esc(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("|", "\\|").replace("`", "\\`").replace("\n", " ")


DEFAULT_REASON = "infinite scroll without a mock"


def header_extras(data: dict) -> dict:
    run = data.get("run", {})
    builds = [f"{p} {v['build_version']} ({v.get('build_number', '?')})"
              for p, v in (data.get("platforms") or {}).items() if v.get("build_version")]
    return {"language": run.get("language"), "builds": ", ".join(builds) or None,
            "warnings": run.get("warnings") or []}


def section_reason(step: dict, section_id: str) -> str | None:
    """Why a section was not value-compared, or None when it was."""
    flagged = [sec for res in (step.get("results") or {}).values() for sec in (res or {}).get("sections") or []
               if sec.get("id") == section_id and sec.get("value_compared") is False]
    if not flagged:
        return None
    return next((s["notes"] for s in flagged if s.get("notes")), DEFAULT_REASON)


def section_entry(step: dict, platform: str, section_id: str) -> dict | None:
    res = (step.get("results") or {}).get(platform) or {}
    return next((s for s in res.get("sections") or [] if s.get("id") == section_id), None)


def _shot_cell(platform: str, label: str, paths: list, run_dir: str | None) -> str:
    shown = [f"![{platform} {label}]({p})" for p in paths
             if p and (run_dir is None or os.path.exists(os.path.join(run_dir, p)))]
    return " ".join(shown) or "no screenshot"


def _section_lines(step: dict, run_dir: str | None) -> list:
    out = []
    for section in results_mod.sections_of(step):
        out += ["", f"### {esc(section.get('name') or section['id'])}", ""]
        reason = section_reason(step, section["id"])
        if reason:
            out += [f"Not value-compared: {esc(reason)}", ""]
        out += ["| Platform | Status | Observed | Screenshot |", "|---|---|---|---|"]
        for platform in results_mod.applicable(step):
            entry = section_entry(step, platform, section["id"])
            if entry is None:
                out.append(f"| {platform} | no result | - | - |")
                continue
            observed = esc("; ".join(entry.get("observed", {}).get("texts", []))) or "-"
            cell = _shot_cell(platform, section["id"], [entry.get("shot", "")] + list(entry.get("page_shots") or []), run_dir)
            out.append(f"| {platform} | {esc(entry.get('status', 'no result'))} | {observed} | {cell} |")
    return out


def render_md(data: dict, run_dir: str | None = None) -> str:
    run = data.get("run", {})
    title = esc(run.get("title") or run.get("ticket") or "Parity run")
    extras = header_extras(data)
    out = [f"# Platform parity: {title}", "", "Full report with side-by-side evidence: `report/index.html`.", ""]
    out.append(f"Ticket: {esc(run.get('ticket') or '-')} · Environment: {esc(run.get('environment') or '-')}"
               f" · Started: {esc(run.get('started_at') or '-')}"
               + (f" · Language: {esc(extras['language'])}" if extras["language"] else ""))
    if extras["builds"]:
        out += ["", f"Builds: {esc(extras['builds'])}"]
    if extras["warnings"]:
        out += ["", "Warnings:"] + [f"- {esc(w)}" for w in extras["warnings"]]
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
    skipped = results_mod.not_value_compared(data)
    if skipped:
        out += ["", "Not value-compared: " + "; ".join(f"{esc(i)} {esc(n)}" for i, n in skipped) + "."]
    for step in steps:
        if step.get("verdict") in ("MATCH", "N/A"):
            continue  # nothing to read; the page has the evidence
        out += ["", f"## {esc(step['id'])} · {step.get('verdict', '?')} · {esc(step['action'])}", "",
                f"Expected: {esc(step['expected'])}", ""]
        if results_mod.sections_of(step):
            out += _section_lines(step, run_dir)
            for diff in step.get("diffs", []):
                allowed = " (allowed)" if diff.get("allowed") else ""
                out += ["", f"- **{esc(diff['aspect'])}**{allowed}: {esc(diff['detail'])}"]
            continue
        out += ["| Platform | Status | Observed | Screenshot |", "|---|---|---|---|"]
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
