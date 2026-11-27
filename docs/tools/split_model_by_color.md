<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `split_model_by_color`

**Category:** Analysis & Export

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

[Back to Tool Index](../README.md)
