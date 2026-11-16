from __future__ import annotations

import glob
import os
import plistlib
import zipfile
from dataclasses import dataclass

from . import runner


class ArtifactError(Exception):
    pass


@dataclass
class Resolution:
    platform: str
    kind: str  # "file" | "build" | "ask"
    path: str | None = None
    build_cmd: str | None = None
    note: str = ""


def ios_runs_on_simulator(path: str) -> bool:
    try:
        if os.path.isdir(path):
            with open(os.path.join(path, "Info.plist"), "rb") as f:
                data = f.read()
        else:
            with zipfile.ZipFile(path) as z:
                names = [n for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist")]
                if not names:
                    return False
                data = z.read(names[0])
        return plistlib.loads(data).get("DTPlatformName") == "iphonesimulator"
    except (OSError, zipfile.BadZipFile, plistlib.InvalidFileException, ValueError):
        return False


def _find_file(platform: str, cfg: dict, given: str | None) -> tuple[str | None, list[str]]:
    pcfg = cfg.get(platform, {})
    if given:
        candidates = [given]
    else:
        found = []
        for pattern in pcfg.get("artifact_globs", []):
            found.extend(glob.glob(os.path.expanduser(pattern)))
        candidates = sorted(found, key=os.path.getmtime, reverse=True)
    notes = []
    for path in candidates:
        if not os.path.exists(path):
            if given:
                notes.append(f"given path not found: {path}")
            continue
        if platform == "ios" and not ios_runs_on_simulator(path):
            notes.append(f"skipped {path}: device build, not runnable on the simulator")
            continue
        return path, notes
    return None, notes


def resolve_artifact(platform: str, cfg: dict, given: str | None = None) -> Resolution:
    path, notes = _find_file(platform, cfg, given)
    note = "; ".join(notes)
    if path:
        return Resolution(platform, "file", path=path, note=note)
    pcfg = cfg.get(platform, {})
    project = os.path.expanduser(pcfg.get("project_path", ""))
    if project and os.path.isdir(project) and pcfg.get("build_cmd"):
        return Resolution(platform, "build", build_cmd=pcfg["build_cmd"], note=note)
    return Resolution(platform, "ask", note=note)


def build_artifact(platform: str, cfg: dict, run=runner.run) -> Resolution:
    res = resolve_artifact(platform, cfg)
    if res.kind != "build":
        return res
    project = os.path.expanduser(cfg[platform]["project_path"])
    run(["/bin/sh", "-c", res.build_cmd], cwd=project)
    path, notes = _find_file(platform, cfg, None)
    if not path:
        raise ArtifactError(f"{platform}: build finished but no artifact matches artifact_globs")
    return Resolution(platform, "file", path=path, note="; ".join(notes))
