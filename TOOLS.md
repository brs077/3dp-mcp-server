# 3dp-mcp-server Tool Reference

Complete documentation for all 45 MCP tools provided by `3dp-mcp-server`.

**Conventions used throughout:**
- Every tool returns a JSON string. Failures return `{"success": false, "error": "..."}` (plus a `traceback` for unexpected errors).
- **Sides are named the same way everywhere** (text faces, open faces, color slabs, preview and drawing views): `top`/`bottom` = +Z/-Z, `front`/`back` = -Y/+Y, `right`/`left` = +X/-X. The `"front"` view looks at the `"front"` face.
- **List and object parameters** (`operations`, `position`, `open_faces`, `plane`, `views`, `model_names`, `features`, `assignments`, `params`, `size`, `formats`, `tags`, `build_volume`) take native JSON values. A JSON string of the same value (e.g. `"[\"top\"]"`) is still accepted.
- **Model names** are 1-64 characters of letters, digits, `_`, `-` and `.`, starting with a letter or digit. Anything else is rejected, because names become directory names.
- The server also sends a short usage guide to MCP clients on connect, and marks its read-only, destructive (`delete_model`) and publishing tools with MCP annotations.
- `bbox` is always `{"min": [x, y, z], "max": [x, y, z], "size": [x, y, z]}` in mm; `volume` is in mm3.
- Files are written to `outputs/<name>/` (for example `outputs/bracket/bracket.stl`).

---

## Table of Contents

