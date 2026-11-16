import os
import signal
import tempfile
import unittest

import helpers  # noqa: F401
from adit_parity import android, ios, recording


class FakeProc:
    pid = 4242


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.out = os.path.join(tempfile.mkdtemp(), "ios.mp4")

    def test_record_cmd_ios(self):
        self.assertEqual(ios.record_cmd("U", "/o.mp4"),
                         ["xcrun", "simctl", "io", "U", "recordVideo", "--force", "/o.mp4"])

    def test_record_cmd_android(self):
        self.assertEqual(android.record_cmd("S"),
                         ["adb", "-s", "S", "shell", "screenrecord", "/sdcard/parity_rec.mp4"])

    def test_android_stop_cmds_pull_the_file(self):
        self.assertEqual(android.stop_cmds("S", "/o.mp4"), [
            ["adb", "-s", "S", "shell", "pkill", "-2", "screenrecord"],
            ["adb", "-s", "S", "pull", "/sdcard/parity_rec.mp4", "/o.mp4"],
        ])

    def test_start_writes_pid_file(self):
        recording.start(["echo"], self.out, popen=lambda cmd, **kw: FakeProc())
        self.assertEqual(open(self.out + ".pid").read().strip(), "4242")

    def test_stop_signals_pid_with_sigint_and_removes_file(self):
        recording.start(["echo"], self.out, popen=lambda cmd, **kw: FakeProc())
        sent = []
        recording.stop(self.out, kill=lambda pid, sig: sent.append((pid, sig)))
        self.assertEqual(sent, [(4242, signal.SIGINT)])
        self.assertFalse(os.path.exists(self.out + ".pid"))

    def test_stop_without_pid_file_is_error(self):
        with self.assertRaises(recording.RecordingError):
            recording.stop(self.out, kill=lambda pid, sig: None)


if __name__ == "__main__":
    unittest.main()
