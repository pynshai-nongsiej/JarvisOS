from __future__ import annotations

from pathlib import Path

import pytest

from jarvis.security.approvals import ApprovalError, ApprovalService
from jarvis.security.tokens import KeyPair, TokenIssuer
from jarvis.storage.db import Database

ARGS = {"from": "/home/user/report.txt", "to": "/home/user/archive/report.txt"}


async def _make_approval(db: Database, *, risk: str = "L2", args: dict | None = None):
    session = await db.create_session("Approval test")
    task = await db.create_task(session["id"], "Move a file", capability="file.move")
    plan = await db.create_plan(task["id"], "Move a file", max_risk=risk)
    step = await db.create_step(plan["id"], 0, "file.move", args or ARGS, risk)
    return plan, step


async def _service(tmp_path: Path) -> tuple[Database, ApprovalService]:
    db = Database(tmp_path / "approvals.db")
    await db.connect()
    return db, ApprovalService(db, TokenIssuer(KeyPair.generate()))


@pytest.mark.asyncio()
async def test_approval_token_is_bound_and_single_use(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L2",
            summary="Move report.txt",
            effects=["filesystem: move report.txt"],
            args=ARGS,
        )
        assert request["status"] == "PENDING"
        assert request["args_hash"].startswith("sha256:")

        decided = await service.decide(
            approval_id=request["id"],
            decision="APPROVE",
            actor_id="usr_local",
            capability="file.move",
            capability_version="1.0.0",
            resource_scope=["/home/user"],
        )
        assert decided["approval"]["status"] == "APPROVED"
        token = decided["token"]["token"]

        claims = await service.consume(token, capability="file.move", args=ARGS)
        assert claims["approval_id"] == request["id"]

        with pytest.raises(ApprovalError) as replay:
            await service.consume(token, capability="file.move", args=ARGS)
        assert replay.value.code == "TOKEN_REPLAYED"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_modified_arguments_are_rejected(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L2",
            summary="Move report.txt",
            effects=["filesystem: move report.txt"],
            args=ARGS,
        )
        decided = await service.decide(
            approval_id=request["id"],
            decision="APPROVE",
            actor_id="usr_local",
            capability="file.move",
            capability_version="1.0.0",
            resource_scope=["/home/user"],
        )
        with pytest.raises(ApprovalError) as error:
            await service.consume(
                decided["token"]["token"],
                capability="file.move",
                args={**ARGS, "to": "/etc/passwd"},
            )
        assert error.value.code == "ARGS_MISMATCH"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_capability_mismatch_is_rejected(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L2",
            summary="Move report.txt",
            effects=["filesystem: move report.txt"],
            args=ARGS,
        )
        decided = await service.decide(
            approval_id=request["id"],
            decision="APPROVE",
            actor_id="usr_local",
            capability="file.move",
            capability_version="1.0.0",
            resource_scope=["/home/user"],
        )
        with pytest.raises(ApprovalError) as error:
            await service.consume(
                decided["token"]["token"], capability="file.delete", args=ARGS
            )
        assert error.value.code == "CAPABILITY_MISMATCH"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_rejection_never_issues_a_token(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L3",
            summary="Dangerous operation",
            effects=["system: unknown"],
            args=ARGS,
        )
        decided = await service.decide(
            approval_id=request["id"],
            decision="REJECT",
            actor_id="usr_local",
            capability="file.move",
            capability_version="1.0.0",
            resource_scope=["/home/user"],
        )
        assert decided["token"] is None
        assert decided["approval"]["status"] == "REJECTED"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_expired_approval_cannot_be_approved(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L2",
            summary="Expired",
            effects=["filesystem: move report.txt"],
            args=ARGS,
            ttl_s=-5,
        )
        with pytest.raises(ApprovalError) as error:
            await service.decide(
                approval_id=request["id"],
                decision="APPROVE",
                actor_id="usr_local",
                capability="file.move",
                capability_version="1.0.0",
                resource_scope=["/home/user"],
            )
        assert error.value.code == "APPROVAL_EXPIRED"
        stored = await db.get_approval(request["id"])
        assert stored is not None and stored["status"] == "EXPIRED"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_l1_never_creates_an_approval(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db, risk="L1")
        with pytest.raises(ApprovalError) as error:
            await service.create(
                plan_id=plan["id"],
                step_id=step["id"],
                risk="L1",
                summary="Read metrics",
                effects=["read only"],
                args=ARGS,
            )
        assert error.value.code == "RISK_INVALID"
    finally:
        await db.close()


@pytest.mark.asyncio()
async def test_expired_token_is_rejected(tmp_path: Path) -> None:
    db, service = await _service(tmp_path)
    try:
        plan, step = await _make_approval(db)
        request = await service.create(
            plan_id=plan["id"],
            step_id=step["id"],
            risk="L2",
            summary="Short lived",
            effects=["filesystem: move report.txt"],
            args=ARGS,
        )
        decided = await service.decide(
            approval_id=request["id"],
            decision="APPROVE",
            actor_id="usr_local",
            capability="file.move",
            capability_version="1.0.0",
            resource_scope=["/home/user"],
            token_ttl_s=-1,
        )
        with pytest.raises(ApprovalError) as error:
            await service.consume(
                decided["token"]["token"], capability="file.move", args=ARGS
            )
        assert error.value.code == "TOKEN_INVALID"
    finally:
        await db.close()
