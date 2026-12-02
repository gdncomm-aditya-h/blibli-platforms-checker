import base64
import os
import tempfile
import unittest
import zipfile

import helpers
from adit_parity import cli, render_html, render_md, results

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


class RenderHtmlTests(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp()
        shots = os.path.join(self.run_dir, "report", "shots")
        os.makedirs(shots)
        with open(os.path.join(shots, "ios-S1.png"), "wb") as f:
            f.write(PNG)
        self.data = helpers.sample_results()
        self.html = render_html.render_html(self.data, self.run_dir)

    def test_one_column_per_applicable_platform(self):
        self.assertIn('data-platform="ios"', self.html)
        self.assertIn('data-platform="android"', self.html)
        self.assertNotIn('data-platform="web"', self.html)

    def test_existing_shot_uses_relative_src_and_file_exists(self):
        self.assertIn('src="shots/ios-S1.png"', self.html)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "report", "shots", "ios-S1.png")))

    def test_missing_shot_renders_placeholder(self):
        self.assertIn("no screenshot", self.html)
        self.assertNotIn('src="shots/android-S1.png"', self.html)

    def test_script_tag_in_observed_text_is_escaped(self):
        self.data["steps"][0]["results"]["ios"]["observed"]["texts"] = ["<script>alert(1)</script>"]
        html = render_html.render_html(self.data, self.run_dir)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>alert", html)

    def test_no_absolute_paths_in_html(self):
        self.assertNotIn(self.run_dir, self.html)

    def test_verdict_classes_present(self):
        self.assertIn("verdict-DIFF", self.html)
        self.assertIn("verdict-MATCH", self.html)

    def test_video_embedded_when_file_exists(self):
        os.makedirs(os.path.join(self.run_dir, "report", "video"))
        open(os.path.join(self.run_dir, "report", "video", "ios.mp4"), "wb").write(b"x")
        self.assertIn('<video controls src="video/ios.mp4"', render_html.render_html(self.data, self.run_dir))

    def test_zero_steps_says_no_steps(self):
        html = render_html.render_html(results.finalize({"run": {}, "steps": []}), self.run_dir)
        self.assertIn("No steps", html)

    def test_zip_contains_expected_members(self):
        results.save(os.path.join(self.run_dir, "results.json"), self.data)
        open(os.path.join(self.run_dir, "report.md"), "w").write(render_md.render_md(self.data))
        open(os.path.join(self.run_dir, "report", "index.html"), "w").write(self.html)
        names = zipfile.ZipFile(render_html.make_zip(self.run_dir)).namelist()
        for member in ("results.json", "report.md", "report/index.html", "report/shots/ios-S1.png"):
            self.assertIn(member, names)

    def test_cli_report_writes_html_and_zip(self):
        results.save(os.path.join(self.run_dir, "results.json"), self.data)
        self.assertEqual(cli.main(["report", self.run_dir]), 0)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "report", "index.html")))
        self.assertTrue([f for f in os.listdir(self.run_dir) if f.endswith(".zip")])


if __name__ == "__main__":
    unittest.main()
