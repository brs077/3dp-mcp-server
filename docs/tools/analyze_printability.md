<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `analyze_printability`

**Category:** Core Tools

Check whether a model is suitable for FDM 3D printing on the active printer profile. Evaluates geometry validity, volume, solid count, face count, fit in the printer's build volume, and the **measured** minimum wall thickness (a ray is cast inward from each face to the opposite wall). Overhangs are a separate check: see `analyze_overhangs`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `min_wall_mm` | float | `0.8` | Walls measured thinner than this are reported as an issue |

**Example usage:**

```json
{
  "name": "analyze_printability",
  "arguments": {
    "name": "bracket",
    "min_wall_mm": 1.0
  }
}
```

**Example response:**

```json
{
  "verdict": "REVIEW NEEDED",
  "issues": [
    "Thin wall: 0.5mm near [0.0, -14.75, 0.0] (minimum 1.0mm)"
  ],
  "warnings": [],
  "checks": {
    "valid_geometry": true,
    "volume_mm3": 2204.0,
    "solid_count": 1,
    "dimensions_mm": [40.0, 30.0, 20.0],
    "fits_build_volume": true,
    "face_count": 11,
    "min_wall_mm": 0.5,
    "min_wall_at": [0.0, -14.75, 0.0],
    "wall_check_complete": true
  },
  "printer": "Bambu Lab X1C (256x256x256mm)"
}
```

**Tips:**
- `verdict` is `"PRINTABLE"` when `issues` is empty, otherwise `"REVIEW NEEDED"`.
- `warnings` do not change the verdict; they are things to double-check. The main one is a model made of several separate solids: expected for a packed plate, but on a single part it means a feature is floating and not attached.
- The build-volume check uses the active printer profile. Change it with `set_printer`, or set the `THREEDP_PRINTER` environment variable (default `bambu_x1c`).
- If the part only fits when turned, the issue says "fits if rotated"; if it fits in no axis-aligned orientation, split it with `split_model`.
- The wall check is a sampled estimate. `wall_check_complete` is `false` when the model has more faces than the ray budget, in which case some faces were not measured.

---

[Back to Tool Index](../README.md)
