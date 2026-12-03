# SolidCraft adapter prototype: the seam, the two gates, and what is deliberately missing

> Updated by TASK-19 (`adapter-real-engine-check.md`), TASK-20 (`adapter-corrections.md`), and
> TASK-21 (merge): the adapter saves cache-free, meshes at chord 0.05 mm, keeps engine output
> on refusals, and documents the 60-in-50 case as defence in depth. It merged to `main` as
> `ec63202` on 2026-12-02, flag off by default; final counts are in "Merged to main" below.
> The test counts and the no-real-build section further down describe the TASK-17 state only.

Workstream TASK-17, merged in TASK-21. PR
https://github.com/scottconverse/TinkerQuarry/pull/38 (branch
`feat/solidcraft-adapter-prototype`) squash-merged to `main` as
`ec63202c2708cb136ae72f7e3c9bab366591e2c3`.

## Merged to main (TASK-21)

- **Merge commit:** `ec63202c2708cb136ae72f7e3c9bab366591e2c3`, a normal squash merge of
  `feat/solidcraft-adapter-prototype` at `f33d888`. No admin merge, no bypass, no protection
  change, no history rewrite by this task.
- **Flag off by default on `main`:** `config/default.yaml` has `solidcraft.enabled: false`,
  and `Config.solidcraft_enabled()` defaults to `False` when the key is absent. The shipped
  OpenSCAD path is unchanged.
- **Verification on the merged head:** detached worktree at `ec63202`; the merged tree is
  identical to branch head `f33d888` (`git diff` empty). Full suite from `packages/engine`:
  `1765 passed, 311 skipped, 5 warnings in 309.99s`; `test_solidcraft_adapter.py` alone:
  `25 passed`. Same counts as the branch.
- **Friction:** the integration force-updated the branch after #37 squash-merged, so the
  correction was replayed onto `0a4718d` with a cherry-pick and the PR base moved to `main`;
  the base change was not made by this task. The head's required checks (Release-gate wiring,
  Frontend and web, Engine smoke) were already green from the push, so no `workflow_dispatch`
  was needed. Marking the PR ready and the squash merge both went through without a bypass.
- **Pre-merge flake:** one full-suite run failed the unrelated
  `test_send_before_slice_is_404` with Windows `WinError 10053`; it passed alone and with all
  of `tests/test_webapp.py`, and the next run was clean. No adapter involvement.

## Why this exists

The integration assessment settled where a SolidCraft runner attaches (Option 1: a runner
module behind `_build_from_template`) and that the headless CLI produces both a native
document and a mesh. It also recorded the failure this prototype has to contain: **a 60 mm
bore in a 50 mm plate exits 0 with no warning and returns four disconnected bodies**
(1,227 mm³ against a 25,000 mm³ envelope). A clean exit is not validation. This prototype is
the smallest seam that can prove a build is refused when the engine is wrong, without changing
the shipped OpenSCAD path.

## The version pin

**SolidCraft 0.52.0**, commit `4ae1032cb75d15c45d07621107834ada04294aa7`, design format
`solidcraft/75`.

Reasons, recorded 2026-12-02:

- every measured benchmark figure was produced on 0.52.0;
- 0.53.0 changes geometry behaviour that has not been measured;
- 0.52.0 does not refuse a format-76 document — it warns on stderr and continues.

The values live in exactly one place, `SOLIDCRAFT_*` / `PIN` in
`packages/engine/src/kimcad/solidcraft_adapter.py`, and are repeated only as prose in
`docs/solidcraft-adapter.md`. Migration to 0.53.0 is conditional on re-running the benchmark
there; moving the pin also requires re-proving the parameter map and result bounds.

## Where it attaches and how the flag works

- `packages/engine/src/kimcad/solidcraft_adapter.py` — the adapter, the pin, both gates, and
  the `pierced_mount_pad` command list / parameter map (`width → plate_w`, `depth → plate_d`,
  `height → plate_h`, `hole_d → bore_d`; the bore remains a named driving dimension).
