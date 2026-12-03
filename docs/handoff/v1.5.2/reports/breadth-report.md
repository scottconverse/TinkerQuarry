# SolidCraft v0.52.0 breadth pass

Date: 2026-12-01
Pin: `v0.52.0` (`4ae1032cb75d15c45d07621107834ada04294aa7`)
CLI: `solidcraft-cli 0.52.0`, Windows x64, sha256 `9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`
Document format: `solidcraft/75`; container `solidcraft-container/1`; 994 commands in the registry.
Root: `WORKSPACE/solidcraft-breadth`

## Verdict

All six breadth cases are **supported**. Every case built, saved cache-free, cold-reopened in a fresh process, exported STEP and STL, and was measured by the case harness; independent verification is reported separately by the metrology workstream. The harness ran **199 checks: 199 passed, 0 failed**.

## Correction (2026-12-02)

The first published version had two review findings. Both are corrected here.

1. **Assembly script did not contain the mate.** `cases\assembly\build-script.json` placed the pin at z=0, and the seating mate was applied by a separate `exec` call. The delivered artifact had the pin at z=10..40, so the shipped script alone could not rebuild it. The script now contains the mate as its last command:

   ```json
   {"command": "assembly.constraint.create",
    "params": {"type": "distance", "a": {"face": [20, 20, 10]},
               "b": {"face": [60, 20, 0]}, "offset": "0 mm", "name": "Seat"}}
   ```

   The case was rebuilt from that script, saved cache-free, cold-reopened and re-exported. Declared envelope: `0,0,0 – 65,40,40`. Resulting pin z-range: `10.0 – 40.00000000000001` (x `54.99999998818249 – 64.9999999881825`). The design and export hashes are identical to the earlier artifact; only the build script changed, and it now reproduces the artifact in one `run`.

2. **Thread STEP counts mixed faces and surfaces.** The STEP has **68 advanced faces: 62 cylindrical, 2 conical, 2 planar, 2 B-spline**. It contains **43 cylindrical surface entities, 1 conical surface, 2 planar surfaces, 2 B-spline surfaces**. The earlier table's `43 cylinders, 1 cone, 4 B-splines` were surface-entity counts, not face counts; the B-spline count is also corrected from 4 to 2. The table and case 4 now distinguish the two levels.

| Case | Status | Bodies | B-rep volume (mm³) | Reference | Envelope (mm) | STEP | STL volume error | Checks | Warnings |
|---|---|---|---:|---|---|---|---:|---:|---:|
| Bracket with mounting holes | supported | 1 | 22700.707993 | 60×40×6 base + 60×6×24 upright − 2 × d6 holes | 0,0,0 – 60,40,30 | 21,449 B, 10 faces, 2 cylinders, 1 solid | +0.012% | 33/33 | none |
| Enclosure with wall and pocket | supported | 1 | 24832.000000 | 80×60×30 − 76×56×28 pocket | 0,0,0 – 80,60,30 | 17,033 B, 11 faces, 1 solid | 0.000% | 31/31 | none |
| Precision fit, bore + shaft | supported | 2 | 17523.908056 | plate 40×40×10 − d10 bore (15214.601837) + shaft d9.9×30 (2309.306220) | 0,0,−5 – 40,40,25 | 15,410 B, 10 faces, 2 solids | −0.099% | 39/39 | none |
| Modeled M10×1.5 thread | supported | 1 | 1949.800216 | d10×30 cylinder 2356.194490 minus the modeled profile | −5,−5,0 – 5,5,30 | 722,608 B, 68 faces (62 cylindrical, 2 conical, 2 planar, 2 B-spline) | −0.280% | 33/33 | 9 STL tessellation notes |
| Lofted frustum d30 → d10 | supported | 1 | 6806.784083 | π·h/3·(R²+Rr+r²), h=20, R=15, r=5 | −15,−15,0 – 15,15,20 | 6,973 B, 3 faces, 1 cone, 1 solid | −0.225% | 28/28 | none |
| Two-body assembly | supported | 2 | 18356.194490 | base 16000 + pin 2356.194490; distance mate in `build-script.json` | 0,0,0 – 65,40,40 | 14,863 B, 9 faces, 2 solids, 3 products | −0.126% | 35/35 | none |

`Status` is for the six requested cases. Two deliberately invalid controls are reported separately; they are not counted as case failures.

## Method

Each case has its own fresh directory under `cases\<case>`. Every CLI invocation is a separate process, started without a window and without a shell. The sequence is:

