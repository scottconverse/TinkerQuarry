# Plan completion: the six issues, and what came after

**December 2, 2026.** Addendum to `final-report.md`, which was written before the plan's remaining work was executed. This records the end state of the six issues in `decision-brief.md`, and the work that was not in the brief at all.

The brief's six issues were recommendations awaiting decisions. All six are now decided, implemented and verified.

## 1. The bore could be silently wrong in TinkerQuarry

**Done.** Merged to `main` in `94edbf4` (squashed from PR #37, five commits).

- Typed bore features bind; the phrase matcher no longer lets a plate's own diameter claim the bore; an impossible fit is refused instead of clamped.
- Refinement landed: a stated plate diameter now sizes the envelope, so "a 50 mm diameter plate with a 5 mm bore" resolves 50 x 50 x 6 rather than the 60 x 40 x 6 family default.
- Refinement landed: a refusal quotes the value the user actually stated, and labels a dimension the plan never supplied as the family default.
- Tests: 1,740 passed, 311 skipped from a 1,672 baseline. Of the 15 tests added for the final refinement, 13 fail against the pre-fix tree.
- Across 86 family shapes, 26 messages changed and no shape moved between building and refusing.
- Report: `plate-experiment/bore-fix-report.md` (v4). Patch: `bore-fix.patch` (v3, all five commits, applies clean on `c8bea4b`).

## 2. The 15-case benchmark

**Done.** 267 CLI calls, 136.92 s wall clock, 528 of 534 gates passed, with the six failures being exactly the intended negative control.

## 3. The untested desktop edit

**Done, and not by the project owner.** The edit was performed in the running application and verified cold: `bore_d` 8 mm, model parameter `d4` 8 mm, one body, seven faces, volume 24,497.3451754256 mm3 against the closed form 24,497.345175425635.

Method: the app publishes its interface as an accessibility tree, so the dialog was driven without a mouse. Report: `plate-experiment/desktop-edit-verification.md`.

Two product defects found on the way, both filed upstream: solidcraft#25550 (intermittent WARP startup, window stops accepting input) and solidcraft#25551 (OK discards an uncommitted parameter edit without warning).

## 4. The licence-control gaps

**Done.** Merged in the same commit as issue 1. The scanner now inspects `packages/engine/tools/` and the front-end production bundle; the notices are generated and staged into the installer payload; each native tool's own licence text is pinned by digest.

Policy record for the two accepted positions: `plate-experiment/licence-policy-record.md`. It states the AGPL corresponding-source obligation as unmet and unevaluated rather than implying it was checked.

## 5. v0.53.0 and the format change

**Decided: stay on 0.52.0** (commit `4ae1032c`, design format `solidcraft/75`).

Reasons: every measured figure in this workstream was produced on 0.52.0; 0.53.0 changes geometry behaviour that has not been measured; and 0.52.0 does not refuse a format-76 document, it warns on stderr and continues, so any consumer must gate the format itself.

The pin is enforced in the adapter at version level. The commit is provenance only, because the binary does not report it. Migration to 0.53.0 is conditional on re-running the benchmark there.

Compatibility evidence: `plate-experiment/v053-compatibility-report.md`.

## 6. The prototype adapter

**Built and merged.** Squash-merged to `main` as `ec63202` from PR #38: 1,393 additions across 8 files, flag off by default, one family. The merged tree is byte-identical to the branch head it was tested on, and `config/default.yaml` on `main` still carries `solidcraft: enabled: false`.

Gate 1 refuses any document that is not exactly `solidcraft/75`, before any engine call. Gate 2 refuses a result whose body count does not match the family's parts, or whose volume falls outside 5% to 101% of the analytic envelope. Exit status and warnings are never treated as validation.

Verified against the real engine, not only a fake:

| Case | Engine | Verdict |
|---|---|---|
| 5 mm plate, format 75 | exit 0, empty stderr | pass, 1 body, watertight, 99.2% fill |
| format-76 document | exit 0, stderr warning, valid part | refused, zero engine calls |
| 60 mm bore in 50 mm plate | exit 0, empty stderr, 4 bodies, 1,227.22 mm3 | refused on body count, volume arm refuses at 4.9% |

Tests: 25 adapter tests, full suite 1,765 passed, 311 skipped.

One assumption was corrected during verification: the 60-in-50 case cannot arise through the production match path, because template matching refuses it before the engine is called. The gate is defence in depth, and the code now says so instead of claiming reachability.

Deliberately not built, recorded rather than hidden: a document-input seam, a second family, feature-level bore verification, archive and shipping wiring, and 0.53.0 support.

## Outside the plan

- Two upstream defect reports filed: #25550, #25551.
- `ci.yml` gained `workflow_dispatch`, because GitHub created no runs for a pushed head and the required checks could never report. The merge that followed used that trigger, with no administrator bypass and no change to the protection rule.
- Image input was enabled for the vision-capable models by clearing `noImageSupport`; the model reads images correctly and was verified directly, including through the same OpenAI-compatible path the app uses.

## What is still open

1. **0.53.0 migration** requires a benchmark re-run on that version before the pin moves.
2. The adapter's next seam is the document input, recorded in `docs/solidcraft-adapter.md`. It is a production concern, not part of this prototype.
3. The licence record marks OrcaSlicer's corresponding-source obligation as unmet and unevaluated. The earlier wording said this was because no distribution exists yet; that premise is wrong. v1.5.1 has been distributed since 2026-07-23, and the Tauri bundle ships `packages/engine/dist/staging`, which `build_installer.py --stage-only` fills with OpenSCAD and OrcaSlicer. The obligation is live for an already-published product. The mechanism that offers corresponding source to a recipient has still not been built or checked.
4. **SolidCraft product route: parked by the project owner on 2026-12-02.** The adapter stays a prototype with the flag off. The scoped estimate of what product-grade would take is `plate-experiment/product-scope-estimate.md`; nothing was started.
