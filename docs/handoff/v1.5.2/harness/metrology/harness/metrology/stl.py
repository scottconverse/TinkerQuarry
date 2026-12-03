"""Binary/ASCII STL loading and independent mesh metrology.

The topology and section measurements are computed here with numpy only.
trimesh is not used for any number that appears in a verdict; it is loaded
separately (see crosscheck.py) as a second opinion.
"""

from __future__ import annotations

import hashlib
import math
import struct
from collections import defaultdict

import numpy as np

from .spec import ANALYTIC, BORE_CENTER, ENVELOPE_MM, TOLERANCE


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_stl(path: str) -> tuple[np.ndarray, dict]:
    """Return (triangles, info) where triangles has shape (n, 3, 3)."""
    data = open(path, "rb").read()
    fmt = None
    if len(data) >= 84:
        (count,) = struct.unpack("<I", data[80:84])
        if 84 + count * 50 == len(data):
            fmt = "binary"
    if fmt is None:
        head = data[:512].lstrip()
        if head[:5].lower() == b"solid" and b"facet" in data[:4096].lower():
            fmt = "ascii"
    if fmt == "binary":
        n = struct.unpack("<I", data[80:84])[0]
        rec = np.frombuffer(data, dtype=np.uint8, count=n * 50, offset=84)
        rec = rec.reshape(n, 50)
        # Ignore the per-facet normal; reconstruct triangles from vertices only.
        verts = np.frombuffer(rec[:, 12:48].tobytes(), dtype="<f4").reshape(n, 3, 3)
        tris = verts.astype(np.float64)
        info = {"format": "binary", "declared_triangles": n}
    elif fmt == "ascii":
        vals = []
        for line in data.decode("ascii", errors="replace").splitlines():
            parts = line.split()
            if len(parts) == 4 and parts[0].lower() == "vertex":
                vals.append([float(parts[1]), float(parts[2]), float(parts[3])])
        tris = np.asarray(vals, dtype=np.float64).reshape(-1, 3, 3)
        info = {"format": "ascii", "declared_triangles": int(tris.shape[0])}
    else:
        raise ValueError(f"not a recognised STL: {path}")
    if tris.size == 0:
        raise ValueError(f"empty STL: {path}")
    return tris, info


def weld_vertices(tris: np.ndarray, tol: float):
    """Weld identical vertices within tol and return (vertices, faces)."""
    flat = tris.reshape(-1, 3)
    keys = np.round(flat / tol).astype(np.int64)
    uniq, inverse = np.unique(keys, axis=0, return_inverse=True)
    # Recover a representative coordinate for each welded key (mean of members
    # keeps the representative on the original surface).
    sums = np.zeros((uniq.shape[0], 3))
    counts = np.zeros(uniq.shape[0])
    np.add.at(sums, inverse, flat)
    np.add.at(counts, inverse, 1.0)
    verts = sums / counts[:, None]
    faces = inverse.reshape(-1, 3)
    return verts, faces


def _edge_report(faces: np.ndarray, n_vertices: int):
    a = faces[:, [0, 1, 2]]
    b = faces[:, [1, 2, 0]]
    key = np.stack([np.minimum(a, b), np.maximum(a, b)], axis=2).reshape(-1, 2)
    undirected = {}
    directed = {}
    for k in map(tuple, key.tolist()):
        undirected[k] = undirected.get(k, 0) + 1
    for f in faces.tolist():
        for u, v in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            directed[(u, v)] = directed.get((u, v), 0) + 1

    counts = np.fromiter(undirected.values(), dtype=np.int64)
    boundary = int(np.count_nonzero(counts == 1))
    nonmanifold = int(np.count_nonzero(counts > 2))
    bad_incidence = int(np.count_nonzero(counts != 2))
    duplicated_directed = int(np.count_nonzero(np.fromiter(directed.values(), dtype=np.int64) > 1))
    # Consistent outward orientation: every directed edge occurs once, and its
    # reverse occurs once.
    paired = True
    for (u, v), c in directed.items():
        if c != 1 or directed.get((v, u), 0) != 1:
            paired = False
            break
    return {
        "undirected_edge_count": int(len(undirected)),
        "undirected_edges_appearing_twice": int(np.count_nonzero(counts == 2)),
        "boundary_edge_count": boundary,
        "nonmanifold_edge_count": nonmanifold,
        "edges_not_appearing_exactly_twice": bad_incidence,
        "duplicate_directed_edges": duplicated_directed,
        "consistent_orientation": bool(paired),
        "vertices_in_edge_graph": int(n_vertices),
    }


