"""Probe the TASK-16 plate-diameter + refusal-message refinements on the working tree.

Run with PYTHONPATH pointing at the tree's packages/engine/src:
    WORKSPACE/tq-venv\\Scripts\\python.exe plate_diameter_probe.py
"""

from __future__ import annotations

from kimcad.errors import TemplateResolutionError
from kimcad.ir import DesignPlan, Feature
from kimcad.templates import bind_prompt_dimensions, default_registry, derive_values


def plate(prompt: str, *, dimensions=None, bbox=None, features=None, object_type="plate"):
    plan = DesignPlan(
        object_type=object_type,
        summary="probe",
        dimensions=dict(dimensions or {}),
        bounding_box_mm=list(bbox) if bbox else None,
        features=features or [],
        printer="bambu_p2s",
        material="pla",
    )
    fam = default_registry().family_for_plan(plan)
    try:
        notes = bind_prompt_dimensions(prompt, fam, plan)
        match = default_registry().match(plan)
        assert match is not None
        bbox_out = tuple(round(v, 3) for v in match.expected_bbox())
        return f"values={ {k: match.values[k] for k in ('width', 'depth', 'height') if k in match.values} } bbox={bbox_out} hole_d={match.values.get('hole_d')} notes={notes}"
    except TemplateResolutionError as exc:
        return f"CLARIFY: {exc}"


CASES = [
    ("no bbox, diameter + bore", "a 50 mm diameter plate with a 5 mm bore", dict(bbox=None)),
    ("bbox 50/50/10, diameter + bore", "a 50 mm diameter plate with a 5 mm bore", dict(bbox=(50, 50, 10))),
    ("square statement", "a 50 mm square plate", dict(bbox=None)),
    ("bare plate size", "a 50 mm plate", dict(bbox=None)),
    ("chain", "a 50 x 50 mm plate, 10 mm thick", dict(bbox=None)),
    ("bore=plate", "a 50 mm bore in a 50 mm plate", dict(bbox=(50, 50, 10))),
    ("bore only, no envelope", "a 50 mm bore", dict(bbox=None)),
    ("plan hole_d 200", "", dict(dimensions={"hole_d": 200}, bbox=(50, 50, 10))),
    ("fixture prose", "create a rectangular plate of size 50x50mm and depth 10mm, with a central hole diameter of 5mm.", dict(bbox=(50, 50, 10))),
    ("typed feature only", "", dict(bbox=(50, 50, 10), features=[Feature(type="hole", description="h", diameter_mm=5)])),
    ("plan key diameter wins", "", dict(dimensions={"diameter": 5}, bbox=(50, 50, 10))),
    ("other family: pot", "a 24 mm diameter succulent pot", dict(object_type="succulent_pot")),
    ("other family: tube", "a 50 mm diameter tube", dict(object_type="tube")),
    ("conflict diameter vs width", "a 50 mm diameter plate, 60 mm width", dict(bbox=None)),
    ("two diameters", "a 50 mm diameter plate with a 60 mm diameter lip", dict(bbox=None)),
    ("out of range diameter", "a 500 mm diameter plate", dict(bbox=None)),
]

for label, prompt, kw in CASES:
    print(f"--- {label}: {prompt!r} {kw}")
    print("   ", plate(prompt, **kw))

# The resolver half alone, for the documented derivation matrix.
for dims, bbox in (
    ({"width": 60.0, "depth": 40.0, "hole_d": 50.0}, (60, 40, 6)),
    ({"hole_d": 50.0}, None),
):
    plan = DesignPlan(object_type="plate", summary="p", dimensions=dims,
                      bounding_box_mm=list(bbox) if bbox else None, printer="bambu_p2s", material="pla")
    fam = default_registry().family("pierced_mount_pad")
    try:
        print("--- derive", dims, bbox, derive_values(fam, plan))
    except TemplateResolutionError as exc:
        print("--- derive", dims, bbox, "CLARIFY:", exc)
