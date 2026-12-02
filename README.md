# Queen MCP

A Windows desktop application that exposes a selected project folder as an authenticated MCP server over a Cloudflare Tunnel.

## What you download

Queen MCP is distributed as a **single portable GUI executable: `QueenMCP.exe`**. It is not a setup wizard and does not need an installation step. Download the Windows x64 executable from the latest successful GitHub Actions run or GitHub Release, then double-click it.

The executable bundles the pinned Cloudflare `cloudflared.exe` binary, so you do not need to install cloudflared separately.

## Features

- PySide6 desktop GUI to select a project directory and access mode.
- Local MCP server using Streamable HTTP.
- Restricted filesystem tools rooted at the selected directory.
- Unrestricted mode with terminal commands running as the current Windows user (not automatically as Administrator).
- Cloudflare Quick Tunnel support.
- A random bearer token per server session.
- Start/stop controls, endpoint display, copy buttons, and activity logs.
- One-file PyInstaller build distributed directly as `QueenMCP.exe`.

## Important security note

A public tunnel makes the local server reachable from the internet. Keep the bearer token secret. Restricted mode confines filesystem operations to the selected project and blocks arbitrary shell execution. Unrestricted mode allows arbitrary commands under the Windows account running Queen MCP and can access files outside the selected folder. It does **not** grant Windows Administrator privileges unless Queen MCP itself is launched elevated. Do not expose an unrestricted server to an untrusted network or share its token.

The server binds to loopback only; Cloudflare Tunnel forwards traffic to it. The app does not open inbound firewall/router ports.

## Requirements

- Windows 10 or 11, 64-bit.
- Internet access for Cloudflare Quick Tunnel.

Python is required only when running from source. The portable executable includes the Python runtime and application dependencies.

## Run from source

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Build the portable EXE

Open PowerShell in the repository folder and run:

```powershell
scripts\build_windows.ps1
```

The output is:

```text
dist\QueenMCP.exe
```

The build script downloads the official Cloudflare Windows AMD64 binary from the pinned cloudflared release, verifies its SHA-256 checksum, then bundles it into the single-file executable. See the official [cloudflared releases](https://github.com/cloudflare/cloudflared/releases).

## Download the EXE

The GitHub Actions workflow builds a Windows x64 portable EXE and uploads it as an artifact named `Queen-MCP-Windows-x64`. Pushing a version tag such as `v0.1.0` also attaches `QueenMCP.exe` to a GitHub Release.

- [Latest successful builds and downloadable artifacts](https://github.com/kaxokaze/queen-mcp/actions)
- [GitHub Releases](https://github.com/kaxokaze/queen-mcp/releases)

## Connect an MCP client

When the server is running, the app displays:
- MCP endpoint, normally `https://<quick-tunnel-host>/mcp`
- Session bearer token

Configure a compatible MCP client to use Streamable HTTP and the displayed bearer token. The exact UI for adding a custom MCP server depends on the client and account plan. Queen MCP does not bypass client-side MCP availability or permission restrictions.

## Tools

- `project_list`: list entries beneath the selected project root.
- `project_read`: read a UTF-8 text file.
- `project_write`: create or replace a UTF-8 text file.
- `project_mkdir`: create a directory.
- `project_delete`: delete a file or directory (directory deletion is recursive).
- `project_search`: search text files for a literal string.
- `project_info`: inspect selected root and active access mode.
- `terminal_run`: available only in unrestricted mode; executes a command using the current OS account.

All filesystem paths are checked against the selected root in restricted mode. Symlinks/reparse-point escapes are rejected after resolution. File sizes and command timeouts are capped.

## Notes

- Quick Tunnels are intended for development/testing and use a temporary hostname. For persistent use, configure a named Cloudflare Tunnel separately.
- The bundled tunnel binary is started as a child process and stopped when the app stops the server.
- The bearer token is generated for each run and shown in the GUI. It is not written to the project folder.
- Back up important files before enabling unrestricted tools.
