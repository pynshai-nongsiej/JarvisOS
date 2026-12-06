# 10 — Experimental Kernel Track

**Status:** Design only. This track is separate from the Linux-hosted JARVIS prototype and is not
required for it to work.

---

## 1. Purpose

The kernel experiment answers a narrow question:

> What is the smallest real operating-system foundation on which a future AI runtime could sit
> as a user-space service?

It is **not** an attempt to run an LLM in ring 0, replace Linux, or claim a complete operating
system. It is a controlled systems-programming milestone that makes the boundary between
"kernel" and "AI runtime" concrete.

---

## 2. Non-goals

- Running model inference inside the kernel.
- POSIX compatibility.
- A production filesystem.
- A network stack in early milestones.
- Symmetric multiprocessing.
- Device driver breadth.
- GPU support.
- Secure boot.
- Multi-user security.
- Virtualization support.
- A graphical desktop inside the kernel.

These can be researched later, but they are not v1.

---

## 3. Platform and toolchain

| Item | Choice |
|---|---|
| Architecture | x86_64 |
| Boot | GRUB 2 with Multiboot2 |
| Language | C17 (freestanding) + NASM |
| Compiler | `x86_64-elf-gcc` or Clang with a freestanding target |
| Linker | GNU `ld` or `ld.lld` with a custom linker script |
| Emulator | QEMU `qemu-system-x86_64` |
| Debugger | GDB with QEMU `-s -S` |
| ISO | `grub-mkrescue` + `xorriso` |
| Host tests | Standard C test harness for pure data structures |

No libc, no external runtime, and no Python in the kernel image.

---

## 4. Boot flow

```text
Firmware / QEMU
  -> GRUB
  -> Multiboot2 header
  -> 32-bit protected mode entry
  -> early serial console
  -> page tables and long mode
  -> higher-half kernel
  -> GDT / IDT / exception handlers
  -> physical memory allocator
  -> kernel heap
  -> timer and interrupts
  -> scheduler
  -> VFS / ramfs
  -> syscall entry
  -> user-mode init
```

The boot path must print deterministic checkpoints to serial so CI can assert progress.

---

## 5. Subsystems

### 5.1 Boot and console

- Multiboot2 header and information parsing.
- Early VGA text output.
- Serial output for automated tests.
- Panic handler with register dump and stack trace where possible.
- Deterministic boot log format.

### 5.2 CPU tables

- GDT with kernel and user segments.
- TSS for the interrupt stack.
- IDT with exception and IRQ stubs.
- Exception handlers that do not silently ignore faults.
- Basic CPU feature detection.

### 5.3 Memory

- Parse the Multiboot2 memory map.
- Physical frame allocator (bitmap first; buddy later if needed).
- Virtual address space with kernel mappings.
- Higher-half kernel mapping.
- Kernel heap with guard pages.
- Page-fault handler that distinguishes expected and unexpected faults.
- W^X for kernel pages where feasible.
- No user pointer dereference without validation.

### 5.4 Interrupts and timer

- PIC remapping or APIC initialization.
- PIT or HPET timer tick.
- IRQ dispatch.
- Keyboard or serial interrupt.
- Deferred work/softirq-like mechanism if needed.
- Tickless behavior is out of scope.

### 5.5 Scheduler and tasks

- Kernel task structure with saved context.
- Cooperative yield first.
- Timer-driven preemption once stable.
- Run queue and idle task.
- Kernel threads for testing.
- No SMP in v1.
- Explicit task states and a panic on invalid transitions in debug builds.

### 5.6 Syscalls and user mode

- `syscall`/`sysret` or `int 0x80` entry; choose one and document it.
- Syscall table with validation.
- Copy-from-user and copy-to-user with range checks.
- Return negative error codes.
- User-mode transition with a tiny init program.
- No arbitrary kernel pointers from user space.
- No syscall that exposes kernel memory.

### 5.7 VFS and ramfs

