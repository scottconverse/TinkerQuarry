# Independent metrology report: SolidCraft plate exports

Generated 2026-12-02T04:49:39.662910+00:00 by metrology harness 1.0.0.

This report was produced by a measurement harness written before any export artifact existed. The geometry was measured from the files only; the producing agent's numbers and conclusions were not used to build the method or the verdict.

## Measured verdict

I measured copies of the four promoted exports (three 5 mm repeats, one 8 mm run) and did not modify the originals; every source hash matched its copy. **All four pass every STL and STEP check in the acceptance specification.** The three 5 mm repetitions are byte-identical, so their measurements are identical.

| artifact | STL SHA-256 (first 16) | STEP SHA-256 (first 16) | STL | STEP | overall |
|---|---|---|---|---|---|
| plate-5mm-rep1 | `11f36572cd86c436` | `e7ce24fcc960df86` | PASS | PASS | PASS |
| plate-5mm-rep2 | `11f36572cd86c436` | `e7ce24fcc960df86` | PASS | PASS | PASS |
| plate-5mm-rep3 | `11f36572cd86c436` | `e7ce24fcc960df86` | PASS | PASS | PASS |
| plate-8mm-01 | `86fd3232a8ba6352` | `d5fd2ef3669e4bb1` | PASS | PASS | PASS |

PrintProof3D is reported separately below. It did not return a pass, and that outcome is kept distinct from the geometric verdict.

### 5 mm bore (all three repeats)

* STL: 5,520 triangles, 2,760 welded vertices, 8,280 undirected edges each appearing exactly twice, 0 boundary edges, 0 non-manifold edges, 1 connected component, consistent outward orientation. Bounding box 0 to 50 mm in x and y, 0 to 10 mm in z. Surface area 7,117.886586 mm².
* STL signed volume **24,804.306470 mm³**, which is **+0.655970 mm³ (+0.002645%)** above the analytic 24,803.6505 mm³. This small excess is expected: the STL removes an inscribed 45-facet polygon rather than an exact cylinder.
* STEP B-rep volume **24,803.650459151 mm³**, which is **−0.000040849 mm³ (−1.65 × 10⁻⁹ relative)** from 24,803.6505 mm³. One solid, 7 faces: 6 planes and 1 cylinder.
* STEP cylindrical face: radius exactly **2.500000 mm**, axis through (25, 25) parallel to z. STEP bounding box 50.0000002 × 50.0000002 × 10.0000002 mm.
* Bore sections: bottom 90 points, least-squares diameter **4.999927 mm**, centre (25.000006, 25.000011); top 87 points, diameter **4.999916 mm**, centre (25.000011, 25.000008). Per-vertex diameters span 4.999614 to 5.000027 mm; standard deviation ≤ 9.0 × 10⁻⁵ mm; worst deviation from nominal **0.000386 mm**, against a 0.05 mm tolerance.
* Tessellation effect, reported rather than corrected: area-equivalent diameter 4.9884 mm and inscribed (fit-centre-to-chord) diameter 4.9735 mm at the bottom. Both are inside 0.05 mm, and the vertex-based diameter is the geometric hole diameter.

### 8 mm bore

* STL: 4,736 triangles, 2,368 welded vertices, 7,104 undirected edges each appearing exactly twice, 0 boundary or non-manifold edges, 1 component, consistent outward orientation. Bounding box 50 × 50 × 10 mm. Surface area 7,150.820241 mm².
* STL signed volume **24,498.509009 mm³**, **+1.163809 mm³ (+0.004751%)** above the analytic 24,497.3452 mm³, again the inscribed-polygon effect.
* STEP B-rep volume **24,497.345175426 mm³**, **−0.000024574 mm³ (−1.00 × 10⁻⁹ relative)** from 24,497.3452 mm³. One solid, 7 faces: 6 planes and 1 cylinder.
* STEP cylindrical face: radius exactly **4.000000 mm**, axis through (25, 25) parallel to z. STEP bounding box 50.0000002 × 50.0000002 × 10.0000002 mm.
* Bore sections: bottom 124 points, diameter **7.999961 mm**, centre (25.000001, 25.000002); top 130 points, diameter **7.999959 mm**, centre (25.000000, 25.000000). Per-vertex diameters span 7.999732 to 8.000006 mm; worst deviation from nominal **0.000268 mm**.
* The 8 mm geometry is consistent with the same plate and the bore enlarged to 8 mm: identical envelope, one cylindrical face of radius 4.0 on the same axis. The native edit history itself was not inspected.

## PrintProof3D result (separate)

PrintProof3D 0.6.2 was built from commit `6f29b4bf52aeab3b19b9e754d999fe9272bd60c8` with `cargo build --release`. `validate-model` ran against each STL with the harness profiles `profiles/metrology_printer.json` and `profiles/metrology_material.json`.

