import json
import math
import os

import pytest

from tests.toolbox import REPO_ROOT, s

BOX_VOLUME = 40 * 30 * 20


def shape(name):
    return s._models[name]["shape"]


def probe_volume(name, x, y, z, size=0.1):
    """Volume of model material inside a tiny cube at (x, y, z); 0 means empty space."""
    from build123d import Box, Pos

    return (shape(name) & (Pos(x, y, z) * Box(size, size, size))).volume


# ── create / export / import ─────────────────────────────────────────────────


def test_create_model_exports_stl_and_step(call):
    r = call(s.create_model, "box", "result = Box(40, 30, 20)")
    assert r["success"]
    assert r["volume"] == pytest.approx(BOX_VOLUME)
    assert r["bbox"]["size"] == [40, 30, 20]
    assert os.path.getsize(r["outputs"]["stl"]) > 0
    assert os.path.getsize(r["outputs"]["step"]) > 0


def test_create_model_supports_helper_functions(call):
    code = "def cube(w):\n    return Box(w, w, w)\nresult = cube(10)"
    r = call(s.create_model, "helper", code)
    assert r["success"], r.get("error")
    assert r["volume"] == pytest.approx(1000)


def test_create_model_requires_result(call):
    r = call(s.create_model, "bad", "x = Box(1, 1, 1)")
    assert not r["success"]
    assert "result" in r["error"]


@pytest.mark.parametrize("fmt", ["stl", "step", "3mf"])
def test_export_model(call, box, fmt):
    r = call(s.export_model, box, fmt)
    assert r["success"], r.get("error")
    assert os.path.getsize(r["path"]) > 0


def test_export_model_rejects_unknown_format(call, box):
    assert not call(s.export_model, box, "obj")["success"]


@pytest.mark.parametrize("fmt", ["stl", "3mf", "step"])
def test_import_model_round_trip_keeps_volume(call, box, fmt):
    path = call(s.export_model, box, fmt)["path"]
    r = call(s.import_model, "imported", path)
    assert r["success"], r.get("error")
    assert r["volume"] == pytest.approx(BOX_VOLUME, rel=1e-3)


@pytest.mark.parametrize("out_ext", ["3mf", "stl", "brep", "step"])
def test_convert_format(call, box, tmp_path, out_ext):
    src = call(s.export_model, box, "step")["path"]
    out = str(tmp_path / "converted" / f"box.{out_ext}")
    r = call(s.convert_format, src, out)
    assert r["success"], r.get("error")
    assert os.path.getsize(out) > 0


def test_list_get_code_and_delete(call, box):
    assert [m["name"] for m in call(s.list_models)["models"]] == ["box"]
    assert "Box(40, 30, 20)" in call(s.get_model_code, box)["code"]
    model_dir = os.path.join(s.OUTPUT_DIR, "box")
    assert os.path.isdir(model_dir)
    r = call(s.delete_model, box, delete_files=True)
    assert r["success"] and r["files_deleted"]
    assert not os.path.exists(model_dir)
    assert call(s.list_models)["models"] == []
    assert not call(s.delete_model, box)["success"]


# ── measurement and analysis ─────────────────────────────────────────────────


def test_measure_model(call, box):
    r = call(s.measure_model, box)
    assert r["volume_mm3"] == pytest.approx(BOX_VOLUME)
    assert r["area_mm2"] == pytest.approx(5200)
    assert (r["faces"], r["edges"]) == (6, 12)


def test_printability_solid_box_is_printable(call, box):
    r = call(s.analyze_printability, box)
    assert r["verdict"] == "PRINTABLE", r["issues"]
    assert r["checks"]["min_wall_mm"] == pytest.approx(20, abs=0.01)
    assert r["checks"]["fits_build_volume"]


def test_printability_measures_thin_walls(call, box):
    call(s.shell_model, "thin", box, 0.5, '["top"]')
    r = call(s.analyze_printability, "thin")
    assert r["checks"]["min_wall_mm"] == pytest.approx(0.5, abs=0.01)
    assert any("Thin wall" in i for i in r["issues"])


