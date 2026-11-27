#!/usr/bin/env python3
"""3DP MCP Server — 3D printing CAD modeling with build123d."""

import json
import math
import os
import re
import traceback

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

__version__ = "2.0.0"

_INSTRUCTIONS = """\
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
5. export_model(name, "3mf" or "stl"). Only create_model and generate_label export
   automatically; after any other tool, export the final model name explicitly.

Conventions:
- Faces and views share one naming: top/bottom are +Z/-Z, front/back are -Y/+Y,
  right/left are +X/-X. The "front" view looks at the "front" face.
- List and object parameters accept either native JSON values or a JSON string.
- Every tool returns JSON. Check "success"; on failure "error" says what to change.
- Files are written under outputs/<model name>/.
"""

mcp = MCPServer("3dp-mcp-server", version=__version__, instructions=_INSTRUCTIONS)

_READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
_PUBLISH = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)


class _ModelStore(dict):
    """Session model registry. Names become directory names, so they are restricted."""

    def __setitem__(self, name, entry):
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name):
            raise ValueError(
                f"Invalid model name {name!r}. Use 1-64 letters, digits, '_', '-' or '.', starting with a letter or digit.")
        super().__setitem__(name, entry)


_models: dict[str, dict] = _ModelStore()

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")

# ── Shared constants ──────────────────────────────────────────────────────────

_MATERIAL_PROPERTIES = {
    "PLA":   {"density": 1.24, "shrinkage": 0.003},
    "PETG":  {"density": 1.27, "shrinkage": 0.004},
    "ABS":   {"density": 1.04, "shrinkage": 0.007},
    "ASA":   {"density": 1.07, "shrinkage": 0.005},
    "TPU":   {"density": 1.21, "shrinkage": 0.005},
    "NYLON": {"density": 1.14, "shrinkage": 0.015},
}

# Build volumes in mm (X, Y, Z)
_PRINTER_PROFILES = {
    "bambu_x1c":     {"label": "Bambu Lab X1C", "build_volume": [256, 256, 256]},
    "bambu_p1s":     {"label": "Bambu Lab P1S", "build_volume": [256, 256, 256]},
    "bambu_a1":      {"label": "Bambu Lab A1", "build_volume": [256, 256, 256]},
    "bambu_a1_mini": {"label": "Bambu Lab A1 mini", "build_volume": [180, 180, 180]},
    "prusa_mk4":     {"label": "Prusa MK4", "build_volume": [250, 210, 220]},
    "prusa_mini":    {"label": "Prusa MINI+", "build_volume": [180, 180, 180]},
    "ender3":        {"label": "Creality Ender-3", "build_volume": [220, 220, 250]},
    "voron_2.4_350": {"label": "Voron 2.4 (350)", "build_volume": [350, 350, 340]},
}
_printer: dict = dict(_PRINTER_PROFILES.get(
    os.environ.get("THREEDP_PRINTER", "bambu_x1c").lower(), _PRINTER_PROFILES["bambu_x1c"]))

_ISO_THREAD_TABLE = {
    "M2":   {"tap_drill": 1.6,  "insert_drill": 3.2,  "clearance_drill": 2.4},
    "M2.5": {"tap_drill": 2.05, "insert_drill": 3.5,  "clearance_drill": 2.9},
    "M3":   {"tap_drill": 2.5,  "insert_drill": 4.0,  "clearance_drill": 3.4},
    "M4":   {"tap_drill": 3.3,  "insert_drill": 5.0,  "clearance_drill": 4.5},
    "M5":   {"tap_drill": 4.2,  "insert_drill": 6.0,  "clearance_drill": 5.5},
    "M6":   {"tap_drill": 5.0,  "insert_drill": 7.0,  "clearance_drill": 6.6},
    "M8":   {"tap_drill": 6.8,  "insert_drill": 9.5,  "clearance_drill": 8.4},
    "M10":  {"tap_drill": 8.5,  "insert_drill": 12.0, "clearance_drill": 10.5},
}
os.makedirs(OUTPUT_DIR, exist_ok=True)


def _shape_to_model_entry(shape, code: str = "") -> dict:
    """Convert a build123d shape into a model entry dict with bbox and volume."""
    bb = shape.bounding_box()
    bbox = {
        "min": [round(bb.min.X, 3), round(bb.min.Y, 3), round(bb.min.Z, 3)],
        "max": [round(bb.max.X, 3), round(bb.max.Y, 3), round(bb.max.Z, 3)],
        "size": [
            round(bb.max.X - bb.min.X, 3),
            round(bb.max.Y - bb.min.Y, 3),
            round(bb.max.Z - bb.min.Z, 3),
        ],
    }
    try:
        volume = round(shape.volume, 3)
    except Exception:
        volume = None
    return {"shape": shape, "code": code, "bbox": bbox, "volume": volume}


def _as_json(value):
    """Accept a native JSON value or a JSON string."""
    if isinstance(value, str):
        return json.loads(value) if value.strip() else None
    return value


def _as_list(value) -> list:
    """Accept a list, a JSON list string, a comma-separated string, or a single item."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else []
        except json.JSONDecodeError:
            value = [v.strip() for v in value.split(",") if v.strip()]
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _run_build123d_code(code: str) -> dict:
    # A single namespace, so functions defined in the code can see its imports.
    ns: dict = {"__builtins__": __builtins__}
    exec(code, ns)

    if "result" not in ns:
        raise ValueError("Code must assign the final shape to a variable called `result`")

    result = ns["result"]
    # Accept a builder (`with BuildPart() as part: ...; result = part`) as well as its shape.
    for attr in ("part", "sketch", "line"):
        if not hasattr(result, "bounding_box") and hasattr(result, attr):
            result = getattr(result, attr)
    if not hasattr(result, "bounding_box"):
        raise ValueError(f"`result` must be a build123d shape, but it is a {type(result).__name__}")

    return _shape_to_model_entry(result, code)


def _code_error(e: Exception, code: str, line_offset: int) -> dict:
    """Describe an error raised by user code, pointing at the line of *their* code that failed."""
    info = {"success": False, "error": f"{type(e).__name__}: {e}"}
    lineno = None
    if isinstance(e, SyntaxError) and e.filename == "<string>":
        lineno = e.lineno
    else:
        frames = [f for f in traceback.extract_tb(e.__traceback__) if f.filename == "<string>"]
        if frames:
            lineno = frames[-1].lineno
    lines = code.splitlines()
    if lineno and 1 <= lineno <= len(lines):
        info["line"] = lineno - line_offset
        info["code_line"] = lines[lineno - 1].strip()
    return info


def _not_found(name: str) -> str:
    return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})


def _model_path(name: str, fmt: str, suffix: str = "") -> str:
    model_dir = os.path.join(OUTPUT_DIR, name)
    os.makedirs(model_dir, exist_ok=True)
    return os.path.join(model_dir, f"{name}{suffix}.{fmt}")


def _export_shape(shape, path: str) -> None:
    """Export a shape; the format is taken from the file extension."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext == "stl":
        from build123d import export_stl
        export_stl(shape, path)
    elif ext in ("step", "stp"):
        from build123d import export_step
        export_step(shape, path)
    elif ext == "brep":
        from build123d import export_brep
        export_brep(shape, path)
    elif ext == "3mf":
        from build123d import Mesher
        mesher = Mesher()
        mesher.add_shape(shape)
        mesher.write(path)
    else:
        raise ValueError(f"Unsupported export format: {ext}. Use stl, step, 3mf, or brep.")


def _import_shape(path: str):
    """Import a shape; the format is taken from the file extension."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext in ("stl", "3mf"):
        # Mesher returns closed meshes as solids, so volume and booleans work.
        from build123d import Compound, Mesher
        shapes = Mesher().read(path)
        if not shapes:
            raise ValueError(f"No geometry found in {path}")
        return shapes[0] if len(shapes) == 1 else Compound(children=list(shapes))
    if ext in ("step", "stp"):
        from build123d import import_step
        return import_step(path)
    if ext == "brep":
        from build123d import import_brep
        return import_brep(path)
    raise ValueError(f"Unsupported import format: {ext}. Use stl, 3mf, step, stp, or brep.")


def _select_face(shape, direction: str):
    """Select the outermost face on a side: top/bottom = +Z/-Z, front/back = -Y/+Y, right/left = +X/-X."""
    all_faces = shape.faces()
    selectors = {
        "top":    lambda f: f.center().Z,
        "bottom": lambda f: -f.center().Z,
        "front":  lambda f: -f.center().Y,
        "back":   lambda f: f.center().Y,
        "right":  lambda f: f.center().X,
        "left":   lambda f: -f.center().X,
    }
    key_fn = selectors.get(direction.lower())
    if key_fn is None:
        raise ValueError(f"Unknown face direction: {direction}. Use: {list(selectors.keys())}")
    return max(all_faces, key=key_fn)


def _face_samples(shape) -> list[dict]:
    """Sample every face: one point for planar faces, one per mesh triangle for curved ones.

    Each sample carries the face index, outward normal, position, and the area it represents.
    """
    from build123d import GeomType

    bb = shape.bounding_box()
    tolerance = max(max(bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z) * 0.005, 0.01)

    samples = []
    for i, face in enumerate(shape.faces()):
        try:
            if face.geom_type == GeomType.PLANE:
                n, p = face.normal_at(), face.center()
                samples.append({"face": i, "normal": (n.X, n.Y, n.Z), "point": (p.X, p.Y, p.Z),
                                "area": face.area, "surface": None})
                continue
            verts, tris = face.tessellate(tolerance)
        except Exception:
            continue
        sign = None
        for ia, ib, ic in tris:
            a, b, c = verts[ia], verts[ib], verts[ic]
            cross = (b - a).cross(c - a)
            length = cross.length
            if length < 1e-12:
                continue
            centroid = (a + b + c) / 3
            if sign is None:
                # Triangle winding does not always follow the face's outward side; check once per face.
                try:
                    sign = 1.0 if cross.dot(face.normal_at(centroid)) >= 0 else -1.0
                except Exception:
                    sign = 1.0
            scale = sign / length
            samples.append({
                "face": i,
                "normal": (cross.X * scale, cross.Y * scale, cross.Z * scale),
                "point": (centroid.X, centroid.Y, centroid.Z),
                "area": length / 2,
                "surface": face,
            })
    return samples


def _overhang_stats(samples: list[dict], up: tuple, floor: float, max_angle_deg: float = 45.0) -> dict:
    """Overhang and bed-contact areas for a given "up" direction.

    The overhang angle is measured from vertical: 0 for a vertical wall, 90 for a flat ceiling.
    Faces resting on the bed (at `floor` along `up`) are bed contact, not overhang.
    """
    faces: dict[int, dict] = {}
    overhang_area = 0.0
    bed_area = 0.0
    for s in samples:
        d = sum(a * b for a, b in zip(s["normal"], up))
        if d >= 0:
            continue
        height = sum(a * b for a, b in zip(s["point"], up)) - floor
        if d < -0.95 and height < 0.5:
            bed_area += s["area"]
            continue
        angle = math.degrees(math.asin(min(-d, 1.0)))
        if angle > max_angle_deg + 1e-6:
            overhang_area += s["area"]
            f = faces.setdefault(s["face"], {"index": s["face"], "area": 0.0, "angle_deg": 0.0})
            f["area"] += s["area"]
            f["angle_deg"] = max(f["angle_deg"], angle)
    overhang_faces = [
        {"index": f["index"], "area": round(f["area"], 2), "angle_deg": round(f["angle_deg"], 1)}
        for f in faces.values()
    ]
    return {"overhang_faces": overhang_faces, "overhang_area": overhang_area, "bed_area": bed_area}


def _compute_overhangs(shape, max_angle_deg: float = 45.0) -> dict:
    """Compute overhang statistics for a shape as currently oriented (Z up)."""
    samples = _face_samples(shape)
    total_area = sum(s["area"] for s in samples)
    stats = _overhang_stats(samples, (0, 0, 1), shape.bounding_box().min.Z, max_angle_deg)
    return {
        "total_faces": len({s["face"] for s in samples}),
        "total_area": round(total_area, 2),
        "overhang_faces": stats["overhang_faces"],
        "overhang_face_count": len(stats["overhang_faces"]),
        "overhang_area": round(stats["overhang_area"], 2),
        "overhang_pct": round(stats["overhang_area"] / total_area * 100, 1) if total_area > 0 else 0,
    }


def _min_wall_thickness(shape, max_rays: int = 600) -> dict:
    """Estimate wall thickness by casting a ray inward from each face sample to the opposite wall."""
    from build123d import Axis, Vertex

    by_face: dict[int, list] = {}
    for s in _face_samples(shape):
        by_face.setdefault(s["face"], []).append(s)
    # Every face gets at least one ray; curved faces get several, spread across the face.
    per_face = max(1, min(9, max_rays // max(len(by_face), 1)))
    chosen = []
    for face_samples in list(by_face.values())[:max_rays]:
        step = max(1, len(face_samples) // per_face)
        chosen += face_samples[step // 2::step][:per_face]

    thinnest = None
    thin_point = None
    rays = 0
    start = 1e-3  # how far inside the surface each ray starts
    for s in chosen:
        n, p = s["normal"], s["point"]
        try:
            if s["surface"] is not None:
                # Mesh samples sit slightly off a curved surface; move to the true surface point.
                q = s["surface"].closest_points(Vertex(*p))[0]
                qn = s["surface"].normal_at(q)
                p, n = (q.X, q.Y, q.Z), (qn.X, qn.Y, qn.Z)
            origin = tuple(pc - nc * start for pc, nc in zip(p, n))
            inward = tuple(-c for c in n)
            hits = shape.find_intersection_points(Axis(origin, inward))
        except Exception:
            continue
        rays += 1
        # The intersection is with an infinite line, so keep only hits ahead of the origin.
        ahead = [sum((hc - oc) * dc for hc, oc, dc in zip((h.X, h.Y, h.Z), origin, inward)) for h, _ in hits]
        dists = [d + start for d in ahead if d > start]
        if dists and (thinnest is None or min(dists) < thinnest):
            thinnest = min(dists)
            thin_point = [round(c, 2) for c in p]
    return {"min_wall_mm": None if thinnest is None else round(thinnest, 3),
            "at": thin_point, "rays": rays, "sampled_all_faces": len(by_face) <= max_rays}


@mcp.tool()
def create_model(name: str, code: str) -> str:
    """Create a 3D model by executing build123d Python code.

    The code MUST assign the final shape to a variable called `result`.
    `from build123d import *` is applied automatically; helper functions and loops are fine.
    Box, Cylinder and Sphere are centred on the origin. Units are millimetres.
    Exports STL and STEP to outputs/<name>/. Reusing a name replaces that model.

    On failure the response gives the error plus `line` and `code_line` of your code.

    Args:
        name: A short name for the model: letters, digits, "_", "-", "." (used for file naming)
        code: build123d Python code that creates a shape and assigns it to `result`

    Returns:
        JSON with success status, geometry info (bounding box, volume), and output paths.
    """
    line_offset = 0
    try:
        if "from build123d" not in code and "import build123d" not in code:
            code = "from build123d import *\n" + code
            line_offset = 1

        try:
            result = _run_build123d_code(code)
        except Exception as e:
            return json.dumps(_code_error(e, code, line_offset), indent=2)
        _models[name] = result

        stl_path = _model_path(name, "stl")
        step_path = _model_path(name, "step")
        _export_shape(result["shape"], stl_path)
        _export_shape(result["shape"], step_path)

        return json.dumps({
            "success": True,
            "name": name,
            "bbox": result["bbox"],
            "volume": result["volume"],
            "outputs": {"stl": stl_path, "step": step_path},
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc(),
        }, indent=2)


@mcp.tool()
def export_model(name: str, format: str = "stl") -> str:
    """Export a model to STL, STEP, or 3MF format.

    Args:
        name: Name of a previously created model
        format: Export format - "stl", "step", or "3mf"
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    fmt = format.lower().strip(".")
    if fmt not in ("stl", "step", "3mf"):
        return json.dumps({"success": False, "error": f"Unsupported format: {fmt}"})

    try:
        out_path = _model_path(name, fmt)
        _export_shape(_models[name]["shape"], out_path)
        return json.dumps({"success": True, "path": out_path})

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()})


