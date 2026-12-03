"""Render a results JSON file as the metrology report (Markdown)."""

from __future__ import annotations

import json
from pathlib import Path


def _f(x, nd=6):
    if x is None:
        return "not measured"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int,)):
        return str(x)
    try:
        return f"{float(x):.{nd}f}"
    except (TypeError, ValueError):
        return str(x)


def _yn(v):
    if v is None:
        return "**not established**"
    return "PASS" if v else "**FAIL**"


def _table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def _section_table(section):
    bore = section.get("bore")
    lines = [
        f"**{section['label']} section** (plane z = {_f(section['plane_z_mm'], 4)} mm, "
        f"{section['segment_count']} intersection segments, {section['loop_count']} loops, "
        f"{section['vertices_with_degree_not_two']} vertices with degree != 2)"
    ]
    if not bore:
        lines.append("\nNo bore loop was identified in this section.\n")
        return "\n".join(lines)
    v = bore["vertex_diameter_mm"]
    rows = [
        ["point count", bore["point_count"]],
        ["fitted centre (x, y) mm", f"({_f(bore['fit_center_xy'][0])}, {_f(bore['fit_center_xy'][1])})"],
        ["centre distance from (25, 25) mm", _f(bore["center_distance_from_axis_mm"])],
        ["least-squares fit diameter mm", _f(bore["fit_diameter_mm"])],
        ["vertex diameter min mm", _f(v["min"])],
        ["vertex diameter max mm", _f(v["max"])],
        ["vertex diameter mean mm", _f(v["mean"])],
        ["vertex diameter std mm", _f(v["std"], 9)],
        ["vertex diameter p01 / p50 / p99 mm", f"{_f(v['p01'])} / {_f(v['p50'])} / {_f(v['p99'])}"],
        ["area-equivalent diameter mm", _f(bore["area_equivalent_diameter_mm"])],
        ["inscribed diameter mm (fit centre to nearest chord)", _f(bore["inscribed_diameter_mm"])],
        ["polygon area mm²", _f(bore["area_mm2"])],
        ["perimeter mm", _f(bore["perimeter_mm"])],
    ]
    lines.append("")
    lines.append(_table(rows, ["quantity", "value"]))
    return "\n".join(lines)


def _stl_block(stl):
    if not stl:
        return "No STL measurement.\n"
    topo = stl["topology"]
    bb = stl["bounding_box"]
    rows = [
        ["SHA-256", stl["sha256"]],
        ["file format", stl["loader"]["format"]],
        ["triangles", stl["triangles"]],
        ["vertices (raw / welded)", f"{stl['vertices_raw']} / {stl['vertices_welded']}"],
        ["weld tolerance mm", _f(stl["weld_tolerance_mm"], 9)],
        ["undirected edges", topo["undirected_edge_count"]],
        ["edges appearing twice", topo["undirected_edges_appearing_twice"]],
        ["edges not appearing exactly twice", topo["edges_not_appearing_exactly_twice"]],
        ["boundary edges", topo["boundary_edge_count"]],
        ["non-manifold edges (>2 faces)", topo["nonmanifold_edge_count"]],
        ["consistent orientation", _yn(topo["consistent_orientation"])],
        ["connected components", stl["components"]],
        ["surface area mm²", _f(stl["surface_area_mm2"])],
        ["bounding box min mm", ", ".join(_f(x, 4) for x in bb["min"])],
        ["bounding box max mm", ", ".join(_f(x, 4) for x in bb["max"])],
        ["bounding box extent mm", ", ".join(_f(x, 4) for x in bb["extent"])],
        ["signed volume mm³", _f(stl["signed_volume_mm3"], 4)],
        ["analytic volume mm³", _f(stl["analytic_volume_mm3"], 4)],
        ["volume error mm³ / %", f"{_f(stl['volume_error_mm3'], 4)} / {_f(stl['volume_error_percent'], 6)}"],
        ["measured bore diameter mm (mean LSQ fit)", _f(stl["bore_diameter_estimates_mm"]["mean_least_squares_fit"])],
        ["worst vertex diameter deviation mm", _f(stl["bore_diameter_estimates_mm"]["worst_vertex_diameter_deviation"])],
    ]
    lines = ["#### STL", "", _table(rows, ["quantity", "value"]), ""]
    lines.append(_section_table(stl["bore_sections"]["bottom"]))
    lines.append("")
    lines.append(_section_table(stl["bore_sections"]["top"]))
    lines.append("")
    checks = [[k, _yn(v)] for k, v in stl["checks"].items()]
    lines.append("**STL checks**")
    lines.append("")
    lines.append(_table(checks, ["check", "result"]))
    lines.append("")
    return "\n".join(lines)


