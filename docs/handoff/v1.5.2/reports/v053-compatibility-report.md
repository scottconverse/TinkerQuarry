# SolidCraft v0.53.0 document compatibility check

**Verdict: the plate document round-trips through v0.53.0 with no measurable geometry change, and the format-75 original is untouched. The reverse direction does not fail closed: v0.52.0 opens a format-76 document with a warning, exports identical geometry, and can save it back as format 76 while preserving unknown fields. A version stamp alone is therefore not a compatibility gate.**

Tested headless on Windows x64. All SolidCraft operations ran on copies; the preserved original was hashed before and after and did not change.

## 1. Versions and artifacts

| Item | Value |
|---|---|
| Upstream repo | `tangency-labs/solidcraft` (public) |
| Release | `v0.53.0`, published 2026-11-30 19:17:05 UTC, not draft, not prerelease |
| Tag commit | `3e72c48cab23928618506027d7832d0477d56b56` |
| CLI archive | `solidcraft-cli-0.53.0-windows-x64.zip`, 104,512,747 B, SHA-256 `52aa55c6ddb73165c4e73c90b24d15511aeacf904657d7cf9513572bade18efa` |
| Archive hash check | matches `SHA256SUMS.txt` line 36 and the published asset size |
| CLI executable | 326,466,048 B, SHA-256 `517fce8c7ee2daf2cac5f5ca44a251553f030282ef65e6fd843417e1ab968315` |
| CLI version | `solidcraft-cli 0.53.0` (exit 0) |
| Signature | Authenticode `NotSigned`; the release notes also say the builds are not signed yet. No defence or signing configuration was changed. |
| Baseline CLI | `solidcraft-cli 0.52.0` |
| Preserved document | `plate5-cachefree.sc`, 1,010 B, SHA-256 `b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36` |
| Baseline format | `solidcraft/75`, container `solidcraft-container/1` |
| v0.53.0 format | `solidcraft/76`, container `solidcraft-container/1` |

`--version` does not print the design format. The format was read from the saved document with `textconv`; v0.53.0 writes `"format": "solidcraft/76"` on line 94 of the textconverted document. The release notes also state design format 76 and drawing format 13, with designs from every earlier version opening in 0.53.0; drawing format 13 was not tested here.

## 2. Method

1. Copied the preserved format-75 document to `copies/plate5-v052-format75.sc`, then made a separate baseline working copy. The phase-1 original was never opened for writing.
2. Measured the baseline with v0.52.0: `eval` (body count, closed, faces, volume, bbox, parameters), `model.faces` (bore cylinder), STEP and STL export at chord 0.05 mm, and STL measurement.
3. Opened the same 75 copy with v0.53.0 in a fresh process, then used `file.save_as` with `cache:false` and `overwrite:true` to write `copies/plate5-v053-format76.sc`.
4. Terminated that process. Reopened the 76 document cold in a new v0.53.0 process, measured it the same way, and exported STEP and STL.
5. Attempted the reverse with v0.52.0 on another copy of the 76 document: `eval`, `textconv`, STL export, and `file.save_as` to a new file.
6. Added a synthetic unknown-field probe: one top-level field (`x_future_probe`) added to a copy of the 76 document, then opened and saved by v0.52.0. This is not a real 76-only feature; it tests whether the old reader preserves what it does not understand.
7. Compared measurements, not raw document bytes. Raw STEP hashes differ only because the export filename and product names are embedded; the geometry lines are identical.

## 3. Upward path: 75 → 76

All commands exited 0. v0.53.0 opened the format-75 copy without any warning, and the cold reopen of the format-76 document rebuilt the same body.

