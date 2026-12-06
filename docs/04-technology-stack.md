# 04 — Technology and Dependency Stack

**Status:** Phase 1 proposal. Exact versions are pinned at implementation time; this document
fixes the major lines, roles, and rejection criteria.

---

## 1. Selection principles

1. **Boring core, ambitious surface.** Use stable, well-understood infrastructure for
   security-critical paths; reserve novelty for the user experience and agent design.
2. **Local-first by default.** A usable system must run without a cloud account.
3. **Provider independence.** No LLM vendor may own the orchestration contract.
4. **Observable state machines.** Avoid opaque agent frameworks that hide tool calls, retries,
   or costs.
5. **Small privilege surface.** The executor has fewer dependencies than the control plane.
6. **Linux-native.** Use `/proc`, cgroups v2, D-Bus, XDG, systemd user services, and Unix
   sockets instead of inventing a parallel OS API.
7. **Reproducible builds.** Lockfiles, pinned toolchains, SBOMs, and CI.
8. **No secrets in source.** `.env` is for local development only; production secrets use the OS
   keyring.

---

## 2. Language and runtime

| Area | Choice | Rationale |
|---|---|---|
| Control plane | **Python 3.12+** | Fast iteration, strong AI/ML ecosystem, good async support. |
| Execution plane | **Python 3.12+** initially | Shared schemas and rapid delivery; privilege boundary is process/sandbox, not language. |
| Frontend | **TypeScript 5.x + React 19** | Typed UI, large ecosystem, strong visualization support. |
| Desktop host | **Tauri 2** (recommended) | Smaller attack surface and binary size than Electron; explicit capability allowlist. |
| Kernel | **C17 + NASM** | Direct hardware control, predictable ABI, suitable for a teaching/research kernel. |
| Build orchestration | **Make / Just + shell scripts** | Transparent and debuggable; no hidden build magic. |
| Python packaging | **uv** | Fast, lockfile-based, reproducible environments. |
| Node packaging | **npm** (or pnpm if the team prefers) | Lockfile committed; one package manager only. |

### Why not Electron?

Electron is viable and has broader familiarity, but Tauri gives a smaller default surface and
forces explicit IPC capabilities. The frontend remains a normal React app, so switching the
wrapper later is possible. The browser build is the primary development target; Tauri is the
packaged desktop host.

### Why not a heavy agent framework?

LangChain, LangGraph, CrewAI, and similar frameworks are useful for prototypes, but the security
model here depends on explicit state, typed tool calls, deterministic validation, and auditable
retries. A custom orchestrator with a small provider adapter is easier to reason about. A
framework may be evaluated later for non-critical research workflows, never for the policy path.

---

## 3. Backend dependencies

### Core

| Package | Role | Phase |
|---|---|---|
| `fastapi` | HTTP API and OpenAPI generation | 1 |
| `uvicorn[standard]` | ASGI server | 1 |
| `pydantic` v2 | Schemas and validation | 1 |
| `pydantic-settings` | Typed configuration | 1 |
| `httpx` | Async model/provider calls | 1 |
| `tenacity` | Bounded retries with backoff | 3 |
| `structlog` | Structured, redacted logging | 1 |
| `orjson` | Fast JSON serialization | 2 |
| `python-ulid` or `uuid7` | Sortable IDs | 1 |
| `cryptography` | Ed25519 approval tokens, AES-GCM fields | 1 |
| `keyring` | OS secret storage | 2 |
| `psutil` | Cross-platform system metrics fallback | 2 |
| `apscheduler` | Persistent scheduled jobs | 5 |
| `sqlalchemy` 2.x | Relational persistence | 1 |
| `alembic` | Migrations | 1 |
| `aiosqlite` | Async SQLite driver | 1 |
| `sqlite-vec` | Local vector search extension | 4 |
| `python-multipart` | File upload if needed | 2 |
| `websockets` | WebSocket support/testing | 1 |

### AI and voice

| Package | Role | Phase | Notes |
|---|---|---|---|
| `openai` | OpenAI-compatible client | 3 | Used through the provider adapter, not directly by agents. |
| `ollama` (HTTP) | Local model provider | 3 | Prefer direct HTTP calls; no mandatory SDK. |
| `tiktoken` or provider counter | Token budgeting | 3 | Provider-specific; budget is advisory. |
| `sentence-transformers` or `fastembed` | Local embeddings | 4 | Heavy dependency; optional extra. |
| `faster-whisper` | Local speech-to-text | 6 | Optional, model download required. |
| `piper-tts` | Local text-to-speech | 6 | Optional, model download required. |
| `openwakeword` | Local wake word | 6 | Opt-in only. |
| `webrtcvad` or `silero-vad` | Voice activity detection | 6 | Prefer Silero if packaging allows. |
| `sounddevice` | Audio capture/playback | 6 | Requires OS audio permissions. |

