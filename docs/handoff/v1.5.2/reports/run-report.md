# Headless plate experiment — SolidCraft v0.52.0

**Status: complete.** All 17 harness runs completed. Sixteen are validity,
failure or retry checks that passed; the seventeenth is a boundary observation
recorded separately. Three clean 5 mm
repeats produced the same closed geometry, the named bore survived a cold reopen
as an editable driven dimension, the headless edit to 8 mm regenerated correct
STEP and STL, and all four failure classes produced explicit non-destructive
behaviour with a clean retry.

- Pin: `tangency-labs/solidcraft` **v0.52.0**, commit `4ae1032cb75d15c45d07621107834ada04294aa7`
- Tool: `solidcraft-cli 0.52.0`, Windows x64, headless only
- Native design format: **`solidcraft/75`**; container format: `solidcraft-container/1`
- Primary working root: `WORKSPACE/solidcraft-phase1`
- Raw evidence: `evidence\` (per-run manifests, promoted runs, introspection)

## Verdict

At the reviewed pin, the released Windows CLI can build the KimCAD plate from
explicit commands, keep the bore as a **named driving dimension** through native
save and cold reopen, change that dimension headlessly from 5 mm to 8 mm, and
export valid STEP and STL with no warnings or skipped bodies.

This is a narrow headless capability statement. It does not test the desktop
GUI, the MSI, MCP, native edit ergonomics, redistribution, or any design other
than this plate.

## Pin, acquisition and hash verification

All three assets were downloaded from the official v0.52.0 release and hashed
**before** the CLI was executed. The hashes match both the release asset
metadata (`digest` from the GitHub API) and `SHA256SUMS.txt`.

| Asset | URL | Bytes | SHA-256 | Verified |
|---|---|---:|---|---|
| `solidcraft-cli-0.52.0-windows-x64.zip` | https://github.com/tangency-labs/solidcraft/releases/download/v0.52.0/solidcraft-cli-0.52.0-windows-x64.zip | 99,681,837 | `f4116ed0385ca3cb788ceba84bd01c0996685c0ca5dfeef20e6137d479909f85` | yes |
| `solidcraft-windows-x64-portable.zip` | https://github.com/tangency-labs/solidcraft/releases/download/v0.52.0/solidcraft-windows-x64-portable.zip | 253,142,818 | `f994c8b452f05cfb56569765ef3074c953f01b21260301d7944c1ca995ba04da` | yes |
| `SHA256SUMS.txt` | https://github.com/tangency-labs/solidcraft/releases/download/v0.52.0/SHA256SUMS.txt | 5,854 | `321786c95717acbbafa9104dcaca651aaa546d6e1d1f0a118ecf073dbbba9b7b` | yes |

Phase 0 values for the CLI and portable archives are **confirmed**, not
contradicted. Release metadata: tag `v0.52.0`, published
`2026-11-29T03:45:03Z`, `prerelease: false`. The portable ZIP was verified and
never extracted or run. The MSI was not downloaded or installed.

Extracted CLI executable: `solidcraft-cli.exe`, 311,104,512 bytes, SHA-256
`9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`.

The Windows binaries are unsigned. Defender and SmartScreen did not block the
CLI in this environment; no protection was disabled, no exclusion was added and
nothing was signed.

## Tool identity and introspection

- `--version` → `solidcraft-cli 0.52.0`
- Native design format reported by the saved document: `solidcraft/75`
- Container format: `solidcraft-container/1`
- Command registry: 994 commands; `commands --schemas` output is 8,972,525 bytes
- Full `--help`, `commands --schemas`, the registry and per-command schemas for
  the commands used are in `evidence\introspection\`

The named dimension is not a free-form label. It is produced by a parameter
referenced from the circle's `diameter` expression:

```json
{"command":"parameters.add","params":{"name":"bore_d","expression":"5 mm"}}
{"command":"sketch.circle.center","params":{"center":["plate_w / 2","plate_d / 2"],
 "diameter":"bore_d","id":"bore_circle"}}
