<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_hinge`

**Category:** Parametric Components

Generate a pin hinge. Creates three models: `<name>_leaf_a`, `<name>_leaf_b` and `<name>_pin`. The leaves are modelled in their assembled, laid-flat position with `clearance` between all moving surfaces, so they never overlap.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Base name (produces `<name>_leaf_a`, `<name>_leaf_b` and `<name>_pin`) |
| `hinge_type` | string | `"pin"` | Hinge type (currently `"pin"`) |
| `params` | object | `"{}"` | Dimensional parameters |

**Parameters (in `params`):**

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `width` | float | `30` | Hinge width in mm |
| `leaf_length` | float | `20` | Length of each leaf in mm |
| `leaf_thickness` | float | `2` | Thickness of each leaf in mm |
| `pin_diameter` | float | `3` | Pin diameter in mm |
| `clearance` | float | `0.3` | Gap between neighbouring knuckles, between each leaf and the other leaf's knuckles, and around the pin, in mm |
| `barrel_count` | int | `3` | Knuckles on leaf B; leaf A gets one more (`2 x barrel_count + 1` knuckles in total) |

**Example usage:**

```json
{
  "name": "create_hinge",
  "arguments": {
    "name": "lid_hinge",
    "hinge_type": "pin",
    "params": {"width": 40, "leaf_length": 25, "pin_diameter": 3, "clearance": 0.3, "barrel_count": 5}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "leaf_a": {
    "name": "lid_hinge_leaf_a",
    "bbox": { "min": [-20.0, -28.8, 0.0], "max": [20.0, 3.5, 7.0], "size": [40.0, 32.3, 7.0] },
    "volume": 2905.1
  },
  "leaf_b": {
    "name": "lid_hinge_leaf_b",
    "bbox": { "min": [-16.214, -3.5, 0.0], "max": [16.214, 28.8, 7.0], "size": [32.427, 32.3, 7.0] },
    "volume": 2737.6
  },
  "pin": {
    "name": "lid_hinge_pin",
    "bbox": { "min": [-20.0, -1.5, 2.0], "max": [20.0, 1.5, 5.0], "size": [40.0, 3.0, 3.0] },
    "volume": 282.743
  },
  "params": { "width": 40, "leaf_length": 25, "pin_diameter": 3, "barrel_count": 5, "clearance": 0.3 }
}
```

**Tips:**
- A clearance of 0.3mm works well for most FDM printers. Increase to 0.4mm for lower-resolution printers.
- Print the two leaves as separate parts and join them with the pin. Print `<name>_pin` (lying flat), or use a length of 3mm filament or a metal rod instead.
- The pin is modelled at exactly `pin_diameter`; the hole is `pin_diameter + clearance`.
- To preview the assembly, union the parts with `combine_models` and call `render_preview`.

---

[Back to Tool Index](../README.md)
