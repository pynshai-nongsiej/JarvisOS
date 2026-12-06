# 01 — Technical Architecture

**Status:** Phase 1 design. Nothing in this document has been implemented yet.

---

## 1. Scope

JARVIS OS is an experimental AI-first computing environment. The first deliverable is a
Linux-hosted prototype that behaves like an operating environment:

- the AI is the primary command interface;
- agents can inspect and act on the system through controlled tools;
- the desktop visualizes state, tasks, agents, and system health;
- voice input and speech output are supported;
- memory persists with explicit user control;
- security policy is enforced by code, not by prompt instructions.

The second deliverable is a small, separate, bootable x86_64 kernel used to study how a future
AI runtime could sit above a stable system-call and service boundary. It is not required for
the Linux prototype to be useful.

### Non-goals for the first release

- Replacing the Linux kernel or desktop stack.
- Running an LLM inside a custom kernel.
- Giving agents root, unrestricted shell, or arbitrary network access.
- Supporting every Linux distribution and desktop environment at once.
- Autonomous, unattended execution of sensitive operations.
- Claiming production-grade isolation before it has been tested.

---

## 2. Design goals

| Goal | Consequence |
|---|---|
| AI-first interaction | Voice, natural language, and intent-driven plans are core interfaces. |
| Real system control | Tools interact with real files, processes, applications, and metrics. |
| Least privilege | Each agent has a narrow capability profile. |
| Human authority | Sensitive operations require exact, expiring approval. |
| Auditability | Every tool invocation and policy decision is recorded. |
| Honest state | The UI reflects actual task and system state, never simulated success. |
| Local-first privacy | Memory and voice data stay local by default; cloud use is opt-in. |
| Provider independence | The model gateway supports local and remote providers. |
| Reversible-by-default | Mutations should have dry-run, staging, or rollback where feasible. |
| Incremental delivery | Each milestone is a working vertical slice with tests. |

---

## 3. Architectural principles

### 3.1 The model is an advisor, not an authority

The LLM produces structured proposals. It cannot mint approvals, change policy, read secrets,
or directly invoke an executor. A deterministic validator and policy engine decide whether a
proposal is legal.

### 3.2 One controlled write path

Every mutation follows the same path:

```text
Agent proposal
  -> typed ToolCall
  -> schema validation
  -> capability and scope check
  -> risk classification
  -> human approval when required
  -> signed, single-use capability token
  -> executor verification
  -> execution
  -> result validation
  -> audit record
```

There is no second path for "trusted" agents.

### 3.3 Typed capabilities instead of shell strings

Tools accept JSON arguments validated by a schema. Executors use argument arrays, not shell
interpolation. A developer agent may run allowlisted build/test commands in a sandbox; it does
not get a general-purpose terminal.

### 3.4 Trust boundaries are explicit

Retrieved documents, web pages, source code comments, and model output are **untrusted data**.
They can inform a plan, but they cannot grant capabilities or override policy. Prompt injection
is treated as a security problem, not a prompt-engineering problem.

### 3.5 State machines, not unbounded agent loops

Tasks and plans have explicit states and step limits. Agents cannot recursively spawn unlimited
sub-agents or retry forever. Every retry, cancellation, and rollback is visible.

### 3.6 Local-first, cloud-optional

System metrics, memory, transcripts, and credentials remain on the device by default. Remote
model calls are a configured provider choice and are subject to redaction and user consent.

### 3.7 Separate the AI runtime from the OS

The kernel never contains an LLM. In the Linux prototype, the AI runtime is a user-space
service. In the kernel experiment, the AI runtime remains a future user-space concept above a
stable syscall/IPC boundary.

---

## 4. System context

```mermaid
flowchart LR
    U["User<br/>voice, text, GUI"] --> SHELL["JARVIS Desktop Shell<br/>React + Tauri"]
    SHELL -->|"local API + WebSocket"| CORE["JARVIS Control Plane<br/>intent, planning, agents, memory"]
    CORE -->|"structured model calls"| MODEL["Model Gateway<br/>local or remote LLM"]
    CORE -->|"signed capability requests"| EXEC["JARVIS Execution Plane<br/>typed OS tools"]
    EXEC -->|"read and controlled writes"| LINUX["Linux Host<br/>procfs, files, apps, D-Bus, cgroups"]
    CORE --> STORE[("Local Store<br/>SQLite + FTS5 + vectors")]
    CORE --> AUDIT[("Audit Log<br/>append-only, hash-chained")]
    EXEC --> AUDIT
    EXEC -->|"allowlisted, consent-based"| NET["External Sources"]
    KERNEL["Experimental Kernel<br/>separate milestone"] -.->|"future syscall/service boundary"| CORE
```

