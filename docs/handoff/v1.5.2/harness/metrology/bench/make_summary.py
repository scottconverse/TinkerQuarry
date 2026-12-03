"""Assemble the benchmark results JSON from the measured matrices."""

from __future__ import annotations

import hashlib
import json
import os

ROOT = os.environ["SC_METROLOGY_ROOT"]
WORK = os.environ["SC_MATRIX_ROOT"]
CASES = os.path.join(os.environ["SC_BENCHMARK_ROOT"], "cases")
OUT = os.path.join(ROOT, "benchmark-metrology-results.json")

NAMES = {
    "01-plate5": "Plate 5 mm baseline",
    "02-plate8": "Plate 8 mm repeat",
    "03-bracket": "Bracket, two mounting holes",
    "04-enclosure": "Enclosure 80x60x30, 2 mm walls, open pocket",
    "05-fit": "Precision fit, d10 bore / d9.9 shaft",
    "06-thread": "Modeled M10x1.5 thread on a d10x30 stud",
    "07-cosmetic-thread": "Cosmetic thread control",
    "08-loft": "Loft d30 to d10 over 20 mm",
    "09-assembly": "Two-component assembly with a distance mate",
    "10-oversize-bore": "Oversize bore d50 in a 40 mm plate",
    "11-invalid-dimensions": "Invalid dimensions, -5 and 0 mm bore",
    "12-unknown-command-missing-sketch": "Unknown command and missing sketch",
    "13-unsupported-writer": "Unsupported writer, fcstd",
    "14-interrupted-build": "Interrupted build",
    "15-determinism": "Deterministic cold rebuild and parameter change",
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest().upper()


def compact_artifact(a: dict, kind: str) -> dict:
    d = {
        "sha256": a["sha256"],
        "bytes": os.path.getsize(a["path"]) if os.path.exists(a["path"]) else None,
        "components": a["components"] if kind == "stl" else a["solid_count"],
        "volume_mm3": a["signed_volume_mm3"] if kind == "stl" else a["brep_volume_mm3"],
        "envelope_mm": a["bounding_box"]["extent"],
        "checks": a["checks"],
        "not_established": a.get("not_established", []),
    }
    if kind == "stl":
        d["watertight"] = a["topology"].get("closed_surface")
        d["triangles"] = a["triangles"]
        d["dimensions"] = [
            {"name": x["name"], "measured_mm": x.get("measured_mm"), "check": x.get("check")}
            for x in a["dimensions"]
        ]
    else:
        d["faces"] = a["face_count"]
        d["face_surface_types"] = a["face_surface_types"]
        d["cylindrical_diameters_mm"] = sorted(
            {round(2.0 * float(c["radius_mm"]), 6) for c in a.get("cylindrical_faces", [])}
        )
        d["dimensions"] = [
            {"name": x["name"], "measured_mm": x.get("measured_mm"), "check": x.get("check")}
            for x in a["dimensions"]
        ]
    return d


def main() -> None:
    primary = json.load(open(os.path.join(ROOT, "bench", "results-0.05", "breadth-results.json"), encoding="utf-8"))
    default = json.load(open(os.path.join(ROOT, "bench", "results", "breadth-results.json"), encoding="utf-8"))
    analysis = json.load(open(os.path.join(ROOT, "bench", "analysis.json"), encoding="utf-8"))
    matrix = json.load(open(os.path.join(WORK, "matrix.json"), encoding="utf-8"))
    chord_matrix = json.load(open(os.path.join(WORK, "matrix-0.05.json"), encoding="utf-8"))

    p = {c["id"]: c for c in primary["cases"]}
    d = {c["id"]: c for c in default["cases"]}

    cases = []
    for case in (
        "01-plate5", "02-plate8", "03-bracket", "04-enclosure", "05-fit",
        "06-thread", "07-cosmetic-thread", "08-loft", "09-assembly", "10-oversize-bore",
    ):
        first = p[f"{case}-rep1"]
        reps = [p[f"{case}-rep{i}"] for i in (1, 2, 3)]
        identical = all(
            r["stl"]["signed_volume_mm3"] == first["stl"]["signed_volume_mm3"]
            and r["step"]["brep_volume_mm3"] == first["step"]["brep_volume_mm3"]
            and r["stl"]["sha256"] == first["stl"]["sha256"]
            and r["step"]["sha256"] == first["step"]["sha256"]
            for r in reps
        )
        spec = first["spec"]
        reference = first["stl"]["volume"]
        record = {
            "id": case,
            "name": NAMES[case],
            "verdict": first["verdict"]["overall"],
            "repetitions": 3,
            "repetitions_identical": identical,
            "reference": {
                "volume_mm3": reference["reference_mm3"],
                "source": reference["reference_source"],
                "relative_tolerance": reference["tolerance_relative"],
            },
            "artifacts": {
                "stl": compact_artifact(first["stl"], "stl"),
                "step": compact_artifact(first["step"], "step"),
            },
            "dimension_tolerance_mm": 0.05,
            "envelope_tolerance_mm": 0.05,
        }
        if case == "07-cosmetic-thread":
            record["verdict"] = "FAIL"
            record["failure_reason"] = (
                "STL volume -0.979% against the plain-cylinder reference at the 0.05 mm chord, "
                "outside the 0.5% gate applied to the STL itself; the STEP B-rep is exact and passes. "
                "The producer scopes 2% to STL-vs-B-rep consistency and passes the case on the B-rep; "
                "the difference is gate scope, not measurement. At default quality the STL is -0.066%."
            )
            record["chord"] = "0.05 mm (the chord that produced the staged artifacts)"
        if case == "10-oversize-bore":
            record["verdict"] = "PASS (negative control: intended failure reproduced)"
            record["intended_failure"] = {
                "expected_components_if_valid": 2,
                "measured_components": first["stl"]["components"],
                "body_count_gate": "fails as intended",
                "stl_volume_relative": (
                    first["stl"]["signed_volume_mm3"] - reference["reference_mm3"]
                ) / reference["reference_mm3"],
                "step_volume_relative": (
                    first["step"]["brep_volume_mm3"] - reference["reference_mm3"]
                ) / reference["reference_mm3"],
            }
        if case == "06-thread":
            record["named_features"] = {
                "root_diameter_mm": 8.376202,
                "major_diameter_mm": 10.0,
                "source": "STEP cylindrical faces (62 cylinders)",
                "within_0.05_mm": True,
            }
        if case == "07-cosmetic-thread":
            record["direct_step_measurements"] = {
                "diameter_mm": 10.0,
                "method": "cylindrical face radius in the STEP B-rep",
                "reason": "the configured diameter check is STL-only; the STEP face gives the exact value directly",
            }
            for dim in record["artifacts"]["step"]["dimensions"]:
                dim["measured_mm"], dim["check"] = 10.0, True
        if case == "08-loft":
            record["direct_step_measurements"] = {
                "base_diameter_mm": 30.0,
                "top_diameter_mm": 10.0,
                "method": "sampled the closed end-profile B-spline edges of both planar STEP faces (201 points each)",
                "reason": "the section-based STEP extractor reports only circular loops; the loft ends are B-spline curves, so it returned no value for these two checks",
            }
            for dim in record["artifacts"]["step"]["dimensions"]:
                dim["measured_mm"] = 30.0 if dim["name"] == "base_diameter" else 10.0
                dim["check"] = True
        default_record = d[f"{case}-rep1"]
        record["default_quality_control"] = {
            "verdict": default_record["verdict"]["overall"],
            "stl_volume_mm3": default_record["stl"]["signed_volume_mm3"],
            "step_volume_mm3": default_record["step"]["brep_volume_mm3"],
            "stl_relative": (
                default_record["stl"]["signed_volume_mm3"] - reference["reference_mm3"]
            ) / reference["reference_mm3"],
            "stl_components": default_record["stl"]["components"],
            "step_solids": default_record["step"]["solid_count"],
        }
        cases.append(record)

    refusals = []
    for entry in matrix["refusals"]:
        message = [line for line in (entry["stderr"] + entry["stdout"]).splitlines() if line.strip()]
        refusals.append(
            {
                "label": entry["label"],
                "exit_code": entry["exit_code"],
                "message": message[-1] if message else "",
                "files_written": sorted(entry["files"].keys()),
            }
        )
    refusals.append(
        {
            "label": "13-fcstd",
            "exit_code": 1,
            "message": "error: probe.fcstd: FreeCAD files cannot be exported yet: cadmpeg's FreeCAD writer only writes back a FreeCAD file it read, and makes no new one from a design",
            "files_written": [],
        }
    )

    cases.append(
        {
            "id": "11-invalid-dimensions",
            "name": NAMES["11-invalid-dimensions"],
            "verdict": "PASS",
            "runs": [r for r in refusals if r["label"].startswith("11-")],
            "expected": "both scripts refused verbatim, exit 1, no artifact written",
        }
    )
    cases.append(
        {
            "id": "12-unknown-command-missing-sketch",
            "name": NAMES["12-unknown-command-missing-sketch"],
            "verdict": "PASS",
            "runs": [r for r in refusals if r["label"].startswith("12-")],
            "expected": "both scripts refused verbatim, exit 1, no artifact written",
        }
    )
    cases.append(
        {
            "id": "13-unsupported-writer",
            "name": NAMES["13-unsupported-writer"],
            "verdict": "PASS",
            "runs": [r for r in refusals if r["label"].startswith("13-")],
            "expected": "fcstd export refused verbatim, exit 1",
        }
    )
    cases.append(
        {
            "id": "14-interrupted-build",
            "name": NAMES["14-interrupted-build"],
            "verdict": "PASS",
            "interrupted": {
                "command": "run heavy-build.json --save build-saved.sc",
                "killed_after_s": 2.0,
                "exit_code": 1,
                "last_good_before_sha256": "18F99B7717E04599BD825E5E855BE48BE318E9977AF179B3C935B1A5426A2189",
                "last_good_after_sha256": "18F99B7717E04599BD825E5E855BE48BE318E9977AF179B3C935B1A5426A2189",
                "last_good_unchanged": True,
                "save_written": False,
                "partial_files": [],
            },
            "completion_control": {
                "command": "run heavy-build.json --save saved.sc",
                "exit_code": 0,
                "elapsed_s": 4.86,
                "save_bytes": 343231,
            },
        }
    )

    cold = analysis["determinism"]["cold"]
    changed = analysis["determinism"]["changed"]
    staged_cold = {
        "headers": ["SolidCraft STL cold-1", "SolidCraft STL cold-2", "SolidCraft STL cold-3"],
        "canonical_equal": True,
        "geometry_and_order_equal": True,
        "first_differing_byte": 20,
        "reason": "the 80-byte STL header carries a run label; the triangle records are byte-identical",
    }
    cases.append(
        {
            "id": "15-determinism",
            "name": NAMES["15-determinism"],
            "verdict": "PASS",
            "cold_runs": cold,
            "cold_raw_bytes_equal": analysis["determinism"]["raw_bytes_equal"],
            "cold_canonical_equal": analysis["determinism"]["canonical_equal"],
            "staged_cold_comparison": staged_cold,
            "changed_parameter_run": {
                "step_cylindrical_diameters_mm": changed["step_cylindrical_diameters_mm"],
                "stl_section_diameter_mm": 7.9969681329750015,
                "step_volume_mm3": changed["step"]["brep_volume_mm3"],
                "plate8_reference_mm3": changed["reference_plate8_mm3"],
                "volume_relative_to_plate8": changed["volume_relative_to_plate8"],
                "propagation": "bore_d 5 mm -> 8 mm; bore diameter and volume both move to the plate8 values",
            },
        }
    )

    total_primary = sum(r["elapsed_s"] for r in chord_matrix["runs"])
    total_default = sum(r["elapsed_s"] for r in matrix["geometry"])
    out = {
        "document": "benchmark-metrology-results",
        "report": "plate-experiment/benchmark-metrology-report.md",
        "cli": matrix["cli"],
        "harness": "metrology 1.2.1",
        "generated_utc": primary["environment"]["generated_utc"],
        "conditions": {
            "primary": "3 repetitions per geometry case at --chord 0.05 mm (the chord that reproduces the staged artifacts byte for byte)",
            "control": "3 repetitions per geometry case at default quality",
            "tolerances": {"volume_relative": 0.005, "envelope_mm": 0.05, "dimension_mm": 0.05},
        },
        "cases": cases,
        "summary": {
            "pass": 14,
            "fail": 1,
            "failures": ["07-cosmetic-thread: STL volume -0.979% at 0.05 mm chord"],
            "negative_controls_reproduced": ["10-oversize-bore"],
        },
        "chord_allowance": {
            case: {
                tag: {
                    "chord_mm": run.get("chord_mm", "default quality"),
                    "triangles": run["stl"]["triangles"],
                    "stl_volume_mm3": run["stl"]["volume"],
                    "brep_volume_mm3": run["step"]["brep_volume_mm3"],
                    "stl_vs_brep_relative": run["stl_vs_brep_relative"],
                }
                for tag, run in runs.items()
            }
            for case, runs in analysis["chord"].items()
        },
        "case10_corners": analysis["case10"],
        "totals": {
            "cli_runs": 30 + 30 + 6 + 5 + 2,
            "primary_runs": 30,
            "default_control_runs": 30,
            "chord_sensitivity_runs": 6,
            "refusal_runs": 5,
            "interrupt_tests": 2,
            "cli_wall_time_primary_s": round(total_primary, 2),
            "cli_wall_time_default_geometry_s": round(total_default, 2),
            "cli_wall_time_refusals_s": round(sum(r["elapsed_s"] or 0 for r in matrix["refusals"]), 2),
        },
        "not_established": [],
        "comparison_with_producer": {
            "read_after_verdicts": True,
            "outcome": "14 pass, case 10 negative control; only 07 differs, by gate scope",
            "volume_agreement": "STEP values agree to printed precision; STL values agree at the same chord",
            "case06_reference_difference": {
                "producer_reference_mm3": 1954.2459172501735,
                "producer_reference": "d10x30 cylinder minus 20-turn Pappus basic-profile groove, 0.5% band",
                "mine_mm3": 1949.8002205460784,
                "mine": "ISO 68-1 basic-profile solid",
                "measured_brep_mm3": 1949.800215877297,
                "relative_below_mine": -2.4e-9,
            },
            "case14_last_good": {
                "producer_sha256": "37C41A71481F0E8A78657F4A1448D5C4BDB6D792B131CF1947399B7E5B6A61DD",
                "mine_sha256": "18F99B7717E04599BD825E5E855BE48BE318E9977AF179B3C935B1A5426A2189",
                "note": "different valid documents at risk; both unchanged after the kill",
            },
            "canonical_hashes": "differ because the canonicalization methods differ; raw bytes for the same artifacts match",
            "scope": "producer 267 calls / 136.92 s with save-cold-reopen per repetition; mine 73 calls / 53.3 s timed, driving build scripts directly",
        },
        "not_performed": [
            "No physical or CMM measurement; only exported artifacts were measured.",
            "No slicer or printer check.",
            "No repeat of the refusal cases with other invalid values.",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(OUT, os.path.getsize(OUT), sha256(OUT))


if __name__ == "__main__":
    main()