def test_printability_uses_printer_profile(call):
    call(s.create_model, "long", "result = Box(200, 20, 20)")
    assert call(s.analyze_printability, "long")["checks"]["fits_build_volume"]
    assert call(s.set_printer, "bambu_a1_mini")["active"]["build_volume"] == [180, 180, 180]
    r = call(s.analyze_printability, "long")
    assert not r["checks"]["fits_build_volume"]
    assert "A1 mini" in r["printer"]
    assert call(s.set_printer, build_volume="[300, 300, 300]")["active"]["build_volume"] == [300, 300, 300]
    assert call(s.analyze_printability, "long")["checks"]["fits_build_volume"]
    assert not call(s.set_printer, "no_such_printer")["success"]


def test_printability_reports_rotatable_fit(call):
    call(s.create_model, "tall", "result = Box(20, 20, 240)")
    call(s.set_printer, "prusa_mk4")  # 250 x 210 x 220
    r = call(s.analyze_printability, "tall")
    assert any("fits if rotated" in i for i in r["issues"])


TEE = "result = Pos(0, 0, 10) * Box(20, 20, 20) + Pos(0, 0, 22.5) * Box(60, 20, 5)"


def test_overhangs_flags_flat_ceiling_not_bed_or_walls(call):
    call(s.create_model, "tee", TEE)
    r = call(s.analyze_overhangs, "tee")
    # Two 20 x 20 ceilings under the arms; the 20 x 20 base on the bed is not an overhang.
    assert r["overhang_area"] == pytest.approx(800)
    assert all(f["angle_deg"] == pytest.approx(90) for f in r["worst_overhangs"])


def test_overhangs_ignores_slightly_leaning_walls(call):
    call(s.create_model, "flared", "result = extrude(Rectangle(20, 20), amount=20, taper=-5)")
    assert call(s.analyze_overhangs, "flared")["overhang_area"] == 0


def test_overhangs_on_curved_surface(call):
    call(s.create_model, "ball", "result = Sphere(10)")
    r = call(s.analyze_overhangs, "ball")
    # Below 45 degrees latitude in the lower hemisphere: 2*pi*r^2*(1 - sin 45) = 184 mm2
    assert r["overhang_area"] == pytest.approx(184, rel=0.35)


def test_suggest_orientation_puts_tee_cap_down(call):
    call(s.create_model, "tee", TEE)
    r = call(s.suggest_orientation, "tee")
    assert r["success"]
    assert len(r["top_candidates"]) == 6
    best = r["best"]
    assert best["rotation"] == [180, 0, 0]
    assert best["overhang_area"] == 0
    assert best["bed_contact_area"] == pytest.approx(1200)

    # The reported rotation, applied with transform_model, gives the predicted result.
    call(s.transform_model, "flipped", "tee", json.dumps({"rotate": best["rotation"]}))
    assert call(s.analyze_overhangs, "flipped")["overhang_area"] == pytest.approx(0)
    assert s._models["flipped"]["bbox"]["size"][2] == pytest.approx(best["height_mm"])


def test_suggest_orientation_rotations_match_heights(call):
    call(s.create_model, "slab", "result = Box(50, 30, 10)")
    for cand in call(s.suggest_orientation, "slab")["top_candidates"]:
        call(s.transform_model, "r", "slab", json.dumps({"rotate": cand["rotation"]}))
        assert s._models["r"]["bbox"]["size"][2] == pytest.approx(cand["height_mm"])


def test_estimate_print(call, box):
    r = call(s.estimate_print, box)
    assert r["success"]
    assert 0 < r["total_filament_volume_mm3"] < BOX_VOLUME
    assert 10 <= r["estimated_time_min"] <= 120
    solid = call(s.estimate_print, box, infill_percent=100)
    assert solid["total_filament_volume_mm3"] == pytest.approx(BOX_VOLUME)
    assert solid["weight_g"] == pytest.approx(BOX_VOLUME / 1000 * 1.24, abs=0.1)


def test_estimate_print_never_exceeds_model_volume(call):
    call(s.create_model, "plate", "result = Box(100, 100, 0.6)")
    r = call(s.estimate_print, "plate", infill_percent=100)
    assert r["total_filament_volume_mm3"] <= r["model_volume_mm3"] + 0.1


@pytest.mark.parametrize("material", ["PLA", "petg", "ABS", "ASA", "TPU", "Nylon", "NYLON"])
def test_materials_accepted(call, box, material):
    assert call(s.estimate_print, box, material=material)["success"]
    assert call(s.shrinkage_compensation, "comp", box, material)["success"]


