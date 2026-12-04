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


def mk_section(sid, status="done", shot=None, value_compared=True, pages_loaded=None):
    sec = {"id": sid, "heading": sid, "status": status, "notes": "",
           "observed": {"texts": [], "elements": [], "values": {}}, "value_compared": value_compared}
    if shot is None and status == "done":
        shot = f"report/shots/S1-{sid}-x.png"
    sec["shot"] = shot or ""
    if pages_loaded is not None:
        sec["pages_loaded"] = pages_loaded
    return sec


def mk_sectioned_step(applies, per_platform_sections, step_sections, diffs=(), step_id="S1"):
    return {
        "id": step_id, "action": "do it", "expected": "it works", "applies_to": list(applies),
        "sections": [{"id": s, "name": s.title()} for s in step_sections],
        "results": {p: {"status": "done", "observed": {"texts": [], "elements": [], "values": {}},
                        "notes": "", "sections": secs} for p, secs in per_platform_sections.items()},
        "diffs": list(diffs),
    }


def sectioned_results():
    from adit_parity import results

    both = ["ios", "android"]

    def sec(sid, heading, vc=True, **extra):
        s = mk_section(sid, value_compared=vc, shot=f"report/shots/S1-{sid}-x.png")
        s["heading"] = heading
        s.update(extra)
        return s

    ios = [sec("vouchers", "Vouchers"),
           sec("recommendations", "Recs", False, notes="no mock", pages_loaded=3,
               observed={"texts": ["<script>x</script>", "a|b"], "elements": [], "values": {}},
               page_shots=["report/shots/S1-recommendations-p2-ios.png"])]
    android = [sec("vouchers", "Voucher"), sec("recommendations", "Recs", False, pages_loaded=3)]
    step = mk_sectioned_step(both, {"ios": ios, "android": android}, ["vouchers", "recommendations"])
    step["sections"][1]["name"] = "Recommendations"
    step["diffs"] = [{"aspect": "wording", "section": "vouchers", "detail": "Voucher vs Vouchers", "allowed": False}]
    data = {
        "run": {"ticket": "IOS-2", "title": "PDP", "environment": "preprod", "language": "id",
                "started_at": "2026-12-04T10:00:00", "warnings": ["Language not confirmed on web"]},
        "platforms": {"ios": {"device": "a", "build_version": "15.1.0", "build_number": "151006"},
                      "android": {"device": "b", "build_version": "15.1.0", "build_number": "151010"}},
        "steps": [step],
    }
    return results.finalize(data)
