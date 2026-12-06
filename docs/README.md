# JARVIS OS — Documentation

**Project status:** Phase 1, architecture and contracts. No runtime implementation yet.

This directory is the design source of truth. If the implementation and these documents disagree,
either the implementation is wrong or the documents need an approved update. Silent drift is not
acceptable.

---

## Read in this order

1. [01 — Technical Architecture](01-architecture.md) — what the system is and how the pieces fit.
2. [02 — Diagrams](02-diagrams.md) — context, containers, trust boundaries, request flow.
3. [03 — Folder Structure](03-folder-structure.md) — repository layout and ownership.
4. [04 — Technology Stack](04-technology-stack.md) — choices, dependencies, rejected options.
5. [05 — Roadmap](05-roadmap.md) — milestones, exit criteria, risks.
6. [06 — Phase 1 Plan](06-phase-1-plan.md) — the next implementation gate.
7. [07 — Security Model](07-security-model.md) — threats, policy, approvals, sandboxing.
8. [08 — Protocols](08-protocols.md) — API, WebSocket, plans, tools, approvals.
9. [09 — Data Model](09-data-model.md) — entities, retention, deletion.
10. [10 — Kernel Track](10-kernel-track.md) — the separate experimental kernel.
11. [11 — Testing Strategy](11-testing-strategy.md) — how each claim is proven.
12. [12 — Operations](12-operations.md) — install, services, backup, uninstall.
13. [ADRs](adr/README.md) — the decisions behind the architecture.

---

## One-paragraph summary

JARVIS OS is a Linux-hosted, AI-first desktop environment in which a multi-agent control plane
turns natural-language intent into validated plans. The model never touches the OS directly.
Every action goes through typed capabilities, a deterministic policy engine, human approval for
sensitive operations, a separate execution process, and an audit log. The UI is a real control
surface with live telemetry and honest state. A separate minimal x86_64 kernel is a research
track, not part of the first product.

---

## Current phase

**Phase 1A — design:** complete.

**Phase 1B — scaffold:** waiting for approval. It will create the development environment,
repository skeleton, contracts, database, policy skeleton, telemetry walking skeleton, and CI. It
will not build agents or mutations.

See [06-phase-1-plan.md](06-phase-1-plan.md) for the approval checklist.

---

## Status labels used in docs

| Label | Meaning |
|---|---|
| **Design** | Written, reviewed, not implemented |
| **Planned** | In the roadmap, not started |
| **In progress** | Being implemented |
| **Implemented** | Code exists and tests pass |
| **Verified** | Demonstrated on the supported baseline |

No document should use "implemented" for something that has not passed its tests.

---

## Non-negotiable project rules

1. No unrestricted AI shell access.
2. No Level 3 action without explicit human approval.
3. No secrets in prompts, logs, audit records, or source control.
4. No fake success states.
5. No silent memory collection.
6. No AI runtime inside the kernel.
7. No giant code dump; build and test module by module.
8. No claim that a feature works until it is tested and demonstrated.