def _components(faces: np.ndarray, n_vertices: int) -> int:
    parent = list(range(n_vertices))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for f in faces.tolist():
        r0 = find(f[0])
        for v in f[1:]:
            r = find(v)
            if r != r0:
                parent[r] = r0
    return len({find(i) for i in range(n_vertices)})


def signed_volume(tris: np.ndarray) -> float:
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    return float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)


def _triangle_areas(tris: np.ndarray) -> np.ndarray:
    cross = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    return 0.5 * np.linalg.norm(cross, axis=1)


def _plane_segments(tris: np.ndarray, z: float):
    """Intersect triangles with plane z=constant, returning segments.

    The caller passes a z that no vertex lies on, so every crossing is a pair
    of proper edge crossings.
    """
    d = tris[:, :, 2] - z
    segs = []
    idx = np.arange(tris.shape[0])
    pos = d > 0
    for i, j in ((0, 1), (1, 2), (2, 0)):
        cross = pos[:, i] != pos[:, j]
        if not np.any(cross):
            continue
        di = d[cross, i]
        dj = d[cross, j]
        t = di / (di - dj)
        p = tris[cross, i] * (1.0 - t)[:, None] + tris[cross, j] * t[:, None]
        segs.append((idx[cross], p))
    # Group the (up to two) crossing points per triangle.
    by_tri = defaultdict(list)
    for ids, pts in segs:
        for tri_id, pt in zip(ids.tolist(), pts):
            by_tri[tri_id].append(pt)
    out = []
    for tri_id, pts in by_tri.items():
        if len(pts) == 2:
            out.append((np.asarray(pts[0]), np.asarray(pts[1])))
    return out


def _assemble_loops(segments, tol: float):
    def key(p):
        return tuple(np.round(np.asarray(p) / tol).astype(np.int64).tolist())

    adj = defaultdict(list)
    points = {}
    for a, b in segments:
        ka, kb = key(a), key(b)
        points.setdefault(ka, np.asarray(a, dtype=np.float64))
        points.setdefault(kb, np.asarray(b, dtype=np.float64))
        adj[ka].append(kb)
        adj[kb].append(ka)

    degree_bad = [k for k, v in adj.items() if len(v) != 2]
    loops = []
    visited = set()
    for start in adj:
        if start in visited:
            continue
        loop = [start]
        visited.add(start)
        prev, cur = None, start
        closed = False
        while True:
            nxts = [n for n in adj[cur] if n != prev]
            if not nxts:
                break
            nxt = nxts[0]
            if nxt == start:
                closed = True
                break
            if nxt in visited:
                break
            visited.add(nxt)
            loop.append(nxt)
            prev, cur = cur, nxt
        if closed and len(loop) >= 3:
            loops.append(np.array([points[k] for k in loop], dtype=np.float64))
    return loops, len(degree_bad)


def _kasa_circle(points: np.ndarray):
    x, y = points[:, 0], points[:, 1]
    A = np.column_stack([2 * x, 2 * y, np.ones_like(x)])
    b = x * x + y * y
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = float(sol[0]), float(sol[1])
    r = math.sqrt(max(0.0, float(sol[2]) + cx * cx + cy * cy))
    return cx, cy, r


def _polygon_area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return float(abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) / 2.0)


def _min_distance_to_polygon(center: np.ndarray, points: np.ndarray) -> float:
    """Shortest distance from center to any polygon edge (inscribed radius)."""
    a = points
    b = np.roll(points, -1, axis=0)
    ab = b - a
    ap = center[None, :] - a
    denom = np.einsum("ij,ij->i", ab, ab)
    denom[denom == 0] = 1.0
    t = np.clip(np.einsum("ij,ij->i", ap, ab) / denom, 0.0, 1.0)
    proj = a + t[:, None] * ab
    return float(np.min(np.linalg.norm(center[None, :] - proj, axis=1)))