def test_shrinkage_compensation_scales_up(call, box):
    r = call(s.shrinkage_compensation, "comp", box, "ABS")
    assert r["scale_factor"] == pytest.approx(1 / (1 - 0.007), abs=1e-5)
    assert r["compensated_bbox"]["size"][0] == pytest.approx(40 * r["scale_factor"], abs=1e-3)


# ── modification ─────────────────────────────────────────────────────────────


def test_transform_operations(call, box):
    assert call(s.transform_model, "a", box, '{"scale": 2}')["bbox"]["size"] == [80, 60, 40]
    assert call(s.transform_model, "b", box, '{"scale": [1, 2, 3]}')["bbox"]["size"] == [40, 60, 60]
    assert call(s.transform_model, "c", box, '{"rotate": [0, 0, 90]}')["bbox"]["size"] == pytest.approx([30, 40, 20])
    assert call(s.transform_model, "d", box, '{"translate": [5, 0, 0]}')["bbox"]["min"][0] == -15
    assert call(s.transform_model, "e", box, '{"mirror": "XY"}')["volume"] == pytest.approx(BOX_VOLUME)
    ordered = call(s.transform_model, "f", box, '[{"translate": [20, 0, 0]}, {"mirror": "YZ"}]')
    assert ordered["bbox"]["max"][0] == pytest.approx(0)


def test_transform_rejects_unknown_operation_keys(call, box):
    r = call(s.transform_model, "bad", box, '[{"type": "scale", "value": 2}]')
    assert not r["success"]
    assert "bad" not in s._models


def test_combine_models(call, box):
    call(s.create_model, "post", "result = Pos(0, 0, 10) * Cylinder(5, 20)")
    union = call(s.combine_models, "u", box, "post", "union")
    cut = call(s.combine_models, "c", box, "post", "subtract")
    common = call(s.combine_models, "i", box, "post", "intersect")
    half_post = math.pi * 25 * 10
    assert union["volume"] == pytest.approx(BOX_VOLUME + half_post, rel=1e-3)
    assert cut["volume"] == pytest.approx(BOX_VOLUME - half_post, rel=1e-3)
    assert common["volume"] == pytest.approx(half_post, rel=1e-3)


def test_shell_model(call, box):
    closed = call(s.shell_model, "closed", box, 2.0)
    assert closed["volume"] == pytest.approx(BOX_VOLUME - 36 * 26 * 16)
    opened = call(s.shell_model, "open", box, 2.0, '["top"]')
    assert opened["volume"] == pytest.approx(BOX_VOLUME - 36 * 26 * 18)


def test_split_model(call, box):
    r = call(s.split_model, "half", box, "XY")
    assert set(r["results"]) == {"half_above", "half_below"}
    assert r["results"]["half_above"]["volume"] == pytest.approx(BOX_VOLUME / 2)
    r = call(s.split_model, "low", box, '{"axis": "Z", "offset": -5}', "below")
    assert r["results"]["low"]["volume"] == pytest.approx(40 * 30 * 5)
    assert not call(s.split_model, "x", box, "XY", "sideways")["success"]


def test_fillet_and_chamfer(call, box):
    f = call(s.fillet_model, "f", box, 2.0)
    assert f["success"], f.get("error")
    assert f["edge_count"] == 12 and f["volume"] < BOX_VOLUME
    c = call(s.chamfer_model, "c", box, 2.0, "top")
    assert c["success"], c.get("error")
    assert c["edge_count"] == 4 and c["volume"] < BOX_VOLUME
    assert call(s.fillet_model, "v", box, 2.0, "vertical")["edge_count"] == 4
    too_big = call(s.fillet_model, "big", box, 50.0)
    assert not too_big["success"] and "too large" in too_big["error"]


def test_add_text(call, box):
    raised = call(s.add_text, "emb", box, "Hi", depth=1.0)
    assert raised["success"], raised.get("error")
    assert raised["volume"] > BOX_VOLUME
    assert raised["bbox"]["max"][2] == pytest.approx(11)
    cut = call(s.add_text, "deb", box, "Hi", depth=1.0, emboss=False)
    assert cut["success"], cut.get("error")
    assert cut["volume"] < BOX_VOLUME
    assert cut["bbox"]["size"] == [40, 30, 20]
    assert BOX_VOLUME - cut["volume"] == pytest.approx(raised["volume"] - BOX_VOLUME, rel=1e-3)
    side = call(s.add_text, "side", box, "Hi", face="right", depth=1.0)
    assert side["bbox"]["max"][0] == pytest.approx(21)


