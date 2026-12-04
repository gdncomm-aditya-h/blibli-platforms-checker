from __future__ import annotations

import json

VERDICTS = ("MATCH", "DIFF", "MISSING", "BLOCKED", "N/A")
SKILL1_VERDICTS = ("CORRECT", "INCORRECT-UI", "INCORRECT-MAPPING", "UNVERIFIABLE", "BLOCKED", "N/A")
SKILL2_OUTCOMES = ("MATCH", "PLATFORM DIFF", "SHARED DEFECT", "BLIND DIFF", "BLIND MATCH", "BLOCKED", "N/A")
SCHEMA_VERSION = 2  # a results.json without schema_version is version 1 and still loads


MAX_PAGES = 5


class ResultsError(Exception):
    pass


def applicable(step: dict) -> list:
    return step.get("applies_to") or list(step.get("results") or {})


def step_differences(step: dict) -> list:
    """The differences that count for a step. Once `compare` has run, its differences replace the auto ones from
    `analyze` (they describe the same things per platform); hand-written differences always stay."""
    comparison = step.get("comparison")
    if not comparison:
        return list(step.get("diffs", []))
    kept = [d for d in step.get("diffs", []) if d.get("source") != "auto"]
    return kept + [d for res in comparison.values() for d in res.get("differences", [])]


def sections_of(step: dict) -> list:
    return step.get("sections") or []


def not_value_compared(data: dict) -> list:
    out = []
    for step in data.get("steps", []):
        flagged = _not_compared_ids(step)
        out += [(step["id"], s.get("name") or s["id"]) for s in sections_of(step) if s["id"] in flagged]
    return out


def _not_compared_ids(step: dict) -> set:
    flagged = set()
    for res in (step.get("results") or {}).values():
        for sec in (res or {}).get("sections") or []:
            if sec.get("value_compared") is False:
                flagged.add(sec.get("id"))
    return flagged


def _section_state(step: dict, platforms: list) -> tuple:
    """(blocked, missing) from the section entries of platforms that ran the step."""
    blocked = missing = False
    for platform in platforms:
        res = (step.get("results") or {}).get(platform) or {}
        by_id = {s.get("id"): s for s in res.get("sections") or []}
        for section in sections_of(step):
            entry = by_id.get(section["id"])
            if entry is None or entry.get("status") not in ("done", "not_reached"):
                blocked = True
            elif entry["status"] == "not_reached":
                missing = True
            elif not entry.get("shot"):
                blocked = True
    return blocked, missing


def compute_verdict(step: dict) -> str:
    applies = applicable(step)
    if len(applies) < 2:
        return "N/A"
    per_platform = step.get("results") or {}
    entries = [per_platform.get(p) or {} for p in applies]
    statuses = [e.get("status") for e in entries]
    if any(s not in ("done", "not_reached") for s in statuses):
        return "BLOCKED"
    if sections_of(step):
        ran = [p for p, e in zip(applies, entries) if e.get("status") == "done"]
        blocked, missing = _section_state(step, ran)
        if blocked:
            return "BLOCKED"
        if missing or "not_reached" in statuses:
            return "MISSING"
    else:
        if "not_reached" in statuses:
            return "MISSING"
        if any(not e.get("shot") for e in entries):
            return "BLOCKED"  # a pass needs screenshot evidence
    skipped = _not_compared_ids(step)
    open_diffs = [d for d in step_differences(step) if not d.get("allowed", False)
                  and not (d.get("aspect") == "values" and d.get("section") in skipped)]
    if any(r.get("outcome") == "BLOCKED" for r in (step.get("comparison") or {}).values()) or any(d.get("class") == "DATA" for d in open_diffs):
        return "BLOCKED"  # the mock did not apply, so the screens cannot be judged
    if open_diffs:
        return "DIFF"
    return "MATCH"


def _check_pages(step: dict) -> None:
    for platform, res in (step.get("results") or {}).items():
        for sec in (res or {}).get("sections") or []:
            pages = sec.get("pages_loaded")
            if pages is None:
                continue
            if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= MAX_PAGES:
                raise ResultsError(f"{step.get('id')} {platform} section '{sec.get('id')}': "
                                   f"pages_loaded must be an integer from 1 to {MAX_PAGES}, got {pages!r}")


def finalize(data: dict) -> dict:
    summary = {v: 0 for v in VERDICTS}
    for step in data.get("steps", []):
        _check_pages(step)
        step["verdict"] = compute_verdict(step)
        summary[step["verdict"]] += 1
    data["summary"] = summary
    data["schema_version"] = SCHEMA_VERSION
    return data


def load(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def save(path: str, data: dict) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
