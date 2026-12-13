# PROCESS-LIFECYCLE-QUALIFICATION-R1 — 13 December 2026 UTC

## Outcome and scope

**Technical qualification PASS; one full sandbox issuance BLOCKED/NOT_RUN; overall2B.1 NOT_ACCEPTED.**
Single existing dad9 session/worktree, feature/device-technical-metadata-20261115, clean starting
HEAD `fefa07e5ac5c6426dc9ebec010be7f4ab32ef6f1`; observer baseline653873f7 and separate R1.1/c18bf7c9.
No subagents, extra worktrees, merge, production apply/backend/authority transfer or2B.2.
Technical VMs **1**; full three-VM attempts **0**; no fresh full operation was created or consumed.
No application version, installer, catalog, deployment or installed/public artifact changed.

The technical VM had one KVM-access preboot refusal and two kernel boots on the same disposable disk.
First boot's virtio-agent startup was repaired before qualification; a subsequent agent transport repair
handled partial serial writes in the same qualified boot. All development receipts remain private;
no failed technical iteration was labelled issuance or silently treated as acceptance.

## Minimal execution proof

Pinned guest6.1.0-53-amd64, systemd PID1, one vCPU,512MiB, KVM; no NIC, only lo, no production authority.
Existing base7110fc4a/runner eedc1779 and kernel d66b8bc4/initrd7e76d326 reused; no large toolchain installed.
Runtime tracefs access/formats/permissions were actually exercised, not inferred from kernel config.
Dedicated instance, `mono`, CPU0, unfiltered fork/exec/exit; requested1024KiB (kernel reports1027KiB).
Begin/readiness/end markers, enable/configuration heartbeats, same-boot windows, per-CPU loss counters,
reader errors/final drain and trace/FD-list digests are retained. No host/production tracing enabled.

Passive fanotify FAN_OPEN_EXEC kernel-held FDs bind exact executable device/inode/size/SHA256;
ELF PT_INTERP binds its loader. Trace filename/comm does not attest argv or a Python script hash.
Stable procfs argv/executable/starttime/flags, systemd invocation/cgroup/MainPID/ExecMainPID, immutable
source capsule and scheduled transaction checks remain required separately. Pinned systemd-executor
is an exact PID1→launcher prefix, not an exemption for repeated Python exec. Target helpers are
systemctl/ssh with proven lineage and executable/loader binding; other candidates remain UNKNOWN.
Foreign execs need independent lineage plus non-target executable proof; an unseen Python sibling
cannot disappear from acceptance merely because procfs did not catch it.

Receiver/no-replay/material checks are not replaced. References remain held through final readbacks;
final release/exit and strict boolean ACKs still gate flush/cleanup. Raw lifecycle receipt is saved
before bounded compression. Finalization failure retains stable batches and reports UNKNOWN.
PID reuse and nonleader-thread exec are intentionally unsupported/UNKNOWN, not positive qualification.
Collection is a bounded cooperative sandbox observation, not protection against a malicious guest kernel.

## Actual technical qualification

Independent host reader reprocessed saved raw evidence, not the producer's PASS flags:

| Case | Real disposable fixture | Independent outcome |
| --- | --- | --- |
| A | fork→exit without exec | PASS |
| B | short fork→exec→exit between snapshots | PASS |
| C | repeated exec, identical PID/starttime/argv | REJECTED: ADDITIONAL_EXECUTION |
| D | eight short helpers | PASS |
| E | one expected fixture launcher/controller | PASS |
| F | extra launcher/controller | REJECTED: EXTRA_LAUNCHER |
| G | independent sibling executable outside lineage | PASS, explicit independent binding |
| H | repeated process exec | REJECTED: ADDITIONAL_EXECUTION |
| I | actual stopped reader | REJECTED: READER_INCOMPLETE |
| J | real4KiB ring overflow,500 bounded children | REJECTED: KERNEL_LOSS; overrun828 |
| K | ordinary thread/fork/no-exec | PASS |
| L | real nonleader-thread exec | REJECTED: THREAD_EXEC_IDENTITY_UNKNOWN |
| M | real exited but unreaped zombie/procfs race | PASS, complete exit/birth binding |
| N | additional launcher omitted from procfs root candidates | REJECTED: UNOBSERVED_PYTHON_EXECUTION |

Separate real systemd fixture ran **unchanged serializer9a0df90f with a disposable controller**,
not runtime14 or an actual renewal. MainPID/ExecMainPID/invocation/cgroup/source and parent-child
bindings passed; five short systemctl helpers classified; four procfs ambiguities resolved; unknown0.
140 observed events,38 independent non-target executions. Seven host-side corruptions of target
fork/exec/exit, window, reader, enable and loss evidence were independently rejected.

Final A–N run:8.584475871s,1.592457 child CPU seconds, maximum child RSS21560KiB; fixture construction
creates536 processes and two workload threads (plus collector threads), not a whole-guest process count.
120 parsed events outside deliberately malformed loss trace;34,833 captured trace bytes including that
loss trace. J's total events are UNKNOWN, not a reconstructed loss-free count. All positive windows
have zero losses. FD delta0, unexpected/unreaped fixture children0. Raw final qualification324142bytes.
Runner cgroup over the entire qualified boot/development iterations:40.033140 CPU seconds,
memory peak425721856bytes; not misreported as final-fixture-only CPU/RAM.

