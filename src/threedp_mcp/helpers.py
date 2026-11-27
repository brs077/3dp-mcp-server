"""Shared helper functions for 3DP MCP Server."""

import json
import math
import os
import re
import traceback

_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def sanitize_name(name: str) -> str:
    """Return the model name if it is safe to use as a directory name. Raises ValueError otherwise."""
    if not isinstance(name, str) or not _NAME_PATTERN.fullmatch(name):
        raise ValueError(
            f"Invalid model name {name!r}. Use 1-64 letters, digits, '_', '-' or '.', starting with a letter or digit."
        )
    return name


def safe_output_path(output_dir: str, *parts: str) -> str:
    """Join path parts under output_dir and verify the result stays inside it."""
    candidate = os.path.realpath(os.path.join(output_dir, *parts))
    real_output = os.path.realpath(output_dir)
    if not candidate.startswith(real_output + os.sep) and candidate != real_output:
        raise ValueError(f"Path escapes output directory: {candidate}")
    return candidate


def not_found(models: dict, name: str) -> str:
    """JSON error for a model name that is not in the session."""
    return json.dumps({"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"})


def model_path(output_dir: str, name: str, fmt: str, suffix: str = "") -> str:
    """Path of an output file for a model: <output_dir>/<name>/<name><suffix>.<fmt>. Creates the directory."""
    name = sanitize_name(name)
    model_dir = safe_output_path(output_dir, name)
    os.makedirs(model_dir, exist_ok=True)
    return os.path.join(model_dir, f"{name}{suffix}.{fmt}")


def store_and_export(models: dict, output_dir: str, name: str, shape, code: str) -> tuple[dict, str, str]:
    """Store a shape as a model and export STL + STEP. Returns (entry, stl_path, step_path)."""
    entry = shape_to_model_entry(shape, code=code)
    models[name] = entry
    stl_path = model_path(output_dir, name, "stl")
    step_path = model_path(output_dir, name, "step")
    export_shape(shape, stl_path)
    export_shape(shape, step_path)
    return entry, stl_path, step_path


def ensure_exported(name: str, models: dict, output_dir: str, fmt: str = "stl") -> str:
    """Export a model for publishing and return the file path.

    Always re-exports, so the published file matches the model as it is now.
    """
    if name not in models:
        raise ValueError(f"Model '{name}' not found. Use list_models() to see available models.")
    fmt = fmt.lower().strip(".")
    if fmt not in ("stl", "step", "3mf"):
        raise ValueError(f"Unsupported format for publishing: {fmt}")
    path = model_path(output_dir, name, fmt)
    export_shape(models[name]["shape"], path)
    return path


class ModelStore(dict):
    """Session model registry. Names become directory names, so they are restricted."""

    def __setitem__(self, name, entry):
        super().__setitem__(sanitize_name(name), entry)


def as_json(value):
    """Accept a native JSON value or a JSON string."""
    if isinstance(value, str):
        return json.loads(value) if value.strip() else None
    return value


def as_list(value) -> list:
    """Accept a list, a JSON list string, a comma-separated string, or a single item."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else []
        except json.JSONDecodeError:
            value = [v.strip() for v in value.split(",") if v.strip()]
    return list(value) if isinstance(value, (list, tuple)) else [value]


def shape_to_model_entry(shape, code: str = "") -> dict:
    """Convert a build123d shape into a model entry dict with bbox and volume."""
    bb = shape.bounding_box()

    def tidy(value: float) -> float:
        return round(value, 3) + 0.0  # adding 0.0 turns -0.0 into 0.0

    bbox = {
        "min": [tidy(bb.min.X), tidy(bb.min.Y), tidy(bb.min.Z)],
        "max": [tidy(bb.max.X), tidy(bb.max.Y), tidy(bb.max.Z)],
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


def run_build123d_code(code: str) -> dict:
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

    return shape_to_model_entry(result, code)


def code_error(e: Exception, code: str, line_offset: int) -> dict:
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


def export_shape(shape, path: str) -> None:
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


def import_shape(path: str):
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


def select_face(shape, direction: str):
    """Select the outermost face on a side: top/bottom = +Z/-Z, front/back = -Y/+Y, right/left = +X/-X."""
    all_faces = shape.faces()
    selectors = {
        "top": lambda f: f.center().Z,
        "bottom": lambda f: -f.center().Z,
        "front": lambda f: -f.center().Y,
        "back": lambda f: f.center().Y,
        "right": lambda f: f.center().X,
        "left": lambda f: -f.center().X,
    }
    key_fn = selectors.get(direction.lower())
    if key_fn is None:
        raise ValueError(f"Unknown face direction: {direction}. Use: {list(selectors.keys())}")
    return max(all_faces, key=key_fn)


def select_edges(shape, selector: str):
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


def face_samples(shape) -> list[dict]:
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
                samples.append(
                    {"face": i, "normal": (n.X, n.Y, n.Z), "point": (p.X, p.Y, p.Z), "area": face.area, "surface": None}
                )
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
            samples.append(
                {
                    "face": i,
                    "normal": (cross.X * scale, cross.Y * scale, cross.Z * scale),
                    "point": (centroid.X, centroid.Y, centroid.Z),
                    "area": length / 2,
                    "surface": face,
                }
            )
    return samples


def overhang_stats(samples: list[dict], up: tuple, floor: float, max_angle_deg: float = 45.0) -> dict:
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


def compute_overhangs(shape, max_angle_deg: float = 45.0) -> dict:
    """Compute overhang statistics for a shape as currently oriented (Z up)."""
    samples = face_samples(shape)
    total_area = sum(s["area"] for s in samples)
    stats = overhang_stats(samples, (0, 0, 1), shape.bounding_box().min.Z, max_angle_deg)
    return {
        "total_faces": len({s["face"] for s in samples}),
        "total_area": round(total_area, 2),
        "overhang_faces": stats["overhang_faces"],
        "overhang_face_count": len(stats["overhang_faces"]),
        "overhang_area": round(stats["overhang_area"], 2),
        "overhang_pct": round(stats["overhang_area"] / total_area * 100, 1) if total_area > 0 else 0,
    }


def min_wall_thickness(shape, max_rays: int = 600) -> dict:
    """Estimate wall thickness by casting a ray inward from each face sample to the opposite wall."""
    from build123d import Axis, Vertex

    by_face: dict[int, list] = {}
    for s in face_samples(shape):
        by_face.setdefault(s["face"], []).append(s)
    # Every face gets at least one ray; curved faces get several, spread across the face.
    per_face = max(1, min(9, max_rays // max(len(by_face), 1)))
    chosen = []
    for group in list(by_face.values())[:max_rays]:
        step = max(1, len(group) // per_face)
        chosen += group[step // 2 :: step][:per_face]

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
    return {
        "min_wall_mm": None if thinnest is None else round(thinnest, 3),
        "at": thin_point,
        "rays": rays,
        "sampled_all_faces": len(by_face) <= max_rays,
    }


def write_png(path: str, rgb) -> None:
    """Write an H x W x 3 uint8 array as a PNG using only the standard library."""
    import struct
    import zlib

    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6))
            + chunk(b"IEND", b"")
        )


def render_view(verts, tris, normals, forward, up, px: int):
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
        d = depth[min_y : max_y + 1, min_x : max_x + 1]
        hit = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9) & (zz > d)
        d[hit] = zz[hit]
        shade[min_y : max_y + 1, min_x : max_x + 1][hit] = lum[i]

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
