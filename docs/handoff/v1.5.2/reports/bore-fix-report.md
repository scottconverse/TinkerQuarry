# Plate bore binding: defect, fix, and what now resolves differently

Scope: the deterministic template path (`kimcad.templates` + `kimcad.pipeline`).
Branch `fix/plate-bore-and-licence-controls` in `WORKSPACE/tinkerquarry-fix`, pushed to
`scottconverse/TinkerQuarry` as pull request #37, **merged into `main`** as
`94edbf4b50b0a04708a804a1e706eeffb65bf06e` after CI ran green on the head — see §8.8 for how the
required checks were obtained. No OpenSCAD on this host, so no render-level proof; see §6.

Base commit: `c8bea4b1b72a126af8f7564b48158d057da36089` (TinkerQuarry `main`, shallow clone at
`WORKSPACE/tinkerquarry-fix`).

## 1. The defect, in the user's words

`"A rectangular mounting plate, 50 x 50 mm and 10 mm thick, with a 5 mm central hole for an M5
bolt and four 4 mm corner holes."` produced **`hole_d = 49`** — a plate with a 49 mm hole.

Three independent causes, all in the same resolution step:

1. **The binder let the plate's own diameter claim the bore.** In "a 50 mm diameter plate" the
   number is immediately followed by "diameter", which was one of `hole_d`'s prompt anchors, so
   the plate's size was bound to the bore. The binder is token-window based, so the object noun
   after it ("plate") made no difference.
2. **A typed feature was ignored.** When the planner recorded the hole as a `Feature`
   (`type="hole", diameter_mm=5`) and left `dimensions` without a bore key, `derive_values` fell
   straight through to the family default (8 mm). The 5 mm request built at 8 mm.
3. **Nothing refused an impossible fit.** The gap rule clamped `hole_d` to `width - gap`, so a
   requested 50 mm bore in a 50 mm plate silently became 49 mm. A 60 mm bore in that plate
   rendered four disconnected bodies, and the printability report only *warned* about stray
   bodies while the dimension gate compared nothing but the overall envelope.

## 2. What changed

`packages/engine/src/kimcad/errors.py`
- `TemplateResolutionError` — a resolution refusal with an actionable sentence, raised before any
  geometry exists.

`packages/engine/src/kimcad/templates.py`
- `ParamSpec.prompt_anchors` — anchors the PROMPT binder may use for a parameter, separate from
  its `dim_keys` (which describe plan-side keys). `_anchor_words` prefers it when set.
- `pierced_mount_pad.hole_d` now anchors only `("hole", "bore")`, so `diameter` can no longer
  claim the bore from the plate's own size. `hole_d` still accepts the plan keys `hole_d`,
  `hole_diameter`, `bore`, `diameter` — an explicit key or bbox value still wins.
- `_canonical_hole_phrases()` collapses "hole diameter" / "bore diameter" / "diameter hole" /
  "diameter bore" to one token before tokenising, so narrowing the anchor did not lose
  "5 mm hole diameter".
- `derive_values()` precedence, highest first: named `dimensions` key → matching
  `bounding_box_mm` axis → a typed hole/bore feature's `diameter_mm` (only when exactly one
  un-sourced bore parameter exists, so it can never be ambiguous) → family default. It records
  which values the user actually stated (`sourced`).
- `_refuse_impossible_fits()` raises when a **stated** bore is at least as wide as the dimension
  it must fit inside (`value >= coef * large`), instead of letting `_apply_gaps` clamp it into a
  different part. Two deliberate narrowings: only stated values are refused (a default that no
  longer fits a smaller requested envelope still clamps, so "a 24 mm pot" still builds), and only
  bore-like parameters (dim keys naming a hole or bore) are refused (the same gap mechanism
  expresses ordinary wall/inset margins elsewhere). The sentence distinguishes the two cases:
  `coef` 1.0 says the part would be cut apart, a smaller `coef` (a design margin) says how large
  the family allows that dimension to be, because the part is not severed in that case.
- `TemplateFamily.parts` (default 1) — how many separate solids the module is designed to emit.
  `gift_box_lid`, `snap_fit_box`, `hinged_lid_box` and `art_french_cleat_pair` declare `parts=2`;
  they print a base and a lid (or a cleat pair) side by side, so two bodies is correct for them.
