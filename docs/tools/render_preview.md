<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `render_preview`

**Category:** Analysis & Export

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

[Back to Tool Index](../README.md)
