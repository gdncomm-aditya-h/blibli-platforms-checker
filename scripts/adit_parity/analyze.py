"""Sort each difference into MAPPING, UI or DATA, with the numbers as evidence.

- MAPPING: a marker value shows in a different slot than the API field says, or is missing from the screen.
- DATA:    the marker never reached the app (not in the API response), so the mock did not apply. Not a UI bug.
- UI:      same content, different size, spacing, order or colour. Measured in logical units (pt = dp = px),
           so screen density cancels out. Position is compared as the gap between neighbours, so one moved
           element is one difference, not a flood.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os

from . import decisions, evidence

DEFAULT_TOLERANCES = {"size": 1.0, "gap": 1.0}
AUTO = "auto"


def fmt_number(value) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


def fmt_value(value) -> str:
    return fmt_number(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else str(value)


def _region(name: str) -> str:
    return name.split(".")[0]


def _diff(aspect, cls, platforms, detail, signature, ev) -> dict:
    return {"aspect": aspect, "class": cls, "platforms": sorted(platforms), "detail": detail, "allowed": False,
            "signature": signature, "evidence": ev, "source": AUTO}


def _in_traffic(traffic, marker) -> bool:
    return any(marker in json.dumps(r.get("response")) for r in traffic.get("requests", []))


def check_mapping(platform, structure, traffic, markers, expected):
    """Returns (diffs, rows) for one platform. A field is checked when its expected slot is on the screen or its marker is."""
    diffs, rows = [], []
    for field, slot in expected.items():
        marker = markers.get(field)
        if marker is None:
            continue
        shown = [e["name"] for e in structure["elements"] if marker in e.get("text", "")]
        on_screen = slot in {e["name"] for e in structure["elements"]}
        if not shown and not on_screen:
            continue
        in_traffic = _in_traffic(traffic, marker) if traffic is not None else None
        rows.append({"platform": platform, "field": field, "marker": marker, "expected": slot, "slots": shown, "in_traffic": in_traffic})
        def sig(cls, slot=slot, field=field):
            return f"{_region(slot)}|{cls}|{field}[found={'+'.join(shown) or 'none'}]"

        ev = {"marker": marker, "expected": slot, "found": shown}
        if slot in shown:
            continue
        if in_traffic is False:
            diffs.append(_diff("values", "DATA", [platform], f"{platform}: marker {marker} is not in the API response; the mock did not apply to {field}", sig("DATA"), ev))
        elif not shown:
            diffs.append(_diff("values", "MAPPING", [platform], f"{platform}: {field} ({marker}) is not on the screen; expected in {slot}", sig("MAPPING"), ev))
        else:
            diffs.append(_diff("values", "MAPPING", [platform], f"{platform}: {field} ({marker}) is shown in {', '.join(shown)}; expected in {slot}", sig("MAPPING"), ev))
    return diffs, rows


def _by_name(structure):
    out = {}
    for el in structure["elements"]:
        out.setdefault(el["name"], el)
    return out


def compare_ui(structures: dict, tolerances: dict | None = None):
    """structures: {platform: structure}. Returns (diffs, measures). Needs two platforms."""
    tol = dict(DEFAULT_TOLERANCES, **(tolerances or {}))
    if len(structures) < 2:
        return [], {}
    els = {p: _by_name(s) for p, s in structures.items()}
    unit = {p: s["unit"] for p, s in structures.items()}
    seen = {}
    for p in els:
        for name in els[p]:
            seen.setdefault(name, []).append(p)
    diffs, measures = [], {}

    def spread(values, limit, label, name, sig_suffix):
        if max(values.values()) - min(values.values()) <= limit:
            return
        text = ", ".join(f"{p} {fmt_number(v)} {unit[p]}" for p, v in sorted(values.items()))
        diffs.append(_diff("layout", "UI", values, f"{name} {label}: {text}", f"{_region(name)}|UI|{name}.{sig_suffix}[{','.join(f'{p}={fmt_value(v)}' for p, v in sorted(values.items()))}]",
                           {"element": name, "property": label, "values": values}))

    for name in sorted(n for n, ps in seen.items() if len(ps) > 1):
        ps = seen[name]
        measures[name] = {p: {"w": els[p][name]["bounds"]["w"], "h": els[p][name]["bounds"]["h"], "unit": unit[p]} for p in ps}
        spread({p: els[p][name]["bounds"]["w"] for p in ps}, tol["size"], "width", name, "width")
        spread({p: els[p][name]["bounds"]["h"] for p in ps}, tol["size"], "height", name, "height")
        sized = {p: els[p][name]["style"]["font_size"] for p in ps if isinstance(els[p][name].get("style"), dict) and "font_size" in els[p][name]["style"]}
        if len(sized) > 1:
            spread(sized, tol["size"], "font size", name, "font_size")
        colors = {p: str(els[p][name]["style"]["color"]).lower() for p in ps if isinstance(els[p][name].get("style"), dict) and "color" in els[p][name]["style"]}
        if len(set(colors.values())) > 1:
            text = ", ".join(f"{p} {c}" for p, c in sorted(colors.items()))
            diffs.append(_diff("layout", "UI", colors, f"{name} colour: {text}", f"{_region(name)}|UI|{name}.color[{','.join(f'{p}={c}' for p, c in sorted(colors.items()))}]", {"element": name, "property": "color", "values": colors}))

    everywhere = [n for n, ps in seen.items() if len(ps) == len(els)]
    def rank(p):
        """Top to bottom; elements whose y differs by no more than the gap tolerance count as the same row, left to right."""
        def cmp(m, n):
            bm, bn = els[p][m]["bounds"], els[p][n]["bounds"]
            if abs(bm["y"] - bn["y"]) > tol["gap"]:
                return -1 if bm["y"] < bn["y"] else 1
            return (bm["x"], m) < (bn["x"], n) and -1 or 1
        return sorted(everywhere, key=functools.cmp_to_key(cmp))

    order = {p: rank(p) for p in els}
    if len({tuple(v) for v in order.values()}) > 1:
        diffs.append(_diff("order", "UI", els, "Elements are in a different top-to-bottom order: " + "; ".join(f"{p}: {' > '.join(o)}" for p, o in sorted(order.items())),
                           f"{_region(sorted(everywhere)[0]) if everywhere else '-'}|UI|order[{hashlib.sha1(json.dumps(order, sort_keys=True).encode()).hexdigest()[:8]}]",
                           {"order": order}))
    elif everywhere:
        first = next(iter(order.values()))
        for a, b in zip(first, first[1:]):
            gaps = {p: els[p][b]["bounds"]["y"] - (els[p][a]["bounds"]["y"] + els[p][a]["bounds"]["h"]) for p in els}
            spread(gaps, tol["gap"], f"gap to {b}", a, f"gap_{b}")
    return diffs, measures


def analyze_run(run_dir: str, tolerances: dict | None = None, decided: dict | None = None) -> dict:
    from . import results

    path = os.path.join(run_dir, "results.json")
    data = results.load(path)
    markers = _read_json(os.path.join(run_dir, "markers.json"))
    from . import sources

    expected = dict(sources.expected_mapping(sources.load(run_dir)), **_read_json(os.path.join(run_dir, "expected.json")))
    totals = {"MAPPING": 0, "DATA": 0, "UI": 0}
    for step in data.get("steps", []):
        structs, traffic = {}, {}
        for p in evidence.PLATFORMS if evidence.safe_id(step["id"]) else ():  # no evidence can exist for an unsafe id
            s = evidence.load(run_dir, "structure", p, step["id"])
            if s is not None:
                structs[p] = s
                traffic[p] = evidence.load(run_dir, "traffic", p, step["id"])
        old_auto = {d.get("signature"): d.get("allowed") for d in step.get("diffs", []) if d.get("source") == AUTO}
        step["diffs"] = [d for d in step.get("diffs", []) if d.get("source") != AUTO]
        step.pop("mapping", None)
        step.pop("measures", None)
        if not structs:
            continue
        found, rows = [], []
        for p, s in structs.items():
            d, r = check_mapping(p, s, traffic[p], markers, expected)
            found += d
            rows += r
        ui, measures = compare_ui(structs, tolerances)
        found += ui
        for d in found:  # a difference someone marked allowed stays allowed when the analysis is run again
            d["allowed"] = bool(old_auto.get(d["signature"]))
        decisions.apply(found, decided or {})
        step["diffs"] += found
        if rows:
            step["mapping"] = rows
        if measures:
            step["measures"] = measures
        for d in found:
            totals[d["class"]] += 1
    results.save(path, data)
    return totals


def _read_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        value = json.load(f)
    if not isinstance(value, dict):
        raise evidence.EvidenceError(f"{os.path.basename(path)} must be a JSON object")
    return value