All four runs returned exit code 1 with reported status **`warning`** and confidence `high`, containing one major issue and nothing else:

* 5 mm repeats: `OVERHANG_UNSUPPORTED` — "Found 831 steep unsupported overhang triangles exceeding material limits (45.0°)."
* 8 mm: `OVERHANG_UNSUPPORTED` — "Found 423 steep unsupported overhang triangles exceeding material limits (45.0°)."

No manifold, bounding-box, bed-contact or material issue was reported. This is not a pass, and it is not a dimensional failure either. As an independent check of the finding, applying PrintProof3D's own rule (`n[2] < −0.01`, facet minimum z above 0.05 mm, `cos θ < cos 45°`) to the same STL reproduces exactly 831 and 423 triangles. The selected facets are bore-wall tessellation triangles whose fitted normals tilt slightly downward (normal z between −0.01 and −0.079). No facet away from the bed has |normal z| greater than 0.088, so no surface is a down-facing facet steeper than about 5° from vertical. The warning therefore follows from the tool's overhang definition applied to a near-vertical, slightly twisted tessellated wall; I report it as the tool's own result and do not count it in the geometric verdict.

## The producing agent's claims

* **"The 5 mm native document is 1,010 bytes."** Confirmed as a file fact: `plate-8mm-01/plate5-source.sc` is 1,010 bytes with SHA-256 `b8f6c3a2a3abbee77d054344721c25d03211cf7a618743c9bdf9f3a8f8ebae36`. All six `fails-*/last-good.sc` files are 1,010 bytes with the same hash.
* **"The exported B-rep volume equals the analytic value to 14 decimal places."** Not reproduced by my independent reader. My STEP B-rep volumes are 24,803.650459151 mm³ at 5 mm (difference −0.000040849 mm³, relative −1.65 × 10⁻⁹) and 24,497.345175426 mm³ at 8 mm (difference −0.000024574 mm³, relative −1.00 × 10⁻⁹). That is agreement to about five decimal places in mm³, or nine in relative terms, not fourteen. Both are far inside the 0.5% volume tolerance.
* **"Cold-reopen history is three features named Plate, Bore and Bore Cut, with the diameter driven by a model parameter."** This cannot be established from STL or STEP, and I did not read the native document or the run's history output. What the geometry does show is one solid with 6 planar faces and exactly one cylindrical face of radius 2.5 mm (5 mm export) or 4.0 mm (8 mm export) on a vertical axis at (25, 25). That is consistent with a rectangular slab with one cylindrical through-hole and nothing else. I make no claim about feature names, feature count or parameter binding.

## Failed and retry runs

A recursive inventory of `fails-*`, `retry-*` and `observations-*` found **no STL or STEP file of any kind**. The six `fails-*` directories contain `last-good.sc` only, all 1,010 bytes and byte-identical to the 5 mm source document. The `retry-*` directories contain native `.sc` documents (34,782 to 34,786 bytes) but no promoted geometry. The `observations-bore-60mm` directory contains native documents and command logs, no STL or STEP.

## What this does not establish

This is geometric measurement of exported files, not a check of how they were produced. No SolidCraft process was run or observed here, no native document content was read, no GUI edit was performed or watched, and no physical part was measured. The artifact hashes above identify exactly the files measured. See the closing section for the full list of checks not performed.

## Verdict summary

| case | bore mm | analytic volume mm³ | STL | STEP | PrintProof3D | overall |
|---|---|---|---|---|---|---|
| plate-5mm-rep1 | 5.000 | 24803.6505 | PASS | PASS | reported | PASS |
| plate-5mm-rep2 | 5.000 | 24803.6505 | PASS | PASS | reported | PASS |
| plate-5mm-rep3 | 5.000 | 24803.6505 | PASS | PASS | reported | PASS |
| plate-8mm-01 | 8.000 | 24497.3452 | PASS | PASS | reported | PASS |

`overall` requires every STL and STEP check to pass. PrintProof3D is shown separately and never contributes to `overall`.

## Acceptance specification

| quantity | target | tolerance used |
|---|---|---|
| envelope | 50 x 50 x 10 mm | ±0.05 mm (harness choice; numeric tolerance not given in the assignment) |
| solid components | exactly 1 | exact |
| bore centre | (25, 25) | ±0.05 mm (harness choice) |
| bore diameter | 5.000 / 8.000 mm | ±0.05 mm (assignment) |
| volume, 5 mm | 24803.6505 mm³ | ±0.5% (assignment) |
| volume, 8 mm | 24497.3452 mm³ | ±0.5% (assignment) |

## Tools and runtime

