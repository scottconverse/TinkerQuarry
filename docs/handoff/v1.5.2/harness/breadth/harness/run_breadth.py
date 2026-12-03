#!/usr/bin/env python3
"""SolidCraft v0.52.0 breadth harness.

Six cases, each in a fresh directory:
  bracket, enclosure, fit, thread, loft, assembly

Per case: build -> raw save -> cache-free save -> cold reopen in a new process ->
per-body face/measure queries -> STEP export -> STL export -> independent STL
measurement -> checks. No shell, no window; every CLI call is its own process.

Writes cases/<case>/manifest.json and prints a compact result line.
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

ROOT = Path(os.environ["SC_BREADTH_ROOT"])
CLI = Path(os.environ["SC_CLI52"])
MEASURE = Path(__file__).with_name("measure_stl.py")
CASES = ROOT / "cases"
CREATE_NO_WINDOW = 0x08000000
PI = math.pi


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def param(name, expression):
    return {"command": "parameters.add", "params": {"name": name, "expression": expression}}


def box(length, width, height, corner, body, name, op="new"):
    return {"command": "solid.box", "params": {"length": length, "width": width, "height": height,
                                                "corner": corner, "body_name": body,
                                                "name": name, "operation": op}}


def circle_sketch(sketch, plane, center, diameter, cid, offset=None):
    create = {"plane": plane, "name": sketch}
    if offset is not None:
        create["offset"] = offset
    return [
        {"command": "sketch.create", "params": create},
        {"command": "sketch.circle.center", "params": {"center": center, "diameter": diameter, "id": cid}},
        {"command": "sketch.finish", "params": {}},
    ]


def c_bracket():
    return [
        param("plate_w", "60 mm"), param("plate_d", "40 mm"), param("base_t", "6 mm"),
        param("wall_t", "6 mm"), param("upright_h", "24 mm"), param("hole_d", "6 mm"),
        box("plate_w", "plate_d", "base_t", [0, 0, 0], "Bracket", "Base"),
        box("plate_w", "wall_t", "upright_h", [0, 34, 6], "Bracket", "Upright", "join"),
        {"command": "sketch.create", "params": {"plane": "XY", "name": "MountingHoles"}},
        {"command": "sketch.circle.center", "params": {"center": [15, 20], "diameter": "hole_d", "id": "h1"}},
        {"command": "sketch.circle.center", "params": {"center": [45, 20], "diameter": "hole_d", "id": "h2"}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": "base_t", "direction": "positive",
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


def c_fit():
    return [
        param("plate_w", "40 mm"), param("plate_d", "40 mm"), param("plate_t", "10 mm"),
        param("bore_d", "10 mm"), param("clearance", "0.1 mm"),
        param("shaft_d", "bore_d - clearance"), param("shaft_h", "30 mm"),
        box("plate_w", "plate_d", "plate_t", [0, 0, 0], "FitPlate", "Plate"),
        *circle_sketch("Bore", "XY", ["plate_w / 2", "plate_d / 2"], "bore_d", "bore"),
        {"command": "solid.extrude", "params": {"distance": "plate_t", "direction": "positive",
                                                 "operation": "cut", "name": "Bore Cut"}},
        {"command": "solid.cylinder", "params": {"diameter": "shaft_d", "height": "shaft_h",
                                                  "base": ["plate_w / 2", "plate_d / 2", "-5 mm"],
                                                  "body_name": "Shaft", "name": "Shaft"}},
    ]


def c_thread(modeled=True):
    return [
        param("thread_d", "10 mm"), param("thread_h", "30 mm"),
        {"command": "solid.cylinder", "params": {"diameter": "thread_d", "height": "thread_h",
                                                  "base": [0, 0, 0], "body_name": "Stud", "name": "Stud"}},
        {"command": "solid.thread", "params": {"face": [5, 0, 2], "from": [5, 0, 0],
                                                "designation": "M10", "modeled": modeled,
                                                "extent": "full", "tip": "start",
                                                "name": "M10 Thread"}},
    ]


def c_loft():
    return [
        param("loft_d1", "30 mm"), param("loft_d2", "10 mm"), param("loft_h", "20 mm"),
        *circle_sketch("LoftBase", "XY", [0, 0], "loft_d1", "loft_c1"),
        *circle_sketch("LoftTop", "XY", [0, 0], "loft_d2", "loft_c2", offset="loft_h"),
        {"command": "solid.loft", "params": {"sections": [{"sketch": "LoftBase"}, {"sketch": "LoftTop"}],
                                              "body_name": "Frustum", "name": "Frustum"}},
    ]


def c_assembly():
    return [
        param("base_w", "40 mm"), param("base_d", "40 mm"), param("base_t", "10 mm"),
        param("pin_d", "10 mm"), param("pin_h", "30 mm"), param("gap", "20 mm"),
        box("base_w", "base_d", "base_t", [0, 0, 0], "Base", "Base"),
        {"command": "solid.cylinder", "params": {"diameter": "pin_d", "height": "pin_h",
                                                  "base": ["base_w + gap", 20, 0],
                                                  "body_name": "Pin", "name": "Pin"}},
        {"command": "component.from_bodies", "params": {"bodies": ["Base", "Pin"]}},
        {"command": "assembly.constraint.create",
         "params": {"type": "distance", "a": {"face": [20, 20, 10]},
                    "b": {"face": [60, 20, 0]}, "offset": "0 mm", "name": "Seat"}},
    ]


# Analytic references and expectations -------------------------------------------------
V_BRACKET = 60 * 40 * 6 + 60 * 6 * 24 - 2 * PI * 3.0 ** 2 * 6
V_ENCLOSURE = 80 * 60 * 30 - 76 * 56 * 28
V_FIT_PLATE = 40 * 40 * 10 - PI * 5.0 ** 2 * 10
V_FIT_SHAFT = PI * 4.95 ** 2 * 30
V_CYLINDER = PI * 5.0 ** 2 * 30
V_FRUSTUM = PI * 20 / 3 * (15 ** 2 + 15 * 5 + 5 ** 2)
V_ASM_BASE = 40 * 40 * 10
V_ASM_PIN = PI * 5.0 ** 2 * 30

CASES_DEF = {
    "bracket": {
        "commands": c_bracket(),
        "bodies": {"Bracket": V_BRACKET},
        "envelope": [[0, 0, 0], [60, 40, 30]],
        "step": {"products": 1, "solids": 1, "faces": 10, "cyl": 2},
        "params": {"plate_w": "60 mm", "plate_d": "40 mm", "base_t": "6 mm",
                   "wall_t": "6 mm", "upright_h": "24 mm", "hole_d": "6 mm"},
        "reference": "60x40x6 base + 60x6x24 upright - 2 holes d6 through the 6 mm base",
        "not_exercised": ["fillets/chamfers", "counterbores", "hole callouts"],
    },
    "enclosure": {
        "commands": c_enclosure(),
        "bodies": {"Enclosure": V_ENCLOSURE},
        "envelope": [[0, 0, 0], [80, 60, 30]],
        "step": {"products": 1, "solids": 1, "faces": 11},
        "params": {"enc_w": "80 mm", "enc_d": "60 mm", "enc_h": "30 mm", "wall_t": "2 mm"},
        "reference": "80x60x30 outer - 76x56x28 pocket, 2 mm walls, 2 mm floor, open top",
        "not_exercised": ["solid.shell command (pocket cut used instead)", "fillets", "wall thickness analysis"],
    },
    "fit": {
        "commands": c_fit(),
        "bodies": {"FitPlate": V_FIT_PLATE, "Shaft": V_FIT_SHAFT},
        "envelope": [[0, 0, -5], [40, 40, 25]],
        "step": {"products": 1, "solids": 2, "faces": 10, "cyl": 2},
        "params": {"plate_w": "40 mm", "plate_d": "40 mm", "plate_t": "10 mm",
                   "bore_d": "10 mm", "clearance": "0.1 mm",
                   "shaft_d": "bore_d - clearance", "shaft_h": "30 mm"},
        "reference": "40x40x10 plate - bore d10; shaft d9.9 x 30 coaxial, 0.1 mm diametral clearance",
        "not_exercised": ["tolerance stack/FEA", "assembly fit solve", "surface finish"],
    },
    "thread": {
        "commands": c_thread(True),
        "bodies": {"Stud": None},  # no closed-form; compare to cylinder below
        "envelope": [[-5, -5, 0], [5, 5, 30]],
        "step": {"products": 1, "solids": 1},
        "params": {"thread_d": "10 mm", "thread_h": "30 mm"},
        "reference": f"d10 x 30 cylinder = {V_CYLINDER:.9f} mm3; modeled M10x1.5 thread cuts the profile",
        "not_exercised": ["left-hand and multi-start threads", "other thread forms", "tapped holes", "thread runout ease_out"],
    },
    "loft": {
        "commands": c_loft(),
        "bodies": {"Frustum": V_FRUSTUM},
        "envelope": [[-15, -15, 0], [15, 15, 20]],
        "step": {"products": 1, "solids": 1, "faces": 3, "cone": 1},
        "params": {"loft_d1": "30 mm", "loft_d2": "10 mm", "loft_h": "20 mm"},
        "reference": "circular frustum d30 -> d10 over 20 mm, V = pi*h/3*(R^2+Rr+r^2)",
        "not_exercised": ["guide rails", "multi-section lofts", "sweep", "shell"],
    },
    "assembly": {
        "commands": c_assembly(),
        "bodies": {"Base": V_ASM_BASE, "Pin": V_ASM_PIN},
        "envelope": [[0, 0, 0], [65, 40, 40]],
        "step": {"products": 3, "solids": 2, "faces": 9, "cyl": 1},
        "params": {"base_w": "40 mm", "base_d": "40 mm", "base_t": "10 mm",
                   "pin_d": "10 mm", "pin_h": "30 mm", "gap": "20 mm"},
        "reference": "build-script.json contains the distance mate (Seat, offset 0) after component.from_bodies; declared envelope 0,0,0-65,40,40, pin z 10-40",
        "not_exercised": ["rigid/revolute joints", "joint motion", "BOM and mass properties", "assembly STEP re-import"],
    },
}

class Runner:
    def __init__(self, case_dir):
        self.dir = case_dir
        self.log = []
        self.seq = 0

    def call(self, args, tag):
        self.seq += 1
        started = time.time()
        proc = subprocess.Popen([str(CLI), *args], cwd=str(self.dir), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, errors="replace",
                                creationflags=CREATE_NO_WINDOW)
        stdout, stderr = proc.communicate()
        entry = {"seq": self.seq, "tag": tag, "argv": args, "pid": proc.pid,
                 "started_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
                 "ms": round((time.time() - started) * 1000, 1),
                 "exit": proc.returncode, "stdout": stdout, "stderr": stderr}
        (self.dir / "commands.log").open("a", encoding="utf-8").write(
            json.dumps(entry, ensure_ascii=False) + "\n")
        if proc.returncode != 0:
            raise RuntimeError(f"{tag} exit {proc.returncode}: {stderr.strip()[:500]}")
        return type("Result", (), {"stdout": stdout, "stderr": stderr,
                                   "returncode": proc.returncode, "pid": proc.pid})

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
    text = path.read_text(encoding="utf-8", errors="replace")
    def n(pattern):
        return len(re.findall(pattern, text))
    return {"bytes": path.stat().st_size,
            "products": n(r"PRODUCT\("),
            "solids": n(r"MANIFOLD_SOLID_BREP\("),
            "faces": n(r"ADVANCED_FACE\("),
            "cyl": n(r"CYLINDRICAL_SURFACE\("),
            "cone": n(r"CONICAL_SURFACE\("),
            "bspline": n(r"(?<!RATIONAL_)B_SPLINE_SURFACE\("),
            "torus": n(r"TOROIDAL_SURFACE\(")}


def measure_stl(path, center=None):
    args = [sys.executable, str(MEASURE), str(path)]
    if center:
        args += ["--center", center]
    proc = subprocess.run(args, capture_output=True, text=True, errors="replace",
                          creationflags=CREATE_NO_WINDOW)
    if proc.returncode != 0:
        raise RuntimeError(f"measure_stl failed: {proc.stderr[:300]}")
    return json.loads(proc.stdout)


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol


def vec_close(a, b, tol=1e-6):
    return all(close(x, y, tol) for x, y in zip(a, b))


def main():
    if not CLI.exists():
        sys.exit(f"CLI missing: {CLI}")
    CASES.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, spec in CASES_DEF.items():
        case_dir = CASES / name
        if case_dir.exists():
            shutil.rmtree(case_dir)
        case_dir.mkdir(parents=True)
        runner = Runner(case_dir)
        checks = []

        def chk(label, ok, expected=None, actual=None, note=None):
            checks.append({"check": label, "pass": bool(ok), "expected": expected,
                           "actual": actual, "note": note})

        script = case_dir / "build-script.json"
        script.write_text(json.dumps({"commands": spec["commands"]}, indent=1), encoding="utf-8")
        build = runner.json_call(["run", str(script), "--save", str(case_dir / "build-saved.sc"),
                                  "--results", "--quiet"], "build", "run-results.json")
        raw = case_dir / "build-saved.sc"
        chk("build exit 0 and document written", raw.exists() and raw.stat().st_size > 0,
            True, {"exists": raw.exists(), "bytes": raw.stat().st_size if raw.exists() else 0})

        design = case_dir / "design.sc"
        save = runner.exec_json(raw, "file.save_as",
                                {"path": str(design), "cache": False, "overwrite": True}, "save-cachefree")
        chk("cache-free save written", design.exists() and design.stat().st_size < 20000,
            "< 20000 bytes", design.stat().st_size if design.exists() else 0)

        # Cold reopen: eval in a new process from the saved document only.
        ev = runner.json_call(["eval", "--in", str(design)], "cold-reopen-eval", "eval.json")
        textconv = runner.call(["textconv", str(design)], "textconv")
        fmts = re.findall(r'"format"\s*:\s*"([^"]+)"', textconv.stdout)
        docformats = [f for f in fmts if re.fullmatch(r"solidcraft/\d+", f)]
        container = textconv.stdout.splitlines()[0] if textconv.stdout else ""
        chk("document design format solidcraft/75", docformats[:1] == ["solidcraft/75"],
            "solidcraft/75", docformats[:2])
        chk("container format solidcraft-container/1", "solidcraft-container/1" in container,
            "solidcraft-container/1", container)
        chk("cold reopen body count", ev["body_count"] == len(spec["bodies"]),
            len(spec["bodies"]), ev["body_count"])
        chk("all bodies closed", all(b["closed"] for b in ev["bodies"]),
            True, [{"body": b["name"], "closed": b["closed"]} for b in ev["bodies"]])

        bodies = {b["name"]: b for b in ev["bodies"]}
        for bname, vref in spec["bodies"].items():
            b = bodies.get(bname)
            if b is None:
                chk(f"body {bname} present", False, True, None)
                continue
            if vref is not None:
                rel = abs(b["volume_mm3"] - vref) / vref
                chk(f"{bname} volume vs analytic", rel < 1e-7,
                    round(vref, 9), {"volume_mm3": b["volume_mm3"], "rel_err": rel})

        lo = [min(b["bbox"]["min"][i] for b in ev["bodies"]) for i in range(3)]
        hi = [max(b["bbox"]["max"][i] for b in ev["bodies"]) for i in range(3)]
        exp_lo, exp_hi = spec["envelope"]
        chk("envelope min", vec_close(lo, exp_lo, 1e-5), exp_lo, lo)
        chk("envelope max", vec_close(hi, exp_hi, 1e-5), exp_hi, hi)

        params = {p["name"]: p for p in ev["params"]}
        for pname, expr in spec["params"].items():
            p = params.get(pname)
            chk(f"parameter {pname} survives cold reopen", p is not None and p["expression"] == expr,
                expr, None if p is None else {"expression": p["expression"], "value": p["value"]})

        faces = {}
        for bname in spec["bodies"]:
            faces[bname] = runner.exec_json(design, "model.faces", {"body": bname},
                                            f"faces-{bname}")["faces"]

        threads = runner.exec_json(design, "model.threads", {}, "threads")["threads"] \
            if name == "thread" else None
        joints = runner.exec_json(design, "joint.list", {}, "joint-list") if name == "assembly" else None
        components = runner.exec_json(design, "component.list", {}, "component-list") \
            if name == "assembly" else None
        fit_control = None

        # Case-specific measurement and checks.
        if name == "bracket":
            cyl = [f for f in faces["Bracket"] if f.get("cylinder")]
            chk("two cylindrical hole faces", len(cyl) == 2, 2, len(cyl))
            chk("hole radii 3.0 mm", all(close(f["cylinder"]["radius"], 3.0) for f in cyl),
                [3.0, 3.0], [f["cylinder"]["radius"] for f in cyl])
            centres = sorted([f["cylinder"]["origin"][:2] for f in cyl])
            chk("hole centres (15,20) and (45,20)",
                vec_close([c[0] for c in centres], [15.0, 45.0], 1e-6) and
                vec_close([c[1] for c in centres], [20.0, 20.0], 1e-6),
                [[15.0, 20.0], [45.0, 20.0]], centres)
            measured = []
            for f in cyl:
                m = runner.exec_json(design, "inspect.measure",
                                     {"items": [{"type": "face", "body": "Bracket", "index": f["index"]}]},
                                     f"measure-hole-{f['index']}")
                measured.append({"diameter": m["diameter"], "center": m["center"]})
            chk("measured hole diameters 6.0 mm",
                all(close(x["diameter"], 6.0, 1e-6) for x in measured), 6.0, measured)
            chk("mounting holes sit inside the base footprint",
                all(0 < x["center"][0] < 60 and 0 < x["center"][1] < 40 for x in measured),
                "0 < x < 60, 0 < y < 40", [x["center"] for x in measured])

        elif name == "enclosure":
            def area(norm, coord_axis, coord, tol=1e-5):
                return [f["area"] for f in faces["Enclosure"]
                        if f.get("plane_normal") and close(f["plane_normal"][coord_axis], norm, 1e-9)
                        and close(f["centroid"][coord_axis], coord, tol)]
            chk("wall +x: outer 80, inner 78", close(sum(area(1, 0, 80)), 1800) and
                close(sum(area(-1, 0, 78)), 1568), [1800, 1568],
                [sum(area(1, 0, 80)), sum(area(-1, 0, 78))])
            chk("wall -x: outer 0, inner 2", close(sum(area(-1, 0, 0)), 1800) and
                close(sum(area(1, 0, 2)), 1568), [1800, 1568],
                [sum(area(-1, 0, 0)), sum(area(1, 0, 2))])
            chk("wall -y: outer 0, inner 2", close(sum(area(-1, 1, 0)), 2400) and
                close(sum(area(1, 1, 2)), 2128), [2400, 2128],
                [sum(area(-1, 1, 0)), sum(area(1, 1, 2))])
            chk("wall +y: outer 60, inner 58", close(sum(area(1, 1, 60)), 2400) and
                close(sum(area(-1, 1, 58)), 2128), [2400, 2128],
                [sum(area(1, 1, 60)), sum(area(-1, 1, 58))])
            chk("pocket floor at z=2, area 76x56", close(sum(area(1, 2, 2)), 4256), 4256,
                sum(area(1, 2, 2)))
            chk("open top rim area 80x60 - 76x56", close(sum(area(1, 2, 30)), 544), 544,
                sum(area(1, 2, 30)))

        elif name == "fit":
            plate = bodies["FitPlate"]
            shaft = bodies["Shaft"]
            bore = [f for f in faces["FitPlate"] if f.get("cylinder")]
            sh = [f for f in faces["Shaft"] if f.get("cylinder")]
            chk("plate has one bore face", len(bore) == 1, 1, len(bore))
            chk("shaft has one cylindrical face", len(sh) == 1, 1, len(sh))
            mb = runner.exec_json(design, "inspect.measure",
                                  {"items": [{"type": "face", "body": "FitPlate", "index": bore[0]["index"]}]},
                                  "measure-bore")
            ms = runner.exec_json(design, "inspect.measure",
                                  {"items": [{"type": "face", "body": "Shaft", "index": sh[0]["index"]}]},
                                  "measure-shaft")
            chk("bore diameter 10.0 mm", close(mb["diameter"], 10.0, 1e-7), 10.0, mb["diameter"])
            chk("shaft diameter 9.9 mm", close(ms["diameter"], 9.9, 1e-7), 9.9, ms["diameter"])
            chk("diametral clearance 0.1 mm", close(mb["diameter"] - ms["diameter"], 0.1, 1e-7),
                0.1, mb["diameter"] - ms["diameter"])
            chk("bore and shaft coaxial (common x,y and Z axis)",
                vec_close(mb["center"][:2], ms["center"][:2], 1e-6) and
                vec_close(mb["items"][0].get("axis") or [0, 0, 1], [0, 0, 1], 1e-9) and
                vec_close(ms["items"][0].get("axis") or [0, 0, 1], [0, 0, 1], 1e-9),
                {"xy": [20.0, 20.0], "axis": [0, 0, 1]},
                {"bore_center": mb["center"], "shaft_center": ms["center"],
                 "bore_axis": mb["items"][0].get("axis"), "shaft_axis": ms["items"][0].get("axis")})
            chk("shaft passes through plate thickness",
                shaft["bbox"]["min"][2] < plate["bbox"]["min"][2] + 1e-9 and
                shaft["bbox"]["max"][2] > plate["bbox"]["max"][2] - 1e-9,
                "shaft z span covers plate 0..10",
                {"shaft": shaft["bbox"], "plate": plate["bbox"]})
            chk("no interference by volume: two separate closed bodies",
                ev["body_count"] == 2 and all(b["closed"] for b in ev["bodies"]), True, ev["body_count"])

            # Negative control: an oversized bore silently splits the plate. Exit 0 and no
            # warnings, so only the body-count gate can catch it.
            ov_dir = case_dir / "control-oversize-bore"
            ov_dir.mkdir()
            ov = Runner(ov_dir)
            ov_cmds = c_fit()
            for cmd in ov_cmds:
                if cmd["command"] == "parameters.add" and cmd["params"]["name"] == "bore_d":
                    cmd["params"]["expression"] = "50 mm"
                if cmd["command"] == "parameters.add" and cmd["params"]["name"] == "shaft_d":
                    cmd["params"]["expression"] = "9.9 mm"
            ov_script = ov_dir / "build-script.json"
            ov_script.write_text(json.dumps({"commands": ov_cmds}, indent=1), encoding="utf-8")
            ov_build = ov.json_call(["run", str(ov_script), "--save", str(ov_dir / "build-saved.sc"),
                                     "--results", "--quiet"], "control-build", "run-results.json")
            ov.exec_json(ov_dir / "build-saved.sc", "file.save_as",
                         {"path": str(ov_dir / "design.sc"), "cache": False, "overwrite": True},
                         "control-save")
            ov_ev = ov.json_call(["eval", "--in", str(ov_dir / "design.sc")],
                                 "control-cold-eval", "eval.json")
            ov_warn = warnings_in(ov_build) + warnings_in(ov_ev)
            chk("oversize bore control exits 0 with no warnings but more than one body",
                ov_ev["body_count"] > 1 and not ov_warn, {"body_count": ">1", "warnings": []},
                {"body_count": ov_ev["body_count"], "warnings": ov_warn})
            fit_control = {"oversize_bore": {"bore_d": 50, "plate": [40, 40, 10],
                                              "body_count": ov_ev["body_count"],
                                              "volumes": [b["volume_mm3"] for b in ov_ev["bodies"]],
                                              "warnings": ov_warn,
                                              "design_sha256": sha256(ov_dir / "design.sc")}}

        elif name == "thread":
            stud = bodies["Stud"]
            cyl = [f for f in faces["Stud"] if f.get("cylinder")]
            radii = sorted({round(f["cylinder"]["radius"], 6) for f in cyl})
            h_thread = 1.5 * math.sqrt(3) / 2          # ISO 68-1 H for M10x1.5
            root_r = (10.0 - 5 * h_thread / 4) / 2     # d - 5H/4, the modelled basic root
            chk("modeled thread leaves cylindrical crest/root bands", len(cyl) >= 20, ">= 20", len(cyl))
            chk("crest radius 5.0 mm (M10 major)", close(max(radii), 5.0, 1e-6), 5.0, max(radii))
            chk("root radius matches ISO 68-1 basic root d - 5H/4", close(min(radii), root_r, 1e-6),
                round(root_r, 6), min(radii))
            zs = sorted(f["centroid"][2] for f in faces["Stud"]
                        if f["name"].startswith("F1:side#"))
            diffs = [b - a for a, b in zip(zs, zs[1:]) if b - a > 0.5]
            pitch = sorted(diffs)[len(diffs) // 2] if diffs else None
            chk("M10 coarse pitch 1.5 mm from face bands", pitch is not None and close(pitch, 1.5, 5e-3),
                1.5, pitch)
            chk("modeled thread removes material", stud["volume_mm3"] < 0.9 * V_CYLINDER,
                f"< {0.9 * V_CYLINDER:.4f}", round(stud["volume_mm3"], 6))
            # Groove volume by Pappus: 20 turns of the ISO basic trapezoid, plus the tip chamfer.
            depth = 5 * h_thread / 8
            w_top, w_bot = 7 * 1.5 / 8, 1.5 / 4
            area = 0.5 * (w_top + w_bot) * depth
            r_c = 5.0 - depth * (w_top + 2 * w_bot) / (3 * (w_top + w_bot))
            groove = 20 * 2 * PI * r_c * area
            removed = V_CYLINDER - stud["volume_mm3"]
            chk("removed volume matches 20 basic-profile turns plus tip chamfer",
                groove - 1 < removed < groove + 10, [round(groove, 6), round(groove + 10, 6)],
                round(removed, 6))
            chk("modeled threads are not cosmetic metadata", threads == [], [], threads)

            # Negative control: a cosmetic thread refuses a modelled-only tip.
            bad_dir = case_dir / "control-cosmetic-tip"
            bad_dir.mkdir()
            bad = Runner(bad_dir)
            bad_script = bad_dir / "build-script.json"
            bad_script.write_text(json.dumps({"commands": c_thread(False)}, indent=1), encoding="utf-8")
            refused = None
            try:
                bad.call(["run", str(bad_script), "--save", str(bad_dir / "build-saved.sc")], "control-tip")
            except RuntimeError as exc:
                refused = str(exc)
            chk("cosmetic thread with tip refused with a named reason",
                refused is not None and "chamfered tip is cut only on a modelled thread" in refused,
                "error: ... a chamfered tip is cut only on a modelled thread", refused)

            # Control: same cylinder and thread call with modeled=false and no tip.
            ctl_dir = case_dir / "control-cosmetic"
            ctl_dir.mkdir()
            ctl = Runner(ctl_dir)
            ctl_script = ctl_dir / "build-script.json"
            ctl_cmds = c_thread(False)
            ctl_cmds[-1]["params"].pop("tip", None)
            ctl_script.write_text(json.dumps({"commands": ctl_cmds}, indent=1), encoding="utf-8")
            ctl.json_call(["run", str(ctl_script), "--save", str(ctl_dir / "build-saved.sc"),
                           "--results", "--quiet"], "control-build", "run-results.json")
            ctl.exec_json(ctl_dir / "build-saved.sc", "file.save_as",
                          {"path": str(ctl_dir / "design.sc"), "cache": False, "overwrite": True},
                          "control-save")
            ctl_ev = ctl.json_call(["eval", "--in", str(ctl_dir / "design.sc")],
                                   "control-cold-eval", "eval.json")
            ctl_threads = ctl.exec_json(ctl_dir / "design.sc", "model.threads", {}, "control-threads")["threads"]
            ctl_vol = ctl_ev["bodies"][0]["volume_mm3"]
            chk("cosmetic thread control: volume unchanged from cylinder", close(ctl_vol, V_CYLINDER, 1e-6),
                round(V_CYLINDER, 9), round(ctl_vol, 9))
            chk("cosmetic thread appears in model.threads", len(ctl_threads) == 1, 1, len(ctl_threads))
            chk("cosmetic control has a plain 3-face B-rep, modeled has 7",
                ctl_ev["bodies"][0]["faces"] == 3 and stud["faces"] == 7,
                [3, 7], [ctl_ev["bodies"][0]["faces"], stud["faces"]])
            ctl_step = ctl_dir / "export.step"
            ctl.exec_json(ctl_dir / "design.sc", "file.export_step", {"path": str(ctl_step)},
                          "control-export-step")
            ctl_sc = step_counts(ctl_step)
            chk("cosmetic STEP has 3 faces and 1 cylinder",
                ctl_sc["faces"] == 3 and ctl_sc["cyl"] == 1, {"faces": 3, "cyl": 1},
                {"faces": ctl_sc["faces"], "cyl": ctl_sc["cyl"], "bytes": ctl_sc["bytes"]})

        elif name == "loft":
            fs = faces["Frustum"]
            planar = [f for f in fs if f.get("plane_normal")]
            chk("two planar caps and one side face", len(fs) == 3 and len(planar) == 2, [3, 2], [len(fs), len(planar)])
            areas = sorted(round(f["area"], 6) for f in planar)
            chk("cap areas pi*15^2 and pi*5^2", vec_close(areas, [round(PI * 25, 6), round(PI * 225, 6)], 1e-4),
                [round(PI * 25, 6), round(PI * 225, 6)], areas)
            chk("side is a conical face", any(not f.get("plane_normal") and not f.get("cylinder") for f in fs),
                True, [f["name"] for f in fs])

        elif name == "assembly":
            comps = components.get("components", [])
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
            for d in all_dicts(comps):
                if d.get("component") and d.get("name") and d.get("id") is not None:
                    occ[(d["id"], d["name"])] = d
            placed = list(occ.values())
            names = sorted(c["name"] for c in placed)
            chk("two placed components", len(placed) == 2, 2, len(placed))
            chk("components named Base:1 and Pin:1", names == ["Base:1", "Pin:1"],
                ["Base:1", "Pin:1"], names)
            chk("one distance mate named Seat", len(joints["joints"]) == 1 and
                joints["joints"][0]["name"] == "Seat" and joints["joints"][0]["constraint"] == "distance",
                "Seat/distance", [{"name": j["name"], "constraint": j["constraint"]} for j in joints["joints"]])
            chk("mate has no conflicts or errors", not joints["conflicts"] and not joints["errors"],
                [], {"conflicts": joints["conflicts"], "errors": joints["errors"]})
            pin = bodies["Pin"]
            chk("mate seats pin on base top (z min 10)", close(pin["bbox"]["min"][2], 10.0, 1e-5),
                10.0, pin["bbox"]["min"][2])
            chk("two bodies remain separate after mate", ev["body_count"] == 2, 2, ev["body_count"])

        # Exports and independent measurements.
        step = case_dir / "export.step"
        stl = case_dir / "export.stl"
        step_out = runner.exec_json(design, "file.export_step", {"path": str(step)}, "export-step")
        stl_out = runner.exec_json(design, "file.export_stl", {"path": str(stl), "chord": 0.05},
                                   "export-stl")
        sc = step_counts(step)
        for key, val in spec["step"].items():
            chk(f"STEP {key}", sc[key] == val, val, sc[key])
        chk("STEP export reported Step format", step_out.get("format") == "Step", "Step", step_out.get("format"))
        chk("STL export reported StlBinary format", stl_out.get("format") == "StlBinary",
            "StlBinary", stl_out.get("format"))
        stl_warn = stl_out.get("warnings") or []
        stl_meas = measure_stl(stl, "20,20" if name == "fit" else None)
        chk("STL binary closed manifold", stl_meas["closed"] and stl_meas["open_edges"] == 0
            and stl_meas["nonmanifold_edges"] == 0, True,
            {"closed": stl_meas["closed"], "open": stl_meas["open_edges"],
             "nonmanifold": stl_meas["nonmanifold_edges"]})
        chk("STL bbox matches envelope", vec_close(stl_meas["bbox"]["min"], exp_lo, 0.01) and
            vec_close(stl_meas["bbox"]["max"], exp_hi, 0.01), [exp_lo, exp_hi],
            [stl_meas["bbox"]["min"], stl_meas["bbox"]["max"]])
        brep_vol = sum(b["volume_mm3"] for b in ev["bodies"])
        stl_rel = abs(stl_meas["signed_volume_mm3"] - brep_vol) / brep_vol
        chk("STL volume within 0.5% of B-rep", stl_rel < 0.005, "< 0.005",
            {"brep": brep_vol, "stl": stl_meas["signed_volume_mm3"], "rel": stl_rel})
        first = {"step": sha256(step), "stl": sha256(stl)}
        runner.exec_json(design, "file.export_step", {"path": str(step)}, "export-step-repeat")
        runner.exec_json(design, "file.export_stl", {"path": str(stl), "chord": 0.05},
                         "export-stl-repeat")
        again = {"step": sha256(step), "stl": sha256(stl)}
        chk("re-export to the same paths is byte-identical", first == again, first, again)

        verify = runner.exec_json(design, "file.verify", {}, "file-verify")
        chk("document saved and reopenable, signature status recorded", verify.get("status") == "unsigned",
            "unsigned", verify.get("status"))

        warnings = warnings_in(build) + warnings_in(ev)
        errors = [w for w in warnings if ".error" in w["where"]]
        chk("no timeline errors", not errors, [], errors)
        # Warnings are recorded, not hidden. STL tessellation warnings are quality notes.
        run_warn = [w for w in warnings if ".warning" in w["where"]]
        chk("no timeline warnings", not run_warn, [], run_warn)

        manifest = {
            "case": name,
            "reference": spec["reference"],
            "cli": {"path": str(CLI), "sha256": sha256(CLI), "version": "solidcraft-cli 0.52.0"},
            "process_model": "one fresh CLI process per step; cold reopen is eval from design.sc only",
            "files": {
                "build_script": {"path": str(script), "sha256": sha256(script)},
                "build_saved": {"path": str(raw), "bytes": raw.stat().st_size, "sha256": sha256(raw)},
                "design": {"path": str(design), "bytes": design.stat().st_size, "sha256": sha256(design)},
                "step": {"path": str(step), **sc, "sha256": sha256(step)},
                "stl": {"path": str(stl), "bytes": stl.stat().st_size, "sha256": sha256(stl),
                        "triangles": stl_meas["triangles"], "warnings": stl_warn},
            },
            "measurements": {
                "body_count": ev["body_count"],
                "bodies": ev["bodies"],
                "envelope": {"min": lo, "max": hi},
                "params": ev["params"],
                "faces": {k: v for k, v in faces.items()},
                "threads": threads,
                "joints": joints,
                "components": components,
                "stl": stl_meas,
                "step": sc,
            },
            "build_results": build,
            "eval_timeline": ev["timeline"],
            "warnings": warnings,
            "stl_export_warnings": stl_warn,
            "not_exercised": spec.get("not_exercised", []),
            "fit_control": fit_control,
            "control": ({"cosmetic": {"volume_mm3": ctl_vol, "faces": ctl_ev["bodies"][0]["faces"],
                                       "threads": ctl_threads, "step": ctl_sc,
                                       "design_sha256": sha256(ctl_dir / "design.sc")},
                         "cosmetic_tip_refusal": refused,
                         "modeled_volume_mm3": stud["volume_mm3"],
                         "plain_cylinder_volume_mm3": V_CYLINDER,
                         "removed_mm3": removed,
                         "pappus_groove_mm3": groove}
                        if name == "thread" else None),
            "checks": checks,
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
            "status": "pass" if all(c["pass"] for c in checks) else "fail",
        }
        (case_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        results[name] = {"status": manifest["status"], "passed": manifest["passed"],
                         "failed": manifest["failed"],
                         "body_count": ev["body_count"],
                         "volume": [{"body": b["name"], "mm3": b["volume_mm3"]} for b in ev["bodies"]],
                         "envelope": {"min": lo, "max": hi},
                         "step_bytes": sc["bytes"], "stl_triangles": stl_meas["triangles"],
                         "stl_warnings": len(stl_warn),
                         "failed_checks": [c for c in checks if not c["pass"]]}
        print(f"{name:10s} {manifest['status']:4s} checks {manifest['passed']}/{len(checks)} "
              f"bodies {ev['body_count']} step {sc['bytes']}B stl {stl_meas['triangles']} tris")

    summary = {"cli_version": "solidcraft-cli 0.52.0", "cases": results,
               "all_passed": all(r["status"] == "pass" for r in results.values())}
    (ROOT / "harness-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v["status"] for k, v in results.items()}))
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