- `TemplateFamily.prompt_diameter_params` and `TemplateFamily.prompt_object_nouns` (both empty by
  default) — see §8.2. `pierced_mount_pad` sets `prompt_diameter_params=("width", "depth")` and
  `prompt_object_nouns=("plate", "pad")`; every other family keeps an empty tuple, so its binding
  is unchanged.
- A refusal now quotes the value the caller stated, and labels an envelope dimension the caller
  did not state — see §8.3.

`packages/engine/src/kimcad/pipeline.py`
- A `TemplateResolutionError` from matching is returned as
  `PipelineStatus.clarification_needed` with the resolver's sentence; nothing is rendered and
  the plan is unchanged. (The CLI already prints that message and exits 3.) A refusal from the
  prompt binder itself takes the same path (§8.2).
- After a template render, the mesh's body count is compared with `family.parts`. More bodies
  than the design is made of means the geometry was cut apart, so the result is a
  `render_failed` with the body count instead of a part that passes a bbox-only gate. A
  two-piece family is not affected; a two-piece family that comes out in three pieces still is.

`.github/workflows/ci.yml`
- `workflow_dispatch:` added to the `on:` block, so the workflow that produces `main`'s required
  checks can be run for any ref on demand. No job changed. See §8.8 for why it was needed.

The slider path (`clamp_values`) and `rerender` are untouched: a drag is an explicit edit of a
legal range, and a replay reuses stored values.

## 3. Resolution matrix (run against the fixed tree, verbatim)

Fixture plan: `object_type="mounting plate"`, `bounding_box_mm=[50, 50, 10]`. Prompt = the
sentence in §1.

```
1. fixture prose + fixture bbox
  values={'width': 50.0, 'depth': 50.0, 'height': 10.0, 'hole_d': 5.0}
  notes=['Used your stated hole diameter of 5 mm.']
2. typed feature only (diameter_mm=5)
  values={'width': 60.0, 'depth': 40.0, 'height': 6.0, 'hole_d': 5.0}
  notes=[]
3. 'a 50 mm diameter plate with a 5 mm bore'
  NOW: values={'width': 50.0, 'depth': 50.0, 'height': 6.0, 'hole_d': 5.0}
  NOW: notes=['Used your stated hole diameter of 5 mm.',
              "Used your stated 50 mm diameter as the plate's width and depth."]
  (before §8: values={'width': 60.0, 'depth': 40.0, 'height': 6.0, 'hole_d': 5.0})
4. plan hole_d=8 + prose asking 5
  values={'width': 50.0, 'depth': 50.0, 'height': 10.0, 'hole_d': 8.0}
  notes=[]
5. 'hole diameter of 5 mm'
  values={'width': 60.0, 'depth': 40.0, 'height': 6.0, 'hole_d': 5.0}
  notes=['Used your stated hole diameter of 5 mm.']
6. 'a 5 mm diameter hole'
  values={'width': 60.0, 'depth': 40.0, 'height': 6.0, 'hole_d': 5.0}
  notes=['Used your stated hole diameter of 5 mm.']
7. 'a 50 mm bore in a 50 mm plate'
  NOW: TemplateResolutionError: You said 50 mm for the plate but not which way it runs. Do you
       mean a 50 mm square (width and depth), or 50 mm in one direction only? Say 'a 50 mm
       diameter plate' for a square, or give the width and depth.
  (before §8: The hole diameter of 50 mm cannot fit inside the depth of 40 mm: ...)
8. plate bbox only, empty prompt
  values={'width': 50.0, 'depth': 50.0, 'height': 10.0, 'hole_d': 8.0}
  notes=[]
9. 'a 24 mm diameter succulent pot'
  values={'od': 24.0, 'h': 75.0, 'wall': 3.0, 'facets': 8.0, 'drain_d': 4.0}
  notes=['Used your stated outer diameter of 24 mm.']
10. 'a 4 mm outer tube'
  values={'od': 4.0, 'id': 3.0, 'height': 12.0}
  notes=['Used your stated outer diameter of 4 mm.']
11. replay stored values, empty prompt
  values={'width': 50.0, 'depth': 50.0, 'height': 10.0, 'hole_d': 5.0}
  notes=[]
```

Case 4 is the documented intended outcome for a contradiction: an explicit plan dimension beats
prose, because the plan key is the planner's structured reading and the prose binder only fills
a value the plan left at its default. Case 8 is the documented limit of prompt-derived values: a
replay of the ORIGINAL plan (bbox only, no prompt) has nothing to recover the prose from, so the
family default (8 mm) applies; a replay of the STORED values (case 11) keeps 5 mm, which is how
re-opening a saved design works.