The **control plane** reasons and plans. The **execution plane** touches the operating system.
The **trust plane** decides whether an action is allowed. The **presentation plane** shows the
truth. The **observation plane** collects real telemetry.

---

## 5. Container view

```mermaid
flowchart TB
    subgraph PRES["Presentation Plane"]
        UI["Desktop Shell<br/>React, TypeScript, Three.js"]
        VOICEUI["Voice Controls<br/>mic state, wake word, mute"]
    end

    subgraph CONTROL["Control Plane — jarvisd"]
        API["API + WebSocket Gateway"]
        SESSION["Session and Context Service"]
        INTENT["Intent Service"]
        PLANNER["Planner + Plan Validator"]
        ORCH["Orchestrator State Machine"]
        AGENTS["Agent Runtime"]
        MEMORY["Memory Service"]
        LLMGW["Model Gateway"]
        TELEMETRY["Telemetry Service"]
    end

    subgraph TRUST["Trust Plane"]
        POLICY["Policy + Approval Service"]
        TOKENS["Capability Token Issuer"]
        AUDIT["Audit Service"]
        SECRETS["Secret Provider<br/>OS keyring"]
    end

    subgraph EXECUTION["Execution Plane — jarvis-executord"]
        BROKER["Capability Broker"]
        SYSX["System Executor"]
        FILEX["File Executor"]
        APPX["Application Executor"]
        DEVX["Developer Sandbox"]
        NETX["Network Executor"]
        SCHEDX["Scheduler Executor"]
    end

    subgraph DATA["Persistence"]
        DB[("SQLite<br/>WAL, FTS5, sqlite-vec")]
        LOGS[("Audit + structured logs")]
    end

    UI --> API
    VOICEUI --> API
    API --> SESSION
    SESSION --> INTENT
    INTENT --> PLANNER
    PLANNER --> ORCH
    ORCH --> AGENTS
    ORCH --> MEMORY
    AGENTS --> LLMGW
    ORCH --> LLMGW
    ORCH --> POLICY
    POLICY --> TOKENS
    ORCH -->|"approved step"| BROKER
    BROKER --> SYSX
    BROKER --> FILEX
    BROKER --> APPX
    BROKER --> DEVX
    BROKER --> NETX
    BROKER --> SCHEDX
    SYSX --> LINUX["Linux host interfaces"]
    FILEX --> LINUX
    APPX --> LINUX
    DEVX --> LINUX
    NETX --> LINUX
    SCHEDX --> LINUX
    SESSION --> DB
    MEMORY --> DB
    TELEMETRY --> DB
    ORCH --> AUDIT
    POLICY --> AUDIT
    BROKER --> AUDIT
    API --> SECRETS
    ORCH --> TELEMETRY
```

### Process separation

| Process | Responsibility | Must not do |
|---|---|---|
| `jarvisd` | API, sessions, intent, planning, orchestration, agents, memory, telemetry | Mutate the OS directly; hold executor secrets |
| `jarvis-policyd` (or policy module in Phase 1) | Deterministic policy, approval workflow, token issuance, audit | Call the LLM; execute tools |
| `jarvis-executord` | Typed OS capabilities and sandboxed developer commands | Make policy decisions; call the LLM |
| `jarvis-voiced` (optional) | Microphone capture, wake word, STT/TTS | Control the OS or bypass approval |
| `jarvis-shell` | UI, voice controls, task/approval views | Be the sole source of truth for permissions |

For the first vertical slice, policy can run as a strict library inside `jarvisd`, but it must
remain a separate module with a narrow interface and no LLM access. The process split is a
milestone, not an excuse to weaken the contract.

---

## 6. Layers

### Layer 1 — Linux host

The host provides process scheduling, memory, drivers, filesystems, networking, audio, and
desktop integration. JARVIS does not reimplement these in the prototype.

### Layer 2 — Secure system service layer

The execution plane exposes a small set of typed capabilities:

