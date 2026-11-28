<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `export_model`

**Category:** Core Tools

Export a previously created model to a specific file format.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of an existing model |
| `format` | string | `"stl"` | Export format: `"stl"`, `"step"`, or `"3mf"` |

**Example usage:**

```json
{
  "name": "export_model",
  "arguments": {
    "name": "bracket",
    "format": "step"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "path": "/path/to/outputs/bracket/bracket.step"
}
```

---

[Back to Tool Index](../README.md)
