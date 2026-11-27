<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_enclosure`

**Category:** Parametric Components

Generate a parametric two-part enclosure (body + lid) with optional features. Creates two models: `<name>_body` and `<name>_lid`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name (produces `<name>_body` and `<name>_lid`) |
| `inner_width` | float | *required* | Interior width in mm |
| `inner_depth` | float | *required* | Interior depth in mm |
| `inner_height` | float | *required* | Interior height in mm |
| `wall` | float | `2.0` | Wall thickness in mm |
| `lid_type` | string | `"snap"` | `"snap"` (friction-fit lid with an alignment ridge) or `"screw"` (flat lid with four M2.5 clearance holes; screw posts are added automatically). Any other value is an error |
| `features` | list | `"[]"` | Features: `"vent_slots"` (back wall, +Y), `"cable_hole"` (6mm, front wall, -Y), `"screw_posts"` (four corner posts reaching the lid, drilled for self-tapping M2.5 screws). An unknown feature is an error |

**Example usage:**

```json
{
  "name": "create_enclosure",
  "arguments": {
    "name": "sensor_box",
    "inner_width": 60,
    "inner_depth": 40,
    "inner_height": 25,
    "wall": 2.5,
    "lid_type": "screw",
    "features": ["vent_slots", "cable_hole"]
  }
}
```

**Example response:**

```json
{
  "success": true,
  "body": {
    "name": "sensor_box_body",
    "bbox": { "min": [-32.5, -22.5, 0.0], "max": [32.5, 22.5, 29.5], "size": [65.0, 45.0, 29.5] },
    "volume": 15190.4
  },
  "lid": {
    "name": "sensor_box_lid",
    "bbox": { "min": [-32.5, -22.5, 0.0], "max": [32.5, 22.5, 2.5], "size": [65.0, 45.0, 2.5] },
    "volume": 7241.8
  },
  "inner_dimensions": [60, 40, 25],
  "outer_dimensions": [65.0, 45.0, 27.5],
  "wall_thickness": 2.5,
  "lid_type": "screw",
  "features": ["vent_slots", "cable_hole", "screw_posts"]
}
```

**Tips:**
- The body sits on Z=0, centred on X/Y, open at the top with a 2mm alignment lip (so its bbox is 2mm taller than `outer_dimensions`). The lid is modelled exterior face down, which is how it prints; flip it over to close the box.
- The `"snap"` lid has a ridge that sits inside the body's lip with 0.2mm clearance. It is a friction fit; nothing latches.
- The `"screw"` lid has four M2.5 clearance holes (2.9mm). `"screw_posts"` are added automatically with it, as the example response shows. The posts are 6mm in diameter, reach the underside of the lid, and have 2.05mm pilot holes so a self-tapping M2.5 screw cuts its own thread.
- The posts occupy the interior corners (about 7mm each way); allow for that when sizing the interior around a board.
- Vent slots are cut through the back (+Y) wall and the 6mm cable hole through the front (-Y) wall.

---

[Back to Tool Index](../README.md)
