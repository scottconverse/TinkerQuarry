# Benchmark metrology report

SolidCraft CLI 0.52.0, 15 benchmark cases, geometric pass criteria. All geometry builds were run three times. Measured 2026-12-02. Verdicts below were written from my own runs and measurements before I opened `benchmark-report.md` or `benchmark-manifest.json`; the blindness rule was kept, and §12 is the only section written after reading them.

- Report: `plate-experiment/benchmark-metrology-report.md`
- Results: `plate-experiment/benchmark-metrology-results.json`
- Harness: metrology 1.2.1 (OCCT 7.9.3.1 via cadquery 2.8.0 / OCP, trimesh 5.2.2)
- CLI: `solidcraft-cli.exe`, version 0.52.0, driven headless with `run <build-script.json> --out … --json-out …`

## 1. Verdicts

| # | Case | Verdict | Deciding gate |
|---|---|---|---|
| 01 | Plate d5 baseline | **PASS** | 1 closed body; STL +0.00883%, STEP exact; envelope and bore exact |
| 02 | Plate d8 repeat | **PASS** | 1 closed body; STL +0.01577%, STEP exact; bore 7.9918 STL / 8.0 STEP |
| 03 | Bracket | **PASS** | 1 closed body; STL +0.01220%, STEP exact; envelope exact; both holes 6.0 |
| 04 | Enclosure | **PASS** | 1 closed body; STL and STEP both exactly 24,832.0; envelope exact |
| 05 | Precision fit | **PASS** | 2 closed bodies; STL −0.09931%, STEP exact; bore 10.0, shaft 9.8636 STL / 9.9 STEP |
| 06 | Modeled M10 thread | **PASS** | 1 closed solid; STL −0.27982% (inside 0.5% at the 0.05 mm chord), STEP −0.0016%; root 8.3762, major 10.0 |
| 07 | Cosmetic thread control | **FAIL** | STL −0.97946% at the 0.05 mm chord, outside the 0.5% gate I applied to the STL; STEP exact, and the producer's B-rep-only volume gate passes it. Passes at default quality (−0.0656%) |
| 08 | Loft d30→d10 | **PASS** | 1 closed solid; STL −0.22549%, STEP exact; envelope exact; base 29.9989, top 10.0009 |
| 09 | Assembly with mate | **PASS** | 2 closed solids; STL −0.12573%, STEP exact; envelope 65×40×40; pin Ø10 at z 10..40 |
| 10 | Oversize bore | **PASS as negative control** | Exit 0 but 5 parts instead of 2, so the body-count gate fails as intended; STEP volume matches the broken-geometry reference exactly |
| 11 | Invalid dimensions (−5, 0) | **PASS** | Both scripts refused verbatim, exit 1, no artifact |
| 12 | Unknown command / missing sketch | **PASS** | Both scripts refused verbatim, exit 1, no artifact |
| 13 | Unsupported writer (.fcstd) | **PASS** | Refused verbatim, exit 1, no file |
| 14 | Interrupted build | **PASS** | Exit 1, kill waited 1.12 s, last-good design byte-identical, no partial save |
| 15 | Determinism | **PASS** | 3 cold builds byte-identical; changed parameter moves bore and volume to the d8 case |

14 PASS, 1 FAIL. The only ordinary gate failure is case 07 at the chord that produced the staged artifacts. Case 10 is the intended failure and is counted as a reproduced control, not a defect.

### Verdict at default quality (control)

The same 30 builds at default mesh quality were measured as a control. Nine of ten pass; case 10 still fails its body-count gate only. Case 07 passes at default quality. The full table is in `default_quality_control` for each case in the results JSON.

| Case | Default STL rel | Default STEP rel | Default STL bodies |
|---|---|---|---|
| 01 | +0.00264% | −0.0% | 1 |
| 02 | +0.00475% | −0.0% | 1 |
| 03 | +0.00394% | 0.0% | 1 |
| 04 | −0.0% | −0.0% | 1 |
| 05 | −0.00212% | −0.0% | 2 |
| 06 | −0.06504% | −0.00155% | 1 |
| 07 | −0.06560% | 0.0% | 1 |
| 08 | −0.04935% | −0.0% | 1 |
| 09 | −0.00842% | −0.0% | 2 |
| 10 | −0.04308% | 0.0% | **5** |

