<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_openbuilds_part`

**Category:** Mechanical Parts

Create OpenBuilds linear-motion parts as reference models for designing brackets, mounts and jigs.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `part_type` | string | `"v_slot_rail"` | `"v_slot_rail"`, `"c_beam_rail"`, or `"lead_screw"` (8mm metric) |
| `length` | float | `200.0` | Length in mm |
| `rail_size` | string | `"20x20"` | V-Slot profile: `"20x20"`, `"20x40"`, `"20x60"`, `"20x80"`, `"40x40"` (`v_slot_rail` only) |

**Example usage:**

```json
{
  "name": "create_openbuilds_part",
  "arguments": {
    "name": "rail",
    "part_type": "v_slot_rail",
    "rail_size": "20x40",
    "length": 200
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "rail",
  "part_type": "v_slot_rail",
  "length_mm": 200,
  "bbox": { "min": [-10.0, -20.0, 0.0], "max": [10.0, 20.0, 200.0], "size": [20.0, 40.0, 200.0] },
  "volume": 58548.687,
  "outputs": {
    "stl": "/path/to/outputs/rail/rail.stl",
    "step": "/path/to/outputs/rail/rail.step"
  }
}
```

**Tips:**
- These model bought parts; subtract them (scaled up slightly for clearance) from a printed bracket to get a matching slot.

---

[Back to Tool Index](../README.md)
