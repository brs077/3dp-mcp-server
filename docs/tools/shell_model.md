<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `shell_model`

**Category:** Modification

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

[Back to Tool Index](../README.md)
