---
name: design-enclosure
description: Design a 3D-printable enclosure, case, or project box with a lid for a circuit board or other hardware using the 3dp-mcp-server tools. Use when the user asks for a case, box, housing, or enclosure for electronics such as a Raspberry Pi, Arduino, ESP32, sensor, or PCB.
---

# Design an enclosure

## 1. Get the real dimensions

You need the board's length, width, and tallest component height, the mounting hole
positions and size, and where each connector sits (which edge, offset along it,
width and height). Ask for measurements or a datasheet; do not guess connector
positions.

Interior size = board size plus clearance:

- 1–2 mm per side around the board
- 3–5 mm below the board for standoffs and solder joints
- 2 mm or more above the tallest component

## 2. Generate the shell

```
create_enclosure(name, inner_width, inner_depth, inner_height,
                 wall=2.0, lid_type="snap", features=["vent_slots", "cable_hole"])
```

This creates two models, `<name>_body` and `<name>_lid`.

- `inner_width` is X, `inner_depth` is Y, `inner_height` is Z. The body's floor is
  at Z=0, its inside floor at Z=`wall`, and it is centred on X=0, Y=0.
- `lid_type="snap"` gives a friction-fit lid with an alignment ridge (0.2 mm
  clearance); it holds by friction only. `lid_type="screw"` gives a flat lid with
  four M2.5 clearance holes and adds the corner posts automatically.
- Features: `"vent_slots"` cut the back wall (+Y), `"cable_hole"` is a 6 mm hole in
  the front wall (−Y), `"screw_posts"` adds four corner posts that reach the lid,
  with pilot holes for self-tapping M2.5 screws (about 8 mm long for a 2 mm lid).
- The corner posts take 7 mm out of each interior corner. Add that to the interior
  size if the board has to sit between them.

Use 2 mm walls for small boxes and 2.5–3 mm above roughly 120 mm on a side.

## 3. Add what the generator does not

Connector cutouts, standoffs, and mounting ears are added with ordinary modelling:

1. Build a cutter with `create_model`, positioned in the body's coordinates and
   longer than the wall is thick:
   ```python
   # USB-C opening in the right wall (+X) of a 60 x 40 interior with 2 mm walls
   result = Pos(31, 5, 2 + 4 + 1.6) * Box(6, 9.5, 3.6)
   ```
2. `combine_models("case_body_v2", "case_body", "usb_cut", "subtract")`.
3. Standoffs: create cylinders with `create_model`, `combine_models(..., "union")`,
   then `create_threaded_hole` at the top of each standoff. Use `insert=True` for
   heat-set inserts when the lid will be opened often.

Leave 0.3–0.5 mm around connectors; a tight cutout that looks fine in CAD will
bind once printed.

## 4. Check both parts

- `render_preview` on the body with `["iso", "iso_back", "top"]` — confirm every
  cutout goes through the wall and lines up with its connector.
- `section_view` through a standoff or cutout if you need to confirm depths.
- `analyze_printability` on body **and** lid.

Print orientation: the body prints open side up as modelled. The lid is modelled
outer face down with its ridge pointing up, which is also how it prints. Neither
needs supports unless you added side cutouts wider than about 20 mm.

To check the fit, flip the lid and place it on the body, then intersect:
`transform_model("lid_closed", "<name>_lid", [{"rotate": [180, 0, 0]}, {"translate": [0, 0, H]}])`
where `H` is the body's bounding-box top plus the wall thickness, then
`combine_models("fit", "<name>_body", "lid_closed", "intersect")` should report a
volume of 0.

## 5. Hand over

Export both parts (`export_model` on the final body and lid names), give the
interior and exterior dimensions, the screw or insert sizes needed, and suggest
printing the lid first as a quick fit test.
