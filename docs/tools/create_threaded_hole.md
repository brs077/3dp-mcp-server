<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_threaded_hole`

**Category:** Modification

Add a threaded hole (tap drill or heat-set insert) to a model. `position` is the centre of the hole's opening on the model surface; the hole is drilled `depth` mm from there along `direction`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the new model |
| `source_name` | string | *required* | Name of the existing model |
| `position` | list | *required* | Centre of the hole's opening, on the model surface, as `[x, y, z]` |
| `thread_spec` | string | `"M3"` | Metric thread size: `M2` through `M10` |
| `depth` | float | `10` | Hole depth in mm, measured from the opening |
| `insert` | bool | `False` | If `True`, uses heat-set insert drill diameter instead of tap drill |
| `direction` | string | `"-Z"` | Drilling direction from the opening: `"-Z"` (down), `"+Z"`, `"-X"`, `"+X"`, `"-Y"`, `"+Y"` |

**Thread specifications:**

| Spec | Tap Drill (mm) | Insert Drill (mm) |
|------|----------------|-------------------|
| M2 | 1.6 | 3.2 |
| M2.5 | 2.05 | 3.5 |
| M3 | 2.5 | 4.0 |
| M4 | 3.3 | 5.0 |
| M5 | 4.2 | 6.0 |
| M6 | 5.0 | 7.0 |
| M8 | 6.8 | 9.5 |
| M10 | 8.5 | 12.0 |

**Example usage:**

```json
{
  "name": "create_threaded_hole",
  "arguments": {
    "name": "bracket_m3",
    "source_name": "bracket",
    "position": [15, 0, 7.5],
    "thread_spec": "M3",
    "depth": 8,
    "insert": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket_m3",
  "source": "bracket",
  "thread_spec": "M3",
  "hole_type": "heat-set insert",
  "diameter_mm": 4.0,
  "depth_mm": 8,
  "position": [15, 0, 7.5],
  "direction": "-Z",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume": 4150.8
}
```

**Tips:**
- Use `insert: true` when you plan to press in brass heat-set inserts with a soldering iron. The larger diameter accommodates the insert's outer knurling.
- Position is in absolute model coordinates. Use `measure_model` first to find the surface: for a hole in the top face, `z` is the bbox `max` Z.
- For a hole in a side wall, put `position` on that wall and point `direction` into the part (e.g. `"-X"` from the +X face).
- The hole is a plain cylinder sized for tapping or for an insert; threads themselves are not modelled.

---

[Back to Tool Index](../README.md)
