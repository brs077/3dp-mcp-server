<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_flange`

**Category:** Mechanical Parts

Create an ASME B16.5 pipe flange.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `flange_class` | string | `"blind"` | `blind`, `slip_on`, `weld_neck`, `lapped`, `socket_weld` |
| `nps` | string | `"2"` | Nominal pipe size in inches: `"1/2"` to `"24"` |
| `flange_class_rating` | int | `150` | Pressure class: 150, 300, 400, 600, 900, 1500, 2500 |
| `face_type` | string | `"Raised"` | `Flat`, `Raised`, `Ring`, `Tongue`, `Groove`, `Male`, `Female` (ignored for lapped flanges) |

**Example usage:**

```json
{
  "name": "create_flange",
  "arguments": {
    "name": "flange_2in",
    "flange_class": "slip_on",
    "nps": "2",
    "flange_class_rating": 150
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "flange_2in",
  "flange_class": "slip_on",
  "nps": "2",
  "class_rating": 150,
  "face_type": "Raised",
  "bbox": { "min": [-75.0, -75.0, 0.0], "max": [75.0, 75.0, 26.0], "size": [150.0, 150.0, 26.0] },
  "volume": 258191.726,
  "outputs": {
    "stl": "/path/to/outputs/flange_2in/flange_2in.stl",
    "step": "/path/to/outputs/flange_2in/flange_2in.step"
  }
}
```

**Tips:**
- Flanges are large: check bed fit with `analyze_printability`.
- `face_type` is returned as `null` for lapped flanges, which have none.

---

[Back to Tool Index](../README.md)
