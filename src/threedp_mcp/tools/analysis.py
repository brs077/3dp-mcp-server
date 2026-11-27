"""Analysis and export tools — estimate, overhangs, orientation, preview, section, drawing, color split."""

import json
import math
import traceback

from threedp_mcp.constants import (
    MATERIAL_PROPERTIES,
    READ_ONLY,
    VIEWS,
)
from threedp_mcp.helpers import (
    as_list,
    compute_overhangs,
    export_shape,
    face_samples,
    model_path,
    not_found,
    overhang_stats,
    render_view,
    shape_to_model_entry,
    write_png,
)


def register(mcp, models: dict, output_dir: str):
    """Register analysis tools with the MCP server."""

    @mcp.tool(annotations=READ_ONLY)
    def estimate_print(
        name: str,
        infill_percent: float = 15.0,
        layer_height: float = 0.2,
        material: str = "PLA",
        cost_per_kg: float = 20.0,
    ) -> str:
        """Estimate filament usage, weight, cost, and print time for a model.

        A rough estimate (0.4mm nozzle, 2 perimeters, no supports); slice the model for exact figures.

        Args:
            name: Name of a previously created model
            infill_percent: Infill percentage (default 15)
            layer_height: Layer height in mm (default 0.2)
            material: Filament material - PLA, PETG, ABS, ASA, TPU, or Nylon (default PLA)
            cost_per_kg: Filament price in USD per kg (default 20)
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        if not 0 <= infill_percent <= 100:
            return json.dumps({"success": False, "error": "infill_percent must be between 0 and 100"})
        if not 0.04 <= layer_height <= 1.0:
            return json.dumps({"success": False, "error": "layer_height must be between 0.04 and 1.0 mm"})

        try:
            shape = models[name]["shape"]
            mat = material.upper()
            if mat not in MATERIAL_PROPERTIES:
                return json.dumps(
                    {
                        "success": False,
                        "error": f"Unknown material: {material}. Supported: {list(MATERIAL_PROPERTIES.keys())}",
                    }
                )

            density = MATERIAL_PROPERTIES[mat]["density"]  # g/cm^3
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
            layers = models[name]["bbox"]["size"][2] / layer_height
            avg_flow_mm3_s = 8.0 * (layer_height / 0.2)
            est_minutes = (used_volume_mm3 / avg_flow_mm3_s + layers * 3.0) / 60.0

            return json.dumps(
                {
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
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool(annotations=READ_ONLY)
    def analyze_overhangs(name: str, max_angle: float = 45.0) -> str:
        """Analyze overhang faces that may need support material.

        Args:
            name: Name of a previously created model
            max_angle: Maximum unsupported overhang angle in degrees (default 45)
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        try:
            shape = models[name]["shape"]
            result = compute_overhangs(shape, max_angle)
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

    @mcp.tool(annotations=READ_ONLY)
    def suggest_orientation(name: str) -> str:
        """Suggest optimal print orientation to minimize supports and maximize bed adhesion.

        Tests the 6 axis-aligned orientations (each side of the bounding box on the bed)
        and scores each by overhang area, bed contact, and height. Apply the winning
        rotation with transform_model: [{"rotate": <rotation>}, {"place_on_bed": true}].

        Args:
            name: Name of a previously created model
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        try:
            shape = models[name]["shape"]
            bb = shape.bounding_box()
            lo = (bb.min.X, bb.min.Y, bb.min.Z)
            hi = (bb.max.X, bb.max.Y, bb.max.Z)
            samples = face_samples(shape)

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
                stats = overhang_stats(samples, up, floor, 45.0)

                # Score: lower is better (minimize overhangs and height, maximize bed contact)
                score = stats["overhang_area"] - stats["bed_area"] * 2 + height * 0.5
                candidates.append(
                    {
                        "rotation": rotation,
                        "overhang_area": round(stats["overhang_area"], 1),
                        "bed_contact_area": round(stats["bed_area"], 1),
                        "height_mm": round(height, 1),
                        "score": round(score, 1),
                    }
                )

            candidates.sort(key=lambda c: c["score"])

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "best": candidates[0],
                    "top_candidates": candidates,
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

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
        if name not in models:
            return not_found(models, name)

        try:
            import numpy as np
            from mcp.server.mcpserver import Image

            view_list = as_list(views)
            unknown = [v for v in view_list if v.lower() not in VIEWS]
            if unknown or not view_list:
                return json.dumps(
                    {"success": False, "error": f"Unknown views: {unknown}. Supported: {list(VIEWS.keys())}"}
                )
            size_px = max(100, min(int(size_px), 2000))

            shape = models[name]["shape"]
            bb = models[name]["bbox"]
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

            panels = [render_view(v, tris, normals, *VIEWS[view.lower()], size_px) for view in view_list]
            png_path = model_path(output_dir, name, "png", suffix="_preview")
            write_png(png_path, np.concatenate(panels, axis=1))

            info = json.dumps(
                {
                    "success": True,
                    "name": name,
                    "views": view_list,
                    "png_path": png_path,
                    "size_mm": bb["size"],
                    "triangles": len(tris),
                },
                indent=2,
            )
            return [info, Image(path=png_path)]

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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import ExportSVG, section
            from build123d import Plane as B3dPlane

            shape = models[source_name]["shape"]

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
                return json.dumps(
                    {
                        "success": False,
                        "error": f"The {plane} plane at offset {offset} does not intersect '{source_name}'.",
                    }
                )

            # Store the section as a model entry
            entry = shape_to_model_entry(cut, code=f"section of {source_name} at {plane} offset={offset}")
            models[name] = entry

            # Export SVG (the exporter draws in XY, so lay the section flat first)
            svg_path = model_path(output_dir, name, "svg")
            exporter = ExportSVG(scale=2.0)
            exporter.add_layer("section", fill_color=(0.78, 0.78, 0.78))
            exporter.add_shape(section_plane.to_local_coords(cut), layer="section")
            exporter.write(svg_path)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "plane": plane,
                    "offset": offset,
                    "svg_path": svg_path,
                    "area_mm2": round(cut.area, 3),
                    "bbox": entry["bbox"],
                },
                indent=2,
            )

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
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import Compound, ExportSVG, LineType, Pos

            shape = models[name]["shape"]
            view_list = as_list(views)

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
                spec = VIEWS.get(view_name.lower())
                if spec is None:
                    return json.dumps(
                        {"success": False, "error": f"Unknown view: {view_name}. Supported: {list(VIEWS.keys())}"}
                    )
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

            svg_path = model_path(output_dir, name, "svg", suffix="_drawing")
            exporter = ExportSVG(scale=scale, margin=margin)
            exporter.add_layer("visible", line_weight=0.35)
            exporter.add_layer("hidden", line_weight=0.18, line_type=LineType.ISO_DASH, line_color=(0.47, 0.47, 0.47))
            exporter.add_shape(visible_all, layer="visible")
            if hidden_all:
                exporter.add_shape(hidden_all, layer="hidden")
            exporter.write(svg_path)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "views": view_list,
                    "page_size": page_size.upper(),
                    "scale": round(scale, 4),
                    "svg_path": svg_path,
                },
                indent=2,
            )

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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import Box, Pos

            shape = models[source_name]["shape"]
            assigns = as_list(assignments)

            bb = shape.bounding_box()
            size = max(bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z) * 2 + 100
            cx = (bb.max.X + bb.min.X) / 2
            cy = (bb.max.Y + bb.min.Y) / 2
            cz = (bb.max.Z + bb.min.Z) / 2

            # Slab of thickness d at each side of the bounding box (matches select_face naming)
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
                        return json.dumps(
                            {
                                "success": False,
                                "error": f"Unknown face direction: {face_dir}. "
                                "Use top, bottom, front, back, left, right, or rest.",
                            }
                        )
                    if remaining is None:
                        return json.dumps({"success": False, "error": '"rest" must be the last assignment.'})
                    part = remaining & cutter
                    remaining = remaining - cutter

                entry = (
                    shape_to_model_entry(part, code=f"{face_dir} color region of {source_name}")
                    if part is not None
                    else None
                )
                if entry is None or not entry["volume"]:
                    return json.dumps({"success": False, "error": f"Assignment '{face_dir}' selects no material."})

                part_name = f"{name}_filament{filament}"
                models[part_name] = entry
                stl_path = model_path(output_dir, name, "stl", suffix=f"_filament{filament}")
                export_shape(part, stl_path)
                outputs.append(
                    {
                        "faces": face_dir,
                        "color": color,
                        "filament": filament,
                        "model": part_name,
                        "volume": entry["volume"],
                        "stl_path": stl_path,
                    }
                )

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "outputs": outputs,
                    "note": "Import all STLs into Bambu Studio together (as one object with multiple parts) "
                    "and assign a filament per part.",
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)
