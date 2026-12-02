from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable


def _bundled_cloudflared() -> str | None:
    """Find cloudflared bundled by PyInstaller or available in source checkout."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    candidate = base / "cloudflared.exe"
    if candidate.is_file():
        return str(candidate)
    source_candidate = Path(__file__).resolve().parent.parent / "vendor" / "cloudflared.exe"
    if source_candidate.is_file():
        return str(source_candidate)
    return None


class CloudflareTunnel:
    def __init__(self, executable: str | None = None,
                 on_output: Callable[[str], None] | None = None) -> None:
        self.executable = (
            executable
            or _bundled_cloudflared()
            or shutil.which("cloudflared")
            or shutil.which("cloudflared.exe")
        )
        self.on_output = on_output or (lambda line: None)
        self.process: subprocess.Popen | None = None
        self.url: str | None = None

    def start_quick(self, local_url: str = "http://127.0.0.1:8765") -> None:
        if not self.executable:
            raise FileNotFoundError(
                "Bundled cloudflared was not found. Re-download the portable app or select cloudflared.exe."
            )
        self.process = subprocess.Popen(
            [self.executable, "tunnel", "--no-autoupdate", "--url", local_url],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Thread(target=self._read_output, daemon=True).start()

    def _read_output(self) -> None:
        assert self.process and self.process.stdout
        for line in self.process.stdout:
            line = line.rstrip()
            self.on_output(line)
            if "trycloudflare.com" in line:
                import re
                match = re.search(r"https://[a-zA-Z0-9.-]+\.trycloudflare\.com", line)
                if match:
                    self.url = match.group(0)

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
