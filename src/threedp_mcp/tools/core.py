"""Core tools — create, export, measure, analyze, printer profile, list, get code, delete."""

import json
import os
import traceback

from mcp.types import ToolAnnotations

from threedp_mcp.constants import (
    ACTIVE_PRINTER,
    PRINTER_PROFILES,
    READ_ONLY,
)
from threedp_mcp.helpers import (
    as_list,
    code_error,
    export_shape,
    min_wall_thickness,
    model_path,
    not_found,
    run_build123d_code,
)


def register(mcp, models: dict, output_dir: str):
    """Register core tools with the MCP server."""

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
                result = run_build123d_code(code)
            except Exception as e:
                return json.dumps(code_error(e, code, line_offset), indent=2)
            models[name] = result

            stl_path = model_path(output_dir, name, "stl")
            step_path = model_path(output_dir, name, "step")
            export_shape(result["shape"], stl_path)
            export_shape(result["shape"], step_path)

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "bbox": result["bbox"],
                    "volume": result["volume"],
                    "outputs": {"stl": stl_path, "step": step_path},
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps(
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                indent=2,
            )

    @mcp.tool()
    def export_model(name: str, format: str = "stl") -> str:
        """Export a model to STL, STEP, or 3MF format.

        Args:
            name: Name of a previously created model
            format: Export format - "stl", "step", or "3mf"
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        fmt = format.lower().strip(".")
        if fmt not in ("stl", "step", "3mf"):
            return json.dumps({"success": False, "error": f"Unsupported format: {fmt}"})

        try:
            out_path = model_path(output_dir, name, fmt)
            export_shape(models[name]["shape"], out_path)
            return json.dumps({"success": True, "path": out_path})

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()})

    @mcp.tool(annotations=READ_ONLY)
    def measure_model(name: str) -> str:
        """Measure a model's geometry: bounding box, volume, surface area, and face/edge counts.

        Args:
            name: Name of a previously created model
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        shape = models[name]["shape"]
        bb = models[name]["bbox"]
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

    @mcp.tool(annotations=READ_ONLY)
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
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        shape = models[name]["shape"]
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
                warnings.append(
                    f"Model is {len(solids)} separate solids. Fine for a plate of parts; "
                    "if it should be one part, something is not connected."
                )
        except Exception:
            pass

        bb = models[name]["bbox"]
        dims = bb["size"]
        checks["dimensions_mm"] = dims
        if any(d < 1.0 for d in dims):
            issues.append(f"Very small dimension ({min(dims):.1f}mm)")

        vol_xyz = ACTIVE_PRINTER["build_volume"]
        printer_label = f"{ACTIVE_PRINTER['label']} ({vol_xyz[0]}x{vol_xyz[1]}x{vol_xyz[2]}mm)"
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
            wall = min_wall_thickness(shape)
            checks["min_wall_mm"] = wall["min_wall_mm"]
            checks["min_wall_at"] = wall["at"]
            checks["wall_check_complete"] = wall["sampled_all_faces"]
            if wall["min_wall_mm"] is not None and wall["min_wall_mm"] < min_wall_mm:
                issues.append(f"Thin wall: {wall['min_wall_mm']}mm near {wall['at']} (minimum {min_wall_mm}mm)")
        except Exception as e:
            checks["min_wall_mm"] = None
            checks["wall_check_error"] = str(e)

        return json.dumps(
            {
                "verdict": "PRINTABLE" if not issues else "REVIEW NEEDED",
                "issues": issues,
                "warnings": warnings,
                "checks": checks,
                "printer": printer_label,
            },
            indent=2,
        )

    @mcp.tool()
    def set_printer(profile: str = "", build_volume: str | list[float] = "") -> str:
        """Show or change the printer profile used by analyze_printability.

        Call with no arguments to see the active profile and the available presets.
        The default comes from the THREEDP_PRINTER environment variable (bambu_x1c if unset).

        Args:
            profile: Preset name, e.g. "bambu_x1c", "bambu_a1_mini", "prusa_mk4", "ender3"
            build_volume: [x, y, z] in mm for a custom printer; overrides the preset's volume
        """
        try:
            new_printer = dict(ACTIVE_PRINTER)
            if profile:
                key = profile.lower()
                if key not in PRINTER_PROFILES:
                    return json.dumps(
                        {
                            "success": False,
                            "error": f"Unknown profile: {profile}. Available: {list(PRINTER_PROFILES.keys())}",
                        }
                    )
                new_printer = dict(PRINTER_PROFILES[key])
            if build_volume:
                vol = as_list(build_volume)
                if len(vol) != 3 or any(v <= 0 for v in vol):
                    return json.dumps(
                        {"success": False, "error": "build_volume must be three positive numbers [x, y, z]"}
                    )
                label = new_printer["label"] if profile else "Custom printer"
                new_printer = {"label": label, "build_volume": list(vol)}
            ACTIVE_PRINTER.clear()
            ACTIVE_PRINTER.update(new_printer)
            return json.dumps(
                {"success": True, "active": ACTIVE_PRINTER, "available_profiles": PRINTER_PROFILES}, indent=2
            )
        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)

    @mcp.tool(annotations=READ_ONLY)
    def list_models() -> str:
        """List all models currently loaded in this session."""
        if not models:
            return json.dumps({"models": [], "message": "No models yet. Use create_model to make one."})

        return json.dumps(
            {"models": [{"name": n, "bbox": d["bbox"], "volume": d["volume"]} for n, d in models.items()]}, indent=2
        )

    @mcp.tool(annotations=READ_ONLY)
    def get_model_code(name: str) -> str:
        """Retrieve the build123d code used to create a model.

        Args:
            name: Name of a previously created model
        """
        if name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{name}' not found. Available: {list(models.keys())}"}
            )

        return json.dumps({"name": name, "code": models[name]["code"]})

    @mcp.tool(annotations=ToolAnnotations(destructive_hint=True, open_world_hint=False))
    def delete_model(name: str, delete_files: bool = False) -> str:
        """Remove a model from the session to free memory.

        Args:
            name: Name of the model to remove
            delete_files: Also delete the model's exported files under outputs/<name>/ (default false)
        """
        if name not in models:
            return not_found(models, name)

        del models[name]
        files_deleted = False
        if delete_files:
            import shutil

            model_dir = os.path.join(output_dir, name)
            if os.path.isdir(model_dir) and os.path.dirname(os.path.abspath(model_dir)) == os.path.abspath(output_dir):
                shutil.rmtree(model_dir)
                files_deleted = True
        return json.dumps(
            {"success": True, "deleted": name, "files_deleted": files_deleted, "remaining": list(models.keys())}
        )
