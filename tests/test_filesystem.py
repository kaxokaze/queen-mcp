from pathlib import Path

import pytest

from queen_mcp.filesystem import ProjectFilesystem


def test_write_read_and_list(tmp_path: Path):
    fs = ProjectFilesystem(tmp_path, restricted=True)
    fs.write_text("src/main.py", "print('hello')")
    assert fs.read_text("src/main.py") == "print('hello')"
    assert fs.list_dir("src")[0]["name"] == "main.py"


def test_reject_parent_escape(tmp_path: Path):
    fs = ProjectFilesystem(tmp_path, restricted=True)
    with pytest.raises(PermissionError):
        fs.write_text("../outside.txt", "no")


def test_delete_file(tmp_path: Path):
    fs = ProjectFilesystem(tmp_path, restricted=True)
    fs.write_text("delete-me.txt", "x")
    fs.delete("delete-me.txt")
    assert not (tmp_path / "delete-me.txt").exists()
