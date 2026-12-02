import json
import os
import tempfile
import unittest

import helpers
from adit_parity import cli, compare, correctness, decisions, evidence, render_html, report_data, results
from test_analyze import MK, screen, traffic
from test_correctness import API, FIGMA, SRC


def res(platform, verdict, findings=(), reason=""):
    return {"platform": platform, "region": "promo", "verdict": verdict, "findings": list(findings), "sources": [], "conflicts": [], "reason": reason}


def f(prop="h", actual=44, element="promo.apply_button", typ="UI"):
    return {"type": typ, "element": element, "property": prop, "expected": 48, "actual": actual, "unit": "dp", "source": ["figma"]}


class OutcomeTableTests(unittest.TestCase):
    def outcome(self, per, blind=None):
        return compare.compare_region("promo", per, blind)

    def test_all_correct_is_match(self):
        self.assertEqual(self.outcome({"ios": res("ios", "CORRECT"), "android": res("android", "CORRECT")})["outcome"], "MATCH")

    def test_one_incorrect_is_a_platform_diff_on_that_platform(self):
        r = self.outcome({"ios": res("ios", "CORRECT"), "android": res("android", "INCORRECT-UI", [f()])})
        self.assertEqual(r["outcome"], "PLATFORM DIFF")
        self.assertEqual(r["differences"][0]["platforms"], ["android"])
        self.assertEqual(r["differences"][0]["signature"], "promo|UI|promo.apply_button.h[found=44,expected=48]|android")

    def test_all_incorrect_the_same_way_is_a_shared_defect_not_a_match(self):
        r = self.outcome({"ios": res("ios", "INCORRECT-UI", [f()]), "android": res("android", "INCORRECT-UI", [f()])})
        self.assertEqual(r["outcome"], "SHARED DEFECT")
        self.assertEqual(r["differences"][0]["platforms"], ["android", "ios"])
        self.assertEqual(r["differences"][0]["signature"], "promo|UI|promo.apply_button.h[found=44,expected=48]")

    def test_all_incorrect_in_different_ways_is_a_platform_diff(self):
        r = self.outcome({"ios": res("ios", "INCORRECT-UI", [f(actual=44)]), "android": res("android", "INCORRECT-UI", [f(actual=52)])})
        self.assertEqual(r["outcome"], "PLATFORM DIFF")
        self.assertEqual(len(r["differences"]), 2)

    def test_blocked_beats_everything(self):
        r = self.outcome({"ios": res("ios", "BLOCKED", reason="no structure"), "android": res("android", "INCORRECT-UI", [f()])})
        self.assertEqual(r["outcome"], "BLOCKED")
        self.assertIn("ios: no structure", r["detail"])

    def test_no_source_is_blind_and_low_confidence(self):
        per = {"ios": res("ios", "UNVERIFIABLE", reason="no source of truth for this region"), "android": res("android", "UNVERIFIABLE")}
        self.assertEqual((self.outcome(per, [])["outcome"], self.outcome(per, [])["confidence"]), ("BLIND MATCH", "low"))
        blind = [{"class": "UI", "platforms": ["android", "ios"], "detail": "x", "signature": "s", "allowed": False}]
        self.assertEqual(self.outcome(per, blind)["outcome"], "BLIND DIFF")

    def test_one_platform_is_not_applicable(self):
        self.assertEqual(self.outcome({"ios": res("ios", "CORRECT")})["outcome"], "N/A")


