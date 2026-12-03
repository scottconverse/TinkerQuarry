# Integration assessment: where a SolidCraft runner attaches, and what the design archive must carry

Workstream TASK-2, part 2 of 2. Companion to `plate-experiment/resolver-evidence.md`.

**Subject:** TinkerQuarry at `c8bea4b1b72a126af8f7564b48158d057da36089` (branch `main`, clean tree, unmodified) and SolidCraft at `4ae1032cb75d15c45d07621107834ada04294aa7` (v0.52.0).

**Method.** Read-only source reading, plus one offline probe against the real `design_store.DesignStore` (`harness/archive_probe.py`, output in `harness/archive-probe-output.txt`, both in `resolver-harness.zip`). Nothing was changed, installed, rendered, pushed or built. No OpenSCAD, no SolidCraft binary, no model calls, no GUI.

**What this note does not do.** It does not design the SolidCraft geometry path itself, does not decide whether SolidCraft should replace or shadow OpenSCAD for a given family, and does not give a legal opinion. Licences are reported as found, with the unresolved questions left open.

---

## Part A: the geometry-build seam

### A1. The contract at the boundary

The seam is a single private method with a fixed 7-tuple return. Everything upstream of it is plan resolution; everything downstream is persistence and reporting.

```
Pipeline.run (pipeline.py:500s)
  ├─ family_for_plan(plan)                    :530
  ├─ bind_prompt_dimensions(prompt, fam, plan):532
  ├─ registry.match(fam, plan)                :535
  ├─ plan.model_copy(update={bbox, dims})     :545-554   <- plan now carries the template's own values
  └─ _build_geometry(plan, out_dir, basename, match=...)
       └─ _build_from_template(match, plan, out_dir, basename)   :984-1025
            scad   = match.scad()                       :1012   pure function, no model call
            render = self.renderer(scad, out_dir, basename) :1016  one call, no retry
            mesh   = load_mesh(render.output_path)      :1022
            mesh, mesh_report = validate_mesh(mesh)     :1023
            gate   = run_gate(mesh_report, plan, self.printer, self.material) :1024
            return render, scad, mesh, mesh_report, gate, 1, None
```

Three properties of that contract matter for attach work:

1. **The source text is produced by the builder, not by the renderer.** `RenderResult` (`openscad_runner.py:107-121`) has `output_path, output_format, stdout, stderr, duration_s, sanitize, fell_back_to_stl=False, backend="openscad", step_path=None`. There is no source field. The `.scad` string rides the tuple's slot 2, lands in `PipelineResult.scad` (`pipeline.py:347`), and reaches the payload and the design archive. A SolidCraft document has the same natural home, which is convenient, and the same naming problem: the field is called `scad` everywhere downstream.
2. **`backend` is already a two-valued string with a documented contract.** `RenderResult.backend` is documented as `"openscad" | "cadquery"` and is surfaced at `pipeline.py:666`, `:706`, `:1051`. A third value is a one-line change in the dataclass docstring, but the report and the front end currently treat it as a closed set.
3. **`step_path` is the existing extra-artifact channel, and it is CAD-format specific.** It is served by `_serve_step` (`webapp.py:1417-1450`) with a hardcoded `application/step` mime and a `kimcad-part-{sid}.step` filename. It is not a generic artifact slot.

### A2. The established pattern to copy

TinkerQuarry already integrates two out-of-process third-party engines, and both follow the same shape. A SolidCraft runner should be a third instance of it rather than a new mechanism.

| Aspect | PrintProof3D (`printproof3d.py:60-118`) | CadQuery (`cadquery_templates.py`, `cadquery_runner.py`) |
|---|---|---|
| Availability | `binary: Path \| None`; `None` returns `None` immediately | `step_supported(family)` + an interpreter check |
| Invocation | subprocess, `scrubbed_env()`, explicit argv, timeout | out-of-process worker via a configured interpreter |
| Failure mode | never raises; unparseable or absent report degrades to `None` | absent interpreter simply turns the backend off |
| Testability | runner is injectable, so the wrapper is unit-tested offline | worker boundary is the isolation line the licence scan enforces |
| Configuration | `tools.printproof3d` in `config/default.yaml:23` | `tools.cadquery_python: null` at `:33` |
| Result | parsed report dataclass | STEP file path |

`config/default.yaml:7-33` is the single place tool paths live, populated by the fetch/staging step and overridable for a system install. A `tools.solidcraft:` entry belongs there and nowhere else.

