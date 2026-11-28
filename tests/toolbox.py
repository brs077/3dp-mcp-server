"""Module-style access to the registered tools, for tests that exercise real geometry.

`s.create_model(...)` calls the tool of that name on a freshly registered tool set.
The `fresh_tools` fixture in conftest.py re-registers before each test, so every test
gets an empty model store and its own output directory.
"""

import tempfile

import threedp_mcp
from threedp_mcp import constants
from threedp_mcp import server as real_server
from threedp_mcp.helpers import ModelStore, ensure_exported
from threedp_mcp.tools import register_all_tools

REPO_ROOT = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))


class RecordingMCP:
    """Stands in for the MCP server and keeps the registered functions by name."""

    def __init__(self):
        self.tools = {}

    def tool(self, **kwargs):
        def decorator(fn):
            self.tools[fn.__name__] = fn
            return fn

        return decorator


class Toolbox:
    # The real server, for checks on what clients see (schemas, annotations, instructions)
    mcp = real_server.mcp
    __version__ = threedp_mcp.__version__
    _VIEWS = constants.VIEWS
    _PRINTER_PROFILES = constants.PRINTER_PROFILES

    def __init__(self):
        self.reset(tempfile.mkdtemp())

    def reset(self, output_dir: str) -> None:
        self._recorder = RecordingMCP()
        self._models = ModelStore()
        self.OUTPUT_DIR = output_dir
        register_all_tools(self._recorder, self._models, output_dir)

    def tool(self, name: str):
        """The registered function itself (for signature inspection)."""
        return self._recorder.tools[name]

    def _ensure_exported(self, name: str, fmt: str = "stl") -> str:
        return ensure_exported(name, self._models, self.OUTPUT_DIR, fmt)

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)

        def call(*args, **kwargs):
            return self._recorder.tools[name](*args, **kwargs)

        call.__name__ = name
        return call


s = Toolbox()
