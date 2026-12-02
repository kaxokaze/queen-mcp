from __future__ import annotations

import asyncio
from pathlib import Path

from mcp import Client

from queen_mcp.server import build_mcp_server


def _tool_names(server) -> set[str]:
    return {tool.name for tool in server._tool_manager.list_tools()}


def test_restricted_mode_has_no_terminal_tool(tmp_path: Path) -> None:
    server = build_mcp_server(tmp_path, "restricted")
    names = _tool_names(server)
    assert "project_read" in names
    assert "project_write" in names
    assert "terminal_run" not in names


def test_unrestricted_mode_registers_terminal_tool(tmp_path: Path) -> None:
    server = build_mcp_server(tmp_path, "unrestricted")
    assert "terminal_run" in _tool_names(server)


def test_real_in_process_mcp_tool_calls(tmp_path: Path) -> None:
    async def run() -> None:
        server = build_mcp_server(tmp_path, "restricted")
        async with Client(server) as client:
            listing = await client.list_tools()
            names = {tool.name for tool in listing.tools}
            assert "project_write" in names
            assert "project_read" in names

            write_result = await client.call_tool(
                "project_write",
                {"path": "example.txt", "content": "hello from mcp"},
            )
            assert not write_result.is_error

            read_result = await client.call_tool("project_read", {"path": "example.txt"})
            assert not read_result.is_error
            assert any(
                getattr(item, "text", "") == "hello from mcp"
                for item in read_result.content
            )

    asyncio.run(run())
