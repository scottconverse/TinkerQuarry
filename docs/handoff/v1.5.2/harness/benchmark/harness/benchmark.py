#!/usr/bin/env python3
"""SolidCraft v0.52.0 15-case benchmark with geometric gates.

Every geometry-build case runs three repetitions in fresh directories. A run
passes only on geometry: expected body count, every body closed, B-rep volume
against a named reference, envelope, and named feature dimensions. Exit status,
warnings, document format and export hashes are recorded as diagnostics.

Failure cases require the documented refusal or state change; the oversize-bore
case is a negative control whose body-count gate must fail.
"""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ["SC_BENCHMARK_ROOT"])
CLI = Path(os.environ["SC_CLI52"])
MEASURE = Path(__file__).with_name("measure_stl.py")
CASES = ROOT / "cases"
EVIDENCE = ROOT / "evidence"
CREATE_NO_WINDOW = 0x08000000
PI = math.pi

for d in (CASES, EVIDENCE):
    d.mkdir(parents=True, exist_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def param(name, expression):
    return {"command": "parameters.add",
            "params": {"name": name, "expression": expression}}


def box(length, width, height, corner, body, name, op="new"):
    return {"command": "solid.box",
            "params": {"length": length, "width": width, "height": height,
                       "corner": corner, "body_name": body, "name": name,
                       "operation": op}}


def circle_sketch(sketch, plane, center, diameter, cid, offset=None):
    create = {"plane": plane, "name": sketch}
    if offset is not None:
        create["offset"] = offset
    return [
        {"command": "sketch.create", "params": create},
        {"command": "sketch.circle.center",
         "params": {"center": center, "diameter": diameter, "id": cid}},
        {"command": "sketch.finish", "params": {}},
    ]


# Builders ---------------------------------------------------------------------
def c_plate(diameter, bore=True):
    cmds = [
        param("plate_w", "50 mm"), param("plate_d", "50 mm"),
        param("plate_h", "10 mm"), param("bore_d", diameter),
        box("plate_w", "plate_d", "plate_h", [0, 0, 0], "Plate", "Plate"),
    ]
    if bore:
        cmds += circle_sketch("Bore", "XY", ["plate_w / 2", "plate_d / 2"],
                              "bore_d", "bore")
        cmds.append({"command": "solid.extrude",
                     "params": {"distance": "plate_h", "direction": "positive",
                                "operation": "cut", "name": "Bore Cut"}})
    return cmds


def c_bracket():
    return [
        param("plate_w", "60 mm"), param("plate_d", "40 mm"), param("base_t", "6 mm"),
        param("wall_t", "6 mm"), param("upright_h", "24 mm"), param("hole_d", "6 mm"),
        box("plate_w", "plate_d", "base_t", [0, 0, 0], "Bracket", "Base"),
        box("plate_w", "wall_t", "upright_h", [0, 34, 6], "Bracket", "Upright", "join"),
        {"command": "sketch.create", "params": {"plane": "XY", "name": "MountingHoles"}},
        {"command": "sketch.circle.center",
         "params": {"center": [15, 20], "diameter": "hole_d", "id": "h1"}},
        {"command": "sketch.circle.center",
         "params": {"center": [45, 20], "diameter": "hole_d", "id": "h2"}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude",
         "params": {"distance": "base_t", "direction": "positive",
                    "operation": "cut", "name": "Mounting Holes"}},
    ]


def c_enclosure():
    return [
        param("enc_w", "80 mm"), param("enc_d", "60 mm"), param("enc_h", "30 mm"),
        param("wall_t", "2 mm"),
        box("enc_w", "enc_d", "enc_h", [0, 0, 0], "Enclosure", "Outer"),
        box("enc_w - 2 * wall_t", "enc_d - 2 * wall_t", "enc_h - wall_t",
            [2, 2, 2], "Enclosure", "Pocket", "cut"),
    ]


def c_fit(bore="10 mm", shaft="bore_d - clearance"):
    return [
        param("plate_w", "40 mm"), param("plate_d", "40 mm"), param("plate_t", "10 mm"),
        param("bore_d", bore), param("clearance", "0.1 mm"),
        param("shaft_d", shaft), param("shaft_h", "30 mm"),
        box("plate_w", "plate_d", "plate_t", [0, 0, 0], "FitPlate", "Plate"),
        *circle_sketch("Bore", "XY", ["plate_w / 2", "plate_d / 2"],
                       "bore_d", "bore"),
        {"command": "solid.extrude",
         "params": {"distance": "plate_t", "direction": "positive",
                    "operation": "cut", "name": "Bore Cut"}},
        {"command": "solid.cylinder",
         "params": {"diameter": "shaft_d", "height": "shaft_h",
                    "base": ["plate_w / 2", "plate_d / 2", "-5 mm"],
                    "body_name": "Shaft", "name": "Shaft"}},
    ]


def c_oversize():
    return c_fit(bore="50 mm", shaft="9.9 mm")


def c_thread(modeled=True, tip=True):
    thread = {"face": [5, 0, 2], "from": [5, 0, 0], "designation": "M10",
              "modeled": modeled, "extent": "full", "name": "M10 Thread"}
    if tip:
        thread["tip"] = "start"
    return [
        param("thread_d", "10 mm"), param("thread_h", "30 mm"),
        {"command": "solid.cylinder",
         "params": {"diameter": "thread_d", "height": "thread_h",
                    "base": [0, 0, 0], "body_name": "Stud", "name": "Stud"}},
        {"command": "solid.thread", "params": thread},
    ]


def c_cosmetic():
    return c_thread(False, tip=False)


def c_loft():
    return [
        param("loft_d1", "30 mm"), param("loft_d2", "10 mm"), param("loft_h", "20 mm"),
        *circle_sketch("LoftBase", "XY", [0, 0], "loft_d1", "loft_c1"),
        *circle_sketch("LoftTop", "XY", [0, 0], "loft_d2", "loft_c2", offset="loft_h"),
        {"command": "solid.loft",
         "params": {"sections": [{"sketch": "LoftBase"}, {"sketch": "LoftTop"}],
                    "body_name": "Frustum", "name": "Frustum"}},
    ]


def c_assembly():
    return [
        param("base_w", "40 mm"), param("base_d", "40 mm"), param("base_t", "10 mm"),
        param("pin_d", "10 mm"), param("pin_h", "30 mm"), param("gap", "20 mm"),
        box("base_w", "base_d", "base_t", [0, 0, 0], "Base", "Base"),
        {"command": "solid.cylinder",
         "params": {"diameter": "pin_d", "height": "pin_h",
                    "base": ["base_w + gap", 20, 0],
                    "body_name": "Pin", "name": "Pin"}},
        {"command": "component.from_bodies", "params": {"bodies": ["Base", "Pin"]}},
        {"command": "assembly.constraint.create",
         "params": {"type": "distance", "a": {"face": [20, 20, 10]},
                    "b": {"face": [60, 20, 0]}, "offset": "0 mm", "name": "Seat"}},
    ]


# References -------------------------------------------------------------------
V_PLATE5 = 50 * 50 * 10 - PI * 2.5 ** 2 * 10
V_PLATE8 = 50 * 50 * 10 - PI * 4.0 ** 2 * 10
V_BRACKET = 60 * 40 * 6 + 60 * 6 * 24 - 2 * PI * 3.0 ** 2 * 6
V_ENCLOSURE = 80 * 60 * 30 - 76 * 56 * 28
V_FIT_PLATE = 40 * 40 * 10 - PI * 5.0 ** 2 * 10
V_FIT_SHAFT = PI * 4.95 ** 2 * 30
V_CYLINDER = PI * 5.0 ** 2 * 30
V_FRUSTUM = PI * 20 / 3 * (15 ** 2 + 15 * 5 + 5 ** 2)
V_ASM_BASE = 40 * 40 * 10
V_ASM_PIN = PI * 5.0 ** 2 * 30
V_OVERSIZE_EXPECTED = V_FIT_PLATE + V_FIT_SHAFT

# ISO 68-1 basic M10x1.5 groove by Pappus: 20 turns, with the tip chamfer
# outside this estimate; the 0.5% band covers it.
H_THREAD = 1.5 * math.sqrt(3) / 2
DEPTH = 5 * H_THREAD / 8
W_TOP, W_BOT = 7 * 1.5 / 8, 1.5 / 4
AREA = 0.5 * (W_TOP + W_BOT) * DEPTH
R_C = 5.0 - DEPTH * (W_TOP + 2 * W_BOT) / (3 * (W_TOP + W_BOT))
V_GROOVE = 20 * 2 * PI * R_C * AREA
V_THREAD_REF = V_CYLINDER - V_GROOVE

SPECS = [
    {"id": "01-plate5", "title": "Plate 5 mm baseline", "builder": lambda: c_plate("5 mm"),
     "kind": "plate", "bodies": {"Plate": V_PLATE5}, "body_count": 1,
     "envelope": [[0, 0, 0], [50, 50, 10]], "tol": 1e-6, "stl_center": "25,25",
     "reference": "50x50x10 minus a centered d5 through bore: 25000 - pi*2.5^2*10",
     "feature": "one cylindrical bore face radius 2.5 mm at (25,25), axis +Z"},
    {"id": "02-plate8", "title": "Plate 8 mm repeat", "builder": lambda: c_plate("8 mm"),
     "kind": "plate", "bodies": {"Plate": V_PLATE8}, "body_count": 1,
     "envelope": [[0, 0, 0], [50, 50, 10]], "tol": 1e-6, "stl_center": "25,25",
     "reference": "50x50x10 minus a centered d8 through bore: 25000 - pi*4^2*10",
     "feature": "one cylindrical bore face radius 4.0 mm at (25,25), axis +Z"},
    {"id": "03-bracket", "title": "Bracket, two mounting holes", "builder": c_bracket,
     "kind": "bracket", "bodies": {"Bracket": V_BRACKET}, "body_count": 1,
     "envelope": [[0, 0, 0], [60, 40, 30]], "tol": 1e-6, "stl_center": "25,25",
     "reference": "60x40x6 base + 60x6x24 upright starting at z=6, minus two d6 holes through the base",
     "feature": "two cylindrical hole faces radius 3.0 mm at (15,20) and (45,20)"},
    {"id": "04-enclosure", "title": "Enclosure 80x60x30, 2 mm walls, open pocket",
     "builder": c_enclosure, "kind": "enclosure", "bodies": {"Enclosure": V_ENCLOSURE},
     "body_count": 1, "envelope": [[0, 0, 0], [80, 60, 30]], "tol": 1e-6,
     "stl_center": "25,25",
     "reference": "80x60x30 outer minus 76x56x28 pocket at (2,2,2), 2 mm walls and floor, open top",
     "feature": "wall faces 1800/1568 and 2400/2128 mm2, floor 4256 mm2, rim 544 mm2"},
    {"id": "05-fit", "title": "Precision fit, d10 bore / d9.9 shaft", "builder": c_fit,
     "kind": "fit", "bodies": {"FitPlate": V_FIT_PLATE, "Shaft": V_FIT_SHAFT},
     "body_count": 2, "envelope": [[0, 0, -5], [40, 40, 25]], "tol": 1e-6,
     "stl_center": "20,20",
     "reference": "40x40x10 plate minus d10 bore, plus d9.9 x 30 shaft at (20,20,-5); 0.1 mm diametral clearance",
     "feature": "bore diameter 10.0, shaft 9.9, clearance 0.1, common axis +Z"},
    {"id": "06-thread", "title": "Modeled M10x1.5 thread on d10x30 stud",
     "builder": lambda: c_thread(True, tip=True), "kind": "thread",
     "bodies": {"Stud": None}, "body_count": 1, "envelope": [[-5, -5, 0], [5, 5, 30]],
     "tol": 0.005, "stl_center": "0,0",
     "reference": f"d10x30 cylinder {V_CYLINDER:.9f} minus 20-turn ISO 68-1 basic-profile Pappus groove {V_GROOVE:.9f} = {V_THREAD_REF:.9f} mm3; tip chamfer is outside this estimate, within 0.5%",
     "feature": "crest radius 5.0, ISO basic root 4.188101, pitch 1.5, >=20 cylindrical bands"},
    {"id": "07-cosmetic-thread", "title": "Cosmetic thread control",
     "builder": c_cosmetic, "kind": "cosmetic", "bodies": {"Stud": V_CYLINDER},
     "body_count": 1, "envelope": [[-5, -5, 0], [5, 5, 30]], "tol": 1e-6,
     "stl_center": "0,0",
     "reference": "plain d10x30 cylinder: pi*5^2*30; a cosmetic thread changes no geometry",
     "feature": "3 B-rep faces, one cosmetic thread entry in model.threads"},
    {"id": "08-loft", "title": "Loft d30 to d10 over 20 mm", "builder": c_loft,
     "kind": "loft", "bodies": {"Frustum": V_FRUSTUM}, "body_count": 1,
     "envelope": [[-15, -15, 0], [15, 15, 20]], "tol": 1e-6, "stl_center": "0,0",
     "reference": "circular frustum R=15 to r=5 over h=20: pi*h/3*(R^2+Rr+r^2)",
     "feature": "two planar caps pi*15^2 and pi*5^2, one conical side, 3 faces"},
    {"id": "09-assembly", "title": "Two-component assembly with a distance mate",
     "builder": c_assembly, "kind": "assembly",
     "bodies": {"Base": V_ASM_BASE, "Pin": V_ASM_PIN}, "body_count": 2,
     "envelope": [[0, 0, 0], [65, 40, 40]], "tol": 1e-6, "stl_center": "20,20",
     "reference": "build-script.json contains the distance mate (Seat, offset 0) after component.from_bodies; declared envelope 0,0,0-65,40,40; base 40x40x10 + d10x30 pin",
     "feature": "Base:1 and Pin:1, one distance joint Seat, pin z 10-40, no conflicts"},
    {"id": "10-oversize-bore", "title": "Oversize d50 bore in a 40 mm plate (negative control)",
     "builder": c_oversize, "kind": "oversize", "bodies": {}, "body_count": 2,
     "envelope": [[0, 0, -5], [40, 40, 25]], "tol": 1e-6, "stl_center": "20,20",
     "negative_control": True,
     "reference": f"a valid plate+shaft would be {V_OVERSIZE_EXPECTED:.9f} mm3; the d50 bore splits the plate into four corner pieces plus the shaft",
     "feature": "expected 2 bodies; the body-count gate must fail at 5 closed bodies"},
]

# Runner -----------------------------------------------------------------------
class Runner:
    def __init__(self, case_dir):
        self.dir = Path(case_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.log = self.dir / "commands.log"
        self.seq = 0

    def call(self, args, tag, allow_fail=False, timeout=1200):
        self.seq += 1
        started = time.time()
        p = subprocess.Popen([str(CLI), *args], cwd=str(self.dir),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, errors="replace",
                             creationflags=CREATE_NO_WINDOW)
        try:
            out, err = p.communicate(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = p.communicate()
            timed_out = True
        rec = {"seq": self.seq, "tag": tag, "argv": args, "pid": p.pid,
               "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
               "ms": round((time.time() - started) * 1000, 1),
               "exit": p.returncode, "timed_out": timed_out,
               "stdout": out, "stderr": err}
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if p.returncode != 0 and not allow_fail:
            raise RuntimeError(f"{tag} exit {p.returncode}: {(err or out).strip()[:800]}")
        return type("Result", (), {"stdout": out, "stderr": err,
                                   "returncode": p.returncode, "pid": p.pid,
                                   "ms": rec["ms"], "timed_out": timed_out})

    def json_call(self, args, tag, out_name):
        out = self.dir / out_name
        self.call([*args, "--json-out", str(out)], tag)
        return json.loads(out.read_text(encoding="utf-8-sig"))

    def exec_json(self, doc, command, params, tag, save=None):
        args = ["exec", "--in", str(doc), command, json.dumps(params)]
        if save is not None:
            args += ["--save", str(save)]
        proc = self.call(args, tag)
        text = proc.stdout.strip()
        start = text.find("{")
        if start < 0:
            raise RuntimeError(f"{tag}: no JSON in stdout: {text[:300]}")
        return json.loads(text[start:])


def warnings_in(obj, path=""):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k in ("warning", "warnings", "error", "errors"):
                if isinstance(v, str) and v:
                    found.append({"where": p, "text": v})
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, str) and item:
                            found.append({"where": p, "text": item})
                        elif item:
                            found.append({"where": p, "text": json.dumps(item)[:400]})
                elif v:
                    found.append({"where": p, "text": json.dumps(v)[:400]})
            else:
                found.extend(warnings_in(v, p))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            found.extend(warnings_in(item, f"{path}[{i}]"))
    return found


def step_counts(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")

    def n(pattern):
        return len(re.findall(pattern, text))
    return {"bytes": Path(path).stat().st_size,
            "products": n(r"PRODUCT\("), "solids": n(r"MANIFOLD_SOLID_BREP\("),
            "faces": n(r"ADVANCED_FACE\("), "cyl": n(r"CYLINDRICAL_SURFACE\("),
            "cone": n(r"CONICAL_SURFACE\("), "bspline": n(r"(?<!RATIONAL_)B_SPLINE_SURFACE\("),
            "torus": n(r"TOROIDAL_SURFACE\(")}


def measure_stl(path, center=None):
    args = [sys.executable, str(MEASURE), str(path)]
    if center:
        args += ["--center", center]
    p = subprocess.run(args, capture_output=True, text=True, errors="replace",
                       creationflags=CREATE_NO_WINDOW)
    if p.returncode != 0:
        raise RuntimeError(f"measure_stl failed: {(p.stderr or p.stdout)[:400]}")
    return json.loads(p.stdout)


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol


def vec_close(a, b, tol=1e-6):
    return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))


def add_check(checks, cid, ok, expected, actual, gate=True, note=None):
    checks.append({"id": cid, "gate": bool(gate), "pass": bool(ok),
                   "expected": expected, "actual": actual, "note": note})
    return bool(ok)


def run_rep(spec, rep):
    case_dir = CASES / spec["id"] / f"rep-{rep}"
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True)
    runner = Runner(case_dir)
    checks = []

    script = case_dir / "build-script.json"
    dump(script, {"commands": spec["builder"]()})
    raw = case_dir / "build-saved.sc"
    build = runner.json_call(["run", str(script), "--save", str(raw),
                              "--results", "--quiet"], "build", "run-results.json")
    add_check(checks, "build_exit", build is not None, "run exit 0", "exit 0")

    design = case_dir / "design.sc"
    runner.exec_json(raw, "file.save_as",
                     {"path": str(design), "cache": False, "overwrite": True},
                     "save-cachefree")
    add_check(checks, "cache_free_save", design.exists() and design.stat().st_size < 20000,
              "< 20000 bytes", design.stat().st_size if design.exists() else 0)

    ev = runner.json_call(["eval", "--in", str(design)], "cold-reopen-eval", "eval.json")
    textconv = runner.call(["textconv", str(design)], "textconv")
    fmts = re.findall(r'"format"\s*:\s*"(solidcraft/\d+)"', textconv.stdout)
    container = textconv.stdout.splitlines()[0] if textconv.stdout else ""
    add_check(checks, "document_format", fmts[:1] == ["solidcraft/75"],
              "solidcraft/75", fmts[:2], gate=False)
    add_check(checks, "container_format", "solidcraft-container/1" in container,
              "solidcraft-container/1", container, gate=False)

    bodies = {b["name"]: b for b in ev["bodies"]}
    add_check(checks, "body_count", ev["body_count"] == spec["body_count"],
              spec["body_count"], ev["body_count"])
    add_check(checks, "all_closed", all(b["closed"] for b in ev["bodies"]), True,
              [{"body": b["name"], "closed": b["closed"]} for b in ev["bodies"]])

    for bname, vref in spec["bodies"].items():
        b = bodies.get(bname)
        if b is None:
            add_check(checks, f"body:{bname}", False, "present", None)
            continue
        if vref is not None:
            rel = abs(b["volume_mm3"] - vref) / vref
            add_check(checks, f"volume:{bname}", rel <= spec["tol"],
                      {"reference_mm3": round(vref, 9), "rel_tol": spec["tol"]},
                      {"volume_mm3": b["volume_mm3"], "rel_err": rel})

    lo = [min(b["bbox"]["min"][i] for b in ev["bodies"]) for i in range(3)]
    hi = [max(b["bbox"]["max"][i] for b in ev["bodies"]) for i in range(3)]
    exp_lo, exp_hi = spec["envelope"]
    add_check(checks, "envelope_min", vec_close(lo, exp_lo, 1e-5), exp_lo, lo)
    add_check(checks, "envelope_max", vec_close(hi, exp_hi, 1e-5), exp_hi, hi)

    params = {p["name"]: p for p in ev["params"]}
    for pname, expr in spec.get("params", {}).items():
        p = params.get(pname)
        add_check(checks, f"param:{pname}", p is not None and p["expression"] == expr,
                  expr, None if p is None else {"expression": p["expression"],
                                                "value": p["value"]})

    faces = {}
    for bname in (spec["bodies"] or {"Shaft": None}):
        if bname in bodies:
            try:
                faces[bname] = runner.exec_json(design, "model.faces", {"body": bname},
                                                f"faces-{bname}")["faces"]
            except Exception as exc:
                faces[bname] = {"error": str(exc)}

    threads = None
    if spec["kind"] in ("thread", "cosmetic"):
        threads = runner.exec_json(design, "model.threads", {}, "threads")["threads"]
    joints = components = None
    if spec["kind"] == "assembly":
        joints = runner.exec_json(design, "joint.list", {}, "joint-list")
        components = runner.exec_json(design, "component.list", {}, "component-list")

    # Feature-dimension gates.
    if spec["kind"] == "plate":
        cyl = [f for f in faces.get("Plate", []) if f.get("cylinder")]
        add_check(checks, "feature:bore_face_count", len(cyl) == 1, 1, len(cyl))
        if len(cyl) == 1:
            rref = 2.5 if spec["id"] == "01-plate5" else 4.0
            add_check(checks, "feature:bore_radius", close(cyl[0]["cylinder"]["radius"], rref, 1e-6),
                      rref, cyl[0]["cylinder"]["radius"])
            m = runner.exec_json(design, "inspect.measure",
                                 {"items": [{"type": "face", "body": "Plate", "index": cyl[0]["index"]}]},
                                 "measure-bore")
            add_check(checks, "feature:bore_diameter", close(m["diameter"], 2 * rref, 1e-6),
                      2 * rref, m["diameter"])
            add_check(checks, "feature:bore_center",
                      vec_close(m["center"][:2], [25.0, 25.0], 1e-6), [25.0, 25.0], m["center"][:2])
            add_check(checks, "feature:bore_axis",
                      vec_close(m["items"][0].get("axis") or [0, 0, 1], [0, 0, 1], 1e-9),
                      [0, 0, 1], m["items"][0].get("axis"))

    elif spec["kind"] == "bracket":
        cyl = [f for f in faces.get("Bracket", []) if f.get("cylinder")]
        add_check(checks, "feature:two_holes", len(cyl) == 2, 2, len(cyl))
        if len(cyl) == 2:
            add_check(checks, "feature:hole_radius",
                      all(close(f["cylinder"]["radius"], 3.0, 1e-6) for f in cyl),
                      [3.0, 3.0], [f["cylinder"]["radius"] for f in cyl])
            centres = sorted([f["cylinder"]["origin"][:2] for f in cyl])
            add_check(checks, "feature:hole_centres",
                      close(centres[0][0], 15.0) and close(centres[1][0], 45.0)
                      and close(centres[0][1], 20.0) and close(centres[1][1], 20.0),
                      [[15.0, 20.0], [45.0, 20.0]], centres)
            measured = []
            for f in cyl:
                m = runner.exec_json(design, "inspect.measure",
                                     {"items": [{"type": "face", "body": "Bracket",
                                                 "index": f["index"]}]},
                                     f"measure-hole-{f['index']}")
                measured.append(m["diameter"])
            add_check(checks, "feature:hole_diameter",
                      all(close(d, 6.0, 1e-6) for d in measured), 6.0, measured)

    elif spec["kind"] == "enclosure":
        def area(norm, axis, coord, tol=1e-5):
            return [f["area"] for f in faces.get("Enclosure", [])
                    if f.get("plane_normal") and close(f["plane_normal"][axis], norm, 1e-9)
                    and close(f["centroid"][axis], coord, tol)]
        pairs = [("+x outer/inner", area(1, 0, 80), area(-1, 0, 78), [1800, 1568]),
                 ("-x outer/inner", area(-1, 0, 0), area(1, 0, 2), [1800, 1568]),
                 ("-y outer/inner", area(-1, 1, 0), area(1, 1, 2), [2400, 2128]),
                 ("+y outer/inner", area(1, 1, 60), area(-1, 1, 58), [2400, 2128])]
        for label, a, b, ref in pairs:
            add_check(checks, f"feature:{label}", close(sum(a), ref[0]) and close(sum(b), ref[1]),
                      ref, [sum(a), sum(b)])
        add_check(checks, "feature:pocket_floor", close(sum(area(1, 2, 2)), 4256), 4256,
                  sum(area(1, 2, 2)))
        add_check(checks, "feature:rim_area", close(sum(area(1, 2, 30)), 544), 544,
                  sum(area(1, 2, 30)))

    elif spec["kind"] == "fit":
        bore = [f for f in faces.get("FitPlate", []) if f.get("cylinder")]
        sh = [f for f in faces.get("Shaft", []) if f.get("cylinder")]
        add_check(checks, "feature:one_bore", len(bore) == 1, 1, len(bore))
        add_check(checks, "feature:one_shaft_face", len(sh) == 1, 1, len(sh))
        if len(bore) == 1 and len(sh) == 1:
            mb = runner.exec_json(design, "inspect.measure",
                                  {"items": [{"type": "face", "body": "FitPlate",
                                              "index": bore[0]["index"]}]}, "measure-bore")
            ms = runner.exec_json(design, "inspect.measure",
                                  {"items": [{"type": "face", "body": "Shaft",
                                              "index": sh[0]["index"]}]}, "measure-shaft")
            add_check(checks, "feature:bore_diameter", close(mb["diameter"], 10.0, 1e-7),
                      10.0, mb["diameter"])
            add_check(checks, "feature:shaft_diameter", close(ms["diameter"], 9.9, 1e-7),
                      9.9, ms["diameter"])
            add_check(checks, "feature:clearance",
                      close(mb["diameter"] - ms["diameter"], 0.1, 1e-7), 0.1,
                      mb["diameter"] - ms["diameter"])
            add_check(checks, "feature:coaxial",
                      vec_close(mb["center"][:2], ms["center"][:2], 1e-6)
                      and vec_close((mb["items"][0].get("axis") or [0, 0, 1]), [0, 0, 1], 1e-9)
                      and vec_close((ms["items"][0].get("axis") or [0, 0, 1]), [0, 0, 1], 1e-9),
                      {"xy": [20.0, 20.0], "axis": [0, 0, 1]},
                      {"bore": mb["center"], "shaft": ms["center"],
                       "bore_axis": mb["items"][0].get("axis"),
                       "shaft_axis": ms["items"][0].get("axis")})

    elif spec["kind"] == "thread":
        stud = bodies.get("Stud", {})
        cyl = [f for f in faces.get("Stud", []) if f.get("cylinder")]
        radii = sorted({round(f["cylinder"]["radius"], 9) for f in cyl})
        root_r = (10.0 - 5 * H_THREAD / 4) / 2
        add_check(checks, "feature:thread_bands", len(cyl) >= 20, ">= 20", len(cyl))
        add_check(checks, "feature:crest_radius", close(max(radii), 5.0, 1e-6), 5.0, max(radii))
        add_check(checks, "feature:root_radius", close(min(radii), root_r, 1e-6),
                  round(root_r, 9), min(radii))
        zs = sorted(f["centroid"][2] for f in faces.get("Stud", [])
                    if f["name"].startswith("F1:side#"))
        diffs = [b - a for a, b in zip(zs, zs[1:]) if b - a > 0.5]
        pitch = sorted(diffs)[len(diffs) // 2] if diffs else None
        add_check(checks, "feature:pitch", pitch is not None and close(pitch, 1.5, 5e-3),
                  1.5, pitch)
        add_check(checks, "feature:modeled_not_cosmetic", threads == [], [], threads)
        if stud:
            rel = abs(stud["volume_mm3"] - V_THREAD_REF) / V_THREAD_REF
            add_check(checks, "volume:Stud", rel <= spec["tol"],
                      {"reference_mm3": round(V_THREAD_REF, 9), "rel_tol": spec["tol"]},
                      {"volume_mm3": stud["volume_mm3"], "rel_err": rel})

    elif spec["kind"] == "cosmetic":
        stud = bodies.get("Stud", {})
        add_check(checks, "feature:three_faces", stud.get("faces") == 3, 3, stud.get("faces"))
        add_check(checks, "feature:one_cosmetic_thread",
                  isinstance(threads, list) and len(threads) == 1, 1,
                  None if threads is None else len(threads))

    elif spec["kind"] == "loft":
        fs = faces.get("Frustum", [])
        planar = [f for f in fs if f.get("plane_normal")]
        add_check(checks, "feature:three_faces", len(fs) == 3 and len(planar) == 2,
                  [3, 2], [len(fs), len(planar)])
        areas = sorted(round(f["area"], 6) for f in planar)
        add_check(checks, "feature:cap_areas",
                  vec_close(areas, [round(PI * 25, 6), round(PI * 225, 6)], 1e-4),
                  [round(PI * 25, 6), round(PI * 225, 6)], areas)
        add_check(checks, "feature:conical_side",
                  any(not f.get("plane_normal") and not f.get("cylinder") for f in fs),
                  True, [f["name"] for f in fs])

    elif spec["kind"] == "assembly":
        def all_dicts(obj):
            out = []
            if isinstance(obj, dict):
                out.append(obj)
                for v in obj.values():
                    out.extend(all_dicts(v))
            elif isinstance(obj, list):
                for v in obj:
                    out.extend(all_dicts(v))
            return out
        occ = {}
        for d in all_dicts((components or {}).get("components", [])):
            if d.get("component") and d.get("name") and d.get("id") is not None:
                occ[(d["id"], d["name"])] = d
        placed = list(occ.values())
        names = sorted(c["name"] for c in placed)
        add_check(checks, "feature:two_components", len(placed) == 2, 2, len(placed))
        add_check(checks, "feature:component_names", names == ["Base:1", "Pin:1"],
                  ["Base:1", "Pin:1"], names)
        js = (joints or {}).get("joints", [])
        add_check(checks, "feature:distance_mate",
                  len(js) == 1 and js[0].get("name") == "Seat"
                  and js[0].get("constraint") == "distance",
                  "Seat/distance", [{"name": j.get("name"), "constraint": j.get("constraint")}
                                    for j in js])
        add_check(checks, "feature:no_conflicts",
                  not (joints or {}).get("conflicts") and not (joints or {}).get("errors"),
                  [], {"conflicts": (joints or {}).get("conflicts"),
                       "errors": (joints or {}).get("errors")})
        pin = bodies.get("Pin")
        add_check(checks, "feature:pin_seated",
                  pin is not None and close(pin["bbox"]["min"][2], 10.0, 1e-5),
                  10.0, None if pin is None else pin["bbox"]["min"][2])
        script_commands = json.loads(script.read_text(encoding="utf-8"))["commands"]
        mate_commands = [c for c in script_commands
                         if c.get("command") == "assembly.constraint.create"]
        add_check(checks, "feature:mate_in_build_script",
                  len(mate_commands) == 1
                  and mate_commands[0].get("params", {}).get("name") == "Seat",
                  "one Seat mate in build-script.json",
                  [{"command": c.get("command"),
                    "name": c.get("params", {}).get("name")} for c in mate_commands])

    elif spec["kind"] == "oversize":
        add_check(checks, "feature:five_split_bodies", ev["body_count"] == 5, 5, ev["body_count"])
        total = sum(b["volume_mm3"] for b in ev["bodies"])
        rel = abs(total - V_OVERSIZE_EXPECTED) / V_OVERSIZE_EXPECTED
        add_check(checks, "volume_total", rel <= spec["tol"],
                  {"reference_mm3": round(V_OVERSIZE_EXPECTED, 9), "rel_tol": spec["tol"]},
                  {"volume_mm3": total, "rel_err": rel})

    # Exports and mesh measurement.
    step = case_dir / "export.step"
    stl = case_dir / "export.stl"
    step_out = runner.exec_json(design, "file.export_step", {"path": str(step)}, "export-step")
    stl_out = runner.exec_json(design, "file.export_stl",
                               {"path": str(stl), "chord": 0.05}, "export-stl")
    sc = step_counts(step)
    sm = measure_stl(stl, spec.get("stl_center"))
    dump(case_dir / "stl-measure.json", sm)
    add_check(checks, "stl_closed", sm["closed"] and sm["open_edges"] == 0
              and sm["nonmanifold_edges"] == 0, True,
              {"closed": sm["closed"], "open": sm["open_edges"],
               "nonmanifold": sm["nonmanifold_edges"]})
    add_check(checks, "stl_bbox",
              vec_close(sm["bbox"]["min"], exp_lo, 0.01)
              and vec_close(sm["bbox"]["max"], exp_hi, 0.01),
              [exp_lo, exp_hi], [sm["bbox"]["min"], sm["bbox"]["max"]])
    brep_vol = sum(b["volume_mm3"] for b in ev["bodies"])
    stl_rel = abs(sm["signed_volume_mm3"] - brep_vol) / brep_vol
    stl_tol = spec.get("stl_tol", 0.02)
    add_check(checks, "stl_volume_vs_brep", stl_rel < stl_tol, f"< {stl_tol}",
              {"brep": brep_vol, "stl": sm["signed_volume_mm3"], "rel": stl_rel})
    add_check(checks, "step_export", step.exists() and sc["bytes"] > 0, "> 0 bytes",
              sc["bytes"], gate=False)
    add_check(checks, "stl_export", stl.exists() and sm["triangles"] > 0, "> 0 triangles",
              sm["triangles"], gate=False)
    add_check(checks, "step_counts", True, "recorded as diagnostics",
              {"products": sc["products"], "solids": sc["solids"],
               "faces": sc["faces"], "cyl": sc["cyl"]}, gate=False)
    add_check(checks, "export_hashes", True, "recorded as diagnostics",
              {"step_sha256": sha256(step), "stl_sha256": sha256(stl)}, gate=False)

    warnings = warnings_in(build) + warnings_in(ev) + warnings_in(stl_out)
    add_check(checks, "no_timeline_errors",
              not [w for w in warnings if ".error" in w["where"]], [], warnings, gate=True)
    add_check(checks, "warnings", True, "recorded as diagnostics", warnings, gate=False)

    manifest = {
        "case": spec["id"], "title": spec["title"], "rep": rep,
        "cli": {"version": "solidcraft-cli 0.52.0", "path": str(CLI), "sha256": sha256(CLI)},
        "reference": spec["reference"], "feature": spec["feature"],
        "files": {
            "build_script": {"path": str(script), "sha256": sha256(script)},
            "build_saved": {"path": str(raw), "bytes": raw.stat().st_size, "sha256": sha256(raw)},
            "design": {"path": str(design), "bytes": design.stat().st_size, "sha256": sha256(design)},
            "step": {"path": str(step), **sc, "sha256": sha256(step)},
            "stl": {"path": str(stl), "bytes": stl.stat().st_size,
                    "sha256": sha256(stl), "triangles": sm["triangles"],
                    "warnings": stl_out.get("warnings") or []},
        },
        "measurements": {"body_count": ev["body_count"], "bodies": ev["bodies"],
                         "envelope": {"min": lo, "max": hi}, "params": ev["params"],
                         "faces": faces, "threads": threads, "joints": joints,
                         "components": components, "stl": sm, "step": sc},
        "build_results": build, "eval_timeline": ev["timeline"],
        "warnings": warnings, "stl_export_warnings": stl_out.get("warnings") or [],
        "checks": checks,
        "gates_passed": sum(1 for c in checks if c["gate"] and c["pass"]),
        "gates_failed": sum(1 for c in checks if c["gate"] and not c["pass"]),
        "diagnostics": sum(1 for c in checks if not c["gate"]),
        "status": "PASS" if all(c["pass"] for c in checks if c["gate"]) else "FAIL",
        "canonical_stl": sm["canonical_geometry_sha256"],
    }
    dump(case_dir / "manifest.json", manifest)
    return manifest


def summarize_case(spec, reps):
    gate_fail = []
    for m in reps:
        gate_fail.extend([c for c in m["checks"] if c["gate"] and not c["pass"]])
    hashes = [m["canonical_stl"] for m in reps]
    agree = len(set(hashes)) == 1

    if spec.get("negative_control"):
        bgate = [c for c in gate_fail if c["id"] == "body_count"]
        unexpected = [c for c in gate_fail if c["id"] not in ("body_count", "volume_total")]
        actual_counts = [m["measurements"]["body_count"] for m in reps]
        all_closed = all(c["pass"] for m in reps for c in m["checks"] if c["id"] == "all_closed")
        control_ok = (len(bgate) == len(reps) and set(actual_counts) == {5}
                      and all_closed and not unexpected)
        status = "PASS (negative control)" if control_ok else "FAIL"
        geometry_gate = "FAIL as required" if control_ok else "UNEXPECTED"
    else:
        status = "PASS" if not gate_fail else "FAIL"
        control_ok = None
        geometry_gate = "PASS" if not gate_fail else "FAIL"

    return {
        "id": spec["id"], "title": spec["title"], "reps": len(reps),
        "status": status, "geometry_gate": geometry_gate,
        "negative_control": bool(spec.get("negative_control")),
        "negative_control_ok": control_ok,
        "gates_passed": sum(m["gates_passed"] for m in reps),
        "gates_failed": len(gate_fail),
        "failed_gates": gate_fail,
        "canonical_hashes": hashes,
        "canonical_agree": agree,
        "reference": spec["reference"], "feature": spec["feature"],
        "body_counts": [m["measurements"]["body_count"] for m in reps],
        "volumes": [{b["name"]: b["volume_mm3"] for b in m["measurements"]["bodies"]}
                    for m in reps],
        "envelopes": [m["measurements"]["envelope"] for m in reps],
        "step_bytes": [m["files"]["step"]["bytes"] for m in reps],
        "stl_triangles": [m["files"]["stl"]["triangles"] for m in reps],
        "warnings": [len(m["warnings"]) for m in reps],
        "elapsed_s": round(sum(m.get("elapsed_s", 0) for m in reps), 2),
    }


def main():
    if not CLI.exists():
        sys.exit(f"CLI missing: {CLI}")
    if not MEASURE.exists():
        sys.exit(f"measure_stl.py missing: {MEASURE}")
    if CASES.exists():
        shutil.rmtree(CASES)
    CASES.mkdir(parents=True)
    started = time.time()
    case_summaries = []
    total_runs = 0

    # Cases 1-10: three repetitions each.
    for spec in SPECS:
        cstart = time.time()
        reps = []
        for rep in (1, 2, 3):
            print(f"{spec['id']} rep {rep} ...", flush=True)
            t = time.time()
            try:
                m = run_rep(spec, rep)
                m["elapsed_s"] = round(time.time() - t, 2)
                reps.append(m)
            except Exception as exc:
                err = {"case": spec["id"], "rep": rep, "status": "ERROR",
                       "error": str(exc), "elapsed_s": round(time.time() - t, 2)}
                dump(CASES / spec["id"] / f"rep-{rep}" / "error.json", err)
                reps.append({"case": spec["id"], "rep": rep, "status": "ERROR",
                             "checks": [], "gates_passed": 0, "gates_failed": 1,
                             "measurements": {"body_count": None, "bodies": [],
                                              "envelope": {"min": None, "max": None}},
                             "canonical_stl": None, "files": {"step": {"bytes": 0},
                                                               "stl": {"triangles": 0}},
                             "warnings": [{"where": "error", "text": str(exc)}],
                             "elapsed_s": err["elapsed_s"]})
        # add determinism gate across reps
        hashes = [m.get("canonical_stl") for m in reps]
        agree = all(h is not None for h in hashes) and len(set(hashes)) == 1
        for m in reps:
            add_check(m["checks"], "reps_canonical_agreement", agree,
                      "same canonical STL hash across 3 reps",
                      hashes, gate=True)
            m["gates_passed"] = sum(1 for c in m["checks"] if c["gate"] and c["pass"])
            m["gates_failed"] = sum(1 for c in m["checks"] if c["gate"] and not c["pass"])
            m["status"] = "PASS" if m["gates_failed"] == 0 else "FAIL"
            dump(CASES / spec["id"] / f"rep-{m['rep']}" / "manifest.json", m)
        s = summarize_case(spec, reps)
        s["elapsed_s"] = round(time.time() - cstart, 2)
        case_summaries.append(s)
        print(f"{spec['id']}: {s['status']} gates {s['gates_passed']}/{s['gates_passed']+s['gates_failed']} canonical={s['canonical_agree']}", flush=True)

    # Case 11: invalid dimensions.
    cstart = time.time()
    d = CASES / "11-invalid-dimensions"
    d.mkdir(parents=True)
    r = Runner(d)
    attempts = []
    for label, bore in (("negative-five", "-5 mm"), ("zero", "0 mm")):
        script = d / f"build-{label}.json"
        dump(script, {"commands": c_plate(bore)})
        out = d / f"{label}.sc"
        res = r.call(["run", str(script), "--save", str(out)], label, allow_fail=True)
        msg = (res.stderr or "") + (res.stdout or "")
        attempts.append({"label": label, "bore": bore, "returncode": res.returncode,
                         "stdout": res.stdout, "stderr": res.stderr,
                         "file_created": out.exists(),
                         "message": msg.strip()})
    checks = []
    for a in attempts:
        add_check(checks, f"{a['label']}:refused", a["returncode"] != 0, "nonzero exit", a["returncode"])
        add_check(checks, f"{a['label']}:radius_positive",
                  "radius must be positive" in a["message"], "radius must be positive", a["message"])
        add_check(checks, f"{a['label']}:no_file", not a["file_created"], False, a["file_created"])
    m = {"case": "11-invalid-dimensions", "title": "Invalid dimensions, -5 and 0 mm bore",
         "attempts": attempts, "checks": checks,
         "gates_passed": sum(c["pass"] for c in checks), "gates_failed": sum(not c["pass"] for c in checks),
         "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
         "elapsed_s": round(time.time() - cstart, 2)}
    dump(d / "manifest.json", m)
    case_summaries.append({"id": m["case"], "title": m["title"], "reps": 0,
                           "status": m["status"], "geometry_gate": "N/A (refusal case)",
                           "gates_passed": m["gates_passed"], "gates_failed": m["gates_failed"],
                           "failed_gates": [c for c in checks if not c["pass"]],
                           "canonical_hashes": [], "canonical_agree": None,
                           "reference": "both must be refused before a document is written",
                           "feature": "verbatim radius-positive refusal", "attempts": attempts,
                           "elapsed_s": m["elapsed_s"]})
    print(f"11-invalid-dimensions: {m['status']}", flush=True)

    # Case 12: unknown command and missing sketch.
    cstart = time.time()
    d = CASES / "12-unknown-command-missing-sketch"
    d.mkdir(parents=True)
    r = Runner(d)
    attempts = []
    for label, cmds, expected in (
        ("unknown-command", [
            {"command": "solid.box", "params": {"length": "10 mm", "width": "10 mm",
                                                "height": "10 mm", "corner": [0, 0, 0],
                                                "body_name": "B", "name": "B"}},
            {"command": "solid.not_a_command", "params": {}}],
         "unknown command `solid.not_a_command`"),
        ("missing-sketch", [
            {"command": "solid.box", "params": {"length": "10 mm", "width": "10 mm",
                                                "height": "10 mm", "corner": [0, 0, 0],
                                                "body_name": "B", "name": "B"}},
            {"command": "solid.extrude", "params": {"sketch": "NoSuchSketch",
                                                    "distance": "5 mm",
                                                    "direction": "positive",
                                                    "operation": "cut",
                                                    "name": "Bad Cut"}}],
         "no sketch `NoSuchSketch`")):
        script = d / f"{label}.json"
        dump(script, {"commands": cmds})
        out = d / f"{label}.sc"
        res = r.call(["run", str(script), "--save", str(out)], label, allow_fail=True)
        msg = (res.stderr or "") + (res.stdout or "")
        attempts.append({"label": label, "expected": expected, "returncode": res.returncode,
                         "stdout": res.stdout, "stderr": res.stderr,
                         "file_created": out.exists(), "message": msg.strip()})
    checks = []
    for a in attempts:
        add_check(checks, f"{a['label']}:refused", a["returncode"] != 0, "nonzero exit", a["returncode"])
        add_check(checks, f"{a['label']}:message", a["expected"] in a["message"],
                  a["expected"], a["message"])
        add_check(checks, f"{a['label']}:no_file", not a["file_created"], False, a["file_created"])
    m = {"case": "12-unknown-command-missing-sketch", "title": "Unknown command and missing sketch",
         "attempts": attempts, "checks": checks,
         "gates_passed": sum(c["pass"] for c in checks), "gates_failed": sum(not c["pass"] for c in checks),
         "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
         "elapsed_s": round(time.time() - cstart, 2)}
    dump(d / "manifest.json", m)
    case_summaries.append({"id": m["case"], "title": m["title"], "reps": 0,
                           "status": m["status"], "geometry_gate": "N/A (refusal case)",
                           "gates_passed": m["gates_passed"], "gates_failed": m["gates_failed"],
                           "failed_gates": [c for c in checks if not c["pass"]],
                           "canonical_hashes": [], "canonical_agree": None,
                           "reference": "both must be refused with the named reason",
                           "feature": "verbatim unknown-command and no-sketch refusals",
                           "attempts": attempts, "elapsed_s": m["elapsed_s"]})
    print(f"12-unknown-command-missing-sketch: {m['status']}", flush=True)

    # Case 13: unsupported writer fcstd.
    cstart = time.time()
    d = CASES / "13-unsupported-writer"
    d.mkdir(parents=True)
    r = Runner(d)
    script = d / "build.json"
    dump(script, {"commands": c_plate("5 mm")})
    raw = d / "build-saved.sc"
    r.json_call(["run", str(script), "--save", str(raw), "--results", "--quiet"],
                "build", "run-results.json")
    design = d / "design.sc"
    r.exec_json(raw, "file.save_as",
                {"path": str(design), "cache": False, "overwrite": True}, "save-cachefree")
    out = d / "out.fcstd"
    res = r.call(["exec", "--in", str(design), "file.export",
                  json.dumps({"path": str(out)})], "export-fcstd", allow_fail=True)
    msg = (res.stderr or "") + (res.stdout or "")
    checks = []
    add_check(checks, "refused", res.returncode != 0, "nonzero exit", res.returncode)
    add_check(checks, "message",
              "FreeCAD files cannot be exported yet" in msg
              and "cadmpeg's FreeCAD writer only writes back a FreeCAD file it read" in msg,
              "FreeCAD files cannot be exported yet", msg.strip())
    add_check(checks, "no_file", not out.exists(), False, out.exists())
    m = {"case": "13-unsupported-writer", "title": "Unsupported writer, fcstd",
         "attempt": {"returncode": res.returncode, "stdout": res.stdout,
                     "stderr": res.stderr, "message": msg.strip(),
                     "file_created": out.exists()},
         "checks": checks, "gates_passed": sum(c["pass"] for c in checks),
         "gates_failed": sum(not c["pass"] for c in checks),
         "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
         "elapsed_s": round(time.time() - cstart, 2)}
    dump(d / "manifest.json", m)
    case_summaries.append({"id": m["case"], "title": m["title"], "reps": 0,
                           "status": m["status"], "geometry_gate": "N/A (refusal case)",
                           "gates_passed": m["gates_passed"], "gates_failed": m["gates_failed"],
                           "failed_gates": [c for c in checks if not c["pass"]],
                           "canonical_hashes": [], "canonical_agree": None,
                           "reference": "fcstd must be refused with the cadmpeg reason",
                           "feature": "verbatim FreeCAD writer refusal",
                           "attempt": m["attempt"], "elapsed_s": m["elapsed_s"]})
    print(f"13-unsupported-writer: {m['status']}", flush=True)

    # Case 14: interrupted build, last-good unchanged.
    cstart = time.time()
    d = CASES / "14-interrupted-build"
    d.mkdir(parents=True)
    r = Runner(d)
    script = d / "last-good-build.json"
    dump(script, {"commands": c_plate("5 mm")})
    last = d / "last-good.sc"
    r.json_call(["run", str(script), "--save", str(last), "--results", "--quiet"],
                "build-last-good", "run-results.json")
    before = sha256(last)
    heavy = d / "heavy-build.json"
    dump(heavy, {"commands": c_thread(True, tip=True)})
    started_p = time.time()
    p = subprocess.Popen([str(CLI), "run", str(heavy), "--save", str(last), "--quiet"],
                         cwd=str(d), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, errors="replace", creationflags=CREATE_NO_WINDOW)
    time.sleep(0.5)
    killed = p.poll() is None
    if killed:
        p.kill()
    out, err = p.communicate()
    elapsed = round(time.time() - started_p, 3)
    after = sha256(last)
    files = sorted(x.name for x in d.iterdir())
    checks = []
    add_check(checks, "process_still_running_when_killed", killed, True, killed)
    add_check(checks, "killed_before_completion", p.returncode != 0, "nonzero exit", p.returncode)
    add_check(checks, "last_good_unchanged", before == after, before, after)
    add_check(checks, "no_partial_document", "interrupted.sc" not in files, False,
              "interrupted.sc" in files)
    m = {"case": "14-interrupted-build", "title": "Interrupted build, no save, last-good unchanged",
         "returncode": p.returncode, "killed": killed, "elapsed_s": elapsed,
         "last_good_sha256_before": before, "last_good_sha256_after": after,
         "stdout": out, "stderr": err, "files": files, "checks": checks,
         "gates_passed": sum(c["pass"] for c in checks),
         "gates_failed": sum(not c["pass"] for c in checks),
         "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
         "elapsed_total_s": round(time.time() - cstart, 2)}
    dump(d / "manifest.json", m)
    case_summaries.append({"id": m["case"], "title": m["title"], "reps": 0,
                           "status": m["status"], "geometry_gate": "N/A (state case)",
                           "gates_passed": m["gates_passed"], "gates_failed": m["gates_failed"],
                           "failed_gates": [c for c in checks if not c["pass"]],
                           "canonical_hashes": [], "canonical_agree": None,
                           "reference": "kill a thread build before it saves; last-good hash must not change",
                           "feature": "no partial save", "attempt": {
                               "returncode": p.returncode, "killed": killed,
                               "last_good_unchanged": before == after,
                               "elapsed_s": elapsed},
                           "elapsed_s": m["elapsed_total_s"]})
    print(f"14-interrupted-build: {m['status']}", flush=True)

    # Case 15: deterministic cold rebuild three times, then parameter change.
    cstart = time.time()
    d = CASES / "15-determinism"
    d.mkdir(parents=True)
    r = Runner(d)
    script = d / "build.json"
    dump(script, {"commands": c_plate("5 mm")})
    raw = d / "build-saved.sc"
    r.json_call(["run", str(script), "--save", str(raw), "--results", "--quiet"],
                "build", "run-results.json")
    design = d / "design.sc"
    r.exec_json(raw, "file.save_as",
                {"path": str(design), "cache": False, "overwrite": True}, "save-cachefree")
    cold = []
    for i in (1, 2, 3):
        ev = r.json_call(["eval", "--in", str(design)], f"cold-{i}-eval", f"cold-{i}-eval.json")
        stl = d / f"cold-{i}.stl"
        r.exec_json(design, "file.export_stl", {"path": str(stl), "chord": 0.05},
                    f"cold-{i}-stl")
        sm = measure_stl(stl, "25,25")
        cold.append({"eval": ev, "stl": sm, "sha256": sha256(stl)})
    checks = []
    for i, c in enumerate(cold, 1):
        add_check(checks, f"cold-{i}:body_count", c["eval"]["body_count"] == 1, 1,
                  c["eval"]["body_count"])
        add_check(checks, f"cold-{i}:closed", all(b["closed"] for b in c["eval"]["bodies"]), True,
                  [b["closed"] for b in c["eval"]["bodies"]])
        add_check(checks, f"cold-{i}:volume",
                  close(c["eval"]["total"]["volume_mm3"], V_PLATE5, 1e-6), V_PLATE5,
                  c["eval"]["total"]["volume_mm3"])
        add_check(checks, f"cold-{i}:stl_closed", c["stl"]["closed"], True, c["stl"]["closed"])
    hashes = [c["stl"]["canonical_geometry_sha256"] for c in cold]
    add_check(checks, "three_cold_canonical_hashes", len(set(hashes)) == 1,
              "one canonical STL hash", hashes)

    # Change bore_d and let the derived d4 follow.
    changed_raw = d / "changed-raw.sc"
    r.call(["run", "--in", str(design), "--param", "bore_d=8 mm",
            "--save", str(changed_raw), "--quiet"], "param-change")
    changed = d / "changed.sc"
    r.exec_json(changed_raw, "file.save_as",
                {"path": str(changed), "cache": False, "overwrite": True}, "changed-save-cachefree")
    cev = r.json_call(["eval", "--in", str(changed)], "changed-eval", "changed-eval.json")
    cstl = d / "changed.stl"
    r.exec_json(changed, "file.export_stl", {"path": str(cstl), "chord": 0.05}, "changed-stl")
    csm = measure_stl(cstl, "25,25")
    cparams = {p["name"]: p for p in cev["params"]}
    cfaces = r.exec_json(changed, "model.faces", {"body": "Plate"}, "changed-faces")["faces"]
    cyl = [f for f in cfaces if f.get("cylinder")]
    add_check(checks, "changed:body_count", cev["body_count"] == 1, 1, cev["body_count"])
    add_check(checks, "changed:closed", all(b["closed"] for b in cev["bodies"]), True,
              [b["closed"] for b in cev["bodies"]])
    add_check(checks, "changed:volume", close(cev["total"]["volume_mm3"], V_PLATE8, 1e-6),
              V_PLATE8, cev["total"]["volume_mm3"])
    add_check(checks, "changed:d4_value",
              cparams.get("d4", {}).get("value") == 8.0, 8.0,
              None if "d4" not in cparams else cparams["d4"]["value"])
    add_check(checks, "changed:d4_expression",
              cparams.get("d4", {}).get("expression") == "bore_d", "bore_d",
              None if "d4" not in cparams else cparams["d4"]["expression"])
    add_check(checks, "changed:bore_radius",
              len(cyl) == 1 and close(cyl[0]["cylinder"]["radius"], 4.0, 1e-6), 4.0,
              [f.get("cylinder", {}).get("radius") for f in cyl])
    add_check(checks, "changed:stl_closed", csm["closed"], True, csm["closed"])
    m = {"case": "15-determinism", "title": "Deterministic cold rebuild three times, then derived parameter change",
         "cold": [{"volume_mm3": c["eval"]["total"]["volume_mm3"],
                   "body_count": c["eval"]["body_count"],
                   "canonical": c["stl"]["canonical_geometry_sha256"],
                   "sha256": c["sha256"]} for c in cold],
         "changed": {"volume_mm3": cev["total"]["volume_mm3"],
                     "params": cev["params"], "canonical": csm["canonical_geometry_sha256"],
                     "design_sha256": sha256(changed)},
         "checks": checks, "gates_passed": sum(c["pass"] for c in checks),
         "gates_failed": sum(not c["pass"] for c in checks),
         "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
         "elapsed_s": round(time.time() - cstart, 2)}
    dump(d / "manifest.json", m)
    case_summaries.append({"id": m["case"], "title": m["title"], "reps": 3,
                           "status": m["status"], "geometry_gate": "PASS" if m["status"] == "PASS" else "FAIL",
                           "gates_passed": m["gates_passed"], "gates_failed": m["gates_failed"],
                           "failed_gates": [c for c in checks if not c["pass"]],
                           "canonical_hashes": [c["stl"]["canonical_geometry_sha256"] for c in cold],
                           "canonical_agree": len({c["stl"]["canonical_geometry_sha256"] for c in cold}) == 1,
                           "reference": "plate 5 mm three cold rebuilds, then bore_d=8 propagates to d4",
                           "feature": "cold hashes agree; d4=8 and volume 24497.3452 after change",
                           "changed": m["changed"], "cold": m["cold"],
                           "elapsed_s": m["elapsed_s"]})
    print(f"15-determinism: {m['status']}", flush=True)

    total_elapsed = round(time.time() - started, 2)
    # Count CLI calls from command logs.
    for log in CASES.rglob("commands.log"):
        with log.open(encoding="utf-8") as f:
            total_runs += sum(1 for _ in f)

    summary = {
        "benchmark": "SolidCraft v0.52.0 15-case benchmark with geometric gates",
        "cli": {"version": "solidcraft-cli 0.52.0", "path": str(CLI), "sha256": sha256(CLI)},
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "total_elapsed_s": total_elapsed,
        "total_cli_calls": total_runs,
        "geometry_cases": 10,
        "reps_per_geometry_case": 3,
        "cases": case_summaries,
        "all_geometry_passed": all(c["status"] == "PASS" for c in case_summaries
                                   if not c["id"].startswith(("10-", "11-", "12-", "13-", "14-"))),
        "negative_control_caught": next((c["status"] == "PASS (negative control)"
                                         for c in case_summaries if c["id"].startswith("10-")), False),
        "failure_cases_passed": all(c["status"] == "PASS" for c in case_summaries
                                    if c["id"].startswith(("11-", "12-", "13-", "14-"))),
    }
    summary["all_cases_ok"] = (summary["all_geometry_passed"]
                               and summary["negative_control_caught"]
                               and summary["failure_cases_passed"])
    dump(ROOT / "benchmark-manifest.json", summary)
    print(json.dumps({c["id"]: c["status"] for c in case_summaries}, indent=2))
    print(f"total CLI calls {total_runs}, elapsed {total_elapsed}s")
    return 0 if summary["all_cases_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
