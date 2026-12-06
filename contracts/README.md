# Wire Contracts

Versioned JSON Schemas shared by the Python control plane, the Python execution plane, and the
TypeScript desktop shell. Contracts are the reviewable source of truth for every object that crosses
a process or trust boundary.

## Layout

```text
contracts/
├── README.md
├── v1/                    # Versioned schemas (draft 2020-12)
└── fixtures/
    ├── valid/             # One valid sample per schema
    └── invalid/           # One invalid sample per schema
```

Every schema file is `*.v<N>.json` and carries an absolute `$id` under
`https://jarvis.local/contracts/`. Fixtures are named after the schema stem with the version removed
(`plan.v1.json` → `fixtures/valid/plan.json`).

## Rules

- Adding or changing a field requires a version bump and a migration note.
- Unknown fields are rejected (`additionalProperties: false`) on security-sensitive objects.
- Timestamps are RFC 3339 UTC with millisecond precision and a trailing `Z`.
- Hashes are `sha256:` followed by 64 lowercase hex characters.
- Risk levels are exactly `L1`, `L2`, or `L3`.
- IDs are prefixed by type: `ses_`, `pln_`, `stp_`, `tsk_`, `apr_`, `tok_`, `evt_`, `req_`, `msg_`.

## Validation

```bash
uv run pytest tests/contract -q
```

CI validates every fixture against its schema in both Python and TypeScript. A schema without a
valid fixture and an invalid fixture fails the contract test.

## Canonical JSON

Approval binding and audit hashing use canonical JSON: sorted keys, no insignificant whitespace,
UTF-8, no `NaN`/`Infinity`, and no silent Unicode normalization. See
[`docs/08-protocols.md`](../docs/08-protocols.md).
