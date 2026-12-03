# What it takes to make SolidCraft a product, not a prototype

**Date:** 2026-12-02
**Status:** estimate, not a committed plan. Confidence is low until the two discovery items in
"Unknown" are done.

**Decision (the project owner, 2026-12-02):** keep the adapter a prototype for now. Nothing in this note was
started; it is kept so the next conversation starts from a number rather than a guess.

## The starting point is better than the word "prototype" suggests

TinkerQuarry already ships. v1.5.1 was published on 2026-07-23 as a normal release with:

- `TinkerQuarry_1.5.1_x64-setup.exe` — 246,645,687 bytes, NSIS. The published release manifest
  records `"unsigned_build": true`, so this build is unsigned;
- `release-manifest.json` and `SHA256SUMS.txt`;
- an installed-installer smoke test inside the release gate
  (`pnpm test:release` = full gate + native build + Tauri runtime smoke + installed NSIS smoke).

So the packaging, signing, installer and release machinery are real and exercised. What is
prototype-grade is the **engine integration**, not the app.

## What is prototype-grade today

- **1 of 86 template families** is routed to SolidCraft (`pierced_mount_pad`).
- It takes **parameters**, not documents. There is no way to open and re-export an existing
  `.sc` file through the adapter.
- `solidcraft.enabled` is `false` by default, and the app has **never been run with it on**.
- The engine is **not bundled**: no staging, no checksum pin in the build, no notice entry.
- The pin is 0.52.0, and every measured figure is on 0.52.0. 0.53.0 changes geometry behaviour
  that has not been measured.
- The result gate checks body count and volume, not that a named feature (the bore) is the
  requested size.

## Fixed work, whatever the family count

These pieces do not shrink if fewer families are routed.

| Piece | Rough size | Why it is needed |
| --- | --- | --- |
| Document seam and app integration | 1–2 weeks | The adapter stuffs `document.json` text into the app's OpenSCAD source slot. The source drawer, Studio editor, save/reopen, export and share paths all assume OpenSCAD text. A source-kind concept is needed, plus re-render from parameters and a rule for what "edit source" means for a native document. Never tested with the flag on. |
| Packaging and signing | ~1 week, plus one real signed build | Add the 311 MB CLI to the payload: pinned URL and SHA-256, `stage_tools` entry, `TOOLS_ALLOWED`, `THIRD_PARTY_LICENSES.md` section, Tauri resource wiring. The installer grows from 247 MB to roughly 1.5–2× that. Then run the installed smoke test with the engine present. |
| Engine version decision | 3–5 days | Stay on 0.52.0 (frozen, old) or move to 0.53.x and re-run the 15-case benchmark there. Either way the shipping version needs its own benchmark record. |
| Failure UX and app-level end-to-end | 3–5 days | Refusals must surface as actionable messages in the UI. The design says no silent fallback to OpenSCAD, so the user needs a clear route when a family is not routed. Playwright and installed smoke with the engine on. |
| Branding licence | decision, not engineering | Code is MIT OR Apache-2.0, so bundling is permitted with notices. The SolidCraft **name, logo, app icon and brand kit** are under a separate SolidCraft Brand Licence that forbids use in anything else without written permission. Either avoid the branding in the product UI or ask upstream in writing. |

Total fixed work: roughly **3–4 weeks of agent work**, or about **2–3 weeks on the calendar**
with two or three agents in parallel, before any per-family work is counted.

## Per-family work

One family exists. It is also one of the simplest: a box with a through bore. Each additional
family needs, at minimum:

- a parameter map from the family's values to SolidCraft parameters;
- the family's declared part count for the body gate;
- analytic envelope and volume bounds for the result gate;
- a geometry comparison against the family's current OpenSCAD output (not just "it built");
- tests for the map, the gates, and determinism.

SolidCraft's own 15-case benchmark says the vocabulary is broad: boxes, brackets, enclosures,
precision fits, modelled threads, lofts and two-part assemblies all passed. Three cost buckets:

| Bucket | Cost per family | Examples |
| --- | --- | --- |
| Same vocabulary as the plate | ~2–6 hours | plates, pads, brackets, flanges, gussets, standoffs |
| Needs composition the prototype has not done | ~1–3 days | enclosures with shells, threaded parts, snap fits, hinges, assemblies |
| Likely not expressible as-is | stays on OpenSCAD | text/nameplate lettering, organic vases, some frames and decorative families |

Until each of the 86 is checked against the command vocabulary, the split between those buckets
is a guess. The check itself is cheap.

## Three sizes

| Route | Work | Calendar (parallel agents) | Claim you can make |
| --- | --- | --- | --- |
| **10–15 families, OpenSCAD for the rest** | fixed work + ~1–2 weeks of family work | **~5–7 weeks** to a signed v1.6 | "SolidCraft builds the solid mechanical parts; OpenSCAD builds the rest." Per-family routing, honest and testable. |
| **~40 families** | fixed work + ~6–10 weeks of family work | **~3–4 months** | Most of the catalogue on SolidCraft, still with an OpenSCAD remainder. |
| **All 86, OpenSCAD removed** | fixed work + 3–5 months of family work, plus upstream features for the hard bucket | **5–8 months**, not guaranteed | A single-engine product. Also the largest installer and the largest regression surface. |

The difference between the first and third rows is not engineering effort alone. Some families
may not be expressible in SolidCraft's current command set at all, so "all 86" may require
upstream work with no date.

## Unknown that moves every number

**The app has never been run with the flag on.** One day of turning it on for
`pierced_mount_pad` in the real app — save, reopen, move a slider, export, slice, send — will
replace most of the guesswork above with a concrete defect list. Doing that before committing
to a route is cheaper than planning around assumptions.

**A family triage** — all 86 families against SolidCraft's command vocabulary — is another
1–2 days and turns the per-family column into a number instead of a range.

## Recommendation

Run the one-day app spike and the two-day family triage first, then commit. If the triage comes
back as expected, take the **10–15 family route** as v1.6, keep OpenSCAD as the fallback, and
make per-family routing and the engine choice visible in the UI. That is a product with a claim
that can be defended, not a demo.

## Record correction

The repo design note says "No redistribution permission exists for the headless CLI". That is
wrong as written: the portable payload carries `LICENSE-APACHE` and `LICENSE-MIT`, and the
`NOTICE` confirms code is MIT OR Apache-2.0. The real restriction is the separate brand
licence on the name, logo and artwork. The note should be corrected before it is used to justify
a packaging decision.
