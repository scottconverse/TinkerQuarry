# SolidCraft headless plate harness (v0.52.0)

Reproducible harness for the headless plate experiment at the reviewed
SolidCraft pin. It acquires and hash-verifies the v0.52.0 Windows x64 archives,
runs the plate builds and failure cases in fresh staging directories, measures
the outputs independently, and promotes only complete runs.

## Prerequisites

- Windows, PowerShell 7 (`pwsh`)
- Python 3 on `PATH` (standard library only)
- `curl.exe` (present on Windows 10/11)
- Network access to `github.com` for the first run, or a pre-populated
  `downloads` folder (see `-SkipDownload`)

No SolidCraft installation, MSI, desktop app or visible window is used. The
harness only executes `solidcraft-cli.exe` from the extracted ZIP. The portable
desktop archive is downloaded and verified but never extracted or run.

## Usage

```powershell
pwsh -NoProfile -File run-plate-experiment.ps1 -Root WORKSPACE/solidcraft-phase1
```

Options:

- `-Root <dir>` disposable root (required)
- `-SkipDownload` reuse archives already present and verified in `<Root>\downloads`

Exit code 0 means every run is complete; 1 means at least one check failed and
the failing run was not promoted.

## What it runs

| Run id | Kind | What happens |
|---|---|---|
| `plate-5mm-rep1..3` | clean-5mm | Fresh 50 x 50 x 10 mm slab, centered through-cut with named driving diameter `bore_d = 5 mm`; save; cold reopen in new processes; STEP + STL |
| `plate-8mm-01` | headless-edit-8mm | From the saved 5 mm document, change `bore_d` to `8 mm` in a new process, save, cold reopen, STEP + STL |
| `fails-invalid-diameter` | failure | `bore_d = -5 mm`; expects a non-zero exit and no save |
| `fails-zero-diameter` | failure | `bore_d = 0 mm`; expects a rejected dimension and no save |
| `fails-broken-reference` | failure | Extrude from a missing sketch `NoSuchSketch`; expects an actionable error |
| `fails-unsupported-operation` | failure | Unknown command `solid.nonexistent`; expects an actionable error |
| `fails-unsupported-format` | failure | `file.export` with `format: fcstd`; expects a refusal |
| `fails-interruption` | interruption | A long build is killed after 3 s before its save; expects no partial save and an unchanged last-good file |
| `retry-invalid-diameter`, `retry-zero-diameter`, `retry-broken-reference`, `retry-unsupported-operation`, `retry-unsupported-format`, `retry-interruption` | safe-retry | The clean 5 mm build rerun in a fresh stage after each failure |
| `observations-bore-60mm` | boundary-observation | 60 mm bore on a 50 mm plate; recorded because the CLI accepts it and splits the body |

Each run gets its own fresh directory under `runs\<run-id>`. Complete runs are
copied to `evidence\promoted\<run-id>`. An incomplete run stays only in `runs\`
and its manifest names the failed checks.

## Process boundaries (why the reopen is cold)

For a clean run:

1. `run build.json --save plate5.sc` builds and saves the native container.
2. `exec --in plate5.sc file.save_as {"cache":false,...}` writes
   `plate5-cachefree.sc`, a 1 KB document with feature history and no geometry
   cache, so the next process must rebuild the model.
3. New processes run `script`, `eval`, `textconv`, `run export.json` and
   `inspect.measure` against `plate5-cachefree.sc` only.

The 8 mm run starts from that saved cache-free document, changes `bore_d` with
`parameters.change`, saves `plate8.sc`, makes a cache-free copy, then reopens
and exports in further new processes.

The exact argv for every process is in each run's `commands.log`, and the same
commands are repeated in the run manifest.

## Checks

Per clean/8 mm run: process exits, native save exists, cache-free save is
smaller, cold-reopen exits, design format `solidcraft/75`, three features named
`Plate`, `Bore`, `Bore Cut`, `bore_d` expression, model dimension `d4` driven by
`bore_d`, diameter constraint and circle radius, centered-by-expression points,
one closed body, analytic volume within 0.5 %, envelope 50 x 50 x 10 mm,
cylindrical face count, SolidCraft's measured bore diameter within 0.05 mm at
centre (25, 25), exported STEP/SolidCraft cylinder radius, STL closure and edge
incidence, STL volume within 0.5 %, STL bore ring diameter within 0.05 mm at
both caps, and no skipped-body warnings.

Analytic volumes: 24,803.65045915064 mm³ (5 mm) and
24,497.345175425635 mm³ (8 mm).

`measure_stl.py` is an independent standard-library STL reader. It reports
bounds, signed volume, open/non-manifold edges, the bore ring diameter at each
cap, and a canonical geometry hash that ignores triangle order and the header.

## Fresh-root validation

The harness was run twice in the primary root and once in an empty
`verify-root` with only the three verified downloads copied in. All three runs
completed with the same canonical STL geometry hash and identical volumes.
