import json
import os
import tempfile
import unittest

import helpers
from adit_parity import analyze, cli, config, evidence, results

MK = {"promo.discountAmount": "MK-promo-discountamount-aaaaaa", "promo.code": "MK-promo-code-bbbbbb"}
EXPECTED = {"promo.discountAmount": "promo.discount", "promo.code": "promo.input"}


def el(name, y, h=48, w=343, text="", **style):
    out = {"name": name, "bounds": {"x": 16, "y": y, "w": w, "h": h}}
    if text:
        out["text"] = text
    if style:
        out["style"] = style
    return out


def screen(unit="dp", discount_slot="promo.discount", gap=12, button_h=48):
    """Promo region laid out top to bottom, like a real screen. `gap` is the space between the input and the button;
    every element below moves with it, as it would in the app."""
    specs = [("promo.input", 48, MK["promo.code"]), ("promo.apply_button", button_h, "Apply"),
             ("promo.discount", 24, ""), ("promo.shipping", 24, "")]
    gaps = [gap, 12, 12]
    y, els = 100, []
    for i, (name, h, text) in enumerate(specs):
        els.append(el(name, y, h=h, text=MK["promo.discountAmount"] if name == discount_slot else text))
        y += h + (gaps[i] if i < len(gaps) else 0)
    return {"unit": unit, "elements": els}


def traffic(with_marker=True):
    return {"requests": [{"method": "POST", "url": "/v2/cart/promo", "status": 200,
                          "response": {"discountAmount": MK["promo.discountAmount"] if with_marker else "0"}}]}


class EvidenceTests(unittest.TestCase):
    def test_valid_structure_passes(self):
        evidence.validate_structure(screen())

    def test_bad_structures_are_rejected(self):
        bad = [{"unit": "cm", "elements": []}, {"unit": "dp"}, {"unit": "dp", "elements": [{"name": "", "bounds": {}}]},
               {"unit": "dp", "elements": [{"name": "a", "bounds": {"x": 0, "y": 0, "w": -1, "h": 1}}]},
               {"unit": "dp", "elements": [{"name": "a", "bounds": {"x": 0, "y": 0, "w": float("nan"), "h": 1}}]},
               {"unit": "dp", "elements": [{"name": "a", "bounds": {"x": 0, "y": 0, "w": True, "h": 1}}]},
               {"unit": "dp", "elements": [{"name": "a", "text": 5, "bounds": {"x": 0, "y": 0, "w": 1, "h": 1}}]}]
        for data in bad:
            with self.assertRaises(evidence.EvidenceError, msg=str(data)):
                evidence.validate_structure(data)

    def test_bad_traffic_is_rejected(self):
        for data in ({}, {"requests": [{}]}, {"requests": "x"}):
            with self.assertRaises(evidence.EvidenceError):
                evidence.validate_traffic(data)

    def test_unsafe_targets_are_rejected(self):
        run = tempfile.mkdtemp()
        for kind, plat, step in (("structure", "ios", "../x"), ("structure", "ios", "a/b"), ("structure", "tv", "S1"), ("logs", "ios", "S1")):
            with self.assertRaises(evidence.EvidenceError):
                evidence.path_for(run, kind, plat, step)

    def test_ingest_stores_and_load_returns_none_when_absent(self):
        run, src = tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "s.json")
        json.dump(screen(), open(src, "w"))
        dest = evidence.ingest(run, "structure", "ios", "S4", src)
        self.assertTrue(dest.endswith(os.path.join("structure", "ios-S4.json")))
        self.assertEqual(evidence.load(run, "structure", "ios", "S4")["unit"], "dp")
        self.assertIsNone(evidence.load(run, "structure", "android", "S4"))

    def test_invalid_file_is_not_stored(self):
        run, src = tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "s.json")
        json.dump({"unit": "dp"}, open(src, "w"))
        self.assertEqual(cli.main(["ingest", "structure", run, "ios", "S4", src]), 2)
        self.assertFalse(os.path.exists(os.path.join(run, "structure")))


