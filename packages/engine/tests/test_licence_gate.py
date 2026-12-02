"""TASK-9: the licence gate covers what actually ships, not only the Python lock.

Two blind spots this pins shut:
- native engines in ``packages/engine/tools/`` (OpenSCAD, OrcaSlicer, PrintProof3D) were
  invisible to ``scripts/license_scan.py``, so any binary could be added and the gate said PASS;
- the front end's production npm dependencies were documented as "maintained by hand", with the
  gate explicitly not looking at them.

Both are now notice-driven: an unknown tool or an unlisted production dependency FAILS and the
fix is to state what it is and record its licence in THIRD_PARTY_LICENSES.md.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _scan():
    spec = importlib.util.spec_from_file_location(
        "license_scan_for_tests", REPO / "scripts" / "license_scan.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- native tools -----------------------------------------------------------------------------


def test_unknown_native_tool_fails_the_gate(tmp_path):
    tools = tmp_path / "tools"
    (tools / "solidcraft").mkdir(parents=True)
    notices = tmp_path / "THIRD_PARTY_LICENSES.md"
    notices.write_text("OpenSCAD OrcaSlicer PrintProof3D\n", encoding="utf-8")

    violations = _scan().check_tools(tools, notices)

    assert len(violations) == 1
    assert "solidcraft" in violations[0]
    assert "THIRD_PARTY_LICENSES.md" in violations[0], "the fix must be an explicit notice entry"


def test_allowed_tool_without_a_notice_entry_fails(tmp_path):
    tools = tmp_path / "tools"
    (tools / "openscad").mkdir(parents=True)
    notices = tmp_path / "THIRD_PARTY_LICENSES.md"
    notices.write_text("nothing about engines here\n", encoding="utf-8")

    violations = _scan().check_tools(tools, notices)

    assert violations and "OpenSCAD" in violations[0]


def test_allowed_tools_with_notice_entries_pass(tmp_path):
    tools = tmp_path / "tools"
    for name, licence in (("openscad", "COPYING"), ("orcaslicer", "LICENSE.txt"),
                          ("printproof3d", "LICENSE")):
        (tools / name).mkdir(parents=True)
        (tools / name / licence).write_text(f"{name} licence text\n", encoding="utf-8")
    notices = tmp_path / "THIRD_PARTY_LICENSES.md"
    notices.write_text("OpenSCAD\nOrcaSlicer\nPrintProof3D\n", encoding="utf-8")

    assert _scan().check_tools(tools, notices) == []


def test_allowed_tool_without_its_licence_text_fails(tmp_path):
    """TASK-9 follow-up: the notices file naming an engine is not the same as shipping its
    licence. GPL-2.0-or-later and AGPL-3.0 require the TEXT to travel with the binary."""
    tools = tmp_path / "tools"
    (tools / "openscad").mkdir(parents=True)
    (tools / "openscad" / "openscad.exe").write_bytes(b"MZ")
    (tools / "orcaslicer").mkdir(parents=True)
    (tools / "orcaslicer" / "LICENSE.txt").write_text("AGPL-3.0\n", encoding="utf-8")
    notices = tmp_path / "THIRD_PARTY_LICENSES.md"
    notices.write_text("OpenSCAD\nOrcaSlicer\n", encoding="utf-8")

    violations = _scan().check_tools(tools, notices)

    assert len(violations) == 1
    assert "openscad" in violations[0]
    assert "GPL-2.0-or-later" in violations[0]
    assert "COPYING" in violations[0], "the message must name the file the build expects"


def test_empty_licence_file_does_not_count(tmp_path):
    # A zero-byte LICENSE is a placeholder someone forgot to fill, not the licence text.
    tools = tmp_path / "tools"
    (tools / "printproof3d").mkdir(parents=True)
    (tools / "printproof3d" / "LICENSE").write_text("", encoding="utf-8")
    notices = tmp_path / "THIRD_PARTY_LICENSES.md"
    notices.write_text("PrintProof3D\n", encoding="utf-8")

    assert _scan().check_tools(tools, notices), "an empty licence file must fail the gate"


def test_absent_tools_directory_is_not_a_violation(tmp_path):
    # A fresh checkout has not fetched the binaries; nothing ships, so nothing to flag.
    assert _scan().check_tools(tmp_path / "missing", tmp_path / "N.md") == []


# --- front-end npm ----------------------------------------------------------------------------


def _ui(package_json: Path, notice_body: str) -> Path:
    package_json.write_text(
        json.dumps({"dependencies": {"react": "^18.3.1"}, "devDependencies": {"jest": "^29"}}),
        encoding="utf-8",
    )
    notices = package_json.parent / "THIRD_PARTY_LICENSES.md"
    notices.write_text(notice_body, encoding="utf-8")
    return notices


def test_frontend_production_dependency_missing_from_section_six_fails(tmp_path):
    notices = _ui(tmp_path / "package.json", "## 6. Front-end dependencies\n\nReact, Three.js\n")

    violations = _scan().check_npm_frontend(tmp_path / "package.json", notices)

    # "react" is a case-sensitive substring of "React"? No: "React" != "react". Use the exact
    # package name in the notice, which is what the gate requires.
    assert violations and "react" in violations[0]


def test_frontend_production_dependency_named_in_section_six_passes(tmp_path):
    notices = _ui(
        tmp_path / "package.json",
        "## 6. Front-end dependencies\n\n- `react` (MIT)\n",
    )

    assert _scan().check_npm_frontend(tmp_path / "package.json", notices) == []


def test_frontend_dev_dependencies_are_out_of_scope(tmp_path):
    notices = _ui(tmp_path / "package.json", "## 6. Front-end dependencies\n\n- `react` (MIT)\n")

    violations = _scan().check_npm_frontend(tmp_path / "package.json", notices)

    assert not any("jest" in v for v in violations), "dev-only npm tooling is not distributed"


def test_missing_section_six_is_a_violation(tmp_path):
    notices = _ui(tmp_path / "package.json", "# Third-party licenses\n\nno front-end section\n")

    violations = _scan().check_npm_frontend(tmp_path / "package.json", notices)

    assert violations and "§6" in violations[0]


CLOSURE_LOCK = """\
lockfileVersion: '9.0'

