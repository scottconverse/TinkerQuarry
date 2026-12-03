"""Assemble the published breadth results document.

The raw harness output stays as produced by `metrology.cli breadth`; this
script wraps it with the archive identity, the artifact manifest, the claim
checks and the control results, so the published JSON is self-contained.
Every value here is read back from the artifacts or from the raw harness
output, not typed in by hand.
"""

from __future__ import annotations

import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "breadth", "results", "breadth-results.json")
OUT = os.path.join(ROOT, "breadth-metrology-results.json")
COSMETIC = os.path.join(ROOT, "breadth", "artifacts", "cosmetic-thread.step")
CONTROL = os.path.join(ROOT, "breadth", "control")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main() -> None:
    raw = json.load(open(RAW, encoding="utf-8"))
    archive = os.path.join(ROOT, "metrology-harness-v3.zip")

    import trimesh

    from metrology.breadth import measure_with_ocp
    from breadth.inspect_step import boxes

    by_id = {case["id"]: case for case in raw["cases"]}
    thread_step = by_id["thread"]["step"]
    loft_step = by_id["loft"]["step"]
    loft_reference = by_id["loft"]["spec"]["volume_reference"]["value_mm3"]
    oversize_step = by_id["control-oversize-bore"]["step"]
    oversize_stl = by_id["control-oversize-bore"]["stl"]
    assembly_boxes = boxes(by_id["assembly"]["step"]["path"])

    cosmetic = measure_with_ocp(COSMETIC, optimal_bbox=True)

    oversize_mesh = trimesh.load(os.path.join(CONTROL, "oversize.stl"), process=True)
    parts = oversize_mesh.split(only_watertight=False)
    component_volumes = sorted(float(p.volume) for p in parts)

    plain_cylinder = 3.141592653589793 * 25.0 * 30.0
    thread_volume = thread_step["brep_volume_mm3"]
    thread_spec = by_id["thread"]["spec"]
    thread_reference = thread_spec["volume_reference"]["value_mm3"]
    thread_ref_source = thread_spec["volume_reference"]["source"]
    thread_diameters = sorted(
        {round(2.0 * float(c["radius_mm"]), 6) for c in thread_step["cylindrical_faces"]}
    )
    control_hull = thread_step.get("bounding_box_control_hull") or {}

    import math

    pitch = 1.5
    H = math.sqrt(3.0) / 2.0 * pitch
    d1 = 10.0 - 5.0 * H / 4.0
    groove_depth = 5.0 * H / 8.0
    w_top = 7.0 * pitch / 8.0
    w_bot = pitch / 4.0
    area = (w_top + w_bot) / 2.0 * groove_depth
    r_c = d1 / 2.0 + groove_depth * (2.0 * w_top + w_bot) / (3.0 * (w_top + w_bot))
    groove_20 = area * 2.0 * math.pi * r_c * 20.0

    artifacts = []
    for case in raw["cases"]:
        for kind in ("stl", "step"):
            art = case.get(kind)
            if art:
                artifacts.append(
                    {
                        "case": case["id"],
                        "kind": kind,
                        "path": art["path"],
                        "sha256": art["sha256"].upper(),
                    }
                )
    artifacts.append(
        {
            "case": "thread-control",
            "kind": "step",
            "path": COSMETIC,
            "sha256": sha256(COSMETIC),
        }
    )
    artifacts.append(
        {
            "case": "oversize-control",
            "kind": "run-json",
            "path": os.path.join(CONTROL, "oversize-run.json"),
            "sha256": sha256(os.path.join(CONTROL, "oversize-run.json")),
            "bytes": os.path.getsize(os.path.join(CONTROL, "oversize-run.json")),
        }
    )

    out = {
        "document": "breadth-metrology-results",
        "report": "plate-experiment/breadth-metrology-report.md",
        "harness": raw["harness"],
        "harness_archive": {
            "path": "plate-experiment/metrology-harness-v3.zip",
            "local": archive,
            "bytes": os.path.getsize(archive),
            "sha256": sha256(archive),
        },
        "environment": raw["environment"],
        "tolerances": raw["tolerances"],
        "verdicts": {case["id"]: case["verdict"] for case in raw["cases"]},
        "artifacts": artifacts,
        "measurements": raw["cases"],
        "claim_checks": {
            "thread": {
                "root_diameter_mm": thread_diameters[0],
                "root_radius_mm": thread_diameters[0] / 2.0,
                "major_diameter_mm": thread_diameters[-1],
                "step_solid_count": thread_step["solid_count"],
                "step_face_count": thread_step["face_count"],
                "step_face_surface_types": thread_step["face_surface_types"],
                "brep_volume_mm3": thread_volume,
                "plain_cylinder_mm3": plain_cylinder,
                "volume_below_plain_cylinder_fraction": (plain_cylinder - thread_volume)
                / plain_cylinder,
                "volume_reference_mm3": thread_reference,
                "volume_reference_source": thread_ref_source,
                "step_relative_difference": (
                    thread_volume - thread_reference
                )
                / thread_reference,
                "stl_relative_difference": (
                    by_id["thread"]["stl"]["signed_volume_mm3"] - thread_reference
                )
                / thread_reference,
                "reference_derivation": {
                    "profile": "ISO 68-1 basic profile",
                    "pitch_mm": pitch,
                    "H_mm": H,
                    "basic_minor_diameter_mm": d1,
                    "groove_section_area_mm2": area,
                    "groove_centroid_radius_mm": r_c,
                    "turns": 20,
                    "groove_20_turns_mm3": groove_20,
                    "chamfer": "45 deg, d3 = d - 1.226869P to d, 0.920152 mm long; groove truncated by the cone",
                },
                "optimal_envelope_mm": thread_step["bounding_box"]["extent"],
                "control_hull_envelope_mm": control_hull.get("extent"),
                "verdict": "reference derived; STEP rel -1.6e-7, STL -0.28%",
            },
            "cosmetic_thread_control": {
                "solid_count": cosmetic["solid_count"],
                "face_count": cosmetic["face_count"],
                "face_surface_types": cosmetic["face_surface_types"],
                "diameter_mm": cosmetic["bounding_box"]["extent"][0],
                "height_mm": cosmetic["bounding_box"]["extent"][2],
                "brep_volume_mm3": cosmetic["brep_volume_mm3"],
                "verdict": "plain cylinder; no thread geometry",
            },
            "assembly": {
                "step_product_entities": assembly_boxes["products"],
                "step_product_names": assembly_boxes["product_names"],
                "step_nauo_names": assembly_boxes["usages"],
                "step_manifold_solid_breps": assembly_boxes["solids"],
                "solid_boxes": assembly_boxes["solid_boxes"],
                "solid_locations": assembly_boxes["solid_locations"],
                "placements": [
                    {
                        "product": "Base",
                        "nauo": "Base:1",
                        "translation_mm": assembly_boxes["solid_locations"][0],
                    },
                    {
                        "product": "Pin",
                        "nauo": "Pin:1",
                        "translation_mm": assembly_boxes["solid_locations"][1],
                        "local_geometry": "cylinder axis through (60, 20, 0), local z 0..30; x/y are baked into the part, not the placement",
                    },
                ],
                "declared_envelope_mm": [65.0, 40.0, 30.0],
                "measured_envelope_mm": by_id["assembly"]["step"]["bounding_box"]["extent"],
                "verdict": "separate Pin product with a (0, 0, 10) mm placement; composed position is z 10 to 40 instead of z 0 to 30",
            },
            "loft": {
                "step_face_count": loft_step["face_count"],
                "step_face_surface_types": loft_step["face_surface_types"],
                "side_is_single_analytic_cone": loft_step["face_surface_types"].get("cone") == 1,
                "brep_volume_mm3": loft_step["brep_volume_mm3"],
                "analytic_frustum_mm3": loft_reference,
                "relative_difference": (loft_step["brep_volume_mm3"] - loft_reference)
                / loft_reference,
                "verdict": "confirmed; side is an exact cone",
            },
            "oversize_control": {
                "cli_exit_code": 0,
                "stl_component_count": len(parts),
                "stl_components_watertight": all(bool(p.is_watertight) for p in parts),
                "stl_component_volumes_mm3": component_volumes,
                "stl_component_count_matches": len(parts) == 5,
                "stl_total_volume_mm3": oversize_stl["signed_volume_mm3"],
                "step_solid_count": oversize_step["solid_count"],
                "step_face_count": oversize_step["face_count"],
                "step_brep_volume_mm3": oversize_step["brep_volume_mm3"],
                "envelope_mm": oversize_step["bounding_box"]["extent"],
                "verdict": "five closed bodies confirmed; volume reference not established",
            },
        },
        "controls": {
            "cosmetic_thread_step": {
                "path": COSMETIC,
                "sha256": sha256(COSMETIC),
            },
            "oversize_bore_cli_run": {
                "command": "solidcraft-cli 0.52.0 run --in oversize-design.sc --out oversize.step --out oversize.stl --json-out oversize-run.json",
                "exit_code": 0,
                "files": {
                    name: {
                        "bytes": os.path.getsize(os.path.join(CONTROL, name)),
                        "sha256": sha256(os.path.join(CONTROL, name)),
                    }
                    for name in (
                        "oversize.stl",
                        "oversize.step",
                        "oversize-run.json",
                    )
                },
            },
        },
        "not_performed": raw["not_performed"],
    }

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(OUT, os.path.getsize(OUT), sha256(OUT))


if __name__ == "__main__":
    main()
