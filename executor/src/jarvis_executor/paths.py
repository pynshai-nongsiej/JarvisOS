from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from .protocol import ExecutorError


class PathGuard:
    """Resolve read-only paths and keep them inside approved roots."""

    def __init__(self, roots: Sequence[str | Path]):
        resolved: list[Path] = []
        for root in roots:
            path = Path(root).expanduser().resolve()
            if path.exists() and path.is_dir():
                resolved.append(path)
        if not resolved:
            raise ValueError("PathGuard requires at least one existing directory root")
        self.roots = tuple(resolved)

    def resolve(self, raw: str) -> Path:
        if not raw or "\x00" in raw:
            raise ExecutorError("PATH_DENIED", "Path is empty or contains a NUL byte")
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            raise ExecutorError("PATH_DENIED", "Path must be absolute")
        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError as exc:
            raise ExecutorError("NOT_FOUND", "Path does not exist") from exc
        except OSError as exc:
            raise ExecutorError("PATH_DENIED", "Path could not be resolved") from exc
        if not self._inside(resolved):
            raise ExecutorError(
                "PATH_DENIED",
                "Path is outside the approved roots",
                {"path": str(resolved), "roots": [str(r) for r in self.roots]},
            )
        return resolved

    def _inside(self, path: Path) -> bool:
        return any(path == root or root in path.parents for root in self.roots)

    def read_bytes(self, raw: str, max_bytes: int) -> tuple[Path, bytes]:
        path = self.resolve(raw)
        if not path.is_file():
            raise ExecutorError("PATH_DENIED", "Path is not a regular file")
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            fd = os.open(path, flags)
        except OSError as exc:
            raise ExecutorError("PATH_DENIED", "File could not be opened safely") from exc
        try:
            with os.fdopen(fd, "rb") as handle:
                data = handle.read(max_bytes + 1)
        finally:
            # fdopen closes the descriptor.
            pass
        if len(data) > max_bytes:
            raise ExecutorError(
                "FILE_TOO_LARGE",
                f"File exceeds the {max_bytes}-byte read limit",
                {"max_bytes": max_bytes},
            )
        return path, data
