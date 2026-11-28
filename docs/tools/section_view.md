<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `section_view`

**Category:** Analysis & Export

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

[Back to Tool Index](../README.md)
