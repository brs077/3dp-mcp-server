<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `export_drawing`

**Category:** Analysis & Export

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

[Back to Tool Index](../README.md)