def test_threaded_hole_depth_is_measured_from_the_opening(call, box):
    r = call(s.create_threaded_hole, "h", box, "[0, 0, 10]", "M3", 10.0)
    assert r["success"], r.get("error")
    assert BOX_VOLUME - r["volume"] == pytest.approx(math.pi * 1.25**2 * 10, rel=1e-3)
    assert probe_volume("h", 0, 0, 0.5) == 0  # 9.5 mm down: still in the hole
    assert probe_volume("h", 0, 0, -0.5) > 0  # 10.5 mm down: solid

    side = call(s.create_threaded_hole, "side", box, "[20, 0, 0]", "M4", 8.0, insert=True, direction="-X")
    assert side["diameter_mm"] == 5.0
    assert BOX_VOLUME - side["volume"] == pytest.approx(math.pi * 2.5**2 * 8, rel=1e-3)
    assert not call(s.create_threaded_hole, "bad", box, "[0, 0, 10]", "M7")["success"]


def test_split_model_by_color_produces_distinct_parts(call, box):
    r = call(
        s.split_model_by_color,
        "col",
        box,
        '[{"faces": "top", "filament": 1, "depth": 1.0}, {"faces": "rest", "filament": 0}]',
    )
    assert r["success"], r.get("error")
    top, rest = r["outputs"]
    assert top["volume"] == pytest.approx(40 * 30 * 1)
    assert rest["volume"] == pytest.approx(40 * 30 * 19)
    assert top["stl_path"] != rest["stl_path"]
    assert all(os.path.getsize(o["stl_path"]) > 0 for o in r["outputs"])
    assert s._models["col_filament1"]["bbox"]["min"][2] == pytest.approx(9)


def test_section_view(call, box):
    r = call(s.section_view, "sec", box, "XZ")
    assert r["success"], r.get("error")
    assert r["area_mm2"] == pytest.approx(40 * 20)
    assert "<svg" in open(r["svg_path"]).read()
    assert not call(s.section_view, "miss", box, "XY", 50.0)["success"]


def test_export_drawing(call, box):
    r = call(s.export_drawing, box, '["front", "top", "right", "iso"]')
    assert r["success"], r.get("error")
    svg = open(r["svg_path"]).read()
    assert "<svg" in svg and svg.count("<line") >= 12
    assert r["scale"] == 1.0
    call(s.create_model, "wide", "result = Box(250, 30, 20)")
    assert call(s.export_drawing, "wide")["scale"] < 1.0
    assert not call(s.export_drawing, box, '["sideways"]')["success"]


def test_render_preview(box):
    result = s.render_preview(box, '["iso", "top"]', 300)
    assert isinstance(result, list), result
    info = json.loads(result[0])
    assert info["success"]
    with open(info["png_path"], "rb") as f:
        assert f.read(8) == b"\x89PNG\r\n\x1a\n"
    assert not json.loads(s.render_preview(box, '["nope"]'))["success"]


def test_pack_models(call, box):
    call(s.create_model, "cube", "result = Box(10, 10, 10)")
    r = call(s.pack_models, "plate", '["box", "cube"]', 5.0)
    assert r["success"], r.get("error")
    assert r["packed_count"] == 2
    assert s._models["plate"]["volume"] == pytest.approx(BOX_VOLUME + 1000)


# ── parametric components ────────────────────────────────────────────────────


def test_enclosure_features_cut_through_the_walls(call):
    plain = call(s.create_enclosure, "p", 60, 40, 25)
    r = call(s.create_enclosure, "e", 60, 40, 25, features='["vent_slots", "cable_hole"]')
    assert r["success"], r.get("error")
    assert r["body"]["volume"] < plain["body"]["volume"]
    # Inner skin of the back wall (y = 20) at the middle vent slot, and of the front wall at the cable hole
    slot_x = -(int(60 * 0.6 / 4) - 1) * 4 / 2
    assert probe_volume("e_body", slot_x, 20.1, 2 + 25 * 0.6) == 0
    assert probe_volume("e_body", 0, -20.1, 2 + 12.5) == 0
    assert probe_volume("p_body", 0, -20.1, 2 + 12.5) > 0


