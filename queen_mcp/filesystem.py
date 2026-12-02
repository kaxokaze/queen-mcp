from __future__ import annotations

from pathlib import Path
import os
from typing import Iterable


class ProjectFilesystem:
    """Filesystem operations scoped to a chosen project directory."""

    def __init__(self, root: Path, restricted: bool = True) -> None:
        self.root = root.expanduser().resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Selected project path is not a directory")
        self.restricted = restricted

    def _resolve(self, raw: str, *, allow_root: bool = False) -> Path:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        # Resolve existing ancestors too, to prevent symlink/reparse-point escapes.
        resolved = candidate.resolve(strict=False)
        if self.restricted:
            try:
                resolved.relative_to(self.root)
            except ValueError as exc:
                raise PermissionError("Path is outside the selected project folder") from exc
        if not allow_root and resolved == self.root:
            raise PermissionError("The project root itself cannot be replaced or deleted")
        return resolved

    def list_dir(self, path: str = ".", include_hidden: bool = False) -> list[dict]:
        target = self._resolve(path, allow_root=True)
        if not target.is_dir():
            raise NotADirectoryError(path)
        entries = []
        for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if not include_hidden and item.name.startswith("."):
                continue
            resolved = item.resolve(strict=False)
            if self.restricted:
                try:
                    resolved.relative_to(self.root)
                except ValueError:
                    continue
            try:
                stat = item.stat()
                entries.append({"name": item.name, "path": str(item.relative_to(self.root)),
                                "type": "directory" if item.is_dir() else "file",
                                "size": stat.st_size if item.is_file() else None})
            except OSError:
                continue
        return entries[:2000]

    def read_text(self, path: str, max_chars: int = 200_000) -> str:
        target = self._resolve(path)
        if not target.is_file():
            raise FileNotFoundError(path)
        data = target.read_bytes()
        if len(data) > 1_000_000:
            raise ValueError("File is larger than the 1 MB read limit")
        text = data.decode("utf-8")
        return text[:max_chars]

    def write_text(self, path: str, content: str) -> str:
        target = self._resolve(path)
        if len(content.encode("utf-8")) > 1_000_000:
            raise ValueError("File content exceeds the 1 MB write limit")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="")
        return str(target.relative_to(self.root))

    def mkdir(self, path: str) -> str:
        target = self._resolve(path)
        target.mkdir(parents=True, exist_ok=True)
        return str(target.relative_to(self.root))

    def delete(self, path: str) -> str:
        target = self._resolve(path)
        if not target.exists():
            raise FileNotFoundError(path)
        if target.is_dir():
            import shutil
            shutil.rmtree(target)
        else:
            target.unlink()
        return str(target.relative_to(self.root))

    def search(self, query: str, path: str = ".", max_results: int = 100) -> list[dict]:
        if not query:
            raise ValueError("Search query cannot be empty")
        base = self._resolve(path, allow_root=True)
        if not base.is_dir():
            raise NotADirectoryError(path)
        results: list[dict] = []
        ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
        for current, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ignored and not d.startswith(".")]
            for name in files:
                file_path = Path(current) / name
                try:
                    resolved = file_path.resolve(strict=True)
                    if self.restricted:
                        resolved.relative_to(self.root)
                    if resolved.stat().st_size > 500_000:
                        continue
                    content = resolved.read_text(encoding="utf-8")
                except (OSError, UnicodeError, ValueError):
                    continue
                for line_no, line in enumerate(content.splitlines(), 1):
                    if query.casefold() in line.casefold():
                        results.append({"path": str(file_path.relative_to(self.root)),
                                        "line": line_no, "text": line[:500]})
                        if len(results) >= max_results:
                            return results
        return results
