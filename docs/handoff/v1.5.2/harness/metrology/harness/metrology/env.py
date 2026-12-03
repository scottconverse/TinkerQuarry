"""Environment and harness provenance, shared by the plate and breadth runs."""

from __future__ import annotations

import datetime as dt
import hashlib
import platform
import subprocess
import sys
from pathlib import Path


def module_version(name: str) -> str | None:
    try:
        mod = __import__(name)
        return getattr(mod, "__version__", "installed")
    except Exception:  # noqa: BLE001
        return None


def cmd_version(args: list[str]) -> str | None:
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=60)
        return (proc.stdout or proc.stderr).strip().splitlines()[0]
    except Exception:  # noqa: BLE001
        return None


def environment(printproof_exe: str | None = None, printproof_repo: str | None = None) -> dict:
    env = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "numpy": module_version("numpy"),
        "trimesh": module_version("trimesh"),
        "cadquery": module_version("cadquery"),
        "OCP": module_version("OCP"),
        "cargo": cmd_version(["cargo", "--version"]),
        "rustc": cmd_version(["rustc", "--version"]),
        "git": cmd_version(["git", "--version"]),
    }
    if printproof_exe:
        from .printproof import tool_version

        env["printproof3d"] = tool_version(printproof_exe)
    if printproof_repo:
        try:
            env["printproof3d_commit"] = subprocess.run(
                ["git", "-C", printproof_repo, "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=60,
            ).stdout.strip()
        except Exception:  # noqa: BLE001
            env["printproof3d_commit"] = None
    return env


def harness_hashes(root: Path) -> dict:
    out = {}
    for p in sorted((root / "metrology").glob("*.py")):
        out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out
