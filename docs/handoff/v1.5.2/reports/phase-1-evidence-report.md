# Phase 1 scoped run — headless plate experiment

## SolidCraft v0.52.0 as a candidate native backend for TinkerQuarry

**Prepared December 2, 2026.** Consolidated by the workstream orchestrator from three independent agent investigations, and checked against the published evidence rather than the agents' summaries.

**Status: complete for the authorized scope. Gate A remains open.**

---

## 1. Bottom line

At SolidCraft v0.52.0 on Windows x64, driven headless, the released CLI builds the KimCAD plate, keeps the bore as a driven dimension through native save and cold reopen, changes it from 5 mm to 8 mm, and exports valid STEP and STL. Every export passes the acceptance tolerances at both diameters when measured by a harness that never saw the producing agent's numbers.

The experiment also produced three findings that matter more than the pass:

1. **TinkerQuarry's plate path can silently build the wrong bore, and one phrasing actively corrupts a correct request** into a 49 mm bore. Its printability gate cannot detect either case.
2. **SolidCraft will accept a bore larger than the plate** and return four disconnected bodies with exit 0 and no warning.
3. **PrintProof3D flags the vertical bore wall of a valid plate** as an unsupported overhang, because its rule catches slightly tilted tessellation triangles.

None of the three were in the Phase 0 record.

What this is: one design, one family, one host, one format version, headless only. It is a narrow capability statement, not a phase completion and not a clearance.

---

## 2. Authorization and bounds

the project owner authorized a single isolated headless plate experiment pinned at SolidCraft **v0.52.0**, with an evidence report and a reproducible harness as deliverables. Interactive desktop use was not authorized. Nothing beyond that was permitted, and nothing beyond it was done.

Held throughout:

- Headless CLI only. No desktop app, no portable GUI, no visible window, no MSI, no machine-wide install.
- No production repository changed, no push, no pull request, no external publication, no paid service.
- No code signing, no Defender exclusion, no protection disabled.
- The GitHub PAT was never printed, persisted or passed on the command line; it was used only through the local helper for two reads.

The binaries are unsigned upstream. Defender and SmartScreen did not block them here; nothing was disabled to achieve that.

---

## 3. Provenance

Every asset was hashed before the CLI was executed, and matched against both the release metadata and `SHA256SUMS.txt`.

| Asset | Bytes | SHA-256 | Verified |
|---|---:|---|---|
| `solidcraft-cli-0.52.0-windows-x64.zip` | 99,681,837 | `f4116ed0385ca3cb788ceba84bd01c0996685c0ca5dfeef20e6137d479909f85` | yes |
| `solidcraft-windows-x64-portable.zip` | 253,142,818 | `f994c8b452f05cfb56569765ef3074c953f01b21260301d7944c1ca995ba04da` | yes |
| `SHA256SUMS.txt` | 5,854 | `321786c95717acbbafa9104dcaca651aaa546d6e1d1f0a118ecf073dbbba9b7b` | yes |

Phase 0's published hashes are confirmed, not contradicted.

- Extracted `solidcraft-cli.exe`: 311,104,512 bytes, SHA-256 `9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`.
- `--version` → `solidcraft-cli 0.52.0`. 994 commands. Command schemas are 8,972,525 bytes.
- Native design format `solidcraft/75`; container format `solidcraft-container/1`.
- The portable archive was verified but never extracted or run.

Two provenance limits stay open: the Windows binaries are unsigned and there is no independent build attestation, so a matching hash establishes identity of the download, not the provenance of the build.

---

## 4. Geometry results

Measured independently by a harness written before any artifact existed, from the files only. The producing agent's numbers and report were withheld until the verdicts were written.

| Run | Bore | STL verdict | STEP verdict | STL volume (mm³) | STEP B-rep volume (mm³) | Measured diameter (mm) |
|---|---|---|---:|---:|---:|---:|
| `plate-5mm-rep1` | 5.000 | PASS | PASS | 24,804.306470 | 24,803.650459151 | 4.999927 |
| `plate-5mm-rep2` | 5.000 | PASS | PASS | 24,804.306470 | 24,803.650459151 | 4.999927 |
| `plate-5mm-rep3` | 5.000 | PASS | PASS | 24,804.306470 | 24,803.650459151 | 4.999927 |
| `plate-8mm-01` | 8.000 | PASS | PASS | 24,498.509009 | 24,497.345175426 | 7.999961 |

Closed-form values are 24,803.650459150638 mm³ and 24,497.345175425635 mm³.

**What the numbers mean.**

