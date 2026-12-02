import json
import os
import tempfile
import unittest

import helpers
from adit_parity import cli, correctness, evidence, platform_picker, render_html, report_data, results, sources
from test_analyze import MK, el, screen, traffic

FIGMA = {"node": "4821:77", "version": "v12", "elements": {"promo.apply_button": {"w": 343, "h": 48, "text": "Apply"}}}
API = {"spec": "POST /v2/cart/promo", "version": "2026-11-20", "fields": {"promo.discountAmount": "promo.discount"}}
SRC = {"figma": FIGMA, "api": API}


def judge(structure, src=SRC, tr=None, **kw):
    return correctness.judge_region("android", "promo", structure, tr if tr is not None else traffic(), MK, src, **kw)


class PickerTests(unittest.TestCase):
    def pick(self, **ticket):
        return platform_picker.pick_platforms(ticket)

    def test_only_wins(self):
        r = self.pick(title="Fix promo on Android only")
        self.assertEqual((r["platforms"], r["confident"]), (["android"], True))
        self.assertEqual(self.pick(description="only iOS is affected")["platforms"], ["ios"])
        self.assertEqual(self.pick(title="mweb only")["platforms"], ["web"])

    def test_labels_and_components(self):
        r = self.pick(title="Promo", labels=["iOS", "web"])
        self.assertEqual((r["platforms"], r["confident"]), (["ios", "web"], True))
        self.assertEqual(self.pick(components=["Android"])["platforms"], ["android"])

    def test_mention_is_a_guess(self):
        r = self.pick(description="Seen on the iPhone and the website")
        self.assertEqual((r["platforms"], r["confident"]), (["ios", "web"], False))

    def test_no_signal_means_all_three_not_confident(self):
        r = self.pick(title="Promo field")
        self.assertEqual((r["platforms"], r["confident"]), (["ios", "android", "web"], False))

    def test_conflicting_only_is_not_confident(self):
        r = self.pick(description="iOS only. Android only.")
        self.assertEqual((r["platforms"], r["confident"]), (["ios", "android"], False))

    def test_words_that_only_contain_a_platform_name_do_not_match(self):
        self.assertFalse(self.pick(title="Cross-platform tooling, webinar")["confident"])
        self.assertEqual(self.pick(title="Radios and androids")["platforms"], ["ios", "android", "web"][:3])

    def test_cli(self):
        path = os.path.join(tempfile.mkdtemp(), "t.json")
        json.dump({"title": "iOS only"}, open(path, "w"))
        self.assertEqual(cli.main(["pick-platforms", path]), 0)
        json.dump(["x"], open(path, "w"))
        self.assertEqual(cli.main(["pick-platforms", path]), 2)


class SourcesTests(unittest.TestCase):
    def test_valid_sources_pass_and_bad_ones_are_rejected(self):
        sources.validate({"regions": {"promo": SRC}})
        for bad in ({}, {"regions": []}, {"regions": {"p": 5}},
                    {"regions": {"p": {"figma": {"elements": {"a": {"w": "48"}}}}}},
                    {"regions": {"p": {"figma": {"elements": {"a": {"weight": 1}}}}}},
                    {"regions": {"p": {"api": {"fields": {"f": 3}}}}},
                    {"regions": {"p": {"urls": "x"}}}):
            with self.assertRaises(evidence.EvidenceError, msg=str(bad)):
                sources.validate(bad)

    def test_missing_file_means_no_sources(self):
        self.assertEqual(sources.load(tempfile.mkdtemp()), {"regions": {}})

    def test_conflict_between_figma_and_ticket_is_found_not_resolved(self):
        src = {"figma": FIGMA, "ticket": {"elements": {"promo.apply_button": {"h": 52, "text": "Apply"}}}}
        spec, conflicts = sources.expected_elements(src)
        self.assertEqual([(c["element"], c["property"]) for c in conflicts], [("promo.apply_button", "h")])
        self.assertEqual(spec["promo.apply_button"]["text"][1], ["figma 4821:77 v12", "ticket"])

    def test_agreeing_sources_are_not_a_conflict(self):
        src = {"figma": FIGMA, "ticket": {"elements": {"promo.apply_button": {"h": 48.3, "text": "Apply"}}}}
        self.assertEqual(sources.expected_elements(src)[1], [])

    def test_has_truth_needs_elements_or_fields(self):
        self.assertFalse(sources.has_truth({"urls": ["https://x"], "tickets": ["A-1"]}))
        self.assertTrue(sources.has_truth(SRC))

    def test_expected_mapping_collects_api_fields(self):
        self.assertEqual(sources.expected_mapping({"regions": {"promo": SRC}}), API["fields"])


