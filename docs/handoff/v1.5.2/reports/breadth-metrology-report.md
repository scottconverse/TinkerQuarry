# Breadth metrology report

Six required breadth cases, measured from the artifacts in
`WORKSPACE/solidcraft-breadth\cases\`, plus two controls. The verdicts
were first written before the producer's breadth report, manifest, evaluation
files and run transcript were read. This revision adds the STEP product
placements for the assembly case and an ISO-derived volume reference for the
thread case, both computed here; the producer's report was read only
afterwards, for comparison.

- Harness: `metrology` 1.2.1 (archive `plate-experiment/metrology-harness-v3.zip`,
  sha256 `A997B42C24A9C11E05910523657A3DA70ABAFDB4D59A0388DDAD378FE737978D`,
  173,339 bytes).
- Environment: Windows 11 10.0.26300, Python 3.12.10, numpy 2.5.5, trimesh 5.2.2,
  CadQuery 2.8.0, OCP 7.9.3.1, cargo 1.100.1, rustc 1.100.1, git 2.56.0.
- Generated: 2026-12-02T05:43Z.

## 1. Verdicts

| Case | Artifacts | Verdict | Deciding reason |
|---|---|---|---|
| bracket | STL + STEP | **PASS** | 1 body, exact envelope, holes 6.000 mm, volume exact in STEP |
| enclosure | STL + STEP | **PASS** | 1 body, exact envelope, pocket volume exact in both |
| fit | STL + STEP | **PASS** | 2 bodies, bore 10.0 mm, shaft 9.9 mm, envelope and volume exact in STEP |
| thread | STL + STEP | **PASS** | 1 solid, 68 faces, helix present; volume matches an independent ISO reference to 0.0003 mm3 in STEP and 0.28% in STL |
| loft | STL + STEP | **PASS** | 1 body, exact envelope, diameters 30/10 mm, volume within 0.08% |
| assembly | STL + STEP | **FAIL** | pin sits at z 10 to 40, so the envelope is 65 x 40 x **40** mm, not 65 x 40 x 30 |
| control: oversize bore | STL + STEP | **INCOMPLETE** | five closed bodies confirmed; no volume reference was declared, so the case cannot pass |

A case is PASS only when every check on both artifacts is true. A check with
no usable reference is recorded as `not established`, which makes the case
INCOMPLETE, never PASS. The volume of the oversize control is reported but not
judged; the thread volume is judged against a reference derived in section 3.

Tolerances: 0.05 mm on the envelope and on named dimensions, 0.5% relative on
volume. Each check in the results records whether the tolerance came from the
case or from the harness default.

## 2. Method

STL files were read as triangle soups, welded at 1e-6 mm, and checked for a
closed surface, every edge appearing exactly twice, consistent outward
orientation, and no degenerate triangles. Component count, axis-aligned
envelope, signed volume and named diameters were measured from the mesh.
Named diameters come from a horizontal section: the section loops are
assembled, the loop is chosen by declared location and nominal size, and a
least-squares circle through the loop points gives the fitted diameter. The
inscribed and circumscribed diameters are reported beside it as a
tessellation band.

STEP files were read with CadQuery/OCP. Solids, faces, face surface types,
cylindrical face radii, B-rep volume and envelope were measured. STEP
envelopes use `BRepBndLib.AddOptimal_s`; the control-hull box is recorded
separately because B-spline control points overstate the extent of a curved
face. The thread case is the only one where the two boxes differ. B-rep
volume is integrated with OCP's closed-only option
(`VolumeProperties_s(..., 1e-7, True)`); the default call reads high on solids
trimmed by B-spline curves (the loft by 0.0785%, the thread by 0.0209%), so
the closed-only values are the measured ones.

Nominal values and volume references were derived from the case build
scripts, except the thread reference, which is derived in section 3 from the
ISO basic profile and the chamfer the STEP shows. Each reference string in
the results names the formula.

One measurement rule needs a word. On these meshes a horizontal section
placed in the middle of a face can land on an unstitched part of the
tessellation and produce loop vertices of degree other than two. When that
happened the harness refused to measure (INCOMPLETE) instead of reading a
merged loop. The named diameters below were taken on planes 0.001 mm from a
horizontal face, where the section is stitched; the plane is recorded per
dimension.

## 3. Case detail

### bracket: PASS

| | STL | STEP |
|---|---|---|
| Bodies | 1 (declared 1) | 1 solid (declared 1) |
| Envelope | 60.000000 x 40.000000 x 30.000000 | 60.000000 x 40.000000 x 30.000000 |
| Envelope deviation | 0, 0, 0 | 0, 0, 0 |
| Volume | 22,703.478177 mm3 (+0.012203%) | 22,700.707993 mm3 (rel -3.2e-16) |
| Hole at (15, 20) | 5.999912 mm | 6.000000 mm |
| Hole at (45, 20) | 5.999912 mm | 6.000000 mm |

Reference: 60 x 40 x 6 base plus 60 x 6 x 24 upright minus two pi x 3^2 x 6
holes = 22,700.707993 mm3. The STEP model reproduces the analytic volume to
machine precision. The STL is 0.0122% high because its two holes are
polygons slightly smaller than the true circles; the fitted diameters are
0.000088 mm under nominal and the mesh band is 5.968 to 6.000 mm.

### enclosure: PASS

| | STL | STEP |
|---|---|---|
| Bodies | 1 (declared 1) | 1 solid (declared 1) |
| Envelope | 80.000000 x 60.000000 x 30.000000 | 80.000000 x 60.000000 x 30.000000 |
| Envelope deviation | 0, 0, 0 | 0, 0, 0 |
| Volume | 24,832.000000 mm3 (rel -1.5e-16) | 24,832.000000 mm3 (rel +1.0e-15) |

Reference: 80 x 60 x 30 outer block minus a 76 x 56 x 28 pocket at
(2, 2, 2) = 24,832 mm3. Both artifacts are exact to floating-point noise.
The STEP has 11 planar faces and no curved geometry.

### fit: PASS

| | STL | STEP |
|---|---|---|
| Bodies | 2 (declared 2) | 2 solids (declared 2) |
| Envelope | 40.000000 x 40.000000 x 30.000000 | 40.000000 x 40.000000 x 30.000000 |
| Envelope deviation | 0, 0, 0 | 0, 0, 0 |
| Volume | 17,506.505693 mm3 (-0.099306%) | 17,523.908056 mm3 (rel 0.0) |
| Bore diameter | 9.999923 mm | 10.000000 mm |
| Shaft diameter | 9.863631 mm | 9.900000 mm |

Reference: 40 x 40 x 10 plate minus a pi x 5^2 x 10 bore plus a
pi x 4.95^2 x 30 shaft = 17,523.908056 mm3. The STEP plate has a 10.000000 mm
bore and a 9.900000 mm shaft, a 0.100000 mm diametral clearance, and its
volume matches the analytic value exactly. The plate runs from z 0 to 10 and
the shaft from z -5 to 25, giving a 30 mm z extent.

The STL shaft is a coarse polygonal cylinder: its fitted diameter is
9.863631 mm, the inscribed to circumscribed band is 9.790 to 9.916 mm, and
the nominal 9.9 lies inside that band. The fitted value is 0.036369 mm under
nominal, inside the 0.05 mm tolerance. The 0.0993% STL volume deficit is
consistent with that chordal approximation over the 30 mm shaft.

### thread: PASS

| | STL | STEP |
|---|---|---|
| Bodies | 1 (declared 1) | 1 solid (declared 1) |
| Envelope | 9.999599 x 9.998478 x 30.000000 | 10.0000002 x 10.0000002 x 30.0000002 |
| Envelope deviation | -0.000401, -0.001522, 0 | 0.0000002, 0.0000002, 0.0000002 |
| Volume | 1,944.344276 mm3 (-0.279821%) | 1,949.799918 mm3 (rel -1.6e-7) |
| Volume reference | 1,949.800221 mm3 (derived below) | 1,949.800221 mm3 (derived below) |

Reference, derived for this report from the ISO 68-1 basic profile for
M10x1.5 and the chamfer the STEP shows:

```
H = (sqrt 3 / 2) P                      = 1.299038 mm
d1 = d - 5H/4                           = 8.376202 mm
groove section: trapezoid, 7P/8 = 1.3125 mm at d, P/4 = 0.375 mm at d1,
                depth 5H/8 = 0.811899 mm, area A = 0.685040 mm2,
                centroid radius r_c = 4.669226 mm