| tool | version / identity |
|---|---|
| platform | Windows-11-10.0.26300-SP0 |
| Python | 3.12.10 |
| Python executable | WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe |
| numpy | 2.5.5 |
| trimesh (cross-check only) | 5.2.2 |
| cadquery (STEP reader) | 2.8.0 |
| OCP (STEP B-rep kernel) | 7.9.3.1 |
| cargo | cargo 1.100.1 (3acc79c0c 2026-11-05) |
| rustc | rustc 1.100.1 (20ddd0171 2026-11-25) |
| git | git version 2.56.0.windows.2 |
| PrintProof3D | printproof3d 0.6.2 |
| PrintProof3D source commit | 6f29b4bf52aeab3b19b9e754d999fe9272bd60c8 |

Harness source file SHA-256 values are recorded in `metrology-results.json` under `harness.file_sha256`.

## Method

**STL.** The file is parsed directly (binary or ASCII) into triangles with no CAD kernel involved. Vertices are welded at 1e-6 mm; undirected edge incidence, directed-edge orientation, connected components, bounding box, surface area and signed volume (divergence theorem over the raw triangles) are computed with numpy. Bore sections are produced by intersecting the triangle set with planes inset 0.001 mm from the bottom and top faces, assembling the intersection segments into closed loops, and reporting the loop near (25, 25) with a least-squares circle fit and the full distribution of per-vertex diameters. trimesh is loaded as a second opinion only; it decides nothing.

**STEP.** The file is reopened with CadQuery 2.8.0 / OCP 7.9.3.1 (OpenCascade), which is not SolidCraft. The tool counts solids and faces, enumerates `GeomAbs_Cylinder` faces, and reports each cylinder's radius and axis, the B-rep volume and the bounding box. If the OCP reader is unavailable, the harness falls back to parsing `CYLINDRICAL_SURFACE` and `AXIS2_PLACEMENT_3D` entities and marks envelope and volume as not established.

**PrintProof3D.** Built from source at commit `6f29b4bf52aeab3b19b9e754d999fe9272bd60c8` with `cargo build --release` and run as `validate-model` against the STL with the harness's own minimal printer and material profiles (`profiles/metrology_printer.json`, `profiles/metrology_material.json`). Its output is reported verbatim and is never treated as evidence for the dimensional checks.

## Case: plate-5mm-rep1 (nominal bore 5.000 mm)

Verdict: **PASS**

#### STL

| quantity | value |
|---|---|
| SHA-256 | 11f36572cd86c4363f65d5a0f7fd5534c1c6bae68611d16adcddd7124b9ee1b4 |
| file format | binary |
| triangles | 5520 |
| vertices (raw / welded) | 16560 / 2760 |
| weld tolerance mm | 0.000001000 |
| undirected edges | 8280 |
| edges appearing twice | 8280 |
| edges not appearing exactly twice | 0 |
| boundary edges | 0 |
| non-manifold edges (>2 faces) | 0 |
| consistent orientation | PASS |
| connected components | 1 |
| surface area mm² | 7117.886586 |
| bounding box min mm | 0.0000, 0.0000, 0.0000 |
| bounding box max mm | 50.0000, 50.0000, 10.0000 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |
| signed volume mm³ | 24804.3065 |
| analytic volume mm³ | 24803.6505 |
| volume error mm³ / % | 0.6560 / 0.002645 |
| measured bore diameter mm (mean LSQ fit) | 4.999922 |
| worst vertex diameter deviation mm | 0.000386 |

