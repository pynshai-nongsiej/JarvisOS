# 02 — Architecture Diagrams

**Status:** Phase 1 design diagrams. Mermaid renders on GitHub, GitLab, and most Markdown
viewers that support Mermaid.

---

## 1. System context

```mermaid
flowchart LR
    U["User<br/>voice, text, GUI"] --> SHELL["JARVIS Desktop Shell<br/>React + Tauri"]
    SHELL -->|"localhost API + WebSocket"| CORE["JARVIS Control Plane<br/>intent, planning, agents, memory"]
    CORE -->|"structured calls"| MODEL["Model Gateway<br/>local or remote"]
    CORE -->|"signed capability requests"| EXEC["JARVIS Execution Plane<br/>typed OS tools"]
    EXEC -->|"read + controlled writes"| HOST["Linux Host<br/>procfs, files, apps, D-Bus, cgroups"]
    CORE --> DB[("Local Data<br/>SQLite + FTS5 + sqlite-vec")]
    CORE --> AUDIT[("Audit Log<br/>hash-chained")]
    EXEC --> AUDIT
    EXEC -->|"allowlisted + consented"| NET["External Sources"]
    KERNEL["Experimental Kernel<br/>separate track"] -.->|"future syscall / service boundary"| CORE
```

---

## 2. Container diagram

```mermaid
flowchart TB
    subgraph PRES["Presentation"]
        UI["React + TypeScript Shell"]
        ORB["Orb / Voice / Panels"]
    end

    subgraph CONTROL["Control Plane: jarvisd"]
        API["FastAPI + WebSocket"]
        SESSION["Session + Context"]
        INTENT["Intent"]
        PLAN["Planner + Validator"]
        ORCH["Orchestrator"]
        AGENTS["Agent Runtime"]
        MEM["Memory Service"]
        LLM["Model Gateway"]
        TEL["Telemetry"]
    end

    subgraph TRUST["Trust Plane"]
        POLICY["Policy + Approval"]
        TOKENS["Token Issuer"]
        AUDIT["Audit Service"]
        KEYRING["OS Keyring / Secrets"]
    end

    subgraph EXECUTION["Execution Plane: jarvis-executord"]
        BROKER["Capability Broker"]
        SYSTEMX["System Executor"]
        FILEX["File Executor"]
        APPX["App Executor"]
        DEVX["Developer Sandbox"]
        NETX["Network Executor"]
        SCHEDX["Scheduler Executor"]
    end

    subgraph PERSIST["Persistence"]
        SQLITE[("SQLite WAL")]
        VECTOR[("sqlite-vec / FTS5")]
        LOG[("Audit + Logs")]
    end

    UI --> API
    ORB --> API
    API --> SESSION
    SESSION --> INTENT
    INTENT --> PLAN
    PLAN --> ORCH
    ORCH --> AGENTS
    ORCH --> MEM
    ORCH --> LLM
    AGENTS --> LLM
    ORCH --> POLICY
    POLICY --> TOKENS
    ORCH -->|"approved request"| BROKER
    BROKER --> SYSTEMX
    BROKER --> FILEX
    BROKER --> APPX
    BROKER --> DEVX
    BROKER --> NETX
    BROKER --> SCHEDX
    SYSTEMX --> HOST["Linux host"]
    FILEX --> HOST
    APPX --> HOST
    DEVX --> HOST
    NETX --> HOST
    SCHEDX --> HOST
    SESSION --> SQLITE
    MEM --> SQLITE
    MEM --> VECTOR
    TEL --> SQLITE
    ORCH --> AUDIT
    POLICY --> AUDIT
    BROKER --> AUDIT
    API --> KEYRING
    AUDIT --> LOG
```

---

## 3. Request and approval sequence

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
    UI->>API: POST message
    API->>ORC: create task
    ORC->>LLM: intent + planning request
    LLM-->>ORC: structured plan proposal
    ORC->>VAL: validate capabilities, args, DAG, scopes
    VAL-->>ORC: normalized plan + risk summary
    ORC->>POL: evaluate plan and steps
    POL-->>UI: approval request with exact effects
    U->>UI: explicit approval
    UI->>POL: decision bound to plan hash
    POL->>AU: append approval event
    POL-->>ORC: single-use capability token
    ORC->>EX: execute step with token
    EX->>EX: verify signature, args hash, expiry, nonce
    EX->>AU: append invocation event
    EX-->>ORC: typed result
    ORC->>AU: append step result
    ORC-->>UI: verified progress + final report
```

---

## 4. Trust boundaries

```mermaid
flowchart LR
    subgraph UNTRUSTED["Untrusted data"]
        WEB["Web pages"]
        FILES["File contents"]
        MODELOUT["Model output"]
        MEMORY["Retrieved memory"]
    end

    subgraph AIDOMAIN["AI domain"]
        LLM["LLM"]
        AGENT["Agent runtime"]
    end

    subgraph POLICYD["Policy domain"]
        POLICY["Deterministic policy"]
        HUMAN["Human approval"]
    end

    subgraph EXECD["Execution domain"]
        BROKER["Capability broker"]
        TOOL["Typed executor"]
    end

    subgraph OS["Operating system"]
        KERNEL["Linux kernel / user services"]
    end

    WEB -.->|"data only"| LLM
    FILES -.->|"data only"| LLM
    MEMORY -.->|"data only"| LLM
    MODELOUT -.->|"proposal only"| AGENT
    AGENT -->|"typed tool request"| POLICY
    HUMAN -->|"bound approval"| POLICY
    POLICY -->|"signed token"| BROKER
    BROKER --> TOOL
    TOOL -->|"syscalls"| KERNEL
