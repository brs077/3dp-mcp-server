<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_sprocket`

**Category:** Mechanical Parts

Create a chain sprocket. The defaults are for ANSI #40 chain.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `num_teeth` | int | `18` | Number of teeth (at least 3) |
| `chain_pitch` | float | `12.7` | Chain pitch in mm |
| `roller_diameter` | float | `7.9375` | Chain roller diameter in mm |
| `thickness` | float | `2.1336` | Plate thickness in mm |
| `bore_diameter` | float | `0.0` | Centre bore in mm (0 = solid) |
| `num_mount_bolts` | int | `0` | Number of mounting holes |
| `mount_bolt_diameter` | float | `0.0` | Mounting hole diameter in mm |
| `bolt_circle_diameter` | float | `0.0` | Bolt circle diameter in mm |
| `clearance` | float | `0.0` | Extra clearance between chain and sprocket in mm |

**Example usage:**

```json
{
  "name": "create_sprocket",
  "arguments": {
    "name": "sprocket_40",
    "num_teeth": 18,
    "bore_diameter": 10,
    "clearance": 0.2
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "sprocket_40",
  "num_teeth": 18,
  "chain_pitch_mm": 12.7,
  "pitch_diameter_mm": 73.14,
  "bore_diameter_mm": 10,
  "bbox": { "min": [-38.334, -38.653, -1.067], "max": [38.334, 38.653, 1.067], "size": [76.667, 77.305, 2.134] },
  "volume": 8056.91,
  "outputs": {
    "stl": "/path/to/outputs/sprocket_40/sprocket_40.stl",
    "step": "/path/to/outputs/sprocket_40/sprocket_40.step"
  }
}
```

**Tips:**
- Common chains (pitch / roller in mm): #25 = 6.35 / 3.30, #35 = 9.525 / 5.08, #40 = 12.7 / 7.9375, #50 = 15.875 / 10.16.
- Print flat with at least four perimeters; `clearance=0.2` helps the chain seat on a printed sprocket.

---

[Back to Tool Index](../README.md)