Cases 3 and 7 changed in the follow-up work recorded in §8.4, and are marked `NOW` above. When
the plan carries no bounding box (as in case 7), the plate's stated size is now bound, so the
refusal that used to complain about the family-default depth is replaced by a clarification
about which way the stated 50 mm runs. With the fixture bbox present (as in case 1), case 7's
sentence is unchanged apart from quoting the stated bore.

## 4. Every family/parameter shape that now resolves differently

Method: for all 86 registered families, resolve the defaults, then each parameter at its min, max
and twice its max, plus all-min and all-max, with the same probe against a pristine worktree at
the base commit and against the fixed tree (script kept outside the repo). 40 shapes differed
before the "stated values only" narrowing; 13 of those were legitimate (a default bore that no
longer fits a smaller requested envelope) and now resolve exactly as before. **27 shapes remain
different, and every one is a refusal of a value the caller stated:**

| Family | Stated | Before | After |
|---|---|---|---|
| `bud_vase_sleeve` | `bore_d=160` (max) | bore 58 | refuse: 160 > od 60 |
| `bud_vase_sleeve` | `bore_d=320` (2× max, clamped to 160) | bore 58 | refuse |
| `bud_vase_sleeve` | `bore_depth=168` (max) | depth 118 | refuse: 168 > h 120 |
| `bud_vase_sleeve` | `bore_depth=336` | depth 118 | refuse |
| `bumper_foot` | `hole_d=10` | hole 8 | refuse: hole 10 ≥ counterbore 9 |
| `bumper_foot` | `hole_d=20` | hole 8 | refuse |
| `corner_gusset` | `hole_d=8` | hole 5 | refuse: hole 8 ≥ thickness 6 |
| `corner_gusset` | `hole_d=16` | hole 5 | refuse |
| `heatset_insert_boss` | `pocket_d=12` | pocket 5 | refuse: pocket 12 ≥ boss 12 |
| `heatset_insert_boss` | `pocket_d=24` | pocket 5 | refuse |
| `ornament_cap` | `neck_d=110` | neck 20 | refuse: 110 > cap 22 |
| `ornament_cap` | `neck_d=220` | neck 20 | refuse |
| `pierced_mount_pad` | `hole_d=80` (max) | hole 39 | refuse: 80 > width 60 |
| `pierced_mount_pad` | `hole_d=160` | hole 39 | refuse |
| `propagation_station` | `tube_d=40` (max) | tube 26.67 | refuse: 40 ≥ depth 40 |
| `propagation_station` | `tube_d=80` | tube 26.67 | refuse |
| `propagation_station` | all parameters at max | tube 28.33 | refuse: 40 > family allowance for the 170 mm length |
| `succulent_pot` | `drain_d=40` (max) | drain 32 | refuse: 40 ≥ od/2 |
| `succulent_pot` | `drain_d=80` | drain 32 | refuse |
| `taper_candle_holder` | `bore_depth=110` (max) | depth 38 | refuse: 110 > h 40 |
| `taper_candle_holder` | `bore_depth=220` | depth 38 | refuse |
| `threaded_nut` | `bore_d=130` (max) | bore 17 | refuse: 130 > hex 19 |
| `threaded_nut` | `bore_d=260` | bore 17 | refuse |
| `tube` | `id=160` (max) | id 15 | refuse: 160 > od 16 |
| `tube` | `id=320` | id 15 | refuse |
| `washer` | `id=160` (max) | id 15 | refuse: 160 > od 16 |
| `washer` | `id=320` | id 15 | refuse |

The same probe re-run after the §8 refinements produces **the same 27 shapes, with the same
verdicts and different message bodies only** (§8.6): no shape moved between building and
refusing.

The 13 shapes that a broader guard would have changed and now do not (they clamp as before, and
`test_a_family_default_bore_is_clamped_not_refused` pins two of them): `bumper_foot`
`counterbore_d=min`, `corner_gusset thickness=min`, `heatset_insert_boss boss_d=min`,
`mounting_flange diameter=min`, `ornament_cap cap_d=min`, `propagation_station depth=min` and
`length=min`, `succulent_pot od=min`, `taper_candle_holder h=min`, `threaded_nut hex_af=min`,
`tube od=min`, `bud_vase_sleeve h=min` and `od=min`.

