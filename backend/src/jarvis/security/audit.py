from __future__ import annotations

import hashlib
from typing import Any

from ..canonical import canonical_json
from ..ids import new_id, now_iso
from ..storage.db import Database

GENESIS = "genesis"


def _event_payload(
    *,
    event_id: str,
    ts: str,
    actor_type: str,
    actor_id: str,
    action: str,
    resource: str,
    decision: str | None,
    task_id: str | None,
    step_id: str | None,
    metadata_json: str,
) -> str:
    return canonical_json(
        {
            "id": event_id,
            "ts": ts,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "action": action,
            "resource": resource,
            "decision": decision,
            "task_id": task_id,
            "step_id": step_id,
            "metadata_json": metadata_json,
        }
    )


def _hash(prev_hash: str, payload: str) -> str:
    return hashlib.sha256(f"{prev_hash}|{payload}".encode()).hexdigest()


class AuditService:
    def __init__(self, db: Database):
        self.db = db

    async def append(
        self,
        *,
        actor_type: str,
        actor_id: str,
        action: str,
        resource: str,
        decision: str | None = None,
        task_id: str | None = None,
        step_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        previous = await self.db.last_audit()
        prev_hash = previous["hash_self"] if previous else GENESIS
        event_id = new_id("aud")
        ts = now_iso()
        metadata_json = canonical_json(metadata or {})
        payload = _event_payload(
            event_id=event_id,
            ts=ts,
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            resource=resource,
            decision=decision,
            task_id=task_id,
            step_id=step_id,
            metadata_json=metadata_json,
        )
        hash_self = _hash(prev_hash, payload)
        await self.db.execute(
            "INSERT INTO audit_events(id, ts, actor_type, actor_id, action, resource, decision,"
            " task_id, step_id, metadata_json, prev_hash, hash_self)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_id,
                ts,
                actor_type,
                actor_id,
                action,
                resource,
                decision,
                task_id,
                step_id,
                metadata_json,
                prev_hash,
                hash_self,
            ),
        )
        return {
            "id": event_id,
            "ts": ts,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "action": action,
            "resource": resource,
            "decision": decision,
            "task_id": task_id,
            "step_id": step_id,
            "metadata": metadata or {},
            "prev_hash": prev_hash,
            "hash_self": hash_self,
        }

    async def list(self, limit: int = 100) -> list[dict[str, Any]]:
        return await self.db.list_audit(limit)

    async def verify(self) -> dict[str, Any]:
        rows = await self.db.all_audit_ascending()
        prev = GENESIS
        for index, row in enumerate(rows):
            expected = _hash(
                prev,
                _event_payload(
                    event_id=row["id"],
                    ts=row["ts"],
                    actor_type=row["actor_type"],
                    actor_id=row["actor_id"],
                    action=row["action"],
                    resource=row["resource"],
                    decision=row["decision"],
                    task_id=row["task_id"],
                    step_id=row["step_id"],
                    metadata_json=row["metadata_json"],
                ),
            )
            if row["prev_hash"] != prev or row["hash_self"] != expected:
                return {
                    "ok": False,
                    "checked": index + 1,
                    "first_bad_seq": row["seq"],
                    "message": "Audit hash chain mismatch",
                }
            prev = row["hash_self"]
        return {"ok": True, "checked": len(rows), "first_bad_seq": None, "message": "Chain valid"}
