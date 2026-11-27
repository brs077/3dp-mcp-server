<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `split_model`

**Category:** Modification

Split a model along a plane into two halves.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name for the split result(s) |
| `source_name` | string | *required* | Name of the existing model to split |
| `plane` | string or object | `"XY"` | `"XY"`, `"XZ"` or `"YZ"` to cut through the origin, or `{"axis": "Z", "offset": 10.5}` to cut perpendicular to an axis at that coordinate |
| `keep` | string | `"both"` | Which half to keep: `"above"`, `"below"`, or `"both"` |

**Example usage (keep both halves with offset):**

```json
{
  "name": "split_model",
  "arguments": {
    "name": "housing_split",
    "source_name": "housing",
    "plane": {"axis": "Z", "offset": 15.0},
    "keep": "both"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "source": "housing",
  "plane": {"axis": "Z", "offset": 15.0},
  "keep": "both",
  "results": {
    "housing_split_above": {
      "bbox": { "min": [-40.0, -30.0, 15.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 20.0] },
      "volume": 22000.0
    },
    "housing_split_below": {
      "bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 15.0], "size": [80.0, 60.0, 15.0] },
      "volume": 30400.0
    }
  }
}
```

**Tips:**
- When `keep` is `"both"`, two models are created: `<name>_above` and `<name>_below`. With `"above"` or `"below"` the single result is stored as `<name>`.
- Use an offset plane to split at a specific Z height, e.g., to separate a lid from a base.
- The model can be anywhere; it does not need to be near the origin.
- The cut must pass through the model. If it misses (for example `"XY"` on a model that sits entirely above Z=0), the tool returns an error giving the range the model spans on that axis.

---

[Back to Tool Index](../README.md)
