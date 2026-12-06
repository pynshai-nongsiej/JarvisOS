from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class RiskLevel(StrEnum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"


RISK_ORDER = {RiskLevel.L1: 1, RiskLevel.L2: 2, RiskLevel.L3: 3}


class PolicyDecision(StrEnum):
    ALLOW = "ALLOW"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    DENY = "DENY"


class CapabilityManifest(BaseModel):
    name: str
    version: str = "1.0.0"
    description: str
    risk: RiskLevel
    scopes: list[str] = Field(default_factory=list)
    executor: str
    idempotent: bool = True
    reversible: bool = False
    timeout_ms: int = 10_000
    approval: dict[str, Any] = Field(default_factory=dict)


class CapabilityRegistry:
    def __init__(self, manifests: list[CapabilityManifest]):
        self._items = {manifest.name: manifest for manifest in manifests}

    @classmethod
    def from_directory(cls, path: Path) -> CapabilityRegistry:
        manifests: list[CapabilityManifest] = []
        for file in sorted(path.glob("*.json")):
            data = json.loads(file.read_text(encoding="utf-8"))
            manifests.append(CapabilityManifest.model_validate(data))
        return cls(manifests)

    @classmethod
    def default(cls) -> CapabilityRegistry:
        return cls.from_directory(Path(__file__).parent / "manifests")

    def get(self, name: str) -> CapabilityManifest | None:
        return self._items.get(name)

    def all(self) -> list[CapabilityManifest]:
        return sorted(self._items.values(), key=lambda item: item.name)


@dataclass(slots=True)
class PolicyResult:
    decision: PolicyDecision
    risk: RiskLevel | None
    reason: str


@dataclass(slots=True)
class Principal:
    """The acting identity. Phase 1 has exactly one local user."""

    id: str
    scopes: frozenset[str]


class PolicyEngine:
    """Deterministic policy for Phase 1.

    The LLM never evaluates these rules. L2 and L3 return REQUIRE_APPROVAL; the Phase 1
    orchestrator only executes L1 capabilities because no approval UI is live yet.
    """

    def __init__(self, registry: CapabilityRegistry, max_risk: RiskLevel = RiskLevel.L1):
        self.registry = registry
        self.max_risk = max_risk

    def _local_principal(self) -> Principal:
        scopes = {
            scope for manifest in self.registry.all() for scope in manifest.scopes
        }
        return Principal(id="usr_local", scopes=frozenset(scopes))

    def decide(
        self,
        principal: Principal,
        capability: str,
        args: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> PolicyResult:
        del args, context  # Argument-schema validation arrives with the plan validator.
        manifest = self.registry.get(capability)
        if manifest is None:
            return PolicyResult(PolicyDecision.DENY, None, "Unknown capability")
        missing = sorted(set(manifest.scopes) - principal.scopes)
        if missing:
            return PolicyResult(
                PolicyDecision.DENY,
                manifest.risk,
                f"Principal lacks required scope: {', '.join(missing)}",
            )
        if RISK_ORDER[manifest.risk] > RISK_ORDER[self.max_risk]:
            if manifest.risk == RiskLevel.L1:
                return PolicyResult(PolicyDecision.DENY, manifest.risk, "Risk ceiling exceeded")
            return PolicyResult(
                PolicyDecision.REQUIRE_APPROVAL,
                manifest.risk,
                "Capability exceeds the Phase 1 autonomy ceiling",
            )
        return PolicyResult(PolicyDecision.ALLOW, manifest.risk, "Allowed by Phase 1 policy")

    def evaluate(self, capability: str, context: dict[str, Any] | None = None) -> PolicyResult:
        return self.decide(self._local_principal(), capability, context=context)
