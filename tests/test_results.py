import unittest

import helpers
from adit_parity import results

mk = helpers.mk_step
BOTH = ("ios", "android")


class ComputeVerdictTests(unittest.TestCase):
    def test_match_when_all_done_no_diffs(self):
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done", "android": "done"})), "MATCH")

    def test_diff_when_unallowed_diff(self):
        d = [{"aspect": "wording", "detail": "x", "allowed": False}]
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done", "android": "done"}, d)), "DIFF")

    def test_allowed_diff_is_still_match(self):
        d = [{"aspect": "elements", "detail": "back button", "allowed": True}]
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done", "android": "done"}, d)), "MATCH")

    def test_missing_when_a_platform_not_reached(self):
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done", "android": "not_reached"})), "MISSING")

    def test_blocked_beats_missing(self):
        s = mk(("ios", "android", "web"), {"ios": "blocked", "android": "not_reached", "web": "done"})
        self.assertEqual(results.compute_verdict(s), "BLOCKED")

    def test_missing_platform_result_is_blocked(self):
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done"})), "BLOCKED")

    def test_single_platform_step_is_na(self):
        self.assertEqual(results.compute_verdict(mk(("web",), {"web": "done"})), "N/A")


class FinalizeTests(unittest.TestCase):
    def test_finalize_counts_summary(self):
        data = {"steps": [
            mk(BOTH, {"ios": "done", "android": "done"}, step_id="S1"),
            mk(BOTH, {"ios": "done", "android": "done"}, [{"aspect": "values", "detail": "d", "allowed": False}], "S2"),
        ]}
        out = results.finalize(data)
        self.assertEqual(out["summary"], {"MATCH": 1, "DIFF": 1, "MISSING": 0, "BLOCKED": 0, "N/A": 0})
        self.assertEqual([s["verdict"] for s in out["steps"]], ["MATCH", "DIFF"])

    def test_zero_steps_summary_all_zero(self):
        out = results.finalize({"steps": []})
        self.assertEqual(out["summary"], {"MATCH": 0, "DIFF": 0, "MISSING": 0, "BLOCKED": 0, "N/A": 0})


if __name__ == "__main__":
    unittest.main()
