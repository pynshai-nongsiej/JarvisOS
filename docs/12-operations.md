# 12 — Operations Guide

**Status:** Planned operations. Commands are the intended interface and will be implemented in
Phase 1B and later. Nothing here should be treated as a working install today.

---

## 1. Supported baseline

| Component | Supported |
|---|---|
| Primary Linux | Ubuntu 24.04 LTS |
| Secondary Linux | Fedora Workstation (latest stable) |
| Desktop | GNOME first; KDE best effort |
| Display | Wayland preferred; X11 fallback where required |
| Audio | PipeWire preferred; PulseAudio fallback |
| Python | 3.12+ |
| Node.js | 22 LTS |
| Rust | Stable, for Tauri |
| Kernel experiment | QEMU x86_64 |
| Windows | WSL2 or Linux VM only |

The Windows host is not a supported runtime for JARVIS system integration. It may run the
frontend in browser mode during UI development.

---

## 2. Current workspace status

At the time of writing:

- the repository contains architecture documents only;
- Python, Node.js, Git, and the Linux toolchain are not installed on the Windows host;
- no service, database, frontend, or kernel code exists;
- implementation is blocked on Phase 1 approval.

The first setup task is to provision WSL2 or a Linux VM, not to write application code.

---

## 3. Development setup (planned)

### 3.1 WSL2 path

```powershell
wsl --install -d Ubuntu-24.04
```

Then inside Ubuntu:

```bash
sudo apt update
sudo apt install -y build-essential git curl make nasm \
  qemu-system-x86 grub-pc-bin grub-common xorriso \
  libasound2-dev libdbus-1-dev
```

Install Python and Node through the recommended version managers, then:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Install Rust through `rustup` if building the Tauri shell.

### 3.2 Linux VM path

Use a VM with:

- 4+ vCPUs;
- 8+ GB RAM (16 GB preferred for local models);
- 40+ GB disk;
- audio passthrough;
- a graphical session.

Record the VM image and versions in the project environment report.

### 3.3 Bootstrap script

Planned:

```bash
./scripts/dev/bootstrap.sh --check
./scripts/dev/bootstrap.sh --install
```

The script must:

- detect the distribution;
- check versions;
- install only missing packages;
- refuse to run as root;
- print a summary;
- fail clearly if a requirement cannot be met.

---

## 4. Configuration

### 4.1 Paths

| Purpose | Path |
|---|---|
| Config | `~/.config/jarvis/config.toml` |
| Policies | `~/.config/jarvis/policies/` |
| Data | `~/.local/share/jarvis/` |
| Database | `~/.local/share/jarvis/jarvis.db` |
| Logs | `~/.local/state/jarvis/logs/` |
| Runtime sockets | `$XDG_RUNTIME_DIR/jarvis/` |
| Backups | user-selected, default `~/.local/share/jarvis/backups/` |

### 4.2 Example configuration

```toml
[app]
name = "JARVIS OS"
log_level = "info"
data_dir = "~/.local/share/jarvis"

[server]
host = "127.0.0.1"
port = 8765
allowed_origins = ["http://localhost:5173", "tauri://localhost"]

[models]
default = "local"

[models.local]
provider = "ollama"
base_url = "http://127.0.0.1:11434"
model = "configured-model"

[models.remote]
provider = "openai_compatible"
base_url = "https://example.invalid/v1"
model = "configured-model"
api_key_ref = "keyring:jarvis/models/remote"

[voice]
enabled = false
mode = "push_to_talk"
wake_word = false
store_audio = false

[memory]
enabled = true
automatic_extraction = false
retention_days = 365

[security]
require_approval_for_file_mutation = true
require_approval_for_process_kill = true
require_approval_for_install = true
allow_network_by_default = false
```

Secrets are references (`keyring:...`), never literal values. The configuration loader rejects
keys that look like secrets.

---

## 5. Services

Planned systemd user units:

```bash
systemctl --user enable --now jarvisd.service
systemctl --user enable --now jarvis-executord.service
systemctl --user enable --now jarvis-voiced.service   # optional
systemctl --user status jarvisd.service
```

Unit dependencies:

```text
jarvis-shell -> jarvisd -> jarvis-executord
                         -> jarvis-voiced (optional)
```

Rules:

- All services run as the user.
- `jarvis-executord` has a separate Unix socket.
- The shell never talks to the executor.
- Logs go to the journal and a bounded local file.
- Restart is bounded; a crash loop must not hide a misconfiguration.

---

## 6. Running in development (planned)

```bash
make dev-backend
make dev-executor
make dev-frontend
```

or:

```bash
make dev
```

Expected:

- backend at `http://127.0.0.1:8765`;
- frontend at `http://localhost:5173`;
- executor at `$XDG_RUNTIME_DIR/jarvis/executor.sock`;
- database auto-migrated on first run.

No command should claim success if a dependency is missing.

---

## 7. Logs and diagnostics

### Locations

```text
~/.local/state/jarvis/logs/jarvisd.log
~/.local/state/jarvis/logs/executor.log
~/.local/state/jarvis/logs/voice.log
```

