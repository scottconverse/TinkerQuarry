"""Probe the saved-design archive contract against a native document.

Builds a design directory by hand (meta.json + mesh.stl + thumb.png + part.sc),
then exercises the pinned DesignStore.export_bytes / import_bytes to see exactly
what survives. No repo files are touched; everything happens in a temp dir.

Run:  python archive_probe.py
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import zipfile
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ["TQ_RESOLVER_REPO"]) / "packages" / "engine" / "src"
sys.path.insert(0, str(SRC))

from kimcad.design_store import _DESIGN_FILES, DesignStore  # noqa: E402


def main() -> int:
    print(f"_DESIGN_FILES = {_DESIGN_FILES}")
    with tempfile.TemporaryDirectory(prefix="kimcad-archive-probe-") as td:
        root = Path(td) / "designs"
        d = root / "abcd1234"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(
            json.dumps({"id": "abcd1234", "name": "plate", "created_at": "2026-12-01T00:00:00+00:00",
                        "object_type": "plate", "gate_status": "pass"}),
            encoding="utf-8",
        )
        (d / "mesh.stl").write_bytes(b"solid p\nendsolid p\n")
        (d / "thumb.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        native = d / "part.sc"
        native.write_bytes(b'{"format":"solidcraft-sc","version":76}\n')

        store = DesignStore(root)
        blob = store.export_bytes("abcd1234")
        assert blob is not None
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            names = sorted(z.namelist())
        print(f"design dir before export: {sorted(p.name for p in d.iterdir())}")
        print(f"archive members:         {names}")
        print(f"native doc in archive:   {'part.sc' in names}")

        ok = store.import_bytes(blob, "imp1")
        imported = sorted(p.name for p in (root / "imp1").iterdir())
        print(f"import ok:               {ok}")
        print(f"design dir after import: {imported}")
        print(f"native doc after import: {'part.sc' in imported}")

        # A native-only design (no mesh) cannot round-trip at all.
        d2 = root / "nativeonly"
        d2.mkdir()
        (d2 / "meta.json").write_text(json.dumps({"id": "nativeonly", "name": "n"}), encoding="utf-8")
        (d2 / "part.sc").write_bytes(b"{}")
        blob2 = store.export_bytes("nativeonly")
        with zipfile.ZipFile(io.BytesIO(blob2)) as z:
            print(f"native-only archive members: {sorted(z.namelist())}")
        print(f"native-only import ok:   {store.import_bytes(blob2, 'imp2')}")
        print(f"native-only dir after import exists: {(root / 'imp2').exists()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
