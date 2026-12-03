# SolidCraft v0.52.0 15-case benchmark

Date: 2026-12-02
Pin: `v0.52.0` (`4ae1032cb75d15c45d07621107834ada04294aa7`)
CLI: `solidcraft-cli 0.52.0`, Windows x64, sha256 `9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`
Document format: `solidcraft/75`; container `solidcraft-container/1`.
Root: `WORKSPACE/solidcraft-benchmark`
Run: 267 CLI calls in the main benchmark; 136.92 s wall-clock elapsed, of which 117.34 s is the sum of measured per-call command durations. A separate fine-chord check used 6 additional CLI calls and is not included in the 267. Headless, one fresh process per call.

## Verdict

**14 cases pass their intended gates; case 10 passes only as a negative control, with its two intended geometric gates failing in all three repetitions. No case failed for an unintended reason.**

- **528 of 534 gates passed. The 6 failures are exactly the expected `body_count` and `volume_total` failures in the three case-10 repetitions.**
- All ten geometry cases, including the negative control, produced **identical canonical STL geometry hashes across their three repetitions** (`canonical_agree: true` for all ten).
- Case 9 is rebuilt from its own `build-script.json`, which now contains the distance mate. The script gate and the declared `65 x 40 x 40` envelope both pass.
- Cases 11-13 returned the exact refusal messages and wrote no output file. Case 14 left the last-good document byte-identical. Case 15's three cold rebuilds agreed on volume and canonical mesh and the `bore_d -> d4` change propagated.
- The benchmark does **not** claim independent metrology. B-rep volumes come from the CLI; STL volumes come from the local `measure_stl.py`; analytic references are independent arithmetic. The separate metrology workstream owns independent inspection.

## Method and gates

For each of cases 1-10, the harness ran three repetitions in fresh directories. Each repetition:

1. Writes `build-script.json`, then `run --save build-saved.sc --results --quiet`.
2. Saves cache-free with `file.save_as {cache:false}` to `design.sc`.
3. Cold-reopens the cache-free document in a new process with `eval`.
4. Measures body count, per-body closure and B-rep volume, envelope, parameters, and case-specific faces/dimensions.
5. Exports STEP and STL at chord 0.05 mm; cases 6 and 7 were additionally re-exported at 0.02 mm in a separate check.
6. Measures the STL with `measure_stl.py` (bounds, signed volume, edge incidence, canonical order-independent geometry hash).
7. Compares each geometry case's canonical STL hash across its three repetitions.

A case passes only when its declared body count, closure of every body, volume against the named reference within the declared tolerance, envelope, and feature dimensions pass. Exit status, warnings, document format, STEP/STL byte counts and export hashes are recorded as **diagnostics**, never as the sole gate. Cases 11-14 are refusal/state cases, not geometry builds; they are gated on the exact message and on file state. Case 15 is a determinism and parameter-propagation case.

**Tolerance scope.** The 2% `stl_tol` applies only to consistency between the exported STL and the CLI's B-rep volume. It does **not** relax the B-rep-versus-named-reference volume gate. That gate remains at its 0.5% ceiling or tighter: 1e-6 relative for the exact closed-form cases and 0.5% for the modeled thread. A part whose B-rep volume is 1.9% off its designed volume fails the B-rep gate and cannot pass on the 2% mesh allowance.

Cases 1-10 use three repetitions. Cases 11-14 use one attempt each. Case 15 uses three cold rebuilds plus one changed-parameter run. The benchmark total is 267 CLI calls and 136.92 s of **wall-clock elapsed time for the run**. That is not the sum of CLI command durations: the command logs record 117.34 s across the same 267 invocations, including process startup and I/O; the remaining 19.58 s is harness work (directory setup, measurements, file writes and bookkeeping). Per-case elapsed time in the table is wall-clock for that case. The six 0.02 mm re-export calls in the fine-chord check are additional and are not included in the 267 or 136.92 s.

## Results