**bottom section** (plane z = 0.0010 mm, 148 intersection segments, 1 loops, 2 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 90 |
| fitted centre (x, y) mm | (25.000006, 25.000011) |
| centre distance from (25, 25) mm | 0.000012 |
| least-squares fit diameter mm | 4.999927 |
| vertex diameter min mm | 4.999645 |
| vertex diameter max mm | 5.000026 |
| vertex diameter mean mm | 4.999927 |
| vertex diameter std mm | 0.000081258 |
| vertex diameter p01 / p50 / p99 mm | 4.999684 / 4.999955 / 5.000021 |
| area-equivalent diameter mm | 4.988362 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973453 |
| polygon area mm² | 19.543657 |
| perimeter mm | 15.689637 |

**top section** (plane z = 9.9990 mm, 145 intersection segments, 2 loops, 0 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 87 |
| fitted centre (x, y) mm | (25.000011, 25.000008) |
| centre distance from (25, 25) mm | 0.000014 |
| least-squares fit diameter mm | 4.999916 |
| vertex diameter min mm | 4.999614 |
| vertex diameter max mm | 5.000027 |
| vertex diameter mean mm | 4.999916 |
| vertex diameter std mm | 0.000089927 |
| vertex diameter p01 / p50 / p99 mm | 4.999675 / 4.999958 / 5.000024 |
| area-equivalent diameter mm | 4.987156 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973424 |
| polygon area mm² | 19.534209 |
| perimeter mm | 15.687742 |

**STL checks**

| check | result |
|---|---|
| closed_surface | PASS |
| every_edge_exactly_twice | PASS |
| consistent_outward_orientation | PASS |
| no_degenerate_triangles | PASS |
| exactly_one_component | PASS |
| envelope_within_tolerance | PASS |
| bore_center_within_tolerance | PASS |
| diameter_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### trimesh cross-check (does not decide any verdict)

| quantity | value |
|---|---|
| trimesh version | 5.2.2 |
| triangles | 5520 |
| vertices | 2760 |
| watertight | PASS |
| winding consistent | PASS |
| volume mm³ | 24804.3065 |
| body count | 1 |
| euler number | 0 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

#### STEP

| quantity | value |
|---|---|
| SHA-256 | e7ce24fcc960df865ad5dc67663faf70b13e66d8da316819319b538b21a8c905 |
| reader | cadquery/OCP |
| cadquery version | 2.8.0 |
| OCP version | 7.9.3.1 |
| header FILE_NAME | FILE_NAME('plate5.step','',(''),(''),'SolidCraft','SolidCraft',''); |
| header FILE_SCHEMA | FILE_SCHEMA(('AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }')); |
| solids | 1 |
| faces | 7 |
| face surface types | {"plane": 6, "cylinder": 1} |
| cylindrical faces | 1 |
| B-rep volume mm³ | 24803.6505 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

Cylindrical face: radius 2.500000 mm (diameter 5.000000 mm), axis through (25.000000, 25.000000, 0.000000) direction (0.000000000, 0.000000000, 1.000000000).

| check | result |
|---|---|
| cylindrical_face_present | PASS |
| all_cylindrical_faces_match_bore | PASS |
| exactly_one_solid | PASS |
| envelope_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### PrintProof3D (separate result, not a metrology check)

Command: `WORKSPACE/solidcraft-metrology/PrintProof3D/target/release/printproof3d.exe validate-model --model WORKSPACE/solidcraft-metrology/artifacts/plate-5mm-rep1/plate5.stl --printer WORKSPACE/solidcraft-metrology/profiles/metrology_printer.json --material WORKSPACE/solidcraft-metrology/profiles/metrology_material.json`

Exit code: 1. Harness status: `nonzero_exit`.
Reported status: `warning`.

Version output: `printproof3d 0.6.2`

Output (triangle coordinate arrays omitted for readability):

```json
{
  "status": "warning",
  "target_printer_profile": "Metrology_SyntheticTestRig",
  "target_material_profile": "Metrology Reference PLA",
  "model": {
    "file_name": "plate5.stl",
    "units": "mm",
    "bounding_box": {
      "min_x": 0.0,
      "min_y": 0.0,
      "min_z": 0.0,
      "max_x": 50.0,
      "max_y": 50.0,
      "max_z": 10.0
    }
  },
  "issues": [
    {
      "id": "OVERHANG_UNSUPPORTED",
      "severity": "major",
      "message": "Found 831 steep unsupported overhang triangles exceeding material limits (45.0\u00b0).",
      "location": {
        "region": "overhangs",
        "geometry": {
          "type": "triangles",
          "triangle_count": 831,
          "triangles_omitted": true
        }
      },
      "suggested_fixes": [
        "Add support structures in your slicer software.",
        "Reorient the model to reduce overhang angles."
      ]
    }
  ],
  "confidence_level": "high",
  "sliced_settings_assumed": null
}
```

_PrintProof3D output is reported as produced. It is not a geometry metrology result and does not substitute for the STL/STEP checks._


## Case: plate-5mm-rep2 (nominal bore 5.000 mm)

Verdict: **PASS**

#### STL

| quantity | value |
|---|---|
| SHA-256 | 11f36572cd86c4363f65d5a0f7fd5534c1c6bae68611d16adcddd7124b9ee1b4 |
| file format | binary |
| triangles | 5520 |
| vertices (raw / welded) | 16560 / 2760 |
| weld tolerance mm | 0.000001000 |
| undirected edges | 8280 |
| edges appearing twice | 8280 |
| edges not appearing exactly twice | 0 |
| boundary edges | 0 |
| non-manifold edges (>2 faces) | 0 |
| consistent orientation | PASS |
| connected components | 1 |
| surface area mm² | 7117.886586 |
| bounding box min mm | 0.0000, 0.0000, 0.0000 |
| bounding box max mm | 50.0000, 50.0000, 10.0000 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |
| signed volume mm³ | 24804.3065 |
| analytic volume mm³ | 24803.6505 |
| volume error mm³ / % | 0.6560 / 0.002645 |
| measured bore diameter mm (mean LSQ fit) | 4.999922 |
| worst vertex diameter deviation mm | 0.000386 |

**bottom section** (plane z = 0.0010 mm, 148 intersection segments, 1 loops, 2 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 90 |
| fitted centre (x, y) mm | (25.000006, 25.000011) |
| centre distance from (25, 25) mm | 0.000012 |
| least-squares fit diameter mm | 4.999927 |
| vertex diameter min mm | 4.999645 |
| vertex diameter max mm | 5.000026 |
| vertex diameter mean mm | 4.999927 |
| vertex diameter std mm | 0.000081258 |
| vertex diameter p01 / p50 / p99 mm | 4.999684 / 4.999955 / 5.000021 |
| area-equivalent diameter mm | 4.988362 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973453 |
| polygon area mm² | 19.543657 |
| perimeter mm | 15.689637 |

**top section** (plane z = 9.9990 mm, 145 intersection segments, 2 loops, 0 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 87 |
| fitted centre (x, y) mm | (25.000011, 25.000008) |
| centre distance from (25, 25) mm | 0.000014 |
| least-squares fit diameter mm | 4.999916 |
| vertex diameter min mm | 4.999614 |
| vertex diameter max mm | 5.000027 |
| vertex diameter mean mm | 4.999916 |
| vertex diameter std mm | 0.000089927 |
| vertex diameter p01 / p50 / p99 mm | 4.999675 / 4.999958 / 5.000024 |
| area-equivalent diameter mm | 4.987156 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973424 |
| polygon area mm² | 19.534209 |
| perimeter mm | 15.687742 |

**STL checks**

| check | result |
|---|---|
| closed_surface | PASS |
| every_edge_exactly_twice | PASS |
| consistent_outward_orientation | PASS |
| no_degenerate_triangles | PASS |
| exactly_one_component | PASS |
| envelope_within_tolerance | PASS |
| bore_center_within_tolerance | PASS |
| diameter_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### trimesh cross-check (does not decide any verdict)

| quantity | value |
|---|---|
| trimesh version | 5.2.2 |
| triangles | 5520 |
| vertices | 2760 |
| watertight | PASS |
| winding consistent | PASS |
| volume mm³ | 24804.3065 |
| body count | 1 |
| euler number | 0 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

#### STEP

| quantity | value |
|---|---|
| SHA-256 | e7ce24fcc960df865ad5dc67663faf70b13e66d8da316819319b538b21a8c905 |
| reader | cadquery/OCP |
| cadquery version | 2.8.0 |
| OCP version | 7.9.3.1 |
| header FILE_NAME | FILE_NAME('plate5.step','',(''),(''),'SolidCraft','SolidCraft',''); |
| header FILE_SCHEMA | FILE_SCHEMA(('AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }')); |
| solids | 1 |
| faces | 7 |
| face surface types | {"plane": 6, "cylinder": 1} |
| cylindrical faces | 1 |
| B-rep volume mm³ | 24803.6505 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

Cylindrical face: radius 2.500000 mm (diameter 5.000000 mm), axis through (25.000000, 25.000000, 0.000000) direction (0.000000000, 0.000000000, 1.000000000).

| check | result |
|---|---|
| cylindrical_face_present | PASS |
| all_cylindrical_faces_match_bore | PASS |
| exactly_one_solid | PASS |
| envelope_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### PrintProof3D (separate result, not a metrology check)

Command: `WORKSPACE/solidcraft-metrology/PrintProof3D/target/release/printproof3d.exe validate-model --model WORKSPACE/solidcraft-metrology/artifacts/plate-5mm-rep2/plate5.stl --printer WORKSPACE/solidcraft-metrology/profiles/metrology_printer.json --material WORKSPACE/solidcraft-metrology/profiles/metrology_material.json`

Exit code: 1. Harness status: `nonzero_exit`.
Reported status: `warning`.

Version output: `printproof3d 0.6.2`

Output (triangle coordinate arrays omitted for readability):

```json
{
  "status": "warning",
  "target_printer_profile": "Metrology_SyntheticTestRig",
  "target_material_profile": "Metrology Reference PLA",
  "model": {
    "file_name": "plate5.stl",
    "units": "mm",
    "bounding_box": {
      "min_x": 0.0,
      "min_y": 0.0,
      "min_z": 0.0,
      "max_x": 50.0,
      "max_y": 50.0,
      "max_z": 10.0
    }
  },
  "issues": [
    {
      "id": "OVERHANG_UNSUPPORTED",
      "severity": "major",
      "message": "Found 831 steep unsupported overhang triangles exceeding material limits (45.0\u00b0).",
      "location": {
        "region": "overhangs",
        "geometry": {
          "type": "triangles",
          "triangle_count": 831,
          "triangles_omitted": true
        }
      },
      "suggested_fixes": [
        "Add support structures in your slicer software.",
        "Reorient the model to reduce overhang angles."
      ]
    }
  ],
  "confidence_level": "high",
  "sliced_settings_assumed": null
}
```

_PrintProof3D output is reported as produced. It is not a geometry metrology result and does not substitute for the STL/STEP checks._


## Case: plate-5mm-rep3 (nominal bore 5.000 mm)

Verdict: **PASS**

#### STL

| quantity | value |
|---|---|
| SHA-256 | 11f36572cd86c4363f65d5a0f7fd5534c1c6bae68611d16adcddd7124b9ee1b4 |
| file format | binary |
| triangles | 5520 |
| vertices (raw / welded) | 16560 / 2760 |
| weld tolerance mm | 0.000001000 |
| undirected edges | 8280 |
| edges appearing twice | 8280 |
| edges not appearing exactly twice | 0 |
| boundary edges | 0 |
| non-manifold edges (>2 faces) | 0 |
| consistent orientation | PASS |
| connected components | 1 |
| surface area mm² | 7117.886586 |
| bounding box min mm | 0.0000, 0.0000, 0.0000 |
| bounding box max mm | 50.0000, 50.0000, 10.0000 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |
| signed volume mm³ | 24804.3065 |
| analytic volume mm³ | 24803.6505 |
| volume error mm³ / % | 0.6560 / 0.002645 |
| measured bore diameter mm (mean LSQ fit) | 4.999922 |
| worst vertex diameter deviation mm | 0.000386 |

**bottom section** (plane z = 0.0010 mm, 148 intersection segments, 1 loops, 2 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 90 |
| fitted centre (x, y) mm | (25.000006, 25.000011) |
| centre distance from (25, 25) mm | 0.000012 |
| least-squares fit diameter mm | 4.999927 |
| vertex diameter min mm | 4.999645 |
| vertex diameter max mm | 5.000026 |
| vertex diameter mean mm | 4.999927 |
| vertex diameter std mm | 0.000081258 |
| vertex diameter p01 / p50 / p99 mm | 4.999684 / 4.999955 / 5.000021 |
| area-equivalent diameter mm | 4.988362 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973453 |
| polygon area mm² | 19.543657 |
| perimeter mm | 15.689637 |

**top section** (plane z = 9.9990 mm, 145 intersection segments, 2 loops, 0 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 87 |
| fitted centre (x, y) mm | (25.000011, 25.000008) |
| centre distance from (25, 25) mm | 0.000014 |
| least-squares fit diameter mm | 4.999916 |
| vertex diameter min mm | 4.999614 |
| vertex diameter max mm | 5.000027 |
| vertex diameter mean mm | 4.999916 |
| vertex diameter std mm | 0.000089927 |
| vertex diameter p01 / p50 / p99 mm | 4.999675 / 4.999958 / 5.000024 |
| area-equivalent diameter mm | 4.987156 |
| inscribed diameter mm (fit centre to nearest chord) | 4.973424 |
| polygon area mm² | 19.534209 |
| perimeter mm | 15.687742 |

**STL checks**

| check | result |
|---|---|
| closed_surface | PASS |
| every_edge_exactly_twice | PASS |
| consistent_outward_orientation | PASS |
| no_degenerate_triangles | PASS |
| exactly_one_component | PASS |
| envelope_within_tolerance | PASS |
| bore_center_within_tolerance | PASS |
| diameter_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### trimesh cross-check (does not decide any verdict)

| quantity | value |
|---|---|
| trimesh version | 5.2.2 |
| triangles | 5520 |
| vertices | 2760 |
| watertight | PASS |
| winding consistent | PASS |
| volume mm³ | 24804.3065 |
| body count | 1 |
| euler number | 0 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

#### STEP

| quantity | value |
|---|---|
| SHA-256 | e7ce24fcc960df865ad5dc67663faf70b13e66d8da316819319b538b21a8c905 |
| reader | cadquery/OCP |
| cadquery version | 2.8.0 |
| OCP version | 7.9.3.1 |
| header FILE_NAME | FILE_NAME('plate5.step','',(''),(''),'SolidCraft','SolidCraft',''); |
| header FILE_SCHEMA | FILE_SCHEMA(('AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }')); |
| solids | 1 |
| faces | 7 |
| face surface types | {"plane": 6, "cylinder": 1} |
| cylindrical faces | 1 |
| B-rep volume mm³ | 24803.6505 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

Cylindrical face: radius 2.500000 mm (diameter 5.000000 mm), axis through (25.000000, 25.000000, 0.000000) direction (0.000000000, 0.000000000, 1.000000000).

| check | result |
|---|---|
| cylindrical_face_present | PASS |
| all_cylindrical_faces_match_bore | PASS |
| exactly_one_solid | PASS |
| envelope_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### PrintProof3D (separate result, not a metrology check)

Command: `WORKSPACE/solidcraft-metrology/PrintProof3D/target/release/printproof3d.exe validate-model --model WORKSPACE/solidcraft-metrology/artifacts/plate-5mm-rep3/plate5.stl --printer WORKSPACE/solidcraft-metrology/profiles/metrology_printer.json --material WORKSPACE/solidcraft-metrology/profiles/metrology_material.json`

Exit code: 1. Harness status: `nonzero_exit`.
Reported status: `warning`.

Version output: `printproof3d 0.6.2`

Output (triangle coordinate arrays omitted for readability):

```json
{
  "status": "warning",
  "target_printer_profile": "Metrology_SyntheticTestRig",
  "target_material_profile": "Metrology Reference PLA",
  "model": {
    "file_name": "plate5.stl",
    "units": "mm",
    "bounding_box": {
      "min_x": 0.0,
      "min_y": 0.0,
      "min_z": 0.0,
      "max_x": 50.0,
      "max_y": 50.0,
      "max_z": 10.0
    }
  },
  "issues": [
    {
      "id": "OVERHANG_UNSUPPORTED",
      "severity": "major",
      "message": "Found 831 steep unsupported overhang triangles exceeding material limits (45.0\u00b0).",
      "location": {
        "region": "overhangs",
        "geometry": {
          "type": "triangles",
          "triangle_count": 831,
          "triangles_omitted": true
        }
      },
      "suggested_fixes": [
        "Add support structures in your slicer software.",
        "Reorient the model to reduce overhang angles."
      ]
    }
  ],
  "confidence_level": "high",
  "sliced_settings_assumed": null
}
```

_PrintProof3D output is reported as produced. It is not a geometry metrology result and does not substitute for the STL/STEP checks._


## Case: plate-8mm-01 (nominal bore 8.000 mm)

Verdict: **PASS**

#### STL

| quantity | value |
|---|---|
| SHA-256 | 86fd3232a8ba63523ba90edaa03868c67a69579de0c1583fc9baffcf5f65dae5 |
| file format | binary |
| triangles | 4736 |
| vertices (raw / welded) | 14208 / 2368 |
| weld tolerance mm | 0.000001000 |
| undirected edges | 7104 |
| edges appearing twice | 7104 |
| edges not appearing exactly twice | 0 |
| boundary edges | 0 |
| non-manifold edges (>2 faces) | 0 |
| consistent orientation | PASS |
| connected components | 1 |
| surface area mm² | 7150.820241 |
| bounding box min mm | 0.0000, 0.0000, 0.0000 |
| bounding box max mm | 50.0000, 50.0000, 10.0000 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |
| signed volume mm³ | 24498.5090 |
| analytic volume mm³ | 24497.3452 |
| volume error mm³ / % | 1.1638 / 0.004751 |
| measured bore diameter mm (mean LSQ fit) | 7.999960 |
| worst vertex diameter deviation mm | 0.000268 |

**bottom section** (plane z = 0.0010 mm, 183 intersection segments, 1 loops, 4 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 124 |
| fitted centre (x, y) mm | (25.000001, 25.000002) |
| centre distance from (25, 25) mm | 0.000002 |
| least-squares fit diameter mm | 7.999961 |
| vertex diameter min mm | 7.999856 |
| vertex diameter max mm | 8.000006 |
| vertex diameter mean mm | 7.999961 |
| vertex diameter std mm | 0.000041622 |
| vertex diameter p01 / p50 / p99 mm | 7.999865 / 7.999980 / 8.000006 |
| area-equivalent diameter mm | 7.993621 |
| inscribed diameter mm (fit centre to nearest chord) | 7.989280 |
| polygon area mm² | 50.185350 |
| perimeter mm | 25.122708 |

**top section** (plane z = 9.9990 mm, 190 intersection segments, 1 loops, 10 vertices with degree != 2)

| quantity | value |
|---|---|
| point count | 130 |
| fitted centre (x, y) mm | (24.999998, 25.000000) |
| centre distance from (25, 25) mm | 0.000002 |
| least-squares fit diameter mm | 7.999959 |
| vertex diameter min mm | 7.999732 |
| vertex diameter max mm | 8.000005 |
| vertex diameter mean mm | 7.999959 |
| vertex diameter std mm | 0.000050279 |
| vertex diameter p01 / p50 / p99 mm | 7.999791 / 7.999981 / 8.000004 |
| area-equivalent diameter mm | 7.993622 |
| inscribed diameter mm (fit centre to nearest chord) | 7.989287 |
| polygon area mm² | 50.185366 |
| perimeter mm | 25.122716 |

**STL checks**

| check | result |
|---|---|
| closed_surface | PASS |
| every_edge_exactly_twice | PASS |
| consistent_outward_orientation | PASS |
| no_degenerate_triangles | PASS |
| exactly_one_component | PASS |
| envelope_within_tolerance | PASS |
| bore_center_within_tolerance | PASS |
| diameter_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### trimesh cross-check (does not decide any verdict)

| quantity | value |
|---|---|
| trimesh version | 5.2.2 |
| triangles | 4736 |
| vertices | 2368 |
| watertight | PASS |
| winding consistent | PASS |
| volume mm³ | 24498.5090 |
| body count | 1 |
| euler number | 0 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

#### STEP

| quantity | value |
|---|---|
| SHA-256 | d5fd2ef3669e4bb1bcef160fc04544192c08b10c449de47df5b2e2d4cfd408f8 |
| reader | cadquery/OCP |
| cadquery version | 2.8.0 |
| OCP version | 7.9.3.1 |
| header FILE_NAME | FILE_NAME('plate8.step','',(''),(''),'SolidCraft','SolidCraft',''); |
| header FILE_SCHEMA | FILE_SCHEMA(('AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }')); |
| solids | 1 |
| faces | 7 |
| face surface types | {"plane": 6, "cylinder": 1} |
| cylindrical faces | 1 |
| B-rep volume mm³ | 24497.3452 |
| bounding box extent mm | 50.0000, 50.0000, 10.0000 |

Cylindrical face: radius 4.000000 mm (diameter 8.000000 mm), axis through (25.000000, 25.000000, 0.000000) direction (0.000000000, 0.000000000, 1.000000000).

| check | result |
|---|---|
| cylindrical_face_present | PASS |
| all_cylindrical_faces_match_bore | PASS |
| exactly_one_solid | PASS |
| envelope_within_tolerance | PASS |
| volume_within_tolerance | PASS |


#### PrintProof3D (separate result, not a metrology check)

Command: `WORKSPACE/solidcraft-metrology/PrintProof3D/target/release/printproof3d.exe validate-model --model WORKSPACE/solidcraft-metrology/artifacts/plate-8mm-01/plate8.stl --printer WORKSPACE/solidcraft-metrology/profiles/metrology_printer.json --material WORKSPACE/solidcraft-metrology/profiles/metrology_material.json`

Exit code: 1. Harness status: `nonzero_exit`.
Reported status: `warning`.

Version output: `printproof3d 0.6.2`

Output (triangle coordinate arrays omitted for readability):

```json
{
  "status": "warning",
  "target_printer_profile": "Metrology_SyntheticTestRig",
  "target_material_profile": "Metrology Reference PLA",
  "model": {
    "file_name": "plate8.stl",
    "units": "mm",
    "bounding_box": {
      "min_x": 0.0,
      "min_y": 0.0,
      "min_z": 0.0,
      "max_x": 50.0,
      "max_y": 50.0,
      "max_z": 10.0
    }
  },
  "issues": [
    {
      "id": "OVERHANG_UNSUPPORTED",
      "severity": "major",
      "message": "Found 423 steep unsupported overhang triangles exceeding material limits (45.0\u00b0).",
      "location": {
        "region": "overhangs",
        "geometry": {
          "type": "triangles",
          "triangle_count": 423,
          "triangles_omitted": true
        }
      },
      "suggested_fixes": [
        "Add support structures in your slicer software.",
        "Reorient the model to reduce overhang angles."
      ]
    }
  ],
  "confidence_level": "high",
  "sliced_settings_assumed": null
}
```

_PrintProof3D output is reported as produced. It is not a geometry metrology result and does not substitute for the STL/STEP checks._


## Checks not performed or not established

- SolidCraft was not run by this harness; artifact provenance was not verified.
- Native .sc documents were hashed and sized only; their content and feature history were not read or validated.
- The claimed feature history (Plate / Bore / Bore Cut, driving parameter) cannot be established from STL or STEP geometry and was not verified.
- No GUI, desktop or interactive SolidCraft edit was performed or observed.
- No physical measurement, CMM, caliper or printed-part check was performed.
- No slicer or manufacturing validation was performed.
- No repeat beyond the artifacts supplied (three 5 mm runs, one 8 mm run) was performed.
- No material, structural, or print-fit claim is made.
- PrintProof3D was run with harness-authored generic printer/material profiles, not a real machine profile.

## Reproduction

```
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli selftest --outdir WORKSPACE/solidcraft-metrology\self-test
cd WORKSPACE/solidcraft-metrology\harness
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.cli measure --config <cases.json> --outdir <outdir>
WORKSPACE/solidcraft-metrology\.venv312\Scripts\python.exe -m metrology.report --results <outdir>\metrology-results.json --notes <notes.md> --out <outdir>\metrology-report.md
```