Two further behaviour changes are not parameter resolutions:

* **A stated bore that cannot fit is a clarification, not a build.** Any plan reaching this
  state now returns `clarification_needed` with the resolver's sentence; previously it built the
  clamped near-miss (or, for a bore at the full width, a multi-body mesh reported with a warning).
* **A template render with more bodies than `family.parts` is `render_failed`.** Previously it
  was reported as a part, with a printability *warning* only.

Nothing else changed: family defaults, gap clamping for unstated values, `clamp_values` (sliders),
`rerender`, `expected_bbox`, `emit_scad` and the LLM path are untouched.

## 5. Tests

New in `tests/test_templates.py` (12):
- `test_typed_hole_feature_supplies_the_bore_when_the_plan_has_no_bore_key` — typed 5 → 5.
- `test_fixture_prose_binds_the_bore_when_no_plan_key_supplies_it` — the fixture sentence → 5.
- `test_plate_own_diameter_cannot_claim_the_bore` — "a 50 mm diameter plate" leaves `hole_d`
  at the family default, not 50.
- `test_explicit_plan_bore_key_still_beats_prose` — plan `hole_d=8` + prose 5 → 8.
- `test_typed_feature_does_not_override_an_explicit_plan_key` — plan 8 + typed 5 → 8.
- `test_hole_diameter_phrase_still_binds_after_narrowing` — "hole diameter of 5 mm" → 5.
- `test_empty_prompt_replay_keeps_the_resolved_bore` — stored replay 5, bare replay 8.
- `test_plate_without_a_bore_request_keeps_the_family_default` — default 8, no notes.
- `test_impossible_bore_is_refused_not_clamped` — "50 mm bore in a 50 mm plate" refuses.
- `test_a_family_default_bore_is_clamped_not_refused` — pot/tube with a small stated envelope
  still build (the narrowing in §2).
- `test_multi_piece_families_declare_how_many_solids_they_emit` — pins the four `parts=2`
  families so a new multi-piece family cannot silently start failing as "destroyed".
- `test_a_stated_bore_that_cannot_fit_the_stated_envelope_is_refused` — tube od 10/id 50.

Rewritten: `test_derive_honors_gap_constraint` now expects the refusal for `od=10, id=50`
(both stated) and still expects the clamp for `od=10, id=9.5`.

New in `tests/test_pipeline_templates.py` (9): the fixture sentence resolves and emits `hole_d =
5`; typed feature alone; the plate's diameter cannot steal the bore; explicit plan key beats
prose; empty-prompt replay; an impossible bore is `clarification_needed` with no render
(`state["n"] == 0`) and no model call; a multi-body render is `render_failed`; a two-piece family
is accepted at two bodies; a two-piece family at three bodies is refused.

The 15 tests added by the §8 refinements are listed in §8.5.

### Commands and counts (verbatim)

Baseline: pristine worktree at the base commit, same interpreter, `pytest tests -q`.

```
1672 passed, 311 skipped, 5 warnings in 389.59s (0:06:29)
```

Fixed tree, `pytest tests -q`:

```
1693 passed, 311 skipped, 5 warnings in 318.25s (0:05:18)
```

Neither log contains a `FAILED` line; the delta is exactly the 21 new tests (12 in
`test_templates.py`, 9 in `test_pipeline_templates.py`).

Interpreter note: the venv the task started with disappeared from disk mid-session (the machine
ran out of free space and something cleaned it up). A replacement venv was built from
`requirements.lock` plus `pytest`, `pytest-cov`, `playwright` and `pytest-playwright` at the
versions `pyproject.toml` pins, with the engine installed editable, and the baseline was re-run
with that same interpreter so the two counts are comparable. The rebuilt venv has pydantic
2.13.4 and pytest 9.2.0 (the lost one had pydantic 2.14.4).

The four suites the task names, `pytest tests/test_templates.py tests/test_pipeline_templates.py
tests/test_ir.py tests/test_design_store.py -q`:

```
238 passed, 88 skipped, 1 warning in 7.55s
```

