from __future__ import annotations

import json
import re

from . import mock

SECRET_WORDS = ("password", "passwd", "pwd", "token", "secret", "credential", "apikey", "api_key")
URL_USERINFO = re.compile(r"://[^/@\s]+:[^/@\s]*@")


class ConfigError(Exception):
    pass


def _check(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            if any(word in str(key).lower() for word in SECRET_WORDS):
                raise ConfigError(f"config must not hold secrets: key '{path}{key}'")
            _check(value, f"{path}{key}.")
    elif isinstance(node, list):
        for item in node:
            _check(item, path)
    elif isinstance(node, str) and URL_USERINFO.search(node):
        raise ConfigError(f"config must not hold credentials in a URL (at '{path.rstrip('.')}')")


def _check_tolerances(cfg) -> None:
    tol = cfg.get("tolerances", {})
    if not isinstance(tol, dict) or any(k not in ("size", "gap") or isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0
                                        for k, v in tol.items()):
        raise ConfigError("config 'tolerances' must look like {\"size\": 1, \"gap\": 1} (numbers, 0 or more)")


def load_config(path: str) -> dict:
    with open(path) as f:
        cfg = json.load(f)
    _check(cfg)
    mock.validate_config(cfg)
    _check_tolerances(cfg)
    return cfg
