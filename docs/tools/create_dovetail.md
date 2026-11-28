<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_dovetail`

**Category:** Parametric Components

Generate a dovetail joint (male or female half) for interlocking two parts.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the dovetail model |
| `dovetail_type` | string | `"male"` | `"male"` (trapezoidal protrusion) or `"female"` (cavity in a block). Any other value is an error |
| `width` | float | `20` | Width of the dovetail in mm |
| `height` | float | `10` | Height of the dovetail in mm |
| `depth` | float | `15` | Depth (slide length) in mm |
| `angle` | float | `10` | Dovetail angle in degrees |
| `clearance` | float | `0.2` | Clearance added to the female part in mm |

**Example usage:**

```json
{
  "name": "create_dovetail",
  "arguments": {
    "name": "rail_male",
    "dovetail_type": "male",
    "width": 25,
    "height": 8,
    "depth": 30,
    "angle": 12
  }
}
```

```json
{
  "name": "create_dovetail",
  "arguments": {
    "name": "rail_female",
    "dovetail_type": "female",
    "width": 25,
    "height": 8,
    "depth": 30,
    "angle": 12,
    "clearance": 0.25
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "rail_male",
  "type": "male",
  "width": 25,
  "height": 8,
  "depth": 30,
  "angle": 12,
  "clearance": 0.2,
  "bbox": { "min": [-14.2, 0.0, 0.0], "max": [14.2, 8.0, 30.0], "size": [28.4, 8.0, 30.0] },
  "volume": 6408.1
}
```

**Tips:**
- Always create the male and female parts with the same `width`, `height`, `depth`, and `angle` so they mate correctly.
- The profile is drawn in XY (narrow `width` at Y=0, widening with height) and extruded `depth` mm along Z. The returned `height` is the height you requested for both types; the female slot itself is cut `clearance` deeper and wider.
- The `clearance` on the female part ensures a sliding fit. Increase for looser tolerance.
- Use `combine_models` (subtract) to cut a dovetail slot into an existing part.

---

[Back to Tool Index](../README.md)