def _step_block(step):
    if not step:
        return "No STEP measurement.\n"
    lines = ["#### STEP", ""]
    rows = [
        ["SHA-256", step["sha256"]],
        ["reader", step["reader"]],
        ["cadquery version", step.get("cadquery_version", "n/a")],
        ["OCP version", step.get("ocp_version", "n/a")],
        ["header FILE_NAME", step.get("header_file_name")],
        ["header FILE_SCHEMA", step.get("header_schema")],
        ["solids", step["solid_count"]],
        ["faces", step["face_count"]],
        ["face surface types", json.dumps(step.get("face_surface_types", {}))],
        ["cylindrical faces", step["cylindrical_face_count"]],
        ["B-rep volume mm³", _f(step.get("brep_volume_mm3"), 4)],
        ["bounding box extent mm", ", ".join(_f(x, 4) for x in step["bounding_box"]["extent"]) if step.get("bounding_box") else "not available"],
    ]
    lines.append(_table(rows, ["quantity", "value"]))
    lines.append("")
    for cyl in step["cylindrical_faces"]:
        loc = cyl["axis_location"]
        dr = cyl["axis_direction"]
        lines.append(
            f"Cylindrical face: radius {_f(cyl['radius_mm'])} mm (diameter {_f(cyl['diameter_mm'])} mm), "
            f"axis through ({_f(loc[0])}, {_f(loc[1])}, {_f(loc[2])}) "
            f"direction ({_f(dr[0], 9)}, {_f(dr[1], 9)}, {_f(dr[2], 9)})."
        )
    lines.append("")
    checks = [[k, _yn(v)] for k, v in step["checks"].items()]
    lines.append(_table(checks, ["check", "result"]))
    if step.get("limitations"):
        lines.append("")
        for lim in step["limitations"]:
            lines.append(f"- Limitation: {lim}")
    lines.append("")
    return "\n".join(lines)


