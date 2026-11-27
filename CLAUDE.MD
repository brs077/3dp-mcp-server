# 3DP MCP Server

MCP server for 3D-printable CAD modeling with build123d, targeting STL export for FDM 3D printing (Bambu Lab X1C by default).


## Project Structure

```
src/threedp_mcp/
├── __init__.py     # __version__
├── server.py       # Thin entrypoint — MCPServer init, tool registration, main()
├── constants.py    # Materials, ISO threads, printer profiles, view directions, client instructions
├── helpers.py      # Model store, code execution, export/import, face sampling, overhangs, wall thickness, preview renderer
└── tools/
    ├── core.py         # create, export, measure, analyze_printability, set_printer, list, get_code, delete
    ├── transform.py    # transform, combine, import
    ├── modification.py # shell, split, add_text, threaded_hole, fillet, chamfer
    ├── analysis.py     # estimate, overhangs, orientation, render_preview, section, drawing, color_split
    ├── utility.py      # shrinkage, pack, convert
    ├── components.py   # enclosure, gear, snap_fit, hinge, dovetail, label
    ├── mechanical.py   # threads, fasteners, bearings, sprockets, flanges, pipes, openbuilds
    ├── community.py    # search_models
    └── publishing.py   # github, thingiverse, myminifactory, cults3d
skills/             # Plugin skills (workflow guides), one folder per skill
tests/              # pytest suite; tests/test_skills.py checks the skills and docs against the server
scripts/build_docs.py  # Regenerates docs/ from TOOLS.md
```

## Development

Uses uv for package management and Make for workflow:

```bash
make install          # uv sync
make test             # All tests (real build123d geometry; about 40 seconds)
make lint             # ruff check
make format           # ruff format
make verify           # lint + test
make docs             # Regenerate docs/ from TOOLS.md
make run              # Start MCP server
```

Run `make verify` after changing anything under `src/`. Dependency versions are capped in
`pyproject.toml`; raise a cap only after the tests pass against the new version.

`TOOLS.md` is the source for tool documentation. After editing it run `make docs`; a test
fails if `docs/` is out of step. Skills live in `skills/`; `tests/test_skills.py` runs their
examples against the server, so update the skill when a tool's behaviour changes.