@mcp.tool(annotations=_READ_ONLY)
def measure_model(name: str) -> str:
    """Measure a model's geometry: bounding box, volume, surface area, and face/edge counts.

    Args:
        name: Name of a previously created model
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    shape = _models[name]["shape"]
    bb = _models[name]["bbox"]
    measurements = {"name": name, "bbox": bb}

    try:
        measurements["volume_mm3"] = round(shape.volume, 3)
    except Exception:
        measurements["volume_mm3"] = None

    try:
        measurements["area_mm2"] = round(shape.area, 3)
    except Exception:
        measurements["area_mm2"] = None

    try:
        measurements["faces"] = len(shape.faces())
    except Exception:
        measurements["faces"] = None

    try:
        measurements["edges"] = len(shape.edges())
    except Exception:
        measurements["edges"] = None

    return json.dumps(measurements, indent=2)


@mcp.tool(annotations=_READ_ONLY)
def analyze_printability(name: str, min_wall_mm: float = 0.8) -> str:
    """Check if a model is suitable for FDM 3D printing on the active printer profile.

    Checks geometry validity, fit in the build volume (see set_printer), and measured
    minimum wall thickness (ray-cast estimate from each face to the opposite wall).
    "issues" make the verdict REVIEW NEEDED; "warnings" are things to double-check,
    such as a model made of several unconnected solids. Overhangs are a separate
    check: see analyze_overhangs.

    Args:
        name: Name of a previously created model
        min_wall_mm: Minimum wall thickness in mm (default 0.8)
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    shape = _models[name]["shape"]
    issues = []
    warnings = []
    checks = {}

    try:
        checks["valid_geometry"] = bool(shape.is_valid)
        if not checks["valid_geometry"]:
            issues.append("Geometry is invalid (self-intersecting or open) — rebuild it with simpler operations")
    except Exception:
        pass

    try:
        vol = shape.volume
        checks["volume_mm3"] = round(vol, 3)
        if vol <= 0:
            issues.append("Model has zero or negative volume")
    except Exception as e:
        issues.append(f"Cannot compute volume: {e}")

    try:
        solids = shape.solids()
        checks["solid_count"] = len(solids)
        if len(solids) == 0:
            issues.append("No solids found — not printable")
        elif len(solids) > 1:
            warnings.append(f"Model is {len(solids)} separate solids. Fine for a plate of parts; "
                            "if it should be one part, something is not connected.")
    except Exception:
        pass

    bb = _models[name]["bbox"]
    dims = bb["size"]
    checks["dimensions_mm"] = dims
    if any(d < 1.0 for d in dims):
        issues.append(f"Very small dimension ({min(dims):.1f}mm)")

    vol_xyz = _printer["build_volume"]
    printer_label = f"{_printer['label']} ({vol_xyz[0]}x{vol_xyz[1]}x{vol_xyz[2]}mm)"
    fits_as_is = all(d <= v for d, v in zip(dims, vol_xyz))
    fits_rotated = all(d <= v for d, v in zip(sorted(dims), sorted(vol_xyz)))
    checks["fits_build_volume"] = fits_as_is
    if not fits_rotated:
        issues.append(f"Does not fit {printer_label} in any axis-aligned orientation — split the model")
    elif not fits_as_is:
        issues.append(f"Does not fit {printer_label} as oriented, but fits if rotated")

    try:
        faces = shape.faces()
        checks["face_count"] = len(faces)
    except Exception:
        pass

    try:
        wall = _min_wall_thickness(shape)
        checks["min_wall_mm"] = wall["min_wall_mm"]
        checks["min_wall_at"] = wall["at"]
        checks["wall_check_complete"] = wall["sampled_all_faces"]
        if wall["min_wall_mm"] is not None and wall["min_wall_mm"] < min_wall_mm:
            issues.append(f"Thin wall: {wall['min_wall_mm']}mm near {wall['at']} (minimum {min_wall_mm}mm)")
    except Exception as e:
        checks["min_wall_mm"] = None
        checks["wall_check_error"] = str(e)

    return json.dumps({
        "verdict": "PRINTABLE" if not issues else "REVIEW NEEDED",
        "issues": issues,
        "warnings": warnings,
        "checks": checks,
        "printer": printer_label,
    }, indent=2)


@mcp.tool()
def set_printer(profile: str = "", build_volume: str | list[float] = "") -> str:
    """Show or change the printer profile used by analyze_printability.

    Call with no arguments to see the active profile and the available presets.
    The default comes from the THREEDP_PRINTER environment variable (bambu_x1c if unset).

    Args:
        profile: Preset name, e.g. "bambu_x1c", "bambu_a1_mini", "prusa_mk4", "ender3"
        build_volume: [x, y, z] in mm for a custom printer; overrides the preset's volume
    """
    global _printer
    try:
        if profile:
            key = profile.lower()
            if key not in _PRINTER_PROFILES:
                return json.dumps({"success": False, "error": f"Unknown profile: {profile}. Available: {list(_PRINTER_PROFILES.keys())}"})
            _printer = dict(_PRINTER_PROFILES[key])
        if build_volume:
            vol = _as_list(build_volume)
            if len(vol) != 3 or any(v <= 0 for v in vol):
                return json.dumps({"success": False, "error": "build_volume must be three positive numbers [x, y, z]"})
            _printer = {"label": _printer["label"] if profile else "Custom printer", "build_volume": list(vol)}
        return json.dumps({"success": True, "active": _printer, "available_profiles": _PRINTER_PROFILES}, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True, open_world_hint=False))
def delete_model(name: str, delete_files: bool = False) -> str:
    """Remove a model from the session to free memory.

    Args:
        name: Name of the model to remove
        delete_files: Also delete the model's exported files under outputs/<name>/ (default false)
    """
    if name not in _models:
        return _not_found(name)

    del _models[name]
    files_deleted = False
    if delete_files:
        import shutil
        model_dir = os.path.join(OUTPUT_DIR, name)
        if os.path.isdir(model_dir) and os.path.dirname(os.path.abspath(model_dir)) == os.path.abspath(OUTPUT_DIR):
            shutil.rmtree(model_dir)
            files_deleted = True
    return json.dumps({"success": True, "deleted": name, "files_deleted": files_deleted, "remaining": list(_models.keys())})


@mcp.tool(annotations=_READ_ONLY)
def list_models() -> str:
    """List all models currently loaded in this session."""
    if not _models:
        return json.dumps({"models": [], "message": "No models yet. Use create_model to make one."})

    return json.dumps({"models": [
        {"name": n, "bbox": d["bbox"], "volume": d["volume"]} for n, d in _models.items()
    ]}, indent=2)


