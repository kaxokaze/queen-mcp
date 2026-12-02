from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Callable

import uvicorn

from .security import create_session_token
from .server import build_asgi_app, build_mcp_server
from .tunnel import CloudflareQuickTunnel, find_cloudflared


class ServerRuntime:
    """Starts and stops one local MCP server and its Cloudflare Quick Tunnel."""

    def __init__(
        self,
        on_log: Callable[[str], None] | None = None,
        on_state: Callable[[str], None] | None = None,
        on_endpoint: Callable[[str], None] | None = None,
    ) -> None:
        self.on_log = on_log or (lambda _message: None)
        self.on_state = on_state or (lambda _state: None)
        self.on_endpoint = on_endpoint or (lambda _url: None)

        self.token: str | None = None
        self.endpoint: str | None = None
        self.port: int | None = None
        self._server: uvicorn.Server | None = None
        self._server_thread: threading.Thread | None = None
        self._tunnel: CloudflareQuickTunnel | None = None
        self._watcher: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.RLock()

    @staticmethod
    def _free_loopback_port() -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    def start(self, project_folder: str | Path, mode: str, cloudflared_path: str | None = None) -> str:
        with self._lock:
            if self._server_thread and self._server_thread.is_alive():
                raise RuntimeError("Queen MCP is already running")

            self._stop_event.clear()
            self.endpoint = None
            self.token = create_session_token()
            self.port = self._free_loopback_port()

            self.on_state("starting")
            self.on_log(f"Selected access level: {mode}")
            self.on_log(f"Starting local MCP listener on 127.0.0.1:{self.port}")

            mcp_server = build_mcp_server(project_folder, mode)
            app = build_asgi_app(mcp_server, self.token)
            config = uvicorn.Config(
                app,
                host="127.0.0.1",
                port=self.port,
                log_level="warning",
                access_log=False,
                log_config=None,
            )
            self._server = uvicorn.Server(config)
            self._server_thread = threading.Thread(
                target=self._server.run, daemon=True, name="queen-mcp-http"
            )
            self._server_thread.start()

            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if self._server.started:
                    break
                if not self._server_thread.is_alive():
                    self._cleanup_local()
                    raise RuntimeError("The local MCP server stopped during startup. The port may be unavailable.")
                time.sleep(0.1)
            if not self._server.started:
                self._cleanup_local()
                raise TimeoutError("The local MCP server did not become ready")

            try:
                executable = find_cloudflared(cloudflared_path)
                self.on_log("Starting Cloudflare Quick Tunnel...")
                self._tunnel = CloudflareQuickTunnel(executable, self.on_log)
                self._tunnel.start(f"http://127.0.0.1:{self.port}")
            except Exception:
                self._cleanup_local()
                raise

            self._watcher = threading.Thread(
                target=self._watch_tunnel, daemon=True, name="queen-tunnel-watch"
            )
            self._watcher.start()
            return self.token

    def _watch_tunnel(self) -> None:
        tunnel = self._tunnel
        if not tunnel:
            return
        try:
            public_url = tunnel.wait_for_url(timeout=60, stop_event=self._stop_event)
            if self._stop_event.is_set():
                return
            endpoint = public_url.rstrip("/") + "/mcp"
            self.endpoint = endpoint
            self.on_endpoint(endpoint)
            self.on_log("Cloudflare tunnel is ready.")
            self.on_state("running")
        except Exception as exc:
            if not self._stop_event.is_set():
                self.on_log(f"Tunnel error: {exc}")
                self._cleanup_local()
                self.on_state("error")

    def _cleanup_local(self) -> None:
        with self._lock:
            tunnel = self._tunnel
            self._tunnel = None
            if tunnel:
                tunnel.stop()

            server = self._server
            thread = self._server_thread
            self._server = None
            self._server_thread = None
            if server:
                server.should_exit = True
            if thread and thread.is_alive() and threading.current_thread() is not thread:
                thread.join(timeout=7)
                if thread.is_alive() and server:
                    server.force_exit = True
                    thread.join(timeout=2)
            self.token = None
            self.endpoint = None
            self.port = None

    def stop(self) -> None:
        self._stop_event.set()
        self._cleanup_local()
        self.on_log("MCP server and Cloudflare tunnel stopped.")
        self.on_state("stopped")
