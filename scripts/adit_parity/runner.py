from __future__ import annotations

import subprocess


class CommandError(Exception):
    pass


def run(cmd: list[str], cwd: str | None = None, check: bool = True, timeout: float | None = None) -> str:
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CommandError(f"{' '.join(cmd[:3])} timed out after {timeout}s")
    except FileNotFoundError:
        raise CommandError(f"{cmd[0]} or its working folder was not found; is it installed?")
    if check and done.returncode != 0:
        tail = (done.stderr or done.stdout).strip()[-800:]
        raise CommandError(f"{' '.join(cmd[:3])} failed ({done.returncode}): {tail}")
    return done.stdout
