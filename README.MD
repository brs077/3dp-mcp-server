# 3DP MCP Server

MCP server that gives Claude the ability to create 3D-printable CAD models using build123d. Outputs STL, STEP, and 3MF files ready for slicing in Bambu Studio, OrcaSlicer, or PrusaSlicer.

**Version 2.0.0** — see [What's new in 2.0](#whats-new-in-20), including two breaking changes.

With it, Claude can:

- model a part from a description, then look at a rendered preview of the result
- check printability: measured wall thickness, overhangs, fit on your printer's bed
- pick a print orientation, split or pack parts, and estimate filament, cost, and time
- generate enclosures, hinges, gears, dovetails, snap-fits, threaded holes, and labels
- import and modify existing STL, 3MF, and STEP files
- publish to GitHub Releases, Thingiverse, MyMiniFactory, or Cults3D

## Quick Setup

### macOS

```bash
git clone https://github.com/brs077/3dp-mcp-server.git
cd 3dp-mcp-server
bash setup.sh
```

### Windows 11

**Option A** — Double-click `setup.bat` in File Explorer.

**Option B** — Run from PowerShell:

```powershell
git clone https://github.com/brs077/3dp-mcp-server.git
cd 3dp-mcp-server
powershell -ExecutionPolicy Bypass -File setup.ps1
```

That's it. Start a new Claude Code session and ask it to create a model.

Upgrading from 1.x: pull, then re-run the setup script. It reinstalls the dependencies at the versions 2.0 needs (`mcp` 2.x, `build123d` 0.13.x).

## What's new in 2.0

**Breaking changes**

- **Side names are unified.** `front`/`back` now mean −Y/+Y in `add_text`, `shell_model`, and `split_model_by_color`, matching the preview and drawing views. In 1.x these three tools treated `front` as +Y.
- **Requires `mcp` 2.x and `build123d` 0.13.x.** Versions are capped in `requirements.txt`.

Smaller behaviour changes: `create_threaded_hole` measures depth from the hole's opening; `create_hinge` also produces a pin; `create_gear` needs `bd_warehouse` and no longer falls back to an approximate shape; model names are restricted to letters, digits, `_`, `-` and `.`.

**New tools**

- `render_preview` — shaded PNG of the model, returned to Claude as an image
- `fillet_model`, `chamfer_model` — round or bevel edges of an existing model
- `set_printer` — printer presets or a custom build volume
- `delete_model` — free memory in long sessions

**Fixed**

- Six tools that failed on every call with current `build123d`: `transform_model`, `shell_model`, `section_view`, `export_drawing`, 3MF export, and `convert_format`
- Overhang detection was inverted; `suggest_orientation` was scoring on the wrong data
- Geometry that reported success but was wrong: threaded holes at half depth, enclosure vents and holes that did not go through, hinge leaves that overlapped, a colour split that did not split, debossed text that cut nothing, sideways text on side faces
- `estimate_print` could report more filament than the model's volume and gave unrealistic times
- Helper functions in `create_model` code, STL imports with zero volume, splitting a model away from the origin

**Improved**

- `analyze_printability` measures minimum wall thickness and checks fit against the selected printer
- List and object parameters accept native JSON values as well as JSON strings
- `transform_model` has a `place_on_bed` operation
- Errors in model code report the failing line
- QR labels build in about a second instead of a minute
- A test suite covers every tool except the network calls of search and publish

## Skills

Six workflow skills in `.claude/skills/` guide Claude through common jobs. They load automatically when Claude Code is run inside this repository; copy the folders to `~/.claude/skills/` to use them everywhere.

| Skill | Use it for |
|-------|------------|
| `design-printable-part` | Modelling a new part: write, preview, check, fix, export |
| `design-enclosure` | Cases and project boxes for boards and electronics |
| `design-mating-parts` | Joints, clearances, fasteners, hinges, gears |
| `remix-existing-model` | Importing and modifying STL, 3MF, or STEP files |
| `prepare-print` | Orientation, supports, bed fit, packing, multi-colour, estimates |
| `publish-model` | Sharing a finished model |

## Tools (38)

### Core
| Tool | Description |
|------|-------------|
| `create_model` | Execute build123d code (helper functions allowed), auto-exports STL + STEP; errors point at the failing line |
| `export_model` | Export to STL, STEP, or 3MF |
| `measure_model` | Bounding box, volume, face/edge counts |
| `analyze_printability` | Geometry validity, measured minimum wall thickness, build volume fit for the active printer, warnings for unconnected solids |
| `list_models` | List all models in current session |
| `get_model_code` | Retrieve the code used to create a model |
| `delete_model` | Remove a model from the session, optionally with its files |
| `set_printer` | Show or change the printer profile (build volume) used for fit checks |

### Transform & Combine
| Tool | Description |
|------|-------------|
| `transform_model` | Scale, rotate, mirror, translate, or place a model on the bed |
| `combine_models` | Boolean union, subtract, or intersect two models |
| `import_model` | Import an STL, 3MF, STEP, or BREP file from disk |

### Modification
| Tool | Description |
|------|-------------|
| `shell_model` | Hollow out a model with optional open faces |
| `split_model` | Split a model along a plane or at any axis offset |
| `add_text` | Emboss or deboss upright text onto any side of a model |
| `create_threaded_hole` | Add threaded or heat-set insert holes (M2–M10) in any axis direction |
| `fillet_model` | Round all, top, bottom, vertical, or horizontal edges |
| `chamfer_model` | Bevel all, top, bottom, vertical, or horizontal edges |

### Analysis & Export
| Tool | Description |
|------|-------------|
| `estimate_print` | Rough estimate of filament usage, weight, cost, and print time |
| `analyze_overhangs` | Find overhang faces needing support material |
| `suggest_orientation` | Rank the 6 axis-aligned print orientations |
| `section_view` | Generate 2D cross-section as SVG |
| `export_drawing` | Multi-view 2D technical drawing as SVG, hidden lines dashed |
| `render_preview` | Shaded PNG preview from one or more views, returned as an image |
| `split_model_by_color` | Split into per-filament STLs (surface slabs + rest) for multi-color printing |

### Utility
| Tool | Description |
|------|-------------|
| `shrinkage_compensation` | Scale model to compensate for material shrinkage |
| `pack_models` | Arrange models on build plate for batch printing |
| `convert_format` | Convert between STL, STEP, 3MF, BREP |

### Parametric Components
| Tool | Description |
|------|-------------|
| `create_enclosure` | Electronics enclosure with friction-fit or screw lid (M2.5 posts), vents, cable hole |
| `create_gear` | Involute spur gear (via bd_warehouse) |
| `create_snap_fit` | Cantilever snap-fit joints |
| `create_hinge` | Pin hinge: two leaves and a pin, with clearances |
| `create_dovetail` | Male or female dovetail joints |
| `generate_label` | 3D-printable label with auto-fitted text and optional QR code |

### Community
| Tool | Description |
|------|-------------|
| `search_models` | Search Thingiverse for 3D models |

### Publishing
| Tool | Description |
|------|-------------|
| `publish_github_release` | Upload STL/STEP/3MF to GitHub Releases (via `gh` CLI or API) |
| `publish_thingiverse` | Create a Thing and upload STL to Thingiverse |
| `publish_myminifactory` | Create object and upload STL to MyMiniFactory |
| `publish_cults3d` | Create listing on Cults3D via GraphQL API |

See [TOOLS.md](TOOLS.md) for parameters, examples, and response formats, or [docs/](docs/README.md) for the same reference as one page per tool.

A few conventions hold across all tools:

- Sides are named the same way everywhere (text faces, open faces, color slabs, preview and drawing views): top/bottom = +Z/−Z, front/back = −Y/+Y, right/left = +X/−X.
- List and object parameters take native JSON values; a JSON string of the same value also works.
- Model names are 1–64 letters, digits, `_`, `-` or `.`, starting with a letter or digit.

The server sends a short usage guide to MCP clients when they connect, and marks its read-only, destructive, and publishing tools with MCP annotations so clients can treat them appropriately.

## Printer Profile

Build-volume checks default to the Bambu Lab X1C (256 x 256 x 256 mm). To use another printer, set the `THREEDP_PRINTER` environment variable to a preset (`bambu_x1c`, `bambu_p1s`, `bambu_a1`, `bambu_a1_mini`, `prusa_mk4`, `prusa_mini`, `ender3`, `voron_2.4_350`), or call the `set_printer` tool during a session — it also accepts a custom `[x, y, z]` build volume.

## Requirements

- Python 3.11+
- macOS (tested on Apple Silicon) or Windows 11
- Claude Code CLI
- Python dependencies are listed in `requirements.txt` with capped version ranges, so a new major release of `mcp` or `build123d` cannot break an install

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

`tests/test_tools.py` runs every tool except the network calls of the search and publish tools, which need credentials. `tests/test_skills.py` checks the skills in `.claude/skills/` against the server.

`TOOLS.md` is the source for the tool documentation. The per-tool pages under [`docs/`](docs/README.md) are generated from it; after editing `TOOLS.md`, run `python scripts/build_docs.py`. The tests fail if the two are out of step.

## Uninstall

### macOS

```bash
claude mcp remove 3dp-mcp-server -s user
rm -rf 3dp-mcp-server
```

### Windows

```powershell
claude mcp remove 3dp-mcp-server -s user
Remove-Item -Recurse -Force 3dp-mcp-server
```

## License

This project is licensed under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). You can use it personally and share it with attribution, but commercial use and redistribution of modified versions are not permitted.

Interested in collaborating or commercial licensing? [Open an issue](https://github.com/brs077/3dp-mcp-server/issues) to get in touch.
