# Security model

Queen MCP exposes a powerful local capability through a public Cloudflare Tunnel. Treat the bearer token as a password.

## Restricted mode

Filesystem MCP tools resolve paths against the selected folder and reject paths that resolve outside it. The project root itself cannot be deleted or replaced. Shell execution is not registered in restricted mode.

## Unrestricted mode

The terminal tool invokes the Windows command shell as the same account running Queen MCP. It can access resources available to that account, including paths outside the selected project. It does not independently elevate privileges. Launching the GUI as Administrator would cause commands to inherit that elevation; avoid doing so unless truly necessary.

## Public tunnel

- The MCP listener binds to 127.0.0.1 and is not directly exposed on the LAN.
- Cloudflare Quick Tunnel creates a public HTTPS hostname.
- A high-entropy bearer token is required on every MCP request, including initialization.
- Keep the token secret and stop the server when finished.
- Quick Tunnel URLs are temporary and should not be treated as a stable production endpoint.
- For sustained use, use a named Cloudflare Tunnel and configure Cloudflare Access as an additional identity layer.

## Limitations

The bearer token is a bearer credential, not per-user identity or per-tool approval. Anyone holding it can exercise the selected access mode. MCP clients may execute tool calls without an additional confirmation prompt depending on the client configuration.

## Operational recommendations

1. Prefer Restricted mode.
2. Keep backups or use Git before enabling write/delete operations.
3. Never paste the bearer token into source control, issues, screenshots, or public chats.
4. Avoid running Queen MCP as Administrator.
5. Use a named tunnel with Cloudflare Access for long-running use.
