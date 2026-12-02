"""The SolidCraft adapter prototype's gates (TASK-17).

Offline only: the CLI is faked (the adapter's runner is injectable, exactly like
``printproof3d.validate_model``), so no SolidCraft binary, OpenSCAD, or network is needed.
Every test that asserts a refusal also asserts the artifacts were produced — that is the
point: SolidCraft exits 0 with no warnings for a format it does not own and for a part it
severed, so the adapter must refuse what the engine accepted.
"""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path

import pytest
import trimesh

from conftest import BAMBU, PLA, FakeProvider
from conftest import box_renderer as _box_renderer
from kimcad.config import Config
from kimcad.ir import DesignPlan
from kimcad.openscad_runner import RenderResult, SanitizeResult
from kimcad.pipeline import Pipeline, PipelineStatus
from kimcad.solidcraft_adapter import (
    MAX_ENVELOPE_FILL,
    MIN_ENVELOPE_FILL,
    PIN,
    PROTOTYPE_FAMILY,
    CommandResult,
    ImplausibleBuildResult,
    SolidCraftAdapter,
    SolidCraftBuild,
    SolidCraftError,
    UnsupportedDesignFormat,
    check_build_result,
    check_document_format,
    read_design_format,
)
from kimcad.templates import default_registry
from kimcad.validation import MeshReport

# --- fixtures -----------------------------------------------------------------------