### Security and system integration

| Package / system | Role | Phase |
|---|---|---|
| `cryptography` | Sign/verify capability tokens; encrypt sensitive fields | 1 |
| `keyring` | Store provider keys and local signing keys | 2 |
| `psutil` | Metrics and process inspection | 2 |
| `pywin32` | Not used on Linux target | — |
| `dbus-next` or `jeepney` | D-Bus integration for desktop notifications/apps | 5 |
| `systemd` user units | Service lifecycle and sandboxing | 2 |
| `bubblewrap` (`bwrap`) | Per-command filesystem/network sandbox | 5 |
| `systemd-run --user --scope` | cgroup limits for developer tasks | 5 |
| `seccomp` / `libseccomp` | Syscall filtering where practical | 8 |
| `AppArmor` or `SELinux` | Optional host-level confinement | 8 |
| `trash-cli` or XDG trash spec | Reversible file deletion | 5 |

### Development and quality

| Tool | Role |
|---|---|
| `pytest`, `pytest-asyncio` | Python tests |
| `hypothesis` | Property-based tests for parsers, paths, schemas |
| `pytest-httpx` / `respx` | Provider/network test doubles |
| `ruff` | Lint and format |
| `mypy` or `pyright` | Static typing |
| `bandit` | Python security lint |
| `pip-audit` | Dependency vulnerability scan |
| `pre-commit` | Local quality gates |
| `coverage.py` | Coverage reporting |

---

## 4. Frontend dependencies

| Package | Role |
|---|---|
| `react`, `react-dom` | UI runtime |
| `typescript` | Type safety |
| `vite` | Dev server and build |
| `tailwindcss` | Design system utilities |
| `framer-motion` | Meaningful transitions, reduced-motion aware |
| `three`, `@react-three/fiber`, `@react-three/drei` | Orb, particles, agent graph |
| `zustand` | Local UI/task state |
| `@tanstack/react-query` | Server state, caching, refetch |
| `lucide-react` | Icon set |
| `clsx`, `tailwind-merge` | Class composition |
| `recharts` or `visx` | System charts |
| `zod` | Runtime validation of API/WS payloads |
| `date-fns` | Time formatting |
| `vitest` | Unit tests |
| `@testing-library/react` | Component tests |
| `playwright` | End-to-end browser tests |
| `eslint`, `prettier` | Lint and format |
| `@tauri-apps/api` | Tauri IPC client |
| `tauri` (Rust crate) | Desktop shell |

### Charting note

Use one charting library, not several. `recharts` is sufficient for CPU/memory/disk; the orb and
agent graph use Three.js directly. Avoid rendering live charts with Three.js unless there is a
measured need.

---

## 5. Data stores

| Store | Choice | Why |
|---|---|---|
| Relational | **SQLite 3 with WAL** | Single-user local desktop, zero administration, reliable backups. |
| Full-text | **SQLite FTS5** | Keyword recall over messages, memories, and file metadata. |
| Vectors | **sqlite-vec** | Keeps semantic retrieval local and in the same file. |
| Audit | **SQLite append-only table + hash chain** | Simple, queryable, tamper-evident. |
| Secrets | **OS keyring** (Secret Service / GNOME Keyring / KWallet) | Never store raw secrets in SQLite. |
| Cache/queue | **In-process asyncio bus** initially | Avoid Redis until there is a measured need. |
| Multi-user future | **PostgreSQL + pgvector** | Optional migration path, not a v1 requirement. |

### Why SQLite first

The target is a single-user desktop. SQLite avoids a database daemon, simplifies backup and
uninstall, and keeps the privacy story understandable. The repository layer isolates SQL so a
future PostgreSQL backend remains possible.

### Backup rules

- Back up the database with SQLite's online backup API or `VACUUM INTO`, not by copying a live
  WAL file.
- Include config and policy files, but never include keyring secrets.
- Provide an export format for memories and conversations.
- Deleting the data directory plus keyring entries must remove all user data.

---

## 6. Model gateway

### Required interface

```python
class ModelProvider(Protocol):
    async def complete(
        self,
        *,
        messages: list[Message],
        response_schema: type[BaseModel] | None,
        tools: list[ToolSpec] | None,
        max_tokens: int,
        temperature: float,
        timeout_s: float,
    ) -> ModelResult: ...
```

### Providers

| Provider | Use | Notes |
|---|---|---|
| **Ollama** | Local default | Easy local setup; model quality depends on hardware. |
| **OpenAI-compatible** | Remote or self-hosted | Works with many gateways and vLLM. |
| **Anthropic** (optional) | High-quality reasoning | Adapter only; no vendor-specific logic in agents. |
| **Fake provider** | Tests | Deterministic, schema-valid, never used in production. |