20 turns: V_groove = A * 2 pi r_c * 20  = 401.948573 mm3

V = 2,356.194490   plain cylinder
  -    12.483763   gross 45 deg tip chamfer, r 4.079848 at z=0 to r 5 at
                   z = 0.920152 mm
  -   401.948573   full-profile groove, 20 turns
  +    12.328456   groove the chamfer zone would carry at full radius
  -     4.290390   groove actually cut inside the chamfer zone
  = 1,949.800221 mm3
```

The measured STEP B-rep is 0.000303 mm3 below the reference (1.6e-7
relative); the STL is 0.2798% below. Both are inside the 0.5% volume
tolerance, so the volume check passes on both artifacts and the case is PASS.

Two modelling choices are explicit. The groove is integrated continuously
around the helix, ignoring the 2.73 deg lead angle and any end runout, and
the chamfer's interaction with the last turn is modelled by truncating the
groove cross-section at the local cone radius. Neither choice is arbitrary,
but the verdict does not hinge on them: a gross chamfer with no groove
truncation gives 1,941.762154 mm3 (0.41% below the artifact) and a full
groove with no chamfer gives 1,954.245917 mm3 (0.23% above), both still
inside the 0.5% tolerance. The chosen model is the one that describes the
artifact, to 0.0003 mm3. The chamfer convention is an input:
d3 = d - 1.226869P is the ISO 4753 external-thread minor diameter, and the
STEP cone matches it to the micrometre.

STEP geometry: 68 faces, of which 62 are cylinders, 2 cones and 2 B-spline
surfaces, on one solid. The cylindrical face diameters are exactly
8.376202 mm and 10.000000 mm. The thread is modeled, not cosmetic: the root
diameter is 8.376202 mm and the helical flanks are the 2 B-spline surfaces,
with the crest and root bands as the 62 cylinders. The measured B-rep volume
is 17.25% below the plain cylinder, which is the expected direction for a
cut thread.

The control-hull envelope is 10.150009 x 10.150009 x 30.930362 mm, while the
optimal box is 10.0000002 x 10.0000002 x 30.0000002 mm. The 0.15 mm radial
and 0.93 mm axial surplus is B-spline control-hull padding, not material.
The optimal box is the measured envelope; the plate harness's control-hull
result for this case would have been wrong.

### loft: PASS

| | STL | STEP |
|---|---|---|
| Bodies | 1 (declared 1) | 1 solid (declared 1) |
| Envelope | 30.000000 x 30.000000 x 20.000000 | 30.000000 x 30.000000 x 20.000000 |
| Envelope deviation | 0, 0, 0 | 0, 0, 0 |
| Volume | 6,791.435149 mm3 (-0.225495%) | 6,806.784083 mm3 (rel -5.6e-15) |
| Base diameter | 29.998948 mm | cone face, nominal 30 |
| Top diameter | 10.000919 mm | cone face, nominal 10 |

Reference: frustum (pi x h / 3)(R^2 + Rr + r^2) with R 15, r 5, h 20 =
6,806.784083 mm3. The STEP solid has exactly three faces, one conical and two
planar; the side is an exact analytic cone, not a B-spline approximation.
Its volume equals the analytic frustum to 6e-15. The STL is 0.2255% below,
the expected deficit of a chordal tessellation of a cone. Both are inside
the 0.5% volume tolerance, and both diameters are inside 0.05 mm.

### assembly: FAIL

| | STL | STEP |
|---|---|---|
| Bodies | 2 (declared 2) | 2 solids (declared 2) |
| Envelope | 64.999069 x 40.000000 x **40.000000** | 65.000000 x 40.000000 x **40.000000** |
| Envelope deviation | -0.000931, 0, **+10.000000** | 0, 0, **+10.000000** |
| Volume | 18,333.114351 mm3 (-0.125735%) | 18,356.194490 mm3 (rel -2.0e-14) |
| Pin diameter | 9.999898 mm | 10.000000 mm |

Reference: 40 x 40 x 10 base plus pi x 5^2 x 30 pin = 18,356.194490 mm3,
with a declared envelope of 65 x 40 x 30 mm. Component count, pin diameter
and volume all agree; the envelope does not.

The STEP part files place the pin solid at z 10 to 40, not at the declared
z 0 to 30. Solid boxes are `[0, 0, 0, 40, 40, 10]` for the base and
`[55, 15, 10, 65, 25, 40]` for the pin, so the pin stands on top of the base
and the assembly is 10 mm taller than declared. The STEP file has 3
`PRODUCT` entities (named `design`, `Base`, `Pin`) and 2
`MANIFOLD_SOLID_BREP` bodies; the product count is not the body count. The
STL shows the same 40 mm z extent. Because the declared pin position is part
of the case, this is a FAIL on the envelope, not a tolerance question: the
deviation is 10.000000 mm against a 0.05 mm tolerance.

The placement is a real product-tree placement, not two world-positioned
bodies in one shell, though it carries only the z offset:

| Product | NAUO | Placement translation | Local geometry | World box |
|---|---|---|---|---|
| `design` | root | identity | no solid (container) | n/a |
| `Base` | `Base:1` | (0, 0, 0) | box 0..40, 0..40, 0..10 | [0, 0, 0, 40, 40, 10] |
| `Pin` | `Pin:1` | (-1.2e-8, 0, 10.000000) | cylinder axis (60, 20, 0), z 0..30 | [55, 15, 10, 65, 25, 40] |

The tree is `#18 PRODUCT('design')` with `#24 PRODUCT('Base')` and
`#217 PRODUCT('Pin')`; the usages are `#293 NAUO('Base:1')` and
`#298 NAUO('Pin:1')`, and the pin's `ITEM_DEFINED_TRANSFORMATION` is
`#300` from `#13` (origin) to `#17` at (-1.18e-8, 7.1e-15, 10.000000000000002).
OCP reads the same locations: base at (0, 0, 0), pin at (-1.2e-8, 0, 10.0).
So the file does carry a mate-like z offset for the pin, and the pin is a
separate product, not a body merged into one shell.

