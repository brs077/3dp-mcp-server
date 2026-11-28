"""Mechanical parts tools — threads, fasteners, bearings, sprockets, flanges, pipes, OpenBuilds."""

import importlib
import inspect
import json
import math
import traceback

from threedp_mcp.helpers import as_list, store_and_export

# fastener_class -> (bd_warehouse class, preferred standard for metric sizes)
FASTENERS = {
    "socket_head_cap_screw": ("SocketHeadCapScrew", "iso4762"),
    "hex_head_screw": ("HexHeadScrew", "iso4014"),
    "button_head_screw": ("ButtonHeadScrew", "iso7380_1"),
    "counter_sunk_screw": ("CounterSunkScrew", "iso10642"),
    "pan_head_screw": ("PanHeadScrew", "iso1580"),
    "set_screw": ("SetScrew", "iso4026"),
    "low_profile_screw": ("LowProfileScrew", "OpenBuilds"),
    "hex_nut": ("HexNut", "iso4032"),
    "hex_nut_with_flange": ("HexNutWithFlange", "din1665"),
    "square_nut": ("SquareNut", "din557"),
    "domed_cap_nut": ("DomedCapNut", "din1587"),
    "plain_washer": ("PlainWasher", "iso7089"),
    "chamfered_washer": ("ChamferedWasher", "iso7090"),
    "heat_set_nut": ("HeatSetNut", "McMaster-Carr"),
}

BEARINGS = {
    "deep_groove_ball": "SingleRowDeepGrooveBallBearing",
    "capped_deep_groove_ball": "SingleRowCappedDeepGrooveBallBearing",
    "angular_contact_ball": "SingleRowAngularContactBallBearing",
    "cylindrical_roller": "SingleRowCylindricalRollerBearing",
    "tapered_roller": "SingleRowTaperedRollerBearing",
}

FLANGES = {
    "blind": "BlindFlange",
    "slip_on": "SlipOnFlange",
    "weld_neck": "WeldNeckFlange",
    "lapped": "LappedFlange",
    "socket_weld": "SocketWeldFlange",
}


def _fail(message: str) -> str:
    return json.dumps({"success": False, "error": message})


def _error(e: Exception) -> str:
    return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)


def _resolve_size(size: str, sizes: list[str]) -> str | None:
    """Match a requested size against the sizes a part is made in.

    Accepts an exact match, a size with a thread pitch where the part has none
    (washers: "M3-0.5" -> "M3"), or a size that needs a variant suffix
    (heat-set inserts: "M3-0.5" -> "M3-0.5-Standard").
    """
    if size in sizes:
        return size
    base = size.split("-")[0]
    if base in sizes:
        return base
    extended = [s for s in sizes if s.startswith(size + "-")]
    return extended[0] if extended else None


