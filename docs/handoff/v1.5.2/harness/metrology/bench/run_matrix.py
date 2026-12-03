"""Run the 15-case benchmark matrix with the staged design specs.

Geometry cases 01-10 run three repetitions each from the case's own
build-script.json. Cases 11-13 exercise refusals, 14 is driven separately,
15 is the deterministic cold rebuild plus a parameter change.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time

CLI = os.environ["SC_CLI52"]
CASES = os.path.join(os.environ["SC_BENCHMARK_ROOT"], "cases")
WORK = os.environ["SC_MATRIX_ROOT"]
OUT = os.path.join(WORK, "matrix.json")

GEOMETRY = [
    "01-plate5",
    "02-plate8",
    "03-bracket",
    "04-enclosure",
    "05-fit",
    "06-thread",
    "07-cosmetic-thread",
    "08-loft",
    "09-assembly",
    "10-oversize-bore",
]


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest().upper()


def run(label: str, script: str, outdir: str, outs: list[str], extra: list[str] | None = None):
    os.makedirs(outdir, exist_ok=True)
    args = [CLI, "run", script]
    for name in outs:
        args += ["--out", os.path.join(outdir, name)]
    args += ["--json-out", os.path.join(outdir, "run.json")]
    if extra:
        args += extra
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            args,
            cwd=outdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
        )
        exit_code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        exit_code, timed_out = None, True
        stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    elapsed = time.perf_counter() - started
    files = {}
    for name in outs:
        path = os.path.join(outdir, name)
        if os.path.exists(path):
            files[name] = {"bytes": os.path.getsize(path), "sha256": sha256(path)}
    run_json = os.path.join(outdir, "run.json")
    result = {
        "label": label,
        "script": script,
        "command": args,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "elapsed_s": round(elapsed, 3),
        "stdout": stdout,
        "stderr": stderr,
        "files": files,
    }
    if os.path.exists(run_json):
        try:
            result["run_json"] = json.load(open(run_json, encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            result["run_json_error"] = str(exc)
    return result


def main() -> None:
    version = subprocess.run([CLI, "--version"], capture_output=True, text=True)
    out = {
        "cli": version.stdout.strip(),
        "geometry": [],
        "refusals": [],
        "determinism": {},
    }

    for case in GEOMETRY:
        for rep in (1, 2, 3):
            script = os.path.join(CASES, case, f"rep-{rep}", "build-script.json")
            outdir = os.path.join(WORK, "runs", case, f"rep-{rep}")
            out["geometry"].append(
                run(f"{case}/rep-{rep}", script, outdir, ["export.stl", "export.step"], ["--quiet", "--timings"])
            )
            print(case, rep, out["geometry"][-1]["exit_code"], out["geometry"][-1]["elapsed_s"], flush=True)

    refusal_specs = [
        ("11-negative-five", os.path.join(CASES, "11-invalid-dimensions", "build-negative-five.json")),
        ("11-zero", os.path.join(CASES, "11-invalid-dimensions", "build-zero.json")),
        ("12-unknown-command", os.path.join(CASES, "12-unknown-command-missing-sketch", "unknown-command.json")),
        ("12-missing-sketch", os.path.join(CASES, "12-unknown-command-missing-sketch", "missing-sketch.json")),
    ]
    for label, script in refusal_specs:
        outdir = os.path.join(WORK, "refusals", label)
        out["refusals"].append(run(label, script, outdir, ["probe.step"]))
        print(label, out["refusals"][-1]["exit_code"], flush=True)

    fcstd_dir = os.path.join(WORK, "refusals", "13-fcstd")
    os.makedirs(fcstd_dir, exist_ok=True)
    proc = subprocess.run(
        [CLI, "run", os.path.join(CASES, "13-unsupported-writer", "build.json"), "--out", os.path.join(fcstd_dir, "probe.fcstd")],
        cwd=fcstd_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out["refusals"].append(
        {
            "label": "13-fcstd",
            "script": os.path.join(CASES, "13-unsupported-writer", "build.json"),
            "command": [CLI, "run", "build.json", "--out", "probe.fcstd"],
            "exit_code": proc.returncode,
            "elapsed_s": None,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "files": {},
        }
    )
    print("13-fcstd", proc.returncode, flush=True)

    for cold in (1, 2, 3):
        script = os.path.join(CASES, "15-determinism", "build.json")
        outdir = os.path.join(WORK, "determinism", f"cold-{cold}")
        out["determinism"][f"cold-{cold}"] = run(
            f"15-cold-{cold}", script, outdir, ["export.stl", "export.step"], ["--quiet"]
        )
        print("cold", cold, out["determinism"][f"cold-{cold}"]["exit_code"], flush=True)

    changed = os.path.join(CASES, "15-determinism", "changed.sc")
    outdir = os.path.join(WORK, "determinism", "changed")
    out["determinism"]["changed"] = run("15-changed", changed, outdir, ["export.stl", "export.step"], ["--quiet"])
    print("changed", out["determinism"]["changed"]["exit_code"], flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(OUT, os.path.getsize(OUT), sha256(OUT))


if __name__ == "__main__":
    main()
