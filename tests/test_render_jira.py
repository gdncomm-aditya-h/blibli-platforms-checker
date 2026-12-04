import os
import tempfile
import unittest

import helpers
from adit_parity import cli, render_jira, results


class RenderJiraTests(unittest.TestCase):
    def setUp(self):
        self.text = render_jira.render_jira(helpers.sample_results())

    def test_lists_only_non_match_steps(self):
        self.assertIn("S2", self.text)
        self.assertIn("wording", self.text)
        self.assertNotIn("S1", self.text)

    def test_counts_table_present(self):
        self.assertIn("| DIFF | 1 |", self.text)

    def test_all_match_says_all_steps_match(self):
        data = helpers.sample_results()
        data["steps"] = data["steps"][:1]
        self.assertIn("All steps match", render_jira.render_jira(results.finalize(data)))

    def test_zero_steps_says_no_steps(self):
        self.assertIn("No steps", render_jira.render_jira(results.finalize({"run": {}, "steps": []})))

    def test_no_local_paths(self):
        self.assertNotIn("report/", self.text)
        self.assertNotIn("/Users", self.text)

    def test_cli_jira_prints_comment(self):
        run_dir = tempfile.mkdtemp()
        results.save(os.path.join(run_dir, "results.json"), helpers.sample_results())
        self.assertEqual(cli.main(["jira", run_dir]), 0)


class RenderJiraSectionTests(unittest.TestCase):
    def test_lists_not_value_compared(self):
        text = render_jira.render_jira(helpers.sectioned_results())
        self.assertIn("Not value-compared: S1 Recommendations", text)

    def test_old_sample_has_no_line(self):
        self.assertNotIn("Not value-compared", render_jira.render_jira(helpers.sample_results()))


if __name__ == "__main__":
    unittest.main()
