# 3DP MCP Server

MCP server for 3D-printable CAD modeling with build123d, targeting STL export for FDM 3D printing (Bambu Lab X1C by default).

## MCP Tools Available

### Core Tools
- `create_model(name, code)` — Execute build123d code, auto-exports STL + STEP. Code must assign final shape to `result`; helper functions are allowed.
- `export_model(name, format)` — Export to "stl", "step", or "3mf"
- `measure_model(name)` — Bounding box, volume, surface area, face/edge counts
- `analyze_printability(name, min_wall_mm)` — Solid check, measured minimum wall thickness, build-volume fit for the active printer
- `list_models()` — All models in current session
- `get_model_code(name)` — Retrieve the code used to create a model
- `delete_model(name, delete_files)` — Remove a model from the session, optionally with its files
- `set_printer(profile, build_volume)` — Show or change the printer profile used for build-volume checks (default from `THREEDP_PRINTER`, else `bambu_x1c`)

### Transform & Combine Tools
- `transform_model(name, source_name, operations)` — Scale, rotate, mirror, or translate a model. Operations are dicts keyed by operation: `{"scale": 2}`, `{"rotate": [0, 0, 45]}`, `{"mirror": "XY"}`, `{"translate": [10, 0, 0]}`; unknown keys are rejected.
- `combine_models(name, model_a, model_b, operation)` — Boolean union, subtract, or intersect two models.
- `import_model(name, file_path)` — Import an STL, 3MF, STEP, or BREP file from disk (meshes import as solids).

### Modification Tools
- `shell_model(name, source_name, thickness, open_faces)` — Hollow out a model with optional open faces (top/bottom/front/back/left/right).
- `split_model(name, source_name, plane, keep)` — Split a model along XY/XZ/YZ plane.
- `add_text(name, source_name, text, face, font_size, depth, font, emboss)` — Emboss or deboss text onto a face.
- `create_threaded_hole(name, source_name, position, thread_spec, depth, insert, direction)` — Add threaded or heat-set insert holes (M2-M10). `position` is the hole's opening on the surface; `depth` is measured from there along `direction` (default `-Z`).
- `fillet_model(name, source_name, radius, edges)` — Round edges: all, top, bottom, vertical, or horizontal.
- `chamfer_model(name, source_name, distance, edges)` — Bevel edges: all, top, bottom, vertical, or horizontal.

### Analysis & Export Tools
- `estimate_print(name, infill_percent, layer_height, material, cost_per_kg)` — Rough estimate of filament usage, weight, cost, and time. Materials: PLA, PETG, ABS, ASA, TPU, Nylon.
- `analyze_overhangs(name, max_angle)` — Find overhang faces needing support. Angle is from vertical (90 = flat ceiling); faces on the bed are excluded.
- `suggest_orientation(name)` — Rank the 6 axis-aligned orientations (lower score is better); apply the result with `transform_model` `{"rotate": <rotation>}`.
- `render_preview(name, views, size_px)` — Shaded PNG preview returned as an image. Views: iso, iso_back, front, back, left, right, top, bottom.
- `section_view(name, source_name, plane, offset)` — 2D cross-section exported as SVG.
- `export_drawing(name, views, page_size)` — Multi-view 2D technical drawing as SVG, hidden lines dashed, scaled to fit A4/A3.
- `split_model_by_color(name, source_name, assignments)` — Split into per-filament STLs for multi-color printing. Each assignment takes a slab `depth` mm thick (default 0.8) from one side; `"rest"` must be last. Parts are also stored as `<name>_filament<N>`.

### Utility Tools
- `shrinkage_compensation(name, source_name, material)` — Scale model to compensate for material shrinkage.
- `pack_models(name, model_names, padding)` — Arrange models on build plate for batch printing.
- `convert_format(input_path, output_path)` — Convert between STL, 3MF, STEP, BREP formats (any of them as input or output).

### Parametric Components
- `create_enclosure(name, inner_width, inner_depth, inner_height, wall, lid_type, features)` — Electronics enclosure (`<name>_body`, `<name>_lid`). `lid_type`: snap or screw. Features: vent_slots (back wall), screw_posts (M2.5), cable_hole (6mm, front wall).
- `create_gear(name, module, teeth, pressure_angle, thickness, bore)` — Involute spur gear (requires bd_warehouse).
- `create_snap_fit(name, snap_type, params)` — Cantilever snap-fit joints.
- `create_hinge(name, hinge_type, params)` — Pin hinge: `<name>_leaf_a`, `<name>_leaf_b`, `<name>_pin`, modelled assembled with clearance.
- `create_dovetail(name, dovetail_type, width, height, depth, angle, clearance)` — Male or female dovetail joints.
- `generate_label(name, text, size, font_size, qr_data)` — 3D-printable label with text and optional QR code (text is centred left of the QR code).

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
- Use `render_preview` to look at the model before declaring it done
- Always run `analyze_printability` before declaring a model done
- Build-volume checks assume a Bambu Lab X1C (256mm cube); call `set_printer` if the user has a different printer

## Output Directory

Files are saved to `outputs/<name>/` (relative to project root), e.g. `outputs/bracket/bracket.stl`.

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

Run the tests after changing `server.py`. Dependency versions are capped in `requirements.txt`.
