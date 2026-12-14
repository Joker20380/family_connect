# OWNER week-to-week preparation v1

## Monitor-failure diagnostics — 14 December source checkpoint

The PID495 cause remains INCONCLUSIVE; the consumed physical operation below stays NOT_ACCEPTED.
Read stopped ext4 only through read-only debugfs, without journal replay. Missing exported JSON is not
proof of disk absence: the ordinary per-file threshold remains strictly less than200000bytes.
`issuance-evidence` now includes file size/SHA256/state and an explicit omission reason. File content
has a512000-byte aggregate budget; streaming hashes are bounded at32MiB, above which READ_UNKNOWN
and HASH_READ_BOUND are explicit. The general RPC bound and operation deadlines are unchanged.
Primary safe failure metadata is saved in `issuance-monitor.failure.json` before worker/lifecycle/result
finalization; separate finalization failure receipts and sanitized log records never replace it.
Metadata includes the actual retained process-journal count, not lifecycle or FD notification counts.
Loss of the monitor still refuses status/activation/finish. Existing failure export can read four-unit
state with one3-second `systemctl show` and selected transaction fields without starting/stopping units,
changing references or dispatching native operations. This is diagnostic UNKNOWN, never acceptance.
An available nonzero/signal wait status refuses final observation even if a PASS file was published.
Failed diagnostic readback cannot erase other exported receipts/manifests. Retain raw evidence and
authority for UNKNOWN; do not use these fixes to replay, repair or upgrade an old physical result.
See [localization, tests and remaining gate](../releases/2026-12-13-process-lifecycle-qualification.md).

## ACTUAL-SCHEDULED-ISSUANCE-FINAL-PHYSICAL-R1 — consumed, 14 December

The separately authorized one-shot run6140e78afb0449fc executed4ef62465/capsule28 unchanged.
Production strict04:46:47UTC passed before VM admission; this was not a bypass of the prior health gate.
First refusal: `AUTOMATIC_RENEWAL`, `issuance-status`, missing `/proc/495/stat`;495 was the process/
lifecycle monitor, not a proven missing launcher. `observation_health()` calls `sandbox.process_start()`;
no independent evidence establishes why that monitor exited. Do not patch/restart/replay this operation.
Real scheduled operation1797223944-aed57d88167d31f0 advanced both NL materials; COMMITTED/CLEANED3/3
is UNKNOWN, not NOT_RUN and not PASS. RU flush timed out; stopped-disk RU/NL states disagree.
Raw lifecycle receipt was recovered read-only from the stopped RU disk: internally complete window,
loss0, but no complete operation monitor receipt or final release4. Never substitute raw-window PASS
for execution cardinality/lineage, invocation coverage, service completion or independent acceptance.
Pre-cleanup/final readers reject; preserve all3new images/test authority and raw evidence until separately
authorized resolution. Forced-stop3/3 is not graceful poweroff. No new VM/retry is authorized by this text.
See [full results and retention](../releases/2026-12-13-process-lifecycle-qualification.md).

## PROCESS-LIFECYCLE-QUALIFICATION-R1 — bounded guest execution contract

This is sandbox-only, not production tracing or renewal permission. The selected13December task ended
at the production-health gate: technical qualification PASS, full three-VM attempts0/NOT_RUN.
See [result, evidence and limits](../releases/2026-12-13-process-lifecycle-qualification.md).

`owner_week_lifecycle.Collector` runs only behind the disposable guest marker, pinned6.1.0-53 kernel
and systemd PID1. It uses its own tracefs instance, `mono`, CPU0/one-vCPU mask, unfiltered
`sched_process_fork`, `sched_process_exec`, `sched_process_exit`; never enable host/global tracing.
Seed TIDs/generations, begin/readiness marker and enabled/configuration checks precede READY/activation.
Close only after the observed launcher/controller descendants exit; record end marker, enabled prestate,
disable this instance, drain both readers, join and capture per-CPU before/after counters, formats,
buffers, boot and receipt digests. Zero loss counters alone do not prove the observation window.
The bounded reader checks continuity at100ms (reject >1s gap); this is a controlled sandbox observer,
not an adversarial kernel/root attestation or an audit of every host process.

Exec filename/comm is not executable or Python-source proof. Passive `FAN_OPEN_EXEC` supplies actual
kernel-held file descriptors: device/inode/size/SHA256, with bounded stable-file hashing. ELF64 PT_INTERP
pins the exact loader; the extra loader notification is not a second application execution. Helpers
in the target lineage are limited to pinned `/usr/bin/systemctl` and `/usr/bin/ssh`; Python must be the
observed expected image. The exact systemd-executor prefix is allowed only for a PID1-parented target
launcher followed by that Python image, never an arbitrary repeated exec. Source capsule/approved argv,
stable procfs rows, systemd InvocationID/MainPID/ExecMainPID/cgroup, boot and transaction remain separate
required bindings. A short-lived helper can be resolved only by complete birth/exec/exit and FD evidence.
No full environment, packet contents or arbitrary argv are collected by this mechanism.

Independent `owner_week_lifecycle_reader` reconstructs generations/lineage, rejects unmatched events,
unknown FD opens, loss, truncated readers/windows, inconsistent copies and extra executions. Unrelated
execs need a disjoint lineage plus non-target executable binding; an unobserved sibling Python execution
is UNKNOWN even if it might be legitimate. Never exclude an event merely because `/proc` disappeared.
No-exec forks and ordinary threads are supported. PID reuse and nonleader-thread exec (`old_pid != pid`)
are deliberately UNKNOWN/rejected, not silently mapped to a PASS. Do not compare guest monotonic clocks.

Stable process batches/journal survive lifecycle-finalization errors. The monitor stores the private raw
receipt before bounded gzip transport; failure to close/pack produces UNKNOWN without losing prior rows.
Capsule completeness now includes both lifecycle modules. Existing service references stay held through
substantive validation, timer stop and final journal/unit readbacks; final release/observer exit, strict
boolean flush, pre-cleanup/final independent readers and no-replay/UNKNOWN retention are unchanged.
Successful transaction COMMITTED is still distinct from overall acceptance.

The reproducible technical driver is `scripts/owner_week_lifecycle_qualification.py`; its prepare/start
uses the recorded verified base/runner, reused kernel/initrd,512MiB/one vCPU, KVM and `-nic none`.
Guest fixtures are `tests/fixtures/owner_week_lifecycle_{guest,cases,systemd}.py`; sources are delivered
as a private SHA-bound capsule. The systemd fixture runs the current serialized launcher with a
disposable controller, explicitly NOT renewal. Independent host replay of saved JSON uses `reconcile`,
not producer verdict booleans. Keep separate technical and full-operation IDs/evidence.
Do not rerun this consumed technical directory or begin a full attempt from this documentation.
Future separately authorized full execution still needs fresh images/operation, unchanged deadlines,
admission/preservation/initial-validity/natural-due/PCAP/routes/materials/directory gates and independent
pre/final cleanup acceptance. The technical PASS cannot substitute for those missing physical proofs.

## PROCESS-OBSERVER-R2 — continuity without inventing exec history

`process_sample()` now returns `process-batch-v2`: stable observations, bounded events and fatal flag.
`read_process()` captures identity/PF before cmdline and repeats identity/exec-state/executable/cgroup/
invocation/argv checks. Only approved argv is retained; partial state stores an allowlist index or
UNAPPROVED/UNOBSERVED, never arbitrary arguments or environment. Local races produce UNKNOWN events,
not a discarded batch. Disappearance before first identity produces DISCOVERY_GAP, not a silent skip;
its relevance cannot be established from the vanished process. Collection PASS means the collector
completed, **not process acceptance**.
`retain_batch()` preserves non-consecutive state returns; `validate_journal()` independently derives
state-change records and verifies both copies, chain, count/digest and completeness.4096 caps and300s
monitor/reference deadlines are unchanged. No timestamp extension, replay or retry-until-convenient.

For accepted stable rows boot/PID/PPID/starttime, PF, invocation, cgroup, executable identity, exact
allowlisted argv, memory-state digest and same-boot observation interval are required, not optional.
Partial events may lack executable/invocation/cgroup if the process disappeared before those reads;
they remain UNKNOWN. Safe reason categories and allowlist indices are diagnostic only. Hash chaining
detects inconsistent retained documents; it is not an independent kernel execution authority.

An inherited PF_FORKNOEXEC observation proves only that instant. A later vanished process, pidfd exit,
successful transaction or PPID does not prove what it subsequently executed. Pre-exec-only history,
unclassified helper execution, inconsistent read, overflow or lost observation remains NOT_ACCEPTED.
Stable pre/post helper observations are useful diagnostics, not a complete fork/exec/exit history.
Sampling cannot exclude exec+exit or repeated identical exec between samples. First unresolved gate:
qualify a loss-detecting passive guest lifecycle source and exact approved helper execution binding.
Guest6.1.0-53 config supports connector/tracepoints, but permissions, loss handling and attribution
are NOT_RUN; do not add privileged instrumentation or assume proc connector proves argv identity.
**PHYSICAL_READINESS NOT_READY.** No new physical attempt is authorized by source tests.

Reference sequence is now RefUnit→observation→route/process monitor stop→held check→substantive
validation→stop two timers→four-unit readback→both NL journal confirmations→RU final four-unit
readback→UnrefUnit→reference observer exit→flush. `issuance-references-release` is create-only,
requires prior stop intent, a journal digest and inactive four units. Final validator binds the
exact same connection/operation/boot, four released references, exited=true and journal digest.
Failure retains evidence/authority; runtime safety shutdown remains independent. D-Bus simulation
is not physical qualification and historical GC is not asserted.

Future qualification command shape, **not executed / not runnable until the blocker is closed and
fresh images, seals, preservation/freshness admission and separate authorization exist**:

```sh
/mnt/data/family-connect-work/mesh-migration-20261210/test-venv/bin/python -B \
  scripts/owner_week_issuance_launch.py \
  --host "${FRESH_FINAL_IMAGES:?fresh unused operation required}" \
  --package /mnt/data/family-connect-work/week-successor-2b1-native-20261212/prepared-reviewed \
  --dependencies /mnt/data/family-connect-work/week-successor-2b1-native-root-20261212/dependencies \
  --trust /mnt/data/family-connect-work/week-successor-dev-20261212/trust.private.json \
  --tools /mnt/data/family-connect-work/fc-week-tools-20261207 \
  --historical-list "${R2_WEEK_IMAGE_LIST:?verified preservation list required}" \
  --historical-list "${R2_PHYSICAL_IMAGE_LIST:?verified preservation list required}" \
  --retained-list "${R3_FAILURE_IMAGE_LIST:?verified preservation list required}"
```

Do not substitute any consumed operation. Additional retained generations/91 files/test authority
still require their separate existing preservation receipts;19/3 counts alone do not prove them.

## FINAL-ACCEPTANCE-R1 — destructive cleanup boundary

