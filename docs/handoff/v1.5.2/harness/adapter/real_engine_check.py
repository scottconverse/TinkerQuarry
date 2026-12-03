"""TASK-19: exercise the SolidCraft adapter's two gates against the real 0.52.0 engine.

Read-only against the engine install. Every case works on copies under
WORKSPACE/sc-task19\\real-run and never edits the archived or known-good files.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

from kimcad.solidcraft_adapter import (
    CommandResult,
    ImplausibleBuildResult,
    SolidCraftAdapter,
    UnsupportedDesignFormat,
    _subprocess_runner,
    check_build_result,
    check_document_format,
    read_design_format,
)
from kimcad.ir import DesignPlan
from kimcad.templates import TemplateMatch, default_registry
from kimcad.validation import load_mesh, validate_mesh

ENGINE = Path(os.environ["SC_CLI52"])
KNOWN_GOOD = Path(os.environ["SC_PLATE75"])
FORMAT76 = Path(os.environ["SC_PLATE76"])
PLATE60 = Path(os.environ["SC_PLATE60"])
ROOT = Path(os.environ["SC_ADAPTER_ROOT"])

EXPECTED_5MM_VOLUME = 24803.6504591506

CALLS: list[dict] = []
RESULT: dict = {"engine": str(ENGINE), "cases": {}}


def runner(argv: list[str], timeout_s: float) -> CommandResult:
    started = time.time()
    result = _subprocess_runner(argv, timeout_s)
    CALLS.append(
        {
            "argv": argv,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "elapsed_s": round(time.time() - started, 3),
        }
    )
    return result


def calls_since(mark: int) -> list[dict]:
    return CALLS[mark:]


def fresh(name: str) -> Path:
    out = ROOT / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    return out


def version() -> dict:
    proc = subprocess.run(
        [str(ENGINE), "--version"], capture_output=True, text=True, check=False
    )
    return {
        "argv": [str(ENGINE), "--version"],
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def export_document(document: Path, out_dir: Path, stem: str) -> dict:
    """Export STEP+STL from an existing document with the real CLI, as the adapter does."""
    step = out_dir / f"{stem}.step"
    stl = out_dir / f"{stem}.stl"
    export_json = out_dir / f"{stem}.export.json"
    export_json.write_text(
        json.dumps(
            {
                "commands": [
                    {"command": "file.export_step", "params": {"path": str(step)}},
                    {
                        "command": "file.export_stl",
                        "params": {"path": str(stl), "chord": 0.05},
                    },
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    argv = [
        str(ENGINE),
        "run",
        str(export_json),
        "--in",
        str(document),
        "--results",
        "--json-out",
        str(out_dir / f"{stem}.export-results.json"),
    ]
    mark = len(CALLS)
    result = runner(argv, 120.0)
    return {
        "argv": argv,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "stl": str(stl) if stl.is_file() else None,
        "step_bytes": step.stat().st_size if step.is_file() else 0,
        "stl_bytes": stl.stat().st_size if stl.is_file() else 0,
        "calls": calls_since(mark),
    }


def mesh_facts(stl: Path) -> dict:
    _, report = validate_mesh(load_mesh(stl))
    return {
        "n_bodies": report.n_bodies,
        "stray_bodies": report.stray_bodies,
        "volume_mm3": report.volume_mm3,
        "bounding_box_mm": list(report.bounding_box_mm),
        "watertight": report.watertight,
        "repaired": report.repaired,
        "repairs": report.repairs,
        "faces": report.faces,
        "vertices": report.vertices,
        "errors": report.errors,
        "report": report,
    }


def public(facts: dict) -> dict:
    return {k: v for k, v in facts.items() if k != "report"}


def main() -> None:
    RESULT["version"] = version()
    family = default_registry().family("pierced_mount_pad")
    assert family is not None
    RESULT["family"] = {
        "name": family.name,
        "parts": family.parts,
        "expected_bbox_5mm": list(family.expected_bbox({"width": 50, "depth": 50, "height": 10})),
    }

    # --- case 1: 5 mm bore in a 50 x 50 x 10 plate, full adapter render -----------
    out1 = fresh("case1-5mm")
    match5 = TemplateMatch(
        family=family,
        values={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 5.0},
    )
    adapter = SolidCraftAdapter(ENGINE, runner=runner, timeout_s=120.0)
    case1: dict = {"match": {"family": family.name, "values": match5.values}}
    mark = len(CALLS)
    try:
        build = adapter.render(match5, out1, "plate5")
        case1["render"] = "ok"
        document_path = build.render.output_path.with_suffix(".sc")
        case1["document"] = str(document_path)
        case1["document_bytes"] = document_path.stat().st_size
        with zipfile.ZipFile(document_path) as archive:
            case1["document_members"] = sorted(archive.namelist())
            case1["document_json_bytes"] = archive.getinfo("document.json").file_size
        case1["cache_free"] = not any(
            name.startswith("cache/") for name in case1["document_members"]
        )
        case1["build_intermediate_exists"] = (
            out1 / "plate5.solidcraft-build.sc"
        ).exists()
        case1["export_stl_chord"] = json.loads(
            (out1 / "plate5.solidcraft-export.json").read_text(encoding="utf-8")
        )["commands"][1]["params"].get("chord")
        case1["document_format"] = check_document_format(document_path)
        case1["step_bytes"] = (
            build.render.step_path.stat().st_size if build.render.step_path else 0
        )
        case1["render_stderr"] = build.render.stderr
        case1["render_stdout"] = build.render.stdout
        facts = mesh_facts(build.render.output_path)
        case1["mesh"] = public(facts)
        case1["gate2"] = {
            "verdict": "pass",
            "fill": check_build_result(
                facts["report"], (50.0, 50.0, 10.0), parts=family.parts
            ),
        }
        case1["expected_volume_mm3"] = EXPECTED_5MM_VOLUME
        case1["volume_abs_error_mm3"] = abs(facts["volume_mm3"] - EXPECTED_5MM_VOLUME)
        case1["volume_rel_error"] = abs(facts["volume_mm3"] - EXPECTED_5MM_VOLUME) / EXPECTED_5MM_VOLUME
    except Exception as exc:  # noqa: BLE001 - the point is to record whatever happened
        case1["render"] = "raised"
        case1["error_type"] = type(exc).__name__
        case1["error_message"] = str(exc)
    case1["engine_calls"] = calls_since(mark)
    RESULT["cases"]["case1_5mm"] = case1

    # known-good document: copy, then gate it (no edit to the original)
    kg = out1 / "known-good-plate5.sc"
    shutil.copy2(KNOWN_GOOD, kg)
    RESULT["cases"]["case1_known_good"] = {
        "source": str(KNOWN_GOOD),
        "copy": str(kg),
        "bytes": kg.stat().st_size,
        "format": read_design_format(kg),
        "gate1": check_document_format(kg),
    }

    # --- case 2: format-76 document, engine accepts, gate refuses ----------------
    out2 = fresh("case2-format76")
    doc76 = out2 / "plate5-v053-format76.sc"
    shutil.copy2(FORMAT76, doc76)
    case2: dict = {
        "source": str(FORMAT76),
        "copy": str(doc76),
        "bytes": doc76.stat().st_size,
        "format": read_design_format(doc76),
    }
    case2["engine_export"] = export_document(doc76, out2, "format76")
    mark = len(CALLS)
    try:
        case2["gate1"] = check_document_format(doc76)
        case2["gate1_verdict"] = "unexpectedly accepted"
    except UnsupportedDesignFormat as exc:
        case2["gate1_verdict"] = "refused"
        case2["error_type"] = type(exc).__name__
        case2["error_message"] = str(exc)
        case2["found"] = exc.found
    case2["engine_calls_during_gate"] = calls_since(mark)
    RESULT["cases"]["case2_format76"] = case2

    # --- case 3: archived 60 mm bore in a 50 mm plate ----------------------------
    out3 = fresh("case3-60mm")
    plate60 = out3 / "plate60.sc"
    shutil.copy2(PLATE60, plate60)
    case3: dict = {
        "archived_source": str(PLATE60),
        "copy": str(plate60),
        "bytes": plate60.stat().st_size,
        "format": read_design_format(plate60),
    }
    case3["engine_export"] = export_document(plate60, out3, "plate60")
    facts3 = mesh_facts(out3 / "plate60.stl")
    case3["mesh"] = public(facts3)
    try:
        case3["gate2"] = {
            "verdict": "unexpectedly accepted",
            "fill": check_build_result(facts3["report"], (50.0, 50.0, 10.0), parts=1),
        }
    except ImplausibleBuildResult as exc:
        case3["gate2"] = {
            "verdict": "refused",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
        }
    # Same real mesh, body count declared as 4, so the volume arm is reached on its own.
    try:
        case3["gate2_volume_arm"] = {
            "verdict": "unexpectedly accepted",
            "fill": check_build_result(facts3["report"], (50.0, 50.0, 10.0), parts=4),
        }
    except ImplausibleBuildResult as exc:
        case3["gate2_volume_arm"] = {
            "verdict": "refused",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
        }
    RESULT["cases"]["case3_60mm_archive"] = case3

    # what the registry does with hole_d=60 (documents the clamp, not a gate finding)
    mark = len(CALLS)
    try:
        planned = default_registry().match(
            DesignPlan(
                object_type="mounting plate",
                summary="a mounting plate",
                dimensions={"width": 50, "depth": 50, "height": 10, "hole_d": 60},
                bounding_box_mm=[50, 50, 10],
                printer="bambu_p2s",
                material="pla",
            )
        )
        RESULT["cases"]["registry_60mm"] = {
            "verdict": "match returned",
            "match_values": planned.values if planned else None,
            "engine_calls": calls_since(mark),
        }
    except Exception as exc:  # noqa: BLE001
        RESULT["cases"]["registry_60mm"] = {
            "verdict": "refused before any engine call",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
            "engine_calls": calls_since(mark),
        }

    # the adapter seam itself at the archived 60 mm values
    out3b = fresh("case3-60mm-adapter")
    match60 = TemplateMatch(
        family=family,
        values={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 60.0},
    )
    adapter60 = SolidCraftAdapter(ENGINE, runner=runner, timeout_s=120.0)
    mark = len(CALLS)
    seam: dict = {}
    try:
        adapter60.render(match60, out3b, "plate60")
        seam["render"] = "unexpectedly accepted"
    except Exception as exc:  # noqa: BLE001
        seam["render"] = "raised"
        seam["error_type"] = type(exc).__name__
        seam["error_message"] = str(exc)
    seam["engine_calls"] = calls_since(mark)
    produced = out3b / "plate60.stl"
    if produced.is_file():
        seam["mesh"] = public(mesh_facts(produced))
    RESULT["cases"]["case3_60mm_adapter"] = seam

    RESULT["all_engine_calls"] = CALLS
    (ROOT / "results.json").write_text(
        json.dumps(RESULT, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps(RESULT, indent=2, default=str))


if __name__ == "__main__":
    main()
