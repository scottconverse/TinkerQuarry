"""Print the `THIRD_PARTY_LICENSES.md` §6 tables for what the front end actually ships.

Why this exists: §6 used to be maintained by hand while ``scripts/license_scan.py`` refused to
look at npm at all, so a dependency could ship in the compiled bundle with no notice entry and
the gate still said PASS. The gate now FAILS on any production package the section does not name
with its exact backticked package name. This script produces the tables from the two
authoritative inputs:

* WHICH packages (and which versions): ``pnpm-lock.yaml`` — the ``apps/ui`` importer for the
  direct dependencies, and the lockfile's ``snapshots`` graph for the transitive PRODUCTION
  closure that the other 46 rows never covered. (Direct-only was the first version of this
  table and it understated the bundle: every package the direct dependencies pull in ships in
  the compiled SPA too.)
* WHAT license: the npm registry metadata for those exact pinned versions.

It is a mechanical record of what is distributed, not a legal opinion. Regenerate and commit the
tables whenever a front-end dependency or version changes:

    packages/engine/.venv/Scripts/python.exe scripts/npm_notices.py

Exit 0 = tables printed to stdout; exit 1 = a package has no registry license metadata (that
package needs a human to determine and record its license).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOCK_FILE = REPO / "pnpm-lock.yaml"
DEFAULT_IMPORTER = "apps/ui"


def importer_dependencies(lock_text: str, importer: str = DEFAULT_IMPORTER) -> dict[str, str]:
    """``{package: pinned version}`` for one importer's ``dependencies`` in a pnpm lockfile
    (lockfileVersion 9.0 layout). Peer-suffixes (``6.3.1(react@18.3.1)``) are stripped: the
    version before the first ``(`` is the package's own version, which is what the registry
    lookup needs. A missing importer raises ``ValueError`` rather than returning ``{}`` — an
    empty table would silently satisfy the gate."""
    lines = lock_text.splitlines()
    marker = f"  {importer}:"
    if marker not in lines:
        raise ValueError(f"{importer} is not an importer in the lockfile")
    start = lines.index(marker)
    deps: dict[str, str] = {}
    section = None
    name = None
    for line in lines[start + 1 :]:
        if re.match(r"^  \S", line):  # next importer
            break
        header = re.match(r"^    (\w+):$", line)
        if header:
            section = header.group(1)
            continue
        if section != "dependencies":
            continue
        key = re.match(r"^      '?([^':]+)'?:$", line)
        if key:
            name = key.group(1)
            continue
        pinned = re.match(r"^        version: (\S+)$", line)
        if pinned and name:
            deps[name] = pinned.group(1).split("(")[0]
            name = None
    return deps


def _split_key(key: str) -> tuple[str, str]:
    """``'@ai-sdk/provider-utils@4.0.15(zod@3.25.76)'`` -> ``('@ai-sdk/provider-utils',
    '4.0.15')``. Peer suffixes name OTHER packages' versions, not this package's."""
    name, _, version = key.rpartition("@")
    return name, version.split("(")[0]


def _section_bounds(lines: list[str], header: str) -> tuple[int, int]:
    """``(start, end)`` line indexes of a top-level YAML section, end exclusive."""
    for i, line in enumerate(lines):
        if line.rstrip() != header:
            continue
        for j in range(i + 1, len(lines)):
            if lines[j] and not lines[j].startswith(" "):
                return i, j
        return i, len(lines)
    raise ValueError(f"lockfile has no '{header}' section")


def _entries(lines: list[str], start: int, end: int) -> list[tuple[str, int]]:
    """The 2-space-indented entry keys of a pnpm section, as ``(key, line_index)``.

    A leaf entry can be written inline (``'@types/node@22.0.0': {}``), so the ``{}`` form counts
    as an entry too — otherwise the previous entry would adopt its (empty) dependency block."""
    out: list[tuple[str, int]] = []
    for i in range(start, end):
        m = re.match(r"^  '?([^'\s]+)'?:(?:\s*\{\})?$", lines[i])
        if m:
            out.append((m.group(1), i))
    return out


def snapshot_graph(lock_text: str) -> dict[str, dict[str, str]]:
    """``{snapshot key: {dependency: pinned version}}`` from a v9 lockfile's ``snapshots``
    section. Snapshot keys carry peer suffixes; the values do too, so a traversal can build the
    exact key of the next node. Optional dependencies are included (they ship when present)."""
    lines = lock_text.splitlines()
    start, end = _section_bounds(lines, "snapshots:")
    entries = _entries(lines, start + 1, end)
    graph: dict[str, dict[str, str]] = {}
    for index, (key, line_index) in enumerate(entries):
        stop = entries[index + 1][1] if index + 1 < len(entries) else end
        deps: dict[str, str] = {}
        section = None
        for line in lines[line_index + 1 : stop]:
            header = re.match(r"^    (\w+):$", line)
            if header:
                section = header.group(1)
                continue
            if section in ("dependencies", "optionalDependencies"):
                dep = re.match(r"^      '?([^'\s]+)'?: (\S+)$", line)
                if dep:
                    deps[dep.group(1)] = dep.group(2)
        graph[key] = deps
    return graph


def production_closure(
    lock_text: str, importer: str = DEFAULT_IMPORTER
) -> list[tuple[str, str]]:
    """Every ``(package, version)`` the importer's PRODUCTION dependency graph reaches.

    Starts from the importer's ``dependencies`` (not devDependencies) and follows the
    ``snapshots`` graph transitively. A name with several installed versions appears once per
    version — that is the honest shape for a notices file. A dependency that resolves to a
    workspace link is skipped (those are not third-party packages)."""
    direct = importer_dependencies(lock_text, importer)
    graph = snapshot_graph(lock_text)
    # name@version -> every snapshot key with that base version (one per peer-set)
    by_base: dict[str, list[str]] = defaultdict(list)
    for key in graph:
        name, version = _split_key(key)
        by_base[f"{name}@{version}"].append(key)

    seen: set[str] = set()
    found: set[tuple[str, str]] = set()
    stack = [f"{name}@{version}" for name, version in direct.items()]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        keys = by_base.get(node) or ([node] if node in graph else [])
        if not keys:
            name, version = _split_key(node)
            if name and version:
                found.add((name, version))
            continue
        for key in keys:
            found.add(_split_key(key))
            for dep, spec in graph[key].items():
                if spec.startswith(("link:", "workspace:", "file:")):
                    continue
                stack.append(f"{dep}@{spec}")
    return sorted(found)


def registry_license(pkg: str, version: str, *, timeout: float = 30.0) -> str | None:
    """The registry's license field for one pinned version, or ``None`` when it declares none.
    ``license`` may be a string or ``{"type": ...}`` depending on the package's age."""
    url = f"https://registry.npmjs.org/{pkg.replace('/', '%2f')}/{version}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 - fixed https host
        data = json.load(resp)
    lic = data.get("license")
    if isinstance(lic, dict):
        lic = lic.get("type")
    return lic or None


def parallel_lookup(
    packages: Iterable[tuple[str, str]],
    lookup: Callable[[str, str], str | None] = registry_license,
    *,
    workers: int = 8,
) -> Callable[[str, str], str | None]:
    """A ``lookup`` callable backed by one parallel pass — the closure is hundreds of packages
    and the sequential version takes minutes."""
    unique = sorted(set(packages))
    cache: dict[tuple[str, str], object] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(lookup, pkg, version): (pkg, version) for pkg, version in unique}
        for future in as_completed(futures):
            key = futures[future]
            try:
                cache[key] = future.result()
            except Exception as e:  # noqa: BLE001 - reported per package by table()
                cache[key] = e

    def cached(pkg: str, version: str) -> str | None:
        value = cache[(pkg, version)]
        if isinstance(value, Exception):
            raise value
        return value  # type: ignore[return-value]

    return cached