## 2. Gates, tolerances and method

Each geometry case was judged on:

1. **Body count** against the case's expected number (STL connected components and STEP solids).
2. **Every body closed** (STL watertight; STEP shells closed).
3. **Volume** against the named analytic reference, within **0.5%** relative, on both STL and STEP.
4. **Envelope** (axis-aligned bounding box) within **0.05 mm** per axis of the spec.
5. **Named feature dimensions** measured from section loops on the STL and from analytic faces on the STEP, within **0.05 mm**.

Exit status, warnings, error text, file format and export hashes are diagnostics, not gates. The one exception is the refusal group (11–13), where the gate is the refusal itself.

The primary matrix was run at `--chord 0.05` because that is the chord that produced the staged artifacts: my runs are SHA-256 byte-identical to the staged STL and STEP for cases 01–08 and 10, and to the staged 09 STL (`316A334A…`). The only exception is the staged 09 STEP (`1893844A…` vs mine `696212A8…`), where the sole difference is the root product name (`design` vs `Untitled`, because I drove the JSON script rather than a saved design); geometry, product tree, placements and volume are identical. The default-quality matrix is the second condition.

Volume references are analytic solids of revolution or extruded polygons computed in closed form, not the CLI's own B-rep. They are recorded per case in the results JSON under `reference.source`. The thread reference (case 06) is my independent ISO 68-1 basic-profile calculation, `V = 1,949.8002205460784 mm³`; the cosmetic-thread reference (case 07) is the plain cylinder `π·5²·30 = 2,356.194490192345 mm³`.

**Checks not established: none.** Every gate was evaluated on every geometry case at both mesh settings. Two sub-checks needed a direct STEP measurement rather than the harness's section extractor, and both are resolved: case 07's diameter check is STL-only by configuration, and its STEP is an exact Ø10 cylindrical face (measured 10.000000); case 08's STEP end diameters could not be read from a section because the loft ends are B-spline curves, so I sampled both planar faces' closed end-profile edges (201 points each) and got exactly Ø30.000000 at z 0 and Ø10.000000 at z 20. The results JSON records these under `direct_step_measurements`. Measurement-plane notes are in §9.

## 3. Case detail

### 01 Plate d5 (reference 24,803.650459151 mm³)
1 body, closed. STL 24,805.8398 (+0.00883%), STEP 24,803.6505 (0.0%). Envelope 50×50×10 both. Bore STL 4.989294, STEP 5.0. PASS.

### 02 Plate d8 (reference 24,497.345175426 mm³)
1 body, closed. STL 24,501.2086 (+0.01577%), STEP 24,497.3452. Envelope 50×50×10. Bore STL 7.991845, STEP 8.0. PASS. (The bore section was measured at z 9.9; see §9.)

### 03 Bracket (reference 22,700.707993412303 mm³, envelope 60×40×30)
1 body, closed. STL 22,703.4782 (+0.01220%), STEP 22,700.708. Envelope exact. Hole diameters STL 5.999912 and 5.999912, STEP 6.0 and 6.0. PASS.

### 04 Enclosure (reference 24,832 mm³, envelope 80×60×30)
1 body, closed. STL 24,832.0 and STEP 24,832.0 exactly. Envelope exact. No dimension checks specified. PASS.

### 05 Precision fit (reference 17,523.90805644007 mm³, envelope 40×40×30)
2 bodies (plate and shaft), both closed. STL 17,506.5057 (−0.09931%), STEP 17,523.9081. Envelope 40×40×30. Bore STL 9.999923, STEP 10.0; shaft STL 9.863631, STEP 9.9. PASS.

### 06 Modeled M10 thread (reference 1,949.8002205460784 mm³)
1 closed solid. STL 1,944.3443 (−0.27982%), STEP 1,949.7999 (−0.00155%). Envelope STL 9.9996×9.9985×30, STEP 10×10×30. The STEP face census shows 68 faces (62 cylinders, 2 cones, 2 B-splines); root Ø8.376202 and major Ø10.000000 are inside 0.05 mm of ISO 68-1. The STL has 18,676 triangles at this chord. PASS.