- [Core Tools](#core-tools)
- [Transform & Combine](#transform--combine)
- [Modification](#modification)
- [Analysis & Export](#analysis--export)
- [Utility](#utility)
- [Parametric Components](#parametric-components)
- [Mechanical Parts](#mechanical-parts)
- [Community](#community)
- [Publishing](#publishing)

---

## Core Tools

### `create_model`

Execute build123d Python code to create a 3D model. Automatically exports STL and STEP files on success.

Your code must assign the final shape to a variable called `result`. The import `from build123d import *` is auto-prepended if not already present. `result` may also be a builder (e.g. the `BuildPart` object itself); anything that is not a shape is an error. Reusing a name replaces that model.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model: letters, digits, `_`, `-`, `.` (used to reference it in other tools and for file names) |
| `code` | string | *required* | build123d Python code. Must assign final shape to `result` |

**Example usage:**

```json
{
  "name": "create_model",
  "arguments": {
    "name": "bracket",
    "code": "with BuildPart() as p:\n    Box(40, 20, 5)\n    with Locations((0, 0, 2.5)):\n        Cylinder(4, 10)\nresult = p.part"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume": 4251.327,
  "outputs": {
    "stl": "/path/to/outputs/bracket/bracket.stl",
    "step": "/path/to/outputs/bracket/bracket.step"
  }
}
```

**Tips:**
- Always assign your final geometry to `result`.
- You can use any build123d API: `BuildPart`, `BuildSketch`, `extrude`, `fillet`, `chamfer`, etc.
- Helper functions are fine: code runs in a single namespace, so functions you define can use the build123d imports.
- If your code raises, the response points at the failing line of *your* code instead of a traceback:
  ```json
  { "success": false, "error": "AttributeError: 'Box' object has no attribute 'nope'", "line": 2, "code_line": "result = x.nope()" }
  ```

---

### `export_model`

Export a previously created model to a specific file format.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `format` | string | `"stl"` | Export format: `"stl"`, `"step"`, or `"3mf"` |

**Example usage:**

```json
{
  "name": "export_model",
  "arguments": {
    "name": "bracket",
    "format": "step"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "path": "/path/to/outputs/bracket/bracket.step"
}
```

---

### `measure_model`

Return precise measurements for a model including bounding box, volume, surface area, and topology counts.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |

**Example usage:**

```json
{
  "name": "measure_model",
  "arguments": {
    "name": "bracket"
  }
}
```

**Example response:**

```json
{
  "name": "bracket",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume_mm3": 4251.327,
  "area_mm2": 2525.664,
  "faces": 8,
  "edges": 15
}
```

---

### `analyze_printability`

Check whether a model is suitable for FDM 3D printing on the active printer profile. Evaluates geometry validity, volume, solid count, face count, fit in the printer's build volume, and the **measured** minimum wall thickness (a ray is cast inward from each face to the opposite wall). Overhangs are a separate check: see `analyze_overhangs`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `min_wall_mm` | float | `0.8` | Walls measured thinner than this are reported as an issue |

**Example usage:**

```json
{
  "name": "analyze_printability",
  "arguments": {
    "name": "bracket",
    "min_wall_mm": 1.0
  }
}
```

**Example response:**

```json
{
  "verdict": "REVIEW NEEDED",
  "issues": [
    "Thin wall: 0.5mm near [0.0, -14.75, 0.0] (minimum 1.0mm)"
  ],
  "warnings": [],
  "checks": {
    "valid_geometry": true,
    "volume_mm3": 2204.0,
    "solid_count": 1,
    "dimensions_mm": [40.0, 30.0, 20.0],
    "fits_build_volume": true,
    "face_count": 11,
    "min_wall_mm": 0.5,
    "min_wall_at": [0.0, -14.75, 0.0],
    "wall_check_complete": true
  },
  "printer": "Bambu Lab X1C (256x256x256mm)"
}
```

**Tips:**
- `verdict` is `"PRINTABLE"` when `issues` is empty, otherwise `"REVIEW NEEDED"`.
- `warnings` do not change the verdict; they are things to double-check. The main one is a model made of several separate solids: expected for a packed plate, but on a single part it means a feature is floating and not attached.
- The build-volume check uses the active printer profile. Change it with `set_printer`, or set the `THREEDP_PRINTER` environment variable (default `bambu_x1c`).
- If the part only fits when turned, the issue says "fits if rotated"; if it fits in no axis-aligned orientation, split it with `split_model`.
- The wall check is a sampled estimate. `wall_check_complete` is `false` when the model has more faces than the ray budget, in which case some faces were not measured.

---

### `list_models`

List all models currently loaded in the server session, with bounding box and volume for each.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| *(none)* | | | |

**Example usage:**

```json
{
  "name": "list_models",
  "arguments": {}
}
```

**Example response:**

```json
{
  "models": [
    { "name": "bracket", "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] }, "volume": 4251.327 },
    { "name": "knob", "bbox": { "min": [-12.5, -12.5, 0.0], "max": [12.5, 12.5, 12.0], "size": [25.0, 25.0, 12.0] }, "volume": 3100.0 }
  ]
}
```

---

### `get_model_code`

Retrieve the build123d source code that was used to create a model.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |

**Example usage:**

```json
{
  "name": "get_model_code",
  "arguments": {
    "name": "bracket"
  }
}
```

**Example response:**

```json
{
  "name": "bracket",
  "code": "with BuildPart() as p:\n    Box(40, 20, 5)\n    with Locations((0, 0, 2.5)):\n        Cylinder(4, 10)\nresult = p.part"
}
```

---

### `delete_model`

Remove a model from the session to free memory, optionally deleting its exported files.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of the model to remove |
| `delete_files` | bool | `False` | Also delete the model's files under `outputs/<name>/` |

**Example usage:**

```json
{
  "name": "delete_model",
  "arguments": {
    "name": "bracket_draft",
    "delete_files": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "deleted": "bracket_draft",
  "files_deleted": true,
  "remaining": ["bracket"]
}
```

**Tips:**
- Tools that derive a new model (`transform_model`, `fillet_model`, ...) keep the source, so long sessions accumulate intermediates. Delete the ones you no longer need.

---

### `set_printer`

Show or change the printer profile that `analyze_printability` checks build-volume fit against. Call it with no arguments to see the active profile and the presets.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `profile` | string | `""` | Preset name: `bambu_x1c`, `bambu_p1s`, `bambu_a1`, `bambu_a1_mini`, `prusa_mk4`, `prusa_mini`, `ender3`, `voron_2.4_350` |
| `build_volume` | list | `""` | `[x, y, z]` in mm for a custom printer; overrides the preset's volume |

**Example usage:**

```json
{
  "name": "set_printer",
  "arguments": {
    "profile": "prusa_mk4"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "active": { "label": "Prusa MK4", "build_volume": [250, 210, 220] },
  "available_profiles": {
    "bambu_x1c": { "label": "Bambu Lab X1C", "build_volume": [256, 256, 256] },
    "bambu_a1_mini": { "label": "Bambu Lab A1 mini", "build_volume": [180, 180, 180] },
    "prusa_mk4": { "label": "Prusa MK4", "build_volume": [250, 210, 220] }
  }
}
```

(`available_profiles` lists every preset; it is shortened here.)

**Tips:**
- The setting lasts for the server session. To change the default permanently, set the `THREEDP_PRINTER` environment variable to a preset name (default `bambu_x1c`).
- For a printer without a preset, pass only `build_volume`, e.g. `[300, 300, 400]`.

---

## Transform & Combine

### `transform_model`

Apply spatial transformations to a model. The `operations` parameter is a single operation dict or a list of operation dicts applied in order.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new transformed model |
| `source_name` | string | *required* | Name of the existing model to transform |
| `operations` | object or list | *required* | Transformation operations (see below) |

**Operation keys:**

| Key | Value | Description |
|-----|-------|-------------|
| `"scale"` | `float` or `[x, y, z]` | Uniform or per-axis scale factor, about the origin |
| `"rotate"` | `[rx, ry, rz]` | Rotation in degrees around the X, Y, Z axes through the origin |
| `"mirror"` | `"XY"`, `"XZ"`, or `"YZ"` | Mirror across a plane |
| `"translate"` | `[x, y, z]` | Translation in mm |
| `"place_on_bed"` | `true` | Centre the model on X/Y and rest its lowest point on Z=0 |

**Example usage (multiple operations):**

```json
{
  "name": "transform_model",
  "arguments": {
    "name": "bracket_rotated",
    "source_name": "bracket",
    "operations": [{"rotate": [0, 0, 45]}, {"translate": [10, 0, 0]}]
  }
}
```

**Example usage (uniform scale):**

```json
{
  "name": "transform_model",
  "arguments": {
    "name": "bracket_small",
    "source_name": "bracket",
    "operations": {"scale": 0.5}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket_rotated",
  "source": "bracket",
  "bbox": { "min": [-11.213, -21.213, -2.5], "max": [31.213, 21.213, 7.5], "size": [42.426, 42.426, 10.0] },
  "volume": 4251.327
}
```

**Tips:**
- Operations are applied sequentially when given as a list. Order matters: rotating then translating differs from translating then rotating.
- Non-uniform scale uses an `[x, y, z]` array, e.g., `[1.0, 1.0, 2.0]` to double the height.
- Each operation is a dict keyed by the operation name, e.g. `{"scale": 2.0}`. Any other key (such as `{"type": "scale", "value": 2.0}`) is rejected with an error rather than silently ignored, as is an empty list.
- Scaling and rotating happen about the origin, so a model that sits away from the origin moves as well. Finish with `{"place_on_bed": true}` to bring it back.
- To apply a rotation from `suggest_orientation`, pass `[{"rotate": <rotation>}, {"place_on_bed": true}]`.

---

### `combine_models`

Perform a Boolean operation between two models.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the resulting model |
| `model_a` | string | *required* | Name of the first model |
| `model_b` | string | *required* | Name of the second model |
| `operation` | string | `"union"` | Boolean operation: `"union"`, `"subtract"`, or `"intersect"` |

**Example usage:**

```json
{
  "name": "combine_models",
  "arguments": {
    "name": "bracket_with_hole",
    "model_a": "bracket",
    "model_b": "cylinder_cutout",
    "operation": "subtract"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket_with_hole",
  "operation": "subtract",
  "model_a": "bracket",
  "model_b": "cylinder_cutout",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume": 4100.2
}
```

**Tips:**
- `"subtract"` removes `model_b` from `model_a`.
- Position models with `transform_model` before combining so they overlap correctly.

---

### `import_model`

Import an external 3D model file into the server session. Supports STL, 3MF, STEP and BREP. Closed meshes (STL/3MF) are imported as solids, so volume, print estimates and boolean operations work on them.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name to assign to the imported model |
| `file_path` | string | *required* | Absolute path to the file (`.stl`, `.3mf`, `.step`, `.stp`, or `.brep`) |

**Example usage:**

```json
{
  "name": "import_model",
  "arguments": {
    "name": "housing",
    "file_path": "/Users/bryan/models/housing.step"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing",
  "file": "/Users/bryan/models/housing.step",
  "bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 35.0] },
  "volume": 52400.0
}
```

**Tips:**
- A path that does not exist returns `{"success": false, "error": "File not found: <path>"}`.

---

## Modification

### `shell_model`

Hollow out a solid model, optionally removing faces to create openings.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new shelled model |
| `source_name` | string | *required* | Name of the existing model to shell |
| `thickness` | float | `2.0` | Wall thickness in mm |
| `open_faces` | list | `"[]"` | Sides to leave open: `"top"`/`"bottom"` (+Z/-Z), `"front"`/`"back"` (-Y/+Y), `"right"`/`"left"` (+X/-X) |

**Example usage:**

```json
{
  "name": "shell_model",
  "arguments": {
    "name": "box_shell",
    "source_name": "box",
    "thickness": 1.5,
    "open_faces": ["top"]
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "box_shell",
  "source": "box",
  "thickness_mm": 1.5,
  "open_faces": ["top"],
  "bbox": { "min": [-25.0, -15.0, -10.0], "max": [25.0, 15.0, 10.0], "size": [50.0, 30.0, 20.0] },
  "volume": 5019.0
}
```

**Tips:**
- Shelling with no open faces creates a fully enclosed hollow object (useful for lightweight parts).
- Opening the top face is common for creating enclosures, trays, and cups.
- The wall is added inward, so the outer dimensions do not change.
- A `thickness` of 0 or less, or one so large that no cavity would remain (twice the thickness reaches the model's smallest dimension), returns an error that says so.

---

### `split_model`

Split a model along a plane into two halves.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name for the split result(s) |
| `source_name` | string | *required* | Name of the existing model to split |
| `plane` | string or object | `"XY"` | `"XY"`, `"XZ"` or `"YZ"` to cut through the origin, or `{"axis": "Z", "offset": 10.5}` to cut perpendicular to an axis at that coordinate |
| `keep` | string | `"both"` | Which half to keep: `"above"`, `"below"`, or `"both"` |

**Example usage (keep both halves with offset):**

```json
{
  "name": "split_model",
  "arguments": {
    "name": "housing_split",
    "source_name": "housing",
    "plane": {"axis": "Z", "offset": 15.0},
    "keep": "both"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "source": "housing",
  "plane": {"axis": "Z", "offset": 15.0},
  "keep": "both",
  "results": {
    "housing_split_above": {
      "bbox": { "min": [-40.0, -30.0, 15.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 20.0] },
      "volume": 22000.0
    },
    "housing_split_below": {
      "bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 15.0], "size": [80.0, 60.0, 15.0] },
      "volume": 30400.0
    }
  }
}
```

**Tips:**
- When `keep` is `"both"`, two models are created: `<name>_above` and `<name>_below`. With `"above"` or `"below"` the single result is stored as `<name>`.
- Use an offset plane to split at a specific Z height, e.g., to separate a lid from a base.
- The model can be anywhere; it does not need to be near the origin.
- The cut must pass through the model. If it misses (for example `"XY"` on a model that sits entirely above Z=0), the tool returns an error giving the range the model spans on that axis.

---

### `add_text`

Emboss (raised) or deboss (cut into) text on a face of a model. The text is centred on the outermost face of the chosen side and reads upright, left to right, when viewed from that side (Z up on the side faces, +Y up on top and bottom).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new model with text |
| `source_name` | string | *required* | Name of the existing model |
| `text` | string | *required* | Text string to apply |
| `face` | string | `"top"` | Side: `"top"`/`"bottom"` (+Z/-Z), `"front"`/`"back"` (-Y/+Y), `"right"`/`"left"` (+X/-X) |
| `font_size` | float | `10` | Font size in mm |
| `depth` | float | `1.0` | Depth/height of text in mm |
| `font` | string | `"Arial"` | Font family name |
| `emboss` | bool | `True` | `True` for raised text (emboss), `False` for cut text (deboss) |

**Example usage:**

```json
{
  "name": "add_text",
  "arguments": {
    "name": "labeled_box",
    "source_name": "box",
    "text": "V2.1",
    "face": "front",
    "font_size": 8,
    "depth": 0.5,
    "emboss": false
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "labeled_box",
  "source": "box",
  "text": "V2.1",
  "face": "front",
  "emboss": false,
  "depth_mm": 0.5,
  "bbox": { "min": [-25.0, -15.0, -10.0], "max": [25.0, 15.0, 10.0], "size": [50.0, 30.0, 20.0] },
  "volume": 29985.4
}
```

**Tips:**
- Debossed text (`emboss: false`) is more durable and easier to print than raised text.
- Check the result with `render_preview` using the view of the same name (text on `"front"` shows in the `"front"` view).
- Font availability depends on fonts installed on the host system; if the named font is missing, a system fallback font is used.

---

### `create_threaded_hole`

Add a threaded hole (tap drill or heat-set insert) to a model. `position` is the centre of the hole's opening on the model surface; the hole is drilled `depth` mm from there along `direction`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new model |
| `source_name` | string | *required* | Name of the existing model |
| `position` | list | *required* | Centre of the hole's opening, on the model surface, as `[x, y, z]` |
| `thread_spec` | string | `"M3"` | Metric thread size: `M2` through `M10` |
| `depth` | float | `10` | Hole depth in mm, measured from the opening |
| `insert` | bool | `False` | If `True`, uses heat-set insert drill diameter instead of tap drill |
| `direction` | string | `"-Z"` | Drilling direction from the opening: `"-Z"` (down), `"+Z"`, `"-X"`, `"+X"`, `"-Y"`, `"+Y"` |

**Thread specifications:**

| Spec | Tap Drill (mm) | Insert Drill (mm) |
|------|----------------|-------------------|
| M2 | 1.6 | 3.2 |
| M2.5 | 2.05 | 3.5 |
| M3 | 2.5 | 4.0 |
| M4 | 3.3 | 5.0 |
| M5 | 4.2 | 6.0 |
| M6 | 5.0 | 7.0 |
| M8 | 6.8 | 9.5 |
| M10 | 8.5 | 12.0 |

**Example usage:**

```json
{
  "name": "create_threaded_hole",
  "arguments": {
    "name": "bracket_m3",
    "source_name": "bracket",
    "position": [15, 0, 7.5],
    "thread_spec": "M3",
    "depth": 8,
    "insert": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket_m3",
  "source": "bracket",
  "thread_spec": "M3",
  "hole_type": "heat-set insert",
  "diameter_mm": 4.0,
  "depth_mm": 8,
  "position": [15, 0, 7.5],
  "direction": "-Z",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume": 4150.8
}
```

**Tips:**
- Use `insert: true` when you plan to press in brass heat-set inserts with a soldering iron. The larger diameter accommodates the insert's outer knurling.
- Position is in absolute model coordinates. Use `measure_model` first to find the surface: for a hole in the top face, `z` is the bbox `max` Z.
- For a hole in a side wall, put `position` on that wall and point `direction` into the part (e.g. `"-X"` from the +X face).
- The hole is a plain cylinder sized for tapping or for an insert; threads themselves are not modelled.

---

### `fillet_model`

Round the edges of a model.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new model |
| `source_name` | string | *required* | Name of the existing model |
| `radius` | float | `1.0` | Fillet radius in mm |
| `edges` | string | `"all"` | Which edges: `"all"`, `"top"`, `"bottom"`, `"vertical"`, or `"horizontal"` |

**Example usage:**

```json
{
  "name": "fillet_model",
  "arguments": {
    "name": "box_rounded",
    "source_name": "box",
    "radius": 2.0,
    "edges": "vertical"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "box_rounded",
  "source": "box",
  "operation": "fillet",
  "size_mm": 2.0,
  "edges": "vertical",
  "edge_count": 4,
  "bbox": { "min": [-25.0, -15.0, -10.0], "max": [25.0, 15.0, 10.0], "size": [50.0, 30.0, 20.0] },
  "volume": 29931.3
}
```

**Tips:**
- `"top"` and `"bottom"` select the edges at the highest and lowest Z; `"vertical"` selects edges parallel to Z.
- If the radius is too large for the smallest adjoining face the tool returns an error saying so. Try a smaller radius or a narrower edge selection.
- For finer control (specific edges), fillet inside `create_model` code instead.

---

### `chamfer_model`

Bevel the edges of a model.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new model |
| `source_name` | string | *required* | Name of the existing model |
| `distance` | float | `1.0` | Chamfer distance in mm |
| `edges` | string | `"all"` | Which edges: `"all"`, `"top"`, `"bottom"`, `"vertical"`, or `"horizontal"` |

**Example usage:**

```json
{
  "name": "chamfer_model",
  "arguments": {
    "name": "box_chamfered",
    "source_name": "box",
    "distance": 0.5,
    "edges": "bottom"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "box_chamfered",
  "source": "box",
  "operation": "chamfer",
  "size_mm": 0.5,
  "edges": "bottom",
  "edge_count": 4,
  "bbox": { "min": [-25.0, -15.0, -10.0], "max": [25.0, 15.0, 10.0], "size": [50.0, 30.0, 20.0] },
  "volume": 29980.2
}
```

**Tips:**
- A small bottom chamfer (0.3-0.5mm) counters "elephant's foot" on the first layer.
- A 45-degree chamfer prints without supports where a fillet on a downward-facing edge would not.

---

## Analysis & Export

### `estimate_print`

Estimate print material usage, weight, filament length, cost, and print time for a model. This is a rough estimate (0.4mm nozzle, 2 perimeters, no supports); slice the model for exact figures.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `infill_percent` | float | `15` | Infill percentage; must be 0-100 |
| `layer_height` | float | `0.2` | Layer height in mm; must be 0.04-1.0 |
| `material` | string | `"PLA"` | Material: `"PLA"`, `"PETG"`, `"ABS"`, `"ASA"`, `"TPU"`, `"Nylon"` (case-insensitive) |
| `cost_per_kg` | float | `20.0` | Filament price in USD per kg |

**Material densities:**

| Material | Density (g/cm3) |
|----------|-----------------|
| PLA | 1.24 |
| PETG | 1.27 |
| ABS | 1.04 |
| TPU | 1.21 |
| ASA | 1.07 |
| Nylon | 1.14 |

**Example usage:**

```json
{
  "name": "estimate_print",
  "arguments": {
    "name": "housing",
    "infill_percent": 20,
    "layer_height": 0.2,
    "material": "PETG"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing",
  "material": "PETG",
  "infill_percent": 20,
  "layer_height_mm": 0.2,
  "model_volume_mm3": 52400.0,
  "shell_volume_mm3": 12936.0,
  "infill_volume_mm3": 7892.8,
  "total_filament_volume_mm3": 20828.8,
  "weight_g": 26.5,
  "filament_length_m": 8.66,
  "estimated_cost_usd": 0.53,
  "estimated_time_min": 52.0,
  "density_g_cm3": 1.27
}
```

**Tips:**
- Cost uses `cost_per_kg` (default $20/kg).
- The shell is modelled as 2 perimeters of 0.42mm line width over the whole surface, with the interior at `infill_percent`. The result never exceeds the model's own volume.
- Time is derived from an average volumetric flow plus a per-layer overhead. Treat it as a ballpark; supports, speed profiles and travel are not modelled.

---

### `analyze_overhangs`

Identify faces that overhang beyond a given angle threshold, which may need support material when printing. The model is analysed as currently oriented (Z up). The overhang angle is measured from vertical: a vertical wall is 0 degrees and a flat ceiling is 90. Faces resting on the bed are not counted. Curved faces are sampled across their surface.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `max_angle` | float | `45` | Maximum overhang angle in degrees (from vertical) before flagging |

**Example usage:**

```json
{
  "name": "analyze_overhangs",
  "arguments": {
    "name": "bracket",
    "max_angle": 45
  }
}
```

**Example response:**

```json
{
  "total_faces": 14,
  "total_area": 3120.5,
  "overhang_face_count": 2,
  "overhang_area": 150.2,
  "overhang_pct": 4.8,
  "success": true,
  "name": "bracket",
  "max_angle": 45,
  "worst_overhangs": [
    { "index": 7, "area": 95.0, "angle_deg": 90.0 },
    { "index": 4, "area": 55.2, "angle_deg": 60.0 }
  ]
}
```

**Tips:**
- Most FDM printers handle up to 45 degrees without supports. Increase `max_angle` if you have good part cooling.
- Use `suggest_orientation` to find a rotation that minimizes overhangs.
- `worst_overhangs` lists up to 10 faces, steepest first. `index` is the face's position in the model's face list.
- Short flat spans (bridges) are reported as 90-degree overhangs even though they often print without support.

---

### `suggest_orientation`

Automatically evaluate print orientations and rank them. Tests the 6 axis-aligned orientations (each side of the bounding box on the bed) and scores each by overhang area, bed contact area, and build height. **Lower score is better.**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |

**Example usage:**

```json
{
  "name": "suggest_orientation",
  "arguments": {
    "name": "bracket"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket",
  "best": { "rotation": [180, 0, 0], "overhang_area": 0.0, "bed_contact_area": 1200.0, "height_mm": 25.0, "score": -2387.5 },
  "top_candidates": [
    { "rotation": [180, 0, 0], "overhang_area": 0.0, "bed_contact_area": 1200.0, "height_mm": 25.0, "score": -2387.5 },
    { "rotation": [90, 0, 0], "overhang_area": 0.0, "bed_contact_area": 600.0, "height_mm": 20.0, "score": -1190.0 },
    { "rotation": [0, 0, 0], "overhang_area": 800.0, "bed_contact_area": 400.0, "height_mm": 25.0, "score": 12.5 }
  ]
}
```

**Tips:**
- After choosing an orientation, apply it with `transform_model`: `[{"rotate": <rotation>}, {"place_on_bed": true}]`.
- `top_candidates` contains all 6 orientations, best first (shortened above). Score = overhang area - 2 x bed contact area + 0.5 x height.
- Only axis-aligned orientations are tested; a part that prints best tilted will not be found.
- Lower overhang area and greater bed contact generally mean better print quality and less wasted support material.

---

### `section_view`

Generate a 2D cross-section of a model at a given plane, exported as an SVG file.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the section view output |
| `source_name` | string | *required* | Name of the existing model to section |
| `plane` | string | `"XY"` | Section plane: `"XY"`, `"XZ"`, or `"YZ"` |
| `offset` | float | `0.0` | Offset from the origin along the plane normal, in mm |

**Example usage:**

```json
{
  "name": "section_view",
  "arguments": {
    "name": "housing_section",
    "source_name": "housing",
    "plane": "XZ",
    "offset": 15.0
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing_section",
  "source": "housing",
  "plane": "XZ",
  "offset": 15.0,
  "svg_path": "/path/to/outputs/housing_section/housing_section.svg",
  "area_mm2": 412.0,
  "bbox": { "min": [-40.0, 15.0, 0.0], "max": [40.0, 15.0, 35.0], "size": [80.0, 0.0, 35.0] }
}
```

**Tips:**
- Useful for inspecting internal features like wall thickness or cavity geometry. `area_mm2` is the cut material area.
- If the plane misses the model the tool returns an error instead of an empty SVG.
- The section is also stored as a (flat) model under `name`.
- Open the SVG in a browser or vector editor for precise measurement.

---

### `export_drawing`

Generate a multi-view technical drawing as an SVG. The views are laid out left to right in the order given, with hidden edges drawn dashed, and the whole row is scaled down if needed to fit the page width.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `views` | list | `["front","top","right"]` | Views: `"front"` (from -Y), `"back"` (from +Y), `"right"` (from +X), `"left"` (from -X), `"top"`, `"bottom"`, `"iso"`, `"iso_back"` |
| `page_size` | string | `"A4"` | `"A4"` or `"A3"` (landscape); sets the width the views are scaled to fit |

**Example usage:**

```json
{
  "name": "export_drawing",
  "arguments": {
    "name": "bracket",
    "views": ["front", "top", "right", "iso"],
    "page_size": "A4"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket",
  "views": ["front", "top", "right", "iso"],
  "page_size": "A4",
  "scale": 1.0,
  "svg_path": "/path/to/outputs/bracket/bracket_drawing.svg"
}
```


**Tips:**
- `scale` is 1.0 (true size, 1 SVG mm = 1 model mm) unless the views are too wide for the page.
- The drawing has no dimensions or title block; use `measure_model` for dimensions.
---

### `render_preview`

Render a shaded PNG preview of a model so its shape can be checked visually. The result contains two parts: a JSON text block and the image itself, so an MCP client that supports images shows the picture directly.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `views` | list | `["iso"]` | Views, rendered side by side in the order given: `"iso"` (from front-right-top), `"iso_back"` (from back-left-top), `"front"` (from -Y), `"back"` (from +Y), `"left"` (from -X), `"right"` (from +X), `"top"`, `"bottom"` |
| `size_px` | int | `600` | Width and height of each view in pixels (100-2000) |

**Example usage:**

```json
{
  "name": "render_preview",
  "arguments": {
    "name": "bracket",
    "views": ["iso", "iso_back", "top"],
    "size_px": 500
  }
}
```

**Example response (text part; the PNG follows as an image):**

```json
{
  "success": true,
  "name": "bracket",
  "views": ["iso", "iso_back", "top"],
  "png_path": "/path/to/outputs/bracket/bracket_preview.png",
  "size_mm": [60.0, 40.0, 40.0],
  "triangles": 1260
}
```

**Tips:**
- Look at the preview before declaring a model done: it catches wrong-side features, missing holes and floating parts that the numbers alone do not.
- Use `iso` and `iso_back` together to see both sides of a part.
- Edges and silhouettes are outlined, so raised or recessed details (text, QR codes) are visible even when they face the same way as the surface around them.
- To preview an assembly, `combine_models` (union) the parts first.

---

### `split_model_by_color`

Split a model into separate STL files for multi-material/multi-color printing (e.g., Bambu Studio AMS). Assignments are applied in order. Each directional assignment takes a slab of the model `depth` mm thick at that side of the bounding box (e.g. `"top"` = the top 0.8mm); `"rest"` takes whatever is left. The parts fit together exactly and are also stored as models named `<name>_filament<N>`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name for the output files |
| `source_name` | string | *required* | Name of the existing model |
| `assignments` | list | *required* | List of face-color-filament assignments (see below) |

**Assignment format:**

Each entry in the list is an object with:

| Key | Type | Description |
|-----|------|-------------|
| `faces` | string | Side to take the slab from: `"top"`/`"bottom"` (+Z/-Z), `"front"`/`"back"` (-Y/+Y), `"right"`/`"left"` (+X/-X), or `"rest"` for all remaining material |
| `depth` | float | Slab thickness in mm (default `0.8`); ignored for `"rest"` |
| `color` | string | Hex color code (for reference/preview) |
| `filament` | int | Filament/extruder index (0-based) |

**Example usage:**

```json
{
  "name": "split_model_by_color",
  "arguments": {
    "name": "label_box",
    "source_name": "labeled_box",
    "assignments": [
      {"faces": "top", "color": "#FF0000", "filament": 1, "depth": 1.0},
      {"faces": "rest", "color": "#FFFFFF", "filament": 0}
    ]
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "label_box",
  "source": "labeled_box",
  "outputs": [
    {
      "faces": "top",
      "color": "#FF0000",
      "filament": 1,
      "model": "label_box_filament1",
      "volume": 1200.0,
      "stl_path": "/path/to/outputs/label_box/label_box_filament1.stl"
    },
    {
      "faces": "rest",
      "color": "#FFFFFF",
      "filament": 0,
      "model": "label_box_filament0",
      "volume": 22800.0,
      "stl_path": "/path/to/outputs/label_box/label_box_filament0.stl"
    }
  ],
  "note": "Import all STLs into Bambu Studio together (as one object with multiple parts) and assign a filament per part."
}
```

**Tips:**
- Import the STL files into Bambu Studio together, as one object with multiple parts (or PrusaSlicer with MMU), and assign each part to its filament slot.
- `"rest"` must be the last assignment. An assignment that selects no material is an error.
- Give each assignment a different `filament` number; the number is part of the file and model name.
- `"front"` is the -Y side and `"back"` the +Y side, matching `add_text`, `shell_model` and the preview views.
- For embossed text in a second color, set `depth` to the text height so the slab contains just the raised text.

---

## Utility

### `shrinkage_compensation`

Scale a model to compensate for material shrinkage after printing. Applies a uniform scale of `1 / (1 - shrinkage_rate)`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the compensated model |
| `source_name` | string | *required* | Name of the existing model |
| `material` | string | `"PLA"` | Material type (determines shrinkage rate); case-insensitive |

**Shrinkage rates by material:**

| Material | Shrinkage |
|----------|-----------|
| PLA | 0.3% |
| PETG | 0.4% |
| ABS | 0.7% |
| ASA | 0.5% |
| TPU | 0.5% |
| Nylon | 1.5% |

**Example usage:**

```json
{
  "name": "shrinkage_compensation",
  "arguments": {
    "name": "housing_comp",
    "source_name": "housing",
    "material": "ABS"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing_comp",
  "source": "housing",
  "material": "ABS",
  "shrinkage_pct": 0.7,
  "scale_factor": 1.00705,
  "original_bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 35.0] },
  "compensated_bbox": { "min": [-40.282, -30.211, 0.0], "max": [40.282, 30.211, 35.247], "size": [80.564, 60.423, 35.247] }
}
```

**Tips:**
- Most important for parts that must mate tightly with other components (press-fits, snap-fits, enclosures).
- Nylon has the highest shrinkage at 1.5% and benefits the most from compensation.

---

### `pack_models`

Arrange multiple models on the XY build plane with padding between them, aligning all bases to Z=0. Useful for preparing a multi-part print plate.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the packed arrangement |
| `model_names` | list | *required* | Names of the models to pack. Orient each part first |
| `padding` | float | `5.0` | Minimum gap between models in mm |

**Example usage:**

```json
{
  "name": "pack_models",
  "arguments": {
    "name": "print_plate",
    "model_names": ["bracket", "knob", "spacer"],
    "padding": 8.0
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "print_plate",
  "packed_count": 3,
  "positions": [
    { "model": "bracket", "center": [20.0, 10.0] },
    { "model": "knob", "center": [60.5, 12.5] },
    { "model": "spacer", "center": [20.0, 38.0] }
  ],
  "bbox": { "min": [0.0, 0.0, 0.0], "max": [73.0, 48.0, 12.0], "size": [73.0, 48.0, 12.0] }
}
```

---

### `convert_format`

Convert a 3D file between formats without storing it as a model in the server. Pure file-to-file conversion.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `input_path` | string | *required* | Absolute path to the input file |
| `output_path` | string | *required* | Absolute path for the output file |

**Supported formats (input and output):** `.stl`, `.3mf`, `.step` / `.stp`, `.brep`

**Example usage:**

```json
{
  "name": "convert_format",
  "arguments": {
    "input_path": "/Users/bryan/models/part.step",
    "output_path": "/Users/bryan/models/part.3mf"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "input": "/Users/bryan/models/part.step",
  "output": "/Users/bryan/models/part.3mf",
  "input_format": ".step",
  "output_format": ".3mf"
}
```

---

## Parametric Components

### `create_enclosure`

Generate a parametric two-part enclosure (body + lid) with optional features. Creates two models: `<name>_body` and `<name>_lid`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name (produces `<name>_body` and `<name>_lid`) |
| `inner_width` | float | *required* | Interior width in mm |
| `inner_depth` | float | *required* | Interior depth in mm |
| `inner_height` | float | *required* | Interior height in mm |
| `wall` | float | `2.0` | Wall thickness in mm |
| `lid_type` | string | `"snap"` | `"snap"` (friction-fit lid with an alignment ridge) or `"screw"` (flat lid with four M2.5 clearance holes; screw posts are added automatically). Any other value is an error |
| `features` | list | `"[]"` | Features: `"vent_slots"` (back wall, +Y), `"cable_hole"` (6mm, front wall, -Y), `"screw_posts"` (four corner posts reaching the lid, drilled for self-tapping M2.5 screws). An unknown feature is an error |

**Example usage:**

```json
{
  "name": "create_enclosure",
  "arguments": {
    "name": "sensor_box",
    "inner_width": 60,
    "inner_depth": 40,
    "inner_height": 25,
    "wall": 2.5,
    "lid_type": "screw",
    "features": ["vent_slots", "cable_hole"]
  }
}
```

**Example response:**

```json
{
  "success": true,
  "body": {
    "name": "sensor_box_body",
    "bbox": { "min": [-32.5, -22.5, 0.0], "max": [32.5, 22.5, 29.5], "size": [65.0, 45.0, 29.5] },
    "volume": 15190.4
  },
  "lid": {
    "name": "sensor_box_lid",
    "bbox": { "min": [-32.5, -22.5, 0.0], "max": [32.5, 22.5, 2.5], "size": [65.0, 45.0, 2.5] },
    "volume": 7241.8
  },
  "inner_dimensions": [60, 40, 25],
  "outer_dimensions": [65.0, 45.0, 27.5],
  "wall_thickness": 2.5,
  "lid_type": "screw",
  "features": ["vent_slots", "cable_hole", "screw_posts"]
}
```

**Tips:**
- The body sits on Z=0, centred on X/Y, open at the top with a 2mm alignment lip (so its bbox is 2mm taller than `outer_dimensions`). The lid is modelled exterior face down, which is how it prints; flip it over to close the box.
- The `"snap"` lid has a ridge that sits inside the body's lip with 0.2mm clearance. It is a friction fit; nothing latches.
- The `"screw"` lid has four M2.5 clearance holes (2.9mm). `"screw_posts"` are added automatically with it, as the example response shows. The posts are 6mm in diameter, reach the underside of the lid, and have 2.05mm pilot holes so a self-tapping M2.5 screw cuts its own thread.
- The posts occupy the interior corners (about 7mm each way); allow for that when sizing the interior around a board.
- Vent slots are cut through the back (+Y) wall and the 6mm cable hole through the front (-Y) wall.

---

### `create_gear`

Generate an involute spur gear using the bd_warehouse library. The `bd_warehouse` package is required; without it the tool returns an error (there is no fallback geometry).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the gear model |
| `module` | float | `1.0` | Gear module (tooth size parameter) in mm |
| `teeth` | int | `20` | Number of teeth |
| `pressure_angle` | float | `20` | Pressure angle in degrees |
| `thickness` | float | `5.0` | Gear thickness (face width) in mm |
| `bore` | float | `0` | Center bore diameter in mm (0 = no bore) |

**Example usage:**

```json
{
  "name": "create_gear",
  "arguments": {
    "name": "drive_gear",
    "module": 1.5,
    "teeth": 24,
    "pressure_angle": 20,
    "thickness": 8.0,
    "bore": 5.0
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "drive_gear",
  "module": 1.5,
  "teeth": 24,
  "pressure_angle": 20,
  "pitch_diameter": 36.0,
  "outer_diameter": 39.0,
  "thickness": 8.0,
  "bore": 5.0,
  "bbox": { "min": [-19.5, -19.5, -4.0], "max": [19.5, 19.5, 4.0], "size": [39.0, 39.0, 8.0] },
  "volume": 7650.3
}
```

**Tips:**
- Two meshing gears must share the same module and pressure angle.
- Pitch diameter = module x teeth. Use this to calculate center-to-center distance between mating gears.
- The gear is centred on the origin with its axis along Z, so it spans Z = +/- thickness/2. Use `transform_model` with `{"place_on_bed": true}` before exporting.

---

### `create_snap_fit`

Generate a cantilever snap-fit clip for joining two parts. The beam stands along +Z on a small base tab, with the hook facing +X at the tip.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the snap-fit model |
| `snap_type` | string | `"cantilever"` | Snap-fit type (currently `"cantilever"`) |
| `params` | object | `"{}"` | Dimensional parameters |

**Parameters (in `params`):**

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `beam_length` | float | `10` | Length of the cantilever beam in mm |
| `beam_width` | float | `5` | Width of the beam in mm |
| `beam_thickness` | float | `1.5` | Thickness of the beam in mm |
| `hook_depth` | float | `1.0` | Depth of the hook overhang in mm |
| `hook_length` | float | `2.0` | Length of the hook in mm |

**Example usage:**

```json
{
  "name": "create_snap_fit",
  "arguments": {
    "name": "clip",
    "snap_type": "cantilever",
    "params": {"beam_length": 12, "beam_width": 6, "beam_thickness": 1.5, "hook_depth": 1.2}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "clip",
  "type": "cantilever",
  "params": { "beam_length": 12, "beam_width": 6, "beam_thickness": 1.5, "hook_depth": 1.2 },
  "bbox": { "min": [-0.6, -3.0, -1.5], "max": [2.7, 3.0, 12.0], "size": [3.3, 6.0, 13.5] },
  "volume": 146.7
}
```

**Tips:**
- Use `combine_models` to attach the snap-fit to your enclosure body.
- Print the beam along its length (not bridging) for maximum strength.
- There is no clearance parameter: the clip is a single part. Leave clearance in the slot or ledge you design for it to catch on.

---

### `create_hinge`

Generate a pin hinge. Creates three models: `<name>_leaf_a`, `<name>_leaf_b` and `<name>_pin`. The leaves are modelled in their assembled, laid-flat position with `clearance` between all moving surfaces, so they never overlap.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name (produces `<name>_leaf_a`, `<name>_leaf_b` and `<name>_pin`) |
| `hinge_type` | string | `"pin"` | Hinge type (currently `"pin"`) |
| `params` | object | `"{}"` | Dimensional parameters |

**Parameters (in `params`):**

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `width` | float | `30` | Hinge width in mm |
| `leaf_length` | float | `20` | Length of each leaf in mm |
| `leaf_thickness` | float | `2` | Thickness of each leaf in mm |
| `pin_diameter` | float | `3` | Pin diameter in mm |
| `clearance` | float | `0.3` | Gap between neighbouring knuckles, between each leaf and the other leaf's knuckles, and around the pin, in mm |
| `barrel_count` | int | `3` | Knuckles on leaf B; leaf A gets one more (`2 x barrel_count + 1` knuckles in total) |

**Example usage:**

```json
{
  "name": "create_hinge",
  "arguments": {
    "name": "lid_hinge",
    "hinge_type": "pin",
    "params": {"width": 40, "leaf_length": 25, "pin_diameter": 3, "clearance": 0.3, "barrel_count": 5}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "leaf_a": {
    "name": "lid_hinge_leaf_a",
    "bbox": { "min": [-20.0, -28.8, 0.0], "max": [20.0, 3.5, 7.0], "size": [40.0, 32.3, 7.0] },
    "volume": 2905.1
  },
  "leaf_b": {
    "name": "lid_hinge_leaf_b",
    "bbox": { "min": [-16.214, -3.5, 0.0], "max": [16.214, 28.8, 7.0], "size": [32.427, 32.3, 7.0] },
    "volume": 2737.6
  },
  "pin": {
    "name": "lid_hinge_pin",
    "bbox": { "min": [-20.0, -1.5, 2.0], "max": [20.0, 1.5, 5.0], "size": [40.0, 3.0, 3.0] },
    "volume": 282.743
  },
  "params": { "width": 40, "leaf_length": 25, "pin_diameter": 3, "barrel_count": 5, "clearance": 0.3 }
}
```

**Tips:**
- A clearance of 0.3mm works well for most FDM printers. Increase to 0.4mm for lower-resolution printers.
- Print the two leaves as separate parts and join them with the pin. Print `<name>_pin` (lying flat), or use a length of 3mm filament or a metal rod instead.
- The pin is modelled at exactly `pin_diameter`; the hole is `pin_diameter + clearance`.
- To preview the assembly, union the parts with `combine_models` and call `render_preview`.

---

### `create_dovetail`

Generate a dovetail joint (male or female half) for interlocking two parts.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the dovetail model |
| `dovetail_type` | string | `"male"` | `"male"` (trapezoidal protrusion) or `"female"` (cavity in a block). Any other value is an error |
| `width` | float | `20` | Width of the dovetail in mm |
| `height` | float | `10` | Height of the dovetail in mm |
| `depth` | float | `15` | Depth (slide length) in mm |
| `angle` | float | `10` | Dovetail angle in degrees |
| `clearance` | float | `0.2` | Clearance added to the female part in mm |

**Example usage:**

```json
{
  "name": "create_dovetail",
  "arguments": {
    "name": "rail_male",
    "dovetail_type": "male",
    "width": 25,
    "height": 8,
    "depth": 30,
    "angle": 12
  }
}
```

```json
{
  "name": "create_dovetail",
  "arguments": {
    "name": "rail_female",
    "dovetail_type": "female",
    "width": 25,
    "height": 8,
    "depth": 30,
    "angle": 12,
    "clearance": 0.25
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "rail_male",
  "type": "male",
  "width": 25,
  "height": 8,
  "depth": 30,
  "angle": 12,
  "clearance": 0.2,
  "bbox": { "min": [-14.2, 0.0, 0.0], "max": [14.2, 8.0, 30.0], "size": [28.4, 8.0, 30.0] },
  "volume": 6408.1
}
```

**Tips:**
- Always create the male and female parts with the same `width`, `height`, `depth`, and `angle` so they mate correctly.
- The profile is drawn in XY (narrow `width` at Y=0, widening with height) and extruded `depth` mm along Z. The returned `height` is the height you requested for both types; the female slot itself is cut `clearance` deeper and wider.
- The `clearance` on the female part ensures a sliding fit. Increase for looser tolerance.
- Use `combine_models` (subtract) to cut a dovetail slot into an existing part.

---

### `generate_label`

Create a flat label plate with embossed text, optionally including a QR code. Automatically exports an STL. Without a QR code the text is centred on the plate; with one, the QR code sits at the right and the text is centred in the space to its left. If the text would not fit within the plate (2mm margins), the font size is reduced until it does.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the label model |
| `text` | string | *required* | Text to emboss on the label |
| `size` | list | `[60, 20, 2]` | Label dimensions as `[width, height, thickness]` in mm |
| `font_size` | float | `8` | Font size for the text in mm; reduced automatically if the text would not fit |
| `qr_data` | string | `""` | Data to encode as a QR code (empty string = no QR code) |

**Example usage:**

```json
{
  "name": "generate_label",
  "arguments": {
    "name": "asset_tag",
    "text": "SN-00421",
    "size": [70, 25, 2],
    "font_size": 10,
    "qr_data": "https://inventory.example.com/asset/421"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "asset_tag",
  "text": "SN-00421",
  "size_mm": [70, 25, 2],
  "font_size_used": 6.35,
  "warnings": [
    "Text did not fit at 10mm; font size reduced to 6.35mm. Use a larger `size` to keep the requested font size."
  ],
  "has_qr": true,
  "stl_path": "/path/to/outputs/asset_tag/asset_tag.stl",
  "bbox": { "min": [-35.0, -12.5, 0.0], "max": [35.0, 12.5, 2.6], "size": [70.0, 25.0, 2.6] },
  "volume": 3642.9
}
```

**Tips:**
- Text is embossed 0.6mm above the base plate surface.
- The QR code is `min(0.8 x height, 0.3 x width)` square at the right of the label. `font_size_used` reports the size actually used; when it is lower than requested, `warnings` says so (and also warns if the text ends up under 3mm tall, which prints poorly). `warnings` is empty when the text fits.
- QR code generation requires the `qrcode` Python package (`pip install qrcode`); if it is missing the tool returns an error rather than silently omitting the code.
- Check the result with `render_preview` using the `"top"` view.
- Print with a color change at the text layer height for high-contrast labels, or use the multi-material workflow via `split_model_by_color`.

---

## Mechanical Parts

Standard hardware generated with the `bd_warehouse` library. Every tool in this section stores the model and exports STL and STEP, like `create_model`.

### `create_thread`

Create real 3D thread geometry: ISO metric, ACME, metric trapezoidal, or plastic bottle threads.

By default the result is the thread ridge alone (a set of loose helix segments) meant to be fused onto your own part. With `solid_body` it is a printable piece: a threaded rod for an external thread, or a threaded sleeve with a 3mm wall for an internal one.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `thread_type` | string | `"iso"` | `"iso"`, `"acme"`, `"metric_trapezoidal"`, or `"plastic_bottle"` |
| `major_diameter` | float | `10.0` | Major diameter in mm (`iso` only) |
| `pitch` | float | `1.5` | Thread pitch in mm (`iso` only) |
| `length` | float | `20.0` | Thread length in mm (not used for `plastic_bottle`) |
| `external` | bool | `true` | `true` = male/bolt thread, `false` = female/nut thread |
| `hand` | string | `"right"` | `"right"` or `"left"` |
| `end_finishes` | list | `["fade", "square"]` | Finish at the start and end: `"raw"`, `"square"`, `"fade"`, `"chamfer"` |
| `size` | string | `""` | Required for `acme` (`"3/8"`), `metric_trapezoidal` (`"10x2"`) and `plastic_bottle` (`"L38SP400"`) |
| `manufacturing_compensation` | float | `0.0` | FDM compensation in mm (`plastic_bottle` only; try `0.2`) |
| `solid_body` | bool | `false` | Add the rod (external) or 3mm-wall sleeve (internal) the thread sits on |

**Example usage:**

```json
{
  "name": "create_thread",
  "arguments": {
    "name": "m10_rod",
    "thread_type": "iso",
    "major_diameter": 10,
    "pitch": 1.5,
    "length": 20,
    "external": true,
    "solid_body": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "m10_rod",
  "thread_type": "iso",
  "external": true,
  "hand": "right",
  "solid_body": true,
  "root_diameter_mm": 8.376,
  "apex_diameter_mm": 10.0,
  "bbox": { "min": [-5.0, -5.0, 0.0], "max": [5.0, 5.0, 21.313], "size": [10.0, 10.0, 21.313] },
  "volume": 1376.404,
  "outputs": {
    "stl": "/path/to/outputs/m10_rod/m10_rod.stl",
    "step": "/path/to/outputs/m10_rod/m10_rod.step"
  }
}
```

**Tips:**
- `root_diameter_mm` and `apex_diameter_mm` let you model a matching rod or bore. For an internal thread, cut a bore of the root diameter and union the sleeve or ridge into it with `combine_models`.
- The thread starts at Z=0 and runs up +Z, which is also the right print orientation.
- M8 and larger print well at 0.2mm layers. Below M6, use `create_threaded_hole` with a real screw or heat-set insert.
- For a printed nut on a printed bolt, make the internal thread's `major_diameter` 0.3-0.4mm larger than the external one.

---

### `create_fastener`

Create a screw, nut, washer, or heat-set insert with accurate geometry, to print or to design pockets and clearances around.

If the size or standard is not made for that class, the error lists the ones that are.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `fastener_class` | string | `"socket_head_cap_screw"` | Screws: `socket_head_cap_screw`, `hex_head_screw`, `button_head_screw`, `counter_sunk_screw`, `pan_head_screw`, `set_screw`, `low_profile_screw`. Nuts: `hex_nut`, `hex_nut_with_flange`, `square_nut`, `domed_cap_nut`. Washers: `plain_washer`, `chamfered_washer`. Inserts: `heat_set_nut` |
| `size` | string | `"M3-0.5"` | Diameter-pitch, e.g. `"M5-0.8"`, `"M8-1.25"`. Washers ignore the pitch; heat-set inserts take the first variant of that thread unless one is given in full |
| `length` | float | `10.0` | Screw length in mm (screws only) |
| `fastener_type` | string | `""` | Standard to follow; empty selects the usual metric one for the class (e.g. `iso4762`, `iso4032`, `iso7089`) |
| `simple` | bool | `true` | Omit the thread detail (fast; right for fit checks) |
| `hand` | string | `"right"` | `"right"` or `"left"` |

**Example usage:**

```json
{
  "name": "create_fastener",
  "arguments": {
    "name": "m5_nut",
    "fastener_class": "hex_nut",
    "size": "M5-0.8"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "m5_nut",
  "fastener_class": "hex_nut",
  "size": "M5-0.8",
  "fastener_type": "iso4032",
  "bbox": { "min": [-4.618, -4.0, 0.0], "max": [4.618, 4.0, 4.7], "size": [9.236, 8.0, 4.7] },
  "volume": 167.699,
  "outputs": {
    "stl": "/path/to/outputs/m5_nut/m5_nut.stl",
    "step": "/path/to/outputs/m5_nut/m5_nut.step"
  }
}
```

**Tips:**
- The returned `size` is the one actually used, which can differ from the request for washers (`"M3"`) and inserts (`"M3-0.5-Standard"`).
- Flanged, square and domed nuts start at M4 or M5.
- To cut a pocket, position the fastener with `transform_model` and subtract it with `combine_models`. Scale it up slightly first (`{"scale": 1.05}`) or the pocket will be a press fit.
- Use `simple=false` only for a fastener you intend to print.

---

### `create_bearing`

Create a model of a standard bearing, for designing housings and checking fits. If the size is not made in that class, the error lists the ones that are.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `bearing_class` | string | `"deep_groove_ball"` | `deep_groove_ball`, `capped_deep_groove_ball`, `angular_contact_ball`, `cylindrical_roller`, `tapered_roller` |
| `size` | string | `"M8-22-7"` | Bore-OD-width in mm (`"M8-22-7"` is a 608 bearing) |
| `bearing_type` | string | `"SKT"` | Manufacturer specification |

**Example usage:**

```json
{
  "name": "create_bearing",
  "arguments": {
    "name": "bearing_608",
    "bearing_class": "deep_groove_ball",
    "size": "M8-22-7"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bearing_608",
  "bearing_class": "deep_groove_ball",
  "size": "M8-22-7",
  "bbox": { "min": [-11.0, -11.0, 0.0], "max": [11.0, 11.0, 7.0], "size": [22.0, 22.0, 7.0] },
  "volume": 1658.978,
  "outputs": {
    "stl": "/path/to/outputs/bearing_608/bearing_608.stl",
    "step": "/path/to/outputs/bearing_608/bearing_608.step"
  }
}
```

**Tips:**
- Bearings are reference models, not printable parts.
- For a housing, model the pocket at the outer diameter plus about 0.1mm for a press fit, with a shoulder that supports only the outer race.
- Roller and angular-contact bearings start at larger bores (M10 to M15).

---

### `create_sprocket`

Create a chain sprocket. The defaults are for ANSI #40 chain.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `num_teeth` | int | `18` | Number of teeth (at least 3) |
| `chain_pitch` | float | `12.7` | Chain pitch in mm |
| `roller_diameter` | float | `7.9375` | Chain roller diameter in mm |
| `thickness` | float | `2.1336` | Plate thickness in mm |
| `bore_diameter` | float | `0.0` | Centre bore in mm (0 = solid) |
| `num_mount_bolts` | int | `0` | Number of mounting holes |
| `mount_bolt_diameter` | float | `0.0` | Mounting hole diameter in mm |
| `bolt_circle_diameter` | float | `0.0` | Bolt circle diameter in mm |
| `clearance` | float | `0.0` | Extra clearance between chain and sprocket in mm |

**Example usage:**

```json
{
  "name": "create_sprocket",
  "arguments": {
    "name": "sprocket_40",
    "num_teeth": 18,
    "bore_diameter": 10,
    "clearance": 0.2
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "sprocket_40",
  "num_teeth": 18,
  "chain_pitch_mm": 12.7,
  "pitch_diameter_mm": 73.14,
  "bore_diameter_mm": 10,
  "bbox": { "min": [-38.334, -38.653, -1.067], "max": [38.334, 38.653, 1.067], "size": [76.667, 77.305, 2.134] },
  "volume": 8056.91,
  "outputs": {
    "stl": "/path/to/outputs/sprocket_40/sprocket_40.stl",
    "step": "/path/to/outputs/sprocket_40/sprocket_40.step"
  }
}
```

**Tips:**
- Common chains (pitch / roller in mm): #25 = 6.35 / 3.30, #35 = 9.525 / 5.08, #40 = 12.7 / 7.9375, #50 = 15.875 / 10.16.
- Print flat with at least four perimeters; `clearance=0.2` helps the chain seat on a printed sprocket.

---

### `create_flange`

Create an ASME B16.5 pipe flange.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `flange_class` | string | `"blind"` | `blind`, `slip_on`, `weld_neck`, `lapped`, `socket_weld` |
| `nps` | string | `"2"` | Nominal pipe size in inches: `"1/2"` to `"24"` |
| `flange_class_rating` | int | `150` | Pressure class: 150, 300, 400, 600, 900, 1500, 2500 |
| `face_type` | string | `"Raised"` | `Flat`, `Raised`, `Ring`, `Tongue`, `Groove`, `Male`, `Female` (ignored for lapped flanges) |

**Example usage:**

```json
{
  "name": "create_flange",
  "arguments": {
    "name": "flange_2in",
    "flange_class": "slip_on",
    "nps": "2",
    "flange_class_rating": 150
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "flange_2in",
  "flange_class": "slip_on",
  "nps": "2",
  "class_rating": 150,
  "face_type": "Raised",
  "bbox": { "min": [-75.0, -75.0, 0.0], "max": [75.0, 75.0, 26.0], "size": [150.0, 150.0, 26.0] },
  "volume": 258191.726,
  "outputs": {
    "stl": "/path/to/outputs/flange_2in/flange_2in.stl",
    "step": "/path/to/outputs/flange_2in/flange_2in.step"
  }
}
```

**Tips:**
- Flanges are large: check bed fit with `analyze_printability`.
- `face_type` is returned as `null` for lapped flanges, which have none.

---

### `create_pipe`

Create a plain pipe or tube section, centred on the origin with its axis along Z.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `outer_diameter` | float | `25.0` | Outer diameter in mm |
| `wall_thickness` | float | `2.0` | Wall thickness in mm |
| `length` | float | `100.0` | Length in mm |

**Example usage:**

```json
{
  "name": "create_pipe",
  "arguments": {
    "name": "tube",
    "outer_diameter": 25,
    "wall_thickness": 2,
    "length": 100
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "tube",
  "outer_diameter_mm": 25,
  "inner_diameter_mm": 21,
  "wall_thickness_mm": 2,
  "length_mm": 100,
  "bbox": { "min": [-12.5, -12.5, -50.0], "max": [12.5, 12.5, 50.0], "size": [25.0, 25.0, 100.0] },
  "volume": 14451.326,
  "outputs": {
    "stl": "/path/to/outputs/tube/tube.stl",
    "step": "/path/to/outputs/tube/tube.step"
  }
}
```

**Tips:**
- The pipe spans Z = -length/2 to +length/2. Use `transform_model` with `{"place_on_bed": true}` before printing.
- A wall thicker than the radius is rejected.

---

### `create_openbuilds_part`

Create OpenBuilds linear-motion parts as reference models for designing brackets, mounts and jigs.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `part_type` | string | `"v_slot_rail"` | `"v_slot_rail"`, `"c_beam_rail"`, or `"lead_screw"` (8mm metric) |
| `length` | float | `200.0` | Length in mm |
| `rail_size` | string | `"20x20"` | V-Slot profile: `"20x20"`, `"20x40"`, `"20x60"`, `"20x80"`, `"40x40"` (`v_slot_rail` only) |

**Example usage:**

```json
{
  "name": "create_openbuilds_part",
  "arguments": {
    "name": "rail",
    "part_type": "v_slot_rail",
    "rail_size": "20x40",
    "length": 200
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "rail",
  "part_type": "v_slot_rail",
  "length_mm": 200,
  "bbox": { "min": [-10.0, -20.0, 0.0], "max": [10.0, 20.0, 200.0], "size": [20.0, 40.0, 200.0] },
  "volume": 58548.687,
  "outputs": {
    "stl": "/path/to/outputs/rail/rail.stl",
    "step": "/path/to/outputs/rail/rail.step"
  }
}
```

**Tips:**
- These model bought parts; subtract them (scaled up slightly for clearance) from a printed bracket to get a matching slot.

---

## Community

### `search_models`

Search for publicly shared 3D models on Thingiverse.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | *required* | Search query string |
| `source` | string | `"thingiverse"` | Search source (currently only `"thingiverse"`) |
| `max_results` | int | `10` | Maximum number of results to return |

**Example usage:**

```json
{
  "name": "search_models",
  "arguments": {
    "query": "raspberry pi 4 case",
    "source": "thingiverse",
    "max_results": 5
  }
}
```

**Example response:**

```json
{
  "success": true,
  "query": "raspberry pi 4 case",
  "source": "thingiverse",
  "result_count": 2,
  "results": [
    {
      "title": "Raspberry Pi 4 Case with Fan Mount",
      "author": "maker42",
      "url": "https://www.thingiverse.com/thing:4150001",
      "thumbnail": "https://cdn.thingiverse.com/...",
      "like_count": 312,
      "download_count": 18500
    },
    {
      "title": "Modular RPi4 Enclosure",
      "author": "printlab",
      "url": "https://www.thingiverse.com/thing:4230042",
      "thumbnail": "https://cdn.thingiverse.com/...",
      "like_count": 189,
      "download_count": 9200
    }
  ]
}
```

**Tips:**
- Requires the `THINGIVERSE_API_KEY` environment variable to be set. Obtain an API key from the [Thingiverse developer portal](https://www.thingiverse.com/developers).
- Use specific search terms for better results (e.g., "M3 knurled thumb nut" rather than "nut").

---

## Publishing

### `publish_github_release`

Upload model files to GitHub Releases as release assets.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `repo` | string | Yes | — | GitHub repo in `owner/repo` format |
| `tag` | string | Yes | — | Release tag (e.g. `v1.0.0`) |
| `description` | string | No | `""` | Release description/notes |
| `formats` | list | No | `["stl", "step"]` | Formats to upload: `stl`, `step`, `3mf` |
| `draft` | bool | No | `false` | Create as draft release |

**Authentication:** Uses `gh` CLI (preferred) or `GITHUB_TOKEN` environment variable.

**Example:**
```
publish_github_release(
    name="bracket",
    repo="brs077/my-models",
    tag="bracket-v1.0",
    description="Wall-mount bracket, 3mm thick"
)
```

**Response:**
```json
{
  "success": true,
  "method": "gh_cli",
  "release_url": "https://github.com/brs077/my-models/releases/tag/bracket-v1.0",
  "tag": "bracket-v1.0",
  "repo": "brs077/my-models",
  "files_uploaded": ["bracket.stl", "bracket.step"]
}
```

---

### `publish_thingiverse`

Create a Thing on Thingiverse and upload the STL file.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Thing title on Thingiverse |
| `description` | string | No | `""` | Thing description (supports markdown) |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `category` | string | No | `"3D Printing"` | Thingiverse category name |
| `is_wip` | bool | No | `true` | Publish as work-in-progress |

**Authentication:** Requires `THINGIVERSE_TOKEN` environment variable (OAuth access token from https://www.thingiverse.com/developers).

**Example:**
```
publish_thingiverse(
    name="organizer",
    title="Desk Organizer with Pen Holder",
    tags='["organizer", "desk", "office"]'
)
```

**Response:**
```json
{
  "success": true,
  "thing_id": 12345678,
  "thing_url": "https://www.thingiverse.com/thing:12345678",
  "title": "Desk Organizer with Pen Holder",
  "file_uploaded": "organizer.stl",
  "is_wip": true,
  "note": "Published as WIP. Edit on Thingiverse to add images and finalize."
}
```

---

### `publish_myminifactory`

Create an object on MyMiniFactory and upload the STL file.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Object title on MyMiniFactory |
| `description` | string | No | `""` | Object description |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `category_id` | int | No | `0` | MyMiniFactory category ID |

**Authentication:** Requires `MYMINIFACTORY_TOKEN` environment variable (OAuth access token from https://www.myminifactory.com/api-documentation).

**Example:**
```
publish_myminifactory(
    name="gear_20t",
    title="20-Tooth Spur Gear Module 1",
    tags='["gear", "mechanical"]'
)
```

**Response:**
```json
{
  "success": true,
  "object_id": 987654,
  "object_url": "https://www.myminifactory.com/object/3d-print-987654",
  "title": "20-Tooth Spur Gear Module 1",
  "file_uploaded": "gear_20t.stl",
  "status": "draft",
  "note": "Published as draft. Visit MyMiniFactory to add images, set category, and publish."
}
```

---

### `publish_cults3d`

Create a listing on Cults3D via their GraphQL API.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Creation title on Cults3D |
| `description` | string | No | `""` | Creation description (HTML allowed) |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `license` | string | No | `"creative_commons_attribution"` | License type |
| `free` | bool | No | `true` | Publish as free model |
| `price_cents` | int | No | `0` | Price in cents (if `free=false`) |

**Authentication:** Requires `CULTS3D_API_KEY` environment variable (from https://cults3d.com/en/pages/api).

**Note:** Cults3D does not support direct file upload via API. The listing is created as a draft — you must upload files through their web interface.

**Example:**
```
publish_cults3d(
    name="bracket",
    title="Adjustable Wall Bracket",
    tags='["bracket", "wall mount", "functional"]',
    free=true
)
```

**Response:**
```json
{
  "success": true,
  "creation_id": "abc123",
  "creation_url": "https://cults3d.com/en/3d-model/...",
  "slug": "adjustable-wall-bracket",
  "title": "Adjustable Wall Bracket",
  "status": "draft",
  "stl_path": "/path/to/outputs/bracket/bracket.stl",
  "note": "Created as draft. Cults3D requires file upload through their web interface or hosting files at a public URL. Upload the STL file manually at the creation URL."
}
```

**Tips:**
- All publishing tools default to draft/WIP status for safety — review on the platform before going live.
- The model is re-exported at publish time, so the uploaded file always matches the model as it is now.
- GitHub Releases is the most reliable option (no OAuth flow, works with `gh` CLI or a PAT).
- Platforms without APIs (Printables, MakerWorld, Thangs) require manual upload — use `export_model` to get the files.