`validate_final_window()` requires a one-shot cleanup-stop receipt for exactly renewal/directory
timers and stable four-unit readback. Both service MainPID must be0, inactive/success with empty
cgroup, unchanged invocation/start/exit and no later timer trigger. Stop operation/boot/time must
match the RU observation. Each NL final journal confirmation must be boolean unchanged=true and
bind its own boot/role, sandbox and scheduled operation, full closed-window digest and records digest.
Only same-guest monotonic timestamps are comparable. Old incomplete receipts cannot be upgraded.
`flush_confirmed()` requires exactly RU/NL1/NL2, resultPASS and acknowledged **is True**, never1/strings.

`pre_cleanup_gate()` publishes immutable `pre-cleanup-input.json` and invokes the isolated pinned-source
reader using `--pre-cleanup`. It rechecks original producer, actual inside exit, substantive input/
ready/verdict/digest and actual validators, scope, current final receipts, shutdown and preservation.
No future cleanup fact is assumed. Failure, lost ACK, write failure, missing producer or UNKNOWN:
retain images/test authority, record failure/retention, prohibit replay. Runtime safety shutdown
remains independent. No manual evidence correction or forced acceptance.

`remove_authorized_images()` requires that independent receipt and exact current operation,
pre-launch image identities plus unchanged post-run bindings, then durable exclusive removal intent.
Only the three known images are eligible; unknown/foreign/replaced/symlink/hardlink resources refuse.
Only current-operation QMP/serial socket names are eligible after container termination. Extra sockets
are retained and block destructive acceptance. `complete_host()` then publishes separate final input;
the full reader verifies absent disks/authority/runtime/container/sockets and final classification.
EXIT0 is impossible on missing cleanup. Do not equate transaction COMMITTED with overall acceptance.

**Readiness warning:** real local short-lived helper fork→exec/exit can currently make process_sample
terminate monitoring with UNKNOWN. Do not suppress the exception or discard the observation.
Before a future physical attempt, separately qualify bounded transition retention and independent
resolution of ambiguous identities/execs. Unresolved data must remain UNKNOWN/no-replay.
This task authorizes no new VM/physical operation, backend, production transition or R1.1 integration.

## SERIALIZED-PROCESS-EVIDENCE-R1 — offline contract, not physical acceptance

Use `owner_week_process_evidence.read_process` only as a passive Linux observer. It brackets reads
of stat identity/exec state, exact allowlisted argv, executable device/inode/size/SHA256, cgroup and
the sole extracted environment field INVOCATION_ID. No environment or unrelated argv is persisted.
The monitor binds the executable reference to the actual service interpreter path, limits retained
states to4096 and retains its existing300s bound. Missing matched processes, PID reuse or changing
snapshots fail closed; an unreadable required field is not an empty/accepted observation.

Linux stat field9 contains PF_FORKNOEXEC=0x40; field22 is starttime. Parse after the final comm `)`.
The flag proves **no successful exec since fork at that observation**, not the intended later command,
not script authenticity alone, and not a complete kernel exec-event audit. Repeated coherent
observations of one execution collapse; pre→post exec changes remain even with identical PID,
PPID/starttime/argv. Memory-layout digest helps reject mixed same-executable snapshots, not a
cryptographic execution attestation. Sampling cannot exclude unobserved between-sample re-execs;
it must never retrospectively supply missing evidence. A traced kernel event recorder is not claimed.

Required acceptance fields: boot/PID/PPID/starttime/tick rate, stable interval, explicit exec evidence,
executable identity, exact argv, invocation and cgroup; systemd MainPID and retained ExecMainPID,
unit activation/exit/trigger times; current operation transaction observations and both matching
runtime_processes copies. The existing pinned sources, source capsule, receivers and no-replay
transaction checks remain independent requirements. Memory digest distinguishes states; raw memory,
full environment and arbitrary command arguments are intentionally absent. Old receipts missing the
new fields fail `PROCESS_EXECUTABLE_REFERENCE_UNKNOWN` or `PROCESS_EXEC_EVIDENCE_UNKNOWN`.

Only one actual launcher and one scheduled controller are accepted. Additional inherited-argv
rows require coherent PF_FORKNOEXEC plus exact parent/invocation/cgroup/time binding. Additional real
execs, contradictory snapshots or ambiguous histories refuse acceptance, never choose the first PID.
The entire observer is evidence, not authorization; no missing data may be filled from expectations.

Result consumers: `actual_scheduled_issuance` is NOT_RUN before dispatch, UNKNOWN after an uncertain
dispatch, COMMITTED after observed commitment, and PASS only after substantive validation. Independent
classification adds `transaction_observation`, `transaction_cleanup`, `process_evidence`, `replay`;
the host verifies the exact expanded success record. Missing producer receipt means UNKNOWN, not
NOT_RUN. COMMITTED/CLEANED3/3 does not imply process or full cleanup acceptance. Exit0 still requires
the unchanged complete gate set and independent final validation; all ambiguous outcomes forbid replay.

Tests are offline/synthetic except disposable local fork/exec, filesystem and socketpair checks.
Existing eight generated-entrypoint checks use network-none import-only containers with effect
boundaries intercepted; no VM, service activation, renewal or real SSH/agent is used. Do not equate
these checks with real PID1/timer qualification. Historical sealed receipts/images stay untouched.
The next physical run requires a fresh operation and explicit authorization; do not retry consumed
b50d3fb40d78435e. Preserve42/19/3, prior additional3/91files and latest3/authority as separate scopes.

## FIXTURE-ROUTE-CONTRACT final — STOP (13 December)

The one authorized attempt is consumed: `preview-sandbox-b50d3fb40d78435e`, executedee452afd,
scheduled-1797181235-bda094406b182fda. Initial directory0, renewal0/COMMITTED/CLEANED3/3 and
post-directory0 are real observations, with both NEW routes/material advancement verified. Full
acceptance nevertheless fails at ISSUANCE_SERIALIZED_LAUNCHER_NOT_OBSERVED:4exact argv rows
instead of1. Main PID1434 and actual controller1467 are present; do not infer no issuance from the
error label or raw producer NOT_RUN marker (set to PASS only after substantive acceptance).
Inside/launcher/independent classifier all1; overall2B.1 NOT_ACCEPTED. Do not weaken the predicate,
edit the monitor/receipts, retry this operation or invoke a second attempt to obtain a better result.

Flush3/3 and bounded forced-stop3/3 complete; own process/container/socket absence confirmed.
Retain this attempt's3failure disks/authority/retention receipts until explicitly resolved. Separately
preserve the previous250b2f8b0a224159 failure3/authority91files, in addition to original42/19/3.
Both preservation scopes passed pre/post; do not merge counters or patch sealed images. Reproducible
scratch is retired; source/boot/evidence recovery chain remains. No production version/deployment
or policy change and no production rollback;0connections/0mutations. Any process-evidence follow-up
requires a separately selected source gate. No production apply,2B.2 or authority transfer.

## FIXTURE-ROUTE-CONTRACT — selected successor (13 December)

Historical authorization, now consumed: the owner authorized one attempt after source/offline
acceptance; this superseded only the
previous STOP for a new operation, never permits replay of `preview-sandbox-250b2f8b0a224159`.
Keep one routes map before materials role writes. Only RU receives its primary target; never put
snapshot_target (even null) in NL configs. Do not edit pinned runtime14/serializer/constructor/guards.
Audit accepted17 with audit_sources(); fcb311641457165405dc85fa070aaa4b1464e185 is provenance only.

Run `python3 -m pytest -q tests/test_owner_week_route_contract.py` with accepted package/finite,
shared dependencies and publisher paths in `FC_WEEK_ISSUANCE_PACKAGE`, `FC_WEEK_ISSUANCE_FINITE`,
`FC_WEEK_ISSUANCE_DEPENDENCIES`, `FC_WEEK_ISSUANCE_PUBLISHER`; use a LinuxData basetemp.
This compares original generated configs with the fixed materials→install_config_paths→stage_guest_payload
contract and uses exact rendered argv, real directory main/construct/gateway_routes and serializer
main/real subprocess child on final controller-fleet/node-fleet paths. Boundary injection is limited
to exact two-route SSH transport, systemd lifecycle/control and sequential role unit namespace;
crypto, route guards, readers, sync outcome and real publisher stay intact.17 negatives fail at their
actual boundaries. Label this offline acceptance, not automatic physical timer/NEW OWNER acceptance.

Then generate a different fresh fixture/operation with normal OLD/NEW carrier rebinding. Run
`tests/fixtures/owner_week_route_images.py` in the same networkless privileged image-build container
with fresh output at `/work`, current source at `/source`, OUTPUT_UID/GID set: it extracts each image
read-only, uses pinned construct/readers and directory main, checks both carrier bindings/stale copies,
then removes disposable extractions. NL inode/device rebind applies only to extractions, never sealed
images; real boot retains its standard binding gate. No --help/hash-only semantic substitute.
Use the canonical snapshot reader under UID/GID991 for extracted NL transport responses; the
RPC public_gateway envelope includes profile_sha256 and is not the directory snapshot wire format.
Retain normal42/19/3 admission; separately hash the last3failure disks against their retention.json
and inventory authority/receipts before and after. The old counter alone does not cover these3.
Use the already qualified bounded host audit, resource/seal/freshness gates, then exactly one launcher
invocation. At first refusal stop effects, retain evidence/authority, flush/stop own resources, classify
the actual exit independently and STOP. No in-operation fixes, second launch, production apply or2B.2.

## HOST-PRESERVATION physical result — STOP (13 December)

Consumed operation `preview-sandbox-250b2f8b0a224159`, executed4c7ee765: one KVM3 attempt,
not an issuance success. Bounded pre/post42/19/3 preservation and boot bindings PASS. The initial
automatic directory service rejected PRIMARY_ROUTE_CHANGED before renewal.timer. Final RU image
has no node-fleet.json snapshot_target; pinned node.construct returns None, inconsistent with
gateway-routes primary target. Do not bypass equality, broaden grants, edit these images or retry.
Next separately authorized source task must qualify materials() RU snapshot_target against the
actual rendered directory command/config (same pinned argv/runtime14/serializer/security policy),
then create a new fresh operation. This is not permission to start that task automatically.
Original producer and first failure remain immutable. Full validator rejects and both actual and
independent launcher classifications are1/NOT_ACCEPTED. Flush3/3 followed by bounded forced-stop3/3,
not graceful poweroff; containers/processes/sockets removed. Retain the3new failure disks/authority
with retention.json hashes until explicit resolution, alongside prior19historical and3R3 disks.
Renewal/NEW scheduled RPC/COMMITTED/CLEANED/leaf-CRL-floor advancement NOT_RUN; receiver journals
match OLD baselines. Do not treat static generation=new, publisher readiness or boot PASS as renewal.
Overall2B.1 NOT_ACCEPTED, production NOT_READY/0/0; no further rehearsal, apply,2B.2 or authority transfer.

## HOST-PRESERVATION bounded admission (13 December)

