"""Keep the workflow skills in .claude/skills honest: every tool they mention must exist,
every argument they show must be real, and the recipes they give must work."""
import asyncio
import glob
import inspect
import json
import os
import re
import textwrap

import pytest

import server as s

SKILLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".claude", "skills")
SKILL_FILES = sorted(glob.glob(os.path.join(SKILLS_DIR, "*", "SKILL.md")))
TOOL_NAMES = {t.name for t in asyncio.run(s.mcp.list_tools())}

# Placeholder words the skills use for *values* passed positionally, not parameter names.
PLACEHOLDERS = {"new_name", "final_name", "part_a", "part_b", "query", "rx", "ry", "rz"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_skills_exist_in_the_layout_claude_code_loads():
    assert len(SKILL_FILES) == 6
    assert not glob.glob(os.path.join(SKILLS_DIR, "*.md")), "flat .md files are not loaded as skills"


@pytest.mark.parametrize("path", SKILL_FILES, ids=lambda p: os.path.basename(os.path.dirname(p)))
def test_frontmatter(path):
    text = read(path)
    match = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", text)
    assert match, "SKILL.md must start with name/description frontmatter"
    name, description = match.groups()
    assert name == os.path.basename(os.path.dirname(path))
    assert 80 <= len(description) <= 1024
    assert "Use when" in description


@pytest.mark.parametrize("path", SKILL_FILES, ids=lambda p: os.path.basename(os.path.dirname(p)))
def test_every_tool_call_and_argument_is_real(path):
    text = read(path)
    for call_name in set(re.findall(r"\b([a-z]+(?:_[a-z0-9]+)+)\(", text)):
        assert call_name in TOOL_NAMES, f"{call_name}() is not a tool"

    for match in re.finditer(r"\b([a-z_]+)\(([^()]*)\)", text):
        tool, args = match.groups()
        if tool not in TOOL_NAMES:
            continue
        params = set(inspect.signature(getattr(s, tool)).parameters)
        for keyword in re.findall(r"\b([a-z_]+)\s*=", args):
            assert keyword in params, f"{tool}() has no parameter {keyword!r}"
        for bare in re.findall(r"(?:^|,)\s*([a-z_]+)\s*(?=,|$)", args):
            assert bare in params or bare in PLACEHOLDERS, f"{tool}() has no parameter {bare!r}"


def test_every_tool_is_covered_by_some_skill():
    everything = "\n".join(read(p) for p in SKILL_FILES)
    assert sorted(t for t in TOOL_NAMES if t not in everything) == []


def test_quoted_names_views_presets_and_materials_exist():
    everything = "\n".join(read(p) for p in SKILL_FILES)
    for preset in re.findall(r"`((?:bambu|prusa|ender)[a-z0-9_.]*)`", everything):
        assert preset in s._PRINTER_PROFILES, preset
    for view_list in re.findall(r"(?:render_preview|export_drawing)\([^)]*?(\[[^\]]*\])", everything):
        for view in json.loads(view_list):
            assert view in s._VIEWS, view
    for env in re.findall(r"`([A-Z0-9]+_(?:API_KEY|TOKEN))`", everything):
        assert env in read(s.__file__), env


# ── the recipes ──────────────────────────────────────────────────────────────

def test_design_part_example_code_runs(call):
    text = read(os.path.join(SKILLS_DIR, "design-printable-part", "SKILL.md"))
    code = re.search(r"```python\n(.*?)```", text, re.S).group(1)
    r = call(s.create_model, "example", code)
    assert r["success"], r.get("error")
    assert call(s.analyze_printability, "example")["verdict"] == "PRINTABLE"
    assert isinstance(s.render_preview("example", ["iso", "iso_back", "top"], 200), list)


def test_enclosure_cutout_and_lid_fit_recipe(call):
    call(s.create_enclosure, "case", 60, 40, 25, wall=2.0, lid_type="snap", features=["vent_slots", "cable_hole"])
    text = read(os.path.join(SKILLS_DIR, "design-enclosure", "SKILL.md"))
    code = textwrap.dedent(re.search(r"```python\n(.*?)```", text, re.S).group(1))
    assert call(s.create_model, "usb_cut", code)["success"]
    before = s._models["case_body"]["volume"]
    cut = call(s.combine_models, "case_body_v2", "case_body", "usb_cut", "subtract")
    assert cut["volume"] == pytest.approx(before - 2 * 9.5 * 3.6, rel=1e-3)   # all the way through the 2mm wall

    top = s._models["case_body"]["bbox"]["max"][2]
    call(s.transform_model, "lid_closed", "case_lid", [{"rotate": [180, 0, 0]}, {"translate": [0, 0, top + 2.0]}])
    assert s._models["lid_closed"]["bbox"]["max"][2] == pytest.approx(top + 2.0)
    assert call(s.combine_models, "fit", "case_body", "lid_closed", "intersect")["volume"] == 0


def test_screw_posts_take_seven_mm_per_corner(call):
    call(s.create_enclosure, "p", 60, 40, 25, features=["screw_posts"])
    from build123d import Box, Pos
    body = s._models["p_body"]["shape"]
    corner_clear = Pos(30 - 7 - 0.5, 20 - 7 - 0.5, 10) * Box(0.5, 0.5, 0.5)
    post = Pos(30 - 4, 20 - 4, 10) * Box(0.2, 0.2, 0.2).move(Pos(2, 0, 0))
    assert (body & corner_clear).volume == 0
    assert (body & post).volume > 0


def test_orientation_recipe_lands_on_the_bed(call):
    call(s.create_model, "tee", "result = Pos(0, 0, 10) * Box(20, 20, 20) + Pos(0, 0, 22.5) * Box(60, 20, 5)")
    best = call(s.suggest_orientation, "tee")["best"]
    r = call(s.transform_model, "oriented", "tee", [{"rotate": best["rotation"]}, {"place_on_bed": True}])
    assert r["bbox"]["min"][2] == 0
    assert call(s.analyze_overhangs, "oriented")["overhang_area"] == pytest.approx(best["overhang_area"])


def test_collision_check_recipe(call):
    call(s.create_model, "a", "result = Box(10, 10, 10)")
    call(s.create_model, "apart", "result = Pos(50, 0, 0) * Box(10, 10, 10)")
    call(s.create_model, "overlapping", "result = Pos(8, 0, 0) * Box(10, 10, 10)")
    assert call(s.combine_models, "check", "a", "apart", "intersect")["volume"] == 0
    assert call(s.combine_models, "check", "a", "overlapping", "intersect")["volume"] == pytest.approx(200)


def test_mesh_import_claims(call):
    call(s.create_model, "tube", "result = Cylinder(10, 20) - Cylinder(4, 20)")
    path = call(s.export_model, "tube", "stl")["path"]
    assert call(s.import_model, "mesh", path)["success"]
    assert call(s.measure_model, "mesh")["faces"] > 100                    # every triangle is a face
    assert not call(s.fillet_model, "f", "mesh", 1.0, "top")["success"]    # fillets fail on curved meshes
    assert call(s.shell_model, "sh", "mesh", 1.0)["success"]               # shelling, holes, splitting work
    assert call(s.create_threaded_hole, "h", "mesh", [7, 0, 10], "M3", 5)["success"]
    assert call(s.split_model, "sp", "mesh", "XY")["success"]
    assert call(s.transform_model, "mm", "mesh", {"scale": 25.4})["bbox"]["size"][0] == pytest.approx(508, rel=1e-3)


def test_packed_plate_and_color_split_recipes(call):
    call(s.create_model, "part_a", "result = Box(20, 20, 10)")
    call(s.create_model, "part_b", "result = Cylinder(8, 12)")
    call(s.create_model, "part_c", "result = Box(15, 30, 5)")
    r = call(s.pack_models, "plate", ["part_a", "part_b", "part_c"], padding=5)
    assert r["success"] and r["bbox"]["min"][2] == pytest.approx(0)
    report = call(s.analyze_printability, "plate")
    assert report["verdict"] == "PRINTABLE" and any("separate solids" in w for w in report["warnings"])

    text = read(os.path.join(SKILLS_DIR, "prepare-print", "SKILL.md"))
    assignments = json.loads(re.search(r"```\n(\[\{\"faces\".*?\])\n```", text, re.S).group(1))
    split = call(s.split_model_by_color, "two_tone", "part_a", assignments)
    assert [o["volume"] for o in split["outputs"]] == pytest.approx([20 * 20 * 0.8, 20 * 20 * 9.2])


def test_mating_gears_share_the_stated_centre_distance(call):
    a = call(s.create_gear, "ga", module=1.0, teeth=20, thickness=5)
    b = call(s.create_gear, "gb", module=1.0, teeth=30, thickness=5)
    assert a["pitch_diameter"] / 2 + b["pitch_diameter"] / 2 == 1.0 * (20 + 30) / 2
    assert a["bbox"]["min"][2] == pytest.approx(-2.5) and a["bbox"]["max"][2] == pytest.approx(2.5)
    assert call(s.transform_model, "ga_bed", "ga", {"place_on_bed": True})["bbox"]["min"][2] == 0


def test_printer_presets_named_in_the_skill(call):
    assert call(s.set_printer, "prusa_mk4")["active"]["build_volume"] == [250, 210, 220]
    assert call(s.set_printer, build_volume=[300, 300, 400])["active"]["build_volume"] == [300, 300, 400]


# ── generated documentation ──────────────────────────────────────────────────

def test_docs_folder_matches_tools_md():
    import subprocess
    import sys
    root = os.path.dirname(SKILLS_DIR.rstrip(os.sep).rsplit(os.sep, 1)[0])
    check = subprocess.run([sys.executable, os.path.join(root, "scripts", "build_docs.py"), "--check"],
                           capture_output=True, text=True)
    assert check.returncode == 0, check.stdout


def test_tools_md_documents_exactly_the_registered_tools():
    root = os.path.dirname(SKILLS_DIR.rstrip(os.sep).rsplit(os.sep, 1)[0])
    documented = re.findall(r"^### `([a-z_0-9]+)`", read(os.path.join(root, "TOOLS.md")), re.M)
    assert sorted(documented) == sorted(TOOL_NAMES)
    assert len(documented) == len(set(documented))
