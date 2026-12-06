# 09 — Data Model

**Status:** Phase 1 design. The initial migration will implement this model; field names may be
adjusted only with a documented migration.

---

## 1. Storage choice

- **SQLite 3** in WAL mode, single-user desktop default.
- **FTS5** for keyword search over messages, memories, and file metadata.
- **sqlite-vec** for local semantic retrieval.
- **OS keyring** for secrets; never a table in this database.
- **Append-only audit table** with a SHA-256 hash chain.
- Future PostgreSQL/pgvector migration path through the repository layer.

Database location:

```text
~/.local/share/jarvis/jarvis.db
```

Permissions: `0600` file, `0700` directory, owned by the user.

---

## 2. Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    SESSIONS ||--o{ MESSAGES : contains
    SESSIONS ||--o{ TASKS : starts
    TASKS ||--o| PLANS : has
    PLANS ||--o{ PLAN_STEPS : contains
    PLAN_STEPS ||--o{ APPROVALS : requests
    PLAN_STEPS ||--o{ TOOL_INVOCATIONS : invokes
    APPROVALS ||--o| APPROVAL_TOKENS : mints
    AGENTS ||--o{ AGENT_RUNS : executes
    TASKS ||--o{ AGENT_RUNS : delegates
    USERS ||--o{ MEMORIES : owns
    MEMORIES ||--o{ MEMORY_LINKS : source
    MEMORIES ||--o{ MEMORY_LINKS : target
    USERS ||--o{ AUDIT_EVENTS : generates
    USERS ||--o{ SCHEDULED_JOBS : schedules
    SCHEDULED_JOBS ||--o{ JOB_RUNS : records
    USERS ||--o{ NOTIFICATIONS : receives
```

---

## 3. Tables

### 3.1 `users`

Single local user for v1; the table exists to avoid baking a singleton into every query.

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `usr_local` for the default user |
| `display_name` | TEXT | |
| `created_at` | TEXT | RFC 3339 UTC |
| `updated_at` | TEXT | |
| `deleted_at` | TEXT NULL | Soft delete for export/cleanup |

### 3.2 `settings`

| Column | Type | Notes |
|---|---|---|
| `key` | TEXT PK | Namespaced, e.g. `voice.mode` |
| `value_json` | TEXT | JSON value |
| `updated_at` | TEXT | |
| `sensitivity` | TEXT | `public`, `private`, `secret_never_store` |

Secrets are rejected by validation; they belong in the keyring.

### 3.3 `sessions`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `ses_` |
| `user_id` | TEXT FK | |
| `title` | TEXT | Auto-generated or user-edited |
| `status` | TEXT | `ACTIVE`, `ARCHIVED`, `DELETED` |
| `created_at` | TEXT | |
| `last_active_at` | TEXT | |
| `deleted_at` | TEXT NULL | |

Index: `(user_id, last_active_at DESC)`.

### 3.4 `messages`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `msg_` |
| `session_id` | TEXT FK | Cascade on session delete |
| `role` | TEXT | `user`, `assistant`, `system`, `tool` |
| `content` | TEXT | Redacted if needed |
| `content_format` | TEXT | `text/markdown` |
| `input_mode` | TEXT | `text`, `voice` |
| `model_id` | TEXT NULL | Provider/model used |
| `token_count` | INTEGER NULL | |
| `created_at` | TEXT | |
| `deleted_at` | TEXT NULL | |

Index: `(session_id, created_at)`.

### 3.5 `tasks`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `tsk_` |
| `session_id` | TEXT FK | |
| `user_id` | TEXT FK | |
| `goal` | TEXT | |
| `status` | TEXT | See state machine |
| `current_plan_id` | TEXT NULL | |
| `error_code` | TEXT NULL | |
| `error_message` | TEXT NULL | Redacted |
| `created_at` | TEXT | |
| `started_at` | TEXT NULL | |
| `finished_at` | TEXT NULL | |
| `cancel_requested_at` | TEXT NULL | |

Index: `(session_id, created_at DESC)`, `(status)`.

### 3.6 `plans`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `pln_` |
| `task_id` | TEXT FK | |
| `goal` | TEXT | |
| `status` | TEXT | `PROPOSED`, `VALIDATED`, `AWAITING_APPROVAL`, `READY`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `ROLLING_BACK`, `ROLLED_BACK` |
| `max_risk` | TEXT | `L1`, `L2`, `L3` |
| `plan_hash` | TEXT | SHA-256 canonical plan |
| `budget_json` | TEXT | Limits |
| `created_at` | TEXT | |
| `validated_at` | TEXT NULL | |
| `finished_at` | TEXT NULL | |

Index: `(task_id)`, `(status)`.

### 3.7 `plan_steps`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `stp_` |
| `plan_id` | TEXT FK | |
| `ordinal` | INTEGER | Display order |
| `agent_id` | TEXT | |
| `capability` | TEXT | |
| `capability_version` | TEXT | |
| `args_json` | TEXT | Canonical arguments |
| `args_hash` | TEXT | SHA-256 canonical args |
| `depends_on_json` | TEXT | Array of step IDs |
| `status` | TEXT | `PENDING`, `BLOCKED`, `AWAITING_APPROVAL`, `RUNNING`, `SUCCEEDED`, `FAILED`, `SKIPPED`, `CANCELLED`, `ROLLED_BACK` |
| `risk` | TEXT | Effective risk |
| `timeout_ms` | INTEGER | |
| `idempotency_key` | TEXT | Unique per plan attempt |
| `rollback_json` | TEXT NULL | Compensation capability/args |
| `result_json` | TEXT NULL | Redacted output |
| `error_code` | TEXT NULL | |
| `error_message` | TEXT NULL | |
| `started_at` | TEXT NULL | |
| `finished_at` | TEXT NULL | |
| `attempt` | INTEGER | Starts at 1 |
| `max_attempts` | INTEGER | |

Unique: `(plan_id, idempotency_key)`.

### 3.8 `approvals`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `apr_` |
| `plan_id` | TEXT FK | |
| `step_id` | TEXT FK | |
| `requested_by` | TEXT | Agent ID or orchestrator |
| `risk` | TEXT | |
| `summary` | TEXT | Human-readable |
| `effects_json` | TEXT | Exact effects |
| `args_hash` | TEXT | |
| `plan_hash` | TEXT | |
| `status` | TEXT | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, `CANCELLED` |
| `decision` | TEXT NULL | `approve_once`, `approve_for_session`, `reject` |
| `decided_at` | TEXT NULL | |
| `expires_at` | TEXT | |
| `user_note` | TEXT NULL | |
| `created_at` | TEXT | |

Index: `(plan_id, step_id)`, `(status)`.

### 3.9 `approval_tokens`

Token metadata only. Raw tokens are never stored.

| Column | Type | Notes |
|---|---|---|
| `token_id` | TEXT PK | `tok_` |
| `approval_id` | TEXT FK | |
| `nonce` | TEXT | Unique |
| `capability` | TEXT | |
| `args_hash` | TEXT | |
| `resource_scope_json` | TEXT | |
| `issued_at` | TEXT | |
| `expires_at` | TEXT | |
| `consumed_at` | TEXT NULL | |
| `consumed_by` | TEXT NULL | Executor request ID |
| `revoked_at` | TEXT NULL | Kill switch |

Index: `(nonce)` unique, `(expires_at)`.

### 3.10 `tool_invocations`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `inv_` |
| `plan_id` | TEXT | |
| `step_id` | TEXT | |
| `capability` | TEXT | |
| `capability_version` | TEXT | |
| `args_redacted_json` | TEXT | Redacted preview, not secrets |
| `status` | TEXT | `STARTED`, `SUCCEEDED`, `FAILED`, `TIMEOUT`, `CANCELLED`, `PARTIAL` |
| `result_redacted_json` | TEXT NULL | |
| `error_code` | TEXT NULL | |
| `executor` | TEXT | |
| `started_at` | TEXT | |
| `finished_at` | TEXT NULL | |
| `duration_ms` | INTEGER NULL | |
| `audit_id` | TEXT | |

Index: `(plan_id, step_id)`, `(started_at)`.

### 3.11 `audit_events`

| Column | Type | Notes |
|---|---|---|
| `seq` | INTEGER PK AUTOINCREMENT | Monotonic |
| `id` | TEXT UNIQUE | `aud_` |
| `ts` | TEXT | |
| `actor_type` | TEXT | `user`, `agent`, `orchestrator`, `executor`, `system` |
| `actor_id` | TEXT | |
| `action` | TEXT | |
| `resource` | TEXT | |
| `decision` | TEXT NULL | `allow`, `deny`, `require_approval` |
| `plan_id` | TEXT NULL | |
| `step_id` | TEXT NULL | |
| `metadata_redacted_json` | TEXT | |
| `prev_hash` | TEXT | |
| `hash_self` | TEXT | |

Append-only. No update/delete API. Retention job may archive to a separate file, but the active
chain remains verifiable.

### 3.12 `agents`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `system`, `file`, etc. |
| `version` | TEXT | |
| `name` | TEXT | |
| `enabled` | INTEGER | 0/1 |
| `model_profile` | TEXT | |
| `capabilities_json` | TEXT | Allowlist |
| `memory_scopes_json` | TEXT | |
| `max_steps` | INTEGER | |
| `max_tokens` | INTEGER | |
| `config_json` | TEXT | |
| `created_at` | TEXT | |
| `updated_at` | TEXT | |

### 3.13 `agent_runs`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `run_` |
| `agent_id` | TEXT FK | |
| `task_id` | TEXT FK | |
| `status` | TEXT | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED` |
| `input_summary` | TEXT | Redacted |
| `output_json` | TEXT NULL | |
| `started_at` | TEXT | |
| `finished_at` | TEXT NULL | |
| `token_count` | INTEGER NULL | |
| `error_code` | TEXT NULL | |

### 3.14 `capabilities`

| Column | Type | Notes |
|---|---|---|
| `name` | TEXT | |
| `version` | TEXT | |
| `risk` | TEXT | |
| `scopes_json` | TEXT | |
| `executor` | TEXT | |
| `manifest_json` | TEXT | Full manifest |
| `enabled` | INTEGER | |
| `created_at` | TEXT | |

Primary key: `(name, version)`.

### 3.15 `memories`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `mem_` |
| `user_id` | TEXT FK | |
| `kind` | TEXT | `preference`, `project`, `workflow`, `document`, `task_history`, `conversation_summary` |
| `title` | TEXT | |
| `content` | TEXT | Plain or encrypted payload |
| `content_encrypted` | BLOB NULL | AES-GCM for sensitive memories |
| `sensitivity` | TEXT | `low`, `personal`, `sensitive`, `restricted` |
| `source` | TEXT | `user_explicit`, `conversation_review`, `import` |
| `source_ref` | TEXT NULL | Message/task ID |
| `consent` | TEXT | `explicit`, `reviewed`, `revoked` |
| `created_at` | TEXT | |
| `updated_at` | TEXT | |
| `last_used_at` | TEXT NULL | |
| `expires_at` | TEXT NULL | |
| `deleted_at` | TEXT NULL | Soft delete before purge |
| `metadata_json` | TEXT | |

Index: `(user_id, kind)`, `(deleted_at)`, `(expires_at)`.

### 3.16 `memory_vectors`

sqlite-vec virtual table:

| Column | Type | Notes |
|---|---|---|
| `memory_id` | TEXT | |
| `model` | TEXT | Embedding model ID |
| `dim` | INTEGER | |
| `vector` | BLOB | Float32 array |

Deletion must remove the vector row in the same transaction as the memory deletion.

### 3.17 `memory_links`

| Column | Type | Notes |
|---|---|---|
| `from_id` | TEXT FK | |
| `to_id` | TEXT FK | |
| `relation` | TEXT | `related_to`, `part_of`, `derived_from` |
| `weight` | REAL | 0..1 |
| `created_at` | TEXT | |

Primary key: `(from_id, to_id, relation)`.

### 3.18 `indexed_files`

Metadata cache for file search; not authoritative for file existence.

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | |
| `root` | TEXT | Approved root |
| `path` | TEXT | Canonical path |
| `name` | TEXT | |
| `mime` | TEXT NULL | |
| `size` | INTEGER NULL | |
| `mtime` | TEXT NULL | |
| `hash` | TEXT NULL | Content hash if computed |
| `indexed_at` | TEXT | |
| `deleted_at` | TEXT NULL | |

Unique: `(root, path)`.

### 3.19 `app_catalog`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `app_` |
| `desktop_id` | TEXT | XDG desktop file ID |
| `name` | TEXT | |
| `exec_argv_json` | TEXT | Parsed argv, not a shell string |
| `icon` | TEXT NULL | |
| `categories_json` | TEXT | |
| `source` | TEXT | `system`, `flatpak`, `snap`, `user` |
| `enabled` | INTEGER | Allowlist |
| `last_seen_at` | TEXT | |

### 3.20 `scheduled_jobs`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `job_` |
| `user_id` | TEXT FK | |
| `name` | TEXT | |
| `cron` | TEXT | |
| `timezone` | TEXT | |
| `plan_template_json` | TEXT | Declarative, no code |
| `enabled` | INTEGER | |
| `requires_approval` | INTEGER | |
| `created_at` | TEXT | |
| `updated_at` | TEXT | |
| `last_run_at` | TEXT NULL | |
| `next_run_at` | TEXT NULL | |

### 3.21 `job_runs`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `jrun_` |
| `job_id` | TEXT FK | |
| `task_id` | TEXT NULL | |
| `status` | TEXT | |
| `started_at` | TEXT | |
| `finished_at` | TEXT NULL | |
| `error_code` | TEXT NULL | |

### 3.22 `notifications`

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `ntf_` |
| `user_id` | TEXT FK | |
| `level` | TEXT | `info`, `warning`, `security`, `error` |
| `title` | TEXT | |
| `body` | TEXT | |
| `source` | TEXT | |
| `created_at` | TEXT | |
| `read_at` | TEXT NULL | |
| `expires_at` | TEXT NULL | |

---

## 4. Key SQL sketches

```sql
CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id),
    goal TEXT NOT NULL,
    status TEXT NOT NULL,
    current_plan_id TEXT,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    cancel_requested_at TEXT
);

CREATE INDEX idx_tasks_session_created
    ON tasks(session_id, created_at DESC);

CREATE TABLE plan_steps (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    agent_id TEXT NOT NULL,
    capability TEXT NOT NULL,
    capability_version TEXT NOT NULL,
    args_json TEXT NOT NULL,
    args_hash TEXT NOT NULL,
    depends_on_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL,
    risk TEXT NOT NULL,
    timeout_ms INTEGER NOT NULL,
    idempotency_key TEXT NOT NULL,
    rollback_json TEXT,
    result_json TEXT,
    error_code TEXT,
    error_message TEXT,
    started_at TEXT,
    finished_at TEXT,
    attempt INTEGER NOT NULL DEFAULT 1,
    max_attempts INTEGER NOT NULL DEFAULT 1,
    UNIQUE(plan_id, idempotency_key)
);

CREATE TABLE audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    ts TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    decision TEXT,
    plan_id TEXT,
    step_id TEXT,
    metadata_redacted_json TEXT NOT NULL DEFAULT '{}',
    prev_hash TEXT NOT NULL,
    hash_self TEXT NOT NULL
);
```

Audit events are inserted only through the audit service. The application role has no update or
delete permission on that table.

---

## 5. Retention and deletion

| Data | Default retention | User control |
|---|---|---|
| Voice audio | 0 (not stored) | Off by default; explicit opt-in |
| Raw telemetry | 1 hour ring buffer | Clear now |
| Telemetry aggregates | 7 days | Configurable |
| Messages | 90 days | Delete session |
| Task/tool history | 90 days | Delete task or all history |
| Approvals | 1 year | Security retention |
| Audit events | 1 year | Security retention; export |
| Memories | Until user deletes | Per-item delete/export |
| Logs | 30 days | Clear logs |
| Backups | User-defined | Delete backups |

Deletion behavior:

- Deleting a session deletes messages, tasks, plans, steps, approvals, and tool invocations for
  that session, except audit events that must be retained for security. Audit metadata must be
  redacted so it no longer contains deleted content.
- Deleting a memory deletes its vectors and derived links.
- Deleting all data removes the database, WAL/SHM files, indexes, logs, and keyring entries.
- A "delete" action in the UI must state whether it is trash, soft delete, or permanent.

---

## 6. Integrity rules

- Foreign keys enabled.
- Transactions for multi-table mutations.
- Audit event and tool invocation written in the same transaction where possible.
- Approval token consumption is atomic.
- Idempotency key uniqueness is enforced by the database.
- State transitions are checked in code and by constraint tests.
- No secret values in any column.
- Sensitive memory payloads encrypted before insert.
- Backups verified by restore tests.

---

## 7. Migration policy

- Every schema change has an Alembic migration.
- Migrations are forward-only for v1; rollback requires a backup.
- A migration that touches audit or approval tables requires a security review.
- The app refuses to start if the database schema is newer than the binary.
- The app creates a pre-migration backup automatically.
- Migration tests cover fresh install and upgrade from the previous release.

---

## 8. Future multi-user path

The schema includes `user_id`, but v1 assumes one local user. Multi-user support would require:

- per-user data directories and encryption keys;
- per-user policy and capability grants;
- session isolation;
- audit separation;
- a server deployment model with authenticated users;
- a decision about whether PostgreSQL is required.

Do not pretend the v1 schema is multi-tenant secure.
