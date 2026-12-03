# Plate bore binding at TinkerQuarry c8bea4b1 — resolver evidence

**Executed December 1, 2026.** Offline, no model calls, no OpenSCAD, no repository change.
Source: TinkerQuarry `c8bea4b1b72a126af8f7564b48158d057da36089` (`main`, working tree clean,
verified by `git rev-parse` and `git status --porcelain`). Fixture: KimCadCodex
`5261b2b56835e34133f413a4a07fb48db8e5c02c`, `docs/evidence/artifacts/sample-design-plan-plate.json`.
Runtime: Python 3.13.5, pydantic 2.14.4. Bundle: `plate-experiment/resolver-harness.zip`
(`README.md` inside has the exact reproduction commands and expected output).

## 1. The four-line answer

The plate family (`pierced_mount_pad`, `templates.py:2438`) resolves `hole_d` to **5 mm** in only
two ways: a named plan dimension whose key is one of `hole_d`, `hole_diameter`, `bore` or
`diameter`, or an anchored prose phrase of the form `<N> mm <hole|bore|diameter>` in the **prompt
string passed to `Pipeline.run`**. Everything else falls through to the 8 mm default. A typed
`Feature.diameter_mm` is never consulted.

| Case | width | depth | height | hole_d |
|---|---|---|---|---|
| Fixture plan, translated, fixture prose as the prompt | 50 | 50 | 10 | **5** |
| Fixture plan, translated, no bore number in the prompt | 50 | 50 | 10 | **8** |
| Typed feature only (`diameter_mm=5`), empty dimensions, bbox 50/50/10 | 50 | 50 | 10 | **8** |

Those are executed results, not inferences: `harness/results.json` case labels
`fixture: translated plan + fixture prose as the prompt`,
`fixture: translated plan, prompt carries no bore number`,
`fixture: typed feature only (diameter_mm=5), bbox 50/50/10, empty dimensions`.

## 2. What actually runs, in order

`Pipeline.run` (`pipeline.py:530-535`):

```python
_fam = self.registry.family_for_plan(plan)          # 530  alias lookup only, no values
if _fam is not None:
    _stated = bind_prompt_dimensions(prompt, _fam, plan)   # 532  BEFORE the match
    if _stated:
        plan.assumptions.extend(_stated)                    # 534  note, only when it bound
match = self.registry.match(plan)                  # 535  match -> derive_values
```

then `pipeline.py:545-554` overwrites the plan the gate sees:

```python
plan = plan.model_copy(update={
    "bounding_box_mm": list(match.expected_bbox()),
    "dimensions": {**plan.dimensions, **match.values},
})
```

So the gate validates the template against the template's own values. `run_gate`
(`printability.py:79`, `_check_dimensions` at 144) compares only the overall envelope, and
`_check_wall_thickness` reads only wall keys. **No check anywhere measures the bore.** A silent
8 mm hole passes with `dim.match: Dimensions match: 50.0 × 50.0 × 10.0 mm`.