```

The saved document records this as a diameter constraint `k1` whose parameter is
`d4`, and model parameter `d4` has `expr = "bore_d"`. Changing `bore_d` with
`parameters.change` therefore changes the dimension, not a literal radius.

## Plate definition (explicit values only)

```json
{"commands":[
 {"command":"parameters.add","params":{"name":"plate_w","expression":"50 mm","comment":"plate width"}},
 {"command":"parameters.add","params":{"name":"plate_d","expression":"50 mm","comment":"plate depth"}},
 {"command":"parameters.add","params":{"name":"plate_h","expression":"10 mm","comment":"plate height"}},
 {"command":"parameters.add","params":{"name":"bore_d","expression":"5 mm","comment":"driving bore diameter"}},
 {"command":"solid.box","params":{"length":"plate_w","width":"plate_d","height":"plate_h",
  "corner":[0,0,0],"body_name":"Plate","name":"Plate"}},
 {"command":"sketch.create","params":{"plane":"XY","name":"Bore"}},
 {"command":"sketch.circle.center","params":{"center":["plate_w / 2","plate_d / 2"],
  "diameter":"bore_d","id":"bore_circle"}},
 {"command":"sketch.finish","params":{}},
 {"command":"solid.extrude","params":{"distance":"plate_h","direction":"positive",
  "operation":"cut","name":"Bore Cut"}}
]}
```

No value is inferred or defaulted: width, depth, height, centre and driving
diameter are explicit.

## Method and process boundaries

Each run has a fresh staging directory under `runs\`. For a clean run:

1. **Process 1** — `run build.json --save plate5.sc --results --json-out ...`
2. **Process 2** — `exec --in plate5.sc file.save_as {"cache":false,...}` writes
   `plate5-cachefree.sc` (1,010 bytes: feature history, no geometry cache).
3. **Processes 3+** — `script`, `eval`, `textconv`, an export script and
   `inspect.measure` all open `plate5-cachefree.sc` cold, so the model is rebuilt
   from feature history rather than read from a cache.

For 8 mm, a new process runs `parameters.change` on `bore_d` with
`--in plate5-cachefree.sc --save plate8.sc`; further new processes save a
cache-free copy, dump history, measure and export.

The exact argv of every process is recorded in each run's `commands.log` and
repeated in its `manifest.json`. The harness is re-runnable from those commands.

## Results

| Run | SolidCraft volume (mm³) | STL volume (mm³) | Measured bore (mm) | STL bore ring (mm) | STEP cylinder radius (mm) |
|---|---:|---:|---:|---|---:|
| `plate-5mm-rep1` | 24,803.65045915064 | 24,804.30647044308 | 5.0 | 4.9999994–5.0000020 | 2.5 |
| `plate-5mm-rep2` | 24,803.65045915064 | 24,804.30647044308 | 5.0 | 4.9999994–5.0000020 | 2.5 |
| `plate-5mm-rep3` | 24,803.65045915064 | 24,804.30647044308 | 5.0 | 4.9999994–5.0000020 | 2.5 |
| `plate-8mm-01` | 24,497.345175425635 | 24,498.50900940434 | 8.0 | 7.9999978–8.0000022 | 4.0 |

Every run: one body, closed, envelope 0,0,0 to 50,50,10 mm, bore centre (25,25),
STL open edges 0 and non-manifold edges 0. Analytic volumes are
24,803.65045915064 mm³ and 24,497.345175425635 mm³; all are within the 0.5 %
gate and all diameters within 0.05 mm.

The three 5 mm repeats have identical canonical STL geometry hashes
(`1f7e87e7c1274eb324458e0e6d152c3c990d7e3240f830ed9ffd62fc9381d205`) and
identical volumes. Their cache-free native documents are byte-identical
(`b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36`). The
cached `plate5.sc` files differ slightly between repeats in container save
metadata, so raw container bytes are not a geometry determinism signal; the
history and mesh hashes are.

Key artifact hashes:

| Artifact | SHA-256 |
|---|---|
| 5 mm `plate5-cachefree.sc` | `b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36` |
| 5 mm `plate5.step` (all repeats) | `e7ce24fcc960df865ad5dc67663faf70b13e66d8da316819319b538b21a8c905` |
| 5 mm `plate5.stl` (all repeats) | `11f36572cd86c4363f65d5a0f7fd5534c1c6bae68611d16adcddd7124b9ee1b4` |
| 8 mm `plate8-cachefree.sc` | `837bd8dc3150ff0552a32b467f43d312773dba5536bdb4f6494c2760581068f6` |
| 8 mm `plate8.step` | `d5fd2ef3669e4bb1bcef160fc04544192c08b10c449de47df5b2e2d4cfd408f8` |
| 8 mm `plate8.stl` | `86fd3232a8ba63523ba90edaa03868c67a69579de0c1583fc9baffcf5f65dae5` |

## Cold reopen and editable identity

After process exit and cold reopen, `script` exports the history and reports
`format: solidcraft/75`, version `0.52.0`, three `timeline.add` features named
`Plate`, `Bore`, `Bore Cut`. The saved document contains:

- `bore_d` = `5 mm` (user parameter)
- `d4` = `bore_d` (model parameter)
- diameter constraint `k1` on `bore_circle`, parameter `d4`, value `5.0`
- centre point `p1` with `x = "plate_w / 2"`, `y = "plate_d / 2"`

Changing `bore_d` to `8 mm` from that saved document produced
`bore_d = 8 mm`, `d4 = bore_d` (value 8.0), circle radius 4.0, volume
24,497.345175425635 mm³, and STEP cylinder radius 4.0. The 5 mm source document's
hash was unchanged. The driving identity survived the cold reopen and the edit.

## Failure behaviour

All four required failure classes were exercised in fresh directories, plus a zero-diameter case and a refused export format. In every
case the exit was non-zero, no save was written, the last-good document hash was
unchanged, and each failure was followed by a clean 5 mm build in its own fresh retry stage.

Verbatim errors:

- **Invalid diameter** (`bore_d = -5 mm`):
  ```
  error: 2 timeline feature(s) failed, so nothing was written (--allow-errors writes the bodies anyway):
    Bore: invalid value: dimension value -5
    Bore Cut: sketch `Bore` failed: invalid value: dimension value -5
  ```
- **Zero diameter** (`bore_d = 0 mm`):
  ```
  error: step 1 (parameters.change): sketch `Bore`: that would shrink bore_circle to a point: its constraints can only be met without it; the values were not changed
  ```
- **Broken feature reference** (extrude from `NoSuchSketch`):
  ```
  error: step 1 (solid.extrude): invalid parameters for `solid.extrude`: no sketch `NoSuchSketch`
  ```
- **Unsupported operation** (`solid.nonexistent`):
  ```
  error: step 1 (solid.nonexistent): unknown command `solid.nonexistent`
  ```
- **Unsupported export format** (`format: fcstd`):
  ```
  error: step 1 (file.export): bad.fcstd: FreeCAD files cannot be exported yet: cadmpeg's FreeCAD writer only writes back a FreeCAD file it read, and makes no new one from a design
  ```

**Interruption before save:** an 800-box build was killed 3,109 ms after start,
while still running (exit code `-1`). `interrupted.sc` was never created and the
pre-existing last-good file was byte-identical afterwards. The clean 5 mm build
then succeeded in a fresh stage.

## Warnings

No warning was emitted by any promoted run. Specifically, no export reply
contained a `skipped` or `warnings` entry, no build/eval result contained a
non-null `warning`, and `open_bodies_skipped` was 0. The `no_skipped_body_warnings`
check passed with an empty actual value in every run.

In the clean and 8 mm runs, the only non-empty stderr was the `script` command's informational note,
`<run>\history.json: 7 steps`. It is a note, not a warning. The failure runs' stderr holds the verbatim errors quoted above. `evidence\warnings.json`
is an empty array.

This records absence in these runs; it does not prove the skipped-body path can
never warn for other geometry.

## Boundary observation: 60 mm bore on a 50 mm plate

A 60 mm bore on the 50 mm plate exits **0**, writes a design, and emits no error
or warning, but the body splits into four disconnected pieces
(`Plate`, `Plate (1)`, `Plate (2)`, `Plate (3)`; total volume 1,227.2217303722964
mm³). This is recorded as `observations-bore-60mm`, not as a pass. An integration
should validate the requested bore against the envelope itself rather than rely
on SolidCraft to reject an oversized cut.

## Compliance with the task constraints

- Headless CLI only; no desktop app, portable GUI, or visible window was started.
- No MSI and no machine-wide install; the CLI ZIP was extracted into the
  disposable root.
- No production repository changes, no pushes, no external publication, no paid
  service. GitHub release assets were fetched over HTTPS without the PAT.
- The GitHub PAT was not read, printed, or persisted.
- The portable archive was verified but not executed.

## Not established

- Desktop GUI edit, reopen and regeneration (not authorised; not run).
- Behaviour of the MSI or installed layout.
- MCP transports and schema parity with the CLI.
- Any design other than the 50 x 50 x 10 mm plate, including brackets,
  enclosures, threads and assemblies.
- Distribution/licence clearance, binary reproducibility or independent build
  attestation.
- Whether the skipped-body warning path can fire for other geometry.
- Printer/slicer acceptance or physical fit.

## Evidence layout and reproduction

In the Shared File Space under `plate-experiment/`:

- `run-report.md` — this report
- `manifest.json` — aggregate experiment manifest (assets, tool, runs, warnings)
- `harness.zip` — `run-plate-experiment.ps1`, `measure_stl.py`, `README.md`,
  `expected-values.json`
- `artifacts-v052.zip` — `evidence\manifest.json`, `repeat-comparison.json`,
  `warnings.json`, `introspection\`, and every promoted run with its manifest,
  commands, native documents, STEP/STL, measurements and logs

Reproduce:

```powershell
pwsh -NoProfile -File run-plate-experiment.ps1 -Root WORKSPACE/solidcraft-phase1
```

The harness re-verifies the three release hashes before executing anything,
refuses to run on a mismatch, uses one fresh staging directory per attempt, and
promotes only complete runs. It was run twice in the primary root and once in an
empty `verify-root` containing only the three verified archives; all runs
completed with the same canonical mesh hash and volumes.
