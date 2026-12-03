"""Run the 30 geometry cases at the producer's 0.05 mm chord."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time

CLI = os.environ["SC_CLI52"]
CASES = os.path.join(os.environ["SC_BENCHMARK_ROOT"], "cases")
WORK = os.environ["SC_MATRIX_ROOT"]
OUT = os.path.join(WORK, "matrix-0.05.json")
GEOMETRY = [
    "01-plate5", "02-plate8", "03-bracket", "04-enclosure", "05-fit",
    "06-thread", "07-cosmetic-thread", "08-loft", "09-assembly", "10-oversize-bore",
]


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest().upper()


def main() -> None:
    out = []
    for case in GEOMETRY:
        for rep in (1, 2, 3):
            script = os.path.join(CASES, case, f"rep-{rep}", "build-script.json")
            outdir = os.path.join(WORK, "runs-0.05", case, f"rep-{rep}")
            os.makedirs(outdir, exist_ok=True)
            stl = os.path.join(outdir, "export.stl")
            step = os.path.join(outdir, "export.step")
            started = time.perf_counter()
            proc = subprocess.run(
                [CLI, "run", script, "--out", stl, "--out", step, "--chord", "0.05", "--quiet"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            record = {
                "label": f"{case}/rep-{rep}",
                "exit_code": proc.returncode,
                "elapsed_s": round(time.perf_counter() - started, 3),
                "stderr": proc.stderr,
                "stl": {"bytes": os.path.getsize(stl), "sha256": sha256(stl)} if os.path.exists(stl) else None,
                "step": {"bytes": os.path.getsize(step), "sha256": sha256(step)} if os.path.exists(step) else None,
            }
            out.append(record)
            print(record["label"], record["exit_code"], record["elapsed_s"], flush=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"runs": out}, fh, indent=2)
        fh.write("\n")
    print(OUT, os.path.getsize(OUT))


if __name__ == "__main__":
    main()
