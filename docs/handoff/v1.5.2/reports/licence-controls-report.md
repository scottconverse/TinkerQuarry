# Licence controls: native tools, npm packages, shipped notices

Task: close the licence-control gaps in `scripts/license_scan.py` and
`packages/engine/scripts/build_installer.py`.
Control fix, not a legal opinion. Where a product decision is needed it is stated, not decided.

## 1. What the gate covered before

`scripts/license_scan.py` inspected three things, all Python:

1. `FORBIDDEN` packages in `requirements.lock`/the venv;
2. `ISOLATED_ONLY` (Apache-2.0) packages imported in-process;
3. every shipped distribution's licence against a GPL-2.0-only-compatible allowlist.

It could not see the two things the installer actually ships besides Python wheels:

* native engines under `packages/engine/tools/` — OpenSCAD (GPL-2.0-or-later), OrcaSlicer
  (AGPL-3.0), PrintProof3D (MIT). `stage_tools()` fetches them into `tools/`, and nothing checked
  what was there. Any binary added to that directory shipped with no control at all.
* the front end: `apps/ui`'s production npm dependencies, compiled into the SPA inside the
  installer. `THIRD_PARTY_LICENSES.md` §6 said, in as many words, "the automated license gate
  checks the engine's Python side only … this section is maintained by hand."

Proof the gap was real: the **old** scanner run against a pristine checkout of the same commit
prints PASS while both of those directories are absent from its reasoning:

```
$ packages/engine/.venv-scan/Scripts/python.exe scripts/license_scan.py    # old script
LICENSE GATE: PASS (36 distributions checked, imports clean)
```

`build_installer.py` staged only `LICENSE` into the payload (`stage_payload()` line 202 in the
base commit). `THIRD_PARTY_LICENSES.md` lived in the repository and shipped nowhere, so an
installed build carried the GPL text and no notice file for OpenSCAD, OrcaSlicer, PrintProof3D,
the Python runtime or the SPA.

## 2. What changed

### `scripts/license_scan.py`

Two new check groups, both notice-driven, both fail-closed:

* `check_tools()` — every entry under `packages/engine/tools/` must be in `TOOLS_ALLOWED`
  (`openscad`, `orcaslicer`, `printproof3d`) **and** named in `THIRD_PARTY_LICENSES.md` §3. An
  unknown directory fails with an instruction to add the tool, its licence and where that was
  verified. An absent `tools/` is not a violation: nothing was fetched, nothing ships.
* `check_npm_frontend()` — every production dependency in `apps/ui/package.json` must appear in
  §6 as its exact backticked package name. Dev dependencies are out of scope by construction,
  like Python dev tooling.

The npm check deliberately matches the backticked name, not a substring. With a substring test,
`'ai'` matched the word "maintained" and `'react'` matched "`@react-three/fiber`", so the section
could name nothing and still pass — the first version of this change reported 45 violations for
46 dependencies because `ai` was silently "covered" by the word "maintained".

`main()` now sums four groups and its PASS line says what was checked.

### `packages/engine/THIRD_PARTY_LICENSES.md` §6

Replaced the hand-maintained paragraph with a generated table (46 packages, pinned version,
licence) and a statement of two limits (below). The table is produced by the new
`scripts/npm_notices.py`, which reads the pinned `apps/ui` versions from the workspace
`pnpm-lock.yaml` (lockfileVersion 9.0, peer-suffixes stripped) and each version's licence from the
npm registry. Regeneration is one command; the gate fails if the table and `package.json` drift.

### `packages/engine/scripts/build_installer.py`

* `stage_licences()` copies `LICENSE` **and** `THIRD_PARTY_LICENSES.md` into the staging tree;
  `stage_payload()` calls it.
* `verify_staged_licences()` asserts both files exist in the staged tree and that the notices name
  every native engine staged under `tools/`. It runs from `smoke_staging()`, so it executes on
  every build, not when someone remembers.

Tests: `packages/engine/tests/test_licence_gate.py` (new) and four additions to
`packages/engine/tests/test_build_installer.py`, including a real-tree test that the checked-in §6
table covers every production dependency.

## 3. What the new gate reports on the existing tree

Run with a venv that matches `requirements.lock` (`.venv-scan`, so `check_installed()` compares
36 distributions instead of reporting unrelated missing packages):

**Before the §6 table existed** — the new npm check fails on all 46 production dependencies (45
printed: the substring bug hid `ai`), nothing else:

```
LICENSE GATE: FAIL
  front-end production dependency '@ai-sdk/anthropic' has no entry in THIRD_PARTY_LICENSES.md §6 — add the package with its license (or remove it from dependencies)
  … one line per dependency …
```

**After the table was generated** — clean:

