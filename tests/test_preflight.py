import json
import os
import tempfile
import unittest

import helpers  # noqa: F401
from adit_parity import cli, preflight

SIM_ONE = json.dumps({"devices": {"iOS 26.5": [{"udid": "U-A", "name": "slot-a", "state": "Booted"}]}})
ADB_ONE = "List of devices attached\nemulator-5554\tdevice\n"
ADB_TWO = "List of devices attached\nemulator-5554\tdevice\nemulator-5556\tdevice\n"


def fake(sim=SIM_ONE, adb=ADB_ONE, log=None, on_build=None):
    def run(cmd, cwd=None, check=True):
        if log is not None:
            log.append(list(cmd))
        if cmd[:3] == ["xcrun", "simctl", "list"]:
            return sim
        if cmd[:2] == ["adb", "devices"]:
            return adb
        if cmd[:2] == ["/bin/sh", "-c"] and on_build:
            on_build()
        return ""
    return run


def touch(path):
    open(path, "w").write("x")
    return path


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.proj = os.path.join(self.tmp, "proj")
        os.makedirs(self.proj)

    def cfg(self, project=True):
        android = {"artifact_globs": [os.path.join(self.tmp, "*.apk")], "build_cmd": "make"}
        if project:
            android["project_path"] = self.proj
        return {"android": android, "web": {"url": "https://uatb.test"}}

    def test_all_ready(self):
        touch(os.path.join(self.tmp, "a.apk"))
        rep = preflight.run_preflight(self.cfg(), {}, run=fake(), http_check=lambda u: True)
        self.assertTrue(rep["android"]["ready"] and rep["web"]["ready"])
        self.assertEqual(rep["android"]["device"], "emulator-5554")

    def test_no_artifact_no_project_reports_ask(self):
        rep = preflight.run_preflight(self.cfg(project=False), {}, run=fake(), http_check=lambda u: True)
        self.assertFalse(rep["android"]["ready"])
        self.assertTrue(any("ask" in p for p in rep["android"]["problems"]))

    def test_two_android_devices_no_wanted_lists_choices(self):
        touch(os.path.join(self.tmp, "a.apk"))
        rep = preflight.run_preflight(self.cfg(), {}, run=fake(adb=ADB_TWO), http_check=lambda u: True)
        self.assertFalse(rep["android"]["ready"])
        joined = " ".join(rep["android"]["problems"])
        self.assertIn("emulator-5554", joined)
        self.assertIn("emulator-5556", joined)

    def test_web_unreachable_is_problem(self):
        touch(os.path.join(self.tmp, "a.apk"))
        rep = preflight.run_preflight(self.cfg(), {}, run=fake(), http_check=lambda u: False)
        self.assertFalse(rep["web"]["ready"])

    def test_format_table_has_row_per_platform(self):
        touch(os.path.join(self.tmp, "a.apk"))
        rep = preflight.run_preflight(self.cfg(), {}, run=fake(), http_check=lambda u: True)
        table = preflight.format_table(rep)
        self.assertIn("android", table)
        self.assertIn("web", table)

    def test_prepare_builds_then_installs_then_launches_in_order(self):
        cfg = self.cfg()
        cfg["android"]["package"] = "com.x"
        log = []
        run = fake(log=log, on_build=lambda: touch(os.path.join(self.tmp, "built.apk")))
        out = preflight.prepare("android", cfg, None, run=run)
        verbs = [c[0] if c[0] == "/bin/sh" else c[3] if c[:2] == ["adb", "-s"] else c[0] for c in log]
        self.assertEqual([v for v in verbs if v in ("/bin/sh", "install", "shell")], ["/bin/sh", "install", "shell"])
        self.assertEqual(out["device"], "emulator-5554")
        self.assertTrue(out["artifact"].endswith("built.apk"))

    def test_cli_preflight_exit_code_2_when_not_ready(self):
        path = os.path.join(self.tmp, "c.json")
        json.dump({"web": {"url": "http://127.0.0.1:1"}}, open(path, "w"))
        self.assertEqual(cli.main(["preflight", "--config", path]), 2)


if __name__ == "__main__":
    unittest.main()