### A3. Attachment options

**Option 1 (recommended): a runner module behind `_build_from_template`, selected per family.**
Add `kimcad/solidcraft_runner.py` with the PrintProof3D shape (`render_native(document, binary, out_dir, basename, runner=None) -> RenderResult`, `binary=None` or missing returns `None`), give the template registry a per-family backend declaration (default `"openscad"`), and branch inside `_build_from_template` on that declaration. The 7-tuple is unchanged, `pipeline.py:556` and `:826` are untouched, and the report, archive and reopen paths inherit the native source automatically.
Consequences: `RenderResult.backend` gains `"solidcraft"`; the `scad` slot carries `.sc` text, so any code that assumes SCAD syntax there (the Studio viewer, the code drawer label) needs a format tag, not a rewrite.

**Option 2: a parallel `_build_from_solidcraft`, dispatched in `_build_geometry`.**
Keeps `_build_from_template` literally untouched. Costs a second copy of the load/validate/gate tail (`:1022-1025`) and a second copy of the rerender wiring at `pipeline.py:826`, which is the code most likely to drift. Not worth it for a 4-line tail.

**Option 3: a `Renderer` that accepts `.sc` documents instead of SCAD.**
Attractive because it needs no pipeline change at all: `self.renderer(scad, out_dir, basename)` is already an injected callable (`:425`). It becomes wrong as soon as the two formats need different arguments or different failure semantics, which they do (a document plus named parameters versus a self-contained script), and it hides a format switch inside something the pipeline treats as an OpenSCAD renderer. Use it only as a throwaway probe, not as the seam.

**Where the decision actually lies.** One question decides the shape of everything else: **does SolidCraft return a mesh, or a document that something else renders?**
- Mesh, plus a `.sc` document as provenance: the runner fits Option 1 exactly as described. Nothing else changes.
- Document only, needing a SolidCraft render step for the mesh: the runner becomes two-stage, and `RenderResult` needs to describe both artifacts (`output_path` for the mesh, `step_path` generalized or a new `native_path` field). This is the case where the archive work in Part B is unavoidable rather than optional.

**Resolved after first publication**, from another agent's run evidence: a headless CLI exists at the same pin and produces both a native document and a mesh, so the first case applies. See the addendum at the end of this note, which supersedes this paragraph and the first bullet under "Limits of this assessment".

### A4. What breaks, or must change, at the seam

| Area | Location | What happens today | What a native path needs |
|---|---|---|---|
| Gate cannot see the bore | `printability.py:144` (`_check_dimensions`), `:207` (`_check_wall_thickness`) | compares overall bbox and wall keys only; after `pipeline.py:545-554` the plan holds the template's own values, so the check is circular | Either a feature-level check (bore present, diameter within tolerance of the requested value) or an honest statement that the gate does not verify features. Without it, a wrong bore passes with `Dimensions match`. |
| Slider re-render never re-binds | `pipeline.py:791-855`, template call at `:826` | reuses stored values; a wrong 8 mm bore survives every drag | The native path inherits the same bug for free. It is a resolution bug, not a backend bug, and must be fixed in the binder or the family, not here. |
| STEP export | `cadquery_templates.py:2108` (`step_supported`), `webapp.py:1417-1450`, `reg.step_source` at `:2762` | a design exports STEP only if its family has a trusted CadQuery twin and an interpreter exists | A SolidCraft-produced document is not servable through this route. Needs either a solidcraft twin registered in `_EMITTERS`, or a separate artifact route (see A5). |
| Report fields | `pipeline.py:666`, `:706`, `:1051-1052` | `backend` and `step_path` are surfaced verbatim | Add the native format so the UI can label the drawer correctly instead of calling a `.sc` document "OpenSCAD source". |
| Absence handling | everywhere | OpenSCAD missing is a hard failure (`RenderError`) | Missing SolidCraft must fail **closed and loudly**, matching the template path's own comment at `:1017-1020` ("surface it as a real defect rather than mask it"). Silently falling back to OpenSCAD would recreate exactly the silent-default class of bug documented in the resolver note. |
| Determinism and timeouts | `config/default.yaml:622-626` | per-backend timeouts are configured (`openscad_timeout_simple_s: 30`, `cadquery_timeout_s: 120`) | A native backend needs its own timeout key; an unbounded first-run compile would read as a hang. |

