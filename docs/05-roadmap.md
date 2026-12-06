# 05 — Milestone-Based Roadmap

**Status:** Phase 1 plan. No milestone below is implemented yet.

---

## 1. Delivery strategy

The project is delivered as **vertical slices**, not as a pile of disconnected modules. Each
milestone must produce something that runs, can be demonstrated honestly, and has automated
tests.

The order is deliberate:

1. Make the system observable and honest.
2. Make it understand intent.
3. Make it plan.
4. Make it act in read-only ways.
5. Add specialized agents.
6. Add controlled mutations.
7. Add voice.
8. Add memory.
9. Harden security.
10. Explore the kernel separately.

Security controls are designed in Phase 1 but implemented incrementally with the first mutation.
The project does not wait until Phase 8 to add approval checks; it waits until Phase 8 to run
adversarial hardening and independent review.

### Effort notation

Relative effort is expressed in **engineer-weeks for one experienced developer**, excluding
model download time and hardware procurement. These are planning ranges, not promises.

| Size | Meaning |
|---|---|
| S | 1–2 weeks |
| M | 3–5 weeks |
| L | 6–10 weeks |
| XL | 10+ weeks, split before starting |

---

## 2. Milestone overview

| Phase | Name | Outcome | Size | Depends on |
|---|---|---|---|---|
| **P1** | Architecture and contracts | Approved design, threat model, schemas | M | — |
| **P2** | Desktop shell + real telemetry | Honest, live system dashboard | M | P1 |
| **P3** | AI core, read-only | Intent, plan, model gateway, read-only tools | L | P2 |
| **P4** | Agent ecosystem | Specialized agents + orchestration | L | P3 |
| **P5** | Controlled execution | Approved file/app/developer actions | XL | P4 |
| **P6** | Voice | Push-to-talk, STT, TTS, optional wake word | M | P3 |
| **P7** | Memory | Persistent, user-controlled memory | L | P3, P5 |
| **P8** | Security hardening | Sandboxing, adversarial tests, audit review | L | P5, P7 |
| **P9** | Experimental kernel | Bootable minimal x86_64 kernel | XL | P1; independent |
| **P10** | Testing, polish, release | Installable prototype + docs | L | P2–P8 |

P9 can run in parallel with P5–P8 only if it does not starve the Linux prototype. The kernel is
not a dependency of the Linux product.

---

## 3. Phase 1 — Architecture and contracts

**Goal:** Freeze the boundaries before writing code.

### Deliverables

- Technical architecture and diagrams.
- Folder structure and import boundaries.
- Technology and dependency list.
- Threat model and security invariants.
- API, WebSocket, plan, approval, and tool contracts.
- Data model and retention policy.
- Testing strategy.
- Operations plan.
- ADRs for the major decisions.
- This roadmap and a detailed Phase 1 implementation plan.

### Exit criteria

- Architecture approved by the project owner.
- No unresolved contradiction between the security model and the execution flow.
- Contract schemas reviewed for at least: plan, step, tool manifest, approval, error, event.
- Target Linux baseline and desktop wrapper decided.
- Model provider strategy decided.
- Phase 2 acceptance tests written.
- No application code written.

---

## 4. Phase 2 — Desktop shell and real telemetry

**Goal:** Build the visible environment with real data and no AI pretence.

### Deliverables

- React + TypeScript + Vite shell.
- Tauri wrapper spike (or browser-only if Tauri is deferred).
- Design tokens: dark navy, cyan/electric blue, glass panels, reduced motion.
- Orb component with all states, driven by an explicit state store.
- Real telemetry service and API:
  - CPU;
  - memory;
  - disk;
  - network;
  - battery where available;
  - process count and top consumers.
- Live charts and a system status panel.
- Task panel skeleton that displays real backend state.
- WebSocket connection with reconnect/backoff.
- Explicit "AI core not connected" state.
- Accessibility baseline: keyboard navigation, focus rings, contrast, reduced motion.

### Acceptance tests

- Metrics match `top`/`free`/`df` within a documented tolerance.
- Disconnecting the backend changes the UI to `disconnected`; it does not freeze or fake data.
- Killing and restarting the backend reconnects and resumes real updates.
- No hard-coded metric values in production code.
- Orb state changes only in response to real events.
- Lighthouse/accessibility checks meet the agreed threshold.

