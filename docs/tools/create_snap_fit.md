<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_snap_fit`

**Category:** Parametric Components

Generate a cantilever snap-fit clip for joining two parts. The beam stands along +Z on a small base tab, with the hook facing +X at the tip.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the snap-fit model |
| `snap_type` | string | `"cantilever"` | Snap-fit type (currently `"cantilever"`) |
| `params` | object | `"{}"` | Dimensional parameters |

**Parameters (in `params`):**

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `beam_length` | float | `10` | Length of the cantilever beam in mm |
| `beam_width` | float | `5` | Width of the beam in mm |
| `beam_thickness` | float | `1.5` | Thickness of the beam in mm |
| `hook_depth` | float | `1.0` | Depth of the hook overhang in mm |
| `hook_length` | float | `2.0` | Length of the hook in mm |

**Example usage:**

```json
{
  "name": "create_snap_fit",
  "arguments": {
    "name": "clip",
    "snap_type": "cantilever",
    "params": {"beam_length": 12, "beam_width": 6, "beam_thickness": 1.5, "hook_depth": 1.2}
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "clip",
  "type": "cantilever",
  "params": { "beam_length": 12, "beam_width": 6, "beam_thickness": 1.5, "hook_depth": 1.2 },
  "bbox": { "min": [-0.6, -3.0, -1.5], "max": [2.7, 3.0, 12.0], "size": [3.3, 6.0, 13.5] },
  "volume": 146.7
}
```

**Tips:**
- Use `combine_models` to attach the snap-fit to your enclosure body.
- Print the beam along its length (not bridging) for maximum strength.
- There is no clearance parameter: the clip is a single part. Leave clearance in the slot or ledge you design for it to catch on.

---

[Back to Tool Index](../README.md)
