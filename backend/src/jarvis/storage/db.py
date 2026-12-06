from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aiosqlite

from ..canonical import canonical_json
from ..ids import new_id, now_iso

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL,
    last_active_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    goal TEXT NOT NULL,
    status TEXT NOT NULL,
    capability TEXT,
    args_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    cancel_requested_at TEXT
);

CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    goal TEXT NOT NULL,
    status TEXT NOT NULL,
    max_risk TEXT NOT NULL DEFAULT 'L1',
    plan_hash TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS plan_steps (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    capability TEXT NOT NULL,
    args_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    risk TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    result_json TEXT,
    error_code TEXT,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS tool_invocations (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    step_id TEXT REFERENCES plan_steps(id) ON DELETE SET NULL,
    capability TEXT NOT NULL,
    status TEXT NOT NULL,
    result_json TEXT,
    error_code TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_ms INTEGER
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    step_id TEXT REFERENCES plan_steps(id) ON DELETE SET NULL,
    status TEXT NOT NULL,
    risk TEXT NOT NULL,
    summary TEXT NOT NULL,
    effects_json TEXT NOT NULL DEFAULT '[]',
    args_hash TEXT,
    expires_at TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    ts TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    decision TEXT,
    task_id TEXT,
    step_id TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    prev_hash TEXT NOT NULL,
    hash_self TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_active ON sessions(last_active_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tasks_session ON tasks(session_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_steps_plan ON plan_steps(plan_id, ordinal);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_events(ts);
"""

DEFAULT_USER = "usr_local"


def _json(value: Any) -> str:
    return canonical_json(value)


class Database:
    def __init__(self, path: Path):
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(SCHEMA)
        await self._conn.execute(
            "INSERT OR IGNORE INTO users(id, display_name, created_at) VALUES (?, ?, ?)",
            (DEFAULT_USER, "Local User", now_iso()),
        )
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def execute(self, sql: str, params: tuple[Any, ...] = ()) -> aiosqlite.Cursor:
        cursor = await self.conn.execute(sql, params)
        await self.conn.commit()
        return cursor

    async def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> aiosqlite.Row | None:
        cursor = await self.conn.execute(sql, params)
        return await cursor.fetchone()

    async def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[aiosqlite.Row]:
        cursor = await self.conn.execute(sql, params)
        return list(await cursor.fetchall())

    async def create_session(self, title: str = "JARVIS session") -> dict[str, Any]:
        session_id = new_id("ses")
        ts = now_iso()
        await self.execute(
            "INSERT INTO sessions(id, user_id, title, status, created_at, last_active_at)"
            " VALUES (?, ?, ?, 'ACTIVE', ?, ?)",
            (session_id, DEFAULT_USER, title, ts, ts),
        )
        return {
            "id": session_id,
            "title": title,
            "status": "ACTIVE",
            "created_at": ts,
            "last_active_at": ts,
        }

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = await self.fetchall(
            "SELECT * FROM sessions WHERE status != 'DELETED'"
            " ORDER BY last_active_at DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in rows]

    async def get_session(self, session_id: str) -> dict[str, Any] | None:
        row = await self.fetchone("SELECT * FROM sessions WHERE id = ?", (session_id,))
        return dict(row) if row else None

    async def touch_session(self, session_id: str) -> None:
        await self.execute(
            "UPDATE sessions SET last_active_at = ? WHERE id = ?", (now_iso(), session_id)
        )

    async def add_message(self, session_id: str, role: str, content: str) -> dict[str, Any]:
        message_id = new_id("msg")
        ts = now_iso()
        await self.execute(
            "INSERT INTO messages(id, session_id, role, content, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (message_id, session_id, role, content, ts),
        )
        await self.touch_session(session_id)
        return {"id": message_id, "session_id": session_id, "role": role, "content": content,
                "created_at": ts}

    async def list_messages(self, session_id: str, limit: int = 100) -> list[dict[str, Any]]:
        rows = await self.fetchall(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC LIMIT ?",
            (session_id, limit),
        )
        return [dict(row) for row in rows]

    async def create_task(
        self, session_id: str, goal: str, capability: str | None = None,
        args: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        task_id = new_id("tsk")
        ts = now_iso()
        await self.execute(
            "INSERT INTO tasks(id, session_id, goal, status, capability, args_json, created_at)"
            " VALUES (?, ?, ?, 'RECEIVED', ?, ?, ?)",
            (task_id, session_id, goal, capability, _json(args or {}), ts),
        )
        return {
            "id": task_id,
            "session_id": session_id,
            "goal": goal,
            "status": "RECEIVED",
            "capability": capability,
            "args": args or {},
            "created_at": ts,
        }

    async def update_task(self, task_id: str, **fields: Any) -> None:
        allowed = {
            "status",
            "result_json",
            "error_code",
            "error_message",
            "started_at",
            "finished_at",
            "cancel_requested_at",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return
        assignments = ", ".join(f"{key} = ?" for key in updates)
        await self.execute(
            f"UPDATE tasks SET {assignments} WHERE id = ?",  # noqa: S608 - keys are allowlisted
            (*updates.values(), task_id),
        )

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        row = await self.fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return dict(row) if row else None

    async def list_tasks(
        self, session_id: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        if session_id:
            rows = await self.fetchall(
                "SELECT * FROM tasks WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            rows = await self.fetchall(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        return [dict(row) for row in rows]

    async def create_plan(self, task_id: str, goal: str, max_risk: str = "L1") -> dict[str, Any]:
        plan_id = new_id("pln")
        ts = now_iso()
        await self.execute(
            "INSERT INTO plans(id, task_id, goal, status, max_risk, created_at)"
            " VALUES (?, ?, ?, 'READY', ?, ?)",
            (plan_id, task_id, goal, max_risk, ts),
        )
        return {"id": plan_id, "task_id": task_id, "goal": goal, "status": "READY",
                "max_risk": max_risk, "created_at": ts}

    async def update_plan(self, plan_id: str, **fields: Any) -> None:
        allowed = {"status", "finished_at", "plan_hash"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return
        assignments = ", ".join(f"{key} = ?" for key in updates)
        await self.execute(
            f"UPDATE plans SET {assignments} WHERE id = ?",  # noqa: S608 - keys are allowlisted
            (*updates.values(), plan_id),
        )

    async def create_step(
        self, plan_id: str, ordinal: int, capability: str, args: dict[str, Any], risk: str
    ) -> dict[str, Any]:
        step_id = new_id("stp")
        await self.execute(
            "INSERT INTO plan_steps(id, plan_id, ordinal, capability, args_json, status, risk)"
            " VALUES (?, ?, ?, ?, ?, 'PENDING', ?)",
            (step_id, plan_id, ordinal, capability, _json(args), risk),
        )
        return {"id": step_id, "plan_id": plan_id, "ordinal": ordinal, "capability": capability,
                "args": args, "status": "PENDING", "risk": risk}

    async def update_step(self, step_id: str, **fields: Any) -> None:
        allowed = {
            "status",
            "started_at",
            "finished_at",
            "result_json",
            "error_code",
            "error_message",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return
        assignments = ", ".join(f"{key} = ?" for key in updates)
        await self.execute(
            f"UPDATE plan_steps SET {assignments} WHERE id = ?",  # noqa: S608
            (*updates.values(), step_id),
        )

    async def get_plan_steps(self, plan_id: str) -> list[dict[str, Any]]:
        rows = await self.fetchall(
            "SELECT * FROM plan_steps WHERE plan_id = ? ORDER BY ordinal ASC", (plan_id,)
        )
        return [dict(row) for row in rows]

    async def get_plan_for_task(self, task_id: str) -> dict[str, Any] | None:
        row = await self.fetchone(
            "SELECT * FROM plans WHERE task_id = ? ORDER BY created_at DESC LIMIT 1", (task_id,)
        )
        return dict(row) if row else None

    async def add_tool_invocation(
        self, task_id: str, step_id: str, capability: str, status: str,
        result: dict[str, Any] | None, error_code: str | None, started_at: str,
        finished_at: str | None, duration_ms: int | None
    ) -> dict[str, Any]:
        invocation_id = new_id("inv")
        await self.execute(
            "INSERT INTO tool_invocations(id, task_id, step_id, capability, status, result_json,"
            " error_code, started_at, finished_at, duration_ms)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                invocation_id,
                task_id,
                step_id,
                capability,
                status,
                _json(result) if result is not None else None,
                error_code,
                started_at,
                finished_at,
                duration_ms,
            ),
        )
        return {"id": invocation_id, "status": status}

    async def task_detail(self, task_id: str) -> dict[str, Any] | None:
        task = await self.get_task(task_id)
        if task is None:
            return None
        plan = await self.get_plan_for_task(task_id)
        steps: list[dict[str, Any]] = []
        if plan:
            steps = await self.get_plan_steps(plan["id"])
        return {"task": task, "plan": plan, "steps": steps}

    async def last_audit(self) -> dict[str, Any] | None:
        row = await self.fetchone("SELECT * FROM audit_events ORDER BY seq DESC LIMIT 1")
        return dict(row) if row else None

    async def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = await self.fetchall(
            "SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?", (limit,)
        )
        return [dict(row) for row in rows]

    async def all_audit_ascending(self) -> list[dict[str, Any]]:
        rows = await self.fetchall("SELECT * FROM audit_events ORDER BY seq ASC")
        return [dict(row) for row in rows]


def load_json(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default