class MappingTests(unittest.TestCase):
    def check(self, structure, tr=None):
        return analyze.check_mapping("android", structure, tr, MK, EXPECTED)

    def test_correct_slot_gives_no_diff(self):
        diffs, rows = self.check(screen(), traffic())
        self.assertEqual(diffs, [])
        self.assertTrue(all(r["expected"] in r["slots"] for r in rows))

    def test_wrong_slot_is_mapping_with_evidence(self):
        diffs, _ = self.check(screen(discount_slot="promo.shipping"), traffic())
        self.assertEqual([d["class"] for d in diffs], ["MAPPING"])
        self.assertIn("promo.shipping", diffs[0]["detail"])
        self.assertEqual(diffs[0]["evidence"]["found"], ["promo.shipping"])
        self.assertEqual(diffs[0]["signature"], "promo|MAPPING|promo.discountAmount[found=promo.shipping]")

    def test_missing_from_screen_is_mapping(self):
        diffs, _ = self.check(screen(discount_slot="nowhere"), traffic())
        self.assertIn("not on the screen", diffs[0]["detail"])

    def test_marker_not_in_api_response_is_data_not_mapping(self):
        diffs, _ = self.check(screen(discount_slot="promo.shipping"), traffic(with_marker=False))
        self.assertEqual([d["class"] for d in diffs], ["DATA"])

    def test_without_traffic_it_still_checks_the_screen(self):
        diffs, rows = self.check(screen(discount_slot="promo.shipping"), None)
        self.assertEqual([d["class"] for d in diffs], ["MAPPING"])
        self.assertIsNone(rows[0]["in_traffic"])

    def test_field_not_on_this_step_is_skipped(self):
        diffs, rows = analyze.check_mapping("ios", {"unit": "dp", "elements": [el("cart.title", 10, text="Cart")]}, None, MK, EXPECTED)
        self.assertEqual((diffs, rows), ([], []))

    def test_percent_sign_in_field_name_does_not_crash(self):
        diffs, _ = analyze.check_mapping("ios", screen(discount_slot="promo.shipping"), None, {"disc%ount": MK["promo.discountAmount"]},
                                         {"disc%ount": "promo.discount"})
        self.assertEqual(diffs[0]["signature"], "promo|MAPPING|disc%ount[found=promo.shipping]")


class UiTests(unittest.TestCase):
    def test_identical_screens_have_no_diff_and_units_do_not_matter(self):
        diffs, measures = analyze.compare_ui({"ios": screen("pt"), "android": screen("dp"), "web": screen("px")})
        self.assertEqual(diffs, [])
        self.assertIn("promo.apply_button", measures)

    def test_within_tolerance_is_ignored_and_tolerance_is_configurable(self):
        s = {"ios": screen(button_h=48), "android": screen(button_h=49)}
        self.assertEqual(analyze.compare_ui(s)[0], [])
        self.assertEqual(len(analyze.compare_ui(s, {"size": 0.5})[0]), 1)

    def test_height_difference_reports_numbers_in_each_unit(self):
        diffs, _ = analyze.compare_ui({"ios": screen("pt"), "android": screen("dp"), "web": screen("px", button_h=44)})
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0]["class"], "UI")
        self.assertIn("web 44 px", diffs[0]["detail"])
        self.assertIn("ios 48 pt", diffs[0]["detail"])
        self.assertEqual(diffs[0]["signature"], "promo|UI|promo.apply_button.height[android=48,ios=48,web=44]")

    def test_one_moved_element_is_one_difference_not_a_flood(self):
        """Android has 8 more space before the button, so the button and everything below it sit 8 lower.
        Only the gap that changed is reported."""
        diffs, _ = analyze.compare_ui({"ios": screen(), "android": screen(gap=20)})
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0]["class"], "UI")
        self.assertIn("gap to promo.apply_button", diffs[0]["detail"])

    def test_different_order_is_one_difference(self):
        a, b = screen(), screen()
        b["elements"][0]["bounds"]["y"], b["elements"][1]["bounds"]["y"] = 148, 100
        diffs, _ = analyze.compare_ui({"ios": a, "android": b})
        self.assertEqual([d["aspect"] for d in diffs], ["order"])

    def test_colour_compare_ignores_case_and_flags_real_difference(self):
        a, b = screen(), screen()
        a["elements"][1]["style"] = {"color": "#0A84FF"}
        b["elements"][1]["style"] = {"color": "#0a84ff"}
        self.assertEqual(analyze.compare_ui({"ios": a, "android": b})[0], [])
        b["elements"][1]["style"]["color"] = "#ff0000"
        self.assertEqual(len(analyze.compare_ui({"ios": a, "android": b})[0]), 1)

    def test_single_platform_compares_nothing(self):
        self.assertEqual(analyze.compare_ui({"ios": screen()}), ([], {}))


