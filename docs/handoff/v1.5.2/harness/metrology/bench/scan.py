"""Scan horizontal section planes for a stitched circular loop."""

import json
import os
import subprocess
import sys

ROOT = os.environ["SC_METROLOGY_ROOT"]
stl, step, nominal, near_x, near_y = (
    sys.argv[1],
    sys.argv[2],
    float(sys.argv[3]),
    float(sys.argv[4]),
    float(sys.argv[5]),
)
ZS = [float(z) for z in sys.argv[6:]] or [1.0, 5.0, 8.0, 9.0, 9.5, 9.9, 9.99]
os.makedirs(os.path.join(ROOT, "bench"), exist_ok=True)
config = os.path.join(ROOT, "bench", "scan.json")
outdir = os.path.join(ROOT, "bench", "scan-out")
dims = [
    {
        "name": f"z{z}",
        "kind": "hole_diameter",
        "nominal_mm": nominal,
        "tolerance_mm": 0.05,
        "at_z_mm": z,
        "near_xy": [near_x, near_y],
        "select": "nearest_nominal",
    }
    for z in ZS
]
json.dump(
    {
        "cases": [
            {
                "id": "scan",
                "stl": stl,
                "step": step,
                "expected_components": 1,
                "envelope_mm": [50.0, 50.0, 10.0],
                "dimensions": dims,
                "volume_reference": {
                    "value_mm3": 1.0,
                    "source": "scan",
                    "relative_tolerance": 10.0,
                    "applies_to": ["stl", "step"],
                },
            }
        ]
    },
    open(config, "w", encoding="utf-8"),
    indent=1,
)
env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "harness"))
subprocess.run(
    [sys.executable, "-m", "metrology.cli", "breadth", "--config", config, "--outdir", outdir],
    env=env,
    check=False,
    capture_output=True,
)
result = json.load(open(os.path.join(outdir, "breadth-results.json"), encoding="utf-8"))
for dim in result["cases"][0]["stl"]["dimensions"]:
    section = dim["sections"][0] if dim["sections"] else {}
    selected = section.get("selected") or {}
    print(
        dim["name"], "check", dim["check"], "measured", dim["measured_mm"],
        "bad", section.get("vertices_with_degree_not_two"),
        "fit", selected.get("fit_diameter_mm"),
    )
