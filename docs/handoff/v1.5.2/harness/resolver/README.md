# Plate bore-binding harness — reproduction

Everything here is offline. No model call, no OpenSCAD, no network, no repository
change.

## What was pinned

* TinkerQuarry `c8bea4b1b72a126af8f7564b48158d057da36089` (`main`), working tree clean.
* KimCadCodex `5261b2b56835e34133f413a4a07fb48db8e5c02c`,
  `docs/evidence/artifacts/sample-design-plan-plate.json`
  (SHA-256 `216064B8A5F22916D92A9F11D9DCCE6CA2ED4C9C9AA0E6F4D68E8809956EAB5D`, 527 bytes).
* Python 3.13.5, pydantic 2.14.4, pytest 9.2.0.

## Layout

```
fixtures/sample-design-plan-plate.json   the KimCadCodex fixture, byte-identical
harness/resolve_plate.py                 derives + binds + prints the resolution table
harness/results.json                     machine-readable output of that run
harness/test_pipeline_plate.py           four tests through the real Pipeline.run
harness/archive_probe.py                 saved-design archive allowlist probe
```

Set `TQ_RESOLVER_REPO` to the absolute path of the baseline checkout.

## Reproduce

```powershell
# 1. clone at the pin (full checkout; the inherited copy was sparse)
git clone https://github.com/scottconverse/TinkerQuarry.git tinkerquarry
git -C tinkerquarry checkout c8bea4b1b72a126af8f7564b48158d057da36089
$env:TQ_RESOLVER_REPO = (Resolve-Path tinkerquarry).Path

# 2. venv
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pydantic pytest pyyaml httpx trimesh scipy networkx manifold3d lxml

# 3. the resolution table (needs only pydantic)
.\.venv\Scripts\python.exe harness\resolve_plate.py

# 4. the pipeline-level tests (needs the test deps above)
.\.venv\Scripts\python.exe -m pytest harness\test_pipeline_plate.py -q

# 5. the archive probe
.\.venv\Scripts\python.exe harness\archive_probe.py
```

Pass `--json <scratch-results.json>` to write a separate result file.

## Expected results

Step 3 prints 26 pipeline-order shapes plus 3 direct `derive_values` shapes. The load-bearing rows:

| input shape | width | depth | height | hole_d |
|---|---|---|---|---|
| fixture plan translated, fixture prose as prompt | 50 | 50 | 10 | 5 |
| same plan, prompt has no bore number | 50 | 50 | 10 | 8 |
| typed feature `diameter_mm=5`, empty dimensions, bbox 50/50/10 | 50 | 50 | 10 | 8 |
| `"5 mm bore"` / `"5 mm hole"` / `"5 mm diameter"`, dims supplied | 50 | 50 | 10 | 5 |
| `"5 mm please"` (unnumbered unit, no dimension word) | 50 | 50 | 10 | 8 |
| `"50 mm diameter plate with a 5 mm bore"` | 50 | 50 | 10 | **49** |
| plan `hole_d=8`, prose says 5 mm bore | 50 | 50 | 10 | 8 |
| dimension key `hole` = 5 (not `hole_d`) | 50 | 50 | 10 | 8 |

Step 4: `4 passed`.
Step 5: `part.sc` present in the design directory, absent from both the exported
archive and the imported copy; a native-only design exports `meta.json` alone and
fails to import.
