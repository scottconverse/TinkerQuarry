"""Stage 11 Slice 11.5 — the installer build pipeline's contracts (no Inno, no network:
the REAL build + install + verify ran on the build box and is recorded in the slice
commit; these pin the pieces CI can check on every run)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_build_script_version_matches_pyproject():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_installer", ROOT / "scripts" / "build_installer.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    declared = re.search(
        r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
        re.MULTILINE,
    ).group(1)
    assert mod._version() == declared
    # The embeddable pin matches the dev interpreter line the suite proves (3.13.x).
    assert "/3.13." in mod.PY_EMBED_URL
    assert re.fullmatch(r"[0-9a-f]{64}", mod.PY_EMBED_SHA256)


def test_iss_requires_the_version_and_staging_as_defines():
    """The Inno script must REFUSE to compile without the build script's /D defines —
    that's how the single-source rule survives into the installer."""
    text = (ROOT / "installer" / "kimcad.iss").read_text(encoding="utf-8")
    assert "#ifndef AppVersion" in text and "#error" in text
    assert "#ifndef StagingDir" in text
    assert "{#AppVersion}" in text  # the version is consumed, never written
    # The shortcut contract: pythonw (no console) + the launcher.
    assert r"python\pythonw.exe" in text
    assert "kimcad_launcher.py" in text


