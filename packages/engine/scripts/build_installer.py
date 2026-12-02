"""Stage 11 Slice 11.5 — build the Windows installer (stdlib only, like fetch_tools.py).

Stages ``dist/staging/`` as the EXACT tree the installer lays down, then compiles
``installer/kimcad.iss`` with the pinned Inno Setup into
``dist/TinkerQuarry-Setup-<version>.exe``:

    staging/
      python/            the python.org EMBEDDABLE CPython (pinned URL + SHA-256)
      site-packages/     pip install --target of requirements.lock + kimcad itself
      config/            the shipped templates (default.yaml; local.yaml is per-user)
      library/           the OpenSCAD include library the prompts reference
      tools/             OpenSCAD + OrcaSlicer (reuses the repo's fetched copies;
                         falls back to scripts/fetch_tools.py), each carrying its own
                         licence text beside the binary, plus PrintProof3D and its text
      kimcad_launcher.py the entry point (sets KIMCAD_INSTALL_ROOT in-process)

The launcher contract: the Start-Menu shortcut runs
``{app}\\python\\pythonw.exe "{app}\\kimcad_launcher.py"`` — no console, no compiled
stub, no ``._pth`` surgery (the launcher owns sys.path + the env switch).

Run from the repo root, inside the dev venv:  ``python scripts/build_installer.py``
(``--stage-only`` skips the Inno compile; ``--skip-pip`` reuses an existing
site-packages staging for fast iteration).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
STAGING = DIST / "staging"

# The sibling module is imported by path-based loaders (tests) as well as run as a script, so
# make this directory importable rather than relying on the caller's sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tool_licences import (  # noqa: E402  (after the sys.path insert)
    TOOL_LICENCES,
    ensure_licence,
    licence_texts,
    missing_licence_message,
)

# The EXACT interpreter the test suite proved (the dev venv is 3.13.13) — pinned.
# Bump policy (11.5-audit FINDING-005): bump ONLY together with the dev venv (rebuild it,
# run the full suite green, then update URL + SHA here in the same commit) — the installer
# must never ship an interpreter line the suite hasn't proven.
PY_EMBED_URL = "https://www.python.org/ftp/python/3.13.13/python-3.13.13-embed-amd64.zip"
PY_EMBED_SHA256 = "8766a8775746235e23cf5aee5027ab1060bb981d93110577adcf3508aa0cbd55"

# 11.5-audit FINDING-001 + beta-gate BG-E002/E003: the RELEASE strip — EXACT top-level
# names (matched on the entry's stem, so "py" can never swallow "pydantic"), the dev/build
# toolchain that rides in via requirements.lock but has no business in a release. Blanket:
# every *.pth and *.whl goes too (the launcher owns sys.path; nothing shipped needs a pth
# hook). Enforced by assertion, and verify_install exercises the survivors (trimesh/scipy/
# manifold/slicing) so an over-strip fails loudly.
RELEASE_STRIP_NAMES = frozenset({
    "pytest", "_pytest", "py", "pluggy", "iniconfig", "coverage", "ruff", "pygments",
    "pip", "wheel", "pip_audit", "bin", "setuptools", "_distutils_hack", "pkg_resources",
})


def _strip_stem(entry_name: str) -> str:
    """The package stem of a site-packages entry: 'ruff-0.5.0.dist-info' -> 'ruff',
    'py.py' -> 'py', 'Pygments-2.18.dist-info' -> 'pygments'."""
    base = entry_name.lower()
    for suffix in (".dist-info", ".py", ".exe"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    return base.split("-")[0]

# The pinned Inno Setup compiler (installed once on the build box; jrsoftware.org's
# installer for 6.7.3, sha256 4d11e8050b6185e0d49bd9e8cc661a7a59f44959a621d31d11033124c4e8a7b0).
ISCC_DEFAULT = Path(r"C:\kimcad-ci-tools\innosetup6\ISCC.exe")


def _version() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert m, "pyproject.toml must declare the version"
    return m.group(1)


def _download_verified(url: str, sha256: str, dest: Path) -> None:
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha256:
        print(f"  cached: {dest.name}")
        return
    print(f"  downloading {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as r:
        data = r.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != sha256:
        raise RuntimeError(f"SHA-256 mismatch for {url}: expected {sha256}, got {actual}")
    dest.write_bytes(data)
    print(f"  sha256 ok ({sha256[:12]}…)")


def stage_python() -> None:
    print("python: staging the embeddable runtime …")
    cache = DIST / "cache" / "python-embed.zip"
    _download_verified(PY_EMBED_URL, PY_EMBED_SHA256, cache)
    target = STAGING / "python"
    if target.exists():
        shutil.rmtree(target)
    with zipfile.ZipFile(cache) as zf:
        zf.extractall(target)
    # The stock ._pth stays untouched (python313.zip + '.'): the launcher owns sys.path.
    assert (target / "pythonw.exe").exists()


def stage_site_packages(skip_pip: bool) -> None:
    target = STAGING / "site-packages"
    if skip_pip and target.exists():
        print("site-packages: reusing existing staging (--skip-pip)")
        return
    print("site-packages: pip install --target (requirements.lock + kimcad) …")
    if target.exists():
        shutil.rmtree(target)
    lockfile = ROOT / "requirements.lock"
    if lockfile.exists():
        wheel_target = [
            "--platform", "win_amd64",
            "--implementation", "cp",
            "--python-version", "3.13",
            "--abi", "cp313",
            "--only-binary", ":all:",
        ]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, suffix=".txt") as f:
            filtered_lock = Path(f.name)
            for line in lockfile.read_text(encoding="utf-8").splitlines():
                if line.strip().lower().startswith("proxy-tools=="):
                    continue
                f.write(line + "\n")
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
                 *wheel_target, "--no-deps", "-r", str(filtered_lock)],
                check=True,
            )
        finally:
            filtered_lock.unlink(missing_ok=True)
        # proxy-tools is pure Python but source-only on PyPI, so it cannot be resolved in
        # pip's foreign-platform wheel mode. Install it without deps after the platform
        # sensitive wheels have been pinned to CPython 3.13.
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
             "--no-deps", "proxy-tools==0.1.0"],
            check=True,
        )
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
             "--no-deps", "--upgrade", "--ignore-requires-python", str(ROOT)],
            check=True,
        )
    else:
        print("  requirements.lock missing; installing from pyproject dependencies")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
             str(ROOT)],
            check=True,
        )
    # The installed app is a RELEASE: the dev/test toolchain has no business in it.
    for p in list(target.iterdir()):
        name = p.name.lower()
        if _strip_stem(p.name) in RELEASE_STRIP_NAMES or name.endswith((".pth", ".whl")):
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
    for cache_dir in target.rglob("__pycache__"):
        shutil.rmtree(cache_dir, ignore_errors=True)
    for pyc in target.rglob("*.pyc"):
        pyc.unlink(missing_ok=True)
    # ENFORCED, not promised (the 11.5 audit caught a cosmetic strip; the beta gate caught
    # its blind spots): nothing strippable may remain at the top level.
    leftovers = [
        p.name for p in target.iterdir()
        if _strip_stem(p.name) in RELEASE_STRIP_NAMES or p.name.lower().endswith((".pth", ".whl"))
    ]
    assert not leftovers, f"release strip incomplete: {leftovers}"
    wrong_abi = [
        str(p.relative_to(target)) for p in target.rglob("*.pyd")
        if ".cp312-" in p.name.lower()
    ]
    assert not wrong_abi, f"staged Python 3.13 runtime received incompatible extension wheels: {wrong_abi}"
    cache_leftovers = [str(p.relative_to(target)) for p in target.rglob("__pycache__")]
    assert not cache_leftovers, f"release staging kept Python cache folders: {cache_leftovers[:5]}"


def stage_licences() -> None:
    """Ship the project licence AND the third-party notices.

    ``LICENSE`` alone is not enough: the installer bundles OpenSCAD, OrcaSlicer and
    PrintProof3D plus a Python runtime and a compiled SPA, and ``THIRD_PARTY_LICENSES.md`` is
    the reviewed record of those components' licences. It used to live only in the repository,
    so a shipped build carried the GPL text with no notice file for anything it bundles.
    ``verify_staged_licences()`` (run by the build's staging smoke) is what proves it landed.
    """
    shutil.copy2(ROOT / "LICENSE", STAGING / "LICENSE")
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", STAGING / "THIRD_PARTY_LICENSES.md")


# The two licence files every shipped payload must contain.
REQUIRED_LICENCE_FILES = ("LICENSE", "THIRD_PARTY_LICENSES.md")
# Native engines staged under tools/<dir>/, and the notice marker each must be named by.
STAGED_TOOL_NOTICES = {
    "openscad": "OpenSCAD",
    "orcaslicer": "OrcaSlicer",
    "printproof3d": "PrintProof3D",
}


def verify_staged_licences() -> None:
    """Fail the build when the staged tree cannot account for what it ships.

    Three structural conditions (no legal judgement): both licence files exist, the notices file
    names every native engine actually staged under ``tools/``, and each of those engines carries
    its OWN licence text beside its binary — GPL-2.0-or-later (OpenSCAD) and AGPL-3.0 (OrcaSlicer)
    require the text to travel with the distribution, so "the notices file mentions it" is not
    enough. Called from ``smoke_staging`` so it runs on every build rather than when someone
    remembers."""
    missing = [n for n in REQUIRED_LICENCE_FILES if not (STAGING / n).is_file()]
    assert not missing, f"staged payload is missing licence files: {missing}"
    notices = (STAGING / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8", errors="replace")
    unnamed = [
        marker
        for tool, marker in STAGED_TOOL_NOTICES.items()
        if (STAGING / "tools" / tool).exists() and marker not in notices
    ]
    assert not unnamed, (
        "THIRD_PARTY_LICENSES.md does not name every staged native engine: "
        f"{unnamed} — add a §3 notice entry before shipping"
    )
    textless = [
        tool
        for tool in STAGED_TOOL_NOTICES
        if (STAGING / "tools" / tool).exists()
        and not licence_texts(STAGING / "tools" / tool)
    ]
    assert not textless, " ".join(
        missing_licence_message(tool, STAGING / "tools" / tool) for tool in textless
    )


def stage_payload() -> None:
    print("payload: config/, library/, the launcher, the licences …")
    for name in ("config", "library"):
        src = ROOT / name
        dst = STAGING / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    # local.yaml is the USER overlay — never shipped (paths.user_config_path puts it
    # under %LOCALAPPDATA% for installed apps).
    (STAGING / "config" / "local.yaml").unlink(missing_ok=True)
    shutil.copy2(ROOT / "installer" / "kimcad_launcher.py", STAGING / "kimcad_launcher.py")
    stage_licences()


# Slice 11.7: the PrintProof3D validation engine reached STABLE v0.6.2 (2026-06-23) —
# the ROADMAP's bundling gate is met, so a default install gets the real overhang/bridge/
# bed-adhesion validation, not gate-only. The wrapper already degrades gracefully if the
# binary is absent or misbehaves, so bundling can't destabilize the install.
PP3D_URL = "https://github.com/scottconverse/PrintProof3D/releases/download/v0.6.2/printproof3d.exe"
PP3D_SHA256 = "52be1f844646a33b0aec1ea1fa7121c4b7abefeb0fac9ae987fe95c8ab50b1b6"


def stage_printproof3d() -> None:
    print("printproof3d: staging the validation engine (v0.6.2, pinned) …")
    cache = DIST / "cache" / "printproof3d.exe"
    _download_verified(PP3D_URL, PP3D_SHA256, cache)
    target = STAGING / "tools" / "printproof3d"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(cache, target / "printproof3d.exe")
    # The release publishes only .exe assets, so the MIT text comes from the pinned tag file
    # rather than from the download. It ships beside the binary like the other engines'.
    licence = ensure_licence("printproof3d", target)
    print(f"  licence: {licence.name} ({licence.stat().st_size} bytes)")


def stage_tools() -> None:
    print("tools: OpenSCAD + OrcaSlicer …")
    target = STAGING / "tools"
    repo_tools = ROOT / "tools"
    needed = ("openscad", "orcaslicer")
    if all((repo_tools / n).exists() for n in needed):
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        for n in needed:
            shutil.copytree(repo_tools / n, target / n)
            # A fetched tree already carries the text (fetch_tools.py guarantees it); a tree
            # copied from elsewhere gets the pinned one, and verify_staged_licences() is what
            # proves the payload ends up with it.
            licence = ensure_licence(n, target / n)
            print(f"  licence: {n}/{licence.name} ({licence.stat().st_size} bytes)")
        print("  reused the repo's fetched, checksum-pinned copies")
        return
    # Fresh build box: fetch into the repo first (the pinned fetcher), then re-run.
    subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_tools.py")], check=True)
    stage_tools()


def smoke_staging() -> None:
    """The staged tree must IMPORT and report the right version under the EMBEDDED
    python (not the dev venv) before an installer is built from it, and it must carry the
    licence files for everything it ships."""
    verify_staged_licences()
    print("smoke: the staged tree under the embedded interpreter …")
    out = subprocess.run(
        [str(STAGING / "python" / "python.exe"), str(STAGING / "kimcad_launcher.py"),
         "--version"],
        capture_output=True, text=True, timeout=120,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    expected = f"kimcad {_version()}"
    if out.returncode != 0 or out.stdout.strip() != expected:
        raise RuntimeError(
            f"staging smoke failed: rc={out.returncode} out={out.stdout!r} err={out.stderr[-500:]!r}"
        )
    print(f"  ok: {out.stdout.strip()}")


def compile_installer(iscc: Path) -> Path:
    version = _version()
    print(f"inno: compiling TinkerQuarry-Setup-{version}.exe …")
    if not iscc.exists():
        raise RuntimeError(
            f"Inno Setup compiler not found at {iscc} - install the pinned 6.7.3 there "
            "(or pass --iscc)."
        )
    # 11.5-audit FINDING-006: an explicit numeric quad for Windows VersionInfo (the file
    # properties dialog) — PEP 440 pre-release tags don't belong in a Win32 version.
    quad_match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    quad = ".".join(quad_match.groups()) + ".0" if quad_match else "0.0.0.0"
    subprocess.run(
        [str(iscc), f"/DAppVersion={version}", f"/DAppVersionQuad={quad}",
         f"/DStagingDir={STAGING}", f"/O{DIST}", str(ROOT / "installer" / "kimcad.iss")],
        check=True,
    )
    out = DIST / f"TinkerQuarry-Setup-{version}.exe"
    assert out.exists(), f"Inno reported success but {out} is missing"
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    (DIST / f"TinkerQuarry-Setup-{version}.exe.sha256").write_text(sha + "\n", encoding="utf-8")
    print(f"  built {out.name} ({out.stat().st_size / 1e6:.1f} MB, sha256 {sha[:16]}…)")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage-only", action="store_true", help="stage dist/staging, skip Inno")
    ap.add_argument("--skip-pip", action="store_true", help="reuse an existing site-packages staging")
    ap.add_argument("--iscc", type=Path, default=ISCC_DEFAULT, help="path to ISCC.exe")
    args = ap.parse_args(argv)

    STAGING.mkdir(parents=True, exist_ok=True)
    stage_python()
    stage_site_packages(args.skip_pip)
    stage_payload()
    stage_tools()
    stage_printproof3d()
    smoke_staging()
    if args.stage_only:
        print("staged only (no installer) - dist/staging is ready")
        return 0
    compile_installer(args.iscc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
