# Third-party licenses & attribution

KimCad (the engine inside **TinkerQuarry**) is licensed **GPL-2.0-only** — see [LICENSE](LICENSE).
This file documents the third-party components it ships with, invokes, or depends on, and why the
combined work is GPL-2.0-compatible.

> **Why GPL-2.0:** TinkerQuarry (Option B) absorbs the **OpenSCAD-Studio** front-end, which is
> **GPL-2.0-only**. A combined work containing GPL-2.0-only code must itself be GPL-2.0. KimCad's
> own code was therefore relicensed Apache-2.0 → GPL-2.0. The current root
> [STATUS matrix](../../docs/STATUS.md) tracks release proof and remaining beta work. *(Not legal
> advice; get counsel sign-off before a public 1.0.)*

## 1. KimCad's own code & templates

GPL-2.0-only. Includes the Python engine (`src/kimcad/`), the SCAD template families
(`library/*.scad` — KimCad's own work, not third-party), and the built SPA (`src/kimcad/web/`,
reskinned to TinkerQuarry from the absorbed Studio front-end).

## 2. Absorbed front-end

| Component | License | Notes |
|---|---|---|
| OpenSCAD-Studio front-end (React/TS, reskinned) | **GPL-2.0-only** | the source of the GPL-2.0 obligation on the combined work; not relicensed (cannot be) |

## 3. External engines — invoked as separate subprocesses

These are **not** linked into KimCad; KimCad calls them as separate processes. Windows release
builds stage the checksum-pinned binaries into the installer payload under `tools/`. They keep
their own licenses and source-availability terms.

Each staged tool also carries **its own licence text beside its binary** (`tools/<tool>/COPYING`,
`LICENSE.txt` or `LICENSE` — the filenames the pinned upstream builds use), pinned by SHA-256 in
`packages/engine/scripts/tool_licences.py`. GPL-2.0-or-later and AGPL-3.0 both require the text to
travel with the binary, so the fetch and the installer build refuse to complete when a tool has no
licence text.

| Engine | License | How used | Release/source notes |
|---|---|---|---|
| **OpenSCAD 2026.03.16** | GPL-2.0-**or-later** | geometry kernel: KimCad shells out to render `.scad` → mesh | Windows snapshot is fetched from `files.openscad.org/snapshots` and pinned by SHA-256 in `scripts/fetch_tools.py`. Source: <https://github.com/openscad/openscad>. |
| **OrcaSlicer 2.4.0-alpha** | **AGPL-3.0** | slicer: KimCad shells out to produce G-code | Windows portable build is fetched and pinned by SHA-256 in `scripts/fetch_tools.py`. Source: <https://github.com/SoftFever/OrcaSlicer>. |
| **PrintProof3D 0.6.2** | MIT | readiness validation engine: KimCad shells out to validate the rendered mesh | Windows binary is fetched from the GitHub release and pinned by SHA-256 in `scripts/build_installer.py`. Source/release: <https://github.com/scottconverse/PrintProof3D/releases/tag/v0.6.2>. |
| Ollama + models (qwen3.5:9b chat/planner, qwen2.5vl:3b vision, qwen2.5vl:7b / qwen3-vl:8b / minicpm-v:8b optional VCL) | Ollama: MIT · Qwen models: Apache-2.0 · MiniCPM-V model license per upstream distribution | local AI and optional local visual critique, separate process at `:11434` | Not bundled in the installer; managed/setup flows may download or use a user-installed local runtime. qwen2.5:7b (prior default chat model) remains selectable via local_qwen2_5 backend in config. |

## 4. Bundled SCAD libraries (vendored — all GPLv2-compatible)

The permissive SCAD stack is vendored into the approved `library/` path. All are GPLv2-compatible
(redistributable in a GPL-2.0 product):

| Library | License |
|---|---|
| BOSL2 | BSD-2-Clause |
| Round-Anything | MIT |
| Dan Kirshner threads.scad | Not bundled; available source is GPL-3.0-or-later, which is incompatible with this GPL-2.0-only combined work |
| YAPP_Box | MIT |
| gridfinity-rebuilt | MIT |

**Not bundled** (GPLv3/LGPLv3, incompatible with GPL-2.0): NopSCADlib (GPL-3.0+), dotSCAD
(LGPL-3.0) — supported only via an optional, user-installed, arms-length path.

## 5. Python runtime dependencies

Installed separately via `pip` (declared in `pyproject.toml`); the installer additionally
bundles this set in its private venv. Since v1.5-1 the bundle is **license-clean by
construction and CI-enforced**: `scripts/license_scan.py` runs in CI and the release gate,
and fails on any GPL-2.0-incompatible license linking in-process.

