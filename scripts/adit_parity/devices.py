from __future__ import annotations


class DeviceError(Exception):
    pass


def select_device(candidates: list[str], wanted: str | None, kind: str) -> str:
    if wanted:
        if wanted in candidates:
            return wanted
        raise DeviceError(f"{kind} '{wanted}' not found; available: {', '.join(candidates) or 'none'}")
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise DeviceError(f"no {kind} available")
    raise DeviceError(f"several {kind}s available, name one in config: {', '.join(candidates)}")
