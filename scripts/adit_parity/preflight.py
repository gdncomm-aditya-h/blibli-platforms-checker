from __future__ import annotations

import dataclasses
import urllib.error
import urllib.request

from . import android, artifacts, devices, ios, mock, runner


def http_reachable(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=5)
        return True
    except urllib.error.HTTPError:
        return True  # the server answered, even if with 401/403
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _select_device(platform: str, cfg: dict, run) -> str:
    wanted = cfg.get(platform, {}).get("simulator" if platform == "ios" else "device")
    if platform == "ios":
        return ios.select_simulator(wanted, run=run)
    return devices.select_device(android.list_devices(run=run), wanted, "android device")


def _platform_report(platform: str, cfg: dict, given: str | None, run) -> dict:
    problems = []
    res = artifacts.resolve_artifact(platform, cfg, given)
    if res.kind == "ask":
        problems.append(f"{platform}: no artifact and no project path, ask the QA for a file path or a project to build")
    if given and res.path != given:
        problems.append(f"{platform}: given artifact {given} not used ({res.note or 'not usable'})")
    device = None
    try:
        device = _select_device(platform, cfg, run)
    except devices.DeviceError as exc:
        problems.append(f"{platform}: {exc}")
    return {"ready": not problems, "problems": problems, "resolution": dataclasses.asdict(res), "device": device}


def run_preflight(cfg: dict, given: dict, run=runner.run, http_check=http_reachable) -> dict:
    report = {}
    for platform in ("ios", "android"):
        if platform in cfg:
            report[platform] = _platform_report(platform, cfg, given.get(platform), run)
    if "web" in cfg:
        url = cfg["web"].get("url", "")
        ok = bool(url) and http_check(url)
        report["web"] = {"ready": ok, "problems": [] if ok else [f"web: {url or 'no url'} is not reachable"], "url": url}
    if "mock" in cfg:
        # A mock that is configured but off on one platform means that platform would show different data: do not start.
        for platform, entry in report.items():
            entry["mock"], reason = mock.check(cfg, platform, run)
            if entry["mock"] == mock.INACTIVE:
                entry["ready"] = False
                entry["problems"].append(f"{platform}: mock is not active ({reason})")
    return report


def format_table(report: dict) -> str:
    with_mock = any("mock" in entry for entry in report.values())
    rows = ["platform | ready | artifact | device | " + ("mock | " if with_mock else "") + "problems"]
    for platform, entry in report.items():
        res = entry.get("resolution", {})
        artifact = res.get("path") or ("build" if res.get("kind") == "build" else entry.get("url", "-"))
        cells = [platform, "yes" if entry["ready"] else "NO", str(artifact), str(entry.get("device") or "-")]
        if with_mock:
            cells.append(entry.get("mock", "-"))
        rows.append(" | ".join(cells + ["; ".join(entry["problems"]) or "-"]))
    return "\n".join(rows)


def prepare(platform: str, cfg: dict, given: str | None, run=runner.run) -> dict:
    res = artifacts.resolve_artifact(platform, cfg, given)
    if given and res.path != given:
        raise artifacts.ArtifactError(f"{platform}: given artifact {given} not used ({res.note or 'not usable'})")
    if res.kind == "ask":
        raise artifacts.ArtifactError(f"{platform}: no artifact and no project path, ask the QA")
    if res.kind == "build":
        res = artifacts.build_artifact(platform, cfg, run=run)
    device = _select_device(platform, cfg, run)
    if platform == "ios":
        ios.install(device, res.path, run=run)
        ios.launch(device, cfg["ios"]["bundle_id"], run=run)
    else:
        android.install(device, res.path, run=run)
        android.launch(device, cfg["android"]["package"], run=run)
    return {"device": device, "artifact": res.path}
