"""The licence text each pinned native engine must carry beside its binary.

KimCad shells out to OpenSCAD, OrcaSlicer and PrintProof3D, and all three are distributed inside
the Windows installer. Two of the three licences (GPL-2.0-or-later, AGPL-3.0) require the licence
text to accompany the binary, so "the notices file names it" is not sufficient on its own: the
text itself has to travel in the payload. This module is the single record of where each text
comes from.

Filenames are the ones the pinned upstream builds actually use — checked against the exact
release that ``fetch_tools.py`` / ``build_installer.py`` download, not guessed:

* OpenSCAD (Windows snapshot build): ``COPYING`` — GPL-2.0 with the CGAL linking exception
  preamble, from <https://github.com/openscad/openscad>.
* OrcaSlicer v2.4.0-alpha: ``LICENSE.txt``. The repository root at that tag has no extensionless
  ``LICENSE`` (it 404s), so an assumption of ``LICENSE`` would have shipped nothing.
* PrintProof3D v0.6.2: ``LICENSE`` (MIT). Its release page publishes only ``.exe`` assets, so the
  text comes from the tag's repository file rather than from the download.

Every text is pinned by SHA-256: an upstream edit fails the fetch or the build instead of
shipping a notice nobody read. Re-pin deliberately, having read the diff.

This is bookkeeping, not a legal opinion — THIRD_PARTY_LICENSES.md §3 is the review surface.
"""

from __future__ import annotations

import hashlib
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# Filenames treated as a licence text, compared lowercased. A payload that carries any of these
# counts as "the text is there"; anything else (a README, a NOTICE) does not.
LICENCE_TEXT_NAMES = (
    "copying",
    "copying.txt",
    "copying.md",
    "license",
    "license.txt",
    "license.md",
    "licence",
    "licence.txt",
    "licence.md",
)


@dataclass(frozen=True)
class ToolLicence:
    """Where one tool's licence text comes from, and what it must hash to."""

    filename: str  # the name the upstream text carries
    url: str  # pinned source of that exact text
    sha256: str  # digest of the text; a mismatch aborts the fetch/build
    license_id: str  # what §3 records, for the failure message


TOOL_LICENCES: dict[str, ToolLicence] = {
    "openscad": ToolLicence(
        filename="COPYING",
        url="https://raw.githubusercontent.com/openscad/openscad/master/COPYING",
        sha256="1805a29c3bccbc0428ce0048a1dfdeb9b1867677410e99c89c3c30932ae8c7d5",
        license_id="GPL-2.0-or-later (CGAL linking exception preamble)",
    ),
    "orcaslicer": ToolLicence(
        filename="LICENSE.txt",
        url=(
            "https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer/"
            "v2.4.0-alpha/LICENSE.txt"
        ),
        sha256="57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6",
        license_id="AGPL-3.0",
    ),
    "printproof3d": ToolLicence(
        filename="LICENSE",
        url="https://raw.githubusercontent.com/scottconverse/PrintProof3D/v0.6.2/LICENSE",
        sha256="9ee256ef67945f8380492e847e5079768e345b815a081061698460e1e6bedce2",
        license_id="MIT",
    ),
}


def licence_texts(directory: Path) -> list[Path]:
    """The non-empty licence-text files directly inside ``directory``, sorted by name.

    An empty file does not count: a zero-byte ``LICENSE`` is a placeholder, not the text."""
    if not directory.is_dir():
        return []
    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file()
        and path.name.lower() in LICENCE_TEXT_NAMES
        and path.stat().st_size > 0
    )


def find_licence_text(root: Path) -> Path | None:
    """The shallowest licence-text file anywhere under ``root``.

    A portable archive usually keeps ``COPYING``/``LICENSE`` beside the executable, but not
    always — the shallowest match is the build's own text rather than a bundled library's."""
    matches = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.name.lower() in LICENCE_TEXT_NAMES
        and path.stat().st_size > 0
    ]
    if not matches:
        return None
    return min(matches, key=lambda p: len(p.relative_to(root).parts))


def download_licence(
    tool: str, dest_dir: Path, *, urlopen=urllib.request.urlopen
) -> Path:
    """Fetch ``tool``'s pinned licence text into ``dest_dir``, verifying its digest.

    Raises ``RuntimeError`` on a digest mismatch: the text changed upstream, and shipping it
    unread is exactly the failure this pin exists to prevent."""
    spec = TOOL_LICENCES[tool]
    with urlopen(spec.url, timeout=60) as response:  # noqa: S310 - pinned https host
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec.sha256:
        raise RuntimeError(
            f"{tool}: the licence text at {spec.url} changed "
            f"(expected sha256 {spec.sha256}, got {digest}). Do not ship it unread: download it, "
            f"check the {spec.license_id} text is still correct, then re-pin TOOL_LICENCES."
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / spec.filename
    dest.write_bytes(data)
    return dest


def ensure_licence(
    tool: str,
    tool_dir: Path,
    *,
    archive_root: Path | None = None,
    urlopen=urllib.request.urlopen,
) -> Path:
    """Make sure ``tool_dir`` carries ``tool``'s licence text; return the file.

    Order: what the payload already has → what the downloaded archive carried → the pinned
    upstream text. ``archive_root`` lets a portable archive supply its own text (so a build that
    ships one is recorded verbatim); everything else falls back to the pinned file."""
    present = licence_texts(tool_dir)
    if present:
        return present[0]
    if tool not in TOOL_LICENCES:
        raise RuntimeError(
            f"{tool}: no pinned licence text is recorded for this tool. Add a TOOL_LICENCES entry "
            "(source URL + sha256 + license id) before shipping it."
        )
    if archive_root is not None:
        found = find_licence_text(archive_root)
        if found is not None:
            tool_dir.mkdir(parents=True, exist_ok=True)
            dest = tool_dir / found.name
            shutil.copy2(found, dest)
            return dest
    return download_licence(tool, tool_dir, urlopen=urlopen)


def missing_licence_message(tool: str, tool_dir: Path) -> str:
    """The one sentence a build prints when a staged tool ships without its text."""
    spec = TOOL_LICENCES.get(tool)
    wanted = spec.filename if spec else "/".join(LICENCE_TEXT_NAMES[:2])
    lic = spec.license_id if spec else "its licence"
    return (
        f"staged tool '{tool_dir.name}' carries no licence text ({lic}): expected {wanted} "
        f"beside the binary. {lic} requires the text to travel with the binary — copy it in "
        "(packages/engine/scripts/tool_licences.py records the pinned source)."
    )
