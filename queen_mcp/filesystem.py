from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any


MAX_TEXT_BYTES = 2 * 1024 * 1024
IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "dist", "build", ".next", ".turbo",
}


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction and is_junction())


class ProjectFilesystem:
    """Filesystem API with a strict project-root boundary in restricted mode."""

    def __init__(self, root: str | Path, mode: str = "restricted") -> None:
        if mode not in {"restricted", "unrestricted"}:
            raise ValueError("mode must be 'restricted' or 'unrestricted'")
        selected = Path(root).expanduser().resolve(strict=True)
        if not selected.is_dir():
            raise NotADirectoryError(str(selected))
        self.root = selected
        self.mode = mode

    @property
    def restricted(self) -> bool:
        return self.mode == "restricted"

    def resolve(
        self,
        raw_path: str,
        *,
        allow_root: bool = False,
        must_exist: bool = False,
    ) -> Path:
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ValueError("A non-empty path is required")
        if len(raw_path) > 4096:
            raise ValueError("Path is too long")

        value = raw_path.strip()
        if self.restricted:
            windows_path = PureWindowsPath(value)
            posix_parts = PurePosixPath(value.replace("\\", "/")).parts
            if windows_path.drive or windows_path.root or Path(value).is_absolute():
                raise PermissionError("Restricted mode accepts project-relative paths only")
            if ".." in posix_parts:
                raise PermissionError("Parent-directory traversal is blocked in restricted mode")
            candidate = self.root.joinpath(*[p for p in posix_parts if p not in {"", "."}])
        else:
            supplied = Path(value).expanduser()
            candidate = supplied if supplied.is_absolute() else self.root / supplied

        # Resolve first so traversal through existing symlinks/junctions is visible.
        target = candidate.resolve(strict=must_exist)

        if self.restricted:
            try:
                target.relative_to(self.root)
            except ValueError as exc:
                raise PermissionError("Path resolves outside the selected project folder") from exc

            # Reject links at any existing component. This reduces reparse-point surprises;
            # the resolved-root check above remains the final boundary check.
            relative = candidate.relative_to(self.root)
            cursor = self.root
            for component in relative.parts:
                cursor = cursor / component
                if _is_link_or_junction(cursor):
                    raise PermissionError("Symbolic links and junctions are blocked in restricted mode")

        if not allow_root and target == self.root:
            raise PermissionError("The selected project root cannot be replaced, moved or deleted")
        return target

    def list_dir(self, path: str = ".", include_hidden: bool = False) -> list[dict[str, Any]]:
        target = self.resolve(path, allow_root=True, must_exist=True)
        if not target.is_dir():
            raise NotADirectoryError(path)

        items: list[dict[str, Any]] = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold())):
            if not include_hidden and child.name.startswith("."):
                continue
            if self.restricted and _is_link_or_junction(child):
                continue
            try:
                stat = child.stat()
                items.append({
                    "name": child.name,
                    "path": self._display_path(child),
                    "type": "directory" if child.is_dir() else "file",
                    "size_bytes": stat.st_size if child.is_file() else None,
                })
            except OSError:
                continue
            if len(items) >= 2000:
                break
        return items

    def read_text(self, path: str) -> str:
        target = self.resolve(path, must_exist=True)
        if not target.is_file():
            raise IsADirectoryError(path)
        size = target.stat().st_size
        if size > MAX_TEXT_BYTES:
            raise ValueError(f"File exceeds the {MAX_TEXT_BYTES // 1024 // 1024} MB text-file limit")
        try:
            return target.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("File is not valid UTF-8 text") from exc

    def write_text(self, path: str, content: str) -> dict[str, Any]:
        if not isinstance(content, str):
            raise TypeError("content must be text")
        encoded = content.encode("utf-8")
        if len(encoded) > MAX_TEXT_BYTES:
            raise ValueError(f"Content exceeds the {MAX_TEXT_BYTES // 1024 // 1024} MB write limit")

        target = self.resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-resolve after creating parents and immediately before writing.
        target = self.resolve(path)
        if target.exists() and target.is_dir():
            raise IsADirectoryError(path)

        temp_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".queen-mcp-", suffix=".tmp",
                dir=target.parent, delete=False,
            ) as stream:
                temp_name = stream.name
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, target)
        finally:
            if temp_name and os.path.exists(temp_name):
                os.unlink(temp_name)

        return {"path": self._display_path(target), "bytes_written": len(encoded)}

    def make_dir(self, path: str) -> str:
        target = self.resolve(path)
        target.mkdir(parents=True, exist_ok=True)
        return self._display_path(target)

    def delete(self, path: str) -> dict[str, str]:
        target = self.resolve(path, must_exist=True)
        if target.is_dir():
            shutil.rmtree(target)
            kind = "directory"
        else:
            target.unlink()
            kind = "file"
        return {"path": self._display_path(target), "deleted": kind}

    def move(self, source: str, destination: str) -> dict[str, str]:
        src = self.resolve(source, must_exist=True)
        dst = self.resolve(destination)
        if dst.exists():
            raise FileExistsError(destination)
        if src.is_dir():
            try:
                dst.relative_to(src)
            except ValueError:
                pass
            else:
                raise ValueError("A directory cannot be moved into itself")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst = self.resolve(destination)
        src.rename(dst)
        return {"from": self._display_path(src), "to": self._display_path(dst)}

    def stat(self, path: str) -> dict[str, Any]:
        target = self.resolve(path, allow_root=True, must_exist=True)
        info = target.stat()
        return {
            "path": self._display_path(target),
            "type": "directory" if target.is_dir() else "file",
            "size_bytes": info.st_size if target.is_file() else None,
            "modified_time": info.st_mtime,
            "is_hidden": target.name.startswith("."),
        }

    def search(self, query: str, path: str = ".", max_results: int = 100) -> list[dict[str, Any]]:
        if not query:
            raise ValueError("Search query cannot be empty")
        if len(query) > 2000:
            raise ValueError("Search query is too long")
        base = self.resolve(path, allow_root=True, must_exist=True)
        if not base.is_dir():
            raise NotADirectoryError(path)
        limit = max(1, min(int(max_results), 200))
        matches: list[dict[str, Any]] = []
        scanned = 0

        for current, dirs, names in os.walk(base, followlinks=False):
            current_path = Path(current)
            dirs[:] = [
                name for name in dirs
                if name not in IGNORED_DIRS
                and not name.startswith(".")
                and not _is_link_or_junction(current_path / name)
            ]
            for name in names:
                file_path = current_path / name
                if self.restricted and _is_link_or_junction(file_path):
                    continue
                scanned += 1
                if scanned > 10000:
                    return matches
                try:
                    if file_path.stat().st_size > 1_000_000:
                        continue
                    contents = file_path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    continue
                for line_number, line in enumerate(contents.splitlines(), 1):
                    if query.casefold() in line.casefold():
                        matches.append({
                            "path": self._display_path(file_path),
                            "line": line_number,
                            "text": line[:500],
                        })
                        if len(matches) >= limit:
                            return matches
        return matches

    def _display_path(self, path: Path) -> str:
        if self.restricted:
            return path.relative_to(self.root).as_posix() or "."
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)
