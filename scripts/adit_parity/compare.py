"""Skill 2: compare platforms, using what Skill 1 found.

| Skill 1 results (per region)                | Outcome
| all CORRECT                                 | MATCH
| some CORRECT, some INCORRECT                | PLATFORM DIFF (the incorrect platforms)
| all INCORRECT, the same way                 | SHARED DEFECT (not a MATCH)
| all INCORRECT, different ways               | PLATFORM DIFF
| a platform BLOCKED                          | BLOCKED
| no usable source (UNVERIFIABLE)             | BLIND DIFF or BLIND MATCH: compared with each other, low confidence
Fewer than two platforms: N/A.
"""
from __future__ import annotations

import os

from . import analyze, correctness, decisions as decisions_mod, evidence, results, sources


def _difference(region, finding, platforms, with_platform) -> dict:
    # The values are part of the signature: a decision on "found 44" must not silence a later "found 20".
    sig = (f"{region}|{finding['type']}|{finding['element']}.{finding['property']}"
           f"[found={analyze.fmt_value(finding.get('actual'))},expected={analyze.fmt_value(finding.get('expected'))}]")
    return {"class": finding["type"], "platforms": sorted(platforms), "detail": correctness.finding_text(finding),
            "signature": f"{sig}|{platforms[0]}" if with_platform else sig, "allowed": False, "evidence": finding}


def _blind_mapping(region, structures: dict, markers: dict) -> list:
    out = []
    for field, marker in sorted(markers.items()):
        slots = {p: sorted(e["name"] for e in s["elements"] if marker in e.get("text", "")) for p, s in structures.items()}
        if any(slots.values()) and len({tuple(v) for v in slots.values()}) > 1:
            text = "; ".join(f"{p}: {', '.join(v) or 'not on the screen'}" for p, v in sorted(slots.items()))
            out.append({"class": "MAPPING", "platforms": sorted(structures), "detail": f"{field} ({marker}) is shown in different slots: {text}",
                        "signature": f"{region}|MAPPING|{field}[{';'.join(f'{p}={chr(43).join(v) or chr(45)}' for p, v in sorted(slots.items()))}]",
                        "allowed": False, "evidence": {"marker": marker, "slots": slots}})
    return out


def blind_differences(region, structures: dict, markers: dict, tolerances=None) -> list:
    """Compare the region across platforms with no source of truth. structures: {platform: structure}."""
    scoped = {p: {"unit": s["unit"], "elements": [e for e in s["elements"] if correctness.region_of(e) == region]} for p, s in structures.items()}
    diffs, _ = analyze.compare_ui(scoped, tolerances)
    for d in diffs:
        d.pop("source", None)
    return diffs + _blind_mapping(region, scoped, markers)


def compare_region(region: str, per_platform: dict, blind: list | None = None) -> dict:
    platforms = sorted(per_platform)
    out = {"region": region, "verdicts": {p: per_platform[p]["verdict"] for p in platforms}, "differences": [],
           "confidence": "normal", "detail": "", "outcome": ""}
    verdicts = set(out["verdicts"].values())
    if len(platforms) < 2:
        return dict(out, outcome="N/A", detail="needs at least two platforms")
    if "BLOCKED" in verdicts:
        why = "; ".join(f"{p}: {per_platform[p].get('reason') or 'blocked'}" for p in platforms if per_platform[p]["verdict"] == "BLOCKED")
        return dict(out, outcome="BLOCKED", detail=why)
    if "UNVERIFIABLE" in verdicts:
        notes = [per_platform[p]["reason"] for p in platforms if per_platform[p].get("reason")]
        found = blind or []
        return dict(out, outcome="BLIND DIFF" if found else "BLIND MATCH", confidence="low", differences=found,
                    detail="no usable source of truth, so the platforms were compared with each other" + (f" ({notes[0]})" if notes else ""))
    incorrect = [p for p in platforms if per_platform[p]["verdict"] != "CORRECT"]
    if not incorrect:
        return dict(out, outcome="MATCH", detail="every platform matches the sources")
    sigs = {p: {(f["type"], f["element"], f["property"], str(f.get("actual"))) for f in per_platform[p]["findings"]} for p in incorrect}
    shared = len(incorrect) == len(platforms) and len({frozenset(v) for v in sigs.values()}) == 1
    if shared:
        diffs = [_difference(region, f, [incorrect[0]], False) for f in per_platform[incorrect[0]]["findings"]]
        for d in diffs:
            d["platforms"] = incorrect
        return dict(out, outcome="SHARED DEFECT", differences=diffs, detail=f"{', '.join(incorrect)} all differ from the sources in the same way")
    diffs = [_difference(region, f, [p], True) for p in incorrect for f in per_platform[p]["findings"]]
    return dict(out, outcome="PLATFORM DIFF", differences=diffs, detail=f"{', '.join(incorrect)} differ from the sources")


def compare_run(run_dir: str, tolerances: dict | None = None, decided: dict | None = None) -> dict:
    """Writes step['comparison'] = {region: outcome} into results.json. Returns outcome counts."""
    path = os.path.join(run_dir, "results.json")
    data = results.load(path)
    markers = analyze._read_json(os.path.join(run_dir, "markers.json"))
    counts = {o: 0 for o in results.SKILL2_OUTCOMES}
    for step in data.get("steps", []):
        step.pop("comparison", None)
        per_region = {}
        for platform, regions in (step.get("correctness") or {}).items():
            for region, res in regions.items():
                per_region.setdefault(region, {})[platform] = res
        comparison = {}
        for region, per in sorted(per_region.items()):
            blind = None
            if any(r["verdict"] == "UNVERIFIABLE" for r in per.values()) and not any(r["verdict"] == "BLOCKED" for r in per.values()):
                structures = {p: s for p in per if (s := evidence.load(run_dir, "structure", p, step["id"])) is not None}
                blind = blind_differences(region, structures, markers, tolerances) if len(structures) > 1 else []
            comparison[region] = compare_region(region, per, blind)
            decisions_mod.apply(comparison[region]["differences"], decided or {})
            comparison[region]["open"] = sum(1 for d in comparison[region]["differences"] if not d["allowed"])
            counts[comparison[region]["outcome"]] += 1
        if comparison:
            step["comparison"] = comparison
    results.save(path, data)
    return counts
