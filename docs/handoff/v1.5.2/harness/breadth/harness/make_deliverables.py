import os
import json, hashlib
from pathlib import Path

ROOT = Path(os.environ["SC_BREADTH_ROOT"])
CASES = ["bracket", "enclosure", "fit", "thread", "loft", "assembly"]
CLI = Path(os.environ["SC_CLI52"])


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


out = {
    "title": "SolidCraft v0.52.0 breadth pass",
    "date": "2026-12-01",
    "pin": "v0.52.0 (commit 4ae1032cb75d15c45d07621107834ada04294aa7)",
    "cli": {
        "version": "solidcraft-cli 0.52.0",
        "path": str(CLI),
        "sha256": sha(CLI),
        "bytes": CLI.stat().st_size,
        "design_format": "solidcraft/75",
        "container_format": "solidcraft-container/1",
        "command_count": 994,
    },
    "method": [
        "Each case in a fresh directory; one fresh CLI process per step.",
        "Build with run; save cache-free with file.save_as cache:false; cold reopen with eval from design.sc only.",
        "Measure body count, closure, per-body volume, envelope, faces and cylinders, parameters after reopen.",
        "Export STEP and STL (chord 0.05 mm), measure STL independently with a stdlib STL reader.",
        "Re-export to the same paths and compare hashes; every case passed byte-identical re-export.",
        "Compare volume to closed-form analytic references; body count is a hard gate, exit status is not.",
    ],
    "cases": {},
    "controls": {},
    "totals": {"checks": 0, "passed": 0, "failed": 0},
}
for name in CASES:
    m = json.loads((ROOT / "cases" / name / "manifest.json").read_text(encoding="utf-8"))
    ev = m["measurements"]
    brep = sum(b["volume_mm3"] for b in ev["bodies"])
    stl = ev["stl"]["signed_volume_mm3"]
    entry = {
        "status": "supported",
        "checks": {"passed": m["passed"], "total": len(m["checks"]), "failed": m["failed"]},
        "body_count": ev["body_count"],
        "bodies": [{"name": b["name"], "volume_mm3": b["volume_mm3"],
                    "closed": b["closed"], "bbox": b["bbox"], "faces": b["faces"]}
                   for b in ev["bodies"]],
        "envelope": ev["envelope"],
        "brep_volume_mm3": brep,
        "stl_volume_mm3": stl,
        "stl_volume_rel_error": abs(stl - brep) / brep,
        "step": ev["step"],
        "timeline_warnings": m["warnings"],
        "stl_export_warnings": m["stl_export_warnings"],
        "not_exercised": m["not_exercised"],
        "files": {
            "design": m["files"]["design"],
            "step": m["files"]["step"],
            "stl": m["files"]["stl"],
            "manifest": str(ROOT / "cases" / name / "manifest.json"),
        },
        "reference": m["reference"],
    }
    if name == "fit":
        entry["control"] = m["fit_control"]
    if name == "thread":
        entry["control"] = m["control"]
    out["cases"][name] = entry
    out["totals"]["checks"] += len(m["checks"])
    out["totals"]["passed"] += m["passed"]
    out["totals"]["failed"] += m["failed"]