### Rules

- Structured JSON logs.
- Secrets and tokens redacted.
- Rotation with size and age limits.
- A diagnostics command that collects version, service status, sandbox status, and recent errors
  without collecting user content.
- Crash reports require explicit consent before upload.

### Health checks

```bash
curl -s http://127.0.0.1:8765/api/v1/health
curl -s http://127.0.0.1:8765/api/v1/ready
```

`/health` means the process is alive. `/ready` means dependencies are usable. They must not be
conflated.

---

## 8. Backup and restore

### Backup

```bash
jarvis backup create --output ~/jarvis-backup-2026-01-01.tar.zst
```

The backup includes:

- database via SQLite backup API;
- config (excluding secrets);
- policy files;
- memory export metadata;
- version manifest.

It excludes:

- keyring secrets;
- API keys;
- raw audio (none by default).

### Restore

```bash
jarvis backup restore ~/jarvis-backup-2026-01-01.tar.zst
```

Restore must:

- refuse incompatible schema versions;
- create a safety backup first;
- verify the audit chain;
- report what was restored;
- not silently overwrite newer data.

### Manual SQLite backup

Use:

```bash
sqlite3 ~/.local/share/jarvis/jarvis.db "VACUUM INTO 'backup.db'"
```

Do not copy a live WAL database with `cp`.

---

## 9. Data deletion

```bash
jarvis data delete --all
```

Must remove:

- database and WAL/SHM files;
- vector index;
- FTS index;
- logs;
- cache;
- crash reports;
- keyring entries created by JARVIS;
- scheduled jobs;
- backups only with explicit confirmation.

The command must print exactly what will be deleted and require confirmation. It must not delete
user project files.

---

## 10. Security operations

### Kill switch

```bash
jarvis security kill-switch
```

or the UI control.

Effects:

- stop accepting new tasks;
- stop schedules;
- revoke active approval tokens;
- stop agents;
- leave the UI in a clear stopped state;
- record the event in audit.

### Audit verification

```bash
jarvis audit verify
```

Reports:

- total events;
- chain validity;
- first invalid sequence, if any;
- export path.

### Key rotation

```bash
jarvis security rotate-token-key
jarvis security rotate-provider-key <provider>
```

Rotation invalidates old approval tokens. The UI must warn that pending approvals will expire.

### Sandbox status

```bash
jarvis security status
```

Reports:

- executor running as user;
- systemd protections active;
- Bubblewrap available;
- seccomp status;
- network policy;
- degraded protections.

It must never claim a protection that is not active.

---

## 11. Upgrade and migration

```bash
jarvis update --check
jarvis update --apply
```

Rules:

- back up before migration;
- verify schema compatibility;
- run migrations in a transaction where possible;
- keep the previous binary until the new one starts successfully;
- report rollback instructions;
- never auto-upgrade across a major schema version without confirmation.

---

## 12. Troubleshooting

| Symptom | Check |
|---|---|
| UI says disconnected | Is `jarvisd` running? Is the port correct? Any firewall? |
| `ready` fails | Database, keyring, model provider, executor socket |
| Executor denies everything | Policy file, token key, clock skew, approval expiry |
| File operation denied | Approved roots, symlink, permissions, path canonicalization |
| App launch fails | Desktop entry parse, executable allowlist, DISPLAY/Wayland |
| Voice not working | Microphone permission, PipeWire/PulseAudio, device index |
| Model errors | Provider URL, key reference, model name, budget |
| Sandbox degraded | systemd version, Bubblewrap availability, kernel features |
| High CPU | Telemetry sampling rate, model process, runaway agent loop |
| Disk growth | Logs, telemetry retention, database, backups |
| Audit verification fails | Restore from backup; preserve evidence; do not continue mutations |

Troubleshooting steps must not instruct the user to disable security controls as a first resort.

---

## 13. Release checklist

- [ ] Fresh install on supported Linux.
- [ ] `jarvis doctor` passes.
- [ ] Services start as user.
- [ ] Telemetry is real.
- [ ] Model provider configured or explicitly absent.
- [ ] Executor sandbox status reported.
- [ ] Kill switch works.
- [ ] Backup/restore works.
- [ ] Uninstall removes data.
- [ ] Known limitations documented.
- [ ] No secrets in logs.
- [ ] Audit chain verifies.

---

## 14. Uninstall

```bash
jarvis uninstall
```

The command must:

1. stop user services;
2. ask whether to keep user data;
3. remove binaries and desktop entry;
4. remove data only with explicit confirmation;
5. remove keyring entries only with explicit confirmation;
6. leave user project files untouched;
7. print what remains.

---

## 15. Operational invariants

1. JARVIS runs as the user, never as root.
2. The executor is not reachable over TCP.
3. The UI never receives provider keys.
4. A failed audit write blocks mutations.
5. A missing policy fails closed.
6. A degraded sandbox is reported, not hidden.
7. Data deletion is explicit and verifiable.
8. Backups are tested, not assumed.
9. Logs are useful without containing secrets.
10. The system reports what actually happened.