class DecisionTests(unittest.TestCase):
    def test_load_validates_and_missing_file_is_empty(self):
        self.assertEqual(decisions.load(os.path.join(tempfile.mkdtemp(), "none.json")), [])
        self.assertEqual(decisions.load(None), [])
        path = os.path.join(tempfile.mkdtemp(), "d.json")
        for bad in ({}, [1], [{"signature": "s", "decision": "Maybe"}], [{"decision": "Accepted"}]):
            json.dump(bad, open(path, "w"))
            with self.assertRaises(evidence.EvidenceError, msg=str(bad)):
                decisions.load(path)

    def test_accepted_and_wontfix_allow_while_raise_bug_and_needs_decision_stay_open(self):
        for decision, allowed in (("Accepted", True), ("Won't fix", True), ("Raise bug", False), ("Needs decision", False)):
            d = [{"signature": "s", "allowed": True}]
            decisions.apply(d, {"s": {"signature": "s", "decision": decision}})
            self.assertEqual((d[0]["decision"], d[0]["allowed"]), (decision, allowed))

    def test_later_entry_wins(self):
        got = decisions.lookup([{"signature": "s", "decision": "Raise bug"}, {"signature": "s", "decision": "Accepted"}])
        self.assertEqual(got["s"]["decision"], "Accepted")

    def test_undecided_difference_is_untouched(self):
        d = [{"signature": "other", "allowed": False}]
        decisions.apply(d, {"s": {"signature": "s", "decision": "Accepted"}})
        self.assertEqual(d, [{"signature": "other", "allowed": False}])


class RunTests(unittest.TestCase):
    """Android has a mapping bug and a short button. Region 'totals' has no source."""

    def setUp(self):
        self.run = tempfile.mkdtemp()
        step = {"id": "S4", "action": "Apply promo", "expected": "x", "applies_to": ["ios", "android"], "diffs": [],
                "results": {p: {"status": "done", "observed": {"texts": [], "elements": [], "values": {}}, "shot": "x.png", "notes": ""} for p in ("ios", "android")}}
        results.save(os.path.join(self.run, "results.json"), {"run": {"ticket": "IOS-1"}, "platforms": {"ios": {}, "android": {}}, "steps": [step]})
        json.dump(MK, open(os.path.join(self.run, "markers.json"), "w"))
        json.dump({"regions": {"promo": SRC}}, open(os.path.join(self.run, "sources.json"), "w"))
        scratch = tempfile.mkdtemp()
        shapes = {"ios": screen("pt"), "android": screen("dp", discount_slot="promo.shipping", button_h=44)}
        for p, shape in shapes.items():
            shape["elements"].append({"name": "totals.row", "bounds": {"x": 0, "y": 700, "w": 300, "h": 20 if p == "ios" else 30}, "text": "Total"})
            for kind, payload in (("structure", shape), ("traffic", traffic())):
                src = os.path.join(scratch, f"{kind}{p}.json")
                json.dump(payload, open(src, "w"))
                cli.main(["ingest", kind, self.run, p, "S4", src])
        self.cfg = os.path.join(self.run, "none.json")

    def comparison(self):
        return results.load(os.path.join(self.run, "results.json"))["steps"][0]["comparison"]

    def go(self, *extra):
        cli.main(["correctness", self.run, "--config", self.cfg])
        return cli.main(["compare", self.run, "--config", self.cfg, *extra])

    def test_outcomes_per_region(self):
        self.assertEqual(self.go(), 0)
        c = self.comparison()
        self.assertEqual(c["promo"]["outcome"], "PLATFORM DIFF")
        self.assertEqual(c["promo"]["open"], 2)
        self.assertEqual(c["totals"]["outcome"], "BLIND DIFF")
        self.assertEqual(c["totals"]["confidence"], "low")
        self.assertEqual(c["totals"]["differences"][0]["signature"], "totals|UI|totals.row.height[android=30,ios=20]")

    def test_decided_differences_are_not_open_on_the_next_run(self):
        self.go()
        sigs = [d["signature"] for d in self.comparison()["promo"]["differences"]]
        path = os.path.join(self.run, "decisions.json")
        json.dump([{"signature": sigs[0], "decision": "Accepted", "note": "convention"},
                   {"signature": sigs[1], "decision": "Raise bug"}], open(path, "w"))
        self.go("--decisions", path)
        c = self.comparison()["promo"]
        self.assertEqual(c["open"], 1)
        self.assertEqual([d["decision"] for d in c["differences"]], ["Accepted", "Raise bug"])

    def test_missing_correctness_gives_no_comparison_and_no_crash(self):
        self.assertEqual(cli.main(["compare", self.run, "--config", self.cfg]), 0)
        self.assertNotIn("comparison", results.load(os.path.join(self.run, "results.json"))["steps"][0])

    def test_running_twice_is_stable(self):
        self.go()
        first = self.comparison()
        cli.main(["compare", self.run, "--config", self.cfg])
        self.assertEqual(self.comparison(), first)

    def test_bad_decisions_file_is_a_clean_error(self):
        path = os.path.join(self.run, "decisions.json")
        open(path, "w").write("{}")
        self.assertEqual(self.go("--decisions", path), 2)

    def test_analyze_also_honours_decisions(self):
        cli.main(["analyze", self.run, "--config", self.cfg])
        sig = next(d["signature"] for d in results.load(os.path.join(self.run, "results.json"))["steps"][0]["diffs"] if d["class"] == "MAPPING")
        path = os.path.join(self.run, "decisions.json")
        json.dump([{"signature": sig, "decision": "Accepted"}], open(path, "w"))
        cli.main(["analyze", self.run, "--config", self.cfg, "--decisions", path])
        diff = next(d for d in results.load(os.path.join(self.run, "results.json"))["steps"][0]["diffs"] if d["signature"] == sig)
        self.assertTrue(diff["allowed"])

    def test_report_page_shows_outcomes_notes_and_decision_state(self):
        self.go()
        self.assertEqual(cli.main(["report", self.run]), 0)
        page = open(os.path.join(self.run, "report", "index.html")).read()
        self.assertIn("Outcome per region", page)
        self.assertIn("PLATFORM DIFF", page)
        self.assertIn("low confidence", page)
        self.assertIn('id="notes"', page)
        self.assertIn('data-sig="promo|UI|promo.apply_button.h[found=44,expected=48]|android"', page)
        self.assertIn("Export decisions", page)

    def test_md_lists_the_outcomes_but_not_the_comparison_tables(self):
        self.go()
        cli.main(["report", self.run])
        md = open(os.path.join(self.run, "report.md")).read()
        self.assertIn("promo: **PLATFORM DIFF**", md)
        self.assertIn("totals: **BLIND DIFF** (low confidence)", md)


