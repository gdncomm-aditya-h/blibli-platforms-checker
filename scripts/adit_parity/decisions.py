"""PM decisions on differences, kept in decisions.json so the same difference is not raised twice.

A decision is matched by the difference's `signature`. The QA writes them in the report page and exports the file;
the next run reads it. Later entries override earlier ones with the same signature.
"""
from __future__ import annotations

import json
import os

from .evidence import EvidenceError

DECISIONS = ("Accepted", "Raise bug", "Needs decision", "Won't fix")
ALLOWING = ("Accepted", "Won't fix")  # these stop a difference from counting against the step
FILE_NAME = "decisions.json"


def load(path: str) -> list:
    if not path or not os.path.exists(path):
        return []
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise EvidenceError(f"{os.path.basename(path)} must be a JSON list")
    for i, item in enumerate(data):
        if not isinstance(item, dict) or not isinstance(item.get("signature"), str) or item.get("decision") not in DECISIONS:
            raise EvidenceError(f"{os.path.basename(path)} entry {i} needs a 'signature' and a 'decision' ({', '.join(DECISIONS)})")
    return data


def lookup(entries: list) -> dict:
    return {e["signature"]: e for e in entries}


def apply(differences: list, decided: dict) -> None:
    """Mark differences that have a decision. The decision is authoritative: 'Raise bug' keeps a difference open."""
    for d in differences:
        entry = decided.get(d.get("signature"))
        if entry:
            d["decision"] = entry["decision"]
            d["allowed"] = entry["decision"] in ALLOWING


def apply_to_results(data: dict, decided: dict) -> None:
    """Apply decisions to every difference in a results dict (analysis diffs and comparison differences)."""
    for step in data.get("steps", []):
        apply(step.get("diffs", []), decided)
        for res in (step.get("comparison") or {}).values():
            apply(res.get("differences", []), decided)
            res["open"] = sum(1 for d in res.get("differences", []) if not d.get("allowed"))
