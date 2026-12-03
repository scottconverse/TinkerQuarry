"""Run the pinned PrintProof3D release CLI and keep its output separate.

A missing or failed PrintProof3D run is reported as its own outcome and never
promoted to a pass.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path


def tool_version(exe: str) -> dict:
    try:
        proc = subprocess.run(
            [exe, "--version"], capture_output=True, text=True, timeout=60
        )
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}


def _compact_parsed(payload):
    """Keep the report's content but replace long triangle arrays with counts.

    PrintProof3D lists every flagged triangle's coordinates. Those arrays make
    the result file tens of megabytes and are not needed for the summary; the
    raw stdout is written next to the results file when available.
    """
    if not isinstance(payload, dict):
        return payload
    out = dict(payload)
    issues = []
    for issue in out.get("issues") or []:
        issue = dict(issue)
        loc = issue.get("location")
        if isinstance(loc, dict):
            loc = dict(loc)
            geo = loc.get("geometry")
            if isinstance(geo, dict) and isinstance(geo.get("triangles"), list):
                geo = dict(geo)
                geo["triangle_count"] = len(geo.pop("triangles"))
                geo["triangles_omitted"] = True
                loc["geometry"] = geo
            issue["location"] = loc
        issues.append(issue)
    out["issues"] = issues
    return out


def run_validate_model(
    exe: str,
    model: str,
    printer_profile: str,
    material_profile: str,
    workdir: str | None = None,
    timeout: int = 600,
    raw_output_path: str | None = None,
) -> dict:
    cmd = [
        exe,
        "validate-model",
        "--model",
        model,
        "--printer",
        printer_profile,
        "--material",
        material_profile,
    ]
    result = {"command": cmd, "exe": exe, "version": tool_version(exe)}
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, cwd=workdir
        )
    except FileNotFoundError as exc:
        result.update(
            {
                "ran": False,
                "status": "missing_binary",
                "error": str(exc),
                "note": "PrintProof3D binary was not available; this is not a pass.",
            }
        )
        return result
    except subprocess.TimeoutExpired as exc:
        result.update(
            {
                "ran": False,
                "status": "timeout",
                "error": str(exc),
                "note": "PrintProof3D timed out; this is not a pass.",
            }
        )
        return result

    result.update(
        {
            "ran": True,
            "exit_code": proc.returncode,
            "stdout_sha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
            "stdout_bytes": len(proc.stdout.encode("utf-8")),
            "stdout": proc.stdout if len(proc.stdout) <= 4000 else None,
            "stderr": proc.stderr,
        }
    )
    if raw_output_path and proc.stdout:
        Path(raw_output_path).write_text(proc.stdout, encoding="utf-8")
        result["raw_output_path"] = str(raw_output_path)
    parsed = None
    text = proc.stdout.strip()
    if text:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
    result["parsed_stdout_json"] = _compact_parsed(parsed) if parsed is not None else None
    result["status"] = (
        "report_received" if proc.returncode == 0 else "nonzero_exit"
    )
    result["note"] = (
        "PrintProof3D output is reported as produced. It is not a geometry "
        "metrology result and does not substitute for the STL/STEP checks."
    )
    return result
