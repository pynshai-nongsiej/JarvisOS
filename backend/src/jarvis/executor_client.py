from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from typing import Any

from .config import Settings
from .ids import new_id

logger = logging.getLogger(__name__)


class ExecutorUnavailable(RuntimeError):
    pass


class ExecutorToolError(RuntimeError):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class ExecutorClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._stderr_task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def start(self) -> None:
        if self.is_running:
            return
        env = os.environ.copy()
        env["JARVIS_ALLOWED_ROOTS"] = os.pathsep.join(
            str(path) for path in self.settings.allowed_roots
        )
        try:
            self._process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "jarvis_executor",
                "--stdio",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
        except OSError as exc:
            raise ExecutorUnavailable(f"Could not start executor: {exc}") from exc
        self._stderr_task = asyncio.create_task(self._drain_stderr(self._process))
        logger.info("executor started (pid=%s)", self._process.pid)

    async def _drain_stderr(self, process: asyncio.subprocess.Process) -> None:
        assert process.stderr is not None
        while True:
            line = await process.stderr.readline()
            if not line:
                return
            logger.debug("executor: %s", line.decode("utf-8", errors="replace").rstrip())

    async def request(
        self,
        capability: str,
        args: dict[str, Any] | None = None,
        *,
        timeout_s: float | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self._lock:
            if not self.is_running:
                await self.start()
            assert self._process is not None
            assert self._process.stdin is not None
            assert self._process.stdout is not None

            request_id = new_id("req")
            payload = {
                "request_id": request_id,
                "capability": capability,
                "args": args or {},
                "context": context or {},
                "timeout_ms": int((timeout_s or self.settings.executor_timeout_s) * 1000),
            }
            line = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
            try:
                self._process.stdin.write(line)
                await self._process.stdin.drain()
                raw = await asyncio.wait_for(
                    self._process.stdout.readline(),
                    timeout=timeout_s or self.settings.executor_timeout_s,
                )
            except TimeoutError as exc:
                await self.stop()
                raise ExecutorUnavailable("Executor request timed out") from exc
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                await self.stop()
                raise ExecutorUnavailable("Executor process is unavailable") from exc

            if not raw:
                await self.stop()
                raise ExecutorUnavailable("Executor process closed the stream")
            try:
                response = json.loads(raw)
            except json.JSONDecodeError as exc:
                await self.stop()
                raise ExecutorUnavailable("Executor returned invalid JSON") from exc
            if not isinstance(response, dict) or response.get("request_id") != request_id:
                raise ExecutorUnavailable("Executor response did not match the request")
            if not response.get("ok"):
                error = response.get("error") or {}
                raise ExecutorToolError(
                    error.get("code", "INTERNAL"),
                    error.get("message", "Executor request failed"),
                    error.get("details"),
                )
            data = response.get("data", {})
            if not isinstance(data, dict):
                raise ExecutorUnavailable("Executor result was not an object")
            return data

    async def ping(self) -> dict[str, Any]:
        return await self.request("system.ping", {}, timeout_s=5)

    async def stop(self) -> None:
        process = self._process
        self._process = None
        if process is None:
            return
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except TimeoutError:
                process.kill()
                await process.wait()
        if self._stderr_task is not None:
            self._stderr_task.cancel()
            self._stderr_task = None
