from __future__ import annotations

import argparse
import os

from . import results


def _finalize(args) -> int:
    path = os.path.join(args.run_dir, "results.json")
    results.save(path, results.finalize(results.load(path)))
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="adit-qa-feature-parity")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("finalize", help="compute verdicts and summary in results.json")
    p.add_argument("run_dir")
    p.set_defaults(func=_finalize)
    args = parser.parse_args(argv)
    return args.func(args)
