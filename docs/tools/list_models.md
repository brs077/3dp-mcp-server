<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `list_models`

**Category:** Core Tools

List all models currently loaded in the server session, with bounding box and volume for each.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| *(none)* | | | |

**Example usage:**

```json
{
  "name": "list_models",
  "arguments": {}
}
```

**Example response:**

```json
{
  "models": [
    { "name": "bracket", "bbox": { "min": [-20.0, -10.0, -2.5], "max": [20.0, 10.0, 7.5], "size": [40.0, 20.0, 10.0] }, "volume": 4251.327 },
    { "name": "knob", "bbox": { "min": [-12.5, -12.5, 0.0], "max": [12.5, 12.5, 12.0], "size": [25.0, 25.0, 12.0] }, "volume": 3100.0 }
  ]
}
```

---

[Back to Tool Index](../README.md)
