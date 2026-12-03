# TinkerCommons-multiprogram — final report

**Prepared December 2, 2026.** Consolidated by the workstream orchestrator from three agents' published evidence, checked against the artifacts in the Shared File Space rather than the agents' summaries. Every hash cited here was read from the space.

**Status: the authorized work is complete. Gate A remains open. Nothing has been pushed, merged or released.**

---

## 1. What was decided and what came of it

| # | Decision | Outcome |
|---|---|---|
| 1 | Fix the plate bore defect | Three defects fixed, 21 new tests, local branch only |
| 2 | Short breadth pass, then full benchmark if sound | Six cases supported; 15-case benchmark run; 14 of 15 pass under the benchmark's own criteria |
| 3 | Supervised desktop edit | Checklist ready; **not run**, waits on the project owner at the machine |
| 4 | Close the licence-control gaps | Scanner sees native tools and npm; notices ship; closure enumerated; two policy calls remain |
| 5 | v0.53.0 compatibility | Clean upward; the reverse does **not** fail closed |
| 6 | Adapter prototype | Not built, by recommendation; seam stays a design |

---

## 2. SolidCraft v0.52.0 — what is proven

All SolidCraft work is headless, Windows x64, pinned at v0.52.0 (`4ae1032cb75d15c45d07621107834ada04294aa7`), design format `solidcraft/75`.

**Plate, the original question.** The bore is a real driven dimension: `bore_d` feeds model parameter `d4`, which drives the sketch's diameter constraint. It survives native save, process exit and cold reopen in a fresh process, and a headless parameter change from 5 mm to 8 mm regenerates correct exports.

| Bore | STL volume | STEP B-rep | Measured diameter |
|---|---:|---:|---:|
| 5 mm | 24,804.306470 (+0.0026%) | 24,803.650459151 | 4.999927 |
| 8 mm | 24,498.509009 (+0.0048%) | 24,497.345175426 | 7.999961 |

Closed form: 24,803.650459150638 and 24,497.345175425635. STL is closed, single-component, 5,520 and 4,736 triangles, with every edge exactly twice. STEP is one solid, six planes and one cylinder at exactly 2.5 or 4.0 mm radius, axis through (25,25).

**Breadth.** Bracket, enclosure, precision fit, modeled M10×1.5 thread, lofted frustum and two-body assembly all build, save, cold-reopen and export. The thread is genuinely modeled: 68 advanced faces, root radius matching the ISO basic profile, 1.5 mm pitch, and a removed volume within 4.4 mm³ of the Pappus estimate, the remainder being the tip chamfer. The loft's STEP side is a single analytic cone, not a B-spline approximation.

**Benchmark.** 15 cases, 267 CLI calls, 136.92 s wall clock, 528 of 534 gates passed. The six failures are exactly the intended ones, all three repetitions of the negative control.

**Determinism.** All ten geometry cases produce identical canonical STL hashes across three repetitions. Independent cold rebuilds are raw-byte identical; the staged cold STLs differ only in an 80-byte header label beginning at offset 20. Raw container bytes are not a determinism signal for native documents, and raw STL bytes are not one either.

---

## 3. The benchmark verdict, stated precisely

Two readings differ, and the difference is a gate definition, not a measurement.

- **Under the benchmark's own criteria** — 0.5% on the B-rep against a named reference, 2% on STL-versus-B-rep consistency — **14 of 15 pass**, with case 10 passing as an intended negative control.
- **Under a strict 0.5% on the STL volume itself**, case 07 (cosmetic thread) fails at −0.979% at the 0.05 mm chord. At 0.02 mm it is −0.385%; at default quality −0.066%.

Both statements are true. The operational conclusion is that **any STL volume claim must state the chord it was exported at**, because the same geometry reads 0.07% or 0.98% off depending on that one setting. This is not a defect in the thread; it is a property of tessellation.

**Case 09 does not demonstrate the mate.** The mate command is present and the envelope is correct, but the pin's placement alone produces the same envelope. A working mate and a correct static placement are indistinguishable in this case. The result is right; the mechanism is unproven.

**Case 10 is the important one.** A 50 mm bore in a 40 mm plate exits 0, emits no warning, and returns five closed bodies totalling 84% less volume than the valid part. The same happened twice in different shapes. **Exit status and warnings are not validation**; body count and volume gates are.

---

## 4. Version compatibility

Upward is clean: v0.53.0 opens a format-75 plate without warning, saves 76, cold-reopens, and reproduces the volume to the last bit, the same canonical STL hash, and identical bore radius and envelope.

Reverse is not gated. v0.52.0 opens a format-76 document with a warning on stderr, exits 0, evaluates and exports identical geometry, and saves it back **still marked format 76**, preserving fields it reports as unread. A synthetic unknown field produced a warning and survived.

Therefore a version stamp identifies, but does not enforce. Policy: keep 75 bytes immutable, require 0.53 or later to edit a 76 document, never hand a 76 document to an older build as a fallback, and have any adapter check the format itself and fail closed.

---

## 5. TinkerQuarry patches (local branch, not pushed)

Branch `fix/plate-bore-and-licence-controls` at `6596636`, based on `c8bea4b`. Two patches, both apply cleanly with `git am --3way` onto the base.

### 5.1 Bore binding

Three causes, all in one resolution step: the plate's own "50 mm diameter" claimed the bore through a shared prompt anchor; a typed `diameter_mm` feature was never read; and an impossible fit was silently clamped instead of refused.

