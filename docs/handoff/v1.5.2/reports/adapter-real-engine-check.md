# SolidCraft adapter: real-engine check (TASK-19)

Run 2026-12-02 on `the Windows test host` against the real SolidCraft 0.52.0 engine.

- Engine: `WORKSPACE/solidcraft-phase1\desktop-v0520\solidcraft-0.52.0-windows-x64-portable\solidcraft-cli.exe`
- `--version` → `solidcraft-cli 0.52.0` (exit 0)
- SHA-256 `9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`, 311,104,512 bytes, the same binary hash recorded in the phase-1 benchmark manifests.
- Read-only: the install was never modified. Every document used was a copy under `WORKSPACE/sc-task19\real-run\`. No adapter code changed.
- Below, `$SC` is the engine path above.

## Verdict

| Case | Real engine | Gate 1: document format | Gate 2: bodies / volume |
|---|---|---|---|
| 5 mm bore, 50 x 50 x 10 plate, full `SolidCraftAdapter.render()` | build + export exit 0, empty stdout/stderr | **pass** (`solidcraft/75`) | **pass**: 1 body, 24,804.306 mm³, 99.2% fill |
| Format-76 document from 0.53.0 | export exit 0, one stderr warning | **refused** (`UnsupportedDesignFormat`), no engine call | not reached |
| 60 mm bore in a 50 x 50 x 10 plate (archived) | export exit 0, empty stderr | **pass** (`solidcraft/75`) | **refused**: 4 disconnected bodies; volume arm also refuses at 4.9% |

Both gates do work the engine does not do. Nothing in the run required an adapter change.

## Case 1: 5 mm plate through the full adapter seam

Match values (`pierced_mount_pad`, the same values `default_registry().match()` derives from a
"mounting plate" plan at 50 x 50 x 10 with a 5 mm hole): `width=50, depth=50, height=10, hole_d=5`.

Commands the adapter executed:

```text
"$SC" run WORKSPACE/sc-task19\real-run\case1-5mm\plate5.solidcraft-build.json --save WORKSPACE/sc-task19\real-run\case1-5mm\plate5.sc --results --json-out WORKSPACE/sc-task19\real-run\case1-5mm\plate5.solidcraft-build-results.json
"$SC" run WORKSPACE/sc-task19\real-run\case1-5mm\plate5.solidcraft-export.json --in WORKSPACE/sc-task19\real-run\case1-5mm\plate5.sc --results --json-out WORKSPACE/sc-task19\real-run\case1-5mm\plate5.solidcraft-export-results.json
```

Engine output: both exit 0, stdout empty, stderr empty (0.578 s and 0.122 s).

Gate results:

- Gate 1: `check_document_format` returned `solidcraft/75`.
- Gate 2: `check_build_result` returned fill `0.9921722588177222`. Mesh: 1 body, watertight, 5,520 faces, bbox `(50.0, 50.0, 10.0)`.
- Measured volume `24,804.306470443054 mm³` against the known-good document's recorded `24,803.6504591506 mm³`: absolute error `0.656 mm³`, relative error `2.64e-05`.
- STEP export: 11,426 bytes.

The known-good document itself was copied to `case1-5mm\known-good-plate5.sc` and gated:
format `solidcraft/75`, gate 1 accepted it. The original was not touched.

## Case 2: format-76 document

Source: `plate-experiment/v053-compat-evidence.zip` → `copies\plate5-v053-format76.sc`
(1,009 bytes, SHA-256 `3f7e9270…`, `document.json` declares `solidcraft/76`,
`container.json` declares `solidcraft-container/1`). Copy used for the run.

The engine really does accept it:

```text
"$SC" run ...\case2-format76\format76.export.json --in ...\case2-format76\plate5-v053-format76.sc --results --json-out ...\format76.export-results.json
exit 0
stderr: C:\...\plate5-v053-format76.sc: warning: Saved by a newer SolidCraft (format 76, this version reads up to 75). If something's missing, update.
```

It produced a usable part: STEP 11,436 bytes, STL 276,084 bytes, mesh 1 body,
`24,804.306470443054 mm³`, bbox `(50, 50, 10)`, watertight. Exit 0 and geometry are not enough
to catch a wrong format.

Gate 1 then refused the same copy and made no engine call:

```text
UnsupportedDesignFormat: SolidCraft document '...\plate5-v053-format76.sc' declares design format
'solidcraft/76'; KimCad pins SolidCraft 0.52.0 (commit 4ae1032c) and accepts exactly
'solidcraft/75'. Nothing was built. Re-save the document with SolidCraft 0.52.0, or re-run the
benchmark on the new version before moving the pin.
```

## Case 3: 60 mm bore in a 50 mm plate

The exact archived case is `promoted/observations-bore-60mm` inside
`plate-experiment/artifacts-v052.zip`, not in `breadth-artifacts.zip` or
`benchmark-artifacts.zip`. (`benchmark-artifacts.zip` has a related negative control,
`10-oversize-bore`: a 50 mm bore in a 40 mm plate, five bodies, 2,741.97 mm³ STL. The exact
60-in-50 four-body document is the phase-1 promoted observation.)

Archived document: `plate60.sc`, 27,669 bytes, SHA-256 `b8b75303…`, format `solidcraft/75`,
`bore_d = 60 mm` on `plate_w = plate_d = 50 mm`. Copied to `case3-60mm\plate60.sc`.

Engine export of the copy:

```text
"$SC" run ...\case3-60mm\plate60.export.json --in ...\case3-60mm\plate60.sc --results --json-out ...\plate60.export-results.json
exit 0, stdout empty, stderr empty
```

Mesh: **4 bodies**, 3 stray, watertight, 3,376 faces, bbox `(50, 50, 10)`,
`1,227.860808237593 mm³`. The archive's own B-rep eval totals `1,227.2217303722964 mm³`
(4 x 306.8054), so the mesh agrees to 0.05%; the split is real, not a tessellation artifact.

Gate 2 on that real mesh:

```text
ImplausibleBuildResult: The SolidCraft build came out as 4 disconnected bodies instead of a
single solid, so the geometry was cut apart rather than cut. A clean exit and no warnings do not
make it a valid part. Nothing was built — check the bore against the 50 x 50 x 10 mm envelope.
```

The same mesh with `parts=4` (so the body arm passes) reaches the volume arm:

```text
ImplausibleBuildResult: The SolidCraft build measured 1227.9 mm³, 4.9% of its 25000 mm³
envelope — outside the plausible range (5% to 101%). A clean exit and no warnings do not make it
a valid part. Nothing was built.
```

The adapter seam produces the same refusal. A direct `TemplateMatch` at 60 mm ran build + export
on the real engine (both exit 0, empty stderr) and `render()` raised the same
`ImplausibleBuildResult`; the mesh it wrote is the same 4-body, 1,227.86 mm³ result.

## Friction

1. **The motivating 60-in-50 example is unreachable through the production match path.** Asking
   `default_registry().match()` for a 60 mm hole in a 50 mm plate raises
   `TemplateResolutionError: The hole diameter of 60 mm cannot fit inside the width of 50 mm: it
   would cut the part apart or leave no wall.` before any engine call. The body gate was
   therefore exercised with an explicit `TemplateMatch` and with the archived document. The gate
   is still correct and valuable as defence in depth, but the adapter docstring's example
   describes a state the resolver now prevents. This is the one assumption the real run
   contradicted; no change was made.
2. **No document-input seam.** `render()` builds only from a command list. Archived documents
   cannot go through it; the gates had to be called directly on meshes exported by a separate
   CLI invocation. That is how cases 2 and 3 were checked.
3. **Gate 2 loses the engine's output on refusal.** `render()` raises before returning
   `RenderResult`, so the successful build/export stdout/stderr is discarded. The harness had to
   wrap the runner to capture it for this report.
4. **`run --save` writes a cached document.** The adapter's 5 mm document is 34,784 bytes
   (`document.json` 1,395 bytes plus a `cache/` member), versus the 1,010-byte cache-free
   known-good document. The benchmark produced cache-free documents with a separate
   `exec --in <doc> file.save_as {"cache": false}` step; the adapter has no equivalent and no
   document-size gate. Format gate 1 reads `document.json` correctly either way.
5. **STL export sets no `chord`.** The adapter's export command is bare `file.export_stl`; the
   benchmark used `chord: 0.05`. The 5 mm plate came out with 5,520 faces / 276 KB. Volume
   agreement with the known-good B-rep is 2.6e-05, so no gate impact, but facet density and file
   size are uncontrolled.
6. **The commit pin is not verifiable from the binary.** `--version` prints only the version. The
   pin's commit is confirmed by the binary hash matching the benchmark's recorded hash, not by
   the engine itself.
7. **The volume floor sits just under the observed failure.** The 60-in-50 result is 4.9% fill
   against a 5% floor: the volume arm would catch it, but only barely. Body count is the arm that
   fires first and is the robust detector for this failure.

## Reproduce

- Harness: `WORKSPACE/sc-task19\harness.py` on `the Windows test host`; published beside this report as
  `plate-experiment/adapter-real-engine-check-harness.py`.
- Full captured results, including every argv, exit code, stdout/stderr and mesh report:
  `WORKSPACE/sc-task19\real-run\results.json`.
- Inputs: known-good `desktop-edit\plate5-5mm-baseline.sc` (SHA-256 `b8f6c3a2…`),
  `v053\copies\plate5-v053-format76.sc`, and
  `promoted/observations-bore-60mm\plate60.sc` from `artifacts-v052.zip`.
