from __future__ import annotations

import asyncio
import tempfile
import traceback
from pathlib import Path

from mcp import Client

# Import the actual GUI module too, so both the source and packaged smoke tests
# verify that the Qt desktop layer can be imported.
from .gui import MainWindow as _MainWindow
from .server import build_asgi_app, build_mcp_server
from .security import create_session_token


async def _exercise_mcp_server(root: Path) -> None:
    server = build_mcp_server(root, "restricted")
    async with Client(server) as client:
        listed = await client.list_tools()
        names = {tool.name for tool in listed.tools}
        required = {
            "project_info", "project_list", "project_read", "project_write",
            "project_mkdir", "project_delete", "project_move", "project_stat",
            "project_search",
        }
        missing = required - names
        if missing:
            raise RuntimeError(f"MCP tool registration failed; missing: {sorted(missing)}")
        if "terminal_run" in names:
            raise RuntimeError("Restricted mode must not expose terminal_run")

        write_result = await client.call_tool(
            "project_write",
            {"path": "smoke/hello.txt", "content": "Queen MCP is working."},
        )
        if write_result.is_error:
            raise RuntimeError(f"MCP project_write failed: {write_result.content}")

        read_result = await client.call_tool("project_read", {"path": "smoke/hello.txt"})
        if read_result.is_error:
            raise RuntimeError(f"MCP project_read failed: {read_result.content}")
        texts = [item.text for item in read_result.content if hasattr(item, "text")]
        if not any("Queen MCP is working." in text for text in texts):
            raise RuntimeError("MCP project_read returned unexpected content")

    # Also build the actual Streamable HTTP app and apply its bearer middleware.
    token = create_session_token()
    app = build_asgi_app(build_mcp_server(root, "restricted"), token)
    if app is None:
        raise RuntimeError("Could not create authenticated Streamable HTTP app")


def run_self_test() -> bool:
    """Smoke-test Qt imports, MCP tool registration, file operations and ASGI app creation."""
    log_path = Path(tempfile.gettempdir()) / "QueenMCP-self-test.log"
    try:
        with tempfile.TemporaryDirectory(prefix="queen-mcp-test-") as directory:
            asyncio.run(_exercise_mcp_server(Path(directory)))
        log_path.write_text("PASS: GUI imports, MCP tools, file read/write, and HTTP app.\n", encoding="utf-8")
        return True
    except Exception:
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
        return False