def test_launcher_sets_the_seam_before_any_kimcad_import():
    """The launcher contract paths.py states: KIMCAD_INSTALL_ROOT is set AND
    site-packages is pathed BEFORE any `import kimcad` runs — verified structurally on
    the module AST (min line numbers, BG-E005), so a refactor that reorders any of the
    three fails here."""
    src = (ROOT / "installer" / "kimcad_launcher.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    env_lines: list[int] = []
    syspath_lines: list[int] = []
    kimcad_import_lines: list[int] = []
    for node in ast.walk(tree):
        seg = ast.get_source_segment(src, node) or ""
        if isinstance(node, ast.Subscript) and "KIMCAD_INSTALL_ROOT" in seg:
            env_lines.append(node.lineno)
        if isinstance(node, ast.Call) and "sys.path.insert" in seg.split("(")[0]:
            syspath_lines.append(node.lineno)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if any(n.startswith("kimcad") for n in names):
                kimcad_import_lines.append(node.lineno)
    assert env_lines, "the launcher must set KIMCAD_INSTALL_ROOT"
    assert syspath_lines, "the launcher must path site-packages"
    assert kimcad_import_lines, "the launcher must import kimcad"
    assert min(env_lines) < min(kimcad_import_lines), "env must precede the kimcad import"
    assert min(syspath_lines) < min(kimcad_import_lines), "sys.path must precede the kimcad import"


def test_every_runtime_dep_is_in_the_lock():
    """BG-E007: a pyproject runtime dep missing from requirements.lock ships a BROKEN
    artifact (the staging installs the lock + kimcad --no-deps) — caught here, on every
    run, not at the next manual build."""
    import tomllib

    py = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    lock_names = {
        line.split("==")[0].strip().lower().replace("_", "-")
        for line in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines()
        if "==" in line
    }
    missing = []
    for dep in py["project"]["dependencies"]:
        name = re.split(r"[><=!;\[ ]", dep.strip(), maxsplit=1)[0].lower().replace("_", "-")
        if name and name not in lock_names:
            missing.append(name)
    assert missing == [], f"pyproject runtime deps missing from requirements.lock: {missing}"


def test_lock_bundles_both_connector_extras_symmetrically():
    """ENG-001: the installer is batteries-included — it must ship BOTH optional connector
    extras so every supported printer works out of the box, not Bambu-only. The lock once
    carried `bambulabs-api` (the `bambu` extra) but not `pyserial` (the `serial` extra), so a
    Marlin/Ender USB user — installing the SAME official build — hit a "pip install pyserial"
    wall the app's own framing says shouldn't exist. This tripwire fails if either extra's
    top-level package drops out of requirements.lock, locking the symmetry in."""
    lock_names = {
        line.split("==")[0].strip().lower().replace("_", "-")
        for line in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines()
        if "==" in line
    }
    for pkg in ("bambulabs-api", "pyserial"):
        assert pkg in lock_names, (
            f"{pkg} missing from requirements.lock — the connector-extra asymmetry is back (ENG-001)"
        )


def test_verify_install_sends_the_session_token_on_the_design_post():
    """Clean-machine finding (2026-06-15): scripts/verify_install.py POSTed /api/design with no
    X-KimCad-Session header, so the per-boot session-token guard (#31/KC-26) 403'd it and the
    verifier could never reach ALL GREEN against a real `kimcad web` server.

    WALK-3 (2026-07-20) changed WHERE the token comes from, not whether it is sent. It used to be
    scraped out of the served page's meta tag; the page no longer carries the token (it runs no
    JavaScript, so serving it a live bearer credential would give the secret away for nothing).
    The verifier now hands the token to the child in TINKERQUARRY_DEV_TOKEN and echoes that —
    the same mechanism the shipped desktop app uses (src-tauri/src/cmd/engine.rs:132-153). The
    2026-06-15 finding therefore stays closed, by a path that matches the real product."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "verify_install", ROOT / "scripts" / "verify_install.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    h = mod._session_headers("abc123tok")
    assert h["X-KimCad-Session"] == "abc123tok"
    assert h["Content-Type"] == "application/json"

    # The token must reach the child process, and must NOT be scraped from the page any more.
    text = (ROOT / "scripts" / "verify_install.py").read_text(encoding="utf-8")
    assert "TINKERQUARRY_DEV_TOKEN" in text, "verify_install must hand the engine a known token"
    assert "kimcad-session-token" not in text, (
        "verify_install is scraping the token out of the page again; the page no longer carries it"
    )


def test_verify_install_covers_the_five_contracts():
    text = (ROOT / "scripts" / "verify_install.py").read_text(encoding="utf-8")
    for marker in ("--version", "/api/health", "openscad", "/api/design", "LOCALAPPDATA"):
        assert marker in text, f"verify_install lost its {marker} check"


# --- TASK-9: the shipped payload carries the third-party notices -------------------------------


def _build_installer_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_installer_for_tests", ROOT / "scripts" / "build_installer.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage_licences_ships_the_third_party_notices(tmp_path, monkeypatch):
    """The installer used to stage LICENSE only. A shipped build then carried the GPL text with
    no notice file for OpenSCAD, OrcaSlicer, PrintProof3D, the Python runtime or the SPA."""
    mod = _build_installer_module()
    engine_root = tmp_path / "engine"
    staging = tmp_path / "staging"
    engine_root.mkdir()
    staging.mkdir()
    (engine_root / "LICENSE").write_text("GPL-2.0-only\n", encoding="utf-8")
    (engine_root / "THIRD_PARTY_LICENSES.md").write_text("## 3. External engines\n", encoding="utf-8")
    monkeypatch.setattr(mod, "ROOT", engine_root)
    monkeypatch.setattr(mod, "STAGING", staging)

    mod.stage_licences()

    assert (staging / "LICENSE").is_file()
    assert (staging / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8").startswith("## 3.")


def test_verify_staged_licences_requires_both_files_and_tool_notices(tmp_path, monkeypatch):
    mod = _build_installer_module()
    staging = tmp_path / "staging"
    tools = staging / "tools" / "openscad"
    tools.mkdir(parents=True)
    (tools / "COPYING").write_text("GPL-2.0 text\n", encoding="utf-8")
    (staging / "LICENSE").write_text("GPL-2.0-only\n", encoding="utf-8")
    notices = staging / "THIRD_PARTY_LICENSES.md"
    notices.write_text("OpenSCAD\nOrcaSlicer\nPrintProof3D\n", encoding="utf-8")
    monkeypatch.setattr(mod, "STAGING", staging)

    mod.verify_staged_licences()  # complete tree: clean

    notices.unlink()
    with pytest.raises(AssertionError, match="missing licence files"):
        mod.verify_staged_licences()

    notices.write_text("PrintProof3D only\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="does not name every staged native engine"):
        mod.verify_staged_licences()


def test_verify_staged_licences_requires_each_tool_to_carry_its_licence_text(
    tmp_path, monkeypatch
):
    """Naming the engine in the notices file does not discharge a copyleft text obligation:
    GPL-2.0-or-later (OpenSCAD) and AGPL-3.0 (OrcaSlicer) require the text to ship with it."""
    mod = _build_installer_module()
    staging = tmp_path / "staging"
    (staging / "tools" / "orcaslicer").mkdir(parents=True)
    (staging / "tools" / "orcaslicer" / "orca-slicer.exe").write_bytes(b"MZ")
    (staging / "LICENSE").write_text("GPL-2.0-only\n", encoding="utf-8")
    (staging / "THIRD_PARTY_LICENSES.md").write_text(
        "OpenSCAD\nOrcaSlicer\nPrintProof3D\n", encoding="utf-8"
    )
    monkeypatch.setattr(mod, "STAGING", staging)

    with pytest.raises(AssertionError, match="carries no licence text"):
        mod.verify_staged_licences()

    (staging / "tools" / "orcaslicer" / "LICENSE.txt").write_text("AGPL-3.0\n", encoding="utf-8")
    mod.verify_staged_licences()


def test_stage_tools_adds_the_pinned_licence_text_when_the_copy_lacks_it(
    tmp_path, monkeypatch
):
    mod = _build_installer_module()
    root = tmp_path / "engine"
    for tool in ("openscad", "orcaslicer"):
        (root / "tools" / tool).mkdir(parents=True)
        (root / "tools" / tool / "engine.exe").write_bytes(b"MZ")
    (root / "tools" / "orcaslicer" / "LICENSE.txt").write_text("AGPL-3.0\n", encoding="utf-8")
    staging = tmp_path / "staging"
    monkeypatch.setattr(mod, "ROOT", root)
    monkeypatch.setattr(mod, "STAGING", staging)
    ensured: list[str] = []

    def fake_ensure(tool, tool_dir, **kwargs):
        ensured.append(tool)
        dest = tool_dir / ("COPYING" if tool == "openscad" else "LICENSE.txt")
        if not dest.exists():
            dest.write_text("GPL-2.0 text\n", encoding="utf-8")
        return dest

    monkeypatch.setattr(mod, "ensure_licence", fake_ensure)

    mod.stage_tools()

    assert ensured == ["openscad", "orcaslicer"], "every staged engine gets its text checked"
    assert (staging / "tools" / "orcaslicer" / "LICENSE.txt").is_file()
    assert (staging / "tools" / "openscad" / "COPYING").is_file()


def test_stage_printproof3d_ships_its_mit_text(tmp_path, monkeypatch):
    mod = _build_installer_module()

    def fake_download(url, sha256, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"MZ")

    def fake_ensure(tool, target, **kwargs):
        assert tool == "printproof3d"
        (target / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        return target / "LICENSE"

    monkeypatch.setattr(mod, "DIST", tmp_path / "dist")
    monkeypatch.setattr(mod, "STAGING", tmp_path / "staging")
    monkeypatch.setattr(mod, "_download_verified", fake_download)
    monkeypatch.setattr(mod, "ensure_licence", fake_ensure)

    mod.stage_printproof3d()

    target = tmp_path / "staging" / "tools" / "printproof3d"
    assert (target / "printproof3d.exe").is_file()
    assert (target / "LICENSE").is_file()
    assert "MIT" in (target / "LICENSE").read_text(encoding="utf-8")


# --- the licence-text manifest (scripts/tool_licences.py) -------------------------------------


def _tool_licences_module():
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location(
        "tool_licences_for_tests", ROOT / "scripts" / "tool_licences.py"
    )
    mod = importlib.util.module_from_spec(spec)
    # dataclass() resolves its string annotations through sys.modules[cls.__module__].
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_every_staged_tool_has_a_pinned_licence_text():
    mod = _build_installer_module()
    licences = _tool_licences_module()

    for tool in mod.STAGED_TOOL_NOTICES:
        spec = licences.TOOL_LICENCES[tool]
        assert re.fullmatch(r"[0-9a-f]{64}", spec.sha256), f"{tool}: digest must be pinned"
        assert spec.url.startswith("https://"), f"{tool}: the text must come from https"
        assert spec.filename.lower() in licences.LICENCE_TEXT_NAMES
        assert spec.license_id, f"{tool}: record what the text actually licenses"


def test_download_licence_refuses_a_text_that_changed_upstream(tmp_path):
    licences = _tool_licences_module()

    class Response:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    with pytest.raises(RuntimeError, match="changed"):
        licences.download_licence(
            "printproof3d", tmp_path, urlopen=lambda url, timeout=0: Response(b"other text")
        )

    pinned = b"MIT License\n\nCopyright (c) 2026\n"
    import hashlib

    body = Response(pinned)
    licences.TOOL_LICENCES["printproof3d"] = licences.ToolLicence(
        filename="LICENSE",
        url="https://example.invalid/LICENSE",
        sha256=hashlib.sha256(pinned).hexdigest(),
        license_id="MIT",
    )
    dest = licences.download_licence(
        "printproof3d", tmp_path, urlopen=lambda url, timeout=0: body
    )
    assert dest.name == "LICENSE" and dest.read_bytes() == pinned


def test_stage_payload_calls_the_licence_stage():
    # Structural guard: deleting the call would silently return to LICENSE-only staging.
    text = (ROOT / "scripts" / "build_installer.py").read_text(encoding="utf-8")
    assert "stage_licences()" in text
    assert "verify_staged_licences()" in text


def test_the_engine_ships_a_third_party_notice_file():
    notices = ROOT / "THIRD_PARTY_LICENSES.md"
    assert notices.is_file(), "the file build_installer stages must exist in the engine payload"
    text = notices.read_text(encoding="utf-8")
    for marker in ("OpenSCAD", "OrcaSlicer", "PrintProof3D"):
        assert marker in text, f"THIRD_PARTY_LICENSES.md no longer names {marker}"
