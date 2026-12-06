# 03 — Complete Folder Structure

**Status:** Planned target layout. Only `README.md` and `docs/` exist at the time of writing.
No application code has been created yet.

The layout separates four things that must not blur together:

1. **Control plane** — reasoning, planning, agents, memory, API.
2. **Execution plane** — the only code allowed to touch the operating system.
3. **Presentation** — the desktop shell and visualization.
4. **Kernel experiment** — a separate bootable research track.

---

## Top-level tree

```text
JarvisOS/
├── README.md
├── LICENSE
├── .gitignore
├── .editorconfig
├── .env.example
├── Makefile
├── pyproject.toml                     # workspace-level tool configuration only
├── uv.lock                            # Python lockfile, committed
├── docs/
│   ├── README.md
│   ├── 01-architecture.md
│   ├── 02-diagrams.md
│   ├── 03-folder-structure.md
│   ├── 04-technology-stack.md
│   ├── 05-roadmap.md
│   ├── 06-phase-1-plan.md
│   ├── 07-security-model.md
│   ├── 08-protocols.md
│   ├── 09-data-model.md
│   ├── 10-kernel-track.md
│   ├── 11-testing-strategy.md
│   ├── 12-operations.md
│   └── adr/
│       └── README.md
│
├── backend/                           # Control plane: jarvisd
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   │   ├── env.py
│   │   └── versions/
│   ├── src/
│   │   └── jarvis/
│   │       ├── __init__.py
│   │       ├── __main__.py
│   │       ├── main.py                 # ASGI app entry point
│   │       ├── config.py               # typed settings, env/TOML loading
│   │       ├── logging.py              # structured logging + redaction
│   │       ├── api/
│   │       │   ├── app.py
│   │       │   ├── deps.py
│   │       │   ├── errors.py
│   │       │   ├── middleware.py
│   │       │   ├── rest/
│   │       │   │   ├── health.py
│   │       │   │   ├── sessions.py
│   │       │   │   ├── messages.py
│   │       │   │   ├── plans.py
│   │       │   │   ├── approvals.py
│   │       │   │   ├── tasks.py
│   │       │   │   ├── agents.py
│   │       │   │   ├── system.py
│   │       │   │   ├── apps.py
│   │       │   │   ├── files.py
│   │       │   │   ├── memory.py
│   │       │   │   ├── audit.py
│   │       │   │   └── settings.py
│   │       │   └── ws/
│   │       │       ├── gateway.py
│   │       │       ├── events.py
│   │       │       └── auth.py
│   │       ├── core/
│   │       │   ├── session.py
│   │       │   ├── context.py
│   │       │   ├── state_machine.py
│   │       │   ├── intent/
│   │       │   │   ├── service.py
│   │       │   │   ├── schemas.py
│   │       │   │   └── prompts.py
│   │       │   ├── planner/
│   │       │   │   ├── planner.py
│   │       │   │   ├── validator.py
│   │       │   │   ├── normalizer.py
│   │       │   │   ├── schemas.py
│   │       │   │   └── prompts.py
│   │       │   ├── orchestrator/
│   │       │   │   ├── engine.py
│   │       │   │   ├── dispatcher.py
│   │       │   │   ├── approval.py
│   │       │   │   ├── retry.py
│   │       │   │   ├── rollback.py
│   │       │   │   └── verifier.py
│   │       │   └── response/
│   │       │       ├── composer.py
│   │       │       └── schemas.py
│   │       ├── agents/
│   │       │   ├── base.py
│   │       │   ├── registry.py
│   │       │   ├── schemas.py
│   │       │   ├── system/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── file/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── developer/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── research/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── automation/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── security/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   ├── memory/
│   │       │   │   ├── agent.py
│   │       │   │   ├── prompts.py
│   │       │   │   └── tools.py
│   │       │   └── communication/
│   │       │       ├── agent.py
│   │       │       ├── prompts.py
│   │       │       └── tools.py
│   │       ├── capabilities/
│   │       │   ├── registry.py
│   │       │   ├── schema.py
│   │       │   ├── gateway.py
│   │       │   ├── manifests/
│   │       │   │   ├── system.read_metrics.json
│   │       │   │   ├── system.list_processes.json
│   │       │   │   ├── file.search.json
│   │       │   │   ├── file.read.json
│   │       │   │   ├── file.move.json
│   │       │   │   ├── file.copy.json
│   │       │   │   ├── file.trash.json
│   │       │   │   ├── file.restore.json
│   │       │   │   ├── app.list.json
│   │       │   │   ├── app.launch.json
│   │       │   │   ├── dev.run_task.json
│   │       │   │   ├── net.fetch.json
│   │       │   │   └── schedule.upsert.json
│   │       │   └── tests/
│   │       ├── memory/
│   │       │   ├── store.py
│   │       │   ├── vectors.py
│   │       │   ├── retrieval.py
│   │       │   ├── consent.py
│   │       │   ├── retention.py
│   │       │   └── schemas.py
│   │       ├── llm/
│   │       │   ├── base.py
│   │       │   ├── registry.py
│   │       │   ├── openai_compatible.py
│   │       │   ├── ollama.py
│   │       │   ├── fake.py                # tests only
│   │       │   ├── schemas.py
│   │       │   └── token_budget.py
│   │       ├── security/
│   │       │   ├── policy.py
│   │       │   ├── risk.py
│   │       │   ├── approvals.py
│   │       │   ├── tokens.py
│   │       │   ├── audit.py
│   │       │   ├── secrets.py
│   │       │   ├── redaction.py
│   │       │   └── kill_switch.py
│   │       ├── telemetry/
│   │       │   ├── collector.py
│   │       │   ├── sources.py
│   │       │   ├── detectors.py
│   │       │   ├── ring_buffer.py
│   │       │   └── schemas.py
│   │       ├── clients/
│   │       │   └── voice.py             # client for the optional voice service
│   │       ├── events/
│   │       │   ├── bus.py
│   │       │   ├── envelope.py
│   │       │   └── types.py
│   │       ├── storage/
│   │       │   ├── db.py
│   │       │   ├── models.py
│   │       │   ├── repositories.py
│   │       │   └── migrations.py
│   │       └── utils/
│   │           ├── canonical_json.py
│   │           ├── clock.py
│   │           ├── ids.py
│   │           └── paths.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── unit/
│   │   ├── contract/
│   │   ├── integration/
│   │   └── security/
│   └── scripts/
│       ├── seed_dev.py
│       └── check_policy.py
│
├── contracts/                         # Versioned wire contracts, shared by Python/TS
│   ├── README.md
│   ├── v1/
│   │   ├── event-envelope.v1.json
│   │   ├── intent.v1.json
│   │   ├── plan.v1.json
│   │   ├── plan-step.v1.json
│   │   ├── tool-manifest.v1.json
│   │   ├── tool-request.v1.json
│   │   ├── tool-result.v1.json
│   │   ├── approval-request.v1.json
│   │   ├── approval-decision.v1.json
│   │   ├── approval-token.v1.json
│   │   ├── agent-spec.v1.json
│   │   ├── agent-result.v1.json
│   │   ├── executor-rpc.v1.json
│   │   └── error.v1.json
│   ├── fixtures/
│   │   ├── valid/
│   │   └── invalid/
│   └── generated/                     # generated types; never hand-edited
│
├── executor/                          # Execution plane: jarvis-executord
│   ├── pyproject.toml
│   ├── src/
│   │   └── jarvis_executor/
│   │       ├── __init__.py
│   │       ├── __main__.py
│   │       ├── main.py
│   │       ├── config.py
│   │       ├── protocol.py             # internal RPC envelope
│   │       ├── server.py               # Unix socket server
│   │       ├── broker.py               # capability dispatch + token checks
│   │       ├── idempotency.py
│   │       ├── timeouts.py
│   │       ├── tools/
│   │       │   ├── base.py
│   │       │   ├── system_info.py
│   │       │   ├── processes.py
│   │       │   ├── files.py
│   │       │   ├── trash.py
│   │       │   ├── apps.py
│   │       │   ├── dev.py
│   │       │   ├── network.py
│   │       │   └── notifications.py
│   │       ├── sandbox/
│   │       │   ├── limits.py
│   │       │   ├── bwrap.py
│   │       │   ├── systemd.py
│   │       │   └── argv.py
│   │       ├── audit.py
│   │       └── paths.py
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── security/
│
├── voice/                             # Optional standalone voice service
│   ├── pyproject.toml
│   └── src/
│       └── jarvis_voice/
│           ├── __main__.py
│           ├── capture.py
│           ├── vad.py
│           ├── wakeword.py
│           ├── stt.py
│           ├── tts.py
│           └── protocol.py
│
├── frontend/                          # Desktop shell
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── index.html
│   ├── public/
│   │   ├── icons/
│   │   └── audio/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── router.tsx
│   │   ├── api/
│   │   │   ├── client.ts
│   │   │   ├── sessions.ts
│   │   │   ├── tasks.ts
│   │   │   ├── system.ts
│   │   │   ├── memory.ts
│   │   │   └── audit.ts
│   │   ├── ws/
│   │   │   ├── client.ts
│   │   │   ├── reducer.ts
│   │   │   └── types.ts
│   │   ├── state/
│   │   │   ├── sessionStore.ts
│   │   │   ├── taskStore.ts
│   │   │   ├── systemStore.ts
│   │   │   └── uiStore.ts
│   │   ├── features/
│   │   │   ├── chat/
│   │   │   ├── voice/
│   │   │   ├── orb/
│   │   │   ├── system/
│   │   │   ├── tasks/
│   │   │   ├── agents/
│   │   │   ├── apps/
│   │   │   ├── files/
│   │   │   ├── memory/
│   │   │   ├── security/
│   │   │   ├── notifications/
│   │   │   └── settings/
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   ├── panels/
│   │   │   ├── cards/
│   │   │   ├── charts/
│   │   │   └── ui/
│   │   ├── visualization/
│   │   │   ├── Orb/
│   │   │   ├── AgentGraph/
│   │   │   ├── Particles/
│   │   │   └── shaders/
│   │   ├── styles/
│   │   │   ├── globals.css
│   │   │   └── tokens.css
│   │   ├── lib/
│   │   │   ├── format.ts
│   │   │   ├── time.ts
│   │   │   └── accessibility.ts
│   │   └── test/
│   ├── src-tauri/
│   │   ├── Cargo.toml
│   │   ├── tauri.conf.json
│   │   ├── capabilities/
│   │   │   └── default.json
│   │   └── src/
│   │       ├── main.rs
│   │       └── commands.rs
│   └── tests/
│       ├── unit/
│       └── e2e/
│
├── kernel/                            # Separate experimental track
│   ├── Makefile
│   ├── linker.ld
│   ├── README.md
│   ├── boot/
│   │   ├── boot.asm
│   │   └── multiboot2.asm
│   ├── arch/
│   │   └── x86_64/
│   │       ├── gdt.c
│   │       ├── gdt.asm
│   │       ├── idt.c
│   │       ├── idt.asm
│   │       ├── isr.asm
│   │       ├── paging.c
│   │       └── syscall.asm
│   ├── kernel/
│   │   ├── main.c
│   │   ├── console.c
│   │   ├── panic.c
│   │   ├── pmm.c
│   │   ├── vmm.c
│   │   ├── heap.c
│   │   ├── scheduler.c
│   │   ├── task.c
│   │   ├── syscall.c
│   │   ├── vfs.c
│   │   ├── ramfs.c
│   │   └── ipc.c
│   ├── drivers/
│   │   ├── serial.c
│   │   ├── timer.c
│   │   ├── keyboard.c
│   │   └── vga.c
│   ├── include/
│   │   └── jarvis/
│   ├── user/
│   │   ├── init.c
│   │   └── libc/
│   ├── tests/
│   │   ├── boot_qemu.sh
│   │   └── serial_expect.sh
│   └── tools/
│       ├── iso.sh
│       └── debug.sh
│
├── config/
│   ├── jarvis.example.toml
│   ├── policies/
│   │   ├── default.yaml
│   │   ├── file-agent.yaml
│   │   ├── developer-agent.yaml
│   │   └── network.yaml
│   ├── agents/
│   │   ├── system.yaml
│   │   ├── file.yaml
│   │   ├── developer.yaml
│   │   ├── research.yaml
│   │   ├── automation.yaml
│   │   ├── security.yaml
│   │   ├── memory.yaml
│   │   └── communication.yaml
│   └── capabilities/
│       └── allowed.yaml
│
├── deploy/
│   ├── systemd/
│   │   ├── jarvisd.service
│   │   ├── jarvis-executord.service
│   │   └── jarvis-voiced.service
│   ├── desktop/
│   │   └── jarvis.desktop
│   ├── packaging/
│   │   ├── debian/
│   │   └── appimage/
│   └── vm/
│       ├── qemu-kernel.sh
│       └── cloud-init.yaml
│
├── scripts/
│   ├── dev/
│   │   ├── bootstrap.sh
│   │   ├── run_backend.sh
│   │   ├── run_frontend.sh
│   │   └── run_executor.sh
│   ├── ci/
│   │   ├── lint.sh
│   │   ├── test.sh
│   │   └── security_scan.sh
│   ├── security/
│   │   ├── check_approval_replay.py
│   │   ├── check_path_escape.py
│   │   └── check_prompt_injection.py
│   └── kernel/
│       ├── build.sh
│       └── run_qemu.sh
│
├── tests/                             # Cross-component and black-box tests
│   ├── contract/
│   │   ├── test_openapi.py
│   │   ├── test_ws_events.py
│   │   ├── test_plan_schema.py
│   │   └── test_tool_manifests.py
│   ├── integration/
│   │   ├── test_read_only_system_flow.py
│   │   ├── test_file_move_approval.py
│   │   ├── test_cancel_and_rollback.py
│   │   └── test_executor_crash_recovery.py
│   ├── security/
│   │   ├── test_path_traversal.py
│   │   ├── test_symlink_escape.py
│   │   ├── test_approval_replay.py
│   │   ├── test_token_forgery.py
│   │   ├── test_prompt_injection.py
│   │   ├── test_ssrf.py
│   │   └── test_audit_tamper.py
│   ├── e2e/
│   │   ├── test_desktop_smoke.py
│   │   ├── test_voice_opt_in.py
│   │   └── test_kill_switch.py
│   └── fixtures/
│       ├── projects/
│       ├── malicious_documents/
│       └── telemetry/
│
└── .github/
    └── workflows/
        ├── backend.yml
        ├── frontend.yml
        ├── security.yml
        ├── kernel.yml
        └── release.yml
```

