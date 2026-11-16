from __future__ import annotations

import json

FORBIDDEN_KEYS = {"password", "passwd", "token", "secret"}


class ConfigError(Exception):
    pass


def _check(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                raise ConfigError(f"config must not hold secrets: key '{path}{key}'")
            _check(value, f"{path}{key}.")
    elif isinstance(node, list):
        for item in node:
            _check(item, path)


def load_config(path: str) -> dict:
    with open(path) as f:
        cfg = json.load(f)
    _check(cfg)
    return cfg
