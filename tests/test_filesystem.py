from __future__ import annotations

from pathlib import Path

import pytest

from queen_mcp.filesystem import ProjectFilesystem


def test_restricted_crud_and_move(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    fs.make_dir("src")
    result = fs.write_text("src/main.py", "print('hello')")
    assert result["bytes_written"] > 0
    assert fs.read_text("src/main.py") == "print('hello')"
    assert fs.stat("src/main.py")["type"] == "file"
    fs.move("src/main.py", "src/app.py")
    assert fs.read_text("src/app.py") == "print('hello')"
    fs.delete("src/app.py")
    assert not (tmp_path / "src" / "app.py").exists()


def test_restricted_blocks_parent_traversal(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    with pytest.raises(PermissionError):
        fs.write_text("../outside.txt", "no")


def test_restricted_blocks_absolute_paths(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    outside = tmp_path.parent / "outside.txt"
    with pytest.raises(PermissionError):
        fs.write_text(str(outside), "no")


def test_project_root_cannot_be_deleted_or_replaced(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    with pytest.raises(PermissionError):
        fs.delete(".")
    with pytest.raises(PermissionError):
        fs.write_text(".", "no")


def test_move_does_not_overwrite_existing_file(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    fs.write_text("one.txt", "one")
    fs.write_text("two.txt", "two")
    with pytest.raises(FileExistsError):
        fs.move("one.txt", "two.txt")
    assert fs.read_text("one.txt") == "one"


def test_search_finds_literal_text_and_skips_dependency_dirs(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "restricted")
    fs.write_text("src/app.py", "find this phrase\nother")
    fs.write_text("node_modules/pkg/file.js", "find this phrase")
    results = fs.search("find this phrase")
    assert len(results) == 1
    assert results[0]["path"] == "src/app.py"


def test_unrestricted_allows_absolute_paths(tmp_path: Path) -> None:
    fs = ProjectFilesystem(tmp_path, "unrestricted")
    outside = tmp_path.parent / "outside-queen-mcp.txt"
    fs.write_text(str(outside), "allowed by mode")
    assert outside.read_text(encoding="utf-8") == "allowed by mode"
    outside.unlink()