- The STL volumes sit **+0.0026%** and **+0.0048%** above closed form. That is the inscribed-polygon effect and it is the honest mesh number. The B-rep being nearly exact says nothing about the mesh, and the two are never averaged.
- The three 5 mm STLs are byte-identical (`11f36572…`), as are their STEP files (`e7ce24fc…`). The 8 mm pair is `86fd3232…` and `d5fd2ef3…`.
- STL topology at 5 mm: 5,520 triangles, 2,760 welded vertices, 8,280 undirected edges each appearing exactly twice, zero boundary or non-manifold edges, one connected component, consistent outward orientation. At 8 mm: 4,736 triangles, 7,104 edges, same properties.
- STEP contains exactly one solid with six planar faces and one cylindrical face. Radius is exactly 2.500000 mm or 4.000000 mm, axis vertical through (25,25). Nothing else is present.
- Bore centres are within 1.4 × 10⁻⁵ mm of (25,25). Worst per-vertex diameter deviation is 0.000386 mm at 5 mm and 0.000268 mm at 8 mm, against a 0.05 mm tolerance.
- The STEP envelope is 50.0000002 × 50.0000002 × 10.0000002 mm, i.e. 0.2 µm over nominal. That is B-rep tolerance, well inside the harness's ±0.05 mm, but it is not exact and should not be reported as exact.

**Reconciling the two precision claims.** The producing agent reported the B-rep volume as equal to analytic "to 14 decimal places"; the measurement agent reported a difference of 4.08 × 10⁻⁵ mm³ and said it could not reproduce that precision. Both statements are literally true and they do not conflict:

- Against the **closed-form value**, the producing agent's figure is exact at float64 (difference 0.0) and the independent reader is 3.6 × 10⁻¹⁰ mm³ off.
- The 4.08 × 10⁻⁵ figure is the gap to the **four-decimal constant** 24,803.6505 quoted in the plan, which is simply a rounded reference.

So the two measurements agree to better than 4 × 10⁻¹⁰ mm³; the apparent disagreement is the precision of the reference, not of the result.

---

## 5. Determinism

Three independent 5 mm runs produced identical canonical mesh hashes and byte-identical cache-free native documents (`b8f6c3a2…`).

One caution worth keeping: the **cached** container files differ slightly between repeats in save metadata, so raw `.sc` bytes are not a determinism signal. The history and the mesh are. Any future comparison should hash the canonical mesh or the cache-free document, never the saved container.

The harness was re-run in a separate empty verification root holding only the three verified archives, and reproduced the same hashes and volumes.

---

## 6. Editable identity (cold reopen)

The saved document is 1,010 bytes with the geometry cache stripped. Across separate processes, a fresh one reopened it and reported `solidcraft/75` at version 0.52.0 with three timeline features named `Plate`, `Bore`, `Bore Cut`.

The bore is not a literal. A user parameter `bore_d` feeds a model parameter `d4`, which drives the circle's diameter constraint `k1`, whose centre is the expression `plate_w / 2`, `plate_d / 2`. A headless `parameters.change` on `bore_d` from 5 mm to 8 mm regenerated correct STEP and STL, and left the 5 mm source document's hash unchanged.

**Limit on this section.** It rests on the producing agent's introspection of the native documents. The measurement agent hashed and sized those documents but deliberately did not read them, and correctly declined to infer feature names from geometry. The geometry is consistent with one slab and one cylindrical through-hole and nothing else, which is as far as independent evidence goes.

---

## 7. Failure and interruption behaviour

Six failure classes were exercised in fresh directories, each followed by a clean retry in another fresh directory.

| Case | Result |
|---|---|
| Negative diameter (-5 mm) | Non-zero exit, nothing written, verbatim per-feature error |
| Zero diameter | Non-zero exit, "would shrink bore_circle to a point", values not changed |
| Broken sketch reference | Non-zero exit, "no sketch `NoSuchSketch`" |
| Unknown command | Non-zero exit, "unknown command `solid.nonexistent`" |
| Unsupported export format (`fcstd`) | Non-zero exit, explicit refusal |
| Kill 3.1 s into an 800-box build | Exit -1, `interrupted.sc` absent, last-good byte-identical |

In every case the last-good document was unchanged, and an independent inventory found **no STL or STEP anywhere** under the failure or retry directories. The six `last-good.sc` files are the same 1,010-byte file, hash `b8f6c3a2…`.

No warning was emitted by any promoted run. `open_bodies_skipped` was 0 throughout. That is an absence in these runs, not proof that the skipped-body path can never fire for other geometry.

---

## 8. Validation findings

### 8.1 SolidCraft will not refuse a destructive cut

A 60 mm bore on the 50 mm plate exits **0**, writes a design, emits no error and no warning, and returns **four disconnected bodies** totalling 1,227 mm³.

