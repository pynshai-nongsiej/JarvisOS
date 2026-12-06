# Architecture Decision Records

**Status:** Phase 1 proposed decisions. Each ADR records the context, decision, and consequences.
A decision can be changed, but only with a new ADR and a migration plan.

| ADR | Decision | Status |
|---|---|---|
| [0001](#adr-0001--linux-first-kernel-separate) | Linux-first prototype; kernel is a separate track | Proposed |
| [0002](#adr-0002--model-proposes-policy-decides-executor-acts) | Model proposes, policy decides, executor acts | Proposed |
| [0003](#adr-0003--typed-capabilities-no-raw-shell) | Typed capabilities, no raw shell | Proposed |
| [0004](#adr-0004--deterministic-custom-orchestrator) | Deterministic custom orchestrator | Proposed |
| [0005](#adr-0005--sqlite--fts5--sqlite-vec) | SQLite + FTS5 + sqlite-vec | Proposed |
| [0006](#adr-0006--local-first-voice) | Local-first voice, push-to-talk default | Proposed |
| [0007](#adr-0007--tauri--react-shell) | Tauri + React shell, browser-first development | Proposed |
| [0008](#adr-0008--signed-single-use-approval-tokens) | Signed single-use approval tokens | Proposed |
| [0009](#adr-0009--agents-are-roles-not-privilege-boundaries) | Agents are roles; the executor is the privilege boundary | Proposed |
| [0010](#adr-0010--no-llm-in-the-kernel) | No LLM in the kernel | Proposed |
| [0011](#adr-0011--single-user-v1) | Single-user v1; multi-user deferred | Proposed |
| [0012](#adr-0012--fail-closed-for-mutations) | Fail closed for mutations | Proposed |

---

## ADR 0001 — Linux first, kernel separate

**Context**

The project aims at an AI-first operating environment, but building a kernel and an AI runtime
at the same time would produce two unfinished systems. A modern LLM also needs a real runtime,
drivers, memory, and usually networking or local inference support.

**Decision**

Build the usable product on Linux first. Develop a minimal experimental kernel as a separate
track, with its own build and test pipeline. Do not put the LLM in the kernel.

**Consequences**

- The Linux prototype can deliver real value early.
- Security work can focus on the AI and executor boundaries.
- The kernel remains honest and small.
- The two tracks must not share a release claim until both are genuinely ready.
- Some OS-level integration is delegated to Linux; that is acceptable for v1.

---

## ADR 0002 — Model proposes, policy decides, executor acts

**Context**

LLMs are probabilistic and can be manipulated by untrusted content. Giving them direct tool or
shell access makes prompt injection equivalent to code execution.

**Decision**

The LLM produces structured proposals. A deterministic validator and policy engine decide
whether an action is allowed. A separate executor performs the action only with a valid
capability grant. A human approves sensitive operations.

**Consequences**

- The model cannot approve its own actions.
- Every action has a typed contract and an audit record.
- Some tasks require an extra round trip for validation/approval.
- The policy path must remain small and testable.
- The UI must explain denials clearly.

---

## ADR 0003 — Typed capabilities, no raw shell

**Context**

A general shell is the simplest way to give an agent power, and the easiest way to lose control.
Shell strings are hard to validate, quote, sandbox, and audit.

**Decision**

Expose typed capabilities with JSON Schemas, scopes, risk levels, timeouts, and idempotency.
Executors use argv arrays and never interpolate user or model text into a shell. Developer tasks
run allowlisted commands in a sandbox.

**Consequences**

- More work to add each capability.
- Better validation, auditability, and testability.
- Some workflows require a user-run terminal instead of an AI-run command.
- Capability manifests become a reviewed security surface.

---

## ADR 0004 — Deterministic custom orchestrator

**Context**

Agent frameworks accelerate prototypes but can hide prompts, retries, tool calls, and state.
The project needs explicit control for security and audit.

**Decision**

Build a small orchestrator state machine with a provider adapter. Use strict schemas, bounded
steps, explicit retries, cancellation, and rollback. Do not use a framework for the policy path.

**Consequences**

- More initial engineering.
- Clear state and logs.
- Easier security review.
- Provider independence.
- Framework experiments can happen outside the critical path.

---

## ADR 0005 — SQLite + FTS5 + sqlite-vec

**Context**

The target is a single-user desktop. A database server adds installation, backup, and privacy
complexity. Semantic retrieval is required later.

**Decision**

Use SQLite in WAL mode, FTS5 for keyword search, and sqlite-vec for local vectors. Keep the
repository layer abstract enough to migrate to PostgreSQL/pgvector later.

**Consequences**

- Zero-admin local storage.
- Easy backup and uninstall.
- Local-first privacy.
- Some extension packaging and concurrency limits.
- Multi-user/server deployment needs a future migration.

---

## ADR 0006 — Local-first voice

**Context**

Voice is a core interface, but cloud speech services create privacy and dependency risks.

**Decision**

Use local STT/TTS by default. Push-to-talk is the default. Wake word is opt-in and local. Cloud
providers require explicit configuration and consent. Audio is not stored by default.

**Consequences**

- Larger local model downloads and CPU/GPU use.
- Better privacy and offline behavior.
- Some languages/accents may have lower quality until a better local model is chosen.
- The UI must show microphone state accurately.

---

## ADR 0007 — Tauri + React shell

**Context**

The desktop shell needs a futuristic UI and controlled access to local services. Electron is
familiar but carries a large default surface; a browser-only build is easiest for development.

**Decision**

Use React + TypeScript + Vite as the frontend. Package with Tauri 2 for the desktop, with a
browser-first development mode. The shell talks only to the local API/WS, never directly to the
executor.

**Consequences**

- Smaller desktop binary and explicit IPC capabilities.
- Rust toolchain required for packaging.
- Browser mode remains the fastest UI loop.
- Tauri allowlist must be reviewed as part of security.

---

## ADR 0008 — Signed single-use approval tokens

**Context**

An approval must be bound to the exact operation, not to a vague "yes" that could be replayed or
reused for different arguments.

**Decision**

The policy service issues Ed25519-signed, single-use, expiring tokens bound to plan, step,
capability, args hash, resource scope, audience, and nonce. The executor verifies and consumes
the nonce.

**Consequences**

- Strong binding and replay resistance.
- Key management is required.
- Clock skew and expiry must be handled.
- Pending approvals expire and may need re-approval.
- L3 actions can never be blanket-approved.

---

## ADR 0009 — Agents are roles, not privilege boundaries

**Context**

"Independent agents" can mean separate processes, separate users, or separate prompts. The
security boundary must be explicit.

**Decision**

In v1, agents are isolated logical roles inside the control plane with scoped context and
capability profiles. The real privilege boundary is the separate executor and policy engine.
Process-per-agent isolation can be added later if justified.

**Consequences**

- Simpler orchestration and lower overhead.
- A control-plane compromise can affect all agents, so it must not have OS mutation access.
- The executor remains the enforcement point.
- Future per-agent sandboxing can be added without changing the tool contracts.

---

## ADR 0010 — No LLM in the kernel

**Context**

The phrase "AI operating system" can imply running a model in kernel space. That is technically
and security-wise inappropriate for this project.

**Decision**

The kernel provides mechanisms: memory, scheduling, syscalls, IPC, files, and drivers. The AI
runtime is a user-space service. Model inference, policy, and tools stay above the kernel.

**Consequences**

- The kernel stays small and testable.
- The AI can use normal user-space libraries and providers.
- The "AI-first" claim is about the interaction layer, not ring 0.
- Future integration is a syscall/IPC design problem.

---

## ADR 0011 — Single-user v1

**Context**

Multi-user isolation adds authentication, per-user data, per-user policy, and significant
security surface. The first goal is a personal desktop environment.

**Decision**

Design for one local user. Keep `user_id` in the schema and avoid hard-coding singleton assumptions
in APIs, but do not claim multi-tenant security.

**Consequences**

- Faster path to a usable prototype.
- Clearer permissions and data model.
- Multi-user support requires a future ADR, schema work, and a security review.

---

## ADR 0012 — Fail closed for mutations

**Context**

If policy, audit, or approval state is unavailable, continuing could allow an unlogged or
unauthorized change.

**Decision**

Read-only operations may degrade with an explicit warning if configured. Mutations fail closed
when policy, audit, token verification, or approval state is unavailable.

**Consequences**

- JARVIS may refuse to act during an outage.
- No silent bypass.
- The UI must explain the failure and recovery path.
- Availability is secondary to integrity for mutations.

---

## ADR template

```markdown
# ADR NNNN — Title

**Status:** Proposed | Accepted | Superseded by ADR-XXXX | Rejected
**Date:** YYYY-MM-DD

## Context
What problem are we solving? What constraints apply?

## Decision
What are we doing?

## Consequences
What becomes easier? What becomes harder? What must be tested?

## Alternatives considered
What else was considered, and why was it rejected?
```