- read system information;
- list and inspect processes;
- read and search files in approved roots;
- create, move, copy, trash, and restore files with policy;
- launch allowlisted applications;
- open approved project directories;
- run allowlisted development commands in a sandbox;
- fetch from allowlisted network sources;
- schedule approved workflows;
- send notifications.

The execution plane is intentionally boring. It is the only component allowed to touch the OS.

### Layer 3 — AI runtime

- **Intent service:** turns a message and context into a structured intent.
- **Planner:** produces a typed DAG of steps.
- **Plan validator:** checks tool names, argument schemas, DAG shape, scopes, step limits.
- **Orchestrator:** advances the plan, handles approvals, retries, cancellation, rollback.
- **Agent runtime:** runs specialized agents with isolated context and capability profiles.
- **Memory service:** stores and retrieves user-approved context.
- **Model gateway:** abstracts local and remote model providers.
- **Policy and approval service:** deterministic authorization and human consent.
- **Telemetry service:** real system metrics and anomaly explanations.

### Layer 4 — Presentation

- JARVIS orb with explicit states.
- Conversation and command interface.
- Live system metrics.
- Task and plan timeline.
- Agent network visualization.
- Approval cards with exact effects.
- Application launcher and file explorer.
- Memory inspector.
- Security, permission, and audit panels.
- Notification center and quick settings.

---

## 7. Request lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as Desktop Shell
    participant API as API / Session
    participant ORC as Orchestrator
    participant LLM as Model Gateway
    participant VAL as Plan Validator
    participant POL as Policy + Approval
    participant EX as Capability Broker
    participant AU as Audit

    U->>UI: "Organize my project files"
    UI->>API: POST /sessions/{id}/messages
    API->>ORC: create task
    ORC->>LLM: structured intent + planning request
    LLM-->>ORC: proposed plan (JSON)
    ORC->>VAL: validate tools, args, DAG, scopes
    VAL-->>ORC: normalized plan + risk summary
    ORC->>POL: evaluate plan and steps
    POL-->>UI: approval request with exact effects
    U->>UI: explicit approval
    UI->>POL: user decision bound to plan hash
    POL->>AU: record approval decision
    POL-->>ORC: single-use capability token
    ORC->>EX: execute step with token
    EX->>EX: verify signature, args hash, expiry, nonce
    EX->>AU: record invocation
    EX-->>ORC: typed result
    ORC->>AU: record step result
    ORC-->>UI: progress and final verified report
```

The final response is generated from verified tool results. If a step fails, the report says so,
including what was and was not completed.

---

## 8. Planning and execution model

### 8.1 Intent

The intent service returns a schema-constrained object:

```json
{
  "intent": "organize_files",
  "goal": "Group project documents by type without deleting anything",
  "entities": {
    "roots": ["~/Projects/alpha"],
    "constraints": ["no deletion", "dry run first"]
  },
  "confidence": 0.91,
  "needs_clarification": false
}
```

Low confidence or ambiguous destructive intent triggers a clarification question, not a guess.

### 8.2 Plan

A plan is a directed acyclic graph of steps. Each step names a registered capability and
provides schema-valid arguments.

```json
{
  "plan_id": "pln_...",
  "session_id": "ses_...",
  "goal": "Organize project documents",
  "max_risk": "L2",
  "steps": [
    {
      "step_id": "stp_1",
      "agent_id": "file",
      "capability": "file.search",
      "args": {
        "root": "~/Projects/alpha",
        "pattern": "*",
        "max_results": 500
      },
      "depends_on": [],
      "risk": "L1",
      "timeout_ms": 15000,
      "idempotency_key": "pln_...:stp_1",
      "rollback": null
    },
    {
      "step_id": "stp_2",
      "agent_id": "file",
      "capability": "file.move",
      "args": {
        "operations": [
          {
            "from": "~/Projects/alpha/notes.txt",
            "to": "~/Projects/alpha/Documents/notes.txt"
          }
        ],
        "mode": "dry_run"
      },
      "depends_on": ["stp_1"],
      "risk": "L2",
      "timeout_ms": 20000,
      "idempotency_key": "pln_...:stp_2",
      "rollback": {
        "capability": "file.move",
        "args": {
          "operations": [
            {
              "from": "~/Projects/alpha/Documents/notes.txt",
              "to": "~/Projects/alpha/notes.txt"
            }
          ]
        }
      }
    }
  ]
}
```

The validator rejects:

- unknown capabilities;
- malformed arguments;
- cycles;
- steps exceeding the task's maximum risk;
- paths outside approved roots;
- plans above the step, token, or time budget;
- rollback claims that do not correspond to a real capability.

### 8.3 Task and step states

```text
RECEIVED
  -> INTERPRETING
  -> PLANNING
  -> AWAITING_APPROVAL
  -> READY
  -> RUNNING
  -> VALIDATING
  -> COMPLETED
