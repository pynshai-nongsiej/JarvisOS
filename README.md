# JARVIS OS

**Status: Phase 1B — working read-only scaffold. The control plane, execution plane, versioned
contracts, and desktop shell run and are tested. AI planning and system mutations are not
implemented.**

JARVIS OS is a research prototype of an **AI-first computing environment**: a system where an
AI orchestration layer is the primary interface between the user, applications, files, system
services, and hardware.

It is not a chatbot with a futuristic skin, and it is not a claim that a complete operating
system has already been built. The project is deliberately split into two tracks:

| Track | What it is | Current state |
|---|---|---|
| **Linux-hosted JARVIS** | A real, runnable AI-first desktop environment on Linux | Phase 1B read-only walking skeleton |
| **Experimental kernel** | A separate minimal x86_64 kernel used to study the OS boundary | Design only |
| **Future integration** | Running an AI runtime as a user-space service above a custom kernel | Research question, not promised |

The Linux prototype must be useful and honest before the kernel track begins.

---

## The invariant that shapes the whole design

> **The model may propose. The policy engine decides. The executor acts. The audit log records.**

The language model never receives an unrestricted shell. It never receives raw credentials. It
cannot approve its own actions. Every operating-system mutation passes through a typed
capability, a deterministic policy check, and—when required—a human approval bound to the exact
operation.

This is the difference between an AI desktop assistant and an AI-first operating environment.

---

## What "AI-first" means here

- **Voice and natural language are first-class inputs**, not add-ons.
- **Intent becomes a plan**, and plans are validated before execution.
- **Specialized agents** handle system, files, development, research, automation, security,
  memory, and communication tasks.
- **The AI has context**: session state, approved preferences, task history, and semantic
  memory.
- **The AI can act**, but only through controlled tools with explicit permission boundaries.
- **The system tells the truth**: a failed action is reported as failed, never as a success.
- **The user stays in control**: memory is inspectable, voice can be muted, agents can be
  stopped, and sensitive actions require approval.

---

## Planned experience

A user should eventually be able to say:

- "Good morning, JARVIS. What do I have scheduled today?"
- "Find my project files and propose an organization plan."
- "Analyze this repository and identify likely bugs."
- "Prepare my development workspace."
- "Monitor system performance and explain anything unusual."
- "I need to study operating systems. Build me a learning plan."

JARVIS responds with a plan, shows what it intends to do, asks for approval where necessary,
executes through controlled tools, and reports verified results.

---

## Repository documents

| Document | Purpose |
|---|---|
| [docs/01-architecture.md](docs/01-architecture.md) | Technical architecture, layers, components, execution model |
| [docs/02-diagrams.md](docs/02-diagrams.md) | Context, container, trust-boundary, sequence, and kernel diagrams |
| [docs/03-folder-structure.md](docs/03-folder-structure.md) | Complete planned repository layout |
| [docs/04-technology-stack.md](docs/04-technology-stack.md) | Technology choices, dependency list, alternatives |
| [docs/05-roadmap.md](docs/05-roadmap.md) | Milestone-based delivery plan and exit criteria |
| [docs/06-phase-1-plan.md](docs/06-phase-1-plan.md) | Detailed Phase 1 work packages and approval gate |
| [docs/07-security-model.md](docs/07-security-model.md) | Threat model, policy model, sandboxing, audit, secrets |
| [docs/08-protocols.md](docs/08-protocols.md) | API, WebSocket, plan, approval, and executor contracts |
| [docs/09-data-model.md](docs/09-data-model.md) | Persistent entities, relationships, retention, memory |
| [docs/10-kernel-track.md](docs/10-kernel-track.md) | Separate experimental kernel scope and milestones |
| [docs/11-testing-strategy.md](docs/11-testing-strategy.md) | Unit, contract, integration, security, and kernel tests |
| [docs/12-operations.md](docs/12-operations.md) | Installation, services, configuration, backup, uninstall |
| [docs/adr/README.md](docs/adr/README.md) | Architecture decision records |

---

## Non-negotiable rules

1. **No unrestricted AI shell access.**
2. **No Level 3 action without explicit human approval.**
3. **No secrets in prompts, logs, audit records, or source control.**
4. **No fake success states.** If a tool fails, the user sees the failure.
5. **No silent memory collection.** Memory capture is opt-in and user-editable.
6. **No AI runtime inside the kernel.** The kernel exposes services; the AI runs above them.
7. **No giant code dump.** The project is built and tested module by module.
8. **No claim that a feature works until it has an automated test and a real demonstration.**

---

## Current implementation (Phase 1B)

This is a working skeleton, not a demo with invented data. Everything below is exercised by tests
or was verified against a running instance.

### What works

- **Read-only execution plane** (`executor/`): a separate Python process that speaks JSON Lines
  over stdio and exposes only four capabilities: `system.read_metrics`,
  `system.list_processes`, `file.search`, and `file.read`. It enforces approved roots, rejects
  traversal, symlink escapes, NUL bytes, binary files, and oversized reads.
- **Control plane** (`backend/`): FastAPI service with typed settings, SQLite WAL storage,
  hash-chained audit log, deterministic policy engine, Ed25519 approval-token issuer, telemetry
  sampler, task/plan/step state machine, kill switch, and a one-time-ticket WebSocket event stream.
- **Versioned contracts** (`contracts/`): fourteen v1 JSON Schemas with one valid and one invalid
  fixture each, validated by both Python (`jsonschema`) and TypeScript (`ajv`).
- **Desktop shell** (`frontend/`): React + TypeScript + Vite console showing live host telemetry,
  agents, capabilities, task plans, audit events, and security posture. It renders an explicit
  disconnected state rather than fake values.
- **Task flow**: `POST /api/v1/sessions/{id}/system-snapshot` creates a task, plan, and two L1
  steps, runs them through policy and the executor, persists results, and appends audit events.
  The UI's `/status` control triggers the same flow.
- **Verification**: `uv run pytest` covers paths, executor dispatch, policy, tokens, redaction,
  audit tamper detection, API behavior, and contracts. `npm test` validates the same fixtures in
  TypeScript. The audit chain verifies end to end.

### What does not exist yet

- No language-model planner, intent service, agent reasoning, or natural-language responses.
  The UI states `AI core: not configured` and the API returns `ai_core: not_configured`.
- No mutation capabilities, approval UI, memory store, voice input, app control, or schedules.
- No OS-level sandbox around the executor; it is a process boundary with path restrictions only.
- No kernel code. The kernel remains a separate research track in
  [docs/10-kernel-track.md](docs/10-kernel-track.md).

### Quick start

```bash
# 1. Python dependencies (uv 0.13+)
uv sync --all-packages

# 2. Run the control plane (starts the read-only executor as a child process)
JARVIS_ALLOWED_ROOTS="$HOME" uv run python -m jarvis

# 3. In another terminal, run the desktop shell
cd frontend
npm install
npm run dev
# open http://127.0.0.1:5173
```

Run the checks:

```bash
uv run ruff check backend executor tests
uv run pytest -q
cd frontend && npm run typecheck && npm test && npm run build
```

### Development environment note

The target runtime is **Linux**. The current development host is Windows, which is sufficient for
the read-only Python scaffold and browser frontend. WSL2 or a Linux VM is required before adding
Linux service integration, system mutations, sandboxing, voice, or the kernel track. The Windows
run was used to verify the walking skeleton and may not represent the final deployment.

---

## Approval gate

Phase 1B was implemented against the approved architecture and plan. The next gate is Phase 2:
the AI core and plan validation. That work should not start until the contracts and read-only
boundary in this repository are reviewed.
