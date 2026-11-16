from __future__ import annotations

import os
import signal
import subprocess


class RecordingError(Exception):
    pass


def start(cmd: list[str], out_path: str, popen=subprocess.Popen) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    proc = popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    with open(out_path + ".pid", "w") as f:
        f.write(str(proc.pid))
    return proc.pid


def stop(out_path: str, kill=os.kill) -> int:
    pid_file = out_path + ".pid"
    if not os.path.exists(pid_file):
        raise RecordingError(f"no recording in progress for {out_path}")
    with open(pid_file) as f:
        pid = int(f.read().strip())
    try:
        kill(pid, signal.SIGINT)
    except ProcessLookupError:
        pass  # the recorder already exited (Android stops itself after 180 seconds)
    os.remove(pid_file)
    return pid