### A5. Artifact serving, if a `.sc` document must be downloadable

`_serve_step` is not reusable as-is: mime type and filename are hardcoded (`webapp.py:1450`). Two low-risk shapes:
- A sibling route mirroring `_serve_step`'s structure, including its cross-site guard (`:1431`) and the same lazily-built, cached, geometry-version-guarded pattern from `_build_template_step` (`:1452-1459`).
- Generalize `step_path` into an artifact descriptor (`path`, `mime`, `filename`, `format`) and let `_serve_step` dispatch on it. Cleaner long term, touches three call sites.

Either way the download must be a **read of an already-built document**, not a second build: two build paths for the same design is how stale-geometry bugs start.

### A6. Tests to write at the seam

Written against the existing offline style (`tests/test_pipeline_templates.py` stubs the provider and the renderer, so no OpenSCAD is needed):
1. A plate plan with a 5 mm bore and anchored prose builds `hole_d = 5` through the real `Pipeline.run` with a stub native runner. This is the exact case proven in the resolver note and it must be pinned.
2. The same plan with a typed feature only produces 8 and a note, or whatever the feature decision is, but the test must assert the observed value rather than the intended one.
3. Native runner absent: the build fails with a specific error naming SolidCraft, and does **not** fall back to OpenSCAD.
4. Native runner present but returns no mesh file: surfaced as an error, not as a zero-byte success.
5. `backend` in the assembled report equals `"solidcraft"` (proves slot A4's report change).
6. Rerender after a slider drag. Two separate assertions, because they differ. First, the one that passes today and must keep passing: a drag preserves the *matched* values (`pipeline.py:826` reuses them, `clamp_values` keeps them in range). Second, the one that fails today: after a drag, the bore still equals what the prompt asked for. It fails whenever the initial match got the value wrong, which is the whole point of the resolver note's silent-default finding.

---

## Part B: `_DESIGN_FILES` and the design archive

### B1. The contract as it stands

```python
_DESIGN_FILES = ("meta.json", "mesh.stl", "thumb.png")   # design_store.py:32
_MAX_IMPORT_MEMBER = 64 * 1024 * 1024                    # :36
```

- `save` (`:160-206`) writes `mesh.stl`, an optional `thumb.png`, and a single `meta.json` built from fixed keys. It never writes a fourth file.
- `export_bytes` (`:256-273`) iterates `_DESIGN_FILES` and zips whatever exists. Anything else in the directory is invisible to it.
- `import_bytes` (`:275-303`) requires **both** `meta.json` and `mesh.stl` to be present (`:285`), reads members by exact name via `_read_zip_member` (per-member inflate ceiling), and writes only `mesh.stl`, `thumb.png`, `meta.json`. The archive's own paths are never used, which is what makes it zip-slip safe.
- `duplicate` (`:231-254`) uses `copytree`, so it carries any new file automatically. `delete` uses `rmtree`. `_prune` (`:305+`) reasons about directories, not files.

Probe result (`harness/archive-probe-output.txt`), run against the real class:

```
design dir before export: ['mesh.stl', 'meta.json', 'part.sc', 'thumb.png']
archive members:          ['mesh.stl', 'meta.json', 'thumb.png']
native doc in archive:    False
import ok:                True
design dir after import:  ['mesh.stl', 'meta.json', 'thumb.png']
native-only archive members: ['meta.json']
native-only import ok:    False
native-only dir after import exists: False
```

Two distinct findings, worth keeping separate:

1. **A file next to `meta.json` is dropped twice**: by export (allowlist) and by import (exact-name extraction). It round-trips through *neither*.
2. **A native-only archive exports `meta.json` alone and fails import cleanly** (no partial directory left behind). That is the correct failure behaviour and should be preserved.

### B2. What is actually already true, which changes the requirement

The `.scad` source is **not** a file in the design directory. It is a string inside `meta.json` (`design_store.py:72-74`, `:197`), written because `webapp.py:3057` passes `scad=snap.get("scad")`. The archive therefore already carries source text, and a native document stored the same way would survive export/import with **no `_DESIGN_FILES` change at all**.

So the requirement splits:

| Requirement | Work needed |
|---|---|
| "The archive carries the native document" | None, if stored as a meta key like `scad` |
| "The archive carries the native document as its own readable file" | New allowlist entry, new save path, new import extraction, new accessor |
| "The app can open, view or download the native document as a first-class artifact" | New accessor + route (A5), regardless of storage |

`meta.json` is already the design's largest file (full payload, plan and report), and it is rewritten whole on every save under the write lock. A native document of tens of KB is fine there. A binary-adjacent document with embedded assets, or anything that would push `meta.json` past a few MB, is not: it would inflate every `get()` and every export of an unrelated design in the same library, and there is no size ceiling on the write path (only `_MAX_IMPORT_MEMBER` on import).

**Recommendation:** store the document as a meta key now (zero-risk, no archive contract change, matches the `scad` precedent), and add a standalone file only if the document must be opened by SolidCraft itself from the design directory. If a standalone file is required, it needs all of the following in the same change:

1. `_DESIGN_FILES` gains the exact filename, and nothing else does. Never a pattern, never a wildcard: the allowlist is the security control.
2. `save` writes it under the write lock, only when the build produced one, and only after a size check.
3. `import_bytes` treats it as **optional** (`meta.json` + `mesh.stl` remain the compatibility gate at `:285`), extracts it by exact name, and applies `_MAX_IMPORT_MEMBER`. Old archives keep importing; new archives remain importable by old builds (which ignore the extra member, exactly as the current code ignores unknown members).
4. The file name is a constant, not derived from the design's name or the prompt. `clip_name` is for display only.
5. `export_bytes` needs no change beyond `_DESIGN_FILES`, since it iterates the tuple.
6. A `native_path(design_id)` accessor next to `mesh_path` / `thumb_path`, with the same `_safe_id` guard.
7. An index entry only if the gallery needs to show "has native document"; `_index_entry` (`:77`) already computes `has_thumb` this way.
8. `_prune` needs no change, but the orphan-directory rule at `:305+` should be re-read: it treats "mesh but no meta" as orphaned, which stays correct.

### B3. Tests to add

1. Save with a native document, export, import into a fresh store: the document is present and byte-identical. (This test currently fails.)
2. Import an archive **without** the document: succeeds, document is absent. (Back-compat, both directions.)
3. Import an archive whose document inflates past `_MAX_IMPORT_MEMBER`: already covered in shape by `test_import_rejects_an_oversized_member` (`tests/test_design_store.py:190`), because the ceiling lives inside `_read_zip_member` (`design_store.py:365`) and applies to every member it reads. Extend the test to the new name rather than writing a parallel one.
4. Import an archive with a path-traversal name for the document: the existing case at `tests/test_design_store.py:164-187` proves unknown members are ignored and nothing is written outside the design dir (line 186 asserts the directory holds exactly the expected names). Add the new filename to that test.
5. `duplicate` carries the document (free today via `copytree`, so pin it before someone "optimizes" it into a file list).
6. The existing three-file contract test (`tests/test_design_store.py:164-187`, which pins that import writes only `{meta.json, mesh.stl}` plus optional thumb) **will fail** the moment a fourth file is added. That is not incidental: it is the test that encodes the old contract, and it must be updated deliberately in the same change, not deleted.

---

## Part C: licence and provenance

### C1. Established facts

SolidCraft at `4ae1032c` (v0.52.0):

| Asset | Licence | Evidence |
|---|---|---|
| SolidCraft source code | MIT OR Apache-2.0 | repository licence files and per-crate metadata |
| Name, logo, app icon, brand kit, interface icon SVG masters | `LicenseRef-SolidCraft-Brand`, in `LICENSE-BRAND` | covers `assets/branding`, `assets/icons/app`, `crates/look/icons/design/svg`; distributing Brand Material other than as part of SolidCraft needs written permission; referring to SolidCraft by name is allowed |
| Geometry kernel `solidcore` | Apache-2.0, vendored | `NOTICE`: a Rust port of NVIDIA USD BRep SMLib/SM_API components |
| Release packaging | Apache-2.0 | `NOTICE`: adapted from PhotoCraft |
| HDR adapter | MIT OR Apache-2.0 | `NOTICE`: from the `image` crate |
| Third-party crates | 782 crates, tallied from `THIRD-PARTY-LICENSES.txt` | generated by `cargo xtask licences`; 875 matched entries including the detail section; no GPL-only crate; copyleft appears only as an alternative (`self_cell` Apache-2.0 OR GPL-2.0-only; `r-efi` MIT OR Apache-2.0 OR LGPL-2.1-or-later) |
| Fonts (IBM Plex Mono/Sans, BIZ UDPGothic, Liberation Sans, Noto Sans Arabic/KR/SC/TC, renamed OFL subsets Craft UI SC/TC/KR) | SIL OFL 1.1 | `THIRD-PARTY-LICENSES.txt` |

`deny.toml` (same commit): advisory exceptions `RUSTSEC-2023-0071` (rsa, public-key OpenPGP verification only) and `RUSTSEC-2026-0387` (crypto-bigint, public-key only); `multiple-versions = "warn"`; unknown registries and git sources denied. Both exceptions are scoped by the file itself to public-key operations, not to signing or verification of geometry.

TinkerQuarry at `c8bea4b1`:

| Fact | Evidence |
|---|---|
| Project licence is GPL-2.0-only, because it absorbs the GPL-2.0-only OpenSCAD-Studio front end | `THIRD_PARTY_LICENSES.md` header (lines 7-11) states the reasoning and closes with "Not legal advice; get counsel sign-off before a public 1.0"; §2 lists the absorbed front end |
| OpenSCAD 2026.03.16 (GPL-2.0-or-later), OrcaSlicer 2.4.0-alpha (AGPL-3.0) and PrintProof3D 0.6.2 (MIT) ship in the installer's `tools/` and are invoked as separate subprocesses | `THIRD_PARTY_LICENSES.md` §3 |
| Vendored SCAD libraries are all GPLv2-compatible (BOSL2 BSD-2, Round-Anything MIT, YAPP_Box MIT, gridfinity-rebuilt MIT); NopSCADlib (GPL-3.0+), dotSCAD (LGPL-3.0) and Dan Kirshner threads (GPL-3.0-or-later) are **not** bundled | §4 |
| The licence gate covers Python distributions only | `scripts/license_scan.py`: `FORBIDDEN = {openai, distro}`, `ISOLATED_ONLY = {manifold3d, cadquery}` (importable only by `*_worker.py`), `ALLOWED_LICENSES` deliberately excludes Apache-2.0 with the comment "Apache-2.0 is not GPLv2-compatible for combining into one work". It reads `requirements.lock` and ASTs engine imports; it does **not** look at `tools/` binaries or npm packages. |
| Native binaries are governed by prose plus a pinned checksum, not by the scan | `packages/engine/scripts/fetch_tools.py` pins OpenSCAD (`sha256=0f1c4eda…`) and OrcaSlicer; `build_installer.py:210` pins PrintProof3D (`52be1f84…`) |
| The installer stages `LICENSE` but **not** `THIRD_PARTY_LICENSES.md` | `build_installer.py:190-203`: `shutil.copy2(ROOT / "LICENSE", STAGING / "LICENSE")` is the only licence copy; `kimcad.iss:26` copies the staging tree as-is; no engine endpoint serves the notices file (no `THIRD_PARTY` reference anywhere under `packages/engine/src/kimcad`) |

That last row is a pre-existing gap, not one this work creates. It matters because any SolidCraft addition enlarges what the notices file has to cover while the notices file does not reach the user's machine.

### C2. What this implies for a SolidCraft runner, stated as engineering consequences

1. A SolidCraft binary in `tools/` is the **same category** as OpenSCAD, OrcaSlicer and PrintProof3D: an out-of-process third-party engine, documented in `THIRD_PARTY_LICENSES.md` §3 with a pinned checksum in a staging script. It needs no new mechanism, but it does need a §3 entry and a pinned hash.
2. Apache-2.0 `solidcore` against a GPL-2.0-only project is precisely the case TinkerQuarry's own gate already answered, twice: the Python answer was `ISOLATED_ONLY` with a worker boundary, and the binary answer was separate subprocesses in `tools/`. A SolidCraft runner that never links, never imports and never bundles SolidCraft code into TinkerQuarry's own work fits the existing pattern. That is a consistency argument, not a legal clearance.
3. Brand assets are the sharp edge. Shipping the SolidCraft **name and logo** inside a TinkerQuarry installer is "distributing Brand Material other than as part of SolidCraft" on a plain reading, which the licence conditions on written permission. A runner needs neither the logo nor the icons. An installer that ships the SolidCraft **application UI** is a different question from one that ships a headless geometry binary, and the two should not be conflated.
4. The licence scan will not catch any of this. A `tools/solidcraft/` addition passes `license_scan.py` silently, because the scan never looks there. Whatever review happens, happens in prose and in a checksum.

### C3. Unresolved, to be answered by someone with authority

Recorded as open questions, with item 1 answered since first publication (see the addendum). Nothing here is asserted as cleared.

1. **Headless availability (answered, narrowly).** Can SolidCraft be driven to produce a mesh from a `.sc` document without its GUI and without a paid or cloud service? Yes, for one plate at v0.52.0: see addendum D1-D2 and `plate-experiment/run-report.md`. Breadth remains open: no family other than the plate, no GUI, MSI or MCP, and one host only (D4).
2. **Brand boundary.** If a SolidCraft binary ships inside a TinkerQuarry installer, is that "part of SolidCraft" under `LICENSE-BRAND`? A plain reading says no, so either written permission is obtained or brand assets are excluded and the app is invoked as an external tool the user installs. Needs the rights holder, not a reading.
3. **Aggregation position.** Does an arm's-length subprocess to an Apache-2.0 binary satisfy the same boundary TinkerQuarry already accepts for OpenSCAD, OrcaSlicer and CadQuery? The project's own comments say the subprocess boundary is the position they rely on; a lawyer has not reviewed it, and `THIRD_PARTY_LICENSES.md` says so itself.
4. **Signing.** the project owner's standing instruction is that every Windows release or hand-over `.exe` or installer gets signed. If SolidCraft ships as an unsigned upstream binary, decide whether it is re-signed (which modifies a third party's artifact, with its own notice implications) or shipped as-is inside a signed installer. Not decided here.
5. **Notices delivery.** Should `THIRD_PARTY_LICENSES.md` be staged into the installer and surfaced in the UI? It is not staged today, and no engine endpoint serves it. Adding a fourth third-party engine makes the gap larger.
6. **Version pin policy.** TinkerQuarry pins OpenSCAD, OrcaSlicer and PrintProof3D by checksum with a stated bump policy. A SolidCraft pin needs the same policy written down before the first ship, not after.

