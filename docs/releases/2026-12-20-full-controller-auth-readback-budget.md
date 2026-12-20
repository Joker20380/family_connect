# FULL-CONTROLLER-AUTH-AND-READBACK-BUDGET-R1 —20December2026

## Latest disposition — continuation from492db940

**INCOMPLETE / TECHNICAL_CONTRACT_FIXED / ONE_NEW_DIAGNOSTIC_USED / READBACK_FRESHNESS_NO_GO.**
Same worktree/session; no delegation. The previously excluded technical-result expectation is repaired
exactly, and full completion requires confirmed cleanup/OS exit0. SOURCE/OFFLINE:4 executor cases,
8 cleanup cases,2 additional catalog/reconstruction cases and the real systemd/pidfd/durable positive
fixture pass. The no-full-binding case correctly returns login_cleanup=None. This does not claim
physical login/controller acceptance: the fresh full run never reaches that effect.

Storage is no longer the blocker. Previous UNKNOWN failure images recover1,884,938,240 allocated bytes
through the accepted retained-failure lossless contract, including actual restoration before unlink.
Verified redundant payload copies from4 completed packaging runs recover950,476,800B; every retained
installer/manifest remains unchanged. Total2,835,415,040B recovered, no shared-image/global prune.
Prebuild free17,234,448,384B with8.5GB peak/2.8GB retained/950MB reserve; launch free14,490,525,696B
and18,525,022 inodes. Final free14,389,239,808B; root remains separate and unchanged in purpose.
The immutable prior UNKNOWN receipts, authority, pins, CAS and new failure images are preserved.

### Fresh preparation and one actual full attempt

Fresh networkless test identity/keys and rendering parent pass the exact preparer; no historical
timestamp edits or production authority copies. The51-file capsule/import/binary gates and actual
final-image UID993/PAM/agent/SSHD checks pass. Build exits0 in77.709383s. Diagnostic source HEAD:
`4edbddbce835583a0438e7bc1e35fba4611ce724`; capsule manifest SHA256:
`459beb1e6d377a763ef3622c4663f2aceb79acce6c7d5beacc425372fb19e27f`.

Exactly one full-native technical=True operation runs: `recovery-20261220-110949-67afd641`.
Production connections/mutations=0/0. Seven stages are APPLIED through QUALIFY_CONSUMERS at original
collect+113.339393s. PREPARE_LOGIN_LAUNCHER enters at+113.363440s with6.636560s left. Its fresh_boundary
raises **NATIVE_RESOURCE_READBACK_STALE**, before stage intent or controller/login effect. The original
clock is not restarted; collect→exception129.830371s is not collect→SWITCH. SWITCH, independent new
bindings, own timer holds/drain/restore and controller cleanup are **NOT_RUN**, not zero-cost successes.
No second attempt, replay, rollback, controller installer retry or executable changes inside operation.
The host's later wrapper reason ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY does not replace
the retained executor's primary stale-readback reason.

| Disjoint full-clock category | Seconds |
|---|---:|
| Commands/effects |32.198799425|
| Readbacks |67.566416253|
| Admission/authorization |16.517152398|
| Ledger I/O excluding fsync |2.430365216|
| fsync |3.467806835|
| Other/unattributed wall gaps |7.649831303|
| **Collect→exception total** |**129.830371430**|

Full collection6.223750s is already within that partition, not added again. Stage/command envelopes
and nested controller/read spans are not independently summed. Actual native worker OS exit1 is
reaped/observed via Popen.wait, worker_stopped=true; host exit1. Flush ACK3/3, graceful poweroff3/3
(the unchanged host guard requires QEMU wait==0), process cleanup confirmed. Host runtime266.983183s
includes baseline and teardown and is not comparable to the full collection interval. Separate flush/
shutdown durations were not instrumented and remain UNKNOWN. No controller was started; VM shutdown
is not being used as controller cleanup proof. Aggregate UNKNOWN/NO_GO is retained.

