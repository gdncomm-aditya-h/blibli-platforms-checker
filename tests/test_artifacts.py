import os
import plistlib
import tempfile
import time
import unittest
import zipfile

import helpers  # noqa: F401
from adit_parity import artifacts


def touch(path, mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("x")
    if mtime:
        os.utime(path, (mtime, mtime))
    return path


def make_ipa(path, platform):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Payload/App.app/Info.plist", plistlib.dumps({"DTPlatformName": platform}))
    return path


def make_app(path, platform):
    os.makedirs(path)
    with open(os.path.join(path, "Info.plist"), "wb") as f:
        f.write(plistlib.dumps({"DTPlatformName": platform}))
    return path


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def cfg(self, platform="android", project=True, glob_name="*.apk"):
        proj = os.path.join(self.tmp, "proj")
        os.makedirs(proj, exist_ok=True)
        c = {"artifact_globs": [os.path.join(self.tmp, glob_name)], "build_cmd": "make it"}
        if project:
            c["project_path"] = proj
        return {platform: c}

    def test_given_path_wins(self):
        given = touch(os.path.join(self.tmp, "given.apk"))
        touch(os.path.join(self.tmp, "other.apk"))
        r = artifacts.resolve_artifact("android", self.cfg(), given)
        self.assertEqual((r.kind, r.path), ("file", given))

    def test_newest_glob_match_wins(self):
        touch(os.path.join(self.tmp, "old.apk"), time.time() - 100)
        new = touch(os.path.join(self.tmp, "new.apk"), time.time())
        self.assertEqual(artifacts.resolve_artifact("android", self.cfg()).path, new)

    def test_build_when_no_file_and_project_path_set(self):
        r = artifacts.resolve_artifact("android", self.cfg())
        self.assertEqual((r.kind, r.build_cmd), ("build", "make it"))

    def test_ask_when_no_file_and_no_project_path(self):
        self.assertEqual(artifacts.resolve_artifact("android", self.cfg(project=False)).kind, "ask")

    def test_ios_device_ipa_is_skipped(self):
        make_ipa(os.path.join(self.tmp, "app.ipa"), "iphoneos")
        r = artifacts.resolve_artifact("ios", self.cfg("ios", glob_name="*.ipa"))
        self.assertEqual(r.kind, "build")
        self.assertIn("device build", r.note)

    def test_ios_simulator_app_accepted(self):
        app = make_app(os.path.join(self.tmp, "App.app"), "iphonesimulator")
        r = artifacts.resolve_artifact("ios", self.cfg("ios", glob_name="*.app"))
        self.assertEqual((r.kind, r.path), ("file", app))

    def test_ios_simulator_ipa_accepted(self):
        make_ipa(os.path.join(self.tmp, "sim.ipa"), "iphonesimulator")
        self.assertTrue(artifacts.ios_runs_on_simulator(os.path.join(self.tmp, "sim.ipa")))


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.proj = os.path.join(self.tmp, "proj")
        os.makedirs(self.proj)
        self.cfg = {"android": {"artifact_globs": [os.path.join(self.tmp, "*.apk")],
                                "project_path": self.proj, "build_cmd": "make it"}}

    def test_build_runs_cmd_in_project_path_then_finds_artifact(self):
        calls = []

        def fake_run(cmd, cwd=None, check=True):
            calls.append((cmd, cwd))
            touch(os.path.join(self.tmp, "built.apk"))
            return ""

        r = artifacts.build_artifact("android", self.cfg, run=fake_run)
        self.assertEqual(calls, [(["/bin/sh", "-c", "make it"], self.proj)])
        self.assertEqual(r.kind, "file")

    def test_build_raises_when_still_nothing(self):
        with self.assertRaises(artifacts.ArtifactError):
            artifacts.build_artifact("android", self.cfg, run=lambda cmd, cwd=None, check=True: "")


if __name__ == "__main__":
    unittest.main()
