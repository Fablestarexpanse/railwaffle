"""Optional, local SolidCraft CLI discovery and STEP measurement."""

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

_COMMANDS = {"file.insert_step", "file.import", "file.export_step", "file.export_stl", "file.export_3mf"}


class SolidCraftUnavailable(ValueError):
    """The optional reader could not return a measurement."""


def discover() -> Path | None:
    executable = os.environ.get("SOLIDCRAFT_CLI") or shutil.which("solidcraft-cli")
    if not executable:
        return None
    path = Path(executable).expanduser().resolve()
    return path if path.is_file() else None


def _run(executable: Path, *args: str, timeout: int) -> str:
    try:
        result = subprocess.run([str(executable), *args], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise SolidCraftUnavailable(f"SolidCraft {args[0]} timed out") from error
    except OSError as error:
        raise SolidCraftUnavailable(f"could not start SolidCraft: {error.strerror or error}") from error
    if result.returncode:
        raise SolidCraftUnavailable(f"SolidCraft {args[0]} exited with code {result.returncode}")
    return result.stdout


def status() -> dict:
    executable = discover()
    if executable is None:
        return {"available": False, "version": None, "commands": [],
                "reason": "Set SOLIDCRAFT_CLI or add solidcraft-cli to PATH to enable the independent reader."}
    try:
        version = re.fullmatch(r"solidcraft-cli\s+(\S+)", _run(executable, "--version", timeout=10).strip())
        if version is None:
            raise ValueError("unrecognized SolidCraft version response")
        registry = json.loads(_run(executable, "commands", timeout=15))
        if not isinstance(registry, list) or any(not isinstance(entry, dict) for entry in registry):
            raise ValueError("unrecognized SolidCraft command registry")
        commands = sorted(entry["id"] for entry in registry
                          if isinstance(entry.get("id"), str) and entry["id"] in _COMMANDS and entry.get("enabled") is True)
        return {"available": True, "version": version[1], "commands": commands, "reason": None}
    except ValueError as error:
        return {"available": False, "version": None, "commands": [], "reason": str(error)}


def _point(raw) -> list[float]:
    if (not isinstance(raw, list) or len(raw) != 3 or
        any(type(value) not in (int, float) or not math.isfinite(value) for value in raw)):
        raise ValueError("SolidCraft returned invalid bounding coordinates")
    return [float(value) for value in raw]


def measure_step(executable: Path, path: Path) -> dict:
    try:
        bodies = json.loads(_run(executable, "eval", str(path.resolve()), timeout=120))["bodies"]
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise SolidCraftUnavailable("unrecognized SolidCraft measurement response") from error
    if not isinstance(bodies, list) or len(bodies) != 1 or not isinstance(bodies[0], dict):
        raise ValueError("SolidCraft must report exactly one closed STEP solid")
    body = bodies[0]
    if body.get("closed") is not True:
        raise ValueError("SolidCraft STEP solid is not closed")
    bounds = body.get("bbox")
    if not isinstance(bounds, dict):
        raise ValueError("SolidCraft omitted the STEP bounding box")
    low, high = _point(bounds.get("min")), _point(bounds.get("max"))
    size = [end - start for start, end in zip(low, high)]
    volume = body.get("volume_mm3")
    if (type(volume) not in (int, float) or not math.isfinite(volume) or volume <= 0
        or any(not math.isfinite(extent) or extent <= 0 for extent in size)):
        raise ValueError("SolidCraft returned invalid STEP volume or dimensions")
    return {"tool": "solidcraft-cli eval", "body_count": 1, "closed": True,
            "min_mm": low, "max_mm": high, "size_mm": size, "volume_mm3": float(volume)}
