from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from .paths import PathGuard
from .protocol import ExecutorError, ExecutorRequest
from .registry import execute

_MAX_LINE_BYTES = 1_048_576


def _allowed_roots() -> list[str]:
    raw = os.environ.get("JARVIS_ALLOWED_ROOTS", "")
    if raw:
        return [part for part in raw.split(os.pathsep) if part]
    return [str(Path.home())]


def handle_line(line: str, guard: PathGuard | None) -> dict[str, Any]:
    payload: Any = None
    try:
        if len(line.encode("utf-8")) > _MAX_LINE_BYTES:
            raise ExecutorError("INVALID_REQUEST", "Request exceeds the frame size limit")
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise ExecutorError("INVALID_REQUEST", "Request must be a JSON object")
        request_id = payload.get("request_id")
        capability = payload.get("capability")
        if not isinstance(request_id, str) or not request_id:
            raise ExecutorError("INVALID_REQUEST", "request_id is required")
        if not isinstance(capability, str) or not capability:
            raise ExecutorError("INVALID_REQUEST", "capability is required")
        args = payload.get("args", {})
        context = payload.get("context", {})
        timeout_ms = payload.get("timeout_ms", 10_000)
        if not isinstance(args, dict) or not isinstance(context, dict):
            raise ExecutorError("INVALID_REQUEST", "args and context must be objects")
        if not isinstance(timeout_ms, int) or not 1 <= timeout_ms <= 120_000:
            raise ExecutorError("INVALID_REQUEST", "timeout_ms is out of range")

        request = ExecutorRequest(
            request_id=request_id,
            capability=capability,
            args=args,
            context=context,
            timeout_ms=timeout_ms,
        )
        data = execute(request, guard)
        return {"request_id": request_id, "ok": True, "data": data}
    except ExecutorError as exc:
        return {"request_id": payload.get("request_id") if isinstance(payload, dict) else None,
                "ok": False, "error": exc.as_dict()}
    except json.JSONDecodeError:
        return {
            "request_id": None,
            "ok": False,
            "error": {"code": "INVALID_REQUEST", "message": "Invalid JSON"},
        }
    except Exception as exc:  # pragma: no cover - defensive boundary
        print(f"executor internal error: {exc!r}", file=sys.stderr)
        return {
            "request_id": payload.get("request_id") if isinstance(payload, dict) else None,
            "ok": False,
            "error": {"code": "INTERNAL", "message": "Execution failed"},
        }


def serve_stdio() -> int:
    try:
        guard = PathGuard(_allowed_roots())
    except ValueError as exc:
        print(f"executor configuration error: {exc}", file=sys.stderr)
        return 2

    print("jarvis-executor ready (stdio, read-only)", file=sys.stderr, flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        response = handle_line(line, guard)
        sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0
