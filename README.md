# JARVIS OS

**Status: Phase 1 — architecture and contracts. No runtime implementation has started.**

JARVIS OS is a research prototype of an **AI-first computing environment**: a system where an
AI orchestration layer is the primary interface between the user, applications, files, system
services, and hardware.

It is not a chatbot with a futuristic skin, and it is not a claim that a complete operating
system has already been built. The project is deliberately split into two tracks:

| Track | What it is | Current state |
|---|---|---|
| **Linux-hosted JARVIS** | A real, runnable AI-first desktop environment on Linux | Architecture only |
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

## Development environment note

The target runtime is **Linux**. Windows developers should use **WSL2** or a Linux virtual
machine for backend, executor, voice, and kernel work. The current Windows host does not yet
have Python, Node.js, or the Linux toolchain installed; those prerequisites are part of the
Phase 1 setup work.

---

## Approval gate

The Phase 1 deliverables are the documents above. Implementation begins only after the project
owner approves the architecture, scope, and Phase 1 plan.
