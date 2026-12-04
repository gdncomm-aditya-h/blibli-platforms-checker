from __future__ import annotations

import json
import os
import re
import shutil

from . import environments

MOCKS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "mocks")
DEFAULT_DEST = "~/.t-raffic/map-local"  # T-raffic only serves bodies from here or ~/.t-raffic/mcp/map-local-bodies


class MockError(Exception):
    pass


def prepare(name: str, env_name: str, dest_dir: str | None = None, overrides: dict | None = None,
            mocks_dir: str | None = None) -> dict:
    mocks_dir = mocks_dir or MOCKS_DIR
    try:
        with open(os.path.join(mocks_dir, "mocks.json")) as f:
            known = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise MockError(f"cannot read mocks.json: {exc}")
    if name not in known:
        raise MockError(f"unknown mock '{name}'; valid: {', '.join(known)}")
    spec = known[name]
    body = os.path.join(mocks_dir, spec["body"])
    if not os.path.isfile(body):
        raise MockError(f"mock body not found: {body}")
    env = environments.resolve(env_name, overrides)
    dest = os.path.expanduser(dest_dir or DEFAULT_DEST)
    os.makedirs(dest, exist_ok=True)
    body_path = os.path.join(dest, spec["body"])
    shutil.copyfile(body, body_path)
    host = env["traffic_hosts"][0]
    return {"body_path": body_path, "url_regex": f"https://{re.escape(host)}{re.escape(spec['path'])}",
            "method": spec["method"], "status": spec["status"], "content_type": "application/json",
            "ssl_hosts": env["traffic_hosts"], "source": spec["source"]}
