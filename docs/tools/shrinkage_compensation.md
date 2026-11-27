<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `shrinkage_compensation`

**Category:** Utility

Scale a model to compensate for material shrinkage after printing. Applies a uniform scale of `1 / (1 - shrinkage_rate)`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the compensated model |
| `source_name` | string | *required* | Name of the existing model |
| `material` | string | `"PLA"` | Material type (determines shrinkage rate); case-insensitive |

**Shrinkage rates by material:**

| Material | Shrinkage |
|----------|-----------|
| PLA | 0.3% |
| PETG | 0.4% |
| ABS | 0.7% |
| ASA | 0.5% |
| TPU | 0.5% |
| Nylon | 1.5% |

**Example usage:**

```json
{
  "name": "shrinkage_compensation",
  "arguments": {
    "name": "housing_comp",
    "source_name": "housing",
    "material": "ABS"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing_comp",
  "source": "housing",
  "material": "ABS",
  "shrinkage_pct": 0.7,
  "scale_factor": 1.00705,
  "original_bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 35.0] },
  "compensated_bbox": { "min": [-40.282, -30.211, 0.0], "max": [40.282, 30.211, 35.247], "size": [80.564, 60.423, 35.247] }
}
```

**Tips:**
- Most important for parts that must mate tightly with other components (press-fits, snap-fits, enclosures).
- Nylon has the highest shrinkage at 1.5% and benefits the most from compensation.

---

[Back to Tool Index](../README.md)