def test_enclosure_screw_lid_holes_go_through(call):
    r = call(s.create_enclosure, "e", 60, 40, 25, lid_type="screw", features='["screw_posts"]')
    assert r["success"], r.get("error")
    for z in (0.1, 1.0, 1.9):
        assert probe_volume("e_lid", 26, 16, z) == 0
    assert not call(s.create_enclosure, "x", 60, 40, 25, lid_type="glue")["success"]


def test_snap_lid_ridge_fits_inside_the_body_lip(call):
    call(s.create_enclosure, "e", 60, 40, 25)
    lid_size = s._models["e_lid"]["bbox"]["size"]
    assert lid_size[:2] == [64, 44]
    assert lid_size[2] == pytest.approx(2 + 1.8)


def test_hinge_leaves_do_not_collide(call):
    r = call(s.create_hinge, "h")
    assert r["success"], r.get("error")
    a, b, pin = shape("h_leaf_a"), shape("h_leaf_b"), shape("h_pin")
    assert (a & b).volume == pytest.approx(0, abs=1e-6)
    assert (a & pin).volume == pytest.approx(0, abs=1e-6)
    assert (b & pin).volume == pytest.approx(0, abs=1e-6)
    assert len(a.solids()) == 1 and len(b.solids()) == 1


def test_gear(call):
    r = call(s.create_gear, "g", module=1.0, teeth=20, thickness=5.0)
    assert r["success"], r.get("error")
    assert r["pitch_diameter"] == 20
    assert max(r["bbox"]["size"][:2]) == pytest.approx(22, abs=0.5)
    bored = call(s.create_gear, "gb", module=1.0, teeth=20, thickness=5.0, bore=5.0)
    assert r["volume"] - bored["volume"] == pytest.approx(math.pi * 2.5**2 * 5, rel=1e-2)


def test_snap_fit_and_dovetail(call):
    assert call(s.create_snap_fit, "snap")["success"]
    assert not call(s.create_snap_fit, "snap", "annular")["success"]
    male = call(s.create_dovetail, "m", "male")
    female = call(s.create_dovetail, "f", "female")
    assert male["success"] and female["success"]
    assert male["volume"] > 0 and female["volume"] > 0


def test_generate_label(call):
    r = call(s.generate_label, "lbl", "PLA")
    assert r["success"], r.get("error")
    assert not r["has_qr"]
    assert r["bbox"]["size"][2] == pytest.approx(2.6)
    assert os.path.getsize(r["stl_path"]) > 0


def test_generate_label_with_qr_is_fast(call):
    import time

    start = time.time()
    r = call(s.generate_label, "qr", "PLA", qr_data="https://example.com/some/longer/path")
    assert r["success"], r.get("error")
    assert r["has_qr"]
    assert r["bbox"]["size"][:2] == pytest.approx([60, 20])
    assert time.time() - start < 20


# ── error handling and publishing helpers ────────────────────────────────────


@pytest.mark.parametrize(
    "tool,args",
    [
        (s.export_model, ("ghost",)),
        (s.measure_model, ("ghost",)),
        (s.analyze_printability, ("ghost",)),
        (s.get_model_code, ("ghost",)),
        (s.transform_model, ("x", "ghost", "{}")),
        (s.estimate_print, ("ghost",)),
        (s.shell_model, ("x", "ghost")),
        (s.fillet_model, ("x", "ghost")),
        (s.analyze_overhangs, ("ghost",)),
        (s.suggest_orientation, ("ghost",)),
        (s.delete_model, ("ghost",)),
    ],
)
def test_missing_model_is_reported(call, tool, args):
    r = call(tool, *args)
    assert r["success"] is False
    assert "not found" in r["error"]


def test_ensure_exported_uses_the_model_directory(box):
    path = s._ensure_exported(box, "stl")
    assert path == os.path.join(s.OUTPUT_DIR, "box", "box.stl")
    with pytest.raises(ValueError):
        s._ensure_exported(box, "obj")
    with pytest.raises(ValueError):
        s._ensure_exported("ghost", "stl")