def register(mcp, models: dict, output_dir: str):
    """Register mechanical parts tools with MCP server."""

    @mcp.tool()
    def create_thread(
        name: str,
        thread_type: str = "iso",
        major_diameter: float = 10.0,
        pitch: float = 1.5,
        length: float = 20.0,
        external: bool = True,
        hand: str = "right",
        end_finishes: str | list[str] = '["fade", "square"]',
        size: str = "",
        manufacturing_compensation: float = 0.0,
        solid_body: bool = False,
    ) -> str:
        """Create a threaded part (bolt shaft, nut bore, bottle thread, lead screw, etc.).

        Generates actual 3D thread geometry using bd_warehouse — not just drill holes.
        By default the result is the thread ridge alone (a set of loose helix segments),
        meant to be fused onto your own part. Set solid_body=true to get a printable
        piece: a threaded rod for an external thread, or a threaded sleeve with a 3mm
        wall for an internal one. The response gives root_diameter_mm and
        apex_diameter_mm so a matching rod or bore can be modelled.

        Args:
            name: Name for the model
            thread_type: Thread profile — "iso" (metric 60°), "acme" (29°, imperial),
                "metric_trapezoidal" (30°, metric lead screws), "plastic_bottle" (ASTM D2911)
            major_diameter: Major diameter in mm (iso only, ignored for acme/metric_trap/bottle)
            pitch: Thread pitch in mm (iso only)
            length: Thread length in mm (not used for plastic_bottle)
            external: True = male/bolt thread, False = female/nut thread
            hand: "right" or "left" hand thread
            end_finishes: List of two finishes [start, end].
                Options: "raw", "square", "fade", "chamfer"
            size: Size string for acme ("3/8"), metric_trapezoidal ("10x2"),
                or plastic_bottle ("L38SP400")
            manufacturing_compensation: FDM printing compensation in mm
                (plastic_bottle only, try 0.2)
            solid_body: Add the rod (external) or sleeve (internal) the thread sits on
        """
        try:
            finishes = tuple(as_list(end_finishes))
            tt = thread_type.lower().replace(" ", "_")

            if tt == "iso":
                from bd_warehouse.thread import IsoThread

                result = IsoThread(
                    major_diameter=major_diameter,
                    pitch=pitch,
                    length=length,
                    external=external,
                    hand=hand,
                    end_finishes=finishes,
                    simple=False,
                )
            elif tt == "acme":
                from bd_warehouse.thread import AcmeThread

                if not size:
                    return _fail("acme thread requires 'size' (e.g. '3/8', '1/2')")
                result = AcmeThread(size=size, length=length, external=external, hand=hand, end_finishes=finishes)
            elif tt in ("metric_trapezoidal", "metric_trap", "trapezoidal"):
                from bd_warehouse.thread import MetricTrapezoidalThread

                tt = "metric_trapezoidal"
                if not size:
                    return _fail("metric_trapezoidal requires 'size' (e.g. '10x2')")
                result = MetricTrapezoidalThread(
                    size=size, length=length, external=external, hand=hand, end_finishes=finishes
                )
            elif tt in ("plastic_bottle", "bottle"):
                from bd_warehouse.thread import PlasticBottleThread

                tt = "plastic_bottle"
                if not size:
                    return _fail("plastic_bottle requires 'size' (e.g. 'L38SP400')")
                result = PlasticBottleThread(
                    size=size, external=external, hand=hand, manufacturing_compensation=manufacturing_compensation
                )
            else:
                return _fail(f"Unknown thread_type: {thread_type}. Use: iso, acme, metric_trapezoidal, plastic_bottle")

            root_r, apex_r = result.root_radius, result.apex_radius
            if solid_body:
                from build123d import Cylinder, Pos

                tbb = result.bounding_box()
                z0, z1 = min(tbb.min.Z, 0.0), tbb.max.Z
                place = Pos(0, 0, (z0 + z1) / 2)
                if external:
                    body = place * Cylinder(root_r, z1 - z0)
                else:
                    # The bore overlaps the thread root slightly: surfaces that coincide exactly do not fuse.
                    body = place * (Cylinder(root_r + 3.0, z1 - z0) - Cylinder(root_r + 0.05, z1 - z0))
                fused = body.fuse(*result.solids())
                if len(fused.solids()) != 1 or fused.volume <= body.volume:
                    return _fail(
                        "Could not fuse the thread with its body. Use solid_body=false and build the body yourself."
                    )
                result = fused

            ext_str = "external" if external else "internal"
            entry, stl_path, step_path = store_and_export(models, output_dir, name, result, f"{tt} thread {ext_str}")

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "thread_type": tt,
                    "external": external,
                    "hand": hand,
                    "solid_body": solid_body,
                    "root_diameter_mm": round(root_r * 2, 3),
                    "apex_diameter_mm": round(apex_r * 2, 3),
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_fastener(
        name: str,
        fastener_class: str = "socket_head_cap_screw",
        size: str = "M3-0.5",
        length: float = 10.0,
        fastener_type: str = "",
        simple: bool = True,
        hand: str = "right",
    ) -> str:
        """Create a parametric screw, nut, washer, or heat-set insert with real geometry.

        If the size or standard is not made for that fastener class, the error lists
        the ones that are.

        Args:
            name: Name for the model
            fastener_class: One of:
                Screws: "socket_head_cap_screw", "hex_head_screw", "button_head_screw",
                    "counter_sunk_screw", "pan_head_screw", "set_screw", "low_profile_screw"
                Nuts: "hex_nut", "hex_nut_with_flange", "square_nut", "domed_cap_nut"
                Washers: "plain_washer", "chamfered_washer"
                Inserts: "heat_set_nut"
            size: Thread size as diameter-pitch, e.g. "M3-0.5", "M5-0.8", "M8-1.25".
                Washers ignore the pitch. Heat-set inserts pick the first variant of that
                thread unless you give one in full (e.g. "M3-0.5-Standard").
                Flanged, square and domed nuts start at M4 or M5.
            length: Screw length in mm (screws only, ignored for nuts/washers)
            fastener_type: Standard to follow. Leave empty for the usual metric one:
                iso4762 (socket), iso4014 (hex), iso7380_1 (button), iso10642 (countersunk),
                iso1580 (pan), iso4026 (set), iso4032 (hex nut), din1665 (flanged nut),
                din557 (square nut), din1587 (domed nut), iso7089 / iso7090 (washers),
                McMaster-Carr (inserts)
            simple: If true, omit thread detail for faster generation (default true)
            hand: "right" or "left" hand thread
        """
        try:
            fc = fastener_class.lower().replace(" ", "_")
            if fc not in FASTENERS:
                return _fail(f"Unknown fastener_class: {fastener_class}. Options: {list(FASTENERS.keys())}")

            cls_name, default_type = FASTENERS[fc]
            cls = getattr(importlib.import_module("bd_warehouse.fastener"), cls_name)

            types = sorted(cls.types())
            ft = fastener_type or (default_type if default_type in types else types[0])
            if ft not in types:
                return _fail(f"fastener_type '{ft}' is not available for {fc}. Options: {types}")

            sizes = cls.sizes(ft)
            resolved = _resolve_size(size, sizes)
            if resolved is None:
                return _fail(f"Size '{size}' is not made as a {fc} ({ft}). Available sizes: {sizes}")

            accepted = inspect.signature(cls.__init__).parameters
            kwargs = {"size": resolved, "fastener_type": ft}
            for key, value in (("length", length), ("hand", hand), ("simple", simple)):
                if key in accepted:
                    kwargs[key] = value
            result = cls(**kwargs)

            entry, stl_path, step_path = store_and_export(models, output_dir, name, result, f"{fc} {resolved}")

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "fastener_class": fc,
                    "size": resolved,
                    "fastener_type": ft,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_bearing(
        name: str,
        bearing_class: str = "deep_groove_ball",
        size: str = "M8-22-7",
        bearing_type: str = "SKT",
    ) -> str:
        """Create a parametric bearing model, for designing housings and checking fits.

        If the size is not made in that bearing class, the error lists the ones that are.

        Args:
            name: Name for the model
            bearing_class: Bearing type — "deep_groove_ball", "capped_deep_groove_ball",
                "angular_contact_ball", "cylindrical_roller", "tapered_roller"
            size: Bearing size as bore-OD-width in mm, e.g. "M8-22-7" (a 608 bearing).
                Roller and angular-contact bearings start at larger bores (M10 to M15).
            bearing_type: Manufacturer spec (default "SKT")
        """
        try:
            bc = bearing_class.lower().replace(" ", "_")
            if bc not in BEARINGS:
                return _fail(f"Unknown bearing_class: {bearing_class}. Options: {list(BEARINGS.keys())}")

            cls = getattr(importlib.import_module("bd_warehouse.bearing"), BEARINGS[bc])
            types = sorted(cls.types())
            if bearing_type not in types:
                return _fail(f"bearing_type '{bearing_type}' is not available for {bc}. Options: {types}")
            sizes = cls.sizes(bearing_type)
            if size not in sizes:
                return _fail(f"Size '{size}' is not made as a {bc} bearing ({bearing_type}). Available sizes: {sizes}")

            result = cls(size=size, bearing_type=bearing_type)

            entry, stl_path, step_path = store_and_export(models, output_dir, name, result, f"{bc} bearing {size}")

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "bearing_class": bc,
                    "size": size,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_sprocket(
        name: str,
        num_teeth: int = 18,
        chain_pitch: float = 12.7,
        roller_diameter: float = 7.9375,
        thickness: float = 2.1336,
        bore_diameter: float = 0.0,
        num_mount_bolts: int = 0,
        mount_bolt_diameter: float = 0.0,
        bolt_circle_diameter: float = 0.0,
        clearance: float = 0.0,
    ) -> str:
        """Create a parametric chain sprocket.

        Default values are for ANSI #40 (1/2" pitch, 0.3125" roller) chain.

        Args:
            name: Name for the model
            num_teeth: Number of teeth (default 18)
            chain_pitch: Chain pitch in mm (default 12.7 = 1/2 inch ANSI #40)
            roller_diameter: Chain roller diameter in mm (default 7.9375 = 5/16 inch)
            thickness: Sprocket plate thickness in mm (default 2.1336)
            bore_diameter: Center bore diameter in mm, 0 for solid (default 0)
            num_mount_bolts: Number of mounting bolt holes (default 0)
            mount_bolt_diameter: Mounting bolt hole diameter in mm (default 0)
            bolt_circle_diameter: Bolt circle diameter in mm (default 0)
            clearance: Additional clearance between chain and sprocket in mm (default 0)
        """
        try:
            from bd_warehouse.sprocket import Sprocket

            if num_teeth < 3:
                return _fail("num_teeth must be at least 3")

            result = Sprocket(
                num_teeth=num_teeth,
                chain_pitch=chain_pitch,
                roller_diameter=roller_diameter,
                thickness=thickness,
                bore_diameter=bore_diameter,
                num_mount_bolts=num_mount_bolts,
                mount_bolt_diameter=mount_bolt_diameter,
                bolt_circle_diameter=bolt_circle_diameter,
                clearance=clearance,
            )

            entry, stl_path, step_path = store_and_export(
                models, output_dir, name, result, f"sprocket {num_teeth}T pitch={chain_pitch}"
            )
            pitch_diameter = chain_pitch / math.sin(math.pi / num_teeth)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "num_teeth": num_teeth,
                    "chain_pitch_mm": chain_pitch,
                    "pitch_diameter_mm": round(pitch_diameter, 2),
                    "bore_diameter_mm": bore_diameter,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_flange(
        name: str,
        flange_class: str = "blind",
        nps: str = "2",
        flange_class_rating: int = 150,
        face_type: str = "Raised",
    ) -> str:
        """Create a parametric pipe flange (ASME B16.5).

        Args:
            name: Name for the model
            flange_class: "blind", "slip_on", "weld_neck", "lapped", "socket_weld"
            nps: Nominal pipe size — "1/2", "3/4", "1", "1 1/4", "1 1/2", "2",
                "2 1/2", "3", "4", "5", "6", "8", "10", "12", "14", "16",
                "18", "20", "22", "24"
            flange_class_rating: Pressure class — 150, 300, 400, 600, 900, 1500, or 2500
            face_type: "Flat", "Raised", "Ring", "Tongue", "Groove", "Male", "Female".
                Lapped flanges have no face type; it is ignored for them.
        """
        try:
            fc = flange_class.lower().replace(" ", "_")
            if fc not in FLANGES:
                return _fail(f"Unknown flange_class: {flange_class}. Options: {list(FLANGES.keys())}")

            cls = getattr(importlib.import_module("bd_warehouse.flange"), FLANGES[fc])
            kwargs = {"nps": nps, "flange_class": flange_class_rating}
            has_face = "face_type" in inspect.signature(cls.__init__).parameters
            if has_face:
                kwargs["face_type"] = face_type
            result = cls(**kwargs)

            code = f"{fc} flange NPS {nps} class {flange_class_rating}"
            entry, stl_path, step_path = store_and_export(models, output_dir, name, result, code)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "flange_class": fc,
                    "nps": nps,
                    "class_rating": flange_class_rating,
                    "face_type": face_type if has_face else None,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_pipe(
        name: str,
        outer_diameter: float = 25.0,
        wall_thickness: float = 2.0,
        length: float = 100.0,
    ) -> str:
        """Create a pipe/tube section, centred on the origin with its axis along Z.

        Args:
            name: Name for the model
            outer_diameter: Outer diameter in mm (default 25)
            wall_thickness: Wall thickness in mm (default 2)
            length: Pipe length in mm (default 100)
        """
        try:
            from build123d import Cylinder

            inner_d = outer_diameter - 2 * wall_thickness
            if wall_thickness <= 0 or length <= 0:
                return _fail("wall_thickness and length must be greater than 0")
            if inner_d <= 0:
                return _fail(f"Wall thickness {wall_thickness}mm is too large for OD {outer_diameter}mm")

            result = Cylinder(outer_diameter / 2, length) - Cylinder(inner_d / 2, length)

            code = f"pipe OD={outer_diameter} wall={wall_thickness} L={length}"
            entry, stl_path, step_path = store_and_export(models, output_dir, name, result, code)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "outer_diameter_mm": outer_diameter,
                    "inner_diameter_mm": round(inner_d, 2),
                    "wall_thickness_mm": wall_thickness,
                    "length_mm": length,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)

    @mcp.tool()
    def create_openbuilds_part(
        name: str,
        part_type: str = "v_slot_rail",
        length: float = 200.0,
        rail_size: str = "20x20",
    ) -> str:
        """Create OpenBuilds CNC/linear motion parts for 3D printing jigs and fixtures.

        Args:
            name: Name for the model
            part_type: Part to create:
                "v_slot_rail" — V-Slot aluminum extrusion profile
                "c_beam_rail" — C-Beam linear rail profile
                "lead_screw" — Metric 8mm lead screw with trapezoidal thread
            length: Part length in mm (default 200)
            rail_size: V-Slot size — "20x20", "20x40", "20x60", "20x80", "40x40"
                (v_slot_rail only)
        """
        try:
            pt = part_type.lower().replace(" ", "_")

            if pt == "v_slot_rail":
                from bd_warehouse.open_builds import VSlotLinearRail

                result = VSlotLinearRail(rail_size=rail_size, length=length)
            elif pt in ("c_beam_rail", "c_beam"):
                from bd_warehouse.open_builds import CBeamLinearRail

                pt = "c_beam_rail"
                result = CBeamLinearRail(length=length)
            elif pt in ("lead_screw", "metric_lead_screw"):
                from bd_warehouse.open_builds import MetricLeadScrew

                pt = "lead_screw"
                result = MetricLeadScrew(length=length)
            else:
                return _fail(f"Unknown part_type: {part_type}. Options: v_slot_rail, c_beam_rail, lead_screw")

            entry, stl_path, step_path = store_and_export(
                models, output_dir, name, result, f"openbuilds {pt} L={length}"
            )

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "part_type": pt,
                    "length_mm": length,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return _error(e)
