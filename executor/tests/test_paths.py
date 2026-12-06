from __future__ import annotations

import os
from pathlib import Path

import pytest

from jarvis_executor.paths import PathGuard
from jarvis_executor.protocol import ExecutorError


def test_guard_accepts_file_inside_root(tmp_path: Path) -> None:
    target = tmp_path / "notes.txt"
    target.write_text("hello", encoding="utf-8")
    guard = PathGuard([tmp_path])
    assert guard.resolve(str(target)) == target.resolve()


def test_guard_rejects_traversal_outside_root(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    guard = PathGuard([root])
    with pytest.raises(ExecutorError) as exc:
        guard.resolve(str(outside))
    assert exc.value.code == "PATH_DENIED"


def test_guard_rejects_nul_byte(tmp_path: Path) -> None:
    guard = PathGuard([tmp_path])
    with pytest.raises(ExecutorError) as exc:
        guard.resolve(str(tmp_path) + "\x00bad")
    assert exc.value.code == "PATH_DENIED"


def test_guard_rejects_missing_path(tmp_path: Path) -> None:
    guard = PathGuard([tmp_path])
    with pytest.raises(ExecutorError) as exc:
        guard.resolve(str(tmp_path / "missing.txt"))
    assert exc.value.code == "NOT_FOUND"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlinks unavailable")
def test_guard_rejects_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    link = root / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlink creation requires privileges on this platform")
    guard = PathGuard([root])
    with pytest.raises(ExecutorError) as exc:
        guard.resolve(str(link))
    assert exc.value.code == "PATH_DENIED"


def test_read_bytes_enforces_limit(tmp_path: Path) -> None:
    target = tmp_path / "big.txt"
    target.write_bytes(b"x" * 20)
    guard = PathGuard([tmp_path])
    with pytest.raises(ExecutorError) as exc:
        guard.read_bytes(str(target), 10)
    assert exc.value.code == "FILE_TOO_LARGE"