### 07 Cosmetic thread control (reference 2,356.194490192345 mm³)
1 closed solid. The STEP is the plain Ø10×30 cylinder, exact (2,356.1945, Ø10.000000). The STL is 2,333.1165, **−0.97946%**, which fails the 0.5% gate; its section diameter is 9.964765, inside 0.05 mm. Envelope 9.9962×9.9942×30. **FAIL** at 0.05 mm chord. At default quality the STL is 2,354.6489 (−0.0656%) and the case passes. §4 covers why this matters.

### 08 Loft d30→d10 over 20 (reference 6,806.7840827778855 mm³, envelope 30×30×20)
1 closed solid, 3 faces (cone lateral + two planar ends). STL 6,791.4351 (−0.22549%), STEP 6,806.7841. Envelope exact. Base diameter STL 29.998948, top 10.000919; the STEP end profiles are exactly 30.000000 and 10.000000. PASS.

### 09 Assembly with distance mate (reference 18,356.194490192345 mm³, envelope 65×40×40)
2 solids, both closed. STL 18,333.1144 (−0.12573%), STEP 18,356.1945. Envelope STL 64.9991×40×40, STEP 65×40×40. Pin diameter STL 9.999898, STEP 10.0. The staged STEP is a genuine product tree: `PRODUCT('design')` with `Base` and `Pin`, NAUOs `Base:1`/`Pin:1`, solid boxes `[[0,0,0,40,40,10],[55,15,10,65,25,40]]`, placements `[[0,0,0],[−1.2e−8,0,10.0]]`. The mate `Seat` (distance, offset 0) puts the pin bottom on the base top face at (60,20), so the pin spans z 10..40. PASS.

Note: the old breadth artifact for case 09 had no mate in the script and produced the same geometry. With the mate present the staged artifact is unchanged; the mate is not what moves the pin, the pin's placement does. That is consistent, but it means case 09 does not prove the mate solver does anything.

### 10 Oversize bore (reference 2,761.879855…, broken-geometry analytic total)
Exit 0 with 5 closed STL components and 5 STEP solids. STL 2,741.9735 (−0.72075%), STEP 2,761.8799 (0.0%). Envelope 40×40×30 on both (plate 0..10, shaft −5..25). The body-count gate fails as intended: a Ø50 bore in a 40 mm plate leaves 4 corner slivers plus a detached Ø9.9 shaft, which is exactly what appears. STEP faces: 23 (18 plane, 5 cylindrical: 4 corner arcs and the Ø9.9 shaft). **PASS as negative control.** §5 gives the corner volumes.

### 11 Invalid dimensions
Both scripts exit 1 with no file written:
- bore −5 mm: `` error: step 7 (sketch.circle.center): invalid parameters for `sketch.circle.center`: radius must be positive ``
- bore 0 mm: identical message.

### 12 Unknown command and missing sketch
- `solid.not_a_command`: exit 1, `` error: step 2 (solid.not_a_command): unknown command `solid.not_a_command` ``
- `solid.extrude sketch NoSuchSketch`: exit 1, `` error: step 2 (solid.extrude): invalid parameters for `solid.extrude`: no sketch `NoSuchSketch` ``

### 13 Unsupported writer
Export to `.fcstd`: exit 1, no file:
`` error: probe.fcstd: FreeCAD files cannot be exported yet: cadmpeg's FreeCAD writer only writes back a FreeCAD file it read, and makes no new one from a design ``
The `--save` variant is refused separately: `` error: invalid parameters for `file.save_as`: … a .fcstd file opens as a STEP or other CAD exchange file, not as a design; save the design as .sc, or write a .fcstd file with file.export ``.

### 14 Interrupted build
Last-good design copied to the work directory, SHA-256 `18F99B77…6A2189`. `run heavy-build.json --save build-saved.sc` started and killed with `taskkill /T /F` after 2 s. Exit 1; kill waited 1.12 s; last-good hash unchanged; no `build-saved.sc` and no partial files. Control: the same build uninterrupted exits 0 in 4.86 s and writes a 343,231-byte `saved.sc`. PASS.

### 15 Determinism
Three cold builds of the same design: raw SHA-256 identical (`45F1704B…`), canonical geometry hash identical (`631021DB…`), 5,520 triangles, header `SolidCraft STL export`. All 30 primary and 30 control repetitions were byte-identical per case across reps 1–3, for STL and STEP.