```

**Rule:** no arrow goes directly from the LLM or agent runtime to the executor.

---

## 5. Agent topology

```mermaid
flowchart TB
    ORCH["Orchestrator"]
    ORCH --> SYS["System Agent"]
    ORCH --> FILE["File Agent"]
    ORCH --> DEV["Developer Agent"]
    ORCH --> RES["Research Agent"]
    ORCH --> AUTO["Automation Agent"]
    ORCH --> SEC["Security Agent"]
    ORCH --> MEM["Memory Agent"]
    ORCH --> COMM["Communication Agent"]

    SYS --> GW["Tool Gateway"]
    FILE --> GW
    DEV --> GW
    RES --> GW
    AUTO --> GW
    SEC --> GW
    MEM --> GW
    COMM --> GW

    GW --> POLICY["Policy + Approval"]
    POLICY --> EXEC["Execution Plane"]
```

Agents do not talk directly to executors. Delegation is proposed to the orchestrator, which
owns the task graph and the step budget.

---

## 6. Task state machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> INTERPRETING
    INTERPRETING --> PLANNING
    PLANNING --> AWAITING_APPROVAL
    AWAITING_APPROVAL --> READY: approved
    AWAITING_APPROVAL --> CANCELLED: rejected
    PLANNING --> READY: no approval needed
    READY --> RUNNING
    RUNNING --> VALIDATING
    VALIDATING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    FAILED --> ROLLING_BACK: rollback available
    ROLLING_BACK --> ROLLED_BACK
    ROLLING_BACK --> PARTIALLY_COMPLETED: rollback incomplete
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
    ROLLED_BACK --> [*]
    PARTIALLY_COMPLETED --> [*]
```

The persisted state is the source of truth. A crash during `RUNNING` is reconciled through the
audit log and idempotency records; it is never assumed successful.

---

## 7. Approval lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant ORC as Orchestrator
    participant VAL as Validator
    participant POL as Policy
    participant UI as Trusted UI
    participant TOK as Token Issuer
    participant EX as Executor

    ORC->>VAL: proposed step
    VAL->>VAL: canonicalize args + compute hashes
    VAL->>POL: evaluate(plan_hash, args_hash, risk, scope)
    POL-->>UI: approval challenge
    UI->>UI: render exact effects + expiry
    UI->>POL: user decision + presence proof
    POL->>TOK: mint single-use token
    TOK-->>POL: signed token
    POL-->>ORC: token + approval record
    ORC->>EX: request with token
    EX->>EX: verify signature, binding, expiry, nonce
    EX->>EX: consume nonce
    EX-->>ORC: result
```

An approval is bound to:

- plan hash;
- step id;
- capability name and version;
- canonical arguments hash;
- resource scope;
- risk level;
- expiry;
- single-use nonce.

Changing any argument invalidates the approval.

---

## 8. Deployment view

```mermaid
flowchart LR
    subgraph SESSION["Linux user session"]
        SHELL["jarvis-shell<br/>Tauri + React"]
        D["jarvisd.service<br/>control plane"]
        X["jarvis-executord.service<br/>execution plane"]
        V["jarvis-voiced.service<br/>optional"]
        SOCK[("XDG_RUNTIME_DIR/jarvis<br/>Unix sockets")]
        DB[("~/.local/share/jarvis<br/>SQLite + vectors")]
        CFG[("~/.config/jarvis<br/>config + policy")]
    end

    SHELL -->|"localhost HTTP/WS"| D
    D --> SOCK
    X --> SOCK
    V --> SOCK
    D --> DB
    D --> CFG
    X -->|"approved roots"| FILES["User files"]
    X -->|"read-only"| PROC["/proc, cgroups"]
    X -->|"allowlisted"| DBUS["D-Bus / desktop"]
```

The shell cannot call the executor directly. The executor cannot call the shell or the model.

---

## 9. Memory data flow

```mermaid
flowchart LR
    USER["User"] -->|"explicit remember"| MEMAPI["Memory API"]
    MEMAPI --> CONSENT["Consent + sensitivity check"]
    CONSENT --> REDACT["Secret redaction"]
    REDACT --> EMBED["Embedding"]
    EMBED --> DB[("memories + vectors")]
    DB --> RETRIEVE["Semantic + keyword retrieval"]
    RETRIEVE --> RANK["Provenance + recency ranking"]
    RANK --> CTX["Agent context"]
    CTX --> LLM["Model"]
    USER -->|"inspect / edit / delete"| MEMAPI
```

Automatic extraction is disabled by default. Retrieved memory is data, not policy.

---

## 10. Kernel experiment

```mermaid
flowchart TB
    USER["User space<br/>init, services, future AI runtime"] -->|"syscalls / IPC"| K["Experimental kernel"]
    K --> MM["Physical + virtual memory"]
    K --> SCH["Scheduler + tasks"]
    K --> VFS["VFS + ramfs"]
    K --> IRQ["Interrupts + timer"]
    K --> DRV["Serial / console / basic drivers"]
    K --> SEC["Ring boundary + syscall validation"]
    HW["x86_64 hardware / QEMU"] --> K
```

The kernel track does not include an LLM. The future AI runtime is a user-space service above the
kernel, not code inside ring 0.
