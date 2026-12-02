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

Reasons, recorded 2026-12-02:

- every measured benchmark figure was produced on 0.52.0;
- 0.53.0 changes geometry behaviour that has not been measured;
- 0.52.0 does **not** refuse a format-76 document — it warns on stderr and continues.

Migration to 0.53.0 is conditional on re-running the benchmark there. Moving the pin also
requires re-proving the parameter map and the result bounds.

## What it does

It follows the established arm's-length pattern (PrintProof3D, CadQuery): a configured
out-of-process binary, explicit argv, `scrubbed_env()`, a timeout, and an injectable runner so
the wrapper is tested offline.

For `pierced_mount_pad` only, it:

1. maps the family's values to document parameters (`width → plate_w`, `depth → plate_d`,
   `height → plate_h`, `hole_d → bore_d`; the bore stays a named driving dimension);
2. runs `solidcraft-cli run <build.json> --save <part>.sc --results --json-out ...`;
3. gates the saved document's design format;
4. runs the STEP/STL export, then gates the mesh;
5. returns a `RenderResult` with `backend="solidcraft"` and the readable `document.json` text
   in the pipeline's existing source slot, so the archive schema is unchanged.

## The two gates

**Format gate.** `check_document_format` reads `document.json` out of the `.sc` container and
accepts exactly `solidcraft/75`. Anything else (including a format-76 document that 0.52.0
would have warned about and built) is refused with the found format, the accepted format, and
the pin. An unreadable or missing document is also refused.

**Result gate.** `check_build_result` refuses:

- a body count other than the family's declared `parts` (one, for the plate) — the documented
  60 mm-bore-in-a-50 mm-plate case exits 0 with no warning and returns four disconnected
  bodies;
- a volume outside 5%–101% of the template's analytic envelope — the same failure is 4.9%
  filled, and nothing can legitimately exceed its own bounding box.

**Exit status and the absence of warnings are never validation.** Every artifact is checked:
a clean exit with no document, no mesh, a wrong format, or a severed result is a refusal.
A non-zero exit is a refusal even if files exist. There is no retry and no fallback to
OpenSCAD — a silent fallback would hide the exact defects this seam exists to catch.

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

- No second template family. Each family needs its parameter map proven against the document
  format before it can be added.
- No feature-level bore verification. The adapter verifies body count and volume, not that the
  bore diameter equals the requested value; the Printability Gate's existing limitation
  (dimensions compare the envelope, not features) still applies.
- No archive change. The native document rides the existing source string; `_DESIGN_FILES` is
  untouched and no saved-design format changes.
- No 0.53.0 support, no GUI/MCP path, no installer or release wiring.

## Tests

`packages/engine/tests/test_solidcraft_adapter.py` covers the gates offline with a faked CLI:
the pinned-format accept, a **format-76 negative control**, an unreadable document, a **two-body
negative control**, volumes below and above the plausible band, a clean exit with no mesh or
no document, a non-zero exit with files present, a missing binary, the one-family restriction,
the flag's default and routing, and refusal at the seam without an OpenSCAD fallback.