class PageTests(unittest.TestCase):
    def page(self, decided=(), diffs=None):
        data = helpers.sample_results()
        data["steps"][1]["diffs"][0].update(signature="r|UI|x", **{"class": "UI"})
        return render_html.render_html(report_data.build(data, list(decided)), tempfile.mkdtemp())

    def test_existing_decision_is_preselected_and_embedded_for_export(self):
        page = self.page([{"signature": "r|UI|x", "decision": "Accepted", "note": "n"}])
        self.assertIn('<option value="Accepted" selected>', page)
        self.assertIn('"signature": "r|UI|x"', page)

    def test_hostile_text_cannot_break_out_of_the_embedded_json(self):
        page = self.page([{"signature": "r|UI|x", "decision": "Accepted", "note": "</script><b>boom</b>"}])
        self.assertNotIn("</script><b>boom", page)

    def test_hostile_signature_is_escaped_in_the_attribute(self):
        data = helpers.sample_results()
        data["steps"][1]["diffs"][0]["signature"] = '"><script>alert(1)</script>'
        page = render_html.render_html(report_data.build(data), tempfile.mkdtemp())
        self.assertNotIn("<script>alert(1)", page)

    def test_notes_controls_opt_out_of_browser_form_restoration(self):
        page = self.page()
        self.assertIn('<select aria-label="Decision" autocomplete="off">', page)
        self.assertIn('aria-label="Note" autocomplete="off">', page)

    def test_no_differences_says_so(self):
        data = results.finalize({"run": {}, "platforms": {}, "steps": []})
        self.assertIn("No differences to decide on", render_html.render_html(report_data.build(data), tempfile.mkdtemp()))