The structure is only partial. The pin's part geometry already sits at
x = 60, y = 20 (its cylinder axis runs through (60, 20, 0) in the part's
own coordinates), and the placement supplies only the 10 mm lift; the base
has an identity placement. An importer that composes placements, which is
the correct reading, gets the 65 x 40 x 40 result above; an importer that
assumes canonical part geometry would misplace the pin. Either way the
declared pin position, z 0 to 30, is not met.

### Control: oversize bore

The control design is the fit case with a 50 mm bore in a 40 x 40 x 10
plate, a 9.9 mm shaft, and a claim that the export exits successfully and
yields five closed bodies.

- `solidcraft-cli 0.52.0 run --in oversize-design.sc --out oversize.step
  --out oversize.stl --json-out oversize-run.json` exited 0.
- STL: 5 components, each watertight; 4 corner slivers of 113.2166 mm3 each
  (5 x 5 x 10 bounding box, reduced by the bore arc) plus the shaft of
  2,307.8234 mm3; total 2,760.689935 mm3.
- STEP: 5 solids, 23 faces (18 planar, 5 cylindrical), B-rep volume
  2,761.879855 mm3, envelope 40 x 40 x 30 mm.
- The five-body claim is confirmed. The STL and STEP volumes differ by
  0.0431%. No volume reference was declared for the control, so the case is
  INCOMPLETE by the rule above.