class EndToEndTests(unittest.TestCase):
    """The planted-bug case: one mapping bug and one padding bug, and nothing else."""

    def setUp(self):
        self.run = tempfile.mkdtemp()
        scratch = tempfile.mkdtemp()
        step = {"id": "S4", "action": "Apply promo", "expected": "Discount shows", "applies_to": ["ios", "android", "web"],
                "results": {p: {"status": "done", "observed": {"texts": [], "elements": [], "values": {}}, "shot": f"report/shots/{p}-S4.png", "notes": ""}
                            for p in ("ios", "android", "web")}, "diffs": [{"aspect": "wording", "detail": "by hand", "allowed": True}]}
        data = {"run": {"ticket": "IOS-1", "title": "Promo"}, "platforms": {"ios": {}, "android": {}, "web": {}}, "steps": [step]}
        results.save(os.path.join(self.run, "results.json"), data)
        json.dump(MK, open(os.path.join(self.run, "markers.json"), "w"))
        json.dump(EXPECTED, open(os.path.join(self.run, "expected.json"), "w"))
        shapes = {"ios": screen("pt"), "android": screen("dp", discount_slot="promo.shipping", gap=20), "web": screen("px")}
        for platform, shape in shapes.items():
            for kind, payload in (("structure", shape), ("traffic", traffic())):
                src = os.path.join(scratch, f"{kind}-{platform}.json")
                json.dump(payload, open(src, "w"))
                self.assertEqual(cli.main(["ingest", kind, self.run, platform, "S4", src]), 0)

    def diffs(self):
        return results.load(os.path.join(self.run, "results.json"))["steps"][0]["diffs"]

    def test_exactly_the_two_planted_bugs_are_reported(self):
        self.assertEqual(cli.main(["analyze", self.run, "--config", os.path.join(self.run, "none.json")]), 0)
        auto = [d for d in self.diffs() if d.get("source") == "auto"]
        self.assertEqual(sorted(d["class"] for d in auto), ["MAPPING", "UI"])
        mapping = next(d for d in auto if d["class"] == "MAPPING")
        padding = next(d for d in auto if d["class"] == "UI")
        self.assertEqual(mapping["platforms"], ["android"])
        self.assertIn("gap to promo.apply_button", padding["detail"])

    def test_running_twice_does_not_duplicate_and_keeps_hand_written_diffs(self):
        for _ in range(2):
            cli.main(["analyze", self.run, "--config", os.path.join(self.run, "none.json")])
        diffs = self.diffs()
        self.assertEqual(len([d for d in diffs if d.get("source") == "auto"]), 2)
        self.assertEqual([d for d in diffs if "source" not in d][0]["detail"], "by hand")

    def test_report_shows_classes_data_panel_and_measures_and_step_becomes_diff(self):
        cli.main(["analyze", self.run, "--config", os.path.join(self.run, "none.json")])
        self.assertEqual(cli.main(["report", self.run]), 0)
        page = open(os.path.join(self.run, "report", "index.html")).read()
        self.assertIn('class="chip cls-MAPPING"', page)
        self.assertIn('class="slot-bad">promo.shipping', page)
        self.assertIn("promo.apply_button", page)  # measures table
        self.assertEqual(results.load(os.path.join(self.run, "results.json"))["steps"][0]["verdict"], "DIFF")

    def test_tolerance_from_config_is_used(self):
        cfg = os.path.join(self.run, "config.json")
        json.dump({"tolerances": {"gap": 50}}, open(cfg, "w"))
        cli.main(["analyze", self.run, "--config", cfg])
        self.assertEqual(len([d for d in self.diffs() if d.get("class") == "UI"]), 0)


class ConfigToleranceTests(unittest.TestCase):
    def test_bad_tolerances_are_rejected(self):
        for bad in ({"tolerances": {"size": -1}}, {"tolerances": {"colour": 1}}, {"tolerances": {"gap": True}}, {"tolerances": 3}):
            with self.assertRaises(config.ConfigError, msg=str(bad)):
                config._check_tolerances(bad)

    def test_page_without_marker_evidence_says_how_to_fill_the_panel(self):
        from adit_parity import render_html, report_data
        page = render_html.render_html(report_data.build(helpers.sample_results()), tempfile.mkdtemp())
        self.assertIn("No marker evidence", page)


