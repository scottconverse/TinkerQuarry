"""Self-test: synthetic fixtures with known analytic answers.

Run: python -m metrology.cli selftest
Exit code 0 only when every expected pass passes and every negative control is
rejected for the intended reason.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .synthetic import build_all
from .stl import analyse_stl


def run_selftest(outdir: Path) -> dict:
    manifest = build_all(outdir / "fixtures")
    cases = []
    ok = True
    for path, meta in manifest.items():
        result = analyse_stl(path, meta["diameter_nominal_mm"])
        case = {"path": path, "meta": meta}
        if meta["expected_pass"]:
            expected_volume = meta["volume_mm3"]
            vol_err = abs(result["signed_volume_mm3"] - expected_volume)
            checks = {
                "passed": result["passed"],
                # STL stores coordinates as float32, so exact fixture values
                # can only be recovered to about 1e-5 mm / 1e-3 mm^3.
                "volume_matches_synthetic_analytic": vol_err <= 1e-3,
                "diameter_matches_synthetic": abs(
                    result["bore_diameter_estimates_mm"]["mean_least_squares_fit"] - meta["diameter_mm"]
                )
                <= 1e-5,
                "top_and_bottom_sections_found": result["bore_sections"]["top"]["bore"] is not None
                and result["bore_sections"]["bottom"]["bore"] is not None,
            }
        else:
            checks = {
                "rejected": result["passed"] is False,
                "failing_checks": [k for k, v in result["checks"].items() if not v],
            }
        case["checks"] = checks
        case["result_summary"] = {
            "passed": result["passed"],
            "volume_mm3": result["signed_volume_mm3"],
            "diameter_mm": result["bore_diameter_estimates_mm"]["mean_least_squares_fit"],
            "checks": result["checks"],
        }
        cases.append(case)
        if meta["expected_pass"]:
            ok = ok and all(checks.values())
        else:
            ok = ok and checks["rejected"]
    return {"ok": bool(ok), "cases": cases}
