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


ms = helpers.mk_section
mss = helpers.mk_sectioned_step


def both(*secs):
    return {"ios": list(secs), "android": list(secs)}


class SectionVerdictTests(unittest.TestCase):
    def test_sectioned_match_needs_no_step_shot(self):
        self.assertEqual(results.compute_verdict(mss(BOTH, both(ms("a"), ms("b")), ["a", "b"])), "MATCH")

    def test_section_without_shot_is_blocked(self):
        secs = {"ios": [ms("a")], "android": [ms("a", shot="")]}
        secs["android"][0]["shot"] = ""
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a"])), "BLOCKED")

    def test_section_not_reached_is_missing(self):
        secs = {"ios": [ms("a"), ms("b")], "android": [ms("a"), ms("b", status="not_reached")]}
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a", "b"])), "MISSING")

    def test_omitted_confirmed_section_is_blocked(self):
        secs = {"ios": [ms("a"), ms("b")], "android": [ms("a")]}
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a", "b"])), "BLOCKED")

    def test_unconfirmed_extra_section_ignored(self):
        secs = {"ios": [ms("a")], "android": [ms("a"), ms("zzz")]}
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a"])), "MATCH")

    def test_not_value_compared_values_diff_ignored(self):
        secs = {"ios": [ms("a"), ms("b", value_compared=False)], "android": [ms("a"), ms("b")]}
        vals = {"aspect": "values", "section": "b", "detail": "d", "allowed": False}
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a", "b"], [vals])), "MATCH")
        wording = dict(vals, aspect="wording")
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a", "b"], [wording])), "DIFF")
        on_a = dict(vals, section="a")
        self.assertEqual(results.compute_verdict(mss(BOTH, secs, ["a", "b"], [on_a])), "DIFF")

    def test_not_value_compared_lists_pairs(self):
        step = mss(BOTH, {"ios": [ms("recommendations", value_compared=False)],
                          "android": [ms("recommendations")]}, ["recommendations"])
        self.assertEqual(results.not_value_compared({"steps": [step]}), [("S1", "Recommendations")])

    def test_sections_of_defaults_empty(self):
        self.assertEqual(results.sections_of(mk(BOTH, {"ios": "done", "android": "done"})), [])


class PagesLoadedTests(unittest.TestCase):
    def _data(self, pages):
        secs = {"ios": [ms("a", pages_loaded=pages)], "android": [ms("a")]}
        return {"steps": [mss(BOTH, secs, ["a"])]}

    def test_rejects_bad_values(self):
        for bad in (6, 0, "3", True):
            with self.assertRaises(results.ResultsError) as cm:
                results.finalize(self._data(bad))
            for part in ("S1", "ios", "a"):
                self.assertIn(part, str(cm.exception))

    def test_accepts_one_five_and_absent(self):
        for ok in (1, 5, None):
            results.finalize(self._data(ok))


if __name__ == "__main__":
    unittest.main()
