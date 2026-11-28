<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `publish_cults3d`

**Category:** Publishing

Create a listing on Cults3D via their GraphQL API.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Creation title on Cults3D |
| `description` | string | No | `""` | Creation description (HTML allowed) |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `license` | string | No | `"creative_commons_attribution"` | License type |
| `free` | bool | No | `true` | Publish as free model |
| `price_cents` | int | No | `0` | Price in cents (if `free=false`) |

**Authentication:** Requires `CULTS3D_API_KEY` environment variable (from https://cults3d.com/en/pages/api).

**Note:** Cults3D does not support direct file upload via API. The listing is created as a draft — you must upload files through their web interface.

**Example:**
```
publish_cults3d(
    name="bracket",
    title="Adjustable Wall Bracket",
    tags='["bracket", "wall mount", "functional"]',
    free=true
)
```

**Response:**
```json
{
  "success": true,
  "creation_id": "abc123",
  "creation_url": "https://cults3d.com/en/3d-model/...",
  "slug": "adjustable-wall-bracket",
  "title": "Adjustable Wall Bracket",
  "status": "draft",
  "stl_path": "/path/to/outputs/bracket/bracket.stl",
  "note": "Created as draft. Cults3D requires file upload through their web interface or hosting files at a public URL. Upload the STL file manually at the creation URL."
}
```

**Tips:**
- All publishing tools default to draft/WIP status for safety — review on the platform before going live.
- The model is re-exported at publish time, so the uploaded file always matches the model as it is now.
- GitHub Releases is the most reliable option (no OAuth flow, works with `gh` CLI or a PAT).
- Platforms without APIs (Printables, MakerWorld, Thangs) require manual upload — use `export_model` to get the files.

---

[Back to Tool Index](../README.md)
