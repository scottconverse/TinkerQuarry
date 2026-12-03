# TinkerQuarry replacement handoff

Start here. This branch preserves project material on top of the exact candidate
tree. It is **not** a release, promotion, PR update, or authorization to run CI.
The project owner authorized only this separate archival branch push. The CI,
merge, test/build, tag, signing, release, and product changes remain on hold
until explicitly reauthorized. Historical reports do not override this summary.

- [Release blocker and restart notes](RELEASE-BLOCKER.md)
- [Reproduction instructions](REPRODUCE.md)
- [Preservation inventory and exclusions](INVENTORY.md)

## Authoritative state

| Surface | State at handoff |
| --- | --- |
| Published product | [v1.5.1](https://github.com/scottconverse/TinkerQuarry/releases/tag/v1.5.1), July 23, 2026. Windows NSIS installer, 246,645,687 bytes. Its [manifest](https://github.com/scottconverse/TinkerQuarry/releases/download/v1.5.1/release-manifest.json) records source `ea75c5eb14a8da1e63d4f34aa84d8a6d3735eef8` and `unsigned_build: true`. v1.5.0 was signed but withdrawn to prerelease; do not promote it. |
| Remote `main` | [`ec63202`](https://github.com/scottconverse/TinkerQuarry/commit/ec63202c2708cb136ae72f7e3c9bab366591e2c3). Includes the bore/licence fix and the disabled SolidCraft prototype. Does not include the 1.5.2 candidate. |
| Candidate | [PR #39](https://github.com/scottconverse/TinkerQuarry/pull/39), `release/v1.5.2`, head `a295532459b5033582808a0df2bedc826e40f3f4`, open and unmerged. No remote `v1.5.2` tag, no publication or verified signature. |
| CI | [Existing PR CI](https://github.com/scottconverse/TinkerQuarry/actions/runs/47000348368) green on the candidate head: change detection, gate wiring, frontend/web, engine smoke. It was triggered by the earlier PR update, not after the hold. This is **not** full Windows release proof. |

## What landed and what did not

- [PR #37](https://github.com/scottconverse/TinkerQuarry/pull/37), squash `94edbf4`: stated bore dimensions and typed features bind correctly; a stated plate diameter sizes the square template envelope rather than becoming its bore; impossible fits are refused with the value actually supplied. A result with excess disconnected bodies is refused. Adds licence inventory/checks and stages tool licences and `THIRD_PARTY_LICENSES.md`. Actual 1.5.2 distribution has not occurred.
- [PR #38](https://github.com/scottconverse/TinkerQuarry/pull/38), squash `ec63202`: SolidCraft 0.52.0 prototype. the project owner parked productization. Flag off by default, binary not bundled, one family (`pierced_mount_pad`) out of 86, parameter input only. No native-document input, first-class archive/UI handling, or app-level flag-on verification. The existing OpenSCAD route remains. Do not market SolidCraft as included.
- Candidate commits, oldest first:
  1. `0b5b972`: desktop version 1.5.2 and release preparation.
  2. `f445799`: fuses the `ornament_cap` hang loop to the cap and bumps KimCad engine to 0.9.5. The loop previously only touched the cap; the connected-body guard in #37 exposed it. A new one-body test and all-family benchmark passed in the focused run (386 tests total).
  3. `f2d94d8`: upgrades `url` to 2.5.9 and `cookie` to 0.18.3; adds a scoped audit exception for `RUSTSEC-2026-0462`, which concerns the `rmcp` Streamable HTTP client. Branch docs record server-only features. Before any release, independently confirm the resolved Windows feature tree, including transitive features, and preserve the evidence. If the affected client path is built, do not rely on the exception. The major `rmcp` upgrade was not done.
  4. `a295532`: test proxy follows `TQ_E2E_ENGINE_PORT`. The agent logged 22 browser tests passing with the port overrides.

## Why the release stopped

The local release attempt exposed the ornament geometry failure, new Rust advisories, and browser/test-environment issues. It reached the Windows native/runtime phase and separately attempted installed checks. A runtime smoke attempt reported `Unexpected Tauri title:`. The agent retried individual checks and then started another full run; no complete successful release gate was established. The orchestrator interrupted the agent and terminated the identified local `pnpm test:release` process tree on the project owner's stop instruction. Several hours had elapsed. Do not treat a built executable, a passing individual lane, or the green PR as a passing release.

For context, `ec63202` had 1,765 passing offline engine tests and 311 skips. The candidate's earlier live-tool engine run had 1,976 passes, one ornament failure before its fix, and 99 skips before the CadQuery environment was fixed. Those counts are for different runs, not a final pass on `a295532`.

## Documentation to correct first, locally only

1. Review the candidate diff across `CHANGELOG.md`, `README.md`, `docs/STATUS.md`, `docs/USER-MANUAL.md`, `docs/index.html`, and other touched release/version docs and metadata. `docs/STATUS.md` on the candidate explicitly calls v1.5.2 current, signed and fully gated. That is false. Mark it a candidate; retain v1.5.1 as the current unsigned release. Keep exact evidence and separate planned work from completed work. Do not overwrite historical reports that were correct at the time; add dated corrections or cross-links.
2. Review `reports/plan-completion.md` and `reports/product-scope-estimate.md` when updating the current product documentation. Reconcile the earlier blanket “no installer” claim: an installer shipped for v1.5.1; this candidate has not been released. Preserve the decision to park SolidCraft and the unresolved licence status.
3. Keep proposed changes to the candidate local until explicitly cleared; this branch is an archive, not a release or merge target. A push or merge may start CI even without a manual dispatch. Do not use skip markers or alter workflows to avoid this; do not push until cleared.

## If engineering or release is later reauthorized

- Use normal branch protection. No administrator bypass and no protection or required-check changes. Verify the exact candidate, required checks and merge tree rather than using the abbreviated commit alone. Do not rely on the earlier green CI after changing the candidate. The main branch's ordinary CI and the full release gate are separate.
- On Windows, root `pnpm test:release` runs lint/type checks, Rust tests/audit, UI/web, engine and browser lanes, the native Tauri/NSIS build, then desktop runtime and installed smoke. The shipping installer is Tauri/NSIS; `packages/engine/scripts/build_installer.py --stage-only` prepares its engine payload. The Inno recipe is not the shipping desktop path. In a fresh checkout, `pnpm --dir apps/ui stage:engine` supplies `dist/staging` for Cargo. The agent fetched pinned OpenSCAD/OrcaSlicer and set up Playwright Chromium and separate CadQuery 2.8 on the Windows test host. `CARGO_BUILD_JOBS=1` helped avoid concurrent build commit-limit exhaustion. Do not rerun the entire matrix just to diagnose a late failing lane. Any eventual release evidence must still satisfy project policy on the final source.
- The [GitHub signing workflow](https://github.com/scottconverse/TinkerQuarry/actions/workflows/sign-installer.yml) requires successful release-gate evidence at the tag's exact commit. No repository self-hosted Windows runner was registered when checked. That is a prerequisite problem, not permission to bypass the workflow. The owner's Azure signing skill is required for Windows release/hand-over executables; reconcile the signing method with repo policy before proceeding. Sign the checked final binary, verify Authenticode, then generate checksums and the manifest from the signed bytes. Never upload or hand over an unsigned release installer.
- OrcaSlicer is already staged in the desktop bundle and launched out of process. “Sidecar Orca in” did not require adding a second copy and does not remove distribution obligations. The existing Windows distribution needs a corresponding-source review, not just licence text or a generic upstream link. Verify the exact shipped binary/source match and how recipients receive the corresponding source. The current repo pin is OrcaSlicer 2.4.0-alpha; do not infer the exact contents or source compliance of a historical installer from today's staging code alone. This issue is independent of SolidCraft.

## SolidCraft evidence and limits

- v0.52.0, build provenance `4ae1032c`, document format `solidcraft/75`. The CLI exposes version but not commit. v0.52.0 warns on a format-76 document and proceeds; the adapter itself checks format. Move to v0.53.0 only after benchmarking it. No version change was approved.
- Plate experiment: a 50 × 50 × 10 mm plate with a driven bore survived cold save/reopen, and the 5-to-8 mm edit was independently measured and exercised in the SolidCraft desktop app without the project owner acting as tester. This is not proof of a TinkerQuarry/SolidCraft desktop integration.
- Real-engine checks: valid plate accepted; format-76 rejected before a build; oversize-bore negative control yields four solids despite exit 0 and no warning. The production resolver refuses that input before the adapter; the body/volume check is defence in depth. STL comparisons depend on tessellation chord (0.05 mm used in the prototype run). The result gate is not a feature-dimension check. The 15-case benchmark recorded 267 CLI calls and 528/534 checks, with six intended negative-control failures. The assembly mate mechanism was not independently established.
- Upstream issues: [renderer fallback and lost mouse input](https://github.com/tangency-labs/solidcraft/issues/25550) and [discarded uncommitted parameter edit](https://github.com/tangency-labs/solidcraft/issues/25551). No upstream fix was established. For any later bundling review, distinguish the CLI's MIT/Apache code notices from separately licensed brand assets and confirm the exact payload before distribution.
