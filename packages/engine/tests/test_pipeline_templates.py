"""Stage 5 Slice 2 — the tiered engine wired into the pipeline.

A template-covered object_type builds deterministically (no model call, single-shot, gate
against the template's declared envelope); everything else falls back to LLM codegen. The
load-bearing assertion throughout is ``provider.openscad_calls == 0`` on the template path:
that is what proves a slider re-render will never round-trip the model.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import trimesh

from kimcad.config import Config
from kimcad.ir import DesignPlan, Feature
from kimcad.openscad_runner import RenderResult, SanitizeResult
from kimcad.pipeline import Pipeline, PipelineStatus
from kimcad.templates import TemplateRegistry, default_registry

from conftest import BAMBU, PLA, FakeProvider
from conftest import box_renderer as _box_renderer


def _plan(object_type: str, *, dimensions=None, bbox=None) -> DesignPlan:
    return DesignPlan(
        object_type=object_type,
        summary="t",
        dimensions=dimensions or {},
        bounding_box_mm=bbox,
        printer="bambu_p2s",
        material="pla",
    )


def _pipeline(provider, renderer, **kw) -> Pipeline:
    return Pipeline(Config.load(), BAMBU, PLA, provider, renderer=renderer, **kw)


def test_template_object_type_builds_without_calling_the_model(tmp_path):
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40, "wall": 2})
    match = default_registry().match(plan)
    assert match is not None and match.family.name == "snap_box"

    # Stub renderer returns the template's declared envelope so the gate passes.
    renderer, _ = _box_renderer(match.expected_bbox())
    provider = FakeProvider(plan)
    result = _pipeline(provider, renderer).run("a box", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0, "the deterministic path must NOT call the model"
    assert result.render_attempts == 1
    assert result.template is not None and result.template.family.name == "snap_box"
    # The emitted SCAD is the deterministic template emit, not model output.
    assert result.scad == match.scad()
    assert "use <library/containers.scad>;" in result.scad


def test_template_aligns_gate_target_to_declared_envelope(tmp_path):
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40})
    match = default_registry().match(plan)
    renderer, _ = _box_renderer(match.expected_bbox())
    result = _pipeline(FakeProvider(plan), renderer).run("a box", tmp_path)

    assert result.status is PipelineStatus.completed
    assert result.report.gate_status == "pass"
    # The plan's target bbox is the template's analytic envelope (not the model's guess).
    assert result.plan.bounding_box_mm == list(match.expected_bbox())
    assert result.report.target_bbox_mm == list(match.expected_bbox())


def test_non_template_object_type_falls_back_to_llm(tmp_path):
    plan = _plan("articulated dragon", bbox=[20, 20, 20])
    provider = FakeProvider(plan)  # default SCAD renders a 20mm box via the stub
    renderer, _ = _box_renderer((20, 20, 20))
    result = _pipeline(provider, renderer).run("a dragon", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls >= 1, "no template -> the model writes the OpenSCAD"
    assert result.template is None


def test_empty_registry_disables_the_engine(tmp_path):
    # An empty registry forces the LLM path even for a normally-template-covered type.
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40}, bbox=[80, 60, 40])
    provider = FakeProvider(plan)
    renderer, _ = _box_renderer((80, 60, 40))
    result = _pipeline(provider, renderer, registry=TemplateRegistry(())).run("a box", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls >= 1
    assert result.template is None


def test_template_gate_failure_is_single_shot_no_retry_no_llm(tmp_path):
    # The template renders the WRONG size (stub) -> dim mismatch FAIL. The deterministic
    # path must not retry and must not fall back to the model: a too-wrong part fails
    # closed, to be fixed by adjusting a parameter, not by regenerating geometry.
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40})
    provider = FakeProvider(plan)
    renderer, state = _box_renderer((20, 20, 20))  # not the declared (80,60,40) envelope
    result = _pipeline(provider, renderer).run("a box", tmp_path)

    assert result.status is PipelineStatus.gate_failed
    assert state["n"] == 1, "rendered exactly once — no retry loop on a deterministic part"
    assert provider.openscad_calls == 0, "must not fall back to the model on a gate failure"
    assert result.template is not None
    assert result.report is not None  # report still produced for the user


def test_rerender_gate_reflects_current_parameter_values(tmp_path):
    # RENDER-002: the re-render gate must check the CURRENT slider values, not the original
    # design's. The stub renderer is fine here — the wall gate reads plan.dimensions, so this
    # proves the plan carries the new wall (0.8), not the stale 2.0.
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40, "wall": 2.0})
    pipe = _pipeline(FakeProvider(plan), _box_renderer((80, 60, 40))[0])
    design = pipe.run("a box", tmp_path)
    wall0 = [f for f in design.gate.findings if f.code.startswith("wall.")]
    assert wall0 and "2.0" in wall0[0].message  # original wall reported

    r = pipe.rerender(design.plan, "snap_box",
                      {"width": 80, "depth": 60, "height": 40, "wall": 0.8}, tmp_path)
    assert r.plan.dimensions["wall"] == 0.8
    wall1 = [f for f in r.gate.findings if f.code.startswith("wall.")]
    assert wall1, "the re-render gate should still produce a wall finding"
    assert "0.8" in wall1[0].message, "gate must reflect the current wall, not the stale 2.0"
    assert "2.0" not in wall1[0].message


def test_proceed_anyway_slices_a_gate_failed_template_part(tmp_path):
    # The explicit override behaves identically on the template path: a gate-FAILED template
    # part DOES slice with proceed_anyway, confirming proceed_anyway is the one override
    # regardless of which engine built the geometry (companion to the fail-closed test).
    sliced = {"n": 0}

    def counting_slicer(mesh_path, out_dir, basename):
        sliced["n"] += 1
        return "sliced"

    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40})
    provider = FakeProvider(plan)
    renderer, _ = _box_renderer((20, 20, 20))  # wrong size -> gate FAIL
    result = _pipeline(provider, renderer, slicer=counting_slicer).run(
        "a box", tmp_path, proceed_anyway=True, confirm_print=True
    )

    assert result.status is PipelineStatus.completed  # override accepted
    assert sliced["n"] == 1
    assert provider.openscad_calls == 0  # still the deterministic path


def test_template_render_failure_surfaces_without_llm_fallback(tmp_path):
    plan = _plan("box", dimensions={"width": 80, "depth": 60, "height": 40})
    provider = FakeProvider(plan)
    renderer, state = _box_renderer((80, 60, 40), fail_times=99)  # always fails
    result = _pipeline(provider, renderer, max_render_retries=2).run("a box", tmp_path)

    assert result.status is PipelineStatus.render_failed
    assert state["n"] == 1, "deterministic path renders once, no retry budget burned"
    assert provider.openscad_calls == 0, "a template render failure is a defect, not an LLM fallback"
    assert result.error is not None


def _binary_present() -> bool:
    try:
        return Config.load().binary_path("openscad").exists()
    except Exception:
        return False


@pytest.mark.real_tool
@pytest.mark.skipif(not _binary_present(), reason="OpenSCAD binary not fetched")
def test_template_path_end_to_end_with_real_openscad(tmp_path):
    """The full deterministic path against the real OpenSCAD binary: a 'box' request builds
    via the template (no model call) into a real watertight mesh at the declared envelope,
    passes the gate, and exports — proving the engine produces a sliceable part on its own."""
    plan = _plan("box", dimensions={"width": 90, "depth": 70, "height": 45, "wall": 2})
    match = default_registry().match(plan)
    provider = FakeProvider(plan)
    # Default renderer = real OpenSCAD (no renderer override).
    result = Pipeline(Config.load(), BAMBU, PLA, provider).run("a 90mm box", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0
    assert result.report.gate_status == "pass"
    assert result.scad == match.scad()
    assert result.mesh_path is not None and result.mesh_path.exists()
    # Real rendered envelope matches the template's declaration to mesh-float noise.
    expected = match.expected_bbox()
    for axis, got, exp in zip("XYZ", result.report.actual_bbox_mm, expected):
        assert abs(got - exp) <= 0.05, f"{axis}: got {got:.3f}, expected {exp:.3f}"


# --- BORE-FIX: the plate bore through the real Pipeline.run ------------------------------------

# The exact prose of the KimCadCodex plate fixture.
FIXTURE_PROMPT = (
    "create a rectangular plate of size 50x50mm and depth 10mm, "
    "with a central hole diameter of 5mm."
)
PLATE_BBOX = (50.0, 50.0, 10.0)


def _plate_plan(*, dimensions=None, features=None, bbox=PLATE_BBOX) -> DesignPlan:
    return DesignPlan(
        object_type="plate",
        summary="a rectangular plate",
        dimensions=dimensions or {},
        bounding_box_mm=list(bbox) if bbox is not None else None,
        features=features or [],
        printer="bambu_p2s",
        material="pla",
    )


def _plate_pipeline(plan, extents=PLATE_BBOX):
    renderer, state = _box_renderer(extents)
    provider = FakeProvider(plan)
    return _pipeline(provider, renderer), provider, state


def test_plate_prompt_bore_resolves_five_and_emits_it(tmp_path):
    pipe, provider, _ = _plate_pipeline(_plate_plan())
    result = pipe.run(FIXTURE_PROMPT, tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0, "deterministic plate build must not call the model"
    assert result.template is not None
    assert result.template.values["hole_d"] == 5.0
    assert "hole_d = 5;" in result.scad


def test_plate_typed_hole_feature_resolves_five_without_prompt_prose(tmp_path):
    plan = _plate_plan(features=[Feature(type="hole", description="central hole", diameter_mm=5)])
    pipe, provider, _ = _plate_pipeline(plan)
    result = pipe.run("", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0
    assert result.template is not None and result.template.values["hole_d"] == 5.0
    assert "hole_d = 5;" in result.scad


def test_plate_own_diameter_does_not_steal_the_bore(tmp_path):
    pipe, _, _ = _plate_pipeline(_plate_plan())
    result = pipe.run("a 50 mm diameter plate with a 5 mm bore", tmp_path)

    assert result.status is PipelineStatus.completed
    assert result.template is not None
    assert result.template.values["hole_d"] == 5.0, "must not resolve the plate's 50 mm as the bore"
    assert "hole_d = 5;" in result.scad


def test_plate_explicit_plan_bore_key_beats_prose(tmp_path):
    # Documented intended outcome: the planner's explicit dimension wins; the prose is a guess.
    pipe, _, _ = _plate_pipeline(_plate_plan(dimensions={"hole_d": 8}))
    result = pipe.run("a 5 mm bore", tmp_path)

    assert result.status is PipelineStatus.completed
    assert result.template is not None and result.template.values["hole_d"] == 8.0
    assert "hole_d = 8;" in result.scad


def test_plate_empty_prompt_replay_keeps_the_stored_bore(tmp_path):
    # Reopen replays the stored parameter values with no prompt (pipeline.rerender's contract).
    pipe, _, _ = _plate_pipeline(_plate_plan())
    first = pipe.run(FIXTURE_PROMPT, tmp_path)
    assert first.template is not None

    replay = pipe.rerender(first.plan, "pierced_mount_pad", dict(first.template.values), tmp_path)
    assert replay.status is PipelineStatus.completed
    assert replay.template is not None and replay.template.values["hole_d"] == 5.0

    # A fresh run of the original plan with NO prompt has nothing to recover the prose from, so
    # the family default applies. This is the documented limit of prompt-derived values. (A FRESH
    # plan object: run() binds prompt values into plan.dimensions in place, so reusing the first
    # plan would replay its bound hole_d and hide the default.)
    fresh, _, _ = _plate_pipeline(_plate_plan())
    bare = fresh.run("", tmp_path)
    assert bare.template is not None and bare.template.values["hole_d"] == 8.0


def test_plate_impossible_bore_is_a_clarification_and_builds_nothing(tmp_path):
    pipe, provider, state = _plate_pipeline(_plate_plan())
    result = pipe.run("a 60 mm bore in a 50 mm plate", tmp_path)

    assert result.status is PipelineStatus.clarification_needed
    assert result.clarification and "cannot fit inside" in result.clarification
    assert state["n"] == 0, "no geometry may be built for a refused request"
    assert provider.openscad_calls == 0
    assert result.template is None


def test_plate_stated_diameter_sets_the_envelope_without_a_plan_bbox(tmp_path):
    # The planner gave no bounding box and stated only the thickness, so the prompt's "50 mm
    # diameter plate" is the only planar size statement. It must set the plate's extents (a 50 mm
    # square) instead of leaving the 60 x 40 family default, and the 5 mm bore must still land.
    plan = _plate_plan(bbox=None, dimensions={"height": 6})
    pipe, provider, state = _plate_pipeline(plan, extents=(50.0, 50.0, 6.0))
    result = pipe.run("a 50 mm diameter plate with a 5 mm bore", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0
    assert result.template is not None
    assert (result.template.values["width"], result.template.values["depth"]) == (50.0, 50.0)
    assert result.template.values["hole_d"] == 5.0
    assert result.report.gate_status == "pass"
    assert result.report.target_bbox_mm == [50.0, 50.0, 6.0]
    assert "width = 50;" in result.scad and "hole_d = 5;" in result.scad


def test_ambiguous_plate_size_is_a_clarification_and_builds_nothing(tmp_path):
    # "a 50 mm plate" does not say which way the 50 mm runs; ask instead of building a guess.
    plan = _plate_plan(bbox=None, dimensions={"height": 6})
    pipe, provider, state = _plate_pipeline(plan, extents=(50.0, 50.0, 6.0))
    result = pipe.run("a 50 mm plate", tmp_path)

    assert result.status is PipelineStatus.clarification_needed
    assert result.clarification and "square" in result.clarification
    assert state["n"] == 0, "no geometry may be built for an ambiguous request"
    assert provider.openscad_calls == 0
    assert result.template is None


def test_plate_refusal_names_the_stated_bore_not_the_clamped_value(tmp_path):
    # The plan's 200 mm bore is clamped to the 80 mm slider max; the refusal must still quote the
    # 200 mm that was asked for.
    pipe, _, state = _plate_pipeline(_plate_plan(dimensions={"hole_d": 200}))
    result = pipe.run("", tmp_path)

    assert result.status is PipelineStatus.clarification_needed
    assert result.clarification and "200 mm" in result.clarification
    assert "80 mm" not in result.clarification
    assert state["n"] == 0


def _shattered_renderer():
    """A stub renderer that writes TWO disjoint boxes, the shape a destroyed plate takes."""
    state = {"n": 0}

    def render(scad, out_dir: Path, basename: str) -> RenderResult:
        state["n"] += 1
        piece = trimesh.creation.box(extents=(20, 50, 10))
        other = piece.copy()
        other.apply_translation([30, 0, 0])
        path = out_dir / f"{basename}.stl"
        trimesh.util.concatenate([piece, other]).export(str(path))
        return RenderResult(
            output_path=path,
            output_format="stl",
            stdout="",
            stderr="",
            duration_s=0.01,
            sanitize=SanitizeResult(code=scad, removed=[]),
        )

    return render, state


def test_multi_body_result_is_refused_not_reported_as_a_part(tmp_path):
    # Guard: a deterministic family builds ONE solid. Two bodies means the geometry was cut
    # apart; that must fail closed rather than pass a gate that only compares the envelope.
    renderer, state = _shattered_renderer()
    result = _pipeline(FakeProvider(_plate_plan()), renderer).run("a plate", tmp_path)

    assert result.status is PipelineStatus.render_failed
    assert state["n"] == 1, "rendered once; no retry and no model fallback"
    assert result.error and "disconnected bodies" in result.error
    assert result.mesh_path is None


def _pieces_renderer(extents, pieces: int):
    """A stub renderer that writes ``pieces`` disjoint, individually-watertight boxes whose
    COMBINED bbox is ``extents`` — the shape of a two-part family (a box and its lid side by
    side), or of a part that has come apart, depending on what the family declares. A 0.2 mm
    slit keeps them separate; touching faces would make the mesh non-manifold and fail the gate
    for an unrelated reason."""

    def render(scad, out_dir: Path, basename: str) -> RenderResult:
        ex, ey, ez = extents
        slit = 0.2
        piece_w = (ex - slit * (pieces - 1)) / pieces
        boxes = [trimesh.creation.box(extents=(piece_w, ey, ez)) for _ in range(pieces)]
        for i, box in enumerate(boxes):
            box.apply_translation([i * (piece_w + slit) + piece_w / 2, 0, 0])
        path = out_dir / f"{basename}.stl"
        trimesh.util.concatenate(boxes).export(str(path))
        return RenderResult(
            output_path=path,
            output_format="stl",
            stdout="",
            stderr="",
            duration_s=0.01,
            sanitize=SanitizeResult(code=scad, removed=[]),
        )

    return render


def test_two_piece_family_is_not_mistaken_for_a_shattered_part(tmp_path):
    # gift_box_lid prints a tray and its lid side by side: TWO disjoint solids by design, so
    # family.parts == 2. The guard is about the count exceeding what the family declares, not
    # about "more than one body" — otherwise every box+lid build would be refused.
    plan = _plan(
        "gift box lid",
        dimensions={"width": 75, "depth": 70, "base_h": 35, "lid_h": 40, "wall": 2},
    )
    match = default_registry().match(plan)
    assert match is not None and match.family.parts == 2

    renderer = _pieces_renderer(match.expected_bbox(), 2)
    result = _pipeline(FakeProvider(plan), renderer).run("a gift box lid", tmp_path)

    assert result.status is PipelineStatus.completed
    assert result.mesh_report is not None and result.mesh_report.n_bodies == 2


def test_three_bodies_still_refuse_a_two_piece_family(tmp_path):
    # The declared count is a ceiling, not an exemption: a two-part family that comes out in
    # three pieces has still been destroyed.
    plan = _plan(
        "gift box lid",
        dimensions={"width": 75, "depth": 70, "base_h": 35, "lid_h": 40, "wall": 2},
    )
    match = default_registry().match(plan)
    assert match is not None

    renderer = _pieces_renderer(match.expected_bbox(), 3)
    result = _pipeline(FakeProvider(plan), renderer).run("a gift box lid", tmp_path)

    assert result.status is PipelineStatus.render_failed
    assert result.error and "2 separate parts" in result.error
