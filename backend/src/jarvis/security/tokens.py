from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from ..canonical import canonical_json
from ..ids import new_id


class TokenError(Exception):
    pass


def hash_args(args: dict[str, Any]) -> str:
    digest = hashlib.sha256(canonical_json(args).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


@dataclass
class KeyPair:
    private_key: Ed25519PrivateKey
    public_key: Ed25519PublicKey

    @classmethod
    def generate(cls) -> KeyPair:
        private = Ed25519PrivateKey.generate()
        return cls(private, private.public_key())

    def public_bytes(self) -> bytes:
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )


class TokenIssuer:
    def __init__(self, keys: KeyPair, audience: str = "jarvis-executord"):
        self.keys = keys
        self.audience = audience

    def issue(
        self,
        *,
        approval_id: str,
        plan_id: str,
        step_id: str,
        capability: str,
        capability_version: str,
        args_hash: str,
        resource_scope: list[str],
        risk: str,
        ttl_s: int = 300,
    ) -> dict[str, Any]:
        now = int(time.time())
        claims = {
            "v": 1,
            "token_id": new_id("tok"),
            "approval_id": approval_id,
            "plan_id": plan_id,
            "step_id": step_id,
            "capability": capability,
            "capability_version": capability_version,
            "args_hash": args_hash,
            "resource_scope": resource_scope,
            "risk": risk,
            "issued_at": now,
            "expires_at": now + ttl_s,
            "nonce": new_id("nonce"),
            "audience": self.audience,
        }
        payload = canonical_json(claims).encode("utf-8")
        signature = self.keys.private_key.sign(payload)
        return {"claims": claims, "token": f"{_b64encode(payload)}.{_b64encode(signature)}"}

    def verify(self, token: str, *, expected_audience: str | None = None) -> dict[str, Any]:
        try:
            payload_b64, signature_b64 = token.split(".", 1)
            payload = _b64decode(payload_b64)
            signature = _b64decode(signature_b64)
        except (ValueError, TypeError) as exc:
            raise TokenError("Malformed token") from exc
        try:
            self.keys.public_key.verify(signature, payload)
        except InvalidSignature as exc:
            raise TokenError("Invalid token signature") from exc
        try:
            claims = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise TokenError("Invalid token payload") from exc
        if claims.get("audience") != (expected_audience or self.audience):
            raise TokenError("Token audience mismatch")
        if int(claims.get("expires_at", 0)) <= int(time.time()):
            raise TokenError("Token expired")
        return claims
