<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_thread`

**Category:** Mechanical Parts

Create real 3D thread geometry: ISO metric, ACME, metric trapezoidal, or plastic bottle threads.

By default the result is the thread ridge alone (a set of loose helix segments) meant to be fused onto your own part. With `solid_body` it is a printable piece: a threaded rod for an external thread, or a threaded sleeve with a 3mm wall for an internal one.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model |
| `thread_type` | string | `"iso"` | `"iso"`, `"acme"`, `"metric_trapezoidal"`, or `"plastic_bottle"` |
| `major_diameter` | float | `10.0` | Major diameter in mm (`iso` only) |
| `pitch` | float | `1.5` | Thread pitch in mm (`iso` only) |
| `length` | float | `20.0` | Thread length in mm (not used for `plastic_bottle`) |
| `external` | bool | `true` | `true` = male/bolt thread, `false` = female/nut thread |
| `hand` | string | `"right"` | `"right"` or `"left"` |
| `end_finishes` | list | `["fade", "square"]` | Finish at the start and end: `"raw"`, `"square"`, `"fade"`, `"chamfer"` |
| `size` | string | `""` | Required for `acme` (`"3/8"`), `metric_trapezoidal` (`"10x2"`) and `plastic_bottle` (`"L38SP400"`) |
| `manufacturing_compensation` | float | `0.0` | FDM compensation in mm (`plastic_bottle` only; try `0.2`) |
| `solid_body` | bool | `false` | Add the rod (external) or 3mm-wall sleeve (internal) the thread sits on |

**Example usage:**

```json
{
  "name": "create_thread",
  "arguments": {
    "name": "m10_rod",
    "thread_type": "iso",
    "major_diameter": 10,
    "pitch": 1.5,
    "length": 20,
    "external": true,
    "solid_body": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "m10_rod",
  "thread_type": "iso",
  "external": true,
  "hand": "right",
  "solid_body": true,
  "root_diameter_mm": 8.376,
  "apex_diameter_mm": 10.0,
  "bbox": { "min": [-5.0, -5.0, 0.0], "max": [5.0, 5.0, 21.313], "size": [10.0, 10.0, 21.313] },
  "volume": 1376.404,
  "outputs": {
    "stl": "/path/to/outputs/m10_rod/m10_rod.stl",
    "step": "/path/to/outputs/m10_rod/m10_rod.step"
  }
}
```

**Tips:**
- `root_diameter_mm` and `apex_diameter_mm` let you model a matching rod or bore. For an internal thread, cut a bore of the root diameter and union the sleeve or ridge into it with `combine_models`.
- The thread starts at Z=0 and runs up +Z, which is also the right print orientation.
- M8 and larger print well at 0.2mm layers. Below M6, use `create_threaded_hole` with a real screw or heat-set insert.
- For a printed nut on a printed bolt, make the internal thread's `major_diameter` 0.3-0.4mm larger than the external one.

---

[Back to Tool Index](../README.md)
