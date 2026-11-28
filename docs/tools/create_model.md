<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `create_model`

**Category:** Core Tools

Execute build123d Python code to create a 3D model. Automatically exports STL and STEP files on success.

Your code must assign the final shape to a variable called `result`. The import `from build123d import *` is auto-prepended if not already present. `result` may also be a builder (e.g. the `BuildPart` object itself); anything that is not a shape is an error. Reusing a name replaces that model.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name for the model: letters, digits, `_`, `-`, `.` (used to reference it in other tools and for file names) |
| `code` | string | *required* | build123d Python code. Must assign final shape to `result` |

**Example usage:**

```json
{
  "name": "create_model",
  "arguments": {
    "name": "bracket",
    "code": "with BuildPart() as p:\n    Box(40, 20, 5)\n    with Locations((0, 0, 2.5)):\n        Cylinder(4, 10)\nresult = p.part"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "bracket",
  "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] },
  "volume": 4251.327,
  "outputs": {
    "stl": "/path/to/outputs/bracket/bracket.stl",
    "step": "/path/to/outputs/bracket/bracket.step"
  }
}
```

**Tips:**
- Always assign your final geometry to `result`.
- You can use any build123d API: `BuildPart`, `BuildSketch`, `extrude`, `fillet`, `chamfer`, etc.
- Helper functions are fine: code runs in a single namespace, so functions you define can use the build123d imports.
- If your code raises, the response points at the failing line of *your* code instead of a traceback:
  ```json
  { "success": false, "error": "AttributeError: 'Box' object has no attribute 'nope'", "line": 2, "code_line": "result = x.nope()" }
  ```

---

[Back to Tool Index](../README.md)
