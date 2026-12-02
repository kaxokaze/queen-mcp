# Queen MCP

A Windows desktop application that exposes a selected project folder as an authenticated MCP server over a Cloudflare Tunnel.

## Status

Initial implementation. The application provides:
- A PySide6 desktop GUI to select a project directory and access mode.
- A local MCP server using Streamable HTTP.
- Restricted filesystem tools rooted at the selected directory.
- An explicit unrestricted mode that runs commands as the current Windows user (not automatically as Administrator).
- Cloudflare Quick Tunnel support through the `cloudflared` executable.
- A random bearer token per server session.
- Start/stop controls, endpoint display, copy button, and logs.
- PyInstaller packaging and Inno Setup installer script.
- GitHub Actions workflow to build the Windows installer.

## Important security note

A public tunnel makes the local server reachable from the internet. Keep the bearer token secret. Restricted mode confines filesystem operations to the selected project and blocks arbitrary shell execution. Unrestricted mode allows arbitrary commands under the Windows account running Queen MCP and can access files outside the selected folder. It does **not** grant Windows Administrator privileges unless Queen MCP itself is launched elevated. Do not expose an unrestricted server to an untrusted network or share its token.

The server binds to loopback only; Cloudflare Tunnel forwards traffic to it. The app does not open inbound firewall/router ports.

## Requirements

- Windows 10 or 11, 64-bit.
- Python 3.11 or newer for source runs.
- Internet access for Cloudflare Quick Tunnel.
- `cloudflared.exe` on PATH or selected in Settings. Install it from the official Cloudflare documentation: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/

## Run from source

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Build

```powershell
scripts\build_windows.ps1
```

For an installer, install Inno Setup 6 and run:

```powershell
iscc installer\queen-mcp.iss
```

The GitHub Actions workflow `.github/workflows/build-windows.yml` builds the installer on Windows and uploads it as a workflow artifact. Pushing a version tag such as `v0.1.0` also creates a GitHub Release with the installer attached.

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
- The tunnel binary is started as a child process and stopped when the app stops the server.
- The bearer token is generated for each run and shown in the GUI. It is not written to the project folder.
- Back up important files before enabling unrestricted tools.
