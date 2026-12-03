"""Build the benchmark harness config from the run matrix."""

from __future__ import annotations

import json
import os
import sys

WORK = os.environ["SC_MATRIX_ROOT"]
MATRIX = os.path.join(WORK, "matrix.json")
CONFIG = os.path.join(WORK, "cases-benchmark.json")
RUNS = os.path.join(WORK, "runs")
if len(sys.argv) > 1:
    RUNS = sys.argv[1]
    CONFIG = sys.argv[2] if len(sys.argv) > 2 else CONFIG

REF = {
    "01-plate5": (24803.650459151, "analytic: 50x50x10 block minus pi*2.5^2*10 bore"),
    "02-plate8": (24497.345175426, "analytic: 50x50x10 block minus pi*4^2*10 bore"),
    "03-bracket": (22700.707993412303, "analytic: 60x40x6 base + 60x6x24 upright - 2*pi*3^2*6 holes"),
    "04-enclosure": (24832.0, "analytic: 80x60x30 block minus 76x56x28 pocket"),
    "05-fit": (17523.90805644007, "analytic: 40x40x10 plate - pi*5^2*10 bore + pi*4.95^2*30 shaft"),
    "06-thread": (
        1949.8002205460784,
        "first-principles ISO 68-1 M10x1.5, 20 turns, minus ISO 4753 45 deg tip chamfer with groove truncated by the cone; derived in the breadth pass",
    ),
    "07-cosmetic-thread": (2356.194490192345, "analytic: plain cylinder pi*5^2*30 (cosmetic thread adds no geometry)"),
    "08-loft": (6806.7840827778855, "analytic: frustum (pi*h/3)(R^2+Rr+r^2), R=15, r=5, h=20"),
    "09-assembly": (18356.194490192345, "analytic: 40x40x10 base plus pi*5^2*30 pin"),
    "10-oversize-bore": (2761.8798547334213, "analytic: four corner slivers plus pi*4.95^2*30 shaft"),
}

ENV = {
    "01-plate5": [50.0, 50.0, 10.0],
    "02-plate8": [50.0, 50.0, 10.0],
    "03-bracket": [60.0, 40.0, 30.0],
    "04-enclosure": [80.0, 60.0, 30.0],
    "05-fit": [40.0, 40.0, 30.0],
    "06-thread": [10.0, 10.0, 30.0],
    "07-cosmetic-thread": [10.0, 10.0, 30.0],
    "08-loft": [30.0, 30.0, 20.0],
    "09-assembly": [65.0, 40.0, 40.0],
    "10-oversize-bore": [40.0, 40.0, 30.0],
}

COMPONENTS = {
    "01-plate5": 1,
    "02-plate8": 1,
    "03-bracket": 1,
    "04-enclosure": 1,
    "05-fit": 2,
    "06-thread": 1,
    "07-cosmetic-thread": 1,
    "08-loft": 1,
    "09-assembly": 2,
    "10-oversize-bore": 2,  # intended; the case is expected to fail this gate with 5
}

DIMS = {
    "01-plate5": [
        {"name": "bore_diameter", "kind": "hole_diameter", "nominal_mm": 5.0, "tolerance_mm": 0.05,
         "at_z_mm": 9.9, "near_xy": [25.0, 25.0], "select": "nearest_nominal"}
    ],
    "02-plate8": [
        {"name": "bore_diameter", "kind": "hole_diameter", "nominal_mm": 8.0, "tolerance_mm": 0.05,
         "at_z_mm": 9.9, "near_xy": [25.0, 25.0], "select": "nearest_nominal"}
    ],
    "03-bracket": [
        {"name": "hole_1", "kind": "hole_diameter", "nominal_mm": 6.0, "tolerance_mm": 0.05,
         "at_z_mm": 5.999, "near_xy": [15.0, 20.0]},
        {"name": "hole_2", "kind": "hole_diameter", "nominal_mm": 6.0, "tolerance_mm": 0.05,
         "at_z_mm": 5.999, "near_xy": [45.0, 20.0]},
    ],
    "05-fit": [
        {"name": "bore_diameter", "kind": "hole_diameter", "nominal_mm": 10.0, "tolerance_mm": 0.05,
         "at_z_mm": 9.999, "near_xy": [20.0, 20.0], "select": "nearest_nominal"},
        {"name": "shaft_diameter", "kind": "hole_diameter", "nominal_mm": 9.9, "tolerance_mm": 0.05,
         "at_z_mm": 9.999, "near_xy": [20.0, 20.0], "select": "nearest_nominal"},
    ],
    "07-cosmetic-thread": [
        {"name": "diameter", "kind": "circle_diameter", "nominal_mm": 10.0, "tolerance_mm": 0.05,
         "at_z_mm": 14.999, "applies_to": ["stl"]}
    ],
    "08-loft": [
        {"name": "base_diameter", "kind": "circle_diameter", "nominal_mm": 30.0, "tolerance_mm": 0.05,
         "at_z_mm": 0.001, "applies_to": ["stl"]},
        {"name": "top_diameter", "kind": "circle_diameter", "nominal_mm": 10.0, "tolerance_mm": 0.05,
         "at_z_mm": 19.999, "applies_to": ["stl"]},
    ],
    "09-assembly": [
        {"name": "pin_diameter", "kind": "hole_diameter", "nominal_mm": 10.0, "tolerance_mm": 0.05,
         "at_z_mm": 10.001, "near_xy": [60.0, 20.0], "select": "largest"}
    ],
}


def main() -> None:
    matrix = json.load(open(MATRIX, encoding="utf-8"))
    cases = []
    for entry in matrix["geometry"]:
        case, rep = entry["label"].split("/rep-")
        outdir = os.path.join(RUNS, case, f"rep-{rep}")
        cases.append(
            {
                "id": f"{case}-rep{rep}",
                "stl": os.path.join(outdir, "export.stl").replace("\\", "/"),
                "step": os.path.join(outdir, "export.step").replace("\\", "/"),
                "expected_components": COMPONENTS[case],
                "envelope_mm": ENV[case],
                "dimensions": DIMS.get(case, []),
                "volume_reference": {
                    "value_mm3": REF[case][0],
                    "source": REF[case][1],
                    "relative_tolerance": 0.005,
                    "applies_to": ["stl", "step"],
                },
            }
        )
    config = {"cases": cases}
    with open(CONFIG, "w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2)
        fh.write("\n")
    print(CONFIG, len(cases))


if __name__ == "__main__":
    main()
