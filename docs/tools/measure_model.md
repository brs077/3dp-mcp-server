<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `measure_model`

**Category:** Core Tools

Return precise measurements for a model including bounding box, volume, surface area, and topology counts.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |

**Example usage:**

```json
{
  "name": "measure_model",
  "arguments": {
    "name": "bracket"
  }
}
```

**Example response:**

```json
{
  "name": "bracket",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume_mm3": 4251.327,
  "area_mm2": 2525.664,
  "faces": 8,
  "edges": 15
}
```

---

[Back to Tool Index](../README.md)