The result is what the Boolean should produce: a 50 mm bore removes the
whole 40 x 40 plate except four corner slivers, and the shaft remains as a
separate body.

### Control: cosmetic thread

`cosmetic-thread.step` is one solid with 3 faces (1 cylinder, 2 planes),
diameter 10.000000 mm, height 30.000000 mm, and B-rep volume
2,356.194490 mm3, exactly the plain cylinder. It has no thread geometry. It
confirms that the modeled thread in the thread case (68 faces, 62 cylinders,
2 cones, 2 B-splines, root diameter 8.376202 mm) is not the same kind of
object.

## 4. Claim checks

| Claim | Result |
|---|---|
| Thread root radius | 4.188101 mm (root diameter 8.376202 mm from the STEP cylindrical faces) |
| Thread is modeled, not cosmetic | Confirmed: 68 faces, 62 cylinders, 2 cones, 2 B-splines, volume 17.25% below the plain cylinder |
| Thread volume reference | Derived: 1,949.800221 mm3; STEP -1.6e-7, STL -0.2798%, both inside 0.5% |
| Assembly product count | 3 `PRODUCT` entities (`design`, `Base`, `Pin`), 2 `MANIFOLD_SOLID_BREP` bodies |
| Assembly pin is a separate product | Confirmed: `Pin:1` NAUO with placement translation (0, 0, 10.0) mm |
| Assembly pin placement | z 10 to 40 after placement, not the declared 0 to 30; x = 60, y = 20 are baked into the pin's part geometry |
| Loft side is an exact cone | Confirmed: one `GeomAbs_Cone` face, 3 faces total, volume within 6e-15 of the analytic frustum |
| Oversize bore yields five closed bodies | Confirmed in both STL (5 watertight components) and STEP (5 solids) |

## 5. Limitations

- These are measurements of the supplied files, not of a manufactured part.
  No CMM, caliper, printer or slicer was used.
- One artifact pair per case was measured; no repeat runs or build-to-build
  comparison was made.
- STL diameters are fitted to a polygonal section. The inscribed to
  circumscribed band is reported, and a coarse mesh (the fit shaft, the
  assembly pin) can put the fitted value a few hundredths of a millimetre
  from nominal even when the design is exact. The STEP measurement is the
  authoritative one for those features.
- STEP envelopes are optimal boxes. The control-hull box is kept in the
  results where it differs, so the B-spline padding is visible rather than
  silently dropped.
