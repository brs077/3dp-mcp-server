---
name: print-prep
description: Get a finished model ready for the slicer with the 3dp-mcp-server tools — choose print orientation, check supports and bed fit, split oversized parts, arrange several parts on one plate, split for multi-colour, estimate filament, cost and time, and export. Use when the user asks how to print a model, whether it will fit, how much filament it needs, or wants print-ready files.
---

# Prepare a model for printing

## 1. Set the printer and check fit

`set_printer()` with no arguments shows the active profile and the presets
(`bambu_x1c`, `bambu_a1_mini`, `prusa_mk4`, `ender3`, …). Set a preset with
`set_printer("prusa_mk4")` or a custom bed with
`set_printer(build_volume=[300, 300, 400])`.

Then `analyze_printability(name)`. It reports whether the part fits as oriented,
fits only if rotated, or does not fit at all, plus the measured minimum wall.

## 2. Choose the orientation

`suggest_orientation(name)` scores the six axis-aligned orientations; the lowest
score is best. Apply it with:

```
transform_model("part_oriented", "part", [{"rotate": [rx, ry, rz]}, {"place_on_bed": true}])
```

The score only knows about overhang area, bed contact, and height. Override it
when:

- **Strength matters.** Parts are weakest between layers. A hook, clip, or tab
  must be printed so the layers run along it, even if that needs supports.
- **A surface must look good.** The face on the bed takes the plate's texture;
  supported faces are rough.
- **Holes must be round.** Print critical holes with their axis vertical.

After orienting, `analyze_overhangs("part_oriented")` lists what still needs
support. Angles are from vertical: 90° is a flat ceiling. Report the overhang
area so the user knows whether to enable supports in the slicer.

## 3. If it does not fit

Use `split_model(name, source_name, plane, keep="both")`, cutting at a flat,
featureless region (`{"axis": "X", "offset": 0}`). Add alignment between the halves — a pair
of `create_dovetail` joints, or matching holes for pins made with
`create_model` and `combine_models` — so the pieces can be glued squarely. See the
design-mating-parts skill for clearances.

## 4. Several parts on one plate

`pack_models("plate", ["part_a", "part_b", "part_c"], padding=5)` arranges them
and creates one combined model. Orient each part **before** packing. Check the
packed bounding box against the bed with `analyze_printability("plate")`; its
"separate solids" warning is expected for a plate.

## 5. Multi-colour

`split_model_by_color(name, source_name, assignments)` cuts the model into one STL per
filament. Each directional entry takes a slab `depth` mm thick from that side of
the bounding box; `"rest"` must come last and takes what is left:

```
[{"faces": "top", "filament": 1, "color": "#FF0000", "depth": 0.8},
 {"faces": "rest", "filament": 0, "color": "#FFFFFF"}]
```

A depth of 0.6–1.0 mm (3–5 layers) is enough for an opaque colour change. In Bambu
Studio the user imports all the STLs together as one object with multiple parts
and assigns a filament to each. For coloured lettering, cut the text with
`add_text(..., emboss=False)` first, model the letter fill separately, and export
the two bodies as separate files instead.

## 6. Estimate and export

`estimate_print(name, infill_percent, layer_height, material, cost_per_kg)` gives
filament weight, length, cost, and time. Say plainly that it is a rough estimate
(no supports, fixed two-perimeter shell); the slicer's number is authoritative.

| Material | Density | Shrinkage | Notes |
|---|---|---|---|
| PLA | 1.24 g/cm³ | 0.3% | Default; easiest to print |
| PETG | 1.27 g/cm³ | 0.4% | Tougher and more heat-resistant than PLA |
| ABS | 1.04 g/cm³ | 0.7% | Needs an enclosure |
| ASA | 1.07 g/cm³ | 0.5% | UV-resistant alternative to ABS |
| TPU | 1.21 g/cm³ | 0.5% | Flexible: gaskets, grips |
| Nylon | 1.14 g/cm³ | 1.5% | Strong; high shrinkage |

For ABS, ASA or Nylon parts that must be dimensionally accurate, apply
`shrinkage_compensation` before exporting.

Export with `export_model(name, "3mf")` for Bambu Studio / OrcaSlicer /
PrusaSlicer, or `"stl"` for anything else. Tell the user: the file path, the
orientation it is exported in, whether supports are needed, and the suggested
layer height and infill.