`derive_values` (`templates.py:259-275`) reads exactly two inputs: `plan.dimensions` (via each
parameter's `dim_keys`, in order) and `plan.bounding_box_mm` (via `bbox_axis`). `plan.features`
is never referenced. Confirmed empirically: feature `diameter_mm=20` with plan `hole_d=5`
resolves 5.0; feature `diameter_mm=5` with no named dimension resolves 8.0.

## 3. The family as the source states it

`templates.py:2454-2455`:

```python
ParamSpec(name="hole_d", label="Hole diameter", default=8.0, min=2.0, max=80.0, step=0.5,
          dim_keys=("hole_d", "hole_diameter", "bore", "diameter")),
```

Gaps (`templates.py:2463`): `hole_d <= width - 1` and `hole_d <= depth - 1`, applied after
clamping.

**Correction to the starting hypothesis.** `hole` is **not** a `dim_keys` entry. It appears only as
a prompt anchor: `_anchor_words` (`templates.py:283-291`) regex-splits every `dim_keys` string into
whole words, so `hole_d` contributes `hole` and `hole_diameter` contributes `hole` + `diameter`.
The anchor set for `hole_d` is `{bore, diameter, hole}`; its dimension keys remain the four above.
Consequence, executed: plan dimension `{"hole": 5}` resolves **8.0**, while `{"hole_d": 5}`,
`{"bore": 5}`, `{"diameter": 5}` and `{"hole_diameter": 5}` all resolve 5.0.

## 4. The binder's actual rule

`bind_prompt_dimensions` (`templates.py:294-342`):

1. Tokenize the prompt to `[a-z]+` and decimal numbers.
2. Keep only numbers immediately followed by an `mm`-family unit token.
3. For each such number, collect whole words at `i-2, i-1, i+2, i+3` (two before the number, two
   after the unit), dropping words shorter than 3 letters and seven filler words.
4. Claimants are params that are *unbound* (no `dim_keys` key present in `plan.dimensions`) and
   whose anchor set intersects those words. Bind only if exactly one param claims.
5. Skip if out of range, or if an earlier number already bound the param.

Two consequences the docstring does not spell out:

* Order matters. Numbers are processed left to right, and the first claimant wins permanently.
* The binder never overrides a dimension the plan already carries, so a planner-emitted
  `hole_d=8` silently beats user prose saying 5 mm, with no note.

## 5. Input shape → resolved values (all executed)

Dimensions `width/depth/height = 50/50/10` were supplied by the plan unless the row says
otherwise. Full JSON for every row is in `harness/results.json`.

| # | Input shape | hole_d | Why |
|---|---|---|---|
| 1 | fixture prose as prompt (contains "hole diameter of 5mm") | **5** | `diameter` anchor, single claimant |
| 2 | prompt with no bore number | 8 | nothing to bind |
| 3 | typed `Feature(diameter_mm=5)`, bbox only | 8 | features never read |
| 4 | raw `x_mm/y_mm/z_mm` dimension keys + fixture prose | **5** (width 60, depth 50, height 6) | bore binds from prose; envelope keys are unknown to the family and `depth` is claimed from "50x50mm" |
| 5 | `"...5 mm bore"` | **5** | `bore` anchor |
| 6 | `"...5 mm hole"` | **5** | `hole` anchor |
| 7 | `"...5 mm diameter hole"` | **5** | both anchors, same single param |
| 8 | `"...5mm"` glued to the unit (fixture's own text) | **5** | tokenizes to `5`,`mm` |
| 9 | `"...5 mm please"` (no dimension word near it) | 8 | unanchored |
| 10 | `"a central hole of diameter 5"` (no `mm`) | 8 | number/unit rule fails |
| 11 | `"Ø5 hole"` | 8 | number not followed by `mm` |
| 12 | `"500 mm bore"` | 8 | out of range (max 80) |
| 13 | `"a 50 mm diameter plate with a 5 mm bore"` | **49** | 50 binds `hole_d` first via `diameter`; 5 skipped as already bound; gap clamps to 49 |
| 14 | `"a hole and a bore, 5 mm"` | **5** | still a single claimant |
| 15 | plan `{"hole_d": 5}` | **5** | direct key |
| 16 | plan `{"hole": 5}` | 8 | not a dimension key |
| 17 | plan `{"bore": 5}` | **5** | direct key |
| 18 | plan `{"diameter": 5}` | **5** | direct key |
| 19 | plan `{"hole_diameter": 5}` | **5** | direct key |
| 20 | bbox 50/50/10 only, no dimensions | 8 | bbox has no bore axis |
| 21 | plan dimensions 50/50/10 + `hole_d=8`, prose says 5 mm bore | 8 | planner value wins, no note |
| 22 | empty prompt, fixture plan | 8 | replay has no prose |
| 23 | feature `diameter_mm=20` + plan `hole_d=5` | **5** | features never read (conflict test) |
| 24 | plan `hole_d=200` | **49** | clamp to 80, then gap to 49 |
| 25 | `object_type="plate"` only, nothing else | 8 | width/depth/height also default to 60/40/6 |
| 26 | `object_type="mounting plate"`, prose 5 mm bore | **5** | alias resolves, binder fires |

Three further rows in `results.json` call `derive_values` directly with no prompt: typed feature
with bbox → 8, typed feature without bbox (60/40/6 envelope) → 8, typed feature plus a named
`hole_d=5` → 5. They confirm the feature field is inert in both directions.

### The raw-fixture trap

The KimCadCodex plan does not validate as a TinkerQuarry `DesignPlan`. Two errors:
`summary` is required and missing; `features[0].type` is required and the fixture only has
`kind`. `normalize_plan_dict` does not rescue either (`ir.py` only coerces unknown *values*, not
missing keys). A translation is therefore unavoidable, and its shape decides the result:

* Translating `x_mm/y_mm/z_mm` to `width/depth/height` yields 50/50/10, and the fixture's own
  prose then binds the bore → **50/50/10/5**.
* Feeding the raw keys `x_mm/y_mm/z_mm` straight into `plan.dimensions` yields **60/50/6/5**:
  width and height fall to family defaults, and the prose's "50x50mm" reaches the binder as
  tokens `50`,`x`,`50`,`mm`, whose neighbour `depth` claims the *depth* parameter. The user sees
  the confident note "Used your stated depth of 50 mm." on nonsense geometry.

## 6. Safe shapes and silent-default traps

**Safe (binds 5 mm):**

* Plan `dimensions` carries `hole_d` (or `hole_diameter`, `bore`, `diameter`) = 5.
* The prompt passed to `Pipeline.run` says `<5> mm bore|hole|diameter`, with the number
  immediately before the unit and the dimension word within two tokens.
* The fixture prose exactly as written ("central hole diameter of 5mm").

**Silent-default traps (resolves 8 mm, no note, gate still passes):**

* Only a typed `Feature` carries the diameter. This is the headline risk and the reason the
  handoff flagged the path: the IR models the feature, the resolver ignores it.
* Replay without the prompt: saved-design reopen of a non-template part, benchmark harnesses,
  CLI/batch runs, and any caller that passes `prompt=""`. The live-slider path
  (`pipeline.py:791-828`) reuses stored values and never re-binds, so a wrong 8 mm persists
  across every slider drag until a human moves that slider.
* Any phrasing without `<N> mm` adjacency: `Ø5`, `5mm-dia` read as words, "hole of diameter 5",
  "a 5 please", or a number separated from the unit.
* Planner-emitted `hole_d=8` alongside prose asking for 5 mm.
* A dimension key the family does not know (`hole`, `bore_d`, `dia`).
* Out-of-range values (500 mm), which fall to 8 rather than erroring.

**Worse than a default (wrong value, with a note):**

* `"a 50 mm diameter plate with a 5 mm bore"` → hole_d **49**. The word `diameter` is a `hole_d`
  anchor, so the plate's own diameter is consumed as the bore and the later 5 mm is skipped.
  This is the one shape where the binder actively corrupts a correct request.

**Not a trap:** ambiguity between two plate parameters is structurally impossible. The four
parameters' anchor sets are disjoint (`{width}`, `{depth}`, `{height,thickness}`,
`{bore,diameter,hole}`; computed and asserted in `PART 3` of `resolve_plate.py`), so the
tube-style "50 mm diameter" ambiguity test (`test_templates.py:630-634`) has no analogue here.

## 7. Pipeline-level proof

`harness/test_pipeline_plate.py` drives the real `Pipeline.run` with a stub provider (asserts
`openscad_calls == 0`) and a stub renderer that writes a box at the template's declared envelope.
Result: **4 passed** (`README.md` step 4). Asserted:

* fixture prose → `result.template.values == {50, 50, 10, 5}` and `"hole_d = 5;"` in the emitted
  SCAD;
* typed feature only → `hole_d == 8`, `"hole_d = 8;"` in the SCAD;
* plan `hole_d=8` + prose 5 mm → 8;
* empty prompt + fixture plan → 8.

## 8. What the pinned test suite already covers

Ran offline against the same clone:

* `tests/test_templates.py`: **174 passed, 87 skipped** (skips are `real_tool`, OpenSCAD absent).
* `tests/test_ir.py + tests/test_pipeline_templates.py + tests/test_design_store.py`:
  **43 passed, 1 skipped**.

What those tests pin, and what they do not:

| Test | Pins | Gap for this question |
|---|---|---|
| `test_templates.py:602-647` (`_bind` helper, 6 tests) | binder binds an 8 mm cable clip; ignores unanchored box numbers; skips the tube's two-`diameter` ambiguity; respects range; never overrides a plan dimension | Nothing about `pierced_mount_pad`. No plate prompt, no `hole`/`bore` anchor case, no order-of-numbers case. |
| `test_ir.py:15-28` | a plate plan with `features[0].diameter_mm = 5` **parses** | Parsing only. Never resolves a family value from that feature. |
| `test_library_modules.py:346-350` | `pierced_mount_pad` at its defaults emits `hole_d=8` | Confirms the default is intentional geometry; not binding. |
| `test_pipeline_templates.py` | template path makes no model call, aligns the gate bbox, fails closed | All cases are `box`. No plate, no dimension binding assertions. |
| `test_design_store.py:164-187` | import writes **only** `{meta.json, mesh.stl, thumb.png}` | Pins the three-file contract that a native document would have to change. |

So no existing test would fail if `derive_values` started honouring `plan.features`, and none
would fail if the plate silently built an 8 mm bore from a 5 mm request. The behaviour is
unpinned in both directions.

## 9. Caveats

* The inherited clone was a sparse checkout: `packages/engine/config`, `library`, `scripts`,
  `scripts/`, and `docs/` were absent from the working tree. I widened the sparse checkout to
  those paths at the same commit (`harness/git-state.txt`); `git status --porcelain` stays empty.
  The resolver harness itself imports only `kimcad.ir` and `kimcad.templates`, so it does not
  need the config tree; the pipeline-level tests do.
* The fixture is a KimCadCodex plan, not a TinkerQuarry one; every fixture result depends on the
  translation in `translated_fixture_plan()`, which is written out in the scripts rather than
  assumed.
* Resolved values are what the template receives. Actual geometry (cylinder subtraction in
  `library/parts.scad`) was not rendered — OpenSCAD was not installed, per the task constraint.
  The archived KimCadCodex STL measurement in the Phase-0 report is separate evidence about a
  different generator.
