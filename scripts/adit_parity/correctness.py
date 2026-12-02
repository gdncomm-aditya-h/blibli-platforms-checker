"""Skill 1: is each region right on each platform, judged against the sources of truth?

It says "matches" or "does not match <source>". It never says why, and never names a component or a design token.
Verdicts: CORRECT, INCORRECT-UI, INCORRECT-MAPPING, UNVERIFIABLE (no source, or the sources disagree), BLOCKED (no evidence, or the mock did not apply).
"""
from __future__ import annotations

import os

from . import analyze, evidence, results, sources

UI_PROPS = {"w": ("w", "width"), "h": ("h", "height")}


def region_of(element: dict) -> str:
    return element.get("region") or element["name"].split(".")[0]


def _actual(element: dict, prop: str):
    if prop in ("w", "h"):
        return element["bounds"][prop]
    if prop == "text":
        return element.get("text", "")
    return (element.get("style") or {}).get(prop)


def _matches(prop: str, expected, actual, tol: dict) -> bool:
    if actual is None:
        return False
    if prop in sources.NUMERIC:
        return abs(expected - actual) <= tol["size"]
    return str(expected).lower() == str(actual).lower() if prop == "color" else expected == actual


def finding_text(f: dict) -> str:
    unit = f" {f['unit']}" if f.get("unit") else ""
    src = ", ".join(f.get("source") or []) or "the source"
    if f.get("property") == "present":
        return f"{f['element']} is missing; {src} says it is on the screen"
    return f"{f['element']} {f['property']}: found {f.get('actual')}{unit}, {src} says {f.get('expected')}{unit}"


def judge_region(platform, region, structure, traffic, markers, src, tolerances=None) -> dict:
    tol = dict(analyze.DEFAULT_TOLERANCES, **(tolerances or {}))
    out = {"platform": platform, "region": region, "verdict": "", "findings": [], "sources": sources.labels(src or {}),
           "conflicts": [], "reason": ""}
    if structure is None:
        return dict(out, verdict="BLOCKED", reason="no UI structure was captured for this platform")
    if not src or not sources.has_truth(src):
        return dict(out, verdict="UNVERIFIABLE", reason="no source of truth for this region")
    spec, conflicts = sources.expected_elements(src)
    if conflicts:
        return dict(out, verdict="UNVERIFIABLE", conflicts=conflicts, reason="the sources disagree; the QA must decide which is right")

    on_screen = {e["name"]: e for e in structure["elements"]}
    unit = structure["unit"]
    for name, props in sorted(spec.items()):
        element = on_screen.get(name)
        if element is None:
            out["findings"].append({"type": "UI", "element": name, "property": "present", "expected": "on the screen", "actual": "missing",
                                    "source": sorted({s for _, ls in props.values() for s in ls})})
            continue
        for prop, (value, labels_) in sorted(props.items()):
            actual = _actual(element, prop)
            if not _matches(prop, value, actual, tol):
                out["findings"].append({"type": "UI", "element": name, "property": prop, "expected": value, "actual": actual,
                                        "unit": unit if prop in ("w", "h", "font_size") else "", "source": labels_})
    fields = (src.get("api") or {}).get("fields", {})
    if fields:
        diffs, _ = analyze.check_mapping(platform, structure, traffic, markers, fields)
        for d in diffs:
            out["findings"].append({"type": d["class"], "element": d["evidence"]["expected"], "property": "value",
                                    "expected": d["evidence"]["expected"], "actual": ", ".join(d["evidence"]["found"]) or "not on the screen",
                                    "marker": d["evidence"]["marker"], "source": [s for s in out["sources"] if s.startswith("api")]})
    kinds = {f["type"] for f in out["findings"]}
    # Real findings come first. DATA means the mock did not apply to some fields, so those fields could not be judged.
    verdict = "INCORRECT-MAPPING" if "MAPPING" in kinds else "INCORRECT-UI" if "UI" in kinds else "BLOCKED" if "DATA" in kinds else "CORRECT"
    return dict(out, verdict=verdict, reason="the mock did not apply to some fields" if "DATA" in kinds else "")


def judge_run(run_dir: str, tolerances: dict | None = None) -> dict:
    """Writes step['correctness'] = {platform: {region: result}} into results.json. Returns verdict counts.

    A region is judged on a step when it is on the screen, or when sources.json lists the step in the region's
    'steps' (then a region that is not on the screen is an INCORRECT-UI "missing" finding). A platform the run lists
    but with no structure for a step that has evidence elsewhere is BLOCKED for every region of that step.
    """
    path = os.path.join(run_dir, "results.json")
    data = results.load(path)
    src_all = sources.load(run_dir)
    markers = analyze._read_json(os.path.join(run_dir, "markers.json"))
    counts = {v: 0 for v in results.SKILL1_VERDICTS}
    run_platforms = [p for p in evidence.PLATFORMS if p in (data.get("platforms") or {})]
    for step in data.get("steps", []):
        step.pop("correctness", None)
        if not evidence.safe_id(step["id"]):
            continue
        structures = {p: evidence.load(run_dir, "structure", p, step["id"]) for p in evidence.PLATFORMS}
        have = {p: s for p, s in structures.items() if s is not None}
        if not have:
            continue
        named = {r for r, src in src_all["regions"].items() if step["id"] in src.get("steps", [])}
        seen = {region_of(e) for s in have.values() for e in s["elements"]}
        per_platform = {}
        for p in [p for p in evidence.PLATFORMS if p in have or p in run_platforms]:
            structure = have.get(p)
            regions = sorted(named | ({region_of(e) for e in structure["elements"]} if structure else seen))
            traffic = evidence.load(run_dir, "traffic", p, step["id"]) if structure else None
            per_platform[p] = {r: judge_region(p, r, structure, traffic, markers, src_all["regions"].get(r), tolerances) for r in regions}
            for res in per_platform[p].values():
                counts[res["verdict"]] += 1
        step["correctness"] = per_platform
    results.save(path, data)
    return counts