```
$ packages/engine/.venv-scan/Scripts/python.exe scripts/license_scan.py
LICENSE GATE: PASS (37 distributions checked, imports clean, 3 native tools allowed, front-end notices complete)
```

Failure demos on the same tree (each reverted immediately):

```
$ mkdir packages/engine/tools/solidcraft-vision && python scripts/license_scan.py
LICENSE GATE: FAIL
  unknown native tool 'solidcraft-vision' in tools/ — add it to TOOLS_ALLOWED with its license AND a THIRD_PARTY_LICENSES.md §3 notice entry (state what it is, its license, and where that was verified)

$ # a package.json with one extra dependency
  front-end production dependency 'some-new-lib' has no entry in THIRD_PARTY_LICENSES.md §6 — add the package with its license (or remove it from dependencies)
```

## 4. Findings the table surfaced (need a decision, not a workaround)

1. **Apache-2.0 code is compiled into the SPA.** `ai` (6.0.91), `@ai-sdk/anthropic`,
   `@ai-sdk/openai`, `@ai-sdk/react` and `class-variance-authority` are Apache-2.0. On the Python
   side this bundle refuses Apache-2.0 in-process and runs `manifold3d` behind a subprocess
   (§3, `ALLOWED_LICENSES`) because Apache-2.0 is not GPL-2.0-compatible. The same rule has not
   been applied to npm. Whether the compiled front end counts as the same work is a
   product/legal decision; the gate records the licences but does not rule on them.
2. **`openscad-wasm` 0.0.4 is GPL-2.0** — same licence family as the bundle, so no action
   suggested; recorded for completeness.
3. **Transitive npm closure is not enumerated.** The table lists `apps/ui`'s direct dependencies.
   Their dependencies are also bundled. Enumerating the closure from the lockfile is possible
   (all production entries, not just the importer's), but the notice table would grow to several
   hundred rows and needs a decision on the level of detail. → **Closed in §7.2**: the closure is
   enumerated (118 rows) and the gate requires every package in it.
4. **Native tool licence texts are not shipped.** §3 records the licences; the tools' own
   licence files are not copied into the payload. GPL-2.0-or-later (OpenSCAD) and AGPL-3.0
   (OrcaSlicer) both require the licence text to accompany distribution. `stage_tools()` could
   copy each tool's licence file next to the binary, but which files those are (and whether the
   AGPL network clause matters for a desktop bundle) is a decision, so it is left stated here
   rather than guessed. → **Closed mechanically in §7.1**: each tool's text is staged beside its
   binary and the build fails without it. Whether shipping OrcaSlicer under AGPL-3.0 is acceptable
   for a desktop bundle at all stays the project owner's call.

## 5. Verification

```
$ packages/engine/.venv-scan/Scripts/python.exe scripts/license_scan.py
LICENSE GATE: PASS (36 distinct distributions checked, imports clean, 3 native tools allowed and carrying their licence text, front-end closure notices complete)

$ WORKSPACE/tq-venv\Scripts\python.exe -m pytest tests/test_licence_gate.py tests/test_build_installer.py -q
25 passed, 1 warning in 0.55s

$ WORKSPACE/tq-venv\Scripts\python.exe -m pytest tests -q    # whole offline suite, first delivery
1711 passed, 311 skipped, 5 warnings in 294.86s (0:04:54)
```

That suite line is the first delivery; the amended head (this addendum) is 1725 passed, §7.5.

(The gate needs an interpreter whose installed distributions match `requirements.lock`, otherwise
`check_installed()` reports dozens of unrelated missing packages; `packages/engine/.venv-scan` was
built from the lock for that. The count is **distinct** distribution records — it used to count
metadata directories, which read 36 or 37 for the same venv depending on a duplicate record; see
§7.3. The test venv the task started with was destroyed when the machine ran out of free space
mid-session and was rebuilt from `requirements.lock` plus the tooling `pyproject.toml` pins.)

The installer staging proof is the `stage_licences()` / `verify_staged_licences()` tests
(temp staging tree: both files copied; missing file and unnamed tool both raise) plus
`test_the_engine_ships_a_third_party_notice_file` against the real payload.

## 6. Not done

* No installer was built (needs the embedded Python download, Inno Setup 6.7.3 and the native
  tools; out of scope here and no need to fetch binaries to prove the staging code).
* The Apache-2.0 front-end question and the two other decisions above are untouched.

## 7. Addendum (2026-12-01): the two follow-ups on this task

### 7.1 Each native engine now ships its own licence text

The first version of this work proved each engine was allowlisted and named in §3, and the gate
went green while a real obligation stayed unmet: GPL-2.0-or-later (OpenSCAD) and AGPL-3.0
(OrcaSlicer) require the licence **text** to accompany the distributed binary, and nothing copied
it into the payload.

