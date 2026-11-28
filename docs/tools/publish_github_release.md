<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# `publish_github_release`

**Category:** Publishing

Upload model files to GitHub Releases as release assets.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `name` | string | Yes | — | Model name (must exist in current session) |
| `repo` | string | Yes | — | GitHub repo in `owner/repo` format |
| `tag` | string | Yes | — | Release tag (e.g. `v1.0.0`) |
| `description` | string | No | `""` | Release description/notes |
| `formats` | list | No | `["stl", "step"]` | Formats to upload: `stl`, `step`, `3mf` |
| `draft` | bool | No | `false` | Create as draft release |

**Authentication:** Uses `gh` CLI (preferred) or `GITHUB_TOKEN` environment variable.

**Example:**
```
publish_github_release(
    name="bracket",
    repo="brs077/my-models",
    tag="bracket-v1.0",
    description="Wall-mount bracket, 3mm thick"
)
```

**Response:**
```json
{
  "success": true,
  "method": "gh_cli",
  "release_url": "https://github.com/brs077/my-models/releases/tag/bracket-v1.0",
  "tag": "bracket-v1.0",
  "repo": "brs077/my-models",
  "files_uploaded": ["bracket.stl", "bracket.step"]
}
```

---

[Back to Tool Index](../README.md)