Use only a fresh output root/operation after host-only qualification; R3/R4 roots remain consumed.
`owner_week_preservation_audit.py` uses180s scan,190s external hard deadline and15s cleanup.
Rationale:6GiB logical at40MiB/s153.6s plus26.4s margin; normal-cache measured17.05s, not cold PASS.
Do not increase global `sandbox.run`20s or production/RPC deadlines. A dedicated unique helper
intent precedes Docker startup; readonly/networknone/no-KVM, immutable image/Python3.14 -B.
Metadata19 only; hash42pins and all3retained R3 disks against saved retention hashes, never expand
to all historical disks. Record logical and allocated bytes separately,4MiB reads and stable fstat;
partial digest is never published. JSONL progress is diagnostic, not per-block fsync receipts.
If the last JSONL line is truncated, preserve its preceding complete records and fail closed;
keep the specific helper refusal separately from its nonzero process-exit diagnostic.
Owned helper removal and confirmed absence are mandatory; UNKNOWN cleanup denies admission.
`admission.intent.json` is durable/create-only before fallible gates. `host-admission.json` on
refusal says host1/physical0/NOT_RUN/exit1; no fabricated `result.json`. Never retry that root.
Repeat freshness >900s after all long audits/seals, immediately before launch intent. Guest
admission before renewal.timer remains mandatory. Post-audit uses the same bounded helper;
failure is separate from original producer failure and retains disks/authority, never unchanged=True.
Only substantive evidence + real flush + preservation + confirmed cleanup may authorize retirement.
Host-only qualification is not physical issuance acceptance or production authorization.

## R4 host admission refused — STOP (13 December)

Host11b94e96 was invoked once with prepared operation `preview-sandbox-50fb9952612749d0`; it timed
out in read-only preservation hashing before launch/boot intent. **Physical attempts0**, not a failed
guest boot. Do not invoke this root again or infer that any timer/service/native path ran. Actual exit1
and independent post-stop classifier1 agree. R3 entrypoint/publication/monitor regressions are fixed
offline, but this launcher still has an unresolved admission gate and is not qualified for issuance.

The new3R3 full-disk hashes share generic `sandbox.run`20s. A future selected source task must provide
a separately bounded, measured cold-read audit and a durable pre-admission refusal receipt; do not
change global/production/RPC deadlines or hide missing preservation evidence. There was no second
invocation or source fix after this refusal. No guest flush or poweroff occurred because no VM started.
Unused R4 images/authority were removed only after unchanged-seal/no-intent/no-effect verification;
their audit receipts/source capsules remain. All3R3 failure disks/authority,19historical images and
42pins remain untouched. Local `poststop-admission-report.json` and independent classification are
explicitly host-admission-only, not a replacement physical producer. Overall2B.1 remains NOT_ACCEPTED;
production is NOT_READY. Stop; no production apply,2B.2, authority transfer or retry.

## Selected R4 one-shot procedure (13 December)

R3 remains consumed and must not be resumed, edited or replayed. R4 corrects its bytecode and
publication defects after191 offline integration checks; this does not qualify physical issuance.
Use a new fixture/output/operation only after source gates and commit. Run the existing fresh-image
builder, verify final role images/capsule/seals and remove only its reproducible build scratch.
Run the dedicated host command with explicit `python -B`, existing arguments below, plus
`--retained-list R3_FAILURE_IMAGE_LIST` (three `/e/.../ROLE.img` paths). This additionally verifies
R3 failure disk contents before/after, alongside42pins and19historical image metadata. Never use
those R3 images as input. Preserve current security/deadline/TTL/pinned renewal argv contracts.

Read `result.json` as the immutable inside producer, `validation-input.json` as the exact full
post-cleanup independent validation payload, and `host-report.json` as the final report with only
the validator attached. `acceptance.json` uses the real inside exit, not a validator's hypothetical
exit0. `finalization-failure.json` is separate and never replaces first_failure or the producer.
The independent validator also executes the strict classifier in its pinned dependency environment
with the actual input inside_exit_code. Host verifies that echo/digest and refuses any nonzero actual
exit even if a malformed verifier claims PASS. No host dependency/path fallback is permitted.
All these are create-only; existing output or intent forbids replay. Monitor samples/final result
are authoritative; no `issuance-monitor.current.json` consumer or recurring write is required.
One new physical attempt maximum; stop effects on first failure, flush/bounded shutdown/retention
and factual final classification. No production apply,2B.2, authority transfer or second launch.

## R3 physical attempt consumed — STOP (13 December)

The launcher below is **not qualified**: executed c1ea54e9 once as
`preview-sandbox-d4820f8125c34a74`, failed at RU setup before OWNER/timers/RPC. Actual guest boot lacks
`-B`, creates unmanifested bytecode and correctly trips `ISSUANCE_CAPSULE_UNMANIFESTED`. Do not weaken
the source guard, repair these running/stopped images, replay, or launch another root under this permit.
Flush3/3 was acknowledged before bounded forced-stop3/3; no graceful-poweroff claim. Own processes,
container and sockets are gone; three failure images/authority remain private with post-stop hashes.
Host finalization also collided with immutable `result.json` through create-only `sandbox.save`.
Original receipts remain untouched; separate post-stop full failure validation/classification is exit1.

Before a future separately authorized attempt, test exact actual entrypoints with bytecode disabled,
give immutable producer/final receipts distinct names and correct current-sample publication: the
monitor currently also uses create-only save for its recurring `.current.json` (static finding, not
executed here). No source fix was made after the consumed attempt. Retire this failure authority only
after explicit disposition; never use its ageing materials as a fresh retry. Cumulative2B.1 remains
NOT_ACCEPTED despite retained earlier R4/native/combined/login/timer PASS. Production and2B.2 forbidden.

## Actual issuance R3 dedicated launcher (13 December)

Use the fresh-image builder below only after integration checks, then retire its own `rootfs.tar`,
`clean-base`, empty `overlays` and `fresh-ssh` copies after all image audits pass. Never use expired R2
material. Launch exactly once with the qualified Python:
`scripts/owner_week_issuance_launch.py --host FINAL_IMAGES --package ACCEPTED_PACKAGE
--dependencies PINNED_DEPENDENCIES --trust TRUST --tools TOOLS --historical-list R2_WEEK_IMAGE_LIST
--historical-list R2_PHYSICAL_IMAGE_LIST`. The selected worktree must be clean/committed. The launcher
verifies its complete source capsule, immutable container inputs, fresh material margin, resource
headroom and42pins/19historical images, then persists a create-only launch intent before KVM.
It consumes existing final images, never routes through generic `--inside`, root-setup or guest_verify.
Require `boot-assets.json` and one matching kernel/initrd in `boot/`; the builder copies/verifies these
from its immutable clean base before that base is retired. Role ext4 files alone are not boot admission.
Require `image-seals.json` to match all three disks. The guest publisher readiness ACK requires an
actual changed directory from canonical native readback, not merely an active service.

Only automatic timers dispatch NEW requests. The explicit OLD canonical readback occurs before
immutable receiver windows; baseline records remain in final evidence. Typed samples, persistent
RefUnit and passive route collector must all be ready before directory.timer. Renewal admission is
repeated using current distributed snapshots, then renewal.timer alone triggers the pinned serializer.
Independent substantive validation precedes flush; complete validation/classification follows real
shutdown/cleanup. Every wait is bounded. On failure retain images/authority and original receipts;
no retry, replay or repair inside the operation. Exit0 requires full actual issuance, not NOT_RUN.
Synthetic contract tests are structure/logic tests, not permission to label a physical run PASS.

## Actual issuance R2 image checkpoint (13 December)

**Final ext4/preboot PASS; physical launcher still inadmissible.** Build a fresh private output using
`tests/fixtures/owner_week_issuance_images_preboot.py --output NEW_DIRECTORY --package ACCEPTED_PACKAGE
--finite FINITE_RUNTIME --dependencies PINNED_DEPENDENCIES --publisher PINNED_MESH_CORE --trust TRUST
--tools TOOLS --inventory INVENTORY` with the existing qualified Python environment. The fixture checks
capacity/pins, exports the maintained base once, stages full source manifests on both boundaries and
generates fresh test-only authority inside a networkless builder. It does not expose /dev/kvm or boot.
Final disks are independent ext4; temporary common files are hardlinked, not three full tree copies.

Inspect `final-images.json` and independent debugfs readback, not merely stage_guest_payload output.
Actual role SSH snapshot/helper preboot and current venv/ExecStart/source/metadata checks are required.
Boot must call `owner_week_issuance_images.finalize(boot=True)` after final filesystem installation:
NL locator inode/device rebind precedes receiver/helper binding. Never open private directories to991.
Runtime-generated /run sockets/process/session/namespace identities cannot be accepted offline.

`owner_week_service_sandbox.inside` rejects issuance markers until a dedicated physical orchestrator is
implemented. Missing producers: per-NL empty-journal observation windows, continuous timer/runtime
process samples and full distributed report/flush/cleanup assembly. The passive observer and independent
validator are implementation contracts, not recorded physical PASS. Actual issuance classification
requires complete raw independent validation; transport NOT_RUN is never successful here.
Recheck natural due, validity margin and source/image manifests immediately before a future authorized
single run; recreate authority if stale. Preserve all earlier19 disks/42pins. No production/2B.2.

## Actual issuance R1 integration (13 December)

**PARTIAL; no physical launcher admission.** `owner_week_issuance_runtime.py` adds the canonical
forced-command adapter. It validates UID/GID991, SSH_ORIGINAL_COMMAND, fixed configuration hash,
expiry and pinned snapshot/API/ProfileStore origins; the unchanged snapshot `main()` validates
Configuration/locator/helper and dispatches through the existing narrow sudo command. The wrapper
calls that main once per admitted RPC; it does not call the helper again. Durable intents precede
mutating RPC, and missing/non-success/mismatched ACK prevents any subsequent write, including a new
operation. The original accepted inspect receiver and all14 installed renewal modules remain unchanged.
Only allowlisted hashes/context and PID/starttime/UID/GID/boot/cgroup/namespace identities enter evidence;
raw request/response/payload/stderr/private key data do not enter the journal.

`tests/fixtures/owner_week_issuance_runtime_preboot.py` uses a disposable networkless base container,
real sshd/SSH forced command, actual sudo/installed node subprocess and real pinned mesh-core publisher.
Both roles are exercised sequentially on loopback, not in separate VMs or through OWNER. Snapshot,
inspect, acquire and replay refusal pass; changed helper/locator/publisher contract/profile mode and
wrong original command refuse without changing owner state. Test-only metadata changes are restored
within negative tests; this is not recovery of a physical UNKNOWN operation. Retained receiver records
are sanitized. Process evidence must still be correlated with the future NEW OWNER chain.