This is the single most important operational finding for an adapter. "Exit 0 and no warnings" is not validation. The caller must check the requested bore against the envelope, and must check that exactly one body came back, before promoting anything.

### 8.2 PrintProof3D flags a valid vertical bore wall

All four runs returned exit 1 with status `warning`, confidence `high`, and one major issue, `OVERHANG_UNSUPPORTED` — 831 triangles at 5 mm, 423 at 8 mm, against a 45° limit.

The counts were reproduced exactly by applying the tool's own rule to the same STL. The selected facets are bore-wall tessellation triangles whose fitted normals tilt slightly downward; no flagged facet is more than about 5° from vertical. There is no genuine overhang on this part.

So this is a false positive class: **a vertical tessellated hole will be reported as an unsupported overhang by PrintProof3D 0.6.2**. It does not change the geometric verdict, and it is not a defect in the part. It does mean a warning from that validator cannot be treated as evidence of a bad part without classifying it first.

No manifold, bounding-box, bed-contact or material issue was reported.

---

## 9. The TinkerQuarry bore-binding defect

This is independent of SolidCraft. It is established at TinkerQuarry `c8bea4b1` by executed offline reproduction, no model calls.

`derive_values` reads only `plan.dimensions` and the bounding box. It never reads `DesignPlan.features`. A typed `Feature.diameter_mm = 5` therefore resolves to the plate family's **8 mm default**, and `bind_prompt_dimensions` is the only other route.

| Input shape | Resolved `hole_d` |
|---|---:|
| Plan dimension `hole_d` / `hole_diameter` / `bore` / `diameter` = 5 | 5 |
| Prompt contains `5 mm bore` / `5 mm hole` / `5 mm diameter` | 5 |
| KimCadCodex fixture prose as written ("diameter of 5mm") | 5 |
| Typed feature `diameter_mm=5` only, no named dimension | **8** |
| Plan dimension `{"hole": 5}` (not a family key) | **8** |
| Planner emits `hole_d=8`, prose asks for 5 mm | **8**, no note |
| Replay with empty prompt (saved design, bench, batch) | **8** |
| `Ø5`, `5 mm please`, `hole of diameter 5` | **8** |
| **"a 50 mm diameter plate with a 5 mm bore"** | **49** |
| Raw `x_mm/y_mm/z_mm` keys instead of `width/depth/height` | 60 / 50 / 6 / **5**, with a wrong "depth of 50 mm" note |

Two corrections to the earlier handoff record:

- The fixture prose **does** bind 5 mm today, because `5mm` tokenizes to `5` + `mm` and `diameter` sits adjacent. The handoff's stronger claim was too pessimistic.
- `hole` is not a dimension key. It is only a prompt anchor word. A plan carrying `{"hole": 5}` resolves 8 mm.

And one finding worse than a silent default: the 49 mm case. `diameter` is one of `hole_d`'s dimension keys, so the plate's own diameter is consumed as the bore, the real 5 mm is skipped as already bound, and the gap rule clamps to width minus one. The user is shown the note "Used your stated hole diameter of 50 mm."

Why nothing catches it:

- `pipeline.py:545-554` overwrites the plan with the template's own resolved values before the gate runs, so the gate validates the template against itself.
- `run_gate` checks only the envelope and wall keys. **Nothing measures the bore.**
- The live-slider path (`pipeline.py:791-828`) reuses stored values and never re-binds, so a wrong 8 mm persists through every slider drag.
- No pinned test covers any of it. No test would fail if features began to bind, and none would fail if the plate kept building 8 mm from a 5 mm request.

---

## 10. Integration seam and archive

`Pipeline._build_from_template` (`pipeline.py:984-1025`) is the single place a runner should attach: one pure source emission, one renderer call, load, validate, gate, a fixed 7-tuple, no retry. The recommended shape follows the existing PrintProof3D pattern — injectable runner, `binary: Path | None`, `scrubbed_env()`, never raises — plus a per-family backend declaration, which leaves the 7-tuple and both call sites untouched.

Two constraints are easy to miss. The source text is produced by the builder, not the renderer, and `RenderResult.backend` is documented as a closed set `"openscad" | "cadquery"` that the report surfaces in three places, so a third backend is not additive. And `step_path` is not a generic artifact channel: `_serve_step` hardcodes `application/step` and the filename.

**Archive correction.** The `.scad` source already travels inside `meta.json`, not as a separate file. A native `.sc` document stored the same way survives export and import with **no change** to the three-file allowlist. Only a standalone `.sc` file is dropped, and a native-only archive exports `meta.json` alone and is rejected cleanly. The archive contract is therefore not an obstacle to a first prototype.

---

## 11. Licence and provenance position

