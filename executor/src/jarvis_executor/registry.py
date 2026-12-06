from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .paths import PathGuard
from .protocol import ExecutorError, ExecutorRequest
from .tools import files, system

Handler = Callable[[PathGuard | None, dict[str, Any]], dict[str, Any]]


def _system_handler(func: Callable[[dict[str, Any]], dict[str, Any]]) -> Handler:
    def wrapper(_guard: PathGuard | None, args: dict[str, Any]) -> dict[str, Any]:
        return func(args)

    return wrapper


def _guard_handler(func: Callable[[PathGuard, dict[str, Any]], dict[str, Any]]) -> Handler:
    def wrapper(guard: PathGuard | None, args: dict[str, Any]) -> dict[str, Any]:
        if guard is None:
            raise ExecutorError("INTERNAL", "Path guard is not configured")
        return func(guard, args)

    return wrapper


def _ping(_guard: PathGuard | None, _args: dict[str, Any]) -> dict[str, Any]:
    from . import __version__

    return {"pong": True, "version": __version__, "read_only": True}


CAPABILITIES: dict[str, Handler] = {
    "system.ping": _ping,
    "system.read_metrics": _system_handler(system.read_metrics),
    "system.list_processes": _system_handler(system.list_processes),
    "file.search": _guard_handler(files.search_files),
    "file.read": _guard_handler(files.read_file),
}


def execute(request: ExecutorRequest, guard: PathGuard | None) -> dict[str, Any]:
    handler = CAPABILITIES.get(request.capability)
    if handler is None:
        raise ExecutorError(
            "UNKNOWN_CAPABILITY", f"Unknown capability: {request.capability}"
        )
    if not isinstance(request.args, dict):
        raise ExecutorError("SCHEMA_VALIDATION_FAILED", "args must be an object")
    return handler(guard, request.args)