`packages/engine/scripts/tool_licences.py` (new) is the single record: for each engine, the
filename its pinned upstream build uses, a pinned source URL, the SHA-256 of that text, and the
licence id the notices file records.

| Engine | Text filename | Pinned source | SHA-256 |
|---|---|---|---|
| OpenSCAD | `COPYING` | `raw.githubusercontent.com/openscad/openscad/master/COPYING` | `1805a29c3bccbc0428ce0048a1dfdeb9b1867677410e99c89c3c30932ae8c7d5` |
| OrcaSlicer v2.4.0-alpha | `LICENSE.txt` | `…/OrcaSlicer/v2.4.0-alpha/LICENSE.txt` | `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6` |
| PrintProof3D v0.6.2 | `LICENSE` | `…/PrintProof3D/v0.6.2/LICENSE` | `9ee256ef67945f8380492e847e5079768e345b815a081061698460e1e6bedce2` |

The filenames are the ones the pinned upstream sources actually carry, not assumptions:

* **OrcaSlicer has no extensionless `LICENSE` at that tag.** `raw.githubusercontent.com/
  OrcaSlicer/OrcaSlicer/main/LICENSE` returns 404 and the tag's root listing shows
  `LICENSE.txt`. A build that assumed `LICENSE` would have shipped nothing and still passed the
  old check.
* **OpenSCAD's `COPYING`** is the GPL-2.0 text with the CGAL linking-exception preamble
  (`openscad/openscad`, 18,382 bytes).
* **PrintProof3D's release publishes only `.exe` assets** (`printproof3d.exe`,
  `printproof3d-rest.exe`), so its MIT text comes from the tag's repository file (1,071 bytes)
  rather than from the download.

Wiring:

* `fetch_tools._install_zip()` now records the text as part of installing: it copies a licence
  file found anywhere in the extracted archive beside the binary, and falls back to the pinned
  upstream text (digest-checked). It prints `licence: COPYING (18382 bytes)` and fails if neither
  source yields one.
* `build_installer.stage_tools()` calls `ensure_licence()` for OpenSCAD and OrcaSlicer after
  copying the fetched tree, and `stage_printproof3d()` does the same for its pinned download
  (which has no archive to read).
* `build_installer.verify_staged_licences()` gained a third condition: every staged engine
  directory must contain a non-empty licence text. A zero-byte `LICENSE` does not count.
* `scripts/license_scan.py`'s `check_tools()` enforces the same on a fetched `tools/` tree, so a
  hand-placed binary fails the gate rather than only the installer build.
* §3 of `THIRD_PARTY_LICENSES.md` states that the texts ship beside the binaries and that the
  build refuses without them.

Tests (`packages/engine/tests/test_build_installer.py`, `test_licence_gate.py`):

* `test_verify_staged_licences_requires_each_tool_to_carry_its_licence_text` — a staged
  `orcaslicer/orca-slicer.exe` with no text raises `carries no licence text`; adding
  `LICENSE.txt` makes it pass.
* `test_stage_tools_adds_the_pinned_licence_text_when_the_copy_lacks_it` — both engines get
  `ensure_licence()` called after staging, and the text lands in the payload.
* `test_stage_printproof3d_ships_its_mit_text` — the exe and `LICENSE` both land.
* `test_download_licence_refuses_a_text_that_changed_upstream` — a digest mismatch raises
  `changed`; a matching body is written under its upstream filename.
* `test_every_staged_tool_has_a_pinned_licence_text` — every staged tool has a 64-hex digest, an
  https source, a recognised filename and a recorded licence id.
* `test_allowed_tool_without_its_licence_text_fails` and
  `test_empty_licence_file_does_not_count` in the gate tests.

**The real binaries were not present on this machine** (`packages/engine/tools/` does not exist in
this checkout), so both paths were exercised with fixture directories and stubbed downloads, and
no installer was built. What was verified for real: all three URLs return 200, their bytes hash to
the digests above (downloaded and hashed here on 2026-12-01), and the tests do not touch the
network. What remains unverified: whether the OpenSCAD/OrcaSlicer archives actually carry a
licence file (the pinned fallback covers it either way, so the payload gets the text; the
archive-copy branch has never seen a real archive), and `verify_staged_licences()` has never run
against a real staged payload.

### 7.2 The front-end notice now covers the full production closure

The first table listed `apps/ui`'s 46 direct dependencies while their dependencies were bundled
unnamed. `scripts/npm_notices.py` now reads the lockfile's `snapshots` graph and walks it from the
importer's production dependencies:

```
$ python scripts/npm_notices.py
### Direct dependencies              # 46 rows
### Full production closure (118 packages)
```

