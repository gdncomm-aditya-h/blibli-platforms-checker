import json
import os
import tempfile
import unittest

import helpers
from adit_parity import android, artifacts, cli, config, devices, ios, preflight, recording, render_jira, render_md, results, runner

mk = helpers.mk_step
BOTH = ("ios", "android")


class Rec:
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, cwd=None, check=True):
        self.calls.append((list(cmd), check))
        return ""


class ResultsFixes(unittest.TestCase):
    def test_unknown_status_is_blocked(self):
        self.assertEqual(results.compute_verdict(mk(BOTH, {"ios": "done", "android": "crashed"})), "BLOCKED")

    def test_missing_applies_to_defaults_to_result_platforms(self):
        step = mk(BOTH, {"ios": "done", "android": "done"}, [{"aspect": "wording", "detail": "x", "allowed": False}])
        del step["applies_to"]
        self.assertEqual(results.compute_verdict(step), "DIFF")

    def test_done_without_screenshot_is_blocked(self):
        step = mk(BOTH, {"ios": "done", "android": "done"})
        step["results"]["ios"]["shot"] = ""
        self.assertEqual(results.compute_verdict(step), "BLOCKED")

    def test_null_result_is_blocked_and_renders(self):
        step = mk(BOTH, {"ios": "done", "android": "done"})
        step["results"]["android"] = None
        self.assertEqual(results.compute_verdict(step), "BLOCKED")
        render_md.render_md(results.finalize({"run": {}, "steps": [step]}))


class JiraFix(unittest.TestCase):
    def test_nothing_compared_when_all_na(self):
        data = results.finalize({"run": {}, "steps": [mk(("web",), {"web": "done"})]})
        text = render_jira.render_jira(data)
        self.assertIn("Nothing was compared", text)
        self.assertNotIn("All steps match", text)


class IosDuplicateNames(unittest.TestCase):
    SIM = json.dumps({"devices": {
        "iOS 26.5": [{"udid": "U-1", "name": "iPhone 17 Pro", "state": "Booted"}],
        "iOS 27.2": [{"udid": "U-2", "name": "iPhone 17 Pro", "state": "Booted"}]}})

    def run_sim(self, cmd, cwd=None, check=True):
        return self.SIM

    def test_same_name_without_wanted_raises_listing_udids(self):
        with self.assertRaises(devices.DeviceError) as cm:
            ios.select_simulator(None, run=self.run_sim)
        self.assertIn("U-1", str(cm.exception))
        self.assertIn("U-2", str(cm.exception))

    def test_same_name_wanted_by_name_raises(self):
        with self.assertRaises(devices.DeviceError):
            ios.select_simulator("iPhone 17 Pro", run=self.run_sim)

    def test_same_name_wanted_by_udid_works(self):
        self.assertEqual(ios.select_simulator("U-2", run=self.run_sim), "U-2")


class RecordingFixes(unittest.TestCase):
    def test_stop_ignores_dead_process_and_removes_pid_file(self):
        out = os.path.join(tempfile.mkdtemp(), "a.mp4")
        open(out + ".pid", "w").write("99999")

        def dead(pid, sig):
            raise ProcessLookupError

        recording.stop(out, kill=dead)
        self.assertFalse(os.path.exists(out + ".pid"))

    def test_android_stop_recording_pulls_even_if_pkill_finds_nothing(self):
        r = Rec()
        android.stop_recording("S", "/o.mp4", run=r, wait=0)
        self.assertEqual(r.calls[0], (["adb", "-s", "S", "shell", "pkill", "-2", "screenrecord"], False))
        self.assertEqual(r.calls[-1][0], ["adb", "-s", "S", "pull", "/sdcard/parity_rec.mp4", "/o.mp4"])


class RenderMdFix(unittest.TestCase):
    def test_missing_shot_file_shows_no_screenshot(self):
        md = render_md.render_md(helpers.sample_results(), run_dir=tempfile.mkdtemp())
        self.assertIn("no screenshot", md)
        self.assertNotIn("](report/shots", md)


class RunnerAndCliFixes(unittest.TestCase):
    def test_failure_raises_command_error_with_stderr(self):
        with self.assertRaises(runner.CommandError) as cm:
            runner.run(["/bin/sh", "-c", "echo boom >&2; exit 3"])
        self.assertIn("boom", str(cm.exception))

    def test_missing_binary_raises_command_error(self):
        with self.assertRaises(runner.CommandError):
            runner.run(["no-such-binary-xyz"])

    def test_cli_missing_results_returns_2(self):
        self.assertEqual(cli.main(["report", tempfile.mkdtemp()]), 2)


class GivenArtifactFixes(unittest.TestCase):
    def cfg(self):
        return {"android": {"artifact_globs": [], "build_cmd": "make", "project_path": tempfile.mkdtemp()}}

    def test_given_missing_path_is_noted(self):
        res = artifacts.resolve_artifact("android", self.cfg(), "/nope/a.apk")
        self.assertIn("not found", res.note)

    def test_preflight_flags_given_path_not_used(self):
        def run(cmd, cwd=None, check=True):
            return "List of devices attached\nemu\tdevice\n"

        rep = preflight.run_preflight(self.cfg(), {"android": "/nope/a.apk"}, run=run, http_check=lambda u: True)
        self.assertFalse(rep["android"]["ready"])
        self.assertTrue(any("/nope/a.apk" in p for p in rep["android"]["problems"]))

    def test_prepare_raises_when_given_path_not_used(self):
        with self.assertRaises(artifacts.ArtifactError):
            preflight.prepare("android", self.cfg(), "/nope/a.apk", run=Rec())


class ConfigFixes(unittest.TestCase):
    def _load(self, obj):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f)
        self.addCleanup(os.remove, path)
        return config.load_config(path)

    def test_substring_secret_keys_rejected(self):
        for key in ("account_password", "api_token", "pwd"):
            with self.assertRaises(config.ConfigError, msg=key):
                self._load({"ios": {key: "x"}})

    def test_url_with_userinfo_rejected(self):
        with self.assertRaises(config.ConfigError):
            self._load({"web": {"url": "https://user:pass@host.test"}})


class SkillPathFix(unittest.TestCase):
    def test_skill_shot_paths_use_run_folder(self):
        text = open(os.path.join(helpers.ROOT, "SKILL.md")).read()
        self.assertIn("<run folder>/report/shots/", text)
        self.assertIn("<run folder>/report/video/", text)
        self.assertIn("relative", text)


if __name__ == "__main__":
    unittest.main()