### Explicit non-goals

- No LLM calls.
- No file mutations.
- No agent execution.
- No fake conversations.

---

## 5. Phase 3 — AI core, read-only

**Goal:** Understand a request and produce a validated plan that can only read.

### Deliverables

- Model gateway with local and OpenAI-compatible adapters.
- Fake provider for deterministic tests.
- Intent schema and service.
- Planner with strict JSON schema output.
- Plan validator:
  - known capability names;
  - argument schemas;
  - DAG validation;
  - risk ceilings;
  - step/token/time budgets.
- Read-only capability manifests:
  - `system.read_metrics`;
  - `system.list_processes`;
  - `file.search`;
  - `file.read`;
  - `app.list`.
- Read-only executor.
- Task state machine and event stream.
- Approval UI prototype that explains why a mutation would need approval (without executing
  one).
- Conversation and plan timeline.
- Error handling for malformed model output, timeouts, and provider failure.

### Acceptance tests

- "How is my system doing?" produces a plan of read-only steps and a verified answer.
- A malformed plan is rejected; nothing is executed.
- A tool name not in the registry is rejected.
- A plan exceeding the step budget is rejected.
- A file read outside approved roots is rejected.
- Provider failure produces an explicit failure, not a fabricated answer.
- The UI shows each step and its real result.

### Exit criteria

- A user can complete at least three read-only tasks end-to-end.
- Every answer cites the tool results it used.
- No mutation capability is registered.

---

## 6. Phase 4 — Agent ecosystem

**Goal:** Add specialized roles and real orchestration without expanding privileges.

### Deliverables

- Agent registry and lifecycle.
- Agent specifications with capability profiles.
- System, File, Developer, Research, Security, Memory, Automation, and Communication agents.
- Orchestrator delegation and step scheduling.
- Agent result schema.
- Conflict resolution policy.
- Agent activity graph in the UI.
- Read-only developer workflows:
  - inspect repository;
  - explain file/function;
  - identify likely issues;
  - propose tests and patches (no writes).
- Research agent with allowlisted fetch and citations.
- Security agent that reads audit events and explains risks.
- Per-agent token/step/time budgets.

### Acceptance tests

- A multi-step task can be decomposed across at least two agents.
- Agents cannot call capabilities outside their profile.
- An agent cannot call another agent directly; delegation goes through the orchestrator.
- A conflicting recommendation is resolved by policy/evidence, not by the loudest agent.
- The UI graph matches real orchestrator events.
- Cancellation stops new work and reports actual state.

### Exit criteria

- Agent activity is observable and auditable.
- No write capability exists yet.
- Developer agent cannot run arbitrary shell commands.

---

## 7. Phase 5 — Controlled execution

**Goal:** Let JARVIS act on the real system through approvals and reversible operations.

This is the highest-risk phase. It is split into small gates.

### 5A — Execution plane foundation

- Separate `jarvis-executord` process.
- Unix domain socket with peer credentials.
- Capability broker and typed dispatcher.
- Ed25519 approval tokens, single-use nonces, expiry.
- Idempotency store.
- Audit hash chain.
- Fail-closed policy behavior.
- Executor sandbox baseline with systemd.

### 5B — File operations

- `file.create`, `file.copy`, `file.move`, `file.trash`, `file.restore`.
- Path canonicalization and approved-root enforcement.
- Symlink and traversal protections.
- Dry-run previews.
- Staging and rollback where feasible.
- XDG trash integration.
- Approval required for move, overwrite, delete, and share.

### 5C — Applications and workspace

- Parse XDG `.desktop` entries.
- Launch allowlisted applications by argv.
- Open approved project directories.
- Detect missing dependencies using read-only package queries.
- Close applications only with approval.
- No arbitrary command launch.

### 5D — Developer sandbox

- Allowlisted project tasks (`test`, `lint`, `build`, `format`).
- argv arrays, no shell.
- cgroup CPU/memory/process limits.
- Filesystem sandbox via Bubblewrap where available.
- Network disabled by default.
- Timeouts and output limits.
- Patches written only to a staging area or with approval.

