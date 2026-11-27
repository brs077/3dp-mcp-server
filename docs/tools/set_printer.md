<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `set_printer`

**Category:** Core Tools

Show or change the printer profile that `analyze_printability` checks build-volume fit against. Call it with no arguments to see the active profile and the presets.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `profile` | string | `""` | Preset name: `bambu_x1c`, `bambu_p1s`, `bambu_a1`, `bambu_a1_mini`, `prusa_mk4`, `prusa_mini`, `ender3`, `voron_2.4_350` |
| `build_volume` | list | `""` | `[x, y, z]` in mm for a custom printer; overrides the preset's volume |

**Example usage:**

```json
{
  "name": "set_printer",
  "arguments": {
    "profile": "prusa_mk4"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "active": { "label": "Prusa MK4", "build_volume": [250, 210, 220] },
  "available_profiles": {
    "bambu_x1c": { "label": "Bambu Lab X1C", "build_volume": [256, 256, 256] },
    "bambu_a1_mini": { "label": "Bambu Lab A1 mini", "build_volume": [180, 180, 180] },
    "prusa_mk4": { "label": "Prusa MK4", "build_volume": [250, 210, 220] }
  }
}
```

(`available_profiles` lists every preset; it is shortened here.)

**Tips:**
- The setting lasts for the server session. To change the default permanently, set the `THREEDP_PRINTER` environment variable to a preset name (default `bambu_x1c`).
- For a printer without a preset, pass only `build_volume`, e.g. `[300, 300, 400]`.

---

[Back to Tool Index](../README.md)
