from __future__ import annotations

import os
import shutil
import subprocess
import threading
from typing import Callable


class CloudflareTunnel:
    def __init__(self, executable: str | None = None,
                 on_output: Callable[[str], None] | None = None) -> None:
        self.executable = executable or shutil.which("cloudflared") or shutil.which("cloudflared.exe")
        self.on_output = on_output or (lambda line: None)
        self.process: subprocess.Popen | None = None
        self.url: str | None = None

    def start_quick(self, local_url: str = "http://127.0.0.1:8765") -> None:
        if not self.executable:
            raise FileNotFoundError(
                "cloudflared was not found. Install it or place cloudflared.exe on PATH."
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
