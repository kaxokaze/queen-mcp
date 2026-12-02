from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from .auth import BearerTokenMiddleware
from .filesystem import ProjectFilesystem


def build_mcp_server(root: str | Path, mode: str) -> MCPServer:
    """Create a fresh MCP server with tools appropriate to the selected access mode."""
    fs = ProjectFilesystem(root, mode=mode)
    instructions = (
        f"Queen MCP is connected to the user's selected project folder: {fs.root}. "
        "Use project tools for file operations. "
        if mode == "restricted"
        else
        f"Queen MCP has UNRESTRICTED local-user access. The selected project folder is {fs.root}. "
        "Absolute paths and shell commands can reach any resource available to the Windows "
        "account running the app. Never claim this is Administrator/root access. "
    )
    instructions += (
        "Be careful with destructive actions. Before deleting, replacing or moving important "
        "data, inspect the target and explain the effect. Do not expose credentials or secrets."
    )

    server = MCPServer("Queen MCP", instructions=instructions)

    @server.tool()
    def project_info() -> dict[str, str]:
        """Show the selected project folder and active access level."""
        return {"project_root": str(fs.root), "access_level": mode}

    @server.tool()
    def project_list(path: str = ".", include_hidden: bool = False) -> list[dict[str, Any]]:
        """List files and folders. In restricted mode, paths must be relative to the selected folder."""
        return fs.list_dir(path, include_hidden)

    @server.tool()
    def project_read(path: str) -> str:
        """Read a UTF-8 text file (maximum 2 MB)."""
        return fs.read_text(path)

    @server.tool()
    def project_write(path: str, content: str) -> dict[str, Any]:
        """Create or replace a UTF-8 text file atomically (maximum 2 MB)."""
        return fs.write_text(path, content)

    @server.tool()
    def project_mkdir(path: str) -> dict[str, str]:
        """Create a directory and any missing parent directories."""
        return {"created": fs.make_dir(path)}

    @server.tool()
    def project_delete(path: str) -> dict[str, str]:
        """Permanently delete a file or directory. Deleting a directory removes its contents recursively."""
        return fs.delete(path)

    @server.tool()
    def project_move(source: str, destination: str) -> dict[str, str]:
        """Move or rename a file or directory. The destination must not already exist."""
        return fs.move(source, destination)

    @server.tool()
    def project_stat(path: str) -> dict[str, Any]:
        """Get basic file or directory information."""
        return fs.stat(path)

    @server.tool()
    def project_search(query: str, path: str = ".", max_results: int = 100) -> list[dict[str, Any]]:
        """Search text files for a literal phrase. Skips common dependency and build folders."""
        return fs.search(query, path, max_results)

    if mode == "unrestricted":
        @server.tool()
        def terminal_run(command: str, cwd: str = ".", timeout_seconds: int = 30) -> dict[str, Any]:
            """Run a shell command as the current Windows user. This can access files outside the project.
            Available only in unrestricted mode. It does not independently grant Administrator rights."""
            if not isinstance(command, str) or not command.strip():
                raise ValueError("Command cannot be empty")
            if len(command) > 16000:
                raise ValueError("Command is too long")
            timeout = max(1, min(int(timeout_seconds), 120))
            working_dir = fs.resolve(cwd, allow_root=True, must_exist=True)
            if not working_dir.is_dir():
                raise NotADirectoryError(str(working_dir))

            try:
                result = subprocess.run(
                    command,
                    cwd=str(working_dir),
                    shell=True,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return {
                    "return_code": result.returncode,
                    "stdout": result.stdout[-25000:],
                    "stderr": result.stderr[-25000:],
                    "timed_out": False,
                }
            except subprocess.TimeoutExpired as exc:
                stdout = exc.stdout or ""
                stderr = exc.stderr or ""
                if isinstance(stdout, bytes):
                    stdout = stdout.decode("utf-8", errors="replace")
                if isinstance(stderr, bytes):
                    stderr = stderr.decode("utf-8", errors="replace")
                return {
                    "return_code": None,
                    "stdout": str(stdout)[-25000:],
                    "stderr": str(stderr)[-25000:],
                    "timed_out": True,
                    "timeout_seconds": timeout,
                }

    return server


def build_asgi_app(server: MCPServer, token: str):
    """Build the authenticated Streamable HTTP application."""
    app = server.streamable_http_app(
        host="127.0.0.1",
        transport_security=TransportSecuritySettings(
            # The local listener is loopback-only and Cloudflare is the public TLS proxy.
            # A Quick Tunnel hostname is random, so it cannot be statically allowlisted here.
            enable_dns_rebinding_protection=False,
        ),
    )
    return BearerTokenMiddleware(app, token)
