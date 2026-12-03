"""Second-opinion STL metrics using trimesh.

These numbers never decide a verdict by themselves. They exist so the report
can show where two independent implementations agree or disagree.
"""

from __future__ import annotations

import numpy as np


def crosscheck_stl(path: str) -> dict:
    import trimesh

    mesh = trimesh.load(path, force="mesh", process=True)
    result = {
        "trimesh_version": trimesh.__version__,
        "triangles": int(mesh.faces.shape[0]),
        "vertices": int(mesh.vertices.shape[0]),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "volume_mm3": float(mesh.volume),
        "bounding_box_extent": mesh.extents.tolist(),
        "body_count": int(mesh.body_count),
        "euler_number": int(mesh.euler_number),
    }
    return result
