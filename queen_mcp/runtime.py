from __future__ import annotations

import threading
import time
from pathlib import Path

import uvicorn
from starlette.middleware import Middleware

from .auth import BearerAuthMiddleware
from .security import new_session_token
from .server import build_mcp_server
from .tunnel import CloudflareTunnel


class ServerRuntime:
    def __init__(self, on_log, on_state):
        self.on_log = on_log
        self.on_state = on_state
        self.server = None
        self.thread = None
        self.uvicorn_server = None
        self.tunnel = None
        self.token = None
        self.endpoint = None

    def start(self, root: Path, restricted: bool, cloudflared_path: str | None = None):
        if self.thread and self.thread.is_alive():
            raise RuntimeError("Server is already running")
        self.token = new_session_token()
        mcp = build_mcp_server(root, restricted, self.token)
        app = mcp.streamable_http_app()
        app.add_middleware(BearerAuthMiddleware, token=self.token)

        config = uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="warning",
                                access_log=False)
        self.uvicorn_server = uvicorn.Server(config)

        def run_server():
            self.uvicorn_server.run()

        self.thread = threading.Thread(target=run_server, daemon=True)
        self.thread.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            if self.uvicorn_server.started:
                break
            if not self.thread.is_alive():
                raise RuntimeError("MCP server failed to start")
            time.sleep(0.1)
        if not self.uvicorn_server.started:
            raise TimeoutError("MCP server did not start")

        self.tunnel = CloudflareTunnel(cloudflared_path, self.on_log)
        try:
            self.tunnel.start_quick()
        except Exception:
            self.stop()
            raise

        self.on_state("starting")
        threading.Thread(target=self._wait_for_url, daemon=True).start()
        return self.token

    def _wait_for_url(self):
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.tunnel and self.tunnel.url:
                self.endpoint = self.tunnel.url.rstrip("/") + "/mcp"
                self.on_log("Public MCP endpoint ready: " + self.endpoint)
                self.on_state("running")
                return
            if self.tunnel and self.tunnel.process and self.tunnel.process.poll() is not None:
                self.on_state("error")
                self.on_log("cloudflared exited unexpectedly")
                return
            time.sleep(0.25)
        self.on_state("error")
        self.on_log("Timed out waiting for the Cloudflare Quick Tunnel URL")

    def stop(self):
        if self.tunnel:
            self.tunnel.stop()
            self.tunnel = None
        if self.uvicorn_server:
            self.uvicorn_server.should_exit = True
            self.uvicorn_server = None
        self.token = None
        self.endpoint = None
        self.on_state("stopped")
