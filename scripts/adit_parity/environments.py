from __future__ import annotations

import copy
import json
import os

DEFAULTS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                             "defaults", "environments.json")


class UnknownEnvironment(Exception):
    pass


def _merge(base: dict, extra: dict) -> dict:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def resolve(name: str, overrides: dict | None = None, defaults_path: str | None = None) -> dict:
    with open(defaults_path or DEFAULTS_PATH) as f:
        defaults = json.load(f)
    known = defaults["environments"]
    key = str(name).strip().lower()
    if key not in known:
        raise UnknownEnvironment(f"unknown environment '{name}'; valid: {', '.join(known)}")
    env = copy.deepcopy(known[key])
    for platform, mobile in defaults["mobile"].items():
        env[platform] = _merge(copy.deepcopy(mobile), env.get(platform, {}))
    env["name"] = key
    return _merge(env, (overrides or {}).get(key, {}))


def apply_to_config(cfg: dict, name: str) -> dict:
    env = resolve(name, cfg.get("environments"))
    out = copy.deepcopy(cfg)
    out["environment"] = env["name"]
    out.setdefault("web", {})["url"] = env["web_url"]
    return out
