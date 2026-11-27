<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `delete_model`

**Category:** Core Tools

Remove a model from the session to free memory, optionally deleting its exported files.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | *required* | Name of the model to remove |
| `delete_files` | bool | `False` | Also delete the model's files under `outputs/<name>/` |

**Example usage:**

```json
{
  "name": "delete_model",
  "arguments": {
    "name": "bracket_draft",
    "delete_files": true
  }
}
```

**Example response:**

```json
{
  "success": true,
  "deleted": "bracket_draft",
  "files_deleted": true,
  "remaining": ["bracket"]
}
```

**Tips:**
- Tools that derive a new model (`transform_model`, `fillet_model`, ...) keep the source, so long sessions accumulate intermediates. Delete the ones you no longer need.

---

[Back to Tool Index](../README.md)