`install_config_paths()` creates the exact controller-fleet/node-fleet/gateway-routes paths used by
installed ExecStart; RU node-fleet refers to RU, not NL1. The test interpreter uses the pinned base
image's system cryptography plus pinned dependencies. Both exact argv imports/--help and generated
units pass preboot; controller is not manually launched as a substitute for the physical timer.
The test renewal timer is one-shot OnActiveSec3s; directory uses1s/OnUnitInactiveSec30s, Accuracy100ms,
zero random delay and Persistent=false. These schedules are isolated fixtures, not production schedule
proof. TTL14400 and installed120s serializer/RPC waits are unchanged. API/chat units are test idle
process barriers; their actual PID1 lifecycle remains unqualified. The RU barrier sees directory timer
inactive after the serializer stop, so it must not own restoration; serializer finally owns that restart.

`bind_publisher()` binds binary968216f5 and the actual relay/gateway unit bytes. It removes the stale
receiver.pyz publisher contract without changing canonical0640/root:991 or private0700/0600 guards.
Directory schema is version/family/issued_at/expires_at/seeds: no standalone signature exists. The
accepted strict verifier checks current validity and RU/NL hash equality alongside verified certificate
trust/signatures. SSH/source/publisher binding supplies provenance; do not claim a directory signature.

`stage_guest_payload()` includes only one role, pinned runtime/dependencies and an exact source capsule
including both issuance modules/profile_snapshot. It is an image payload, NOT a qualified guest image.
Compose it with a clean existing base, segregate transport/host keys, then rebind locator inode/device
and helper/config hashes on the actual fresh guest before final bindings. Final image assembly, boot
setup, continuous observer, NEW dispatch collector, automatic renewal/directory sync and independent
physical validator are unfinished. Zero VM attempts; no automatic continuation to2B.2 or production.

## Actual issuance preparation (13 December)

**PARTIAL; no physical issuance launch is implemented/enabled in this checkpoint.**
`scripts/owner_week_issuance_sandbox.py` audits the saved finite runtime and17-source package against
the installed14-module aggregate and exact serialized entrypoint. Its fresh-material builder requires
a root test namespace marker and no default route; never run it on the host. Normal leaf/CRL TTL14400
and natural due policy are unchanged. Signer stays in the RU role; NL canonical profiles are the sole
profile source, not a copied `live/gateway.json`. Config/anchor files remain in private0700 parents;
canonical profiles retain root:991/0640 and their required parent metadata.

`tests/fixtures/owner_week_issuance_preboot.py` runs in a disposable networkless base-image container.
It uses the exact installed controller/signer with explicitly substituted in-process RPC and offline
service barriers. Its scheduled-* ID and real COMMITTED/CLEANED archives do NOT prove timer activation,
NEW OWNER routes or physical issuance.65 focused tests/21 negative preboot checks pass. Never use
`verify_local_completion()` as physical acceptance; its result explicitly marks issuance NOT_RUN.

Pinned receiver0120dad0 calls `bounded_file(profile, ..., private=True)` and requires0600. The installed
canonical ProfileStore requires0640 root:991: reusing that legacy receiver directly is incompatible.
Do not chmod the profile, duplicate it or weaken either verifier. Existing `control/friends/profile_snapshot.py`
cd1ca4b1 is verified with the byte-identical pinned ProfileStoredfb353ee/API24713376; UID/GID991 snapshots
read the actual updated canonical profile/directory. This is a separate explicit reader adaptation,
not a claim that the old receiver already supports canonical material. Its packaging and live route
integration are still required. Directory signature acceptance is not established by this preparation.

`stage_role()` exports only one fresh role and excludes the RU issuer key from NL outputs. After a
fresh filesystem copy, `rebind_profile_after_copy()` rebinds publisher inode/device under unchanged
metadata before any owner/completed operation exists; it must run before final consumer binding pins.
`receive_rpc()` is a tested envelope/redaction adapter, not an installed receiver or route authority.
It keeps only allowlisted metadata/hashes, persists intent before writes and refuses replay after
lost/malformed/foreign/refused responses, including REFUSED with exit0. It does not independently prove
NEW forwarding: use the accepted controller-namespace route observations and correlate real connections.

Next integration must preserve real serialized directory stop/drain/restore ownership, prove automatic
renewal and subsequent directory starts, all terminal/material checks and flush/cleanup. Do not reuse
the TIMER-R2 eight-dispatch count: the installed positive offline sequence observed14 RPC per NL.
No VM was booted, no historical authority used, no production contacted; do not start2B.2 automatically.

## Timer lifecycle sandbox (13 December)

**R2 physical PASS; authorization consumed; STOP.** Source b24d4be3 ran once as
preview-sandbox-7f11ef70210d41ad: native OLD/NEW8/8, owned holds/drain/quiet/switch/restore/automatic
reactivation, no replay, final predecessor and independent validator PASS. All four refs survived
disabled timer stop and daemon-reload; Unref4/4/observer exit, flush3/3 and authority cleanup PASS.
78 offline tests/preboot and14 corruptions of actual evidence checked; no production contact.
`owner_week_timer_observer.py` runs only behind the KVM
boundary. Its single live sd-bus connection acquires all four RefUnit references after fixture setup,
before HOLD, and remains until final post-drain receiver readback. Separate busctl processes do not
own those references. PID/starttime/boot/operation/peer credentials/connection identity are checked
on every observation; GetUnit confirms continued availability through daemon-reload. Lost observer
refuses further effects; no LoadUnit, enablement/dependency/GC changes or observer restart fallback.
Explicit UnrefUnit receipts and pidfd-confirmed exit close successful observer lifecycle. Failed/unknown
unref is never retried; disconnect releases that connection's references. Independent diagnostics read
each unit/controller journal/client records without the primary observer. Positive typed timer times
and terminal ExecMainPID/start/exit/status bind OLD/NEW even if systemd clears InvocationID; actual
empty fields stay empty. This operation retained InvocationIDs after drain; the cleared-ID fallback
has offline evidence only. No additional operation is authorized; real scheduled issuance remains NOT_RUN.