| Check | v0.52.0 baseline (format 75) | v0.53.0 cold reopen (format 76) | Result |
|---|---|---|---|
| Body count | 1 | 1 | same |
| Every body closed | true | true | same |
| B-rep faces | 7 | 7 | same |
| B-rep volume | 24,803.65045915064 mm³ | 24,803.65045915064 mm³ | same to the last bit |
| Envelope min | 0, 0, 0 | 0, 0, 0 | same |
| Envelope max | 50, 50, 10.000000000000002 | 50, 50, 10 | same within 1.8e-15 mm |
| Bore cylinder radius | 2.5 mm at (25, 25, 0), axis +Z | 2.5 mm at (25, 25, 0), axis +Z | same |
| Bore face area | 157.0796326794897 mm² | 157.0796326794897 mm² | same |
| STL triangles | 2,578 | 2,578 | same |
| STL closed / open edges / non-manifold | true / 0 / 0 | true / 0 / 0 | same |
| STL volume | 24,805.83983323774 mm³ | 24,805.83983323774 mm³ | same |
| STL envelope | 0,0,0–50,50,10 | 0,0,0–50,50,10 | same |
| STL bore diameter range, top and bottom | 4.999999430183347–5.0000012619564815 mm | 4.999999430183347–5.0000012619564815 mm | same |
| Canonical STL geometry hash | `3ca9f1611c598462aa57b9e8e197c9e40158e90aac328b9cf4ffa26420b188ce` | `3ca9f1611c598462aa57b9e8e197c9e40158e90aac328b9cf4ffa26420b188ce` | same |
| STEP size | 11,416 B | 11,416 B | same |
| STEP solids / products / cylindrical surfaces | 1 / 1 / 1 | 1 / 1 / 1 | same |
| STEP cylinder radius | 2.5 mm | 2.5 mm | same |

The STEP files differ in exactly four lines: `FILE_NAME` and the `PRODUCT`, `SHAPE_REPRESENTATION` and `ADVANCED_BREP_SHAPE_REPRESENTATION` names, all because the export filename changed (`v052.step` versus `v053.step`). All 250 other lines are byte-identical. Raw STEP hash comparison is therefore not a geometry gate.

Document details:

- Baseline copy before and after every v0.53.0 operation: 1,010 B, SHA-256 `b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36`; unchanged.
- Upgraded document: 1,009 B, SHA-256 `3f7e92701cafbced01a08612a2c1c1189b05813111aaf6cb6248c533eb8851eb`; `solidcraft/76`; container `solidcraft-container/1`; only `document.json` and `container.json`, so `cache:false` held.
- The preserved original and the preserved copy both retained the baseline hash at the end of the run.
- The upgrade preserved the feature timeline, the sketch, the named parameters and the derived expression `d4 = bore_d`; `eval` reopens all five parameters with no error.

## 4. Reverse path: 76 → v0.52.0

This did **not** produce an error or refusal.

`eval` on the format-76 copy exited **0**, wrote the normal eval JSON, and reported one closed body with volume 24,803.65045915064 mm³. Its only output on stderr was:

```text
WORKSPACE/solidcraft-compat\copies\plate5-v053-format76-reverse.sc: warning: Saved by a newer SolidCraft (format 76, this version reads up to 75). If something's missing, update.
```

STL export from that v0.52.0 read also exited 0, wrote 128,984 B, and measured 24,805.83983323774 mm³ with the same canonical geometry hash `3ca9f161...` as the v0.53.0 export. `textconv` also succeeded.

Saving from v0.52.0 on a separate copy exited 0 and reported:

```json
{
  "bytes": 1021,
  "kept_format": "solidcraft/76",
  "name": "plate5-v052-rewritten-from76",
  "path": "WORKSPACE/solidcraft-compat\\copies\\plate5-v052-rewritten-from76.sc"
}
```

`kept_format` is the important field: the old CLI did not downgrade the document to 75. The rewritten document is still `solidcraft/76`. A byte-level diff of `document.json` before and after that save shows only the document name changed from `plate5-v053-format76` to `plate5-v052-rewritten-from76`; every feature, sketch, constraint, parameter and expression is identical. v0.53.0 reopened the rewritten file and measured the same volume, body count and envelope.

### Unknown-field probe

The synthetic `x_future_probe` field produced two warnings from v0.52.0 and still exited 0:

```text
...warning: Saved by a newer SolidCraft (format 76, this version reads up to 75). If something's missing, update.
...warning: Not read: field `x_future_probe`. Saving keeps it.
```

The field was still present with its value after v0.52.0 saved the file. This shows the old reader is deliberately best-effort and preserves unknown top-level fields, not that it can rebuild an unknown feature type. No real 76-only feature was tested.

## 5. Compatibility-window implication

For archived native documents, the practical window is:

