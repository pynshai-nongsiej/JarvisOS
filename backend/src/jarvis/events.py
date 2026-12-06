from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from .canonical import canonical_json
from .ids import new_id, now_iso


@dataclass(slots=True)
class Event:
    id: str
    type: str
    ts: str
    seq: int
    session_id: str | None
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "v": 1,
            "id": self.id,
            "type": self.type,
            "ts": self.ts,
            "seq": self.seq,
            "session_id": self.session_id,
            "data": self.data,
        }

    def fingerprint(self) -> str:
        return canonical_json(self.as_dict())


class EventBus:
    """Small in-process fan-out bus for Phase 1.

    A durable event log and multi-process transport arrive when the control plane is split.
    """

    def __init__(self, history_size: int = 200):
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._seq = 0
        self._history: list[dict[str, Any]] = []
        self._history_size = history_size

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=1000)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    async def publish(
        self, event_type: str, data: dict[str, Any], session_id: str | None = None
    ) -> dict[str, Any]:
        self._seq += 1
        event = Event(
            id=new_id("evt"),
            type=event_type,
            ts=now_iso(),
            seq=self._seq,
            session_id=session_id,
            data=data,
        )
        payload = event.as_dict()
        self._history.append(payload)
        if len(self._history) > self._history_size:
            self._history.pop(0)
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                # Metrics are lossy; critical state is recoverable through REST.
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except (asyncio.QueueEmpty, asyncio.QueueFull):
                    continue
        return payload

    def replay(self, after_seq: int = 0) -> list[dict[str, Any]]:
        return [event for event in self._history if event["seq"] > after_seq]
