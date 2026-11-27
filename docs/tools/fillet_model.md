<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `fillet_model`

**Category:** Modification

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

[Back to Tool Index](../README.md)