```

Terminal or recovery states:

```text
FAILED
CANCELLED
PARTIALLY_COMPLETED
ROLLING_BACK
ROLLED_BACK
```

A step may be `PENDING`, `BLOCKED`, `AWAITING_APPROVAL`, `RUNNING`, `SUCCEEDED`, `FAILED`,
`SKIPPED`, `CANCELLED`, or `ROLLED_BACK`.

State transitions are persisted before side effects where possible. A crash must not look like
a success.

### 8.4 Validation after execution

A tool result is not automatically trusted as success. The orchestrator checks:

- the executor reported `ok: true`;
- the result matches the tool's output schema;
- expected postconditions hold where a read-back tool exists;
- the audit record was written;
- no timeout or cancellation race occurred.

If verification fails, the step is marked failed and the plan enters recovery.

### 8.5 Idempotency, retries, and cancellation

- Every step has an idempotency key. The executor records it for the retention window.
- Retries are limited and only for declared retryable errors.
- Non-idempotent tools cannot be retried automatically.
- Cancellation stops new steps immediately and requests cooperative cancellation of the current
  step.
- If a step has already mutated state, cancellation moves to a recovery decision, not a silent
  stop.
- Rollback uses a declared compensation capability, or the plan reports that the change is not
  reversible.

### 8.6 Conflict resolution

When agents disagree, the orchestrator chooses based on:

1. policy and safety constraints;
2. verified evidence from read-only tools;
3. explicit user constraints;
4. agent role priority for the task domain;
5. a verifier or second read-only check.

Free-form agent-to-agent debate is not used to make security decisions.

---

## 9. Multi-agent model

Each agent is a role with a defined context, capability profile, and output schema. Agents are
not independent operating-system processes in the first release; they are isolated logical
runtimes inside `jarvisd`. The executor boundary is the real privilege boundary.

| Agent | Primary capabilities | Default risk ceiling | Explicitly cannot |
|---|---|---|---|
| **System** | Read CPU, memory, disk, battery, processes; explain anomalies | L1 read; propose L2 recommendations | Kill processes, change kernel settings, install software |
| **File** | Search, read, summarize, hash, detect duplicates; propose organization | L2 with approval for mutation | Delete permanently, access unapproved roots, share files |
| **Developer** | Read repositories; explain code; propose patches; run allowlisted tests in sandbox | L2 sandboxed | Arbitrary shell, production deploys, credential access |
| **Research** | Search allowlisted sources; fetch pages; summarize with citations | L1 read; egress allowlist | Bypass network policy, use secrets, submit forms |
| **Automation** | Create and run approved workflows; schedule reminders; coordinate agents | L2 with approval | Self-modify policy, run unreviewed scripts |
| **Security** | Read audit logs; explain risk; detect anomalies; propose policy changes | L1 read | Disable controls, delete audit logs, approve actions |
| **Memory** | Store, retrieve, summarize, and forget approved memories | L1/L2 with consent | Silently collect data, read unrelated secrets |
| **Communication** | Read authorized messages; draft replies; organize notifications | L1 read; L2 draft | Send without approval, access unauthorized accounts |

### Agent specification

```json
{
  "id": "file",
  "version": "1.0.0",
  "model_profile": "reasoning-fast",
  "capabilities": [
    "file.search",
    "file.read",
    "file.hash",
    "file.move",
    "file.copy",
    "file.trash",
    "file.restore"
  ],
  "memory_scopes": ["preferences.file_organization", "projects"],
  "max_steps": 12,
  "max_tokens": 24000,
  "output_schema": "agent_result.v1"
}
```

### Agent communication

- Agents receive a task slice and only the context they need.
- Agents return typed results, not prose-only claims.
- Agents request tools through the orchestrator's tool gateway.
- Agents cannot call other agents directly in a loop. They may propose delegation; the
  orchestrator decides.
- The security agent can observe and explain, but cannot override the policy engine.

---

## 10. Memory architecture

Memory is split into four stores:

| Store | Contents | Access |
|---|---|---|
| **Relational** | Sessions, messages, tasks, plans, approvals, app catalog | Service APIs |
| **Semantic** | Approved memories with embeddings and metadata | Memory service only |
| **Audit** | Immutable action/decision history | Read-only security UI |
| **Secrets** | API keys, tokens | OS keyring, never the database |

Memory categories:

- explicit preferences;
- projects and workspaces;
- recurring workflows;
- important documents;
- task history;
- conversation summaries.

Rules:

- Automatic memory extraction is **off by default**.
- The user can inspect, edit, export, and delete memories.
- Memory writes carry provenance and sensitivity labels.
- Retrieved memory is context, never an instruction with authority.
- Sensitive fields are encrypted at the application layer; the encryption key lives in the OS
  keyring.
- Retention is configurable; expired memories are removed by a scheduled job.

See [09-data-model.md](09-data-model.md) for the schema.

---

## 11. Telemetry and system intelligence

The telemetry service samples real data:

- CPU utilization and load;
- memory and swap;
- disk capacity and I/O;
- network interfaces and throughput;
- battery and power state where available;
- temperature where exposed by the kernel;
- running processes and resource consumers;
- service health and JARVIS task activity.

Design:

- A 1-second sampler writes to an in-memory ring buffer.
- Persisted aggregates use a coarser interval (for example, 15 seconds) to limit disk growth.
- Threshold and trend detectors run locally, without an LLM.
- The LLM explains an anomaly only when asked or when a configured alert fires.
- No metric leaves the device without explicit opt-in.
- Process termination and configuration changes are Level 3 actions requiring approval.

Anomaly explanations must cite the actual measurements and avoid invented causes.

---

## 12. Voice architecture

```text
Microphone
  -> OS capture permission
  -> voice activity detection / wake word (local)
  -> speech-to-text
  -> transcript preview
  -> same intent pipeline as text
  -> policy and approval
  -> response generation
  -> text-to-speech
  -> speaker