### Structured output policy

- Prefer provider-native JSON schema/structured output when available.
- Otherwise use strict JSON parsing plus one repair attempt.
- Reject output that fails schema validation; never "best effort" execute a malformed plan.
- Log token counts and latency, not full sensitive prompts.
- Enforce per-task token and cost budgets.

---

## 7. System integration choices

| Concern | Choice | Notes |
|---|---|---|
| Metrics | `/proc`, `/sys`, `psutil` | Prefer direct kernel interfaces where stable. |
| Process control | `psutil` + `os.kill` behind executor | Level 3 for termination. |
| File operations | Python `os`/`pathlib` with `openat2`-style safety where available | No shell globbing. |
| App launch | XDG `.desktop` parsing + `gio launch` or direct argv | Validate desktop entry; no arbitrary command. |
| Notifications | D-Bus `org.freedesktop.Notifications` | Fallback to in-app notification center. |
| Window management | EWMH / compositor-specific D-Bus where available | Feature-detect; degrade honestly. |
| Scheduling | APScheduler with SQLite job store | Jobs are declarative plan templates. |
| Service management | systemd user units | Never install system-wide units without approval. |
| Audio | PipeWire/PulseAudio via `sounddevice` | Respect OS microphone permissions. |

---

## 8. Kernel toolchain

| Tool | Role |
|---|---|
| `gcc` or `clang` (x86_64-elf target preferred) | C17 compilation |
| `nasm` | Assembly |
| `ld.lld` or GNU `ld` | Linking |
| `grub-mkrescue`, `xorriso` | Bootable ISO |
| `qemu-system-x86_64` | Testing |
| `gdb` + QEMU `-s -S` | Debugging |
| `mtools` | ISO/image manipulation if needed |
| `objdump`, `readelf`, `nm` | Inspection |

Kernel builds must be reproducible enough to boot the same ISO in CI. The kernel is not part of
the Python dependency graph.

---

## 9. Development environment

### Target

- **Primary:** Ubuntu 24.04 LTS or Fedora Workstation (latest stable).
- **Secondary:** Debian stable, Arch (best effort).
- **Windows:** WSL2 with a Linux distribution for backend/executor/voice/kernel work. The
  Tauri shell may be built on Windows during UI development, but system integration tests run
  on Linux.

### Required tools

```text
Python 3.12+        uv
Node.js 22 LTS      npm
Rust stable         cargo (for Tauri)
Git                 make
gcc/clang           nasm
qemu-system-x86_64  grub-mkrescue
```

### Current host caveat

The current Windows workspace does not yet have Python, Node.js, Git, or the Linux toolchain
installed. Phase 1 setup must either:

1. provision WSL2 and work there, or
2. use a Linux VM as the development and test environment.

The project should not attempt to fake Linux system integration on Windows.

---

## 10. Versioning and supply chain

- Commit `uv.lock` and `package-lock.json`.
- Pin GitHub Actions by commit SHA, not floating tags.
- Generate an SBOM for releases (CycloneDX or SPDX).
- Run `pip-audit`, `npm audit`, and a secret scanner in CI.
- Sign release artifacts where practical.
- Do not auto-update dependencies without tests.
- Keep the executor dependency set smaller than the control plane's.
- Vendor no binaries without checksums and provenance.

---

## 11. Rejected or deferred choices

| Choice | Decision | Reason |
|---|---|---|
| Electron | Deferred | Larger surface; Tauri meets the need. |
| LangChain/LangGraph for the control path | Rejected for v1 | Harder to audit and constrain. |
| Redis | Deferred | In-process bus is enough for one user. |
| PostgreSQL | Deferred | SQLite is a better desktop default. |
| Docker for runtime | Rejected | Desktop OS integration and audio/GUI access are awkward. |
| Cloud-only LLM | Rejected as default | Privacy and offline usability. |
| Always-on cloud wake word | Rejected | Microphone privacy. |
| Raw shell tool | Rejected | Violates the core security invariant. |
| LLM in kernel | Rejected | Not technically meaningful for this project stage. |
| Full microkernel | Deferred | The kernel experiment is minimal and educational. |

---

## 12. Dependency acceptance checklist

Before adding a dependency:

- Is it actively maintained?
- Is the license compatible with the project?
- Does it run on the target Linux baseline?
- Can it be sandboxed or avoided in the executor?
- Does it phone home by default? Can that be disabled?
- Does it bring native extensions or binary blobs?
- Is there a smaller alternative?
- Is it needed in Phase 1, or can it wait?
- Does it have a credible security history?
- Can it be removed without rewriting the architecture?