| # | Case | Verdict | Bodies | B-rep volume (mm³) and reference | Envelope (mm) | Gates | Canonical hash agrees | CLI calls | Elapsed |
|---:|---|---|---:|---|---|---:|---|---:|---:|
| 1 | Plate 5 mm baseline | PASS | 1 | 24,803.65045915064; analytic `50*50*10 - pi*2.5^2*10` | 0,0,0 – 50,50,10.000000000000002 | 51/51 | yes `3ca9f161…` | 24 | 5.30 s |
| 2 | Plate 8 mm repeat | PASS | 1 | 24,497.345175425635; analytic `50*50*10 - pi*4^2*10` | 0,0,0 – 50,50,10.000000000000002 | 51/51 | yes `f019c6c3…` | 24 | 5.16 s |
| 3 | Bracket, two mounting holes | PASS | 1 | 22,700.707993412303; analytic base + upright − 2 holes | 0,0,0 – 60,40,30 | 48/48 | yes `3e21d011…` | 27 | 5.90 s |
| 4 | Enclosure 80×60×30, 2 mm walls, open pocket | PASS | 1 | 24,831.999999999985; analytic `80*60*30 - 76*56*28` | 0,0,0 – 80,60,30 | 54/54 | yes `e0912718…` | 21 | 4.44 s |
| 5 | Precision fit, d10 bore / d9.9 shaft | PASS | 2 | 15,214.601836602551 + 2,309.3062198375183; analytic plate − bore + shaft | 0,0,−5 – 40,40,25 | 57/57 | yes `864f9df4…` | 30 | 6.90 s |
| 6 | Modeled M10×1.5 thread on d10×30 stud | PASS | 1 | 1,949.800215877297; reference cylinder − Pappus groove = 1,954.2459172501735, 0.5% band | −5,−5,0 – 5,5,30.000000000000025 | 51/51 | yes `3783d9ba…` | 24 | 71.53 s |
| 7 | Cosmetic thread control | PASS | 1 | 2,356.1944901923443; plain `pi*5^2*30` cylinder | −5,−5,0 – 5,5,30 | 42/42 | yes `93ffc44c…` | 24 | 6.10 s |
| 8 | Loft d30 → d10 over 20 mm | PASS | 1 | 6,806.784082777884; analytic frustum | −15,−15,0 – 15,15,20.000000000000004 | 45/45 | yes `0cce17a1…` | 21 | 7.11 s |
| 9 | Two-component assembly with a distance mate | PASS | 2 | 16,000.0 + 2,356.194490192346; `build-script.json` contains `Seat` | 0,0,0 – 64.9999999881825,40,40.00000000000001 | 57/57 | yes `68888ef6…` | 30 | 6.74 s |
| 10 | Oversize d50 bore, 40 mm plate (negative control) | PASS (negative control) | 5 | 2,761.87985473342; valid reference 17,523.90805644; **body-count and volume gates intentionally fail** | 0,0,−5 – 40,40,25 | 33/39 | yes `632c60aa…` | 21 | 8.93 s |
| 11 | Invalid dimensions: −5 and 0 mm bore | PASS (refusal) | — | no file written | — | 6/6 | n/a | 2 | 0.35 s |
| 12 | Unknown command and missing sketch | PASS (refusal) | — | no file written | — | 6/6 | n/a | 2 | 0.19 s |
| 13 | Unsupported writer, `fcstd` | PASS (refusal) | — | no file written | — | 3/3 | n/a | 3 | 1.18 s |
| 14 | Interrupted build, no save, last-good unchanged | PASS (state) | — | last-good hash unchanged | — | 4/4 | n/a | 1 | 1.69 s |
| 15 | Deterministic cold rebuild, then parameter change | PASS | 1 | 24,803.65045915064 cold; 24,497.345175425635 after `bore_d=8` | 0,0,0 – 50,50,10.000000000000002 | 20/20 | yes `3ca9f161…` / `f019c6c3…` | 13 | 5.40 s |

The canonical hashes above are abbreviated; the full values are in `benchmark-manifest.json` and each `cases\<case>\rep-N\manifest.json`.

All ten geometry cases exited 0. Case 6 also emitted 9 STL tessellation notes; the other geometry cases had no timeline or STL warnings, including case 10. Cases 11-14 exited 1 as specified. Exit status and warnings are diagnostics, not gates.

## Per-case evidence

### 1. Plate 5 mm baseline — PASS, 51/51

Three repetitions each produced one closed body, `24,803.65045915064 mm³`, envelope `50 x 50 x 10.000000000000002`, one bore face radius 2.5 at `(25,25)` with axis +Z, and the same canonical STL hash `3ca9f1611c598462aa57b9e8e197c9e40158e90aac328b9cf4ffa26420b188ce`. The analytic reference is `25000 - pi*2.5^2*10`. STEP is 11,426 B, one solid, one product, 7 faces, one cylindrical surface; STL is closed, 2,578 triangles, `24,805.83983323774 mm³` (+0.0088%). No warnings. Not established here: tolerance/FEA, surface finish, drawing output, and any non-through bore.

