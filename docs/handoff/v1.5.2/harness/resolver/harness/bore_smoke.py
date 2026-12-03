"""Resolution matrix for the bore binding fix: printed verbatim in bore-fix-report.md.

Run from the fix clone's packages/engine with PYTHONPATH=src.
"""
from __future__ import annotations

from kimcad.ir import DesignPlan, Feature
from kimcad.templates import bind_prompt_dimensions, default_registry, derive_values

PROMPT = (
    "A rectangular mounting plate, 50 x 50 mm and 10 mm thick, with a 5 mm central hole "
    "for an M5 bolt and four 4 mm corner holes."
)


def plan(object_type="mounting plate", dims=None, bbox=None, features=()):
    return DesignPlan(
        object_type=object_type,
        summary="s",
        dimensions=dims or {},
        bounding_box_mm=bbox,
        features=list(features),
        printer="bambu_p2s",
        material="pla",
    )


def resolve(label, prompt, p):
    reg = default_registry()
    fam = reg.family_for_plan(p)
    assert fam is not None, label
    try:
        notes = bind_prompt_dimensions(prompt, fam, p) if prompt else []
        values = derive_values(fam, p)
        shown = {k: round(v, 2) for k, v in values.items()}
        print(f"{label}\n  values={shown}\n  notes={notes}")
    except Exception as e:  # noqa: BLE001 - the refusal text is the finding
        print(f"{label}\n  {type(e).__name__}: {e}")


BBOX = [50.0, 50.0, 10.0]

resolve("1. fixture prose + fixture bbox", PROMPT, plan(dims={}, bbox=BBOX))
resolve(
    "2. typed feature only (diameter_mm=5)",
    "",
    plan(features=[Feature(type="hole", description="central hole", diameter_mm=5.0, count=1)]),
)
resolve(
    "3. 'a 50 mm diameter plate with a 5 mm bore'",
    "a 50 mm diameter plate with a 5 mm bore",
    plan(),
)
resolve("4. plan hole_d=8 + prose asking 5", PROMPT, plan(dims={"hole_d": 8.0}, bbox=BBOX))
resolve("5. 'hole diameter of 5 mm'", "a plate with a hole diameter of 5 mm", plan())
resolve("6. 'a 5 mm diameter hole'", "a plate with a 5 mm diameter hole", plan())
resolve("7. 'a 50 mm bore in a 50 mm plate'", "a 50 mm bore in a 50 mm plate", plan())
resolve("8. plate bbox only, empty prompt", "", plan(bbox=BBOX))
resolve("9. 'a 24 mm diameter succulent pot'", "a 24 mm diameter succulent pot", plan("succulent pot"))
resolve("10. 'a 4 mm outer tube'", "a 4 mm outer tube", plan("tube"))
resolve(
    "11. replay stored values, empty prompt",
    "",
    plan(dims={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 5.0}),
)
