"""Traffic and UI-structure evidence files. How they are captured is not decided here (proxy, accessibility
tree, DOM): whoever captures them hands a file in the shape of docs/schema/README.md, and `ingest` checks and stores it."""
from __future__ import annotations

import json
import math
import os
import re

KINDS = ("traffic", "structure")
PLATFORMS = ("ios", "android", "web")
UNITS = ("pt", "dp", "px")
_SAFE = re.compile(r"^[A-Za-z0-9_-]+$")


class EvidenceError(Exception):
    pass


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_structure(data) -> None:
    if not isinstance(data, dict) or data.get("unit") not in UNITS or not isinstance(data.get("elements"), list):
        raise EvidenceError("structure file needs a 'unit' (pt, dp or px) and an 'elements' list")
    for i, el in enumerate(data["elements"]):
        if not isinstance(el, dict) or not isinstance(el.get("name"), str) or not el["name"]:
            raise EvidenceError(f"structure element {i} needs a non-empty 'name'")
        b = el.get("bounds")
        if not isinstance(b, dict) or not all(_number(b.get(k)) for k in ("x", "y", "w", "h")) or b["w"] < 0 or b["h"] < 0:
            raise EvidenceError(f"structure element '{el['name']}' needs bounds with numeric x, y, w, h (w and h not negative)")
        if "text" in el and not isinstance(el["text"], str):
            raise EvidenceError(f"structure element '{el['name']}': 'text' must be a string")
        style = el.get("style", {})
        if not isinstance(style, dict) or ("color" in style and not isinstance(style["color"], str)) \
                or ("font_size" in style and not _number(style["font_size"])):
            raise EvidenceError(f"structure element '{el['name']}': style.color must be text and style.font_size a number")
    names = [el["name"] for el in data["elements"]]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise EvidenceError(f"structure has duplicate element names {dupes}; give list items distinct names such as 'cell.1', 'cell.2'")


def validate_traffic(data) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("requests"), list):
        raise EvidenceError("traffic file needs a 'requests' list")
    for i, req in enumerate(data["requests"]):
        if not isinstance(req, dict) or not isinstance(req.get("url"), str):
            raise EvidenceError(f"traffic request {i} needs a 'url'")


_VALIDATORS = {"structure": validate_structure, "traffic": validate_traffic}


def safe_id(step_id) -> bool:
    return isinstance(step_id, str) and bool(_SAFE.match(step_id))


def path_for(run_dir: str, kind: str, platform: str, step_id: str) -> str:
    if kind not in KINDS or platform not in PLATFORMS or not safe_id(step_id):
        raise EvidenceError(f"bad evidence target: {kind}/{platform}/{step_id}")
    return os.path.join(run_dir, kind, f"{platform}-{step_id}.json")


def ingest(run_dir: str, kind: str, platform: str, step_id: str, src: str) -> str:
    with open(src) as f:
        data = json.load(f)
    _VALIDATORS[kind](data)
    if kind == "traffic":  # headers and tokens are not needed as evidence, so they are not stored
        data = {"requests": [{k: r[k] for k in ("method", "url", "status", "response") if k in r} for r in data["requests"]]}
    dest = path_for(run_dir, kind, platform, step_id)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return dest


def load(run_dir: str, kind: str, platform: str, step_id: str):
    """The stored file, or None when that platform has none for this step."""
    path = path_for(run_dir, kind, platform, step_id)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        data = json.load(f)
    _VALIDATORS[kind](data)
    return data
