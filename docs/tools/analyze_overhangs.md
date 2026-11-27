<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `analyze_overhangs`

**Category:** Analysis & Export

Identify faces that overhang beyond a given angle threshold, which may need support material when printing. The model is analysed as currently oriented (Z up). The overhang angle is measured from vertical: a vertical wall is 0 degrees and a flat ceiling is 90. Faces resting on the bed are not counted. Curved faces are sampled across their surface.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `max_angle` | float | `45` | Maximum overhang angle in degrees (from vertical) before flagging |

**Example usage:**

```json
{
  "name": "analyze_overhangs",
  "arguments": {
    "name": "bracket",
    "max_angle": 45
  }
}
```

**Example response:**

```json
{
  "total_faces": 14,
  "total_area": 3120.5,
  "overhang_face_count": 2,
  "overhang_area": 150.2,
  "overhang_pct": 4.8,
  "success": true,
  "name": "bracket",
  "max_angle": 45,
  "worst_overhangs": [
    { "index": 7, "area": 95.0, "angle_deg": 90.0 },
    { "index": 4, "area": 55.2, "angle_deg": 60.0 }
  ]
}
```

**Tips:**
- Most FDM printers handle up to 45 degrees without supports. Increase `max_angle` if you have good part cooling.
- Use `suggest_orientation` to find a rotation that minimizes overhangs.
- `worst_overhangs` lists up to 10 faces, steepest first. `index` is the face's position in the model's face list.
- Short flat spans (bridges) are reported as 90-degree overhangs even though they often print without support.

---

[Back to Tool Index](../README.md)
