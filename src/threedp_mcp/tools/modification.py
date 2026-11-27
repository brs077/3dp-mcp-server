"""Modification tools — shell, split, text, threaded holes, fillets, chamfers."""

import json
import traceback

from threedp_mcp.constants import (
    ISO_THREAD_TABLE,
)
from threedp_mcp.helpers import (
    as_json,
    as_list,
    not_found,
    select_edges,
    select_face,
    shape_to_model_entry,
)


def register(mcp, models: dict, output_dir: str):
    """Register modification tools with the MCP server."""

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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import offset

            shape = models[source_name]["shape"]
            faces_to_open = as_list(open_faces)

            smallest = min(models[source_name]["bbox"]["size"])
            too_thick = {
                "success": False,
                "error": (
                    f"Cannot shell with {thickness}mm walls: the model's smallest dimension is {smallest}mm, "
                    "so no cavity would remain. Use a thinner wall."
                ),
            }
            if thickness <= 0:
                return json.dumps({"success": False, "error": "thickness must be greater than 0"})
            if thickness * 2 >= smallest:
                return json.dumps(too_thick)

            openings = [select_face(shape, fd) for fd in faces_to_open]
            try:
                if openings:
                    result = offset(shape, amount=-thickness, openings=openings)
                else:
                    # Without openings, offset() returns the shrunken solid itself; cut it out as a sealed cavity.
                    result = shape - offset(shape, amount=-thickness)
                result.bounding_box()
            except Exception as e:
                return json.dumps(
                    {
                        "success": False,
                        "error": (
                            f"Shelling failed ({e}). This usually means the wall is too thick for a narrow region, "
                            "or the shape has features the offset cannot follow. Try a thinner wall."
                        ),
                    }
                )

            entry = shape_to_model_entry(result, code=f"shell of {source_name}, thickness={thickness}")
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "thickness_mm": thickness,
                    "open_faces": faces_to_open,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        if keep not in ("above", "below", "both"):
            return json.dumps({"success": False, "error": f"Unknown keep: {keep}. Use above, below, or both."})

        try:
            from build123d import Box, Pos

            shape = models[source_name]["shape"]
            bb = shape.bounding_box()

            # Parse plane specification
            offset = 0.0
            if isinstance(plane, dict) or plane.strip().startswith("{"):
                plane_spec = as_json(plane)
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
                return json.dumps(
                    {
                        "success": False,
                        "error": (
                            f"The cut at {axis}={offset} misses the model, "
                            f"which spans {axis}={round(lo, 3)} to {round(hi, 3)}. "
                            f'Use plane {{"axis": "{axis}", "offset": <value in that range>}}.'
                        ),
                    }
                )

            results = {}
            if keep in ("above", "both"):
                above_shape = shape & above_box
                above_entry = shape_to_model_entry(above_shape, code=f"split {source_name} above {plane}")
                result_name = f"{name}_above" if keep == "both" else name
                models[result_name] = above_entry
                results[result_name] = {"bbox": above_entry["bbox"], "volume": above_entry["volume"]}

            if keep in ("below", "both"):
                below_shape = shape & below_box
                below_entry = shape_to_model_entry(below_shape, code=f"split {source_name} below {plane}")
                result_name = f"{name}_below" if keep == "both" else name
                models[result_name] = below_entry
                results[result_name] = {"bbox": below_entry["bbox"], "volume": below_entry["volume"]}

            return json.dumps(
                {
                    "success": True,
                    "source": source_name,
                    "plane": plane,
                    "keep": keep,
                    "results": results,
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool()
    def add_text(
        name: str,
        source_name: str,
        text: str,
        face: str = "top",
        font_size: float = 10.0,
        depth: float = 1.0,
        font: str = "Arial",
        emboss: bool = True,
    ) -> str:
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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import BuildPart, BuildSketch, extrude
            from build123d import Plane as B3dPlane
            from build123d import Text as B3dText

            shape = models[source_name]["shape"]
            target_face = select_face(shape, face)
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

            entry = shape_to_model_entry(
                result, code=f"{'emboss' if emboss else 'deboss'} '{text}' on {face} of {source_name}"
            )
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "text": text,
                    "face": face,
                    "emboss": emboss,
                    "depth_mm": depth,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool()
    def create_threaded_hole(
        name: str,
        source_name: str,
        position: str | list[float],
        thread_spec: str = "M3",
        depth: float = 10.0,
        insert: bool = False,
        direction: str = "-Z",
    ) -> str:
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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        spec = thread_spec.upper()
        if spec not in ISO_THREAD_TABLE:
            return json.dumps(
                {
                    "success": False,
                    "error": f"Unknown thread spec: {thread_spec}. Supported: {list(ISO_THREAD_TABLE.keys())}",
                }
            )

        try:
            from build123d import Cylinder, Pos, Rot

            pos = as_list(position)
            thread = ISO_THREAD_TABLE[spec]
            diameter = thread["insert_drill"] if insert else thread["tap_drill"]
            radius = diameter / 2.0

            # direction -> (unit vector, rotation taking the cylinder's Z axis onto it)
            directions = {
                "-Z": ((0, 0, -1), Rot(0, 0, 0)),
                "+Z": ((0, 0, 1), Rot(0, 0, 0)),
                "-X": ((-1, 0, 0), Rot(0, 90, 0)),
                "+X": ((1, 0, 0), Rot(0, 90, 0)),
                "-Y": ((0, -1, 0), Rot(90, 0, 0)),
                "+Y": ((0, 1, 0), Rot(90, 0, 0)),
            }
            key = direction.upper() if direction[:1] in "+-" else f"+{direction.upper()}"
            if key not in directions:
                return json.dumps(
                    {"success": False, "error": f"Unknown direction: {direction}. Use {list(directions.keys())}."}
                )
            vec, rot = directions[key]

            # Start slightly outside the surface so the opening is cut cleanly.
            overshoot = 0.1
            length = depth + overshoot
            mid = [p + v * (length / 2 - overshoot) for p, v in zip(pos, vec)]
            hole = Pos(*mid) * (rot * Cylinder(radius, length))
            shape = models[source_name]["shape"]
            result = shape - hole

            entry = shape_to_model_entry(result, code=f"{spec} {'insert' if insert else 'threaded'} hole at {pos}")
            models[name] = entry

            return json.dumps(
                {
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
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    def _round_edges(kind: str, name: str, source_name: str, size: float, edges: str) -> str:
        if source_name not in models:
            return not_found(models, source_name)
        try:
            from build123d import chamfer, fillet

            shape = models[source_name]["shape"]
            selected = select_edges(shape, edges)
            if not selected:
                return json.dumps({"success": False, "error": f"No edges match '{edges}'."})
            try:
                result = fillet(selected, size) if kind == "fillet" else chamfer(selected, size)
            except Exception as e:
                return json.dumps(
                    {
                        "success": False,
                        "error": (
                            f"{kind} of {size}mm failed on {len(selected)} edges ({e}). The size is probably too large "
                            "for the smallest adjoining face — try a smaller value or a narrower edge selection."
                        ),
                    }
                )

            entry = shape_to_model_entry(result, code=f"{kind} {size}mm on {edges} edges of {source_name}")
            models[name] = entry
            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "operation": kind,
                    "size_mm": size,
                    "edges": edges,
                    "edge_count": len(selected),
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )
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
