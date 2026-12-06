# 08 — Protocols and Contracts

**Status:** Phase 1 contract specification. Schemas will be versioned JSON files; examples here
are normative in structure, not final field-by-field implementation.

---

## 1. Conventions

| Rule | Value |
|---|---|
| Encoding | UTF-8 JSON |
| Timestamps | RFC 3339 UTC, millisecond precision |
| IDs | ULID or UUIDv7, prefixed by type (`ses_`, `pln_`, `stp_`, `apr_`, `tok_`) |
| Field names | `snake_case` on the wire |
| Version field | `v` integer, starting at `1` |
| Unknown fields | Rejected for security-sensitive objects |
| Canonical JSON | Sorted keys, no insignificant whitespace, UTF-8, no `NaN`/`Infinity` |
| Hash | SHA-256 over canonical JSON, prefixed `sha256:` |
| Auth | Local session token; short-lived WebSocket ticket |
| Transport | Localhost HTTP/WS; Unix socket for executor RPC |
| Errors | Stable machine code + human message + optional details |

### Canonicalization

Approval binding depends on deterministic serialization. The implementation must define and test:

- key ordering;
- Unicode normalization (do not silently normalize user paths; hash bytes as provided);
- number representation;
- null versus missing;
- array order preservation;
- rejection of duplicate keys.

---

## 2. REST API

Base path: `/api/v1`

### Health and sessions

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness and version |
| `GET` | `/ready` | Dependency readiness |
| `POST` | `/sessions` | Create a session |
| `GET` | `/sessions` | List sessions |
| `GET` | `/sessions/{session_id}` | Session metadata |
| `DELETE` | `/sessions/{session_id}` | Delete a session and its messages |
| `POST` | `/sessions/{session_id}/messages` | Submit a user message |
| `GET` | `/sessions/{session_id}/messages` | Paginated message history |
| `POST` | `/sessions/{session_id}/ws-ticket` | One-time WebSocket ticket |

### Tasks and plans

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/tasks` | List tasks |
| `GET` | `/tasks/{task_id}` | Task detail with steps |
| `POST` | `/tasks/{task_id}/cancel` | Request cancellation |
| `POST` | `/tasks/{task_id}/retry` | Retry a failed task, subject to policy |
| `GET` | `/plans/{plan_id}` | Plan detail |
| `POST` | `/plans/{plan_id}/validate` | Re-run validation (no execution) |
| `POST` | `/plans/{plan_id}/approve` | Approve a specific request, not a whole plan |
| `POST` | `/plans/{plan_id}/reject` | Reject an approval request |
| `POST` | `/plans/{plan_id}/cancel` | Cancel a plan |

### Agents and capabilities

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/agents` | Agent registry and status |
| `GET` | `/agents/{agent_id}` | Agent profile |
| `GET` | `/capabilities` | Registered capability manifests |
| `GET` | `/capabilities/{name}` | Capability detail |

### System and applications

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/system/metrics` | Current snapshot |
| `GET` | `/system/metrics/history` | Aggregated history |
| `GET` | `/system/processes` | Process list |
| `GET` | `/system/health` | Human-readable health summary |
| `GET` | `/apps` | Installed/allowlisted applications |
| `GET` | `/apps/{app_id}` | Application detail |
| `POST` | `/apps/{app_id}/launch` | Controlled launch (policy applies) |
| `GET` | `/files/search` | Search approved roots |
| `GET` | `/files/read` | Read an approved file |

### Memory and audit

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/memory` | List memories |
| `POST` | `/memory` | Create a memory with consent |
| `GET` | `/memory/{memory_id}` | Read a memory |
| `PATCH` | `/memory/{memory_id}` | Edit content/metadata |
| `DELETE` | `/memory/{memory_id}` | Delete memory and vectors |
| `GET` | `/memory/search` | Semantic/keyword search |
| `GET` | `/audit` | Query audit events (redacted) |
| `GET` | `/audit/verify` | Verify the hash chain |
| `GET` | `/security/permissions` | Effective policy summary |
| `POST` | `/security/kill-switch` | Stop agents, schedules, token issuance |

