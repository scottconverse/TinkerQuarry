#!/usr/bin/env python3
"""Independent STL measurement for the SolidCraft plate experiment.

Standard library only. Reads a binary or ASCII STL and reports bounds, signed
volume, edge incidence (closed / non-manifold), the inner ring diameter at the
top and bottom faces, and a canonical geometry hash that ignores triangle order
and the STL header.

Usage: python measure_stl.py <file.stl> [--json-out out.json]
"""
import argparse
import hashlib
import json
import math
import struct
import sys


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        if 84 + n * 50 == len(data):
            tris = []
            off = 84
            for _ in range(n):
                vals = struct.unpack("<12fH", data[off:off + 50])
                tris.append(((vals[3], vals[4], vals[5]),
                             (vals[6], vals[7], vals[8]),
                             (vals[9], vals[10], vals[11])))
                off += 50
            return tris, "binary"
    # ASCII fallback
    tris, cur = [], []
    for line in data.decode("utf-8", "replace").splitlines():
        p = line.split()
        if len(p) == 4 and p[0] == "vertex":
            cur.append(tuple(float(x) for x in p[1:]))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    return tris, "ascii"


def signed_volume(tris):
    v = 0.0
    for a, b, c in tris:
        v += (a[0] * (b[1] * c[2] - b[2] * c[1])
              - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stl")
    ap.add_argument("--json-out")
    ap.add_argument("--center", default="25,25")
    args = ap.parse_args()
    cx, cy = (float(x) for x in args.center.split(","))

    tris, kind = read_stl(args.stl)
    if not tris:
        print(json.dumps({"error": "no triangles"}))
        return 1

    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    bbox = {"min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)]}

    edges = {}
    for a, b, c in tris:
        for p, q in ((a, b), (b, c), (c, a)):
            k = (tuple(round(x, 6) for x in p), tuple(round(x, 6) for x in q))
            k = tuple(sorted(k))
            edges[k] = edges.get(k, 0) + 1
    open_edges = sum(1 for n in edges.values() if n == 1)
    nonmanifold = sum(1 for n in edges.values() if n > 2)

    def ring(zval, tol=1e-4):
        # Vertices on the cap plane. The bore ring is the smallest radius
        # cluster; the rest are triangulation vertices of the flat face.
        rs = []
        for t in tris:
            for p in t:
                if abs(p[2] - zval) <= tol:
                    rs.append(math.hypot(p[0] - cx, p[1] - cy))
        if not rs:
            return []
        rmin = min(rs)
        band = [r for r in rs if r - rmin <= 0.02]
        return [2.0 * r for r in band]

    top = ring(bbox["max"][2])
    bottom = ring(bbox["min"][2])

    canonical = []
    for t in tris:
        tt = tuple(sorted(tuple(round(x, 6) for x in p) for p in t))
        canonical.append(tt)
    canonical.sort()
    h = hashlib.sha256(repr(canonical).encode()).hexdigest()

    out = {
        "file": args.stl,
        "encoding": kind,
        "triangles": len(tris),
        "bbox": bbox,
        "signed_volume_mm3": abs(signed_volume(tris)),
        "edges": len(edges),
        "open_edges": open_edges,
        "nonmanifold_edges": nonmanifold,
        "closed": open_edges == 0 and nonmanifold == 0,
        "inner_ring": {
            "top": {"count": len(top),
                    "diameter_min": min(top) if top else None,
                    "diameter_max": max(top) if top else None},
            "bottom": {"count": len(bottom),
                       "diameter_min": min(bottom) if bottom else None,
                       "diameter_max": max(bottom) if bottom else None},
        },
        "canonical_geometry_sha256": h,
    }
    text = json.dumps(out, indent=2)
    print(text)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
