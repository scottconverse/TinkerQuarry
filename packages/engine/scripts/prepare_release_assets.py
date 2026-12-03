"""KC-9 (#14) — release attestation: SHA256SUMS.txt + release-manifest.json.

Point it at the built artifact(s) and it emits, next to them,

- ``SHA256SUMS.txt``      — ``<sha256>  <filename>`` per artifact (PowerShell-verifiable);
- ``release-manifest.json`` — product/version/commit/tag, per-artifact hashes + byte sizes,
  ``unsigned_build`` (true unless ``--signed`` is passed), and an optional signing block.

Run it AFTER signing, never before: signing changes the bytes, so a checksum or manifest taken
from the unsigned file is stale and would not verify against what is published.

Engine release (historical default — engine version from pyproject, unsigned):
    python scripts/prepare_release_assets.py [dist/TinkerQuarry-Setup-<version>.exe ...]

Signed product release (what the desktop installer uses):
    python scripts/prepare_release_assets.py <installer.exe> \\
        --version 1.5.2 --tag v1.5.2 --engine-version 0.9.5 --signed \\
        --release-gate "Local: pnpm test:release passed on <commit>"

Attach all three (artifact + both attestation files) to the GitHub release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_commit(override: str | None) -> str:
    if override:
        return override
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return out.stdout.strip() if out.returncode == 0 else "unknown"
    except Exception:  # noqa: BLE001 - attestation degrades, never blocks a release build
        return "unknown"


def _engine_version() -> str:
    try:
        sys.path.insert(0, str(ROOT / "src"))
        from kimcad import __version__

        return __version__
    except Exception:  # noqa: BLE001
        return "unknown"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write SHA256SUMS.txt and release-manifest.json for release artifacts."
    )
    parser.add_argument(
        "artifacts",
        nargs="*",
        help="artifact path(s); defaults to dist/TinkerQuarry-Setup-<version>.exe",
    )
    parser.add_argument("--product", default="TinkerQuarry", help="product name")
    parser.add_argument(
        "--version",
        dest="product_version",
        help="product version to record (defaults to the installed engine version)",
    )
    parser.add_argument("--engine-version", help="engine version to record separately")
    parser.add_argument("--tag", help="release tag, e.g. v1.5.2")
    parser.add_argument(
        "--commit",
        help="source commit to record (defaults to the current git HEAD)",
    )
    parser.add_argument(
        "--signed",
        action="store_true",
        help="the artifact(s) are already code-signed and verified; records unsigned_build: false",
    )
    parser.add_argument(
        "--signing-provider",
        default="Azure Trusted Signing",
        help="signing service name recorded when --signed is passed",
    )
    parser.add_argument(
        "--signing-verified-with",
        default="signtool verify /pa /v",
        help="verification command recorded when --signed is passed",
    )
    parser.add_argument("--release-gate", help="release-gate evidence to record")
    parser.add_argument("--supersedes", help="release this one supersedes")
    parser.add_argument(
        "--altitude",
        default=(
            "software-complete beta; slicing proven in CI for the reference printers; "
            "no physical print certified yet (the beta's own job)"
        ),
        help="plain-English altitude statement",
    )
    return parser


def main(argv: list[str]) -> int:
    args = _build_parser().parse_args(argv)
    product_version = args.product_version or _engine_version()
    artifacts = [Path(a) for a in args.artifacts] or [
        ROOT / "dist" / f"TinkerQuarry-Setup-{product_version}.exe"
    ]
    missing = [a for a in artifacts if not a.exists()]
    if missing:
        print(f"ERROR: artifact(s) not found: {', '.join(str(m) for m in missing)}")
        print("Build the installer first (scripts/build_installer.py).")
        return 2

    out_dir = artifacts[0].parent
    assets = []
    sums_lines = []
    for a in artifacts:
        digest = _sha256(a)
        assets.append({"file": a.name, "sha256": digest, "bytes": a.stat().st_size})
        sums_lines.append(f"{digest}  {a.name}")
        print(f"  {a.name}: sha256={digest[:16]}…  ({a.stat().st_size:,} bytes)")

    (out_dir / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    commit = _git_commit(args.commit)
    manifest: dict[str, object] = {
        "product": args.product,
        "version": product_version,
    }
    if args.engine_version:
        manifest["engine"] = args.engine_version
    if args.tag:
        manifest["tag"] = args.tag
    manifest.update(
        {
            "build_date_utc": datetime.now(UTC).strftime("%Y-%m-%d"),
            "commit": commit,
            # Kept for consumers of the pre-1.5.1 shape; `commit` is the canonical field.
            "source_commit": commit,
            # Honesty field: only --signed (after a verified signature) flips this.
            "unsigned_build": not args.signed,
            "built_on": platform.system(),
            "altitude": args.altitude,
            "smartscreen_walkthrough": "docs/install-guide.md",
            "verify": (
                "PowerShell: Get-FileHash .\\<asset> -Algorithm SHA256  (match SHA256SUMS.txt)"
            ),
            "artifacts": assets,
        }
    )
    if args.release_gate:
        manifest["release_gate"] = args.release_gate
    if args.supersedes:
        manifest["supersedes"] = args.supersedes
    if args.signed:
        manifest["signing"] = {
            "provider": args.signing_provider,
            "digest": "SHA256",
            "authenticode_verified": True,
            "verification": f"{args.signing_verified_with} (passed at signing time)",
            "signed_sha256": [asset["sha256"] for asset in assets],
        }

    (out_dir / "release-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nWrote {out_dir / 'SHA256SUMS.txt'} and {out_dir / 'release-manifest.json'}")
    print("Attach the artifact(s) + both files to the GitHub release.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