importers:

  apps/ui:
    dependencies:
      react:
        specifier: ^18.3.1
        version: 18.3.1

packages:

  react@18.3.1:
    resolution: {integrity: sha512-x}

  loose-envify@1.4.0:
    resolution: {integrity: sha512-y}

snapshots:

  react@18.3.1:
    dependencies:
      loose-envify: 1.4.0

  loose-envify@1.4.0: {}
"""


def test_frontend_transitive_only_package_must_be_named(tmp_path):
    """The closure, not the 46 direct rows: `loose-envify` is not in package.json but ships
    inside the compiled bundle, so an unnamed closure package must FAIL."""
    package_json = tmp_path / "package.json"
    notices = _ui(package_json, "## 6. Front-end dependencies\n\n| `react` | 18.3.1 | MIT |\n")
    lock = tmp_path / "pnpm-lock.yaml"
    lock.write_text(CLOSURE_LOCK, encoding="utf-8")

    violations = _scan().check_npm_frontend(package_json, notices, lock)

    assert len(violations) == 1
    assert "loose-envify" in violations[0]


def test_frontend_closure_package_named_with_a_licence_passes(tmp_path):
    package_json = tmp_path / "package.json"
    notices = _ui(
        package_json,
        "## 6. Front-end dependencies\n\n"
        "| `react` | 18.3.1 | MIT |\n| `loose-envify` | 1.4.0 | MIT |\n",
    )
    lock = tmp_path / "pnpm-lock.yaml"
    lock.write_text(CLOSURE_LOCK, encoding="utf-8")

    assert _scan().check_npm_frontend(package_json, notices, lock) == []


def test_frontend_row_recording_no_licence_fails(tmp_path):
    # A named row that says UNKNOWN records nothing; the gate must not accept it as a notice.
    package_json = tmp_path / "package.json"
    notices = _ui(
        package_json,
        "## 6. Front-end dependencies\n\n"
        "| `react` | 18.3.1 | UNKNOWN |\n| `loose-envify` | 1.4.0 | MIT |\n",
    )
    lock = tmp_path / "pnpm-lock.yaml"
    lock.write_text(CLOSURE_LOCK, encoding="utf-8")

    violations = _scan().check_npm_frontend(package_json, notices, lock)

    assert violations and "react" in violations[0] and "UNKNOWN" in violations[0]


def test_distinct_installed_counts_records_not_metadata_directories(monkeypatch):
    """The PASS line printed 36 or 37 for the same venv because one record had two metadata
    directories; a number that changes on its own confuses the next reader."""
    scan = _scan()

    class Dist:
        def __init__(self, name, version):
            self.version = version
            self.metadata = {"Name": name}

    monkeypatch.setattr(
        scan.metadata,
        "distributions",
        lambda: [Dist("pydantic", "2.13.4"), Dist("pydantic", "2.13.4"), Dist("httpx", "0.28.1")],
    )

    assert scan.distinct_installed() == 2


# --- the real tree ---------------------------------------------------------------------------


def test_the_repository_has_a_front_end_notice_section():
    text = (REPO / "packages" / "engine" / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
    assert "## 6. Front-end dependencies" in text


def test_the_repository_native_tools_are_all_allowlisted():
    # No fetched binaries in a source checkout is fine; if some exist, each must be known.
    assert _scan().check_tools() == []


def test_the_front_end_notice_table_covers_every_production_dependency():
    # The real tree must pass its own gate: §6 names each pinned package. If this fails after a
    # dependency bump, run `python scripts/npm_notices.py` and commit the regenerated table.
    assert _scan().check_npm_frontend() == []


# --- the §6 table generator --------------------------------------------------------------------


def _generator():
    spec = importlib.util.spec_from_file_location(
        "npm_notices_for_tests", REPO / "scripts" / "npm_notices.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LOCK_FIXTURE = """\