def _document(path: Path, fmt: str = "solidcraft/75") -> Path:
    """Write a minimal ``.sc`` container: container.json + document.json."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "container.json", json.dumps({"format": "solidcraft-container/1"})
        )
        archive.writestr(
            "document.json",
            json.dumps({"format": fmt, "name": "plate", "params": [], "features": []}),
        )
    return path


def _plate_plan(*, width=50, depth=50, height=10, hole_d=5) -> DesignPlan:
    return DesignPlan(
        object_type="mounting plate",
        summary="a mounting plate",
        dimensions={
            "width": width,
            "depth": depth,
            "height": height,
            "hole_d": hole_d,
        },
        bounding_box_mm=[width, depth, height],
        printer="bambu_p2s",
        material="pla",
    )


def _plate_match(**kw):
    match = default_registry().match(_plate_plan(**kw))
    assert match is not None and match.family.name == PROTOTYPE_FAMILY
    return match


def _box(extents, translation=(0, 0, 0)) -> trimesh.Trimesh:
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(translation)
    return mesh


def _two_bodies() -> trimesh.Trimesh:
    # Two 20 x 20 x 10 mm solids side by side: 8,000 mm3 of a 25,000 mm3 envelope (32% fill),
    # so the body-count gate is what refuses — not the volume gate.
    return trimesh.util.concatenate(
        [_box((20, 20, 10), (10, 10, 0)), _box((20, 20, 10), (40, 10, 0))]
    )


class FakeCLI:
    """Stand-in for ``solidcraft-cli``: writes the artifacts the real one would.

    The return code, the document format, and whether each artifact appears are all
    independently controllable, so a test can prove that a clean exit is not enough.
    """

    def __init__(
        self,
        *,
        document_format: str = "solidcraft/75",
        mesh: trimesh.Trimesh | None = None,
        returncode: int = 0,
        write_document: bool = True,
        write_mesh: bool = True,
    ):
        self.document_format = document_format
        self.mesh = mesh
        self.returncode = returncode
        self.write_document = write_document
        self.write_mesh = write_mesh
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], timeout_s: float) -> CommandResult:
        self.calls.append(list(argv))
        if "--save" in argv:
            if self.write_document:
                _document(Path(argv[argv.index("--save") + 1]), self.document_format)
        elif "--in" in argv and self.write_mesh and self.mesh is not None:
            export = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            stl = next(
                c["params"]["path"]
                for c in export["commands"]
                if c["command"] == "file.export_stl"
            )
            self.mesh.export(stl)
        return CommandResult(self.returncode, "", "")


def _adapter(runner: FakeCLI, tmp_path: Path) -> SolidCraftAdapter:
    # The adapter only passes the path to the runner, so it need not exist on disk.
    return SolidCraftAdapter(binary=tmp_path / "solidcraft-cli.exe", runner=runner)


# --- gate 1: the design-format gate -------------------------------------------------


def test_the_pin_declares_one_version_and_one_format():
    # The whole review decision lives in one place; a second literal would let code and docs
    # disagree. This is the anti-drift test, not a behaviour test.
    assert PIN.version == "0.52.0"
    assert PIN.commit.startswith("4ae1032c")
    assert PIN.design_format == "solidcraft/75"
    assert PIN.container_format == "solidcraft-container/1"


def test_format_gate_accepts_exactly_the_pinned_format(tmp_path):
    document = _document(tmp_path / "plate.sc")
    assert read_design_format(document) == "solidcraft/75"
    assert check_document_format(document) == "solidcraft/75"


def test_format_gate_accepts_a_document_the_pinned_engine_produced():
    # A real 1,010-byte cache-free document from the promoted 0.52.0 benchmark evidence
    # (plate-5mm-rep1, sha256 b8f6c3a2...ae36), not a synthetic container. Proves the gate
    # reads the container layout the engine actually writes.
    fixture = Path(__file__).parent / "fixtures" / "solidcraft" / "plate5-cachefree.sc"
    assert check_document_format(fixture) == "solidcraft/75"


def test_format_gate_refuses_a_format_76_document(tmp_path):
    # SolidCraft 0.52.0 itself warns and continues on 76. The adapter must not.
    document = _document(tmp_path / "next.sc", fmt="solidcraft/76")
    with pytest.raises(UnsupportedDesignFormat) as caught:
        check_document_format(document)
    message = str(caught.value)
    assert "solidcraft/76" in message, "the refusal must name what the document is"
    assert "solidcraft/75" in message, "the refusal must name what is accepted"
    assert "Nothing was built" in message


def test_format_gate_refuses_a_document_without_a_format(tmp_path):
    document = tmp_path / "bare.json"
    document.write_text(json.dumps({"features": []}), encoding="utf-8")
    with pytest.raises(UnsupportedDesignFormat) as caught:
        check_document_format(document)
    assert "does not declare a design format" in str(caught.value)


def test_format_gate_reports_an_unreadable_document_clearly(tmp_path):
    with pytest.raises(SolidCraftError) as caught:
        check_document_format(tmp_path / "missing.sc")
    assert "could not be read" in str(caught.value)


def test_a_clean_exit_with_a_format_76_document_is_refused(tmp_path):
    # The central "never trust exit status" case: rc 0, no stderr, a valid-looking mesh —
    # and a document in a format the pinned engine does not own.
    runner = FakeCLI(document_format="solidcraft/76", mesh=_box((50, 50, 10)))
    with pytest.raises(UnsupportedDesignFormat):
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    assert len(runner.calls) == 1, "the export must never run after a format refusal"


# --- gate 2: the body-count and volume gates ----------------------------------------


def test_result_gate_accepts_one_solid_at_the_envelope(tmp_path):
    runner = FakeCLI(mesh=_box((50, 50, 10)))
    build = _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    assert isinstance(build, SolidCraftBuild)
    assert build.render.backend == "solidcraft"
    assert build.render.output_path.is_file()
    assert build.document_text and '"format": "solidcraft/75"' in build.document_text


def test_result_gate_refuses_a_multi_body_result(tmp_path):
    # A clean exit, no warnings, and a mesh that trimesh reports as two separate solids.
    runner = FakeCLI(mesh=_two_bodies())
    with pytest.raises(ImplausibleBuildResult) as caught:
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    message = str(caught.value)
    assert "2 disconnected bodies" in message
    assert "a single solid" in message
    assert "clean exit" in message, "the refusal must say why exit 0 was not enough"


def test_result_gate_refuses_an_implausibly_small_volume(tmp_path):
    # One body, but only 125 mm3 of a 25,000 mm3 envelope (0.5%, below the 5% floor).
    runner = FakeCLI(mesh=_box((5, 5, 5)))
    with pytest.raises(ImplausibleBuildResult) as caught:
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    message = str(caught.value)
    assert "outside the plausible range" in message
    assert f"{MIN_ENVELOPE_FILL:.0%}" in message


def test_result_gate_refuses_a_volume_larger_than_the_envelope(tmp_path):
    # 60 x 60 x 10 = 36,000 mm3 against a 25,000 mm3 envelope (144%).
    report = MeshReport(
        watertight=True,
        repaired=False,
        repairs=[],
        vertices=8,
        faces=12,
        volume_mm3=36000.0,
        bounding_box_mm=(60.0, 60.0, 10.0),
        n_bodies=1,
    )
    with pytest.raises(ImplausibleBuildResult):
        check_build_result(report, (50.0, 50.0, 10.0))
    # And the boundary is the envelope plus the stated tolerance, not something tighter.
    just_inside = MAX_ENVELOPE_FILL - 0.005
    near = MeshReport(
        watertight=True,
        repaired=False,
        repairs=[],
        vertices=8,
        faces=12,
        volume_mm3=25000.0 * just_inside,
        bounding_box_mm=(50.0, 50.0, 10.0),
        n_bodies=1,
    )
    assert check_build_result(near, (50.0, 50.0, 10.0)) == pytest.approx(just_inside)


def test_a_clean_exit_with_no_mesh_is_refused(tmp_path):
    runner = FakeCLI(mesh=_box((50, 50, 10)), write_mesh=False)
    with pytest.raises(SolidCraftError) as caught:
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    assert "wrote no mesh" in str(caught.value)


def test_a_clean_exit_with_no_document_is_refused(tmp_path):
    runner = FakeCLI(mesh=_box((50, 50, 10)), write_document=False)
    with pytest.raises(SolidCraftError) as caught:
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    assert "wrote no document" in str(caught.value)


def test_a_nonzero_exit_is_refused_even_when_the_files_exist(tmp_path):
    runner = FakeCLI(returncode=3, mesh=_box((50, 50, 10)))
    with pytest.raises(SolidCraftError) as caught:
        _adapter(runner, tmp_path).render(_plate_match(), tmp_path, "plate")
    assert "exited 3" in str(caught.value)


def test_a_missing_binary_refuses_instead_of_falling_back(tmp_path):
    adapter = SolidCraftAdapter(binary=None, runner=FakeCLI())
    with pytest.raises(SolidCraftError) as caught:
        adapter.render(_plate_match(), tmp_path, "plate")
    message = str(caught.value)
    assert "binaries.solidcraft" in message
    assert "falling back to OpenSCAD" in message


def test_the_adapter_refuses_any_family_but_the_prototype(tmp_path):
    match = default_registry().match(
        DesignPlan(
            object_type="box",
            summary="a box",
            dimensions={"width": 80, "depth": 60, "height": 40},
            bounding_box_mm=[80, 60, 40],
            printer="bambu_p2s",
            material="pla",
        )
    )
    assert match is not None and match.family.name != PROTOTYPE_FAMILY
    with pytest.raises(SolidCraftError) as caught:
        _adapter(FakeCLI(), tmp_path).render(match, tmp_path, "box")
    assert PROTOTYPE_FAMILY in str(caught.value)


# --- the seam: the flag routes one family, off by default ---------------------------


def _enabled_config() -> Config:
    raw = copy.deepcopy(Config.load().raw)
    raw["solidcraft"] = {"enabled": True}
    return Config(raw)


def _fake_provider(plan: DesignPlan) -> FakeProvider:
    return FakeProvider(plan)


def test_the_flag_is_off_in_the_shipped_config():
    assert Config.load().solidcraft_enabled() is False


def test_the_flag_routes_the_plate_through_solidcraft(tmp_path):
    plan = _plate_plan()
    match = _plate_match()
    provider = _fake_provider(plan)
    adapter = _adapter(FakeCLI(mesh=_box((50, 50, 10))), tmp_path)
    pipe = Pipeline(
        _enabled_config(),
        BAMBU,
        PLA,
        provider,
        renderer=_box_renderer(match.expected_bbox())[0],
        solidcraft_adapter=adapter,
    )

    result = pipe.run("a 50 x 50 x 10 mm mounting plate with a 5 mm bore", tmp_path)

    assert result.status is PipelineStatus.completed
    assert provider.openscad_calls == 0
    assert result.report.backend == "solidcraft"
    assert result.template is not None and result.template.family.name == PROTOTYPE_FAMILY
    assert '"format": "solidcraft/75"' in (result.scad or "")


def test_the_flag_does_not_route_another_family(tmp_path):
    plan = DesignPlan(
        object_type="box",
        summary="a box",
        dimensions={"width": 80, "depth": 60, "height": 40, "wall": 2},
        bounding_box_mm=[80, 60, 40],
        printer="bambu_p2s",
        material="pla",
    )
    match = default_registry().match(plan)
    assert match is not None and match.family.name != PROTOTYPE_FAMILY
    runner = FakeCLI(mesh=_box((80, 60, 40)))
    renderer, state = _box_renderer(match.expected_bbox())
    pipe = Pipeline(
        _enabled_config(),
        BAMBU,
        PLA,
        FakeProvider(plan),
        renderer=renderer,
        solidcraft_adapter=_adapter(runner, tmp_path),
    )

    result = pipe.run("a box", tmp_path)

    assert result.status is PipelineStatus.completed
    assert state["n"] == 1, "another family must still build through OpenSCAD"
    assert runner.calls == [], "SolidCraft must not be invoked for a non-prototype family"


def test_a_gate_refusal_at_the_seam_is_render_failed_not_a_fallback(tmp_path):
    plan = _plate_plan()
    match = _plate_match()
    provider = _fake_provider(plan)
    adapter = _adapter(
        FakeCLI(document_format="solidcraft/76", mesh=_box((50, 50, 10))), tmp_path
    )
    renderer, state = _box_renderer(match.expected_bbox())
    pipe = Pipeline(
        _enabled_config(),
        BAMBU,
        PLA,
        provider,
        renderer=renderer,
        solidcraft_adapter=adapter,
    )

    result = pipe.run("a mounting plate", tmp_path)

    assert result.status is PipelineStatus.render_failed
    assert "solidcraft/76" in (result.error or "")
    assert state["n"] == 0, "a refused SolidCraft build must NOT fall back to OpenSCAD"
    assert provider.openscad_calls == 0


def test_an_injected_adapter_is_used_at_the_seam(tmp_path):
    # Injection is what makes the seam testable offline; it must not be ignored.
    seen: list[str] = []

    class RecordingAdapter:
        def render(self, match, out_dir, basename):
            seen.append(match.family.name)
            path = Path(out_dir) / f"{basename}.stl"
            _box((50, 50, 10)).export(str(path))
            return SolidCraftBuild(
                render=RenderResult(
                    output_path=path,
                    output_format="stl",
                    stdout="",
                    stderr="",
                    duration_s=0.0,
                    sanitize=SanitizeResult(code=""),
                    backend="solidcraft",
                ),
                document_text='{"format": "solidcraft/75"}',
            )

    plan = _plate_plan()
    pipe = Pipeline(
        _enabled_config(),
        BAMBU,
        PLA,
        _fake_provider(plan),
        renderer=_box_renderer((50, 50, 10))[0],
        solidcraft_adapter=RecordingAdapter(),
    )
    result = pipe.run("a plate", tmp_path)
    assert result.status is PipelineStatus.completed
    assert seen == [PROTOTYPE_FAMILY]