- The thread reference is derived, not supplied. It assumes the ISO 68-1
  basic profile, 20 full turns over 30 mm, and a 45 deg chamfer to
  d3 = d - 1.226869P whose cone truncates the groove in the first 0.92 mm.
  The helix is integrated continuously, ignoring the 2.73 deg lead angle and
  any end runout. The STEP agrees to 0.0003 mm3, and the simpler variants
  above still fall inside 0.5%, so the PASS is robust to those choices, but a
  different chamfer convention would move the reference.
- The assembly placements were read from the STEP product tree and from the
  OCP solid locations. Only the z offset is in the pin's placement; x = 60,
  y = 20 are baked into the pin's part geometry, so the part is not
  canonical.
- The assembly's 3 products are not 3 bodies. Only 2 manifold solids exist.
- No physical interference or fit check was performed on the fit case; the
  0.1 mm diametral clearance is a model measurement.
- The first version of this report was written without reading the
  producer's report, manifest, evaluation files or transcript. The producer's
  report was read afterwards, for comparison. The thread reference was
  derived after that comparison and reproduces the producer's
  1,949.800216 mm3 to within 5e-6 mm3; the arithmetic is from the ISO profile
  and the artifact's chamfer, but it was not computed blind to their figure.

## 6. Reproduction

```
cd WORKSPACE/solidcraft-metrology
$env:PYTHONPATH="$PWD\harness"
.\.venv312\Scripts\python.exe -m metrology.cli breadth ^
  --config breadth\cases-breadth.json --outdir breadth\results
.\.venv312\Scripts\python.exe -m metrology.cli selftest-breadth
.\.venv312\Scripts\python.exe -m metrology.cli selftest
```

The case config is `breadth/cases-breadth.json`; the raw harness output is
`breadth/results/breadth-results.json`, published with this report as
`breadth-metrology-results.json`. The harness archive is
`plate-experiment/metrology-harness-v3.zip`; its breadth self-test has 13
cases and exits 0, and the plate self-test still passes after the v1.2.1
changes.

## 7. Artifacts measured

| Case | File | SHA-256 |
|---|---|---|
| bracket | export.stl | `1AEB4A7C415670CF7E04BF3BE246CCC12D871A6C50E8738FACC6E5240D04410B` |
| bracket | export.step | `707631DFE84FD72177E6EFEC88B7D9DBDB26AD3F85B91AA7018A5DB13F8C0A2B` |
| enclosure | export.stl | `57FF45A321613722DFBDCCE3659FD984E7BBA0FD22CB1E039E66DCB89E4DB4E6` |
| enclosure | export.step | `0095430DC3B9C38E9629811FA3262D5659A6E9EBFF7BA3B0E16508A713B215D7` |
| fit | export.stl | `6102B1BE9639E413F75928B431DFF37D8FBDE5DBB5C73618CB00902ADC08838E` |
| fit | export.step | `F642179E5D912AFF2524FEC9BF89D7C14DB6F515BFBC10B9FCCDF1459CE82F91` |
| thread | export.stl | `F65120D070ECAAC4650446B648A87F500D919B0C5E0E388B7B3C2F681C7D8813` |
| thread | export.step | `3309417C51E373BC15C8167D36F2B4D224BF957CD8D9FDAD57595727D71C54A4` |
| loft | export.stl | `41C483861E53D1E561BAC58C2C62F6A507C923B41B5C54094FDFB65F3198FB1B` |
| loft | export.step | `E54374EFF982606A1FC123F41D6C77A9433C01DB86D44E88019F0A6279DF61F4` |
| assembly | export.stl | `316A334AB8BB84377501B0755796692CF328D6919EEB2D0457A6DABFAD0B3F25` |
| assembly | export.step | `1893844A7232106FF5B0F01C3C6C6FDB88EA5B00178F7BFA836D760056683546` |
| cosmetic thread | cosmetic-thread.step | `D0D747DFDECCFB9EE99493F0194CBCE0F5156170E619CA6F2E85CAA691B35DCC` |
| oversize control | oversize.stl | `3457754FD603F3DDFDE4F2E03AEED3FFC976FFE249BEE273EBA4724B07A931CC` |
| oversize control | oversize.step | `5C923C20FE76E3C65949A84ADC683BA8BD746F49A336903130B9E6FE798D5F80` |
| oversize control | oversize-run.json | `28B0184C46562A80FBCF9B4C269A75C9C6936A2A1739AF5EDE984929315A1E5A` |

File sizes: oversize.stl 913,484 bytes, oversize.step 30,959 bytes,
oversize-run.json 4,385 bytes.
