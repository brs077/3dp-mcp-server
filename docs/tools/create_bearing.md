<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_bearing`

**Category:** Mechanical Parts

Create a model of a standard bearing, for designing housings and checking fits. If the size is not made in that class, the error lists the ones that are.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `bearing_class` | string | `"deep_groove_ball"` | `deep_groove_ball`, `capped_deep_groove_ball`, `angular_contact_ball`, `cylindrical_roller`, `tapered_roller` |
| `size` | string | `"M8-22-7"` | Bore-OD-width in mm (`"M8-22-7"` is a 608 bearing) |
| `bearing_type` | string | `"SKT"` | Manufacturer specification |

**Example usage:**

```json
{
  "name": "create_bearing",
  "arguments": {
    "name": "bearing_608",
    "bearing_class": "deep_groove_ball",
    "size": "M8-22-7"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bearing_608",
  "bearing_class": "deep_groove_ball",
  "size": "M8-22-7",
  "bbox": { "min": [-11.0, -11.0, 0.0], "max": [11.0, 11.0, 7.0], "size": [22.0, 22.0, 7.0] },
  "volume": 1658.978,
  "outputs": {
    "stl": "/path/to/outputs/bearing_608/bearing_608.stl",
    "step": "/path/to/outputs/bearing_608/bearing_608.step"
  }
}
```

**Tips:**
- Bearings are reference models, not printable parts.
- For a housing, model the pocket at the outer diameter plus about 0.1mm for a press fit, with a shoulder that supports only the outer race.
- Roller and angular-contact bearings start at larger bores (M10 to M15).

---

[Back to Tool Index](../README.md)