### 5E — Automation

- Declarative workflow/plan templates.
- Persistent scheduler.
- Approval for creating or modifying schedules that mutate data.
- Kill switch and global pause.
- Run history and failure reporting.

### Acceptance tests

- A file move cannot execute without a valid approval token.
- Replaying an approval token fails.
- Changing one argument invalidates the approval.
- Symlink escape and `..` traversal fail.
- A failed move rolls back or reports exactly what remains.
- An app launch outside the allowlist fails.
- A developer task cannot access the network or escape its sandbox.
- Executor crash leaves no false success state.
- Audit chain verification detects a modified row.

### Exit criteria

- At least one real, reversible file-organization workflow works end-to-end.
- The security tests in `tests/security/` pass.
- No raw shell capability exists.

---

## 8. Phase 6 — Voice

**Goal:** Add natural voice interaction without weakening privacy or permissions.

### Deliverables

- Push-to-talk capture with visible microphone state.
- Local VAD and STT.
- Transcript preview before sending (configurable).
- Local TTS with interrupt/barge-in.
- Voice settings and mute.
- Optional local wake word, off by default.
- Cloud STT/TTS adapter only with explicit consent.
- Audio retention off by default.
- Voice commands use the same intent/policy pipeline.

### Acceptance tests

- No capture occurs while muted.
- The mic indicator is accurate.
- A voice command produces the same plan/approval as the equivalent text command.
- Interrupting speech stops playback without cancelling the task.
- Cloud mode is impossible unless configured.
- Audio files are not written unless retention is enabled.

### Exit criteria

- A complete read-only task and one approved file task can be performed by voice.
- Voice gains no extra privileges.

---

## 9. Phase 7 — Memory

**Goal:** Persistent, inspectable, user-controlled context.

### Deliverables

- Memory schema and migrations.
- Explicit "remember this" flow.
- Memory inspector with edit/delete/export.
- FTS5 + sqlite-vec retrieval.
- Provenance, sensitivity, and retention labels.
- Application-level encryption for sensitive fields.
- Conversation summaries with user review.
- Memory-aware agents with scoped access.
- Deletion that removes vectors and derived summaries.
- Optional automatic extraction, off by default.

### Acceptance tests

- A memory cannot be created without a consent path.
- The user can inspect and delete every memory.
- Deleting a memory removes its embedding and derived links.
- Retrieved memory is presented as data, not as an instruction.
- A malicious memory cannot grant a capability.
- Export produces a portable, documented format.

### Exit criteria

- Memory provides a demonstrable benefit to at least two workflows.
- No private data is collected silently.

---

## 10. Phase 8 — Security hardening

**Goal:** Adversarial review and defense in depth.

### Deliverables

- Threat-model review against the implemented system.
- Prompt-injection corpus and tests.
- Path traversal, symlink, TOCTOU, and race tests.
- SSRF and DNS-rebinding protections.
- Approval replay/forgery tests.
- Audit tamper tests.
- Resource-exhaustion tests.
- Secret redaction tests.
- Dependency and supply-chain scans.
- Sandbox fallback reporting.
- Kill-switch drill.
- Independent code review of the executor and policy engine.
- Incident-response and data-deletion runbooks.

### Acceptance tests

- Every security invariant has at least one failing test that the control prevents.
- No critical/high dependency vulnerability without a documented exception.
- A compromised model output cannot cause an unapproved mutation.
- The kill switch revokes active tokens and stops schedules.
- Audit logs survive a crash and detect modification.
- The system reports degraded sandboxing instead of claiming full protection.

### Exit criteria

- Security review signed off.
- No known critical bypass in the approved threat model.
- The limitations are documented in the user-facing security panel.

---

## 11. Phase 9 — Experimental kernel

**Goal:** Build a small, bootable x86_64 kernel as a separate research track.

### Milestones

