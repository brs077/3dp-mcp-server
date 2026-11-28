<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_fastener`

**Category:** Mechanical Parts

Create a screw, nut, washer, or heat-set insert with accurate geometry, to print or to design pockets and clearances around.

If the size or standard is not made for that class, the error lists the ones that are.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `fastener_class` | string | `"socket_head_cap_screw"` | Screws: `socket_head_cap_screw`, `hex_head_screw`, `button_head_screw`, `counter_sunk_screw`, `pan_head_screw`, `set_screw`, `low_profile_screw`. Nuts: `hex_nut`, `hex_nut_with_flange`, `square_nut`, `domed_cap_nut`. Washers: `plain_washer`, `chamfered_washer`. Inserts: `heat_set_nut` |
| `size` | string | `"M3-0.5"` | Diameter-pitch, e.g. `"M5-0.8"`, `"M8-1.25"`. Washers ignore the pitch; heat-set inserts take the first variant of that thread unless one is given in full |
| `length` | float | `10.0` | Screw length in mm (screws only) |
| `fastener_type` | string | `""` | Standard to follow; empty selects the usual metric one for the class (e.g. `iso4762`, `iso4032`, `iso7089`) |
| `simple` | bool | `true` | Omit the thread detail (fast; right for fit checks) |
| `hand` | string | `"right"` | `"right"` or `"left"` |

**Example usage:**

```json
{
  "name": "create_fastener",
  "arguments": {
    "name": "m5_nut",
    "fastener_class": "hex_nut",
    "size": "M5-0.8"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "m5_nut",
  "fastener_class": "hex_nut",
  "size": "M5-0.8",
  "fastener_type": "iso4032",
  "bbox": { "min": [-4.618, -4.0, 0.0], "max": [4.618, 4.0, 4.7], "size": [9.236, 8.0, 4.7] },
  "volume": 167.699,
  "outputs": {
    "stl": "/path/to/outputs/m5_nut/m5_nut.stl",
    "step": "/path/to/outputs/m5_nut/m5_nut.step"
  }
}
```

**Tips:**
- The returned `size` is the one actually used, which can differ from the request for washers (`"M3"`) and inserts (`"M3-0.5-Standard"`).
- Flanged, square and domed nuts start at M4 or M5.
- To cut a pocket, position the fastener with `transform_model` and subtract it with `combine_models`. Scale it up slightly first (`{"scale": 1.05}`) or the pocket will be a press fit.
- Use `simple=false` only for a fastener you intend to print.

---

[Back to Tool Index](../README.md)
