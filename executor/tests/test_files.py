from __future__ import annotations

from pathlib import Path

from jarvis_executor.paths import PathGuard
from jarvis_executor.tools.files import read_file, search_files


def test_search_files_returns_matching_files(tmp_path: Path) -> None:
    (tmp_path / "alpha.txt").write_text("alpha", encoding="utf-8")
    (tmp_path / "beta.md").write_text("beta", encoding="utf-8")
    guard = PathGuard([tmp_path])
    result = search_files(guard, {"root": str(tmp_path), "pattern": "*.txt"})
    assert result["truncated"] is False
    assert [item["name"] for item in result["files"]] == ["alpha.txt"]


def test_read_file_returns_text(tmp_path: Path) -> None:
    target = tmp_path / "notes.txt"
    target.write_text("hello world", encoding="utf-8")
    guard = PathGuard([tmp_path])
    result = read_file(guard, {"path": str(target)})
    assert result["text"] == "hello world"
    assert result["size"] == 11


def test_read_file_rejects_binary(tmp_path: Path) -> None:
    target = tmp_path / "binary.bin"
    target.write_bytes(b"\x00\x01\x02")
    guard = PathGuard([tmp_path])
    try:
        read_file(guard, {"path": str(target)})
    except Exception as exc:  # noqa: BLE001 - test asserts stable code
        assert getattr(exc, "code", None) == "BINARY_FILE"
    else:
        raise AssertionError("binary file should be rejected")