The staged `cold-1/2/3.stl` differ in raw bytes but not geometry: same canonical hash `E2C588B99A1F7D8B`, identical triangle order and coordinates (max |delta| 0.0), three raw hashes differing only in the 80-byte header (`SolidCraft STL cold-1/2/3`), first differing byte at offset 20. The difference is a run label, not nondeterminism.

Changed parameter: bore 5 → 8 mm. STEP cylindrical diameters become `[8.0]`; STL section at z 9.9 is 7.996968 (inside 0.05 mm); STEP volume 24,497.345175, equal to the case 02 reference to 1.5e−14. The change propagates exactly, with no stale geometry. PASS.

## 4. The 2% allowance and the 0.05 mm chord

The staged artifacts were produced at `--chord 0.05`. At that chord, case 07's STL is **0.97946%** below its exact B-rep. The producer's harness scopes tolerance in two places: its volume gate is B-rep versus the named reference at 0.5% or tighter, and a separate 2% `stl_tol` covers STL-versus-B-rep consistency. Under that scoping case 07 passes: the B-rep is exact, and the STL is 0.979% below it, inside 2%. The producer's report states that the 2% was chosen after seeing the 0.98% figure and calls it a harness decision, not a user-approved acceptance criterion.

My primary matrix applies the 0.5% volume gate to the STL itself as well as to the B-rep, because the STL is the exchanged artifact and the assignment's volume gate did not exempt it. On that reading case 07 fails at 0.05 and passes at default quality. The difference from the producer's PASS is gate scope, not measurement: our volumes agree to the printed precision. The table also shows the deficit is chordal and shrinks with a finer mesh:

| Case | Chord | Triangles | STL mm³ | B-rep mm³ | STL vs B-rep |
|---|---|---|---|---|---|
| 06 thread | 0.05 | 18,676 | 1,944.3443 | 1,949.7999 | −0.27981% |
| 06 thread | 0.01 | 23,160 | 1,947.7862 | 1,949.7999 | −0.10298% |
| 06 thread | 0.0025 | 88,512 | 1,948.9787 | 1,949.7999 | −0.03193% |
| 06 thread | default | 43,742 | 1,948.5320 | 1,949.7999 | −0.06503% |
| 07 cosmetic | 0.05 | 1,438 | 2,333.1165 | 2,356.1945 | **−0.97946%** |
| 07 cosmetic | 0.01 | 8,884 | 2,353.1093 | 2,356.1945 | −0.13094% |
| 07 cosmetic | 0.0025 | 29,024 | 2,355.2156 | 2,356.1945 | −0.04154% |
| 07 cosmetic | default | 15,038 | 2,354.6489 | 2,356.1945 | −0.06560% |

The B-rep is exact in both cases; the deficit is mesh volume loss on a curved surface, which shrinks roughly with the square of the chord. Case 06 needs no allowance at 0.05 mm. For case 07, the operational conclusion is the same under either gate scope: at the staged chord the STL is 0.98% low; at 0.02 mm the producer measured it 0.385% low (3,650 triangles); at default quality it is 0.066% low. A 0.5% STL volume claim needs a finer chord, not a wider tolerance. I did not change the gate; the primary matrix keeps 0.5% on both formats and reports 07 as a FAIL, with the default-quality control showing it passes.

## 5. Case 10 corner pieces

The Ø50 bore leaves four corner slivers plus a detached Ø9.9 shaft. My mesh extraction at the staged chord (0.05 mm):

- Corner volumes: 113.848314, 113.848324, 113.848338, 113.848349 mm³ (mean 113.848331)
- Shaft: 2,286.580161 mm³
- Total: 2,741.973486 mm³

At default quality: corners 113.216628, 113.216633, 113.216633, 113.216634; shaft 2,307.823408; total 2,760.689936.

The analytic corner volume (integral of the sliver area × 10 mm) is **113.14340872398762 mm³**. At default quality the mesh is +0.065% above it; at 0.05 mm chord it is +0.623% above. The producer's per-body figures (`113.14340872397547` etc.) are B-rep/analytic values, not mesh measurements; the mesh at their own chord gives 113.8483 per corner. Their report separately states that the case-10 STL total is 0.7207% below the B-rep, which is consistent, but the per-body table should be read as B-rep values.