### 2. Plate 8 mm repeat — PASS, 51/51

Same plate with a d8 bore. Volume `24,497.345175425635 mm³` against `25000 - pi*4^2*10`; bore radius 4.0, center `(25,25)`, axis +Z; envelope unchanged. Canonical hash `f019c6c3b3720c1cd4c2dcbd792d2e4aebe3dd1af2a784c0b2081a4043f99ac8` in all three repetitions. STEP 11,426 B, 7 faces; STL closed, 1,902 triangles, `24,501.208556393485 mm³` (+0.0158%). No warnings. This case establishes repeatability across a parameter change, not a separately toleranced fit.

### 3. Bracket, two mounting holes — PASS, 48/48

Base 60×40×6 plus a 60×6×24 upright at y=34, with two d6 through-holes. Volume `22,700.707993412303 mm³` against `60*40*6 + 60*6*24 - 2*pi*3^2*6`; envelope `0,0,0 – 60,40,30`; two hole faces radius 3.0 at `(15,20)` and `(45,20)`, each diameter 6.0. Canonical hash `3e21d01185654a25e6cec94ad28f73bc82bc522d4df36eeb9184aabb15acae38` in all three. STEP 21,449 B, 10 faces, 2 cylindrical surfaces, one solid; STL closed, 2,538 triangles, +0.0122%. No warnings. Not established: fillets, counterbores, tapped holes, and drawing callouts.

### 4. Enclosure 80×60×30, 2 mm walls, open pocket — PASS, 54/54

Outer solid with a 76×56×28 pocket at `(2,2,2)`, leaving 2 mm walls and floor and an open top. Volume `24,831.999999999985 mm³` against `80*60*30 - 76*56*28 = 24,832`; envelope `0,0,0 – 80,60,30`. Wall and floor face areas match: outer +x/−x 1800 vs inner 1568, outer ±y 2400 vs inner 2128, floor 4256, rim 544. Canonical hash `e0912718fefe4467e437e6d41dc02ff5d4e6a5bd47d0b75126f1f21c8434dfb4` in all three. STEP 17,033 B, 11 faces, one solid; STL closed, 672 triangles, essentially exact. No warnings. `solid.shell` was not used; fillets, draft and wall-thickness analysis were not exercised.

### 5. Precision fit, d10 bore / d9.9 shaft — PASS, 57/57

40×40×10 plate with a d10 bore at `(20,20)` and a separate d9.9×30 shaft on the same axis, z −5…25. Plate `15,214.601836602551 mm³`; shaft `2,309.3062198375183 mm³`; diametral clearance `0.09999999999999964`; bore 10.0 and shaft 9.9; both axes +Z. Envelope `0,0,−5 – 40,40,25`. Canonical hash `864f9df48d1b9adaad927abd5c399d025e694d896747c7ff7e6d5c1b046d80c3` in all three. STEP 15,410 B, 2 solids in one product, 10 faces; STL closed, 3,276 triangles, `17,506.505692914478 mm³` (−0.0994%). No warnings. This is a nominal fit, not a tolerance stack, FEA result or surface-finish check.

### 6. Modeled M10×1.5 thread on d10×30 stud — PASS, 51/51

The modeled thread leaves 62 cylindrical crest/root bands. Crest radius 5.0; root radius `4.188101184`, matching ISO 68-1 basic root `d - 5H/4` for M10×1.5; face-band pitch `1.4999999999999982`, confirming 1.5 mm. Volume `1,949.800215877297 mm³`. The declared reference is the d10×30 cylinder `2,356.194490192346` minus a 20-turn basic-profile Pappus groove `401.9485729421725`, giving `1,954.2459172501735`; the measured value is 0.2275% below that reference, inside the 0.5% band. The difference is the ISO 4753 tip chamfer, which the reference deliberately omits.

STEP is 722,608 B and has **68 advanced faces: 62 cylindrical, 2 conical, 2 planar, 2 B-spline**. At the surface-entity level it has **43 cylindrical surfaces, 1 conical surface, 2 planar surfaces, 2 B-spline surfaces**; the 43/1/2/2 figures are surface entities, not faces. The cosmetic control has 3 faces and 5,442 B. Canonical hash `3783d9ba918a1aeba84cac21033d37e7002033ac0ad0361bc0761d36ad55ef6d` in all three. STL closed, 18,676 triangles, `1,944.3442760750738 mm³` (−0.2798%). At 0.02 mm chord, the same B-rep exports as a closed 24,112-triangle STL at `1,947.5396232260762 mm³`, **0.1159% below the B-rep**; all three repetitions produced identical values. Nine STL tessellation notes report smallest facet angles 2.78°–18.62° against a 25° target, stopped by `Narrow`, `Corner` or `Rounds`; the mesh remains closed. Not established: left-hand and multi-start threads, other thread forms, tapped holes, runout, and independent thread metrology.

