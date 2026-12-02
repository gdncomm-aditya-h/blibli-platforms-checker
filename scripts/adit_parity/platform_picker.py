"""Which platforms does a ticket touch? Signals in order: "<platform> only" in the text, then labels or components,
then any mention in the text. No signal means all three, and the answer says it is a guess so the QA confirms it."""
from __future__ import annotations

import re

PATTERNS = {
    "ios": r"\bios\b|\biphone\b|\bipad\b",
    "android": r"\bandroid\b",
    "web": r"\bm?-?web\b|\bwebsite\b|\bbrowser\b",
}
ALL = ("ios", "android", "web")


def _found(text: str) -> list:
    return [p for p in ALL if re.search(PATTERNS[p], text)]


def pick_platforms(ticket: dict) -> dict:
    """ticket: {"title", "description", "labels": [...], "components": [...]}. Returns platforms, a reason and `confident`."""
    text = " ".join(str(ticket.get(k) or "") for k in ("title", "description")).lower()
    tags = [str(t).lower() for k in ("labels", "components") for t in (ticket.get(k) or [])]
    only = [p for p in ALL if re.search(rf"(?:{PATTERNS[p]})[\s-]+only|only[\s-]+(?:{PATTERNS[p]})", text)]
    mentioned = _found(text)
    if len(only) == 1 and mentioned == only:
        return {"platforms": only, "reason": f"the ticket says {only[0]} only", "confident": True}
    if len(only) == 1:  # "only" next to a platform, but another platform is named too: do not skip the QA's check
        return {"platforms": mentioned, "reason": f"the ticket says {only[0]} only but also names {', '.join(p for p in mentioned if p != only[0])}", "confident": False}
    if len(only) > 1:
        return {"platforms": only, "reason": "the ticket says 'only' for more than one platform", "confident": False}
    tagged = [p for p in ALL if any(re.fullmatch(PATTERNS[p], t) for t in tags)]
    if tagged:
        return {"platforms": tagged, "reason": "from the ticket labels or components", "confident": True}
    if mentioned:
        return {"platforms": mentioned, "reason": "mentioned in the ticket text", "confident": False}
    return {"platforms": list(ALL), "reason": "no platform signal in the ticket, so all three", "confident": False}
