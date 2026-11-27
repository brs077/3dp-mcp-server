<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `estimate_print`

**Category:** Analysis & Export

Estimate print material usage, weight, filament length, cost, and print time for a model. This is a rough estimate (0.4mm nozzle, 2 perimeters, no supports); slice the model for exact figures.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `infill_percent` | float | `15` | Infill percentage; must be 0-100 |
| `layer_height` | float | `0.2` | Layer height in mm; must be 0.04-1.0 |
| `material` | string | `"PLA"` | Material: `"PLA"`, `"PETG"`, `"ABS"`, `"ASA"`, `"TPU"`, `"Nylon"` (case-insensitive) |
| `cost_per_kg` | float | `20.0` | Filament price in USD per kg |

**Material densities:**

| Material | Density (g/cm3) |
|----------|-----------------|
| PLA | 1.24 |
| PETG | 1.27 |
| ABS | 1.04 |
| TPU | 1.21 |
| ASA | 1.07 |
| Nylon | 1.14 |

**Example usage:**

```json
{
  "name": "estimate_print",
  "arguments": {
    "name": "housing",
    "infill_percent": 20,
    "layer_height": 0.2,
    "material": "PETG"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing",
  "material": "PETG",
  "infill_percent": 20,
  "layer_height_mm": 0.2,
  "model_volume_mm3": 52400.0,
  "shell_volume_mm3": 12936.0,
  "infill_volume_mm3": 7892.8,
  "total_filament_volume_mm3": 20828.8,
  "weight_g": 26.5,
  "filament_length_m": 8.66,
  "estimated_cost_usd": 0.53,
  "estimated_time_min": 52.0,
  "density_g_cm3": 1.27
}
```

**Tips:**
- Cost uses `cost_per_kg` (default $20/kg).
- The shell is modelled as 2 perimeters of 0.42mm line width over the whole surface, with the interior at `infill_percent`. The result never exceeds the model's own volume.
- Time is derived from an average volumetric flow plus a per-layer overhead. Treat it as a ballpark; supports, speed profiles and travel are not modelled.

---

[Back to Tool Index](../README.md)