class AuditFixTests(unittest.TestCase):
    def test_non_numeric_font_size_and_colour_are_rejected_at_ingest(self):
        for style in ({"font_size": "14px"}, {"color": 5}, "bold"):
            data = {"unit": "dp", "elements": [{"name": "a", "bounds": {"x": 0, "y": 0, "w": 1, "h": 1}, "style": style}]}
            with self.assertRaises(evidence.EvidenceError, msg=str(style)):
                evidence.validate_structure(data)

    def test_duplicate_element_names_are_rejected(self):
        data = {"unit": "dp", "elements": [el("a", 0), el("a", 60)]}
        with self.assertRaises(evidence.EvidenceError):
            evidence.validate_structure(data)

    def test_half_unit_jitter_in_a_row_is_not_an_order_difference(self):
        def row(left_y):
            return {"unit": "dp", "elements": [el("r.top", 0, h=20), el("r.left", left_y, h=20, w=100), {**el("r.right", 40, h=20, w=100), "bounds": {"x": 200, "y": 40, "w": 100, "h": 20}}]}
        diffs, _ = analyze.compare_ui({"ios": row(40), "android": row(40.5)})
        self.assertEqual([d for d in diffs if d["aspect"] == "order"], [])

    def test_gap_checks_still_run_when_a_row_is_present(self):
        a = {"unit": "dp", "elements": [el("r.top", 0, h=20), el("r.left", 40, h=20)]}
        b = {"unit": "dp", "elements": [el("r.top", 0, h=20), el("r.left", 60, h=20)]}
        self.assertEqual(len(analyze.compare_ui({"ios": a, "android": b})[0]), 1)

    def test_a_step_id_with_a_dot_does_not_abort_the_run(self):
        run = tempfile.mkdtemp()
        data = {"run": {}, "platforms": {}, "steps": [{"id": "S4.1", "action": "a", "expected": "e", "applies_to": [], "results": {}, "diffs": []},
                                                      {"id": "S5", "action": "a", "expected": "e", "applies_to": [], "results": {}, "diffs": []}]}
        results.save(os.path.join(run, "results.json"), data)
        self.assertEqual(analyze.analyze_run(run), {"MAPPING": 0, "DATA": 0, "UI": 0})

    def test_allowed_set_by_hand_survives_a_second_analyze(self):
        t = EndToEndTests("test_running_twice_does_not_duplicate_and_keeps_hand_written_diffs")
        t.setUp()
        none = os.path.join(t.run, "none.json")
        cli.main(["analyze", t.run, "--config", none])
        data = results.load(os.path.join(t.run, "results.json"))
        for d in data["steps"][0]["diffs"]:
            if d.get("class") == "UI":
                d["allowed"] = True
        results.save(os.path.join(t.run, "results.json"), data)
        cli.main(["analyze", t.run, "--config", none])
        ui = [d for d in t.diffs() if d.get("class") == "UI"]
        mapping = [d for d in t.diffs() if d.get("class") == "MAPPING"]
        self.assertTrue(ui[0]["allowed"])
        self.assertFalse(mapping[0]["allowed"])

    def test_data_difference_blocks_the_step_instead_of_calling_it_a_diff(self):
        step = helpers.mk_step(("ios", "android"), {"ios": "done", "android": "done"},
                               [{"aspect": "values", "class": "DATA", "detail": "x", "allowed": False}])
        self.assertEqual(results.compute_verdict(step), "BLOCKED")
        step["diffs"].append({"aspect": "values", "class": "MAPPING", "detail": "y", "allowed": False})
        self.assertEqual(results.compute_verdict(step), "BLOCKED")
        step["diffs"] = [step["diffs"][1]]
        self.assertEqual(results.compute_verdict(step), "DIFF")

    def test_expected_json_that_is_not_an_object_is_a_clean_error(self):
        run = tempfile.mkdtemp()
        results.save(os.path.join(run, "results.json"), {"run": {}, "platforms": {}, "steps": []})
        open(os.path.join(run, "expected.json"), "w").write("[1]")
        self.assertEqual(cli.main(["analyze", run, "--config", os.path.join(run, "none.json")]), 2)

    def test_headers_and_tokens_are_not_stored_with_traffic(self):
        run, src = tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "t.json")
        json.dump({"requests": [{"method": "GET", "url": "/x", "status": 200, "response": {"a": 1},
                                 "headers": {"Authorization": "Bearer SECRET"}}]}, open(src, "w"))
        dest = evidence.ingest(run, "traffic", "ios", "S1", src)
        self.assertNotIn("SECRET", open(dest).read())
        self.assertEqual(json.load(open(dest))["requests"][0]["response"], {"a": 1})


if __name__ == "__main__":
    unittest.main()
