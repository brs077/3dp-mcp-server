"""Shared constants for 3DP MCP Server."""

import os

from mcp.types import ToolAnnotations

MATERIAL_PROPERTIES = {
    "PLA": {"density": 1.24, "shrinkage": 0.003},
    "PETG": {"density": 1.27, "shrinkage": 0.004},
    "ABS": {"density": 1.04, "shrinkage": 0.007},
    "ASA": {"density": 1.07, "shrinkage": 0.005},
    "TPU": {"density": 1.21, "shrinkage": 0.005},
    "NYLON": {"density": 1.14, "shrinkage": 0.015},
}

ISO_THREAD_TABLE = {
    "M2": {"tap_drill": 1.6, "insert_drill": 3.2, "clearance_drill": 2.4},
    "M2.5": {"tap_drill": 2.05, "insert_drill": 3.5, "clearance_drill": 2.9},
    "M3": {"tap_drill": 2.5, "insert_drill": 4.0, "clearance_drill": 3.4},
    "M4": {"tap_drill": 3.3, "insert_drill": 5.0, "clearance_drill": 4.5},
    "M5": {"tap_drill": 4.2, "insert_drill": 6.0, "clearance_drill": 5.5},
    "M6": {"tap_drill": 5.0, "insert_drill": 7.0, "clearance_drill": 6.6},
    "M8": {"tap_drill": 6.8, "insert_drill": 9.5, "clearance_drill": 8.4},
    "M10": {"tap_drill": 8.5, "insert_drill": 12.0, "clearance_drill": 10.5},
}

# Build volumes in mm (X, Y, Z)
PRINTER_PROFILES = {
    "bambu_x1c": {"label": "Bambu Lab X1C", "build_volume": [256, 256, 256]},
    "bambu_p1s": {"label": "Bambu Lab P1S", "build_volume": [256, 256, 256]},
    "bambu_a1": {"label": "Bambu Lab A1", "build_volume": [256, 256, 256]},
    "bambu_a1_mini": {"label": "Bambu Lab A1 mini", "build_volume": [180, 180, 180]},
    "prusa_mk4": {"label": "Prusa MK4", "build_volume": [250, 210, 220]},
    "prusa_mini": {"label": "Prusa MINI+", "build_volume": [180, 180, 180]},
    "ender3": {"label": "Creality Ender-3", "build_volume": [220, 220, 250]},
    "voron_2.4_350": {"label": "Voron 2.4 (350)", "build_volume": [350, 350, 340]},
}

# The printer that analyze_printability checks against. Mutated in place by set_printer.
ACTIVE_PRINTER: dict = dict(
    PRINTER_PROFILES.get(os.environ.get("THREEDP_PRINTER", "bambu_x1c").lower(), PRINTER_PROFILES["bambu_x1c"])
)

# view name -> (direction from the model to the camera, camera up)
VIEWS = {
    "front": ((0, -1, 0), (0, 0, 1)),
    "back": ((0, 1, 0), (0, 0, 1)),
    "right": ((1, 0, 0), (0, 0, 1)),
    "left": ((-1, 0, 0), (0, 0, 1)),
    "top": ((0, 0, 1), (0, 1, 0)),
    "bottom": ((0, 0, -1), (0, 1, 0)),
    "iso": ((1, -1, 1), (0, 0, 1)),
    "iso_back": ((-1, 1, 1), (0, 0, 1)),
}

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
PUBLISH = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)

INSTRUCTIONS = """\
CAD modelling for FDM 3D printing with build123d. All dimensions are millimetres.

Models live in this server session under a name. Most tools take a source model and
store their result under a NEW name, leaving the source untouched.

Typical workflow:
1. create_model(name, code) - build123d code that assigns the final shape to `result`.
   Box, Cylinder and Sphere are centred on the origin; position parts with
   Pos(x, y, z) * shape and combine with + (union), - (cut), & (intersect).
2. render_preview(name) - always look at the result before going further.
3. analyze_printability(name) and analyze_overhangs(name); fix what they report.
4. suggest_orientation(name), then transform_model with {"rotate": ...} and
   {"place_on_bed": true}.
5. export_model(name, "3mf" or "stl"). Only create_model, generate_label and the
   mechanical-part tools export automatically; after any other tool, export the final
   model name explicitly.

Conventions:
- Faces and views share one naming: top/bottom are +Z/-Z, front/back are -Y/+Y,
  right/left are +X/-X. The "front" view looks at the "front" face.
- List and object parameters accept either native JSON values or a JSON string.
- Standard hardware (threads, screws, nuts, bearings, sprockets, flanges) has its own
  create_* tools; use them instead of modelling such parts by hand.
- Every tool returns JSON. Check "success"; on failure "error" says what to change.
- Files are written under outputs/<model name>/.
"""
