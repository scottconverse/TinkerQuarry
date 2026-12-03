# SolidCraft metrology harness

Independent measurement of SolidCraft exports. It started as the TinkerQuarry
Phase 1 plate experiment, written from the acceptance specification before any
export artifact existed. It now also verifies breadth cases that have no
closed-form reference. It measures geometry from the files only; the producing
agent's numbers and conclusions are not inputs.

## Layout

```
harness/
  metrology/
    spec.py       plate acceptance values and tolerances (who set each one)
    stl.py        STL parsing, topology, volume, bore sections
    step.py       STEP reopen via CadQuery/OCP; text-parse fallback
    breadth.py    generic verifier: components, envelope, named dimensions, referenced volume
    breadth_selftest.py  breadth fixtures and negative controls
    crosscheck.py trimesh second opinion (decides nothing)
    env.py        environment and harness provenance
    printproof.py pinned PrintProof3D runner
    synthetic.py  analytic self-test fixtures and negative controls
    selftest.py   plate self-test driver
    report.py     Markdown report renderer
    cli.py        selftest / measure / selftest-breadth / breadth entry points
  make_synthetic_step.py  CadQuery-generated STEP fixtures
profiles/         minimal printer and material profiles for PrintProof3D
self-test/        generated fixtures, self-test output, end-to-end sample
```

## Environment

Created with Python 3.12.10 (CadQuery has no Windows wheel for Python 3.13):

```
py -3.12 -m venv WORKSPACE/solidcraft-metrology\.venv312
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m pip install -r requirements.txt
```

Installed and used: cadquery 2.8.0, OCP 7.9.3.1, trimesh 5.2.2, numpy 2.5.5.
PrintProof3D 0.6.2 is built separately from source at
`6f29b4bf52aeab3b19b9e754d999fe9272bd60c8` with `cargo build --release`.

## Commands

```
# 1. Self-test: synthetic fixtures with known analytic answers and negative controls.
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli selftest --outdir WORKSPACE/solidcraft-metrology\self-test

# 2. Measure a case file (copies of artifacts, never modified).
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli measure --config <cases.json> --outdir <outdir>

# 3. Render the report.
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.report --results <outdir>\metrology-results.json --out <outdir>\metrology-report.md

# 4. Self-test the breadth verifier, then measure breadth cases.
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli selftest-breadth --outdir WORKSPACE/solidcraft-metrology\self-test-breadth
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli breadth --config <cases.json> --outdir <outdir>
```

Run all three from `WORKSPACE/solidcraft-metrology\harness` so that
`metrology` is importable, or add the harness directory to `PYTHONPATH`.

## Case file

```json
{
  "cases": [
    {"id": "plate-5mm", "diameter_mm": 5.0,
     "stl": ".../plate-5mm.stl", "step": ".../plate-5mm.step"}
  ],
  "printproof3d": {
    "exe": ".../printproof3d.exe",
    "repo": ".../PrintProof3D",
    "printer": ".../profiles/metrology_printer.json",
    "material": ".../profiles/metrology_material.json"
  },
  "not_performed": ["free text: every check this run did not do"]
}
```

## Breadth cases

A breadth case declares exactly what should be checked. Anything not declared
is not established, not assumed.

```json
{
  "id": "bracket-01",
  "stl": ".../bracket.stl",
  "step": ".../bracket.step",
  "expected_components": 1,
  "envelope_mm": [120.0, 80.0, 12.0],
  "envelope_tolerance_mm": 0.05,
  "dimensions": [
    {"name": "bore_diameter", "kind": "hole_diameter", "nominal_mm": 8.0,
     "tolerance_mm": 0.05, "near_xy": [30.0, 20.0]}
  ],
  "volume_reference": {
    "value_mm3": 101234.5,
    "source": "producer-declared analytic value (report section 3)",
    "relative_tolerance": 0.005,
    "applies_to": ["stl", "step"]
  },
  "require_step": true
}
```

Rules:

* STL: closed surface, every undirected edge twice, consistent outward
  orientation, no degenerate triangles, component count, envelope, named
  dimensions, volume (signed, divergence theorem).
* STEP: solids reopened in CadQuery/OCP, component count, envelope, B-rep
  volume, cylindrical faces for named diameters.
* `volume_reference.source` is echoed in the output next to the measured value,
  so the reference is named, not implied.
* A check whose reference is missing or unusable is reported as
  `not established` (`null`), the artifact verdict is `INCOMPLETE`, and the
  case can never be `PASS`. A required STEP that is absent is also
  `INCOMPLETE`.
* Supported dimension kinds: STL `hole_diameter`, `extent`; STEP
  `cylinder_diameter`. An unsupported kind is `not established`, never a pass.
* `expected_components` is measured as connected bodies in the STL and solids
  in the STEP. A two-body assembly must declare `2`.
* Tolerances default to 0.05 mm (envelope, dimension) and 0.5% (volume) only
  when the case does not declare them; every check records whether its
  tolerance came from the case or from the harness.

## Method decisions

* STL numbers come from this harness's own numpy code. trimesh is a cross-check
  only and cannot change a verdict.
* Vertex welding tolerance is 1e-6 mm. Section planes are inset 0.001 mm from
  the bottom and top faces so no vertex lies on the plane.
* The "measured bore diameter" used for the tolerance check is the mean
  least-squares circle fit to the section loop at each face. The report also
  shows vertex diameter min/max/mean/std/percentiles, the area-equivalent
  diameter and the inscribed diameter. For a tessellated bore the inscribed
  diameter is smaller than nominal by the chord sagitta; that is documented
  rather than silently corrected.
* STEP is measured in OpenCascade through CadQuery/OCP, not SolidCraft. If OCP
  is unavailable the harness parses `CYLINDRICAL_SURFACE` and
  `AXIS2_PLACEMENT_3D` text and marks envelope, volume and B-rep topology as
  not established. That fallback is not a full B-rep validation.
* PrintProof3D output is recorded verbatim as its own result. A missing report
  is a distinct outcome and is never a pass.
* Tolerances: diameter ±0.05 mm and volume ±0.5% come from the assignment.
  Envelope ±0.05 mm and bore centre ±0.05 mm are harness choices because the
  assignment states the target without a numeric tolerance; the report says so.

## Self-test

`synthetic.py` builds a closed 50 x 50 x 10 mm plate minus a centred 48-gon
prism whose volume is known exactly, plus four negative controls: an open
surface, a bore 1 mm off centre, a 4.9 mm bore declared as 5 mm, and a second
disconnected component. The self-test passes only when the two good fixtures
pass every check with the known volume and diameter, and each negative control
is rejected. `make_synthetic_step.py` adds CadQuery-generated STEP fixtures so
the STEP reader is exercised before real artifacts exist.

`selftest-breadth` builds a two-box assembly, a bracket with a 6 mm bore, a
5.5 mm variant declared as 6 mm, a block with no volume reference, an open
assembly, and a CadQuery two-solid STEP. It must return PASS for the good
fixtures, FAIL with the intended check for the wrong component count, wrong
diameter, wrong envelope, wrong volume reference and open surface, and
INCOMPLETE when a reference or a required STEP is missing.

## Known limits

* This is a geometric measurement, not a manufacturing or material check.
* No native SolidCraft document is inspected here.
* The harness does not run SolidCraft and does not verify how the artifact was
  produced.
* Breadth references come from the case file. The harness compares against the
  stated value and names it; it does not invent a reference when none is given.
* Breadth `hole_diameter` uses the same section fit as the plate and expects a
  z-normal through-hole. Blind or side holes need a declared `at_z_mm` and are
  not covered by the self-test.
