<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_gear`

**Category:** Parametric Components

Generate an involute spur gear using the bd_warehouse library. The `bd_warehouse` package is required; without it the tool returns an error (there is no fallback geometry).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the gear model |
| `module` | float | `1.0` | Gear module (tooth size parameter) in mm |
| `teeth` | int | `20` | Number of teeth |
| `pressure_angle` | float | `20` | Pressure angle in degrees |
| `thickness` | float | `5.0` | Gear thickness (face width) in mm |
| `bore` | float | `0` | Center bore diameter in mm (0 = no bore) |

**Example usage:**

```json
{
  "name": "create_gear",
  "arguments": {
    "name": "drive_gear",
    "module": 1.5,
    "teeth": 24,
    "pressure_angle": 20,
    "thickness": 8.0,
    "bore": 5.0
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "drive_gear",
  "module": 1.5,
  "teeth": 24,
  "pressure_angle": 20,
  "pitch_diameter": 36.0,
  "outer_diameter": 39.0,
  "thickness": 8.0,
  "bore": 5.0,
  "bbox": { "min": [-19.5, -19.5, -4.0], "max": [19.5, 19.5, 4.0], "size": [39.0, 39.0, 8.0] },
  "volume": 7650.3
}
```

**Tips:**
- Two meshing gears must share the same module and pressure angle.
- Pitch diameter = module x teeth. Use this to calculate center-to-center distance between mating gears.
- The gear is centred on the origin with its axis along Z, so it spans Z = +/- thickness/2. Use `transform_model` with `{"place_on_bed": true}` before exporting.

---

[Back to Tool Index](../README.md)
