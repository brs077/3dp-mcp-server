# Changelog

## 2.0.0

Version 2.0 makes the server work again with current dependencies, fixes tools that returned wrong geometry, and adds a rendered preview so Claude can see what it built.

### Breaking changes

- **Side names are unified.** `front`/`back` now mean −Y/+Y in `add_text`, `shell_model`, and `split_model_by_color`, matching the preview and drawing views. In 1.x these three tools treated `front` as +Y.
- **Requires `mcp` 2.x and `build123d` 0.13.x.** Versions are capped in `pyproject.toml`. `mcp` 2.0 renamed `FastMCP`, which stopped 1.x from starting at all (#8).

Smaller behaviour changes:

- `create_threaded_hole` measures depth from the hole's opening.
- `create_hinge` also produces a pin.
- `create_gear` needs `bd_warehouse` and no longer falls back to an approximate shape.
- Model names are restricted to letters, digits, `_`, `-` and `.`.
- The `parametric-components` skill is replaced by `design-enclosure` and `design-mating-parts`.

### New tools (45 in total)

- `render_preview` — shaded PNG of the model, returned to Claude as an image
- `fillet_model`, `chamfer_model` — round or bevel edges of an existing model
- `set_printer` — printer presets or a custom build volume
- `delete_model` — free memory in long sessions

### Fixed

- Tools that failed on every call with current `build123d`: `transform_model`, `shell_model`, `section_view`, `export_drawing`, 3MF export, and `convert_format`
- The package could not be installed on Linux (`pyproject.toml` named a README file that only matched on case-insensitive file systems)
- Overhang detection was inverted; `suggest_orientation` was scoring on the wrong data
- Geometry that reported success but was wrong: threaded holes at half depth, enclosure vents and holes that did not go through, hinge leaves that overlapped, a colour split that did not split, debossed text that cut nothing, sideways text on side faces
- Mechanical parts: button-head, pan-head and low-profile screws, flanged nuts, washers and lapped flanges failed with their default settings
- `estimate_print` could report more filament than the model's volume and gave unrealistic times
- Helper functions in `create_model` code, STL imports with zero volume, splitting a model away from the origin

### Improved

- `analyze_printability` measures minimum wall thickness and checks fit against the selected printer
- `create_thread` can produce a printable rod or sleeve (`solid_body`), not just the loose thread ridge
- List and object parameters accept native JSON values as well as JSON strings
- `transform_model` has a `place_on_bed` operation
- Errors in model code report the failing line; unavailable fastener and bearing sizes list the available ones
- QR labels build in about a second instead of a minute
- The server sends usage instructions to MCP clients and marks read-only, destructive, and publishing tools with annotations
- Seven workflow skills ship with the plugin: `design-model`, `design-enclosure`, `design-mating-parts`, `mechanical-parts`, `modify-model`, `print-prep`, `publish-model`
- The test suite (255 tests) exercises every tool against real geometry and checks the skills and docs against the server

### Upgrading

Pull, then run `make install` (or re-run `setup.sh`). The search and publish tools have not been verified against the live services in this release; they are covered by mocked tests only.
