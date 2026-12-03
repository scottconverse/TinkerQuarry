"""Compare the three staged cold STLs byte for byte and canonically."""

import hashlib
import json
import os
import struct

import numpy as np

B = os.path.join(os.environ["SC_BENCHMARK_ROOT"], "cases", "15-determinism")


def load(path):
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[80:84])[0]
    tri = np.frombuffer(data[84 : 84 + n * 50], dtype=np.uint8).reshape(n, 50)[:, 12:48].copy()
    tri = tri.view("<f4").reshape(n, 3, 3).astype(np.float64)
    return data, tri


def canon(tri, grid=1e-6):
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


runs = {}
for i in (1, 2, 3):
    data, tri = load(f"{B}\\cold-{i}.stl")
    runs[i] = (data, tri)

for i in (1, 2, 3):
    data, tri = runs[i]
    print(
        i,
        "bytes", len(data),
        "tris", len(tri),
        "sha", hashlib.sha256(data).hexdigest().upper()[:16],
        "canon", canon(tri)[:16],
        "header", data[:80].rstrip(b"\x00 ").decode("latin-1"),
    )

d1, t1 = runs[1]
d2, t2 = runs[2]
d3, t3 = runs[3]
print("sizes", len(d1), len(d2), len(d3))
print("equal 1-2", d1 == d2, "1-3", d1 == d3)
print("first diff 1-2", next((i for i, (a, b) in enumerate(zip(d1, d2)) if a != b), None))
print("first diff 1-3", next((i for i, (a, b) in enumerate(zip(d1, d3)) if a != b), None))
print("sorted tri equal 1-2", np.array_equal(np.sort(t1, axis=0), np.sort(t2, axis=0)))
print("sorted tri equal 1-3", np.array_equal(np.sort(t1, axis=0), np.sort(t3, axis=0)))
print("tri order equal 1-2", np.array_equal(t1, t2), "1-3", np.array_equal(t1, t3))
# Vertex multiset and coordinate deltas.
v1 = t1.reshape(-1, 3)
v2 = t2.reshape(-1, 3)
v3 = t3.reshape(-1, 3)
for label, a, b in (("1-2", v1, v2), ("1-3", v1, v3)):
    sa = a[np.lexsort(np.round(a, 6).T[::-1])]
    sb = b[np.lexsort(np.round(b, 6).T[::-1])]
    print(label, "rounded vertex multiset equal", np.array_equal(np.round(sa, 6), np.round(sb, 6)))
    delta = np.abs(a - b)
    print(label, "max |delta| mm", float(delta.max()), "nonzero", int((delta > 0).sum()))
    print(label, "max |delta| at 1e-7", float(np.abs(np.round(a, 7) - np.round(b, 7)).max()))
