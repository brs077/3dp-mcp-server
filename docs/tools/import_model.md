<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `import_model`

**Category:** Transform & Combine

Import an external 3D model file into the server session. Supports STL, 3MF, STEP and BREP. Closed meshes (STL/3MF) are imported as solids, so volume, print estimates and boolean operations work on them.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name to assign to the imported model |
| `file_path` | string | *required* | Absolute path to the file (`.stl`, `.3mf`, `.step`, `.stp`, or `.brep`) |

**Example usage:**

```json
{
  "name": "import_model",
  "arguments": {
    "name": "housing",
    "file_path": "/Users/bryan/models/housing.step"
  }
}
```

**Example response:**

```json
{
  "success": true,
  "name": "housing",
  "file": "/Users/bryan/models/housing.step",
  "bbox": { "min": [-40.0, -30.0, 0.0], "max": [40.0, 30.0, 35.0], "size": [80.0, 60.0, 35.0] },
  "volume": 52400.0
}
```

**Tips:**
- A path that does not exist returns `{"success": false, "error": "File not found: <path>"}`.

---

[Back to Tool Index](../README.md)
