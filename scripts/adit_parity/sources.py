"""Sources of truth for a run: sources.json. Claude fills it from Figma, the API spec, important URLs and tickets;
this module checks its shape and finds sources that contradict each other."""
from __future__ import annotations

import json
import os

from .evidence import EvidenceError

PROPS = ("w", "h", "font_size", "color", "text")
NUMERIC = ("w", "h", "font_size")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_elements(where: str, elements) -> None:
    if not isinstance(elements, dict):
        raise EvidenceError(f"sources {where}.elements must be an object")
    for name, props in elements.items():
        if not isinstance(props, dict) or any(k not in PROPS for k in props):
            raise EvidenceError(f"sources {where}.elements.{name}: allowed keys are {', '.join(PROPS)}")
        for k, v in props.items():
            if (k in NUMERIC and not _is_number(v)) or (k not in NUMERIC and not isinstance(v, str)):
                raise EvidenceError(f"sources {where}.elements.{name}.{k} has the wrong type")


def validate(data) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("regions"), dict):
        raise EvidenceError("sources.json needs a 'regions' object")
    for region, src in data["regions"].items():
        if not isinstance(src, dict):
            raise EvidenceError(f"sources region '{region}' must be an object")
        for kind in ("figma", "ticket"):
            if kind in src:
                if not isinstance(src[kind], dict):
                    raise EvidenceError(f"sources {region}.{kind} must be an object")
                _check_elements(f"{region}.{kind}", src[kind].get("elements", {}))
        if "steps" in src and not (isinstance(src["steps"], list) and all(isinstance(x, str) for x in src["steps"])):
            raise EvidenceError(f"sources {region}.steps must be a list of step ids")
        api = src.get("api")
        if api is not None and not (isinstance(api, dict) and isinstance(api.get("fields", {}), dict)
                                    and all(isinstance(v, str) for v in api.get("fields", {}).values())):
            raise EvidenceError(f"sources {region}.api.fields must map an API field name to an element name")
        for key in ("urls", "tickets"):
            if key in src and not (isinstance(src[key], list) and all(isinstance(u, str) for u in src[key])):
                raise EvidenceError(f"sources {region}.{key} must be a list of strings")


def load(run_dir: str) -> dict:
    path = os.path.join(run_dir, "sources.json")
    if not os.path.exists(path):
        return {"regions": {}}
    with open(path) as f:
        data = json.load(f)
    validate(data)
    return data


def labels(src: dict) -> list:
    out = []
    if src.get("figma"):
        f = src["figma"]
        out.append(" ".join(str(x) for x in ("figma", f.get("node"), f.get("version")) if x))
    if src.get("api"):
        a = src["api"]
        out.append(" ".join(str(x) for x in ("api", a.get("spec"), a.get("version")) if x))
    if src.get("ticket"):
        out.append("ticket")
    out += [f"url {u}" for u in src.get("urls", [])] + [f"ticket {t}" for t in src.get("tickets", [])]
    return out


def has_truth(src: dict) -> bool:
    """A region can be judged only when something says what is right: elements to measure or fields to map."""
    return bool((src.get("figma") or {}).get("elements") or (src.get("ticket") or {}).get("elements")
                or (src.get("api") or {}).get("fields"))


def _same(prop: str, a, b) -> bool:
    if prop in NUMERIC:
        return abs(a - b) <= 0.5
    return str(a).lower() == str(b).lower() if prop == "color" else a == b


def expected_elements(src: dict):
    """({element: {prop: (value, [source labels])}}, conflicts). A conflict is two sources that disagree: never resolved here."""
    spec, conflicts = {}, []
    for kind, label in (("figma", labels({"figma": src.get("figma") or {}})[0] if src.get("figma") else ""), ("ticket", "ticket")):
        for name, props in ((src.get(kind) or {}).get("elements") or {}).items():
            for prop, value in props.items():
                current = spec.setdefault(name, {}).get(prop)
                if current is None:
                    spec[name][prop] = (value, [label])
                elif _same(prop, current[0], value):
                    current[1].append(label)
                else:
                    conflicts.append({"element": name, "property": prop, "values": {current[1][0]: current[0], label: value}})
    return spec, conflicts


def expected_mapping(data: dict) -> dict:
    out = {}
    for region, src in data.get("regions", {}).items():
        for field, slot in (src.get("api") or {}).get("fields", {}).items():
            if out.setdefault(field, slot) != slot:
                raise EvidenceError(f"sources disagree: API field '{field}' maps to '{out[field]}' and to '{slot}' (region {region})")
    return out
