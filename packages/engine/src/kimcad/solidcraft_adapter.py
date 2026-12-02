"""Thin SolidCraft adapter prototype (TASK-17, corrected after the TASK-19 real-engine check).

SolidCraft is an out-of-process third-party geometry engine, so this module follows the
PrintProof3D shape: a configured binary, an explicit argv, a scrubbed environment, a timeout,
and an injectable runner so the wrapper is tested offline. Unlike PrintProof3D, absence is
**not** soft here. When the adapter is selected and the engine is missing or a result is not
what the template asked for, the build fails closed and loudly; it never falls back to
OpenSCAD, because a silent fallback would hide exactly the class of bug this adapter exists
to catch.

VERSION PIN (decided 2026-12-02, recorded here and in docs/solidcraft-adapter.md):

    SolidCraft 0.52.0, commit 4ae1032c, design format solidcraft/75.

The commit is provenance, not enforcement: ``solidcraft-cli --version`` prints the version and
no commit, so the adapter can only enforce the version and the design format. The commit names
the benchmarked build; TASK-19 matched the installed binary's sha256 to the benchmark manifest.

Reasons for the pin: every measured benchmark figure was produced on 0.52.0; 0.53.0 changes
geometry behaviour that has not been measured; and 0.52.0 does not refuse a format-76 document,
it warns on stderr and continues. Migration to 0.53.0 is conditional on re-running the
benchmark there. The pin values live in :data:`PIN` and nowhere else.

Two gates, because a clean exit is not validation:

* :func:`check_document_format` refuses any document whose design format is not exactly
  ``solidcraft/75``. This is the gate 0.52.0 does not perform itself.
* :func:`check_build_result` refuses a mesh with more or fewer bodies than the family declares,
  or a volume implausible against the template's analytic envelope.

**The result gate is defence in depth, not the production path's first line.** The production
plan -> match route cannot produce the motivating failure: asking for a 60 mm bore in a 50 mm
plate raises ``TemplateResolutionError`` in template matching before the engine is ever called.
The gate was proven on the archived promoted observation ``observations-bore-60mm/plate60.sc``
(0.52.0, format 75) and on an explicitly constructed ``TemplateMatch``: engine exit 0, empty
stderr, four disconnected bodies, 1,227.22 mm3 B-rep (4.9% of the 25,000 mm3 envelope). Body
count is the arm that fires first; the 5% volume floor sits below that 4.9% failure so it backs
the body check without shadowing it. The gate still catches a severed result from any route
that reaches the adapter with a match the resolver did not produce (a hand-built match, direct
parameter editing later, or an external document).

Every volume or body-count claim is chord-bound: the STL is meshed at :data:`STL_CHORD_MM`
(0.05 mm, the benchmark's chord) and every refusal records the chord and the engine output it
was produced from.

The saved document is **cache-free**, matching the benchmark's cache-free artifact (its
``document.json`` is identical apart from the document name) rather than a ~35 KB cached
container: the build writes a working document, then ``exec ... file.save_as`` with
``{"cache": false}`` rewrites the container the adapter keeps and gates.

The prototype adapts exactly one family, ``pierced_mount_pad`` (the plate), and is enabled by
``solidcraft.enabled`` in config, which defaults to ``false``.
"""

from __future__ import annotations

import io
import json
import math
import subprocess
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kimcad.openscad_runner import RenderError, RenderResult, SanitizeResult
from kimcad.subprocess_env import scrubbed_env
from kimcad.templates import TemplateMatch
from kimcad.validation import MeshReport, load_mesh, validate_mesh

# --- the version pin: THE one place these values live -------------------------------

SOLIDCRAFT_VERSION = "0.52.0"
SOLIDCRAFT_COMMIT = "4ae1032cb75d15c45d07621107834ada04294aa7"
SOLIDCRAFT_DESIGN_FORMAT = "solidcraft/75"
SOLIDCRAFT_CONTAINER_FORMAT = "solidcraft-container/1"

# The STL chord, in mm. Every measured figure in the benchmark evidence was meshed at 0.05 mm,
# and a volume or body-count claim is only meaningful together with the chord it was meshed at,
# so the adapter sets it explicitly and records it in every refusal.
STL_CHORD_MM = 0.05

# The one family this prototype adapts. A second family is a deliberate change to the pin
# review, not a config knob: every family needs its parameter map proven against the document
# format before it can be added.
PROTOTYPE_FAMILY = "pierced_mount_pad"

