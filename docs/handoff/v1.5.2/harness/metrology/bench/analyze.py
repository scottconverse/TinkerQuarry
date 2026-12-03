"""Analyze the benchmark runs: determinism, staged spot-check, special cases."""

from __future__ import annotations

import hashlib
import json
import math
import os
import struct
import subprocess
import sys

import numpy as np
import trimesh

ROOT = os.environ["SC_METROLOGY_ROOT"]
WORK = os.environ["SC_MATRIX_ROOT"]
CASES = os.path.join(os.environ["SC_BENCHMARK_ROOT"], "cases")
CLI = os.environ["SC_CLI52"]

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(CODE, "harness"))
sys.path.insert(0, CODE)

from metrology.breadth import (  # noqa: E402
    _section_loops,
    measure_with_ocp,
)
from breadth.inspect_step import boxes  # noqa: E402

from make_config import REF  # noqa: E402

os.makedirs(os.path.join(ROOT, "bench"), exist_ok=True)
OUT = os.path.join(ROOT, "bench", "analysis.json")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest().upper()


def read_binary_stl(path: str):
    with open(path, "rb") as fh:
        data = fh.read()
    header = data[:80]
    count = struct.unpack("<I", data[80:84])[0]
    rec = np.frombuffer(data[84 : 84 + count * 50], dtype=np.uint8).reshape(count, 50)
    tri = rec[:, 12:48].copy().view("<f4").reshape(count, 3, 3).astype(np.float64)
    return header, tri, data


def canonical_hash(tri: np.ndarray, grid: float = 1e-6) -> str:
    q = np.round(tri / grid).astype(np.int64)
    out = []
    for t in q:
        i = min(range(3), key=lambda k: tuple(t[k]))
        out.append((tuple(t[i]), tuple(t[(i + 1) % 3]), tuple(t[(i + 2) % 3])))
    out.sort()
    h = hashlib.sha256()
    for t in out:
        h.update(np.asarray(t, dtype=np.int64).tobytes())
    return h.hexdigest().upper()


def stl_stats(path: str) -> dict:
    mesh = trimesh.load(path, process=True)
    parts = mesh.split(only_watertight=False)
    return {
        "path": path,
        "sha256": sha256(path),
        "bytes": os.path.getsize(path),
        "triangles": int(len(mesh.faces)),
        "vertices": int(len(mesh.vertices)),
        "components": len(parts),
        "watertight": bool(mesh.is_watertight),
        "component_watertight": [bool(p.is_watertight) for p in parts],
        "component_volumes": sorted(float(p.volume) for p in parts),
        "volume": float(mesh.volume),
        "extent": [float(x) for x in mesh.extents],
        "bounds": [[float(x) for x in row] for row in mesh.bounds],
    }


def step_stats(path: str) -> dict:
    m = measure_with_ocp(path, optimal_bbox=True)
    return {
        "path": path,
        "sha256": sha256(path),
        "bytes": os.path.getsize(path),
        "solid_count": m["solid_count"],
        "face_count": m["face_count"],
        "face_surface_types": m["face_surface_types"],
        "brep_volume_mm3": m["brep_volume_mm3"],
        "extent": m["bounding_box"]["extent"],
        "cylindrical_faces": m.get("cylindrical_faces", []),
    }


def circle_segments(mesh: trimesh.Trimesh, z: float, radius: float | None = None) -> dict:
    """Count distinct vertices on the horizontal ring at height z."""
    pts = mesh.vertices
    mask = np.abs(pts[:, 2] - z) < 1e-3
    ring = pts[mask]
    if radius is not None:
        r = np.hypot(ring[:, 0], ring[:, 1])
        ring = ring[np.abs(r - radius) < 0.2]
    if len(ring) == 0:
        return {"n": 0}
    n = int(len(np.unique(np.round(ring[:, :2], 6), axis=0)))
    edge = 2.0 * 5.0 * math.sin(math.pi / n)
    sagitta = 5.0 * (1.0 - math.cos(math.pi / n))
    return {"n": n, "edge_mm": edge, "sagitta_mm": sagitta}


def analytic_corner_volume() -> float:
    """Area of the 5x5 corner square outside the r=25 circle, times height 10."""
    xs = np.linspace(0.0, 5.0, 1_000_001)
    ys = 20.0 - np.sqrt(625.0 - (xs - 20.0) ** 2)
    return float(np.trapezoid(ys, xs) * 10.0)


