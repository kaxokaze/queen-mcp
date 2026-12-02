from pathlib import Path

from queen_mcp.server import build_mcp_server


def test_restricted_server_does_not_register_terminal(tmp_path: Path):
    server = build_mcp_server(tmp_path, restricted=True, token="test-token")
    names = {tool.name for tool in server._tool_manager.list_tools()}
    assert "project_read" in names
    assert "project_write" in names
    assert "terminal_run" not in names


def test_unrestricted_server_registers_terminal(tmp_path: Path):
    server = build_mcp_server(tmp_path, restricted=False, token="test-token")
    names = {tool.name for tool in server._tool_manager.list_tools()}
    assert "terminal_run" in names
