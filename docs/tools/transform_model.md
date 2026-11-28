<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `transform_model`

**Category:** Transform & Combine

Apply spatial transformations to a model. The `operations` parameter is a single operation dict or a list of operation dicts applied in order.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new transformed model |
| `source_name` | string | *required* | Name of the existing model to transform |
| `operations` | object or list | *required* | Transformation operations (see below) |

**Operation keys:**

| Key | Value | Description |
|-----|-------|-------------|
| `"scale"` | `float` or `[x, y, z]` | Uniform or per-axis scale factor, about the origin |
| `"rotate"` | `[rx, ry, rz]` | Rotation in degrees around the X, Y, Z axes through the origin |
| `"mirror"` | `"XY"`, `"XZ"`, or `"YZ"` | Mirror across a plane |
| `"translate"` | `[x, y, z]` | Translation in mm |
| `"place_on_bed"` | `true` | Centre the model on X/Y and rest its lowest point on Z=0 |

**Example usage (multiple operations):**

```json
{
  "name": "transform_model",
  "arguments": {
    "name": "bracket_rotated",
    "source_name": "bracket",
    "operations": [{"rotate": [0, 0, 45]}, {"translate": [10, 0, 0]}]
  }
}
```

**Example usage (uniform scale):**

```json
{
  "name": "transform_model",
  "arguments": {
    "name": "bracket_small",
    "source_name": "bracket",
    "operations": {"scale": 0.5}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket_rotated",
  "source": "bracket",
  "bbox": { "min": [-11.213, -21.213, -2.5], "max": [31.213, 21.213, 7.5], "size": [42.426, 42.426, 10.0] },
  "volume": 4251.327
}
```

**Tips:**
- Operations are applied sequentially when given as a list. Order matters: rotating then translating differs from translating then rotating.
- Non-uniform scale uses an `[x, y, z]` array, e.g., `[1.0, 1.0, 2.0]` to double the height.
- Each operation is a dict keyed by the operation name, e.g. `{"scale": 2.0}`. Any other key (such as `{"type": "scale", "value": 2.0}`) is rejected with an error rather than silently ignored, as is an empty list.
- Scaling and rotating happen about the origin, so a model that sits away from the origin moves as well. Finish with `{"place_on_bed": true}` to bring it back.
- To apply a rotation from `suggest_orientation`, pass `[{"rotate": <rotation>}, {"place_on_bed": true}]`.

---

[Back to Tool Index](../README.md)