def test_network_tools_fail_cleanly_without_credentials(call, box, monkeypatch):
    for var in ("THINGIVERSE_API_KEY", "THINGIVERSE_TOKEN", "MYMINIFACTORY_TOKEN", "CULTS3D_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    assert "THINGIVERSE_API_KEY" in call(s.search_models, "bracket")["error"]
    assert "THINGIVERSE_TOKEN" in call(s.publish_thingiverse, box, "Box")["error"]
    assert "MYMINIFACTORY_TOKEN" in call(s.publish_myminifactory, box, "Box")["error"]
    assert "CULTS3D_API_KEY" in call(s.publish_cults3d, box, "Box")["error"]


def test_every_tool_is_registered():
    import asyncio

    tools = asyncio.run(s.mcp.list_tools())
    names = {t.name for t in tools}
    assert len(names) == 45
    assert {"render_preview", "delete_model", "fillet_model", "chamfer_model", "set_printer"} <= names


# ── interface: names, native arguments, errors ───────────────────────────────


@pytest.mark.parametrize("bad", ["../escape", "a/b", "", ".hidden", "x" * 65, "sp ace"])
def test_invalid_model_names_are_rejected(call, bad, tmp_path):
    r = call(s.create_model, bad, "result = Box(1, 1, 1)")
    assert not r["success"] and "Invalid model name" in r["error"]
    assert bad not in s._models
    assert os.listdir(s.OUTPUT_DIR) == []
    assert not call(s.transform_model, bad, "nothing", "{}")["success"]


def test_create_model_reports_the_failing_line(call):
    r = call(s.create_model, "e", "x = Box(10, 10, 10)\nresult = x.nope()")
    assert not r["success"]
    assert r["error"].startswith("AttributeError")
    assert (r["line"], r["code_line"]) == (2, "result = x.nope()")
    r = call(s.create_model, "e", "from build123d import *\nresult = Box(10, 10, 10\n")
    assert r["error"].startswith("SyntaxError") and r["line"] == 2
    assert "must be a build123d shape" in call(s.create_model, "e", "result = 5")["error"]


def test_create_model_accepts_a_builder_as_result(call):
    r = call(s.create_model, "b", "with BuildPart() as part:\n    Box(10, 10, 10)\nresult = part")
    assert r["success"], r.get("error")
    assert r["volume"] == pytest.approx(1000)


def test_native_and_json_string_arguments_are_equivalent(call, box):
    a = call(s.transform_model, "a", box, [{"rotate": [0, 0, 90]}, {"translate": [1, 2, 3]}])
    b = call(s.transform_model, "b", box, '[{"rotate": [0, 0, 90]}, {"translate": [1, 2, 3]}]')
    assert a["success"] and a["bbox"] == b["bbox"]
    assert (
        call(s.shell_model, "s1", box, 2.0, ["top"])["volume"]
        == call(s.shell_model, "s2", box, 2.0, '["top"]')["volume"]
    )
    assert (
        call(s.shell_model, "s3", box, 2.0, "top")["volume"] == call(s.shell_model, "s1", box, 2.0, ["top"])["volume"]
    )
    assert call(s.create_threaded_hole, "h", box, [0, 0, 10])["success"]
    assert call(s.split_model, "sp", box, {"axis": "X", "offset": 5}, "above")["results"]["sp"][
        "volume"
    ] == pytest.approx(15 * 30 * 20)
    assert call(s.create_hinge, "hg", params={"width": 40})["leaf_a"]["bbox"]["size"][0] == pytest.approx(40, abs=0.5)
    assert call(s.create_enclosure, "e", 60, 40, 25, features=["vent_slots"])["features"] == ["vent_slots"]
    assert call(s.generate_label, "l", "Hi", size=[80, 30, 3])["bbox"]["size"][:2] == pytest.approx([80, 30])
    assert call(s.pack_models, "p", [box, "a"])["packed_count"] == 2
    assert not call(s.transform_model, "bad", box, "[]")["success"]


def test_place_on_bed(call):
    call(s.create_model, "far", "result = Pos(500, 300, 40) * Box(10, 20, 30)")
    r = call(s.transform_model, "bed", "far", [{"rotate": [90, 0, 0]}, {"place_on_bed": True}])
    assert r["bbox"]["min"] == pytest.approx([-5, -15, 0])
    assert r["bbox"]["max"] == pytest.approx([5, 15, 20])


def test_split_model_away_from_the_origin(call):
    call(s.create_model, "far", "result = Pos(500, 300, 5) * Box(10, 10, 10)")
    r = call(s.split_model, "h", "far", {"axis": "Z", "offset": 5})
    assert r["results"]["h_above"]["volume"] == pytest.approx(500)
    assert r["results"]["h_below"]["volume"] == pytest.approx(500)
    miss = call(s.split_model, "m", "far", "XY")
    assert not miss["success"] and "misses the model" in miss["error"]
    assert "m_above" not in s._models


# ── faces and views use one naming ───────────────────────────────────────────


@pytest.mark.parametrize(
    "face,axis,sign",
    [
        ("top", 2, 1),
        ("bottom", 2, -1),
        ("front", 1, -1),
        ("back", 1, 1),
        ("right", 0, 1),
        ("left", 0, -1),
    ],
)
def test_face_names_map_to_axes(call, box, face, axis, sign):
    half = [20, 15, 10][axis]
    r = call(s.add_text, "t", box, "A", face=face, depth=1.0, font_size=6)
    assert r["success"], r.get("error")
    grown = r["bbox"]["max"][axis] if sign > 0 else -r["bbox"]["min"][axis]
    assert grown == pytest.approx(half + 1)
    assert s._VIEWS[face][0][axis] == sign  # the view of the same name looks at that face


@pytest.mark.parametrize(
    "face,wide_axis,tall_axis",
    [
        ("top", 0, 1),
        ("bottom", 0, 1),
        ("front", 0, 2),
        ("back", 0, 2),
        ("left", 1, 2),
        ("right", 1, 2),
    ],
)
def test_text_is_upright_on_every_face(call, face, wide_axis, tall_axis):
    call(s.create_model, "cube", "result = Box(60, 60, 60)")
    call(s.add_text, "t", "cube", "WIDE", face=face, depth=1.0, font_size=8, emboss=False)
    letters = s._models["cube"]["shape"] - s._models["t"]["shape"]
    size = letters.bounding_box().size
    extent = (size.X, size.Y, size.Z)
    assert extent[wide_axis] > 2 * extent[tall_axis]


def test_shell_open_front_and_color_front_use_minus_y(call, box):
    call(s.shell_model, "sh", box, 2.0, ["front"])
    assert probe_volume("sh", 0, -14.5, 0) == 0  # front wall (-Y) is open
    assert probe_volume("sh", 0, 14.5, 0) > 0  # back wall is still there
    call(
        s.split_model_by_color,
        "c",
        box,
        [{"faces": "front", "filament": 1, "depth": 1}, {"faces": "rest", "filament": 0}],
    )
    assert s._models["c_filament1"]["bbox"]["max"][1] == pytest.approx(-14)


# ── validation and guidance ──────────────────────────────────────────────────


def test_printability_warns_about_separate_solids(call):
    call(s.create_model, "two", "result = Box(10, 10, 10) + Pos(30, 0, 0) * Box(10, 10, 10)")
    r = call(s.analyze_printability, "two")
    assert r["checks"]["solid_count"] == 2 and r["checks"]["valid_geometry"]
    assert any("separate solids" in w for w in r["warnings"])
    assert call(s.analyze_printability, "two")["verdict"] == "PRINTABLE"


def test_estimate_print_validates_inputs(call, box):
    assert not call(s.estimate_print, box, infill_percent=250)["success"]
    assert not call(s.estimate_print, box, layer_height=0)["success"]
    assert not call(s.estimate_print, box, material="unobtainium")["success"]


def test_shell_too_thick_explains_itself(call, box):
    r = call(s.shell_model, "thick", box, 15.0)
    assert not r["success"] and "smallest dimension" in r["error"]


def test_import_missing_file(call):
    r = call(s.import_model, "x", "/no/such/file.stl")
    assert r == {"success": False, "error": "File not found: /no/such/file.stl"}


def test_label_text_is_shrunk_to_fit(call):
    r = call(s.generate_label, "lb", "A VERY LONG LABEL TEXT HERE", font_size=10)
    assert r["success"]
    assert r["bbox"]["size"][:2] == pytest.approx([60, 20])
    assert r["font_size_used"] < 10 and r["warnings"]
    ok = call(s.generate_label, "ok", "PLA")
    assert ok["font_size_used"] == 8 and ok["warnings"] == []


def test_screw_lid_gets_posts_that_reach_the_lid_and_grip_the_screw(call):
    r = call(s.create_enclosure, "e", 60, 40, 25, lid_type="screw")
    assert "screw_posts" in r["features"]
    body = shape("e_body")
    top = body.bounding_box().max.Z
    assert top == pytest.approx(29)  # rim the lid rests on
    assert probe_volume("e_body", 26 + 2.5, 16, top - 0.1) > 0  # post wall reaches the lid
    assert probe_volume("e_body", 26, 16, top - 0.1) == 0  # pilot hole is open
    assert probe_volume("e_body", 26 + 1.15, 16, 10) > 0  # ...and narrower than the M2.5 thread (r 1.25)
    from build123d import Pos, Rot

    closed = Pos(0, 0, top + 2) * (Rot(180, 0, 0) * shape("e_lid"))
    assert (body & closed).volume == pytest.approx(0, abs=1e-6)
    assert not call(s.create_enclosure, "x", 60, 40, 25, features=["windows"])["success"]


def test_dovetail_pair_fits_and_reports_requested_height(call):
    male = call(s.create_dovetail, "m", "male")
    female = call(s.create_dovetail, "f", "female")
    assert female["height"] == male["height"] == 10
    assert (shape("m") & shape("f")).volume == pytest.approx(0, abs=1e-6)
    assert not call(s.create_dovetail, "x", "neutral")["success"]


def test_server_describes_itself_to_clients():
    import asyncio

    assert s.__version__ == "2.0.0"
    with open(os.path.join(REPO_ROOT, "README.MD"), encoding="utf-8") as f:
        assert f"Version {s.__version__}" in f.read()
    assert "render_preview" in s.mcp.instructions
    tools = {t.name: t for t in asyncio.run(s.mcp.list_tools())}
    assert tools["measure_model"].annotations.read_only_hint
    assert tools["delete_model"].annotations.destructive_hint
    assert tools["publish_thingiverse"].annotations.open_world_hint
    ops = tools["transform_model"].input_schema["properties"]["operations"]
    assert {"type": "string"} in ops["anyOf"] and any(o.get("type") == "array" for o in ops["anyOf"])
    for tool in tools.values():
        assert tool.description and "Args:" in tool.description or not tool.input_schema.get("properties")


@pytest.mark.parametrize(
    "code,expected",
    [
        ("result = Cylinder(8, 12)", 12),  # limited by height
        ("result = Sphere(10)", 20),
        ("result = Cylinder(10, 20) - Cylinder(4, 20)", 6),  # tube wall
        ("result = Cylinder(10, 20) - Cylinder(9.5, 20)", 0.5),  # thin tube
        ("result = mirror(Cylinder(10, 20) - Cylinder(4, 20), about=Plane.YZ)", 6),
        ("result = Pos(0, 0, 2.5) * Box(60, 40, 5) - Pos(20, 10, 2.5) * Cylinder(1.7, 10)", 5),
    ],
)
def test_wall_thickness_on_curved_and_mirrored_shapes(call, code, expected):
    call(s.create_model, "m", code)
    assert call(s.analyze_printability, "m")["checks"]["min_wall_mm"] == pytest.approx(expected, abs=0.05)


def test_plain_cylinder_is_printable(call):
    call(s.create_model, "cyl", "result = Pos(0, 0, 6) * Cylinder(8, 12)")
    r = call(s.analyze_printability, "cyl")
    assert r["verdict"] == "PRINTABLE", r["issues"]


def test_overhangs_survive_mirroring_and_booleans(call):
    call(s.create_model, "dome", "result = mirror(Sphere(10) & Pos(0, 0, 10) * Box(30, 30, 20), about=Plane.YZ)")
    assert call(s.analyze_overhangs, "dome")["overhang_area"] == 0  # upper hemisphere on its flat base
    call(s.create_model, "bowl", "result = mirror(Sphere(10) & Pos(0, 0, -10) * Box(30, 30, 20), about=Plane.YZ)")
    r = call(s.analyze_overhangs, "bowl")
    # Lower hemisphere steeper than 45 degrees is 184 mm2; the ~31 mm2 cap within 0.5 mm of the
    # bed counts as bed contact rather than overhang.
    assert r["overhang_area"] == pytest.approx(153, rel=0.05)
