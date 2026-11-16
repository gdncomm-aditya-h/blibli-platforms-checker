import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))


def mk_step(applies, statuses, diffs=(), step_id="S1"):
    return {
        "id": step_id,
        "action": "do it",
        "expected": "it works",
        "applies_to": list(applies),
        "results": {
            p: {"status": s, "observed": {"texts": [], "elements": [], "values": {}}, "shot": "report/shots/x.png", "notes": ""}
            for p, s in statuses.items()
        },
        "diffs": list(diffs),
    }


def sample_results():
    from adit_parity import results

    def res(platform, step_id, texts):
        return {"status": "done", "observed": {"texts": texts, "elements": [], "values": {}},
                "shot": f"report/shots/{platform}-{step_id}.png", "notes": ""}

    both = ["ios", "android"]
    data = {
        "run": {"ticket": "IOS-1", "title": "Add to cart", "environment": "uatb", "started_at": "2026-11-16T10:30:00"},
        "platforms": {"ios": {"device": "slot-a"}, "android": {"device": "emulator-5554"}},
        "steps": [
            {"id": "S1", "action": "Open the app", "expected": "Home shows", "applies_to": both,
             "results": {p: res(p, "S1", ["Home"]) for p in both}, "diffs": []},
            {"id": "S2", "action": "Tap add", "expected": "Cart updates", "applies_to": both,
             "results": {"ios": res("ios", "S2", ["Add to cart", "a|b", "`x`"]),
                         "android": res("android", "S2", ["Add to basket"])},
             "diffs": [{"aspect": "wording", "detail": "iOS says Add to cart, Android says Add to basket", "allowed": False}]},
        ],
    }
    return results.finalize(data)
