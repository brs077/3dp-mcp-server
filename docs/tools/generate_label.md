<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `generate_label`

**Category:** Parametric Components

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

[Back to Tool Index](../README.md)
