from __future__ import annotations

import json

from . import devices, runner


def list_booted(run=runner.run) -> list[dict]:
    data = json.loads(run(["xcrun", "simctl", "list", "devices", "booted", "-j"]))
    return [
        {"udid": d["udid"], "name": d["name"]}
        for runtime in data.get("devices", {}).values()
        for d in runtime
        if d.get("state") == "Booted"
    ]


def select_simulator(wanted: str | None, run=runner.run) -> str:
    booted = list_booted(run)
    names = [b["name"] for b in booted]
    by_label = {}
    for b in booted:
        label = b["name"] if names.count(b["name"]) == 1 else f"{b['name']} ({b['udid']})"
        by_label[label] = b["udid"]
    if wanted in {b["udid"] for b in booted}:
        return wanted
    return by_label[devices.select_device(list(by_label), wanted, "booted simulator")]


def install(udid: str, app_path: str, run=runner.run) -> None:
    run(["xcrun", "simctl", "install", udid, app_path])


def launch(udid: str, bundle_id: str, run=runner.run) -> None:
    run(["xcrun", "simctl", "launch", udid, bundle_id])


def screenshot(udid: str, out_path: str, run=runner.run) -> None:
    run(["xcrun", "simctl", "io", udid, "screenshot", out_path])


def record_cmd(udid: str, out_path: str) -> list[str]:
    return ["xcrun", "simctl", "io", udid, "recordVideo", "--force", out_path]