675 profile tests PASS/0 FAIL/0 SKIP in49.74s using existing control24/identity3 lockfile pins.
Then109 focused tests PASS in5.44s after adding close/pack-failure batch-retention tests; not additive
unique-test totals. Earlier test setup issues (private umask, overly long AF_UNIX tmp path and an
atomically unpublished test-ready file) were fixed without weakening acceptance. Relevant tests cover
timers/transaction, references, no-replay, strict ACKs, independent pre/final cleanup and UNKNOWN retention.
No unrelated historical suite or Windows/Android build was run.

## Production stop gate — separate evidence

At22:54:16UTC, the scheduled transaction was still `scheduled-1797192138-f531558fa8430d60`;
there was **no new operation after due22:32:55UTC**. The first failure in the available bounded
renewal journal window is22:47:28.287719UTC: `FAIL_CLOSED`, cause
`REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED`, `remote_alert_delivery=UNAVAILABLE`; service exited1.
This identifies the observed failure, not its unproven network/root cause. No uncertain effect erased.

One unchanged strict helper SHA9d8498f3 completed22:54:59UTC: only the **previous** COMMITTED/CLEANED3/3,
owners absent, shared signed CRL27576, trust/identity/source checks and matching valid directories.
Both NL minimum_crl27576/minimum_revision1. Leaf/CRL expiry remains14December00:02:55UTC;
strict headroom4076s. A successful current-material read or later NOOP is not post-due issuance.
OWNER readback active/running, NRestarts58, latest start22:48:37UTC; forwarding expires14December12:02:47UTC.
Ten bounded remote read calls, zero production mutations; no manual renewal, probe, repair or restart.
**User's production gate therefore forbids starting a new sandbox issuance. It was not started.**

## Cleanup, storage and preservation

Technical pre-cleanup: fixture units inactive/MainPID0, empty cgroups and trace instances, no remaining
fixture process other than the agent/readback itself, only lo. Strict flush=true, container poweroff0;
exact stopped container and its own technical image/socket removed. No technical authority was created.
Seven task-local pytest scratch trees removed after completion,183513088 allocated bytes; not general cleanup.
No large retained object added: keep only compact raw evidence/diagnostic receipts and sources (about5MiB
including the single final28-file,708028-byte source capsule). Its manifest and every copied byte verified.

| Measurement | Root free bytes / inodes | LinuxData free bytes / inodes |
| --- | --- | --- |
| Fresh admission22:09:23UTC | 8972881920 / 8547359 | 30994653184 / 18476877 |
| After own VM/test scratch cleanup23:02:15UTC | 8988418048 / 8546702 | 30990086144 / 18476729 |

LinuxData remained mounted ext4 `/dev/nvme0n1p7`. Counts are actual system snapshots, not a claim that
all intervening filesystem activity was this task. All new large temporary images/trees were on LinuxData;
initial small local pytest scratch was also retired. Technical disk initially748412928 allocated bytes;
no historical image was downloaded/restored/booted. Shared base/runner/kernel/initrd remain available.
Preservation before/after JSON identical:42pins,17accepted sources, runtime14, serializer9a0df90f,
19historical+3R3+3host-preservation+3fixture-route images, authority and91additional files unchanged;
126 restoration manifests/19064 chunks retained. R1.1 HEADc18bf7c9 and its clean worktree unchanged.

## Private evidence and delivery boundaries

Technical root: `/mnt/data/family-connect-work/process-lifecycle-r1-20261213T221100Z/`.
Production root: `/mnt/data/family-connect-work/production-lifecycle-r1-readback-20261213T2254Z/`.
Raw evidence, operational details and source capsules stay private/outside Git; public source/tests/docs only.
Key immutable receipt SHA256:

- `qualification-host-readback.private.json`: `4458fe07e103ffa07a71cd92c9376ec2b56d1ec4b500a298821c9f617c84502f`.
- `independent-qualification.private.json`: `b93ca39d525fc73917dd2526ebc6d8a9dc585ffade24ed241b4b7656c9ae4b43`.
- `source-checkpoint-manifest.json`: `39f247ae7773f187cc402e4fe05516ca59cbddcc593436683b7613a8161007a5`.
- `preservation-after.private.json`: `23ee10ee452bf436e19f68ef89c05222a3dd1bbcb003f0be86634aabd647fdb6`.

Rollback is source-only through an ordinary later revert; nothing was deployed. Do not reopen consumed
operations or retained failure disks. Full timer issuance/material growth/directory restore/flush3/3 and
independent physical pre/final validation remain **NOT_RUN**, not PASS. Production health must be
re-established under a separately selected task before reconsidering full sandbox qualification.
This checkpoint does not authorize that task, production changes, authority transfer or2B.2.
