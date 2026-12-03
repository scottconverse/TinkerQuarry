"""Offline plate-family resolution harness for TinkerQuarry at c8bea4b1.

No model calls, no OpenSCAD, no network. Imports the pinned engine's own
kimcad.ir and kimcad.templates modules and exercises exactly the order of
operations that Pipeline.run() performs between the plan and the geometry build
(packages/engine/src/kimcad/pipeline.py, lines ~530-554).

Run:  python resolve_plate.py [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import sys
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ["TQ_RESOLVER_REPO"])
SRC = REPO / "packages" / "engine" / "src"
sys.path.insert(0, str(SRC))

from kimcad.ir import (  # noqa: E402
    DesignPlan,
    Feature,
    FeatureType,
    normalize_plan_dict,
    parse_design_plan,
)
from kimcad.templates import (  # noqa: E402
    bind_prompt_dimensions,
    default_registry,
)

FIXTURE = json.loads(
    (HERE.parent / "fixtures" / "sample-design-plan-plate.json").read_text(encoding="utf-8")
)
REG = default_registry()


def resolve(prompt: str, plan: DesignPlan) -> dict:
    """Replicate Pipeline.run()'s plan -> template resolution, in order.

    pipeline.py:530  _fam = self.registry.family_for_plan(plan)
    pipeline.py:532  bind_prompt_dimensions(prompt, _fam, plan)   # BEFORE the match
    pipeline.py:535  match = self.registry.match(plan)            # derive_values here
    pipeline.py:546  plan = plan.model_copy(update={bbox, dimensions merged})
    """
    fam = REG.family_for_plan(plan)
    notes = bind_prompt_dimensions(prompt, fam, plan) if fam is not None else []
    match = REG.match(plan)
    values = dict(match.values) if match is not None else {}
    merged_dims = {**plan.dimensions, **values}
    return {
        "family": fam.name if fam else None,
        "derived_values": values,
        "bind_notes": notes,
        "plan_dimensions_after_bind": dict(plan.dimensions),
        "pipeline_merged_dimensions": merged_dims,
        "expected_bbox_mm": list(match.expected_bbox()) if match else None,
        "hole_d": values.get("hole_d"),
        "emitted_scad": match.scad() if match else None,
    }


def derive_only(plan: DesignPlan) -> dict:
    """derive_values alone (what registry.match returns, no prompt binding)."""
    from kimcad.templates import derive_values

    fam = REG.family_for_plan(plan)
    values = derive_values(fam, plan) if fam else {}
    return {"family": fam.name if fam else None, "derived_values": values,
            "hole_d": values.get("hole_d")}


def plan(**kw) -> DesignPlan:
    base = {"object_type": "plate", "summary": "plate"}
    base.update(kw)
    return DesignPlan(**base)


# The documented KimCadCodex -> TinkerQuarry plan translation. KimCadCodex uses
# x_mm/y_mm/z_mm + features[].kind + user_intent; TinkerQuarry wants
# width/depth/height + features[].type + summary. Nothing in the pinned source
# performs this mapping; it is written out here so the harness is explicit.
def translated_fixture_plan() -> DesignPlan:
    d = FIXTURE["dimensions"]
    return DesignPlan(
        object_type=FIXTURE["object_type"],
        summary=FIXTURE["user_intent"],
        dimensions={"width": d["x_mm"], "depth": d["y_mm"], "height": d["z_mm"]},
        features=[Feature(type=FeatureType.hole, description=FIXTURE["features"][0]["description"])],
        assumptions=list(FIXTURE.get("assumptions", [])),
    )


CASES: list[tuple[str, str, DesignPlan]] = []

# --- Fixture family ---------------------------------------------------------------
CASES.append((
    "fixture: translated plan + fixture prose as the prompt",
    FIXTURE["user_intent"],
    translated_fixture_plan(),
))
CASES.append((
    "fixture: translated plan, prompt carries no bore number",
    "make me the plate from the design plan",
    translated_fixture_plan(),
))
CASES.append((
    "fixture: typed feature only (diameter_mm=5), bbox 50/50/10, empty dimensions",
    "a plate",
    plan(dimensions={}, bounding_box_mm=[50.0, 50.0, 10.0],
         features=[Feature(type=FeatureType.hole, description="central hole diameter of 5mm",
                           diameter_mm=5.0)]),
))
CASES.append((
    "fixture: raw KimCadCodex dimension keys (x_mm/y_mm/z_mm) fed through unchanged",
    FIXTURE["user_intent"],
    plan(dimensions={k: float(v) for k, v in FIXTURE["dimensions"].items()},
         features=[Feature(type=FeatureType.hole, description="central hole diameter of 5mm")]),
))

# --- Prompt-binding shapes --------------------------------------------------------
for phrase, prompt in [
    ("anchored: '5 mm bore'", "a 50 x 50 x 10 mm plate with a 5 mm bore"),
    ("anchored: '5 mm hole'", "a 50 x 50 x 10 mm plate with a 5 mm hole"),
    ("anchored: '5 mm diameter'", "a 50 x 50 x 10 mm plate with a 5 mm diameter hole"),
    ("anchored: '5mm' glued to unit", "create a rectangular plate of size 50x50mm and depth 10mm, with a central hole diameter of 5mm."),
    ("unanchored: '5 mm' with no dimension word", "a 50 x 50 x 10 mm plate, 5 mm please"),
    ("unanchored: 'of 5' (number not followed by mm)", "a plate with a central hole of diameter 5"),
    ("unanchored: 'Ø5' (no mm token)", "a 50 x 50 x 10 mm plate with a \u00d85 hole"),
    ("out of range: '500 mm bore'", "a 50 x 50 x 10 mm plate with a 500 mm bore"),
    ("order trap: plate diameter stated first", "a 50 mm diameter plate with a 5 mm bore"),
    ("two bore-ish words, one number (still a unique claimant)", "a 50 x 50 x 10 mm plate with a hole and a bore, 5 mm"),
]:
    # Dimensions deliberately supplied by the plan (as a planner would); the prompt
    # number is the only source for hole_d.
    CASES.append((phrase, prompt, plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0})))

# --- Plan dimension-key shapes (no prompt help) -----------------------------------
for key in ["hole_d", "hole", "bore", "diameter", "hole_diameter"]:
    CASES.append((
        f"plan dimension key '{key}' = 5",
        "a plate",
        plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, key: 5.0}),
    ))

CASES.append((
    "plan bbox only (50/50/10), no dimensions, no features",
    "a plate",
    plan(dimensions={}, bounding_box_mm=[50.0, 50.0, 10.0]),
))
CASES.append((
    "planner already wrote hole_d=8 while the prose says '5 mm bore'",
    "a 50 x 50 x 10 mm plate with a 5 mm bore",
    plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 8.0}),
))
CASES.append((
    "empty prompt (plan replay / no prompt text available)",
    "",
    translated_fixture_plan(),
))
CASES.append((
    "conflicting evidence: feature diameter_mm=20, plan hole_d=5",
    "a plate",
    plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 5.0},
         features=[Feature(type=FeatureType.hole, description="20 mm bore", diameter_mm=20.0)]),
))
CASES.append((
    "plan hole_d=200 (out of range, clamped)",
    "a plate",
    plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 200.0}),
))
CASES.append((
    "plan with nothing but object_type 'plate'",
    "a plate",
    plan(),
))
CASES.append((
    "object_type 'mounting plate' alias",
    "a 50 x 50 x 10 mm mounting plate with a 5 mm bore",
    plan(object_type="mounting plate", dimensions={"width": 50.0, "depth": 50.0, "height": 10.0}),
))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(HERE / "results.json"))
    args = ap.parse_args()

    report: dict = {
        "repo": str(REPO),
        "source_root": str(SRC),
        "fixture_sha256_source": "fixtures/sample-design-plan-plate.json",
        "fixture_raw": FIXTURE,
        "fixture_tinkerquarry_parse": None,
        "cases": [],
    }

    print("=" * 100)
    print("PART 0 — does the KimCadCodex fixture validate as a TinkerQuarry DesignPlan?")
    print("=" * 100)
    parse_attempt = {}
    try:
        parse_design_plan(FIXTURE)
        parse_attempt = {"ok": True, "errors": []}
    except Exception as e:  # pydantic ValidationError
        parse_attempt = {"ok": False, "errors": [
            {"loc": list(err.get("loc", ())), "msg": err.get("msg"), "type": err.get("type")}
            for err in e.errors()
        ]}
    norm = normalize_plan_dict(FIXTURE)
    norm_attempt = {}
    try:
        parse_design_plan(norm)
        norm_attempt = {"ok": True, "errors": []}
    except Exception as e:
        norm_attempt = {"ok": False, "errors": [
            {"loc": list(err.get("loc", ())), "msg": err.get("msg"), "type": err.get("type")}
            for err in e.errors()
        ]}
    report["fixture_tinkerquarry_parse"] = {"raw": parse_attempt, "after_normalize": norm_attempt}
    print(json.dumps(report["fixture_tinkerquarry_parse"], indent=2))
    print()

    print("=" * 100)
    print("PART 1 — input shape -> resolved values (pipeline order of operations)")
    print("=" * 100)
    header = f"{'hole_d':>6}  {'width':>5} {'depth':>5} {'height':>6}  {'bind notes'}"
    print(header)
    print("-" * 100)
    for label, prompt, p in CASES:
        res = resolve(prompt, p)
        row = {
            "label": label,
            "prompt": prompt,
            "plan_object_type": p.object_type,
            "plan_dimensions": dict(p.dimensions),
            "plan_bbox": p.bounding_box_mm,
            "plan_features": [f.model_dump(mode="json") for f in p.features],
            "result": res,
        }
        report["cases"].append(row)
        v = res["derived_values"]
        print(f"{label}")
        print(f"  prompt={prompt!r}")
        print(f"  hole_d={v.get('hole_d')!r} width={v.get('width')!r} "
              f"depth={v.get('depth')!r} height={v.get('height')!r} "
              f"bbox={res['expected_bbox_mm']} notes={res['bind_notes']}")
    print()

    print("=" * 100)
    print("PART 2 — derive_values only (typed-feature cases, no prompt binding)")
    print("=" * 100)
    feature_cases = [
        ("typed feature diameter_mm=5, empty dims, bbox 50/50/10",
         plan(dimensions={}, bounding_box_mm=[50.0, 50.0, 10.0],
              features=[Feature(type=FeatureType.hole, description="5 mm bore", diameter_mm=5.0)])),
        ("typed feature diameter_mm=5, empty dims, no bbox",
         plan(dimensions={},
              features=[Feature(type=FeatureType.hole, description="5 mm bore", diameter_mm=5.0)])),
        ("typed feature diameter_mm=5 AND named dim hole_d=5",
         plan(dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 5.0},
              features=[Feature(type=FeatureType.hole, description="5 mm bore", diameter_mm=5.0)])),
    ]
    for label, p in feature_cases:
        d = derive_only(p)
        print(f"{label}: {d}")
        report["cases"].append({
            "label": "derive_only: " + label,
            "plan_dimensions": dict(p.dimensions),
            "plan_bbox": p.bounding_box_mm,
            "plan_features": [f.model_dump(mode="json") for f in p.features],
            "result": {"derived_values": d["derived_values"], "hole_d": d["hole_d"],
                       "family": d["family"], "bind_notes": []},
        })
    print()

    print("=" * 100)
    print("PART 3 — the pierced_mount_pad declaration as the source actually states it")
    print("=" * 100)
    fam = REG.family("pierced_mount_pad")
    from kimcad.templates import _anchor_words

    spec = {
        "family": fam.name,
        "object_types": list(fam.object_types),
        "params": [
            {
                "name": p.name,
                "default": p.default,
                "min": p.min,
                "max": p.max,
                "step": p.step,
                "dim_keys": list(p.dim_keys),
                "bbox_axis": p.bbox_axis,
                "prompt_anchor_words": sorted(_anchor_words(p)),
            }
            for p in fam.params
        ],
        "gaps": [list(g) for g in fam.gaps],
        "tier": fam.tier,
    }
    report["family_spec"] = spec
    print(json.dumps(spec, indent=2))
    # Ambiguity is only possible when two params share an anchor word. Report the
    # pairwise intersections so the "no ambiguity inside this family" claim is checkable.
    words = {p.name: _anchor_words(p) for p in fam.params}
    overlaps = {
        f"{a}&{b}": sorted(words[a] & words[b])
        for i, a in enumerate(words)
        for b in list(words)[i + 1:]
        if words[a] & words[b]
    }
    report["anchor_overlaps"] = overlaps
    print(f"anchor-word overlaps between params: {overlaps or '{} (none)'}")
    print()

    Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
