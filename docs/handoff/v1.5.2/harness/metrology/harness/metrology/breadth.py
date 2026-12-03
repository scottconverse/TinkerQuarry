"""Breadth verification for cases with no closed-form analytic reference.

A breadth case declares what it wants checked:

    expected_components  number of connected bodies the artifact should have
    envelope_mm          declared overall size
    dimensions           named dimensions, each with a nominal value
    volume_reference     {value_mm3, source, relative_tolerance, applies_to}

Every declared check is measured from the artifact. A check whose reference is
missing, ambiguous, or not measurable with the available method is reported as
not established (`None`) and never counts as a pass. A case can therefore end
PASS, FAIL, or INCOMPLETE, and only PASS means every declared check held.

Tolerances: the assignment states a 0.5% volume tolerance and a 0.05 mm
diameter tolerance for the plate. Breadth cases may declare their own; where
they do not, the harness default is recorded as a harness choice, not as a
producer or assignment tolerance.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .env import environment, harness_hashes
from .spec import TOLERANCE
from .step import measure_by_step_text, measure_with_ocp
from .stl import (
    _assemble_loops,
    _components,
    _edge_report,
    _kasa_circle,
    _min_distance_to_polygon,
    _plane_segments,
    _polygon_area,
    _triangle_areas,
    load_stl,
    sha256_file,
    signed_volume,
    weld_vertices,
)

HARNESS_VERSION = "1.2.1"

DEFAULT_ENVELOPE_TOL_MM = 0.05  # harness choice; the breadth task states no number
DEFAULT_DIMENSION_TOL_MM = 0.05  # harness choice, carried over from the plate
DEFAULT_VOLUME_TOL_REL = 0.005  # assignment tolerance for the plate
DEFAULT_MAX_RADIUS_MM = 25.0  # harness choice: largest loop treated as a hole
DEFAULT_MATCH_RADIUS_MM = 2.0  # harness choice: how near a STEP cylinder must be


def _verdict(checks: dict) -> str:
    if any(v is False for v in checks.values()):
        return "FAIL"
    if any(v is None for v in checks.values()):
        return "INCOMPLETE"
    return "PASS"


def _normalise(case: dict) -> dict:
    spec = dict(case)
    spec["dimensions"] = list(case.get("dimensions") or [])
    spec["volume_reference"] = case.get("volume_reference")
    spec["envelope_tolerance_mm"] = float(
        case.get("envelope_tolerance_mm", DEFAULT_ENVELOPE_TOL_MM)
    )
    spec["envelope_tolerance_source"] = (
        "case" if "envelope_tolerance_mm" in case else "harness_default"
    )
    spec["require_step"] = bool(case.get("require_step", False))
    return spec


def _applies(reference: dict | None, artifact: str) -> bool:
    if not reference:
        return False
    targets = reference.get("applies_to") or ["stl", "step"]
    if isinstance(targets, str):
        targets = [targets]
    return artifact in targets


def _section_loops(tris: np.ndarray, z: float):
    segments = _plane_segments(tris, z)
    loops, bad_degree = _assemble_loops(segments, TOLERANCE["weld_mm"])
    out = []
    for loop in loops:
        cx, cy, r_fit = _kasa_circle(loop)
        radii = np.linalg.norm(loop[:, :2] - np.array([cx, cy]), axis=1)
        area = _polygon_area(loop)
        out.append(
            {
                "point_count": int(loop.shape[0]),
                "center_xy": [float(cx), float(cy)],
                "fit_diameter_mm": 2.0 * float(r_fit),
                "area_equivalent_diameter_mm": 2.0 * math.sqrt(area / math.pi),
                "inscribed_diameter_mm": 2.0
                * _min_distance_to_polygon(np.array([cx, cy]), loop[:, :2]),
                "vertex_diameter_mm": {
                    "min": float((2 * radii).min()),
                    "max": float((2 * radii).max()),
                },
            }
        )
    return out, bad_degree


def _pick_hole(loops: list[dict], spec: dict, nominal: float | None = None):
    """Choose the loop a named hole refers to. Returns (loop, reason, ambiguous)."""
    max_radius = float(spec.get("max_radius_mm", DEFAULT_MAX_RADIUS_MM))
    candidates = [lp for lp in loops if lp["fit_diameter_mm"] / 2.0 <= max_radius]
    if not candidates:
        return None, f"no closed loop with radius <= {max_radius} mm", False
    select = spec.get("select", "smallest")
    near = spec.get("near_xy")
    if near is not None:
        match_r = float(spec.get("match_radius_mm", 1.0))
        pool = [
            lp
            for lp in candidates
            if math.hypot(lp["center_xy"][0] - near[0], lp["center_xy"][1] - near[1])
            <= match_r
        ]
        if not pool:
            return None, f"no loop within {match_r} mm of {near}", False
        if select == "nearest_nominal":
            if nominal is None:
                return None, "nearest_nominal needs a nominal diameter", False
            pool.sort(key=lambda lp: abs(lp["fit_diameter_mm"] - float(nominal)))
            return pool[0], None, False
        pool.sort(key=lambda lp: lp["fit_diameter_mm"])
        chosen = pool[0] if select == "smallest" else pool[-1]
        return chosen, None, False
    candidates.sort(key=lambda lp: lp["fit_diameter_mm"])
    if len(candidates) > 1 and candidates[1]["fit_diameter_mm"] <= 1.5 * candidates[0]["fit_diameter_mm"]:
        return None, f"{len(candidates)} similar loops and no near_xy to disambiguate", True
    chosen = candidates[0] if select == "smallest" else candidates[-1]
    return chosen, None, False


def _dim_applies(dim: dict, artifact: str) -> bool:
    targets = dim.get("applies_to")
    if targets is None:
        return True
    if isinstance(targets, str):
        targets = [targets]
    return artifact in targets


def _measure_stl_dimension(tris: np.ndarray, bbox_min, bbox_max, spec: dict) -> dict:
    kind = spec.get("kind")
    name = spec.get("name", kind or "unnamed")
    nominal = spec.get("nominal_mm")
    tolerance = float(spec.get("tolerance_mm", DEFAULT_DIMENSION_TOL_MM))
    entry = {
        "name": name,
        "kind": kind,
        "nominal_mm": nominal,
        "tolerance_mm": tolerance,
        "tolerance_source": "case" if "tolerance_mm" in spec else "harness_default",
        "measured_mm": None,
        "check": None,
        "reason": None,
        "sections": [],
    }
    if nominal is None:
        entry["reason"] = "no nominal value declared"
        return entry

    if kind == "extent":
        axis = spec.get("axis")
        if axis not in ("x", "y", "z"):
            entry["reason"] = "extent dimension needs axis x, y or z"
            return entry
        idx = "xyz".index(axis)
        measured = float(bbox_max[idx] - bbox_min[idx])
        entry["measured_mm"] = measured
        entry["check"] = bool(abs(measured - float(nominal)) <= tolerance)
        entry["reason"] = None if entry["check"] else "measured extent outside tolerance"
        return entry

    if kind not in ("hole_diameter", "circle_diameter"):
        entry["reason"] = f"unsupported STL dimension kind: {kind}"
        return entry

    inset = TOLERANCE["section_inset_mm"]
    if spec.get("at_z_mm") is not None:
        planes = [(float(spec["at_z_mm"]), "at_z")]
    else:
        planes = [
            (float(bbox_min[2]) + inset, "bottom"),
            (float(bbox_max[2]) - inset, "top"),
        ]

    selected = []
    for z, label in planes:
        loops, bad_degree = _section_loops(tris, z)
        chosen, reason, ambiguous = _pick_hole(loops, spec, nominal)
        entry["sections"].append(
            {
                "label": label,
                "plane_z_mm": z,
                "loop_count": len(loops),
                "vertices_with_degree_not_two": bad_degree,
                "selected": chosen,
                "reason": reason,
            }
        )
        if bad_degree:
            entry["reason"] = (
                f"section at z={z:.4f} mm produced {bad_degree} loop vertices with "
                "degree != 2; the tessellation is not stitched at that height, so "
                "no diameter is claimed"
            )
            entry["check"] = None
            return entry
        if chosen is None:
            entry["reason"] = reason
            entry["check"] = False
            return entry
        selected.append(chosen)

    measured = float(np.mean([s["fit_diameter_mm"] for s in selected]))
    worst = max(
        max(abs(s["vertex_diameter_mm"]["min"] - nominal), abs(s["vertex_diameter_mm"]["max"] - nominal))
        for s in selected
    )
    entry["measured_mm"] = measured
    entry["worst_vertex_deviation_mm"] = float(worst)
    entry["tessellation_band_mm"] = {
        "inscribed_min": float(min(s["inscribed_diameter_mm"] for s in selected)),
        "circumscribed_max": float(
            max(s["vertex_diameter_mm"]["max"] for s in selected)
        ),
    }
    entry["check"] = bool(abs(measured - float(nominal)) <= tolerance)
    entry["reason"] = None if entry["check"] else "fitted hole diameter outside tolerance"
    return entry


def measure_stl_breadth(path: str, spec: dict) -> dict:
    tris, loader = load_stl(path)
    verts, faces = weld_vertices(tris, TOLERANCE["weld_mm"])
    bbox_min = tris.reshape(-1, 3).min(axis=0)
    bbox_max = tris.reshape(-1, 3).max(axis=0)
    extent = bbox_max - bbox_min
    edges = _edge_report(faces, verts.shape[0])
    volume = signed_volume(tris)
    components = _components(faces, verts.shape[0])

    checks = {
        "closed_surface": edges["boundary_edge_count"] == 0,
        "every_edge_exactly_twice": edges["edges_not_appearing_exactly_twice"] == 0,
        "consistent_outward_orientation": edges["consistent_orientation"] and volume > 0,
        "no_degenerate_triangles": int(np.count_nonzero(_triangle_areas(tris) <= 0.0)) == 0,
    }

    expected_components = spec.get("expected_components")
    if expected_components is None:
        checks["component_count_matches"] = None
    else:
        checks["component_count_matches"] = int(components) == int(expected_components)

    envelope = spec.get("envelope_mm")
    envelope_entry = None
    if envelope is None:
        checks["envelope_within_tolerance"] = None
    else:
        deviation = extent - np.array(envelope, dtype=float)
        envelope_entry = {
            "declared_mm": [float(v) for v in envelope],
            "measured_mm": [float(v) for v in extent],
            "deviation_mm": [float(v) for v in deviation],
            "tolerance_mm": spec["envelope_tolerance_mm"],
            "tolerance_source": spec["envelope_tolerance_source"],
        }
        checks["envelope_within_tolerance"] = bool(
            np.all(np.abs(deviation) <= spec["envelope_tolerance_mm"])
        )

    dimensions = []
    for dim in spec["dimensions"]:
        if not _dim_applies(dim, "stl"):
            dimensions.append(
                {
                    "name": dim.get("name"),
                    "skipped": True,
                    "reason": "dimension declared for another artifact",
                }
            )
            continue
        entry = _measure_stl_dimension(tris, bbox_min, bbox_max, dim)
        key = f"dimension:{entry['name']}"
        checks[key] = entry["check"]
        dimensions.append(entry)

    reference = spec["volume_reference"]
    volume_entry = None
    if not _applies(reference, "stl"):
        checks["volume_within_tolerance"] = None
    else:
        rel_tol = float(reference.get("relative_tolerance", DEFAULT_VOLUME_TOL_REL))
        rel = (volume - float(reference["value_mm3"])) / float(reference["value_mm3"])
        volume_entry = {
            "measured_mm3": float(volume),
            "reference_mm3": float(reference["value_mm3"]),
            "reference_source": reference.get("source", "unspecified"),
            "relative_error": float(rel),
            "tolerance_relative": rel_tol,
            "tolerance_source": "case"
            if "relative_tolerance" in reference
            else "harness_default",
        }
        checks["volume_within_tolerance"] = bool(abs(rel) <= rel_tol)

    not_established = [k for k, v in checks.items() if v is None]
    return {
        "path": path,
        "sha256": sha256_file(path),
        "loader": loader,
        "triangles": int(tris.shape[0]),
        "vertices_welded": int(verts.shape[0]),
        "weld_tolerance_mm": TOLERANCE["weld_mm"],
        "topology": edges,
        "components": int(components),
        "expected_components": expected_components,
        "bounding_box": {
            "min": bbox_min.tolist(),
            "max": bbox_max.tolist(),
            "extent": extent.tolist(),
        },
        "surface_area_mm2": float(_triangle_areas(tris).sum()),
        "signed_volume_mm3": float(volume),
        "envelope": envelope_entry,
        "dimensions": dimensions,
        "volume": volume_entry,
        "checks": checks,
        "not_established": not_established,
        "verdict": _verdict(checks),
    }


def _measure_step_dimension(measurement: dict, spec: dict) -> dict:
    kind = spec.get("kind")
    name = spec.get("name", kind or "unnamed")
    nominal = spec.get("nominal_mm")
    tolerance = float(spec.get("tolerance_mm", DEFAULT_DIMENSION_TOL_MM))
    entry = {
        "name": name,
        "kind": kind,
        "nominal_mm": nominal,
        "tolerance_mm": tolerance,
        "tolerance_source": "case" if "tolerance_mm" in spec else "harness_default",
        "measured_mm": None,
        "check": None,
        "reason": None,
    }
    if nominal is None:
        entry["reason"] = "no nominal value declared"
        return entry
    if kind not in ("cylinder_diameter", "hole_diameter", "circle_diameter"):
        entry["reason"] = f"unsupported STEP dimension kind: {kind}"
        return entry

    cylinders = measurement.get("cylindrical_faces") or []
    if not cylinders:
        entry["reason"] = "no cylindrical face in the STEP"
        entry["check"] = False
        return entry
    near = spec.get("near_xy")
    select = spec.get("select", "smallest")
    chosen = None
    if near is not None:
        match_r = float(spec.get("match_radius_mm", DEFAULT_MATCH_RADIUS_MM))
        pool = [
            c
            for c in cylinders
            if c.get("axis_location") is not None
            and math.hypot(c["axis_location"][0] - near[0], c["axis_location"][1] - near[1])
            <= match_r
        ]
        if not pool:
            entry["reason"] = f"no cylindrical face within {match_r} mm of {near}"
            entry["check"] = False
            return entry
        if select == "nearest_nominal":
            if nominal is None:
                entry["reason"] = "nearest_nominal needs a nominal diameter"
                return entry
            pool.sort(key=lambda c: abs(2.0 * float(c["radius_mm"]) - float(nominal)))
            chosen = pool[0]
        else:
            pool.sort(key=lambda c: 2.0 * float(c["radius_mm"]))
            chosen = pool[0] if select == "smallest" else pool[-1]
    elif len(cylinders) == 1:
        chosen = cylinders[0]
    else:
        entry["reason"] = f"{len(cylinders)} cylindrical faces; declare near_xy"
        return entry

    if chosen is None:
        entry["reason"] = "no cylindrical face near the declared location"
        entry["check"] = False
        return entry

    measured = 2.0 * float(chosen["radius_mm"])
    entry["measured_mm"] = measured
    entry["axis_location"] = chosen.get("axis_location")
    entry["check"] = bool(abs(measured - float(nominal)) <= tolerance)
    entry["reason"] = None if entry["check"] else "measured cylinder diameter outside tolerance"
    return entry


def measure_step_breadth(path: str, spec: dict) -> dict:
    base = {"path": path, "sha256": sha256_file(path)}
    try:
        measurement = measure_with_ocp(path, optimal_bbox=True)
    except Exception as exc:  # noqa: BLE001 - recorded, not hidden
        measurement = measure_by_step_text(path)
        measurement["fallback_reason"] = f"{type(exc).__name__}: {exc}"
    base.update(measurement)

    checks = {}
    expected_components = spec.get("expected_components")
    if expected_components is None:
        checks["component_count_matches"] = None
    else:
        checks["component_count_matches"] = int(measurement["solid_count"]) == int(
            expected_components
        )

    envelope = spec.get("envelope_mm")
    bbox = measurement.get("bounding_box")
    envelope_entry = None
    if envelope is None:
        checks["envelope_within_tolerance"] = None
    elif bbox is None:
        checks["envelope_within_tolerance"] = None
    else:
        extent = np.array(bbox["extent"], dtype=float)
        deviation = extent - np.array(envelope, dtype=float)
        envelope_entry = {
            "declared_mm": [float(v) for v in envelope],
            "measured_mm": [float(v) for v in extent],
            "deviation_mm": [float(v) for v in deviation],
            "tolerance_mm": spec["envelope_tolerance_mm"],
            "tolerance_source": spec["envelope_tolerance_source"],
        }
        checks["envelope_within_tolerance"] = bool(
            np.all(np.abs(deviation) <= spec["envelope_tolerance_mm"])
        )

    reference = spec["volume_reference"]
    volume_entry = None
    if not _applies(reference, "step") or measurement.get("brep_volume_mm3") is None:
        checks["volume_within_tolerance"] = None
    else:
        rel_tol = float(reference.get("relative_tolerance", DEFAULT_VOLUME_TOL_REL))
        volume = float(measurement["brep_volume_mm3"])
        rel = (volume - float(reference["value_mm3"])) / float(reference["value_mm3"])
        volume_entry = {
            "measured_mm3": volume,
            "reference_mm3": float(reference["value_mm3"]),
            "reference_source": reference.get("source", "unspecified"),
            "relative_error": float(rel),
            "tolerance_relative": rel_tol,
            "tolerance_source": "case"
            if "relative_tolerance" in reference
            else "harness_default",
        }
        checks["volume_within_tolerance"] = bool(abs(rel) <= rel_tol)

    dimensions = []
    for dim in spec["dimensions"]:
        if not _dim_applies(dim, "step"):
            dimensions.append(
                {
                    "name": dim.get("name"),
                    "skipped": True,
                    "reason": "dimension declared for another artifact",
                }
            )
            continue
        entry = _measure_step_dimension(measurement, dim)
        checks[f"dimension:{entry['name']}"] = entry["check"]
        dimensions.append(entry)

    base.update(
        {
            "envelope": envelope_entry,
            "dimensions": dimensions,
            "volume": volume_entry,
            "checks": checks,
            "not_established": [k for k, v in checks.items() if v is None],
            "verdict": _verdict(checks),
        }
    )
    return base


def measure_case(case: dict) -> dict:
    spec = _normalise(case)
    cid = case["id"]
    result = {
        "id": cid,
        "spec": {
            "expected_components": spec.get("expected_components"),
            "envelope_mm": spec.get("envelope_mm"),
            "envelope_tolerance_mm": spec["envelope_tolerance_mm"],
            "envelope_tolerance_source": spec["envelope_tolerance_source"],
            "dimensions": spec["dimensions"],
            "volume_reference": spec["volume_reference"],
            "require_step": spec["require_step"],
        },
        "artifacts": {},
        "stl": None,
        "step": None,
    }
    reasons = []

    stl_path = case.get("stl")
    if stl_path:
        result["artifacts"]["stl"] = stl_path
        result["stl"] = measure_stl_breadth(stl_path, spec)
        for check, ok in result["stl"]["checks"].items():
            if ok is False:
                reasons.append(f"STL check failed: {check}")
            elif ok is None:
                reasons.append(f"STL check not established: {check}")
    else:
        reasons.append("STL artifact not supplied")

    step_path = case.get("step")
    if step_path:
        result["artifacts"]["step"] = step_path
        result["step"] = measure_step_breadth(step_path, spec)
        for check, ok in result["step"]["checks"].items():
            if ok is False:
                reasons.append(f"STEP check failed: {check}")
            elif ok is None:
                reasons.append(f"STEP check not established: {check}")
    else:
        result["step"] = {"verdict": "NOT SUPPLIED", "checks": {}, "not_established": []}
        if spec["require_step"]:
            reasons.append("STEP artifact not supplied but required")

    stl_v = result["stl"]["verdict"] if result["stl"] else "NOT MEASURED"
    step_v = result["step"]["verdict"]
    if stl_v == "FAIL" or step_v == "FAIL":
        overall = "FAIL"
    elif stl_v in ("INCOMPLETE", "NOT MEASURED") or step_v == "INCOMPLETE":
        overall = "INCOMPLETE"
    elif step_v == "NOT SUPPLIED" and spec["require_step"]:
        overall = "INCOMPLETE"
    else:
        overall = "PASS"
    result["verdict"] = {
        "stl": stl_v,
        "step": step_v,
        "overall": overall,
        "reasons": reasons,
    }
    return result


def run_breadth(config_path: str, outdir: str) -> dict:
    cfg = json.loads(Path(config_path).read_text())
    root = Path(__file__).resolve().parent.parent
    results = {
        "harness": {
            "version": HARNESS_VERSION,
            "root": str(root),
            "file_sha256": harness_hashes(root),
        },
        "environment": environment(),
        "tolerances": {
            "harness_default_envelope_mm": DEFAULT_ENVELOPE_TOL_MM,
            "harness_default_dimension_mm": DEFAULT_DIMENSION_TOL_MM,
            "harness_default_volume_relative": DEFAULT_VOLUME_TOL_REL,
            "note": (
                "A tolerance is a harness default only when the case does not "
                "declare one; per-check output records which was used."
            ),
        },
        "cases": [],
        "not_performed": cfg.get("not_performed", []),
    }
    outdir_p = Path(outdir)
    outdir_p.mkdir(parents=True, exist_ok=True)
    for case in cfg["cases"]:
        results["cases"].append(measure_case(case))
    (outdir_p / "breadth-results.json").write_text(json.dumps(results, indent=2))
    return results