class HomeTests(unittest.TestCase):
    def test_open_differences_counts_each_signature_once_and_skips_allowed(self):
        data = {"steps": [{"diffs": [{"signature": "a", "allowed": False}, {"signature": "b", "allowed": True}, {"detail": "hand", "allowed": False}],
                           "comparison": {"r": {"differences": [{"signature": "a", "allowed": False}, {"signature": "c", "allowed": False}]}}}]}
        self.assertEqual(len(report_data.open_differences(data)), 3)

    def test_home_shows_open_count_and_the_decision_log(self):
        root = tempfile.mkdtemp()
        run = os.path.join(root, "IOS-1", "20261201-100000")
        os.makedirs(run)
        data = helpers.sample_results()
        results.save(os.path.join(run, "results.json"), data)
        json.dump([{"signature": "r|UI|x", "decision": "Accepted", "note": "convention", "by": "PM", "date": "2026-12-01"}],
                  open(os.path.join(root, "decisions.json"), "w"))
        self.assertEqual(cli.main(["report", run, "--runs-root", root]), 0)
        page = open(os.path.join(root, "index.html")).read()
        self.assertIn("Open differences", page)
        self.assertIn("r|UI|x", page)
        self.assertIn("convention", page)

    def test_bad_decisions_file_does_not_stop_the_run_list(self):
        root = tempfile.mkdtemp()
        open(os.path.join(root, "decisions.json"), "w").write("{}")
        self.assertEqual(cli.main(["runs-index", root]), 0)
        page = open(os.path.join(root, "index.html")).read()
        self.assertIn("decisions.json could not be read", page)
        self.assertIn("No runs yet", page)


class DefaultsTests(unittest.TestCase):
    def test_spacing_is_no_longer_blanket_allowed(self):
        text = open(os.path.join(helpers.ROOT, "defaults", "allowed_differences.md")).read()
        self.assertNotIn("spacing and safe-area insets with the same content", text)
        self.assertIn("beyond the tolerance", text)


class AuditFixTests(unittest.TestCase):
    def step(self, **kw):
        base = helpers.mk_step(("ios", "android"), {"ios": "done", "android": "done"})
        base.update(kw)
        return base

    def test_open_comparison_difference_makes_the_step_a_diff_and_allowed_makes_it_a_match(self):
        d = {"class": "UI", "signature": "s", "allowed": False, "detail": "x", "platforms": ["ios"]}
        comparison = {"promo": {"outcome": "PLATFORM DIFF", "differences": [d]}}
        self.assertEqual(results.compute_verdict(self.step(comparison=comparison)), "DIFF")
        d["allowed"] = True
        self.assertEqual(results.compute_verdict(self.step(comparison=comparison)), "MATCH")

    def test_blocked_comparison_blocks_the_step(self):
        comparison = {"promo": {"outcome": "BLOCKED", "differences": []}}
        self.assertEqual(results.compute_verdict(self.step(comparison=comparison)), "BLOCKED")

    def test_auto_diffs_are_replaced_by_comparison_differences_but_hand_written_stay(self):
        auto = {"signature": "a", "source": "auto", "allowed": False}
        hand = {"detail": "wording", "allowed": False}
        comp = {"signature": "c", "allowed": False}
        step = self.step(diffs=[auto, hand], comparison={"r": {"outcome": "PLATFORM DIFF", "differences": [comp]}})
        self.assertEqual(results.step_differences(step), [hand, comp])
        self.assertEqual(results.step_differences(self.step(diffs=[auto])), [auto])

    def test_allowed_wins_when_the_same_signature_is_allowed_in_one_place(self):
        data = {"steps": [{"diffs": [{"signature": "a", "allowed": True}],
                           "comparison": {"r": {"outcome": "PLATFORM DIFF", "differences": [{"signature": "a", "allowed": False}]}}}]}
        self.assertEqual(report_data.open_differences(data), [])

    def test_a_decision_on_found_44_does_not_silence_found_20(self):
        first = compare.compare_region("promo", {"ios": res("ios", "CORRECT"), "android": res("android", "INCORRECT-UI", [f(actual=44)])})
        worse = compare.compare_region("promo", {"ios": res("ios", "CORRECT"), "android": res("android", "INCORRECT-UI", [f(actual=20)])})
        decided = decisions.lookup([{"signature": first["differences"][0]["signature"], "decision": "Accepted"}])
        decisions.apply(worse["differences"], decided)
        self.assertFalse(worse["differences"][0]["allowed"])
        decisions.apply(first["differences"], decided)
        self.assertTrue(first["differences"][0]["allowed"])

    def test_order_signature_changes_when_the_order_changes(self):
        a, b = screen(), screen()
        b["elements"][0]["bounds"]["y"], b["elements"][1]["bounds"]["y"] = 148, 100
        from adit_parity import analyze
        d1 = analyze.compare_ui({"ios": a, "android": b})[0][0]["signature"]
        c = screen()
        c["elements"][0]["bounds"]["y"], c["elements"][2]["bounds"]["y"] = 400, 100
        d2 = analyze.compare_ui({"ios": a, "android": c})[0][0]["signature"]
        self.assertNotEqual(d1, d2)


