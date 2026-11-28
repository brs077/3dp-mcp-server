"""Tests for threedp_mcp.tools.modification."""

import json
from unittest.mock import MagicMock, patch

from threedp_mcp.tools.modification import register


def make_mcp_and_tools(models, output_dir="outputs"):
    """Wire up a fake MCP and register modification tools, returning tool callables by name."""
    tools = {}

    class FakeMcp:
        def tool(self, **kwargs):
            def decorator(fn):
                tools[fn.__name__] = fn
                return fn

            return decorator

    mcp = FakeMcp()
    register(mcp, models, output_dir)
    return tools


class TestShellModel:
    def test_source_not_found(self):
        tools = make_mcp_and_tools({})
        result = json.loads(tools["shell_model"](name="out", source_name="missing"))
        assert result["success"] is False
        assert "missing" in result["error"]

    def test_shells_a_real_box(self):
        from build123d import Box

        from threedp_mcp.helpers import shape_to_model_entry

        models = {"box": shape_to_model_entry(Box(40, 30, 20))}
        tools = make_mcp_and_tools(models)
        result = json.loads(tools["shell_model"](name="out", source_name="box", thickness=2.0))

        assert result["success"] is True
        assert result["name"] == "out"
        assert result["thickness_mm"] == 2.0
        assert result["volume"] == 40 * 30 * 20 - 36 * 26 * 16


class TestSplitModel:
    def test_source_not_found(self):
        tools = make_mcp_and_tools({})
        result = json.loads(tools["split_model"](name="out", source_name="missing"))
        assert result["success"] is False
        assert "missing" in result["error"]

    def test_invalid_plane(self, mock_models):
        tools = make_mcp_and_tools(mock_models)
        result = json.loads(tools["split_model"](name="out", source_name="test_box", plane="DIAGONAL"))
        assert result["success"] is False
        assert "Unknown plane" in result["error"]

    def test_valid_plane_both(self):
        from build123d import Box

        from threedp_mcp.helpers import shape_to_model_entry

        models = {"box": shape_to_model_entry(Box(40, 30, 20))}
        tools = make_mcp_and_tools(models)
        result = json.loads(tools["split_model"](name="half", source_name="box", plane="XY", keep="both"))

        assert result["success"] is True
        assert result["results"]["half_above"]["volume"] == 12000
        assert result["results"]["half_below"]["volume"] == 12000


class TestCreateThreadedHole:
    def test_source_not_found(self):
        tools = make_mcp_and_tools({})
        result = json.loads(tools["create_threaded_hole"](name="out", source_name="missing", position="[0,0,0]"))
        assert result["success"] is False
        assert "missing" in result["error"]

    def test_invalid_thread_spec(self, mock_models):
        tools = make_mcp_and_tools(mock_models)
        result = json.loads(
            tools["create_threaded_hole"](name="out", source_name="test_box", position="[0,0,0]", thread_spec="M99")
        )
        assert result["success"] is False
        assert "Unknown thread spec" in result["error"]
        assert "M99" in result["error"]

    def test_valid_thread_spec_recorded(self, mock_models):

        fake_entry = {
            "shape": MagicMock(),
            "bbox": {"min": [0, 0, 0], "max": [10, 20, 30], "size": [10, 20, 30]},
            "volume": 5900.0,
            "code": "",
        }

        fake_cylinder = MagicMock()
        fake_hole = MagicMock()
        fake_pos_instance = MagicMock()
        fake_pos_instance.__mul__ = MagicMock(return_value=fake_hole)

        with (
            patch("build123d.Cylinder", return_value=fake_cylinder),
            patch("build123d.Pos", return_value=fake_pos_instance),
            patch("threedp_mcp.tools.modification.shape_to_model_entry", return_value=fake_entry),
        ):
            tools = make_mcp_and_tools(mock_models)
            result = json.loads(
                tools["create_threaded_hole"](name="out", source_name="test_box", position="[5,5,0]", thread_spec="M3")
            )

        assert result["success"] is True
        assert result["thread_spec"] == "M3"
        assert result["hole_type"] == "tap drill"
        assert "out" in mock_models