- Inode-like objects, directories, file descriptors.
- Open/read/write/close/stat/readdir.
- Ramfs backed by allocated pages.
- Path resolution with `.` and `..` handling.
- Mount table with one root for v1.
- No persistent disk filesystem in early milestones.

### 5.8 IPC

- A simple message or pipe primitive for user-space services.
- Bounded queues and backpressure.
- No shared memory without explicit capability.
- Enough to demonstrate an init service and a worker.

### 5.9 Drivers

- Serial (16550 UART).
- VGA text.
- PIT/HPET.
- PS/2 keyboard.
- Shutdown/reboot via ACPI or QEMU port where practical.
- No USB, GPU, audio, or network in v1.

---

## 6. Security posture

The kernel is a research artifact. Its security claims must stay modest.

Planned controls:

- ring 0/ring 3 separation;
- W^X where supported;
- SMEP/SMAP if available and tested;
- user pointer validation;
- stack canaries in debug builds;
- guard pages;
- syscall argument validation;
- no module loading;
- no network stack;
- no LLM.

Explicit non-claims:

- no formal verification;
- no KASLR initially;
- no hardened allocator against advanced exploitation;
- no multi-user isolation;
- no protection against a malicious device;
- no production security.

---

## 7. AI runtime boundary

The long-term question is:

```text
[ User-space AI runtime ]
        |
        |  syscalls: memory, IPC, files, time, devices
        v
[ Experimental kernel ]
```

The AI runtime would be a normal user-space process (or set of processes) with:

- a model runtime or a remote model connection;
- a policy service;
- typed tool executors;
- an IPC channel to system services;
- no kernel privileges.

The kernel would provide mechanisms, not AI policy:

- address spaces;
- scheduling;
- IPC;
- file descriptors;
- timers;
- device access mediated by drivers;
- a stable syscall ABI.

An LLM is not a kernel component. Model weights, tokenizers, network clients, and policy engines
belong in user space.

---

## 8. Milestones

### K0 — Toolchain and boot

**Deliverables**

- Cross-compiler setup or documented container.
- Multiboot2 header.
- Linker script.
- ISO build.
- QEMU run script.
- Serial "JARVIS KERNEL" banner.

**Acceptance**

- `make kernel` produces an ISO.
- `make run-kernel` boots in QEMU.
- Serial output matches the expected banner.
- CI can run the same check headlessly.

### K1 — CPU tables and exceptions

**Deliverables**

- GDT, IDT, TSS.
- Exception stubs.
- Panic output.
- Double-fault handler.

**Acceptance**

- A deliberate breakpoint or divide-by-zero produces a controlled panic.
- The kernel does not triple-fault on the test.

### K2 — Physical memory

**Deliverables**

- Multiboot2 memory-map parser.
- Frame allocator.
- Allocation/free tests.
- Reserved-region handling.

**Acceptance**

- Allocator reports correct usable memory in QEMU.
- Allocate/free loops do not leak in a stress test.
- Out-of-memory is handled explicitly.

### K3 — Virtual memory

**Deliverables**

- Page tables.
- Higher-half mapping.
- Map/unmap API.
- Page-fault handler.
- Guard pages.

**Acceptance**

- Kernel accesses a mapped page successfully.
- Unmapped access produces a page fault with the faulting address.
- Guard page test fails safely.

### K4 — Interrupts and timer

**Deliverables**

- PIC/APIC setup.
- PIT/HPET timer.
- IRQ dispatch.
- Keyboard or serial IRQ.

**Acceptance**

- Tick counter advances.
- Keyboard input is received.
- Spurious IRQs are handled without panic.

### K5 — Scheduler

**Deliverables**

- Task creation.
- Context switch.
- Run queue.
- Idle task.
- Yield and sleep.

**Acceptance**

- Two kernel tasks alternate and print ordered output.
- A sleeping task wakes after the requested ticks.
- Context switch stress test does not corrupt registers.

### K6 — Syscalls and user mode

