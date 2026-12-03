"""Self-test for the breadth verifier, on fixtures with known answers.

Fixtures cover the cases the breadth work must get right:
  - a two-body assembly (component count and summed volume)
  - the same assembly declared with the wrong component count
  - a single part with a named hole dimension
  - a part whose hole is smaller than the declared dimension
  - a valid part with no volume reference (must be INCOMPLETE, never PASS)
  - a STEP assembly reopened as two solids
  - a required STEP that was not supplied

Run: python -m metrology.cli selftest-breadth
Exit code 0 only when every expectation below holds.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .breadth import measure_case
from .synthetic import build_box, build_slab_hole, write_stl

BRACKET_CONTINUOUS_MM3 = 40.0 * 30.0 * 5.0 - math.pi * 3.0**2 * 5.0
ASSEMBLY_MM3 = 2.0 * 20.0 * 20.0 * 10.0


def _cases(fixtures: Path, meta: dict) -> list[dict]:
    bracket_reference = {
        "value_mm3": meta["bracket_volume_mesh_mm3"],
        "source": (
            "synthetic fixture: exact volume of the generated 48-gon mesh "
            "(outer boundary sampled at 48 angles)"
        ),
        "relative_tolerance": 0.0001,
        "applies_to": ["stl"],
    }
    return [
        {
            "id": "assembly-two-bodies",
            "stl": str(fixtures / "assembly-two-boxes.stl"),
            "expected_components": 2,
            "envelope_mm": [50.0, 20.0, 10.0],
            "volume_reference": {
                "value_mm3": ASSEMBLY_MM3,
                "source": "synthetic analytic: two 20 x 20 x 10 boxes",
                "relative_tolerance": 0.005,
                "applies_to": ["stl"],
            },
            "expect": "PASS",
        },
        {
            "id": "assembly-wrong-component-count",
            "stl": str(fixtures / "assembly-two-boxes.stl"),
            "expected_components": 1,
            "envelope_mm": [50.0, 20.0, 10.0],
            "volume_reference": {
                "value_mm3": ASSEMBLY_MM3,
                "source": "synthetic analytic: two 20 x 20 x 10 boxes",
                "relative_tolerance": 0.005,
                "applies_to": ["stl"],
            },
            "expect": "FAIL",
            "expect_failing": "component_count_matches",
        },
        {
            "id": "bracket-with-hole",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "dimensions": [
                {
                    "name": "hole_diameter",
                    "kind": "hole_diameter",
                    "nominal_mm": 6.0,
                    "tolerance_mm": 0.05,
                    "near_xy": [20.0, 15.0],
                }
            ],
            "volume_reference": dict(bracket_reference),
            "expect": "PASS",
        },
        {
            "id": "bracket-wrong-diameter",
            "stl": str(fixtures / "bracket-40x30x5-hole5p5.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "dimensions": [
                {
                    "name": "hole_diameter",
                    "kind": "hole_diameter",
                    "nominal_mm": 6.0,
                    "tolerance_mm": 0.05,
                    "near_xy": [20.0, 15.0],
                }
            ],
            "volume_reference": dict(bracket_reference),
            "expect": "FAIL",
            "expect_failing": "dimension:hole_diameter",
        },
        {
            "id": "block-no-volume-reference",
            "stl": str(fixtures / "block-30x20x10.stl"),
            "expected_components": 1,
            "envelope_mm": [30.0, 20.0, 10.0],
            "expect": "INCOMPLETE",
            "expect_not_established": "volume_within_tolerance",
        },
        {
            "id": "assembly-step-and-stl",
            "stl": str(fixtures / "assembly-two-boxes.stl"),
            "step": str(fixtures / "assembly-two-boxes.step"),
            "expected_components": 2,
            "envelope_mm": [50.0, 20.0, 10.0],
            "volume_reference": {
                "value_mm3": ASSEMBLY_MM3,
                "source": "synthetic analytic: two 20 x 20 x 10 boxes",
                "relative_tolerance": 0.005,
                "applies_to": ["stl", "step"],
            },
            "expect": "PASS",
        },
        {
            "id": "assembly-step-wrong-component-count",
            "stl": str(fixtures / "assembly-two-boxes.stl"),
            "step": str(fixtures / "assembly-two-boxes.step"),
            "expected_components": 1,
            "envelope_mm": [50.0, 20.0, 10.0],
            "volume_reference": {
                "value_mm3": ASSEMBLY_MM3,
                "source": "synthetic analytic: two 20 x 20 x 10 boxes",
                "relative_tolerance": 0.005,
                "applies_to": ["stl", "step"],
            },
            "expect": "FAIL",
            "expect_failing": "component_count_matches",
            "expect_failing_artifact": "step",
        },
        {
            "id": "step-required-but-missing",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "require_step": True,
            "volume_reference": dict(bracket_reference),
            "expect": "INCOMPLETE",
        },
        {
            "id": "bracket-against-continuous-analytic",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "volume_reference": {
                "value_mm3": float(BRACKET_CONTINUOUS_MM3),
                "source": "analytic: 40 x 30 x 5 slab minus a 6 mm bore (pi r^2)",
                "relative_tolerance": 0.005,
                "applies_to": ["stl"],
            },
            "expect": "PASS",
        },
        {
            "id": "bracket-wrong-volume-reference",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "volume_reference": {
                "value_mm3": 6000.0,
                "source": "deliberately wrong reference: solid slab with no bore",
                "relative_tolerance": 0.005,
                "applies_to": ["stl"],
            },
            "expect": "FAIL",
            "expect_failing": "volume_within_tolerance",
        },
        {
            "id": "bracket-wrong-envelope",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [41.0, 30.0, 5.0],
            "volume_reference": dict(bracket_reference),
            "expect": "FAIL",
            "expect_failing": "envelope_within_tolerance",
        },
        {
            "id": "assembly-open-surface",
            "stl": str(fixtures / "assembly-two-boxes-open.stl"),
            "expected_components": 2,
            "envelope_mm": [50.0, 20.0, 10.0],
            "volume_reference": {
                "value_mm3": ASSEMBLY_MM3,
                "source": "synthetic analytic: two 20 x 20 x 10 boxes",
                "relative_tolerance": 0.005,
                "applies_to": ["stl"],
            },
            "expect": "FAIL",
            "expect_failing": "closed_surface",
        },
        {
            "id": "unsupported-dimension-kind",
            "stl": str(fixtures / "bracket-40x30x5-hole6.stl"),
            "expected_components": 1,
            "envelope_mm": [40.0, 30.0, 5.0],
            "dimensions": [
                {
                    "name": "thread_pitch",
                    "kind": "thread_pitch",
                    "nominal_mm": 1.0,
                }
            ],
            "volume_reference": dict(bracket_reference),
            "expect": "INCOMPLETE",
            "expect_not_established": "dimension:thread_pitch",
        },
    ]


def _build_fixtures(fixtures: Path) -> dict:
    fixtures.mkdir(parents=True, exist_ok=True)
    plate_a, _ = build_box((20.0, 20.0, 10.0), origin=(0.0, 0.0, 0.0))
    plate_b, _ = build_box((20.0, 20.0, 10.0), origin=(30.0, 0.0, 0.0))
    assembly = np.concatenate([plate_a, plate_b])
    write_stl(fixtures / "assembly-two-boxes.stl", assembly)
    write_stl(fixtures / "assembly-two-boxes-open.stl", assembly[:-1])

    bracket, bracket_meta = build_slab_hole(40.0, 30.0, 5.0, (20.0, 15.0), 3.0, segments=48)
    write_stl(fixtures / "bracket-40x30x5-hole6.stl", bracket)

    small, _ = build_slab_hole(40.0, 30.0, 5.0, (20.0, 15.0), 2.75, segments=48)
    write_stl(fixtures / "bracket-40x30x5-hole5p5.stl", small)

    block, _ = build_box((30.0, 20.0, 10.0))
    write_stl(fixtures / "block-30x20x10.stl", block)

    import cadquery as cq

    a = cq.Workplane("XY").box(20, 20, 10, centered=(False, False, False))
    b = cq.Workplane("XY").box(20, 20, 10, centered=(False, False, False)).translate((30, 0, 0))
    compound = cq.Compound.makeCompound([a.val(), b.val()])
    cq.exporters.export(compound, str(fixtures / "assembly-two-boxes.step"))
    return {"bracket_volume_mesh_mm3": bracket_meta["volume_mesh_mm3"]}


def run_selftest(outdir: Path) -> dict:
    fixtures = outdir / "fixtures-breadth"
    meta = _build_fixtures(fixtures)
    cases = _cases(fixtures, meta)
    results = []
    ok = True
    for case in cases:
        expected = case.pop("expect")
        expect_failing = case.pop("expect_failing", None)
        expect_failing_artifact = case.pop("expect_failing_artifact", "stl")
        expect_not_established = case.pop("expect_not_established", None)
        result = measure_case(case)
        checks = {
            "overall_matches": result["verdict"]["overall"] == expected,
        }
        if expect_failing:
            artifact = result[expect_failing_artifact]
            checks["intended_check_failed"] = artifact["checks"].get(expect_failing) is False
        if expect_not_established:
            checks["reference_not_established"] = (
                result["stl"]["checks"].get(expect_not_established) is None
            )
        if result["verdict"]["overall"] == "PASS":
            referenced = [
                v
                for artifact in ("stl", "step")
                if result[artifact] and result[artifact].get("checks")
                for v in result[artifact]["checks"].values()
            ]
            checks["pass_has_no_unestablished_check"] = all(v is not None for v in referenced)
        if case["id"] == "bracket-with-hole":
            checks["measured_hole_is_6mm"] = (
                abs(result["stl"]["dimensions"][0]["measured_mm"] - 6.0) <= 1e-4
            )
            checks["volume_matches_mesh_exactly"] = (
                abs(result["stl"]["volume"]["relative_error"]) <= 1e-6
            )
        if case["id"] == "bracket-wrong-diameter":
            checks["measured_hole_is_5p5"] = (
                abs(result["stl"]["dimensions"][0]["measured_mm"] - 5.5) <= 1e-4
            )
        if case["id"] == "assembly-two-bodies":
            checks["two_components_measured"] = result["stl"]["components"] == 2
            checks["volume_matches_reference"] = (
                abs(result["stl"]["volume"]["relative_error"]) <= 0.005
            )
        if case["id"] == "assembly-step-and-stl":
            checks["step_two_solids"] = result["step"]["solid_count"] == 2
            checks["step_reader_is_ocp"] = result["step"]["reader"] == "cadquery/OCP"
        record = {
            "id": result["id"],
            "expected": expected,
            "verdict": result["verdict"],
            "checks": checks,
            "measured": {
                "stl_components": result["stl"]["components"] if result["stl"] else None,
                "stl_volume_mm3": (
                    result["stl"]["signed_volume_mm3"] if result["stl"] else None
                ),
                "stl_dimensions": [
                    {"name": d["name"], "measured_mm": d["measured_mm"]}
                    for d in (result["stl"]["dimensions"] if result["stl"] else [])
                ],
                "step_solids": (
                    result["step"].get("solid_count") if result["step"] else None
                ),
                "step_volume_mm3": (
                    result["step"].get("brep_volume_mm3") if result["step"] else None
                ),
            },
            "stl_checks": result["stl"]["checks"] if result["stl"] else None,
            "step_checks": result["step"].get("checks") if result["step"] else None,
        }
        results.append(record)
        ok = ok and all(checks.values())
    summary = {
        "ok": bool(ok),
        "fixtures_dir": str(fixtures),
        "cases": results,
    }
    (outdir / "selftest-breadth.json").write_text(json.dumps(summary, indent=2))
    return summary


def main(argv=None) -> int:
    out = run_selftest(Path("./self-test-breadth"))
    print(json.dumps({"ok": out["ok"], "cases": [
        {"id": c["id"], "verdict": c["verdict"]["overall"], "checks": c["checks"]}
        for c in out["cases"]
    ]}, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