---

## Ownership rules

| Path | Owner | Boundary |
|---|---|---|
| `backend/` | Control-plane team | Must not import `executor` internals |
| `executor/` | Execution-plane team | Must not import `backend` or call an LLM |
| `voice/` | Voice team | Produces transcripts; no tool privileges |
| `frontend/` | UI team | Consumes API/WS; no direct OS access |
| `kernel/` | Systems team | Separate build and test pipeline |
| `config/policies/` | Security owner | Human-reviewed; not editable by agents |
| `docs/` | Whole project | Architecture and operational truth |

---

## Import boundaries

Enforced with linters and CI:

```text
backend  ->  executor        forbidden
executor ->  backend         forbidden
executor ->  llm provider    forbidden
frontend ->  executor        forbidden
frontend ->  OS APIs         forbidden (Tauri commands are allowlisted and thin)
kernel   ->  Python          forbidden
```

Shared wire schemas should live in a small generated or duplicated contract package, not by
importing service internals. In Phase 1, JSON Schema files are the source of truth; generated
Python and TypeScript types are added when the contracts stabilize.

---

## Files deliberately not created yet

The following are implementation artifacts and are intentionally absent until Phase 1 is
approved:

- Python packages and lockfiles;
- `package.json` and frontend source;
- kernel source;
- systemd units;
- policy YAML;
- database migrations;
- CI workflows.

Creating empty placeholder modules that pretend to work would violate the project rule against
fake functionality.
