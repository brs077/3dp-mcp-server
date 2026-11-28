"""Transform tools — transform, combine, import."""

import json
import os
import traceback

from threedp_mcp.helpers import (
    as_json,
    import_shape,
    shape_to_model_entry,
)


def register(mcp, models: dict, output_dir: str):
    """Register transform tools with the MCP server."""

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
        if source_name not in models:
            return json.dumps(
                {"success": False, "error": f"Model '{source_name}' not found. Available: {list(models.keys())}"}
            )

        try:
            from build123d import Plane as B3dPlane
            from build123d import Pos, Rot, mirror

            shape = models[source_name]["shape"]
            ops = as_json(operations)
            if isinstance(ops, dict):
                ops = [ops]
            if not isinstance(ops, list) or not ops or not all(isinstance(op, dict) for op in ops):
                return json.dumps(
                    {
                        "success": False,
                        "error": "operations must be a dict or list of dicts, "
                        'e.g. [{"rotate": [0, 0, 90]}, {"place_on_bed": true}]',
                    }
                )

            supported = {"scale", "rotate", "mirror", "translate", "place_on_bed"}
            for op in ops:
                unknown = set(op) - supported
                if unknown or not op:
                    return json.dumps(
                        {
                            "success": False,
                            "error": (
                                f"Unsupported operation keys: {sorted(unknown)}. Each operation is a dict keyed by "
                                'the operation name, e.g. {"scale": 2.0} or {"rotate": [0, 0, 45]}. '
                                f"Supported: {sorted(supported)}"
                            ),
                        }
                    )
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
                        return json.dumps(
                            {"success": False, "error": f"Unknown mirror plane: {op['mirror']}. Use XY, XZ, or YZ."}
                        )
                    shape = mirror(shape, about=mirror_plane)
                if "translate" in op:
                    tx, ty, tz = op["translate"]
                    shape = Pos(tx, ty, tz) * shape
                if op.get("place_on_bed"):
                    tbb = shape.bounding_box()
                    shape = Pos(-(tbb.min.X + tbb.max.X) / 2, -(tbb.min.Y + tbb.max.Y) / 2, -tbb.min.Z) * shape

            entry = shape_to_model_entry(shape, code=f"transform of {source_name}: {json.dumps(ops)}")
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "source": source_name,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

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
            if m not in models:
                return json.dumps(
                    {"success": False, "error": f"Model '{m}' not found. Available: {list(models.keys())}"}
                )

        try:
            a = models[model_a]["shape"]
            b = models[model_b]["shape"]

            op = operation.lower()
            if op == "union":
                result = a + b
            elif op == "subtract":
                result = a - b
            elif op == "intersect":
                result = a & b
            else:
                return json.dumps(
                    {"success": False, "error": f"Unknown operation: {operation}. Use union, subtract, or intersect."}
                )

            entry = shape_to_model_entry(result, code=f"{model_a} {op} {model_b}")
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "operation": op,
                    "model_a": model_a,
                    "model_b": model_b,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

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
            shape = import_shape(file_path)

            entry = shape_to_model_entry(shape, code=f"imported from {file_path}")
            models[name] = entry

            return json.dumps(
                {
                    "success": True,
                    "name": name,
                    "file": file_path,
                    "bbox": entry["bbox"],
                    "volume": entry["volume"],
                },
                indent=2,
            )

        except Exception as e:
            return json.dumps({"success": False, "error": str(e), "traceback": traceback.format_exc()}, indent=2)
