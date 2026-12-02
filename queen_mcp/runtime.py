from __future__ import annotations

import threading
import time
from pathlib import Path

import uvicorn

from .auth import BearerAuthMiddleware
from .security import new_session_token
from .server import build_mcp_server
from .tunnel import CloudflareTunnel


class ServerRuntime:
    def __init__(self, on_log, on_state):
        self.on_log = on_log
        self.on_state = on_state
        self.thread = None
        self.uvicorn_server = None
        self.tunnel = None
        self.token = None
        self.endpoint = None
        self._lock = threading.RLock()

    def start(self, root: Path, restricted: bool, cloudflared_path: str | None = None):
        with self._lock:
            if self.thread and self.thread.is_alive():
                raise RuntimeError("Server is already running")
            self.token = new_session_token()
            mcp = build_mcp_server(root, restricted, self.token)
            app = mcp.streamable_http_app()
            # Wrap the ASGI app directly; add_middleware is not exposed by every ASGI app.
            app = BearerAuthMiddleware(app, self.token)

            config = uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="warning",
                                    access_log=False)
            server = uvicorn.Server(config)
            self.uvicorn_server = server

            def run_server():
                server.run()

            self.thread = threading.Thread(target=run_server, daemon=True, name="queen-mcp-server")
            self.thread.start()
            deadline = time.time() + 12
            while time.time() < deadline:
                if server.started:
                    break
                if not self.thread.is_alive():
                    self.uvicorn_server = None
                    raise RuntimeError("MCP server failed to start. Is port 8765 already in use?")
                time.sleep(0.1)
            if not server.started:
                server.should_exit = True
                raise TimeoutError("MCP server did not start")

            self.tunnel = CloudflareTunnel(cloudflared_path, self.on_log)
            try:
                self.tunnel.start_quick()
            except Exception:
                self.stop()
                raise

            self.on_state("starting")
            threading.Thread(target=self._wait_for_url, daemon=True,
                             name="queen-mcp-tunnel-watch").start()
            return self.token

    def _wait_for_url(self):
        deadline = time.time() + 45
        while time.time() < deadline:
            tunnel = self.tunnel
            if not tunnel:
                return
            if tunnel.url:
                self.endpoint = tunnel.url.rstrip("/") + "/mcp"
                self.on_log("Public MCP endpoint ready: " + self.endpoint)
                self.on_state("running")
                return
            if tunnel.process and tunnel.process.poll() is not None:
                self.on_state("error")
                self.on_log("cloudflared exited unexpectedly")
                return
            time.sleep(0.25)
        self.on_state("error")
        self.on_log("Timed out waiting for the Cloudflare Quick Tunnel URL")

    def stop(self):
        with self._lock:
            if self.tunnel:
                self.tunnel.stop()
                self.tunnel = None
            if self.uvicorn_server:
                self.uvicorn_server.should_exit = True
                self.uvicorn_server = None
            self.token = None
            self.endpoint = None
            self.on_state("stopped")