class JudgeTests(unittest.TestCase):
    def test_correct(self):
        r = judge(screen())
        self.assertEqual((r["verdict"], r["findings"]), ("CORRECT", []))
        self.assertEqual(r["sources"], ["figma 4821:77 v12", "api POST /v2/cart/promo 2026-11-20"])

    def test_ui_mismatch_names_the_source_and_never_a_cause(self):
        r = judge(screen(button_h=44))
        self.assertEqual(r["verdict"], "INCORRECT-UI")
        f = r["findings"][0]
        self.assertEqual((f["element"], f["property"], f["expected"], f["actual"], f["unit"]), ("promo.apply_button", "h", 48, 44, "dp"))
        self.assertEqual(f["source"], ["figma 4821:77 v12"])

    def test_text_and_missing_element(self):
        s = screen()
        s["elements"][1]["text"] = "Use"
        self.assertEqual(judge(s)["findings"][0]["property"], "text")
        s["elements"] = [e for e in s["elements"] if e["name"] != "promo.apply_button"]
        f = judge(s)["findings"][0]
        self.assertEqual((f["property"], f["actual"]), ("present", "missing"))

    def test_mapping_beats_ui(self):
        r = judge(screen(discount_slot="promo.shipping", button_h=44))
        self.assertEqual(r["verdict"], "INCORRECT-MAPPING")
        self.assertEqual({f["type"] for f in r["findings"]}, {"UI", "MAPPING"})

    def test_mock_not_applied_is_blocked(self):
        r = judge(screen(discount_slot="promo.shipping"), tr=traffic(with_marker=False))
        self.assertEqual(r["verdict"], "BLOCKED")

    def test_no_source_is_unverifiable_even_with_urls_only(self):
        for src in (None, {}, {"urls": ["https://x"]}):
            r = judge(screen(), src=src)
            self.assertEqual(r["verdict"], "UNVERIFIABLE")
            self.assertEqual(r["reason"], "no source of truth for this region")

    def test_conflicting_sources_are_unverifiable_with_both_values_shown(self):
        r = judge(screen(), src={"figma": FIGMA, "ticket": {"elements": {"promo.apply_button": {"h": 52}}}})
        self.assertEqual(r["verdict"], "UNVERIFIABLE")
        self.assertEqual(r["conflicts"][0]["values"], {"figma 4821:77 v12": 48, "ticket": 52})

    def test_no_structure_is_blocked(self):
        self.assertEqual(correctness.judge_region("ios", "promo", None, None, MK, SRC)["verdict"], "BLOCKED")

    def test_colour_ignores_case_and_tolerance_applies(self):
        src = {"figma": {"elements": {"promo.apply_button": {"color": "#0A84FF", "h": 48}}}}
        s = screen()
        s["elements"][1]["style"] = {"color": "#0a84ff"}
        s["elements"][1]["bounds"]["h"] = 49
        self.assertEqual(judge(s, src=src)["verdict"], "CORRECT")
        self.assertEqual(judge(s, src=src, tolerances={"size": 0.5})["verdict"], "INCORRECT-UI")


