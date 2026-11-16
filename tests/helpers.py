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
            p: {"status": s, "observed": {"texts": [], "elements": [], "values": {}}, "shot": "", "notes": ""}
            for p, s in statuses.items()
        },
        "diffs": list(diffs),
    }
