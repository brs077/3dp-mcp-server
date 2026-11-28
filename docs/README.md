<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->

# 3DP MCP Server — Tool Reference

Documentation for all 45 MCP tools provided by `3dp-mcp-server`. Each tool has its own page with parameters, examples, and tips. The same content is available on one page in [TOOLS.md](../TOOLS.md).

## Conventions

- Every tool returns a JSON string. Failures return `{"success": false, "error": "..."}` (plus a `traceback` for unexpected errors).
- **Sides are named the same way everywhere** (text faces, open faces, color slabs, preview and drawing views): `top`/`bottom` = +Z/-Z, `front`/`back` = -Y/+Y, `right`/`left` = +X/-X. The `"front"` view looks at the `"front"` face.
- **List and object parameters** (`operations`, `position`, `open_faces`, `plane`, `views`, `model_names`, `features`, `assignments`, `params`, `size`, `formats`, `tags`, `build_volume`) take native JSON values. A JSON string of the same value (e.g. `"[\"top\"]"`) is still accepted.
- **Model names** are 1-64 characters of letters, digits, `_`, `-` and `.`, starting with a letter or digit. Anything else is rejected, because names become directory names.
- The server also sends a short usage guide to MCP clients on connect, and marks its read-only, destructive (`delete_model`) and publishing tools with MCP annotations.
- `bbox` is always `{"min": [x, y, z], "max": [x, y, z], "size": [x, y, z]}` in mm; `volume` is in mm3.
- Files are written to `outputs/<name>/` (for example `outputs/bracket/bracket.stl`).

## Core Tools

| Tool | Description |
|------|-------------|
| [create_model](tools/create_model.md) | Execute build123d Python code to create a 3D model. |
| [export_model](tools/export_model.md) | Export a previously created model to a specific file format. |
| [measure_model](tools/measure_model.md) | Return precise measurements for a model including bounding box, volume, surface area, and topology counts. |
| [analyze_printability](tools/analyze_printability.md) | Check whether a model is suitable for FDM 3D printing on the active printer profile. |
| [list_models](tools/list_models.md) | List all models currently loaded in the server session, with bounding box and volume for each. |
| [get_model_code](tools/get_model_code.md) | Retrieve the build123d source code that was used to create a model. |
| [delete_model](tools/delete_model.md) | Remove a model from the session to free memory, optionally deleting its exported files. |
| [set_printer](tools/set_printer.md) | Show or change the printer profile that `analyze_printability` checks build-volume fit against. |

## Transform & Combine

| Tool | Description |
|------|-------------|
| [transform_model](tools/transform_model.md) | Apply spatial transformations to a model. |
| [combine_models](tools/combine_models.md) | Perform a Boolean operation between two models. |
| [import_model](tools/import_model.md) | Import an external 3D model file into the server session. |

## Modification

| Tool | Description |
|------|-------------|
| [shell_model](tools/shell_model.md) | Hollow out a solid model, optionally removing faces to create openings. |
| [split_model](tools/split_model.md) | Split a model along a plane into two halves. |
| [add_text](tools/add_text.md) | Emboss (raised) or deboss (cut into) text on a face of a model. |
| [create_threaded_hole](tools/create_threaded_hole.md) | Add a threaded hole (tap drill or heat-set insert) to a model. |
| [fillet_model](tools/fillet_model.md) | Round the edges of a model. |
| [chamfer_model](tools/chamfer_model.md) | Bevel the edges of a model. |

## Analysis & Export

| Tool | Description |
|------|-------------|
| [estimate_print](tools/estimate_print.md) | Estimate print material usage, weight, filament length, cost, and print time for a model. |
| [analyze_overhangs](tools/analyze_overhangs.md) | Identify faces that overhang beyond a given angle threshold, which may need support material when printing. |
| [suggest_orientation](tools/suggest_orientation.md) | Automatically evaluate print orientations and rank them. |
| [section_view](tools/section_view.md) | Generate a 2D cross-section of a model at a given plane, exported as an SVG file. |
| [export_drawing](tools/export_drawing.md) | Generate a multi-view technical drawing as an SVG. |
| [render_preview](tools/render_preview.md) | Render a shaded PNG preview of a model so its shape can be checked visually. |
| [split_model_by_color](tools/split_model_by_color.md) | Split a model into separate STL files for multi-material/multi-color printing (e.g., Bambu Studio AMS). |

## Utility

| Tool | Description |
|------|-------------|
| [shrinkage_compensation](tools/shrinkage_compensation.md) | Scale a model to compensate for material shrinkage after printing. |
| [pack_models](tools/pack_models.md) | Arrange multiple models on the XY build plane with padding between them, aligning all bases to Z=0. |
| [convert_format](tools/convert_format.md) | Convert a 3D file between formats without storing it as a model in the server. |

## Parametric Components

| Tool | Description |
|------|-------------|
| [create_enclosure](tools/create_enclosure.md) | Generate a parametric two-part enclosure (body + lid) with optional features. |
| [create_gear](tools/create_gear.md) | Generate an involute spur gear using the bd_warehouse library. |
| [create_snap_fit](tools/create_snap_fit.md) | Generate a cantilever snap-fit clip for joining two parts. |
| [create_hinge](tools/create_hinge.md) | Generate a pin hinge. |
| [create_dovetail](tools/create_dovetail.md) | Generate a dovetail joint (male or female half) for interlocking two parts. |
| [generate_label](tools/generate_label.md) | Create a flat label plate with embossed text, optionally including a QR code. |

## Mechanical Parts

| Tool | Description |
|------|-------------|
| [create_thread](tools/create_thread.md) | Create real 3D thread geometry: ISO metric, ACME, metric trapezoidal, or plastic bottle threads. |
| [create_fastener](tools/create_fastener.md) | Create a screw, nut, washer, or heat-set insert with accurate geometry, to print or to design pockets and clearances around. |
| [create_bearing](tools/create_bearing.md) | Create a model of a standard bearing, for designing housings and checking fits. |
| [create_sprocket](tools/create_sprocket.md) | Create a chain sprocket. |
| [create_flange](tools/create_flange.md) | Create an ASME B16.5 pipe flange. |
| [create_pipe](tools/create_pipe.md) | Create a plain pipe or tube section, centred on the origin with its axis along Z. |
| [create_openbuilds_part](tools/create_openbuilds_part.md) | Create OpenBuilds linear-motion parts as reference models for designing brackets, mounts and jigs. |

## Community

| Tool | Description |
|------|-------------|
| [search_models](tools/search_models.md) | Search for publicly shared 3D models on Thingiverse. |

## Publishing

| Tool | Description |
|------|-------------|
| [publish_github_release](tools/publish_github_release.md) | Upload model files to GitHub Releases as release assets. |
| [publish_thingiverse](tools/publish_thingiverse.md) | Create a Thing on Thingiverse and upload the STL file. |
| [publish_myminifactory](tools/publish_myminifactory.md) | Create an object on MyMiniFactory and upload the STL file. |
| [publish_cults3d](tools/publish_cults3d.md) | Create a listing on Cults3D via their GraphQL API. |
