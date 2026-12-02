from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .filesystem import ProjectFilesystem


def build_mcp_server(root: Path, restricted: bool, token: str) -> FastMCP:
    fs = ProjectFilesystem(root, restricted=restricted)
    mcp = FastMCP(
        "Queen MCP",
        instructions=(
            "You are connected to a user-selected project directory. "
            "Use project tools to inspect and modify files. "
            + ("This is RESTRICTED mode: never access paths outside the project root; "
               "terminal execution is disabled." if restricted else
               "This is UNRESTRICTED mode: terminal_run executes commands as the current OS user. "
               "Take care with destructive commands and explain their effects.")
        ),
        host="127.0.0.1",
        port=8765,
        streamable_http_path="/mcp",
        json_response=True,
    )

    @mcp.tool()
    def project_info() -> dict[str, Any]:
        """Return the selected project root and active access mode."""
        return {"root": str(fs.root), "access_mode": "restricted" if restricted else "unrestricted"}

    @mcp.tool()
    def project_list(path: str = ".", include_hidden: bool = False) -> list[dict]:
        """List files and directories in the project. Paths are relative to the project root."""
        return fs.list_dir(path, include_hidden)

    @mcp.tool()
    def project_read(path: str) -> str:
        """Read a UTF-8 text file in the project. Maximum file size: 1 MB."""
        return fs.read_text(path)

    @mcp.tool()
    def project_write(path: str, content: str) -> str:
        """Create or replace a UTF-8 text file. Parent directories are created automatically."""
        return fs.write_text(path, content)

    @mcp.tool()
    def project_mkdir(path: str) -> str:
        """Create a directory and missing parent directories."""
        return fs.mkdir(path)

    @mcp.tool()
    def project_delete(path: str) -> str:
        """Permanently delete a file or directory. Directory deletion is recursive."""
        return fs.delete(path)

    @mcp.tool()
    def project_search(query: str, path: str = ".") -> list[dict]:
        """Search text files for a literal phrase; ignores common dependency/build directories."""
        return fs.search(query, path)

    if not restricted:
        @mcp.tool()
        def terminal_run(command: str, cwd: str = ".", timeout_seconds: int = 30) -> dict:
            """Run a shell command as the current OS user. Only available in UNRESTRICTED mode.
            Commands can access files outside the selected project. Never run untrusted commands."""
            if not command.strip():
                raise ValueError("Command cannot be empty")
            timeout = max(1, min(int(timeout_seconds), 120))
            working_dir = Path(cwd)
            if not working_dir.is_absolute():
                working_dir = fs.root / working_dir
            working_dir = working_dir.resolve(strict=True)
            if not working_dir.is_dir():
                raise NotADirectoryError(str(working_dir))
            # Unrestricted mode intentionally permits a working directory outside the project.
            completed = subprocess.run(
                command, cwd=str(working_dir), shell=True, text=True,
                capture_output=True, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return {"returncode": completed.returncode,
                    "stdout": completed.stdout[-20000:],
                    "stderr": completed.stderr[-20000:]}

    # Token is enforced by the local ASGI middleware installed by the GUI runner.
    return mcp