The total analytic broken-geometry volume is 2,761.879855 mm³, which the STEP matches exactly (`0.0%`). The STL total at 0.05 mm is 2,741.9735 (−0.72%) for the same chordal reason as §4. Against the valid two-body reference (17,523.90805644 mm³) the volume is −84.24%, which is how the producer's volume gate records the failure; my gate catches it on body count and uses the broken-geometry total only to check the STEP geometry.

## 6. Refusals, verbatim

| Case | Exit | Message | Files |
|---|---|---|---|
| 11 −5 mm | 1 | `` error: step 7 (sketch.circle.center): invalid parameters for `sketch.circle.center`: radius must be positive `` | none |
| 11 0 mm | 1 | same | none |
| 12 unknown command | 1 | `` error: step 2 (solid.not_a_command): unknown command `solid.not_a_command` `` | none |
| 12 missing sketch | 1 | `` error: step 2 (solid.extrude): invalid parameters for `solid.extrude`: no sketch `NoSuchSketch` `` | none |
| 13 fcstd | 1 | `` error: probe.fcstd: FreeCAD files cannot be exported yet: … `` | none |

All five exited 1 within 0.15 s total, wrote no artifact and no partial file. Case 13's `--save` variant was refused separately with the `file.save_as` message quoted in §3.

## 7. Totals and effort

| Activity | CLI runs | CLI wall time |
|---|---|---|
| Primary geometry matrix, 3 reps × 10 cases at chord 0.05 | 30 | 16.81 s |
| Default-quality control, 3 reps × 10 cases | 30 | 29.44 s |
| Determinism runs (3 cold + 1 changed) | (inside the 30) | included above |
| Chord-sensitivity builds (06/07 at 0.01 and 0.0025) | 6 | not separately timed, about 40 s |
| Refusal probes (11, 12, 13) | 5 | 0.15 s |
| Case 14 interrupt + full-build control | 2 | 6.9 s |
| **Total benchmark invocations** | **73** | **53.3 s timed, plus the chord builds** |

The heavy case 14 full build is the slowest single run at 4.86 s; the 06 thread builds are 6.8–7.5 s each and dominate the default matrix. Measurement and analysis (section-loop scans, OCP face reads, trimesh component extraction, canonical hashing) ran on top of the CLI time and were not timed separately. Including harness construction and writing, the work spanned about two hours.

## 8. Reproduction

```
$CLI = WORKSPACE/solidcraft-phase1\tool\solidcraft-cli-0.52.0-windows-x64\solidcraft-cli.exe
python bench\run_matrix.py            # 30 default + 5 refusals + 4 determinism, writes work\matrix.json
python bench\run_chord.py             # 30 at --chord 0.05, writes work\matrix-0.05.json
python bench\make_config.py work\runs-0.05 bench\cases-benchmark-0.05.json   # rebuild config for 0.05
$env:PYTHONPATH="$PWD\harness;$PWD\bench"
python -m metrology.cli breadth --config bench\cases-benchmark-0.05.json --outdir bench\results-0.05
python -m metrology.cli breadth --config bench\cases-benchmark.json --outdir bench\results
python bench\analyze.py               # determinism, chord table, case-10 components
python bench\make_summary.py          # this results JSON
```

