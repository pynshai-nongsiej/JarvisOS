from __future__ import annotations

from pathlib import Path

import pytest

from jarvis.storage.db import Database


@pytest.mark.asyncio()
async def test_fresh_database_migrates_to_current_schema(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarvis.db")
    await db.connect()
    try:
        assert await db.schema_versions() == [1, 2]
        row = await db.fetchone("PRAGMA busy_timeout")
        assert row is not None and int(row[0]) == 5000
        row = await db.fetchone("PRAGMA journal_mode")
        assert row is not None and str(row[0]).lower() == "wal"
        row = await db.fetchone("PRAGMA foreign_keys")
        assert row is not None and int(row[0]) == 1
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_migrations_are_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "jarvis.db"
    db = Database(path)
    await db.connect()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert await again.schema_versions() == [1, 2]
    finally:
        await again.close()


@pytest.mark.asyncio()
async def test_backup_and_restore_reproduce_data(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarvis.db")
    await db.connect()
    try:
        session = await db.create_session("Backup test")
        await db.add_message(session["id"], "user", "hello backup")
    finally:
        await db.close()

    restored_path = tmp_path / "restored.db"
    db = Database(tmp_path / "jarvis.db")
    await db.connect()
    try:
        assert await db.backup(restored_path) == restored_path.resolve()
    finally:
        await db.close()

    restored = Database(restored_path)
    await restored.connect()
    try:
        sessions = await restored.list_sessions()
        assert [item["title"] for item in sessions] == ["Backup test"]
        messages = await restored.list_messages(sessions[0]["id"])
        assert [item["content"] for item in messages] == ["hello backup"]
    finally:
        await restored.close()


@pytest.mark.asyncio()
async def test_backup_refuses_to_overwrite(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarvis.db")
    await db.connect()
    try:
        target = tmp_path / "existing.db"
        target.write_bytes(b"not empty")
        with pytest.raises(FileExistsError):
            await db.backup(target)
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_wipe_leaves_no_user_records(tmp_path: Path) -> None:
    path = tmp_path / "jarvis.db"
    db = Database(path)
    await db.connect()
    try:
        session = await db.create_session("Secret")
        await db.add_message(session["id"], "user", "delete me")
        await db.wipe()
        assert await db.list_sessions() == []
        assert await db.list_audit() == []
        row = await db.fetchone("SELECT COUNT(*) AS count FROM users")
        assert row is not None and row["count"] == 0
        assert await db.schema_versions() == [1, 2]
    finally:
        await db.close()

    reopened = Database(path)
    await reopened.connect()
    try:
        assert await reopened.list_sessions() == []
        row = await reopened.fetchone("SELECT COUNT(*) AS count FROM users")
        assert row is not None and row["count"] == 1
    finally:
        await reopened.close()