Largest measured full read envelopes are two independent STAGE_CONSUMERS/CONSUMERS_READBACK calls:
8.718035s and9.264456s. The latter contains9.231677s in actual remote()/SSH (9.191600s subprocess.run).
Its internal authentication/startup/fact-gathering split is not observed; the isolated fixture's80ms
authentication number cannot be substituted. No cache or unproved profiler/transport optimization is
installed. Next concrete gate: reproduce the exact slow reader's remote phases and reduce necessary
read execution cost while retaining the two-second proof freshness and original120s SWITCH guards.
The ControlPersist experiment only establishes a10s read-loop refusal; its underlying cause and
performance gain remain UNKNOWN, so it is not adopted.

Call map: full launcher → native_execution_timing → native_executor_request/full collection and
authorization → StageExecutor.continue_native_execution(technical=True) → execute_native_stage →
fresh_boundary → collect_boundary → read_command_batch → DurableDispatch.resolve/resource_readback
→ NATIVE_RESOURCE_READBACK_STALE. Full-login prepare/serve, SWITCH and final cleanup are not entered.

Private evidence: controller-budget-followup-20261220T1054Z/single-pass/full-timings.json and executable
failure_counterexample.py, original streams, read-only shutdown extraction, image/authority retention
and protection registry. Timings SHA256:
`744de1d68f3ee971cc4401e88050daaa0a6443a710a677c041089af21f7d9cc1`.

PRODUCTION: local OWNER observation11:17:08UTC is active/running, unchanged PID/invocation/NRestarts1.
Last remote strict/bindings09:31:56 and existing-identity NL1 client09:35:18 remain historical, not fresh
PASSs. Due20December11:39:36 is still future at observation; no tick wait or manual renewal. Material
expiry13:09:36; OWNER21December08:59:59UTC, HTTP08:59:30, organizational cutoff06:59:59. No finite apply
or production mutation; NL2 trafficFAIL separate. Full natural-run, R2 acceptance and renewal/directory/
registration/control with the laptop off remain unproved.

## Historical disposition at492db940

**INCOMPLETE / SOURCE_FIXTURE_PASS / PREBUILD_STORAGE_BLOCKED.** Same worktree, starting
40277f124a26529372cfa3720ef3cb0b07594cd9; no delegation or new worktree. The user's newly authorized
one KVM3 diagnostic is **unused**. Historical recovery-20261220-094151-6f6aa4ee remains UNKNOWN/NO_GO;
none of its effects, authority, receipts or code are replayed or rewritten.

Production has no new finite apply or renewal. Last independently confirmed strict/bindings are
20December09:31:56UTC, NL1 existing-identity client09:35:18. These are historical, not fresh PASS.
Current selected finite channel is recovery-20261220-090544-1c6a81ae; OWNER expires
**21December08:59:59UTC**, HTTP08:59:30, organizational cutoff06:59:59. Materials: CRL27632,
expiry20December13:09:36, due11:39:36. Work remains before due; no tick wait or manual renewal.
Local OWNER10:26:37UTC is active/running, same PID2748643/invocation as09:31 and NRestarts1;
remaining lifetime81,202s. This local observation is not new remote strict or client evidence.
NL2 trafficFAIL is separate. Server autonomy with the laptop off and full R2 remain unproven.

## Controller diagnosis and correction

Historical retained evidence establishes:
`full_login.prepare → systemd-run → serve → from_native_context → controller_scope → authorize
→ verify_disposable_environment → RU remote_json → SSH exit255`.
Controller failure.json preserves REMOTE_REFUSED:RU:exit=255; there is no ready/install ACK.
Historical authorization did not request SSH stderr evidence. The preserved extracted tree has no
controller journal sufficient to distinguish agent absence, target/key refusal or another SSH failure.
The exact historical cause therefore remains **UNKNOWN**; the reproduced defect is not retroactively
substituted for unavailable evidence.

The frozen transport uses `ssh -F /dev/null -T -i <bound identity>`, strict pinned known_hosts,
BatchMode, no forwarding, and RU IdentitiesOnly=yes. It supplies neither IdentityAgent nor an explicit
subprocess environment: actual SSH inherits SSH_AUTH_SOCK. The separate `ssh-add -L` environment
does not propagate to that SSH process. Main runner has an explicit agent; the old controller service
did not. The real networkless SOURCE fixture demonstrates this difference, rather than mocking SSH:

- User-manager UID/GID1000, separate explicit runner agent, localhost SSHD with newly generated test
  host/user keys; exact frozen SSH argv/options and actual remote Python execution. No host networking,
  production credentials, published ports or KVM. HOME/PATH/XDG_RUNTIME_DIR, manager/runner/child agent,
  socket metadata, effective SSH options, known_hosts and argv are recorded privately.
- Old launch: manager supplies `/run/user/1000/openssh_agent`; SSH exits255. New service-scoped launch
  selects the test plan agent and remote Python succeeds. Main service exits0, not merely dispatch0.
- Missing, foreign-key and inaccessible agents, wrong target and host-key mismatch all refuse via
  real SSH exit255. First fixture lacked SYS_CHROOT for SSHD and failed before authentication; that
  setup refusal is preserved, not counted as the auth counterexample. Corrected isolated fixture has
  only that additionally required capability, never host networking or full privilege.

Only full-disposable controller launch receives `--setenv=SSH_AUTH_SOCK=<plan socket>`.
`controller_child_argv` is used both by the launcher and the SO_PEERCRED/proc command verifier;
there is no positional `[7:]` dependency. Full context requires the fixed UID993 agent path, actual
socket ownership/type, matching runtime environment and the same socket inode/device recorded in
the bound launch intent. The signed catalog's rendered bytes/provenance include the new launcher.
Full source capsule hashes and the approval-module source pin are refreshed; frozen helpers/pins and
production callers are not switched. No global user-manager environment import or key-custody change.

Authorization failures now retain private per-target SSH stdout/stderr and bounded structured
diagnostics: role/action/target, source/plan/argv digests, measured interval and first reason.
Diagnostic-publication errors cannot replace the original SSH refusal. Startup captures its launch
return/stderr, actual process argv digest, PID/starttime/InvocationID and selected environment.
Failed startup reads its own unit/exit/control-group/journal. Missing identity/group/exit proof remains
UNKNOWN; VM shutdown is not controller cleanup proof. A failed command's absent readback produces
`COMMAND_READBACK_MISSING` with UNKNOWN while preserving its original dispatch failure. Historical
semantic verification remains enabled; there is no synthetic evidence or APPLIED shortcut.

Actual call map:
`native_executor_request → full_login.bind → catalog/source_bytes → StageExecutor.native_actions
→ DurableDispatch.invoke → full_login.prepare → controller_argv/controller_child_argv → serve
→ FullContext.controller_scope → authorize → read_disposable_targets → frozen SSH subprocess`.
Normal acceptance remains `fresh observe → verify_live → resolve → historical inspect →
accept_command_stage → collect_boundary`; reconstruction checks the same source/catalog and original
collect clock. JSON does not restore lost lifetime proof.

## Historical profile audit — no unsupported cache

Input is the prior actual full-timings.json and45,387 main-runner spans, not component microbenchmarks.
Child thread spans have no parent pointer into the submitting thread; attribution uses complete
containment in a unique collect_boundary interval, not a missing parent as proof of a new context.
All11 collect boundaries were checked: no identical target/program SSH repetitions inside one boundary
were established. Equal commands across boundaries are not interchangeable evidence.

| Actual repeated observation | Calls | Measured interval / reason retained |
| --- | ---: | --- |
| NL1 grant command readback |18|6.474568s aggregate per-command intervals across distinct boundaries/effects; not a removable same-boundary duplicate |
| NL2 grant command readback |17|6.146606s; parallel NL1 intervals overlap, so do not sum these rows |
| RU prepare command readback |14|4.692678s across distinct command intents/dependency checks |
| OWNER/RU forward command readback |9|4.257328s; process/route proof has its own intent and current observation |
| VERIFY_NEW_ROUTE recursive batch |1 outer +1 inner at stage acceptance|Outer reads the composite route; inner independently observes its four prerequisite commands, not a second outer observation |
| Gateway source proofs |4 sets /8 target reads|Before probes, after probes, independent command readback, independent stage readback; probes/publication separate the producer checks |
| Main authorization |26 /78 target reads|Stage/command/action boundaries are distinct; no same-context authenticated observation sharing was qualified |