### Settings

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/settings` | Effective settings |
| `PATCH` | `/settings` | Update user settings |
| `GET` | `/settings/providers` | Provider status |
| `POST` | `/settings/providers/{id}/test` | Test a provider without exposing keys |

### Message submission

```http
POST /api/v1/sessions/ses_01/messages
Content-Type: application/json
Authorization: Bearer <local-session-token>
```

```json
{
  "v": 1,
  "text": "Check my system performance and explain anything unusual.",
  "input_mode": "text",
  "client_message_id": "msg_client_01",
  "attachments": []
}
```

Response:

```json
{
  "v": 1,
  "message_id": "msg_01",
  "task_id": "tsk_01",
  "status": "accepted"
}
```

The response means "accepted", not "completed". Completion arrives over the event stream.

---

## 3. WebSocket protocol

### Connection

1. Client calls `POST /sessions/{id}/ws-ticket`.
2. Server returns a single-use, short-lived ticket.
3. Client connects to `/api/v1/ws?ticket=...&after_seq=0`.
4. Server validates ticket, origin, and session.
5. Server sends `server.ready`.

WebSocket tickets are not bearer tokens for REST. They expire quickly and are single-use.

### Client messages

```json
{
  "v": 1,
  "type": "client.message",
  "id": "cm_01",
  "data": {
    "text": "How is my system doing?",
    "client_message_id": "msg_client_01"
  }
}
```

| Type | Purpose |
|---|---|
| `client.message` | Submit text |
| `client.approval_decision` | Approve or reject a specific request |
| `client.cancel` | Cancel a task or plan |
| `client.voice_state` | Report push-to-talk state |
| `client.ping` | Liveness |

### Server events

```json
{
  "v": 1,
  "id": "evt_01",
  "type": "task.updated",
  "ts": "2026-01-01T10:00:00.000Z",
  "session_id": "ses_01",
  "seq": 42,
  "data": {
    "task_id": "tsk_01",
    "status": "RUNNING",
    "current_step_id": "stp_02"
  }
}
```

| Type | Purpose |
|---|---|
| `server.ready` | Connection accepted; includes replay window |
| `server.resync_required` | Client fell behind; re-fetch state via REST |
| `session.updated` | Session metadata |
| `message.created` | Persisted message |
| `assistant.delta` | Streaming response text |
| `assistant.completed` | Final verified response |
| `task.updated` | State transition |
| `plan.proposed` | Plan ready for review |
| `plan.updated` | Plan state change |
| `step.updated` | Step state change |
| `approval.requested` | Human decision required |
| `approval.resolved` | Approval decided/expired |
| `agent.updated` | Agent status |
| `tool.started` | Tool invocation started |
| `tool.finished` | Tool invocation finished |
| `system.metrics` | Coalesced metric snapshot |
| `notification.created` | Notification |
| `security.alert` | Security-relevant event |
| `error` | Non-fatal or fatal error |

### Ordering and replay

- `seq` is monotonic per session.
- Critical events are persisted and replayable with `after_seq`.
- High-frequency `system.metrics` events may be coalesced and dropped; the client must fetch a
  snapshot after reconnect.
- Events are applied idempotently by `id`.

### Backpressure

- The server limits per-connection queue depth.
- Metrics are coalesced to at most one per second.
- If a client falls behind, the server sends `server.resync_required` and the client re-fetches
  state via REST.

---

## 4. Intent contract

```json
{
  "v": 1,
  "intent": "system_diagnosis",
  "goal": "Explain current system performance and identify anomalies",
  "entities": {
    "time_range": "last_15m",
    "focus": ["cpu", "memory"]
  },
  "constraints": ["read_only"],
  "confidence": 0.93,
  "needs_clarification": false,
  "clarification_question": null
}
```

Rules:

- `confidence` below the configured threshold requires clarification for destructive or
  ambiguous tasks.
- `constraints` are advisory to the planner; policy is enforced later.
- The intent is not an authorization.

---

## 5. Plan contract

```json
{
  "v": 1,
  "plan_id": "pln_01",
  "session_id": "ses_01",
  "task_id": "tsk_01",
  "goal": "Check system performance",
  "max_risk": "L1",
  "budget": {
    "max_steps": 8,
    "max_tokens": 20000,
    "max_duration_s": 120
  },
  "steps": [
    {
      "step_id": "stp_01",
      "agent_id": "system",
      "capability": "system.read_metrics",
      "capability_version": "1.0.0",
      "args": {
        "window_s": 60,
        "include": ["cpu", "memory", "disk"]
      },
      "depends_on": [],
      "risk": "L1",
      "timeout_ms": 10000,
      "idempotency_key": "pln_01:stp_01",
      "rollback": null
    }
  ],
  "created_at": "2026-01-01T10:00:00.000Z",
  "plan_hash": "sha256:..."
}
```

### Validation rules

- `steps` is non-empty and within budget.
- `depends_on` references existing steps and forms a DAG.
- `capability` and version exist.
- `args` validates against the capability schema.
- Step risk does not exceed plan risk.
- All paths are within approved roots.
- All URLs are within the agent's egress allowlist.
- All executable references are allowlisted.
- A rollback, if present, references a real capability and valid args.
- Unknown fields are rejected.

---

## 6. Tool manifest contract

```json
{
  "v": 1,
  "name": "file.move",
  "version": "1.0.0",
  "description": "Move files within approved roots.",
  "risk": "L2",
  "scopes": ["fs:write"],
  "executor": "files",
  "input_schema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["operations"],
    "properties": {
      "operations": {
        "type": "array",
        "minItems": 1,
        "maxItems": 100,
        "items": {
          "type": "object",
          "additionalProperties": false,
          "required": ["from", "to"],
          "properties": {
            "from": {"type": "string", "minLength": 1},
            "to": {"type": "string", "minLength": 1}
          }
        }
      },
      "mode": {
        "type": "string",
        "enum": ["dry_run", "apply"],
        "default": "dry_run"
      }
    }
  },
  "output_schema": "file.move.output.v1.json",
  "idempotent": true,
  "reversible": true,
  "timeout_ms": 20000,
  "max_batch": 100,
  "approval": {
    "default": "required",
    "session_scope": "allowed",
    "max_session_ttl_s": 3600,
    "max_session_uses": 20
  }
}
```

---

## 7. Tool request and result

### Request

```json
{
  "v": 1,
  "request_id": "req_01",
  "capability": "file.move",
  "capability_version": "1.0.0",
  "args": {
    "operations": [
      {
        "from": "/home/user/Projects/alpha/notes.txt",
        "to": "/home/user/Projects/alpha/Documents/notes.txt"
      }
    ],
    "mode": "apply"
  },
  "context": {
    "session_id": "ses_01",
    "plan_id": "pln_01",
    "step_id": "stp_02",
    "agent_id": "file"
  },
  "approval_token": "eyJ...",
  "idempotency_key": "pln_01:stp_02",
  "deadline_ms": 20000,
  "dry_run": false
}
```

### Success

```json
{
  "v": 1,
  "request_id": "req_01",
  "ok": true,
  "data": {
    "moved": [
      {
        "from": "/home/user/Projects/alpha/notes.txt",
        "to": "/home/user/Projects/alpha/Documents/notes.txt"
      }
    ],
    "skipped": []
  },
  "meta": {
    "started_at": "2026-01-01T10:00:01.000Z",
    "finished_at": "2026-01-01T10:00:01.120Z",
    "duration_ms": 120,
    "executor": "files",
    "dry_run": false
  },
  "audit_id": "aud_01"
}
```

### Failure

```json
{
  "v": 1,
  "request_id": "req_01",
  "ok": false,
  "error": {
    "code": "POLICY_DENIED",
    "message": "The requested path is outside the approved roots.",
    "retryable": false,
    "details": {
      "path": "/etc/shadow"
    }
  },
  "audit_id": "aud_02"
}
```

The error message must not leak secret values.

---

## 8. Approval contracts

### Request

```json
{
  "v": 1,
  "approval_id": "apr_01",
  "session_id": "ses_01",
  "plan_id": "pln_01",
  "step_id": "stp_02",
  "capability": "file.move",
  "capability_version": "1.0.0",
  "risk": "L2",
  "summary": "Move 1 file into Documents",
  "effects": [
    {
      "type": "file_move",
      "from": "/home/user/Projects/alpha/notes.txt",
      "to": "/home/user/Projects/alpha/Documents/notes.txt"
    }
  ],
  "reversible": true,
  "rollback_summary": "Move the file back to its original path.",
  "args_hash": "sha256:...",
  "plan_hash": "sha256:...",
  "expires_at": "2026-01-01T10:05:00.000Z",
  "created_at": "2026-01-01T10:00:00.000Z",
  "options": [
    "approve_once",
    "approve_for_session",
    "reject"
  ]
}
```

`approve_for_session` is unavailable for L3 and for capabilities whose manifest disallows it.

### Decision

```json
{
  "v": 1,
  "approval_id": "apr_01",
  "decision": "approve_once",
  "decided_at": "2026-01-01T10:00:10.000Z",
  "presence_proof": {
    "method": "local_session",
    "nonce": "base64url..."
  }
}
```

The presence proof must be issued by the trusted local UI/session, not by the model.

### Token

```json
{
  "v": 1,
  "token_id": "tok_01",
  "approval_id": "apr_01",
  "plan_id": "pln_01",
  "step_id": "stp_02",
  "capability": "file.move",
  "capability_version": "1.0.0",
  "args_hash": "sha256:...",
  "resource_scope": ["/home/user/Projects/alpha"],
  "risk": "L2",
  "issued_at": "2026-01-01T10:00:10.000Z",
  "expires_at": "2026-01-01T10:05:10.000Z",
  "nonce": "base64url...",
  "audience": "jarvis-executord",
  "signature": "base64url..."
}
```

The token is never sent to a model provider and never displayed to the user as a secret.

---

## 9. Executor RPC

Transport: Unix domain socket at `$XDG_RUNTIME_DIR/jarvis/executor.sock`, mode `0600`.
Protocol: length-prefixed JSON or newline-delimited JSON with a maximum frame size. The
implementation must enforce the frame limit before allocation.

The request and result shapes are the same as the tool request/result above, with an additional
transport envelope:

```json
{
  "v": 1,
  "rpc_id": "rpc_01",
  "request": { "...": "tool request" }
}
```

### Executor checks, in order

1. Frame size and JSON validity.
2. Protocol version.
3. Peer credentials.
4. Capability known and enabled.
5. Input schema.
6. Token signature and audience.
7. Token expiry.
8. Plan/step/capability/args binding.
9. Resource scope.
10. Nonce unused.
11. Idempotency key state.
12. Rate and concurrency limits.
13. Deadline.
14. Execute.
15. Validate output schema.
16. Audit success or failure.

Any failure before execution returns a denial. A failure after partial execution must return a
structured partial result and trigger reconciliation.

---

## 10. Error codes

| Code | Meaning | Retryable |
|---|---|---|
| `INVALID_REQUEST` | Malformed envelope or fields | No |
| `SCHEMA_VALIDATION_FAILED` | Args do not match schema | No |
| `UNKNOWN_CAPABILITY` | Capability/version not registered | No |
| `POLICY_DENIED` | Policy says no | No |
| `APPROVAL_REQUIRED` | Missing approval token | No (request approval) |
| `APPROVAL_INVALID` | Bad signature/binding | No |
| `APPROVAL_EXPIRED` | Token expired | No (request new approval) |
| `APPROVAL_REPLAYED` | Nonce already used | No |
| `SCOPE_DENIED` | Outside agent/user scope | No |
| `PATH_DENIED` | Path escape or protected path | No |
| `TIMEOUT` | Deadline exceeded | Conditional |
| `CANCELLED` | User or orchestrator cancelled | No |
| `CONFLICT` | Idempotency or state conflict | No |
| `NOT_FOUND` | Resource missing | No |
| `RATE_LIMITED` | Limit exceeded | Yes with backoff |
| `EXECUTOR_UNAVAILABLE` | Executor down/unreachable | Yes |
| `POLICY_UNAVAILABLE` | Policy down | No for mutations |
| `AUDIT_UNAVAILABLE` | Audit down | No for mutations |
| `INTERNAL` | Unexpected error | Conditional |

The UI must translate codes into honest messages. It must not say "done" for any error.

---

## 11. State transition contract

The API rejects invalid transitions with `CONFLICT`:

```text
PENDING -> RUNNING | CANCELLED
RUNNING -> SUCCEEDED | FAILED | CANCELLED
FAILED -> ROLLING_BACK | FAILED
SUCCEEDED -> ROLLED_BACK (only through an explicit rollback action)
```

A task cannot move from `FAILED` to `COMPLETED`. A cancelled task cannot silently resume.

---

## 12. Versioning

- Every wire object carries `v`.
- Breaking changes require a new version and a migration path.
- Capability versions are independent of protocol versions.
- The executor rejects unsupported versions; it does not guess.
- Deprecated fields remain readable for one minor release, then are removed with a migration
  note.
- The OpenAPI document and JSON Schemas are generated or checked in CI.

---

## 13. Authentication and local transport

- Bind HTTP to `127.0.0.1`, never `0.0.0.0` by default.
- Use a per-session bearer token generated at startup and stored in memory.
- WebSocket uses a short-lived, single-use ticket.
- Validate `Origin` for browser connections.
- Unix sockets use filesystem permissions and peer credential checks.
- No cross-origin access by default.
- The executor is never exposed on TCP.
- The UI cannot read the token-signing key or provider keys.

---

## 14. Contract test requirements

Every schema needs:

- a valid example;
- an invalid example for each rejection rule;
- a canonicalization test;
- a round-trip test in Python and TypeScript;
- a version compatibility test;
- a hash stability test.

The plan, approval, and tool contracts are security-critical and require review by the security
owner before implementation.