class ReportAppliesDecisionsTests(RunTests):
    """Same fixture as RunTests, copied into a real runs folder layout: <root>/<ticket>/<stamp>."""

    def in_runs_folder(self):
        import shutil
        root = tempfile.mkdtemp()
        target = os.path.join(root, "IOS-1", "20261201-100000")
        shutil.copytree(self.run, target)
        return root, target

    def test_report_applies_decisions_so_page_home_and_md_agree(self):
        self.go()
        sigs = [d["signature"] for res_ in self.comparison().values() for d in res_["differences"]]
        self.assertEqual(len(sigs), 3)
        root, run = self.in_runs_folder()
        json.dump([{"signature": s, "decision": "Accepted", "note": "ok", "by": "PM", "date": "2026-12-01"} for s in sigs],
                  open(os.path.join(root, "decisions.json"), "w"))
        self.assertEqual(cli.main(["report", run, "--runs-root", root]), 0)
        page = open(os.path.join(run, "report", "index.html")).read()
        self.assertIn("<dt>Open differences</dt><dd>0</dd>", page)
        self.assertIn("Open differences: 0", open(os.path.join(run, "report.md")).read())
        self.assertIn("</td><td>0</td></tr>", open(os.path.join(root, "index.html")).read())
        self.assertEqual(results.load(os.path.join(run, "results.json"))["steps"][0]["verdict"], "MATCH")
        self.assertIn('<option value="Accepted" selected>', page)
        self.assertIn(">ok</textarea>", page)

    def test_open_counts_agree_without_decisions(self):
        self.go()
        root, run = self.in_runs_folder()
        cli.main(["report", run, "--runs-root", root])
        n = len(report_data.open_differences(results.load(os.path.join(run, "results.json"))))
        self.assertEqual(n, 3)
        self.assertIn(f"<dt>Open differences</dt><dd>{n}</dd>", open(os.path.join(run, "report", "index.html")).read())
        self.assertIn(f"Open differences: {n}", open(os.path.join(run, "report.md")).read())
        self.assertIn(f"</td><td>{n}</td></tr>", open(os.path.join(root, "index.html")).read())
        self.assertEqual(results.load(os.path.join(run, "results.json"))["steps"][0]["verdict"], "DIFF")

    def test_notes_list_each_difference_once_not_the_analyze_copy_too(self):
        cli.main(["analyze", self.run, "--config", self.cfg])
        self.go()
        cli.main(["report", self.run])
        page = open(os.path.join(self.run, "report", "index.html")).read()
        self.assertEqual(page.count('class="note" data-sig='), 3)


if __name__ == "__main__":
    unittest.main()
