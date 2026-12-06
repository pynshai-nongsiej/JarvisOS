from __future__ import annotations

import time

import pytest

from jarvis.security.policy import (
    CapabilityManifest,
    CapabilityRegistry,
    PolicyDecision,
    PolicyEngine,
    Principal,
    RiskLevel,
)
from jarvis.security.tokens import KeyPair, TokenError, TokenIssuer, hash_args


def test_read_only_capabilities_are_allowed() -> None:
    policy = PolicyEngine(CapabilityRegistry.default())
    assert policy.evaluate("system.read_metrics").decision is PolicyDecision.ALLOW
    assert policy.evaluate("file.read").decision is PolicyDecision.ALLOW


def test_unknown_capability_is_denied() -> None:
    policy = PolicyEngine(CapabilityRegistry.default())
    assert policy.evaluate("system.delete_everything").decision is PolicyDecision.DENY


def test_mutating_capability_requires_approval() -> None:
    manifest = CapabilityManifest(
        name="file.move",
        description="Move files",
        risk=RiskLevel.L2,
        scopes=["fs:write"],
        executor="files",
        reversible=True,
    )
    policy = PolicyEngine(CapabilityRegistry([manifest]))
    assert policy.evaluate("file.move").decision is PolicyDecision.REQUIRE_APPROVAL


def test_missing_scope_is_denied() -> None:
    policy = PolicyEngine(CapabilityRegistry.default())
    principal = Principal(id="usr_limited", scopes=frozenset())
    result = policy.decide(principal, "system.read_metrics")
    assert result.decision is PolicyDecision.DENY
    assert "scope" in result.reason.lower()


def test_l3_always_requires_approval() -> None:
    manifest = CapabilityManifest(
        name="system.erase_disk",
        description="Erase a disk",
        risk=RiskLevel.L3,
        scopes=["system:write"],
        executor="system",
    )
    policy = PolicyEngine(CapabilityRegistry([manifest]))
    principal = Principal(id="usr_local", scopes=frozenset(manifest.scopes))
    assert policy.decide(principal, "system.erase_disk").decision is (
        PolicyDecision.REQUIRE_APPROVAL
    )


def test_token_round_trip_and_tamper_detection() -> None:
    issuer = TokenIssuer(KeyPair.generate())
    issued = issuer.issue(
        approval_id="apr_1",
        plan_id="pln_1",
        step_id="stp_1",
        capability="file.move",
        capability_version="1.0.0",
        args_hash=hash_args({"from": "a", "to": "b"}),
        resource_scope=["/srv/project"],
        risk="L2",
        ttl_s=60,
    )
    claims = issuer.verify(issued["token"])
    assert claims["approval_id"] == "apr_1"

    payload_b64, signature_b64 = issued["token"].split(".", 1)
    tampered_payload = ("A" if payload_b64[0] != "A" else "B") + payload_b64[1:]
    with pytest.raises(TokenError):
        issuer.verify(f"{tampered_payload}.{signature_b64}")


def test_expired_token_is_rejected() -> None:
    issuer = TokenIssuer(KeyPair.generate())
    issued = issuer.issue(
        approval_id="apr_1",
        plan_id="pln_1",
        step_id="stp_1",
        capability="file.move",
        capability_version="1.0.0",
        args_hash=hash_args({}),
        resource_scope=[],
        risk="L2",
        ttl_s=-1,
    )
    with pytest.raises(TokenError):
        issuer.verify(issued["token"])


def test_args_hash_is_stable() -> None:
    assert hash_args({"b": 2, "a": 1}) == hash_args({"a": 1, "b": 2})


def test_token_is_not_valid_forever() -> None:
    issuer = TokenIssuer(KeyPair.generate())
    issued = issuer.issue(
        approval_id="apr_1",
        plan_id="pln_1",
        step_id="stp_1",
        capability="file.move",
        capability_version="1.0.0",
        args_hash=hash_args({}),
        resource_scope=[],
        risk="L2",
        ttl_s=1,
    )
    time.sleep(1.1)
    with pytest.raises(TokenError):
        issuer.verify(issued["token"])
