from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET

from . import runner

_BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_REMOTE_XML = "/sdcard/parity_ui.xml"
_REMOTE_PNG = "/sdcard/parity_shot.png"


def list_devices(run=runner.run) -> list[str]:
    lines = run(["adb", "devices"]).splitlines()[1:]
    return [parts[0] for parts in (ln.split("\t") for ln in lines if ln.strip()) if len(parts) > 1 and parts[1] == "device"]


def install(serial: str, apk: str, run=runner.run) -> None:
    run(["adb", "-s", serial, "install", "-r", apk])


def launch(serial: str, package: str, run=runner.run) -> None:
    run(["adb", "-s", serial, "shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"])


def screenshot(serial: str, out_path: str, run=runner.run) -> None:
    run(["adb", "-s", serial, "shell", "screencap", "-p", _REMOTE_PNG])
    run(["adb", "-s", serial, "pull", _REMOTE_PNG, out_path])


def parse_ui_dump(xml: str) -> list[dict]:
    nodes = []
    for node in ET.fromstring(xml).iter("node"):
        text, rid = node.get("text", ""), node.get("resource-id", "")
        match = _BOUNDS.match(node.get("bounds", ""))
        if not (text or rid) or not match:
            continue
        x1, y1, x2, y2 = (int(v) for v in match.groups())
        nodes.append({
            "text": text,
            "resource_id": rid,
            "clickable": node.get("clickable") == "true",
            "center": ((x1 + x2) // 2, (y1 + y2) // 2),
        })
    return nodes


def dump_ui(serial: str, run=runner.run) -> list[dict]:
    run(["adb", "-s", serial, "shell", "uiautomator", "dump", _REMOTE_XML])
    return parse_ui_dump(run(["adb", "-s", serial, "exec-out", "cat", _REMOTE_XML]))


def tap_text(serial: str, text: str, run=runner.run) -> bool:
    for node in dump_ui(serial, run):
        if node["text"] == text:
            x, y = node["center"]
            run(["adb", "-s", serial, "shell", "input", "tap", str(x), str(y)])
            return True
    return False


_REMOTE_MP4 = "/sdcard/parity_rec.mp4"  # screenrecord stops by itself after 180 seconds


def record_cmd(serial: str) -> list[str]:
    return ["adb", "-s", serial, "shell", "screenrecord", _REMOTE_MP4]


def stop_cmds(serial: str, out_path: str) -> list[list[str]]:
    return [["adb", "-s", serial, "shell", "pkill", "-2", "screenrecord"],
            ["adb", "-s", serial, "pull", _REMOTE_MP4, out_path]]


def stop_recording(serial: str, out_path: str, run=runner.run, wait: float = 1.5) -> None:
    stop, pull = stop_cmds(serial, out_path)
    run(stop, check=False)  # nothing to stop if screenrecord already ended
    time.sleep(wait)  # let screenrecord finalize the file
    run(pull)


def parse_app_version(text: str) -> dict:
    version = re.search(r"versionName=(\S+)", text)
    number = re.search(r"versionCode=(\d+)", text)
    if not (version and number):
        raise runner.CommandError("no versionName/versionCode found in dumpsys package output")
    return {"build_version": version.group(1), "build_number": number.group(1)}


def app_version(serial: str, package: str, run=runner.run) -> dict:
    return parse_app_version(run(["adb", "-s", serial, "shell", "dumpsys", "package", package]))
