"""Reopen the STEP export in a reader that is not SolidCraft.

Primary method: OpenCascade via CadQuery/OCP, which gives the actual B-rep
cylindrical face (radius and axis). Fallback method: parse CYLINDRICAL_SURFACE
entity text. The fallback is explicitly weaker and is labelled as such.
"""

from __future__ import annotations

import re

import numpy as np

from .spec import ANALYTIC, BORE_CENTER, ENVELOPE_MM, TOLERANCE
from .stl import sha256_file


def _bbox_from_ocp(shape, optimal: bool = False):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    if optimal:
        # A B-spline face's control hull can sit outside the surface, so the
        # plain box overstates the extent. The optimal box does not.
        BRepBndLib.AddOptimal_s(shape, box, False, False)
    else:
        BRepBndLib.Add_s(shape, box)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    return [xmin, ymin, zmin], [xmax, ymax, zmax]


def measure_with_ocp(path: str, optimal_bbox: bool = False) -> dict:
    import cadquery as cq
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import (
        GeomAbs_BezierSurface,
        GeomAbs_BSplineSurface,
        GeomAbs_Cone,
        GeomAbs_Cylinder,
        GeomAbs_OffsetSurface,
        GeomAbs_OtherSurface,
        GeomAbs_Plane,
        GeomAbs_Sphere,
        GeomAbs_SurfaceOfExtrusion,
        GeomAbs_SurfaceOfRevolution,
        GeomAbs_Torus,
    )
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    wp = cq.importers.importStep(path)
    shape = wp.val().wrapped

    solids = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        solids.append(TopoDS.Solid_s(exp.Current()))
        exp.Next()

    faces = []
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        faces.append(TopoDS.Face_s(exp.Current()))
        exp.Next()

    cylinders = []
    surface_type_counts = {}
    type_names = {
        GeomAbs_Plane: "plane",
        GeomAbs_Cylinder: "cylinder",
        GeomAbs_Cone: "cone",
        GeomAbs_Sphere: "sphere",
        GeomAbs_Torus: "torus",
        GeomAbs_BezierSurface: "bezier",
        GeomAbs_BSplineSurface: "bspline",
        GeomAbs_SurfaceOfRevolution: "revolution",
        GeomAbs_SurfaceOfExtrusion: "extrusion",
        GeomAbs_OffsetSurface: "offset",
        GeomAbs_OtherSurface: "other",
    }
    for face in faces:
        surf = BRepAdaptor_Surface(face)
        st = surf.GetType()
        name = type_names.get(st, f"type_{int(st)}")
        surface_type_counts[name] = surface_type_counts.get(name, 0) + 1
        if st != GeomAbs_Cylinder:
            continue
        cyl = surf.Cylinder()
        axis = cyl.Axis()
        loc = axis.Location()
        direction = axis.Direction()
        cylinders.append(
            {
                "radius_mm": float(cyl.Radius()),
                "diameter_mm": 2.0 * float(cyl.Radius()),
                "axis_location": [float(loc.X()), float(loc.Y()), float(loc.Z())],
                "axis_direction": [float(direction.X()), float(direction.Y()), float(direction.Z())],
            }
        )

    props = GProp_GProps()
    # OnlyClosed=True integrates the shell once and ignores open faces. With
    # the default (False) OCP is biased on solids whose trims are B-spline
    # curves or surfaces: the loft reads 6812.129 instead of 6806.784 and the
    # modeled thread 1950.208 instead of 1949.800.
    BRepGProp.VolumeProperties_s(shape, props, 1e-7, True)
    volume = float(props.Mass())
    bmin, bmax = _bbox_from_ocp(shape, optimal=optimal_bbox)
    extent = [b - a for a, b in zip(bmin, bmax)]

    import OCP
    import cadquery

    result = {
        "reader": "cadquery/OCP",
        "cadquery_version": getattr(cadquery, "__version__", "unknown"),
        "ocp_version": getattr(OCP, "__version__", "unknown"),
        "solid_count": len(solids),
        "face_count": len(faces),
        "face_surface_types": surface_type_counts,
        "cylindrical_faces": cylinders,
        "cylindrical_face_count": len(cylinders),
        "brep_volume_mm3": volume,
        "bounding_box": {
            "min": bmin,
            "max": bmax,
            "extent": extent,
            "method": "optimal" if optimal_bbox else "control_hull",
        },
        "limitations": [],
    }
    if optimal_bbox:
        cmin, cmax = _bbox_from_ocp(shape, optimal=False)
        result["bounding_box_control_hull"] = {
            "min": cmin,
            "max": cmax,
            "extent": [b - a for a, b in zip(cmin, cmax)],
            "note": "BRepBndLib.Add_s; B-spline control hulls can overstate this.",
        }
    return result


def _resolve_point(text: str, ref: str):
    m = re.search(rf"#{ref}\s*=\s*CARTESIAN_POINT\s*\([^,]*,\s*\(([^)]*)\)", text, re.S)
    if not m:
        return None
    return [float(x) for x in m.group(1).split(",")]


def _resolve_direction(text: str, ref: str):
    m = re.search(rf"#{ref}\s*=\s*DIRECTION\s*\([^,]*,\s*\(([^)]*)\)", text, re.S)
    if not m:
        return None
    return [float(x) for x in m.group(1).split(",")]