The version is recorded in `src/threedp_mcp/__init__.py`, `pyproject.toml`, `plugin.json`,
`.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; a test checks they agree.

## How the server is launched

- Installed as a plugin: `.claude-plugin/plugin.json` declares the MCP server with `${CLAUDE_PLUGIN_ROOT}`.
- Opened as a checkout: `.mcp.json` declares the same server with `--directory .`.

Keep both. A single file using `${CLAUDE_PLUGIN_ROOT:-.}` breaks the plugin: inside a plugin only the
exact text `${CLAUDE_PLUGIN_ROOT}` is substituted, so the default would be used instead.

## Tool Module Pattern

Each tool module exports `register(mcp, models, output_dir)`. Tools are closures over the shared
`models` store and `output_dir`. All build123d imports are lazy (inside function bodies).

- `models` is a `ModelStore`: assigning to it validates the model name.
- Use `model_path(output_dir, name, fmt)` for output files and `store_and_export(...)` for
  tools that export on creation; never build paths by hand.
- Parse list and object parameters with `as_list` / `as_json` so native values and JSON strings both work.
- Return `json.dumps({...})` with `"success"`; return a clear `"error"` rather than raising.
- Mark read-only tools with `@mcp.tool(annotations=READ_ONLY)` and publishing tools with `PUBLISH`.

## Conventions

- Sides are named the same way in every tool (text faces, open faces, color slabs, preview and drawing views): top/bottom = +Z/−Z, front/back = −Y/+Y, right/left = +X/−X. The "front" view looks at the "front" face.
- List and object parameters (`operations`, `position`, `open_faces`, `views`, `features`, `params`, ...) take native JSON values; a JSON string also works.
- Model names: 1–64 letters, digits, `_`, `-`, `.`, starting with a letter or digit. Reusing a name replaces the model.
- Every tool returns JSON; check `success`, and on failure read `error`.
- Only `create_model`, `generate_label` and the mechanical-part tools (`create_thread`, `create_fastener`, ...) export files automatically. After any other tool, call `export_model` on the final model name.

## MCP Tools Available

### Core Tools
- `create_model(name, code)` — Execute build123d code, auto-exports STL + STEP. Code must assign final shape to `result` (a shape, or a builder such as the `BuildPart` object); helper functions are allowed. On failure returns `error` plus the `line` and `code_line` of your code.
- `export_model(name, format)` — Export to "stl", "step", or "3mf"
- `measure_model(name)` — Bounding box, volume, surface area, face/edge counts
- `analyze_printability(name, min_wall_mm)` — Geometry validity, measured minimum wall thickness, build-volume fit for the active printer. `issues` set the verdict; `warnings` (e.g. several separate solids) are things to double-check.
- `list_models()` — All models in current session
- `get_model_code(name)` — Retrieve the code used to create a model
- `delete_model(name, delete_files)` — Remove a model from the session, optionally with its files
- `set_printer(profile, build_volume)` — Show or change the printer profile used for build-volume checks (default from `THREEDP_PRINTER`, else `bambu_x1c`)

### Transform & Combine Tools
- `transform_model(name, source_name, operations)` — Scale, rotate, mirror, or translate a model. Operations are dicts keyed by operation: `{"scale": 2}`, `{"rotate": [0, 0, 45]}`, `{"mirror": "XY"}`, `{"translate": [10, 0, 0]}`, `{"place_on_bed": true}` (centre on X/Y, lowest point on Z=0); pass one dict or a list applied in order. Scale and rotate act about the origin. Unknown keys are rejected.
- `combine_models(name, model_a, model_b, operation)` — Boolean union, subtract, or intersect two models.
- `import_model(name, file_path)` — Import an STL, 3MF, STEP, or BREP file from disk (meshes import as solids).

### Modification Tools
- `shell_model(name, source_name, thickness, open_faces)` — Hollow out a model with optional open faces (top/bottom/front/back/left/right). Errors clearly if the wall is too thick for the model.
- `split_model(name, source_name, plane, keep)` — Split a model on the XY/XZ/YZ plane through the origin, or at `{"axis": "Z", "offset": 10.5}`. Works wherever the model sits; a cut that misses the model is an error stating the model's range.
- `add_text(name, source_name, text, face, font_size, depth, font, emboss)` — Emboss or deboss text, centred on the chosen side and upright when viewed from it.
- `create_threaded_hole(name, source_name, position, thread_spec, depth, insert, direction)` — Add threaded or heat-set insert holes (M2-M10). `position` is the hole's opening on the surface; `depth` is measured from there along `direction` (default `-Z`).
- `fillet_model(name, source_name, radius, edges)` — Round edges: all, top, bottom, vertical, or horizontal.
- `chamfer_model(name, source_name, distance, edges)` — Bevel edges: all, top, bottom, vertical, or horizontal.

### Analysis & Export Tools
- `estimate_print(name, infill_percent, layer_height, material, cost_per_kg)` — Rough estimate of filament usage, weight, cost, and time. Materials: PLA, PETG, ABS, ASA, TPU, Nylon. `infill_percent` 0–100, `layer_height` 0.04–1.0.
- `analyze_overhangs(name, max_angle)` — Find overhang faces needing support. Angle is from vertical (90 = flat ceiling); faces on the bed are excluded.
- `suggest_orientation(name)` — Rank the 6 axis-aligned orientations (lower score is better); apply the result with `transform_model` `[{"rotate": <rotation>}, {"place_on_bed": true}]`.
- `render_preview(name, views, size_px)` — Shaded PNG preview returned as an image. Views: iso, iso_back, front, back, left, right, top, bottom.
- `section_view(name, source_name, plane, offset)` — 2D cross-section exported as SVG.
- `export_drawing(name, views, page_size)` — Multi-view 2D technical drawing as SVG, hidden lines dashed, scaled to fit A4/A3.
- `split_model_by_color(name, source_name, assignments)` — Split into per-filament STLs for multi-color printing. Each assignment takes a slab `depth` mm thick (default 0.8) from one side; `"rest"` must be last. Parts are also stored as `<name>_filament<N>`.

### Utility Tools
- `shrinkage_compensation(name, source_name, material)` — Scale model to compensate for material shrinkage.
- `pack_models(name, model_names, padding)` — Arrange models on build plate for batch printing.
- `convert_format(input_path, output_path)` — Convert between STL, 3MF, STEP, BREP formats (any of them as input or output).

### Parametric Components
- `create_enclosure(name, inner_width, inner_depth, inner_height, wall, lid_type, features)` — Electronics enclosure (`<name>_body`, `<name>_lid`). `lid_type`: snap (friction fit) or screw (adds screw_posts automatically). Features: vent_slots (back wall, +Y), cable_hole (6mm, front wall, −Y), screw_posts (corner posts reaching the lid, pilot holes for self-tapping M2.5). The lid is modelled exterior face down.
- `create_gear(name, module, teeth, pressure_angle, thickness, bore)` — Involute spur gear (requires bd_warehouse).
- `create_snap_fit(name, snap_type, params)` — Cantilever snap-fit clip (beam along +Z, hook facing +X). Params: beam_length, beam_width, beam_thickness, hook_depth, hook_length.
- `create_hinge(name, hinge_type, params)` — Pin hinge: `<name>_leaf_a`, `<name>_leaf_b`, `<name>_pin`, modelled assembled with clearance.
- `create_dovetail(name, dovetail_type, width, height, depth, angle, clearance)` — Male or female dovetail joints.
- `generate_label(name, text, size, font_size, qr_data)` — 3D-printable label with text and optional QR code (text is centred left of the QR code and shrunk to fit the plate; see `font_size_used` and `warnings`).

### Mechanical Parts (bd_warehouse)
- `create_thread(name, thread_type, major_diameter, pitch, length, external, hand, end_finishes, size, manufacturing_compensation, solid_body)` — Real thread geometry: ISO metric, ACME, metric trapezoidal, plastic bottle. `solid_body=true` gives a printable rod (external) or 3mm-wall sleeve (internal); otherwise only the loose thread ridge.
- `create_fastener(name, fastener_class, size, length, fastener_type, simple, hand)` — Screws, nuts, washers, heat-set inserts (14 classes). An unavailable size or standard returns the list of available ones.
- `create_bearing(name, bearing_class, size, bearing_type)` — Reference bearing models (5 classes); `"M8-22-7"` is a 608.
- `create_sprocket(name, num_teeth, chain_pitch, roller_diameter, thickness, bore_diameter, ...)` — Chain sprockets (defaults are ANSI #40).
- `create_flange(name, flange_class, nps, flange_class_rating, face_type)` — ASME B16.5 pipe flanges (5 types).
- `create_pipe(name, outer_diameter, wall_thickness, length)` — Tube centred on the origin along Z.
- `create_openbuilds_part(name, part_type, length, rail_size)` — V-Slot rails, C-Beam rails, lead screws.

### Community
- `search_models(query, source, max_results)` — Search Thingiverse for 3D models (requires THINGIVERSE_API_KEY env var).

### Publishing
- `publish_github_release(name, repo, tag, description, formats, draft)` — Upload STL/STEP/3MF to GitHub Releases. Uses `gh` CLI or GITHUB_TOKEN env var.
- `publish_thingiverse(name, title, description, tags, category, is_wip)` — Create a Thing and upload STL. Requires THINGIVERSE_TOKEN env var.
- `publish_myminifactory(name, title, description, tags, category_id)` — Create object and upload STL. Requires MYMINIFACTORY_TOKEN env var.
- `publish_cults3d(name, title, description, tags, license, free, price_cents)` — Create listing via GraphQL API. Requires CULTS3D_API_KEY env var.

## build123d Coding Patterns

All code runs with `from build123d import *` pre-imported. Assign the final shape to `result`. Helper functions and loops are fine:

```python
def post(x, y):
    return Pos(x, y, 5) * Cylinder(3, 10)

