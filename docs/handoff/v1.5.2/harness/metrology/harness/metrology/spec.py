"""Acceptance specification for the SolidCraft plate experiment.

All values here come from the assignment text. Any tolerance that the
assignment did not state numerically is marked as a harness choice so the
report can distinguish a task tolerance from a local one.
"""

# Analytic volume of a 50 x 50 x 10 mm slab minus a centred through-cylinder.
ANALYTIC = {
    5.0: {"diameter_mm": 5.0, "volume_mm3": 24803.6505},
    8.0: {"diameter_mm": 8.0, "volume_mm3": 24497.3452},
}

ENVELOPE_MM = (50.0, 50.0, 10.0)
BORE_CENTER = (25.0, 25.0)

TOLERANCE = {
    # Stated by the assignment.
    "diameter_mm": 0.05,
    "volume_relative": 0.005,
    # Stated as a requirement without a number: 50 x 50 x 10 envelope and a
    # bore at (25, 25). The harness applies 0.05 mm to both and records that
    # choice explicitly in the report.
    "envelope_mm": 0.05,
    "bore_center_mm": 0.05,
    # Harness choice: how small a numerical radius still counts as the bore,
    # and how far the section plane is moved inside the solid.
    "bore_max_radius_mm": 10.0,
    "section_inset_mm": 0.001,
    # Harness choice: vertex welding tolerance for STL topology.
    "weld_mm": 1e-6,
}

# Checks the harness can perform for an STL.
STL_CHECKS = [
    "file_sha256",
    "triangle_count",
    "vertex_count_welded",
    "bounding_box",
    "envelope",
    "boundary_edges",
    "closed_surface",
    "orientable_and_outward",
    "undirected_edge_incidence",
    "degenerate_triangles",
    "surface_area",
    "signed_volume",
    "analytic_volume",
    "connected_components",
    "bore_top_section",
    "bore_bottom_section",
    "bore_center",
    "bore_diameter",
]

STEP_CHECKS = [
    "file_sha256",
    "reader",
    "solid_count",
    "face_count",
    "cylindrical_face_count",
    "cylindrical_radius",
    "cylindrical_axis_location",
    "cylindrical_axis_direction",
    "bounding_box",
    "brep_volume",
]