lockfileVersion: '9.0'

importers:

  apps/ui:
    dependencies:
      '@scope/pkg':
        specifier: ^1.2.0
        version: 1.2.3(react@18.3.1)
      react:
        specifier: ^18.3.1
        version: 18.3.1
    devDependencies:
      vite:
        specifier: ^5.0.0
        version: 5.4.0

  packages/other:
    dependencies:
      zod:
        specifier: ^3.0.0
        version: 3.25.0
"""


def test_generator_reads_pinned_versions_and_strips_peer_suffixes():
    deps = _generator().importer_dependencies(LOCK_FIXTURE)

    assert deps == {"@scope/pkg": "1.2.3", "react": "18.3.1"}, "devDeps and other importers are out"


def test_generator_fails_loudly_when_the_importer_is_missing():
    # An empty table would satisfy the gate silently; a renamed importer must be an error.
    try:
        _generator().importer_dependencies(LOCK_FIXTURE, "apps/desktop")
    except ValueError as e:
        assert "not an importer" in str(e)
    else:  # pragma: no cover - the assertion below is the test
        raise AssertionError("a missing importer must raise, not return an empty mapping")


def test_generator_marks_packages_with_no_registry_license():
    def lookup(pkg: str, version: str) -> str | None:
        return "MIT" if pkg == "react" else None

    rows, unknown = _generator().table({"react": "18.3.1", "mystery": "0.1.0"}, lookup)

    assert "| `react` | 18.3.1 | MIT |" in rows
    assert "| `mystery` | 0.1.0 | UNKNOWN |" in rows
    assert unknown and "mystery@0.1.0" in unknown[0]


CLOSURE_FIXTURE = """\
lockfileVersion: '9.0'

importers:

  apps/ui:
    dependencies:
      '@scope/pkg':
        specifier: ^1.2.0
        version: 1.2.3(react@18.3.1)
      react:
        specifier: ^18.3.1
        version: 18.3.1
    devDependencies:
      vite:
        specifier: ^5.0.0
        version: 5.4.0

  packages/other:
    dependencies:
      zod:
        specifier: ^3.0.0
        version: 3.25.0

packages:

  '@scope/pkg@1.2.3':
    resolution: {integrity: sha512-x}

  react@18.3.1:
    resolution: {integrity: sha512-y}

  loose-envify@1.4.0:
    resolution: {integrity: sha512-z}

  js-tokens@4.0.0:
    resolution: {integrity: sha512-w}

  vite@5.4.0:
    resolution: {integrity: sha512-v}

  zod@3.25.0:
    resolution: {integrity: sha512-u}

snapshots:

  '@scope/pkg@1.2.3(react@18.3.1)':
    dependencies:
      react: 18.3.1

  react@18.3.1:
    dependencies:
      loose-envify: 1.4.0

  loose-envify@1.4.0:
    dependencies:
      js-tokens: 4.0.0

  js-tokens@4.0.0: {}

  vite@5.4.0: {}

  zod@3.25.0: {}
"""


def test_generator_walks_the_production_closure_transitively():
    closure = _generator().production_closure(CLOSURE_FIXTURE)

    assert closure == [
        ("@scope/pkg", "1.2.3"),
        ("js-tokens", "4.0.0"),
        ("loose-envify", "1.4.0"),
        ("react", "18.3.1"),
    ]
    names = {name for name, _ in closure}
    assert "vite" not in names, "devDependencies are not distributed"
    assert "zod" not in names, "another workspace's dependencies are not this bundle"


def test_generator_counts_an_inline_empty_snapshot_as_its_own_entry():
    # `js-tokens@4.0.0: {}` is a leaf written inline; if the parser skipped it, its (empty) block
    # would be attributed to `loose-envify` and the leaf would vanish from the closure.
    graph = _generator().snapshot_graph(CLOSURE_FIXTURE)

    assert graph["js-tokens@4.0.0"] == {}
    assert graph["loose-envify@1.4.0"] == {"js-tokens": "4.0.0"}


def test_generator_closure_matches_the_repository_lockfile():
    """The real tree: §6 must contain the generated closure, so this is the size the gate reads."""
    lock = (REPO / "pnpm-lock.yaml").read_text(encoding="utf-8")
    closure = _generator().production_closure(lock)

    assert len(closure) > 100, "direct dependencies alone were 46; the closure is much larger"
    assert len(set(closure)) == len(closure), "closure rows must be unique"