1. `run build-script.json --save build-saved.sc --results --json-out run-results.json`.
2. `exec --in build-saved.sc file.save_as {"path":"design.sc","cache":false,"overwrite":true}`.
3. Cold reopen: `eval --in design.sc --json-out eval.json`.
4. Per-body `model.faces`, plus `inspect.measure` on every bore, shaft and hole face.
5. `file.export_step` to `export.step`; `file.export_stl` with a 0.05 mm chord to `export.stl`.
6. Separate STL measurement with the harness's `measure_stl.py` (bounds, signed volume, edge incidence, canonical geometry hash).
7. STEP entity counts, repeat export to the same path, document format check via `textconv`, and signature status via `file.verify`.
8. Checks on body count, closure, volume against a closed-form reference, envelope, named parameters after reopen, and case-specific dimensions.

Design documents are history-only and small (666–1332 bytes); the cold reopen rebuilds the geometry from the timeline. The full per-step argv, PID, exit status and stdout/stderr are in each case's `commands.log`.

These six cases are one build each, not three repeats. Repetition and canonical-mesh comparison belong to the 15-case benchmark; this breadth pass does not claim them.

## Case results

### 1. Bracket with mounting holes — supported

Geometry: base 60×40×6, upright 60×6×24 at y=34, two d6 through-holes at (15,20) and (45,20). Named dimensions: `plate_w`, `plate_d`, `base_t`, `wall_t`, `upright_h`, `hole_d`. The upright is joined into the base; the holes are cut by extruding a two-circle sketch through `base_t`.

Measured: one closed body; volume `22700.707993412303 mm³` against analytic `22700.7079934123` (relative error < 1e-15); envelope `0,0,0 – 60,40,30`; hole faces radius 3.0 at x=15 and x=45, each measured diameter 6.0; STEP has 10 faces and 2 cylindrical surfaces; STL is closed with 2538 triangles and volume +0.012% above the B-rep (faceted bore removes slightly less material). No warnings. Nothing skipped within scope; fillets, counterbores and hole callouts were not exercised.

### 2. Enclosure with wall thickness and interior pocket — supported

Geometry: 80×60×30 outer solid, open-top pocket 76×56×28 starting at (2,2,2), leaving 2 mm walls and a 2 mm floor. Named dimensions: `enc_w`, `enc_d`, `enc_h`, `wall_t`, with the pocket expressions `enc_w - 2 * wall_t`, etc. The pocket is a box cut, not `solid.shell`.

Measured: one closed body; volume `24832.000000 mm³`, exact against analytic `24832`; envelope `0,0,0 – 80,60,30`; face areas confirm the walls: outer +x 1800 at x=80 vs inner 1568 at x=78, outer −x 1800 at x=0 vs inner 1568 at x=2, outer ±y 2400 at y=0/60 vs inner 2128 at y=2/58, pocket floor 4256 at z=2, top rim 544 at z=30. STEP has 11 planar faces, one solid; STL is closed with 672 triangles and volume identical to the B-rep. No warnings. `solid.shell`, fillets and wall-thickness analysis were not exercised.

### 3. Precision fit, bore + matching shaft — supported

Geometry: 40×40×10 plate with a d10 bore at (20,20); shaft d9.9 × 30 on the same axis, z=−5…25, passing through the plate. Named dimensions: `plate_w`, `plate_d`, `plate_t`, `bore_d`, `clearance` (0.1 mm), `shaft_d = bore_d - clearance`, `shaft_h`. The shaft is a separate body, not unioned.

Measured: exactly two closed bodies. Plate volume `15214.601836602551 mm³` against analytic `16000 − π·25·10`; shaft `2309.3062198375183 mm³` against analytic `π·4.95²·30`. Bore diameter 10.0, shaft diameter 9.9, diametral clearance 0.09999999999999964, common x,y = (20,20), both axes +Z. Envelope `0,0,−5 – 40,40,25`; the shaft spans z −5…25 and therefore passes through the full plate thickness. STEP has 2 solids in one product (bodies, not components); STL is closed with 3276 triangles, volume −0.099%. No warnings. Tolerance analysis/FEA, an assembly fit solve and surface finish were not exercised.

Negative control (not a case failure): a second build with `bore_d` = 50 mm on the same 40 mm plate and a 9.9 mm shaft exited 0 with **no warnings** and produced **5 closed bodies** — four plate corner pieces (113.143 mm³ each) plus the shaft. This is the same silent-split behaviour seen with the 60 mm bore on the 50 mm plate. The body-count gate fails it; the exit status does not.

### 4. Thread — supported, with an STL tessellation caveat

