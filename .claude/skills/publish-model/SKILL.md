---
name: publish-model
description: Publish a finished model from the 3dp-mcp-server session to GitHub Releases, Thingiverse, MyMiniFactory, or Cults3D, with a preview image and drawing. Use when the user asks to share, release, upload, or publish a model.
---

# Publish a model

Publishing creates something public under the user's account. **Confirm the
destination, title, and description with the user before calling any `publish_*`
tool**, and never publish to more places than they asked for.

## 1. Make sure it is ready

- `analyze_printability(name)` returns `PRINTABLE`, or the user has accepted the
  listed issues.
- The model is in its recommended print orientation (see the prepare-print skill).
- `render_preview(name, ["iso", "iso_back"])` — the PNG is saved in
  `outputs/<name>/` and makes a usable listing image.
- Optional: `export_drawing(name, ["front", "top", "right", "iso"])` for a
  multi-view outline SVG (it has no dimension annotations).

If the model is a remix of someone else's design, check that its licence allows
redistribution and credit the original in the description.

## 2. Write the listing

A useful description states what the part is for, its overall dimensions,
recommended material, layer height, infill, whether supports are needed, and any
hardware required (screws, inserts, pins). Get print figures from
`estimate_print`.

## 3. Publish

Each tool exports the current model itself, so you do not need to export first.

| Destination | Tool | Credentials | Notes |
|---|---|---|---|
| GitHub Releases | `publish_github_release(name, repo, tag, description, formats, draft)` | `gh` CLI logged in, or `GITHUB_TOKEN` | `repo` is `owner/repo`; `formats` is a list such as `["stl", "step", "3mf"]`. Use `draft=True` if the user wants to review it first. The tag must not already exist. |
| Thingiverse | `publish_thingiverse(name, title, description, tags, category, is_wip)` | `THINGIVERSE_TOKEN` (OAuth access token) | Uploads the STL. `is_wip=True` (the default) keeps it marked work-in-progress. |
| MyMiniFactory | `publish_myminifactory(name, title, description, tags, category_id)` | `MYMINIFACTORY_TOKEN` | Created as a draft; the user adds images and publishes on the site. |
| Cults3D | `publish_cults3d(name, title, description, tags, license, free, price_cents)` | `CULTS3D_API_KEY` | Creates a draft listing only. The STL must be uploaded by hand at the returned URL. |

`tags` is a list: `["bracket", "raspberry-pi"]`.

Note that searching Thingiverse uses a different variable
(`THINGIVERSE_API_KEY`) from publishing to it (`THINGIVERSE_TOKEN`).

## 4. If it fails

- **Missing credentials** — the tool names the environment variable it needs. Tell
  the user how to set it; it has to be set in the environment the MCP server runs
  in, and the server restarted. Never ask the user to paste a token into the chat.
- **HTTP 401/403** — the token is wrong, expired, or lacks upload permission.
- **Anything else** — report the error text as returned. Do not retry in a loop:
  a retry after a partial success can create duplicate listings. Check the site
  first.

## 5. Report

Give the user the URL returned by the tool, what state the listing is in (draft,
work-in-progress, or live), and what is left for them to do by hand — usually
adding photos and, for Cults3D, the file itself.