class RunTests(unittest.TestCase):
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
            for kind, payload in (("structure", shape), ("traffic", traffic())):
                src = os.path.join(scratch, f"{kind}{p}.json")
                json.dump(payload, open(src, "w"))
                cli.main(["ingest", kind, self.run, p, "S4", src])
        self.cfg = os.path.join(self.run, "none.json")

    def saved(self):
        return results.load(os.path.join(self.run, "results.json"))["steps"][0]

    def test_run_writes_per_platform_region_results(self):
        self.assertEqual(cli.main(["correctness", self.run, "--config", self.cfg]), 0)
        c = self.saved()["correctness"]
        self.assertEqual(c["ios"]["promo"]["verdict"], "CORRECT")
        self.assertEqual(c["android"]["promo"]["verdict"], "INCORRECT-MAPPING")

    def test_regions_on_screen_without_sources_are_listed_as_unverifiable(self):
        for p in ("ios", "android"):
            path = os.path.join(self.run, "structure", f"{p}-S4.json")
            data = json.load(open(path))
            data["elements"].append(el("totals.row", 600, text="Total"))
            json.dump(data, open(path, "w"))
        cli.main(["correctness", self.run, "--config", self.cfg])
        self.assertEqual(self.saved()["correctness"]["ios"]["totals"]["verdict"], "UNVERIFIABLE")

    def test_running_twice_gives_the_same_result(self):
        cli.main(["correctness", self.run, "--config", self.cfg])
        first = self.saved()["correctness"]
        cli.main(["correctness", self.run, "--config", self.cfg])
        self.assertEqual(self.saved()["correctness"], first)

    def test_analyze_takes_the_mapping_from_sources_when_there_is_no_expected_json(self):
        cli.main(["analyze", self.run, "--config", self.cfg])
        self.assertEqual([d["class"] for d in self.saved()["diffs"] if d["platforms"] == ["android"] and d["aspect"] == "values"], ["MAPPING"])

    def test_report_shows_region_diagram_and_sources(self):
        cli.main(["correctness", self.run, "--config", self.cfg])
        self.assertEqual(cli.main(["report", self.run]), 0)
        page = open(os.path.join(self.run, "report", "index.html")).read()
        self.assertIn('<svg viewBox', page)
        self.assertIn("figma 4821:77 v12", page)
        self.assertIn("android INCORRECT-MAPPING", page)
        self.assertIn("promo.discount value: found promo.shipping", page)

    def test_hostile_region_name_is_escaped_in_the_diagram_and_the_table(self):
        data = results.load(os.path.join(self.run, "results.json"))
        res = {"platform": "ios", "region": "<img src=x>", "verdict": "CORRECT", "findings": [], "sources": ["<b>s</b>"], "conflicts": [], "reason": ""}
        data["steps"][0]["correctness"] = {"ios": {"<img src=x>": res}}
        results.save(os.path.join(self.run, "results.json"), data)
        page = render_html.render_html(report_data.build(results.finalize(data)), self.run)
        self.assertNotIn("<img src=x>", page)
        self.assertNotIn("<b>s</b>", page)

    def test_empty_panels_say_how_to_fill_them(self):
        page = render_html.render_html(report_data.build(helpers.sample_results()), tempfile.mkdtemp())
        self.assertIn("No region verdicts", page)
        self.assertIn("No source verdicts", page)