# KimCad parameter name -> SolidCraft document parameter name, for PROTOTYPE_FAMILY. This is a
# name map, not a source rewrite: the bore stays a named driving dimension (``bore_d`` drives
# the circle's diameter by expression), which is the shape the run evidence established.
PARAMETER_MAP: dict[str, str] = {
    "width": "plate_w",
    "depth": "plate_d",
    "height": "plate_h",
    "hole_d": "bore_d",
}

DEFAULT_TIMEOUT_S = 120.0

# Volume plausibility against the template's analytic envelope. A part can never exceed its
# own bounding box; the small upper tolerance absorbs tessellation/repair noise. The lower
# bound is deliberately loose (5%) so it cannot reject a legal thin plate (the tightest legal
# pierced_mount_pad, 170 x 170 x 2 mm, 169 mm bore, is still ~22% filled). The documented
# 60 mm-bore failure measures 4.9%, so 5% backs up the body-count check without shadowing it;
# body count is the primary detector because it does not depend on a tessellated volume.
MIN_ENVELOPE_FILL = 0.05
MAX_ENVELOPE_FILL = 1.01


class SolidCraftError(RenderError):
    """A SolidCraft build we refuse to accept. Never caught to fall back to OpenSCAD."""


class UnsupportedDesignFormat(SolidCraftError):
    """The document's design format is not the pinned one. Names found and accepted."""

    def __init__(self, found: str | None, document: str):
        self.found = found
        self.document = document
        what = (
            f"declares design format {found!r}"
            if found
            else "does not declare a design format (no readable document.json)"
        )
        super().__init__(
            f"SolidCraft document {document!r} {what}; KimCad pins SolidCraft "
            f"{SOLIDCRAFT_VERSION} (commit {SOLIDCRAFT_COMMIT[:8]}) and accepts exactly "
            f"{SOLIDCRAFT_DESIGN_FORMAT!r}. Nothing was built. Re-save the document with "
            f"SolidCraft {SOLIDCRAFT_VERSION}, or re-run the benchmark on the new version "
            "before moving the pin."
        )


class ImplausibleBuildResult(SolidCraftError):
    """A clean SolidCraft run produced geometry the template cannot have asked for.

    ``stdout`` and ``stderr`` keep the engine's output from the build, save, and export calls,
    so a refusal is diagnosable rather than bare. ``chord_mm`` names the STL chord the mesh
    was meshed at, because body-count and volume claims are only meaningful with it.
    """

    def __init__(
        self,
        message: str,
        *,
        stdout: str = "",
        stderr: str = "",
        chord_mm: float | None = None,
    ):
        self.stdout = stdout
        self.stderr = stderr
        self.chord_mm = chord_mm
        detail = ""
        if chord_mm is not None:
            detail += f" The STL was meshed at chord {chord_mm:g} mm."
        if stdout.strip() or stderr.strip():
            detail += (
                f" Engine stdout: {stdout.strip()!r};"
                f" engine stderr: {stderr.strip()!r}."
            )
        super().__init__(message + detail)


@dataclass(frozen=True)
class SolidCraftPin:
    """The pinned engine identity and the only accepted document format."""

    version: str = SOLIDCRAFT_VERSION
    commit: str = SOLIDCRAFT_COMMIT
    design_format: str = SOLIDCRAFT_DESIGN_FORMAT
    container_format: str = SOLIDCRAFT_CONTAINER_FORMAT


PIN = SolidCraftPin()


@dataclass(frozen=True)
class CommandResult:
    """What a command runner reports. The return code is recorded but never treated as
    validation on its own — every artifact it claims to have produced is checked."""

    returncode: int
    stdout: str = ""
    stderr: str = ""


# A runner executes one argv and returns the result. Injectable so the adapter is unit-tested
# offline, exactly like printproof3d.validate_model. It may raise on a genuine execution
# failure (timeout/OS error); a non-zero exit code is returned, not raised.
CommandRunner = Callable[[list[str], float], CommandResult]


def _subprocess_runner(argv: list[str], timeout_s: float) -> CommandResult:
    proc = subprocess.run(
        argv,
        timeout=timeout_s,
        capture_output=True,
        text=True,
        check=False,
        env=scrubbed_env(),
    )
    return CommandResult(proc.returncode, proc.stdout or "", proc.stderr or "")


# --- gate 1: the design-format gate -------------------------------------------------