One prepared VERIFY_NEW_ROUTE boundary was reread because wall age reached2s although monotonic age
was1.281454s. This is the existing freshness refusal, not permission to relax the wall guard or update
its timestamp. No cache, authorization relocation, parallel-path renaming or physical savings claim
is introduced. Readback-budget optimization remains open; reuse requires a demonstrated identical
binding and causal interval, not just equal target/source text.

Historical disjoint main-runner wall partition (controller overlaps its wait and is not added):

| Category | Prior full attempt, seconds | New full attempt |
| --- | ---: | --- |
| Commands |32.680810|NOT_RUN |
| Readbacks |57.900393|NOT_RUN |
| Admission/authorization |17.431543|NOT_RUN |
| Ledger I/O |2.595948|NOT_RUN |
| fsync |3.096750|NOT_RUN |
| Gaps/unattributed |7.041090|NOT_RUN |
| collect→exception |120.746534|NOT_RUN |
| collect→independent SWITCH |NOT_RUN|NOT_RUN |

Prior last accepted stage: QUALIFY_CONSUMERS at107.587913s. Prior login stage starts107.608725s;
actual login command starts116.607690s, leaving3.392310s of the original120s. Workload was idle.
These are historical full measurements, not timings of the new code. New OS exits/flush/shutdown
and full controller cleanup are NOT_RUN/UNKNOWN, never zero-cost measurements.

## Addressed checks and storage counterexample

110 targeted SOURCE/OFFLINE tests pass, including actual full catalog/context reconstruction with
retained fixture inputs, real DurableDispatch file effect→missing readback→UNKNOWN→three inspections
and blocked next effect, real UNIX peer command mismatch, malformed/foreign agent custody,
diagnostic-publication failure and incomplete cleanup proof. Three unrelated cases are excluded:
the two old technical-return-shape assertions (one still expects no login_cleanup field) and the
separate publication-image namespace test. The unchanged technical assertion failure was observed
and retained, not repaired or counted as PASS. No unchanged timer suite was repeated.

Four addressed real systemd/process/pidfd fixtures pass: positive full-protocol durable sequence,
lost ACK, descriptor loss, and late publication error. Positive uses one installer and five fresh
readers; repeated historical inspection and idempotent terminal acceptance start no installer/reader.
It reaches actual accept_command_stage, next collect_boundary and reconstructed DurableDispatch,
then closes controller/worker/descriptor. All admission replacements are explicitly SOURCE fixtures,
not real full inventory/admission/UID993 proof. Negative histories remain UNKNOWN/no-replay or retain
their already accepted history while refusing fresh continuation. Full physical acceptance is open.

At10:16:55UTC: `/mnt/data` free14,417,899,520B /18,516,133 inodes; `/` free8,026,193,920B /
8,557,586 inodes. The existing actual-build forecast needs8.5GB peak increment and retains2.8GB;
preservation headroom is950MB. The current disk passes >12GiB now, but projected post-build free is
11,617,899,520B, below12,884,901,888B; with headroom it is10,667,899,520B. At least2,217,002,369B
additional capacity is needed under that forecast. OWNER reserve was81,783s, well over7200s.

The executable private storage_counterexample.py validates these values and absence of known own
clean-base/overlays/rootfs scratch in both prior build roots. Protected failed physical images are
UNKNOWN, not reproducible scratch. Unbooted retirement guards cannot be used for a failed operation.
The separate existing retained-failure archive contract was also checked: authority/shutdown/custody,
reference audits, zstd integrity, decoded full hash/length, stable originals and durable restoration
receipts are required. No contract is broadened. A read-only compression-to-count/hash sink, without
creating archives, measured RU256,574,124B, NL1265,293,627B, NL2265,272,492B with its exact zstd3
parameters. Original hashes are unchanged. Even optimistically assuming all archival gates pass,
projected free after build and the accepted950MB preservation reserve is12,548,405,888B: a further
336,496,001B is still required. Thus archiving alone does not close the existing prebuild forecast
gate. No protected deletion, archival transformation, speculative failing build, fresh authority or VM launch occurs.
This is a prebuild planning refusal, **not an executed KVM failure or actual post-build storage test**.

