# Licence policy record: two accepted positions

Recorded 2026-12-02. Decisions made by the project owner (repository owner); written down by the
TinkerQuarry licence-controls workstream because they were being re-opened as questions.

This note records decisions and what follows from them. It is not a legal opinion, adds no
licence determination of its own, and clears nothing. Every fact below comes from the
licence-controls work (`plate-experiment/licence-controls-report.md`); where something was never
established, it says so.

---

## Decision 1 — OrcaSlicer is bundled, and it is AGPL-3.0

**Decision.** the project owner accepts OrcaSlicer, licensed AGPL-3.0, as a native tool bundled in the Windows
installer. It is invoked as a separate process (`orca-slicer.exe`), never linked into KimCad.

**What is pinned.** The distributed binary is the OrcaSlicer 2.4.0-alpha Windows portable build,
pinned by SHA-256
`35d2e20a82ab9cbad8d3721802441bc07296974bede2d24a7fd0c52a0c4b72e0` in
`packages/engine/scripts/fetch_tools.py`.

**What follows from AGPL-3.0, in plain terms.**

1. *The licence text ships with the binary.* OrcaSlicer's `LICENSE.txt` (34,520 bytes, sha256
   `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6`) is pinned in
   `packages/engine/scripts/tool_licences.py`. It is staged beside the executable inside the
   installer payload (`tools/orcaslicer/LICENSE.txt`, or whatever name a licence file in the
   downloaded archive carries).
2. *If those binaries are distributed, corresponding source must be made available.* The notices
   file points at OrcaSlicer's source; the mechanism that actually offers source to a recipient of
   an installer has not been built or checked in this work, so it must not be read as done.
3. *Notices travel with the payload.* The staged tree carries `THIRD_PARTY_LICENSES.md` beside the
   project `LICENSE`, and §3 of that file names OrcaSlicer, its AGPL-3.0 licence and its source.

**What enforces it.** `verify_staged_licences()` in `packages/engine/scripts/build_installer.py`,
called from `smoke_staging()` on every build, fails when either root licence file is missing, when
a staged engine is not named in the notices, or when a staged engine has no non-empty licence text
beside its binary. `scripts/license_scan.py` (`check_tools()`) applies the same three conditions to
a fetched `tools/` tree.

**Never established, so stated rather than assumed:**

- no installer was built and no binaries were fetched on the machine that produced this record, so
  the payload has never been inspected for these files; the checks were exercised against fixture
  directories and stubbed downloads only;
- how corresponding source will be offered to recipients, and whether the pinned 2.4.0-alpha build
  corresponds to a published upstream tag, was not established;
- §3 names the source as `github.com/SoftFever/OrcaSlicer` while the licence text was taken from
  `github.com/OrcaSlicer/OrcaSlicer` at tag `v2.4.0-alpha` (the `SoftFever/OrcaSlicer/main/LICENSE`
  path does not exist). Whether those two are the same repository history was not established;
- the AGPL network clause (§13) was not assessed for a desktop bundle, and this record does not
  assess it.

---

## Decision 2 — The Apache-2.0 front-end difference is accepted and documented

**Decision.** The difference described below is accepted. It is to be documented, not re-opened as
a question.

**The difference, as established.** The engine's licence gate refuses Apache-2.0 licences for
in-process code (`ALLOWED_LICENSES` in `scripts/license_scan.py`), and runs its two Apache-2.0
geometry backends (`manifold3d`, `cadquery`) behind `*_worker.py` subprocess boundaries instead.
That exclusion has never been applied to the front end. The compiled SPA — shipped inside the same
installer — includes Apache-2.0 packages compiled in: `ai` 6.0.91, `@ai-sdk/anthropic` 3.0.45,
`@ai-sdk/openai` 3.0.29, `@ai-sdk/react` 3.0.93 and `class-variance-authority` 0.7.1. Six further
packages, the `@tauri-apps/*` set, are dual-licensed `MIT OR Apache-2.0` (or `Apache-2.0 OR MIT`);
the table records that expression rather than an election. One more closure package,
`openscad-wasm` 0.0.4, declares GPL-2.0 — same licence family as KimCad, recorded in the same
table.

So the position is: Apache-2.0 in-process is refused on the Python side and accepted, as recorded,
on the front-end side. The gate records what each package declares; it does not rule on
compatibility, and it does not prevent these packages from being added or upgraded.

**What this obliges.** That the difference stays visible wherever the licences are recorded: the
rows sit in `THIRD_PARTY_LICENSES.md` §6.2 (production closure) and the position is written in §6.3,
so a future reader sees it as an accepted difference rather than an oversight. Any change to the
front-end dependency graph must keep those rows complete — the gate fails on a package in the
closure with no row, or a row recording `UNKNOWN`.

**Never established, so stated rather than assumed:** whether an MIT branch is recorded anywhere for
the dual-licensed `@tauri-apps/*` packages (the table records the `MIT OR Apache-2.0` expression, not
an election), and whether any other shipped component outside the lockfile's production graph
carries Apache-2.0 code.

---

## Open items after these decisions

- Payload verification against a real build: unbuilt, uninspected (Decision 1).
- OrcaSlicer corresponding-source offer: not designed, not checked.
- OrcaSlicer source-repository identity (`SoftFever` vs `OrcaSlicer`): not established.
- AGPL §13 for a desktop bundle: not assessed, and Decision 1 does not turn on it.
- Front-end licence election for dual-licensed packages: not recorded.

These are the items that remain open. Everything else in the licence-controls report stands as
delivered.