def chord_run(case: str, rep: int, chord: float, tag: str) -> dict:
    spec = os.path.join(CASES, case, f"rep-{rep}", "build-script.json")
    outdir = os.path.join(WORK, "chord", f"{case}-{tag}")
    os.makedirs(outdir, exist_ok=True)
    stl = os.path.join(outdir, "export.stl")
    step = os.path.join(outdir, "export.step")
    proc = subprocess.run(
        [CLI, "run", spec, "--out", stl, "--out", step, "--chord", str(chord), "--quiet"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    s = stl_stats(stl)
    p = step_stats(step)
    deficit = (s["volume"] - p["brep_volume_mm3"]) / p["brep_volume_mm3"]
    return {
        "case": case,
        "rep": rep,
        "chord_mm": chord,
        "exit_code": proc.returncode,
        "stderr": proc.stderr,
        "stl": s,
        "step": p,
        "stl_vs_brep_relative": deficit,
        "segments": circle_segments(trimesh.load(stl, process=True), 15.0),
    }


def main() -> None:
    matrix = json.load(open(os.path.join(WORK, "matrix.json"), encoding="utf-8"))
    out = {"cli": matrix["cli"], "determinism": {}, "staged": {}, "chord": {}, "case10": {}}

    # Determinism: canonical geometry hash of the three cold runs.
    canonical = []
    for cold in (1, 2, 3):
        stl = os.path.join(WORK, "determinism", f"cold-{cold}", "export.stl")
        header, tri, data = read_binary_stl(stl)
        canonical.append(
            {
                "run": f"cold-{cold}",
                "raw_sha256": sha256(stl),
                "canonical_sha256": canonical_hash(tri),
                "triangles": len(tri),
                "header_hex": header[:32].hex().upper(),
                "header_text": header.decode("latin-1").rstrip("\x00").strip(),
            }
        )
        tri_cold = tri
    same_raw = len({c["raw_sha256"] for c in canonical}) == 1
    same_canonical = len({c["canonical_sha256"] for c in canonical}) == 1
    order_same = True
    if same_raw:
        order_same = True
    else:
        # Compare coordinate multisets and triangle order against cold-1.
        for cold in (2, 3):
            tri_other = read_binary_stl(os.path.join(WORK, "determinism", f"cold-{cold}", "export.stl"))[1]
            if tri_other.shape != tri_cold.shape:
                order_same = False
                break
            if not np.array_equal(np.sort(tri_other, axis=0), np.sort(tri_cold, axis=0)):
                order_same = False
            if not np.array_equal(tri_other, tri_cold):
                order_same = False
    out["determinism"]["cold"] = canonical
    out["determinism"]["raw_bytes_equal"] = same_raw
    out["determinism"]["canonical_equal"] = same_canonical
    out["determinism"]["triangle_order_and_coords_equal"] = order_same

    # Changed run: bore diameter and volume.
    changed_stl = os.path.join(WORK, "determinism", "changed", "export.stl")
    changed_step = os.path.join(WORK, "determinism", "changed", "export.step")
    s = stl_stats(changed_stl)
    p = step_stats(changed_step)
    mesh = trimesh.load(changed_stl, process=True)
    loops, bad_degree = _section_loops(mesh.triangles, 5.0)
    diams = sorted(lp["fit_diameter_mm"] for lp in loops)
    out["determinism"]["changed"] = {
        "stl": s,
        "step": p,
        "stl_vs_brep_relative": (s["volume"] - p["brep_volume_mm3"]) / p["brep_volume_mm3"],
        "section_fit_diameters_mm": diams,
        "section_bad_degree": bad_degree,
        "step_cylindrical_diameters_mm": sorted(
            {round(2.0 * float(c["radius_mm"]), 6) for c in p["cylindrical_faces"]}
        ),
        "reference_plate8_mm3": REF["02-plate8"][0],
        "volume_relative_to_plate8": (p["brep_volume_mm3"] - REF["02-plate8"][0]) / REF["02-plate8"][0],
    }

    # Staged rep-1 spot-check for the four named cases.
    for case in ("03-bracket", "06-thread", "09-assembly", "10-oversize-bore"):
        dirp = os.path.join(CASES, case, "rep-1")
        stl = os.path.join(dirp, "export.stl")
        step = os.path.join(dirp, "export.step")
        staged = {"stl": stl_stats(stl), "step": step_stats(step)}
        if case == "09-assembly":
            staged["tree"] = boxes(step)
        out["staged"][case] = staged

    # Chord experiment for 06 and 07: default quality (fresh) and 0.05 mm.
    for case in ("06-thread", "07-cosmetic-thread"):
        out["chord"][case] = {}
        for tag, chord in (("chord-0.05", 0.05), ("chord-0.01", 0.01), ("chord-0.002", 0.0025)):
            out["chord"][case][tag] = chord_run(case, 1, chord, tag)
        # Default quality run already in the matrix.
        default_stl = os.path.join(WORK, "runs", case, "rep-1", "export.stl")
        default_step = os.path.join(WORK, "runs", case, "rep-1", "export.step")
        ds, dp = stl_stats(default_stl), step_stats(default_step)
        out["chord"][case]["default"] = {
            "stl": ds,
            "step": dp,
            "stl_vs_brep_relative": (ds["volume"] - dp["brep_volume_mm3"]) / dp["brep_volume_mm3"],
            "segments": circle_segments(
                trimesh.load(default_stl, process=True), 15.0, 5.0 if case.startswith("07") else None
            ),
        }

    # Case 10: corner pieces from the mesh.
    for label, stl in (
        ("staged", os.path.join(CASES, "10-oversize-bore", "rep-1", "export.stl")),
        ("fresh", os.path.join(WORK, "runs", "10-oversize-bore", "rep-1", "export.stl")),
    ):
        mesh = trimesh.load(stl, process=True)
        parts = mesh.split(only_watertight=False)
        vols = sorted(float(p.volume) for p in parts)
        out["case10"][label] = {
            "components": len(parts),
            "volumes": vols,
            "watertight": [bool(p.is_watertight) for p in parts],
            "total": float(sum(vols)),
            "corners": vols[:-1],
            "shaft": vols[-1],
            "corner_mean": float(np.mean(vols[:-1])) if len(vols) > 1 else None,
            "analytic_corner_mm3": analytic_corner_volume(),
        }

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(OUT, os.path.getsize(OUT), sha256(OUT))
    print("raw equal", same_raw, "canonical equal", same_canonical, "order equal", order_same)
    for case, runs in out["chord"].items():
        for tag, r in runs.items():
            print(case, tag, "tri", r["stl"]["triangles"], "rel", round(r["stl_vs_brep_relative"], 6), "seg", r.get("segments"))
    for label, c in out["case10"].items():
        print("case10", label, c["components"], [round(v, 6) for v in c["volumes"]])


if __name__ == "__main__":
    main()
