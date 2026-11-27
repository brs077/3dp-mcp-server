<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `publish_myminifactory`

**Category:** Publishing

Create an object on MyMiniFactory and upload the STL file.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `title` | string | Yes | — | Object title on MyMiniFactory |
| `description` | string | No | `""` | Object description |
| `tags` | list | No | `["3dprinting"]` | List of tags |
| `category_id` | int | No | `0` | MyMiniFactory category ID |

**Authentication:** Requires `MYMINIFACTORY_TOKEN` environment variable (OAuth access token from https://www.myminifactory.com/api-documentation).

**Example:**
```
publish_myminifactory(
    name="gear_20t",
    title="20-Tooth Spur Gear Module 1",
    tags='["gear", "mechanical"]'
)
```

**Response:**
```json
{
  "success": true,
  "object_id": 987654,
  "object_url": "https://www.myminifactory.com/object/3d-print-987654",
  "title": "20-Tooth Spur Gear Module 1",
  "file_uploaded": "gear_20t.stl",
  "status": "draft",
  "note": "Published as draft. Visit MyMiniFactory to add images, set category, and publish."
}
```

---

[Back to Tool Index](../README.md)