**Latest R1 authorization consumed; FAIL/STOP.** Source361eb115, operation
preview-sandbox-039fae9822794d28: protected automatic OLD native4/4 PASS after moving route observation
to the RU controller and serializing scoped native permits. Both oneshots remain concurrent. Seven
validator counterexamples now reject; complete RPC/receiver/timer-invocation/boot/trigger evidence is required.
Both timers stop, but disabled/manual-active directory timer unloads before subsequent D-Bus GetUnit:
renewal hold ACK, directory intent UNKNOWN. No switch/restore/NEW/drain; no second operation or repair here.
Future separately authorized work must handle coherent observation across unit unloading and independent
failure readback without converting UNKNOWN to ACK.59 scoped tests/preboot PASS do not close this gate.
Flush3/3/runtime cleanup PASS; three own failure images/authority retained. See the
[R1 result](../releases/2026-12-12-owner-week-successor.md#owner-week-successor-2b1-timer-lifecycle-r1--13-december).

**Previous physical authorization consumed; FAIL/STOP.** f5a1f1a3 ran exactly once as
preview-sandbox-7dc3a320128a46c8. Real timers started callbacks, but `trace_dispatch` called from
inside ProtectHome=yes consumers cannot use the controller's `/root` audit view: SESSION_AMBIGUOUS
precedes native RPC; host later reports TIMER_AUTOMATIC_START_TIMEOUT. One canonical old session
exists in the retained disk; exact in-unit count was not captured. Do not retry this operation or
weaken the hardening/route guard. Next correction requires separately authorized fresh qualification
and controller-namespace observation, not an in-consumer observer. The mode below is an incomplete
qualification implementation, not a passed runbook. No implementation fix followed this failure.

`owner_week_service_sandbox.py --consumer timer-lifecycle` is sandbox-only, never a production
installer. Use the existing trust/tools/inventory/native-inputs and ROOT identity/dependency paths
listed below; pass ROOT identity as `--load-identity`, as with `--consumer root`. Use a fresh absent
LinuxData output directory. Original120s inventory validity is unchanged: historical inventory is
used only to render accepted bindings; the timer controller independently captures fresh guest
PID1 state with its own120s admission bound. No production refresh is needed or authorized.

Only these pairs are allowed:

| Timer | Service | Bound historical observation |
| --- | --- | --- |
| family-connect-credential-renewal.timer | family-connect-credential-renewal.service | enabled; active/waiting; OnBootUSec=2min |
| family-connect-restricted-directory-sync.timer | family-connect-restricted-directory-sync.service | enabled; active/waiting; OnBootUSec=30s |

The42-pin predecessor plan and timer hold/restore receipts do NOT contain complete timer definitions,
recurrence, explicit Unit, Persistent, AccuracySec or RandomizedDelaySec. Do not infer those production
values from defaults or old successful triggers. The later12December inventory confirms active/waiting,
not fresh production enablement. Both native service entrypoints and their14-module ROOT source set
are pinned; their full original ExecStart is replaced explicitly in this fixture.

Disposable units use **OnActiveSec=1s, OnUnitInactiveSec=2s, Persistent=false, AccuracySec=100ms,
RandomizedDelaySec=0**, explicit matching Unit, Type=oneshot, Restart=no. Renewal is enabled-runtime;
directory is deliberately disabled but manually active. These are TEST_ONLY intervals/states, not
production configuration. Callback executes pinned SshNode.inspect/read_gateway on both NL and waits
on a bounded test completion barrier. It is not the serialized issuer or real certificate issuance.
LOAD/HTTP gain no timers; neither their accepted qualification nor login is rerun separately.

The controller journals intent before effects, claims each active timer explicitly, confirms stop,
and never stops the service. Busy/failed/queued oneshots block drain; their natural successful exit
and stable invocation are required. Quiet hold spans a full test recurrence interval. Only the two
timed consumers are switched here using the accepted override renderer and route-chain verifier;
the accepted four-consumer SWITCH gate is not redefined. All required timed bindings are checked
before any timer start, including possible immediate Persistent catch-up. Only acknowledged own
holds restore; enable/disable is never used by the lifecycle controller. Immutable ownership records
remain evidence, while restore ACKs distinguish completed holds. UNKNOWN is read-only reconciliation,
never permission to repeat stop/start/switch. A reconstructed controller returns confirmed restore
receipts without repeating effects. Original production/full scheduler acceptance remains separate.

On physical failure retain the original first failure/UNKNOWN images and stop; no fix/retry in that
operation. Normal harness flush/cleanup is unchanged. Offline checks and unit parsing do not prove
PID1 execution. See the [dated timer result](../releases/2026-12-12-owner-week-successor.md#owner-week-successor-2b1-timer-lifecycle--13-december).

## Login recovery sandbox (13 December)

**R1 is an offline checkpoint, not physical acceptance; STOP.** Repeated loginctl `-p` properties,
class-aware user/manager validation, bounded read-only forwarding readiness, root-only passive logout
and independent final evidence validation are implemented. The pinned259.9 parser and prepared tree
are checked. Existing20s readiness/8s logout deadlines remain unchanged; no gateway readiness retries.
The strict >12GiB gate refuses11,023,814,656bytes. All located candidates are protected prior LOGIN or
historical UNKNOWN, so no images are moved. A new physical run requires sufficient safe capacity and
fresh authorization; the command below is prepared but NOT executed by R1.

**The previous physical authorization is consumed.** Source91b23316 ran once as preview-sandbox-46270a51675e4af6.
Real PAM/user-manager/agent/initial OWNER start PASS; LOGIN_PAM_SESSION_COUNT refused before route
verification/relogin. Both user and manager-early sessions are logged; total-session-count==1 is not
a valid login-session uniqueness rule. The raw property response was lost at this guard. R1 now
implements independent login/manager validation and pre-guard readback; actual relogin remains untested.
Do not weaken R2 route proofs or treat the first start as recovery acceptance. No fix/retry occurred in
this operation. Flush3/3/runtime cleanup PASS; three0600 images and authority retained, exit1.
Free11,024,834,560bytes is below the next-run gate. Do not reuse the output path or move UNKNOWN.

`owner_week_service_sandbox.py --consumer login-recovery` is a separate sandbox-only path, not a
production installer. It uses a dedicated UID993 user, an owned agent, real PAM SSH login on guest
loopback2222 and persistent `systemd --user` default.target autostart. No manual OWNER start or restart
is used. Existing loaded/inactive/failed units are preserved. An unresolved intent from ANY launcher
invocation blocks a later start; read-only reconciliation cannot promote UNKNOWN into PASS.
Logind UserStopDelaySec=0 is configured in the disposable guest image, not on the host. No linger or
real timer changes. Original expiry/authority are immutable. R2's single-session route_chain is unchanged;
this path separately retains/rechecks fresh session records and correlates causal receiver readbacks.

Only under a fresh explicit authorization, with an absent output directory and >12GiB free:

```sh
python3 -B scripts/owner_week_service_sandbox.py \
  --run /mnt/data/family-connect-work/week-successor-2b1-login-recovery-r1-20261213/rehearsal \
  --consumer login-recovery \
  --trust /mnt/data/family-connect-work/week-successor-dev-20261212/trust.private.json \
  --tools /mnt/data/family-connect-work/fc-week-tools-20261207 \
  --inventory /mnt/data/family-connect-work/week-successor-2a-20261212/final-live/inventory.private.json
```

Pinned base/runner remain `7110fc4a…` / `eedc1779…`; no new packages or timeout/resource relaxation.
The networkless `tests/fixtures/owner_week_sandbox/login_offline.py` verifies prepared files and a real
agent signature but explicitly substitutes systemctl and is NOT physical login acceptance. A failed
physical run consumes its authorization; preserve images/UNKNOWN and never repeat its mutations.

## Combined runtime R1 (sandbox only)

R2 publication correction: ready/permit/result files become visible only after complete JSON, final
permissions and file fsync, using a same-directory exclusive temporary and no-replace hard link, then
temporary removal and parent fsync. Never retry a publication/dispatch after an uncertain result.
LOAD public permits are0644 at publication; private observations remain0600. File entrypoints and
imported runtimes share GuestRefusal, so a received guest refusal is REFUSED/acknowledged, not lost ACK.
R2 authorizes at most one fresh physical operation only after current production strict PASS and the
unchanged >12GiB gate. A writer race allows one bounded read-only strict retry, not a rule relaxation.

**R2 completed13December:** source5a1346d33bd6ddc562919c584976c15bbd302102, operation
preview-sandbox-89655289abf14f0f under `week-successor-2b1-switch-consumers-r2-20261213/rehearsal`.
All16 physical cells, coherent VERIFIED transition, clean admitted HTTP drain, identity/no duplicates,
predecessor, Ethernet/PCAP and flush3/3 PASS; runtime/test authority removed and launcher exit0.
Initial/final pending empty,26/26 unique host action acknowledgements; release/finish each dispatched once.
Six stopped raw images retain their exact historical contents in private verified archives; restoration
paths, SHA256, uid/gid/mode/timestamps and full-restore verification are in that evidence root's
`capacity/restoration-manifest.json`. Restore exclusively to original paths and verify hashes/metadata
before use; never run from compressed evidence or reinterpret historical UNKNOWN as settled.
Strict disk gate passed with13,347,909,632 bytes; after cleanup13,280,174,080. No gate/timeout/TTL change.
The authorization is consumed. A new run requires a new task/authority/root; do not replay this operation.
Actual timer lifecycle/login/successor scheduled issuance remain NOT_RUN; overall2B.1 NOT_ACCEPTED.

`OWNER-WEEK-SUCCESSOR-2B.1-SWITCH-CONSUMERS-R1` introduced an executable qualification path, not production
installation or acceptance. The R1 implementation iteration itself did not run it physically.
The older “combined offline” guard below still applies to offline bundles; only fresh `--run` builds
new authority and a matching durable launch intent. Never relabel/reuse a previous bundle/operation.

From dad9, after separate physical authorization and resource admission, the reproducible command is:

```sh
python3 scripts/owner_week_combined_sandbox.py \
  --run /mnt/data/family-connect-work/week-successor-2b1-switch-consumers-physical-next \
  --trust /mnt/data/family-connect-work/week-successor-dev-20261212/trust.private.json \
  --tools /mnt/data/family-connect-work/fc-week-tools-20261207 \
  --inventory /mnt/data/family-connect-work/week-successor-2a-20261212/final-live/inventory.private.json \
  --native-inputs /mnt/data/family-connect-work/week-successor-2b1-native-20261212/prepared-final \
  --load-identity /mnt/data/family-connect-work/week-successor-2b1-native-load-20261212/identity.private.json \
  --root-identity /mnt/data/family-connect-work/week-successor-2b1-native-root-20261212/identity.private.json \
  --http-metadata /mnt/data/family-connect-work/week-successor-2b1-http-drain-rebind-20261212/http-metadata.private.json \
  --root-dependencies /mnt/data/family-connect-work/week-successor-2b1-native-root-20261212/dependencies \
  --http-dependencies /mnt/data/family-connect-work/week-successor-2b1-native-http-20261212/dependencies
```

Root must not exist; both dependency directories require their checked adjacent `dependencies.private.json`.
All listed inputs were locally readable/verified; no production refresh. Required images:
`fc-host-rpc-kernel-base:20261210` (`7110fc4a8e40…`) and `fc-owner-week-qemu:2b1-r1` (`eedc17796547…`).
Existing preflight enforces exact runtime tools, accessible KVM, networkless Docker, resource limits,
42 predecessor pins, TTL604800, unchanged deadlines, and **strict free disk >12GiB** before preparation.
R1 free space was below this gate. R2 ran this command once with the fresh root recorded above;
the illustrative unused path is not authority for another run. No second/recovery replay is permitted.

Runtime stages: OLD_ACTIVE, OLD_QUIESCING, OLD_DRAINED, SWITCHING, NEW_BOUND, NEW_ACTIVE, VERIFIED.
Native clients execute under qualification units with approved properties; these are not actual timers
or a login launcher. No real timer is held/restored/installed; timer/login/scheduled issuance NOT_RUN.
Six OLD ROOT/LOAD results, OLD HTTP NL2 and admitted OLD HTTP NL1 produce exactly8 OLD results.
The admission barrier closes before graceful stop; OLD8/8 plus empty strict drain precedes any rebind.
All four effective new bindings must agree before new permits; all8 NEW results, identity/no duplicates,
independent receivers and predecessor are required. Receiver labels alone never prove generation.
Intents/results/observations are private and exclusive. Lost ACK permits only read-only reconciliation;
never repeat release/finish/dispatch or erase pending. On failure preserve actual bindings and evidence;
bounded own-VM/container cleanup remains available independently of native functional acceptance.
Only complete functional+transport+flush+evidence acceptance permits deleting that operation's own
disposable images/authority. PCAP and structured evidence remain. Any doubt retains images and exit1.
Matrix acceptance, coherent transition, HTTP drain, pending inventory, runtime cleanup, authority removal,
launcher exit and overall2B.1 are separate; an offline test or exit0 is not overall2B.1 acceptance.

Task `OWNER-WEEK-SUCCESSOR-1` is an offline source/preparation gate, not permission
to switch production. Use `scripts/owner_week_successor.py`. It has **no apply,
renewal, systemd installation, grant installation or cleanup execution command**.
The legacy week and incident packages remain unchanged.

## Trust and inputs

### Native root checkpoint (12December)

R2 records numeric identity to flushed stderr before the guard, preserving the raw group
list on success and the journal/effective unit properties/exit status on failure without
client JSON. The saved input[0] came from primary-inclusive `id` output, not `getgroups()`.
The root-only predicate requires UID/EUID/GID/EGID0 and supplementary groups contained in{0};
empty and[0] are equivalent membership, but raw evidence must never be normalized away.
Foreign groups/nonzero IDs still reject before native dispatch. Do not add a unit group
override to make the check pass. R1's historical actual identity remains unknown. No future
run is authorized by this diagnostic change; preserve unchanged launcher gates/cleanup.

R2 is now exhausted and accepted for the selected root-native scope:7034f1f8 ran both
consumers on both NL with actual IDs0/raw groups[], independent proofs/negatives,
unchanged participant state and predecessor, flush3/3 and cleanup. Do not replay it.
Keep `unit_failure` separately from the generic evaluator `first_failure` summary so
refusal diagnostics survive final JSON persistence. That archival alias was added/tested
after R2, not VM-executed; the guard is unchanged. HTTP remains NOT_RUN and2B.1 NOT_ACCEPTED.

R1 executed unchanged candidate901e3d08 in one physical three-guest run. Image preparation
passed, but both qualification drivers rejected `ROOT_CLIENT_IDENTITY` before invoking
their pinned clients. Actual UID/GID/supplementary groups were not saved before that
guard; a mismatch cannot be attributed to a particular value from the journal alone.
Preserve the complete RU journal: the consumer-level generic evaluation failure does
not replace the earlier driver traceback. Do not equate transport/flush/predecessor PASS
with native acceptance, or weaken the verifier to accept an assumed group set. Resolve
the actual service identity using evidence before any separately authorized new run.
R1 has no native namespace/request/receiver or native negative acceptance; HTTP remains
NOT_RUN and scheduled renewal is not tested by this read-only qualification task.

`owner_week_service_sandbox.py --consumer root --native-inputs "$PREPARED_PACKAGE"
--load-identity "$ROOT_IDENTITY" --root-dependencies "$ROOT_DEPENDENCIES"` selects only
renewal and directory; the identity argument is shared with the existing load launcher.
Use the retained reproducible launcher and all ordinary trust/tools/inventory/new-root
arguments. This is not permission to rerun an exhausted operation. Offline preparation
still returns `native_ready=false`, `vm_launch_allowed=false`; flags cannot authorize execution.

The root implementation pins installed14-module maintenance aggregate e9fd3175, transport
596120f5 and scheduled evaluator53f5e256. The saved restricted receiver0120dad0 and saved
API archive24713376 are distinct: only the API archive is reused from the later package,
not its different maintenance source set. Test keys, anchors, certificates, CRLs, profile
locators, participant state and directories are generated independently; original helper
bytes are unchanged. Only two restricted-sync routes are enabled in the root fixture.
Every nested carrier file hash/owner/mode is checked. The locator publisher inode/device
is explicitly rebound to the actual guest filesystem before constructing the node.

Do not recursively chmod root fixtures. Canonical profile parent must be explicitly0750
root:reader and profile0640; authority/state/history/control remain private0700/0600.
Both preflight and image preparation must use umask077. The first root attempt missed
that equivalence and failed before guest boot. Its failure/UNKNOWN record is immutable;
the corrected offline construction is not native acceptance. Units must verify actual
identity/environment/sandbox/wrapper/socket namespace, real receiver records, participant
readback and refusal/no-fallback before transport negatives stop successor. Start intents
remain UNKNOWN/no-replay until confirmed; unconfirmed stop aborts the whole operation.
The sole root attempt has no live namespace/route/negative/predecessor/flush acceptance.
HTTP remains NOT_RUN and its isolated ordinary-registration scenario is unchanged.

Native preparation has a separate offline-only entry point:
`scripts/owner_week_native_inputs.py --trust "$PRIVATE_TRUST" --trust-sha256 "$TRUST_SHA256"
--tools "$PINNED_WEEK_TOOLS" --inventory "$RETAINED_INVENTORY" --sources "$SOURCE_MAP"
--installed-contract "$SAVED_INSTALLED_CONTRACT" --installed-contract-sha256 "$CONTRACT_SHA256"
--output "$NEW_PRIVATE_OUTPUT"` (one shell command).
The source map maps installed `.py`/`.pyz` paths to recovered local files; bytes must
match accepted carrier dependency hashes. The separately hash-bound installed contract
may supply only actual ExecStart entrypoints, never replace a conflicting accepted pin.
Recover installed sources from saved packages/history, not merely current HEAD.
The output preserves original and rendered carrier bytes,17 client source files for
the retained12December inputs, exact mount transitions and full saved service settings.
Non-code bindings are explicit unfilled test-fixture obligations; production keys/data
are neither read nor copied. An audit hook prohibits subprocess/socket effects.
Exit0 means input preparation only: `native_ready=false`, `vm_launch_allowed=false`.
Four override files, source completeness or the legacy HTTP EOF rejection do not grant
VM admission/native qualification. Numeric identities, environment files, actual receiver
bindings, test authority/data and genuine consumer requests still need completion.
Do not install these original route configurations, which still name production bindings.
Load can be selected independently with the service sandbox's `--consumer load`,
`--native-inputs` (the retained prepared package), and `--load-identity` (separately
observed numeric UID/GID/groups and environment-file metadata). Selection does not
change the offline preparer's readiness flags. Admission verifies the pinned monitor,
unchanged load helpers, approved transition, service contract and every nested fixture
binding against the actual image files before boot. Test keys are generated only inside
the networkless runner. Native load runs before transport negatives stop the successor.
Its separate unit calls the real pinned `monitor.remote`, not the monitor daemon's main
loop; the forced receiver audits and execs the installed-contract `cat snapshot.json`.
HTTP needs no invented read-only registration command: its future positive scenario is
ordinary registration of one disposable test identity in isolation, using the real HTTP
handler and gateway receiver. HTTP implementation/execution is not part of load selection.
See the [native checkpoint](../releases/2026-12-12-owner-week-successor.md#owner-week-successor-2b1-native--input-preparation-checkpoint).

The caller supplies a separately approved `fc-owner-week-trust-v1` contract and
its SHA256. A self-consistent plan is not a trust anchor. The contract binds:

- `root`, operator `uid`/`gid`, accepted `operation`, `plan_sha256`, absolute
  `expires_at` and `forward_expires_at`;
- `files`: relative paths mapped to exact SHA256/UID/GID/mode records for the
  plan, digest file, OWNER runtime/configuration, grants, prepare/forward,
  consumer/terminal receipts and every retained operation intent;
- `acceptance`: path and file binding of the accepted repair result, including
  persistent login-launcher acceptance and saved OWNER resource ownership;
- `login_source`: path and binding of the reviewed autostart source;
- `conflicting_operations`: reviewed unresolved operations; any entry refuses.

Keep this contract, receipts, configurations, component payloads and private
reports outside Git in a mode0700 LinuxData directory. Files are mode0600 or
the retained exact read-only mode. Do not generate trust by accepting an
arbitrary directory's own manifest. Review the external operation/plan anchor
and receipt custody first; preserve the approved contract digest independently.
The tool intentionally does not auto-create or auto-approve a trust contract.

The v1 input adapter checks exact reviewed legacy tool hashes and reconstructs
the actual accepted consumer manifest from the saved predecessor inputs.
Its hash must equal staged, qualified and rebound receipts. The adapter is
version-pinned; reusable generation logic has no fixed predecessor date,
operation, expiry or port pair. Future accepted input formats require an
explicit reviewed adapter, not automatic trust in an offline preview.

## Offline command

```sh
python3 -B scripts/owner_week_successor.py --offline-check \
  --predecessor "$ACCEPTED_WEEK_DIRECTORY" \
  --legacy-tools "$REVIEWED_WEEK_TOOLS" \
  --trust "$PRIVATE_TRUST_CONTRACT" --trust-sha256 "$APPROVED_CONTRACT_SHA256" \
  --output "$PRIVATE_NEW_OUTPUT" --nl1-port 50212 --nl2-port 50196
```

Port arguments are candidates, not a claim that production ports are free. The
pure preparation API also accepts a retained occupied-resource inventory. It
rejects parent/ancestor overlaps and occupied ports, units, sockets and directories.
Production requires a fresh authoritative inventory. Output must not exist; its
parent must be private and operator-owned. No output is written until all checks
succeed. An audit hook rejects process creation, exec/system and socket operations.
No SSH-agent is contacted.

The check first reproduces `PREVIOUS_PLAN_IDENTITY` and
`DAY_SOURCE_PREIMAGE:http-registration` from the old tools. It then prepares two
successor previews from real saved carrier bytes, without SSH/systemctl/network
or a production plan. Their schema is `fc-owner-week-preparation-v1`, with
`simulation_only=true` and `production_apply_allowed=false`. The second preview
is a simulation, **not an accepted operational successor**. Timestamps are scenario
data, not an activation permit/reservation. Expired predecessors and less than1800s
headroom refuse.

## Prepared components and invariants

- Exact604800s window; forwarding ends at expiry minus1s. HTTP
  `stop_dispatch_at` retains the expiry-minus30s dispatch boundary.
- Eleven root/load/HTTP carrier files preserve approved Python/zipapp bytes;
  only route bindings, paths, times, wrapper hashes and manifests change.
  Weekly helpers never receive another86400→604800 patch.
- New OWNER/watchdog configs, unchanged runtime, four socket/proxy unit payloads
  with accepted hardening, and a generation-bound login interface:21 hashed
  component entries in a private artifact, not installed files.
- Grant requests preserve commands, fingerprints and authorized-key destinations;
  no new authorized_keys lines are generated/installed. NL2's two accepted grants
  sharing one file do not require two receipt entries.
- Exact accepted SSH-agent checking functions are preserved as a compiled but
  unexecuted module: expected public key exactly once, `ssh-add -T`, and stable
  operator-owned socket identity. Offline login decisions consume explicit proof
  records; they do not claim a live signature check.
- Cleanup selects only the named new generation, retains every ancestor and
  refuses UNKNOWN/nonterminal outcomes. Cleanup descriptions are not executable.
- Unreviewed intents, missing terminal receipts or conflicting operations refuse;
  no automatic replay or rewriting of historical evidence occurs.

## Reproducible tests

```sh
FC_WEEK_SUCCESSOR_TRUST="$PRIVATE_TRUST_CONTRACT" \
FC_WEEK_SUCCESSOR_TOOLS="$REVIEWED_WEEK_TOOLS" \
python3 -B -m pytest -q -p no:cacheprovider tests/test_owner_week_successor.py
```

Real-package tests skip without private inputs; such a run is **not** offline
acceptance. The accepted run must have no skips. Tests cover retained inputs,
cloned-byte corruption, UID/GID/mode/hash and receipt failures, expiry/headroom,
604801 refusal, conflicts, three-generation preservation, cleanup UNKNOWN/no-replay,
login binding and effect-free CLI checks.

## Integration boundary

IMPLEMENTATION/OFFLINE ACCEPTANCE do not imply PRODUCTION READINESS. A separately
authorized task must bind fresh live prestate/ownership/free-resource observations,
qualify generated components in actual root/load/HTTP sandboxes, supply a reviewed
apply/rollback adapter and install/qualify the new generation's persistent login
launcher. That adapter must consume the explicit predecessor contract, not reuse
legacy date/port guards. Actual SSH-agent, grants, timers, terminal/no-owner state,
material and directory proofs remain gates. No live checks, consumer switch,
retirement or OWNER-off acceptance occurs in this source-only task.

## OWNER-WEEK-SUCCESSOR-2A

The original CLI remains strictly offline. A **separate** live read-only command
uses the externally pinned trust contract, existing administrative SSH pins,
accepted route/grant verifiers and existing strict credential verifier:

```sh
python3 -B -m scripts.owner_week_preflight \
  --trust "$PRIVATE_TRUST" --trust-sha256 "$ACCEPTED_TRUST_SHA256" \
  --legacy-tools "$PINNED_WEEK_TOOLS" --login-source "$PINNED_LOGIN_SOURCE" \
  --nl1-port 50212 --nl2-port 50196 --output "$NEW_PRIVATE_OUTPUT"
```

Run from the agreed VPN checkout. Output must not exist; keep its private0700
directory on LinuxData. Neither this command nor importing the adapter installs
anything. Failed checks retain local private diagnostics, not operational permits.
Existing inputs/receipts are never updated: SSH stdout/stderr evidence is redirected
to the new output directory, including evidence from the legacy strict verifier.
Do not invoke old `verify_route()`, which writes a receipt in the historical root;
the new collector invokes only its pinned read-only remote proof programs.

The observation includes OWNER PID/InvocationID/runtime/config, installed persistent
launcher hashes, expected public identity exactly once and actual `ssh-add -T`
through the accepted stable operator-owned agent socket. RU checks existing
forward listeners/session descriptors, socket metadata, proxy/expiry units,
carrier hashes, four consumer mount bindings and actual load/HTTP process namespaces.
NL checks accepted grant receipt hashes, live authorized-key line hashes, expiry
and cleanup timers; candidate paths/units are checked on all three hosts. Strict
terminal proof checks all three credential participants and both directories.
No traffic probe, credential issuance, timer hold or policy change is performed.

Inventory expires120 seconds after collection starts, binds exact predecessor and
candidate hashes, and is **not a reservation**. Inspecting occupied resources cannot
prevent another actor taking them. Future apply needs fresh authoritative reads,
quiet/fencing checks and an independently issued real plan; changing preview flags
does not create such a plan. The v1 predecessor reader remains deliberately tied
to the currently accepted source/receipt family; future accepted receipt schemas
need their own reviewed trust adapter, not automatic adoption.

### Isolated transition protocol

`scripts/owner_week_adapter.py` supplies `prepare_consumer_transition`,
`IsolatedBackend` and `Adapter`. The transition renderer extracts only the three
pure mount/drop-in rendering functions from hash-pinned existing consumer code,
including its approved dynamic load-view correction. It preserves writable data
mounts, ExecStart/environment and original SSH binding while replacing only the
generation's wrapper/socket/view sources. It never imports stale day predecessor
guards into a new production plan.

The fourteen ordered states are VALIDATE_PREDECESSOR, LIVE_PREFLIGHT,
PREPARE_NEW_GENERATION, STAGE_NEW_ROUTE, VERIFY_NEW_ROUTE, STAGE_CONSUMERS,
QUALIFY_CONSUMERS, PREPARE_LOGIN_LAUNCHER, SWITCH_CONSUMERS, VERIFY_BINDINGS,
RESTORE_OWN_TIMERS, OBSERVE_SCHEDULED_SERVICES, VERIFY_CURRENT_MATERIAL,
ACCEPT_NEW_GENERATION. Before effects, durable intents bind operation, candidate,
inventory and pre-switch bindings; a local writer lock serializes the adapter.
Lost ACK leaves UNKNOWN. `recover()` reads durable independent backend receipts
and actual staged bytes, never executes an effect again. Missing receipt stays
UNKNOWN; partial switch remains PARTIAL. Rollback contract distinguishes before
switch, partial switch, switched/not accepted and confirmed isolated completion;
there is no blind rollback or automatic replay. Only generation-owned holds return.

The backend writes21 real component payloads and four actual rendered drop-ins
under a new private root, validates their hashes and simulates consumer/timer state.
It does **not** create Linux sockets, grants, namespaces, running services or a new
login launcher. `ISOLATED_ACCEPTED` means protocol/filesystem acceptance only.
Scheduled-success test fixtures derive from real retained strict proof structure
with explicit isolated operation/time/binding changes; they are not genuine new
scheduled renewals or cryptographic acceptance of new material. Old scheduled
receipts refuse. Tests never turn these fixtures into production evidence.

Reproduce the combined retained-input suite (no skips when all inputs exist):

```sh
FC_WEEK_SUCCESSOR_TRUST="$PRIVATE_TRUST" \
FC_WEEK_SUCCESSOR_TOOLS="$PINNED_WEEK_TOOLS" \
FC_WEEK_SUCCESSOR_INVENTORY="$SAVED_LIVE_OUTPUT/inventory.private.json" \
  "$LOCKED_TEST_PYTHON" -B -m pytest -q -p no:cacheprovider \
  tests/test_owner_week_successor.py tests/test_owner_week_integration.py
```

Tests intentionally use the recorded scenario clock; this does not refresh the
real inventory. Long-running real service observation and fresh post-switch
inventory adoption need a separately qualified backend; they are not implemented
by stretching the120-second proof window. Before real installation: isolated
actual service/socket/grant staging and readback, HTTP drain/partial restart,
namespace binding checks, session/login restart without competing autostart,
timer ownership and natural scheduled renewal under new bindings remain NOT_RUN.
No production modifying backend or production plan issuer is exposed.

### 2B.1 incomplete service sandbox

For the later **2B.1 incomplete service-sandbox checkpoint**, see the release report.
`scripts/owner_week_service_sandbox.py --run NEW_PRIVATE_DIRECTORY --trust TRUST
--tools PINNED_TOOLS --inventory RETAINED_INVENTORY` is a sandbox-only transport
harness, not an integration/apply backend. It verifies retained inputs, renders two
preview-derived test specifications and four consumer overrides, exports a test guest
image, and uses the existing separate QEMU runner with Docker networking disabled.
Only test keys are generated inside that runner; no host SSH-agent, Docker socket,
production credentials or whole private-input directory is mounted. Test guests use
the accepted numeric gateway identities only on private QEMU socket links: no NAT,
default route or external NIC. This does not constitute a production connection.
The original >12GiB disk and existing three-guest CPU/memory gates apply. Missing
runner executables fail before disk preparation. A directory/intention is one-shot;
UNKNOWN is never permission to replay. No login/switch execution entry point exists.
The transport forced command deliberately identifies a **fixture read-only response**,
never a native credential/directory/load/HTTP receipt. The current harness does not
install or qualify those native consumers; rendered overrides alone are not acceptance.
The original attempt failed before guest boot. The separately authorized R1 attempt
booted three guests and staged only the predecessor; its first NL1 SSH banner timed
out. No successor/native service acceptance follows; no full-operation retry occurred.
Before another separately authorized run, build the local runner overlay with
`DOCKER_BUILDKIT=0 docker build --network=none --pull=false -t fc-owner-week-qemu:2b1-r1 -f tests/fixtures/owner_week_sandbox/runner.Dockerfile tests/fixtures/owner_week_sandbox`.
It combines the existing QEMU runner with guest-provided ssh-keygen/ip and their
isolated dynamic loader/libraries; it does not install host packages or fetch updates.
Record actual immutable image IDs. Admission executes dependency/KVM checks before
creating any run intent and retains the original >12GiB gate.

Virtio discovery is bounded15s, initial EOF120s, with duplicate-device refusal.
Route acceptance checks effective socket/service units and bytes, destination port,
listener inode, attached watchdog PID/start/descriptors, generation-bound forwarding
session, OWNER PID/InvocationID/config and live SSH child connection/arguments.
Distinct gateway host keys and independent guest-side request records complement
these checks; a generation echo alone cannot prove the path. Negative fixtures
reject old forwarding, crossed gateway ports, wrong key/port and missing listeners
without silent fallback; R1 reached none of these real negative service checks.

Transport, evidence, flush ACK and process cleanup are separate results; native
consumers remain NOT_RUN and overall2B.1 cannot PASS. Every mandatory flush must ACK.
Final source retains private0600 images and packet captures after any unsuccessful
effect-bearing run, not only missing diagnostics; they may contain test private keys.
R1 itself used the earlier all-flush-ACK cleanup policy: images/keys/captures removed,
three boot logs/journals, staged result and flush/cleanup receipts retained. Enhanced
unit/network/partial-chain diagnostics and broader retention are source-tested only.
UNKNOWN never authorizes replay or deletion of unresolved effect evidence.

R2 replaces eth0/eth1 assumptions with exact per-role MAC contracts shared with QEMU
link definitions. Missing/duplicate/unexpected interfaces, wrong addresses/source routes,
reverse routes or default routes fail closed. Before any normal SSH verification all
three guests produce passive network/unit/session snapshots; no warmup connection runs.
Bounded proxy metadata records counts, first read/write timing, EOF/errno and termination,
never payload. Isolated pcap summaries distinguish ARP/TCP/SSH-identification/FIN/RST
without publishing identification strings or packet content. After VERIFY_OLD failure
only, a durable one-shot diagnostic receives banners directly, through the listener and
Unix proxy (3s each, no authentication, zero sent bytes); these cannot satisfy acceptance.

The R2 run localized missing Ethernet delivery between QEMU link endpoints despite
correct guest routes: RU ARP requests absent from both NL captures. It did not qualify
either end-to-end generation. RU final diagnostics/flush were unconfirmed; stopped
images/captures remain0600 under0700 private directories, including test private keys.
Do not delete or replay them. Subsequent source-only hardening starts dependent guests
after listener-guest readiness and verifies both established backend socket tuples and
QEMU PID ownership before setup. RPC responses handle partial writes without extending
the existing idle deadline. These changes have regression tests, not a second VM run.
R1's historical root cause and the precise QEMU disconnection mechanism remain unproven.

### R3 Ethernet and evidence gate

R3 sandbox qualification additionally requires a loopback-only runner, reciprocal
QEMU TCP inode/PID ownership, exact netdev/virtio MAC argv and passive QMP network/PCI
observations before/after guest setup and at first failure. After SETUP_GUESTS and
before STAGE_OLD, each link sends three experimental EtherType0x88b5 frames in each
direction, bound to one random run nonce and exact endpoint MACs. Independent raw
Ethernet receivers must confirm all frames; no SSH warmup, ARP or forwarding is used.
All four pcap files must be valid, untruncated and contain exactly those six frames
per link endpoint within the qualification interval. Empty/missing evidence is UNKNOWN.
The interval is bracketed by same-inode capture byte offsets before arm and after
independent receipt, not pcap wall-clock timestamps: QEMU filter-dump uses virtual
time plus per-process start seconds. Missing windows, inode replacement and frames
outside the captured byte interval fail closed. No retrospective window is invented.
Successful L2 automatically continues both generations in the same one-shot run,
including simultaneous old/new verification; L2 itself is not transport acceptance.
Sandbox control uses request IDs/action binding and deadline-bounded raw socket reads.
Late timed-out responses are discarded by ID, never treated as flush ACKs. No request
is redispatched; every mandatory flush runs before heavy final diagnostics. Production
RPC is unchanged. Raw captures, restored test images and all key-bearing evidence stay
private; failed operations retain their stopped images. ACPI timeout is separate.

The sole R3 run proved Ethernet in all four directions but stopped before STAGE_OLD
because its earlier clock comparison rejected valid QEMU timestamps. The byte-window
correction has unit tests only; neither transport generation is accepted by R3.

R4 reads only the confirmed capture_end prefix during early qualification, validating
the opened descriptor's device/inode and whole-record boundaries. A growing tail
outside that prefix is not evidence failure. After QEMU stops, parse the full file
strictly. Only explicitly enumerated missing/incomplete capture observations may be
recorded UNKNOWN while transport proceeds after all mandatory gates; nonce/MAC/frame
contradictions, replaced identity, wrong routes, isolation failures and unknown
mutations never use that path. Final PASS still requires complete capture evidence.
R3 remains NOT_ACCEPTED; never invent its missing historical capture windows.

The single R4 rehearsal on6d609bc6 passed both real transport generations on both
gateways, parallel forwarding, independent gateway records, negatives and predecessor
preservation, with early-window/full-file capture evidence and all3 flush ACKs. Native
renewal/directory/load/HTTP services were not qualified; overall2B.1 remains NOT_ACCEPTED.

### 2B.0 recovery boundaries

The original inventory remains valid for at most120s: staging and switching after
expiry still refuse. After a confirmed switch, each continuation independently
rereads the isolated backend, verifies operation/candidate and route receipts,
all21 staged components and four overrides (bytes, UID/GID/mode), exact consumer
mounts/ExecStart/environment, launcher scope, unchanged predecessor, sole RU writer
and the complete timer-hold set against the original inventory. This is a new
state observation, not extension or reissuance of the old preflight. It permits
only remaining verification, restoration of confirmed own holds and isolated
acceptance; it cannot authorize new staging or another switch.

Partial switching remains PARTIAL. Foreign/missing/changed holds, drift or
contradictory readback persist RECONCILIATION_REQUIRED and a bounded diagnostic.
There is no automatic rollback, replay, or API to override that refusal. Journals
without the new transition hash anchor require explicit reconciliation, not silent
migration. Existing completed2A evidence remains immutable historical evidence.

OBSERVE_SCHEDULED_SERVICES and VERIFY_CURRENT_MATERIAL use durable WAITING for
read-only evidence. `step(now)` or `recover(now)` can poll after restart without
executing effects. A legacy read-only UNKNOWN intent can become WAITING only with
the required journal anchors. UNKNOWN for a potentially applied effect still
requires independent receipt/readback; absent evidence never authorizes replay.
New scheduled proof must follow switching, bind this generation, carry a distinct
COMMITTED transaction with root-owned0600 binding, CLEANED/no-owner participants,
matching newer CRL sequences, valid materials and bounded observations. NOOP,
old/future/foreign/incomplete/corrupt proof cannot accept. Acceptance rechecks the
receipt even after a successful earlier observation.

Constructor, step, WAITING polling and recovery share a nonblocking, ownership-
checked flock. Regressions use independent real file descriptors, modeled delays
120s/900s/3h and a switch at preflight+119s with ACK loss. Tests use retained real
component shapes and explicitly isolated receipt models, never production proof.
All144 OWNER checks pass without skips; the42 source bindings and604800s TTL are
unchanged. Actual post-switch service readback/restoration still needs the separate
service-effect sandbox gate; no production backend has been added.

## HTTP native qualification (12 December)

Use the installed HTTP58c5fde9 archive and retained NL receiver69f32dbf plus paidf7571bd4,
not HEAD substitutes. `/friends/challenge` + `/friends/activate` enroll a disposable identity;
fresh proofs for `/friends/gateway-configuration/nl-amsterdam-1` and `nl-amsterdam-2` select
one gateway each. Validate receiver and external HTTP schemas separately and compare real
peers/AWG/TCP/paid-state readbacks. Enabled-policy noncohort coverage is not paid issuance.
Bad proof and spent proof must not dispatch; damaged binding uses a separate fresh proof and
may consume it before remote refusal. Never retry UNKNOWN. Keep raw identity and failed-unit
properties/journal even without client JSON. Restore bindings, verify predecessor, flush all
started guests and clean up before any acceptance claim. This does not authorize switching,
HTTP drain, login restart, production apply, scheduled renewal or scheduled issuance.

Current qualification checkpoint551810f1 did not reach HTTP: real AWG creates fcopen31
before the existing Ethernet interface gate, which fails with KeyError`address`. Preserve
this failure and resolve integration ordering/explicit interface ownership in a separately
authorized iteration; never drop the network isolation gate or replay the spent operation.
Runtime cleanup and flush can pass while UNKNOWN disk/authority retention remains incomplete;
report those outcomes separately. EnvironmentFiles absence in output is not proof of no files.

HTTP R1 network contract: collect `ip -details -j address show`; require Ethernet type and
valid MAC before exact LINKS comparison. Only selected HTTP NL1/NL2 may expose fcopen31,
and only when kernel link_type=none/info_kind=tun/info_data.type=tun agrees. Retain all-link
name uniqueness and full TUN diagnostics; exclude it only from Ethernet mapping/AF_PACKET.
Do not move setup after Ethernet qualification or relax source/default/route/PCAP checks.
EnvironmentFiles must be observed via typed D-Bus a(sb); missing/null is UNKNOWN, not empty.
Stopped UNKNOWN images may be reversibly archived with full restoration/hash/metadata checks;
keep original outcomes and a restoration manifest, never advertise authority removal from compression.

HTTP R1 executed9795ed6f confirms this TUN contract in three VMs, but both native registrations
fail because the reused paid-state fixture omits transport-state.json required by pinned Gateway.load.
This checkpoint is not a working HTTP acceptance fixture. Do not retry the spent operation;
any state initialization correction/new run needs a separately authorized iteration. Do not disable
paid policy. Preserve HTTP503/receiver exit1, unchanged independent gateway state and successful
negative refusal evidence separately. A replay of proof consumed by failed503 is not a successful
registration replay test. Current production leaf expiry was not established by the narrow RU read.

HTTP R2 initializes the installed paid cache format before starting gateway services: exclusive
no-follow0600 file creation, guest integer observed_at, correct node, records={}, file and directory
fsync. Never overwrite an existing cache or pregrant a device. Independent prestate must load through
the hash-pinned paid module with verified origin and show empty peers/AWG/TCP/cache; missing is UNKNOWN.
Do not compare RU request intervals with NL wall clocks. Host-controlled before/after barriers collect
both gateways' independent records around every request; exact content/count/node/operation and
cross-barrier continuity are mandatory. Lost observation cannot authorize a request/replay or PASS.
R2 executed5dbd524a achieves actual HTTP200/registerexit0 on both ordinary gateway selections,
matching API/peers/AWG/TCP/paid applied state, negatives, predecessor and flush/cleanup. Its accepted
scope is enabled-policy noncohort registration only; no drain/switch/login/production/issuance acceptance.
The strict production read on12December19:14UTC separately establishes current installed NL leaf/CRL
expiry20:31:51UTC, not a transaction's historical previous leaf. It is an observation, not future renewal proof.

### HTTP drain/rebind sandbox

`--consumer http-lifecycle` uses two approved-renderer generations with one database and unit.
Verify actual mixed/SIGTERM/SendSIGKILL=no/infinite stop settings before running. The installed
HTTP subprocess deadline is15s; receiver-only post-register/pre-response barrier is bounded8s.
Observe admitted child and main process alive after listener close, then release before deadline.
Only successful old response, clean unit exit and empty cgroup permit changing test mounts.
Fresh process lifetime/InvocationID and actual namespace/wrapper/socket/forwarding proofs are mandatory.
Mount namespace inode numbers can be reused after the previous namespace is destroyed: numeric
inequality alone is not a valid cross-generation freshness contract. Preserve actual proofs before
rejecting a generation, including effective unit properties/InvocationID and process start identity.
Graceful HTTP stop is not Gate.drain acceptance. A historical UNKNOWN marker may coexist with
successful HTTP; its exact inventory must survive, and strict Gate.drain must still refuse
UNSETTLED_OPERATION. Capture-busy is tested with an open listener, connection refusal after close.
Keep bad-binding negatives after positive switching. Never overwrite per-device attempt evidence,
replay partial switching or retry uncertain register. Retain guest evidence disks/authority when
unresolved markers remain; report runtime cleanup separately. This does not switch production.

12December drain/rebind executed70e44937 / preview-sandbox-45c5db36b4af4cb5 is PARTIAL, not accepted:
old NL1/NL2 actual HTTP200/registerexit0 and independent native/API state PASS; admitted NL1 request
completes after listener close, normal unit exit and empty cgroup. Capture-busy while listening and
bounded DRAIN_TIMEOUT are observed separately. One synthetic historical pending remains unchanged;
strict drain UNSETTLED_OPERATION is expected, not a cleanup defect. New PID713 has a different wrapper
but the same namespace number as old PID617; current harness refuses HTTP_STALE_PROCESS at REBIND.
New-generation HTTP/native negatives were not run. Do not retry this operation or infer new-route PASS.
Flush3/3 and runtime cleanup PASS; current three evidence disks and disposable authority retained.
### HTTP drain/rebind R1 — lifetime and no-replay contract

Never compare sequential `mnt:[NUMBER]` strings as unique namespace lifetimes. Prefer the actual
NS_GET_MNTNS_ID64-bit value plus boot_id. Unsupported kernels use held namespace descriptors and
fstat(dev,ino) while both objects exist; this temporarily retains old mounts, not the old process
or cgroup. Release owned descriptors after comparison or bounded final cleanup.
Require pidfd exit for old MainPID/admitted children, empty cgroup, normal stop; then active/running
new MainPID, starttime/boot/InvocationID, real cgroup membership and independently checked bindings.
Private `life-*-observation.json` is diagnostic, not accepted proof. UNKNOWN fields cannot imply PASS.
RPC intent/dispatched/result receipts are immutable. After lost ACK use `life-readback`; never resend
release/finish/start/register. The per-generation stop reservation also spans stop and final cleanup.
Receiver spec labels do not establish generation: match each receiver SSH_CONNECTION to a sampled
OWNER-client-owned socket and the before/after forwarding chain. A missing match refuses acceptance.
Read `acceptance.json` alongside `http-lifecycle.json` and `cleanup.json`: functional PASS with retained
UNKNOWN disks/test authority still means overall NOT_ACCEPTED and launcher exit1. Keep the >12GiB gate.
R1's sole operation preview-sandbox-fe820460090e4750 is now exhausted: functional old/new on both NL,
actual flow correlation, graceful completion, negatives/predecessor/flush/runtime cleanup PASS.
Guest6.1 qualified held-fstat fallback; no old process/cgroup retained and all owned descriptors closed.
Native negative400/403/503 coverage is NL1 only; do not infer NL2 native negative coverage.
Historical pending stays UNKNOWN, failed binding pending separate; images/test authority retained,
launcher exit1 and overall NOT_ACCEPTED are deliberate. No replay or second run is authorized.

### SWITCH-CONSUMERS offline checkpoint (12 December)

`scripts/owner_week_combined_sandbox.py --prepare PRIVATE_ROOT` prepares only a new private input bundle.
Supply separate `--load-identity`, `--root-identity`, `--http-metadata`, `--root-dependencies`,
`--http-dependencies`, plus the existing `--trust`, `--tools`, `--inventory`, `--native-inputs`.
Do not pass a previous operation's authority or reuse an existing output directory. In a networkless
runner with the fresh exported guest rootfs and source capsule, `--tree /work` prepares the common
fixture and both generations without creating/booting VM disks. Metadata/dependency paths stay private.
`combined-tree.json` is offline preparation evidence, never 16 native executions or switch acceptance.
The structural matrix validator requires16 unique consumer/generation/gateway receipts and refuses
missing/UNKNOWN/foreign/duplicate cells. It does not replace actual native/process/receiver observations.

Offline bundles still refuse `COMBINED_RUNTIME_NOT_QUALIFIED`; the fresh R1 `--run` entry described above
is separate and cannot reuse their authority. Standalone ROOT/LOAD qualify still target new.json.
Do not execute those or the synthetic-pending HTTP scenario as a combined positive run.
Keep the accepted R1 scenario intact. There was no physical combined run in this iteration; all16 cells,
physical drain/coherence/timers/login/flush are NOT_RUN, overall2B.1 NOT_ACCEPTED.
Never delete historical UNKNOWN or authority to make exit0. Only this iteration's never-booted fixture
trees were removed after an empty actual pending inventory; all private observations/hashes retained.
The strict >12GiB physical disk gate remains unchanged; no historical image was archived for this checkpoint.
