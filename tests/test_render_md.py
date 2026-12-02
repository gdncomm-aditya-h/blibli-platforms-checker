import json
import os
import tempfile
import unittest

import helpers
from adit_parity import cli, render_md, results


class RenderMdTests(unittest.TestCase):
    def setUp(self):
        self.md = render_md.render_md(helpers.sample_results())

    def test_summary_counts_present(self):
        self.assertIn("| MATCH | 1 |", self.md)
        self.assertIn("| DIFF | 1 |", self.md)

    def test_each_step_has_verdict_line(self):
        lines = [ln for ln in self.md.splitlines() if ln.startswith("## S2")]
        self.assertTrue(lines and "DIFF" in lines[0])

    def test_diff_detail_listed_with_aspect(self):
        self.assertIn("**wording**", self.md)
        self.assertIn("Add to basket", self.md)

    def test_pipe_and_backtick_are_escaped(self):
        self.assertIn("a\\|b", self.md)
        self.assertIn("\\`x\\`", self.md)

    def test_zero_steps_says_no_steps(self):
        self.assertIn("No steps", render_md.render_md(results.finalize({"run": {}, "steps": []})))

    def test_screenshots_linked_relative(self):
        self.assertIn("](report/shots/ios-S2.png)", self.md)
        self.assertNotIn("](/", self.md)

    def test_steps_with_no_difference_are_one_line_not_a_block(self):
        self.assertIn("Steps with no difference: S1.", self.md)
        self.assertNotIn("## S1", self.md)

    def test_cli_report_writes_report_md(self):
        run_dir = tempfile.mkdtemp()
        data = helpers.sample_results()
        results.save(os.path.join(run_dir, "results.json"), data)
        self.assertEqual(cli.main(["report", run_dir]), 0)
        self.assertTrue(os.path.exists(os.path.join(run_dir, "report.md")))


if __name__ == "__main__":
    unittest.main()