Nothing is cleared. The code is MIT OR Apache-2.0, but branding, fonts, the vendored solidcore component and third-party crates carry additional terms, and TinkerQuarry is GPL-2.0-only with an enforced isolation policy for specified geometry dependencies.

Two findings are true today and are **not** caused by SolidCraft:

1. `scripts/license_scan.py` reads `requirements.lock` and engine imports only. It never inspects `tools/` binaries or npm packages. Any external engine binary added there would pass the gate silently.
2. `build_installer.py:190-203` stages `LICENSE` but not `THIRD_PARTY_LICENSES.md`, and no engine endpoint serves the notices file. **The shipped installer currently carries the GPL text with no third-party notices at all.** Adding a fourth third-party engine enlarges an existing gap.

Both deserve their own decision regardless of what happens with SolidCraft.

---

## 12. What this does not establish

- Gate A is not cleared. One plate at one pin does not clear a gate that asks for 15 preselected cases across primitives, brackets, enclosures, precision fits, threads, a curved or lofted part and an assembly, with three repetitions each.
- No GUI edit was performed or observed. The plan's Phase 1 asks for a GUI dimension edit, regeneration and export; that portion is untested.
- No MCP transport was exercised.
- No design other than this plate was built.
- No MSI, no installed layout, no installer behaviour.
- No licence clearance, redistribution right or legal opinion.
- No binary reproducibility or build attestation.
- No slicer acceptance, printer submission, physical fit, load capacity or material suitability.
- No test of whether the skipped-body warning path can fire for other geometry.
- `solidcraft/75` is release-specific. An archived native document needs a format-version stamp and a compatibility window before anyone depends on reopening it later.

---

## 13. Open decisions

| # | Decision | Why it cannot wait indefinitely |
|---|---|---|
| A | Authorize the wider benchmark (plan §6, 15 cases) | One plate is a capability probe; the benchmark is what would support a backend decision |
| B | Authorize the desktop GUI edit and reopen test | The only untested piece of the plan's Phase 1, and the one Phase 0 could not settle from source |
| C | Fix the bore-binding defect in TinkerQuarry | Independent of SolidCraft; today a typed feature silently yields 8 mm and one phrasing yields 49 mm |
| D | Fix the two licence-control gaps | Pre-existing; the installer ships without third-party notices |
| E | Decide when to evaluate v0.53.0 and the 75 to 76 format migration | v0.53.0 shipped November 30 and changes native formats |
| F | Decide whether a thin adapter prototype is wanted | Not authorized; the seam is now specified well enough to build against |

For C, the shape is a choice, not a single answer: bind typed features, reject a typed-feature-only plan explicitly, narrow the phrase binder so `diameter` on a plate cannot claim the bore, add a bore-versus-envelope check, and add tests that pin both directions.

---

## 14. Evidence index

All in the Shared File Space under `plate-experiment/`.

| File | What it is |
|---|---|
| `run-report.md` | The producing agent's full account of the 17 runs |
| `manifest.json` | Aggregate manifest: assets, tool, runs, warnings |
| `harness.zip` | Re-runnable PowerShell harness, STL measure script, expected values |
| `artifacts-v052.zip` | 304 entries: every promoted run, native documents, STEP, STL, logs, introspection |
| `metrology-report.md` | Independent measurement, per-artifact, with the not-performed list |
| `metrology-results.json` | Machine-readable results |
| `metrology-harness.zip` | Measurement harness, self-tests, profiles, raw validator output |
| `resolver-evidence.md` | TinkerQuarry bore binding, executed, with the input-shape table |
| `resolver-harness.zip` | Resolver scripts, fixture, evidence copy |
| `integration-assessment.md` | Seam, archive contract, licence and provenance position |

Artifact hashes for the geometry are in section 4 and in `metrology-results.json`. The space copies were re-hashed by the orchestrator and match what the agents reported.

---

## 15. Reproduction

```powershell
pwsh -NoProfile -File run-plate-experiment.ps1 -Root WORKSPACE/solidcraft-phase1
```

The harness re-verifies all three release hashes before executing anything, refuses to run on a mismatch, uses one fresh staging directory per attempt, and promotes only complete runs.

Measurement:

```
python -m metrology.cli selftest --outdir <dir>
python -m metrology.cli measure --config <cases.json> --outdir <dir>
python -m metrology.report --results <dir>\metrology-results.json --notes <notes.md> --out <dir>\metrology-report.md
```

Resolver:

```
see plate-experiment/resolver-harness.zip README for the exact fixture fetch and expected output
```

---

*Consolidated from `run-report.md`, `metrology-report.md`, `resolver-evidence.md` and `integration-assessment.md`. Where those documents disagree, this report says which reading the evidence supports. Nothing here is verified by a source other than the artifacts named above.*
