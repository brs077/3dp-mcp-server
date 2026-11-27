"""3DP MCP Server — thin entrypoint."""

import os

from mcp.server.mcpserver import MCPServer

from threedp_mcp import __version__
from threedp_mcp.constants import INSTRUCTIONS
from threedp_mcp.helpers import ModelStore
from threedp_mcp.tools import register_all_tools

mcp = MCPServer("3dp-mcp-server", version=__version__, instructions=INSTRUCTIONS)
_models: dict[str, dict] = ModelStore()

# Generated files go to <repo>/outputs unless THREEDP_OUTPUT_DIR says otherwise.
OUTPUT_DIR = os.environ.get("THREEDP_OUTPUT_DIR") or os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs")
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Register all tools at import time
register_all_tools(mcp, _models, OUTPUT_DIR)


def main():
    """Run the MCP server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
