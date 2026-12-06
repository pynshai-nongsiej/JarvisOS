from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from typing import Any

from .events import EventBus
from .executor_client import ExecutorClient, ExecutorToolError, ExecutorUnavailable
from .ids import now_iso
from .security.audit import AuditService
from .security.policy import PolicyDecision, PolicyEngine
from .storage.db import Database

logger = logging.getLogger(__name__)

TERMINAL_TASK_STATES = {"COMPLETED", "FAILED", "CANCELLED", "PARTIALLY_COMPLETED"}


class KillSwitch:
    def __init__(self) -> None:
        self.engaged = False

    def engage(self) -> None:
        self.engaged = True

    def reset(self) -> None:
        self.engaged = False


class TaskService:
    def __init__(
        self,
        db: Database,
        audit: AuditService,
        policy: PolicyEngine,
        executor: ExecutorClient,
        bus: EventBus,
        kill_switch: KillSwitch,
    ):
        self.db = db
        self.audit = audit
        self.policy = policy
        self.executor = executor
        self.bus = bus
        self.kill_switch = kill_switch
        self._runners: dict[str, asyncio.Task[None]] = {}

    async def run_system_snapshot(self, session_id: str) -> dict[str, Any]:
        if self.kill_switch.engaged:
            raise RuntimeError("Kill switch is engaged")
        if await self.db.get_session(session_id) is None:
            raise KeyError(session_id)

        task = await self.db.create_task(
            session_id=session_id,
            goal="Capture a verified system snapshot",
            capability="system.read_metrics",
        )
        plan = await self.db.create_plan(task["id"], task["goal"], max_risk="L1")
        await self.db.execute(
            "UPDATE tasks SET status = 'PLANNING' WHERE id = ?", (task["id"],)
        )
        steps = [
            await self.db.create_step(
                plan["id"], 0, "system.read_metrics", {"window_s": 0}, "L1"
            ),
            await self.db.create_step(
                plan["id"], 1, "system.list_processes", {"limit": 8, "sort_by": "cpu"}, "L1"
            ),
        ]
        await self.audit.append(
            actor_type="orchestrator",
            actor_id="orchestrator",
            action="task.created",
            resource="task",
            decision="ALLOW",
            task_id=task["id"],
            metadata={"goal": task["goal"], "plan_id": plan["id"], "steps": len(steps)},
        )
        await self.bus.publish(
            "task.created",
            {"task_id": task["id"], "status": "PLANNING", "goal": task["goal"]},
            session_id,
        )
        runner = asyncio.create_task(
            self._run_plan(task["id"], plan["id"], steps, session_id),
            name=f"task-{task['id']}",
        )
        self._runners[task["id"]] = runner
        return await self.db.task_detail(task["id"])  # type: ignore[return-value]

    async def _run_plan(
        self, task_id: str, plan_id: str, steps: list[dict[str, Any]], session_id: str
    ) -> None:
        started = now_iso()
        await self.db.update_task(task_id, status="RUNNING", started_at=started)
        await self.db.update_plan(plan_id, status="RUNNING")
        await self.bus.publish(
            "task.updated", {"task_id": task_id, "status": "RUNNING"}, session_id
        )

        results: dict[str, Any] = {}
        failed: dict[str, Any] | None = None
        try:
            for step in steps:
                if self.kill_switch.engaged:
                    raise asyncio.CancelledError("Kill switch engaged")
                task = await self.db.get_task(task_id)
                if task and task.get("cancel_requested_at"):
                    raise asyncio.CancelledError("Cancellation requested")

                manifest = self.policy.registry.get(step["capability"])
                decision = self.policy.evaluate(step["capability"])
                await self.audit.append(
                    actor_type="policy",
                    actor_id="policy-engine",
                    action="capability.evaluated",
                    resource=step["capability"],
                    decision=decision.decision.value,
                    task_id=task_id,
                    step_id=step["id"],
                    metadata={"reason": decision.reason, "risk": decision.risk},
                )
                if decision.decision is not PolicyDecision.ALLOW or manifest is None:
                    failed = {
                        "code": "POLICY_DENIED",
                        "message": decision.reason,
                        "step_id": step["id"],
                    }
                    await self._fail_step(task_id, step, "POLICY_DENIED", decision.reason)
                    break

                step_started = now_iso()
                await self.db.update_step(
                    step["id"], status="RUNNING", started_at=step_started
                )
                await self.bus.publish(
                    "step.updated",
                    {
                        "task_id": task_id,
                        "step_id": step["id"],
                        "capability": step["capability"],
                        "status": "RUNNING",
                    },
                    session_id,
                )
                started_monotonic = time.monotonic()
                try:
                    data = await self.executor.request(
                        step["capability"],
                        step["args"],
                        timeout_s=manifest.timeout_ms / 1000,
                        context={"task_id": task_id, "step_id": step["id"]},
                    )
                except (ExecutorUnavailable, ExecutorToolError) as exc:
                    code = getattr(exc, "code", "EXECUTOR_UNAVAILABLE")
                    message = getattr(exc, "message", str(exc))
                    await self._fail_step(task_id, step, code, message)
                    failed = {"code": code, "message": message, "step_id": step["id"]}
                    break

                duration_ms = int((time.monotonic() - started_monotonic) * 1000)
                finished = now_iso()
                await self.db.update_step(
                    step["id"],
                    status="SUCCEEDED",
                    finished_at=finished,
                    result_json=json.dumps(data, sort_keys=True),
                )
                await self.db.add_tool_invocation(
                    task_id,
                    step["id"],
                    step["capability"],
                    "SUCCEEDED",
                    data,
                    None,
                    step_started,
                    finished,
                    duration_ms,
                )
                await self.audit.append(
                    actor_type="executor",
                    actor_id="jarvis-executor",
                    action="capability.executed",
                    resource=step["capability"],
                    decision="ALLOW",
                    task_id=task_id,
                    step_id=step["id"],
                    metadata={"duration_ms": duration_ms},
                )
                results[step["capability"]] = data
                await self.bus.publish(
                    "step.updated",
                    {
                        "task_id": task_id,
                        "step_id": step["id"],
                        "capability": step["capability"],
                        "status": "SUCCEEDED",
                        "duration_ms": duration_ms,
                    },
                    session_id,
                )

            if failed:
                await self.db.update_task(
                    task_id,
                    status="FAILED",
                    finished_at=now_iso(),
                    error_code=failed["code"],
                    error_message=failed["message"],
                    result_json=json.dumps(results, sort_keys=True),
                )
                await self.db.update_plan(plan_id, status="FAILED", finished_at=now_iso())
                await self.bus.publish(
                    "task.updated",
                    {"task_id": task_id, "status": "FAILED", "error": failed},
                    session_id,
                )
                return

            result = {
                "metrics": results.get("system.read_metrics", {}),
                "processes": results.get("system.list_processes", {}),
            }
            await self.db.update_task(
                task_id,
                status="COMPLETED",
                finished_at=now_iso(),
                result_json=json.dumps(result, sort_keys=True),
            )
            await self.db.update_plan(plan_id, status="COMPLETED", finished_at=now_iso())
            await self.audit.append(
                actor_type="orchestrator",
                actor_id="orchestrator",
                action="task.completed",
                resource="task",
                decision="ALLOW",
                task_id=task_id,
                metadata={"steps": len(steps)},
            )
            await self.bus.publish(
                "task.updated",
                {"task_id": task_id, "status": "COMPLETED", "result": result},
                session_id,
            )
        except asyncio.CancelledError:
            await self.db.update_task(
                task_id,
                status="CANCELLED",
                finished_at=now_iso(),
                error_code="CANCELLED",
                error_message="Task cancelled",
            )
            await self.db.update_plan(plan_id, status="CANCELLED", finished_at=now_iso())
            await self.audit.append(
                actor_type="orchestrator",
                actor_id="orchestrator",
                action="task.cancelled",
                resource="task",
                decision="DENY",
                task_id=task_id,
                metadata={"reason": "User or kill switch cancellation"},
            )
            await self.bus.publish(
                "task.updated", {"task_id": task_id, "status": "CANCELLED"}, session_id
            )
            raise
        finally:
            self._runners.pop(task_id, None)

    async def _fail_step(
        self, task_id: str, step: dict[str, Any], code: str, message: str
    ) -> None:
        await self.db.update_step(
            step["id"],
            status="FAILED",
            finished_at=now_iso(),
            error_code=code,
            error_message=message,
        )
        await self.audit.append(
            actor_type="executor",
            actor_id="jarvis-executor",
            action="capability.failed",
            resource=step["capability"],
            decision="DENY",
            task_id=task_id,
            step_id=step["id"],
            metadata={"code": code, "message": message},
        )

    async def cancel(self, task_id: str) -> dict[str, Any] | None:
        task = await self.db.get_task(task_id)
        if task is None:
            return None
        if task["status"] in TERMINAL_TASK_STATES:
            return task
        ts = now_iso()
        await self.db.update_task(task_id, cancel_requested_at=ts)
        runner = self._runners.get(task_id)
        if runner is not None:
            runner.cancel()
        await self.audit.append(
            actor_type="user",
            actor_id="usr_local",
            action="task.cancel_requested",
            resource="task",
            decision="DENY",
            task_id=task_id,
            metadata={},
        )
        await self.bus.publish(
            "task.updated",
            {"task_id": task_id, "status": "CANCELLED", "cancel_requested": True},
            task.get("session_id"),
        )
        return await self.db.get_task(task_id)

    async def shutdown(self) -> None:
        for runner in list(self._runners.values()):
            runner.cancel()
        for runner in list(self._runners.values()):
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await runner
        self._runners.clear()
