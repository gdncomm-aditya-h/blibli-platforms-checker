from __future__ import annotations

import re


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|_", "", str(text).casefold())).strip()


def match_sections(confirmed: list[dict], found: list[str]) -> dict:
    """Map each confirmed section id to an index in `found`, or None.

    Exact normalized heading first; leftovers pair by position only when the counts agree.
    """
    result: dict = {s["id"]: None for s in confirmed}
    used: set = set()
    for section in confirmed:
        want = _norm(section["name"])
        for i, heading in enumerate(found):
            if i not in used and _norm(heading) == want:
                result[section["id"]] = i
                used.add(i)
                break
    left = [s["id"] for s in confirmed if result[s["id"]] is None]
    free = [i for i in range(len(found)) if i not in used]
    if left and len(left) == len(free):
        for sid, i in zip(left, free):
            result[sid] = i
    return result
