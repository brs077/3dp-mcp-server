<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `convert_format`

**Category:** Utility

Convert a 3D file between formats without storing it as a model in the server. Pure file-to-file conversion.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `input_path` | string | *required* | Absolute path to the input file |
| `output_path` | string | *required* | Absolute path for the output file |

**Supported formats (input and output):** `.stl`, `.3mf`, `.step` / `.stp`, `.brep`

**Example usage:**

```json
{
  "name": "convert_format",
  "arguments": {
    "input_path": "/Users/bryan/models/part.step",
    "output_path": "/Users/bryan/models/part.3mf"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "input": "/Users/bryan/models/part.step",
  "output": "/Users/bryan/models/part.3mf",
  "input_format": ".step",
  "output_format": ".3mf"
}
```

---

[Back to Tool Index](../README.md)