The command registry has `solid.thread`; the case uses a d10 × 30 cylinder and `designation: "M10"`, `modeled: true`, `extent: "full"`, `tip: "start"`, starting from the free bottom end. This is a real modeled thread, not an annotation.

Measured: one closed body. The modeled thread leaves 62 cylindrical crest/root bands. Major radius is 5.0 mm; root radius is 4.188101 mm, matching the documented ISO 68-1 basic root `d − 5H/4` for M10×1.5 (`H = P√3/2`). The face-band centroids step by 1.4999999999999982 mm, confirming the 1.5 mm coarse pitch. Volume is `1949.800215877297 mm³` versus `2356.194490192346` for the plain cylinder: `406.394274315048 mm³` removed. A Pappus calculation for 20 turns of the ISO basic trapezoid gives `401.9485729421725 mm³`; the remaining `4.4457 mm³` is the ISO 4753 tip chamfer.

STEP is 722,608 bytes. Its **68 advanced faces are 62 cylindrical, 2 conical, 2 planar and 2 B-spline**. At the surface-entity level it contains **43 cylindrical surfaces, 1 conical surface, 2 planar surfaces and 2 B-spline surfaces**; the 43/1/4 figures are surface entities, not faces. For comparison, the cosmetic thread has 3 faces and 5,442 bytes. The B-rep exposes 7 top-level faces while the kernel reports 68. STL is closed, 18,676 triangles, volume −0.280%.

The only warnings are STL tessellation notes, not modeling failures: 9 thread faces have a smallest facet angle between 2.78° and 18.62°, short of the 25° target, stopped by `Narrow`, `Corner` or `Rounds`. The mesh is still closed and the volume is within 0.28%; do not use a thread STL for precision metrology without a finer chord.

Controls: a cosmetic thread (`modeled: false`, no tip) leaves the geometry exactly at `2356.1944901923443 mm³` and lists one `model.threads` entry (M10, metric, pitch 1.5, external, start 0, end 30). Asking for `tip: "start"` on that cosmetic thread is refused verbatim: `error: step 4 (solid.thread): a chamfered tip is cut only on a modelled thread`.

Not exercised: left-hand and multi-start threads, other thread forms, tapped holes, `ease_out` runout, and text-parameter thread designations.

### 5. Curved/lofted part — supported

Geometry: circular section d30 at z=0 lofted to d10 at z=20. Named dimensions: `loft_d1`, `loft_d2`, `loft_h`. Both sections are sketches on XY, the second offset by `loft_h`.

Measured: one closed body; volume `6806.784082777884 mm³` against the exact frustum `π·20/3·(15²+15·5+5²) = 6806.784082777884`; envelope `−15,−15,0 – 15,15,20`; cap areas `π·225 = 706.858347` and `π·25 = 78.539816`; STEP has exactly 3 faces: 2 planar caps and 1 conical side, no B-spline approximation. STL is closed with 2176 triangles and volume −0.225%. No warnings. Guide rails, multi-section lofts, sweep and shell were not exercised.

### 6. Assembly of two bodies — supported for the stated scope

Geometry: 40×40×10 base and d10 × 30 pin placed at x=55…65, then `component.from_bodies` puts each body in its own component. The **same build script** then applies an `assembly.constraint.create` distance mate (`Seat`, offset 0) between the base top face (z=10) and pin bottom face (z=0). Declared envelope: `0,0,0 – 65,40,40`; the pin occupies z=10…40 after the mate.

