---
name: remix-existing-model
description: Import and modify an existing STL, 3MF, or STEP file with the 3dp-mcp-server tools — resize, cut, hollow, add holes or text, combine with new geometry, or convert formats. Use when the user has a model file, a downloaded design, or wants to find one online and change it.
---

# Remix an existing model

## 1. Get the file in

- Already on disk: `import_model(name, "/absolute/path/part.stl")`. STL, 3MF, STEP
  and BREP are supported.
- Need to find one: `search_models(query)` searches Thingiverse (needs the
  `THINGIVERSE_API_KEY` environment variable). It returns links; the user
  downloads the file, then you import it.
- Only a format change is wanted: `convert_format(input_path, output_path)` does it
  directly without loading the model into the session.

Prefer STEP when the user has it. STEP keeps true faces and edges, so fillets,
face selection, and text placement work. An STL is a triangle mesh: booleans,
scaling, splitting and holes work, but `fillet_model`, `chamfer_model` and
`shell_model` usually fail or take very long, and every triangle counts as a face.

## 2. Understand what you imported

1. `measure_model(name)` — check the size. An STL has no units; if the bounding box
   is 25.4× too small or too large, the file was in inches. Fix with
   `transform_model(new, name, '{"scale": 25.4}')`.
2. `render_preview(name, '["iso", "iso_back", "top"]')` — find out which way is up
   and where the features are before cutting anything.
3. Note the bounding box `min`/`max`. Imported models are rarely centred on the
   origin, and every position you pass to another tool is in the model's own
   coordinates.

## 3. Modify

Each modification creates a **new** named model and leaves the source untouched,
so use a clear chain of names (`part`, `part_scaled`, `part_scaled_hole`).

| Goal | Tool |
|---|---|
| Resize, rotate, mirror, move | `transform_model(name, source, operations)` |
| Add or remove material | `create_model` for the new geometry, then `combine_models` (`union` / `subtract` / `intersect`) |
| Cut in two (too big for the bed, or to remove a section) | `split_model(name, source, plane, keep)` |
| Hollow out | `shell_model(name, source, thickness, open_faces)` |
| Screw holes | `create_threaded_hole` |
| Lettering | `add_text(name, source, text, face, font_size, depth, emboss=True/False)` |
| Soften edges (STEP sources) | `fillet_model`, `chamfer_model` |

`transform_model` operations are a JSON string — one dict or a list applied in
order — keyed by the operation name:

```
'[{"scale": 1.2}, {"rotate": [0, 0, 90]}, {"translate": [0, 0, 5]}]'
'{"scale": [1, 1, 1.5]}'      non-uniform
'{"mirror": "YZ"}'            XY, XZ or YZ
```

`split_model` planes: `"XY"`, `"XZ"`, `"YZ"` cut through the origin; use
`'{"axis": "Z", "offset": 42.5}'` to cut elsewhere. `keep="both"` produces
`<name>_above` and `<name>_below`.

## 4. Check and export

Re-run `render_preview` after each significant change — it is the only way to see
that a cut or hole landed where you meant. Then `analyze_printability`, and
`export_model(final_name, "stl" | "step" | "3mf")`. Modification tools do not
export on their own.

Use `delete_model` to drop intermediate models you no longer need in a long
session; large meshes use a lot of memory.

## Licensing

Downloaded models carry a licence. If the user plans to share or sell the remix,
remind them to check that the original licence allows derivatives (and commercial
use, if relevant) and to credit the original author.