- **75 documents remain readable by both builds.** v0.53.0 opens every earlier design format, so an archive of format-75 documents is not stranded by the upgrade. v0.53.0 rebuilds the plate and writes format 76 when saved.
- **76 documents are only guaranteed for v0.53.0 and later.** Upstream says designs saved in 0.53.0 use design format 76 and should be opened in 0.53.0 or later. The observed v0.52.0 behavior does not enforce that guarantee: it warns and proceeds.
- **Do not rely on v0.52.0 as a fallback reader for 76 documents.** For this simple plate it read, exported and re-saved correctly, but the warning is explicitly conditional ("If something's missing, update"). A document using a 76-only feature may rebuild differently or lose behavior even though the save preserves fields the old reader does not understand.
- **If a rollback to v0.52.0 is required, restore the preserved 75 bytes.** Do not hand a 76 document to the old build for editing just because that build opens it.

### Is a version stamp enough?

The stamp is enough to **identify** the writer and the format: `solidcraft/76` versus `solidcraft/75`. It is not enough to **enforce** a compatibility boundary. In this build pair, a newer stamp produces a warning, not a refusal; the old CLI continues, exports, and saves with `kept_format: solidcraft/76`. A reader that wanted a hard window would have to treat `format > supported` as an error. That is a product decision, not something the current stamp does by itself.

For an archive, the safe policy is therefore:

1. Keep the original format-75 document bytes immutable, with their SHA-256 and format recorded.
2. Make the format-76 copy with v0.53.0 or later, and record both hashes and the format transition.
3. Require v0.53.0 or later to edit a 76 document; allow v0.52.0 only read-only inspection, and only with the warning treated as a failure for production work.
4. Do not use the container marker as the version gate. It stayed `solidcraft-container/1` across both formats; the design `format` field is the one that changed.

## 6. Not established

- Only one simple plate document was tested: one box, one sketch, one cut. No assembly, linked design, drawing, weld, sheet-metal feature, 76-only feature, cache, preview or compression variant was tested.
- The unknown-field probe is synthetic and top-level; it does not prove that a real 76-only feature round-trips through v0.52.0.
- Drawing format 13 is reported by the release notes, not measured here; no drawing was created.
- The v0.52.0 read of the 76 document was tested with `eval`, `textconv`, `file.export_stl` and `file.save_as`; STEP export from that read was not repeated. The v0.53.0 read of the 75 document was tested with `eval` and `save_as`; its STEP/STL exports came from the cold-reopened 76 document.
- No GUI, desktop app, MSI, portable app, signing, repository change, or external publication was involved.
- The reverse test used a copy named `...-reverse.sc`; the original 76 copy used for the forward test remained unchanged.

## 7. Elapsed effort

The compatibility harness made 18 CLI invocations in **2.34 s** of measured command time (each invocation is a fresh process; the longest was 0.305 s). The unknown-field probe added two more invocations; its save and reopen are recorded in `evidence\unknown-field-probe.json`. Download, hash verification and extraction of the 104.5 MB archive are separate and not included in that figure. Most of the elapsed effort was writing and correcting the harness, not running the CLI.

## 8. Evidence

All paths are under `WORKSPACE/solidcraft-compat\`.

| Path | Contents |
|---|---|
| `harness\compat_roundtrip.py` | Re-runnable harness for every step above |
| `harness\unknown_field_probe.py` | Re-runnable synthetic unknown-field probe |
| `evidence\compat-manifest.json` | Full measurements, command records, hashes, comparison |
| `evidence\unknown-field-probe.json` | Probe result, save reply and reopen measurement |
| `evidence\logs\` | Per-command stdout, stderr and metadata |
| `evidence\release-v0.53.0.json`, `evidence\tag-v0.53.0.json` | Release and tag metadata |
| `evidence\compatibility-v053.md` | Upstream compatibility notes at the release tag |
| `copies\plate5-v052-format75.sc` | Preserved format-75 copy (hash matches the phase-1 original) |
| `copies\plate5-v053-format76.sc` | Upgraded format-76 document |
| `copies\plate5-v052-rewritten-from76.sc` | v0.52.0 save of the 76 document, still format 76 |
| `copies\plate5-v053-format76-unknownfield.sc` | Synthetic unknown-field probe document |
| `copies\plate5-v052-rewritten-unknownfield.sc` | v0.52.0 save of the probe, field preserved |
| `exports\v052.step`, `exports\v052.stl` | v0.52.0 baseline exports |
| `exports\v053.step`, `exports\v053.stl` | v0.53.0 cold-reopen exports |
| `exports\v052-from76.stl` | v0.52.0 STL export from the 76 document |

The phase-1 original remains at `WORKSPACE/solidcraft-phase1\evidence\promoted\plate-5mm-rep1\plate5-cachefree.sc` with SHA-256 `b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36`, unchanged.