### C4. Provenance record to carry with the distributed asset

If a SolidCraft artifact is distributed, the record should state, per file: upstream repository and commit (`4ae1032cb75d15c45d07621107834ada04294aa7`), version (v0.52.0), the exact SHA-256 of the artifact as shipped, the licence that applies to that artifact specifically (code MIT OR Apache-2.0, kernel Apache-2.0, brand material `LicenseRef-SolidCraft-Brand`), the SPDX expression, the advisory exceptions in force (`RUSTSEC-2023-0071`, `RUSTSEC-2026-0387`) and their scope, and whether the artifact was modified (re-signed counts as modified). That is the same shape `fetch_tools.py` and `build_installer.py` already use for the three engines in `tools/`.

---

## Limits of this assessment

- A3's fork (mesh versus document-only) is resolved in the addendum from another agent's run evidence; this note's own body was written without running SolidCraft, and everything in A1, A2 and A4 is read from source at the pinned commit.
- The `design_store` findings in B1-B3 come from reading the code and from one probe against the real class; the probe is included so the result can be re-derived, not taken on trust.
- The gate analysis (A4, first row) reproduces the resolver note's finding: after `pipeline.py:545-554` the plan is overwritten with the template's own values, so the gate's `Dimensions match` line validates the template against itself. Nothing in `printability.py` measures a bore.
- No test in the repository currently pins any of the behaviour described here. The relevant existing coverage is catalogued in the resolver note, §8.
- Working copy details for reproduction: clone at `WORKSPACE/solidcraft-resolver\tinkerquarry`, `git status --porcelain` empty at `c8bea4b1`. The sparse checkout inherited from the previous phase was widened (adding `packages/engine/{config,library,scripts,installer}`, `scripts`, `docs`, `apps/ui/src`) without changing any file, which is why paths outside the original four directories could be read at all.