- `packages/engine/src/kimcad/pipeline.py` — `_build_from_template` chooses the adapter only
  when `config.solidcraft_enabled()` is true **and** the family is `PROTOTYPE_FAMILY`; the
  shared tail (load, validate, stray-body guard, gate) still runs. The native
  `document.json` text rides the existing source slot, so no archive key or file is added.
- `packages/engine/src/kimcad/config.py` + `config/default.yaml` — `solidcraft.enabled:
  false`, `binaries.solidcraft: null` (not bundled or staged), and
  `limits.solidcraft_timeout_s: 120`.

With the flag off (the default) the OpenSCAD path is byte-for-byte unchanged. With it on and
the binary missing, the build fails closed with a message naming `binaries.solidcraft`; it
never falls back to OpenSCAD.

## The two gates, and what "never trust exit status" means

1. **Design-format gate.** `check_document_format` reads `document.json` from the `.sc`
   container and accepts exactly `solidcraft/75`. A format-76 document is refused with what
   the document is and what the pin accepts — even though 0.52.0 would have warned and built
   it. An unreadable or missing document is also refused.
2. **Result gate.** `check_build_result` refuses a body count other than the family's declared
   `parts` (one) and a volume outside 5%–101% of the template's analytic envelope. The 60 mm
   bore case is 4.9% filled and four bodies, so it is refused twice over.

Exit status is never accepted as validation: a clean exit with no document, no mesh, the wrong
format, or a severed result is a refusal; a non-zero exit is a refusal even when files exist.
There is no retry and no fallback.

## Tests and counts

TASK-17 state. New: `packages/engine/tests/test_solidcraft_adapter.py` (20 tests), offline
with an injected fake CLI. It includes both mandatory negative controls — a format-76 document with exit 0 and
a valid-looking mesh, and a two-body mesh with exit 0 — plus: unreadable document, no document,
no mesh, non-zero exit with files present, volume below and above the plausible band, a
missing binary, the one-family restriction, the flag's default, and a seam refusal that does
not fall back to OpenSCAD.

Full offline suite, `pytest tests -q` from `packages/engine`, fresh venv built from
`requirements.lock` (pytest 9.2.0, trimesh 4.12.2, Python 3.13.5):

```
1746 passed, 311 skipped, 5 warnings in 278.29s (0:04:38)
```

Baseline at the parent commit (`fix/plate-bore-and-licence-controls`) was 1725 passed, 311
skipped; the delta is exactly the 21 new tests (the bore-fix report's own full-suite count at
the parent). The new tests also pass when run alone: `21 passed`.

## What is deliberately not built

- **No real SolidCraft build on this host (true at TASK-17; TASK-19 later ran the real 0.52.0
  engine).** At TASK-17 the binary was not installed (the task forbids the
  install, and there is no redistribution permission), so the adapter's *command sequence* is
  proven against a fake CLI, not the real 0.52.0 executable. The format gate is also tested
  against a real 1,010-byte document from the promoted benchmark evidence (fixture
  `tests/fixtures/solidcraft/plate5-cachefree.sc`), so the container layout and `document.json`
  format field are real; the full build path is not machine-verified here.
- **No second family.** One family is the prototype's scope; each additional family needs its
  parameter map proven against the document format.
- **No feature-level bore verification.** The adapter checks bodies and volume, not that the
  bore diameter equals `hole_d`. The existing gate limitation (it compares the envelope, not
  features) still applies, as the assessment recorded.
- **No archive change.** No `_DESIGN_FILES` entry, no new meta key, no saved-design format
  change. The native document is a string in the existing source slot.
- **No shipping/licence wiring.** The binary is not fetched, staged, allow-listed in
  `scripts/license_scan.py`, given a §3 notices entry, checksum-pinned, or re-signed. Those
  are preconditions for a real ship, not for this prototype.
- **No 0.53.0 support and no benchmark re-run.** Conditional migration, as above.

## Files

- `packages/engine/src/kimcad/solidcraft_adapter.py`
- `packages/engine/tests/test_solidcraft_adapter.py`
- `packages/engine/src/kimcad/pipeline.py`, `config.py`, `config/default.yaml`
- `packages/engine/src/kimcad/openscad_runner.py` (backend/step docstring only)
- `docs/solidcraft-adapter.md`
