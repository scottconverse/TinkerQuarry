"""Build synthetic plate meshes with known analytic properties.

The mesh is a 50 x 50 x 10 mm slab minus a centred n-gon prism, triangulated
as a closed surface. Every vertex on the square lies on the square, so the
outer boundary is exact and the expected volume is exactly

    V = 2500 * h - (n / 2) * r^2 * sin(2*pi/n) * h

This gives the harness a fixture whose answers are known before it measures,
plus deliberately broken fixtures that must be rejected.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np


def _ray_rect(theta: float, cx: float, cy: float, width: float, depth: float):
    """Point where the ray from (cx, cy) leaves the 0..width x 0..depth rectangle."""
    c, s = math.cos(theta), math.sin(theta)
    ts = []
    if abs(c) > 1e-12:
        ts.append(((width - cx) if c > 0 else -cx) / c)
    if abs(s) > 1e-12:
        ts.append(((depth - cy) if s > 0 else -cy) / s)
    t = min(t for t in ts if t > 1e-9)
    return np.array([cx + t * c, cy + t * s])


def build_slab_hole(
    width: float,
    depth: float,
    height: float,
    hole_xy: tuple[float, float],
    hole_radius: float,
    segments: int = 48,
) -> tuple[np.ndarray, dict]:
    """Rectangular slab minus an n-gon through-hole.

    Every outer vertex lies on the rectangle, so the expected volume is exactly

        V = w * d * h - (n / 2) * r^2 * sin(2*pi/n) * h
    """
    angles = np.array([2.0 * math.pi * i / segments for i in range(segments)])
    cx, cy = hole_xy
    inner_xy = np.array(
        [[cx + hole_radius * math.cos(t), cy + hole_radius * math.sin(t)] for t in angles]
    )
    outer_xy = np.array([_ray_rect(t, cx, cy, width, depth) for t in angles])

    ib = np.column_stack([inner_xy, np.zeros(segments)])
    it = np.column_stack([inner_xy, np.full(segments, height)])
    ob = np.column_stack([outer_xy, np.zeros(segments)])
    ot = np.column_stack([outer_xy, np.full(segments, height)])

    tris = []
    n = segments
    for i in range(n):
        j = (i + 1) % n
        # top annulus, normal +z
        tris.append([it[i], ot[i], ot[j]])
        tris.append([it[i], ot[j], it[j]])
        # bottom annulus, normal -z
        tris.append([ib[i], ob[j], ob[i]])
        tris.append([ib[i], ib[j], ob[j]])
        # inner wall, normal points inward
        tris.append([ib[i], it[i], it[j]])
        tris.append([ib[i], it[j], ib[j]])
        # outer wall, normal points outward
        tris.append([ob[i], ob[j], ot[j]])
        tris.append([ob[i], ot[j], ot[i]])

    tris = np.asarray(tris, dtype=np.float64)
    inner_area = 0.5 * n * hole_radius * hole_radius * math.sin(2.0 * math.pi / n)
    ox, oy = outer_xy[:, 0], outer_xy[:, 1]
    outer_area = float(abs(np.sum(ox * np.roll(oy, -1) - np.roll(ox, -1) * oy)) / 2.0)
    expected = {
        "volume_mm3": width * depth * height - inner_area * height,
        "volume_mesh_mm3": (outer_area - inner_area) * height,
        "outer_polygon_area_mm2": outer_area,
        "inner_polygon_area_mm2": inner_area,
        "segments": n,
        "diameter_mm": 2.0 * hole_radius,
        "triangles": 8 * n,
    }
    return tris, expected


def build_plate(
    radius: float = 2.5,
    height: float = 10.0,
    center_xy=(25.0, 25.0),
    segments: int = 48,
) -> tuple[np.ndarray, dict]:
    return build_slab_hole(50.0, 50.0, height, center_xy, radius, segments)


def build_box(size=(20.0, 20.0, 10.0), origin=(0.0, 0.0, 0.0)) -> tuple[np.ndarray, dict]:
    """Axis-aligned box with outward normals, corner at `origin`."""
    w, d, h = size
    x0, y0, z0 = origin
    v = np.array(
        [
            [x0, y0, z0],
            [x0 + w, y0, z0],
            [x0 + w, y0 + d, z0],
            [x0, y0 + d, z0],
            [x0, y0, z0 + h],
            [x0 + w, y0, z0 + h],
            [x0 + w, y0 + d, z0 + h],
            [x0, y0 + d, z0 + h],
        ],
        dtype=np.float64,
    )
    faces = [
        (0, 2, 1),
        (0, 3, 2),  # bottom, -z
        (4, 5, 6),
        (4, 6, 7),  # top, +z
        (0, 1, 5),
        (0, 5, 4),  # front, -y
        (1, 2, 6),
        (1, 6, 5),  # right, +x
        (2, 3, 7),
        (2, 7, 6),  # back, +y
        (3, 0, 4),
        (3, 4, 7),  # left, -x
    ]
    return v[np.array(faces)], {"volume_mm3": w * d * h, "extent": [w, d, h]}


def write_stl(path: Path, tris: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"metrology synthetic fixture".ljust(80, b" "))
        f.write(struct.pack("<I", tris.shape[0]))
        for tri in tris:
            cross = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            norm = np.linalg.norm(cross)
            normal = cross / norm if norm else np.zeros(3)
            f.write(struct.pack("<3f", *normal))
            for v in tri:
                f.write(struct.pack("<3f", *v))
            f.write(struct.pack("<H", 0))


def write_stl_ascii(path: Path, tris: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["solid metrology_synthetic"]
    for tri in tris:
        cross = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        norm = np.linalg.norm(cross)
        normal = cross / norm if norm else np.zeros(3)
        lines.append("  facet normal %.9e %.9e %.9e" % tuple(normal))
        lines.append("    outer loop")
        for v in tri:
            lines.append("      vertex %.9e %.9e %.9e" % tuple(v))
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append("endsolid metrology_synthetic")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def tetra(origin=(60.0, 60.0, 0.0), size=3.0):
    o = np.array(origin, dtype=np.float64)
    p = [
        o,
        o + np.array([size, 0, 0]),
        o + np.array([0, size, 0]),
        o + np.array([0, 0, size]),
    ]
    return np.array(
        [
            [p[0], p[2], p[1]],
            [p[0], p[1], p[3]],
            [p[1], p[2], p[3]],
            [p[0], p[3], p[2]],
        ],
        dtype=np.float64,
    )


def build_all(outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {}

    for dia, radius in ((5.0, 2.5), (8.0, 4.0)):
        tris, expected = build_plate(radius=radius)
        path = outdir / f"synthetic-plate-{int(dia)}mm.stl"
        write_stl(path, tris)
        manifest[str(path)] = {**expected, "diameter_nominal_mm": dia, "expected_pass": True}

    # ASCII encoding of the same 5 mm plate.
    tris5a, expected5a = build_plate(radius=2.5)
    path = outdir / "synthetic-plate-5mm-ascii.stl"
    write_stl_ascii(path, tris5a)
    manifest[str(path)] = {
        **expected5a,
        "diameter_nominal_mm": 5.0,
        "expected_pass": True,
        "encoding": "ascii",
    }

    tris5, expected5 = build_plate(radius=2.5)

    # Open surface: drop one triangle.
    path = outdir / "synthetic-bad-open.stl"
    write_stl(path, tris5[:-1])
    manifest[str(path)] = {"diameter_nominal_mm": 5.0, "expected_pass": False, "defect": "open surface"}

    # Off-centre bore.
    tris_off, _ = build_plate(radius=2.5, center_xy=(26.0, 25.0))
    path = outdir / "synthetic-bad-offcenter.stl"
    write_stl(path, tris_off)
    manifest[str(path)] = {"diameter_nominal_mm": 5.0, "expected_pass": False, "defect": "bore off centre by 1 mm"}

    # Wrong diameter: 4.9 mm bore declared as 5 mm.
    tris_small, _ = build_plate(radius=2.45)
    path = outdir / "synthetic-bad-diameter.stl"
    write_stl(path, tris_small)
    manifest[str(path)] = {"diameter_nominal_mm": 5.0, "expected_pass": False, "defect": "4.9 mm bore"}

    # Two components.
    path = outdir / "synthetic-bad-twoparts.stl"
    write_stl(path, np.concatenate([tris5, tetra()]))
    manifest[str(path)] = {"diameter_nominal_mm": 5.0, "expected_pass": False, "defect": "second component"}

    return manifest