### 7. Cosmetic thread control — PASS, 42/42

`modeled:false` leaves the plain d10×30 cylinder: `2,356.1944901923443 mm³`, 3 B-rep faces, one cylindrical surface, one product, one solid, and one `model.threads` entry. Canonical hash `93ffc44cabcc863785faa809a47e98f53e1bab95feb3b1228f1dd67a45730e59` in all three. No warnings.

**Coarse-chord finding:** the 0.05 mm mesh shortfalls (0.9795% for the plain cylinder, 0.2798% for the thread) are tessellation of curved surfaces, not modeling errors: a polygonal chord lies inside the cylinder. At 0.02 mm both fall under 0.5%, so the cause is mesh density. The harness's 2% `stl_tol` applies only to STL-versus-B-rep consistency; the B-rep-versus-reference volume gate remains at 0.5% or tighter and is the volume authority. The 2% value is an assistant judgement, not a user-approved acceptance criterion; a precision STL study should use a finer chord or a volume correction.

**Fine-chord check (0.02 mm).** The re-export was a separate six-call check, not part of the 267-call main run. All three repetitions in each case produced identical triangle counts, volumes and canonical hashes, and every mesh was closed with 0 open edges.

| Case | Chord | Triangles | STL volume (mm³) | Δ STL−B-rep (mm³) | Relative |
|---|---:|---:|---:|---:|---:|
| 6 modeled thread | 0.05 mm | 18,676 | 1,944.3442760750738 | −5.455939802223156 | −0.2798% |
| 6 modeled thread | 0.02 mm | 24,112 | 1,947.5396232260762 | −2.2605926512208043 | **−0.1159%** |
| 7 cosmetic thread | 0.05 mm | 1,438 | 2,333.1164697326653 | −23.07802045967901 | −0.9795% |
| 7 cosmetic thread | 0.02 mm | 3,650 | 2,347.1233110140183 | −9.07117917832602 | **−0.3850%** |

Both 0.02 mm results are under 0.5%, so the earlier shortfall is mesh density, not a B-rep defect. The B-rep volumes used are `1,949.800215877297 mm³` (case 6) and `2,356.1944901923443 mm³` (case 7). Full per-repetition data, canonical hashes and exact differences are in `chord-002-check.json`.


### 8. Loft d30 → d10 over 20 mm — PASS, 45/45

One closed body, `6,806.784082777884 mm³`, exactly the analytic frustum `pi*20/3*(15^2+15*5+5^2)`; envelope `−15,−15,0 – 15,15,20.000000000000004`; cap areas `706.858347` and `78.539816`; STEP has 3 faces: two planar caps and one conical side, no B-spline approximation. Canonical hash `0cce17a1d5c3583b6a6a3bf9c24cb3c0d699ba09843e59666fc3d4e339b517e8` in all three. STL closed, 2,176 triangles, −0.2255%. No warnings. Guide rails, multi-section lofts, sweep and shell were not exercised.

### 9. Two-component assembly with a distance mate — PASS, 57/57

The case definition and `build-script.json` now agree. The script contains, after `component.from_bodies`, the command:

```json
{"command": "assembly.constraint.create",
 "params": {"type": "distance", "a": {"face": [20, 20, 10]},
            "b": {"face": [60, 20, 0]}, "offset": "0 mm", "name": "Seat"}}
```

Declared envelope: `0,0,0 – 65,40,40`; the script implies pin z `10…40`. The measured result is 2 bodies in 2 placed components (`Base:1`, `Pin:1`), base `16,000.0 mm³`, pin `2,356.194490192346 mm³`, envelope `0,0,0 – 64.9999999881825,40,40.00000000000001`, pin z `10.0 – 40.00000000000001`, one distance joint `Seat`, no conflicts or errors. STEP is a real assembly: 3 products, 2 manifold solids, 9 faces, 14,863 B. Canonical hash `68888ef66e51fb5de6de9fe9d596b4b7d0375439751048cae14825ba454f69cc` in all three. The gate `feature:mate_in_build_script` confirms the script contains the `Seat` mate, so this case is rebuildable from its own script. Not established: rigid/revolute joints, joint motion, BOM/mass properties, STEP re-import and full DOF analysis.

