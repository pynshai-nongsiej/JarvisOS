from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jarvis.security.audit import AuditService
from jarvis.storage.db import Database


@pytest.mark.asyncio()
async def test_audit_chain_detects_tampering(tmp_path: Path) -> None:
    db = Database(tmp_path / "audit.db")
    await db.connect()
    audit = AuditService(db)
    await audit.append(
        actor_type="user",
        actor_id="usr_local",
        action="test.one",
        resource="test",
        decision="ALLOW",
        metadata={"value": 1},
    )
    await audit.append(
        actor_type="user",
        actor_id="usr_local",
        action="test.two",
        resource="test",
        decision="ALLOW",
        metadata={"value": 2},
    )
    assert (await audit.verify())["ok"] is True

    await db.execute("UPDATE audit_events SET metadata_json = '{}' WHERE seq = 1")
    result = await audit.verify()
    assert result["ok"] is False
    assert result["first_bad_seq"] == 1
    await db.close()


@pytest.mark.asyncio()
async def test_audit_events_are_ordered(tmp_path: Path) -> None:
    db = Database(tmp_path / "audit.db")
    await db.connect()
    audit = AuditService(db)
    await asyncio.gather(
        *[
            audit.append(
                actor_type="user",
                actor_id="usr_local",
                action=f"test.{index}",
                resource="test",
            )
            for index in range(5)
        ]
    )
    events = await audit.list(10)
    assert len(events) == 5
    assert len({event["seq"] for event in events}) == 5
    await db.close()
