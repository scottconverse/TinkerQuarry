# Harness versions

**v1 — `plate-experiment/metrology-harness.zip`.** The harness state used to
produce `plate-experiment/metrology-report.md` and
`metrology-results.json`. The `harness.file_sha256` map inside those results
matches this version, not later ones. The plate path is unchanged in v3.

**v2 — `plate-experiment/metrology-harness-v2.zip`** added the breadth
verifier (`harness/metrology/breadth.py`, `breadth_selftest.py`, `env.py`).
It is kept for continuity; the breadth results were not produced with it.

**v3 — this archive** is the state that produced
`plate-experiment/breadth-metrology-report.md` and
`breadth-metrology-results.json` (harness version 1.2.1). Changes from v2:

* Named diameters on STEP accept `cylinder_diameter`, `hole_diameter` and
  `circle_diameter` kinds and select among cylindrical faces by
  `near_xy` plus `smallest`, `largest` or `nearest_nominal`.
* Named diameters on STL select the section loop by the same rules, so a bore
  and a concentric shaft can be told apart by their declared nominal size.
* The STL diameter check is based on the least-squares (Kasa) circle through
  the section loop. The inscribed and circumscribed diameters are still
  reported as a tessellation band, and `worst_vertex_deviation_mm` is recorded,
  but a chordal polygon no longer fails a diameter that is correct to within
  tolerance.
* A section plane that lands on an unstitched part of the tessellation (loop
  vertices with degree other than two, seen at mid-height on some exports) is
  reported and the dimension is `INCOMPLETE` rather than measured from a
  merged loop.
* STEP envelopes for breadth use `BRepBndLib.AddOptimal_s`; the control-hull
  box is kept beside it because B-spline control hulls overstate the extent.
* A dimension declared `applies_to: ["stl"]` or `["step"]` is skipped, not
  failed, on the other artifact.
* B-rep volume is integrated with `BRepGProp.VolumeProperties_s(..., 1e-7,
  True)` (closed only). OCP's default call is biased on solids trimmed by
  B-spline curves: the loft read 6812.129 instead of the exact 6806.784, and
  the modeled thread 1950.208 instead of 1949.800. All other breadth volumes
  and all four plate volumes are unchanged; the plate check maps are
  identical and the plate volumes differ only in the last two digits
  (about 5e-12 relative).

Self-test evidence in `self-test-evidence/` is from this version. The plate
self-test still passes, and the plate measurement path was not edited.

Breadth rules: a check whose reference is absent or unusable is recorded as
`not established` and the case cannot be `PASS`. See `README.md`.
