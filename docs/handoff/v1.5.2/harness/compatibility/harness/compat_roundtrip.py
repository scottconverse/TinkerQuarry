#!/usr/bin/env python3
"""v0.52.0 -> v0.53.0 document compatibility round trip.

Copies only. The preserved original format-75 document is hashed before and
after; every SolidCraft operation runs against a copy. Each CLI call is a new
process, so "cold reopen" is a fresh process by construction.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.environ["SC_COMPAT_ROOT"]
EXE52 = os.environ["SC_CLI52"]
EXE53 = os.environ["SC_CLI53"]
MEASURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "breadth", "harness", "measure_stl.py")
SOURCE = os.environ["SC_PLATE75"]

COPIES = os.path.join(ROOT, "copies")
EVID = os.path.join(ROOT, "evidence")
LOGS = os.path.join(EVID, "logs")
EXPORTS = os.path.join(ROOT, "exports")
for d in (COPIES, EVID, LOGS, EXPORTS):
    os.makedirs(d, exist_ok=True)

BASELINE = os.path.join(COPIES, "plate5-v052-baseline.sc")
UPGRADED = os.path.join(COPIES, "plate5-v053-format76.sc")
REVERSE = os.path.join(COPIES, "plate5-v053-format76-reverse.sc")

MANIFEST = {"source": SOURCE, "runs": [], "documents": {}, "metrics": {}}
T0 = time.time()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(path):
    if not os.path.exists(path):
        return None
    return {"path": path, "bytes": os.path.getsize(path), "sha256": sha256(path)}


def run(name, exe, args, timeout=900):
    """Run one CLI invocation in a fresh process and log it verbatim."""
    started = time.time()
    p = subprocess.Popen([exe] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = p.communicate(timeout=timeout)
        timed_out = False
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        timed_out = True
    elapsed = time.time() - started
    rec = {
        "name": name,
        "exe": exe,
        "args": args,
        "returncode": p.returncode,
        "timed_out": timed_out,
        "elapsed_s": round(elapsed, 3),
        "stdout": out.decode("utf-8", "replace"),
        "stderr": err.decode("utf-8", "replace"),
    }
    base = os.path.join(LOGS, name)
    with open(base + ".stdout.txt", "w", encoding="utf-8") as f:
        f.write(rec["stdout"])
    with open(base + ".stderr.txt", "w", encoding="utf-8") as f:
        f.write(rec["stderr"])
    with open(base + ".meta.json", "w", encoding="utf-8") as f:
        json.dump({k: rec[k] for k in rec if k not in ("stdout", "stderr")}, f, indent=2)
    MANIFEST["runs"].append({k: rec[k] for k in rec if k not in ("stdout", "stderr")})
    return rec


def parse_json(text):
    """Return the first JSON object/array in command output, or None."""
    for i, ch in enumerate(text):
        if ch in "{[":
            try:
                obj, _ = json.JSONDecoder().raw_decode(text[i:])
                return obj
            except Exception:
                continue
    return None


def eval_doc(name, exe, doc, out_json):
    rec = run(name, exe, ["eval", "--in", doc, "--json-out", out_json])
    data = None
    if os.path.exists(out_json):
        with open(out_json, encoding="utf-8-sig") as f:
            data = json.load(f)
    return rec, data


def exec_cmd(name, exe, doc, command, params=None, save=None):
    args = ["exec", "--in", doc, command]
    if params is not None:
        args.append(json.dumps(params))
    if save:
        args.extend(["--save", save])
    rec = run(name, exe, args)
    rec["json"] = parse_json(rec["stdout"])
    return rec


def export_pair(prefix, exe, doc):
    step = os.path.join(EXPORTS, prefix + ".step")
    stl = os.path.join(EXPORTS, prefix + ".stl")
    rs = exec_cmd(prefix + "-export-step", exe, doc, "file.export_step", {"path": step})
    rt = exec_cmd(prefix + "-export-stl", exe, doc, "file.export_stl",
                  {"path": stl, "chord": 0.05})
    return rs, rt, step, stl


def stl_metrics(path):
    out = path + ".measure.json"
    p = subprocess.run([sys.executable, MEASURE, path, "--json-out", out,
                        "--center", "25,25"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        return {"error": p.stdout + p.stderr, "returncode": p.returncode}
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def step_metrics(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    radii = [float(x) for x in re.findall(
        r"CYLINDRICAL_SURFACE\s*\(\s*'[^']*'\s*,\s*#\d+\s*,\s*([0-9.eE+-]+)\s*\)",
        text)]
    return {
        "bytes": os.path.getsize(path),
        "sha256": sha256(path),
        "manifold_solid_brep": len(re.findall(r"MANIFOLD_SOLID_BREP", text)),
        "advanced_brep_shape_representation": len(re.findall(
            r"ADVANCED_BREP_SHAPE_REPRESENTATION", text)),
        "product_entities": len(re.findall(r"^\s*#\d+\s*=\s*PRODUCT\s*\(", text, re.M)),
        "cylindrical_surfaces": len(re.findall(r"CYLINDRICAL_SURFACE", text)),
        "cylinder_radii": sorted(set(radii)),
        "face_count_shells": len(re.findall(r"ADVANCED_FACE\s*\(", text)),
    }


def eval_metrics(data):
    if not data:
        return None
    bodies = data.get("bodies") or []
    total = data.get("total") or {}
    return {
        "body_count": data.get("body_count"),
        "bodies": [{
            "name": b.get("name"),
            "closed": b.get("closed"),
            "faces": b.get("faces"),
            "volume_mm3": b.get("volume_mm3"),
            "bbox": b.get("bbox"),
        } for b in bodies],
        "total_volume_mm3": total.get("volume_mm3"),
        "total_faces": total.get("faces"),
        "params": [{k: p.get(k) for k in ("name", "expression", "value", "model", "error")}
                   for p in data.get("params") or []],
    }


def faces_metrics(rec):
    d = rec.get("json") or {}
    fs = d.get("faces") if isinstance(d, dict) else None
    if fs is None:
        return {"error": "no faces in output", "raw_head": rec["stdout"][:500]}
    cy = []
    for f in fs:
        c = f.get("cylinder")
        if c:
            cy.append({"index": f.get("index"), "name": f.get("name"),
                       "radius": c.get("radius"), "axis": c.get("axis"),
                       "origin": c.get("origin"), "area": f.get("area")})
    return {"face_count": len(fs), "cylinders": cy,
            "plane_normals": [f.get("plane_normal") for f in fs
                              if f.get("plane_normal") is not None]}


def fmt_of(path, exe):
    rec = run("textconv-" + os.path.basename(path).replace(".sc", ""), exe,
              ["textconv", path])
    text = rec["stdout"]
    container = re.search(r"^# SolidCraft container (\{.*\})$", text, re.M)
    design = re.search(r'"format"\s*:\s*"(solidcraft/\d+)"', text)
    return {
        "returncode": rec["returncode"],
        "container_line": container.group(1) if container else None,
        "design_format": design.group(1) if design else None,
        "text_chars": len(text),
        "stderr": rec["stderr"],
    }


def main():
    MANIFEST["source_before"] = file_info(SOURCE)
    if MANIFEST["source_before"] is None:
        raise SystemExit("preserved source missing")

    # Preserved copy, then a separate baseline working copy.
    preserved = os.path.join(COPIES, "plate5-v052-format75.sc")
    if not os.path.exists(preserved):
        shutil.copy2(SOURCE, preserved)
    shutil.copy2(preserved, BASELINE)
    MANIFEST["documents"]["preserved_format75"] = file_info(preserved)
    MANIFEST["documents"]["baseline_format75"] = file_info(BASELINE)

    # ---- v0.52 baseline, all on the copy ----
    rec, data = eval_doc("p52-baseline-eval", EXE52, BASELINE,
                         os.path.join(EVID, "p52-baseline-eval.json"))
    b52 = eval_metrics(data)
    f52 = faces_metrics(exec_cmd("p52-baseline-faces", EXE52, BASELINE, "model.faces",
                                 {"body": "Plate"}))
    rs, rt, step52, stl52 = export_pair("v052", EXE52, BASELINE)
    sm52 = stl_metrics(stl52) if os.path.exists(stl52) else {"error": "no STL"}
    pm52 = step_metrics(step52) if os.path.exists(step52) else {"error": "no STEP"}
    MANIFEST["documents"]["baseline_format75_after"] = file_info(BASELINE)
    MANIFEST["metrics"]["v052"] = {"eval": b52, "faces": f52, "stl": sm52, "step": pm52}
    MANIFEST["documents"]["v052_exports"] = {
        "step": file_info(step52), "stl": file_info(stl52)}

    # ---- v0.53 opens the 75 copy ----
    rec75, data75 = eval_doc("p53-open75-eval", EXE53, BASELINE,
                             os.path.join(EVID, "p53-open75-eval.json"))
    MANIFEST["metrics"]["v053_open75"] = {"eval": eval_metrics(data75)}
    MANIFEST["runs"][-1]["warnings_or_stderr"] = rec75["stderr"]

    # ---- v0.53 saves as the new format ----
    save = exec_cmd("p53-save-as-76", EXE53, BASELINE, "file.save_as",
                    {"path": UPGRADED, "cache": False, "overwrite": True})
    MANIFEST["save_as"] = {"returncode": save["returncode"],
                           "stdout": save["stdout"], "stderr": save["stderr"],
                           "json": save.get("json")}
    MANIFEST["documents"]["upgraded_format76"] = file_info(UPGRADED)
    MANIFEST["documents"]["baseline_after_save"] = file_info(BASELINE)
    if os.path.exists(UPGRADED):
        MANIFEST["documents"]["upgraded_textconv"] = fmt_of(UPGRADED, EXE53)

    # ---- cold reopen the 76 document in a new process ----
    rec76, data76 = eval_doc("p53-cold-reopen76-eval", EXE53, UPGRADED,
                             os.path.join(EVID, "p53-cold-reopen76-eval.json"))
    MANIFEST["metrics"]["v053_upgraded"] = {"eval": eval_metrics(data76)}
    f76 = faces_metrics(exec_cmd("p53-cold-reopen76-faces", EXE53, UPGRADED,
                                 "model.faces", {"body": "Plate"}))
    rs2, rt2, step53, stl53 = export_pair("v053", EXE53, UPGRADED)
    sm53 = stl_metrics(stl53) if os.path.exists(stl53) else {"error": "no STL"}
    pm53 = step_metrics(step53) if os.path.exists(step53) else {"error": "no STEP"}
    MANIFEST["metrics"]["v053_upgraded"]["faces"] = f76
    MANIFEST["metrics"]["v053_upgraded"]["stl"] = sm53
    MANIFEST["metrics"]["v053_upgraded"]["step"] = pm53
    MANIFEST["documents"]["v053_exports"] = {
        "step": file_info(step53), "stl": file_info(stl53)}

    # ---- reverse: v0.52 attempts the 76 document ----
    shutil.copy2(UPGRADED, REVERSE)
    MANIFEST["documents"]["reverse_copy"] = file_info(REVERSE)
    rev_eval = run("p52-open76-eval", EXE52,
                   ["eval", "--in", REVERSE, "--json-out",
                    os.path.join(EVID, "p52-open76-eval.json")])
    MANIFEST["reverse_eval"] = {
        "returncode": rev_eval["returncode"],
        "stdout": rev_eval["stdout"], "stderr": rev_eval["stderr"],
    }
    rev_tc = run("p52-textconv76", EXE52, ["textconv", REVERSE])
    MANIFEST["reverse_textconv"] = {
        "returncode": rev_tc["returncode"],
        "stdout": rev_tc["stdout"], "stderr": rev_tc["stderr"],
    }
    # Also record whether v0.52 can export from the 76 doc (a silent open would
    # let an old CLI misinterpret it); export to a path with no prior file.
    rev_exp = run("p52-export76-stl", EXE52,
                  ["exec", "--in", REVERSE, "file.export_stl",
                   json.dumps({"path": os.path.join(EXPORTS, "v052-from76.stl"),
                               "chord": 0.05})])
    MANIFEST["reverse_export"] = {
        "returncode": rev_exp["returncode"],
        "stdout": rev_exp["stdout"], "stderr": rev_exp["stderr"],
        "file_created": os.path.exists(os.path.join(EXPORTS, "v052-from76.stl")),
    }

    # Reverse, destructive case on another copy: can the old CLI save a 76
    # document it has just accepted with only a warning, and in which format?
    rev_save_in = os.path.join(COPIES, "plate5-v053-format76-reverse-save-in.sc")
    rev_save_out = os.path.join(COPIES, "plate5-v052-rewritten-from76.sc")
    shutil.copy2(UPGRADED, rev_save_in)
    rev_save = exec_cmd("p52-save-from76", EXE52, rev_save_in, "file.save_as",
                        {"path": rev_save_out, "cache": False, "overwrite": True})
    MANIFEST["reverse_save"] = {
        "returncode": rev_save["returncode"],
        "stdout": rev_save["stdout"], "stderr": rev_save["stderr"],
        "output": file_info(rev_save_out),
    }
    if os.path.exists(rev_save_out):
        MANIFEST["reverse_save"]["textconv_v052"] = fmt_of(rev_save_out, EXE52)
        MANIFEST["reverse_save"]["textconv_v053"] = fmt_of(rev_save_out, EXE53)
        rec_re, data_re = eval_doc("p53-open-p52-rewritten", EXE53, rev_save_out,
                                   os.path.join(EVID, "p53-open-p52-rewritten.json"))
        MANIFEST["reverse_save"]["v053_reopen_eval"] = eval_metrics(data_re)
        MANIFEST["reverse_save"]["v053_reopen_returncode"] = rec_re["returncode"]

    # ---- hashes at end: original must be unchanged ----
    MANIFEST["source_after"] = file_info(SOURCE)
    MANIFEST["source_unchanged"] = (
        MANIFEST["source_before"]["sha256"] == MANIFEST["source_after"]["sha256"])
    MANIFEST["preserved_copy_unchanged"] = (
        MANIFEST["documents"]["preserved_format75"]["sha256"]
        == sha256(preserved))
    MANIFEST["baseline_unchanged_by_open"] = (
        MANIFEST["documents"]["baseline_format75"]["sha256"]
        == sha256(BASELINE))
    MANIFEST["elapsed_s"] = round(time.time() - T0, 2)

    # ---- comparison ----
    def get(d, *keys):
        for k in keys:
            if d is None:
                return None
            if isinstance(k, int):
                d = d[k] if isinstance(d, list) and k < len(d) else None
            elif isinstance(d, dict):
                d = d.get(k)
            else:
                return None
        return d

    def body(bundle):
        bs = get(bundle, "eval", "bodies") or []
        return bs[0] if bs else {}

    def total(bundle):
        return get(bundle, "eval", "total_volume_mm3")

    cmp = {}
    base = MANIFEST["metrics"]["v052"]
    up = MANIFEST["metrics"]["v053_upgraded"]
    for label, path in (("volume_mm3", ("eval", "total_volume_mm3")),
                        ("body_count", ("eval", "body_count")),
                        ("faces", ("eval", "total_faces")),
                        ("bbox", ("eval", "bodies", 0, "bbox")),
                        ("closed", ("eval", "bodies", 0, "closed")),
                        ("stl_volume", ("stl", "signed_volume_mm3")),
                        ("stl_bbox", ("stl", "bbox")),
                        ("stl_closed", ("stl", "closed")),
                        ("stl_triangles", ("stl", "triangles")),
                        ("stl_canonical", ("stl", "canonical_geometry_sha256")),
                        ("step_radii", ("step", "cylinder_radii")),
                        ("step_solids", ("step", "manifold_solid_brep")),
                        ("step_products", ("step", "product_entities"))):
        a = get(base, *path)
        b = get(up, *path)
        cmp[label] = {"v052": a, "v053": b, "equal": a == b}
    cmp["cylinder_radius"] = {
        "v052": [c["radius"] for c in get(base, "faces", "cylinders") or []],
        "v053": [c["radius"] for c in get(up, "faces", "cylinders") or []],
    }
    cmp["cylinder_radius"]["equal"] = (
        cmp["cylinder_radius"]["v052"] == cmp["cylinder_radius"]["v053"])
    MANIFEST["comparison"] = cmp

    with open(os.path.join(EVID, "compat-manifest.json"), "w", encoding="utf-8") as f:
        json.dump(MANIFEST, f, indent=2)
    print(json.dumps({k: MANIFEST[k] for k in
                      ("documents", "comparison", "source_unchanged",
                       "preserved_copy_unchanged", "baseline_unchanged_by_open",
                       "elapsed_s")}, indent=2))


if __name__ == "__main__":
    main()
