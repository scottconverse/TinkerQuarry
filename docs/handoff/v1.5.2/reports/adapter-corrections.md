# Adapter corrections after the real-engine check (TASK-20)

> Merged to `main` as `ec63202c2708cb136ae72f7e3c9bab366591e2c3` (TASK-21). The PR is no longer a draft.

Branch `feat/solidcraft-adapter-prototype`, merged PR
https://github.com/scottconverse/TinkerQuarry/pull/38. The correction commit is `f33d888`,
replayed onto the rebased branch head `0a4718d` after #37 squash-merged into `main`. That
integration force-update (not mine) is why PR #38's base now reads `main`; I did not retarget
it, and it is still a draft.

The TASK-19 finding was accepted: the adapter's motivating 60-in-50 case cannot arise through
the production `plan -> match` path because template matching refuses it before the engine is
called. Six changes were approved and applied; the rest were declined with the reasons below.

## Applied

1. **Cache-free saves.** The build now writes a working document, then runs
   `exec --in <build.sc> file.save_as {"path": <part>.sc, "cache": false, "overwrite": true}`,
   and deletes the intermediate. The kept 5 mm document is 1,000 bytes; its `document.json` is
   byte-identical to the benchmark's 1,010-byte known-good document apart from the document
   name (`plate5` instead of `plate5-cachefree`, 10 characters shorter). No `cache/` member.
2. **Explicit STL chord.** `STL_CHORD_MM = 0.05`, the chord every benchmark command log used.
   It is written into the `file.export_stl` params, named in the design note, and appended to
   every `ImplausibleBuildResult`.
3. **Engine output preserved.** `ImplausibleBuildResult` now carries `stdout`, `stderr`, and
   `chord_mm` attributes, and appends them to its message. `render()` passes the concatenated
   build, save, and export streams, so a gate-2 refusal is diagnosable after the exception.
4. **Docstring and design note corrected.** They now state that the 60-in-50 case is refused by
   template matching before the engine, that the result gate is defence in depth, and cite the
   archived promoted observation `observations-bore-60mm/plate60.sc` actually exercised.
5. **Pin scope recorded.** `solidcraft-cli --version` reports only `0.52.0`; the commit is
   provenance (matched by the binary's SHA-256 in TASK-19), and enforcement is version plus
   document format.
6. **Volume floor kept at 5% and pinned.** The docs record that the archived failure sits at
   4.9%. A new test asserts 4.9% is refused and exactly 5% is accepted, with the upper
   101% boundary already covered.

## Declined

- **No document-input seam.** `render()` still builds only from a `TemplateMatch` command list.
  Running an existing `.sc` document through the adapter is a real limitation and is recorded
  in `docs/solidcraft-adapter.md` as the next seam the production adapter will need (open a
  document, then export and gate it). It is not part of a prototype that is otherwise finished.
- No second family, no feature-level bore verification, no archive or shipping wiring, no
  0.53.0 work.

## Tests

`packages/engine/tests/test_solidcraft_adapter.py`: **25 tests** (21 before, 4 new:
cache-free save, explicit chord, engine output and chord on a refusal, 5% floor from both
sides). On the rebased branch (which carries #37's 15 additional tests on top of the pre-#37
tree), full offline suite from `packages/engine`, `pytest tests -q`:

```
1765 passed, 311 skipped, 5 warnings in 271.82s (0:04:31)
```

The same suite on the pre-rebase tree was `1750 passed, 311 skipped`, against the TASK-17
baseline of 1746 passed, so the adapter's 4 new tests are the only delta there. The adapter
file alone: `25 passed` on the rebased code as well. The rebase changed history, not the
adapter code. One intermediate full run failed the unrelated `test_send_before_slice_is_404`
with a Windows socket abort (WinError 10053); it passed alone and with all of
`tests/test_webapp.py` on rerun, and the next full run was clean.

## Real-engine re-run after the changes

Same engine (`solidcraft-cli 0.52.0`, SHA-256 `9792a318…`), read-only, copies only.

**Case 1 (5 mm bore, 50 x 50 x 10, full adapter render).** Engine calls: build, cache-free
save, export, all exit 0 with empty stdout/stderr. Document 1,000 bytes, only
`container.json` and `document.json`. Gate 1 pass (`solidcraft/75`). Gate 2 pass: 1 body,
watertight, 2,578 faces at chord 0.05, bbox `(50, 50, 10)`, volume `24,805.839833237813 mm³`
(99.2% fill; 8.8e-05 relative to the known-good B-rep `24,803.6504591506`). STEP 11,426 bytes.
**Verdict unchanged: pass.**

**Case 3 (archived 60 mm bore in a 50 mm plate).** Engine export exit 0, empty stderr. Mesh:
4 bodies, 3 stray, watertight, 456 faces at chord 0.05, bbox `(50, 50, 10)`, volume
`1,235.2289274141676 mm³` (4.9% fill; the archive's B-rep total is `1,227.2217303722964`).
Gate 2 refused on body count, and the volume arm independently refused at 4.9%. The adapter
seam at an explicit 60 mm match produced the same refusal after three clean engine calls; its
exception carries the chord and the build, save, and export stdout/stderr.
**Verdict unchanged: refused.**

Note: chord 0.05 changes the facet count and mesh volume versus the TASK-19 run (which used
the engine default, 5,520 faces for case 1), but neither verdict moves. Re-ran the harness on
the rebased branch: identical numbers and verdicts, so the rebase changed no behaviour.

## Docstring wording now in force

> **The result gate is defence in depth, not the production path's first line.** The production
> plan -> match route cannot produce the motivating failure: asking for a 60 mm bore in a 50 mm
> plate raises `TemplateResolutionError` in template matching before the engine is ever called.
> The gate was proven on the archived promoted observation `observations-bore-60mm/plate60.sc`
> (0.52.0, format 75) and on an explicitly constructed `TemplateMatch`: engine exit 0, empty
> stderr, four disconnected bodies, 1,227.22 mm3 B-rep (4.9% of the 25,000 mm3 envelope). Body
> count is the arm that fires first; the 5% volume floor sits below that 4.9% failure so it
> backs the body check without shadowing it.

> Every volume or body-count claim is chord-bound: the STL is meshed at `STL_CHORD_MM`
> (0.05 mm, the benchmark's chord) and every refusal records the chord and the engine output it
> was produced from.

## Files

- `packages/engine/src/kimcad/solidcraft_adapter.py`
- `packages/engine/tests/test_solidcraft_adapter.py`
- `docs/solidcraft-adapter.md`
