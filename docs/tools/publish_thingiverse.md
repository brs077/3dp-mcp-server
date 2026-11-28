<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `publish_thingiverse`

**Category:** Publishing

Create a Thing on Thingiverse and upload the STL file.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Thing title on Thingiverse |
| `description` | string | No | `""` | Thing description (supports markdown) |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `category` | string | No | `"3D Printing"` | Thingiverse category name |
| `is_wip` | bool | No | `true` | Publish as work-in-progress |

**Authentication:** Requires `THINGIVERSE_TOKEN` environment variable (OAuth access token from https://www.thingiverse.com/developers).

**Example:**
```
publish_thingiverse(
    name="organizer",
    title="Desk Organizer with Pen Holder",
    tags='["organizer", "desk", "office"]'
)
```

**Response:**
```json
{
  "success": true,
  "thing_id": 12345678,
  "thing_url": "https://www.thingiverse.com/thing:12345678",
  "title": "Desk Organizer with Pen Holder",
  "file_uploaded": "organizer.stl",
  "is_wip": true,
  "note": "Published as WIP. Edit on Thingiverse to add images and finalize."
}
```

---

[Back to Tool Index](../README.md)
