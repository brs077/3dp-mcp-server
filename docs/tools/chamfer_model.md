<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `chamfer_model`

**Category:** Modification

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

[Back to Tool Index](../README.md)