---

## Addendum: headless capability answered (added after first publication)

The addendum answers A3's open fork and revises C3 item 1. It does not restate the assessment, and it does not widen the claim beyond the evidence.

### D1. The answer, and where the evidence is

A **headless** Windows CLI exists at the same pin and produces **both** a native document and a mesh. A3's fork therefore resolves toward "mesh plus document", and Option 1 in A3 applies as written.

Evidence:
- `plate-experiment/run-report.md` (the run agent's report, same Shared File Space).
- Promoted runs at `WORKSPACE/solidcraft-phase1\evidence\promoted\`: 17 directories, `plate-5mm-rep1` to `plate-5mm-rep3`, `plate-8mm-01`, six `fails-*`, six `retry-*`, and `observations-bore-60mm`, each with its manifest, `commands.log`, native documents, STEP/STL, measurements and logs.
- Packaged copy of the same evidence: `plate-experiment/artifacts-v052.zip`.

### D2. Exactly what was established

Scope: one object (50 x 50 x 10 mm plate, central bore, centred at 25, 25), SolidCraft `4ae1032c` (v0.52.0), `solidcraft-cli 0.52.0`, Windows x64, headless only. No GUI, no MSI, no MCP.

- A 1,010-byte cache-free document (native format `solidcraft/75`, container `solidcraft-container/1`) carries the bore as a **named driving dimension**: user parameter `bore_d`, model parameter `d4`, diameter constraint `k1` on `bore_circle`.
- After the producing process terminated, a **fresh process reopened the document cold** and preserved the history as three features, `Plate`, `Bore`, `Bore Cut`. STEP and STL were exported from that reopened document.
- The 8 mm case came from a headless `parameters.change` against the saved document, then re-export. The 5 mm source document's hash was unchanged by the edit.
- Three 5 mm repeats: identical canonical STL hash, identical volume (24,803.65045915064 mm³), byte-identical cache-free documents. No warnings, no skipped bodies, one closed body, measured bore 5.0 mm.

### D3. What this changes in this assessment

- **Option 1 is confirmed, and its signature is now specific.** The CLI is command-driven, not "render this script": the observed surface is `run build.json --save x.sc`, `exec --in x.sc <command>`, `parameters.change`, `file.export`. So the runner takes a document (or command list), a parameter map, `out_dir` and `basename`, and returns a `RenderResult` whose `output_path` is the mesh, with the document text in the tuple's `scad` slot and a STEP path available for `step_path`. That is wider than `renderer(scad, out_dir, basename)`, which settles A3's Option 3: a drop-in renderer cannot carry it.
- **The parameter contract matches `TemplateMatch.values`.** `bore_d` drives the circle's diameter through an expression, which is the same shape as `pierced_mount_pad`'s `hole_d`. A per-family backend declaration should therefore carry a parameter-name map (KimCad key to document parameter), not a source rewrite.
- **Fail-closed semantics already match the seam's requirement.** Failed features write nothing, exit non-zero, leave the last good document byte-identical, and name the failing feature (`Bore: invalid value: dimension value -5`). That maps onto `RenderError` directly. The runner must never pass `--allow-errors`, which would write bodies anyway.
- **Provenance is now concrete.** `solidcraft-cli.exe`, 311,104,512 bytes, SHA-256 `9792a31853f7b6f29b8e535f9a7c130ca64b6ec59eb2e562acaa2a6c36fa136c`, from `solidcraft-cli-0.52.0-windows-x64.zip` (99,681,837 bytes, `f4116ed0385ca3cb788ceba84bd01c0996685c0ca5dfeef20e6137d479909f85`). The binary is **unsigned**, which is what C3 item 4 now has to decide about.

### D4. What the evidence does not settle, and what replaces it at the top of the open list

- **Breadth of the geometry path.** One family, one size, one host. No bracket, enclosure, thread or assembly; no second machine; no MSI or installed layout; no GUI; no MCP. A wider benchmark is still needed before any family decision.
- **Document stability.** `solidcraft/75` is release-specific and changes shape between versions. A `_DESIGN_FILES` entry for a `.sc` file inherits that exposure, and so does the meta-key option in B2. Either way an archived document needs a format-version stamp and a stated compatibility window, or old designs silently fail to reopen.
- **Expressiveness.** Whether every KimCad family parameter can be expressed as a document parameter is untested. The plate needed exactly one dimensional parameter; no evidence covers a family whose parameter is structural.
- **Determinism across hosts.** Identical hashes were observed on this host and in a fresh verification root, not across machines.
- **Licence and redistribution are unchanged.** A usable headless CLI is not permission to redistribute it; C3 items 2 to 6 stand as written.

### D5. One cross-check that should shape the gate work

The run evidence's boundary observation: a **60 mm bore on the 50 mm plate exits 0, emits no warning, and splits the body into four disconnected pieces** (total volume 1,227.2217 mm³). That independently confirms A4's conclusion from source reading. SolidCraft will not reject a bore that is wrong for the envelope, and a clean exit with no warnings is not validation. The integration must check the requested feature against the body itself, before the gate compares anything to the template's own declared values.
