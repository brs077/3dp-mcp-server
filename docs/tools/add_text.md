<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `add_text`

**Category:** Modification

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

[Back to Tool Index](../README.md)
