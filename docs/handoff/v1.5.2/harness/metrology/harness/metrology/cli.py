"""Command line entry point for the plate metrology harness.

Subcommands:
  selftest  build synthetic fixtures and verify the harness against them
  measure   measure a set of cases defined in a JSON config
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .crosscheck import crosscheck_stl
from .env import environment, harness_hashes
from .printproof import run_validate_model
from .spec import ANALYTIC, ENVELOPE_MM, TOLERANCE
from .step import measure_step
from .stl import analyse_stl

HARNESS_VERSION = "1.2.1"


def measure_case(case: dict, printproof: dict | None, outdir: str | None = None) -> dict:
    cid = case["id"]
    dia = float(case["diameter_mm"])
    result = {
        "id": cid,
        "diameter_nominal_mm": dia,
        "artifacts": {},
        "stl": None,
        "trimesh_crosscheck": None,
        "step": None,
        "printproof3d": None,
    }
    reasons = []

    stl_path = case.get("stl")
    if stl_path:
        result["artifacts"]["stl"] = stl_path
        result["stl"] = analyse_stl(stl_path, dia)
        result["trimesh_crosscheck"] = crosscheck_stl(stl_path)
        for check, ok in result["stl"]["checks"].items():
            if not ok:
                reasons.append(f"STL check failed: {check}")
    else:
        reasons.append("STL artifact not supplied")

    step_path = case.get("step")
    if step_path:
        result["artifacts"]["step"] = step_path
        result["step"] = measure_step(step_path, dia)
        for check, ok in result["step"]["checks"].items():
            if ok is False:
                reasons.append(f"STEP check failed: {check}")
            elif ok is None:
                reasons.append(f"STEP check not established: {check}")
    else:
        reasons.append("STEP artifact not supplied")

    if printproof and stl_path:
        raw_path = None
        if outdir:
            raw_path = str(Path(outdir) / f"{cid}.printproof3d.json")
        result["printproof3d"] = run_validate_model(
            printproof["exe"],
            stl_path,
            printproof["printer"],
            printproof["material"],
            workdir=printproof.get("workdir"),
            raw_output_path=raw_path,
        )
    elif printproof:
        result["printproof3d"] = {
            "ran": False,
            "status": "not_attempted",
            "note": "No STL artifact was supplied to validate.",
        }

    stl_ok = bool(result["stl"] and result["stl"]["passed"])
    step_ok = bool(result["step"] and result["step"]["passed"])
    if not stl_path or not step_path:
        overall = "INCOMPLETE"
    elif stl_ok and step_ok:
        overall = "PASS"
    else:
        overall = "FAIL"
    result["verdict"] = {
        "stl": "PASS" if stl_ok else ("FAIL" if result["stl"] else "NOT MEASURED"),
        "step": "PASS" if step_ok else ("FAIL" if result["step"] else "NOT MEASURED"),
        "printproof3d": (
            "reported"
            if result["printproof3d"] and result["printproof3d"].get("ran")
            else "not reported"
        ),
        "overall": overall,
        "reasons": reasons,
    }
    return result


def run_measure(config_path: str, outdir: str) -> dict:
    cfg = json.loads(Path(config_path).read_text())
    root = Path(__file__).resolve().parent.parent
    env = environment(
        (cfg.get("printproof3d") or {}).get("exe"),
        (cfg.get("printproof3d") or {}).get("repo"),
    )
    results = {
        "harness": {
            "version": HARNESS_VERSION,
            "root": str(root),
            "file_sha256": harness_hashes(root),
        },
        "environment": env,
        "spec": {
            "analytic_volumes_mm3": {str(k): v["volume_mm3"] for k, v in ANALYTIC.items()},
            "envelope_mm": list(ENVELOPE_MM),
            "tolerances": TOLERANCE,
            "tolerances_stated_by_assignment": ["diameter_mm", "volume_relative"],
            "tolerances_harness_choice": ["envelope_mm", "bore_center_mm"],
        },
        "cases": [],
        "not_performed": cfg.get("not_performed", []),
    }
    outdir_p = Path(outdir)
    outdir_p.mkdir(parents=True, exist_ok=True)
    for case in cfg["cases"]:
        results["cases"].append(measure_case(case, cfg.get("printproof3d"), outdir))
    (outdir_p / "metrology-results.json").write_text(json.dumps(results, indent=2))
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="metrology")
    sub = ap.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("selftest", help="run synthetic self-test")
    st.add_argument("--outdir", default="./self-test")

    ms = sub.add_parser("measure", help="measure cases from a config file")
    ms.add_argument("--config", required=True)
    ms.add_argument("--outdir", required=True)

    sb = sub.add_parser("selftest-breadth", help="run the breadth self-test")
    sb.add_argument("--outdir", default="./self-test-breadth")

    br = sub.add_parser("breadth", help="measure breadth cases from a config file")
    br.add_argument("--config", required=True)
    br.add_argument("--outdir", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        from .selftest import run_selftest

        out = run_selftest(Path(args.outdir))
        (Path(args.outdir)).mkdir(parents=True, exist_ok=True)
        (Path(args.outdir) / "selftest.json").write_text(json.dumps(out, indent=2))
        print(json.dumps(out, indent=2))
        return 0 if out["ok"] else 1
    if args.cmd == "measure":
        res = run_measure(args.config, args.outdir)
        print(json.dumps({c["id"]: c["verdict"] for c in res["cases"]}, indent=2))
        return 0
    if args.cmd == "selftest-breadth":
        from .breadth_selftest import run_selftest as run_breadth_selftest

        out = run_breadth_selftest(Path(args.outdir))
        print(
            json.dumps(
                {
                    "ok": out["ok"],
                    "cases": [
                        {
                            "id": c["id"],
                            "verdict": c["verdict"]["overall"],
                            "checks": c["checks"],
                        }
                        for c in out["cases"]
                    ],
                },
                indent=2,
            )
        )
        return 0 if out["ok"] else 1
    if args.cmd == "breadth":
        from .breadth import run_breadth

        res = run_breadth(args.config, args.outdir)
        print(json.dumps({c["id"]: c["verdict"] for c in res["cases"]}, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