| Package | License |
|---|---|
| pydantic, pyyaml, trimesh | MIT |
| numpy, scipy, networkx, lxml | BSD-3-Clause |
| httpx (chat transport for `kimcad.chat_client`) | BSD-3-Clause |
| manifold3d | Apache-2.0 \* |

\* Apache-2.0 is not GPLv2-*compatible* for combining into one work, so manifold3d is **never
imported in-process**: it runs behind the `manifold_worker.py` subprocess, the same
arm's-length process boundary used for OpenSCAD, OrcaSlicer, and CadQuery (see section 3).
The license gate enforces that only `*_worker.py` files may import it.

*History:* through v1.4.0 the bundle also shipped the `openai` client (Apache-2.0, with
`distro` in its dependency tail) under an aggregation rationale. v1.5-1 removed both —
`kimcad.chat_client` now implements the OpenAI-compatible calls directly over `httpx` — and
made their reappearance a CI failure (`FORBIDDEN` list in the license gate).

## 6. Front-end dependencies

The production front end is **`apps/ui/`** (the TinkerQuarry Studio UI and its Tauri desktop
shell) — see the repo map in [README.md](../../README.md). Its dependencies are declared in
`apps/ui/package.json` and pinned by the workspace lockfile `pnpm-lock.yaml`; `node_modules/` is
not tracked, but the compiled bundle ships inside the Windows installer and is covered by
section 1/2 above.

`scripts/license_scan.py` FAILS when a package in the production closure is not named here by its
exact backticked package name. Both tables are generated rather than hand-written:

    packages/engine/.venv/Scripts/python.exe scripts/npm_notices.py

reads the pinned versions and the dependency graph from `pnpm-lock.yaml`, looks each exact
version's license up in the npm registry, and prints them. Regenerate whenever a front-end
dependency or version changes, and commit the result. Dev-only npm tooling (`vite`,
`typescript`, `eslint`, …) is not distributed and is out of scope, exactly as Python dev tooling
is.

### 6.1 Direct dependencies

| Package | Pinned version | License |
|---|---|---|
| `@ai-sdk/anthropic` | 3.0.45 | Apache-2.0 |
| `@ai-sdk/openai` | 3.0.29 | Apache-2.0 |
| `@ai-sdk/react` | 3.0.93 | Apache-2.0 |
| `@dnd-kit/core` | 6.3.1 | MIT |
| `@dnd-kit/modifiers` | 9.0.0 | MIT |
| `@dnd-kit/sortable` | 10.0.0 | MIT |
| `@dnd-kit/utilities` | 3.2.2 | MIT |
| `@monaco-editor/react` | 4.7.0 | MIT |
| `@openscad/tree-sitter-openscad` | 0.6.1 | MIT |
| `@radix-ui/react-accordion` | 1.2.12 | MIT |
| `@radix-ui/react-context-menu` | 2.2.16 | MIT |
| `@radix-ui/react-select` | 2.2.6 | MIT |
| `@radix-ui/react-switch` | 1.2.6 | MIT |
| `@radix-ui/react-tabs` | 1.1.13 | MIT |
| `@radix-ui/react-tooltip` | 1.2.8 | MIT |
| `@react-three/drei` | 9.122.0 | MIT |
| `@react-three/fiber` | 8.18.0 | MIT |
| `@tauri-apps/api` | 2.8.0 | Apache-2.0 OR MIT |
| `@tauri-apps/plugin-dialog` | 2.4.0 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-fs` | 2.4.2 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-opener` | 2.5.0 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-process` | 2.3.1 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-store` | 2.4.0 | MIT OR Apache-2.0 |
| `ai` | 6.0.91 | Apache-2.0 |
| `class-variance-authority` | 0.7.1 | Apache-2.0 |
| `diff` | 8.0.3 | BSD-3-Clause |
| `dockview` | 4.13.1 | MIT |
| `fflate` | 0.8.2 | MIT |
| `konva` | 10.2.3 | MIT |
| `monaco-editor` | 0.52.2 | MIT |
| `monaco-vim` | 0.4.2 | MIT |
| `openscad-wasm` | 0.0.4 | GPL-2.0 |
| `react` | 18.3.1 | MIT |
| `react-dom` | 18.3.1 | MIT |
| `react-icons` | 5.5.0 | MIT |
| `react-konva` | 18.2.14 | MIT |
| `react-markdown` | 10.1.0 | MIT |
| `react-resizable-panels` | 3.0.6 | MIT |
| `react-syntax-highlighter` | 16.1.0 | MIT |
| `remark-gfm` | 4.0.1 | MIT |
| `sonner` | 2.0.7 | MIT |
| `three` | 0.171.0 | MIT |
| `three-stdlib` | 2.36.0 | MIT |
| `web-tree-sitter` | 0.25.10 | MIT |
| `yet-another-react-lightbox` | 3.29.2 | MIT |
| `zod` | 3.25.76 | MIT |