| Input | Before | After |
|---|---|---|
| Fixture prose, 50×50×10 | 5 | 5 |
| Typed feature `diameter_mm=5` | 8 | 5 |
| "a 50 mm diameter plate with a 5 mm bore" | 49 | 5 |
| Plan `hole_d=8` plus prose 5 | 8 | 8 (documented) |
| 50 mm bore in a 50 mm plate | 49, built | refused, nothing rendered |
| Multi-body render | warning only | `render_failed` |

27 family/parameter shapes now refuse a stated value that cannot fit, instead of silently clamping it; 13 shapes a broader guard would have changed still resolve as before. Tests: 21 new, full offline suite 1,711 passed, 311 skipped, 0 failed, against a baseline of 1,672.

**Residual.** A stated "50 mm diameter plate" is still not bound to width or depth, so that request gets the right bore and a 60×40×6 envelope. The bore half is fixed; the envelope half is still dropped. The refusal message can also name a family default rather than the dimension the user stated.

### 5.2 Licence controls

The gate now inspects native tools under `tools/` and the front-end bundle; the installer stages `THIRD_PARTY_LICENSES.md` and fails a staged tool without its own licence text; the npm notice table covers the full production closure, **118 packages** (46 direct, 72 transitive).

Three native tools are now pinned by licence text and digest: OpenSCAD `COPYING` (GPL-2.0-or-later), OrcaSlicer `LICENSE.txt` (AGPL-3.0), PrintProof3D `LICENSE` (MIT). Filenames came from the sources; OrcaSlicer has no extensionless `LICENSE`.

Gate result on the final tree: `PASS (36 distinct distributions, imports clean, 3 native tools allowed, front-end notices complete)`. Failure demos reproduce: an unknown tool fails, a missing dependency row fails, a missing tool licence text fails. Full suite at the amended head: 1,725 passed, 311 skipped, 0 failed.

**Not verified:** no installer was built, `tools/` was not fetched on this machine, and `verify_staged_licences()` has never run against a real staged payload. Those paths are tested with fixtures.

---

## 6. What is not established

- **The desktop edit.** No GUI session was run. The checklist exists and nothing has been opened.
- **Render-level proof of the TinkerQuarry fixes.** No OpenSCAD on this host; the guard and resolver are proven with stub renderers. `parts=2` for four families is a static audit of their SCAD, not a render.
- **Installer behaviour.** Not built, not signed, not installed.
- **Case 09's mate mechanism**, as above.
- **Breadth beyond the tested shapes.** Fillets, shells, counterbores, tapped holes, left-hand and multi-start threads, guide-rail lofts, BOM and STEP re-import were not exercised.
- **Licence clearance.** Nothing here is a legal opinion.
- **Physical anything.** No print, no fit, no material claim.

---

## 7. Decisions you need to make

1. **AGPL-3.0 OrcaSlicer is bundled in the installer.** Distribution carries source-availability and licence-text obligations. The text now ships; whether bundling it is acceptable at all is unaddressed. This predates the project.
2. **Five Apache-2.0 npm packages are compiled into the SPA** — `ai`, three `@ai-sdk` packages, and `class-variance-authority`. The Python side refuses Apache-2.0 in-process because it is not GPL-2.0-compatible; the same rule has never applied to the front end.
3. **The patches are local.** Push a branch and open a pull request, merge directly, or hold. Nothing has left the machine.
4. **The desktop edit.** Say when you are at the machine; it takes 15–25 minutes.
5. **Version pin.** Whether to adopt v0.53.0 as the working pin, and the archive policy above.
6. **Two follow-ups on the bore fix**, both small: bind a plate's stated diameter to its envelope, and make the refusal name the dimension the user actually stated.

---

## 8. Evidence index

All under `plate-experiment/` in the Shared File Space.

| File | SHA-256 (first 12) | Contents |
|---|---|---|
| `run-report.md` | `C501CE9D2464` | Plate experiment, 17 runs |
| `metrology-report.md` | `9D3E4E7A4DB1` | Independent plate measurement |
| `artifacts-v052.zip` | `6C2C97BCF2A7` | 304 entries, every promoted plate run |
| `breadth-report.md` | `13E2C9E10303` | Six-case breadth pass |
| `breadth-metrology-report.md` | `8BC929845793` | Independent breadth measurement |
| `benchmark-report.md` | `4DB526D59AC2` | 15 cases, 534 gates |
| `benchmark-metrology-report.md` | `76F63A21A812` | Independent benchmark verification |
| `v053-compatibility-report.md` | `9D4B36013C17` | 75 to 76 and back |
| `bore-fix-report.md` | `60ED91ADAD19` | Defect, matrix, 27 changed shapes |
| `bore-fix.patch` | `D088E13359DC` | 42,632 bytes |
| `licence-controls-report.md` | `A79941EC4957` | Gate, closure, tool texts |
| `licence-controls.patch` | `6A47713FFFA5` | 80,968 bytes |
| `desktop-edit-checklist.md` | `EFEB39380AF0` | The unrun GUI test |
| `integration-assessment.md` | `D0671D02B723` | Seam, archive, licence position |
| `resolver-evidence.md` | `7821FE3CF22C` | Binding evidence, 26 rows |

Harnesses: `harness.zip`, `metrology-harness-v3.zip`, `resolver-harness.zip`, `breadth-artifacts.zip`, `benchmark-artifacts.zip`, `v053-compat-evidence.zip`.

---

*Where documents disagree, this report states which reading the evidence supports and why. No number here was accepted from an agent's summary alone; the geometry numbers were independently measured, and the repository numbers were reproduced from the test logs.*