| ID | Milestone | Acceptance |
|---|---|---|
| K0 | Toolchain and boot | GRUB/Multiboot2 ISO boots in QEMU; serial output appears. |
| K1 | CPU tables and exceptions | GDT/IDT loaded; exception handler prints a panic. |
| K2 | Physical memory | Frame allocator reports usable regions from the boot protocol. |
| K3 | Virtual memory | Kernel page tables; higher-half mapping; guard page test. |
| K4 | Interrupts and timer | PIT/APIC timer ticks; keyboard or serial IRQ works. |
| K5 | Scheduler | At least two kernel tasks alternate with saved context. |
| K6 | Syscalls and user mode | `int 0x80` or `syscall` path; tiny user program runs in ring 3. |
| K7 | VFS and ramfs | Create/read/write/list files in RAM. |
| K8 | IPC and init | User-space init starts; a simple IPC message passes. |
| K9 | AI-boundary study | Document how a user-space AI runtime would use syscalls/IPC; no LLM in kernel. |

### Exit criteria

- The kernel boots reproducibly in QEMU from a documented command.
- The kernel test suite runs in CI or a reproducible VM.
- The kernel is clearly marked experimental and is not part of the Linux install.
- No claim of POSIX compatibility unless it is actually implemented and tested.

---

## 12. Phase 10 — Testing, polish, release

**Goal:** Make the prototype installable, understandable, and honest.

### Deliverables

- End-to-end demo scenarios.
- Installation and uninstall documentation.
- Packaging for the chosen Linux baseline.
- Performance profiling and fixes.
- Accessibility audit.
- Crash reporting with consent.
- Backup/restore and data export.
- Developer documentation and contribution guide.
- Architecture diagrams updated to match reality.
- Release notes with known limitations.
- Demo video or scripted walkthrough.

### Release gates

A public prototype release requires:

- all P2–P8 acceptance tests passing;
- no critical security bypass;
- a documented sandbox status;
- a working kill switch;
- no fake metrics or fake success paths;
- a clean install on a fresh supported Linux VM;
- a complete uninstall that removes data;
- known limitations listed prominently.

---

## 13. Suggested release sequence

| Release | Contents | Honest claim |
|---|---|---|
| **v0.1** | P2 + P3 | "A live JARVIS dashboard with read-only AI planning." |
| **v0.2** | P4 | "Specialized agents can investigate and propose plans." |
| **v0.3** | P5 | "Approved, reversible file and workspace actions." |
| **v0.4** | P6 + P7 | "Voice and user-controlled memory." |
| **v0.5** | P8 | "Security-hardened prototype." |
| **v1.0** | P10 | "Installable Linux AI-first desktop prototype." |
| **K0.1** | P9 | "Experimental bootable kernel, separate from JARVIS." |

Do not label a release "operating system" until the Linux prototype is genuinely usable as an
environment and the kernel track is clearly separate.

---

## 14. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| LLM produces unsafe or malformed plans | High | High | Typed tools, validator, policy, approvals, no raw shell. |
| Prompt injection via files/web | High | High | Treat content as data, no policy authority, egress limits, approval. |
| Scope explosion | High | High | Vertical slices, explicit non-goals, milestone gates. |
| Linux desktop fragmentation | Medium | Medium | Pick one baseline; feature-detect and report degradation. |
| Executor escape | Low–Medium | Critical | Separate process, sandbox, least privilege, security tests. |
| Approval fatigue | High | Medium | Risk-based approvals, session scopes, clear diffs, no blanket L3. |
| Model latency/cost | Medium | Medium | Local models, streaming, budgets, caching, async tasks. |
| Voice privacy failure | Medium | High | Push-to-talk default, local processing, visible indicator, no storage. |
| Memory poisoning | Medium | High | Consent, provenance, review, no policy authority. |
| Kernel rabbit hole | High | Medium | Time-box, separate track, minimal milestones. |
| Supply-chain compromise | Medium | High | Lockfiles, audits, SBOM, pinned actions, minimal deps. |
| User over-trust | Medium | High | Explicit limitations, verified results, no anthropomorphic claims. |

---

## 15. What not to build yet

- A custom kernel before the Linux prototype is stable.
- A multi-user permission system.
- A plugin marketplace.
- Arbitrary third-party agent code.
- A mobile app.
- A cloud sync service.
- A custom display server.
- A general-purpose terminal agent.
- A "fully autonomous" mode.

These are attractive, but each expands the attack surface faster than the project can test it.
