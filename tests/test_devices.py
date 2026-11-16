import json
import unittest

import helpers  # noqa: F401
from adit_parity import android, devices, ios

SIM_JSON = json.dumps({"devices": {"iOS 26.5": [
    {"udid": "U-A", "name": "slot-a", "state": "Booted"},
    {"udid": "U-C", "name": "slot-c", "state": "Booted"},
]}})

UI_XML = (
    "<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation=\"0\">"
    "<node index=\"0\" text=\"\" resource-id=\"\" clickable=\"false\" bounds=\"[0,0][1080,2400]\">"
    "<node text=\"Add to cart\" resource-id=\"com.x:id/add\" clickable=\"true\" bounds=\"[100,200][300,400]\" />"
    "</node></hierarchy>"
)


class Recorder:
    def __init__(self, output=""):
        self.calls = []
        self.output = output

    def __call__(self, cmd, cwd=None, check=True):
        self.calls.append(cmd)
        return self.output


class SelectDeviceTests(unittest.TestCase):
    def test_single_candidate(self):
        self.assertEqual(devices.select_device(["a"], None, "android device"), "a")

    def test_many_raises_listing_all(self):
        with self.assertRaises(devices.DeviceError) as cm:
            devices.select_device(["emulator-5554", "emulator-5556"], None, "android device")
        self.assertIn("emulator-5554", str(cm.exception))
        self.assertIn("emulator-5556", str(cm.exception))

    def test_wanted_present_wins(self):
        self.assertEqual(devices.select_device(["a", "b"], "b", "x"), "b")

    def test_wanted_missing_raises(self):
        with self.assertRaises(devices.DeviceError):
            devices.select_device(["a"], "z", "x")

    def test_none_raises(self):
        with self.assertRaises(devices.DeviceError):
            devices.select_device([], None, "x")


class IosTests(unittest.TestCase):
    def test_list_booted_returns_udid_and_name(self):
        out = ios.list_booted(run=Recorder(SIM_JSON))
        self.assertEqual(out, [{"udid": "U-A", "name": "slot-a"}, {"udid": "U-C", "name": "slot-c"}])

    def test_select_simulator_by_name(self):
        self.assertEqual(ios.select_simulator("slot-c", run=Recorder(SIM_JSON)), "U-C")

    def test_select_simulator_many_without_wanted_raises(self):
        with self.assertRaises(devices.DeviceError):
            ios.select_simulator(None, run=Recorder(SIM_JSON))

    def test_install_launch_screenshot_argv(self):
        r = Recorder()
        ios.install("U", "/a.app", run=r)
        ios.launch("U", "com.x", run=r)
        ios.screenshot("U", "/o.png", run=r)
        self.assertEqual(r.calls, [
            ["xcrun", "simctl", "install", "U", "/a.app"],
            ["xcrun", "simctl", "launch", "U", "com.x"],
            ["xcrun", "simctl", "io", "U", "screenshot", "/o.png"],
        ])


class AndroidTests(unittest.TestCase):
    def test_list_devices_only_state_device(self):
        out = android.list_devices(run=Recorder("List of devices attached\nemulator-5554\tdevice\nabc\toffline\n\n"))
        self.assertEqual(out, ["emulator-5554"])

    def test_install_launch_screenshot_argv(self):
        r = Recorder()
        android.install("S", "/a.apk", run=r)
        android.launch("S", "com.x", run=r)
        android.screenshot("S", "/o.png", run=r)
        self.assertEqual(r.calls, [
            ["adb", "-s", "S", "install", "-r", "/a.apk"],
            ["adb", "-s", "S", "shell", "monkey", "-p", "com.x", "-c", "android.intent.category.LAUNCHER", "1"],
            ["adb", "-s", "S", "shell", "screencap", "-p", "/sdcard/parity_shot.png"],
            ["adb", "-s", "S", "pull", "/sdcard/parity_shot.png", "/o.png"],
        ])

    def test_parse_ui_dump_centers_and_filters_empty_nodes(self):
        nodes = android.parse_ui_dump(UI_XML)
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0]["text"], "Add to cart")
        self.assertEqual(nodes[0]["center"], (200, 300))
        self.assertTrue(nodes[0]["clickable"])

    def test_tap_text_false_when_absent(self):
        self.assertFalse(android.tap_text("S", "Nope", run=Recorder(UI_XML)))

    def test_tap_text_taps_center(self):
        r = Recorder(UI_XML)
        self.assertTrue(android.tap_text("S", "Add to cart", run=r))
        self.assertEqual(r.calls[-1], ["adb", "-s", "S", "shell", "input", "tap", "200", "300"])


if __name__ == "__main__":
    unittest.main()