With the licence-control commit applied on top (both commits, `pytest tests -q`, re-run after that
commit's addendum):

```
1725 passed, 311 skipped, 5 warnings in 304.53s (0:05:04)
```

With the §8 refinements on top (three commits, `pytest tests -q`, offline):

```
1740 passed, 311 skipped, 5 warnings in 298.63s (0:04:58)
```

## 6. Not verified here

* **No OpenSCAD, no render.** The guard and the resolver are proven by unit tests with stub
  renderers; they have not been proven against the real 5 mm plate. The gate box
  (`tests` with `tools/` fetched) should run the template render suite once.
* **`parts` is a static audit.** It was set by reading the four modules' SCAD, not by rendering
  every family. A family that emits more than one solid at a parameter combination would now be
  refused as "destroyed"; add `parts=N` if that turns out to exist.
* **The impossible-bore message names the tightest envelope.** As of §8.3 it quotes the value the
  caller stated rather than the clamped one, and appends "(the family default — you did not state
  one)" when that envelope dimension came from the family default. The named dimension is still
  the tightest one that was resolved, which may be a default even when the user stated other
  dimensions.
* **`hole_d` still accepts the plan key `diameter`.** That is intentional (an explicit plan key
  must win), but it means a planner that writes `diameter` for the plate's own size still
  produces the wrong bore. That is a planner-side key choice, not a binder defect, and is not
  changed here.
* **Only `pierced_mount_pad` maps a prose object size.** The other 85 families still ignore a
  stated object diameter and keep their family defaults for that dimension (§8.7).

## 7. Files

- `plate-experiment/bore-fix.patch` — `git format-patch` output for the five commits on
  `fix/plate-bore-and-licence-controls` (`104281b`, `6596636`, `020f344`, `f3e3832`, `e2c9a8b`),
  apply with `git am` (or `git apply -p1`).
- `plate-experiment/bore-fix-report.md` — this report.
- `plate-experiment/licence-controls.patch`, `plate-experiment/licence-controls-report.md` — the
  licence-control commit's patch and report.

## 8. Addendum: the stated plate size, and refusals that quote the user

Two refinements on top of the work above, commit `020f344` on the same branch.

### 8.1 What was still wrong

* **A stated plate size was still ignored.** `"a 50 mm diameter plate with a 5 mm bore"` built the
  bore correctly but kept the family defaults `60 × 40 × 6` for the envelope, and said so in no
  note. The plate was described as 50 mm across and came out 60 mm wide.
* **A refusal could quote a number the user never gave.** `_finalize` clamps every value to the
  parameter's slider range before `_refuse_impossible_fits` sees it, so `bore_d=320` on
  `bud_vase_sleeve` refused with "The bore diameter of **160 mm** cannot fit inside the outer
  diameter of 60 mm" — 320 was what the caller stated; 160 was the clamp. Separately, a refusal
  that fell back to a family default read as if the user had said it.

### 8.2 How a stated plate size binds

`TemplateFamily` gains two fields, both empty by default so no other family's binding changes:

* `prompt_diameter_params: tuple[str, ...]` — the parameters a stated object size sizes.
* `prompt_object_nouns: tuple[str, ...]` — the nouns that make a number an object size rather than
  a feature size.

`pierced_mount_pad` declares `prompt_diameter_params=("width", "depth")` and
`prompt_object_nouns=("plate", "pad")`.

`_bind_stated_object_size()` runs after the per-number anchor pass in `bind_prompt_dimensions`:

* A number whose window carries `diameter` or `square` **and** an object noun is a stated size. One
  value sizes every `prompt_diameter_params` entry the plan has not already supplied (as
  `dimensions[...]`, with the same precedence `derive_values` uses), and appends
  `Used your stated 50 mm diameter as the plate's width and depth.` (`square` is echoed as
  "square"). `"a 50 mm square plate"` gives 50 × 50.
* **Precedence is unchanged**: a plan `dimensions` key or a `bounding_box_mm` axis still wins. When
  the stated size agrees with what the plan already supplies, nothing is written and no note is
  added.
* **Genuinely ambiguous phrasing is refused, not guessed.** A number whose window has an object
  noun but no dimension word, no `x`/`by`, and no matching plan value is a clarification:

  > You said 50 mm for the plate but not which way it runs. Do you mean a 50 mm square (width and
  > depth), or 50 mm in one direction only? Say 'a 50 mm diameter plate' for a square, or give the
  > width and depth.