def read_design_format(document: str | Path | bytes) -> str | None:
    """Return the ``format`` declared inside a SolidCraft document, or ``None``.

    A ``.sc`` document is a ZIP container (``container.json`` + ``document.json``); a bare
    ``document.json`` is accepted too so the gate is testable and so a user can point it at
    the readable half of the archive. An unreadable container is reported as no format rather
    than raising a parser error the caller might mistake for a transient problem.
    """
    if isinstance(document, bytes):
        raw = document
    else:
        path = Path(document)
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise SolidCraftError(
                f"SolidCraft document {str(path)!r} could not be read: {exc}. Nothing was built."
            ) from exc
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            member = archive.read("document.json")
    except (zipfile.BadZipFile, KeyError, OSError):
        member = raw
    try:
        data = json.loads(member.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("format")
    return value if isinstance(value, str) else None


def check_document_format(document: str | Path | bytes) -> str:
    """Refuse anything whose design format is not exactly the pinned one.

    SolidCraft 0.52.0 accepts a format-76 document with a stderr warning and keeps going, so
    this is the only place that turns "wrong format" into a refusal. Returns the accepted
    format on success; raises :class:`UnsupportedDesignFormat` otherwise.
    """
    found = read_design_format(document)
    if found != PIN.design_format:
        label = "<bytes>" if isinstance(document, bytes) else str(document)
        raise UnsupportedDesignFormat(found, label)
    return found


def read_document_text(document: str | Path) -> str:
    """The readable ``document.json`` text of a ``.sc`` container (or a bare document)."""
    path = Path(document)
    raw = path.read_bytes()
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            member = archive.read("document.json")
    except (zipfile.BadZipFile, KeyError, OSError):
        member = raw
    return member.decode("utf-8")


# --- gate 2: the result gate --------------------------------------------------------


def body_count(report: MeshReport) -> int:
    """The mesh's connected-body count.

    ``n_bodies`` is the literal "how many bodies" measure, which is what this prototype must
    refuse on. (The pipeline's older stray-body guard subtracts a *nested* cavity surface,
    because a hollow container legitimately has an inner skin. ``PROTOTYPE_FAMILY`` is a solid
    plate with a through-bore, so any second body — nested or not — is not the requested part.)
    """
    return report.n_bodies


def check_build_result(
    report: MeshReport,
    expected_bbox: tuple[float, float, float],
    *,
    parts: int = 1,
    stdout: str = "",
    stderr: str = "",
    chord_mm: float | None = None,
) -> float:
    """Refuse a result that is not plausibly the requested solid. Returns the envelope fill.

    Two independent refusals:

    * body count, more (or fewer) solids than the family declares. This is the documented
      silent split: the archived 60 mm-bore-in-a-50 mm-plate document built at exit 0 with no
      warning and returned four disconnected bodies. Template matching refuses that input in
      the production plan path, so the gate is defence in depth rather than the first line.
    * volume against the analytic envelope: a part cannot be bigger than its own bounding box,
      and a solid that has lost most of its material is not the part either. The 5% floor sits
      below the archived failure's 4.9%, so it backs the body check without shadowing it.

    Neither exit status nor the absence of warnings is consulted; only the mesh is.
    ``stdout``/``stderr`` and ``chord_mm`` are attached to every refusal so the engine output
    and the mesh's chord survive with it.
    """
    bodies = body_count(report)
    if bodies != parts:
        expected_text = "a single solid" if parts == 1 else f"{parts} separate solids"
        w, d, h = expected_bbox
        raise ImplausibleBuildResult(
            f"The SolidCraft build came out as {bodies} disconnected bodies instead of "
            f"{expected_text}, so the geometry was cut apart rather than cut. A clean exit "
            "and no warnings do not make it a valid part. Nothing was built, check the bore "
            f"against the {w:g} x {d:g} x {h:g} mm envelope.",
            stdout=stdout,
            stderr=stderr,
            chord_mm=chord_mm,
        )

    envelope = float(expected_bbox[0]) * float(expected_bbox[1]) * float(expected_bbox[2])
    volume = float(report.volume_mm3)
    if not math.isfinite(envelope) or envelope <= 0 or not math.isfinite(volume):
        raise ImplausibleBuildResult(
            "The SolidCraft build's volume or the template envelope was not a finite positive "
            "number, so the result cannot be validated. Nothing was built.",
            stdout=stdout,
            stderr=stderr,
            chord_mm=chord_mm,
        )
    fill = volume / envelope
    if fill < MIN_ENVELOPE_FILL or fill > MAX_ENVELOPE_FILL:
        raise ImplausibleBuildResult(
            f"The SolidCraft build measured {volume:.1f} mm³, {fill:.1%} of its "
            f"{envelope:.0f} mm³ envelope, outside the plausible range "
            f"({MIN_ENVELOPE_FILL:.0%} to {MAX_ENVELOPE_FILL:.0%}). A clean exit and no "
            "warnings do not make it a valid part. Nothing was built.",
            stdout=stdout,
            stderr=stderr,
            chord_mm=chord_mm,
        )
    return fill


# --- the build command list ---------------------------------------------------------


def build_commands(match: TemplateMatch) -> list[dict]:
    """The SolidCraft command list that builds ``PROTOTYPE_FAMILY`` at the match's values.

    Parameters are added by name from :data:`PARAMETER_MAP` and the bore is a driving
    dimension (``bore_d`` sets the circle's diameter), so changing the family value changes
    the document's parameter rather than rewriting geometry text.
    """
    if match.family.name != PROTOTYPE_FAMILY:
        raise SolidCraftError(
            f"the SolidCraft prototype adapts only {PROTOTYPE_FAMILY!r}; "
            f"refusing family {match.family.name!r}."
        )
    values = match.values
    params = {
        key: f"{values[key]:g} mm" for key in PARAMETER_MAP if key in values
    }
    return [
        {
            "command": "parameters.add",
            "params": {
                "name": PARAMETER_MAP["width"],
                "expression": params["width"],
                "comment": "plate width",
            },
        },
        {
            "command": "parameters.add",
            "params": {
                "name": PARAMETER_MAP["depth"],
                "expression": params["depth"],
                "comment": "plate depth",
            },
        },
        {
            "command": "parameters.add",
            "params": {
                "name": PARAMETER_MAP["height"],
                "expression": params["height"],
                "comment": "plate height",
            },
        },
        {
            "command": "parameters.add",
            "params": {
                "name": PARAMETER_MAP["hole_d"],
                "expression": params["hole_d"],
                "comment": "driving bore diameter",
            },
        },
        {
            "command": "solid.box",
            "params": {
                "name": "Plate",
                "body_name": "Plate",
                "corner": [0, 0, 0],
                "length": PARAMETER_MAP["width"],
                "width": PARAMETER_MAP["depth"],
                "height": PARAMETER_MAP["height"],
            },
        },
        {"command": "sketch.create", "params": {"name": "Bore", "plane": "XY"}},
        {
            "command": "sketch.circle.center",
            "params": {
                "id": "bore_circle",
                "center": [
                    f"{PARAMETER_MAP['width']} / 2",
                    f"{PARAMETER_MAP['depth']} / 2",
                ],
                "diameter": PARAMETER_MAP["hole_d"],
            },
        },
        {"command": "sketch.finish", "params": {}},
        {
            "command": "solid.extrude",
            "params": {
                "name": "Bore Cut",
                "operation": "cut",
                "direction": "positive",
                "distance": PARAMETER_MAP["height"],
            },
        },
    ]


# --- the adapter --------------------------------------------------------------------


@dataclass(frozen=True)
class SolidCraftBuild:
    """A validated build: the mesh-facing render plus the native document text."""

    render: RenderResult
    document_text: str


class SolidCraftAdapter:
    """Runs one template family through SolidCraft 0.52.0 and gates the result.

    ``binary`` is ``None`` when the configured path is absent. That is not a soft absence: a
    caller that selects this adapter gets :class:`SolidCraftError` rather than an OpenSCAD
    build, matching the template path's own "surface it as a real defect" rule.
    """

    def __init__(
        self,
        binary: Path | None,
        *,
        runner: CommandRunner | None = None,
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ):
        self.binary = binary
        self.runner = runner or _subprocess_runner
        self.timeout_s = float(timeout_s)

    def render(self, match: TemplateMatch, out_dir: Path, basename: str) -> SolidCraftBuild:
        """Build ``match`` through SolidCraft, gate the document and the mesh, and return the
        render plus the native document text.

        Raises :class:`SolidCraftError` (or a subclass) on every refusal. There is no retry:
        re-running identical commands cannot change the result.
        """
        if match.family.name != PROTOTYPE_FAMILY:
            raise SolidCraftError(
                f"the SolidCraft prototype adapts only {PROTOTYPE_FAMILY!r}; "
                f"refusing family {match.family.name!r}."
            )
        if self.binary is None:
            raise SolidCraftError(
                "SolidCraft is enabled for this build but binaries.solidcraft does not resolve "
                "to a file. Install solidcraft-cli 0.52.0 locally and point binaries.solidcraft "
                "at it (absolute path), or turn solidcraft.enabled off. Refusing rather than "
                "falling back to OpenSCAD."
            )

        started = time.monotonic()
        out_dir.mkdir(parents=True, exist_ok=True)
        build_json = out_dir / f"{basename}.solidcraft-build.json"
        build_document = out_dir / f"{basename}.solidcraft-build.sc"
        document = out_dir / f"{basename}.sc"
        build_json.write_text(
            json.dumps({"commands": build_commands(match)}, indent=2), encoding="utf-8"
        )

        build_result = self._run(
            [
                str(self.binary),
                "run",
                str(build_json),
                "--save",
                str(build_document),
                "--results",
                "--json-out",
                str(out_dir / f"{basename}.solidcraft-build-results.json"),
            ],
            "build",
        )
        if not build_document.is_file():
            raise SolidCraftError(
                "SolidCraft exited cleanly but wrote no document "
                f"({build_document.name}); refusing to treat that as a build."
            )
        # The engine's own save carries a cache. Re-save cache-free so the document the adapter
        # keeps has the benchmark's stable container shape, not a ~35 KB container whose cache
        # differs between builds.
        save_result = self._run(
            [
                str(self.binary),
                "exec",
                "--in",
                str(build_document),
                "file.save_as",
                json.dumps(
                    {"path": str(document), "cache": False, "overwrite": True}
                ),
            ],
            "save",
        )
        if not document.is_file():
            raise SolidCraftError(
                "SolidCraft's cache-free save exited cleanly but wrote no document "
                f"({document.name}); refusing to treat that as a build."
            )
        build_document.unlink(missing_ok=True)
        # Gate 1: the engine warns and continues on a format it does not own. We do not.
        check_document_format(document)

        mesh_path = out_dir / f"{basename}.stl"
        step_path = out_dir / f"{basename}.step"
        export_json = out_dir / f"{basename}.solidcraft-export.json"
        export_json.write_text(
            json.dumps(
                {
                    "commands": [
                        {"command": "file.export_step", "params": {"path": str(step_path)}},
                        {
                            "command": "file.export_stl",
                            "params": {"path": str(mesh_path), "chord": STL_CHORD_MM},
                        },
                    ]
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        export_result = self._run(
            [
                str(self.binary),
                "run",
                str(export_json),
                "--in",
                str(document),
                "--results",
                "--json-out",
                str(out_dir / f"{basename}.solidcraft-export-results.json"),
            ],
            "export",
        )
        if not mesh_path.is_file():
            raise SolidCraftError(
                "SolidCraft's export exited cleanly but wrote no mesh "
                f"({mesh_path.name}); refusing to treat that as a build."
            )

        # Gate 2: exit 0 and an empty warning stream are not validation.
        _, report = validate_mesh(load_mesh(mesh_path))
        check_build_result(
            report,
            match.expected_bbox(),
            parts=match.family.parts,
            stdout=build_result.stdout + save_result.stdout + export_result.stdout,
            stderr=build_result.stderr + save_result.stderr + export_result.stderr,
            chord_mm=STL_CHORD_MM,
        )

        return SolidCraftBuild(
            render=RenderResult(
                output_path=mesh_path,
                output_format="stl",
                stdout=build_result.stdout + save_result.stdout + export_result.stdout,
                stderr=build_result.stderr + save_result.stderr + export_result.stderr,
                duration_s=time.monotonic() - started,
                sanitize=SanitizeResult(code=""),
                backend="solidcraft",
                step_path=step_path if step_path.is_file() else None,
            ),
            document_text=read_document_text(document),
        )

    def _run(self, argv: list[str], phase: str) -> CommandResult:
        try:
            result = self.runner(argv, self.timeout_s)
        except subprocess.TimeoutExpired as exc:
            raise SolidCraftError(
                f"SolidCraft {phase} exceeded {self.timeout_s:g}s and was stopped. "
                "Nothing was built."
            ) from exc
        except OSError as exc:
            raise SolidCraftError(
                f"SolidCraft {phase} could not be started: {exc}. Nothing was built."
            ) from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()[:500]
            raise SolidCraftError(
                f"SolidCraft {phase} exited {result.returncode}: {detail or '(no output)'}. "
                "Nothing was built."
            )
        return result
