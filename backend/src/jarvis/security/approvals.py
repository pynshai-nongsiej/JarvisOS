from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Any

from ..ids import now_iso
from ..storage.db import Database
from .tokens import TokenError, TokenIssuer, hash_args


class ApprovalError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _iso_in(seconds: int) -> str:
    moment = datetime.now(UTC) + timedelta(seconds=seconds)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ApprovalService:
    """Phase 1B approval skeleton.

    No capability above L1 is executable yet. This service proves the binding and single-use
    guarantees that the future approval UI and executor will rely on.
    """

    def __init__(self, db: Database, tokens: TokenIssuer):
        self.db = db
        self.tokens = tokens

    async def create(
        self,
        *,
        plan_id: str,
        step_id: str,
        risk: str,
        summary: str,
        effects: list[str],
        args: dict[str, Any],
        ttl_s: int = 600,
    ) -> dict[str, Any]:
        if risk not in {"L2", "L3"}:
            raise ApprovalError(
                "RISK_INVALID", "Approvals are only required for L2 and L3 capabilities"
            )
        if not effects:
            raise ApprovalError("EFFECTS_REQUIRED", "An approval must state its effects")
        return await self.db.create_approval(
            plan_id=plan_id,
            step_id=step_id,
            risk=risk,
            summary=summary,
            effects=effects,
            args_hash=hash_args(args),
            expires_at=_iso_in(ttl_s),
        )

    async def decide(
        self,
        *,
        approval_id: str,
        decision: str,
        actor_id: str,
        capability: str,
        capability_version: str,
        resource_scope: list[str],
        token_ttl_s: int = 300,
    ) -> dict[str, Any]:
        if decision not in {"APPROVE", "REJECT"}:
            raise ApprovalError("DECISION_INVALID", "Decision must be APPROVE or REJECT")

        approval = await self.db.get_approval(approval_id)
        if approval is None:
            raise ApprovalError("APPROVAL_NOT_FOUND", "Approval request does not exist")
        if approval["status"] != "PENDING":
            raise ApprovalError(
                "APPROVAL_ALREADY_DECIDED",
                f"Approval is already {approval['status']}",
            )
        expires_at = approval.get("expires_at")
        if isinstance(expires_at, str) and expires_at < now_iso():
            await self.db.update_approval(approval_id, status="EXPIRED", decided_at=now_iso())
            raise ApprovalError("APPROVAL_EXPIRED", "Approval request has expired")

        status = "APPROVED" if decision == "APPROVE" else "REJECTED"
        await self.db.update_approval(approval_id, status=status, decided_at=now_iso())
        result: dict[str, Any] = {
            "approval": await self.db.get_approval(approval_id),
            "token": None,
        }
        if decision == "REJECT":
            return result

        result["token"] = self.tokens.issue(
            approval_id=approval_id,
            plan_id=approval["plan_id"],
            step_id=approval["step_id"],
            capability=capability,
            capability_version=capability_version,
            args_hash=approval["args_hash"],
            resource_scope=resource_scope,
            risk=approval["risk"],
            ttl_s=token_ttl_s,
        )
        result["actor_id"] = actor_id
        return result

    async def consume(
        self, token: str, *, capability: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            claims = self.tokens.verify(token)
        except TokenError as exc:
            raise ApprovalError("TOKEN_INVALID", str(exc)) from exc

        approval = await self.db.get_approval(claims["approval_id"])
        if approval is None:
            raise ApprovalError("APPROVAL_NOT_FOUND", "Approval request does not exist")
        if approval["status"] != "APPROVED":
            raise ApprovalError("APPROVAL_NOT_APPROVED", "Approval is not active")
        if claims.get("capability") != capability:
            raise ApprovalError("CAPABILITY_MISMATCH", "Token is bound to a different capability")
        if claims.get("args_hash") != hash_args(args):
            raise ApprovalError("ARGS_MISMATCH", "Arguments do not match the approved operation")

        try:
            await self.db.consume_nonce(
                nonce=claims["nonce"],
                approval_id=claims["approval_id"],
                token_id=claims["token_id"],
                expires_at=int(claims["expires_at"]),
            )
        except sqlite3.IntegrityError as exc:
            raise ApprovalError("TOKEN_REPLAYED", "Approval token was already used") from exc
        return claims
