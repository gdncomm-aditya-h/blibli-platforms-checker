from __future__ import annotations

import argparse
import json
import os

from . import android, config, devices, ios, results


def _finalize(args) -> int:
    path = os.path.join(args.run_dir, "results.json")
    results.save(path, results.finalize(results.load(path)))
    return 0


def _android_serial(cfg: dict) -> str:
    return devices.select_device(android.list_devices(), cfg.get("android", {}).get("device"), "android device")


def _shot(args) -> int:
    cfg = config.load_config(args.config)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    if args.platform == "ios":
        ios.screenshot(ios.select_simulator(cfg.get("ios", {}).get("simulator")), args.out)
    else:
        android.screenshot(_android_serial(cfg), args.out)
    return 0


def _android_dump(args) -> int:
    print(json.dumps(android.dump_ui(_android_serial(config.load_config(args.config))), indent=2))
    return 0


def _android_tap(args) -> int:
    return 0 if android.tap_text(_android_serial(config.load_config(args.config)), args.text) else 1


def _add_config(parser) -> None:
    parser.add_argument("--config", default="config.json")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="adit-qa-feature-parity")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("finalize", help="compute verdicts and summary in results.json")
    p.add_argument("run_dir")
    p.set_defaults(func=_finalize)

    p = sub.add_parser("shot", help="save a screenshot of the iOS simulator or Android device")
    p.add_argument("platform", choices=["ios", "android"])
    p.add_argument("out")
    _add_config(p)
    p.set_defaults(func=_shot)

    p = sub.add_parser("android-dump", help="print the Android UI element list as JSON")
    _add_config(p)
    p.set_defaults(func=_android_dump)

    p = sub.add_parser("android-tap", help="tap the Android element with this exact text")
    p.add_argument("text")
    _add_config(p)
    p.set_defaults(func=_android_tap)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (devices.DeviceError, config.ConfigError) as exc:
        print(f"error: {exc}")
        return 2
