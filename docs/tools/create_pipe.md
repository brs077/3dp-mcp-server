<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_pipe`

**Category:** Mechanical Parts

Create a plain pipe or tube section, centred on the origin with its axis along Z.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `outer_diameter` | float | `25.0` | Outer diameter in mm |
| `wall_thickness` | float | `2.0` | Wall thickness in mm |
| `length` | float | `100.0` | Length in mm |

**Example usage:**

```json
{
  "name": "create_pipe",
  "arguments": {
    "name": "tube",
    "outer_diameter": 25,
    "wall_thickness": 2,
    "length": 100
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "tube",
  "outer_diameter_mm": 25,
  "inner_diameter_mm": 21,
  "wall_thickness_mm": 2,
  "length_mm": 100,
  "bbox": { "min": [-12.5, -12.5, -50.0], "max": [12.5, 12.5, 50.0], "size": [25.0, 25.0, 100.0] },
  "volume": 14451.326,
  "outputs": {
    "stl": "/path/to/outputs/tube/tube.stl",
    "step": "/path/to/outputs/tube/tube.step"
  }
}
```

**Tips:**
- The pipe spans Z = -length/2 to +length/2. Use `transform_model` with `{"place_on_bed": true}` before printing.
- A wall thicker than the radius is rejected.

---

[Back to Tool Index](../README.md)