**118 packages** (46 direct + 72 transitively pulled in), sorted, one row per installed version, so
this is the size the notices file is now. §6 keeps the direct table as §6.1 and adds the closure as
§6.2, with the limits stated in §6.3 (dev dependencies excluded, workspace links skipped, optional
dependencies included, versions exact).

The gate follows: `check_npm_frontend()` computes the closure from `pnpm-lock.yaml` (no network)
and FAILS on any package in it that §6 does not name, or that §6 names with `UNKNOWN` as its
licence. The generator still exits 1 when the registry declares no licence for a package; on this
tree it exits 0, and no closure row is `UNKNOWN`.

Demo, verbatim (`harness/licence-scan-demo-new-checks.txt`):

```
== 1. a closure package with no §6 row ==
  front-end production package 'loose-envify' has no entry in THIRD_PARTY_LICENSES.md §6 — add the package with its license (or remove it from the dependency graph)
== 2. a staged native tool with no licence text ==
  staged tool 'orcaslicer' carries no licence text (AGPL-3.0): expected LICENSE.txt beside the binary. AGPL-3.0 requires the text to travel with the binary — copy it in (packages/engine/scripts/tool_licences.py records the pinned source).
== 3. and both gone again ==
  check_npm_frontend: []
  check_tools: []
```

### 7.3 The distribution count is now one number

`main()` counted metadata directories. One record in `.venv-scan` has two metadata directories, so
the same tree printed 36 or 37 depending on which check ran. `distinct_installed()` counts distinct
`(name, version)` records and the PASS line says so:

```
LICENSE GATE: PASS (36 distinct distributions checked, imports clean, 3 native tools allowed and carrying their licence text, front-end closure notices complete)
```

`test_distinct_installed_counts_records_not_metadata_directories` feeds two identical records and
one different one and expects 2.

### 7.4 What this addendum changed

| File | Change |
|---|---|
| `packages/engine/scripts/tool_licences.py` | new: licence-text manifest (filename, URL, SHA-256, licence id), `ensure_licence`, `download_licence`, `licence_texts`, `missing_licence_message` |
| `packages/engine/scripts/fetch_tools.py` | install records the licence text (archive copy or pinned text), prints it, fails when neither exists |
| `packages/engine/scripts/build_installer.py` | `stage_tools()`/`stage_printproof3d()` stage texts; `verify_staged_licences()` fails a textless tool |
| `scripts/license_scan.py` | tool licence-text check; closure-based front-end check (incl. `UNKNOWN` rows); distinct-record count; imports the two engine scripts by path |
| `scripts/npm_notices.py` | `snapshot_graph()`, `production_closure()`, parallel registry lookups, prints both tables |
| `packages/engine/THIRD_PARTY_LICENSES.md` | §3 states the texts ship; §6 regenerated as 6.1 direct / 6.2 closure (118) / 6.3 limits |
| `packages/engine/tests/test_licence_gate.py` | +9 tests: tool text required, empty file ignored, transitive-only closure member, closure member named, `UNKNOWN` row fails, distinct-record count, closure traversal, inline-empty snapshot entry, real-lockfile closure size |
| `packages/engine/tests/test_build_installer.py` | +5 tests: tool text required by `verify_staged_licences()`, staging adds the text, PrintProof3D ships its text, every staged tool has a pinned manifest entry, a changed digest is refused (one existing test extended for the text check) |
| `CHANGELOG.md` | the 1.5.1 bullet extended to cover texts, closure and the count |

### 7.5 Verification for this addendum

```
$ WORKSPACE/tq-venv\Scripts\python.exe -m pytest tests/test_licence_gate.py tests/test_build_installer.py tests/test_fetch_tools.py -q
48 passed, 1 warning in 1.48s

$ WORKSPACE/tq-venv\Scripts\python.exe -m pytest tests/test_project_hygiene.py -q
5 passed, 1 warning in 0.09s

$ WORKSPACE/tq-venv\Scripts\python.exe -m pytest tests -q      # whole offline suite, amended branch head
1725 passed, 311 skipped, 5 warnings in 304.53s (0:05:04)
```

The whole-suite count moved from 1711 to 1725: +14 new tests (9 in `test_licence_gate.py`,
5 in `test_build_installer.py`). No failures, no new skips.

The two patches were re-exported after this addendum and re-applied to a clean worktree at the
base commit: `git am --3way` applied both, and the resulting tree hash equals the branch head's
(`bde15354f4990f6178be9a6362ac913a9b1a0f7f`), 14 files, +2145/−40.

### 7.6 Still open (unchanged by this addendum)

* Whether shipping OrcaSlicer under AGPL-3.0 is acceptable for a desktop bundle at all — the project owner's
  call, not the gate's. The mechanical obligation (text ships) is now met either way.
* The Apache-2.0-in-the-SPA question from §4.1.
* No installer was built and no binaries were fetched on this machine (see §7.1).
