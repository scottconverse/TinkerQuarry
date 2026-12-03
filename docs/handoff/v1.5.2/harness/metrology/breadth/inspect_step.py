"""Inspection helpers for the breadth STEP files (measurement only)."""

from __future__ import annotations

import re
import sys

import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def solid_locations(path: str):
    """Per-solid placement translation in the assembled shape."""
    shape = cq.importers.importStep(path).val().wrapped
    out = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        solid = TopoDS.Solid_s(exp.Current())
        t = solid.Location().Transformation().TranslationPart()
        out.append([round(t.X(), 9), round(t.Y(), 9), round(t.Z(), 9)])
        exp.Next()
    return out


def boxes(path: str):
    text = open(path, encoding="utf-8", errors="replace").read()
    products = re.findall(r"=\s*PRODUCT\s*\(\s*'([^']*)'", text)
    usages = re.findall(r"=\s*NEXT_ASSEMBLY_USAGE_OCCURRENCE\s*\(\s*'([^']*)'", text)
    shape = cq.importers.importStep(path).val().wrapped
    out = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        solid = TopoDS.Solid_s(exp.Current())
        b = Bnd_Box()
        BRepBndLib.AddOptimal_s(solid, b, False, False)
        out.append([round(v, 4) for v in b.Get()])
        exp.Next()
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    return {
        "products": len(products),
        "product_names": products,
        "usages": usages,
        "solids": len(out),
        "solid_boxes": out,
        "solid_locations": solid_locations(path),
        "optimal_box": [round(v, 4) for v in b.Get()],
    }


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p)
        print(boxes(p))
