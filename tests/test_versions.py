import io
import json
import unittest
from contextlib import redirect_stdout

import helpers
from adit_parity import android, cli, ios, runner

IOS_TEXT = '''{
    "com.apple.Bridge" =     {
        CFBundleIdentifier = "com.apple.Bridge";
        CFBundleShortVersionString = "1.0";
        CFBundleVersion = "1.0";
    };
    "blibli.mobile.commerce" =     {
        CFBundleIdentifier = "blibli.mobile.commerce";
        CFBundleShortVersionString = "15.1.0";
        CFBundleVersion = 151006;
    };
}
'''

ANDROID_TEXT = """Packages:
  Package [blibli.mobile.commerce] (abc):
    versionCode=151010 minSdk=32 targetSdk=37
    versionName=15.1.0
"""


class VersionTests(unittest.TestCase):
    def test_ios_parses_requested_bundle_only(self):
        self.assertEqual(ios.parse_app_version(IOS_TEXT, "blibli.mobile.commerce"),
                         {"build_version": "15.1.0", "build_number": "151006"})
        self.assertEqual(ios.parse_app_version(IOS_TEXT, "com.apple.Bridge"),
                         {"build_version": "1.0", "build_number": "1.0"})

    def test_ios_unknown_bundle_raises(self):
        with self.assertRaises(runner.CommandError):
            ios.parse_app_version(IOS_TEXT, "nope")

    def test_ios_app_version_calls_simctl(self):
        calls = []
        out = ios.app_version("UDID", "blibli.mobile.commerce", run=lambda cmd, **k: calls.append(cmd) or IOS_TEXT)
        self.assertEqual(calls, [["xcrun", "simctl", "listapps", "UDID"]])
        self.assertEqual(out["build_number"], "151006")

    def test_android_parses(self):
        self.assertEqual(android.parse_app_version(ANDROID_TEXT),
                         {"build_version": "15.1.0", "build_number": "151010"})

    def test_android_missing_fields_raise(self):
        with self.assertRaises(runner.CommandError):
            android.parse_app_version("Unable to find package: x")

    def test_android_app_version_calls_adb(self):
        calls = []
        android.app_version("emulator-5554", "pkg", run=lambda cmd, **k: calls.append(cmd) or ANDROID_TEXT)
        self.assertEqual(calls, [["adb", "-s", "emulator-5554", "shell", "dumpsys", "package", "pkg"]])

    def test_cli_version_help(self):
        with self.assertRaises(SystemExit) as cm, redirect_stdout(io.StringIO()):
            cli.main(["version", "--help"])
        self.assertEqual(cm.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
