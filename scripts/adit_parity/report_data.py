"""report-data.json: the one file the report page, report.md and the Jira comment are built from."""
from __future__ import annotations

import copy
import json
import os

from . import results as results_mod

REPORT_VERSION = 1
FILE_NAME = "report-data.json"


class ReportDataError(Exception):
    pass


def validate(data: dict) -> None:
    for key, kind in (("run", dict), ("platforms", dict), ("steps", list), ("summary", dict)):
        if not isinstance(data.get(key), kind):
            raise ReportDataError(f"report data: '{key}' must be a {kind.__name__}")
    counts = {v: 0 for v in results_mod.VERDICTS}
    for step in data["steps"]:
        for key in ("id", "action", "expected"):
            if not isinstance(step.get(key), str):
                raise ReportDataError(f"report data: step is missing '{key}'")
        if step.get("verdict") not in results_mod.VERDICTS:
            raise ReportDataError(f"report data: step {step['id']} has verdict {step.get('verdict')!r}")
        counts[step["verdict"]] += 1
    if counts != data["summary"]:
        raise ReportDataError("report data: summary does not match the step verdicts")


def open_differences(data: dict) -> list:
    """Differences that still count against the run: not allowed and not decided. One entry per signature;
    if the same signature is allowed anywhere, it is allowed."""
    seen, out = set(), []
    for step in data.get("steps", []):
        for d in results_mod.step_differences(step):
            sig = d.get("signature")
            if sig:
                if sig in seen:
                    continue
                seen.add(sig)
            if not d.get("allowed"):
                out.append(d)
    return out


def build(finalized: dict, decisions: list | None = None) -> dict:
    """finalized must come from results.finalize; the result is a validated copy. decisions are kept for the notes panel."""
    out = copy.deepcopy(finalized)
    out["decisions"] = list(decisions or [])
    out.setdefault("run", {})
    out.setdefault("platforms", {})
    out["report_version"] = REPORT_VERSION
    validate(out)
    return out


def write(run_dir: str, data: dict) -> str:
    path = os.path.join(run_dir, FILE_NAME)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return path


def load_runs(runs_root: str) -> list[tuple[str, dict]]:
    """Every run under <runs_root>/<ticket>/<timestamp>/, newest first. Unreadable runs are skipped."""
    found = []
    for ticket in sorted(os.listdir(runs_root)) if os.path.isdir(runs_root) else []:
        folder = os.path.join(runs_root, ticket)
        for stamp in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            path = os.path.join(folder, stamp, FILE_NAME)
            try:
                with open(path) as f:
                    found.append((os.path.join(ticket, stamp), json.load(f)))
            except (OSError, ValueError):
                continue
    found.sort(key=lambda item: (item[1].get("run", {}).get("started_at") or "", item[0]), reverse=True)
    return found