**Deliverables**

- Syscall entry.
- User/kernel copy helpers.
- `exit`, `write`, `yield`, `getpid` (minimal).
- Ring 3 init.

**Acceptance**

- User program writes to serial through a syscall.
- Invalid user pointer is rejected.
- User program cannot read kernel memory.
- A fault in user mode kills the task, not the kernel.

### K7 — VFS and ramfs

**Deliverables**

- VFS objects.
- ramfs.
- File descriptors.
- Basic path resolution.

**Acceptance**

- Create, write, read, list, and unlink files in ramfs.
- Path traversal cannot escape the root.
- File descriptor exhaustion is handled.

### K8 — IPC and init

**Deliverables**

- Pipe or message queue.
- User-space init service.
- A worker service demo.

**Acceptance**

- Init starts a worker and exchanges a message.
- Backpressure and closed endpoints are handled.
- No busy-wait loop in the demo.

### K9 — AI-boundary study

**Deliverables**

- A written design note: what a user-space AI runtime would need.
- A syscall/IPC trace of a toy policy/tool flow.
- Explicit list of missing mechanisms.

**Acceptance**

- The note distinguishes kernel mechanisms from AI policy.
- No LLM code is added to the kernel.
- The limitations are documented honestly.

---

## 9. Testing

### Host tests

Pure data structures (allocator bitmaps, queues, path parsing) are compiled and tested on the host
with a small harness. This catches logic errors faster than QEMU.

### QEMU tests

- Boot to a serial marker.
- Trigger a controlled exception and assert the panic format.
- Run allocator stress.
- Run scheduler ordering test.
- Run syscall validation test.
- Run ramfs test.
- Run user-mode fault test.

### CI

- Build the ISO.
- Boot QEMU with `-nographic`.
- Capture serial output.
- Assert expected markers and absence of triple faults.
- Store the ISO as an artifact.
- Time-box the job.

### Debugging

```bash
qemu-system-x86_64 -cdrom build/jarvis.iso -serial stdio -no-reboot -no-shutdown -s -S
gdb build/jarvis.elf
```

---

## 10. Repository and build

```text
kernel/
├── Makefile
├── linker.ld
├── boot/
├── arch/x86_64/
├── kernel/
├── drivers/
├── include/
├── user/
├── tests/
└── tools/
```

Build outputs go to `kernel/build/` and are not committed.

Example commands:

```bash
make -C kernel
make -C kernel run
make -C kernel test
make -C kernel debug
```

The exact cross-compiler invocation will be documented when K0 is implemented.

---

## 11. Relationship to the Linux prototype

| Concern | Linux prototype | Kernel track |
|---|---|---|
| AI runtime | User-space Python services | Future user-space concept |
| Scheduling | Linux | Custom scheduler |
| Files | Linux VFS | ramfs |
| Drivers | Linux | Serial/VGA/timer/keyboard |
| Security | systemd, namespaces, seccomp | Ring separation, basic checks |
| Status | Product track | Research track |
| Install | User application | QEMU ISO |

The kernel does not block the Linux product. The Linux product does not pretend to be the kernel.

---

## 12. Risks

| Risk | Mitigation |
|---|---|
| Kernel rabbit hole | Time-box each milestone; K9 is a study, not a product. |
| Toolchain complexity | Provide a container or documented cross-compiler setup. |
| Debugging difficulty | Serial-first, QEMU + GDB, small milestones. |
| Security overclaim | State limitations; no "secure OS" language. |
| Scope creep into POSIX | Explicit non-goals; minimal syscall set. |
| Hardware variance | QEMU first; real hardware later, if at all. |
| AI-in-kernel confusion | Written boundary document and code review rule. |

---

## 13. Definition of done for the kernel track

- K0–K8 pass in QEMU.
- K9 produces a clear boundary study.
- The build is reproducible.
- The limitations are documented.
- No LLM runs in ring 0.
- The kernel is not presented as a replacement for Linux.
