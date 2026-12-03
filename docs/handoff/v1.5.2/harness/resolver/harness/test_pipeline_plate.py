"""Pipeline-level offline check: what four values actually reach the plate build.

Uses the pinned engine's real Pipeline.run() with a stub provider (no model) and a
stub renderer (no OpenSCAD). The stub renderer writes a box at the template's own
declared envelope, so the Printability Gate passes and the run completes; the value
of interest is result.template.values — the parameter snapshot the geometry build
would receive.

Run from the engine dir so pyproject's pythonpath=src applies:
  cd <clone>/packages/engine
  <venv>/python -m pytest <this file> -q
"""

from __future__ import annotations

import json
import sys
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ENGINE = Path(os.environ["TQ_RESOLVER_REPO"]) / "packages" / "engine"
TESTS = ENGINE / "tests"
sys.path.insert(0, str(ENGINE / "src"))
sys.path.insert(0, str(TESTS))

from conftest import BAMBU, PLA, FakeProvider, box_renderer  # noqa: E402

from kimcad.config import Config  # noqa: E402
from kimcad.ir import DesignPlan, Feature, FeatureType  # noqa: E402
from kimcad.pipeline import Pipeline, PipelineStatus  # noqa: E402

FIXTURE = json.loads(
    (HERE.parent / "fixtures" / "sample-design-plan-plate.json").read_text(encoding="utf-8")
)
FIXTURE_PROMPT = FIXTURE["user_intent"]


def _pipeline(provider, renderer) -> Pipeline:
    return Pipeline(Config.load(), BAMBU, PLA, provider, renderer=renderer)


def _translated() -> DesignPlan:
    d = FIXTURE["dimensions"]
    return DesignPlan(
        object_type="plate",
        summary=FIXTURE["user_intent"],
        dimensions={"width": d["x_mm"], "depth": d["y_mm"], "height": d["z_mm"]},
        features=[Feature(type=FeatureType.hole, description="central hole diameter of 5mm.")],
    )


def test_fixture_prose_prompt_reaches_five_mm_through_the_real_pipeline(tmp_path):
    plan = _translated()
    provider = FakeProvider(plan)
    result = _pipeline(provider, box_renderer((50, 50, 10))[0]).run(FIXTURE_PROMPT, tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0, "template path must not call the model"
    values = result.template.values
    assert (values["width"], values["depth"], values["height"], values["hole_d"]) == (
        50.0, 50.0, 10.0, 5.0,
    )
    # The merged plan the gate and the UI see carries the same four values.
    assert result.plan.dimensions["hole_d"] == 5.0
    # And the emitted source contains the Customizer variable, not an 8 mm literal.
    assert "hole_d = 5;" in result.scad
    assert "hole_d = 8;" not in result.scad


def test_typed_feature_alone_reaches_eight_mm_through_the_real_pipeline(tmp_path):
    plan = DesignPlan(
        object_type="plate",
        summary="plate",
        bounding_box_mm=[50.0, 50.0, 10.0],
        features=[Feature(type=FeatureType.hole, description="5 mm bore", diameter_mm=5.0)],
    )
    provider = FakeProvider(plan)
    result = _pipeline(provider, box_renderer((50, 50, 10))[0]).run("a plate", tmp_path)

    assert result.status is PipelineStatus.completed
    assert result.template.values["hole_d"] == 8.0
    assert "hole_d = 8;" in result.scad


def test_planner_supplied_hole_d_wins_over_contradicting_prose(tmp_path):
    plan = DesignPlan(
        object_type="plate",
        summary="plate",
        dimensions={"width": 50.0, "depth": 50.0, "height": 10.0, "hole_d": 8.0},
    )
    provider = FakeProvider(plan)
    result = _pipeline(provider, box_renderer((50, 50, 10))[0]).run(
        "a 50 x 50 x 10 mm plate with a 5 mm bore", tmp_path
    )
    assert result.template.values["hole_d"] == 8.0  # prose 5 never overrides a stated plan dim


def test_empty_prompt_replay_of_the_fixture_plan_reaches_eight_mm(tmp_path):
    plan = _translated()
    provider = FakeProvider(plan)
    result = _pipeline(provider, box_renderer((50, 50, 10))[0]).run("", tmp_path)
    assert result.template.values["hole_d"] == 8.0
