from __future__ import annotations

import json

VERDICTS = ("MATCH", "DIFF", "MISSING", "BLOCKED", "N/A")


def compute_verdict(step: dict) -> str:
    applies = step.get("applies_to", [])
    if len(applies) < 2:
        return "N/A"
    per_platform = step.get("results", {})
    statuses = [per_platform.get(p, {}).get("status", "blocked") for p in applies]
    if "blocked" in statuses:
        return "BLOCKED"
    if "not_reached" in statuses:
        return "MISSING"
    if any(not d.get("allowed", False) for d in step.get("diffs", [])):
        return "DIFF"
    return "MATCH"


def finalize(data: dict) -> dict:
    summary = {v: 0 for v in VERDICTS}
    for step in data.get("steps", []):
        step["verdict"] = compute_verdict(step)
        summary[step["verdict"]] += 1
    data["summary"] = summary
    return data


def load(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def save(path: str, data: dict) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
