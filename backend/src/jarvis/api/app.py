from __future__ import annotations

import asyncio
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..agents import AGENTS
from ..config import Settings
from ..events import EventBus
from ..executor_client import ExecutorClient, ExecutorToolError, ExecutorUnavailable
from ..ids import now_iso
from ..security.audit import AuditService
from ..security.policy import CapabilityRegistry, PolicyEngine, RiskLevel
from ..security.tokens import KeyPair, TokenIssuer
from ..storage.db import Database, load_json
from ..tasks import KillSwitch, TaskService
from ..telemetry import TelemetryService


class SessionCreate(BaseModel):
    title: str = Field(default="JARVIS session", min_length=1, max_length=200)


class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class WsTicketStore:
    def __init__(self, ttl_s: int = 60):
        self.ttl_s = ttl_s
        self._tickets: dict[str, tuple[str, float]] = {}

    def issue(self, session_id: str) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        expires = time.time() + self.ttl_s
        self._tickets[token] = (session_id, expires)
        return {
            "ticket": token,
            "expires_at": expires,
            "session_id": session_id,
        }

    def consume(self, token: str) -> str | None:
        item = self._tickets.pop(token, None)
        if item is None:
            return None
        session_id, expires = item
        if expires < time.time():
            return None
        return session_id


@dataclass
class AppState:
    settings: Settings
    db: Database
    bus: EventBus
    executor: ExecutorClient
    telemetry: TelemetryService
    registry: CapabilityRegistry
    policy: PolicyEngine
    audit: AuditService
    tokens: TokenIssuer
    tasks: TaskService
    kill_switch: KillSwitch = field(default_factory=KillSwitch)
    ws_tickets: WsTicketStore = field(default_factory=WsTicketStore)
    started_at: float = field(default_factory=time.time)
    executor_start_error: str | None = None


def _state(request: Request) -> AppState:
    return request.app.state.jarvis


def _task_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["args"] = load_json(payload.pop("args_json", None), {})
    payload["result"] = load_json(payload.pop("result_json", None), None)
    return payload


def _step_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["args"] = load_json(payload.pop("args_json", None), {})
    payload["result"] = load_json(payload.pop("result_json", None), None)
    return payload


