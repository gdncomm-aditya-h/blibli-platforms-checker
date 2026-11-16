from __future__ import annotations

import subprocess


def run(cmd: list[str], cwd: str | None = None, check: bool = True) -> str:
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=check)
    return done.stdout
