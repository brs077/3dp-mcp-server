"""Parametric components — enclosure, gear, snap-fit, hinge, dovetail, label."""

import json
import math
import traceback

from threedp_mcp.constants import (
    ISO_THREAD_TABLE,
)
from threedp_mcp.helpers import (
    as_json,
    as_list,
    export_shape,
    model_path,
    shape_to_model_entry,
)


def register(mcp, models: dict, output_dir: str):
    """Register components tools with the MCP server."""

    @mcp.tool()
    def create_enclosure(
        name: str,
        inner_width: float,
        inner_depth: float,
        inner_height: float,
        wall: float = 2.0,
        lid_type: str = "snap",
        features: str | list[str] = "[]",
    ) -> str:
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

            if inner_width <= 0 or inner_depth <= 0 or inner_height <= 0 or wall <= 0:
                return json.dumps({"success": False, "error": "Dimensions must be positive"})

            feat_list = as_list(features)
            if lid_type not in ("snap", "screw"):
                return json.dumps({"success": False, "error": f"Unknown lid_type: {lid_type}. Use snap or screw."})
            known = {"vent_slots", "screw_posts", "cable_hole"}
            if set(feat_list) - known:
                return json.dumps(
                    {
                        "success": False,
                        "error": f"Unknown features: {sorted(set(feat_list) - known)}. Supported: {sorted(known)}",
                    }
                )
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
                hole_r = ISO_THREAD_TABLE["M2.5"]["tap_drill"] / 2  # the screw cuts its own thread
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
                    slot = Pos(sx, od / 2 - wall / 2, wall + inner_height * 0.3 + slot_h / 2) * Box(
                        slot_w, wall + 2, slot_h
                    )
                    body = body - slot

            if "cable_hole" in feat_list:
                cable_r = 3.0
                cable_hole = Pos(0, -od / 2 + wall / 2, wall + inner_height / 2) * (
                    Rot(90, 0, 0) * Cylinder(cable_r, wall + 2)
                )
                body = body - cable_hole

            # Lid
            lid_clearance = 0.2
            lid = Pos(0, 0, wall / 2) * Box(ow, od, wall)
            if lid_type == "snap":
                ridge_h = lip_h - lid_clearance
                ridge_outer = Pos(0, 0, wall + ridge_h / 2) * Box(
                    ow - 2 * lip_w - lid_clearance, od - 2 * lip_w - lid_clearance, ridge_h
                )
                ridge_inner = Pos(0, 0, wall + ridge_h / 2) * Box(
                    ow - 2 * lip_w - lid_clearance - 2 * lip_w, od - 2 * lip_w - lid_clearance - 2 * lip_w, ridge_h
                )
                lid = lid + (ridge_outer - ridge_inner)
            elif lid_type == "screw":
                hole_r = ISO_THREAD_TABLE["M2.5"]["clearance_drill"] / 2
                for sx, sy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
                    px = sx * (inner_width / 2 - 3.0 - 1)
                    py = sy * (inner_depth / 2 - 3.0 - 1)
                    screw_hole = Pos(px, py, wall / 2) * Cylinder(hole_r, wall + 2)
                    lid = lid - screw_hole

            body_entry = shape_to_model_entry(body, code=f"enclosure body {inner_width}x{inner_depth}x{inner_height}")
            lid_entry = shape_to_model_entry(lid, code=f"enclosure lid for {name}")
            models[f"{name}_body"] = body_entry
            models[f"{name}_lid"] = lid_entry

            return json.dumps(
                {
                    "success": True,
                    "body": {"name": f"{name}_body", "bbox": body_entry["bbox"], "volume": body_entry["volume"]},
                    "lid": {"name": f"{name}_lid", "bbox": lid_entry["bbox"], "volume": lid_entry["volume"]},
                    "inner_dimensions": [inner_width, inner_depth, inner_height],
                    "outer_dimensions": [ow, od, oh],
                    "wall_thickness": wall,
                    "lid_type": lid_type,
                    "features": feat_list,
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool()
    def create_gear(
        name: str,
        module: float = 1.0,
        teeth: int = 20,
        pressure_angle: float = 20.0,
        thickness: float = 5.0,
        bore: float = 0.0,
    ) -> str:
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
            if teeth <= 0:
                return json.dumps({"success": False, "error": "teeth must be greater than zero"})
            if module <= 0 or thickness <= 0:
                return json.dumps({"success": False, "error": "module and thickness must be greater than zero"})

            try:
                from bd_warehouse.gear import SpurGear
            except ImportError:
                return json.dumps(
                    {"success": False, "error": "create_gear needs the bd_warehouse package: pip install bd_warehouse"}
                )

            result = SpurGear(module=module, tooth_count=teeth, thickness=thickness, pressure_angle=pressure_angle)

            # Bore hole
            if bore > 0:
                from build123d import Cylinder, Pos

                gbb = result.bounding_box()
                bore_hole = Pos(0, 0, (gbb.min.Z + gbb.max.Z) / 2) * Cylinder(bore / 2, thickness + 2)
                result = result - bore_hole

            entry = shape_to_model_entry(result, code=f"spur gear m={module} z={teeth} pa={pressure_angle}")
            models[name] = entry

            return json.dumps(
                {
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
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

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

            p = as_json(params) or {}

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

            entry = shape_to_model_entry(result, code=f"snap_fit {snap_type}")
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "type": snap_type,
                    "params": p,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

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

            p = as_json(params) or {}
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
            plate_edge = barrel_r + clearance  # each plate stays clear of the other leaf's knuckles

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

            entry_a = shape_to_model_entry(leaf_a, code="hinge leaf A")
            entry_b = shape_to_model_entry(leaf_b, code="hinge leaf B")
            entry_pin = shape_to_model_entry(pin, code="hinge pin")
            models[f"{name}_leaf_a"] = entry_a
            models[f"{name}_leaf_b"] = entry_b
            models[f"{name}_pin"] = entry_pin

            return json.dumps(
                {
                    "success": True,
                    "leaf_a": {"name": f"{name}_leaf_a", "bbox": entry_a["bbox"], "volume": entry_a["volume"]},
                    "leaf_b": {"name": f"{name}_leaf_b", "bbox": entry_b["bbox"], "volume": entry_b["volume"]},
                    "pin": {"name": f"{name}_pin", "bbox": entry_pin["bbox"], "volume": entry_pin["volume"]},
                    "params": {
                        "width": width,
                        "leaf_length": leaf_len,
                        "pin_diameter": pin_d,
                        "barrel_count": barrel_count,
                        "clearance": clearance,
                    },
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool()
    def create_dovetail(
        name: str,
        dovetail_type: str = "male",
        width: float = 20.0,
        height: float = 10.0,
        depth: float = 15.0,
        angle: float = 10.0,
        clearance: float = 0.2,
    ) -> str:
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
            from build123d import Box, BuildLine, BuildPart, BuildSketch, Line, Pos, extrude, make_face
            from build123d import Plane as B3dPlane

            if dovetail_type not in ("male", "female"):
                return json.dumps(
                    {"success": False, "error": f"Unknown dovetail_type: {dovetail_type}. Use male or female."}
                )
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

            entry = shape_to_model_entry(result, code=f"dovetail {dovetail_type} {width}x{height}x{depth}")
            models[name] = entry

            return json.dumps(
                {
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
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool()
    def generate_label(
        name: str, text: str, size: str | list[float] = "[60, 20, 2]", font_size: float = 8.0, qr_data: str = ""
    ) -> str:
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
            from build123d import Box, BuildPart, BuildSketch, Pos, extrude
            from build123d import Plane as B3dPlane
            from build123d import Text as B3dText

            if not text or not text.strip():
                return json.dumps({"success": False, "error": "text must not be empty"})

            dims = as_list(size)
            if len(dims) != 3 or any(d <= 0 for d in dims):
                return json.dumps(
                    {"success": False, "error": "size must be three positive numbers [width, height, thickness]"}
                )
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
                    return json.dumps(
                        {"success": False, "error": "QR codes need the qrcode package: pip install qrcode"}
                    )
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
                        qr_boxes.append(
                            Pos(mx, my, t + text_depth / 2) * Box(run * module_size, module_size, text_depth)
                        )

            # Embossed text, centred in the space left of the QR code and shrunk to fit if needed
            margin = 2.0
            qr_width = qr_area + margin if qr_boxes else 0.0
            text_x = -qr_width / 2
            avail_w = w - 2 * margin - qr_width
            avail_h = h - 2 * margin
            if avail_w <= 0 or avail_h <= 0:
                return json.dumps(
                    {"success": False, "error": f"A {w}x{h}mm label is too small for text with {margin}mm margins."}
                )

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
                warnings.append(
                    f"Text did not fit at {font_size}mm; font size reduced to {used_font_size}mm. "
                    "Use a larger `size` to keep the requested font size."
                )
                if used_font_size < 3:
                    warnings.append("Text under 3mm tall prints poorly with a 0.4mm nozzle.")
            result = plate + Pos(text_x, 0, 0) * text_solid
            if qr_boxes:
                result = result.fuse(*qr_boxes)

            entry = shape_to_model_entry(result, code=f"label '{text}'")
            models[name] = entry

            # Export
            stl_path = model_path(output_dir, name, "stl")
            export_shape(result, stl_path)

            return json.dumps(
                {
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
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)