def create_app(
    settings: Settings | None = None,
    executor: ExecutorClient | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(settings.database)
        await db.connect()
        bus = EventBus()
        executor_client = executor or ExecutorClient(settings)
        start_error: str | None = None
        try:
            await executor_client.start()
        except Exception as exc:  # noqa: BLE001 - report degraded startup honestly
            start_error = str(exc)
        registry = CapabilityRegistry.default()
        policy = PolicyEngine(registry, max_risk=RiskLevel.L1)
        audit = AuditService(db)
        tokens = TokenIssuer(KeyPair.generate())
        kill_switch = KillSwitch()
        telemetry = TelemetryService(
            executor_client,
            bus,
            interval_s=settings.telemetry_interval_s,
            history_size=settings.telemetry_history_size,
        )
        tasks = TaskService(db, audit, policy, executor_client, bus, kill_switch)
        state = AppState(
            settings=settings,
            db=db,
            bus=bus,
            executor=executor_client,
            telemetry=telemetry,
            registry=registry,
            policy=policy,
            audit=audit,
            tokens=tokens,
            tasks=tasks,
            kill_switch=kill_switch,
            executor_start_error=start_error,
        )
        app.state.jarvis = state
        if start_error is None:
            await telemetry.start()
        yield
        await tasks.shutdown()
        await telemetry.stop()
        await executor_client.stop()
        await db.close()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health")
    async def health(request: Request) -> dict[str, Any]:
        state = _state(request)
        executor_ok = state.executor.is_running
        return {
            "status": "ok" if executor_ok else "degraded",
            "app": state.settings.app_name,
            "version": state.settings.version,
            "phase": "1B",
            "uptime_s": int(time.time() - state.started_at),
            "ai_core": "not_configured",
            "executor": {
                "running": executor_ok,
                "error": state.executor_start_error,
            },
            "telemetry": {
                "running": state.telemetry.is_running,
                "last_error": state.telemetry.last_error,
                "last_sample": state.telemetry.latest.get("ts") if state.telemetry.latest else None,
            },
        }

    @app.get("/api/v1/ready")
    async def ready(request: Request) -> dict[str, Any]:
        state = _state(request)
        try:
            await state.executor.ping()
        except (ExecutorUnavailable, ExecutorToolError) as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": "EXECUTOR_UNAVAILABLE", "message": str(exc)},
            ) from exc
        if state.telemetry.latest is None:
            raise HTTPException(
                status_code=503,
                detail={"code": "TELEMETRY_UNAVAILABLE", "message": "No telemetry sample yet"},
            )
        return {"ready": True, "ts": now_iso()}

    @app.get("/api/v1/system/metrics")
    async def metrics(request: Request) -> dict[str, Any]:
        state = _state(request)
        if state.telemetry.latest is None:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "TELEMETRY_UNAVAILABLE",
                    "message": state.telemetry.last_error or "No telemetry sample yet",
                },
            )
        return state.telemetry.latest

    @app.get("/api/v1/system/metrics/history")
    async def metrics_history(request: Request, limit: int = Query(default=60, ge=1, le=300)):
        state = _state(request)
        return {"samples": list(state.telemetry.history)[-limit:]}

    @app.get("/api/v1/system/processes")
    async def processes(
        request: Request,
        limit: int = Query(default=10, ge=1, le=50),
        sort_by: str = Query(default="cpu", pattern="^(cpu|memory)$"),
    ) -> dict[str, Any]:
        state = _state(request)
        try:
            return await state.executor.request(
                "system.list_processes", {"limit": limit, "sort_by": sort_by}
            )
        except (ExecutorUnavailable, ExecutorToolError) as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": getattr(exc, "code", "EXECUTOR_UNAVAILABLE"),
                        "message": str(exc)},
            ) from exc

    @app.post("/api/v1/sessions", status_code=201)
    async def create_session(request: Request, body: SessionCreate | None = None) -> dict[str, Any]:
        state = _state(request)
        session = await state.db.create_session((body.title if body else None) or "JARVIS session")
        await state.audit.append(
            actor_type="user",
            actor_id="usr_local",
            action="session.created",
            resource="session",
            decision="ALLOW",
            metadata={"session_id": session["id"]},
        )
        return session

    @app.get("/api/v1/sessions")
    async def list_sessions(request: Request) -> dict[str, Any]:
        state = _state(request)
        return {"sessions": await state.db.list_sessions()}

    @app.get("/api/v1/sessions/{session_id}")
    async def get_session(session_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        session = await state.db.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return session

    @app.get("/api/v1/sessions/{session_id}/messages")
    async def list_messages(session_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        return {"messages": await state.db.list_messages(session_id)}

    @app.post("/api/v1/sessions/{session_id}/messages")
    async def create_message(
        session_id: str, body: MessageCreate, request: Request
    ) -> dict[str, Any]:
        state = _state(request)
        session = await state.db.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        text = body.text.strip()
        user_message = await state.db.add_message(session_id, "user", text)
        command = text.split()[0].lower() if text else ""
        if command == "/status":
            task = await state.tasks.run_system_snapshot(session_id)
            notice = await state.db.add_message(
                session_id,
                "system",
                "System snapshot started. Live metrics and process data are being collected "
                "by the read-only executor.",
            )
            return {
                "message": user_message,
                "notice": notice,
                "mode": "system_snapshot",
                "task": _task_payload(task["task"]) if task and task.get("task") else task,
            }
        if command == "/help":
            notice = await state.db.add_message(
                session_id,
                "system",
                "Phase 1 commands: /status runs a verified read-only system snapshot. "
                "Natural-language planning and the AI core arrive in Phase 3.",
            )
            return {"message": user_message, "notice": notice, "mode": "help"}
        notice = await state.db.add_message(
            session_id,
            "system",
            "The AI core is not configured yet. Phase 1 exposes /status for a real "
            "read-only system check; natural-language planning arrives in Phase 3.",
        )
        return {
            "message": user_message,
            "notice": notice,
            "mode": "ai_core_not_configured",
        }

    @app.post("/api/v1/sessions/{session_id}/system-snapshot", status_code=202)
    async def system_snapshot(session_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        if state.kill_switch.engaged:
            raise HTTPException(status_code=423, detail="Kill switch is engaged")
        try:
            detail = await state.tasks.run_system_snapshot(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Session not found") from exc
        return {"task": _task_payload(detail["task"]), "plan": detail["plan"]}

    @app.get("/api/v1/tasks")
    async def list_tasks(
        request: Request,
        session_id: str | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> dict[str, Any]:
        state = _state(request)
        rows = await state.db.list_tasks(session_id, limit)
        return {"tasks": [_task_payload(row) for row in rows]}

    @app.get("/api/v1/tasks/{task_id}")
    async def get_task(task_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        detail = await state.db.task_detail(task_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return {
            "task": _task_payload(detail["task"]),
            "plan": detail["plan"],
            "steps": [_step_payload(step) for step in detail["steps"]],
        }

    @app.post("/api/v1/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        task = await state.tasks.cancel(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"task": _task_payload(task)}

    @app.get("/api/v1/agents")
    async def agents() -> dict[str, Any]:
        return {"agents": AGENTS, "phase": "1B"}

    @app.get("/api/v1/capabilities")
    async def capabilities(request: Request) -> dict[str, Any]:
        state = _state(request)
        return {"capabilities": [manifest.model_dump() for manifest in state.registry.all()]}

    @app.get("/api/v1/audit")
    async def audit_events(
        request: Request, limit: int = Query(default=100, ge=1, le=500)
    ) -> dict[str, Any]:
        state = _state(request)
        return {"events": await state.audit.list(limit)}

    @app.get("/api/v1/audit/verify")
    async def verify_audit(request: Request) -> dict[str, Any]:
        state = _state(request)
        return await state.audit.verify()

    @app.get("/api/v1/security/status")
    async def security_status(request: Request) -> dict[str, Any]:
        state = _state(request)
        return {
            "phase": "1B",
            "policy": {
                "max_risk": state.policy.max_risk.value,
                "capabilities": len(state.registry.all()),
                "approvals_live": False,
            },
            "kill_switch": state.kill_switch.engaged,
            "executor": {
                "running": state.executor.is_running,
                "transport": "stdio-subprocess",
                "sandboxed": False,
                "note": "Process isolation and sandboxing land with the mutation phase.",
            },
            "secrets": "not_configured",
        }

    @app.post("/api/v1/security/kill-switch")
    async def engage_kill_switch(request: Request) -> dict[str, Any]:
        state = _state(request)
        state.kill_switch.engage()
        await state.tasks.shutdown()
        await state.audit.append(
            actor_type="user",
            actor_id="usr_local",
            action="security.kill_switch",
            resource="system",
            decision="DENY",
            metadata={},
        )
        await state.bus.publish(
            "security.alert",
            {"kill_switch": True, "message": "Kill switch engaged"},
        )
        return {"kill_switch": True, "ts": now_iso()}

    @app.post("/api/v1/security/kill-switch/reset")
    async def reset_kill_switch(request: Request) -> dict[str, Any]:
        state = _state(request)
        state.kill_switch.reset()
        await state.audit.append(
            actor_type="user",
            actor_id="usr_local",
            action="security.kill_switch.reset",
            resource="system",
            decision="ALLOW",
            metadata={},
        )
        return {"kill_switch": False, "ts": now_iso()}

    @app.post("/api/v1/sessions/{session_id}/ws-ticket")
    async def ws_ticket(session_id: str, request: Request) -> dict[str, Any]:
        state = _state(request)
        session = await state.db.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return state.ws_tickets.issue(session_id)

    @app.websocket("/api/v1/ws")
    async def websocket_endpoint(
        websocket: WebSocket,
        ticket: str = Query(default=""),
        after_seq: int = Query(default=0, ge=0),
    ) -> None:
        state: AppState = websocket.app.state.jarvis
        session_id = state.ws_tickets.consume(ticket)
        if session_id is None:
            await websocket.close(code=4401, reason="Invalid or expired ticket")
            return
        await websocket.accept()
        queue = state.bus.subscribe()

        async def sender() -> None:
            while True:
                event = await queue.get()
                await websocket.send_json(event)

        sender_task = asyncio.create_task(sender())
        try:
            await websocket.send_json(
                {
                    "v": 1,
                    "type": "server.ready",
                    "session_id": session_id,
                    "after_seq": after_seq,
                }
            )
            for event in state.bus.replay(after_seq):
                await websocket.send_json(event)
            while True:
                message = await websocket.receive_json()
                if not isinstance(message, dict):
                    continue
                if message.get("type") == "client.ping":
                    await websocket.send_json(
                        {"v": 1, "type": "server.pong", "ts": now_iso()}
                    )
                elif message.get("type") == "client.cancel":
                    task_id = (message.get("data") or {}).get("task_id")
                    if isinstance(task_id, str):
                        await state.tasks.cancel(task_id)
        except WebSocketDisconnect:
            pass
        finally:
            sender_task.cancel()
            state.bus.unsubscribe(queue)

    return app
