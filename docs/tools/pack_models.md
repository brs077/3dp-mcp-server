<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `pack_models`

**Category:** Utility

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

[Back to Tool Index](../README.md)