Measured: 2 bodies in 2 placed components (`Base:1`, `Pin:1`); base 16000 mm³, pin 2356.194490192346 mm³; envelope `0,0,0 – 64.9999999881825,40,40.00000000000001` (the 1.18e-8 mm x shortfall is the mate solver's residual). Pin z-range is `10.0 – 40.00000000000001`. `joint.list` reports one distance joint, no conflicts, no errors, both occurrences fixed as expected. STEP is a real assembly: 3 products (root plus two parts), 2 manifold solids, 14,863 bytes. STL is closed with 1536 triangles and volume −0.126%. No warnings.

The delivered build script reproduces this artifact in one `run`; no separate mate invocation is needed. The design, STEP and STL hashes are unchanged from the earlier artifact, which confirms the mate result itself was correct and the defect was confined to the shipped case definition.

Rigid/revolute joints, joint motion, BOM/mass properties and STEP re-import were not exercised. The case demonstrates the requested two-body assembly and one standard mate, not the full joint set.

## Cross-cutting findings

1. **Exit 0 and no warnings is not validation.** Every happy-path case exited 0 with no timeline warnings, and the oversize-bore control also exited 0 with no warnings while producing 5 bodies. The body-count and volume gates are what make the result meaningful. The bracket, enclosure, fit, thread, loft and assembly counts are 1, 1, 2, 1, 1 and 2 respectively; any extra body fails the case.
2. **Cold reopen is real.** Cache-free documents of 666–1332 bytes rebuild to the same volumes after a new process starts. Named parameters and derived expressions survive: `shaft_d = bore_d - clearance` reopens with expression and value 9.9. All six document formats are `solidcraft/75`.
3. **Threads are modeled, not cosmetic.** The modeled-thread STEP has 68 advanced faces (62 cylindrical, 2 conical, 2 planar, 2 B-spline) and 2 B-spline surfaces, versus 3 faces for the cosmetic control. Root radius, pitch and removed volume agree with the documented basic profile and Pappus estimate. The 9 STL angle warnings are mesh-quality notes; the mesh remains closed.
4. **Assembly STEP is structured.** Two components export as 3 `PRODUCT` entities and 2 `MANIFOLD_SOLID_BREP` entities. Exporting the same two bodies without components would be 1 product with 2 solids, as the fit case shows.
5. **Export repeatability is good when the path is fixed.** Re-exporting STEP and STL to the same path is byte-identical in all six cases. On the thread case, exporting the same geometry to a different filename changed the STEP `FILE_NAME`/`PRODUCT` names and the STL header, so raw hashes must be compared at the same path or after canonicalisation; the canonical STL geometry hash was identical across three such exports.
6. **Missing commands are not blockers.** There is no `solid.subtract`; `solid.extrude` operation `cut` and `solid.combine` cover the cuts used here. `solid.shell` exists but was not exercised; the enclosure used a box cut. No case hit an unknown command, schema rejection or writer refusal.
7. **The modeled thread needs a face pick and a start.** The call needs a point on the cylindrical face and `from` near a free end; a mid-face pick is refused when both ends are alike. This is documented behaviour, but it is the main scripting sharp edge in the thread case.

## Recommendation on the 15-case benchmark

**Run it, but only with geometric gates.** The breadth pass shows all six requested shapes are supported, so a 15-case suite is worth running as a regression anchor before the v0.53.0 format migration and for future releases. It is not worth running if it merely repeats happy paths and checks exit codes: the oversize-bore control shows that a broken result can still exit 0 with no warnings.

The 15 cases should be:

1. Plate 5 mm baseline (existing regression anchor).
2. Plate 8 mm repeat (existing).
3. Bracket with two mounting holes (join + cut, body count 1).
4. Enclosure 80×60×30 with 2 mm walls and open pocket (body count 1).
5. Precision fit: d10 bore / d9.9 shaft, 0.1 mm diametral clearance (body count 2).
6. Modeled M10×1.5 thread on a d10×30 stud (body count 1; pitch, root, volume).
7. Cosmetic M10 thread control (geometry unchanged, `model.threads` populated).
8. Loft d30 → d10 over 20 mm (body count 1; conical side, exact frustum volume).
9. Two-component assembly with a distance mate (body count 2; 3 STEP products).
10. Oversize bore d50 in a 40 mm plate: expected exit 0, no warnings, 5 bodies, and a failed body-count gate.
11. Invalid dimensions: −5 mm bore and 0 mm bore, with verbatim refusals.
12. Unknown command and missing sketch, with verbatim refusals.
13. Unsupported writer (`fcstd`), with the verbatim refusal.
14. Interrupted build: kill mid-run, confirm no save and the last-good document unchanged.
15. Deterministic cold rebuild and parameter propagation: three cache-free rebuilds with identical canonical mesh hashes, then change `bore_d` and confirm the bore and derived shaft follow.

Pass criteria for every case: expected body count, all bodies closed, volume against analytic/reference, envelope, and named feature dimensions. Record exit status, warnings, document format and export hashes, but never treat them as the sole gate.

## Artifacts

- `breadth-report.md` — this report.
- `breadth-manifest.json` — machine-readable summary with per-case volumes, envelopes, STEP/STL counts, controls, hashes and the 15-case recommendation.
- `breadth-artifacts.zip` — harness, six case directories (`build-script.json`, `build-saved.sc`, `design.sc`, `eval.json`, `run-results.json`, `commands.log`, `manifest.json`, `export.step`, `export.stl`), the thread cosmetic and oversize-bore controls, and the harness summary.

Per-case evidence lives in `cases\<case>\manifest.json`; the harness is `harness\run_breadth.py` with `harness\measure_stl.py`.