def analyse_section(tris: np.ndarray, z_plane: float, label: str):
    segments = _plane_segments(tris, z_plane)
    loops, bad_degree = _assemble_loops(segments, TOLERANCE["weld_mm"])
    result = {
        "label": label,
        "plane_z_mm": z_plane,
        "segment_count": len(segments),
        "loop_count": len(loops),
        "vertices_with_degree_not_two": bad_degree,
        "loops": [],
        "bore": None,
    }
    cx0, cy0 = BORE_CENTER
    for loop in loops:
        cx, cy, r_fit = _kasa_circle(loop)
        # Diameter is measured about the loop's own fitted centre so that an
        # eccentric bore is reported as eccentric, not as an undersized bore.
        radii = np.linalg.norm(loop[:, :2] - np.array([cx, cy]), axis=1)
        area = _polygon_area(loop)
        perimeter = float(np.sum(np.linalg.norm(loop - np.roll(loop, -1, axis=0), axis=1)))
        entry = {
            "point_count": int(loop.shape[0]),
            "fit_center_xy": [cx, cy],
            "fit_radius_mm": r_fit,
            "fit_diameter_mm": 2.0 * r_fit,
            "area_mm2": area,
            "perimeter_mm": perimeter,
            "area_equivalent_diameter_mm": 2.0 * math.sqrt(area / math.pi),
            "inscribed_diameter_mm": 2.0
            * _min_distance_to_polygon(np.array([cx, cy]), loop[:, :2]),
            "center_distance_from_axis_mm": float(math.hypot(cx - cx0, cy - cy0)),
            "radial_distance_from_nominal_center_mm": {
                "min": float(np.linalg.norm(loop[:, :2] - np.array([cx0, cy0]), axis=1).min()),
                "max": float(np.linalg.norm(loop[:, :2] - np.array([cx0, cy0]), axis=1).max()),
                "mean": float(np.linalg.norm(loop[:, :2] - np.array([cx0, cy0]), axis=1).mean()),
            },
            "vertex_diameter_mm": {
                "min": float((2 * radii).min()),
                "max": float((2 * radii).max()),
                "mean": float((2 * radii).mean()),
                "std": float((2 * radii).std(ddof=0)),
                "p01": float(np.percentile(2 * radii, 1)),
                "p50": float(np.percentile(2 * radii, 50)),
                "p99": float(np.percentile(2 * radii, 99)),
            },
        }
        result["loops"].append(entry)
    # Identify the bore among the small closed loops: the candidate nearest the
    # specified bore centre. The centre check then decides whether it is
    # actually at (25, 25). Ties are broken by radius.
    candidates = [e for e in result["loops"] if e["fit_radius_mm"] <= TOLERANCE["bore_max_radius_mm"]]
    if candidates:
        candidates.sort(
            key=lambda e: (e["center_distance_from_axis_mm"], e["fit_radius_mm"])
        )
        result["bore"] = candidates[0]
        result["bore_candidates"] = [
            {
                "point_count": e["point_count"],
                "fit_center_xy": e["fit_center_xy"],
                "fit_diameter_mm": e["fit_diameter_mm"],
                "center_distance_from_axis_mm": e["center_distance_from_axis_mm"],
            }
            for e in candidates
        ]
    return result