4143 historical/own protected file hashes and archive metadata verify against the previous final
registry; pins43 and historical CAS65 are retained. Private root:
`/mnt/data/family-connect-work/controller-auth-budget-20261220T1005Z`.
It contains fixture logs/inspect snapshots, structured refusals, profile audit and executable storage
counterexample. No private state, credentials, raw journal or build output belongs in Git.

## Remaining gate and operational limits

Recover sufficient capacity without touching protected state, then prepare a new exact-source parent,
capsule/test authority and final images, verify UID993/PAM/agent/SSHD/import/preboot/full admission and
actual >12GiB. Only then use the still-authorized single fresh technical run; first refusal stops
modifications, no replay/second attempt/automatic rollback. Stop before OBSERVE_SCHEDULED_SERVICES.
Natural-run and full R2 are separate. Final autonomy requires renewal, directory, registration and
necessary control operations to continue server-side with the laptop powered off.

Deployment/rollback: no production deployment occurred, no release version/catalog changed, and no
production rollback is requested. Preserve old capsules for old histories; do not reconstruct an old
UNKNOWN operation with the new source. Source checkpoint publication is not full task acceptance.
# Continuation from492db940 — technical completion contract

The formerly excluded exact technical-result assertion now expects `login_cleanup=None` without
full binding, or the confirmed cleanup result with full binding. The executor refuses absent,
UNKNOWN, failed or non-integer/false OS exits and propagates late cleanup failures. The full close
reader validates authenticated CLOSED, worker exit, two distinct owned descriptor closures and
absence of descriptor loss/errors before checking successful systemd process exit and persisting
the close receipt. It still stops before OBSERVE_SCHEDULED_SERVICES; no natural-run acceptance.

SOURCE: four addressed technical-dispatch cases and eight cleanup cases pass. The real isolated
systemd/pidfd/durable positive fixture exits0 with the changed close reader. This does not substitute
for full UID993 admission. Private evidence is outside Git in controller-budget-followup-20261220T1054Z.
Retained-failure archival is now explicitly authorized; storage work and cost measurements remain
in progress, and the newly authorized KVM diagnostic is unused. Historical UNKNOWN is unchanged.

## Lossless storage and necessary-read costs

The previous full failure's three raw images now have verified zstd representations. Before each
unlink: full independent decode SHA256/length, stable original, fsync, restoration manifest, actual
sparse restore with metadata/Filesystem UUID checks, and no process/mount/backing consumers.
Original receipts and authority remain; UNKNOWN is not retired. Reclaimed allocated bytes1,884,938,240.
Four old completed Linux packaging runs' staging payload copies match every file/mode/symlink of
their preserved hash-verified DEBs. Only these redundant copies are removed after reference checks;
all published/internal artifacts, manifests and evidence stay. Fresh free space17.23GB satisfies the
8.5GB peak,2.8GB retained and950MB reserve forecast, not yet the post-build launch gate.

SOURCE real isolated SSH/read-only workload:8 alternating batches of8 fresh nonce-bound reads,
same three filesystem facts. Minimal batch seconds1.0674/0.9812/1.0132/0.9925; detailed
1.0276/1.0412/1.0479/0.9988. Medians1.0029/1.0344s overlap; these are not full ledger costs.

| Disjoint read segment | Minimal median ms | Detailed median ms |
|---|---:|---:|
| Subprocess creation |0.437|0.551|
| Connection/auth, observed SSH diagnostic delivery |80.544|81.437|
| Remote startup to facts |36.106|37.163|
| Filesystem gathering/hash verification |2.668|2.668|
| Serialization |0.024|0.025|
| Delivery and SSH exit |5.252|5.293|

Authentication's exact remote boundary is not independently timestamped: the split uses delivery of
the SSH authenticated diagnostic. Segment totals are disjoint; medians are not summed as a total.
No cache or profiler optimization is implemented without a proven gain. An isolated ControlPersist
experiment exceeds its10s pipe boundary and fails before a comparative result: reuse remains
unqualified, with no global control socket or production change. Full-path savings remain UNKNOWN.
Fresh isolated credentials/parent and the unchanged exact preparer pass; full admission is separate.