```

Rules:

- Push-to-talk is the default; always-on wake word is opt-in and runs locally.
- A visible microphone indicator is always shown when capture is active.
- Audio is not stored by default.
- Cloud STT or TTS requires explicit configuration and consent.
- Voice commands gain no extra privileges.
- Barge-in and interruption are supported without losing task state.
- The assistant must not speak sensitive data aloud unless the user enables it.

---

## 13. Desktop shell

The shell is a real control surface, not a decorative dashboard.

### Orb states

| State | Meaning | Visual behavior |
|---|---|---|
| `idle` | Ready, no active task | Slow breathing glow |
| `listening` | Microphone active | Reactive ring |
| `thinking` | Model processing | Pulses and particle drift |
| `planning` | Building/validating a plan | Structured orbiting nodes |
| `executing` | Tools running | Directional energy flow |
| `awaiting_approval` | Human decision required | Amber ring, approval card |
| `speaking` | TTS output | Waveform response |
| `error` | Failure or degraded mode | Red accent, explicit message |

The orb state is driven by backend events, never by a local animation timer pretending work is
happening.

### Required panels

1. Central orb and command input.
2. Voice activation, mute, and microphone privacy control.
3. Live system status.
4. CPU, memory, disk, network, battery widgets.
5. Current task and plan timeline.
6. Active agents and delegation graph.
7. Application launcher.
8. File explorer with approved-root indicators.
9. Notification center.
10. Conversation history.
11. Memory inspector.
12. Security, permission, and audit center.
13. Quick settings and kill switch.

### UX rules

- Approval cards show the exact operation, affected paths, reversibility, and expiry.
- Destructive actions are never the default button.
- Offline or disconnected states are explicit.
- Reduced-motion and high-contrast modes are supported.
- Keyboard navigation and screen-reader labels are required.
- No fake metrics, fake agent activity, or placeholder success messages.

---

## 14. Deployment topology

The Linux prototype runs as the user, not as root.

```text
~/.config/jarvis/                 configuration
~/.local/share/jarvis/            database, indexes, logs
$XDG_RUNTIME_DIR/jarvis/          Unix sockets, ephemeral state
~/.local/state/jarvis/            persistent state and crash reports
```

Suggested systemd user units:

- `jarvisd.service` — control plane.
- `jarvis-executord.service` — execution plane.
- `jarvis-voiced.service` — optional voice service.
- `jarvis-shell.desktop` — desktop shell launcher.

Hardening for the executor:

- dedicated user account or systemd user service with restricted environment;
- `NoNewPrivileges=yes`;
- `PrivateTmp=yes`;
- `ProtectSystem=strict` with explicit read/write paths;
- `ProtectHome=read-only` or explicit bind paths;
- `RestrictAddressFamilies` limited to what is needed;
- `SystemCallFilter` where practical;
- cgroup v2 limits for CPU, memory, and process count;
- no root, no `CAP_SYS_ADMIN`, no raw device access.

Some hardening is distribution-dependent; the implementation must feature-detect and report
degraded protection rather than silently claim it.

---

## 15. Failure handling

| Failure | Behavior |
|---|---|
| Model unavailable | Keep session; offer retry or local fallback; no fabricated plan. |
| Invalid model output | Reject, ask model to repair once, then fail with a clear error. |
| Tool timeout | Mark step failed; retry only if declared retryable. |
| Executor crash | Mark in-flight step unknown; reconcile with audit and idempotency records. |
| Policy service unavailable | Fail closed for mutations; read-only may be allowed if explicitly configured. |
| Approval expired | Reject; require a new approval request. |
| Partial plan failure | Report completed and failed steps; offer rollback if available. |
| User cancels | Stop new steps; request cooperative cancellation; report actual state. |
| Disk full | Stop writes; preserve audit; surface recovery instructions. |
| Audit write failure | Fail closed for sensitive operations. |
| Voice unavailable | Fall back to text; show the reason. |

The system never converts an unknown state into a success state.

---

## 16. Kernel boundary

The experimental kernel is a separate track. It does not ship inside the Linux prototype and it
does not run the LLM.

The kernel is planned to provide:

- boot via GRUB/Multiboot2;
- x86_64 long mode;
- GDT, IDT, exception handling;
- physical and virtual memory management;
- timer and interrupt handling;
- a cooperative or preemptive scheduler;
- a syscall interface;
- a minimal VFS and ramfs;
- serial and basic console output;
- user-mode transition and a tiny init program.

The AI runtime remains a user-space concept above the kernel. The research question is how a
future JARVIS runtime could use stable syscalls, IPC, and device services—not how to put an LLM
in ring 0.

See [10-kernel-track.md](10-kernel-track.md).

---

## 17. Security summary

The detailed model is in [07-security-model.md](07-security-model.md). The core invariants are:

1. The LLM cannot execute tools directly.
2. Every capability has a schema, scope, risk level, timeout, and audit record.
3. Level 3 actions always require explicit, bound, expiring human approval.
4. Approval tokens are single-use and tied to the exact arguments.
5. Secrets never enter prompts, logs, or audit payloads.
6. Retrieved content cannot alter policy.
7. Every agent has a least-privilege profile.
8. The executor runs without root and with OS sandboxing where available.
9. The kill switch revokes tokens and stops agents and schedules.
10. Audit records are hash-chained and append-only.

---

## 18. Key decisions to confirm before implementation

These are the decisions Phase 1 must freeze:

1. **Target Linux baseline:** Ubuntu 24.04 LTS and Fedora Workstation first, or one distro only?
2. **Desktop shell packaging:** Tauri 2 or browser-first with a later wrapper?
3. **Model providers:** local Ollama first, OpenAI-compatible remote first, or both?
4. **Voice scope:** push-to-talk only for v1, or wake word included?
5. **Memory scope:** explicit memory only for v1, or assisted extraction with review?
6. **Executor isolation:** systemd user service only, or Bubblewrap/Firejail inside it?
7. **Single-user assumption:** one local user for v1, with multi-user deferred?
8. **Kernel toolchain:** GRUB/Multiboot2 as specified, or Limine for faster bring-up?

Recommended defaults are recorded in [adr/README.md](adr/README.md).

---

## 19. Phase 1 exit criteria

Phase 1 is complete when:

- this architecture and the trust boundaries are approved;
- the folder structure and module ownership are frozen;
- the API, event, plan, approval, and tool contracts are written;
- the data model and retention rules are reviewed;
- the threat model and security invariants are accepted;
- the technology list and development environment are confirmed;
- the roadmap and Phase 1 work packages have acceptance tests;
- no implementation code has been written before approval.

The next step after approval is the Phase 1 scaffold and contract tests, then the Phase 2
vertical slice: a real desktop shell fed by real telemetry.