* Three further refusals, all with actionable sentences: two different stated diameters for the
  same noun; a stated diameter that contradicts a width/depth the plan already supplied; a stated
  diameter outside the parameter's range (`A 500 mm diameter plate is past what this template can
  print (10-170 mm width)`).
* Refusals raised by the binder reach the caller as `clarification_needed`: the
  `bind_prompt_dimensions` call moved inside the `try` that already wrapped
  `self.registry.match(plan)` in `pipeline.py`. Nothing is rendered and the plan is unchanged.

### 8.3 How a refusal reads now

`_refuse_impossible_fits(family, values, sourced, stated)` takes the pre-clamp values and builds:

```
The hole diameter of 50 mm cannot fit inside the depth of 40 mm (the family default — you did not
state one): it would cut the part apart or leave no wall. Ask for a smaller hole diameter, or make
the part larger.
```

* The diameter it quotes is `stated[param]` when the caller stated one, so
  `bud_vase_sleeve bore_d=320` now says **320 mm**, not the clamped 160.
* An envelope dimension that came from the family default is labelled
  `(the family default — you did not state one)`; one the caller supplied is not.

### 8.4 Documented outcomes that changed

Two entries in §3's matrix now resolve differently. Both are consequences of the plate size being
bound, and both are marked `NOW` in §3:

1. **Case 3** — `"a 50 mm diameter plate with a 5 mm bore"` (plan with no bbox) used to resolve
   `60 × 40 × 6` and now resolves **`50 × 50 × 6`**, with the note
   `Used your stated 50 mm diameter as the plate's width and depth.` This is the refinement's
   whole point: the pre-§8 outcome was the defect.
2. **Case 7** — `"a 50 mm bore in a 50 mm plate"` (plan with no bbox) used to refuse with
   "The hole diameter of 50 mm cannot fit inside the depth of 40 mm". It now asks which way the
   50 mm plate runs (the quoted clarification in §8.2), because the plate's size is no longer left
   at the family default. With a bbox supplying the envelope (e.g. 50 × 50 × 10), case 7 still
   refuses on the bore fit, as before.

Cases 1, 2, 4, 5, 6, 8, 9, 10 and 11 of the matrix are byte-identical to §3.

### 8.5 Tests and counts

New in `tests/test_templates.py` (12):
- `test_plate_square_statement_sets_both_extents`
- `test_plate_thickness_alongside_a_bare_size_is_not_ambiguous`
- `test_plate_diameter_sets_a_square_envelope_when_the_plan_has_no_bbox`
- `test_plate_diameter_and_bore_both_bind_without_a_plan_bbox`
- `test_plate_diameter_agreeing_with_a_plan_bbox_stays_silent`
- `test_bare_plate_size_is_a_clarification_not_a_square_guess`
- `test_a_dimension_chain_is_not_a_bare_plate_size`
- `test_two_stated_plate_diameters_are_a_clarification`
- `test_plate_diameter_conflicting_with_a_stated_axis_is_a_clarification`
- `test_plate_diameter_out_of_the_slider_range_is_a_clarification`
- `test_refusal_names_the_stated_bore_not_the_clamped_value`
- `test_refusal_labels_an_unstated_envelope_dimension_as_the_default`

New in `tests/test_pipeline_templates.py` (3):
- `test_plate_stated_diameter_sets_the_envelope_without_a_plan_bbox`
- `test_ambiguous_plate_size_is_a_clarification_and_builds_nothing`
- `test_plate_refusal_names_the_stated_bore_not_the_clamped_value`

15 new tests. Run against the pre-fix tree (`6596636`, same interpreter): **13 failed, 205 passed,
88 skipped** — the two that pass on both sides are guard tests
(`test_plate_diameter_agreeing_with_a_plan_bbox_stays_silent`,
`test_a_dimension_chain_is_not_a_bare_plate_size`), which is what they are for.

Counts on the final tree:

```
pytest tests -q                                   -> 1740 passed, 311 skipped, 5 warnings in 298.63s (0:04:58)
pytest tests/test_templates.py tests/test_pipeline_templates.py -q
                                                  -> 218 passed, 88 skipped, 1 warning in 5.49s
```

1740 is 15 more than the 1725 of the two-commit tree, and 68 more than the base.

The two commits added afterwards (`f3e3832`, `e2c9a8b`) are an empty retrigger and a workflow
trigger; they touch no Python. The whole offline suite was re-run on that final head anyway:
`1740 passed, 311 skipped, 5 warnings in 275.52s (0:04:35)` — the count is unchanged.

