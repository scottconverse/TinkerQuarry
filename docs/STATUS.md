# TinkerQuarry Status Matrix

**As of:** 2026-12-02
**Product release:** **v1.5.2 is the current release**, superseding v1.5.1. v1.5.1 shipped as an
unsigned beta on 2026-07-23; v1.5.2's installer is code-signed with Azure Trusted Signing. v1.5.0 was
published, failed its gate, and remains withdrawn to pre-release.
**Engine:** KimCad 0.9.5
**Current gate:** the v1.5.2 evidence below is the local full release-gate run on the tagged commit.
The GitHub Actions release gate could not run for this release because no self-hosted runner is
registered; that gap is disclosed on the release page.

## Plain-English Truth

TinkerQuarry is a working Windows beta for local-first prompt-to-CAD 3D printing.

Verified core path:

```text
plain-English prompt
-> local KimCad design pipeline
-> OpenSCAD source and Studio preview
-> intent/properties/evidence review
-> printer/material readiness gate
-> OrcaSlicer output
-> download or connector send
-> outcome record
```

The malformed reverse-import mesh test is green because the app rejects the bad mesh. That is the
intended behavior.

## Current Verification

| Area | Status | Evidence |
| --- | --- | --- |
| Full repo gate | Passed 2026-12-02 (v1.5.2 release gate) | `pnpm test:release` exit 0 on the tagged v1.5.2 tree |
| GauntletGate v1.5.0 | **DO NOT ADVANCE** — 51 findings | 2 Blocker / 10 Critical / 18 Major / 19 Minor / 2 Nit. v1.5.0 was moved back to pre-release and v1.4.0 restored as the then-current release; the fixes shipped in v1.5.1. The full punch list is a local review artifact and is deliberately not published here. |
| UI unit coverage | Passed | full Jest suite green in the v1.5.2 local release gate |
| Web unit coverage | Passed | full Jest suite green in the v1.5.2 local release gate |
| Engine coverage | Passed | full engine pytest lane green, `--strict-no-skips`, in the v1.5.2 local release gate |
| Browser e2e | Passed | Playwright lane green in the v1.5.2 local release gate |
| Rust/Tauri tests | Passed | `pnpm test:rust` in the v1.5.2 gate |
| Rust dependency audit | Passed with scoped exceptions | `pnpm test:rust:audit` ignores `RUSTSEC-2026-0194` and `RUSTSEC-2026-0195` (the upstream-unfixed `plist -> quick-xml` path) and `RUSTSEC-2026-0462` (`rmcp` Streamable HTTP client response buffering). The app enables only rmcp's server features (`server`, `transport-streamable-http-server`); no client transport feature is enabled directly or transitively, so the vulnerable client code is not compiled. The fix requires a major rmcp 3.x port, tracked separately. `url` 2.5.9 and `cookie` 0.18.3 are upgraded for their advisories rather than ignored. |
| Native release build | Passed | `scripts\native-release.cmd` built `TinkerQuarry_1.5.2_x64-setup.exe` |
| Tauri runtime smoke | Passed | `pnpm test:e2e:tauri` against a fresh isolated profile: engine health `0.9.5`, OpenSCAD + OrcaSlicer present |
| Installed NSIS smoke | Passed | `pnpm test:e2e:tauri:installed`: installs the built setup.exe into a temp dir and drives the native build/slice/send workflow; engine health `0.9.5` |

Each release's installer, its SHA-256 (`SHA256SUMS.txt`), and its release manifest live on that
release's own page; the manifest pins the exact commit the artifacts were built from. Start from
the [releases page](https://github.com/scottconverse/TinkerQuarry/releases).

**Do not install v1.5.0.** It is published but was moved back to pre-release after failing its
gate; **v1.5.2 is the current release**. This document previously linked v1.5.0 as the place to
get the installer, which was a live instruction to download a build we had already withdrawn.

## Product Surfaces

| Surface | Status | Notes |
| --- | --- | --- |
| Windows installer | Verified | Double-click NSIS installer path is built and smoke-tested |
| Prompt-to-design | Verified | Local KimCad engine creates source, preview, and report |
| Studio viewer/editor | Verified | OpenSCAD source is visible and editable; stale edits force re-gating |
| Customizer | Verified | Template parameters re-render deterministically |
| Intent panel | Implemented | Parsed plan, assumptions, dimensions, and feature list |
| Properties panel | Implemented | Volume, material, mass, center of mass, surface area, bed contact, bounding box |
| Visual evidence cards | Implemented | Labeled multi-view inspection and correction evidence |
| Provenance/toolbox disclosure | Implemented | Plain-English tool/model/agent contribution surface |
| Visual Correction Loop | Implemented | Advisory local probe loop, not metrology-grade inspection |
| Make it real | Verified | Readiness, orientation, slice, send, and outcome flow |
| Reverse import | Implemented | Conservative STL/3MF/OBJ known-family matching |
| STEP/CadQuery lane | Implemented where available | Trusted twins provide editable CAD/STEP precision lane |
| Save/reopen/history | Implemented | Save, restore, branch, duplicate, rename, delete, export/import |
| Export | Implemented | `.kimcad`, `.scad`, STL, OBJ, AMF, 3MF, SVG, DXF, PNG, STEP when available |
| Accessibility | Verified | Browser scans and keyboard/dialog checks are part of the gate |
| Share web app | Verified packaging | Separate Cloudflare Pages path with dry-run deploy check |

## Beta Boundaries

Known limits:

- Windows is the supported beta package target.
- The beta installer is code-signed with Azure Trusted Signing as of v1.5.2 (v1.5.1 shipped
  unsigned); SmartScreen may still warn while the certificate builds reputation. Check the
  signature with `signtool verify /pa /v <installer.exe>`.
- Real hardware connector certification remains field-validation work beyond the mock connector.
- Visual inspection is advisory and does not replace deterministic geometry checks.
- STEP reverse-to-parametric import is not implemented yet; STEP is currently an export lane.
- Reverse import intentionally accepts only known trusted mesh-family matches.

## Version Matrix

| Surface | Version |
| --- | ---: |
| Product / desktop release | v1.5.2 (current release, supersedes v1.5.1) |
| `package.json` | 1.5.2 |
| `apps/ui/package.json` | 1.5.2 |
| `apps/ui/src-tauri/tauri.conf.json` | 1.5.2 |
| `apps/ui/src-tauri/Cargo.toml` | 1.5.2 |
| KimCad engine | 0.9.5 |
| `apps/web` | 0.6.0 |
| `packages/shared` | 0.4.0 |

## Run Locally

```powershell
cd path\to\TinkerQuarry
corepack enable
pnpm install
cd packages\engine
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

```powershell
# Terminal 1
cd path\to\TinkerQuarry\packages\engine
$env:TINKERQUARRY_DEV_TOKEN = "tq-dev-token"
.\.venv\Scripts\kimcad.exe web --port 8765
```

```powershell
# Terminal 2
cd path\to\TinkerQuarry\apps\ui
pnpm dev
```

## Related Documents

- [User Manual](USER-MANUAL.md)
- [Architecture](ARCHITECTURE.md)
- [Changelog](../CHANGELOG.md)
- [CAD Agent Roadmap](roadmap-zookeeper-inspired-cad-agent.md)
- [Discussion Seeds](discussions/README.md)
