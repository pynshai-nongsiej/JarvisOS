from __future__ import annotations

import asyncio
import contextlib
import logging
from collections import deque
from typing import Any

from .events import EventBus
from .executor_client import ExecutorClient, ExecutorUnavailable
from .ids import now_iso

logger = logging.getLogger(__name__)


class TelemetryService:
    def __init__(
        self,
        executor: ExecutorClient,
        bus: EventBus,
        *,
        interval_s: float = 1.0,
        history_size: int = 300,
    ):
        self.executor = executor
        self.bus = bus
        self.interval_s = max(0.2, interval_s)
        self.history: deque[dict[str, Any]] = deque(maxlen=history_size)
        self.latest: dict[str, Any] | None = None
        self.last_error: str | None = None
        self._task: asyncio.Task[None] | None = None
        self._stopped = asyncio.Event()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.is_running:
            return
        self._stopped.clear()
        self._task = asyncio.create_task(self._run(), name="jarvis-telemetry")

    async def stop(self) -> None:
        self._stopped.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def refresh(self) -> dict[str, Any] | None:
        try:
            snapshot = await self.executor.request("system.read_metrics", {})
        except (ExecutorUnavailable, Exception) as exc:  # noqa: BLE001 - boundary
            self.last_error = str(exc)
            await self.bus.publish(
                "system.error",
                {"message": "Telemetry collection failed", "detail": self.last_error},
            )
            return None
        self.last_error = None
        snapshot["collected_at"] = now_iso()
        self.latest = snapshot
        self.history.append(snapshot)
        await self.bus.publish("system.metrics", snapshot)
        return snapshot

    async def _run(self) -> None:
        # Prime CPU counters so the first percentage is meaningful.
        await self.refresh()
        while not self._stopped.is_set():
            try:
                await asyncio.wait_for(self._stopped.wait(), timeout=self.interval_s)
                return
            except TimeoutError:
                await self.refresh()