def _trim_geometry(obj):
    """Replace long triangle coordinate arrays with a count, for readability."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "triangles" and isinstance(v, list):
                out[k] = f"<{len(v)} triangles omitted; full output in metrology-results.json>"
            else:
                out[k] = _trim_geometry(v)
        return out
    if isinstance(obj, list):
        return [_trim_geometry(x) for x in obj]
    return obj


def _printproof_block(pp):
    if not pp:
        return "PrintProof3D was not run for this case.\n"
    lines = ["#### PrintProof3D (separate result, not a metrology check)", ""]
    lines.append(f"Command: `{' '.join(pp['command'])}`")
    lines.append("")
    lines.append(f"Exit code: {pp.get('exit_code', 'n/a')}. Harness status: `{pp.get('status')}`.")
    parsed = pp.get("parsed_stdout_json")
    if isinstance(parsed, dict) and "status" in parsed:
        lines.append(f"Reported status: `{parsed['status']}`.")
    lines.append("")
    if pp.get("version"):
        lines.append(f"Version output: `{pp['version'].get('stdout') or pp['version'].get('stderr') or pp['version'].get('error')}`")
        lines.append("")
    if parsed is not None:
        lines.append("Output (triangle coordinate arrays omitted for readability):")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(_trim_geometry(parsed), indent=2))
        lines.append("```")
        lines.append("")
    elif pp.get("stdout"):
        lines.append("stdout:")
        lines.append("")
        lines.append("```")
        lines.append(pp["stdout"].strip())
        lines.append("```")
        lines.append("")
    if pp.get("stderr"):
        lines.append("stderr:")
        lines.append("")
        lines.append("```")
        lines.append(pp["stderr"].strip())
        lines.append("```")
        lines.append("")
    if pp.get("note"):
        lines.append(f"_{pp['note']}_")
        lines.append("")
    return "\n".join(lines)


def render(results: dict, notes: str | None = None) -> str:
    env = results["environment"]
    spec = results["spec"]
    out = []
    out.append("# Independent metrology report: SolidCraft plate exports")
    out.append("")
    out.append(f"Generated {env['generated_utc']} by metrology harness {results['harness']['version']}.")
    out.append("")
    out.append(
        "This report was produced by a measurement harness written before any export "
        "artifact existed. The geometry was measured from the files only; the "
        "producing agent's numbers and conclusions were not used to build the method "
        "or the verdict."
    )
    out.append("")
    if notes:
        out.append(notes.rstrip())
        out.append("")

    out.append("## Verdict summary")
    out.append("")
    rows = []
    for case in results["cases"]:
        v = case["verdict"]
        dia = case["diameter_nominal_mm"]
        rows.append(
            [
                case["id"],
                f"{dia:.3f}",
                f"{spec['analytic_volumes_mm3'][str(dia)]:.4f}",
                v["stl"],
                v["step"],
                v["printproof3d"],
                v["overall"],
            ]
        )
    out.append(_table(rows, ["case", "bore mm", "analytic volume mm³", "STL", "STEP", "PrintProof3D", "overall"]))
    out.append("")
    out.append(
        "`overall` requires every STL and STEP check to pass. PrintProof3D is shown "
        "separately and never contributes to `overall`."
    )
    out.append("")

    out.append("## Acceptance specification")
    out.append("")
    rows = [
        ["envelope", "50 x 50 x 10 mm", f"±{spec['tolerances']['envelope_mm']} mm (harness choice; numeric tolerance not given in the assignment)"],
        ["solid components", "exactly 1", "exact"],
        ["bore centre", "(25, 25)", f"±{spec['tolerances']['bore_center_mm']} mm (harness choice)"],
        ["bore diameter", "5.000 / 8.000 mm", f"±{spec['tolerances']['diameter_mm']} mm (assignment)"],
        ["volume, 5 mm", f"{spec['analytic_volumes_mm3']['5.0']:.4f} mm³", f"±{spec['tolerances']['volume_relative']*100:.1f}% (assignment)"],
        ["volume, 8 mm", f"{spec['analytic_volumes_mm3']['8.0']:.4f} mm³", f"±{spec['tolerances']['volume_relative']*100:.1f}% (assignment)"],
    ]
    out.append(_table(rows, ["quantity", "target", "tolerance used"]))
    out.append("")

    out.append("## Tools and runtime")
    out.append("")
    rows = [
        ["platform", env["platform"]],
        ["Python", env["python"]],
        ["Python executable", env["python_executable"]],
        ["numpy", env["numpy"]],
        ["trimesh (cross-check only)", env["trimesh"]],
        ["cadquery (STEP reader)", env["cadquery"]],
        ["OCP (STEP B-rep kernel)", env["OCP"]],
        ["cargo", env["cargo"]],
        ["rustc", env["rustc"]],
        ["git", env["git"]],
        ["PrintProof3D", (env.get("printproof3d") or {}).get("stdout")],
        ["PrintProof3D source commit", env.get("printproof3d_commit")],
    ]
    out.append(_table(rows, ["tool", "version / identity"]))
    out.append("")
    out.append("Harness source file SHA-256 values are recorded in `metrology-results.json` under `harness.file_sha256`.")
    out.append("")

    out.append("## Method")
    out.append("")
    out.append(
        "**STL.** The file is parsed directly (binary or ASCII) into triangles with no CAD "
        "kernel involved. Vertices are welded at 1e-6 mm; undirected edge incidence, "
        "directed-edge orientation, connected components, bounding box, surface area and "
        "signed volume (divergence theorem over the raw triangles) are computed with numpy. "
        "Bore sections are produced by intersecting the triangle set with planes inset "
        "0.001 mm from the bottom and top faces, assembling the intersection segments into "
        "closed loops, and reporting the loop near (25, 25) with a least-squares circle fit "
        "and the full distribution of per-vertex diameters. trimesh is loaded as a second "
        "opinion only; it decides nothing."
    )
    out.append("")
    out.append(
        "**STEP.** The file is reopened with CadQuery 2.8.0 / OCP 7.9.3.1 (OpenCascade), "
        "which is not SolidCraft. The tool counts solids and faces, enumerates "
        "`GeomAbs_Cylinder` faces, and reports each cylinder's radius and axis, the B-rep "
        "volume and the bounding box. If the OCP reader is unavailable, the harness falls "
        "back to parsing `CYLINDRICAL_SURFACE` and `AXIS2_PLACEMENT_3D` entities and marks "
        "envelope and volume as not established."
    )
    out.append("")
    out.append(
        "**PrintProof3D.** Built from source at commit "
        "`6f29b4bf52aeab3b19b9e754d999fe9272bd60c8` with `cargo build --release` and run "
        "as `validate-model` against the STL with the harness's own minimal printer and "
        "material profiles (`profiles/metrology_printer.json`, "
        "`profiles/metrology_material.json`). Its output is reported verbatim and is "
        "never treated as evidence for the dimensional checks."
    )
    out.append("")

    for case in results["cases"]:
        out.append(f"## Case: {case['id']} (nominal bore {case['diameter_nominal_mm']:.3f} mm)")
        out.append("")
        out.append(f"Verdict: **{case['verdict']['overall']}**")
        out.append("")
        if case["verdict"]["reasons"]:
            for reason in case["verdict"]["reasons"]:
                out.append(f"- {reason}")
            out.append("")
        out.append(_stl_block(case.get("stl")))
        out.append("")
        if case.get("trimesh_crosscheck"):
            tc = case["trimesh_crosscheck"]
            rows = [
                ["trimesh version", tc["trimesh_version"]],
                ["triangles", tc["triangles"]],
                ["vertices", tc["vertices"]],
                ["watertight", _yn(tc["watertight"])],
                ["winding consistent", _yn(tc["winding_consistent"])],
                ["volume mm³", _f(tc["volume_mm3"], 4)],
                ["body count", tc["body_count"]],
                ["euler number", tc["euler_number"]],
                ["bounding box extent mm", ", ".join(_f(x, 4) for x in tc["bounding_box_extent"])],
            ]
            out.append("#### trimesh cross-check (does not decide any verdict)")
            out.append("")
            out.append(_table(rows, ["quantity", "value"]))
            out.append("")
        out.append(_step_block(case.get("step")))
        out.append("")
        out.append(_printproof_block(case.get("printproof3d")))
        out.append("")

    out.append("## Checks not performed or not established")
    out.append("")
    if results.get("not_performed"):
        for item in results["not_performed"]:
            out.append(f"- {item}")
    else:
        out.append("- None recorded.")
    out.append("")

    out.append("## Reproduction")
    out.append("")
    out.append("```")
    out.append(r"WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli selftest --outdir WORKSPACE/solidcraft-metrology\self-test")
    out.append(r"cd WORKSPACE/solidcraft-metrology\harness")
    out.append(r"WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli measure --config <cases.json> --outdir <outdir>")
    out.append(r"WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.report --results <outdir>\metrology-results.json --notes <notes.md> --out <outdir>\metrology-report.md")
    out.append("```")
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--notes")
    args = ap.parse_args(argv)
    results = json.loads(Path(args.results).read_text())
    notes = Path(args.notes).read_text() if args.notes else None
    Path(args.out).write_text(render(results, notes), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
