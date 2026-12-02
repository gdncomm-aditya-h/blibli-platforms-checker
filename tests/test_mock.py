import json
import os
import tempfile
import unittest
from unittest import mock as umock

import helpers
from adit_parity import cli, config, mock, preflight, render_html, report_data, runner
from test_preflight import fake

CHECK = {"mock": {"check": {"ios": ["mockctl", "status", "ios"], "android": ["mockctl", "status", "android"],
                            "web": ["mockctl", "status", "web"]}}}


def runner_with(off=()):
    """A run() where the mock check exits non-zero for the platforms in `off`."""
    base = fake()

    def run(cmd, cwd=None, check=True, timeout=None):
        if cmd[:2] == ["mockctl", "status"]:
            if cmd[2] in off:
                raise runner.CommandError("mock is off")
            return ""
        return base(cmd, cwd, check)
    return run


class MarkerTests(unittest.TestCase):
    def test_markers_are_unique_recognisable_and_stable(self):
        fields = ["promo.code", "promo.discountAmount", "Promo.Discount Amount"]
        m = mock.make_markers(fields)
        self.assertEqual(len(set(m.values())), 3)
        self.assertTrue(all(v.startswith("MK-") for v in m.values()))
        self.assertEqual(m, mock.make_markers(fields))

    def test_adding_a_field_does_not_change_the_others(self):
        before = mock.make_markers(["a", "b"])
        after = mock.make_markers(["a", "c", "b"])
        self.assertEqual(before["b"], after["b"])
        self.assertEqual(before["a"], after["a"])

    def test_duplicate_field_is_rejected(self):
        with self.assertRaises(config.ConfigError):
            mock.make_markers(["a", "a"])

    def test_cli_writes_markers_json(self):
        run_dir = tempfile.mkdtemp()
        self.assertEqual(cli.main(["markers", run_dir, "--fields", "a.b", "c.d"]), 0)
        self.assertEqual(sorted(json.load(open(os.path.join(run_dir, "markers.json")))), ["a.b", "c.d"])

    def test_cli_duplicate_fields_is_an_error_not_a_crash(self):
        self.assertEqual(cli.main(["markers", tempfile.mkdtemp(), "--fields", "a", "a"]), 2)  # ConfigError is reported, not raised


class ConfigTests(unittest.TestCase):
    def test_valid_mock_config_loads(self):
        config.mock.validate_config(CHECK)

    def test_bad_shapes_are_rejected(self):
        for bad in ({"mock": "yes"}, {"mock": {"check": {"ios": "mockctl status"}}},
                    {"mock": {"check": {"ios": []}}}, {"mock": {"check": {"tv": ["x"]}}},
                    {"mock": {"check": {"ios": ["x", ""]}}}):
            with self.assertRaises(config.ConfigError, msg=str(bad)):
                mock.validate_config(bad)

    def test_example_config_still_loads(self):
        config.load_config(os.path.join(helpers.ROOT, "config.example.json"))


class CheckTests(unittest.TestCase):
    def test_statuses(self):
        run = runner_with(off=("android",))
        self.assertEqual(mock.check(CHECK, "ios", run), (mock.ACTIVE, ""))
        self.assertEqual(mock.check(CHECK, "android", run), (mock.INACTIVE, "mock is off"))
        self.assertEqual(mock.check({}, "ios", run)[0], mock.NOT_CONFIGURED)
        self.assertEqual(mock.check({"mock": {"check": {"ios": ["x"]}}}, "web", run)[0], mock.NOT_CONFIGURED)

    def test_check_passes_a_timeout_so_a_hung_mock_cannot_block_preflight(self):
        seen = {}

        def run(cmd, timeout=None):
            seen["timeout"] = timeout
            return ""
        mock.check(CHECK, "ios", run)
        self.assertEqual(seen["timeout"], mock.CHECK_TIMEOUT)

    def test_real_runner_turns_a_timeout_and_a_missing_command_into_inactive_with_a_reason(self):
        slow = {"mock": {"check": {"ios": ["sleep", "5"]}}}
        with umock.patch.object(mock, "CHECK_TIMEOUT", 0.2):
            status, reason = mock.check(slow, "ios")
        self.assertEqual(status, mock.INACTIVE)
        self.assertIn("timed out", reason)
        status, reason = mock.check({"mock": {"check": {"ios": ["no-such-mock-tool-xyz"]}}}, "ios")
        self.assertEqual(status, mock.INACTIVE)
        self.assertIn("not found", reason)


class PreflightGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        open(os.path.join(self.tmp, "a.apk"), "w").write("x")
        self.cfg = dict(CHECK, android={"artifact_globs": [os.path.join(self.tmp, "*.apk")]}, web={"url": "https://t.test"})

    def run_pf(self, off=()):
        return preflight.run_preflight(self.cfg, {}, run=runner_with(off), http_check=lambda u: True)

    def test_all_active_is_ready(self):
        rep = self.run_pf()
        self.assertTrue(rep["android"]["ready"] and rep["web"]["ready"])
        self.assertEqual(rep["android"]["mock"], mock.ACTIVE)

    def test_mock_off_on_one_platform_blocks_that_platform_only(self):
        rep = self.run_pf(off=("web",))
        self.assertFalse(rep["web"]["ready"])
        self.assertEqual(rep["web"]["problems"], ["web: mock is not active (mock is off)"])
        self.assertTrue(rep["android"]["ready"])

    def test_table_has_mock_column_only_when_mock_is_configured(self):
        self.assertIn("mock", self.run_pf().get("web", {}))
        self.assertIn("| mock |", preflight.format_table(self.run_pf()))
        del self.cfg["mock"]
        plain = preflight.run_preflight(self.cfg, {}, run=fake(), http_check=lambda u: True)
        self.assertNotIn("mock", preflight.format_table(plain).splitlines()[0])
        self.assertNotIn("mock", plain["web"])


class CliPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg_path = os.path.join(self.tmp, "config.json")
        json.dump({"web": {"url": "https://t.test"}, "mock": {"check": {"web": ["mockctl", "status", "web"]}}},
                  open(self.cfg_path, "w"))

    def run_cli(self, off, run_dir=None):
        real = preflight.run_preflight
        patched = umock.patch.object(preflight, "run_preflight",
                                     side_effect=lambda cfg, given: real(cfg, given, run=runner_with(off), http_check=lambda u: True))
        args = ["preflight", "--config", self.cfg_path] + (["--run-dir", run_dir] if run_dir else [])
        with patched:
            return cli.main(args)

    def test_exit_code_2_when_a_mock_is_off(self):
        self.assertEqual(self.run_cli(off=("web",)), 2)

    def test_exit_code_0_when_active(self):
        self.assertEqual(self.run_cli(off=()), 0)

    def test_empty_mock_section_still_shows_the_column(self):
        rep = preflight.run_preflight({"web": {"url": "https://t.test"}, "mock": {}}, {}, run=fake(), http_check=lambda u: True)
        self.assertEqual(rep["web"]["mock"], mock.NOT_CONFIGURED)

    def test_preflight_json_flows_into_the_report_summary(self):
        run_dir = os.path.join(self.tmp, "run")
        self.run_cli(off=(), run_dir=run_dir)
        saved = json.load(open(os.path.join(run_dir, "preflight.json")))
        self.assertEqual(saved["web"]["mock"], "active")
        data = helpers.sample_results()
        from adit_parity import results
        results.save(os.path.join(run_dir, "results.json"), data)
        self.assertEqual(cli.main(["report", run_dir]), 0)
        page = open(os.path.join(run_dir, "report", "index.html")).read()
        self.assertIn("web active", page)
        self.assertEqual(json.load(open(os.path.join(run_dir, "results.json")))["run"]["mock"], {"web": "active"})

    def test_results_that_already_state_the_mock_are_not_overwritten(self):
        run_dir = os.path.join(self.tmp, "run2")
        self.run_cli(off=(), run_dir=run_dir)
        data = helpers.sample_results()
        data["run"]["mock"] = {"web": "inactive"}
        from adit_parity import results
        results.save(os.path.join(run_dir, "results.json"), data)
        cli.main(["report", run_dir])
        self.assertEqual(json.load(open(os.path.join(run_dir, "results.json")))["run"]["mock"], {"web": "inactive"})


class SummaryTests(unittest.TestCase):
    def page(self, run_extra):
        data = helpers.sample_results()
        data["run"].update(run_extra)
        return render_html.render_html(report_data.build(data), tempfile.mkdtemp())

    def test_mock_status_shown(self):
        page = self.page({"mock": {"ios": "active", "android": "not configured"}})
        self.assertIn("ios active", page)
        self.assertIn('verdict-UNVERIFIABLE">android not configured', page)

    def test_missing_mock_status_warns(self):
        self.assertIn("not checked: data may differ", self.page({}))

    def test_mock_status_is_escaped(self):
        self.assertNotIn("<b>x", self.page({"mock": {"ios": "<b>x"}}))


if __name__ == "__main__":
    unittest.main()