### 8.6 Every shape that changed, again

The §4 probe (all 86 families, defaults plus min/max/2× max/all-min/all-max per parameter) was run
against a worktree at `6596636` and against the final tree. **26 shapes differ, and every
difference is in the refusal message only**: the stated value replaces the clamped value where the
two differ (the `over` cases, e.g. `bore_d=over:320` now says 320 rather than 160) and an unstated
envelope gains the `(the family default — you did not state one)` label. **No shape moved between
building and refusing**, and no default resolution changed.

### 8.7 Limits of this refinement

* Only `pierced_mount_pad` declares `prompt_diameter_params` / `prompt_object_nouns`. A "50 mm
  diameter flange" still keeps the flange family's defaults; extending the mapping is a
  family-by-family decision, not a generic one.
* `hole_d` still accepts the plan key `diameter`, so a planner that writes the plate's size into
  that key still wins over the prose. Unchanged from §6.
* A prompt that states both a diameter and a separate bare size (`"a 50 mm diameter plate, 60 mm"`)
  sizes the plate from the diameter and leaves the bare 60 mm unbound rather than guessing which
  axis it means. Only the diameter statement is consumed.

### 8.8 Git, CI and merge state

* Branch `fix/plate-bore-and-licence-controls`, five commits from `c8bea4b`: `104281b`,
  `6596636`, `020f344`, `f3e3832` (empty retrigger) and `e2c9a8b` (`ci: let the CI workflow run on
  demand`).
* **Merged.** Pull request #37 was squash-merged into `main` as
  `94edbf4b50b0a04708a804a1e706eeffb65bf06e`, single parent `c8bea4b`, subject
  `fix(templates): honour the stated bore, refuse impossible fits, and gate licences (#37)` —
  the repository's squash style, with the branch's five subjects in the body.
* **Why the first attempt was blocked.** Pushing `020f344` produced no workflow run at all:
  `actions/runs?head_sha=020f344…` returned `total_count: 0`, the commit had 0 check suites, and
  `gh pr checks 37` reported nothing, while `main` requires the contexts "Frontend and web",
  "Engine smoke" and "Release-gate wiring". The squash merge was refused with "Pull request
  scottconverse/TinkerQuarry#37 is not mergeable: the base branch policy prohibits the merge."
  Actions was enabled (`enabled: true`, `allowed_actions: all`), `ci.yml` was `active`, and the
  workflow triggers only on `pull_request` and on `push` to `main`, so only the pull request's own
  `synchronize` event can start it.
* **What produced the checks**, in the order tried:
  1. Empty commit `f3e3832` (`ci: retrigger required checks on the refinement head`) pushed to the
     branch: a fresh head and a fresh `synchronize` event, and **still no run**
     (`total_count: 0` for its SHA).
  2. `workflow_dispatch:` added to the `on:` block of `.github/workflows/ci.yml` (`e2c9a8b`),
     pushed, then `gh workflow run CI --ref fix/plate-bore-and-licence-controls`. **This
     produced a run** — `46926803303`, `workflow_dispatch`, head `e2c9a8b`, every job running
     because a dispatch counts as code. Its four check runs attached to the head SHA:
     `Detect code changes`, `Release-gate wiring`, `Frontend and web`, `Engine smoke`. The
     `synchronize` run for the same push (`46927371830`) appeared shortly afterwards as well.
     Both concluded **success**, so all three required contexts were green on `e2c9a8b`.
* The `workflow_dispatch` addition is a repository improvement, not a one-off: it makes the
  workflow that produces `main`'s required checks runnable on demand for any ref.
  `scripts/check_release_gate_wiring.py` passes on the edited workflow (exit 0:
  "release-gate wiring OK: 16 test:release lanes, 5 covered in CI, 11 release-only; release-gate.yml
  runs automatically; sign-installer.yml is gated on a release-gate run at the tag's exact commit").
* Nothing bypassed protection: no `--admin`, no change to the protection rule, no force-push of
  this branch, no history rewrite.
* Pull request #38 (`feat/solidcraft-adapter-prototype`, draft) was retargeted from this branch to
  `main` and rebased onto `94edbf4`, so only its own commit remains (`33a6665` → `0a4718d`;
  `git range-diff` reports the patch identical). It was force-pushed with `--force-with-lease`
  pinned to the previous tip, is still a **draft**, shows `MERGEABLE`, and was not merged.