The staged cases are read-only and were not modified. All runs wrote under `WORKSPACE/solidcraft-benchmark-work\`.

## 9. Measurement notes and limitations

- Case 01 and 02 bore sections were measured at z 9.9, not at the top face: at 9.999/5.0 the coarse 0.05 mm mesh has sections with degree-1 loops and the harness refuses to report a diameter. At z 9.9 the section is a clean stitched circle and the measured diameter agrees with the STEP face. This is a measurement-plane choice, not a gate change; the STEP face gives the exact diameter independently.
- Case 07's diameter is measured at z 14.999; case 08 at z 0.001 and 19.999; case 09's pin at z 10.001 near (60,20).
- Case 08's STEP end diameters were measured from the two planar faces' closed B-spline end profiles, not from a horizontal section: the loft's ends are exported as B-spline curves, so the section extractor found no circular loop there. Sampling 201 points per profile gave a constant radius of 15.000000 at z 0 and 5.000000 at z 20, i.e. Ø30 and Ø10 exactly.
- No physical or CMM measurement was made; only the exported STL/STEP were measured.
- No slicer or printer check was run.
- The refusal cases were not varied beyond the two invalid values and two malformed scripts provided.
- Case 10's "expected 2 bodies" is the spec's intent; the artifact's 5 bodies are the intended failure mode, not a modeling surprise.

## 10. Artifacts

Primary (chord 0.05) rep-1 export hashes, all three reps identical per case:

| Case | STL SHA-256 (prefix) | STEP SHA-256 (prefix) | STL tri | STEP faces |
|---|---|---|---|---|
| 01 | `5EA7C5C4` | `0FDC7B19` | 2,578 | 7 |
| 02 | `A83DCE48` | `6682DCD4` | 1,902 | 7 |
| 03 | `1AEB4A7C` | `707631DF` | 2,538 | 10 |
| 04 | `57FF45A3` | `0095430D` | 672 | 11 |
| 05 | `6102B1BE` | `F642179E` | 3,276 | 10 |
| 06 | `F65120D0` | `3309417C` | 18,676 | 68 |
| 07 | `57EAB013` | `D0D747DF` | 1,438 | 3 |
| 08 | `41C48386` | `E54374EF` | 2,176 | 3 |
| 09 | `316A334A` | `696212A8` | 1,536 | 9 |
| 10 | `99A6A6EB` | `EA6887EE` | 2,018 | 23 |

All ten STL and STEP hashes above are also the staged artifact hashes, except 09 STEP (`1893844A…`, product-name difference only).

The full 30-artifact hash table, per-repetition volumes, checks and component counts are in `benchmark-metrology-results.json`. The report and results file are published to the workstream space under `plate-experiment/`.

## 11. What I would tell the producer

1. Case 07 at the staged chord is a real STL volume miss (0.98%). The producer's report discloses it and scopes 2% to STL–B-rep consistency; keep that scoping next to any STL volume claim and quote the chord. At 0.02 mm it is 0.385%, at default quality 0.066%.
2. The staged artifacts are reproducible: same CLI, same chord, byte-identical SHA-256 except the 09 STEP root name.
3. Case 10's per-body corner figures are B-rep values (113.143408724), while the exported mesh at that chord gives 113.8483 per corner. Label them as B-rep, as the report does for the 0.7207% STL delta.
4. Determinism is geometry-deterministic. The only raw-byte variation in the staged cold STLs is the header run label; my own runs do not even vary there.
5. The 09 mate is present and consistent, but the pin placement alone already puts it at z 10..40. The case does not distinguish a working mate from a correct placement.

## 12. Comparison with the producer's report

I read `benchmark-report.md` and the manifest only after the verdicts above were written and the first version of this report was published. Summary:

- **Same outcome:** 14 pass, case 10 as the negative control, no unintended failures. The one verdict difference is case 07, and §4 shows it is gate scope, not a measurement disagreement.
- **Volumes agree:** my STEP values match the producer's to printed precision for all ten cases, and my STL values match theirs at the same chord (for example case 07: `2,333.1164697326653` theirs vs `2,333.1165` mine; case 06: `1,944.3442760750738` vs `1,944.3443`). Their case-10 per-body values are B-rep; their STL delta is 0.7207%, same as mine.
- **Case 06 reference differs:** the producer uses cylinder minus a Pappus basic-profile groove, `1,954.2459172501735` with a 0.5% band; I use the ISO 68-1 basic-profile solid, `1,949.8002205460784`. Their B-rep `1,949.800215877297` is 2.4e−9 relative below my reference, so both place the same geometry inside tolerance. My gate is tighter and independent of the producer's reference.
- **Case 14 differs in test object:** the producer's last-good file is their own `37c41a71…`, not the staged `18F99B77…`. Both runs show the last-good file unchanged and no partial output; the difference is which valid document was at risk.
- **Canonical hashes differ** because our canonicalization methods differ; raw SHA-256 for the same artifacts matches (my 0.05 runs reproduce the staged files), which is the stronger check.
- **Scope:** their main run is 267 CLI calls and 136.92 s wall time because each repetition saves, cold-reopens and evaluates; mine is 73 calls and 53.3 s of timed CLI work because I drive the build scripts directly. The extra producer steps exercise save/reopen, which my matrix does not; I exercise both chord settings and independent STL/STEP measurement, which theirs does not. Neither run covers the other's ground completely.
