"""Deterministic template engine (Stage 5, Slice 1).

Two layers, mirroring tests/test_library_modules.py:
- offline contract tests (no binary): registry match, parameter derivation + clamping,
  deterministic emit, and the analytic bounding box;
- a binary-gated integration test that actually renders each family at its defaults and
  asserts the real mesh is watertight with the bbox the family *declares* — so a template
  whose emit or bbox formula drifts from its module fails loudly. Skipped offline.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

import pytest

from kimcad.config import Config
from kimcad.errors import TemplateResolutionError
from kimcad.ir import DesignPlan, Feature
from kimcad.templates import (
    _SLICEABLE_CAP_MM,
    BBoxTerm,
    ParamSpec,
    TemplateFamily,
    TemplateRegistry,
    _fmt,
    _normalize,
    _singular,
    bind_prompt_dimensions,
    clamp_values,
    default_registry,
    derive_values,
    emit_scad,
)


def _family(name: str, *aliases: str) -> TemplateFamily:
    return TemplateFamily(
        name=name, summary="", object_types=aliases or ("widget",),
        library_file="containers.scad", module="snap_box",
        params=(ParamSpec(name="width", label="W", default=10, min=1, max=20),),
        # All three axes are non-empty: the registry now rejects a family with an empty bbox
        # axis (ENG-504), so a minimal test family must declare each one.
        bbox_x=(BBoxTerm(ref="width"),), bbox_y=(BBoxTerm(ref="width"),), bbox_z=(BBoxTerm(ref="width"),),
    )


def _plan(object_type: str, *, dimensions=None, bbox=None) -> DesignPlan:
    return DesignPlan(
        object_type=object_type,
        summary="t",
        dimensions=dimensions or {},
        bounding_box_mm=bbox,
        printer="bambu_p2s",
        material="pla",
    )


# --- registry / matching -----------------------------------------------------------

# The declared family set — the SINGLE place to acknowledge a new family (#19). The registry
# is asserted against this below, so adding a family without listing it here (or vice versa)
# fails loud: a deliberate "declare your new family" tripwire, but DRY (one literal, not the
# old scattered `== 7`s).
EXPECTED_FAMILY_NAMES = frozenset(
    {
        "snap_box", "box", "enclosure", "tube", "wall_hook", "cable_clip", "drawer_divider",
        # #19 slice 2: library modules that shipped unused, now selectable families
        "pegboard_hook", "spool_holder", "l_bracket",
        # #19 slice 3: frames (Kim's design world)
        "picture_frame", "certificate_frame", "mat_board", "floating_frame",
        "shadow_box_frame", "lithophane_frame",
        # #19 slice 4: hangers
        "sawtooth_hanger", "keyhole_hanger_plate", "hidden_rod_shelf_bracket",
        # #19 slice 5: zen trays / dishes / incense holders
        "ring_dish", "incense_cone_holder", "incense_stick_holder", "catchall_tray",
        "soap_dish", "handled_tray", "zen_garden_tray",
        # #19 slice 6: holders/cups + planters
        "tealight_holder", "taper_candle_holder", "luminary_base", "bud_vase_sleeve",
        "pencil_cup", "propagation_station", "planter_pot", "planter_saucer",
        "bonsai_pot", "succulent_pot",
        # #19 slice 7: flat decor + ornaments
        "coaster_with_rim", "trivet", "bookend", "geometric_wall_tile", "tile_connector_clip",
        "ornament_blank", "ornament_cap", "gift_box_lid", "jar_lid",
        # #19 slice 8: stands / easels + ledges / rails
        "wedge_easel_stand", "display_riser", "slanted_sign_holder", "desk_nameplate_holder",
        "place_card_holder", "picture_ledge_shelf", "peg_hook_rail", "j_decor_hook",
        "plate_display_stand",
        # #19 slice 9: frame joinery + profile hangers
        "canvas_stretcher_corner", "frame_corner_clamp", "frame_corner_joiner",
        "frame_turn_button", "frame_backing_clip", "wire_loop_hanger",
        "z_clip_panel_hanger", "art_french_cleat_pair", "picture_rail_hook",
        "d_ring_strap_hanger",
        # #19 slice 10: generic ports — rings/plates/brackets
        "washer", "dowel_pin", "bumper_foot", "mounting_flange", "pierced_mount_pad",
        "faceplate", "vesa_plate", "corner_gusset", "pcb_standoff", "french_cleat_rail",
        "heatset_insert_boss",
        # #19 slice 11: boxes + specialty
        "snap_fit_box", "hinged_lid_box", "clamp_block", "cable_raceway", "bar_pull_handle",
        "phone_dock", "funnel", "gridfinity_bin", "gridfinity_baseplate", "threaded_nut",
        "threaded_bolt",
    }
)


def test_registry_exposes_the_builtin_families():
    names = {f.name for f in default_registry().families()}
    assert names == EXPECTED_FAMILY_NAMES


def test_every_family_declares_a_valid_tier():
    # #19: every family carries an honesty tier. The original geometry-honest built-ins are
    # all "benchmarked"; "baseline" is reserved for families with a real fitness caveat
    # (a frame seats glass+art; a tealight cup seats a metal cup; threads are relief-only).
    fams = default_registry().families()
    assert all(f.tier in ("benchmarked", "baseline") for f in fams)
    originals = {"snap_box", "box", "enclosure", "tube", "wall_hook", "cable_clip", "drawer_divider"}
    by_name = {f.name: f for f in fams}
    assert all(by_name[n].tier == "benchmarked" for n in originals)
    # The expansion introduced baseline families — prove the tier is actually exercised.
    assert any(f.tier == "baseline" for f in fams)


@pytest.mark.parametrize(
    "object_type,expected",
    [
        ("box", "snap_box"),
        ("case", "snap_box"),
        ("tray", "box"),
        ("bin", "box"),
        ("enclosure", "enclosure"),
        ("tube", "tube"),
        ("spacer", "tube"),
        ("hook", "wall_hook"),
        ("coat hook", "wall_hook"),
        ("cable clip", "cable_clip"),
        ("drawer divider", "drawer_divider"),
        # TPL-005 (release-gate #5): observed default-model vocabulary — a bare "dish"
        # (qwen3.5:9b said object_type='dish' for the trinket-dish landing chip) resolves
        # to the generic shallow-well family instead of dead-ending at codegen.
        ("dish", "ring_dish"),
        ("trinket_dish", "ring_dish"),
    ],
)
def test_match_resolves_object_type_aliases(object_type, expected):
    match = default_registry().match(_plan(object_type))
    assert match is not None and match.family.name == expected


@pytest.mark.parametrize("written", ["Wall Hook", "wall-hook", "wall_hook", "WALL  HOOK"])
def test_match_normalizes_separators_and_case(written):
    match = default_registry().match(_plan(written))
    assert match is not None and match.family.name == "wall_hook"


@pytest.mark.parametrize("plural,expected", [("hooks", "wall_hook"), ("bins", "box"), ("tubes", "tube")])
def test_match_handles_simple_plurals(plural, expected):
    match = default_registry().match(_plan(plural))
    assert match is not None and match.family.name == expected


def test_match_returns_none_for_unknown_object_type():
    assert default_registry().match(_plan("articulated dragon")) is None


def test_match_handles_es_plural_via_explicit_alias():
    # "boxes" can't be -s stripped to "box"; it's covered by an explicit alias (TPL-004).
    match = default_registry().match(_plan("boxes"))
    assert match is not None and match.family.name == "snap_box"


def test_first_object_type_self_routes_to_its_own_family():
    # TE-1 (#19 QA-19-01/02): a family's FIRST object_type is shown as the library-card label and
    # the seed prompt, so typing it back MUST resolve to that same family. A first alias that
    # singularizes onto (or is shadowed by) another family would mean clicking a card seeds a
    # prompt that routes elsewhere — caught here for every built-in.
    reg = default_registry()
    for fam in reg.families():
        first = fam.object_types[0]
        match = reg.match(_plan(first))
        assert match is not None and match.family.name == fam.name, (
            f"family '{fam.name}' first object_type '{first}' routed to "
            f"'{None if match is None else match.family.name}'"
        )


# TE-1 (#19 QA-19-01/02): the curated natural-phrase coverage table — common typed prompts that
# previously fell through to the LLM codegen path must now route to the intended template family.
@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("hex nut", "threaded_nut"),
        ("nut", "threaded_nut"),
        ("bolt", "threaded_bolt"),
        ("plate", "pierced_mount_pad"),
        ("vase", "bud_vase_sleeve"),
        ("pot", "planter_pot"),
        ("coaster", "coaster_with_rim"),
        ("tealight", "tealight_holder"),
        ("dowel", "dowel_pin"),
        ("easel", "wedge_easel_stand"),
        ("phone stand", "phone_dock"),
        ("sign holder", "slanted_sign_holder"),
        ("name plate", "desk_nameplate_holder"),
        ("incense", "incense_stick_holder"),
        ("ornament", "ornament_blank"),
        ("candle", "taper_candle_holder"),
    ],
)
def test_natural_phrase_routes_to_expected_family(phrase, expected):
    match = default_registry().match(_plan(phrase))
    assert match is not None and match.family.name == expected, (
        f"'{phrase}' routed to {None if match is None else match.family.name}, expected {expected}"
    )


# ENG-002 / UX-001: the conservative multi-word containment fallback. A qualified phrasing whose
# object_type CONTAINS a multi-word family alias as a contiguous whole-word run routes to that
# family (longest alias wins), so the landing examples and natural user phrasings build on the
# deterministic template path instead of dead-ending at the experimental-codegen offer.
@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("desk cable clip", "cable_clip"),
        ("a 3 mm desk cable clip", "cable_clip"),  # extra qualifiers + stray words around the alias
        ("wall mounted spool holder", "spool_holder"),
        ("small project box", "snap_box"),  # "project box" is contained; bare "box" is exact-only
        ("round trinket dish", "ring_dish"),
        # TPL-005 (release-gate #5): the default model's own vocabulary for the landing
        # examples, measured 4 samples/prompt on qwen3.5:9b. The enclosure-flavored lid
        # phrasings route to the two-part enclosure family; the box-flavored ones were
        # already owned ("box with lid" -> snap_fit_box via longest-containment beating
        # snap_box's 2-word "project box" — locked here so a lidded request keeps building
        # a two-part box, never the sealed watertight snap_box).
        ("enclosure with lid", "enclosure"),
        ("small enclosure with lid", "enclosure"),
        ("project box with lid", "snap_fit_box"),
    ],
)
def test_qualified_phrase_contains_multiword_alias_routes(phrase, expected):
    match = default_registry().match(_plan(phrase))
    assert match is not None and match.family.name == expected, (
        f"'{phrase}' routed to {None if match is None else match.family.name}, expected {expected}"
    )


# The containment fallback must stay CONSERVATIVE: a SINGLE-word alias ("box", "ring", "hook")
# must NOT be matched by substring, or "souvenir box" / "ring binder" would be hijacked. These
# phrases contain only single-word aliases (or none), so they correctly fall through to None — the
# experimental-codegen offer — exactly as before the broadening.
@pytest.mark.parametrize("phrase", ["souvenir box", "ring binder", "skateboard"])
def test_containment_does_not_hijack_single_word_aliases(phrase):
    assert default_registry().match(_plan(phrase)) is None


def test_registry_rejects_duplicate_alias():
    # Two families claiming the same normalized alias must fail loudly, not silently
    # shadow each other (TPL-002).
    with pytest.raises(ValueError, match="duplicate template alias"):
        TemplateRegistry((_family("a", "widget"), _family("b", "widget")))


def test_builtin_registry_constructs_without_alias_collision():
    # default_registry() construction itself raises on any collision; reaching here with the
    # full declared family set proves the built-ins have no overlapping aliases.
    assert len(default_registry().families()) == len(EXPECTED_FAMILY_NAMES)


# --- parameter derivation ----------------------------------------------------------

def test_derive_prefers_named_dimensions():
    fam = default_registry().family("snap_box")
    vals = derive_values(fam, _plan("box", dimensions={"width": 50, "depth": 40, "height": 30, "wall": 3}))
    assert vals == {"width": 50, "depth": 40, "height": 30, "wall": 3}


def test_derive_falls_back_to_bounding_box_axes():
    fam = default_registry().family("snap_box")
    vals = derive_values(fam, _plan("box", bbox=[55, 45, 35]))
    assert (vals["width"], vals["depth"], vals["height"]) == (55, 45, 35)
    assert vals["wall"] == 2.0  # no dim, no bbox axis -> family default


def test_derive_falls_back_to_defaults_when_unspecified():
    fam = default_registry().family("snap_box")
    vals = derive_values(fam, _plan("box"))
    assert vals == {"width": 80.0, "depth": 60.0, "height": 40.0, "wall": 2.0}


def test_derive_clamps_out_of_range_dimensions():
    fam = default_registry().family("snap_box")
    vals = derive_values(fam, _plan("box", dimensions={"width": 9999, "depth": 1, "wall": 99}))
    assert vals["width"] == 170.0  # clamped to the sliceable footprint max (QA-502)
    assert vals["depth"] == 10.0   # clamped to min
    # wall clamps to its own max (8.0), then the ENG-501 cavity rule holds it under half the
    # smallest dimension so the box can't become a solid block: depth=10 -> wall <= 0.5*10 - 1 = 4.
    assert vals["wall"] == 4.0


def test_box_wall_cannot_collapse_to_a_solid_block():
    # ENG-501: a thick wall on a small box must NOT collapse the cavity into a silently-solid block
    # (which still gates PASS on its outer bbox). The cavity rule holds wall under half of EVERY
    # outer dimension minus a 1 mm minimum cavity, for both the closed and open box families.
    for name in ("snap_box", "box"):
        fam = default_registry().family(name)
        for dim in (10, 20, 40):
            v = clamp_values(fam, {"width": dim, "depth": dim, "height": dim, "wall": 8})
            assert v["wall"] <= 0.5 * dim - 1.0 + 1e-9, (name, dim, v["wall"])
            assert dim - 2 * v["wall"] >= 2.0 - 1e-9  # a real >=2 mm cavity remains on each axis


def test_footprint_capped_to_sliceable_envelope():
    # QA-502: the X/Y footprint can't exceed the reference printers' sliceable plate (OrcaSlicer's
    # auto-arrange clearance makes it smaller than the 256 mm bed), so a slider/LLM value can't pass
    # the gate then fail to slice. Height stays free to the bed height.
    fam = default_registry().family("snap_box")
    v = clamp_values(fam, {"width": 250, "depth": 250, "height": 250, "wall": 2})
    # EVERY outer dimension caps at the sliceable footprint side — the auto-orient can rotate any
    # axis onto the bed, so a 170x170x170 cube is the worst corner and it slices.
    assert v["width"] == 170.0 and v["depth"] == 170.0 and v["height"] == 170.0


def test_emit_scad_reflects_changed_values_without_a_renderer():
    # TEST-501: a binary-free proof that a re-render at new values actually changes the geometry
    # SOURCE (emit_scad embeds the new dimension), so the offline suite isn't blind to a slider that
    # silently renders the same shape when the OpenSCAD binary is absent (the offline stub renderer).
    fam = default_registry().family("snap_box")
    s80 = emit_scad(fam, clamp_values(fam, {"width": 80, "depth": 60, "height": 40, "wall": 2}))
    s120 = emit_scad(fam, clamp_values(fam, {"width": 120, "depth": 60, "height": 40, "wall": 2}))
    # The value lives in the hoisted top-level Customizer variable (`width = 80; // [min:step:max]`).
    assert "width = 80;" in s80 and "width = 120;" in s120 and s80 != s120


def test_drawer_divider_compartments_capped_to_length():
    # ENG-505: too many compartments for a short frame would overlap the (compartments-1) cross-walls
    # into a solid block; the count is capped to <= length/4 and stays a whole number.
    # TEST-009: named expectations, not inline arithmetic — the cap rule is length/4.
    frame_length_mm = 12
    max_compartments_for_frame = frame_length_mm // 4  # == 3 bays
    fam = default_registry().family("drawer_divider")
    v = clamp_values(fam, {"length": frame_length_mm, "depth": 80, "height": 50, "compartments": 12})
    assert v["compartments"] == int(v["compartments"])  # a whole count, never half a compartment
    assert 1 <= v["compartments"] <= max_compartments_for_frame


def test_registry_rejects_a_family_with_an_empty_bbox_axis():
    # ENG-504: a forgotten bbox axis silently reports 0 mm; the registry rejects it at construction.
    bad = TemplateFamily(
        name="b", summary="", object_types=("b",), library_file="containers.scad", module="snap_box",
        params=(ParamSpec(name="width", label="W", default=10, min=1, max=20),),
        bbox_x=(BBoxTerm(ref="width"),), bbox_y=(BBoxTerm(ref="width"),),  # bbox_z left empty
    )
    with pytest.raises(ValueError, match="empty bbox_z"):
        TemplateRegistry((bad,))


def test_clamp_values_backfills_missing_and_ignores_unknown():
    fam = default_registry().family("snap_box")
    vals = clamp_values(fam, {"width": 100, "bogus": 5})
    assert vals["width"] == 100
    assert vals["depth"] == 60.0  # back-filled default
    assert "bogus" not in vals


def test_clamp_values_coerces_non_numeric_to_default():
    fam = default_registry().family("snap_box")
    vals = clamp_values(fam, {"width": "not-a-number"})
    assert vals["width"] == 80.0


def test_clamp_values_drops_non_finite_to_default():
    # NaN/inf must not survive into emit (TPL-003); they fall back to the default, not a bound.
    fam = default_registry().family("snap_box")
    assert clamp_values(fam, {"width": float("inf")})["width"] == 80.0
    assert clamp_values(fam, {"width": float("nan")})["width"] == 80.0


def test_tube_gap_keeps_bore_inside_the_outer_wall():
    # Independent od/id sliders could otherwise yield id >= od -> degenerate geometry (TPL-001).
    fam = default_registry().family("tube")
    vals = clamp_values(fam, {"od": 4, "id": 190, "height": 12})
    assert vals["id"] < vals["od"]
    assert vals["id"] == 3.0  # od(4) - gap(1)


def test_derive_honors_gap_constraint():
    # BORE-FIX: a bore at or past the outer diameter is REFUSED on the resolution path. It used
    # to be gap-clamped (id 50 on od 10 became id 3), which built a different part from the one
    # asked for. Clamping still applies when the bore FITS and only breaks the wall margin.
    fam = default_registry().family("tube")
    with pytest.raises(TemplateResolutionError, match="cannot fit inside"):
        derive_values(fam, _plan("tube", dimensions={"od": 10, "id": 50}))
    vals = derive_values(fam, _plan("tube", dimensions={"od": 10, "id": 9.5}))
    assert vals["id"] == 9.0  # fits inside od, only the 1 mm wall margin had to give
    assert vals["id"] < vals["od"]


# --- emit --------------------------------------------------------------------------

def test_emit_is_deterministic_and_uses_the_library_module():
    fam = default_registry().family("snap_box")
    scad = emit_scad(fam, {"width": 80, "depth": 60, "height": 40, "wall": 2})
    # Sliders hoisted to top-level Customizer vars (`name = value; // [min:step:max]`); the module is
    # called with those vars so the source is Customizer-friendly. Render is identical (OpenSCAD
    # evaluates the vars to the same values) — proven by the bbox/render tests, not the text here.
    assert "width = 80; // [10:1:170]" in scad
    assert "use <library/containers.scad>;" in scad
    assert "snap_box(width=width, depth=depth, height=height, wall=wall);" in scad


def test_emit_includes_fixed_args_and_formats_integers():
    fam = default_registry().family("drawer_divider")
    scad = emit_scad(fam, {"length": 150, "depth": 80, "height": 50, "compartments": 3})
    assert "use <library/organizers.scad>;" in scad
    assert "compartments = 3;" in scad and "compartments = 3.0;" not in scad  # integer formatting
    assert "compartments=compartments" in scad  # the call references the slider var
    assert "panel_t=2" in scad  # fixed arg stays literal in the call


def test_emit_passes_wall_hook_fixed_geometry():
    fam = default_registry().family("wall_hook")
    scad = emit_scad(fam, {"plate_w": 25, "plate_h": 60, "arm_proj": 35})
    # Sliders hoisted to top-level vars; fixed geometry stays literal in the module call.
    for header in ("plate_w = 25;", "plate_h = 60;", "arm_proj = 35;"):
        assert header in scad
    for call_token in ("plate_w=plate_w", "plate_t=4", "arm_rise=20"):
        assert call_token in scad


def test_emit_hoists_sliders_as_customizer_variables():
    """TinkerQuarry §6.6: template params become top-level Customizer sliders
    (`name = value; // [min:step:max]`, the syntax Studio's customizer parser reads) so the absorbed
    front end can tune a template part; the module call references the vars (render unchanged)."""
    fam = default_registry().family("snap_box")
    scad = emit_scad(fam, {"width": 80, "depth": 60, "height": 40, "wall": 2})
    lines = scad.splitlines()
    assert any(ln.startswith("width = 80; // [") and ln.count(":") == 2 for ln in lines)  # min:step:max
    assert any(ln.startswith("wall = 2; // [") for ln in lines)  # the float param also gets a slider
    assert "snap_box(width=width" in scad  # the call uses the slider vars, not literals
    assert scad.index("width = 80;") < scad.index("snap_box(")  # header precedes the call


@pytest.mark.parametrize("value,integer,expected", [
    (80.0, False, "80"), (2.5, False, "2.5"), (25.4, False, "25.4"), (3.0, True, "3"), (3.4, True, "3"),
])
def test_fmt_renders_clean_openscad_literals(value, integer, expected):
    assert _fmt(value, integer=integer) == expected


# --- analytic bounding box ---------------------------------------------------------

def test_expected_bbox_matches_module_formulas():
    reg = default_registry()
    assert reg.family("snap_box").expected_bbox({"width": 80, "depth": 60, "height": 40, "wall": 2}) == (80, 60, 40)
    assert reg.family("enclosure").expected_bbox(
        {"inner_w": 80, "inner_d": 50, "inner_h": 30, "wall": 2.5}
    ) == (85, 55, 35)
    assert reg.family("wall_hook").expected_bbox({"plate_w": 25, "plate_h": 60, "arm_proj": 35}) == (25, 39, 60)
    assert reg.family("cable_clip").expected_bbox({"cable_d": 6, "width": 20}) == (20, 25, 9)
    assert reg.family("tube").expected_bbox({"od": 16, "id": 8, "height": 12}) == (16, 16, 12)


# TE-2 + TE-3 (#19 ENG-1901/QA-502): an OFFLINE tripwire over EVERY family at both its defaults
# and its all-MAX sliders. The analytic envelope must be finite, all-positive, and within the
# sliceable cap on every axis — pinning the bbox-sanity AND the sliceable cap for all built-ins
# without the OpenSCAD binary (the live render tests above are binary-gated). The all-MAX corner
# is the worst case (auto-orient can put any axis on the bed), and is independently enforced at
# registry construction; here it is asserted per-family so a future bbox-formula edit fails loudly.
@pytest.mark.parametrize("name", [f.name for f in default_registry().families()])
def test_bbox_is_finite_positive_and_within_the_sliceable_cap(name):
    fam = default_registry().family(name)
    at_defaults = clamp_values(fam, {})
    at_max = clamp_values(fam, {p.name: p.max for p in fam.params})
    for label, values in (("defaults", at_defaults), ("max", at_max)):
        bbox = fam.expected_bbox(values)
        for axis, value in zip("XYZ", bbox):
            assert math.isfinite(value), f"{name} {axis} @{label}: non-finite ({value})"
            assert value > 0.0, f"{name} {axis} @{label}: not positive ({value})"
            assert value <= _SLICEABLE_CAP_MM + 0.01, (
                f"{name} {axis} @{label}: {value:.2f} mm exceeds the "
                f"{_SLICEABLE_CAP_MM:.0f} mm sliceable cap"
            )


def test_match_parameters_snapshot_is_in_range_and_typed():
    match = default_registry().match(_plan("box", dimensions={"width": 100}))
    params = {p["name"]: p for p in match.parameters()}
    assert params["width"]["value"] == 100
    assert params["width"]["min"] <= params["width"]["value"] <= params["width"]["max"]
    assert params["wall"]["unit"] == "mm" and params["wall"]["step"] == 0.2


def test_parameters_snapshot_exposes_axis_for_dimensional_params():
    # UX-004: a dimensional parameter carries its X/Y/Z axis so the slider can tag to the
    # viewport's W/D/H pills; a non-dimensional one (wall thickness) carries no axis.
    params = {p["name"]: p for p in default_registry().match(_plan("box")).parameters()}
    assert params["width"]["axis"] == "X"
    assert params["depth"]["axis"] == "Y"
    assert params["height"]["axis"] == "Z"
    assert "axis" not in params["wall"]


def test_singular_stripping_never_collides_across_families():
    # ENG-504: the conservative -s plural stripper must not let one family's alias singularize
    # onto a DIFFERENT family's alias (which would silently mis-match). Holds for all built-ins.
    reg = default_registry()
    alias_owner: dict[str, str] = {}
    for fam in reg.families():
        for alias in fam.object_types:
            alias_owner[_normalize(alias)] = fam.name
    for norm, owner in alias_owner.items():
        singular = _singular(norm)
        if singular != norm and singular in alias_owner:
            assert alias_owner[singular] == owner, (
                f"'{norm}' ({owner}) singularizes to '{singular}' owned by "
                f"'{alias_owner[singular]}' — a cross-family collision"
            )


def test_unknown_bbox_ref_raises():
    fam = TemplateFamily(
        name="x", summary="", object_types=("x",), library_file="containers.scad", module="snap_box",
        params=(ParamSpec(name="width", label="W", default=10, min=1, max=20),),
        bbox_x=(BBoxTerm(ref="nope"),),
    )
    with pytest.raises(KeyError):
        fam.expected_bbox({"width": 10})


# --- binary-gated: the template actually builds what it declares -------------------

def _binary_present() -> bool:
    try:
        return Config.load().binary_path("openscad").exists()
    except Exception:
        return False


@pytest.mark.real_tool
@pytest.mark.skipif(not _binary_present(), reason="OpenSCAD binary not fetched")
@pytest.mark.parametrize("name", [f.name for f in default_registry().families()])
def test_family_renders_watertight_with_its_declared_bbox(name):
    """Each family, emitted at its defaults, must render to a watertight mesh whose real
    envelope equals the family's analytic expected_bbox to mesh-float noise — proving the
    deterministic emit and the bbox formula stay honest against the underlying module."""
    from kimcad.openscad_runner import render_scad
    from kimcad.validation import load_mesh, validate_mesh

    fam = default_registry().family(name)
    values = clamp_values(fam, {})  # all defaults, in range
    scad = emit_scad(fam, values)
    expected = fam.expected_bbox(values)
    cfg = Config.load()
    with tempfile.TemporaryDirectory() as td:
        r = render_scad(
            scad,
            binary=cfg.binary_path("openscad"),
            out_dir=Path(td),
            basename="t",
            output_format=cfg.default_output_format(),
            timeout_s=cfg.limit("openscad_timeout_simple_s"),
            max_output_bytes=cfg.limit("max_output_bytes"),
        )
        _mesh, report = validate_mesh(load_mesh(r.output_path))
    assert report.watertight, f"{name} should render watertight"
    for axis, got, exp in zip("XYZ", report.bounding_box_mm, expected):
        assert abs(got - exp) <= 0.01, f"{name} {axis}: got {got:.4f}, declared {exp:.4f}"


@pytest.mark.real_tool
@pytest.mark.skipif(not _binary_present(), reason="OpenSCAD binary not fetched")
def test_ornament_cap_renders_as_one_connected_body():
    """The ornament cap's hang loop sits on the cap crown; before the fix its bottom arc was
    exactly TANGENT to the top face, a single contact point with zero overlap, so OpenSCAD
    emitted the ring as a second, floating body (a part that falls off the cap). The
    connected-part rule from #37 exposed it. Pin one body, and pin the declared envelope so a
    future connector cannot inflate the part."""
    from kimcad.openscad_runner import render_scad
    from kimcad.validation import load_mesh, validate_mesh

    fam = default_registry().family("ornament_cap")
    values = clamp_values(fam, {})
    scad = emit_scad(fam, values)
    expected = fam.expected_bbox(values)
    cfg = Config.load()
    with tempfile.TemporaryDirectory() as td:
        r = render_scad(
            scad,
            binary=cfg.binary_path("openscad"),
            out_dir=Path(td),
            basename="t",
            output_format=cfg.default_output_format(),
            timeout_s=cfg.limit("openscad_timeout_simple_s"),
            max_output_bytes=cfg.limit("max_output_bytes"),
        )
        _mesh, report = validate_mesh(load_mesh(r.output_path))
    assert report.n_bodies == 1, f"expected one connected body, got {report.n_bodies}"
    assert report.watertight
    for axis, got, exp in zip("XYZ", report.bounding_box_mm, expected):
        assert abs(got - exp) <= 0.01, f"ornament_cap {axis}: got {got:.4f}, declared {exp:.4f}"


@pytest.mark.real_tool
@pytest.mark.skipif(not _binary_present(), reason="OpenSCAD binary not fetched")
def test_wall_hook_bbox_is_exact_at_the_plate_height_minimum():
    """ENG-501: at the plate_h slider minimum the module's arm floor used to lift the true Z top
    2 mm above the analytic plate_h, failing the gate at that one slider end. With the min raised
    to 24 the linear bbox_z equals the rendered envelope across the whole range — verify at the
    minimum (the formerly-drifting boundary)."""
    from kimcad.openscad_runner import render_scad
    from kimcad.validation import load_mesh, validate_mesh

    fam = default_registry().family("wall_hook")
    plate_h_min = next(p.min for p in fam.params if p.name == "plate_h")
    values = clamp_values(fam, {"plate_h": plate_h_min})
    assert values["plate_h"] == plate_h_min  # the slider is actually at its minimum
    scad = emit_scad(fam, values)
    expected = fam.expected_bbox(values)
    cfg = Config.load()
    with tempfile.TemporaryDirectory() as td:
        r = render_scad(
            scad,
            binary=cfg.binary_path("openscad"),
            out_dir=Path(td),
            basename="t",
            output_format=cfg.default_output_format(),
            timeout_s=cfg.limit("openscad_timeout_simple_s"),
            max_output_bytes=cfg.limit("max_output_bytes"),
        )
        _mesh, report = validate_mesh(load_mesh(r.output_path))
    for axis, got, exp in zip("XYZ", report.bounding_box_mm, expected):
        assert abs(got - exp) <= 0.05, (
            f"wall_hook@plate_h_min {axis}: got {got:.4f}, declared {exp:.4f} (ENG-501 regression)"
        )


# --- QA-GG-002: honor a dimension stated in the prompt that the planner dropped ----------------


def _bind(prompt: str, object_type: str, dims: dict[str, float] | None = None):
    plan = DesignPlan(object_type=object_type, summary="t", dimensions=dict(dims or {}))
    fam = default_registry().family_for_plan(plan)
    assert fam is not None, f"no family resolved for object_type {object_type!r}"
    notes = bind_prompt_dimensions(prompt, fam, plan)
    return plan.dimensions, notes


def test_prompt_binds_a_stated_cable_diameter() -> None:
    # QA-GG-002 flagship: "...for an 8 mm cable" must yield an 8 mm channel, not the 6 mm default.
    dims, notes = _bind("a desk cable clip for an 8 mm cable", "cable clip")
    assert dims.get("cable_d") == 8.0
    assert notes and "cable" in notes[0].lower()


def test_prompt_binds_when_dimension_word_hugs_the_number() -> None:
    # The discriminating word "cable" sits right after the "8 mm" → unambiguous.
    dims, _ = _bind("an 8 mm cable clip", "cable clip")
    assert dims.get("cable_d") == 8.0


def test_prompt_binder_leaves_unanchored_box_dimensions_to_the_plan() -> None:
    # "80 x 60 x 40 mm" has no width/depth/height word hugging the numbers → the binder must NOT
    # touch them (they come from the model's plan/bbox, which already works for boxes).
    dims, notes = _bind("an 80 x 60 x 40 mm project box with a lid", "box")
    assert dims == {} and notes == []


def test_prompt_binder_skips_ambiguous_shared_words() -> None:
    # "50 mm diameter" anchors BOTH the outer- and inner-diameter params (both carry "diameter") →
    # ambiguous → bind neither rather than guess.
    dims, notes = _bind("a 50 mm diameter tube", "tube")
    assert dims == {} and notes == []


def test_prompt_binder_respects_param_range() -> None:
    # 500 mm is past the cable_d max (40 mm) → leave the default; the slider still allows edits.
    dims, _ = _bind("a 500 mm cable clip", "cable clip")
    assert "cable_d" not in dims


def test_prompt_binder_never_overrides_a_plan_supplied_dimension() -> None:
    # The model already bound cable_d; the binder must not clobber it, and must not mis-bind width.
    dims, notes = _bind("an 8 mm cable clip", "cable clip", {"cable_d": 12.0})
    assert dims == {"cable_d": 12.0} and notes == []


# --- BORE-FIX: plate bore resolution, and refusing an impossible bore --------------------------

# The exact prose of the KimCadCodex plate fixture this defect was found with.
FIXTURE_PROMPT = (
    "create a rectangular plate of size 50x50mm and depth 10mm, "
    "with a central hole diameter of 5mm."
)


def _plate(*, dimensions=None, bbox=(50.0, 50.0, 10.0), features=None) -> DesignPlan:
    return DesignPlan(
        object_type="plate",
        summary="a rectangular plate",
        dimensions=dimensions or {},
        bounding_box_mm=list(bbox) if bbox is not None else None,
        features=features or [],
        printer="bambu_p2s",
        material="pla",
    )


def _resolve(prompt: str, plan: DesignPlan):
    """Pipeline order: family, then prompt binding, then the value match."""
    reg = default_registry()
    fam = reg.family_for_plan(plan)
    assert fam is not None and fam.name == "pierced_mount_pad"
    notes = bind_prompt_dimensions(prompt, fam, plan)
    return reg.match(plan), notes


def _hole_feature(diameter: float) -> Feature:
    return Feature(type="hole", description="central hole", diameter_mm=diameter)


def test_typed_hole_feature_supplies_the_bore_when_the_plan_has_no_bore_key() -> None:
    # The planner recorded the hole as a typed Feature and left `dimensions` without a bore key.
    # That typed intent must win over the family default (it used to build 8 mm).
    match, notes = _resolve("", _plate(features=[_hole_feature(5)]))
    assert match is not None and match.values["hole_d"] == 5.0
    assert notes == []


def test_fixture_prose_binds_the_bore_when_no_plan_key_supplies_it() -> None:
    match, notes = _resolve(FIXTURE_PROMPT, _plate())
    assert match is not None
    assert match.values["hole_d"] == 5.0
    assert any("hole" in n.lower() for n in notes)


def test_plate_own_diameter_cannot_claim_the_bore() -> None:
    # Regression for the 49 mm bore: "50 mm diameter" describes the PLATE. The first number used
    # to claim hole_d (50, then gap-clamped to 49) and the real 5 mm bore was skipped.
    match, _ = _resolve("a 50 mm diameter plate with a 5 mm bore", _plate())
    assert match is not None
    assert match.values["hole_d"] == 5.0
    assert match.values["width"] == 50.0 and match.values["depth"] == 50.0


def test_explicit_plan_bore_key_still_beats_prose() -> None:
    # Precedence is unchanged: an explicit plan dimension wins, and the binder leaves it alone.
    match, notes = _resolve("a 5 mm bore", _plate(dimensions={"hole_d": 8}))
    assert match is not None and match.values["hole_d"] == 8.0
    assert notes == []


def test_typed_feature_does_not_override_an_explicit_plan_key() -> None:
    match, _ = _resolve("", _plate(dimensions={"hole_d": 5}, features=[_hole_feature(20)]))
    assert match is not None and match.values["hole_d"] == 5.0


def test_hole_diameter_phrase_still_binds_after_narrowing() -> None:
    # Removing bare "diameter" from the plate's prose anchors must not lose the hole phrasing:
    # the two-word cavity phrase is canonicalized before tokenizing.
    for prompt in ("a plate with a hole diameter of 5 mm", "a plate with a 5 mm diameter hole"):
        match, _ = _resolve(prompt, _plate())
        assert match is not None and match.values["hole_d"] == 5.0, prompt


def test_empty_prompt_replay_keeps_the_resolved_bore() -> None:
    # A saved design reopens by replaying the stored parameter values with no prompt. That path
    # must keep the bore the design was built with; it is the reason the match values are stored.
    first, _ = _resolve(FIXTURE_PROMPT, _plate())
    assert first is not None and first.values["hole_d"] == 5.0
    replay, _ = _resolve("", _plate(dimensions=dict(first.values)))
    assert replay is not None and replay.values["hole_d"] == 5.0, "stored values must win"
    # Documented limitation: a replay of the ORIGINAL plan (bbox only, no dimensions, no prompt)
    # has nothing to recover the prose from, so the family default applies.
    bare, _ = _resolve("", _plate())
    assert bare is not None and bare.values["hole_d"] == 8.0


def test_plate_without_a_bore_request_keeps_the_family_default() -> None:
    match, notes = _resolve("a 50 x 50 mm plate, 10 mm thick", _plate())
    assert match is not None and match.values["hole_d"] == 8.0
    assert notes == []


def test_impossible_bore_is_refused_not_clamped() -> None:
    # A bore at least as wide as the plate is refused with an actionable sentence. It used to be
    # gap-clamped to width-1 and built as a 49 mm hole, which is not the part that was asked for.
    with pytest.raises(TemplateResolutionError, match="cannot fit inside"):
        _resolve("a 50 mm bore in a 50 mm plate", _plate())
    with pytest.raises(TemplateResolutionError, match="cannot fit inside"):
        _resolve("a plate with a 60 mm bore", _plate())


# --- BORE-FIX follow-up: a stated plate diameter IS the envelope, and refusals quote it --------


def test_plate_square_statement_sets_both_extents() -> None:
    # "a 50 mm square plate" is the same statement in other words; it must bind, not be refused as
    # a bare size.
    match, notes = _resolve("a 50 mm square plate", _plate(bbox=None))
    assert match is not None
    assert (match.values["width"], match.values["depth"]) == (50.0, 50.0)
    assert any("square" in n.lower() for n in notes)


def test_plate_thickness_alongside_a_bare_size_is_not_ambiguous() -> None:
    # "6 mm thick" commits its own number (thickness), so the thickness is never mistaken for a
    # bare plate size; the lone 50 mm is still refused as ambiguous on its own.
    with pytest.raises(TemplateResolutionError, match="50"):
        _resolve("a 50 mm plate, 6 mm thick", _plate(bbox=None))
    match, _ = _resolve("a 50 mm diameter plate, 6 mm thick", _plate(bbox=None))
    assert match is not None
    assert (match.values["width"], match.values["depth"]) == (50.0, 50.0)


def test_plate_diameter_sets_a_square_envelope_when_the_plan_has_no_bbox() -> None:
    # "a 50 mm diameter plate" states the plate's own size. With no bbox from the planner the
    # envelope used to stay at the 60 x 40 family default, so the built part was not the one
    # asked for. A stated diameter is the plate's planar size: a square at that diameter.
    match, notes = _resolve("a 50 mm diameter plate", _plate(bbox=None))
    assert match is not None
    assert (match.values["width"], match.values["depth"]) == (50.0, 50.0)
    assert match.values["height"] == 6.0, "the thickness was not stated; the default stands"
    assert match.expected_bbox() == (50.0, 50.0, 6.0)
    assert any("diameter" in n.lower() for n in notes)


def test_plate_diameter_and_bore_both_bind_without_a_plan_bbox() -> None:
    # The exact regression: the 50 mm used to describe nothing at all, so the part built at
    # 60 x 40 x 6 with a 5 mm bore.
    match, _ = _resolve("a 50 mm diameter plate with a 5 mm bore", _plate(bbox=None))
    assert match is not None
    assert (match.values["width"], match.values["depth"]) == (50.0, 50.0)
    assert match.values["hole_d"] == 5.0
    assert match.expected_bbox() == (50.0, 50.0, 6.0)


def test_plate_diameter_agreeing_with_a_plan_bbox_stays_silent() -> None:
    # A planner-supplied 50 x 50 bbox and a stated 50 mm diameter agree: nothing to note or ask.
    match, notes = _resolve("a 50 mm diameter plate", _plate())
    assert match is not None and match.values["width"] == 50.0
    assert notes == []


def test_bare_plate_size_is_a_clarification_not_a_square_guess() -> None:
    # "a 50 mm plate" does not say which way the 50 mm runs: a 50 mm square, or 50 mm in one
    # direction with the depth unchanged? It used to build the 60 x 40 default silently, and
    # guessing a square would be equally wrong, so ask.
    with pytest.raises(TemplateResolutionError, match="square"):
        _resolve("a 50 mm plate", _plate(bbox=None))


def test_a_dimension_chain_is_not_a_bare_plate_size() -> None:
    # "50 x 50 mm plate" is a width/depth list, not the ambiguous lone size above: it must not
    # draw the clarification (the plan's bbox supplies the envelope here).
    match, _ = _resolve("a 50 x 50 mm plate, 10 mm thick", _plate())
    assert match is not None
    assert (match.values["width"], match.values["depth"]) == (50.0, 50.0)


def test_two_stated_plate_diameters_are_a_clarification() -> None:
    with pytest.raises(TemplateResolutionError, match="diameters"):
        _resolve("a 50 mm diameter plate with a 60 mm diameter lip", _plate(bbox=None))


def test_plate_diameter_conflicting_with_a_stated_axis_is_a_clarification() -> None:
    # A 50 mm diameter says both extents are 50; a stated 60 mm width contradicts it. Refusing
    # names both numbers instead of silently discarding one of them.
    with pytest.raises(TemplateResolutionError, match="60"):
        _resolve("a 50 mm diameter plate, 60 mm width", _plate(bbox=None))


def test_plate_diameter_out_of_the_slider_range_is_a_clarification() -> None:
    # 500 mm is past the plate's 170 mm maximum: it cannot bind, and building the 60 x 40 default
    # would answer a different request.
    with pytest.raises(TemplateResolutionError, match="170"):
        _resolve("a 500 mm diameter plate", _plate(bbox=None))


def test_refusal_names_the_stated_bore_not_the_clamped_value() -> None:
    # The plan states a 200 mm bore. It is clamped to the 80 mm slider max before the fit check,
    # and the old message reported that 80 mm — a number the user never asked for.
    with pytest.raises(TemplateResolutionError) as excinfo:
        _resolve("", _plate(dimensions={"hole_d": 200}))
    message = str(excinfo.value)
    assert "200 mm" in message
    assert "80 mm" not in message


def test_refusal_labels_an_unstated_envelope_dimension_as_the_default() -> None:
    # "a 50 mm bore" states only the bore. The refusal used to present the family's 40 mm depth as
    # if the user had asked for it; it must say that 40 mm is the default it fell back to.
    with pytest.raises(TemplateResolutionError) as excinfo:
        _resolve("a 50 mm bore", _plate(bbox=None))
    message = str(excinfo.value)
    assert "50 mm" in message
    assert "default" in message


def test_a_family_default_bore_is_clamped_not_refused() -> None:
    # The refusal is for values the USER stated. When the stated envelope is small and the bore is
    # just the family default, the default is clamped into the envelope: "a 24 mm pot" must build,
    # not be rejected because its unrequested drain no longer fits.
    pot = default_registry().family("succulent_pot")
    assert pot is not None
    values = derive_values(pot, _plan("succulent_pot", dimensions={"od": 24.0}))
    assert values["od"] == 24.0
    assert values["drain_d"] < values["od"], "the default drain should shrink, not abort the plan"

    tube = default_registry().family("tube")
    assert tube is not None
    values = derive_values(tube, _plan("tube", dimensions={"od": 8.0}))
    assert values["id"] < values["od"], "the default inner diameter should clamp, not refuse"


def test_a_stated_bore_that_cannot_fit_the_stated_envelope_is_refused() -> None:
    tube = default_registry().family("tube")
    assert tube is not None
    with pytest.raises(TemplateResolutionError, match="cannot fit inside"):
        derive_values(tube, _plan("tube", dimensions={"od": 10.0, "id": 50.0}))


def test_multi_piece_families_declare_how_many_solids_they_emit() -> None:
    # The pipeline refuses a render whose body count exceeds family.parts (a part that came
    # apart). A family that genuinely prints several pieces must declare it, or every build
    # would be refused as "destroyed". This pins the audit: these four modules emit a base
    # and a lid (or a cleat pair) separated by a gap in the SCAD.
    multi = {f.name for f in default_registry().families() if f.parts > 1}
    assert multi == {"gift_box_lid", "snap_fit_box", "hinged_lid_box", "art_french_cleat_pair"}
    assert all(f.parts >= 1 for f in default_registry().families())
