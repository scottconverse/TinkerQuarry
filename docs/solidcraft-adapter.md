# SolidCraft adapter (prototype)

**Status:** prototype seam, **OFF by default**. One template family. Not a shipped engine.

This adapter exists to answer one engineering question without committing the product to a new
geometry backend: can KimCad build one template family through SolidCraft's headless CLI and
refuse the results SolidCraft itself accepts? It is wired behind `solidcraft.enabled: false`
so the shipped OpenSCAD path is unchanged.

## Version pin

Pinned to **SolidCraft 0.52.0**, commit `4ae1032cb75d15c45d07621107834ada04294aa7`, document
format **`solidcraft/75`**. The values live in exactly one place:
`packages/engine/src/kimcad/solidcraft_adapter.py` (`PIN` / `SOLIDCRAFT_*`).

The commit is **provenance, not enforcement**. `solidcraft-cli --version` reports `0.52.0` and
no commit, so the adapter can enforce only the version and the document format. The commit
names the benchmarked build; the TASK-19 real-engine check matched the installed binary's
SHA-256 (`9792a318…`) to the benchmark manifest.

Reasons, recorded 2026-12-02:

- every measured benchmark figure was produced on 0.52.0;
- 0.53.0 changes geometry behaviour that has not been measured;
- 0.52.0 does **not** refuse a format-76 document, it warns on stderr and continues.

Migration to 0.53.0 is conditional on re-running the benchmark there. Moving the pin also
requires re-proving the parameter map and the result bounds.

## What it does

It follows the established arm's-length pattern (PrintProof3D, CadQuery): a configured
out-of-process binary, explicit argv, `scrubbed_env()`, a timeout, and an injectable runner so
the wrapper is tested offline.

For `pierced_mount_pad` only, it:

1. maps the family's values to document parameters (`width → plate_w`, `depth → plate_d`,
   `height → plate_h`, `hole_d → bore_d`; the bore stays a named driving dimension);
2. runs `solidcraft-cli run <build.json> --save <part>.solidcraft-build.sc --results
   --json-out ...`, then `exec --in <that> file.save_as {"path": <part>.sc, "cache": false,
   "overwrite": true}` and deletes the intermediate. The kept document is cache-free: its
   `document.json` is byte-identical to the benchmark's 1,010-byte known-good document apart
   from the document name, which makes the container slightly smaller (1,000 bytes when the
   name is `plate5`). It is not a ~35 KB cached container whose cache is not a stable artifact;
3. gates the saved document's design format;
4. runs the STEP/STL export with an explicit `chord` of **0.05 mm** (`STL_CHORD_MM`, the chord
   every benchmark figure was meshed at), then gates the mesh;
5. returns a `RenderResult` with `backend="solidcraft"` and the readable `document.json` text
   in the pipeline's existing source slot, so the archive schema is unchanged.

## The two gates

**Format gate.** `check_document_format` reads `document.json` out of the `.sc` container and
accepts exactly `solidcraft/75`. Anything else (including a format-76 document that 0.52.0
would have warned about and built) is refused with the found format, the accepted format, and
the pin. An unreadable or missing document is also refused.

**Result gate.** `check_build_result` refuses:

- a body count other than the family's declared `parts` (one, for the plate);
- a volume outside 5%–101% of the template's analytic envelope. Nothing can legitimately exceed
  its own bounding box, and a part that has lost most of its material is not the part either.

**The result gate is defence in depth, not the production path's first line.** The motivating
60 mm-bore-in-a-50 mm-plate case cannot arise through the production `plan -> match` route:
template matching raises `TemplateResolutionError` before the engine is ever called. The gate
was proven against the archived promoted observation
`observations-bore-60mm/plate60.sc` (0.52.0, format 75) and an explicitly constructed
`TemplateMatch`: engine exit 0, empty stderr, four disconnected bodies, 1,227.22 mm³ B-rep,
4.9% of the 25,000 mm³ envelope. It still catches a severed result from any route that reaches the
adapter with a match the resolver did not produce (a hand-built match, direct parameter editing
later, or an external document).

**Every claim is chord-bound.** STL export sets `chord` to **0.05 mm** (`STL_CHORD_MM`), the
chord the benchmark evidence was meshed at. The adapter records the chord, together with the
engine's stdout and stderr, on every `ImplausibleBuildResult`, because a body-count or volume
refusal is not diagnosable without them. The 5% floor deliberately sits below the 4.9% failure,
so it backs the body-count check rather than shadowing it; body count is the primary detector
because it does not depend on a tessellated volume.

**Exit status and the absence of warnings are never validation.** Every artifact is checked:
a clean exit with no document, no mesh, a wrong format, or a severed result is a refusal.
A non-zero exit is a refusal even if files exist. There is no retry and no fallback to
OpenSCAD; a silent fallback would hide the exact defects this seam exists to catch.

## Configuration

```yaml
solidcraft:
  enabled: false          # OFF by default

binaries:
  solidcraft: null        # absolute path to a locally installed solidcraft-cli 0.52.0

limits:
  solidcraft_timeout_s: 120
```

The binary is **not bundled or staged**. No redistribution permission exists for the headless
CLI and the upstream binary is unsigned, so shipping it would need a licence decision, a
checksum pin, a `TOOLS_ALLOWED` entry, a `THIRD_PARTY_LICENSES.md` §3 entry, and a signing
decision. None of that is done here.

## What this prototype does not do

- **No document-input seam.** `render()` builds only from a `TemplateMatch` command list; there
  is no way to run an existing `.sc` document through the adapter. That is a real limitation:
  the archived format-76 and 60 mm-bore evidence had to be checked by exporting with the CLI
  separately and calling the gate functions directly. It is the next seam the production
  adapter will need (open a document, then export and gate it), deliberately not added to a
  prototype that is otherwise finished.
- No second template family. Each family needs its parameter map proven against the document
  format before it can be added.
- No feature-level bore verification. The adapter verifies body count and volume, not that the
  bore diameter equals the requested value; the Printability Gate's existing limitation
  (dimensions compare the envelope, not features) still applies.
- No archive change. The native document rides the existing source string; `_DESIGN_FILES` is
  untouched and no saved-design format changes.
- No 0.53.0 support, no GUI/MCP path, no installer or release wiring.

## Tests

`packages/engine/tests/test_solidcraft_adapter.py` covers the gates offline with a faked CLI
that models both container shapes (cached build save, cache-free `file.save_as`): the
pinned-format accept, a **format-76 negative control**, an unreadable document, a **two-body
negative control**, the cache-free save (no `cache/` member and the `{"cache": false}` call),
the explicit STL chord, engine stdout/stderr and chord on a refusal, volumes below and above
the plausible band, a **5% floor pinned from both sides** (4.9% refused, 5% accepted), a clean
exit with no mesh or no document, a non-zero exit with files present, a missing binary, the
one-family restriction, the flag's default and routing, and refusal at the seam without an
OpenSCAD fallback.
