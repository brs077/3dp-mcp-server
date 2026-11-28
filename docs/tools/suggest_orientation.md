<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `suggest_orientation`

**Category:** Analysis & Export

Automatically evaluate print orientations and rank them. Tests the 6 axis-aligned orientations (each side of the bounding box on the bed) and scores each by overhang area, bed contact area, and build height. **Lower score is better.**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |

**Example usage:**

```json
{
  "name": "suggest_orientation",
  "arguments": {
    "name": "bracket"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket",
  "best": { "rotation": [180, 0, 0], "overhang_area": 0.0, "bed_contact_area": 1200.0, "height_mm": 25.0, "score": -2387.5 },
  "top_candidates": [
    { "rotation": [180, 0, 0], "overhang_area": 0.0, "bed_contact_area": 1200.0, "height_mm": 25.0, "score": -2387.5 },
    { "rotation": [90, 0, 0], "overhang_area": 0.0, "bed_contact_area": 600.0, "height_mm": 20.0, "score": -1190.0 },
    { "rotation": [0, 0, 0], "overhang_area": 800.0, "bed_contact_area": 400.0, "height_mm": 25.0, "score": 12.5 }
  ]
}
```

**Tips:**
- After choosing an orientation, apply it with `transform_model`: `[{"rotate": <rotation>}, {"place_on_bed": true}]`.
- `top_candidates` contains all 6 orientations, best first (shortened above). Score = overhang area - 2 x bed contact area + 0.5 x height.
- Only axis-aligned orientations are tested; a part that prints best tilted will not be found.
- Lower overhang area and greater bed contact generally mean better print quality and less wasted support material.

---

[Back to Tool Index](../README.md)