### 10. Oversize d50 bore in a 40 mm plate — PASS (negative control), 33/39

This is deliberately invalid. The d50 bore in a 40 mm plate is expected to produce the wrong body count and the wrong volume while still exiting 0. It does. Each repetition produced **5 closed bodies**: four plate corner pieces at `113.14340872397547`, `113.14340872397531`, `113.14340872397544` and `113.14340872397543 mm³`, plus the shaft `2,309.3062198375183 mm³`; total `2,761.87985473342 mm³` against the valid plate+shaft reference `17,523.90805644` (−84.239%). The envelope is `0,0,−5 – 40,40,25`; STEP 30,949 B, 5 solids, 23 faces; STL closed, 2,018 triangles, `2,741.9734857172666 mm³` (0.7207% below B-rep). Exit status was 0 and there were no timeline warnings.

The only gate failures are `body_count` (expected 2, actual 5) and `volume_total` (expected 17,523.90805644, actual 2,761.87985473342), in every repetition. The harness status is therefore **PASS (negative control)**, not plain PASS. If it ever reported plain PASS, the harness would be wrong. Canonical hash `632c60aa5ce7a70f4d6fb1a6d5f0b0668cd09174fc6b1c44e13c02902b58318d` in all three.

### 11. Invalid dimensions: −5 and 0 mm bore — PASS (refusal), 6/6

Both attempts exited 1, wrote no file, and produced the same verbatim message:

```text
error: step 7 (sketch.circle.center): invalid parameters for `sketch.circle.center`: radius must be positive
```

This establishes those two invalid radii only; other invalid dimensions and parameter expressions were not exercised.

### 12. Unknown command and missing sketch — PASS (refusal), 6/6

Unknown command, exit 1, no file:

```text
error: step 2 (solid.not_a_command): unknown command `solid.not_a_command`
```

Missing sketch, exit 1, no file:

```text
error: step 2 (solid.extrude): invalid parameters for `solid.extrude`: no sketch `NoSuchSketch`
```

This establishes those two command/schema paths only.

### 13. Unsupported writer, `fcstd` — PASS (refusal), 3/3

`file.export {format:"fcstd"}` exited 1, wrote no file, and returned:

```text
error: out.fcstd: FreeCAD files cannot be exported yet: cadmpeg's FreeCAD writer only writes back a FreeCAD file it read, and makes no new one from a design
```

Only `fcstd` was tested; the other registered writers were not exercised here.

### 14. Interrupted build, no save, last-good unchanged — PASS (state), 4/4

A valid plate was saved to `last-good.sc` with sha256 `37c41a71481f0e8a78657f4a1448d5c4bdb6d792b131cf1947399b7e5b6a61dd`. A modeled-thread build writing to the same path was started, checked alive at 0.5 s, then killed. It exited nonzero (1). The last-good hash was unchanged after the kill, and no partial destination document appeared. This is one kill point on one build; power loss, disk-full, permission failure and crash recovery were not exercised.

### 15. Deterministic cold rebuild, then parameter propagation — PASS, 20/20

Three cold rebuilds from cache-free documents all gave volume `24,803.65045915064 mm³`, one body, one closed body, and canonical STL hash `3ca9f1611c598462aa57b9e8e197c9e40158e90aac328b9cf4ffa26420b188ce`. Their raw STL sha256 values were different (`f1659d1f…`, `db1b639b…`, `86692287…`) because the filenames differ and the STL header carries the name; this is why the gate uses the canonical geometry hash, not raw bytes.

After `bore_d=8 mm` was applied with `run --in design.sc --param bore_d=8 mm --save changed-raw.sc --quiet`, the cache-free document gave volume `24,497.345175425635 mm³`, one closed body, bore radius 4.0, and a `d4` parameter with expression `bore_d` and value `8.0`. The changed canonical hash is `f019c6c3b3720c1cd4c2dcbd792d2e4aebe3dd1af2a784c0b2081a4043f99ac8`, matching case 2. This establishes propagation of one parameter to one derived dimension on a plate, not general dependency-graph coverage.

## Cross-cutting findings