def measure_by_step_text(path: str) -> dict:
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    cylinders = []
    for m in re.finditer(
        r"#\d+\s*=\s*CYLINDRICAL_SURFACE\s*\(\s*'[^']*'\s*,\s*#(\d+)\s*,\s*([0-9eE+\-.]+)\s*\)",
        text,
    ):
        placement, radius = m.group(1), float(m.group(2))
        loc, direction = None, None
        pm = re.search(
            rf"#{placement}\s*=\s*AXIS2_PLACEMENT_3D\s*\(\s*'[^']*'\s*,\s*#(\d+)\s*,\s*#(\d+)\s*,\s*#(\d+)\s*\)",
            text,
        )
        if pm:
            loc = _resolve_point(text, pm.group(1))
            direction = _resolve_direction(text, pm.group(2))
        cylinders.append(
            {
                "radius_mm": radius,
                "diameter_mm": 2.0 * radius,
                "axis_location": loc,
                "axis_direction": direction,
            }
        )

    solid_breps = len(re.findall(r"=\s*MANIFOLD_SOLID_BREP\s*\(", text))
    breps_with_voids = len(re.findall(r"=\s*BREP_WITH_VOIDS\s*\(", text))
    faces = len(re.findall(r"=\s*ADVANCED_FACE\s*\(", text))
    return {
        "reader": "STEP text parse (CYLINDRICAL_SURFACE / AXIS2_PLACEMENT_3D)",
        "solid_count": solid_breps + breps_with_voids,
        "solid_brep_count": solid_breps,
        "brep_with_voids_count": breps_with_voids,
        "face_count": faces,
        "cylindrical_faces": cylinders,
        "cylindrical_face_count": len(cylinders),
        "brep_volume_mm3": None,
        "bounding_box": None,
        "limitations": [
            "Text parse is not a B-rep evaluation: it reads the declared "
            "CYLINDRICAL_SURFACE radius and axis placement without validating "
            "topology, trims or the resulting solid.",
            "No independent volume or bounding box from the STEP is available "
            "in this mode.",
        ],
    }


def _evaluate(measurement: dict, diameter_mm: float) -> dict:
    ana = ANALYTIC[diameter_mm]
    nominal_r = ana["diameter_mm"] / 2.0
    checks = {}
    cylinders = measurement["cylindrical_faces"]

    matches = []
    for cyl in cylinders:
        loc = cyl["axis_location"]
        direction = cyl["axis_direction"]
        matches.append(
            {
                "radius_within_tolerance": abs(cyl["radius_mm"] - nominal_r)
                <= TOLERANCE["diameter_mm"] / 2.0,
                "axis_is_vertical": bool(
                    direction is not None
                    and abs(abs(direction[2]) - 1.0) <= 1e-6
                    and abs(direction[0]) <= 1e-6
                    and abs(direction[1]) <= 1e-6
                ),
                "axis_centered_at_25_25": bool(
                    loc is not None
                    and abs(loc[0] - BORE_CENTER[0]) <= TOLERANCE["bore_center_mm"]
                    and abs(loc[1] - BORE_CENTER[1]) <= TOLERANCE["bore_center_mm"]
                ),
            }
        )
    # A through-bore can be exported as one cylindrical face or as several
    # faces on the same axis. Every cylindrical face must be the bore; extra
    # cylindrical faces elsewhere are a failure, not ignored.
    checks["cylindrical_face_present"] = len(cylinders) >= 1
    checks["all_cylindrical_faces_match_bore"] = bool(cylinders) and all(
        all(m.values()) for m in matches
    )
    measurement["cylindrical_face_match"] = matches
    measurement["matching_cylindrical_face_count"] = sum(
        1 for m in matches if all(m.values())
    )

    checks["exactly_one_solid"] = measurement["solid_count"] == 1

    bbox = measurement["bounding_box"]
    if bbox is not None:
        checks["envelope_within_tolerance"] = bool(
            np.all(np.abs(np.array(bbox["extent"]) - np.array(ENVELOPE_MM)) <= TOLERANCE["envelope_mm"])
        )
    else:
        checks["envelope_within_tolerance"] = None

    volume = measurement["brep_volume_mm3"]
    if volume is not None:
        rel = (volume - ana["volume_mm3"]) / ana["volume_mm3"]
        measurement["volume_error_mm3"] = volume - ana["volume_mm3"]
        measurement["volume_error_relative"] = rel
        checks["volume_within_tolerance"] = abs(rel) <= TOLERANCE["volume_relative"]
    else:
        checks["volume_within_tolerance"] = None

    measurement["checks"] = checks
    # A None check (not established) never counts as a pass.
    measurement["passed"] = all(v is True for v in checks.values()) and None not in checks.values()
    measurement["not_established"] = [k for k, v in checks.items() if v is None]
    return measurement


def measure_step(path: str, diameter_mm: float, prefer_ocp: bool = True) -> dict:
    base = {
        "path": path,
        "sha256": sha256_file(path),
        "diameter_nominal_mm": diameter_mm,
        "analytic_volume_mm3": ANALYTIC[diameter_mm]["volume_mm3"],
    }
    header = open(path, "r", encoding="utf-8", errors="replace").read(4096)
    base["header_file_name"] = next(
        (ln.strip() for ln in header.splitlines() if "FILE_NAME" in ln), None
    )
    base["header_schema"] = next(
        (ln.strip() for ln in header.splitlines() if "FILE_SCHEMA" in ln), None
    )

    method = None
    if prefer_ocp:
        try:
            method = measure_with_ocp(path)
        except Exception as exc:  # noqa: BLE001 - recorded, not hidden
            base["ocp_error"] = f"{type(exc).__name__}: {exc}"
    if method is None:
        method = measure_by_step_text(path)
    base.update(method)
    return _evaluate(base, diameter_mm)
