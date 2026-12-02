"""Mock boundary. The repo does not care which mocker runs; it only asks two things:
1. is the mock active on this platform (a command that exits 0), and
2. give the mock unique marker values, so a value shown in the wrong UI slot can be proved.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

from . import runner

ACTIVE = "active"
INACTIVE = "inactive"
NOT_CONFIGURED = "not configured"
PLATFORMS = ("ios", "android", "web")
CHECK_TIMEOUT = 15  # seconds; a mock server that does not answer counts as not active


def validate_config(cfg: dict) -> None:
    from .config import ConfigError

    if "mock" not in cfg:
        return
    mock_cfg = cfg["mock"]
    check = mock_cfg.get("check", {}) if isinstance(mock_cfg, dict) else None
    if not isinstance(check, dict):
        raise ConfigError("config 'mock' must look like {\"check\": {\"ios\": [\"cmd\", \"arg\"]}}")
    for platform, cmd in check.items():
        if platform not in PLATFORMS:
            raise ConfigError(f"config mock.check: unknown platform '{platform}'")
        if not (isinstance(cmd, list) and cmd and all(isinstance(a, str) and a for a in cmd)):
            raise ConfigError(f"config mock.check.{platform} must be a non-empty list of strings (no shell)")


def check(cfg: dict, platform: str, run=runner.run) -> tuple[str, str]:
    """(status, reason). The reason is empty unless the mock is inactive."""
    cmd = ((cfg.get("mock") or {}).get("check") or {}).get(platform)
    if not cmd:
        return NOT_CONFIGURED, ""
    try:
        run(cmd, timeout=CHECK_TIMEOUT)
    except runner.CommandError as exc:
        return INACTIVE, str(exc)
    return ACTIVE, ""


def make_markers(fields: list[str]) -> dict:
    """One unique, recognisable value per API field, for example MK-promo-discountamount-3f9a1c.

    The suffix comes from the field name, not its position, so adding a field never changes the others.
    Markers are strings: use them for string fields.
    """
    from .config import ConfigError

    if len(set(fields)) != len(fields):
        raise ConfigError("duplicate field names")
    markers = {}
    for field in fields:
        slug = re.sub(r"[^0-9a-z]+", "-", field.lower()).strip("-")[:24] or "field"
        markers[field] = f"MK-{slug}-{hashlib.sha1(field.encode()).hexdigest()[:6]}"
    if len(set(markers.values())) != len(markers):
        raise ConfigError("two field names produced the same marker; rename one")
    return markers


def write_markers(run_dir: str, fields: list[str]) -> dict:
    markers = make_markers(fields)
    with open(os.path.join(run_dir, "markers.json"), "w") as f:
        json.dump(markers, f, indent=2)
        f.write("\n")
    return markers