class AuditFixTests(unittest.TestCase):
    def pick(self, **t):
        return platform_picker.pick_platforms(t)

    def test_not_only_ios_does_not_give_a_confident_ios_answer(self):
        r = self.pick(description="Promo not only iOS but also Android")
        self.assertFalse(r["confident"])
        self.assertEqual(r["platforms"], ["ios", "android"])
        r = self.pick(description="Android and iOS only")
        self.assertFalse(r["confident"])
        self.assertEqual(r["platforms"], ["ios", "android"])
        self.assertTrue(self.pick(description="iOS only")["confident"])

    def test_bad_figma_value_is_a_clean_error(self):
        for bad in ({"figma": "x"}, {"ticket": []}, {"steps": "S4"}):
            with self.assertRaises(evidence.EvidenceError):
                sources.validate({"regions": {"p": bad}})

    def test_same_field_mapped_to_two_elements_is_an_error(self):
        data = {"regions": {"a": {"api": {"fields": {"f": "a.x"}}}, "b": {"api": {"fields": {"f": "b.y"}}}}}
        with self.assertRaises(evidence.EvidenceError):
            sources.expected_mapping(data)

    def test_mapping_bug_is_not_hidden_by_a_data_finding(self):
        api = {"fields": {"promo.discountAmount": "promo.discount", "promo.code": "promo.input"}}
        s = screen(discount_slot="promo.shipping")
        s["elements"][0]["text"] = "something else"  # promo.code marker not shown
        tr = {"requests": [{"url": "/x", "response": {"d": MK["promo.discountAmount"], "c": "0"}}]}
        r = correctness.judge_region("ios", "promo", s, tr, MK, {"api": api})
        self.assertEqual({f["type"] for f in r["findings"]}, {"MAPPING", "DATA"})
        self.assertEqual(r["verdict"], "INCORRECT-MAPPING")
        self.assertIn("mock did not apply", r["reason"])


class JudgeRunCoverageTests(unittest.TestCase):
    def make(self, platforms=("ios", "android"), have=("ios", "android"), src=None):
        run = tempfile.mkdtemp()
        step = {"id": "S4", "action": "a", "expected": "e", "applies_to": list(platforms), "diffs": [], "results": {}}
        results.save(os.path.join(run, "results.json"), {"run": {}, "platforms": {p: {} for p in platforms}, "steps": [step]})
        json.dump({"regions": src or {"promo": SRC}}, open(os.path.join(run, "sources.json"), "w"))
        scratch = tempfile.mkdtemp()
        for p in have:
            path = os.path.join(scratch, p + ".json")
            json.dump(screen(), open(path, "w"))
            cli.main(["ingest", "structure", run, p, "S4", path])
        return run

    def verdicts(self, run):
        cli.main(["correctness", run, "--config", os.path.join(run, "none.json")])
        c = results.load(os.path.join(run, "results.json"))["steps"][0].get("correctness", {})
        return {p: {r: v["verdict"] for r, v in regions.items()} for p, regions in c.items()}

    def test_region_named_for_the_step_but_missing_from_the_screen_is_judged(self):
        src = {"promo": SRC, "cart": {"steps": ["S4"], "figma": {"elements": {"cart.total": {"h": 24}}}}}
        self.assertEqual(self.verdicts(self.make(src=src))["ios"]["cart"], "INCORRECT-UI")

    def test_source_region_without_steps_is_not_judged_on_unrelated_screens(self):
        src = {"promo": SRC, "cart": {"figma": {"elements": {"cart.total": {"h": 24}}}}}
        self.assertNotIn("cart", self.verdicts(self.make(src=src))["ios"])

    def test_platform_with_no_structure_is_blocked_not_skipped(self):
        v = self.verdicts(self.make(have=("ios",)))
        self.assertEqual(v["android"], {"promo": "BLOCKED"})
        self.assertEqual(v["ios"]["promo"], "CORRECT")

    def test_platform_the_run_does_not_list_is_not_reported(self):
        self.assertNotIn("web", self.verdicts(self.make(platforms=("ios", "android"), have=("ios", "android"))))

    def test_page_survives_an_unknown_verdict(self):
        res = {"platform": "ios", "region": "r", "verdict": "N/A", "findings": [], "sources": [], "conflicts": [], "reason": ""}
        data = results.finalize({"run": {}, "platforms": {}, "steps": [{"id": "S1", "action": "a", "expected": "e", "applies_to": [],
                                                                         "results": {}, "diffs": [], "correctness": {"ios": {"r": res}}}]})
        self.assertIn("<svg", render_html.render_html(report_data.build(data), tempfile.mkdtemp()))


if __name__ == "__main__":
    unittest.main()