@mcp.tool(annotations=_READ_ONLY)
def get_model_code(name: str) -> str:
    """Retrieve the build123d code used to create a model.

    Args:
        name: Name of a previously created model
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    return json.dumps({"name": name, "code": _models[name]["code"]})


@mcp.tool()
def transform_model(name: str, source_name: str, operations: str | dict | list[dict]) -> str:
    """Scale, rotate, mirror, or translate a loaded model. Apply operations in order.

    Args:
        name: Name for the new transformed model
        source_name: Name of the source model to transform
        operations: One operation dict or a list of them, applied in order (JSON string also accepted).
            Each dict is keyed by the operation name:
            {"scale": 2.0} or {"scale": [x, y, z]} - about the origin
            {"rotate": [rx, ry, rz]} - degrees about the X, Y, Z axes through the origin
            {"mirror": "XY"} - mirror plane "XY", "XZ" or "YZ"
            {"translate": [x, y, z]}
            {"place_on_bed": true} - centre on X/Y and rest the lowest point on Z=0
            Example: [{"rotate": [90, 0, 0]}, {"place_on_bed": true}]
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import Plane as B3dPlane, Pos, Rot, mirror

        shape = _models[source_name]["shape"]
        ops = _as_json(operations)
        if isinstance(ops, dict):
            ops = [ops]
        if not isinstance(ops, list) or not ops or not all(isinstance(op, dict) for op in ops):
            return json.dumps({"success": False, "error": 'operations must be a dict or list of dicts, e.g. [{"rotate": [0, 0, 90]}, {"place_on_bed": true}]'})

        supported = {"scale", "rotate", "mirror", "translate", "place_on_bed"}
        for op in ops:
            unknown = set(op) - supported
            if unknown or not op:
                return json.dumps({"success": False, "error": (
                    f"Unsupported operation keys: {sorted(unknown)}. Each operation is a dict keyed by "
                    'the operation name, e.g. {"scale": 2.0} or {"rotate": [0, 0, 45]}. '
                    f"Supported: {sorted(supported)}")})
            if "scale" in op:
                s = op["scale"]
                shape = shape.scale(s if isinstance(s, (int, float)) else tuple(s))
            if "rotate" in op:
                rx, ry, rz = op["rotate"]
                shape = Rot(rx, ry, rz) * shape
            if "mirror" in op:
                plane_map = {"XY": B3dPlane.XY, "XZ": B3dPlane.XZ, "YZ": B3dPlane.YZ}
                mirror_plane = plane_map.get(op["mirror"].upper())
                if mirror_plane is None:
                    return json.dumps({"success": False, "error": f"Unknown mirror plane: {op['mirror']}. Use XY, XZ, or YZ."})
                shape = mirror(shape, about=mirror_plane)
            if "translate" in op:
                tx, ty, tz = op["translate"]
                shape = Pos(tx, ty, tz) * shape
            if op.get("place_on_bed"):
                tbb = shape.bounding_box()
                shape = Pos(-(tbb.min.X + tbb.max.X) / 2, -(tbb.min.Y + tbb.max.Y) / 2, -tbb.min.Z) * shape

        entry = _shape_to_model_entry(shape, code=f"transform of {source_name}: {json.dumps(ops)}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def import_model(name: str, file_path: str) -> str:
    """Import an STL, 3MF, STEP, or BREP file from disk into the server as a loaded model.

    Args:
        name: Name for the imported model
        file_path: Absolute path to the .stl, .3mf, .step, .stp, or .brep file
    """
    if not os.path.isfile(file_path):
        return json.dumps({"success": False, "error": f"File not found: {file_path}"})

    try:
        shape = _import_shape(file_path)

        entry = _shape_to_model_entry(shape, code=f"imported from {file_path}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "file": file_path,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=_READ_ONLY)
def estimate_print(name: str, infill_percent: float = 15.0, layer_height: float = 0.2, material: str = "PLA",
                   cost_per_kg: float = 20.0) -> str:
    """Estimate filament usage, weight, cost, and print time for a model.

    A rough estimate (0.4mm nozzle, 2 perimeters, no supports); slice the model for exact figures.

    Args:
        name: Name of a previously created model
        infill_percent: Infill percentage (default 15)
        layer_height: Layer height in mm (default 0.2)
        material: Filament material - PLA, PETG, ABS, ASA, TPU, or Nylon (default PLA)
        cost_per_kg: Filament price in USD per kg (default 20)
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    if not 0 <= infill_percent <= 100:
        return json.dumps({"success": False, "error": "infill_percent must be between 0 and 100"})
    if not 0.04 <= layer_height <= 1.0:
        return json.dumps({"success": False, "error": "layer_height must be between 0.04 and 1.0 mm"})

    try:
        shape = _models[name]["shape"]
        mat = material.upper()
        if mat not in _MATERIAL_PROPERTIES:
            return json.dumps({"success": False, "error": f"Unknown material: {material}. Supported: {list(_MATERIAL_PROPERTIES.keys())}"})

        density = _MATERIAL_PROPERTIES[mat]["density"]  # g/cm^3
        filament_diameter = 1.75  # mm

        total_volume_mm3 = shape.volume  # mm^3
        surface_area_mm2 = shape.area  # mm^2

        line_width = 0.42  # mm, 0.4mm nozzle
        num_perimeters = 2
        # The shell can never use more material than the solid part itself.
        shell_volume_mm3 = min(surface_area_mm2 * line_width * num_perimeters, total_volume_mm3)

        interior_volume_mm3 = max(0, total_volume_mm3 - shell_volume_mm3)
        infill_volume_mm3 = interior_volume_mm3 * (infill_percent / 100.0)

        used_volume_mm3 = shell_volume_mm3 + infill_volume_mm3
        used_volume_cm3 = used_volume_mm3 / 1000.0

        weight_g = used_volume_cm3 * density

        filament_cross_section = math.pi * (filament_diameter / 2.0) ** 2  # mm^2
        filament_length_mm = used_volume_mm3 / filament_cross_section
        filament_length_m = filament_length_mm / 1000.0

        cost = (weight_g / 1000.0) * cost_per_kg

        # Rough time estimate: average volumetric flow (well below the hotend's peak, since
        # travel, acceleration and small features slow real prints) plus per-layer overhead.
        layers = _models[name]["bbox"]["size"][2] / layer_height
        avg_flow_mm3_s = 8.0 * (layer_height / 0.2)
        est_minutes = (used_volume_mm3 / avg_flow_mm3_s + layers * 3.0) / 60.0

        return json.dumps({
            "success": True,
            "name": name,
            "material": mat,
            "infill_percent": infill_percent,
            "layer_height_mm": layer_height,
            "model_volume_mm3": round(total_volume_mm3, 1),
            "shell_volume_mm3": round(shell_volume_mm3, 1),
            "infill_volume_mm3": round(infill_volume_mm3, 1),
            "total_filament_volume_mm3": round(used_volume_mm3, 1),
            "weight_g": round(weight_g, 1),
            "filament_length_m": round(filament_length_m, 2),
            "estimated_cost_usd": round(cost, 2),
            "estimated_time_min": round(est_minutes, 0),
            "density_g_cm3": density,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def combine_models(name: str, model_a: str, model_b: str, operation: str = "union") -> str:
    """Boolean combine two loaded models: union, subtract, or intersect.

    Args:
        name: Name for the resulting combined model
        model_a: Name of the first model
        model_b: Name of the second model
        operation: Boolean operation - "union", "subtract", or "intersect"
    """
    for m in (model_a, model_b):
        if m not in _models:
            return json.dumps({"success": False, "error": f"Model '{m}' not found. Available: {list(_models.keys())}"})

    try:
        a = _models[model_a]["shape"]
        b = _models[model_b]["shape"]

        op = operation.lower()
        if op == "union":
            result = a + b
        elif op == "subtract":
            result = a - b
        elif op == "intersect":
            result = a & b
        else:
            return json.dumps({"success": False, "error": f"Unknown operation: {operation}. Use union, subtract, or intersect."})

        entry = _shape_to_model_entry(result, code=f"{model_a} {op} {model_b}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "operation": op,
            "model_a": model_a,
            "model_b": model_b,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def shell_model(name: str, source_name: str, thickness: float = 2.0, open_faces: str | list[str] = "[]") -> str:
    """Hollow out a model, optionally leaving faces open.

    Args:
        name: Name for the new shelled model
        source_name: Name of the source model to hollow
        thickness: Wall thickness in mm (default 2.0)
        open_faces: List of sides to leave open, e.g. ["top"]. Default is none (sealed cavity).
            Supported: "top"/"bottom" (+Z/-Z), "front"/"back" (-Y/+Y), "right"/"left" (+X/-X).
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import offset

        shape = _models[source_name]["shape"]
        faces_to_open = _as_list(open_faces)

        smallest = min(_models[source_name]["bbox"]["size"])
        too_thick = {"success": False, "error": (
            f"Cannot shell with {thickness}mm walls: the model's smallest dimension is {smallest}mm, "
            "so no cavity would remain. Use a thinner wall.")}
        if thickness <= 0:
            return json.dumps({"success": False, "error": "thickness must be greater than 0"})
        if thickness * 2 >= smallest:
            return json.dumps(too_thick)

        openings = [_select_face(shape, fd) for fd in faces_to_open]
        try:
            if openings:
                result = offset(shape, amount=-thickness, openings=openings)
            else:
                # Without openings, offset() returns the shrunken solid itself; cut it out as a sealed cavity.
                result = shape - offset(shape, amount=-thickness)
            result.bounding_box()
        except Exception as e:
            return json.dumps({"success": False, "error": (
                f"Shelling failed ({e}). This usually means the wall is too thick for a narrow region, "
                "or the shape has features the offset cannot follow. Try a thinner wall.")})

        entry = _shape_to_model_entry(result, code=f"shell of {source_name}, thickness={thickness}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "thickness_mm": thickness,
            "open_faces": faces_to_open,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def split_model(name: str, source_name: str, plane: str | dict = "XY", keep: str = "both") -> str:
    """Split a model along a plane.

    Args:
        name: Base name for the resulting model(s)
        source_name: Name of the source model to split
        plane: "XY", "XZ" or "YZ" to cut through the origin, or {"axis": "Z", "offset": 10.5}
            to cut perpendicular to an axis at that coordinate. The cut must pass through the model.
        keep: Which half to keep - "above", "below", or "both" (default "both").
            If "both", saves as name_above and name_below.
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    if keep not in ("above", "below", "both"):
        return json.dumps({"success": False, "error": f"Unknown keep: {keep}. Use above, below, or both."})

    try:
        from build123d import Box, Pos

        shape = _models[source_name]["shape"]
        bb = shape.bounding_box()

        # Parse plane specification
        offset = 0.0
        if isinstance(plane, dict) or plane.strip().startswith("{"):
            plane_spec = _as_json(plane)
            axis = plane_spec.get("axis", "Z").upper()
            if axis not in ("X", "Y", "Z"):
                return json.dumps({"success": False, "error": f"Unknown axis: {axis}. Use X, Y, or Z."})
            offset = plane_spec.get("offset", 0.0)
        else:
            # Map plane name to axis normal
            plane_axis_map = {"XY": "Z", "XZ": "Y", "YZ": "X"}
            axis = plane_axis_map.get(plane.upper())
            if axis is None:
                return json.dumps({"success": False, "error": f"Unknown plane: {plane}. Use XY, XZ, YZ."})

        # Create a large cutting box for bisecting
        size = max(bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z) * 4 + 200
        half = size / 2

        # Cutters are centred on the model in the two in-plane axes, so models far from the origin split too.
        cx, cy, cz = (bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2
        if axis == "Z":
            # "above" = positive Z from offset, "below" = negative Z from offset
            above_box = Pos(cx, cy, offset + half) * Box(size, size, size)
            below_box = Pos(cx, cy, offset - half) * Box(size, size, size)
        elif axis == "Y":
            above_box = Pos(cx, offset + half, cz) * Box(size, size, size)
            below_box = Pos(cx, offset - half, cz) * Box(size, size, size)
        elif axis == "X":
            above_box = Pos(offset + half, cy, cz) * Box(size, size, size)
            below_box = Pos(offset - half, cy, cz) * Box(size, size, size)

        lo, hi = {"X": (bb.min.X, bb.max.X), "Y": (bb.min.Y, bb.max.Y), "Z": (bb.min.Z, bb.max.Z)}[axis]
        if not lo < offset < hi:
            return json.dumps({"success": False, "error": (
                f"The cut at {axis}={offset} misses the model, which spans {axis}={round(lo, 3)} to {round(hi, 3)}. "
                f'Use plane {{"axis": "{axis}", "offset": <value in that range>}}.')})

        results = {}
        if keep in ("above", "both"):
            above_shape = shape & above_box
            above_entry = _shape_to_model_entry(above_shape, code=f"split {source_name} above {plane}")
            result_name = f"{name}_above" if keep == "both" else name
            _models[result_name] = above_entry
            results[result_name] = {"bbox": above_entry["bbox"], "volume": above_entry["volume"]}

        if keep in ("below", "both"):
            below_shape = shape & below_box
            below_entry = _shape_to_model_entry(below_shape, code=f"split {source_name} below {plane}")
            result_name = f"{name}_below" if keep == "both" else name
            _models[result_name] = below_entry
            results[result_name] = {"bbox": below_entry["bbox"], "volume": below_entry["volume"]}

        return json.dumps({
            "success": True,
            "source": source_name,
            "plane": plane,
            "keep": keep,
            "results": results,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def section_view(name: str, source_name: str, plane: str = "XY", offset: float = 0.0) -> str:
    """Generate a 2D cross-section of a model and export as SVG.

    Args:
        name: Name for the cross-section result
        source_name: Name of the source model to section
        plane: Section plane - "XY", "XZ", or "YZ" (default "XY")
        offset: Position along the plane normal axis (default 0.0)
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import Plane as B3dPlane, ExportSVG, section

        shape = _models[source_name]["shape"]

        plane_map = {
            "XY": B3dPlane.XY,
            "XZ": B3dPlane.XZ,
            "YZ": B3dPlane.YZ,
        }
        section_plane = plane_map.get(plane.upper())
        if section_plane is None:
            return json.dumps({"success": False, "error": f"Unknown plane: {plane}. Use XY, XZ, or YZ."})

        # Apply offset
        if offset != 0.0:
            section_plane = section_plane.offset(offset)

        # Create cross-section
        cut = section(shape, section_by=section_plane)
        if not cut.faces():
            return json.dumps({"success": False, "error": f"The {plane} plane at offset {offset} does not intersect '{source_name}'."})

        # Store the section as a model entry
        entry = _shape_to_model_entry(cut, code=f"section of {source_name} at {plane} offset={offset}")
        _models[name] = entry

        # Export SVG (the exporter draws in XY, so lay the section flat first)
        svg_path = _model_path(name, "svg")
        exporter = ExportSVG(scale=2.0)
        exporter.add_layer("section", fill_color=(0.78, 0.78, 0.78))
        exporter.add_shape(section_plane.to_local_coords(cut), layer="section")
        exporter.write(svg_path)

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "plane": plane,
            "offset": offset,
            "svg_path": svg_path,
            "area_mm2": round(cut.area, 3),
            "bbox": entry["bbox"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def export_drawing(name: str, views: str | list[str] = '["front", "top", "right"]', page_size: str = "A4") -> str:
    """Generate a 2D technical drawing as SVG with multiple view projections.

    Views are laid out left to right with hidden edges dashed, scaled down if
    needed to fit the page width.

    Args:
        name: Name of a previously created model
        views: List of view directions, e.g. ["front", "top", "right", "iso"].
            Supported: front, back, left, right, top, bottom, iso, iso_back
        page_size: Page size - "A4" or "A3" landscape (default "A4")
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import Compound, ExportSVG, LineType, Pos

        shape = _models[name]["shape"]
        view_list = _as_list(views)

        pages = {"A4": (297.0, 210.0), "A3": (420.0, 297.0)}
        page = pages.get(page_size.upper())
        if page is None:
            return json.dumps({"success": False, "error": f"Unknown page size: {page_size}. Use A4 or A3."})

        bb = shape.bounding_box()
        center = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2)
        distance = max(bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z) * 10 + 100
        gap = 15.0

        visible_all, hidden_all = [], []
        cursor_x = 0.0
        for view_name in view_list:
            spec = _VIEWS.get(view_name.lower())
            if spec is None:
                return json.dumps({"success": False, "error": f"Unknown view: {view_name}. Supported: {list(_VIEWS.keys())}"})
            direction, up = spec
            origin = tuple(c + d * distance for c, d in zip(center, direction))
            visible, hidden = shape.project_to_viewport(origin, viewport_up=up, look_at=center)
            vbb = Compound(children=list(visible) + list(hidden)).bounding_box()
            shift = Pos(cursor_x - vbb.min.X, -(vbb.min.Y + vbb.max.Y) / 2, 0)
            visible_all += [shift * e for e in visible]
            hidden_all += [shift * e for e in hidden]
            cursor_x += (vbb.max.X - vbb.min.X) + gap

        total_width = max(cursor_x - gap, 1e-6)
        margin = 10.0
        scale = min(1.0, (page[0] - 2 * margin) / total_width)

        svg_path = _model_path(name, "svg", suffix="_drawing")
        exporter = ExportSVG(scale=scale, margin=margin)
        exporter.add_layer("visible", line_weight=0.35)
        exporter.add_layer("hidden", line_weight=0.18, line_type=LineType.ISO_DASH, line_color=(0.47, 0.47, 0.47))
        exporter.add_shape(visible_all, layer="visible")
        if hidden_all:
            exporter.add_shape(hidden_all, layer="hidden")
        exporter.write(svg_path)

        return json.dumps({
            "success": True,
            "name": name,
            "views": view_list,
            "page_size": page_size.upper(),
            "scale": round(scale, 4),
            "svg_path": svg_path,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


def _select_edges(shape, selector: str):
    """Select edges by name: all, top, bottom, vertical, horizontal."""
    from build123d import Axis

    edges = shape.edges()
    sel = selector.lower()
    if sel == "all":
        return edges
    if sel == "top":
        return edges.group_by(Axis.Z)[-1]
    if sel == "bottom":
        return edges.group_by(Axis.Z)[0]
    if sel == "vertical":
        return edges.filter_by(Axis.Z)
    if sel == "horizontal":
        vertical = edges.filter_by(Axis.Z)
        return [e for e in edges if e not in vertical]
    raise ValueError(f"Unknown edge selector: {selector}. Use all, top, bottom, vertical, or horizontal.")


def _round_edges(kind: str, name: str, source_name: str, size: float, edges: str) -> str:
    if source_name not in _models:
        return _not_found(source_name)
    try:
        from build123d import chamfer, fillet

        shape = _models[source_name]["shape"]
        selected = _select_edges(shape, edges)
        if not selected:
            return json.dumps({"success": False, "error": f"No edges match '{edges}'."})
        try:
            result = fillet(selected, size) if kind == "fillet" else chamfer(selected, size)
        except Exception as e:
            return json.dumps({"success": False, "error": (
                f"{kind} of {size}mm failed on {len(selected)} edges ({e}). The size is probably too large "
                "for the smallest adjoining face — try a smaller value or a narrower edge selection.")})

        entry = _shape_to_model_entry(result, code=f"{kind} {size}mm on {edges} edges of {source_name}")
        _models[name] = entry
        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "operation": kind,
            "size_mm": size,
            "edges": edges,
            "edge_count": len(selected),
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def fillet_model(name: str, source_name: str, radius: float = 1.0, edges: str = "all") -> str:
    """Round the edges of a model.

    Args:
        name: Name for the resulting model
        source_name: Name of the source model
        radius: Fillet radius in mm (default 1.0)
        edges: Which edges - "all", "top", "bottom", "vertical", or "horizontal" (default "all")
    """
    return _round_edges("fillet", name, source_name, radius, edges)


@mcp.tool()
def chamfer_model(name: str, source_name: str, distance: float = 1.0, edges: str = "all") -> str:
    """Bevel the edges of a model. A bottom chamfer also counters elephant's foot on the first layer.

    Args:
        name: Name for the resulting model
        source_name: Name of the source model
        distance: Chamfer distance in mm (default 1.0)
        edges: Which edges - "all", "top", "bottom", "vertical", or "horizontal" (default "all")
    """
    return _round_edges("chamfer", name, source_name, distance, edges)


# view name -> (direction from the model to the camera, camera up)
_VIEWS = {
    "front":    ((0, -1, 0), (0, 0, 1)),
    "back":     ((0, 1, 0), (0, 0, 1)),
    "right":    ((1, 0, 0), (0, 0, 1)),
    "left":     ((-1, 0, 0), (0, 0, 1)),
    "top":      ((0, 0, 1), (0, 1, 0)),
    "bottom":   ((0, 0, -1), (0, 1, 0)),
    "iso":      ((1, -1, 1), (0, 0, 1)),
    "iso_back": ((-1, 1, 1), (0, 0, 1)),
}


def _write_png(path: str, rgb) -> None:
    """Write an H x W x 3 uint8 array as a PNG using only the standard library."""
    import struct
    import zlib

    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6))
                + chunk(b"IEND", b""))


def _render_view(verts, tris, normals, forward, up, px: int):
    """Orthographic z-buffer render of a triangle mesh; returns a px x px x 3 uint8 image.

    Faces are flat-shaded, and creases and silhouettes are outlined so that surfaces
    facing the same way (e.g. raised text on a plate) stay distinguishable.
    """
    import numpy as np

    ss = 2  # supersampling factor for anti-aliasing
    size = px * ss
    f = np.array(forward, dtype=float)
    f /= np.linalg.norm(f)
    r = np.cross(np.array(up, dtype=float), f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)

    x, y, z = verts @ r, verts @ u, verts @ f
    span = max(x.max() - x.min(), y.max() - y.min(), 1e-9)
    scale = size * 0.9 / span
    sx = ((x - (x.min() + x.max()) / 2) * scale + size / 2).tolist()
    sy = (size / 2 - (y - (y.min() + y.max()) / 2) * scale).tolist()
    zl = z.tolist()

    light = f + 0.6 * u - 0.5 * r
    light /= np.linalg.norm(light)
    lum = (0.38 + 0.62 * np.clip(normals @ light, 0, 1)).tolist()

    depth = np.full((size, size), -np.inf)
    shade = np.zeros((size, size))
    for i in np.nonzero(normals @ f > 1e-6)[0].tolist():
        a, b, c = tris[i]
        x0, y0, x1, y1, x2, y2 = sx[a], sy[a], sx[b], sy[b], sx[c], sy[c]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        min_x, max_x = max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 1, size - 1)
        min_y, max_y = max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 1, size - 1)
        if min_x > max_x or min_y > max_y:
            continue
        gx = np.arange(min_x, max_x + 1) + 0.5
        gy = (np.arange(min_y, max_y + 1) + 0.5)[:, None]
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
        w2 = 1 - w0 - w1
        zz = w0 * zl[a] + w1 * zl[b] + w2 * zl[c]
        d = depth[min_y:max_y + 1, min_x:max_x + 1]
        hit = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9) & (zz > d)
        d[hit] = zz[hit]
        shade[min_y:max_y + 1, min_x:max_x + 1][hit] = lum[i]

    covered = np.isfinite(depth)
    dz = np.where(covered, depth, z.min() - span)
    # The second difference of depth is zero across any flat surface, so it picks out
    # creases and depth jumps without darkening sloped faces.
    edge = np.zeros((size, size), dtype=bool)
    threshold = 0.35 / scale
    edge[:, 1:-1] |= np.abs(dz[:, :-2] + dz[:, 2:] - 2 * dz[:, 1:-1]) > threshold
    edge[1:-1, :] |= np.abs(dz[:-2, :] + dz[2:, :] - 2 * dz[1:-1, :]) > threshold

    base = np.array([0.40, 0.60, 0.88])
    img = np.ones((size, size, 3))
    img[covered] = shade[covered][:, None] * base
    img[edge] = 0.12
    img = img.reshape(px, ss, px, ss, 3).mean(axis=(1, 3))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


@mcp.tool()
def render_preview(name: str, views: str | list[str] = '["iso"]', size_px: int = 600):
    """Render a shaded PNG preview of a model so its shape can be checked visually.

    Returns the image together with the path it was saved to. Views are placed
    side by side, left to right, in the order given.

    Args:
        name: Name of a previously created model
        views: List of views, e.g. ["iso", "front", "top"].
            Supported: iso (from front-right-top), iso_back (from back-left-top),
            front, back, left, right, top, bottom
        size_px: Width and height of each view in pixels, 100-2000 (default 600)
    """
    if name not in _models:
        return _not_found(name)

    try:
        import numpy as np
        from mcp.server.mcpserver import Image

        view_list = _as_list(views)
        unknown = [v for v in view_list if v.lower() not in _VIEWS]
        if unknown or not view_list:
            return json.dumps({"success": False, "error": f"Unknown views: {unknown}. Supported: {list(_VIEWS.keys())}"})
        size_px = max(100, min(int(size_px), 2000))

        shape = _models[name]["shape"]
        bb = _models[name]["bbox"]
        tolerance = max(max(bb["size"]), 1e-6) * 0.002
        verts, tris = shape.tessellate(tolerance)
        while len(tris) > 80_000:
            tolerance *= 3
            verts, tris = shape.tessellate(tolerance)
        if not tris:
            return json.dumps({"success": False, "error": "Model has no surfaces to render."})

        v = np.array([(p.X, p.Y, p.Z) for p in verts])
        t = np.array(tris)
        normals = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        lengths = np.linalg.norm(normals, axis=1)
        normals = normals / np.where(lengths == 0, 1, lengths)[:, None]

        panels = [_render_view(v, tris, normals, *_VIEWS[view.lower()], size_px) for view in view_list]
        png_path = _model_path(name, "png", suffix="_preview")
        _write_png(png_path, np.concatenate(panels, axis=1))

        info = json.dumps({"success": True, "name": name, "views": view_list, "png_path": png_path,
                           "size_mm": bb["size"], "triangles": len(tris)}, indent=2)
        return [info, Image(path=png_path)]

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Tier 2: Print Analysis ────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
def analyze_overhangs(name: str, max_angle: float = 45.0) -> str:
    """Analyze overhang faces that may need support material.

    Args:
        name: Name of a previously created model
        max_angle: Maximum unsupported overhang angle in degrees (default 45)
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    try:
        shape = _models[name]["shape"]
        result = _compute_overhangs(shape, max_angle)
        result["success"] = True
        result["name"] = name
        result["max_angle"] = max_angle
        # Show worst 10 overhang faces
        result["worst_overhangs"] = sorted(
            result.pop("overhang_faces"), key=lambda f: f["angle_deg"], reverse=True
        )[:10]
        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=_READ_ONLY)
def suggest_orientation(name: str) -> str:
    """Suggest optimal print orientation to minimize supports and maximize bed adhesion.

    Tests the 6 axis-aligned orientations (each side of the bounding box on the bed)
    and scores each by overhang area, bed contact, and height. Apply the winning
    rotation with transform_model: [{"rotate": <rotation>}, {"place_on_bed": true}].

    Args:
        name: Name of a previously created model
    """
    if name not in _models:
        return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(_models.keys())}"})

    try:
        shape = _models[name]["shape"]
        bb = shape.bounding_box()
        lo = (bb.min.X, bb.min.Y, bb.min.Z)
        hi = (bb.max.X, bb.max.Y, bb.max.Z)
        samples = _face_samples(shape)

        # (model direction that ends up pointing up, rotation that puts it there)
        orientations = [
            ((0, 0, 1), [0, 0, 0]),
            ((0, 0, -1), [180, 0, 0]),
            ((0, 1, 0), [90, 0, 0]),
            ((0, -1, 0), [270, 0, 0]),
            ((1, 0, 0), [0, 270, 0]),
            ((-1, 0, 0), [0, 90, 0]),
        ]

        candidates = []
        for up, rotation in orientations:
            axis = max(range(3), key=lambda i: abs(up[i]))
            floor = lo[axis] if up[axis] > 0 else -hi[axis]
            height = hi[axis] - lo[axis]
            stats = _overhang_stats(samples, up, floor, 45.0)

            # Score: lower is better (minimize overhangs and height, maximize bed contact)
            score = stats["overhang_area"] - stats["bed_area"] * 2 + height * 0.5
            candidates.append({
                "rotation": rotation,
                "overhang_area": round(stats["overhang_area"], 1),
                "bed_contact_area": round(stats["bed_area"], 1),
                "height_mm": round(height, 1),
                "score": round(score, 1),
            })

        candidates.sort(key=lambda c: c["score"])

        return json.dumps({
            "success": True,
            "name": name,
            "best": candidates[0],
            "top_candidates": candidates,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Tier 2: Utility ──────────────────────────────────────────────────────────

@mcp.tool()
def shrinkage_compensation(name: str, source_name: str, material: str = "PLA") -> str:
    """Scale a model to compensate for material shrinkage after printing.

    Args:
        name: Name for the compensated model
        source_name: Name of the source model
        material: Filament material (default PLA). Supports PLA, PETG, ABS, ASA, TPU, Nylon.
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    mat = material.upper()
    if mat not in _MATERIAL_PROPERTIES:
        return json.dumps({"success": False, "error": f"Unknown material: {material}. Supported: {list(_MATERIAL_PROPERTIES.keys())}"})

    try:
        shrinkage = _MATERIAL_PROPERTIES[mat]["shrinkage"]
        factor = 1.0 / (1.0 - shrinkage)

        shape = _models[source_name]["shape"]
        compensated = shape.scale(factor)

        entry = _shape_to_model_entry(compensated, code=f"shrinkage compensation of {source_name} for {mat} (×{factor:.5f})")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "material": mat,
            "shrinkage_pct": round(shrinkage * 100, 2),
            "scale_factor": round(factor, 5),
            "original_bbox": _models[source_name]["bbox"],
            "compensated_bbox": entry["bbox"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def pack_models(name: str, model_names: str | list[str], padding: float = 5.0) -> str:
    """Arrange multiple models compactly on the build plate for batch printing.

    Args:
        name: Name for the packed arrangement
        model_names: List of model names to pack, e.g. ["part_a", "part_b"]. Orient each part first.
        padding: Spacing between parts in mm (default 5.0)
    """
    try:
        from build123d import pack, Compound

        names = _as_list(model_names)
        shapes = []
        for n in names:
            if n not in _models:
                return json.dumps({"success": False, "error": f"Model '{n}' not found. Available: {list(_models.keys())}"})
            shapes.append(_models[n]["shape"])

        packed = pack(shapes, padding, align_z=True)
        compound = Compound(children=list(packed))

        entry = _shape_to_model_entry(compound, code=f"pack of {names}")
        _models[name] = entry

        positions = []
        for i, s in enumerate(packed):
            bb = s.bounding_box()
            positions.append({
                "model": names[i],
                "center": [round(bb.min.X + (bb.max.X - bb.min.X) / 2, 1),
                           round(bb.min.Y + (bb.max.Y - bb.min.Y) / 2, 1)],
            })

        return json.dumps({
            "success": True,
            "name": name,
            "packed_count": len(names),
            "positions": positions,
            "bbox": entry["bbox"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def convert_format(input_path: str, output_path: str) -> str:
    """Convert a 3D model file between formats (STL, STEP, 3MF, BREP).

    Args:
        input_path: Path to the input file
        output_path: Path for the output file (format determined by extension)
    """
    try:
        in_ext = os.path.splitext(input_path)[1].lower()
        out_ext = os.path.splitext(output_path)[1].lower()

        if in_ext not in (".stl", ".3mf", ".step", ".stp", ".brep"):
            return json.dumps({"success": False, "error": f"Unsupported input format: {in_ext}"})
        if out_ext not in (".stl", ".3mf", ".step", ".stp", ".brep"):
            return json.dumps({"success": False, "error": f"Unsupported output format: {out_ext}"})

        shape = _import_shape(input_path)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        _export_shape(shape, output_path)

        return json.dumps({
            "success": True,
            "input": input_path,
            "output": output_path,
            "input_format": in_ext,
            "output_format": out_ext,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Tier 2: Text & Features ──────────────────────────────────────────────────

@mcp.tool()
def add_text(name: str, source_name: str, text: str, face: str = "top",
             font_size: float = 10.0, depth: float = 1.0, font: str = "Arial",
             emboss: bool = True) -> str:
    """Emboss or deboss text onto a model face.

    Args:
        name: Name for the resulting model
        source_name: Name of the source model
        text: Text string to add
        face: Side to place text on - "top"/"bottom" (+Z/-Z), "front"/"back" (-Y/+Y),
            "right"/"left" (+X/-X). Text is centred on that face and reads upright when
            viewed from that side (check with render_preview using the same view name).
        font_size: Font size in mm (default 10)
        depth: Extrusion depth in mm (default 1.0)
        font: Font name (default "Arial")
        emboss: True to raise text (emboss), False to cut text (deboss)
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import (BuildPart, BuildSketch, Text as B3dText, Plane as B3dPlane,
                                Pos, extrude, Mode)

        shape = _models[source_name]["shape"]
        target_face = _select_face(shape, face)
        fc = target_face.center()

        # Determine sketch plane and extrude direction based on face
        face_normal = target_face.normal_at()
        n = (face_normal.X, face_normal.Y, face_normal.Z)
        # Text reads left to right when looking at the face, with Z up on side faces
        # and +Y up on the top and bottom.
        if abs(n[2]) > 0.9:
            x_dir = (1, 0, 0) if n[2] > 0 else (-1, 0, 0)
        else:
            x_dir = (-n[1], n[0], 0)
        sketch_plane = B3dPlane(origin=(fc.X, fc.Y, fc.Z), x_dir=x_dir, z_dir=n)

        with BuildPart() as text_part:
            with BuildSketch(sketch_plane):
                B3dText(text, font_size, font=font)
            # Raised text grows out of the face; cut text goes down into it.
            extrude(amount=depth if emboss else -depth)

        text_solid = text_part.part

        if emboss:
            result = shape + text_solid
        else:
            result = shape - text_solid

        entry = _shape_to_model_entry(result, code=f"{'emboss' if emboss else 'deboss'} '{text}' on {face} of {source_name}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "text": text,
            "face": face,
            "emboss": emboss,
            "depth_mm": depth,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def create_threaded_hole(name: str, source_name: str, position: str | list[float], thread_spec: str = "M3",
                          depth: float = 10.0, insert: bool = False, direction: str = "-Z") -> str:
    """Add a threaded or heat-set insert hole to a model.

    Args:
        name: Name for the resulting model
        source_name: Name of the source model
        position: [x, y, z] of the centre of the hole's opening, on the model surface
        thread_spec: ISO metric thread spec - M2, M2.5, M3, M4, M5, M6, M8, M10 (default M3)
        depth: Hole depth in mm, measured from the opening (default 10)
        insert: If true, use heat-set insert diameter instead of tap drill (default false)
        direction: Drilling direction from the opening - "-Z" (down, default), "+Z", "-X", "+X", "-Y", "+Y"
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    spec = thread_spec.upper()
    if spec not in _ISO_THREAD_TABLE:
        return json.dumps({"success": False, "error": f"Unknown thread spec: {thread_spec}. Supported: {list(_ISO_THREAD_TABLE.keys())}"})

    try:
        from build123d import Cylinder, Pos, Rot

        pos = _as_list(position)
        thread = _ISO_THREAD_TABLE[spec]
        diameter = thread["insert_drill"] if insert else thread["tap_drill"]
        radius = diameter / 2.0

        # direction -> (unit vector, rotation taking the cylinder's Z axis onto it)
        directions = {
            "-Z": ((0, 0, -1), Rot(0, 0, 0)), "+Z": ((0, 0, 1), Rot(0, 0, 0)),
            "-X": ((-1, 0, 0), Rot(0, 90, 0)), "+X": ((1, 0, 0), Rot(0, 90, 0)),
            "-Y": ((0, -1, 0), Rot(90, 0, 0)), "+Y": ((0, 1, 0), Rot(90, 0, 0)),
        }
        key = direction.upper() if direction[:1] in "+-" else f"+{direction.upper()}"
        if key not in directions:
            return json.dumps({"success": False, "error": f"Unknown direction: {direction}. Use {list(directions.keys())}."})
        vec, rot = directions[key]

        # Start slightly outside the surface so the opening is cut cleanly.
        overshoot = 0.1
        length = depth + overshoot
        mid = [p + v * (length / 2 - overshoot) for p, v in zip(pos, vec)]
        hole = Pos(*mid) * (rot * Cylinder(radius, length))
        shape = _models[source_name]["shape"]
        result = shape - hole

        entry = _shape_to_model_entry(result, code=f"{spec} {'insert' if insert else 'threaded'} hole at {pos}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "thread_spec": spec,
            "hole_type": "heat-set insert" if insert else "tap drill",
            "diameter_mm": diameter,
            "depth_mm": depth,
            "position": pos,
            "direction": key,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def create_enclosure(name: str, inner_width: float, inner_depth: float, inner_height: float,
                      wall: float = 2.0, lid_type: str = "snap", features: str | list[str] = "[]") -> str:
    """Generate a parametric electronics enclosure with lid.

    Creates two models: name_body and name_lid.

    Args:
        name: Base name for the enclosure parts
        inner_width: Interior width (X) in mm
        inner_depth: Interior depth (Y) in mm
        inner_height: Interior height (Z) in mm
        wall: Wall thickness in mm (default 2.0)
        lid_type: "snap" for a friction-fit lid with an alignment ridge, "screw" for a
            flat lid with four M2.5 clearance holes; screw posts are added automatically (default "snap")
        features: List of features, e.g. ["vent_slots", "cable_hole"].
            Supported: "vent_slots" (back wall, +Y), "cable_hole" (6mm, front wall, -Y),
            "screw_posts" (four corner posts reaching the lid, drilled for self-tapping M2.5 screws)

    The body sits on Z=0 centred on X/Y, open side up. The lid is modelled exterior face
    down, which is how it prints; flip it over to close the box.
    """
    try:
        from build123d import Box, Cylinder, Pos, Rot

        feat_list = _as_list(features)
        if lid_type not in ("snap", "screw"):
            return json.dumps({"success": False, "error": f"Unknown lid_type: {lid_type}. Use snap or screw."})
        known = {"vent_slots", "screw_posts", "cable_hole"}
        if set(feat_list) - known:
            return json.dumps({"success": False, "error": f"Unknown features: {sorted(set(feat_list) - known)}. Supported: {sorted(known)}"})
        if lid_type == "screw" and "screw_posts" not in feat_list:
            feat_list.append("screw_posts")  # a screw lid needs something to screw into

        ow = inner_width + 2 * wall
        od = inner_depth + 2 * wall
        oh = inner_height + wall  # wall on bottom, open on top

        # Body: outer box minus inner cavity
        outer = Pos(0, 0, oh / 2) * Box(ow, od, oh)
        cavity = Pos(0, 0, wall + inner_height / 2) * Box(inner_width, inner_depth, inner_height)
        body = outer - cavity

        # Lip for lid alignment (ridge inside top edge)
        lip_h = 2.0
        lip_w = wall / 2
        lip_outer = Pos(0, 0, oh + lip_h / 2) * Box(ow, od, lip_h)
        lip_inner = Pos(0, 0, oh + lip_h / 2) * Box(ow - 2 * lip_w, od - 2 * lip_w, lip_h)
        lip = lip_outer - lip_inner
        body = body + lip

        # Features
        if "screw_posts" in feat_list:
            post_r = 3.0
            post_h = inner_height + lip_h  # up to the underside of the lid
            hole_r = _ISO_THREAD_TABLE["M2.5"]["tap_drill"] / 2  # the screw cuts its own thread
            for sx, sy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
                px = sx * (inner_width / 2 - post_r - 1)
                py = sy * (inner_depth / 2 - post_r - 1)
                post = Pos(px, py, wall + post_h / 2) * Cylinder(post_r, post_h)
                hole = Pos(px, py, wall + post_h / 2) * Cylinder(hole_r, post_h)
                body = body + post - hole

        if "vent_slots" in feat_list:
            slot_w = 1.5
            slot_h = inner_height * 0.6
            slot_spacing = 4.0
            n_slots = int(inner_width * 0.6 / slot_spacing)
            start_x = -(n_slots - 1) * slot_spacing / 2
            for i in range(n_slots):
                sx = start_x + i * slot_spacing
                # Centered in the wall and longer than it, so the slot goes all the way through
                slot = Pos(sx, od / 2 - wall / 2, wall + inner_height * 0.3 + slot_h / 2) * Box(slot_w, wall + 2, slot_h)
                body = body - slot

        if "cable_hole" in feat_list:
            cable_r = 3.0
            cable_hole = Pos(0, -od / 2 + wall / 2, wall + inner_height / 2) * (Rot(90, 0, 0) * Cylinder(cable_r, wall + 2))
            body = body - cable_hole

        # Lid
        lid_clearance = 0.2
        lid = Pos(0, 0, wall / 2) * Box(ow, od, wall)
        if lid_type == "snap":
            ridge_h = lip_h - lid_clearance
            ridge_outer = Pos(0, 0, wall + ridge_h / 2) * Box(
                ow - 2 * lip_w - lid_clearance, od - 2 * lip_w - lid_clearance, ridge_h)
            ridge_inner = Pos(0, 0, wall + ridge_h / 2) * Box(
                ow - 2 * lip_w - lid_clearance - 2 * lip_w, od - 2 * lip_w - lid_clearance - 2 * lip_w, ridge_h)
            lid = lid + (ridge_outer - ridge_inner)
        elif lid_type == "screw":
            hole_r = _ISO_THREAD_TABLE["M2.5"]["clearance_drill"] / 2
            for sx, sy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
                px = sx * (inner_width / 2 - 3.0 - 1)
                py = sy * (inner_depth / 2 - 3.0 - 1)
                screw_hole = Pos(px, py, wall / 2) * Cylinder(hole_r, wall + 2)
                lid = lid - screw_hole

        body_entry = _shape_to_model_entry(body, code=f"enclosure body {inner_width}x{inner_depth}x{inner_height}")
        lid_entry = _shape_to_model_entry(lid, code=f"enclosure lid for {name}")
        _models[f"{name}_body"] = body_entry
        _models[f"{name}_lid"] = lid_entry

        return json.dumps({
            "success": True,
            "body": {"name": f"{name}_body", "bbox": body_entry["bbox"], "volume": body_entry["volume"]},
            "lid": {"name": f"{name}_lid", "bbox": lid_entry["bbox"], "volume": lid_entry["volume"]},
            "inner_dimensions": [inner_width, inner_depth, inner_height],
            "outer_dimensions": [ow, od, oh],
            "wall_thickness": wall,
            "lid_type": lid_type,
            "features": feat_list,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def split_model_by_color(name: str, source_name: str, assignments: str | list[dict]) -> str:
    """Split a model into separate STL files by face direction for multi-color printing.

    Each directional assignment takes a slab of the model `depth` mm thick at that side
    of the bounding box (e.g. "top" = the top 0.8mm). "rest" takes whatever is left.
    The parts fit together exactly and are also stored as models named <name>_filament<N>.

    Args:
        name: Base name for the output files
        source_name: Name of the source model
        assignments: List of color assignments, applied in order, e.g.
            '[{"faces": "top", "color": "#FF0000", "filament": 1, "depth": 0.8},
              {"faces": "rest", "color": "#FFFFFF", "filament": 0}]'
            faces: "top"/"bottom" (+Z/-Z), "front"/"back" (-Y/+Y), "right"/"left" (+X/-X), or "rest".
            depth: slab thickness in mm (default 0.8).
    """
    if source_name not in _models:
        return json.dumps({"success": False, "error": f"Model '{source_name}' not found. Available: {list(_models.keys())}"})

    try:
        from build123d import Box, Pos

        shape = _models[source_name]["shape"]
        assigns = _as_list(assignments)

        bb = shape.bounding_box()
        size = max(bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z) * 2 + 100
        cx = (bb.max.X + bb.min.X) / 2
        cy = (bb.max.Y + bb.min.Y) / 2
        cz = (bb.max.Z + bb.min.Z) / 2

        # Slab of thickness d at each side of the bounding box (matches _select_face naming)
        def slab(face_dir: str, d: float):
            if face_dir == "top":
                return Pos(cx, cy, bb.max.Z - d / 2) * Box(size, size, d)
            if face_dir == "bottom":
                return Pos(cx, cy, bb.min.Z + d / 2) * Box(size, size, d)
            if face_dir == "front":
                return Pos(cx, bb.min.Y + d / 2, cz) * Box(size, d, size)
            if face_dir == "back":
                return Pos(cx, bb.max.Y - d / 2, cz) * Box(size, d, size)
            if face_dir == "right":
                return Pos(bb.max.X - d / 2, cy, cz) * Box(d, size, size)
            if face_dir == "left":
                return Pos(bb.min.X + d / 2, cy, cz) * Box(d, size, size)
            return None

        outputs = []
        remaining = shape
        for asgn in assigns:
            face_dir = asgn.get("faces", "rest")
            color = asgn.get("color", "#000000")
            filament = asgn.get("filament", 0)
            depth = float(asgn.get("depth", 0.8))

            if face_dir == "rest":
                part = remaining
                remaining = None
            else:
                cutter = slab(face_dir, depth)
                if cutter is None:
                    return json.dumps({"success": False, "error": f"Unknown face direction: {face_dir}. Use top, bottom, front, back, left, right, or rest."})
                if remaining is None:
                    return json.dumps({"success": False, "error": '"rest" must be the last assignment.'})
                part = remaining & cutter
                remaining = remaining - cutter

            entry = _shape_to_model_entry(part, code=f"{face_dir} color region of {source_name}") if part is not None else None
            if entry is None or not entry["volume"]:
                return json.dumps({"success": False, "error": f"Assignment '{face_dir}' selects no material."})

            part_name = f"{name}_filament{filament}"
            _models[part_name] = entry
            stl_path = _model_path(name, "stl", suffix=f"_filament{filament}")
            _export_shape(part, stl_path)
            outputs.append({
                "faces": face_dir,
                "color": color,
                "filament": filament,
                "model": part_name,
                "volume": entry["volume"],
                "stl_path": stl_path,
            })

        return json.dumps({
            "success": True,
            "name": name,
            "source": source_name,
            "outputs": outputs,
            "note": "Import all STLs into Bambu Studio together (as one object with multiple parts) and assign a filament per part.",
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Tier 3: Parametric Components ─────────────────────────────────────────────

@mcp.tool()
def create_snap_fit(name: str, snap_type: str = "cantilever", params: str | dict = "{}") -> str:
    """Generate a snap-fit joint component for assembly.

    Args:
        name: Name for the snap-fit model
        snap_type: Joint type - "cantilever" (default)
        params: Dimensions in mm as a dict (JSON string also accepted). For cantilever:
            beam_length (10), beam_width (5), beam_thickness (1.5),
            hook_depth (1.0), hook_length (2.0).
            The beam stands along +Z on a base tab, with the hook facing +X at the tip.
    """
    try:
        from build123d import Box, Pos

        p = _as_json(params) or {}

        if snap_type == "cantilever":
            bl = p.get("beam_length", 10.0)
            bw = p.get("beam_width", 5.0)
            bt = p.get("beam_thickness", 1.5)
            hd = p.get("hook_depth", 1.0)
            hl = p.get("hook_length", 2.0)

            # Beam body
            beam = Pos(bt / 2, 0, bl / 2) * Box(bt, bw, bl)
            # Hook at the top
            hook = Pos(bt / 2 + hd / 2, 0, bl - hl / 2) * Box(hd, bw, hl)
            # Base mounting tab
            base_tab = Pos(bt / 2, 0, -bt / 2) * Box(bt + hd, bw, bt)
            result = beam + hook + base_tab

        else:
            return json.dumps({"success": False, "error": f"Unknown snap_type: {snap_type}. Supported: cantilever"})

        entry = _shape_to_model_entry(result, code=f"snap_fit {snap_type}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "type": snap_type,
            "params": p,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def create_gear(name: str, module: float = 1.0, teeth: int = 20, pressure_angle: float = 20.0,
                thickness: float = 5.0, bore: float = 0.0) -> str:
    """Generate an involute spur gear.

    Args:
        name: Name for the gear model
        module: Gear module in mm — tooth size (default 1.0)
        teeth: Number of teeth (default 20)
        pressure_angle: Pressure angle in degrees (default 20)
        thickness: Gear thickness in mm (default 5)
        bore: Center bore diameter in mm, 0 for solid (default 0)
    """
    try:
        try:
            from bd_warehouse.gear import SpurGear
        except ImportError:
            return json.dumps({"success": False, "error": "create_gear needs the bd_warehouse package: pip install bd_warehouse"})

        result = SpurGear(module=module, tooth_count=teeth, thickness=thickness,
                          pressure_angle=pressure_angle)

        # Bore hole
        if bore > 0:
            from build123d import Cylinder, Pos
            gbb = result.bounding_box()
            bore_hole = Pos(0, 0, (gbb.min.Z + gbb.max.Z) / 2) * Cylinder(bore / 2, thickness + 2)
            result = result - bore_hole

        entry = _shape_to_model_entry(result, code=f"spur gear m={module} z={teeth} pa={pressure_angle}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "module": module,
            "teeth": teeth,
            "pressure_angle": pressure_angle,
            "pitch_diameter": round(module * teeth, 2),
            "outer_diameter": round(module * teeth + 2 * module, 2),
            "thickness": thickness,
            "bore": bore,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def create_hinge(name: str, hinge_type: str = "pin", params: str | dict = "{}") -> str:
    """Generate a pin hinge assembly.

    Creates three models: name_leaf_a, name_leaf_b, and name_pin. The leaves are
    modelled in their assembled, laid-flat position with `clearance` between all
    moving surfaces; print them separately and join them with the pin.

    Args:
        name: Base name for the hinge parts
        hinge_type: Hinge type - "pin" (default)
        params: Dimensions in mm as a dict (JSON string also accepted):
            width (30), leaf_length (20), leaf_thickness (2),
            pin_diameter (3), clearance (0.3), barrel_count (3)
    """
    if hinge_type != "pin":
        return json.dumps({"success": False, "error": f"Unknown hinge_type: {hinge_type}. Supported: pin"})

    try:
        from build123d import Box, Cylinder, Pos, Rot

        p = _as_json(params) or {}
        width = p.get("width", 30.0)
        leaf_len = p.get("leaf_length", 20.0)
        leaf_t = p.get("leaf_thickness", 2.0)
        pin_d = p.get("pin_diameter", 3.0)
        clearance = p.get("clearance", 0.3)
        barrel_count = p.get("barrel_count", 3)

        barrel_r = pin_d / 2 + leaf_t
        total_segments = barrel_count * 2 + 1
        seg_width = width / total_segments
        knuckle_len = seg_width - clearance  # axial gap between neighbouring knuckles
        plate_edge = barrel_r + clearance    # each plate stays clear of the other leaf's knuckles

        # The pin axis runs along X at y=0, z=barrel_r. Leaf A lies on -Y, leaf B on +Y.
        leaf_a = Pos(0, -(plate_edge + leaf_len / 2), leaf_t / 2) * Box(width, leaf_len, leaf_t)
        leaf_b = Pos(0, plate_edge + leaf_len / 2, leaf_t / 2) * Box(width, leaf_len, leaf_t)

        for i in range(total_segments):
            bx = -width / 2 + seg_width * (i + 0.5)
            barrel = Pos(bx, 0, barrel_r) * (Rot(0, 90, 0) * Cylinder(barrel_r, knuckle_len))
            # Web joining the knuckle to its own plate
            side = -1 if i % 2 == 0 else 1
            web = Pos(bx, side * plate_edge / 2, leaf_t / 2) * Box(knuckle_len, plate_edge, leaf_t)

            if i % 2 == 0:
                leaf_a = leaf_a + barrel + web
            else:
                leaf_b = leaf_b + barrel + web

        # Pin hole through all barrels
        pin_hole = Pos(0, 0, barrel_r) * (Rot(0, 90, 0) * Cylinder(pin_d / 2 + clearance / 2, width + 2))
        leaf_a = leaf_a - pin_hole
        leaf_b = leaf_b - pin_hole
        pin = Pos(0, 0, barrel_r) * (Rot(0, 90, 0) * Cylinder(pin_d / 2, width))

        entry_a = _shape_to_model_entry(leaf_a, code="hinge leaf A")
        entry_b = _shape_to_model_entry(leaf_b, code="hinge leaf B")
        entry_pin = _shape_to_model_entry(pin, code="hinge pin")
        _models[f"{name}_leaf_a"] = entry_a
        _models[f"{name}_leaf_b"] = entry_b
        _models[f"{name}_pin"] = entry_pin

        return json.dumps({
            "success": True,
            "leaf_a": {"name": f"{name}_leaf_a", "bbox": entry_a["bbox"], "volume": entry_a["volume"]},
            "leaf_b": {"name": f"{name}_leaf_b", "bbox": entry_b["bbox"], "volume": entry_b["volume"]},
            "pin": {"name": f"{name}_pin", "bbox": entry_pin["bbox"], "volume": entry_pin["volume"]},
            "params": {"width": width, "leaf_length": leaf_len, "pin_diameter": pin_d,
                       "barrel_count": barrel_count, "clearance": clearance},
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def create_dovetail(name: str, dovetail_type: str = "male", width: float = 20.0, height: float = 10.0,
                     depth: float = 15.0, angle: float = 10.0, clearance: float = 0.2) -> str:
    """Generate a dovetail joint (male or female) for multi-part assemblies.

    Args:
        name: Name for the dovetail model
        dovetail_type: "male" or "female" (default "male")
        width: Base width in mm (default 20)
        height: Height in mm (default 10)
        depth: Extrusion depth in mm (default 15)
        angle: Dovetail angle in degrees (default 10)
        clearance: Fit clearance in mm, applied to female only (default 0.2)
    """
    try:
        from build123d import Box, Pos, BuildPart, BuildSketch, BuildLine, Plane as B3dPlane, Line, make_face, extrude

        if dovetail_type not in ("male", "female"):
            return json.dumps({"success": False, "error": f"Unknown dovetail_type: {dovetail_type}. Use male or female."})
        spec_height = height
        angle_rad = math.radians(angle)
        taper = height * math.tan(angle_rad)
        top_half = width / 2 + taper
        bot_half = width / 2

        if dovetail_type == "female":
            bot_half += clearance
            top_half += clearance
            height += clearance

        # Trapezoidal profile: wider at top
        with BuildPart() as part:
            with BuildSketch(B3dPlane.XY):
                with BuildLine():
                    Line((-bot_half, 0), (-top_half, height))
                    Line((-top_half, height), (top_half, height))
                    Line((top_half, height), (bot_half, 0))
                    Line((bot_half, 0), (-bot_half, 0))
                make_face()
            extrude(amount=depth)

        if dovetail_type == "female":
            block_w = width + 2 * taper + 4 * clearance + 4
            block_h = height + clearance + 2
            block = Pos(0, block_h / 2, depth / 2) * Box(block_w, block_h, depth)
            result = block - part.part
        else:
            result = part.part

        entry = _shape_to_model_entry(result, code=f"dovetail {dovetail_type} {width}x{height}x{depth}")
        _models[name] = entry

        return json.dumps({
            "success": True,
            "name": name,
            "type": dovetail_type,
            "width": width,
            "height": spec_height,
            "depth": depth,
            "angle": angle,
            "clearance": clearance,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool()
def generate_label(name: str, text: str, size: str | list[float] = "[60, 20, 2]", font_size: float = 8.0,
                    qr_data: str = "") -> str:
    """Generate a 3D-printable label with embossed text and optional QR code.

    Args:
        name: Name for the label model
        text: Text to emboss on the label
        size: [width, height, thickness] in mm (default [60, 20, 2])
        font_size: Font size in mm (default 8). Reduced automatically if the text would not
            fit on the plate; the response reports font_size_used and a warning.
        qr_data: Data to encode as QR code (optional, empty string to skip)
    """
    try:
        from build123d import Box, Pos, BuildPart, BuildSketch, Text as B3dText, Plane as B3dPlane, extrude

        dims = _as_list(size)
        w, h, t = dims[0], dims[1], dims[2]
        text_depth = 0.6

        # Base plate
        plate = Pos(0, 0, t / 2) * Box(w, h, t)

        # QR code: one box per horizontal run of dark modules, all fused in a single operation
        qr_boxes = []
        qr_area = 0.0
        if qr_data:
            try:
                import qrcode
            except ImportError:
                return json.dumps({"success": False, "error": "QR codes need the qrcode package: pip install qrcode"})
            qr = qrcode.QRCode(box_size=1, border=1)
            qr.add_data(qr_data)
            qr.make(fit=True)
            matrix = qr.get_matrix()
            n = len(matrix)

            # Fit QR into right portion of label
            qr_area = min(h * 0.8, w * 0.3)
            module_size = qr_area / n
            qr_left = w / 2 - qr_area - 2
            qr_bottom = -qr_area / 2

            for row in range(n):
                col = 0
                while col < n:
                    if not matrix[row][col]:
                        col += 1
                        continue
                    start = col
                    while col < n and matrix[row][col]:
                        col += 1
                    run = col - start
                    mx = qr_left + (start + run / 2) * module_size
                    my = qr_bottom + (n - 1 - row + 0.5) * module_size
                    qr_boxes.append(Pos(mx, my, t + text_depth / 2) * Box(run * module_size, module_size, text_depth))

        # Embossed text, centred in the space left of the QR code and shrunk to fit if needed
        margin = 2.0
        qr_width = qr_area + margin if qr_boxes else 0.0
        text_x = -qr_width / 2
        avail_w = w - 2 * margin - qr_width
        avail_h = h - 2 * margin
        if avail_w <= 0 or avail_h <= 0:
            return json.dumps({"success": False, "error": f"A {w}x{h}mm label is too small for text with {margin}mm margins."})

        def make_text(fs: float):
            with BuildPart() as text_part:
                with BuildSketch(B3dPlane.XY.offset(t)):
                    B3dText(text, fs)
                extrude(amount=text_depth)
            return text_part.part

        used_font_size = font_size
        text_solid = make_text(used_font_size)
        tbb = text_solid.bounding_box()
        fit = min(avail_w / (tbb.max.X - tbb.min.X), avail_h / (tbb.max.Y - tbb.min.Y))
        warnings = []
        if fit < 1:
            used_font_size = round(font_size * fit * 0.98, 2)
            text_solid = make_text(used_font_size)
            warnings.append(f"Text did not fit at {font_size}mm; font size reduced to {used_font_size}mm. "
                            "Use a larger `size` to keep the requested font size.")
            if used_font_size < 3:
                warnings.append("Text under 3mm tall prints poorly with a 0.4mm nozzle.")
        result = plate + Pos(text_x, 0, 0) * text_solid
        if qr_boxes:
            result = result.fuse(*qr_boxes)

        entry = _shape_to_model_entry(result, code=f"label '{text}'")
        _models[name] = entry

        # Export
        stl_path = _model_path(name, "stl")
        _export_shape(result, stl_path)

        return json.dumps({
            "success": True,
            "name": name,
            "text": text,
            "size_mm": dims,
            "font_size_used": used_font_size,
            "warnings": warnings,
            "has_qr": bool(qr_boxes),
            "stl_path": stl_path,
            "bbox": entry["bbox"],
            "volume": entry["volume"],
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Tier 3: Community ─────────────────────────────────────────────────────────

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
def search_models(query: str, source: str = "thingiverse", max_results: int = 10) -> str:
    """Search for 3D models on Thingiverse.

    Requires THINGIVERSE_API_KEY environment variable.

    Args:
        query: Search query string
        source: Model source - "thingiverse" (default)
        max_results: Maximum number of results (default 10)
    """
    if source.lower() != "thingiverse":
        return json.dumps({"success": False, "error": f"Unsupported source: {source}. Currently only 'thingiverse' is supported."})

    api_key = os.environ.get("THINGIVERSE_API_KEY", "")
    if not api_key:
        return json.dumps({
            "success": False,
            "error": "THINGIVERSE_API_KEY environment variable not set. "
                     "Register at https://www.thingiverse.com/developers to get an API key.",
        })

    try:
        import urllib.request
        import urllib.parse

        encoded_query = urllib.parse.quote(query)
        url = f"https://api.thingiverse.com/search/{encoded_query}?type=things&per_page={max_results}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})

        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())

        results = []
        hits = data if isinstance(data, list) else data.get("hits", data.get("things", []))
        for item in hits[:max_results]:
            results.append({
                "title": item.get("name", ""),
                "author": item.get("creator", {}).get("name", "") if isinstance(item.get("creator"), dict) else "",
                "url": item.get("public_url", ""),
                "thumbnail": item.get("thumbnail", ""),
                "like_count": item.get("like_count", 0),
                "download_count": item.get("download_count", 0),
            })

        return json.dumps({
            "success": True,
            "query": query,
            "source": source,
            "result_count": len(results),
            "results": results,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


# ── Publishing Tools ──────────────────────────────────────────────────────────


def _ensure_exported(name: str, fmt: str = "stl") -> str:
    """Ensure a model is exported and return the file path."""
    if name not in _models:
        raise ValueError(f"Model '{name}' not found. Use list_models() to see available models.")
    fmt = fmt.lower().strip(".")
    if fmt not in ("stl", "step", "3mf"):
        raise ValueError(f"Unsupported format for publishing: {fmt}")
    # Always re-export so the published file matches the model as it is now.
    path = _model_path(name, fmt)
    _export_shape(_models[name]["shape"], path)
    return path


@mcp.tool(annotations=_PUBLISH)
def publish_github_release(
    name: str,
    repo: str,
    tag: str,
    description: str = "",
    formats: str | list[str] = '["stl", "step"]',
    draft: bool = False,
) -> str:
    """Publish a model to GitHub Releases.

    Uploads STL/STEP files as release assets. Requires the `gh` CLI to be
    installed and authenticated, OR a GITHUB_TOKEN environment variable.

    Args:
        name: Model name (must exist in current session)
        repo: GitHub repo in "owner/repo" format (e.g. "brs077/my-models")
        tag: Release tag (e.g. "v1.0.0" or "box-v1")
        description: Release description/notes
        formats: List of formats to upload: stl, step, 3mf (default: ["stl", "step"])
        draft: If True, create as draft release
    """
    try:
        import subprocess
        import shutil

        fmt_list = _as_list(formats)

        # Export files
        files = []
        for fmt in fmt_list:
            path = _ensure_exported(name, fmt)
            files.append(path)

        # Check for gh CLI first (preferred)
        gh_path = shutil.which("gh")
        if gh_path:
            # Create release with gh CLI
            cmd = [gh_path, "release", "create", tag,
                   "--repo", repo,
                   "--title", f"{name} {tag}",
                   "--notes", description or f"3D model: {name}"]
            if draft:
                cmd.append("--draft")
            cmd.extend(files)

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                return json.dumps({
                    "success": False,
                    "error": f"gh release create failed: {result.stderr.strip()}",
                }, indent=2)

            release_url = result.stdout.strip()
            return json.dumps({
                "success": True,
                "method": "gh_cli",
                "release_url": release_url,
                "tag": tag,
                "repo": repo,
                "files_uploaded": [os.path.basename(f) for f in files],
            }, indent=2)

        # Fallback: GitHub REST API with GITHUB_TOKEN
        token = os.environ.get("GITHUB_TOKEN", "")
        if not token:
            return json.dumps({
                "success": False,
                "error": "Neither `gh` CLI nor GITHUB_TOKEN environment variable found. "
                         "Install gh (https://cli.github.com) or set GITHUB_TOKEN.",
            }, indent=2)

        import urllib.request
        import urllib.parse

        # Create release
        release_data = json.dumps({
            "tag_name": tag,
            "name": f"{name} {tag}",
            "body": description or f"3D model: {name}",
            "draft": draft,
        }).encode()

        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/releases",
            data=release_data,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            release = json.loads(resp.read().decode())

        upload_url_template = release["upload_url"].replace("{?name,label}", "")
        uploaded = []

        # Upload each file as asset
        for filepath in files:
            filename = os.path.basename(filepath)
            content_type = "application/sla" if filename.endswith(".stl") else "application/octet-stream"

            with open(filepath, "rb") as f:
                file_data = f.read()

            upload_url = f"{upload_url_template}?name={urllib.parse.quote(filename)}"
            req = urllib.request.Request(
                upload_url,
                data=file_data,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                    "Content-Type": content_type,
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                asset = json.loads(resp.read().decode())
                uploaded.append(asset.get("name", filename))

        return json.dumps({
            "success": True,
            "method": "github_api",
            "release_url": release.get("html_url", ""),
            "tag": tag,
            "repo": repo,
            "files_uploaded": uploaded,
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=_PUBLISH)
def publish_thingiverse(
    name: str,
    title: str,
    description: str = "",
    tags: str | list[str] = '["3dprinting"]',
    category: str = "3D Printing",
    is_wip: bool = True,
) -> str:
    """Publish a model to Thingiverse.

    Creates a new Thing and uploads the STL file. Requires THINGIVERSE_TOKEN
    environment variable (OAuth access token).

    Get a token: https://www.thingiverse.com/developers → Create App → OAuth flow.

    Args:
        name: Model name (must exist in current session)
        title: Thing title on Thingiverse
        description: Thing description (supports markdown)
        tags: List of tags, e.g. ["box", "organizer"]
        category: Thingiverse category name
        is_wip: If True, publish as work-in-progress (default: True for safety)
    """
    try:
        import urllib.request

        token = os.environ.get("THINGIVERSE_TOKEN", "")
        if not token:
            return json.dumps({
                "success": False,
                "error": "THINGIVERSE_TOKEN environment variable not set. "
                         "Create an app at https://www.thingiverse.com/developers and complete OAuth to get an access token.",
            }, indent=2)

        stl_path = _ensure_exported(name, "stl")
        tag_list = _as_list(tags)

        # Step 1: Create the Thing
        thing_data = json.dumps({
            "name": title,
            "description": description or f"3D-printable model: {title}",
            "tags": tag_list,
            "category": category,
            "is_wip": is_wip,
        }).encode()

        req = urllib.request.Request(
            "https://api.thingiverse.com/things",
            data=thing_data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            thing = json.loads(resp.read().decode())

        thing_id = thing.get("id")
        if not thing_id:
            return json.dumps({"success": False, "error": "Failed to create Thing — no ID returned", "response": thing}, indent=2)

        # Step 2: Upload the STL file
        filename = os.path.basename(stl_path)
        file_req_data = json.dumps({"filename": filename}).encode()

        req = urllib.request.Request(
            f"https://api.thingiverse.com/things/{thing_id}/files",
            data=file_req_data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            upload_info = json.loads(resp.read().decode())

        # Thingiverse returns S3 upload fields — perform multipart upload
        s3_action = upload_info.get("action", "")
        s3_fields = upload_info.get("fields", {})

        if s3_action and s3_fields:
            import io

            boundary = "----3dpMcpBoundary"
            body = io.BytesIO()

            for key, value in s3_fields.items():
                body.write(f"--{boundary}\r\n".encode())
                body.write(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode())
                body.write(f"{value}\r\n".encode())

            # Add file
            with open(stl_path, "rb") as f:
                file_data = f.read()
            body.write(f"--{boundary}\r\n".encode())
            body.write(f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode())
            body.write(b"Content-Type: application/sla\r\n\r\n")
            body.write(file_data)
            body.write(b"\r\n")
            body.write(f"--{boundary}--\r\n".encode())

            req = urllib.request.Request(
                s3_action,
                data=body.getvalue(),
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                pass  # S3 returns 204 on success

            # Step 3: Finalize the upload
            finalize_url = upload_info.get("finalize_url", f"https://api.thingiverse.com/things/{thing_id}/files/{upload_info.get('id', '')}/finalize")
            req = urllib.request.Request(
                finalize_url,
                headers={"Authorization": f"Bearer {token}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                pass

        thing_url = thing.get("public_url", f"https://www.thingiverse.com/thing:{thing_id}")
        return json.dumps({
            "success": True,
            "thing_id": thing_id,
            "thing_url": thing_url,
            "title": title,
            "file_uploaded": filename,
            "is_wip": is_wip,
            "note": "Published as WIP. Edit on Thingiverse to add images and finalize." if is_wip else "",
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=_PUBLISH)
def publish_myminifactory(
    name: str,
    title: str,
    description: str = "",
    tags: str | list[str] = '["3dprinting"]',
    category_id: int = 0,
) -> str:
    """Publish a model to MyMiniFactory.

    Creates a new object and uploads the STL file via 3-step API. Requires
    MYMINIFACTORY_TOKEN environment variable (OAuth access token).

    Get credentials: https://www.myminifactory.com/api-documentation

    Args:
        name: Model name (must exist in current session)
        title: Object title on MyMiniFactory
        description: Object description
        tags: List of tags
        category_id: MyMiniFactory category ID (0 = uncategorized)
    """
    try:
        import urllib.request

        token = os.environ.get("MYMINIFACTORY_TOKEN", "")
        if not token:
            return json.dumps({
                "success": False,
                "error": "MYMINIFACTORY_TOKEN environment variable not set. "
                         "Register at https://www.myminifactory.com/api-documentation for API access.",
            }, indent=2)

        stl_path = _ensure_exported(name, "stl")
        tag_list = _as_list(tags)

        # Step 1: Create the object
        object_data = json.dumps({
            "name": title,
            "description": description or f"3D-printable model: {title}",
            "tags": tag_list,
            "visibility": "draft",
        }).encode()

        req = urllib.request.Request(
            "https://www.myminifactory.com/api/v2/objects",
            data=object_data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            obj = json.loads(resp.read().decode())

        object_id = obj.get("id")
        if not object_id:
            return json.dumps({"success": False, "error": "Failed to create object", "response": obj}, indent=2)

        # Step 2: Upload the STL file
        filename = os.path.basename(stl_path)
        with open(stl_path, "rb") as f:
            file_data = f.read()

        boundary = "----3dpMcpBoundary"
        body = b""
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode()
        body += b"Content-Type: application/sla\r\n\r\n"
        body += file_data
        body += b"\r\n"
        body += f"--{boundary}--\r\n".encode()

        req = urllib.request.Request(
            f"https://www.myminifactory.com/api/v2/objects/{object_id}/files",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            upload_result = json.loads(resp.read().decode())

        object_url = obj.get("url", f"https://www.myminifactory.com/object/3d-print-{object_id}")
        return json.dumps({
            "success": True,
            "object_id": object_id,
            "object_url": object_url,
            "title": title,
            "file_uploaded": filename,
            "status": "draft",
            "note": "Published as draft. Visit MyMiniFactory to add images, set category, and publish.",
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


@mcp.tool(annotations=_PUBLISH)
def publish_cults3d(
    name: str,
    title: str,
    description: str = "",
    tags: str | list[str] = '["3dprinting"]',
    license: str = "creative_commons_attribution",
    free: bool = True,
    price_cents: int = 0,
) -> str:
    """Publish a model to Cults3D via their GraphQL API.

    Creates a new creation with metadata. NOTE: Cults3D requires files to be
    hosted at a URL — the STL is uploaded to a file hosting service or the user
    provides a URL. For simplicity, this tool creates the listing and provides
    instructions for manual file upload.

    Requires CULTS3D_API_KEY environment variable (API key from profile settings).

    Args:
        name: Model name (must exist in current session)
        title: Creation title on Cults3D
        description: Creation description (HTML allowed)
        tags: List of tags
        license: License type (e.g. "creative_commons_attribution")
        free: If True, publish as free model
        price_cents: Price in cents (only used if free=False)
    """
    try:
        import urllib.request
        import base64

        api_key = os.environ.get("CULTS3D_API_KEY", "")
        if not api_key:
            return json.dumps({
                "success": False,
                "error": "CULTS3D_API_KEY environment variable not set. "
                         "Get your API key from https://cults3d.com/en/pages/api",
            }, indent=2)

        stl_path = _ensure_exported(name, "stl")
        tag_list = _as_list(tags)

        # Cults3D uses GraphQL with Basic Auth (api_key as username, empty password)
        auth_str = base64.b64encode(f"{api_key}:".encode()).decode()

        # GraphQL mutation to create a creation
        query = """
        mutation CreateCreation($input: CreationInput!) {
            createCreation(input: $input) {
                creation {
                    id
                    slug
                    url
                }
                errors
            }
        }
        """

        variables = {
            "input": {
                "name": title,
                "description": description or f"3D-printable model: {title}",
                "tags": tag_list,
                "license": license,
                "free": free,
                "price": price_cents if not free else 0,
                "status": "draft",
            }
        }

        graphql_data = json.dumps({"query": query, "variables": variables}).encode()

        req = urllib.request.Request(
            "https://cults3d.com/graphql",
            data=graphql_data,
            headers={
                "Authorization": f"Basic {auth_str}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())

        creation_data = (result.get("data") or {}).get("createCreation") or {}
        errors = creation_data.get("errors") or result.get("errors") or []
        creation = creation_data.get("creation") or {}

        if errors:
            return json.dumps({"success": False, "errors": errors}, indent=2)

        return json.dumps({
            "success": True,
            "creation_id": creation.get("id"),
            "creation_url": creation.get("url", ""),
            "slug": creation.get("slug", ""),
            "title": title,
            "status": "draft",
            "stl_path": stl_path,
            "note": "Created as draft. Cults3D requires file upload through their web interface "
                    "or hosting files at a public URL. Upload the STL file manually at the creation URL.",
        }, indent=2)

    except Exception as e:
        return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