def table(
    packages: dict[str, str] | Iterable[tuple[str, str]],
    lookup: Callable[[str, str], str | None] = registry_license,
) -> tuple[list[str], list[str]]:
    """Markdown rows in package order, plus the packages whose license could not be determined."""
    pairs = sorted(set(packages.items() if isinstance(packages, dict) else packages))
    rows: list[str] = []
    unknown: list[str] = []
    for pkg, version in pairs:
        try:
            lic = lookup(pkg, version)
        except Exception as e:  # noqa: BLE001 - a failed lookup is a finding, not a crash
            lic = None
            note = f"LOOKUP FAILED: {e}"
        else:
            note = ""
        if not lic:
            unknown.append(f"{pkg}@{version}{' — ' + note if note else ': registry declares no license'}")
            lic = "UNKNOWN"
        rows.append(f"| `{pkg}` | {version} | {lic} |")
    return rows, unknown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the §6 front-end dependency tables.")
    parser.add_argument("--lock", type=Path, default=LOCK_FILE)
    parser.add_argument("--importer", default=DEFAULT_IMPORTER)
    parser.add_argument(
        "--workers", type=int, default=8, help="parallel registry lookups (default 8)"
    )
    args = parser.parse_args(argv)
    text = args.lock.read_text(encoding="utf-8")
    direct = importer_dependencies(text, args.importer)
    closure = production_closure(text, args.importer)
    lookup = parallel_lookup(closure, workers=args.workers)
    direct_rows, direct_unknown = table(direct, lookup)
    closure_rows, closure_unknown = table(closure, lookup)
    print("### Direct dependencies")
    print()
    print("| Package | Pinned version | License |")
    print("| --- | --- | --- |")
    print("\n".join(direct_rows))
    print()
    print(f"### Full production closure ({len(closure)} packages)")
    print()
    print("| Package | Pinned version | License |")
    print("| --- | --- | --- |")
    print("\n".join(closure_rows))
    unknown = sorted(set(direct_unknown) | set(closure_unknown))
    if unknown:
        print(f"\n{len(unknown)} package(s) need a human-verified license:", file=sys.stderr)
        for item in unknown:
            print(f"  {item}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