result = Box(50, 40, 2) + post(15, 10) + post(-15, 10)
```

### Basic shapes
```python
result = Box(width, depth, height)
result = Cylinder(radius, height)
result = Sphere(radius)
```

### Boolean operations
```python
result = Box(50, 40, 10) - Cylinder(5, 10)  # subtract
result = Box(50, 40, 10) + Cylinder(5, 10)  # union
result = Box(50, 40, 10) & Cylinder(5, 10)  # intersect
```

### Positioning
```python
hole = Pos(10, 0, 0) * Cylinder(3, 10)  # move before combining
result = box - hole
```

### Fillets and chamfers
```python
result = fillet(result.edges(), radius=1)
result = chamfer(result.edges(), length=0.5)
result = fillet(result.edges().filter_by(Axis.Z), radius=2)
```

### Extrude from sketch
```python
with BuildPart() as part:
    with BuildSketch():
        Rectangle(60, 40)
        with Locations([(20, 10), (-20, 10)]):
            Circle(3, mode=Mode.SUBTRACT)
    extrude(amount=5)
result = part.part
```

### Loft and sweep
```python
with BuildPart() as part:
    with BuildSketch(Plane.XY):
        Circle(20)
    with BuildSketch(Plane.XY.offset(30)):
        Rectangle(30, 30)
    loft()
result = part.part
```

## Design Guidelines for FDM Printing

- Minimum wall thickness: 0.8mm (prefer 1.2mm+)
- Minimum hole diameter: 2mm
- Fillet radii: 0.5-2mm for printability
- Overhangs: keep under 45 degrees or design for supports
- Units: always millimeters
- Tolerances: add 0.2mm clearance for press-fit joints
- Use `render_preview` to look at the model before declaring it done (the view names match the face names)
- Always run `analyze_printability` before declaring a model done
- Build-volume checks assume a Bambu Lab X1C (256mm cube); call `set_printer` if the user has a different printer

## Output Directory

Files are saved to `outputs/<name>/` (relative to project root), e.g. `outputs/bracket/bracket.stl`.