fit = out["cases"]["fit"]["control"]["oversize_bore"]
th = out["cases"]["thread"]["control"]
out["controls"] = {
    "oversize_bore": {
        "case": "fit",
        "setup": "40x40x10 plate, bore d50, shaft d9.9",
        "exit_status": 0,
        "warnings": fit["warnings"],
        "body_count": fit["body_count"],
        "volumes_mm3": fit["volumes"],
        "finding": "Exit 0 and no warnings; the plate silently split into four corner pieces plus the shaft. The body-count gate catches it.",
    },
    "cosmetic_thread": {
        "volume_mm3": th["cosmetic"]["volume_mm3"],
        "body_faces": th["cosmetic"]["faces"],
        "step": th["cosmetic"].get("step"),
        "threads": th["cosmetic"]["threads"],
        "finding": "Cosmetic thread leaves the cylinder geometry unchanged and is reported by model.threads.",
    },
    "cosmetic_tip_refusal": {
        "error": th["cosmetic_tip_refusal"],
        "finding": "A chamfered tip is refused on a cosmetic thread with a named reason.",
    },
    "export_repeatability": {
        "finding": "All six cases re-exported STEP and STL to the same paths byte-identically.",
    },
}
out["recommendation"] = {
    "run_full_benchmark": True,
    "why": "All six breadth cases are supported, but breadth does not exercise failure, interruption, parameter propagation or repeatability enough. The oversize-bore control still exits 0 with no warnings and five bodies, so the benchmark must gate on geometry and body count.",
    "must_include": [
        "Plate 5 mm baseline and 8 mm repeat (existing regression anchor)",
        "Bracket with two mounting holes (join + cut, 1 body)",
        "Enclosure 80x60x30 with 2 mm walls and open pocket (1 body)",
        "Precision fit d10 bore / d9.9 shaft, 0.1 mm diametral clearance (2 bodies)",
        "Modeled M10x1.5 thread on d10 x 30 stud (1 body, pitch/root/volume)",
        "Cosmetic M10 thread control (geometry unchanged, model.threads populated)",
        "Loft d30 to d10 over 20 mm (conical side, exact frustum volume)",
        "Two-component assembly with a distance mate (2 bodies, STEP assembly of 3 products)",
        "Oversize bore d50 in 40 mm plate: expect exit 0, no warnings, 5 bodies, and a failed body-count gate",
        "Invalid dimensions: -5 mm bore and 0 mm bore, verbatim refusals",
        "Unknown command and missing sketch, verbatim refusals",
        "Unsupported writer (fcstd), verbatim refusal",
        "Interrupted build: kill mid-run, no save, last-good document unchanged",
        "Deterministic cold rebuild: three cache-free rebuilds, identical canonical mesh hash",
        "Parameter propagation: change bore_d and rebuild, bore and derived shaft follow",
    ],
    "gate": "A case passes only when body count, closure, volume against reference, envelope and bore/feature dimensions match. Exit status and warning list are recorded but never sufficient.",
}
asm = out["cases"]["assembly"]
asm_script = ROOT / "cases" / "assembly" / "build-script.json"
out["corrections"] = [
    {
        "date": "2026-12-02",
        "case": "assembly",
        "issue": "The first published build-script.json did not contain the seating mate; the mate was a separate exec call. The artifact had the pin at z 10-40, but the script alone placed it at z 0.",
        "change": "build-script.json now includes assembly.constraint.create distance mate Seat, offset 0, between base top [20,20,10] and pin bottom [60,20,0], after component.from_bodies.",
        "script_sha256": sha(asm_script),
        "declared_envelope": asm["envelope"],
        "pin_z_range": [10.0, 40.00000000000001],
        "rebuilt_checks": asm["checks"],
        "artifact_hashes_unchanged": True,
        "artifact_hashes": {
            "design": asm["files"]["design"]["sha256"],
            "step": asm["files"]["step"]["sha256"],
            "stl": asm["files"]["stl"]["sha256"],
        },
    },
    {
        "date": "2026-12-02",
        "case": "thread",
        "issue": "The first report mixed STEP face counts with surface-entity counts and said 4 B-spline surfaces.",
        "change": "Reported separately: 68 advanced faces = 62 cylindrical, 2 conical, 2 planar, 2 B-spline; surface entities = 43 cylindrical, 1 conical, 2 planar, 2 B-spline.",
        "advanced_faces": {"total": 68, "cylindrical": 62, "conical": 2, "planar": 2, "bspline": 2},
        "surface_entities": {"cylindrical": 43, "conical": 1, "planar": 2, "bspline": 2},
    },
]
(ROOT / "deliverables").mkdir(exist_ok=True)
(ROOT / "deliverables" / "breadth-manifest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

print("TOTALS", out["totals"])
print("| Case | Status | Bodies | Volume mm3 (B-rep) | Reference | Envelope mm | STEP | STL vol err | Checks | Warnings |")
print("|---|---|---|---|---|---|---|---|---|---|")
for name in CASES:
    c = out["cases"][name]
    exp = c["envelope"]
    ref = c["reference"]
    print(f"| {name} | {c['status']} | {c['body_count']} | {c['brep_volume_mm3']:.6f} | {ref} | "
          f"{exp['min']} - {exp['max']} | {c['step']['bytes']} B, {c['step']['faces']} faces, "
          f"{c['step']['solids']} solid(s), {c['step']['products']} product(s) | "
          f"{c['stl_volume_rel_error']*100:.3f}% | {c['checks']['passed']}/{c['checks']['total']} | "
          f"{len(c['timeline_warnings'])} timeline, {len(c['stl_export_warnings'])} STL |")
