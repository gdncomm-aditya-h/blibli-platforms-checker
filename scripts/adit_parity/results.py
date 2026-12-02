from __future__ import annotations

import json

VERDICTS = ("MATCH", "DIFF", "MISSING", "BLOCKED", "N/A")
SKILL1_VERDICTS = ("CORRECT", "INCORRECT-UI", "INCORRECT-MAPPING", "UNVERIFIABLE", "BLOCKED", "N/A")
SKILL2_OUTCOMES = ("MATCH", "PLATFORM DIFF", "SHARED DEFECT", "BLIND DIFF", "BLIND MATCH", "BLOCKED", "N/A")
SCHEMA_VERSION = 2  # a results.json without schema_version is version 1 and still loads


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


def compute_verdict(step: dict) -> str:
    applies = applicable(step)
    if len(applies) < 2:
        return "N/A"
    per_platform = step.get("results") or {}
    entries = [per_platform.get(p) or {} for p in applies]
    statuses = [e.get("status") for e in entries]
    if any(s not in ("done", "not_reached") for s in statuses):
        return "BLOCKED"
    if "not_reached" in statuses:
        return "MISSING"
    if any(not e.get("shot") for e in entries):
        return "BLOCKED"  # a pass needs screenshot evidence
    open_diffs = [d for d in step_differences(step) if not d.get("allowed", False)]
    if any(r.get("outcome") == "BLOCKED" for r in (step.get("comparison") or {}).values()) or any(d.get("class") == "DATA" for d in open_diffs):
        return "BLOCKED"  # the mock did not apply, so the screens cannot be judged
    if open_diffs:
        return "DIFF"
    return "MATCH"


def finalize(data: dict) -> dict:
    summary = {v: 0 for v in VERDICTS}
    for step in data.get("steps", []):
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
