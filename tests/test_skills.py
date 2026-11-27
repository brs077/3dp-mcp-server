"""Keep the workflow skills in skills/ honest: every tool they mention must exist,
every argument they show must be real, and the recipes they give must work."""

import asyncio
import glob
import inspect
import json
import os
import re
import textwrap

import pytest

from tests.toolbox import REPO_ROOT, s

SKILLS_DIR = os.path.join(REPO_ROOT, "skills")
SKILL_FILES = sorted(glob.glob(os.path.join(SKILLS_DIR, "*", "SKILL.md")))
TOOL_NAMES = {t.name for t in asyncio.run(s.mcp.list_tools())}

# Placeholder words the skills use for *values* passed positionally, not parameter names.
PLACEHOLDERS = {"new_name", "final_name", "part_a", "part_b", "query", "rx", "ry", "rz"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_skills_exist_in_the_layout_claude_code_loads():
    assert len(SKILL_FILES) == 7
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
        params = set(inspect.signature(s.tool(tool)).parameters)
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
        sources = "".join(
            read(p) for p in glob.glob(os.path.join(REPO_ROOT, "src", "threedp_mcp", "**", "*.py"), recursive=True)
        )
        assert env in sources, env


# ── the recipes ──────────────────────────────────────────────────────────────


def test_design_part_example_code_runs(call):
    text = read(os.path.join(SKILLS_DIR, "design-model", "SKILL.md"))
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
    assert cut["volume"] == pytest.approx(before - 2 * 9.5 * 3.6, rel=1e-3)  # all the way through the 2mm wall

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
    assert call(s.measure_model, "mesh")["faces"] > 100  # every triangle is a face
    assert not call(s.fillet_model, "f", "mesh", 1.0, "top")["success"]  # fillets fail on curved meshes
    assert call(s.shell_model, "sh", "mesh", 1.0)["success"]  # shelling, holes, splitting work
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

    text = read(os.path.join(SKILLS_DIR, "print-prep", "SKILL.md"))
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

    root = REPO_ROOT
    check = subprocess.run(
        [sys.executable, os.path.join(root, "scripts", "build_docs.py"), "--check"], capture_output=True, text=True
    )
    assert check.returncode == 0, check.stdout


def test_tools_md_documents_exactly_the_registered_tools():
    root = REPO_ROOT
    documented = re.findall(r"^### `([a-z_0-9]+)`", read(os.path.join(root, "TOOLS.md")), re.M)
    assert sorted(documented) == sorted(TOOL_NAMES)
    assert len(documented) == len(set(documented))


# ── mechanical-parts skill ───────────────────────────────────────────────────

MECH = read(os.path.join(SKILLS_DIR, "mechanical-parts", "SKILL.md"))


def test_fastener_and_bearing_classes_named_in_the_skill_exist():
    from threedp_mcp.tools.mechanical import BEARINGS, FASTENERS, FLANGES

    section = MECH.split("## Fasteners")[1].split("## Bearings")[0]
    assert set(FASTENERS) <= set(re.findall(r"`([a-z_]+)`", section))
    section = MECH.split("## Bearings")[1].split("## Sprockets")[0]
    assert set(re.findall(r"`([a-z_]+(?:_ball|_roller))`", section)) == set(BEARINGS)
    section = MECH.split("## Flanges")[1].split("## OpenBuilds")[0]
    assert set(re.findall(r"`(blind|slip_on|weld_neck|lapped|socket_weld)`", section)) == set(FLANGES)


@pytest.mark.parametrize("external", [True, False])
def test_solid_body_thread_is_one_printable_solid(call, external):
    r = call(s.create_thread, "t", external=external, solid_body=True)
    assert r["success"], r.get("error")
    assert len(s._models["t"]["shape"].solids()) == 1
    assert r["bbox"]["min"][2] == pytest.approx(0, abs=0.01)
    assert {"root_diameter_mm", "apex_diameter_mm"} <= set(r)
    assert call(s.create_thread, "ridge", external=external)["success"]
    assert len(s._models["ridge"]["shape"].solids()) > 1  # the bare ridge is not printable alone


@pytest.mark.parametrize(
    "thread_type,size",
    [
        ("acme", "3/8"),
        ("acme", "1/2"),
        ("metric_trapezoidal", "10x2"),
        ("metric_trapezoidal", "8x1.5"),
        ("plastic_bottle", "L38SP400"),
    ],
)
def test_thread_sizes_named_in_the_skill(call, thread_type, size):
    assert size in MECH
    r = call(s.create_thread, "t", thread_type=thread_type, size=size, solid_body=True)
    assert r["success"], r.get("error")


@pytest.mark.parametrize("size", ["M3-0.5", "M4-0.7", "M5-0.8", "M6-1", "M8-1.25"])
def test_fastener_sizes_named_in_the_skill(call, size):
    assert size in MECH
    assert call(s.create_fastener, "f", size=size)["success"]


def test_unavailable_fastener_size_lists_the_available_ones(call):
    r = call(s.create_fastener, "f", fastener_class="square_nut", size="M3-0.5")
    assert not r["success"] and "M5-0.8" in r["error"]
    assert call(s.create_fastener, "w", fastener_class="plain_washer", size="M3-0.5")["size"] == "M3"
    assert call(s.create_fastener, "i", fastener_class="heat_set_nut", size="M3-0.5")["size"].startswith("M3-0.5-")


def test_608_bearing_and_pocket_recipe(call):
    r = call(s.create_bearing, "b608", size="M8-22-7")
    assert r["bbox"]["size"] == pytest.approx([22, 22, 7])
    assert not call(s.create_bearing, "bad", bearing_class="tapered_roller", size="M8-22-7")["success"]
    call(s.create_model, "block", "result = Box(40, 40, 7)")
    call(s.create_model, "pocket", "result = Cylinder(11.05, 7)")
    assert call(s.combine_models, "housing", "block", "pocket", "subtract")["volume"] < 40 * 40 * 7


@pytest.mark.parametrize(
    "chain,pitch,roller", [("#25", 6.35, 3.30), ("#35", 9.525, 5.08), ("#40", 12.7, 7.9375), ("#50", 15.875, 10.16)]
)
def test_sprocket_chain_table(call, chain, pitch, roller):
    assert f"| ANSI {chain} | {pitch:g} | " in MECH
    r = call(s.create_sprocket, "sp", chain_pitch=pitch, roller_diameter=roller, bore_diameter=8, clearance=0.2)
    assert r["success"], r.get("error")


def test_flange_pipe_and_openbuilds_claims(call):
    f = call(s.create_flange, "f", flange_class="blind", nps="2", flange_class_rating=150)
    assert f["bbox"]["size"][0] == pytest.approx(150, abs=1)
    assert call(s.create_flange, "lap", flange_class="lapped", nps="2")["success"]
    p = call(s.create_pipe, "p")
    assert p["bbox"]["min"][2] == -50 and p["bbox"]["max"][2] == 50  # centred on the origin
    assert call(s.transform_model, "p_bed", "p", {"place_on_bed": True})["bbox"]["min"][2] == 0
    for rail in ("20x20", "20x40", "20x60", "20x80", "40x40"):
        assert rail in MECH
        assert call(s.create_openbuilds_part, "r", rail_size=rail, length=50)["success"]
    assert call(s.create_openbuilds_part, "c", part_type="c_beam_rail", length=50)["success"]
    assert call(s.create_openbuilds_part, "l", part_type="lead_screw", length=50)["success"]


# ── release metadata ─────────────────────────────────────────────────────────


def test_version_is_the_same_everywhere():
    import json as _json
    import tomllib

    import threedp_mcp

    version = threedp_mcp.__version__
    with open(os.path.join(REPO_ROOT, "pyproject.toml"), "rb") as f:
        assert tomllib.load(f)["project"]["version"] == version
    for rel in ("plugin.json", os.path.join(".claude-plugin", "plugin.json")):
        assert _json.loads(read(os.path.join(REPO_ROOT, rel)))["version"] == version
    market = _json.loads(read(os.path.join(REPO_ROOT, ".claude-plugin", "marketplace.json")))
    assert market["metadata"]["version"] == version
    assert market["plugins"][0]["version"] == version
    assert f"**Version {version}**" in read(os.path.join(REPO_ROOT, "README.MD"))
    assert s.mcp.version == version


def test_documented_counts_match_the_server():
    readme = read(os.path.join(REPO_ROOT, "README.MD"))
    assert f"## Tools ({len(TOOL_NAMES)})" in readme
    assert f"all {len(TOOL_NAMES)} tools and {len(SKILL_FILES)} skills" in readme
    market = read(os.path.join(REPO_ROOT, ".claude-plugin", "marketplace.json"))
    assert f"{len(TOOL_NAMES)} MCP tools and {len(SKILL_FILES)} skills" in market
    for path in SKILL_FILES:
        assert f"`{os.path.basename(os.path.dirname(path))}`" in readme
    for tool in TOOL_NAMES:
        assert f"| `{tool}` |" in readme, tool


def test_mcp_server_launch_config_for_plugin_and_checkout():
    """Two launch configs on purpose; see the comment in each assertion.

    Checked against Claude Code 2.1: `${CLAUDE_PLUGIN_ROOT:-.}` in one shared file does not
    work, because inside a plugin only the exact text `${CLAUDE_PLUGIN_ROOT}` is substituted.
    """
    import json as _json

    # Installed as a plugin: the manifest's server is used, rooted at the plugin directory.
    manifest = _json.loads(read(os.path.join(REPO_ROOT, ".claude-plugin", "plugin.json")))
    assert manifest["mcpServers"]["3dp-mcp-server"]["args"] == [
        "run",
        "--directory",
        "${CLAUDE_PLUGIN_ROOT}",
        "threedp-mcp",
    ]
    # Opened as a plain checkout: the project config must not depend on a plugin-only variable.
    project = _json.loads(read(os.path.join(REPO_ROOT, ".mcp.json")))
    args = project["mcpServers"]["3dp-mcp-server"]["args"]
    assert args == ["run", "--directory", ".", "threedp-mcp"]
    assert "CLAUDE_PLUGIN_ROOT" not in read(os.path.join(REPO_ROOT, ".mcp.json"))
