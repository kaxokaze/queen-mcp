from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable


QUICK_TUNNEL_PATTERN = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.IGNORECASE)


def find_cloudflared(explicit_path: str | None = None) -> str:
    """Find an explicitly selected, bundled, or PATH-installed cloudflared executable."""
    if explicit_path:
        candidate = Path(explicit_path).expanduser()
        if not candidate.is_file():
            raise FileNotFoundError(f"cloudflared executable not found: {candidate}")
        return str(candidate.resolve())

    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    candidates = [
        bundle_dir / "cloudflared.exe",
        Path(__file__).resolve().parent.parent / "vendor" / "cloudflared.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate.resolve())

    found = shutil.which("cloudflared.exe") or shutil.which("cloudflared")
    if found:
        return found
    raise FileNotFoundError(
        "cloudflared was not found. Use the portable QueenMCP.exe or select cloudflared.exe."
    )


class CloudflareQuickTunnel:
    """Owns one cloudflared Quick Tunnel process and its output reader."""

    def __init__(self, executable: str, on_log: Callable[[str], None] | None = None) -> None:
        self.executable = executable
        self.on_log = on_log or (lambda _line: None)
        self.process: subprocess.Popen[str] | None = None
        self.url: str | None = None
        self._url_event = threading.Event()
        self._reader: threading.Thread | None = None
        self._last_error = ""

    def start(self, local_url: str) -> None:
        if self.process and self.process.poll() is None:
            raise RuntimeError("Cloudflare Tunnel is already running")
        self.process = subprocess.Popen(
            [self.executable, "tunnel", "--no-autoupdate", "--url", local_url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._reader = threading.Thread(
            target=self._read_output, daemon=True, name="queen-cloudflared-output"
        )
        self._reader.start()

    def _read_output(self) -> None:
        process = self.process
        if not process or not process.stdout:
            return
        for raw_line in process.stdout:
            line = raw_line.strip()
            if not line:
                continue
            # Cloudflared can emit ANSI terminal colour codes even when piped.
            clean = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)
            self.on_log(clean[:1200])
            match = QUICK_TUNNEL_PATTERN.search(clean)
            if match:
                self.url = match.group(0).rstrip(".,)")
                self._url_event.set()
        if process.poll() not in (None, 0):
            self._last_error = f"cloudflared exited with code {process.returncode}"

    def wait_for_url(self, timeout: float = 60, stop_event: threading.Event | None = None) -> str:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._url_event.wait(0.25):
                assert self.url
                return self.url
            if stop_event and stop_event.is_set():
                raise RuntimeError("Tunnel startup was cancelled")
            if self.process and self.process.poll() is not None:
                detail = self._last_error or f"cloudflared exited with code {self.process.returncode}"
                raise RuntimeError(detail)
        raise TimeoutError("Cloudflare Quick Tunnel did not provide a public URL within 60 seconds")

    def stop(self) -> None:
        process = self.process
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        if self._reader and self._reader.is_alive() and threading.current_thread() is not self._reader:
            self._reader.join(timeout=2)
        self.process = None
