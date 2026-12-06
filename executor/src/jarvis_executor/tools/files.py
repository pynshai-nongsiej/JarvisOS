from __future__ import annotations

import fnmatch
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..paths import PathGuard
from ..protocol import ExecutorError


def _iso_mtime(path: Path) -> str:
    return (
        datetime.fromtimestamp(path.stat().st_mtime, UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def search_files(guard: PathGuard, args: dict[str, Any]) -> dict[str, Any]:
    root_raw = args.get("root")
    if not isinstance(root_raw, str) or not root_raw:
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "root is required")
    pattern = args.get("pattern", "*")
    if not isinstance(pattern, str) or not pattern or len(pattern) > 200:
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "pattern must be a short string")
    max_results = args.get("max_results", 50)
    if not isinstance(max_results, int) or not 1 <= max_results <= 200:
        raise ExecutorError(
            "SCHEMA_VALIDATION_FAILED", "max_results must be an integer from 1 to 200"
        )

    root = guard.resolve(root_raw)
    if not root.is_dir():
        raise ExecutorError("PATH_DENIED", "root must be a directory")

    results: list[dict[str, Any]] = []
    visited = 0
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        # Do not descend into symlinked directories.
        dirnames[:] = [
            name
            for name in dirnames
            if not os.path.islink(os.path.join(current, name))
        ]
        for filename in filenames:
            visited += 1
            if visited > 10_000:
                raise ExecutorError(
                    "RESULT_LIMIT",
                    "Search stopped after 10,000 directory entries",
                    {"root": str(root)},
                )
            if not fnmatch.fnmatchcase(filename, pattern):
                continue
            path = Path(current) / filename
            try:
                if not path.is_file() or path.is_symlink():
                    continue
                stat = path.stat()
            except OSError:
                continue
            results.append(
                {
                    "path": str(path),
                    "name": path.name,
                    "size": stat.st_size,
                    "mtime": _iso_mtime(path),
                }
            )
            if len(results) >= max_results:
                return {"root": str(root), "files": results, "truncated": True}
    return {"root": str(root), "files": results, "truncated": False}


def read_file(guard: PathGuard, args: dict[str, Any]) -> dict[str, Any]:
    path_raw = args.get("path")
    if not isinstance(path_raw, str) or not path_raw:
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "path is required")
    max_bytes = args.get("max_bytes", 65_536)
    if not isinstance(max_bytes, int) or not 1 <= max_bytes <= 1_048_576:
        raise ExecutorError(
            "SCHEMA_VALIDATION_FAILED", "max_bytes must be an integer from 1 to 1048576"
        )
    path, data = guard.read_bytes(path_raw, max_bytes)
    if b"\x00" in data[:4096]:
        raise ExecutorError("BINARY_FILE", "Refusing to read a binary file as text")
    return {
        "path": str(path),
        "size": len(data),
        "text": data.decode("utf-8", errors="replace"),
        "truncated": False,
    }