### 6.2 Full production closure (118 packages)

Everything reachable from those direct dependencies through the lockfile's `snapshots` graph —
what the compiled bundle can pull in. The first version of this table listed the direct
dependencies only, so it understated what ships.

| Package | Pinned version | License |
|---|---|---|
| `@ai-sdk/anthropic` | 3.0.45 | Apache-2.0 |
| `@ai-sdk/openai` | 3.0.29 | Apache-2.0 |
| `@ai-sdk/react` | 3.0.93 | Apache-2.0 |
| `@dnd-kit/core` | 6.3.1 | MIT |
| `@dnd-kit/modifiers` | 9.0.0 | MIT |
| `@dnd-kit/sortable` | 10.0.0 | MIT |
| `@dnd-kit/utilities` | 3.2.2 | MIT |
| `@monaco-editor/react` | 4.7.0 | MIT |
| `@openscad/tree-sitter-openscad` | 0.6.1 | MIT |
| `@radix-ui/react-accordion` | 1.2.12 | MIT |
| `@radix-ui/react-context-menu` | 2.2.16 | MIT |
| `@radix-ui/react-select` | 2.2.6 | MIT |
| `@radix-ui/react-switch` | 1.2.6 | MIT |
| `@radix-ui/react-tabs` | 1.1.13 | MIT |
| `@radix-ui/react-tooltip` | 1.2.8 | MIT |
| `@react-three/drei` | 9.122.0 | MIT |
| `@react-three/fiber` | 8.18.0 | MIT |
| `@tauri-apps/api` | 2.8.0 | Apache-2.0 OR MIT |
| `@tauri-apps/plugin-dialog` | 2.4.0 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-fs` | 2.4.2 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-opener` | 2.5.0 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-process` | 2.3.1 | MIT OR Apache-2.0 |
| `@tauri-apps/plugin-store` | 2.4.0 | MIT OR Apache-2.0 |
| `@types/debug` | 4.1.12 | MIT |
| `@types/mdast` | 4.0.4 | MIT |
| `@types/ms` | 2.1.0 | MIT |
| `@types/unist` | 3.0.3 | MIT |
| `ai` | 6.0.91 | Apache-2.0 |
| `bail` | 2.0.2 | MIT |
| `ccount` | 2.0.1 | MIT |
| `character-entities` | 2.0.2 | MIT |
| `class-variance-authority` | 0.7.1 | Apache-2.0 |
| `clsx` | 2.1.1 | MIT |
| `debug` | 4.4.3 | MIT |
| `decode-named-character-reference` | 1.3.0 | MIT |
| `dequal` | 2.0.3 | MIT |
| `devlop` | 1.1.0 | MIT |
| `diff` | 8.0.3 | BSD-3-Clause |
| `dockview` | 4.13.1 | MIT |
| `escape-string-regexp` | 5.0.0 | MIT |
| `extend` | 3.0.2 | MIT |
| `fflate` | 0.8.2 | MIT |
| `is-plain-obj` | 4.1.0 | MIT |
| `js-tokens` | 4.0.0 | MIT |
| `konva` | 10.2.3 | MIT |
| `longest-streak` | 3.1.0 | MIT |
| `loose-envify` | 1.4.0 | MIT |
| `markdown-table` | 3.0.4 | MIT |
| `mdast-util-find-and-replace` | 3.0.2 | MIT |
| `mdast-util-from-markdown` | 2.0.2 | MIT |
| `mdast-util-gfm` | 3.1.0 | MIT |
| `mdast-util-gfm-autolink-literal` | 2.0.1 | MIT |
| `mdast-util-gfm-footnote` | 2.1.0 | MIT |
| `mdast-util-gfm-strikethrough` | 2.0.0 | MIT |
| `mdast-util-gfm-table` | 2.0.0 | MIT |
| `mdast-util-gfm-task-list-item` | 2.0.0 | MIT |
| `mdast-util-phrasing` | 4.1.0 | MIT |
| `mdast-util-to-markdown` | 2.1.2 | MIT |
| `mdast-util-to-string` | 4.0.0 | MIT |
| `micromark` | 4.0.2 | MIT |
| `micromark-core-commonmark` | 2.0.3 | MIT |
| `micromark-extension-gfm` | 3.0.0 | MIT |
| `micromark-extension-gfm-autolink-literal` | 2.1.0 | MIT |
| `micromark-extension-gfm-footnote` | 2.1.0 | MIT |
| `micromark-extension-gfm-strikethrough` | 2.1.0 | MIT |
| `micromark-extension-gfm-table` | 2.1.1 | MIT |
| `micromark-extension-gfm-tagfilter` | 2.0.0 | MIT |
| `micromark-extension-gfm-task-list-item` | 2.1.0 | MIT |
| `micromark-factory-destination` | 2.0.1 | MIT |
| `micromark-factory-label` | 2.0.1 | MIT |
| `micromark-factory-space` | 2.0.1 | MIT |
| `micromark-factory-title` | 2.0.1 | MIT |
| `micromark-factory-whitespace` | 2.0.1 | MIT |
| `micromark-util-character` | 2.1.1 | MIT |
| `micromark-util-chunked` | 2.0.1 | MIT |
| `micromark-util-classify-character` | 2.0.1 | MIT |
| `micromark-util-combine-extensions` | 2.0.1 | MIT |
| `micromark-util-decode-numeric-character-reference` | 2.0.2 | MIT |
| `micromark-util-decode-string` | 2.0.1 | MIT |
| `micromark-util-encode` | 2.0.1 | MIT |
| `micromark-util-html-tag-name` | 2.0.1 | MIT |
| `micromark-util-normalize-identifier` | 2.0.1 | MIT |
| `micromark-util-resolve-all` | 2.0.1 | MIT |
| `micromark-util-sanitize-uri` | 2.0.1 | MIT |
| `micromark-util-subtokenize` | 2.1.0 | MIT |
| `micromark-util-symbol` | 2.0.1 | MIT |
| `micromark-util-types` | 2.0.2 | MIT |
| `monaco-editor` | 0.52.2 | MIT |
| `monaco-vim` | 0.4.2 | MIT |
| `ms` | 2.1.3 | MIT |
| `node-addon-api` | 8.9.0 | MIT |
| `node-gyp-build` | 4.8.4 | MIT |
| `openscad-wasm` | 0.0.4 | GPL-2.0 |
| `react` | 18.3.1 | MIT |
| `react-dom` | 18.3.1 | MIT |
| `react-icons` | 5.5.0 | MIT |
| `react-konva` | 18.2.14 | MIT |
| `react-markdown` | 10.1.0 | MIT |
| `react-resizable-panels` | 3.0.6 | MIT |
| `react-syntax-highlighter` | 16.1.0 | MIT |
| `remark-gfm` | 4.0.1 | MIT |
| `remark-parse` | 11.0.0 | MIT |
| `remark-stringify` | 11.0.0 | MIT |
| `sonner` | 2.0.7 | MIT |
| `three` | 0.171.0 | MIT |
| `three-stdlib` | 2.36.0 | MIT |
| `trough` | 2.2.0 | MIT |
| `unified` | 11.0.5 | MIT |
| `unist-util-is` | 6.0.1 | MIT |
| `unist-util-stringify-position` | 4.0.0 | MIT |
| `unist-util-visit` | 5.1.0 | MIT |
| `unist-util-visit-parents` | 6.0.2 | MIT |
| `vfile` | 6.0.3 | MIT |
| `vfile-message` | 4.0.3 | MIT |
| `web-tree-sitter` | 0.25.10 | MIT |
| `yet-another-react-lightbox` | 3.29.2 | MIT |
| `zod` | 3.25.76 | MIT |
| `zwitch` | 2.0.4 | MIT |

### 6.3 Limits, stated so this is not mistaken for full coverage

- The closure comes from the lockfile's **production** graph: `devDependencies` are excluded,
  workspace links are skipped, and optional dependencies are included (they ship when installed).
- A package appears once per installed version, so every row is one build artifact rather than a
  range.
- `ai`, `@ai-sdk/*` and `class-variance-authority` are Apache-2.0. On the Python side this bundle
  refuses Apache-2.0 in-process (section 3, `ALLOWED_LICENSES`); whether the same rule applies to
  Apache-2.0 code compiled into the front-end bundle is an open product/legal decision, not a
  result of this gate.
- `openscad-wasm` is GPL-2.0 — compatible with this GPL-2.0-only product — and is recorded here,
  not ruled on.

---

Corrections welcome — open an issue if any license here is inaccurate or out of date.