def analyse_stl(path: str, diameter_mm: float) -> dict:
    tris, info = load_stl(path)
    tol = TOLERANCE["weld_mm"]
    verts, faces = weld_vertices(tris, tol)

    bbox_min = tris.reshape(-1, 3).min(axis=0)
    bbox_max = tris.reshape(-1, 3).max(axis=0)
    extent = bbox_max - bbox_min

    edges = _edge_report(faces, verts.shape[0])
    area = float(_triangle_areas(tris).sum())
    vol = signed_volume(tris)
    components = _components(faces, verts.shape[0])

    # Section planes are inset so no vertex lies on the plane.
    inset = TOLERANCE["section_inset_mm"]
    zmin = float(bbox_min[2])
    zmax = float(bbox_max[2])
    bottom = analyse_section(tris, zmin + inset, "bottom")
    top = analyse_section(tris, zmax - inset, "top")

    analytic = ANALYTIC[diameter_mm]
    vol_err = vol - analytic["volume_mm3"]
    vol_rel = vol_err / analytic["volume_mm3"]

    bore_top = top["bore"]
    bore_bottom = bottom["bore"]
    bore_diams = [b["fit_diameter_mm"] for b in (bore_top, bore_bottom) if b]
    bore_mean = float(np.mean(bore_diams)) if bore_diams else None
    all_vertex_diams = []
    for b in (bore_top, bore_bottom):
        if b:
            all_vertex_diams.extend(
                [b["vertex_diameter_mm"]["min"], b["vertex_diameter_mm"]["max"]]
            )
    worst_diam_dev = (
        max(abs(d - analytic["diameter_mm"]) for d in all_vertex_diams)
        if all_vertex_diams
        else None
    )

    checks = {
        "closed_surface": edges["boundary_edge_count"] == 0,
        "every_edge_exactly_twice": edges["edges_not_appearing_exactly_twice"] == 0,
        "consistent_outward_orientation": edges["consistent_orientation"] and vol > 0,
        "no_degenerate_triangles": int(np.count_nonzero(_triangle_areas(tris) <= 0.0)) == 0,
        "exactly_one_component": components == 1,
        "envelope_within_tolerance": bool(
            np.all(np.abs(extent - np.array(ENVELOPE_MM)) <= TOLERANCE["envelope_mm"])
        ),
        "bore_center_within_tolerance": bool(
            bore_top is not None
            and bore_bottom is not None
            and abs(bore_top["fit_center_xy"][0] - BORE_CENTER[0]) <= TOLERANCE["bore_center_mm"]
            and abs(bore_top["fit_center_xy"][1] - BORE_CENTER[1]) <= TOLERANCE["bore_center_mm"]
            and abs(bore_bottom["fit_center_xy"][0] - BORE_CENTER[0]) <= TOLERANCE["bore_center_mm"]
            and abs(bore_bottom["fit_center_xy"][1] - BORE_CENTER[1]) <= TOLERANCE["bore_center_mm"]
        ),
        "diameter_within_tolerance": bool(
            bore_mean is not None
            and abs(bore_mean - analytic["diameter_mm"]) <= TOLERANCE["diameter_mm"]
            and worst_diam_dev is not None
            and worst_diam_dev <= TOLERANCE["diameter_mm"]
        ),
        "volume_within_tolerance": bool(abs(vol_rel) <= TOLERANCE["volume_relative"]),
    }

    result = {
        "path": path,
        "sha256": sha256_file(path),
        "loader": info,
        "diameter_nominal_mm": diameter_mm,
        "triangles": int(tris.shape[0]),
        "vertices_raw": int(tris.reshape(-1, 3).shape[0]),
        "vertices_welded": int(verts.shape[0]),
        "weld_tolerance_mm": tol,
        "topology": edges,
        "components": components,
        "bounding_box": {
            "min": bbox_min.tolist(),
            "max": bbox_max.tolist(),
            "extent": extent.tolist(),
            "tolerance_mm": TOLERANCE["envelope_mm"],
        },
        "surface_area_mm2": area,
        "signed_volume_mm3": vol,
        "analytic_volume_mm3": analytic["volume_mm3"],
        "volume_error_mm3": vol_err,
        "volume_error_relative": vol_rel,
        "volume_error_percent": 100.0 * vol_rel,
        "volume_tolerance_relative": TOLERANCE["volume_relative"],
        "bore_sections": {"bottom": bottom, "top": top},
        "bore_diameter_estimates_mm": {
            "mean_least_squares_fit": bore_mean,
            "section_fit_values": bore_diams,
            "worst_vertex_diameter_deviation": worst_diam_dev,
        },
        "diameter_tolerance_mm": TOLERANCE["diameter_mm"],
        "checks": checks,
        "passed": all(checks.values()),
    }
    return result
