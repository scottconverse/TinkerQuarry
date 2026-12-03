"""Generate a synthetic STEP plate with CadQuery, for harness self-testing.

This fixture checks that measure_step() can reopen a STEP and read the
cylindrical face from a B-rep. It is not a SolidCraft artifact.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cadquery as cq


def build(path: Path, diameter: float, height: float = 10.0) -> None:
    plate = (
        cq.Workplane("XY")
        .box(50.0, 50.0, height, centered=(False, False, False))
        .faces(">Z")
        .workplane()
        .center(25.0, 25.0)
        .hole(diameter)
    )
    cq.exporters.export(plate, str(path))
    print(f"wrote {path}")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    build(out / "synthetic-plate-5mm.step", 5.0)
    build(out / "synthetic-plate-8mm.step", 8.0)