1. **Exit 0 and no warnings is not validation.** Case 10 exited 0 with no timeline warnings and produced 5 closed bodies and a volume 84% low. The body-count and volume gates, not the exit code, caught it. The same silent-split behaviour was seen in the breadth pass's oversize-bore control.
2. **The exact B-rep gates are discriminating.** Eight of the ten geometry cases have closed-form references and match them at or near machine precision: the plate, plate 8, bracket, enclosure, fit, cosmetic cylinder, loft and assembly. The modeled thread is the only approximate reference (0.5% band, tip chamfer excluded); case 10 is the deliberate negative control.
3. **Canonical mesh determinism holds.** All ten geometry cases produced the same canonical geometry hash in all three repetitions. Raw STL hashes are not a safe determinism key when filenames differ; case 15 demonstrates three different raw hashes with one canonical hash.
4. **Threads are modeled, not cosmetic.** The modeled thread's STEP has 68 advanced faces and 2 B-spline surfaces, versus 3 faces for the cosmetic control; root radius, pitch and removed volume match the basic profile. Nine STL angle notes remain, all mesh-quality notes.
5. **Assembly reproducibility is now script-backed.** Case 9's `build-script.json` contains the `Seat` distance mate and passes `feature:mate_in_build_script`; its declared envelope and the measured pin z-range agree. This closes the breadth-pass defect where the mate was a separate `exec` call.
6. **STL chord matters, and the tolerance is scoped.** At 0.05 mm, the plain d10 cylinder's STL is 0.98% below the B-rep and the thread's is 0.28% below. At 0.02 mm, those shortfalls fall to 0.3850% and 0.1159%, with 3,650 and 24,112 triangles. The 2% `stl_tol` covers STL-versus-B-rep consistency only; the B-rep-versus-analytic gate stays at 0.5% or tighter and remains the volume authority. A precision mesh study should use a finer chord, not a wider volume tolerance.
7. **The negative control is the proof the harness works.** Case 10 is designed to fail two named gates while all other checks pass. It does so in all three repetitions, and the summary status preserves that fact.

## Not established

- **Independent metrology.** No external measurement of these benchmark artifacts is included. The B-rep numbers are the CLI's own; the STL reader and analytic arithmetic are local. Independent inspection is a separate workstream.
- **Version/platform breadth.** Only v0.52.0 on Windows x64, headless. v0.53.0 compatibility is covered separately; other platforms and the GUI/desktop app are out of scope.
- **Coverage beyond the listed cases.** Cases 11-14 are one attempt each. Case 15 changes one parameter on one plate. No large assemblies, drawings, sheet metal, welds, configurations, concurrent users, network filesystems, or recovery from power loss/disk full.
- **Thread scope.** One M10×1.5 external modeled thread and one cosmetic control; no left-hand, multi-start, tapped, or other thread forms; no independent thread measurement.
- **Assembly scope.** One distance mate and two components; no motion study, rigid/revolute joints, BOM/mass properties, STEP re-import, or full constraint solve.
- **Tolerance and manufacturing.** Nominal dimensions only; no tolerance stack, FEA, surface finish, manufacturing process, or drawing output.
- **Harness tolerance choice.** The 2% `stl_tol` was chosen after the cosmetic-thread control measured 0.98% low at 0.05 mm chord. At 0.02 mm both thread cases fall under 0.5%, confirming the cause was chord density. The 2% value applies only to STL-versus-B-rep consistency; it is a harness decision, not a user-approved acceptance criterion, and the B-rep volume gate remains 0.5% or tighter.

## Artifacts

- `benchmark-report.md` — this report.
- `benchmark-manifest.json` — full machine-readable summary: per-case references, gates, volumes, envelopes, canonical hashes, warnings, elapsed time, and the negative-control outcome.
- `benchmark-artifacts.zip` — harness, 15 case directories (`build-script.json`, `design.sc`, `eval.json`, `run-results.json`, `commands.log`, `manifest.json`, STEP/STL exports where applicable), the fine-chord check (`chord-002-check.json`, `export-chord002.stl`, `stl-measure-chord002.json` in cases 6 and 7), and the summary manifest.
- `chord-002-check.json` — machine-readable fine-chord results: B-rep and STL volumes, triangle counts, relative differences, closure, canonical hashes and exit status for cases 6 and 7, all three repetitions.

Per-case evidence is under `cases\<case>\`; the harness is `harness\benchmark.py` with `harness\measure_stl.py`. The benchmark root is separate from the breadth root (`WORKSPACE/solidcraft-breadth`).
