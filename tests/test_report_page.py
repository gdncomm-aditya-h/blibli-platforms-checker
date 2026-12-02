import json
import os
import tempfile
import unittest
from unittest import mock

import helpers
from adit_parity import cli, render_html, report_data, results


def write_run(root, ticket, stamp, data):
    run_dir = os.path.join(root, ticket, stamp)
    os.makedirs(run_dir)
    results.save(os.path.join(run_dir, "results.json"), data)
    return run_dir


class ReportDataTests(unittest.TestCase):
    def test_build_adds_version_and_validates(self):
        rd = report_data.build(helpers.sample_results())
        self.assertEqual(rd["report_version"], report_data.REPORT_VERSION)

    def test_summary_mismatch_is_rejected(self):
        data = helpers.sample_results()
        data["summary"]["MATCH"] += 1
        with self.assertRaises(report_data.ReportDataError):
            report_data.build(data)

    def test_step_without_verdict_is_rejected(self):
        data = helpers.sample_results()
        del data["steps"][0]["verdict"]
        with self.assertRaises(report_data.ReportDataError):
            report_data.build(data)

    def test_finalize_marks_schema_version_and_v1_files_still_load(self):
        data = helpers.sample_results()
        self.assertEqual(data["schema_version"], results.SCHEMA_VERSION)
        data.pop("schema_version")  # a version 1 file has none
        self.assertEqual(results.finalize(data)["schema_version"], results.SCHEMA_VERSION)


class MandatoryPageTests(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp()
        results.save(os.path.join(self.run_dir, "results.json"), helpers.sample_results())

    def test_report_writes_page_data_md_and_zip(self):
        self.assertEqual(cli.main(["report", self.run_dir]), 0)
        for name in ("report-data.json", "report.md", os.path.join("report", "index.html")):
            self.assertTrue(os.path.exists(os.path.join(self.run_dir, name)), name)

    def test_no_html_flag_is_gone(self):
        with self.assertRaises(SystemExit):
            cli.main(["report", self.run_dir, "--no-html"])

    def test_page_failure_fails_the_run_and_leaves_nothing_half_written(self):
        with mock.patch.object(render_html, "render_html", side_effect=RuntimeError("boom")):
            self.assertEqual(cli.main(["report", self.run_dir]), 2)
        self.assertFalse(os.path.exists(os.path.join(self.run_dir, "report", "index.html")))
        self.assertFalse(os.path.exists(os.path.join(self.run_dir, "report.md")))
        self.assertFalse([f for f in os.listdir(self.run_dir) if f.endswith(".zip")])

    def test_one_broken_panel_does_not_take_the_page_down(self):
        data = report_data.build(helpers.sample_results())

        def boom(d, r):
            raise ValueError("bad panel")

        panels = (("summary", "Summary", boom),) + render_html.PANELS[1:]
        with mock.patch.object(render_html, "PANELS", panels):
            page = render_html.render_html(data, self.run_dir)
        self.assertIn("This panel failed to render", page)
        self.assertIn("bad panel", page)
        self.assertIn('id="p-compare"', page)

    def test_markdown_points_at_the_page(self):
        cli.main(["report", self.run_dir])
        self.assertIn("report/index.html", open(os.path.join(self.run_dir, "report.md")).read())

    def test_zip_has_report_data(self):
        import zipfile
        cli.main(["report", self.run_dir])
        zips = [f for f in os.listdir(self.run_dir) if f.endswith(".zip")]
        self.assertIn("report-data.json", zipfile.ZipFile(os.path.join(self.run_dir, zips[0])).namelist())


class PageContentTests(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp()
        self.page = render_html.render_html(report_data.build(helpers.sample_results()), self.run_dir)

    def test_panels_and_nav_present(self):
        for pid in ("summary", "compare", "evidence"):
            self.assertIn(f'id="p-{pid}"', self.page)
            self.assertIn(f'href="#p-{pid}"', self.page)

    def test_theme_toggle_present_and_page_is_self_contained(self):
        self.assertIn('id="theme"', self.page)
        self.assertIn("prefers-color-scheme:dark", self.page)
        for remote in ("http://", "https://", "<link ", " src=\"//"):
            self.assertNotIn(remote, self.page)

    def test_run_data_never_lands_inside_the_script(self):
        data = report_data.build(helpers.sample_results())
        data["steps"][0]["action"] = "</script><b>x</b>"
        page = render_html.render_html(data, self.run_dir)
        self.assertNotIn("</script><b>", page)


class RunsHomeTests(unittest.TestCase):
    def test_lists_runs_newest_first_with_relative_links(self):
        root = tempfile.mkdtemp()
        old = helpers.sample_results()
        old["run"].update(ticket="IOS-1", started_at="2026-11-01T10:00:00")
        new = helpers.sample_results()
        new["run"].update(ticket="IOS-2", started_at="2026-12-01T10:00:00")
        for ticket, stamp, data in (("IOS-1", "20261101-100000", old), ("IOS-2", "20261201-100000", new)):
            run_dir = write_run(root, ticket, stamp, data)
            self.assertEqual(cli.main(["report", run_dir, "--runs-root", root]), 0)
        page = open(os.path.join(root, "index.html")).read()
        self.assertLess(page.index("IOS-2"), page.index("IOS-1"))
        self.assertIn('href="IOS-2/20261201-100000/report/index.html"', page)
        self.assertNotIn(root, page)

    def test_empty_root_says_no_runs(self):
        root = tempfile.mkdtemp()
        self.assertEqual(cli.main(["runs-index", root]), 0)
        self.assertIn("No runs yet", open(os.path.join(root, "index.html")).read())

    def test_unreadable_run_is_skipped_not_fatal(self):
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "IOS-9", "x"))
        open(os.path.join(root, "IOS-9", "x", "report-data.json"), "w").write("{not json")
        self.assertEqual(report_data.load_runs(root), [])

    def test_hostile_ticket_text_is_escaped(self):
        root = tempfile.mkdtemp()
        data = helpers.sample_results()
        data["run"]["title"] = "<img src=x onerror=alert(1)>"
        run_dir = write_run(root, "IOS-3", "20261201-100000", data)
        cli.main(["report", run_dir, "--runs-root", root])
        self.assertNotIn("<img src=x", open(os.path.join(root, "index.html")).read())


class SchemaFilesTests(unittest.TestCase):
    def test_region_schema_is_valid_json_with_required_fields(self):
        with open(os.path.join(helpers.ROOT, "docs", "schema", "region.schema.json")) as f:
            schema = json.load(f)
        self.assertEqual(schema["required"], ["unit", "elements"])


if __name__ == "__main__":
    unittest.main()


class AuditFixTests(unittest.TestCase):
    def test_verdict_colours_apply_to_chips_only_not_the_whole_step(self):
        self.assertNotRegex(render_html.CSS, r"(^|\n)\.verdict-")
        self.assertIn(".chip.verdict-MATCH", render_html.CSS)

    def test_runs_root_is_created_when_missing(self):
        root = os.path.join(tempfile.mkdtemp(), "not", "yet")
        self.assertEqual(cli.main(["runs-index", root]), 0)
        self.assertTrue(os.path.exists(os.path.join(root, "index.html")))
