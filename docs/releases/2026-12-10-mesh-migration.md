# RU → NL1 migration continuation — 10 December 2026

## Physical attempt aw (11December)

Exactly one ordinary full-scenario invocation,16:00:46.521547–16:01:47.719661UTC
(61.198114s), clean VPN dad9 at4aa0526e1295906b504141445f26c9862f3008e1 matching
remote. Independent Even/main4055470d is unchanged. The invocation exits1 during
NL1 setup, before the runner allocates its operation ID. **Operation NOT_ALLOCATED;
this is one consumed attempt, not a completed full physical rehearsal.** No relaunch.
Private evidence: `/mnt/data/family-connect-work/physical-successor-20261210/closure-kernel-aw-20261211-1557/`;
read-only forensics/metrics/restoration/technical report in sibling
`storage-run-20261211-1557/`. Previous dcfc4841a95bcd41 and its UNKNOWN are untouched.

| Stage | Result |
| --- | --- |
| All3 initial physical boots / RU and NL2 setup | PASS |
| NL1 setup / native engine readiness | FAIL: NATIVE_ENGINES_NOT_READY |
| Closure36 / six proofs / independent reads / capture / delivery | NOT_RUN |
| Admission / live-fences / permit / successor activation | NOT_RUN |
| First paid/chat/directory NL1/NL2 / scheduled renewal without OWNER | NOT_RUN |
| COMMITTED/CLEANED / renewed CRL and both floors / existing-identity HTTPS | NOT_RUN |
| Lost-response no-reexecution / all3 reboots / old-writer and live-lease fencing | NOT_RUN |
| Flush ACK RU/NL1/NL2 / stopped guests / no test leftovers | PASS |

canonical_transfer=NOT_RUN; result=FAIL; guests_stopped=true. Neither required full
PASS string is achieved. No new FIRST_EFFECT_UNKNOWN_NO_REPLAY exists; prior evidence
and interpretation remain unchanged. No identity-preservation or paid-continuity claim.

**Proven failure.** Host RPC records RU setup response16:01:27.680444, NL2 response
16:01:30.983998, then NL1 setup request16:01:30.984033 without a successful response.
First NL1 flush16:01:47.320807 follows16.336774s later. Exact guest refusal:
`{'error': 'AssertionError:NATIVE_ENGINES_NOT_READY', 'ok': False}`.
Path: inside/setup comprehension → closure_agent.setup → native_setup → native_state.
The unchanged15s readiness loop requires both AWG allowed-ips and Xray inbounduser
probes to return0, but does not retain per-probe returncodes/stdout/stderr. Which
engine/probe failed and its inner cause are UNKNOWN; memory/race/configuration/new
runner causality is not established. Provisional NL2 attribution was corrected from
authoritative RPC events: this is NL1 setup failure, not scheduled coordinator failure.

**New runner / journal boundary.** All1040 result.sources match checkout bytes; ten
inputs/two existing Docker image IDs and24 maintenance source hashes match prior
pins. Read-only guest extraction verifies runner SHA256
`d62cd1c458cd5aee82a3b7f8f6243873b08cf88efba864a05c2e955cd11edba2`
and all24 maintenance files in all3guest snapshots. COORDINATOR_FAILURE is present
in snapshot source, but coordinator action was NOT_EXECUTED; normal-runtime staging
was not reached. Presence of new bytes is not execution proof. Debugfs extraction
uses read-only image mounts/no journal replay, with all3image hashes unchanged.
RU/NL2 persistent journals contain693/663 records; NL1 persistent journal has0,
with714-line serial boot log retained. Failure precedes setup's journalctl --flush;
final flush ACK is os.sync, not persistent journal export. Volatile NL1 journal is
not recoverable through this stopped-image procedure. No coordinator-unit,
COORDINATOR_FAILURE or UNKNOWN_OR_REFUSED event is found; absence is NOT PASS.

Scheduled operation_id/transfer_operation/effect_id/cycle InvocationID and diagnostic
timestamp/stage/role/action/reason/exception_type/exit_code/elapsed_ms are unavailable:
no scheduled cycle was reached. Signer/cycle records, scheduled RPC ledger,
first-effect, transaction.json and first_cause were not reached. The code/call order,
not missing journal entries alone, establishes the pre-coordinator boundary. No
signer rejection or NL→NL1/RU-local-signer inference is applicable to this failure.

**Resources/storage.** Actual RU/NL1/NL2=512/1024/512MiB; Docker2912MiB/3CPUs/
160PIDs/network none, guest1CPU. Host6.5GiB gate with19969409024B available,
12CPUs/load2.2578125/KVM API12/mounted LinuxData PASS; visible finite ancestor
cgroup headroom UNKNOWN, unchanged gate interpretation. LinuxData7.809→12.605GiB
before launch (>12 strict),8.374GiB after evidence retention. Twenty old stopped
template archives (5149993505B) relocated with verified SHA256/metadata/compatibility
paths/restoration manifest; operation evidence, UNKNOWN, current inputs and
ar/as/at/au/av untouched. No prune or unique-data loss. A supplementary receipt read
initially refused the root-owned relocation manifest; its ownership was corrected.
The single ordinary launcher independently enforced all unchanged gates.

Minimum observed MemAvailable RU/NL1/NL2=266.453/698.406/336.379MiB (21/14/17
bounded nominal2s samples), host17473.813MiB/32samples. Guest swap0; fixture-agent
PIDs230/231/231, NRestarts0. No guest OOM marker observed; formal guest_global_oom
UNKNOWN, not continuous absence proof. Container29samples: peak=max3053453312B,
memory.events.max0→1966, oom/oom_kill/oom_group_kill0→0. Reclaim pressure is observed,
not established as this failure's cause. This short run cannot qualify full-migration
resource sufficiency. Intent/live-fences margin and first successor issuance gaps
are N/A: prior11.655s and RU/NL1/NL2 gaps10/12/13s were not reproduced or improved.

All three actual QEMU PIDs are gone; only the same three baseline containers remain,
no test launcher/observer/forensic process remains. No source/pinned-binary/TTL120/
Budget/timeout/security/verifier change, production access, OWNER/SSH-agent change,
manual renewal/replay, second rehearsal or manual CI. No product/build/installed/
public/invitation/catalog version change, rollout or operational rollback needed.
Documentation rollback is an ordinary revert; archive restoration uses the retained
manifest/instructions. Documentation-only validation: content/relative links and
git diff --check; no unrelated suite or CI rerun.

One proposed next step, separately selected: safe bounded per-probe native_state
diagnostics with early persistent journal capture, retaining deadlines/no-replay.
No implementation or further rehearsal starts automatically.

## Scheduled coordinator diagnostics (11December)

Source-only correction selected after the completed av forensic investigation.
VPN branch/worktree starts at ad7068563a153654f3a8b6ba7cdbbb9a85c11672,
matching remote; independent Even/main4055470d is untouched. Historical executable
00ee2ed5 and av evidence are not changed or re-analyzed; exit1 cause is INCONCLUSIVE.

Only runner.py changes in the production path. A bounded StringIO captures at most
MAX_RPC+1 characters, retaining the existing oversized-success refusal. Nonzero
SystemExit emits one bounded JSON stderr event, then uses bare raise to preserve
the original exception/code, including1/75. Diagnostic failures are swallowed only
inside emission; no business call, receipt, retry or cycle file is added.
The event fields are event/utc/operation_id/effect_id/stage/role/action/reason/
exception_type/exit_code/elapsed_ms. Reasons, stages, roles/actions and exception
classes are allowlisted; identifiers are validated; unknown values become UNKNOWN.
No raw traceback, lines, locals, configuration, SQL, paths, payloads or exception text
are emitted. Suppressed SystemExit context remains inspectable; known code objects
can identify traceback stages without serializing frames. Scoped wrappers record
the first actual failing config/construct/controller/read/admission/decision/save
call; socket connect/send/receive/rejection and gateway calls retain role/action.
Successful previous calls never label a later unknown failure. Read counters identify
repeated-read failures when no more precise nested failure is available. Internal
signer causes still unavailable over the existing generic refusal remain UNKNOWN;
the client can identify signer-rejection, not invent the signer's root cause.

The same real runner/runtime_controller regression fails at baseline with empty
stderr and passes with the fix. Focused41 PASS covers safe Rejected/private errors,
SystemExit context and exit codes, signer/gateway failures, malformed/empty/oversized
output, stderr failure, no secret leakage, NOOP/COMMITTED and no repeated effects.
Combined root diagnostics/normal-target/runtime-history:180 PASS,3 missing-input
SKIP in83.75s; standard59 PASS,124 root/input SKIP. Both control and identity
lockfiles match the reused test environment. Root tests use the prepared image,
network none, root-owned non-writable source copies, private interpreter config
and synthetic fc-load. Three skips require accepted archive/installed runtime/
native barrier inputs; they do not represent physical acceptance. Earlier harness
attempts refused unsafe source ownership/modes or exhausted the disposable tmpfs
reserve; corrected test-only setup passes without changing a security gate.
git diff --check and staged source/test/document privacy review PASS. Disposable
test source/state is removed after qualification; compact baseline/final logs remain.
Private logs: `/mnt/data/family-connect-work/coordinator-diagnostics-20261211-1514/`.
All24 maintenance files/source hashes, timeouts/TTL/resource profiles, input pins,
Budget/locks/admission/history/first-effect and no-replay semantics are unchanged.
No product version, installation, public distribution/catalog or invitation version
changes. No VM, production/OWNER access, actual renewal/replay, build or manual CI.
Source rollback is an ordinary revert; nothing was deployed to roll back. New physical
qualification and the independent first-effect/paid-continuity work remain unstarted.

## Physical rehearsal av (11December)

Exactly one full isolated normal-runtime run of00ee2ed5c568e55c282a10c43c40249e34c1a083,
14:38:11.766–14:44:39.905UTC (388.140s), operation
isolated-physical-closure-dcfc4841a95bcd41. Initial tree clean; ten input SHA256
pins, source manifest (including publisher), actual QEMU512/1024/512MiB and Docker
2912MiB agree. Host gate6.5GiB,12CPUs/load2.0083/KVM/mounted LinuxData PASS.
Free space8.944→12.360GiB before launch after verified13archive relocation;
7.815GiB after evidence retention. Compatibility links/metadata/SHA256 restoration
receipts retained; UNKNOWN/current inputs/latest failures untouched. No prune.

| Acceptance | Result |
| --- | --- |
| Closure36 / six proofs / independent RU reads | PASS |
| Capture / TARGET_VERIFIED_INACTIVE / live-fences / permit | PASS |
| Successor activation / first paid / chat sequence2 | PASS |
| First directory NL1 / NL2 | PASS / PASS |
| Admission terminal | UNKNOWN: FIRST_EFFECT_UNKNOWN_NO_REPLAY, activation dispatched |
| Paid identity / one record per node | PASS; continuity not proven |
| Actual scheduled renewal | FAIL: coordinator exit1, intent without terminal result |
| API existing-identity acceptance / COMMITTED-CLEANED / renewed CRL-floors | NOT_RUN |
| Lost-response / all3reboots / postboot old-writer and live-lease fencing | NOT_RUN |
| Flush ACK RU/NL1/NL2 / guests stopped / no test leftovers | PASS |

First failure: NL1 scheduled-1797000219-8ac82a6f40affa7f, coordinator systemd
start14:43:39.165699→exit14:43:39.902955UTC, status1/FAILURE (0.737256s).
Underlying exception UNKNOWN; cycle Budget600s, guest-time estimated599.823s
remaining. Outer CHECK_NATURAL_SCHEDULED_RENEWAL_NOT_OBSERVED arrives after120.144s
(120s observation,135s RPC cap); the additional59.53s is observation wait, not
an admission timeout. Admission RPC completed51.207s. No publisher diagnostics
were emitted because all publication commands completed; no synthetic diagnostic
or settled receipt is invented for the uncertain coordinator cycle.

Observed minimum MemAvailable RU/NL1/NL2=185.238/208.789/231.102MiB,183/174/180
bounded nominal2s samples. Swap0; fixture-agent PIDs231/231/230, NRestarts0.
No guest OOM marker observed (absence remains UNKNOWN, not continuous proof).
Container192samples: peak3053457408B/max3053453312B, memory.events.max2299,
oom=oom_kill=oom_group_kill=0. Container pressure is visible, distinct from guest
OOM;1024MiB is still an experimental profile, not full-migration qualification.

Host retire/settle/attest/proofs/reader=4.076/3.594/12.527/10.811/11.973s,
4.453s total faster than1315run. Capture61.374s/delivery92.073s after RU decision.
Lease left: admission RPC start27.923s (host estimate), intent23.144s and
live-fences11.655s (NL1 timestamps compared with RU expiry; clock offset unbounded).
Intent/fence margins improve7.648/8.623s. First successor paid issuance follows
original expiry by RU10/NL112/NL213s, versus21/23/25s previously. These are not
continuous service measurements: uninterrupted paid access is NOT_PROVEN despite
preserved identity/record.30s is an engineering target, not an added gate.

canonical_transfer=NOT_RUN; result=FAIL; guests_stopped=true. No second run,
source fix, timeout/security change, production access, deployment or CI.
Private report: /mnt/data/family-connect-work/physical-successor-20261210/
storage-run-20261211-1432/technical-report.md; raw sibling closure-kernel-av-20261211-1432/.
Read-only stopped-guest extraction preserves matching before/after image SHA256.
Rollback: test infrastructure already stopped; archives restore via retained
RESTORATION.md/manifests. No installed/public/version changes. Proposed next only:
separately authorize read-only coordinator exit1 diagnosis; never replay this cycle.

## Publisher attempt diagnostics (11December)

Bounded source-only iteration from2e2995897b6fe11acbb95126187bce790973ed67.
Baseline recorder reproduced locally with synthetic requests/no network:
TimeoutExpired followed by FileExistsError, only one mocked SSH dispatch and
command0 request/intent. This is the established collision, not proof of the
historical directory exception. The earlier guest-global OOM remains established
separately; experimental fixture memory configuration is unchanged.

Only publisher.py production-path source changes. An independent per-cycle
attempt counter reserves indices before the first write or dispatch. A failed
command0 does not collide with command1; there is no retry or extra SSH call.
O_EXCL, request/intent-before-dispatch, original SHA256/operation bindings,
PIPE/TemporaryFile handling,20s configured SSH cap and original60s publication
Budget remain. The150s admission timeout is untouched. Completed receipts retain
the exact existing format and original index; no synthetic receipts fill gaps.
Before native-result persistence, attempts must equal completed receipts. A
partial attempt therefore cannot become a successful cycle even after later
success or SKIPPED_MAINTENANCE. A real no-command maintenance skip remains valid.
publication_history(), runner and UNKNOWN/no-replay semantics are unchanged.

Each failure gets a bounded non-authoritative diagnostic containing only schema,
sequence, UTC, stage, allowlisted exception category, monotonic elapsed, effective
timeout/remaining Budget when known, actual returncode when received and completion
state. Stages distinguish persistence, invocation, timeout/nonzero failure, response
read, result persistence and budget exhaustion. Diagnostic write failure cannot
replace the original exception. No raw exception, traceback, argv, payload, stderr,
SSH target or secret enters the new records; existing private command receipts
remain intact. Diagnostics never prove absence of effects or authorize replay.

Directory SystemExit75 still refuses TARGET_DIRECTORY_PUBLICATION_FAILED; available
NL1/NL2 results/causes are separately filtered through fixed role/result/reason
allowlists. Empty, malformed, unexpected or unrecognized output is UNKNOWN, never
arbitrary JSON. Both success and maintenance-skip paths remain covered. Nothing is
installed on servers, no pinned archive/evidence is changed, and no VM, historical
operation, production access, build or manual CI is started. Version/catalog state
is unchanged; source rollback is an ordinary revert. New physical qualification
requires separate authorization; this session stops after the source checkpoint.
Private baseline and test logs: `/mnt/data/family-connect-work/publisher-diagnostics-20261211-1406/`.
Final root publisher/normal-target:116 PASS,0 FAIL,3 SKIP in14.39s; runtime-history:
57 PASS in the preceding full-profile run, with its source/tests unchanged. The3
integration skips require accepted API/archive/installed barrier inputs, not supplied
for this source-only iteration. Standard selection:30 PASS/146 root/input skips.
Root tests use the prepared image without network, read-only sources/lockfile packages,
disposable root-owned interpreter configuration/scratch and synthetic fc-load identity.
Earlier environment refusals and a new test's leaked process umask are retained in
logs; fixture cleanup now restores umask, without weakening any production checks.
Baseline recorder FAIL and fixed fault-injection PASS include both stdout forms,
failure-before-dispatch, persistence/read errors, failed diagnostic writes, remaining
Budget, no extra dispatch, incomplete-cycle refusal, maintenance skip, SHA256 tamper,
two gateway causes, malformed output and synthetic-secret exclusion. diff-check PASS.


## Experimental fixture memory profile (11December)

Source-only iteration from89be25265e43de1e5c68941355930a34586850c5;
previous executable def5bf854dd748b1c3daa5462a218d902808b4db. Retained diagnosis
`/mnt/data/family-connect-work/directory-diagnosis-20261211-1336/REPORT.md`
confirms NL1 global_oom and fixture-agent PID230 kill at13:23:15.680780UTC,
then systemd oom-kill/restart. This explains the missing outer admission response;
the first directory exit75 exception remains unknown. No publisher MemoryMax breach
is established, and neither publisher nor recorder is changed here.

Full normal-runtime closure selects a single validated profile before guest creation:
RU512/NL1 1024/NL2 512MiB, Docker2912MiB (previous512/512/512,2400MiB).
Container overhead remains864MiB. Preflight, persisted profile, Docker argv, QEMU -m,
inside-container limit verification and final report agree. Guest default remains512.
Ordinary successor, capture-only and standalone host RPC retain their resource values.
1024MiB is experimental, not physically qualified. Host MemAvailable minimum increases
6→6.5GiB; effective finite ancestor cgroup-v2 memory.max-current must cover the same
headroom. Unavailable cgroup metrics are UNKNOWN. KVM, mounted LinuxData, >12GiB disk,
>=6 affinity CPUs/load<=half,3 container CPUs/1 per VM,160 PIDs, swap and all existing
timeouts remain unchanged; no production MemoryMax/OOMScoreAdjust/paid-watch changes.

Normal closure only installs an independent guest sampler: nominal2s, maximum400
samples per boot, MemTotal/MemAvailable/swap, boot ID and systemd fixture-agent
MainPID/InvocationID/NRestarts/result. Existing serial boot logs retain kernel OOM
even without a live fixture-agent. Host observations use no main RPC: cgroup current,
peak,max,events with cumulative oom/oom_kill counters and nominal2s/400 sample bound.
Stage snapshots precede admission/activation, scheduled renewal, reboot and final
failure/completion. Admission/publication intervals have independently timestamped
samples. Final structured guest samples read at most4MiB tail per boot log, retain
up to800 samples/32 OOM lines and explicitly mark truncation, minimum *observed*
available memory and coverage gaps. Guest global_oom and container counters are
separate evidence, not interchangeable causes; absence never proves no OOM.
Flush PASS requires the exact flushed=true response; timeout, poisoned stream, dead
QEMU or mismatched response remains UNKNOWN independently of guests_stopped.

Validation without VM: kernel_resources/closure_schedule67 PASS; prepared isolated
network-disabled root container, existing control/identity venv, four-file profile
115 PASS/2 skips (accepted maintenance/normal archives not supplied). Initial UID,
noexec scratch and root-ancestry environment failures are preserved, not hidden;
the final root-owned executable private scratch resolves them without source changes.
Private logs: `/mnt/data/family-connect-work/kernel-memory-profile-20261211-1346/`.
No builds, manual CI, cleanup, original evidence/image writes, production or physical
replay. Installed/public versions are unchanged; rollout is source only, rollback an
ordinary revert. Physical memory margin, admission/full publications, scheduled
renewal and reboot acceptance remain unverified. A new physical run needs separate
authorization; this iteration stops after ordinary checkpoint push.

## Isolated corrected candidate rehearsal (11December13:24UTC)

Exactly one full normal-runtime physical run on clean
`def5bf854dd748b1c3daa5462a218d902808b4db`, agreed feature branch; operation
`isolated-physical-closure-9e538f300c2ba347`. Launcher13:18:14.480–13:24:30.345UTC,
375.865s. Session starts13:15:06UTC. KVM/CPU/RAM gates and all10 input SHA256/two
existing image pins pass; native member hashes remain mandatory. Free LinuxData
8.55→13.49GiB before launch,8.95GiB after evidence extraction. Only stopped historical
kernel-c/i/j/m/n archives move to the authorized retained volume, with verified
SHA256/uid/gid/mode/mtime/xattrs and compatibility paths; no unique data discarded.
Original UNKNOWN, recent diagnostics, required inputs and pinned binaries untouched.

| Gate | Result |
| --- | --- |
| Closure preflight/all36 steps; six proofs; independent RU reads | PASS (17RU/12NL1/7NL2 step receipts) |
| Capture; delivery/TARGET_VERIFIED_INACTIVE | PASS |
| Admission fresh live-fences/permit | PASS, all six proofs independently retained |
| Successor activation; first paid/chat publications | PASS; chat sequence2 |
| First directory publication | FAIL: child exits75, TARGET_DIRECTORY_PUBLICATION_FAILED |
| Final admission response | FAIL:150.081s timeout; no admission-terminal.json |
| Normal API acceptance | NOT_RUN; API_START_AND_TLS_LISTEN alone PASS |
| Actual scheduled renewal without OWNER; COMMITTED/CLEANED | NOT_RUN |
| Both gateways CRL/floors; existing API identity HTTP | NOT_RUN |
| Paid identity/one record; captured/target device row preservation | PASS: cache1/peers1 per host, same bindings; device row unchanged |
| Lost response/no repeated effects; RU/NL1/NL2 reboot | NOT_RUN |
| Old writer after reboot; unexpired paid boot fencing | NOT_RUN |
| VM termination/no residual test processes or containers | PASS; guests_stopped=true |
| All guests' normal flush responses | FAIL: RU/NL2 confirmed, NL1 timed-out channel unconfirmed |

First retained inner failure is NL1 directory publication: command0 to isolated
NL1 `restricted-sync` has intent/request but no response/result receipt. Child stderr
retains `scheduled_evaluate.py` SystemExit75 → TARGET_DIRECTORY_PUBLICATION_FAILED.
NL1 journal13:23:15.844998UTC records UNKNOWN_OR_REFUSED /
TARGET_PUBLICATION_UNKNOWN_NO_REPLAY, automatic_retry=false. Host admission timeout
arrives13:24:29.964UTC. Root cause of exit75/missing response is not established.
No replay/fix/second run; live-fences, permit, activation and paid/chat acceptance
remain separately retained, not erased by the missing final admission response.
An API BrokenPipeError is also retained; causal relevance is not proven.

New stage_timings, host monotonic seconds versus previous: retire4.992/10.688;
settle4.305/3.967; attest13.689/19.971; proofs11.653/10.779; reader12.795/11.707.
Five-stage saving9.678s. Host-wall estimates since original RU decision: capture
66.715s versus75.167 (8.452s faster); delivery98.884 versus106.978 (8.094s faster).
Admission RPC begins98.884s with estimated21.116s left. NL1 guest admission-intent
inode mtime1796995325.504 is104.504s after RU decision (historical113.184; indicative
8.680s earlier), estimated15.496s lease left. NL1 live-fences observed_at
1796995337.968165 gives estimated3.032s left. Guest evidence and host-wall estimates
are distinct; no measured RU↔NL1 clock-offset bound is claimed.30s is an engineering
target, not another gate. Original RU lease1796995221→1796995341; successor RU
1796995362→1796995482, NL1 1796995364→1796995484, NL2 1796995366→1796995486.
One identity/record survives; first new issuance follows original expiry21/23/25s,
so this is not uninterrupted paid availability or reboot acceptance.

`canonical_transfer=NOT_RUN`, `result=FAIL`, `guests_stopped=true`; expected complete
acceptance strings are not achieved. Private evidence:
`/mnt/data/family-connect-work/physical-successor-20261210/storage-run-20261211-1315/`
(technical-report.md, relocation.json, RESTORATION.md, timeline, final-state and
read-only guest-forensics) and sibling `closure-kernel-au-20261211-1315/`.
Image SHA256 before/after extraction match; all copied source hashes match candidate;
pre-existing container IDs unchanged. No production access, source/binary changes,
build/unit/manual CI, OWNER forwarding/agent/timer changes, versions, deployment,
public artifacts/catalogs or automatic next iteration. Rollback: archive restoration
per retained manifest; test infrastructure already stopped. Documentation-only
checkpoint, not release/acceptance. Next proposal only, requiring separate selection:
diagnose retained directory exit75/missing response read-only, without replay.

## Isolated paid identity continuity (11December)

Bounded source/test correction from c770ae8b, using the existing read-only experiment
`/mnt/data/family-connect-work/identity-continuity-20261211-1220/ANALYSIS.md`; no general
rediagnosis or physical run. Normal-runtime seed retains its one genuine device and API
identity. A coherent synthetic Android108 baseline/support identity/APK pin permits the
ordinary pinned apply_event(payment) enrollment. No subscription SQL, second user, real
payment, policy exception or production data is introduced. Older fixture modes retain
their existing bindings and subscription setup.

Only device/WG-public/TCP identifiers are sent from RU to NL1/NL2 before proof plans.
Expected AWG/Xray maps are built from these independent canonical inputs, never readback.
After witness/fence and immediately before release, RU uses the unchanged pinned
paid-reconcile snapshot on the same access.db through its ordinary read-only connection.
No fenced writer is reopened. Snapshot preserves cohort/revision/paid_until/grace_until
and the ordinary120s lease. Existing scheduler/reader function ASTs match c770ae8b exactly;
host-wall timing is now labelled SOURCE_DECISION rather than incorrectly naming NL1.

The regression verifies all input pins, executes normal-api enrollment, paid-reconcile
snapshot and each role's actual paid-transport/native register/reconcile in separate
processes, with only clocks, engine IO and filesystem wiring isolated. Original FAIL:
paid cache1→2, peer DB1→1, old permission unchanged and removed after its deadline;
identity-only alignment still raises TERMINAL_DECISION. Fixed PASS on all three roles:
one registry device, cache1→1 and peer DB1→1; first successor publication is applied,
updates the original record, increases valid_until and retains AWG/TCP access at old
deadline+1. Device rows/API identity and keys remain unchanged. Foreign binding,
incompatible subscription and stale/revoked decisions are refused; absent renewal,
ordinary expiry stays fail-closed. Actual payload wrapper also invokes the real pinned
snapshot at current wall time and leaves the registry bytes unchanged.

Independent deterministic boot control holds wall and monotonic clocks fixed while
changing boot_id: the same unexpired lease permits on its original boot and denies on
the new boot. Physical inspect retains all prior gates, adds exact identity/live TCP
checks, and requires positive preboot lease evidence. It compares immutable lease fields,
not the watch's mutable application observation. An expired postboot lease raises
REBOOT_LEASE_EXPIRED_INCONCLUSIVE, never physical boot-fencing PASS.

Focused validation: **391 PASS,0 FAIL/skip in53.64s**, covering paid identity, device identity,
paid_beta, Android baseline, transport enforcement/lifecycle, closure scheduling/reader,
closure host/RPC, RPC diagnostics and host RPC. After adding on-disk client-key preservation
and the final post-query lease check: **37 PASS,0 FAIL/skip in1.67s**, identity/scheduling/
reader profile. git diff --check PASS. Pinned checks require FC_PAID_CONTINUITY_INPUTS
pointing to the retained experiment and FC_NORMAL_API_ARCHIVE to the checked normal API
archive; without explicit local inputs that single integration test is skipped, never
downloaded or replaced by current source. This run supplied both and had no skips.
Logs, including initial test-environment setup refusals (permissions, scratch ancestry,
missing provisioning/machine-id and temporary interpreter wiring), are retained under
`/mnt/data/family-connect-work/paid-identity-fix-20261211-1344/`.
Tests use the existing control/identity lockfile venv and prepared network-disabled
container, root-owned private scratch and synthetic container machine-id; no image build.
Original evidence and pinned archives/hashes are unchanged/read-only. Disposable test
state is removed with containers; only bounded logs remain. No production service,
OWNER forwarding, UNKNOWN/no-replay rule, installed/public/invitation version, installer
or signed catalog changes. Rollout: source checkpoint only; rollback: revert this fixture
commit, no operational rollback. Physical admission headroom, real capture/delivery,
scheduled publication and reboot acceptance remain NOT_RUN; local engine IO is simulated.
No production-code blocker is identified; stop after the requested source report.

## Isolated fixture host scheduling (11December)

Source-only iteration from02f037c0, following the retained LEASE_EXPIRY:CONFIRMED analysis.
The previous run's host trace records retire10.688s, settle3.967s, attest19.971s,
proof delivery10.779s and independent RU reads11.707s. Capture finished75.167s after
decision issuance, delivery106.978s and admission intent113.184s; expiry at120s explains
the later fail-closed readback. These are historical measurements, not new performance data.

`closure_agent.execute` retains its mandatory closure preflight. Only retire(receiver/SSH,
NL1 mailbox, RU HTTP) and ordinary attest are parallelized, grouped by the existing ROLES
physical participant with at most three workers. Released held workloads complete before
retire; those actions use only each host's local components. All retire actions complete
before settle. Settle remains serial on RU: static close, sender settle, cohort settle.
HTTP retire therefore precedes static close and HTTP attest follows it. Host-local proofs
do not read downstream proofs; cohort attest does and runs alone after RU/NL1/NL2/chat
and HTTP attest finish. Unknown group shapes or unproven cohort ordering remain serial.
Witness, fence, release ordering, capture/delivery and all admission checks stay unchanged.

Each host retains the original action order and its outbound journal/dispatch lock; logical
RU/http/cohort and NL1/chat never create separate concurrent workers. Original remote-N
prefixes, step objects/SHA256, signed request/result bindings and answers ordering are kept.
One shared Budget uses the original expires_at. First observed failure stops further worker
admissions; already admitted calls drain before propagation, preserving their journals and
UNKNOWN. No retry or reexecution is added. reader_proofs' f9a0ce0a direct-then-cohort ordering
is untouched. Timing is outside signed answers, so the exact lost-response result comparison
is unchanged. Failed requests retain duration and completed=false in result.stage_timings;
durations use host monotonic time and lease margins are explicitly HOST_WALL_ESTIMATE_OF_NL1_DECISION,
not claims about another guest's monotonic clock or actual engine state at failure.

Deterministic tests cover three-host overlap, physical serialization/local order, cohort and
HTTP/static barriers, conservative fallback, first versus later failures, draining effects,
UNKNOWN/no automatic replay, signed recovery, stable hashes/indexes/answers and one deadline.
Final six-file focused profile: **263 PASS,0 FAIL/skip in51.79s** (closure_schedule,
reader_order, closure_host, closure_rpc, rpc_diagnostics, host_rpc); includes all five mandatory
preflight refusal cases. Existing prepared Docker image, network disabled, read-only inputs,
root-owned disposable tmpfs and exact control/identity lockfile venv; no image build. Local
schedule/reader profile:26 PASS. AST comparison confirms reader_proofs, phase_for, step_order
and payload are unchanged from f9a0ce0a. git diff --check PASS. Private logs and initial test
setup failures: `/mnt/data/family-connect-work/closure-schedule-20261211-1158/`.
Installed/public versions remain unchanged; no deployment or production rollback is needed.
Actual physical savings and the30-second admission-headroom target remain unmeasured; only
RPC overlap is established by unit tests. No production source, TTL, expected hash, witness,
verifier, fencing, authorization, paid-watch, resource gate or timeout changes; no VM,
manual CI/build/deployment, forwarding changes or historical evidence cleanup.

Separate next risk, NOT fixed: normal_acceptance.scheduled can wait another120s after
admission, while closure_agent.inspect still expects an active peer before reboot. The
legacy paid fixture's fixed device differs from capture_inputs.seed's identity. Faster
admission alone does not establish that the remaining positive scenario can pass safely.
Next step only when separately authorized: a new physical run measuring the actual margin.

## NL2 second-exit diagnosis (11December0956UTC)

Read-only iteration from46e8f04c; no code, binary, unit, credentials, grant, timer,
verifier, OWNER forwarding or production state is modified. No renewal/restart/build/CI/VM.
Live /proc executable and installed gateway both hash to
70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6.
The retained mesh-unified-20261104/common-source manifest hashes to
c0007c082072e2968598f62ff88f4b395d7c0a7ccc9fb1d5fdaed261255f8545;
all297 entries and exact source membership verify. Both retained gateway-build1/2 match
the live binary; the November4 release records their source/build provenance. No rebuild
is performed. All four requested existing source files differ from HEAD; gatewayruntime/
runtime.go does not exist in this capsule. Its runtime is inline in runObserved instead.

Effective NL2 arguments: duration4h, seed-rotate-after3h. The installed source uses duration
for both parent timeout and seed TTL, and a single generation1→2 rotation, not continuous
rotation. RuntimeMaxSec=infinity, Restart=always, RestartSec=30s. For the failed invocation,
parent lifetime ends approximately11:31:53UTC and first rotation approximately10:31:55UTC;
neither explains09:34:13. The earlier pause-0737 snapshot records NL2 directory issued
07:31:55.462604560, expires11:31:53.657567028UTC, SHA256
8f8bdaa4d2458c9d33362a997aa0c66f61560813b4fd8ecc0fcbceae36e6af5c.
Its recorded lifetime covers the crash; this is pre-crash metadata, not a byte read at
crash time or a new signature verification. The post-restart directory is not substituted.

Exact failed invocation09:33–09:35 journal has only09:34:13.251178 generic stop. Kernel
journal in that window has no entries; exit1 is not a direct signal/OOM-kill termination.
No network/seed first cause is recorded. Current memory.events counters are zero, but
belong to the replacement cgroup and cannot exclude historical pressure. Dependency
journal query hits its12s bound; current required targets/slice are active; optional
tmp.mount is inactive with success. NL1 stays on its07:31 PID with NRestarts0; its capped
300-entry window is not exhaustive negative evidence. At09:56:18 NL2 PID2931092 and
InvocationID9368f9fd01ee44b9b5af28f283ed71fc remain active, NRestarts2, no further exit.

Installed select returns errors from seedDone or httpDone; normal parent expiry returns
nil. Initial listener/startup failure cannot explain two hours of established service.
ServeCarrier merges Receive and admission Send failures as seed_closed; entropy failure
and HTTP Serve errors also remain possible. Seed creation/connect errors are possible
after the existing narrowly classified SIGNAL_READ/WS_CLOSE1011 recovery (at most3retries,
30s delay), not proven here. No transport-specific causal diagnosis is established.
The installed fatalObserver can retain first stage/close source in an optional local
receipt, but the live process has no FC_FATAL_RECEIPT_DIR. This does not prove the dead
process's environment; no receipt is available from the checked configuration. One initial
receipt probe used a nonexistent unit name; its negative result is discarded and retained
privately. The corrected probe uses the actual restricted-bootstrap unit.

Patch7725e6ac is not installed. It would emit runtime/seed_creation_failed or
runtime/seed_not_ready for creation/connect, runtime/seed_closed for Receive/admission
Send/transport closure, runtime/unknown for generic HTTP Serve/entropy errors, and no
error event for normal lifetime completion. Initial bind failure is runtime/listen_failed.
It therefore cannot distinguish all requested paths. One minimal next source change:
carry a bounded first-failure stage/category from seed Receive, admission Send and HTTP
Serve into safe termination diagnostics, retaining fixed allowlists and current behavior.
Do not infer a provider/network fault from the generic code or modify production here.

Fresh RU read09:56:40 shows last timer poll09:45:05 and next10:00:05UTC. Credential due
10:00:44 and expiry11:30:44 remain from the preceding verified material; approximately
10:15 is the next due-eligible poll if cadence persists, not an issuance guarantee.
Private evidence: /mnt/data/family-connect-work/nl2-exit2-20261211-0950/;
source capsule remains under state-client-build/mesh-unified-20261104/. Raw journals,
profiles and source capsule stay outside Git. No traffic/strict-verifier rerun or migration
acceptance is claimed. Stop before the next timer; diagnosis is complete within its scope.

## Operational renewal check (11December0943UTC)

Ten-minute operations-only check starts09:37:49UTC on clean6f91bdfb, same branch/worktree.
**New NL2 failure confirmed:** PID1 records exit1 at09:34:13.258798UTC, then automatic
start09:34:43.298885UTC (30.040087seconds). NRestarts1→2, PID2846617→2931092 and
InvocationID0a8ccd45f0b64c7096d6d746fc045eba→9368f9fd01ee44b9b5af28f283ed71fc.
No planned Stopping event precedes this failure; only "bootstrap broker stopped" is
logged by the process. The underlying error is unknown; source diagnostics were not deployed.
The new invocation remains active at09:41:14 and09:42:28. No later restart appears in the
bounded PID1 journal. NL1 bootstrap PID/invocation/NRestarts0 remain unchanged.
All five checked services on each NL are active/running/success; NL2 load's11 restarts
are historical, not new. AWG/TCP/paid-watch do not restart in this observation.

RU09:41:12/09:43:50 readbacks retain scheduled-1796974201-fcc97410d3f25e71 COMMITTED.
RU/NL1/NL2 archive manifests/members independently verify CLEANED; owners absent before
and after. Current materials pass real trust-anchor validation, matching CRL SHA/sequence
27554 and NL floors27554. No new issuance occurred. Actual RU renewal service is timer-
triggered;09:30:05–09:30:16UTC invocation6db5d710785f49c9b8940e9f2c1dfd8c explicitly
returns NOOP/due=[]/files_changed0/remote_writes0/restarts0, not renewed certificates.
Both credential-renewal and restricted-directory-sync timers are enabled/active/waiting;
directory sync succeeds. Installed leaf/CRL threshold5400seconds and scheduled approval
are freshly read. Leaf/CRL expiry11:30:44UTC implies due10:00:44UTC; timer period15min,
accuracy10s, next observed poll09:45:05UTC. A due-eligible issuance is expected later
(approximately10:15 on this cadence), not promised at the due threshold. Directory expiry:
NL1 11:31:15.262757854UTC, NL2 13:34:43.381283635UTC; both validate currently.
Strict unchanged verifier returns exact CURRENT_VERIFY_REFUSED:NL2:BOOTSTRAP_NOT_STABLY_ACTIVE.
These independent archive/material/traffic properties do not override that refusal.

One fresh existing-identity probe per NL, sequential under the existing identity-window
lock, passes: NL1 09:39:39UTC / NL2 09:40:21UTC, Family authentication,4HTTPS,3DNS and
expected egress. Existing pinned probes/importer are reused; cached-bootstrap fallback
remains. Both disposable probe containers exit0 and are gone. No continuous-client or
normal-NL-control-API acceptance is inferred from these point-in-time results.

There is no new renewal interruption to measure. Fresh PID1 reads of the retained07:30
renewal show NL1 Stopped07:30:42.073555→Started07:31:15.124517 (33.050962s), NL2
Stopped07:30:44.603450→first Started07:31:17.234594 (32.631144s); process-stop overlap
30.521067s. NL2 then exits07:31:23.529389 and restarts07:31:53.545314 (30.015925s).
The separate09:34 failure has no observed overlap with NL1 stopping. None of these
process intervals measures an outage of all clients or bounds established-session loss.

Initial broad RU journal read times out; its failure/evidence is retained. A narrowed
latest-invocation journal succeeds and supplies the NOOP. Private evidence:
`/mnt/data/family-connect-work/renewal-check-20261211-0937/`; traffic output also remains
in mesh-migration-20261210/traffic-0939 and traffic-0940. Raw logs/material are not in Git.
No service, counter, verifier, credential, grant, OWNER forwarding or timer is changed;
no manual renewal/replay, CI, VM, build, deployment or migration. Remote alert delivery
is UNAVAILABLE, so owner supervision of the next due-eligible cycle before11:30:44UTC
and separate recurring-exit diagnosis are required. No expiry emergency is established
at this readback; approximately1h47min remains at09:43UTC. Do not wait for the next cycle.

## Step 4.3 NL candidate hash refresh (11December0932UTC)

Bounded10-minute iteration starts09:30:26UTC on clean
`86f7128d61d34e74d5041c451cc7de6b71c21405`, same worktree/feature branch.
Original verify_control_candidate() reproduces `NL control candidate source closure mismatch`.
The standard build.sources(build.ROOT / "clients/mesh") inventory and independent SHA256
calculation confirm372sources:0added,0removed,370unchanged,2changed. Git blobs from the
last manifest updatea56e7929 match the old pins; current bytes match7725e6ac exactly.
Git path history shows no other intervening change to these two files.

Only carrier/cmd/bootstrap-broker/main.go and diagnostic_test.go SHA256 entries change:
`cfb7240ffda0b8a55167efc2262eb6df3ee2b14c4852fa291cfaaf8043332f83` and
`72f9738a8e737ccc0abe2dbbc75bdda87c24286511f364188d49486bb894cf31`, respectively.
Exact byte comparison proves that the JSON differs only by those two substitutions.
All370other pins, schema/profile/origin/base_checkpoint, historical_references_modified=false
and production_acceptance=NOT_CLAIMED remain unchanged. Android106 reference/chat JSON
and build_desktop_mesh.py are byte-identical to entry HEAD; old binaries and build evidence
are untouched. Neither verifier nor test logic changes.

verify_control_candidate():PASS; entire tests/test_nl_control_native_closure.py:
5PASS/0FAIL/0SKIP in0.22s, including strict modified/extra/missing/origin rejection.
git diff --check:PASS. Local Python3.14.4/pytest9.0.2, UID1000; no build or full pytest.
Compact private logs: `/mnt/data/family-connect-work/nl-closure-20261211-0930/`.
No VM, publication, production deployment/renewal/migration or disk cleanup occurs.
This closes the reported manifest mismatch locally, not whole-phase0 or physical transfer
acceptance. Automatic CI is not awaited; historical physical refusal remains unqualified,
and no next task is started. Production remains unchanged and migration PAUSED.

## Step 4.2 load test history context (11December0926UTC)

Bounded15-minute iteration starts09:21:30UTC on clean
`a803e865ab43de9f0583065c60e82d93a424ddd4`, same worktree/feature branch.
The original `test_load_runner_uses_system_python_without_changing_normal_python`
fails once under real UID/EUID1000, with the standard CI context plugin enabled.
Its sample_load call reaches History.directory through runner.py:636 and
mesh_runtime_history.py:56/34;
nonroot-owned temporary ancestors violate the required root ownership. This is a test
boundary/context mismatch, not a demonstrated production History defect.

The standard test now creates its own mode0700 cycle and calls sample_load_cycle.
It retains exact system Python, -I/-B/load script, preexec_fn, unchanged private venv,
runtime_identity and business_replay=False checks; sample_id/effect_id and one child
invocation are explicit. The unused invocation replacement is removed. CI routing stays
standard/nonroot; no skip, xfail or selection exclusion is added.

New root integration uses real sample_load, History, SQLite and root-owned tmpfs ancestors;
only invocation and the child sample_load_cycle are replaced. At the single child call,
it verifies receipt/cycle identity, the mode0700 cycle/history directories, mode0600 root
database, admission marker and effect/stream checkpoint. Real parent chown to UID1000
and chmod0777 each retain exact HISTORY_DIRECTORY_OWNER, with no cycle/SQLite initialization
or child invocation. History.directory, History and geteuid are never replaced or weakened.

Original standard test:1FAIL; corrected test plus interpreter-pin/service-capability
checks:3PASS/0FAIL/0SKIP at UID/EUID1000. Complete `test_mesh_runtime_history.py`:
57PASS/0FAIL/0SKIP at UID/EUID0 in101.70s, including the3new integration cases,
UNKNOWN/no-replay, SIGKILL recovery, archive integrity and admission binding checks.
Both profiles reuse `fc-ha-prepared-owner:hppl5ohr`
(`sha256:4392d4b7ba7b73886e03b0449a6074aadd8c6638da029f0cda75a05586b82f3f`),
network disabled,2CPU/1GiB memory/768MiB isolated tmpfs; no build or VM is used.
Private before/after/root logs: `/mnt/data/family-connect-work/load-history-20261211-0921/`.
Both disposable test containers exited normally; no matching test container remains.
Only compact private logs are retained; existing images/evidence are not cleaned or moved.
Production code, History security and CI context routing are unchanged. No production
operation/deployment, renewal, disk cleanup, full pytest or manual workflow. Existing
UNKNOWN/evidence are retained; no rollout or migration acceptance is implied.
NL control candidate source closure mismatch from phase0 `48743294135` remains open for
a separately selected iteration; automatic CI is not awaited and no next task is started.

## Step 4.1 witness preflight test contract (11December0912UTC)

Bounded15-minute iteration starts09:12:19UTC on clean
`f9a0ce0a760a3535246a1e0c7e1735d4506973ed`, same worktree/feature branch.
The original witness test fails once in the existing prepared root container:
`checked == sequence` incorrectly demands global order across independent hosts.
No production algorithm defect is established or changed.

The test now groups full items by actual `mesh_closure_rpc.ROLES`, preserving contents,
counts and order within RU(cohort/RU), NL1(chat/NL1), NL2(NL2/receiver-fence).
A Lock protects collection/snapshots; an Event forces NL2 first, a valid inter-host
schedule that would fail the former global comparison. Missing each of the five roles
must produce exact `ALL_FIVE_WITNESS_PREPARATIONS_REQUIRED`, with no new remote checks
or effects relative to the preceding snapshot. No set-only comparison is used.
Existing host-parallelism/error-propagation tests pass. One small parameterized `run()`
regression injects refusal at each of six preflights: original error propagates, no
`remote.execute`, local closure effect, new step intent or controller entry appears.

Original test:1FAIL; focused regression/parallelism checks:9PASS; complete
`test_mesh_closure_host.py` + `test_mesh_closure_proof.py`:155PASS,0FAIL,0SKIP.
Previous five-file profile (host_rpc, closure_rpc, closure_host, reader_order,
rpc_diagnostics):242PASS,0FAIL,0SKIP in100.23s, with witness included and no `-k`,
skip/xfail additions or probabilistic retries. Test containers exit normally (`--rm`).
Private logs: `/mnt/data/family-connect-work/witness-preflight-20261211-0912/`.
Only tests/docs change; production, VM, full-suite/manual CI, renewal and cleanup are
out of scope. Existing prepared image/root-owned tmpfs are reused with network disabled.
Historical UNKNOWN/evidence remain intact; no deployment or migration acceptance.
Known phase0 `48743294135` `HISTORY_DIRECTORY_OWNER` and NL control candidate source
closure mismatch remain for separate iterations; no automatic continuation.

## Isolated reader-fix rehearsal (11December1042UTC)

The selected20-minute iteration starts10:34:23UTC. The agreed feature worktree is clean at
db415ceaacf7c0d80a2770c73dd881cd105b1a11; its executable source equals6f91bdfb, and the
three reader/RPC files equal f9a0ce0a. The supplied three successful candidate workflows are
not rerun. No code change, build, deployment, production connection or installed version change.

LinuxData initially has9,544,024,064 free bytes (8.89GiB). The previously verified procedure
relocates only inactive archived kernel-a/b/g/h to the distinct local retained volume,
preserving all bytes, ownership, permissions, mtime and xattrs with full SHA256 comparisons.
Stopped-guest status, process references and active-container mounts are checked; compatibility
links and a restoration manifest remain. No current inputs, closure failures or known UNKNOWN
collections are relocated. Four collections release4,210,065,408 allocated bytes. At launch,
13,753,962,496 free bytes (12.81GiB) pass the unchanged >12GiB gate. KVM, CPU/RAM limits,
all four normal-runtime pins and all8NL/2RU native archive member pins pass. No broad cleanup.

Exactly one invocation of scripts/test_mesh_closure_kernel.py runs10:38:23–10:42:40UTC
(approximately257seconds), using the verified prior command with only new evidence/log paths.
Operation: isolated-physical-closure-5b3015dfa0125c35. No previous operation is continued.
Captured source hashes confirm the corrected reader/RPC files actually enter the guests.

| Acceptance stage | Result |
| --- | --- |
| Closure preflight and execution,36 steps | PASS |
| Delivery of all six domain proofs | PASS |
| Independent RU proof reads, original hashes and business denial | PASS |
| Capture and delivery, TARGET_VERIFIED_INACTIVE | PASS |
| Successor admission | FAIL |
| Normal API | NOT_RUN |
| Actual isolated scheduled renewal | NOT_RUN |
| Both gateways' CRL/floors | NOT_RUN |
| Existing test identity API | NOT_RUN |
| Lost response without effect reexecution | NOT_RUN |
| All three reboots and persistent fencing | NOT_RUN |
| Standard fixture flush and guest stop | PASS |

First failure is admission/live-fences at scripts/test_mesh_closure_kernel.py:140.
Expected SUCCESSOR_ACTIVATION_DISPATCHED; actual
OPERATION_COMPONENT_REFUSED:INDEPENDENT_EFFECT_READBACK_MISMATCH.
The NL1→isolated-RU closure-proof-cohort observation preserves safe diagnostic
category=subprocess_failure, stage=observation_handler, time10:42:39UTC and UNKNOWN_NO_REPLAY.
Runtime preparation reached RUNTIME_READY and ADMISSION_INTENT; no live-fences receipt or
activation permit is present. The comparison guard reports a canonical effect-readback digest
mismatch, but the failed child, actual value/digest and underlying change are not established.
Expected bindings and full private records are retained; no observation is replayed to fill
that diagnostic gap. Earlier reader authorization refusals are expected negative checks,
not the first failure. The historical ef33beb62817cc5a failure's cause remains unproven.

Final canonical_transfer=NOT_RUN, result=FAIL, guests_stopped=true. All three guests return
flush responses; standard harness stop completes. QEMU/driver and temporary test containers
are absent; pre-existing container IDs are unchanged. Stopped images are retained and hashed;
read-only debugfs extraction preserves private admission evidence without guest restart.
LinuxData after extraction is about8.59GiB; exact terminal bytes are in final-state.json.

Private evidence: /mnt/data/family-connect-work/physical-successor-20261210/
closure-kernel-at-20261211-1034/ (original run/images) and storage-run-20261211-1034/
(launch/preflights, relocation.json, RESTORATION.md, first-failure.private.json,
admission-forensics/, final-state.json and compact technical report). Production versions,
public artifacts and rollback paths are unchanged; there is no production rollback action.
The only next proposed step is separately authorized analysis of the retained admission
readback mismatch. Do not retry this operation, run a second rehearsal or change gates here.

## RU reader lock ordering and safe RPC diagnostics (11December0904UTC)

Source-only20-minute iteration starts08:53:38UTC from clean
`3514b2bbde764cddce8cd8a6cba5c5adf52f1ad0`, on the agreed feature branch/worktree.
No VM, physical transfer, production access, renewal, disk cleanup or manual CI is run.

The extracted current `reader_proofs` function and actual `Peer.call` reproduce
`BlockingIOError/errno11` at dispatch.lock: separate open file descriptions, a three-host
Barrier and Events force a direct NL1 read to overlap the cohort's nested NL1 read.
Transport/delivery are simulated; reader_proofs, batch and Peer.call/flock are real.
No sleeps, retries or probabilistic scheduling are used.
The regression fails before the fix (1failed/1passed), then the same regression passes.
This establishes a source-level competition, **not the cause** of the retained physical
operation `isolated-physical-closure-ef33beb62817cc5a`; that attribution remains unproven.

`reader_proofs` now completes parallel independent RU/NL1/NL2/chat reads before cohort.
Both batches share one original Budget; full five-role coverage, duplicate rejection,
original SHA256 bindings and original result order are checked. Existing fetch/deliver
freshness, validation and remaining-budget checks are unchanged. Genuine external lock
contention still refuses; LOCK_NB, authorization, fencing, anti-replay, TTL/deadlines and
leases are unchanged, with no automatic retry or global RPC serialization.
Other batch callers were inspected: fixture `deliver_proofs` uses NL1's `outbound-*`,
distinct from RU's nested `reader-outbound-*`; generic finalize/live_status routes do not
establish that same journal alias from their call sites. No additional confirmed path
is changed, and generic batch remains parallel per independent host.

Host RPC adds a fixed-schema stderr diagnostic before the unchanged final
`HOST_RPC_REFUSED:<reason>` line. Stages identify actual lock acquisition, authorization,
observation-handler invocation, result validation, or transport/unknown. Categories
distinguish lock contention, subprocess failure, timeout, validation/permission failure
and unknown; child stderr is never interpreted as an internal diagnosis. UTC time is
included. No exception text, traceback, argv, path, key, token or child stderr is added
to the public event. stdout and exit75 are preserved, including failed diagnostic writes;
original exception identity and UNKNOWN_NO_REPLAY evidence remain intact. Example:
`HOST_RPC_DIAGNOSTIC:{"category":"lock_contention","event":"HOST_RPC_FAILURE","stage":"lock_acquisition","time_utc":"2026-12-11T09:04:00Z"}`.

New focused checks:25passed. Existing focused checks:216passed across host RPC,
closure RPC and closure host; the unrelated witness-preflight test still fails, also
reproduced on unmodified3514b2bb. It is explicitly excluded from the final green selected
gate, not silently counted as PASS. Initial disposable-container setup failures (missing
machine ID/module copies, unsafe /tmp ancestry and insufficient tmpfs history reserve)
are retained; correct root-owned inputs/temp paths and768MiB tmpfs resolve them without
changing code or reserve predicates. The eight history/replay cases then pass unchanged.
Checks cover parallel hosts, real lock refusal, all bindings/order, shared deadline,
stale-data rejection, safe diagnostics and UNKNOWN/non-reexecution boundaries.
Final selected root gate: **241passed, 1deselected in87.88s**, using
`tests/test_mesh_host_rpc.py tests/test_mesh_closure_rpc.py tests/test_mesh_closure_host.py
tests/test_mesh_reader_order.py tests/test_mesh_rpc_diagnostics.py` and
`-k 'not test_all_remote_witness_roles_are_preflighted_before_any_closure'`.
All disposable test containers have exited; no VM or persistent test process was started.

Private bounded logs: `/mnt/data/family-connect-work/rpc-reader-20261211-0853/`
(`before.log`, `after.log`, `focused-final.log`, `root-focused-final.log`,
`root-history-reserve.log`, `baseline-witness.log`, `qualification.log`). Test containers
use the existing prepared image, root-owned disposable tmpfs and `--network none --rm`;
no build, broad suite or CI wait. Existing production binaries, OWNER forwarding,
verifier/timers, all historical UNKNOWN and physical evidence are untouched. Patch is
**not deployed**, migration/autonomy remain PAUSED; there is no production rollback.

Remaining separately reported phase0 `48743294135` failures, not fixed here:
`HISTORY_DIRECTORY_OWNER`, NL control candidate source closure mismatch, and
`test_all_remote_witness_roles_are_preflighted_before_any_closure`.
One next proposed iteration: fix the witness-role preflight ordering regression;
do not start it, another physical run or migration automatically.

## Storage recovery and one isolated run (11December0831UTC)

One bounded30-minute iteration begins08:31:13UTC, including retention, a single fresh
physical run and shutdown/save. Worktree/branch are unchanged and clean at
`f38ebeed640c50eadf27e169164b88160ee2f086`; its only difference from executable candidate
`7725e6acac22afa76c7958e09cb1d375dabaaf8a` is documentation. No source fix is authorized.

LinuxData initially has8,247,726,080 free bytes (7.68GiB). Scoped allocated-block inspection
finds only ar's unpacked rootfs and no adequate set of proven redundant exports to delete.
Its unique images, template inputs/export and all aq/ar/UNKNOWN are preserved. ar's three
raw images each have2GiB logical length, but actually allocate937,447,424 /978,259,968 /
960,475,136 bytes (RU/NL1/NL2); capacity accounting does not use apparent sparse size.

Under the owner's explicit other-volume exception, five inactive archived collections
`kernel-d`, `kernel-e`, `kernel-f`, `kernel-k`, `kernel-l` move from the fixture directory
to `/home/joker/.local/share/family-connect-retained/20261211-0831/` on `/dev/nvme0n1p6`,
not LinuxData's `/dev/nvme0n1p7`. All146 regular files, compressed guest disks, templates,
original results, logs, checksum files and native inputs are preserved. Destination parents
are0700; full SHA256, ownership, permissions, mtime and xattrs match before original copies
are removed. No unique content is deleted. This releases5,824,860,160 allocated bytes
(5.42GiB); before launch LinuxData has14,072,471,552 free bytes (13.11GiB). No Docker prune,
base-image deletion, cache rebuild or unrelated cleanup occurs. Pinned base image stays
`7110fc4a8e406dc110113d8e51d3934a41908a8a51eade613ac778ad5305179b`.

Each selected collection already records guests_stopped=true. No QEMU was present,
active container mounts exclude these paths, and no matching open reference is found;
lsof's unrelated overlay/nsfs visibility warnings are not presented as a complete audit.
The helper rechecks visible host PID references before each switch. Original directory
paths become verified compatibility symlinks. Container readers binding the whole parent
must also bind the destination at its absolute path (or bind an individual old directory).
Strict no-symlink tools require restoring the directory first; this is not waived. Exact
member manifests, path mapping and verified-copy restoration procedure are retained in
`physical-successor-20261210/storage-run-20261211-0831/{relocation.json,RESTORATION.md}`.
No relocated collection is an input to the new launcher.

Fresh08:36:47UTC preflight passes unchanged >12GiB gate, mounted LinuxData/KVM,12 available
CPUs/load2.0459 and20,526,530,560 available memory bytes. Runtime limits remain3CPU,
2400MiB/160PID and three1CPU/512MiB guests. All four normal API/maintenance/snapshot/core
pins and every member pin in the retained NL/RU native archives match; authority/mailbox
inputs are hashed and reused from ar. The accepted mesh-core binary is reused without a
build; source-only bootstrap diagnostics are not newly installed into that pinned binary.

Exactly one invocation starts08:36:47UTC using the complete command saved as
`/mnt/data/family-connect-work/physical-successor-20261210/storage-run-20261211-0831/launch-once.sh`.
It calls `scripts/test_mesh_closure_kernel.py --evidence .../closure-kernel-as` with all
normal-runtime inputs, not capture-only. No old operation is resumed. New operation:
`isolated-physical-closure-ef33beb62817cc5a`. The one invocation ends08:39:46UTC, exit1,
after approximately179seconds; there is no second run or source correction.

Passed: actual state layout, gateway staging, capture RPC and physical maintenance
preflights; native chat input freshness; normal runtime staged INACTIVE; canonical
composition preflight with36 steps. Witness/fence/retire/settle/attest complete, including
8 retirement answers, and all six domain proofs (NL1/NL2/RU/chat/cohort/http) are delivered.
The former ar interpreter boundary is passed. This is not full transfer acceptance.

**First refusal:** `scripts/test_mesh_closure_kernel.py:128`, independent RU `reader-proofs`,
before actual capture/delivery/admission. The failed observation is `closure-proof-cohort`
with value=null, through the pinned reader SSH command to the isolated RU `10.87.0.2`.
Expected: INDEPENDENT_RU_PROOF_READS_PASS and fresh CLOSED proofs matching delivered SHA256.
Observed: CalledProcessError/exit75, stderr `HOST_RPC_REFUSED:HOST_RPC_COMPONENT_EXCEPTION`.
The exact full SSH argv and outer launcher command are retained privately in
`storage-run-20261211-0831/{first-failure.private.json,launch-once.sh}`; the endpoint command
is `/usr/bin/ssh ... root@10.87.0.2 mesh-host-v2`, not a production address or command.
The agent traceback locates `reader_proofs -> domain.batch -> fetch -> Peer.call(observe)`.
The host-RPC failure mapper discards non-allowlisted underlying exception detail; the saved
response does not establish whether authorization or the observation component failed.
No assertion of CPU starvation, lease expiry or a specific internal cause is justified.
Recorded cgroup throttling is1778us over the run, not evidence of such a cause.

The original outbound read remains UNKNOWN_NO_REPLAY, request ID
`74421d7009c1eb982ee967252f6bdc3858bec8e496b96af27e32b13d6eeb1c29`.
Its request/transport stderr/UNKNOWN are extracted read-only from the stopped RU image to
`storage-run-20261211-0831/reader-forensics/`; original images remain unchanged and all
three full disk hashes are saved there. No RPC, renewal, old operation or test is replayed.
Result is **FAIL**, canonical_transfer=**NOT_RUN**, guests_stopped=**true**. The intended
normal-API admission and actual isolated scheduled-renewal path was selected but not
reached; neither target PASS is claimed, and no capture-only substitute is used.

All three flush requests receive responses before existing Guest.stop terminates the
VMs. At08:43:33UTC no QEMU, fixture launcher/agent, retention/readback container or other
test process remains. aq/ar result hashes match the previous checkpoint; all original
UNKNOWN survives. Final LinuxData free space is9,624,842,240 bytes (8.96GiB), versus13.11GiB
before the run; the new failure disks/template/inputs are deliberately retained. The other
volume still has25,342,009,344 free bytes. This is retention, not silent evidence cleanup.

**One next change only:** add bounded safe exception-class and truthful call-boundary
diagnostics to the host-RPC failure mapping, without raw messages, weakening predicates,
or replay. It is not implemented here. Existing source, production/OWNER forwarding,
installed binaries, verifier and production timers remain unchanged; no production host
access, renewal, migration or deployment occurs. There is no production rollback. No
additional CI/build/full-suite run or CI wait is started. Documentation checks cover
whitespace, links and saved JSON; ordinary documentation commit/push is the only checkpoint.
Stop this iteration here; a future isolated PASS would not accept production/autonomy.

## Isolated run blocked by storage preflight (11December0825UTC)

The requested single-run iteration starts08:20:42UTC with a30-minute inclusive budget.
Actual worktree is `/mnt/data/family-connect-work/owner-home/.codex/worktrees/dad9/family_connect`,
branch `feature/device-technical-metadata-20261115`, clean source
`7725e6acac22afa76c7958e09cb1d375dabaaf8a`. No newer local changes need preservation.
Read current instructions/state and relevant aq/ar evidence; no historical operation is
resumed or replayed. This checkpoint is **BLOCKED BEFORE START**, not a failed transfer.

First substantive refusal: disk preparation gate in
`scripts/test_mesh_successor_kernel.py:227`, used by `test_mesh_closure_kernel.py`.
The saved read-only predicate check exits1 at08:24:39UTC. Expected:
`shutil.disk_usage(root.parent).free > 12*1024**3` (strictly >12,884,901,888 bytes).
Observed:8,248,532,992 bytes (7.68GiB), short by at least4,636,368,897 bytes (4.32GiB).
`BLOCKED_DISK_PREFLIGHT` is the diagnostic classification, not a new native refusal code.
CPU/RAM gates pass:12 available CPUs, load1.1909,20,250,710,016 available memory bytes
against minimum6CPUs/load<=50%/6GiB. LinuxData is mounted, KVM exists,18,561,573 inodes
are free. Intended limits remain3CPU total, three1CPU/512MiB guests,2400MiB/160PID container.
Do not bypass the disk gate with `--inside`, discard UNKNOWN, or reclaim unrelated data.

Exact executed check (not the unstarted fixture invocation):
`bash /mnt/data/family-connect-work/physical-successor-20261210/iteration-20261211-0820-preflight/preflight-command.sh`.
Its complete command, source hash, resource receipt, normal-input hashes, one CI snapshot
and stopped-state receipt are retained under that directory, outside Git. Existing ar
normal API, maintenance API, snapshot API and mesh-core inputs match all four native pins.
Source inspection confirms that this variant performs actual canonical admission and
`normal-acceptance phase=scheduled`; no capture-only fallback is used. **Operation ID is
unallocated; operation_started=false, canonical_transfer=NOT_RUN, guests_started=0.**
Neither PHYSICAL_NATIVE_CLOSURE_PROOFS_PASS nor ACTUAL_ADMISSION_API_SCHEDULED_RENEWAL_PASS
is obtained. No runtime tests, new build, rerun, source fix or additional broad CI occurs.

CI is read once (workflow snapshot plus one jobs read per run), without polling/waiting:
candidate Client builds48743294237 and phase0 48743294135 remain in progress. Linux,
Windows and Windows compatibility jobs are successful; Android, tests and failover are
unfinished. No candidate failure is observed in this snapshot; this is not final CI PASS.
Historical ed6 clean-stop78 remains unresolved and its original artifact is untouched.

At08:25:09UTC no QEMU/fixture Python processes or fixture containers remain. No new guest
was started, so the existing flush/stop mechanism has nothing to stop; do not claim a new
shutdown exercise. Retained aq/ar reports still record guests_stopped=true and unchanged
FAIL outcomes; their operation IDs/report hashes are saved without modifying their files.
No old image/template/CAS/UNKNOWN is removed or rewritten; only compact new receipts are
created. No production host access or mutation, OWNER forwarding change, installation,
service/timer/verifier action, renewal or migration occurs; no production rollback needed.

**One next prerequisite:** provide strictly >12GiB available LinuxData capacity through
verified, evidence-preserving retention (at least4.32GiB additional space at this reading).
Only a separate authorized iteration may then attempt the fresh full normal-API scenario.
No code correction is established by this resource refusal; migration/autonomy stay paused.

## Bootstrap exit diagnostic (11December, source only)

Bounded20-minute iteration started08:07:28UTC from clean `56895b5835b420e9d46584e06ed12ccf65d33326`
on the existing feature branch/worktree. Add one best-effort JSON event to stderr before
the retained generic stop message and exit1: `event=bootstrap_broker_stopped`, current
UTC timestamp, stage and safe code. Stages identify only the observed call boundary:
`options` validation, `provider` construction, or `runtime` invocation; no inferred
internal runtime stage. `errors.As` unwraps existing `roombroker.Code` values, then the
extended `brokerReason` allowlist accepts only existing codes from the affected paths.
Unknown errors/codes/stages become `unknown`; no arbitrary Error text, URL, config or
credential is serialized. A logging write error cannot replace exit1; successful
completion emits nothing. Flag-parser exit2, signal handling, startup order, runtime
cleanup and retry behavior remain unchanged. No dependency or client version changes.

Example (illustrative, not a reconstruction of NL2's original cause):
`{"event":"bootstrap_broker_stopped","utc":"2026-12-11T08:14:00Z","stage":"runtime","code":"seed_not_ready"}`.

Validation uses the existing Go1.26.1 image and LinuxData caches with2CPU/3GiB bounds.
`go test -count=1 -timeout=90s -v ./cmd/bootstrap-broker`: **PASS**,8 top-level tests,
including wrapped known codes, unknown/unprintable errors, secret/stage redaction,
current UTC, writer failure, silent success, actual run-stage attribution and real
subprocess exit1/exit2. Direct dependencies `roombroker`, `bootstrap`, `sessiondiag`
and `sessiontrace` pass their package tests; `gatewayruntime` compiles with no test files.
The six-package attempts initially exposed two test-authoring defects (missing brace,
then an overbroad secret substring matching the allowed `seed_configuration` code).
Both are corrected; the final changed-package rerun passes, and unchanged dependency
results remain valid. Original attempt logs and final package results are retained in
`/mnt/data/family-connect-work/bootstrap-exit-diagnostic-20261211/`, outside Git.
Gofmt, whitespace and new documentation links are checked; no extra broad tests or CI wait.

**NOT INSTALLED IN PRODUCTION.** This source-only checkpoint does not identify the lost
07:31:23 root cause, qualify a new binary or alter the strict verifier. No host access,
service restart, renewal/replay, counter reset, migration or release/deployment occurs.
There is no production rollback to perform. Deployment/qualification remains a separate
task, not automatic NEXT. Reused caches remain; only compact logs are retained for this
iteration, with no new VM, SDK clone or release artifact. Migration stays PAUSED.

## NL2 bounded read-only diagnosis (11December07:58UTC)

Scope: diagnose BOOTSTRAP_NOT_STABLY_ACTIVE only, within the owner's15-minute limit
starting07:51:29UTC. Migration remains PAUSED. No renewal/replay, counter reset, service
action, VM, build, CI or production/evidence modification is authorized or performed.
Only new local diagnostic receipts and this documentation are saved.

Context recovery: requested project root `/mnt/data/PycharmProjects/family_connect` is
clean `main` at `4055470dfa07f3f0c951623c8aab55e28772d7bf`; leave it unchanged. The existing
`/mnt/data/family-connect-work/owner-home/.codex/worktrees/dad9/family_connect` is clean on
`feature/device-technical-metadata-20261115` at the exact saved checkpoint
`6c49a1599fcd6c4266daeb4c39ca79f1d249be98`, matching its remote branch before this edit.
There were no newer uncommitted changes to overwrite. Executable/client versions and
installation/publication status remain unchanged; this is a documentation checkpoint.

### Established failure and missing cause

- NL2 PID1 records the scheduled stop at07:30:44.594559UTC, successful deactivation,
  then startup at07:31:17.234594UTC. That new process exits at07:31:23.529389UTC:
  **code=exited, status=1/FAILURE**, result `exit-code`; not a recorded signal termination.
  A caught signal cannot be excluded without an application-level signal/cause receipt.
- The failed invocation `893862737f364d7f85ebd7ad40f1c976`, PID2846286, emits only
  `bootstrap broker stopped` at07:31:23.523925UTC. An exact-invocation journal read with
  `--all` finds no underlying error, stage or traceback. The concrete missing fact is the
  startup error returned before exit1. Provider/network/seed failure is a hypothesis,
  not an established root cause; credential, bind and other startup errors are not ruled out.
- `Restart=always`, `RestartUSec=30s` explain the automatic retry: PID1 schedules restart1
  at07:31:53.533838UTC and starts the surviving invocation at07:31:53.545314UTC.
  Current `ExecMainStatus=0` describes that survivor, not the failed predecessor.
- At07:55:33UTC the required system/network targets, journal socket and tmpfiles service
  are active/successful. Their07:30–07:32:10 journal window has no events; the bounded
  kernel read from07:29 has no entries, hence no captured OOM evidence. Optional Wanted
  `tmp.mount` is absent, but no dependency failure ties it to exit1. These observations
  do not prove external provider/network readiness during the failed startup.
- The installed gateway SHA256 remains
  `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6`, matching the accepted
  November4 common binary. No runtime replacement or fatal-receipt unit is discovered.

### Exact verifier predicate and observed stability

The pinned local helper `fc-recovery-services-uidfix-20261206/fc_renewal_recovery.py`
(SHA256 `523c835dbf9c241a9541f7f569f09aaaec66e13d72545db9c0f0ddd4c4c896ca`),
VERIFY lines782–784, requires **ActiveState=active AND MainPID!=0 AND NRestarts="0"**.
This is an absolute current systemd restart counter, not a delta over a stability interval.
`fc_week_verify.strict_verify_current` preserves this predicate. Its accepted observer's
suffix additionally compares ActiveState/MainPID/InvocationID/NRestarts before/after a
read, but cannot override the earlier refusal. Therefore unchanged NRestarts=1 continues
to refuse, without implying a new restart at every observer attempt. The gate is NOT
changed or declared PASS; original failures and counters remain intact.

At07:53:54 and07:56:45UTC NL2 remains active/running/success with PID2846617, invocation
`0a8ccd45f0b64c7096d6d746fc045eba` and NRestarts=1, identical to the07:36 saved readback.
No additional restart is observed over about24m52s since recovery. AWG/TCP/paid-watch
remain running with unchanged PIDs/counters; load's11 restarts are historical, unchanged.
The bootstrap listener127.0.0.1:18444 belongs to that surviving process.
The existing traffic observer finished24 attempts:20PASS/4FAIL, with no new probe here.
NL2 complete Family-auth/4HTTPS/3DNS/expected-egress passes are07:33:41,07:36:17 and
**07:38:41UTC**; latest NL1 pass07:37:19UTC. Preserve the earlier failures and cached
bootstrap fallback. These are point-in-time recovery proofs, not continuous-service or
normal-API acceptance; no fresh client traffic after07:38 is claimed.

### Next renewal and minimal correction

The existing credential observer at07:57:10UTC still sees the same COMMITTED operation,
no RU owner, and a successful actual timer invocation07:45:00–07:45:12UTC. That is a
successful check/NOOP, not new issuance. Fresh NL2 readback07:56:45 verifies its CLEANED
archive, no owner before/after and unchanged inputs. Leaf/CRL are time-valid, match the
profile issuer's signatures, sequence/floor27554, and expire **11December11:30:44UTC**;
directory expiry11:31:53.657567028UTC. This diagnostic does NOT replace strict
trust-anchor/directory/consumer acceptance or reverify all three hosts' archives.

All14 installed renewal source files match their pinned hashes. Their SystemdBarrier
records NRestarts but does not require zero; resume checks ActiveState, while the actual
scheduled controller checks material and the leaf/CRL due decision. The absolute-zero
predicate belongs to the independent acceptance helper, not a demonstrated blocker of
the installed timer. No confirmed imminent renewal blocker is established. However the
unexplained startup exit can recur: unconditional next-renewal readiness is NOT proven.
With the installed90-minute threshold, due begins **11December10:00:44UTC**, not a
guaranteed timer execution time. Review before that due boundary; if normal renewal
fails, intervention must precede the freshly verified11:30:44UTC expiry. No immediate
restart, manual renewal or emergency migration is justified by the present evidence.

**One minimal proposed correction, not implemented:** retain a bounded, sanitized
startup error code/stage before the gateway's generic exit1. This closes the missing
root-cause evidence; do not reset NRestarts or relax the strict predicate merely to PASS.
Further engineering/deployment requires a separate authorized task. RU remains the
writer/signer, OWNER forwarding remains necessary, and migration stays PAUSED.

New private evidence, retained outside Git: `mesh-migration-20261210/diagnostic-nl2-20261211-0753/`
(about1.7MiB, including pinned-SSH stdout/stderr and the four readback JSON files).
Key readback SHA256: `nl2-readback.private.json`
`4e980624e0507a90386c919dbc8f2173c99e7621df8e0ecad2f6036c7ec5b113`;
`nl2-material-current.private.json`
`bce063e75f8d4c97cfd4a4e170e24729ec0ff2910d8a398b7626d2522b984b23`.
Existing pause/error/observer evidence is preserved, not rewritten or deleted. Validation
is documentation/link/whitespace review only; no tests/builds/full CI or rollout. No
production rollback is needed because nothing was deployed. All prior physical/native,
normal-API and authority-transfer gates remain outstanding; no next stage is started.

## Owner-requested safe stop (11December07:39UTC)

The owner revoked continuous execution for this session because of the usage budget.
Stop at the existing safe boundary: no new stage, test attempt, build, observer, deployment,
CI wait or future renewal wait. No agent-initiated production mutation is in flight.
The latest isolated ar operation `isolated-physical-closure-60f292eb8ac82667` is terminal
FAIL before CLOSE with `guests_stopped=true`, production_writes=0. No QEMU remains.
Its correction is committed and pushed as executable
`cba045a72cb2ed3d38b2042641c5d2f1ddddc3a9`; remote SHA verified. Seven focused tests pass,
but no new physical attempt follows the stop instruction. aq's activation UNKNOWN and
isolated1832 UNKNOWN remain original and unreplayed.

Completed source changes saved this run:
- `2b9426fc33feb7a0c91e7c54f682dfd026636114`: native source chat registration/publication
  preserves identity and increasing sequence across capture;6 focused checks pass.
- `4b7fd91384a52fc56ec863d8d88b95b825ee7af3`: bounded candidate failure locations and exact
  invocation diagnostic readback;21 checks pass. Native CI clean-stop status78 remains
  unresolved; one local native test PASS10.25s is not evidence that CI is flaky or fixed.
- `cba045a72cb2ed3d38b2042641c5d2f1ddddc3a9`: source publication uses the existing pinned
  authority interpreter rather than the dependency-free supervisor;7 checks pass.
All ordinary pushes were remote-verified. No public client release or production install.

Bounded safe-stop readback07:36:08–07:36:40UTC finds RU still authoritative. Natural
`scheduled-1796974201-fcc97410d3f25e71` ran under the actual RU timer07:30:00–07:32:01UTC,
is COMMITTED, all three CLEANED archive manifests verify, and no owners remain before/after.
Matching CRL/floor27554; NL leaf/CRL expiry11December11:30:44UTC. Diagnostic inspection
does not replace strict acceptance: current verifier refuses NL2 BOOTSTRAP_NOT_STABLY_ACTIVE.
NL2 bootstrap is running since07:31:53 with NRestarts=1; do not reset this evidence or
replay renewal. Both NL MESH/AWG/TCP/paid-watch/load are running; RU API/load and the
actual restricted-directory-sync/credential timers remain active. No service is restarted.
The one extra local helper lookup used the wrong bundle directory after successfully
saving the observation; that diagnostic lookup's FileNotFoundError caused no remote action.

Existing observer receipts NL2 07:33:41 / NL1 07:34:59 pass Family authentication,
4HTTPS,3DNS, expected egress and identity preservation. Keep07:30/07:31 challenge failures;
post-renewal success is not continuous-traffic acceptance. Leave the existing OWNER
forwarding/login launcher and production services/timers untouched. Existing bounded
observer PID1326795 ends07:50UTC; PID1059628 ends08:05UTC. Do not wait for either here.
No new observer is required. Review saved results before11:30:44UTC if strict acceptance
remains unresolved. OWNER contingency remains13December12:00UTC; route expiry14December12:02:48UTC.

ONE NEXT on resumption: reconcile the NL2 strict stability refusal against the same
retained operation. Completion means independent strict current material/consumer proof
plus real traffic, without replay, reset of evidence or weakened checks. Then the previously
blocked fresh physical composition and final CI can be considered; they are not started now.

Private saved state (not Git):
- `/mnt/data/family-connect-work/mesh-migration-20261210/pause-0737-observation.private.json`
  and `pause-073607-{RU,NL1,NL2}.private.json`; strict failure in
  `renewal-0733-independent-error.private.json`; existing0710 observer logs/results.
- `/mnt/data/family-connect-work/physical-successor-20261210/closure-kernel-ar/` retains
  original disks/diagnostics; aq full-disk CAS and templates are SHA-verified, not discarded.
  Native CI artifact and source capsules remain private. LinuxData has about7.9GiB free.

No production authority transfer, OWNER-independent renewal or week-long autonomy is
accepted. Laptop/OWNER remains required. This is a safe paused source checkpoint, not a release.

## Source publication process boundary (11December07:32UTC)

Correct ar's pre-CLOSE failure by dispatching the native source chat snapshot through
the already installed authority venv, just like original registry seeding. Python stays
isolated, the accepted normal API archive hash remains checked, and only RU can dispatch
this action. The supervisor gains no application dependencies and no state counter is
edited directly.7 focused tests pass0.70s, covering the real accepted archive, existing
chat identity and increasing sequence after database copy, plus the exact child argv and
role boundary. `normal-input-checks/chat-process-0732.log` is retained privately.
NEXT: a fresh complete physical operation after retained-state storage verification;
ar is not replayed, aq's original UNKNOWN is preserved, and production is unchanged.

## Native CI failure evidence and ar boundary (11December07:30UTC)

ed6 native CI48732256173 fails on clean-stop status78. Its artifact is retained privately
as `ci-ed6bd763-native.zip`, SHA256
`6c988e2720495d7f1964320581c787aca8f07358e631b36399732183efa82ae5`.
The recorded LIVE_COMMAND_MISMATCH is a candidate-wait observation, not established as
the cause of that final process exit. One exact local native resume reproduction passes
10.25s; this does not make the CI failure flaky or accepted. The missing failure evidence
is addressed with bounded exception categories and up to8 allowlisted candidate source
locations, never messages/locals/private paths, plus test readback of the exact failed
systemd InvocationID.21 regressions pass0.19s. Existing strict clean-exit checks remain.

ar / `isolated-physical-closure-60f292eb8ac82667` at2b9426fc stops before CLOSE on missing
RNS in the supervisor, which directly imported the new canonical chat snapshot helper.
The installed authority runtime has the needed pinned libraries; use that process boundary
for the next operation, not a global supervisor dependency change. aq remains unchanged
with its original activation UNKNOWN. Production is unchanged; current observers stay live.
aq full disks/template and a's older compressed disks are losslessly retained with full
reconstruction hashes. Duplicate native inputs, superseded aq base export and frozen
dd8fe77a source directory are retired only after checked reconstruction;10 compressed
source capsules now have exact base/delta reconstruction manifests. Private receipts/logs
remain under `physical-successor-20261210`; no keys or user state enter Git.

## Real activation reached; canonical chat sequence correction (11December07:18UTC)

aq / `isolated-physical-closure-23a820bd15e0a904` ated6bd763 reaches fresh live fences,
exclusive permit, receiver activation, API/signer and native initial PAID_PUBLISHED.
It then fails chat publication: the retained native SSH request has sequence1 while
the mailbox already stores sequence1 from the held legacy operation. The captured source
chat counter was0 because the fixture fabricated that first snapshot independently of RU.
This is not a reason to reset mailbox state or weaken its strict increasing sequence.

The fixture now enrolls a chat key with the existing activated device using the native
challenge/signature path and creates its pending publication through RU's ChatAccess.
The resulting sequence is captured with the same registry. The original source snapshot
cannot be prepared twice. Native100-second TTL, pending-input freshness checks and all
receiver checks remain unchanged.6 focused checks pass0.68s, including accepted API archive
seeding, source sequence1, copied-state successor sequence2 and unchanged membership.
The first local test exposed an unnecessary import through the HTTP archive; the second
exposed use of a write transaction for a test-only SQLite backup. Both corrected without
increasing timeouts or weakening assertions. All three source capsules/logs remain private.

Original aq activation/claim/permit and publications remain UNKNOWN; do not replay them.
Full disk retention is in progress with SHA-verified content-addressed reconstruction.
Private evidence: `physical-successor-20261210/aq-forensics-0715`, `closure-kernel-aq`,
`normal-input-checks/chat-sequence-0719.log`. The3CPU cgroup shows6153us total throttling;
this run passes the old lease boundary but does not establish all resource/timing gates.

Production has no changes. Existing credential observer1059628 and new bounded sequential
traffic observer1326795 are live at07:10UTC; the latter ends07:50, at most24samples, exact
accepted probe hash and shared identity lock. Neither observer proves autonomous renewal
or existing-connection continuity. ed6 native CI48732256173 fails377PASS/1FAIL on clean-stop
status78 with LIVE_COMMAND_MISMATCH; investigate separately, no unchanged rerun.
NEXT is a fresh complete physical operation, not aq replay; normal reboot, native soak,
final CI, client compatibility and production/autonomy gates remain mandatory.

## Independent-host CPU allocation and retained ap refusal (11December06:57UTC)

ap / `isolated-physical-closure-cdceea0bb9d7ee6c` atd2e94454 completes real closure,
capture/delivery/apply and inactive readiness. Admission's fresh fence read refuses
ENGINE_LIVE_UNIT_CHANGED; no runtime activation or permit is accepted. The accepted paid
decision is observed06:51:53UTC, expires06:53:53UTC; the last retained native application
is lease-valid at06:53:52UTC and the refusal returns06:53:56UTC. This timing is not proof
of a particular engine stop cause; do not rewrite it as a passed expired-lease transition.

Compared with ao, actual proof delivery is13.87s vs15.79s, independent reads11.45s vs13.70s,
and capture16.81s vs19.22s. Every readback remains required. The fixture still has three
one-vCPU kernels sharing1.5CPU total. The next fresh run grants3CPU total, subject to at
least6available affinity CPUs, load <=50% and6GiB available memory before creation. On this
host, readback06:54UTC shows12CPUs, load1.67 and19,250MiB available. Keep the existing2400MiB,
160PID and per-guest1CPU limits, deadlines, certificates and120-second leases. Capture
actual cpu.max/cpu.stat before/after, including throttling, rather than assuming starvation.
10resource checks pass0.14s; this is a fixture resource correction, not production admission.
All ap disks/original UNKNOWN remain private. Production and the sole07:10 observer are unchanged.

## Read-only refusal propagation and production readback (11December06:47UTC)

The component boundary now extracts only a final bounded uppercase refusal code from
stderr when no valid JSON reason exists. This exposes nested live-fence refusals without
printing paths/private payloads, converting UNKNOWN to failure, or writing status evidence.
45transfer-operation tests pass8.53seconds, including a large stderr tail, nested RPC refusal,
private/trailing text rejection and unchanged read-only filesystem state. The first new test
had a malformed traceback prefix; corrected input uses Python's actual colon-space format.

Exact06:45:26UTC production readback: MESH/AWG/TCP/paid-watch/server-load active/running/success
on both NL, restart counters unchanged. Evidence `mesh-migration-20261210/status-0645-*.private.json`.
No manual renewal, service restart or production deployment. Existing observer1059628 remains
live for07:10–08:05UTC. Source proof batchingb9d2abde is pushed/remote verified; fresh complete
physical composition remains the next acceptance gate. Service state is not new client traffic.

## Paid-lease headroom and physical proof RPC latency (11December06:43UTC)

ao / `isolated-physical-closure-3ddcdd0e6393325d` at23e73db9 completes real old-writer
closure, independent proof delivery, capture, target apply and READY_INACTIVE. The admission
intent exists, but live fences refuse before a claim, permit or runtime activation exists.
Read-only stopped-disk evidence locates the failed NL1 proof RPC and its unchanged
`INDEPENDENT_EFFECT_READBACK_MISMATCH`. The accepted decision was observed06:31:06UTC,
valid until06:33:06UTC; native transport state records revision1 `lease-expired`, allowed=false
at06:33:11UTC. This is actual paid enforcement, not an unexplained flaky timeout.

Keep the120-second lease and every engine-state comparison. Batch only independent
physical-host proof reads with at most3workers and serial execution per host; finish local
namespace work before workers start. Capture finalization, fresh admission fences, actual
proof delivery and the independent RU observer use that contract. Aliased delivery paths,
foreign namespaces, deadline expiry and any failed proof refuse the batch. All existing
signature, machine/boot, freshness and exact capture bindings remain required.
200closure/RPC/admission regressions pass20.84seconds, including a real threaded rendezvous
and same-host serialization. Fresh full composition, cutover headroom, automatic normal
runtime reboot and production autonomy are not accepted by these component results.

Private evidence: `closure-kernel-ao`, `ao-forensics-0635`,
`normal-input-checks/proof-batch-0643.log`. ao is stopped and never replayed. Full disks and
UNKNOWN evidence are retained losslessly; only verified duplicate native inputs/base exports
and checked original disk representations are retired. w/x full-byte CAS retention completes;
ao retention is bounded and in progress. No working production service was changed.

## Exact old-unit profile transition (11December06:19UTC)

an / `isolated-physical-closure-988a19dd4ab7bf8f`, frozen dd8fe77a, reaches actual closure,
capture/delivery and inactive apply. The corrected refusal path reports
HOST_SUCCESSOR_OLD_UNIT_PROFILE before activation. Read-only stopped-disk inspection
confirms the original successor plan pinned no drop-ins, while the actual retirement
correctly installed `90-legacy-retirement.conf`. This is a contract mismatch, not a reason
to ignore effective unit profiles. All guests are stopped; preserve the original outcome.

Predeclare that exact future fence and its local old-gate marker in the host policy.
Before closure only the original profile is accepted; after installation require the
exact bytes and effective drop-in list. After the closed marker exists, missing fence
refuses even a non-activating observation. Activation/reboot retain the closed gate,
inactive old writer, empty PID1 job and full signed admission checks. No generic extra
drop-ins, old-plan rewriting, stale boot waiver or broader capabilities are introduced.
95 host/distributed/retirement/resource checks pass10.97seconds, including canonical
renderer equivalence, changed gate/unit/hash, missing fence, unrefreshed effective profile,
extra drop-in and live-writer refusal. An initial missing-directory fixture failure was
corrected; no assertion was weakened. Full new physical composition remains required.
Production remains RU/OWNER and unchanged. Private evidence: `closure-kernel-an` and
`normal-input-checks/host-fence-0617.log` in the physical-successor workspace.

## Derived load history lifecycle (11December06:17UTC)

Move new load attempts into their own active history stream, not unbounded root-level
files. Before dispatch, serialize samples, recover committed archives and enforce active
capacity/replay fences. Only a completed child with exit0, matching intent/effect/sample,
fsynced stdout/stderr and matching hashes can enter an archive. Preserve whether the
derived observation was CURRENT or UNAVAILABLE; successful exit is not availability.
Unknown, empty pre-intent, partial and legacy standalone records are not erased or
inferred completed. Partial terminal data refuses verification rather than authorizing replay.
Archive selection fits the encoded/raw byte bounds as well as the record-count bound;
large valid output cannot make every count-based rollover fail.

54 history checks pass306.21seconds, including20161 load records (the30-second seven-day
count plus one),10081 coordinator NOOP records, two/many rollovers, all four archive
SIGKILL boundaries, actual SQLite full, corrupted archive, partial terminal and altered
bindings.132 normal/history checks passed before the additional byte-bound/soak cases,
with2 installed-native skips. These are accelerated component checks, not whole-runtime
or seven-day production acceptance. No production clock, certificate TTL or expiry changes.
Evidence: `normal-input-checks/load-history-0608.log`, `load-history-0610.log` under the
private physical-successor workspace. Fresh an uses frozen dd8fe77a, not these later edits.
Its actual post-CLOSE receiver-profile refusal remains the next physical gate.

## Nested physical refusal diagnosis (11December05:58UTC)

am / `isolated-physical-closure-34fb11c43e5c402a`, source55df1e60, reaches actual closure,
capture/delivery and inactive apply, then readiness refuses before activation. Its original
records and stopped disks remain authoritative; no replay or retrospective acceptance.
The NL1 outbound journal proves successful RU status at05:40:00UTC followed by a failed
successor-observe request with retained transport.stderr and UNKNOWN_NO_REPLAY. The host
reported only CalledProcessError, obscuring the inner check. No signed observation arrived.
No NL2 RPC follows this refusal. On a network-disabled copy, actual UID readability,
load input execution and normal runtime import/key checks pass; these are diagnostics, not
physical-host admission. Initial diagnostic copy omissions are retained separately and
not attributed to the original failure.

Preserve bounded uppercase codes through the nested RPC and target failure boundaries.
Never expose arbitrary stderr/user data, convert a refusal into success, infer effect
absence, or change the original exception/journal UNKNOWN. This enables root-cause repair
in a fresh composition; it is not itself a receiver acceptance or a production change.
107 RPC/distributed regressions pass44.70seconds, including preservation of the original
exception, unknown request and private stderr, and rejection of non-code diagnostic text.
The first local invocation lacked the fixture machine-id and is retained as setup failure;
the corrected isolated environment supplies its own synthetic identity, never production's.
Private evidence: `physical-successor-20261210/closure-kernel-am`,
`normal-input-checks/am-runtime-diagnostic-0555.private.log` and the bounded test logs.

## Periodic startup provenance lifecycle (11December05:40UTC)

Previously every20/30/60second task left an independent *-start receipt outside the history
archive, including tasks that skipped dispatch for maintenance. Preserve runtime-identity
verification before dispatch, but put periodic process/runtime identity and business_replay=false
inside each durable operation intent. Coordinator/publication archival already retains these
bytes. API/signer live-start proofs and all historical standalone records remain unchanged;
no unresolved record is inferred settled or erased. Load intents carry the same provenance,
but their complete bounded archival remains outstanding.118target/history checks pass13.67s
(2native skips; the unchanged10081cycle test is not repeated);8focused checks pass2.07s,
including two real local history rollovers, retained provenance and pre-dispatch verification.
The independent physical am run uses its frozen55df1e60 inputs, not this subsequent change.
No production deployment, CLOSE, OWNER removal or public client change is made.

## Actual distributed interpreter boundary (11December05:29UTC)

Fresh al / `isolated-physical-closure-66d2695f0bb3f2d4`, source036fa244, completes the
entire36-step preflight in29.50seconds with70.72seconds remaining pending-input validity.
Actual closure, capture, independent delivery/verification and inactive apply complete.
Readiness reports OPERATION_COMPONENT_REFUSED:INPUT_BINDING before activation. Retain its
original intent and outcome; do not retry admission or reinterpret previous aj receipts.

Read-only extraction from the stopped al disk proves that its pinned `/usr/bin/python3.14`
is7,477,160bytes, SHA25652e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41.
`receiver_command` wrongly calls the2MiB document reader for this distributed-v2 executable.
The exact interpreter in an isolated pinned base image reproduces INPUT_BINDING and passes
the existing operational-file reader. Use that streaming64MiB-bounded SHA256/stat-stability
check plus executable ownership/mode checks. Do not widen document limits or skip hashes.
119target/operation tests pass17.86seconds;2installed-native tests remain for qualification.
Regression cases retain refusal for altered executable bytes and unsafe permissions.
Evidence: normal-input-checks/actual-receiver-executable-0528.log,
normal-input-checks/receiver-executable-0528.log and closure-kernel-al, all private/local.

Fresh exact production readbacks05:21:48/49UTC show five running services on both NL;
restart counts are unchanged, NL2load11historical. Free bytes35,062,919,168 /37,385,842,688;
free inodes3,038,020 /3,061,648. This does not replace traffic measurement. Existing renewal
and traffic findings remain unchanged; there was no production restart or deployment.
The existing07:10–08:05 observer remains armed. Older6229fd54 native,phase0,Android CI pass;
its Linux run is cancelled, not accepted. Latest candidate still needs applicable CI.

Bounded storage retention verifies all original ak disk bytes and template metadata, then
retires duplicate aj/ak native inputs205,422,748bytes. Seven exact superseded pre-input
Docker exports release1,402,142,390bytes while preserving complete templates, three full
disk CAS images per operation, checksums and the pinned base image. No uncertain state or
private evidence is discarded. Local receipts:retire-native-0517.log,retire-base-0518.log.

## Bounded independent preflight (11December05:19UTC)

Keep the complete source graph, every role/action-specific RPC check, original plan budget,
120second input TTL and45second pre-CLOSE headroom. Verify independent physical hosts with
at most3workers, one serial queue per host, instead of36serial network round trips. Finish
local namespace/import-context checks before creating workers. Exceptions are propagated;
other hosts' success cannot replace one failed check.70closure tests pass1.60seconds,
including an actual three-thread barrier proving cross-host overlap, same-host exclusion,
all unique checks and failure propagation. Full physical latency/readiness acceptance is
still pending; this is not a production deployment or permission to replay ak/aj.

## Settled RPC archival and safe pre-CLOSE refusal (11December05:16UTC)

Old History rejects a genuinely shaped COMMITTED cycle at HISTORY_ARCHIVE_PATH because
its signer RPC pairs are stored alongside, not beneath, that cycle. A root-owned replay
of the old implementation reproduces refusal without deleting sources. The archive now
accepts only exact settlement-listed SHA256-bound pairs, with matching request hash,
operation, effect and result/intent binding. Unrelated paths, missing pairs, mismatched
operations/effects and bytes refuse before commit or cleanup. Signer dispatch checks the
durable retired-cycle checkpoint before any business effect, including restored old files.
31 history checks pass, including10081accelerated cycles;14 focused binding/SIGKILL cases
pass1.56seconds and3dispatch/expired-history checks pass0.95seconds. The latter initially
refuse group-writable test sources; correcting extraction permissions resolves that fixture
error without changing runtime checks. Other recurring load/start streams remain a gate.

Physical ak / `isolated-physical-closure-0db18aa9ec306f0a`, sourceada2a377, preserves a
pre-CLOSE refusal PENDING_CHAT_INPUT_TOO_OLD_BEFORE_CLOSE. Actual complete preflight takes
63.17seconds (ai33.80,aj47.21); all three runs are distinct, not retries of an uncertain
operation. The unchanged120second validity and45second remaining-headroom gate stop this
run safely. No production modification; original aj readiness cause is still not asserted.
Private evidence: closure-kernel-ak and normal-input-checks/rpc-history-* under
physical-successor-20261210. Continue by bounding independent read-only preflight latency,
not by reducing checks or changing expiry.

## Production renewal and inactive readiness refusal (11December04:58UTC)

Actual scheduled operation `scheduled-1796964293-e9dc30252310e154` runs04:44:52–04:46:13UTC.
Strict04:48:21 readback proves COMMITTED, CLEANED onRU/NL1/NL2, no owners, common CRL/floor
27553 and new leaf/CRL validity until08:45:33UTC. Typed timer readback04:50:12 binds trigger
8699485577171µs to service start8699485581186µs and successful exit8699567204406µs,
invocationf02ccad086d14f60a691e5515a922cb6. This is natural issuance but still RU/OWNER-owned.
The first strict read refuses RENEWAL_WRITER_ACTIVE; the same observer later verifies
settled state without dispatching or repeating business work. Private0420 observer is
finished; the single0710observer is armed07:10–08:05UTC, before current08:45:33expiry.

24 bounded sequential traffic probes yield16PASS/8FAIL. Full post-renewal NL2/NL1 matrices
pass04:47:31/04:48:40 and repeat04:49:45/04:50:51UTC. Earlier HTTPS/reset failures and one
bootstrap descriptor rejection remain unexplained. NL1 challenge fails04:45:47 during the
barrier. Exact PID1-only event reads prove stopped intervals NL1
04:45:30.159459–04:46:01.809993, NL2 04:45:33.421031–04:46:04.022030UTC: simultaneous
process absence28.388962seconds, NOT a maximum user/API outage. Existing-connection
continuity is not measured. No manual service restart or production change is made.
Private evidence: renewal-watch-0420-verified.private.json, renewal-0444-timer-provenance.private.json,
renewal-0444-overlap.private.json and traffic-watch-0425 under mesh-migration-20261210.

Physical `isolated-physical-closure-7e52143550543f41` / aj at6229fd54 passes closure,
actual capture, independent delivery/verification and inactive apply. Runtime bind is
recorded; readiness then refuses before activation. Its original runtime intent and state
remain retained, not replayed. The old CLI hid all error detail and the read-only composer
did not retain subprocess output, so the exact cause is not yet asserted. Propagate only
bounded uppercase refusal codes, never arbitrary command/stderr/private input, and keep
read-only calls write-free.116 target/operation checks pass16.87seconds;2 installed-native
checks remain for full qualification. This diagnostic fix does not imply runtime acceptance.
Native workflow48714245728 at72c6262d succeeds; latest candidate CI remains outstanding.

## Typed timer observation (11December04:45UTC)

Bounded RU readback04:43:35UTC returns LastTriggerUSecMonotonic as a human-readable
timespan. The new physical acceptance previously assumed a numeric string. Read the
typed uint64 property using the same local system-D-Bus approach already used by the
installed renewal health checker. Malformed types, stale/manual triggers, wrong units,
changed invocations and failed/incomplete service exits still refuse acceptance.
42 root-owned input/resource tests pass0.90seconds. This is not a production timer change.
Private evidence: mesh-migration-20261210/scheduled-timer-0443.private.json and
physical-successor-20261210/normal-input-checks/timer-clock-root-0445.log.

## Capture RPC receipt provenance (11December04:37UTC)

Fresh `isolated-physical-closure-fc6f20f6935f5819` / ai on272d66c7 passes real PID1
namespace/load, unchanged input freshness, all closure phases, native retirement and
independent RU proof reads. Actual capture finishes with exit0. Canonical operation then
rejects OPERATION_COMPONENT_RECEIPT: the signed capture result omitted source_sha256.
This is not a capture rollback or proof of absent effects. Admission was not attempted;
all three guests stop and the original UNKNOWN/captured state remains retained.

Add the already-verified source hash to all capture RPC result envelopes, including
readback/recovery. The client now also requires that provenance in signed responses.
Do not retrofit old operation receipts: use fresh isolated operations only.67 root-owned
capture/operation checks pass12.68seconds; native full composition remains pending.
Private failure receipt: physical-successor-20261210/ai-capture-failure.private.json.
Source-only rollback is the preceding branch commit; production has not changed.

## Support exit observation race (11December04:34UTC)

Native workflow48711282329 at b0bcfc85 fails four checks: witness/recovery, predecessor
reclosure, stopped capture/resume and interrupted stop. The downloaded artifact digest is
cd788e2f97d63914eba08acfbe23017ff3d68bd43b25113776b79a7c575a42da. The common refusal is
OLD_RUNTIME_CHANGED during old-writer exit, not a reason to repeat unchanged CI.

A local real-process reproduction observes empty /proc cmdline while pidfd is not yet
readable, with unchanged PID/start/boot/cgroup (first attempt,0.015seconds). The receiver
already handles this Linux exit window. Apply the same bounded wait to support: never
accept an altered process identity and never infer clean exit from empty cmdline. The
original PID1 status, restart counter, empty cgroup and exact durable exit receipt remain
required.12 deterministic regression cases cover changed identity/command and nonzero exit.
Broader local collection is unavailable in the system environment (missing RNS) and the
renewal-only image (missing LXMF); neither attempt is reported as native acceptance.
Exact-candidate native CI is still required; this is not production deployment or migration.

Private evidence: physical-successor-20261210/native-ci-b0bcfc85. Production probes04:25–
04:32 include both full traffic passes and HTTPS failures on both gateways. Authentication
succeeds; DNS is not attempted on aborted HTTPS matrices. No outage duration or causal
link to renewal is established: the credential observer still sees the previous operation.
Preserve failed samples, bounded observation and the existing OWNER route unchanged.

## Physical pending input freshness (11December04:10UTC)

Follow-up04:22UTC: `isolated-physical-closure-d71d72a8a881d240` / ah passes actual PID1
namespace/load probes and stops BEFORE CLOSE on the unchanged45-second freshness gate.
Timed requests prove initial route connection spends32.68seconds in a complete closure
source-graph preflight, then canonical composition repeats that check (36.84seconds
including other gates). Route preparation now explicitly returns PREFLIGHT_PENDING; the
canonical composition retains the unchanged complete check for all36 steps and both actual
PID1 probes. Its plan-bound receipt is written only after these gates, and every closure
phase requires it. No freshness/TTL limit or security assertion is relaxed.41 focused
checks pass1.74s, including absent/changed/wrong preflight receipt rejection. The corrected
full composition is pending. Private logs: `closure-kernel-ah/run.log`, `result.json`,
`normal-input-checks/single-preflight-final-0422.log`. The earlier operation is not replayed.
At04:11:24 both NL production service sets are active with unchanged restart counts;
the04:20 bounded observer still reports the earlier genuine renewal. This is not new
traffic, a new scheduled renewal or autonomous control. No production changes.

`isolated-physical-closure-964b0ecb2b7889d4` / ag proves actual PID1 namespace and load
preflight and inactive normal-runtime staging on the independent NL1 kernel. It then
fails while releasing old accepted sessions: native chat exits1. Read-only retained-disk
inspection proves the original snapshot expires04:02:31UTC and release occurs04:03:08UTC.
The immutable native command validates the unchanged120-second membership lifetime and
deliberately emits no private error detail. This is a genuine stale test input, not a
sandbox defect or flaky failure. Partial old fences/effects and the failed result remain
retained; no admission/activation or production write occurred. Never replay this operation.

Move heavy actual gateway/profile/runtime staging before creation of short-lived closure
inputs. Bind its immutable maintenance inputs to the subsequently prepared host plan;
keep all signature, pin, PID1 and pre-CLOSE gates. Plan NL2 before NL1's chat input, with RU
still last because it binds all downstream proofs. A read-only pending-input gate requires
the unchanged membership validator and45seconds of remaining headroom before any closure.
It never changes expiry or accepts stale input. Private per-request observations now carry
timestamps to localize any remaining timing risk rather than infer it from exit codes.

34 focused input checks pass0.85s, including unchanged120-second TTL and stale/too-old
rejection;3 resource-bound checks pass0.11s. Physical qualification of the new ordering is
pending, not inferred from these tests. Production/OWNER and both bounded observers remain
unchanged. No application version changes. Source66efbdb6 is pushed and remote-verified;
the next candidate requires its own CI. Private evidence: `closure-kernel-ag/result.json`,
`ag-chat-timing.private.log`, `ag-native-membership-source.py`, `closure-retention-ag.log`,
`normal-input-checks/pending-input-0410.log` and `kernel-resources-0410.log`, under
`physical-successor-20261210`. Recovery is a fresh isolated operation, never reopening
the old partially fenced candidate or rewriting its history.

## Natural timer provenance (11December03:59UTC)

Inspection before the next physical operation identifies a false-acceptance risk:
activation directly started the coordinator and then its timer. `TriggeredBy` alone
describes the unit relationship and cannot prove that the first renewal was scheduled.
Activation now starts only the normal timer after required initial publications. It does
not alter credential validity, production clocks or timer cadence. Physical acceptance
requires the matching invocation to finish successfully and binds its monotonic start/exit
to the timer's actual nonzero, fresh LastTriggerUSecMonotonic and exact service target.
Manual, stale, future, mismatched and failed observations are rejected; a running cycle
remains pending. No existing UNKNOWN is replayed or relabeled.

92 focused target/input tests pass10.42s;2 installed-native checks are explicitly skipped
pending the actual physical run. An initial local test invocation omitted the required
fc-load account and failed3 setup-dependent checks; the corrected isolated environment
creates UID993/GID980 without changing those assertions. Both logs are retained under
`physical-successor-20261210/normal-input-checks/timer-provenance[-account]-0400.log`.
Previous `4c961fa511b76e915c6c2a12609f37d53365197f` is remote-verified; all four workflows
triggered at03:55UTC. New source needs its own CI. No production installation or application
version change. Rollback before admission is a fresh inactive candidate, never replay of
an attempted activation. Next: complete the independent-kernel composition.

## Physical load UID traversal (11December03:56UTC)

Fresh `isolated-physical-closure-8460e62aae4b2208` passes real restricted maintenance RPC,
then stops before CLOSE during load preflight. Read-only disk inspection finds the actual
Python3.14 executable root0755, but its three private parent directories root:root0700.
UID993/GID980 receives EACCES before execution. Preserve that failed operation and all
original disks with verified retention. No production write, admission or activation occurs.

The isolated installation grants only root:fc-load0710 directory traversal and0640 read
of the exact fixed venv configuration. It does not expose directory listings, databases,
keys or application files, change capabilities, or weaken sandbox/input validation.
20 input checks pass0.78s, including actual UID993/GID980/no-supplementary-groups execution
and denied access to private data/listings. The full physical/PID1 composition still needs
a fresh operation; a subprocess test is not its substitute. Rollback is confined to the
disposable isolated installation; working production remains untouched.

Native support CI omitted these fixture changes from its path filters. Both push and PR
filters now cover physical runtime/kernel/fixture inputs;39 unprivileged routing checks
pass0.90s. All four bc4 workflows succeed at03:45UTC. At that observation fc79 Android
succeeds, phase0/Linux run, native was absent. Exact-new-candidate CI remains mandatory.

Private evidence: `physical-successor-20261210/closure-kernel-af/result.json`, `run.log`,
`normal-input-checks/load-uid-0350.log`, `full-inputs-0355.log`, `ci-context-0347.log`
and `ci-state-0345.private.json`. No app version, published artifact or production policy
changes. Next: fresh physical composition with actual PID1 pre-CLOSE probes, normal API,
admission and natural issuance. Existing bounded production observers remain active.

## Physical publisher and PID1 preflight (11December03:40UTC)

Fresh `isolated-physical-closure-8bd587700eae73fc` passes actual restricted maintenance
RPC to both independent gateway hosts and rejects unadmitted mutation. No remote PID or
shared filesystem is used. It stops before CLOSE at the legacy paid archive's uid1000,
mode0664: those are its expected old-writer permissions, not suitable successor executable
inputs. Stage the exact accepted archive bytes from the hash-pinned source capsule into a
separate root-owned0600 file. Never change the legacy archive or relax input validation.
19 input regressions pass0.68s, including unchanged predecessor metadata and tamper refusal.
The intermediate bytes-to-JSON staging error is reproduced and corrected; its failed test
log remains private. No business action is replayed.

The physical composition also installs only its scoped new units, keeps them inactive,
and reuses the existing native PID1 namespace/load probe and provenance checker before
CLOSE. A successful stage-only subprocess is not proof of systemd sandbox executability.
These integrated probes and complete admission/API/scheduled issuance are still pending
on the corrected fresh operation, not declared PASS from component tests.

Private evidence: `physical-successor-20261210/closure-kernel-ae/result.json`, `run.log`,
`normal-input-checks/paid-staging-0336.log` (failed intermediate test) and
`normal-input-checks/paid-staging-0340.log` (19passed). Previous bc4 Linux/native/Android CI
succeeds at03:32; its phase0 is still running. All four 2d04 workflows are running at that
observation. New source needs exact-candidate CI; no code is deployed to production.

Keep the sole existing credential observer04:20–05:20UTC. A distinct traffic-only observer
is live, bounded04:25–05:05UTC, at most24 alternating sequential probes with the existing
test identity, per-container memory/task/time limits and no renewal dispatch, route edits
or service restart. It serializes through the traffic lock and retains failures. Its
observations cannot establish existing-connection continuity or a simultaneous-outage
upper bound. No future traffic or renewal result is claimed.

## Physical composition checkpoint (11December03:30UTC)

Source integration joins the existing six-domain closure, restricted source capture,
independent delivery/inactive apply and separate successor admission on explicit physical
RU/NL1/NL2 participants. The NL1 proof reader retains original sealed source proofs and
the existing bounded clock-skew rules. It does not substitute synthetic CLOSED receipts.
The fixture stages the real normal API, signer, restricted maintenance, publishers and load
services before CLOSE. New acceptance waits for an actual coordinator timer invocation,
COMMITTED transaction, independent per-host CLEANED archives/no owner, consistent CRL/floor
and existing-identity HTTPS from RU to NL1 with certificate/IP SAN validation. Those complete
stages remain **NOT_RUN** until the fresh independent-host execution proves them.

Attempt `isolated-physical-closure-0a0f13f072d7a244` prepares both actual gateways, then stops
before CLOSE at maintenance construction. A networkless read-only disk snapshot reproduces
`ModuleNotFoundError: control.friends.profile_store`: the HTTP archive lacks this module.
Use the already accepted separately pinned maintenance archive instead. Preserve the failed
operation unchanged. Native construction refusals now expose only a bounded uppercase cause,
never become successful RPC receipts, never trigger automatic replay and retain UNKNOWN.
Four rejection regressions cover nonzero exit, UNKNOWN, inconsistent zero exit and private
path rejection.283 focused checks pass40.91s;17 input/archive checks pass0.68s.

Private evidence: `physical-successor-20261210/closure-kernel-ad`,
`diagnostic-ad-node-0317.log`, `normal-input-checks/composition-0325.log`,
`normal-input-checks/physical-acceptance-0327.log`. Full original ad disk bytes are retained
in SHA-verified chunk manifests, including private state and UNKNOWN. The template is archived
with owner/mode/xattrs comparison; an earlier full-disk restoration was independently hashed.
No production writes, service restarts, app releases or identity resets occurred. Rollback is
source-only; failed isolated operation evidence is retained, not replayed. At03:28:24UTC both
NL hosts' five selected services run with unchanged restart counts. This is not fresh traffic.
Keep RU/OWNER and the sole04:20–05:20 observer. No laptop-independent acceptance follows.

## CI context and clean-exit gates (11December03:07UTC)

Source9301bb837b131f66a432eb8391fb952af1434260 remains unaccepted. Android48697250009
succeeds. Linux48697249857 and phase048697249856 fail
`test_physical_receiver_uses_its_own_pinned_interpreter`: its root-owned immutable input
check correctly rejects unprivileged test files with INPUT_BINDING. Phase0 failover's
Docker build hits the same assertion, not a registry outage. The exact test/assertions
move to the explicit root-owned maintenance fixture; runtime validation is unchanged.

Native48697250003 records62 passes and one setup error at
`test_remote_restart_does_not_authorize_old_ticket_or_new_writer[True]`:
CLEAN_EXIT_OR_NEW_BOOT_REQUIRED. The fixture waited for MainPID=0 alone. The replacement
wait checks MainPID, exact accepted ExecMainPID, ExecMainCode=1 and ExecMainStatus=0 in
one bounded read; timeout preserves observed fields and fails. It never signals again,
changes the production absence gate, rewrites acceptance or authorizes a dirty exit.
The original log lacks the conflicting fields, so its precise exit outcome is unknown;
new native CI is required, not an unchanged retry or a claim that the test was flaky.

Local checks:313 pass in the combined root/runtime selection; one CI inventory test was
invoked in the wrong UID context. The complete CI helper selection then passes38/38 as
an unprivileged user. Four new clean-exit wait regressions pass with the pinned messenger
lockfile: premature PID disappearance, wrong PID, signal death and nonzero exit.
Evidence stays private under physical-successor-20261210/ci-9301 and normal-input-checks.
No installed version, public artifact, production service, policy or user state changes.
Rollback is a normal source revert only; no production rollback is applicable.

Concurrent integration is unfinished, not part of this CI correction's acceptance.
Physical ac stops before CLOSE at HOST_RPC_PIN_OWNER: readonly image inspection finds
`/opt/apps/family_connect` UID1000/mode0775. Runtime trust checks are not weakened;
isolated packaging must provide a root-controlled ancestor. Its original operation and
full private disk bytes remain preserved without replay. Production02:51 service reads
are healthy, but real traffic remains the02:11/02:12 fallback-bootstrap checks and the
latest real scheduled renewal remains scheduled-1796954388-3c144a30089ab66f.

NEXT: full physical admission/API/scheduler/natural renewal, exact candidate CI and all
production gates. Keep OWNER and the single04:20–05:20 observer; no production CLOSE.

## Signed physical maintenance (11December02:20UTC)

`mesh_successor_maintenance.py` removes the gateway renewal receiver's dependence on
another host's PID, cycle files or namespace. Each host pins its own policy/interpreter,
native Node/archive/locator and durable host admission. Mutating requests require a signed
cycle scoped to that role, machine, generation, transfer, admission, runtime, effect,
snapshot and exact request hash. The existing native transaction journal still decides
operation ownership/idempotency/recovery; the wrapper never automatically repeats a call.
Local boot requalification and old-writer fences remain mandatory. No signer issuance key
is sent to gateway roles. The existing bounded readback grace is not a new mutation grant.

The NL1 distributed controller signs only its actual admitted cycle. The coordinator uses
the physical route without unsigned/legacy fallback; normal-target invocation respects the
receiver's independently pinned interpreter.268 root/runtime checks pass45.01seconds,
covering actual subprocess boundaries, timeout cleanup, response loss without replay,
source/policy tampering, stale boot/admission, request rebinding, expiry and runner routing.
The first local run lacked fc-load and SSH fixtures; restoring those exact prerequisites
produced182 passes, then the expanded268-pass selection. Assertions were not relaxed.

This is source qualification, not full physical composition or deployment. Separate
successor fixture preparation is unfinished. NEXT joins actual canonical exclusive admission,
normal API/signer/scheduler and natural renewal on the independent hosts. Previous source
2aa535e9 has phase048693477946/Linux48693477949/native48693477999/Android48693477956 SUCCESS;
new executable source needs its own CI. Production remains unchanged; rollback is leaving
the currently installed services untouched, not reinstalling a historical authority DB.

Natural production renewal `scheduled-1796954388-3c144a30089ab66f` is strictly verified
02:03:21UTC: COMMITTED, all three CLEANED, no owners, CRL/floor27552, leaf/CRL through06:00:32.
Existing-identity NL1/NL2 post-renewal matrices pass02:11:38/02:12:18, with fallback bootstrap,
not normal API acceptance. During-renewal continuity is unmeasured for this new cycle; the
previous30.624806-second simultaneous unit-stop overlap remains an unresolved issue.
The previous observer exits normally; one bounded observer (PID647061) waits04:20–05:20UTC.
OWNER remains mandatory through its unchanged14December12:02:48 lease. No autonomy claim.

## Physical source capture RPC (11December01:50UTC)

`scripts/mesh_capture_rpc.py` replaces administrative source capture with a root-pinned,
operation-bound RU handler and independent NL1 client. Separate machine/role identities,
source boot, generation, expiry, interpreter/source/dependencies and the immutable capture
template are checked. The endpoint exposes only capture, exact result reconciliation and
read-only capture state; it cannot activate authority or accept caller-selected files.
The canonical transfer executor accepts this component and probes its real restricted RPC
before the first CLOSE. Existing local capture remains compatible.

Capture intent is durable before state copying. A repeated request never captures again;
an uncertain outcome is independently reconciled against the sealed original state. A
complete capture after handler death can settle its original RPC owner through signed
reconciliation, without repeating the business action. Partial or inconsistent evidence
stays UNKNOWN.142 focused checks pass33.19seconds, including SIGKILL, disk exhaustion,
corruption, stale bindings, response loss, pre-CLOSE refusal and canonical inactive apply.

Fresh `isolated-physical-closure-b2c2e93d24c31665` passes234.459seconds on three independent
KVM kernels/disks, with all1015 source hashes matching. NL1 qualifies the source endpoint
before CLOSE, then invokes capture after the actual six-domain closures. RU's administrative
step only configures the read-only export of that already sealed capture. NL1 independently
receives/verifies/applies it inactive. Existing activated identity and original UNKNOWN
remain intact; all three real reboots preserve old-writer fences. Production writes:0.

The preceding z attempt failed before witness/CLOSE because a fixture-local import shadowed
the existing executor. The alias is corrected and a symbol-binding regression added. The
failed operation is retained, not replayed or relabelled. Private evidence is
`physical-successor-20261210/closure-kernel-aa/result.json`; full images/template undergo
content/metadata-verified compression before raw duplicates are retired. Completed old
source-copy packs are also verified and compacted; no keys, databases or UNKNOWN evidence
are discarded or published.

This is not exclusive admission, normal API/signer/scheduler or natural credential issuance
acceptance. Those are the next joined stages, not permission for production CLOSE. OWNER
and production services remain unchanged. The sole01:35–02:35 observer remains active;
the last verified genuine production renewal is still23:14 with expiry03:15:13UTC.
16a51bce Linux/Android CI succeeds; its phase0 is pending. New executable source requires
its own applicable CI. No public client versions or deployment versions change.

## Physical capture, delivery and inactive apply (11December01:19UTC)

`isolated-physical-closure-02249f87913f36eb` passes268.971seconds on three independent
KVM kernels/disks, without shared filesystem or production writes. All1014 installed source
hashes match the working candidate. Before CLOSE, the actual installed isolated registry is
migrated in place, preserving its inode; an actual device activation and diagnostic request
populate it. Closed-world preflight checks four SQLite schemas and all27 registry tables.

After the actual six-domain retirement proofs, RU performs the real whole-state capture.
NL1 independently downloads its sealed inventory through the restricted signed SSH RPC,
verifies it and applies it inactive. Existing device/public/WireGuard identity and unrevoked
activation records match exactly. Generated isolated signer-key bytes arrive only at NL1;
this key is not a complete issuer/CRL runtime or proof of credential issuance. The original
HTTP UNKNOWN marker remains present. Response-loss readback does not repeat business work;
all three actual reboots preserve old-writer fences and fail closed for stale paid leases.

Private evidence: `physical-successor-20261210/closure-kernel-y/result.json` under LinuxData.
Full images and template are being compressed with content/metadata verification before
retiring raw duplicates; they are not published. Preparation failures v/w/x remain retained:
truncated historical input tar, missing old application module, and a duplicate database
initialization, respectively. All occurred before CLOSE. Input packages are reconstructed
only from previously pinned retained bytes; candidate API migrations use the preserved DB.

This composition still invokes source capture through the isolated administrative controller;
it proves real restricted data RPC, not the complete canonical transfer/admission executor.
Exclusive admission, normal API/signer/scheduler and natural scheduled issuance are NOT_RUN.
NEXT joins these stages, not another unchanged closure-only run. Production remains unchanged;
bounded01:15:26UTC checks find all five selected services running on each NL with unchanged
restart counts. This is not a fresh traffic or renewal PASS. Keep the existing OWNER route
and single01:35–02:35 credential observer. No production rollback/deployment is needed here.

## Bounded authenticated snapshot delivery (11December01:03UTC)

`scripts/mesh_capture_delivery.py` exports only the sealed v2 capture inventory from RU
to the configured physical NL1 identity. Dedicated pinned host RPC profiles expose only
`capture-info` and `capture-chunk`, never generic file access or business mutations. Original
operation expiry, generation, source boot, both machine/role identities, plan and capture
hashes stay bound.128KiB chunks fit the existing signed-observation limit; the total is
bounded512MiB/100016 objects with a64MiB free-space reserve. No private signer bytes go to NL2.

The NL1 reader independently verifies complete hashes, metadata, all six proofs, SQLite
logical state and original UNKNOWN inventory using the existing whole-state verifier.
It refuses active/apply-root overlap and changed existing output. Durable prepared files
resume only matching byte prefixes; response loss, partial writes, SIGKILL and injected
fsync ENOSPC do not authorize any business replay. Corruption stays retained and refused.
Atomic delivery checkpoints publish only after verification; apply/admission remain separate.

39 focused delivery tests and1 explicit root-routing check pass13.54seconds. The broader
selection initially passes171 and fails4 solely because its private source tar omitted
`ru-state-projection-v1.json`; after restoring that required input, all4 pass alongside the
then31 delivery tests (35 passed12.79seconds). This is split local evidence, not new-SHA CI.
The source-host tests execute actual pinned callback subprocesses and authenticated RPC
receipts; unit snapshot proofs remain synthetic and cannot prove physical full transfer.

Physical capture integration is in progress. One historical NL source tar is truncated and
refused before operation creation; a code-only replacement is assembled from the retained
u inputs only after checking every canonical native hash. A later fresh kernel preparation
refuses an incomplete seed import graph before CLOSE; its disks/results stay retained.
The exact complete private runtime and candidate API seed then pass a bounded disconnected
container preflight. This is not a full kernel transfer/admission result.

bb02 CI now succeeds: phase048681964180, Linux48681964183, Android48681964102 and
native-support48681964176. Production remains unchanged:00:55:25/26UTC bounded checks find
the five selected NL services active/running, restart counters unchanged. OWNER and the
single01:35–02:35 observer remain required. No new traffic, renewal or autonomy PASS is claimed.

## Six physical closure domains, persistent cohort fences (11December00:28UTC)

Fresh `isolated-physical-closure-2f4736c634c7e5e1` / `closure-kernel-u` passes178.629seconds
on three independent KVM kernels/disks. All1002 snapshotted source files matched the checkout
after execution. The only subsequent non-runtime change routes the new privileged regression
file into explicit CI root context, rather than silently skipping it as an unprivileged test.

The actual composition verifies36 configured steps:5 witness preparations,14 fence/preparation
steps,8 retirements,3 settlements and6 attestations. Independent RU-owned proof-only RPC reads
match five non-HTTP sealed proofs, deny business actions, and do not share the NL1 controller
key. HTTP's real proof preserves its one historical UNKNOWN. Actual native/PAM/chat writes
settle; paid-watch and persistent mailbox state survive. Lost response is reconciled without
repeating retirement. All three guests actually reboot with permanent old-entry/unit fences;
old-boot paid leases fail closed. No synthetic CLOSED receipt is used.

The RU cohort uses actual serializer/runtime sources, PID1 units, process census, sender
retirement, static source closure and coordinator fencing. A held serializer callback exits
after closure and its real finally block cannot restart the directory timer. All eight old
sender/coordinator service/timer entry points and static/launcher files remain closed after
reboot. This callback issues no credentials; the sender accepted-operation count is0.
Neither this test nor its ordinary unit checks replace full capture/admission/API/scheduler,
natural scheduled renewal, canonical writer transfer or production traffic acceptance.

Failed q(d7cba88635b1ee11),r(11f1f7efa88f3062),s(12adc25d40568ef6) and
t(ffd355e63655104b) remain preserved without replay. Corrections establish the durable cohort
plan before qualification, share exact witness-first local/global ordering, separate processing
time from proof freshness, and pass the retained static-close binding to HTTP read-only
inspection. Timer PID absence is distinguished from a missing service PID; active units,
queued jobs and absent permanent fences still fail.259 focused regressions pass9.15seconds;
4 CI-routing/workflow regressions pass0.40seconds. Physical evidence stays private under
`physical-successor-20261210/closure-kernel-u`; test logs are in its sibling `cohort-checks`.

Production receives no writes/restarts. Bounded NL1/NL2 checks00:27:20/21UTC find bootstrap,
AWG,TCP,paid-watch and load active/running/result-success, with restart counts unchanged
(NL2 load11, other selected units0). This is not fresh traffic. The single01:35–02:35 observer
remains armed for the next genuine renewal; OWNER dependence and the14December deadline remain.

Completed q/r/s/t private images and source templates are retained with decompressed content
checks; only verified regenerable base OS exports were retired. Older run-b through run-g
images were compressed with full original-image SHA verification, not deleted as evidence.
New exact-candidate CI is still required. Next work is the complete distributed state capture,
independent delivery/inactive apply and exclusive normal-runtime admission, not production CLOSE.

## Recursive physical proof processing bound (11December00:07UTC)

New three-kernel `isolated-physical-closure-12adc25d40568ef6` / `closure-kernel-s` passes
the36 configured steps:5 witness preparations,14 fence/preparation steps,8 retirements,
3 settlements and6 attestations. It then fails delivery with `RPC_CLOSURE_CLOCK_WINDOW`.
The cohort readback recursively checks four participant proofs through authenticated RPC;
the reader incorrectly used its five-second clock-skew allowance for all processing too.
This operation stays FAIL, with original proofs/receipts/fences and complete private disks;
no admission, replay, production write or successful whole-transfer claim is implied.

The fix uses at most the already-existing90-second signed request lifetime for readback,
also bounded by the original operation budget. Five-second observation freshness and clock
skew remain unchanged. The nonce-bound response, machine/boot/generation identity, immutable
proof bytes and post-response wall-clock rollback checks remain mandatory. No TTL or grant
is extended. Tests with6/20-second processing reproduce the exact old error;197 selected
tests pass8.49seconds after the fix, including stale, excessive duration, rollback and skew
refusals. Private checks:physical-successor-20261210/cohort-checks/rpc-clock-before-exact.log
and rpc-clock-fixed.log. Full physical acceptance is pending a fresh operation.

CI deadline correction2286ddc64463d3c10a7d482779085ad4f4d7d9db is pushed and remote-verified;
Android48677443975 succeeds, phase048677443973/Linux48677444035 remain pending. Production
receives no changes. Bounded NL1 TLS readback00:03:09UTC confirms the timer ran00:02:41–42
with success and unchanged certificate fingerprint/expiry17December03:03:41UTC/IP SAN;
next timer11December12:11:57UTC. This does not prove a new renewal or normal API reload.

## Verified Linux CI deadline failure (23:52UTC)

For `e73163af103af2336f8e6f0e2178d1ab72928656`, phase048671536609 passes; Linux run
48671536503/job149598765759 fails with GitHub's explicit annotation:
`The action 'Protocol, crash recovery, arbiter and packaging regression' has timed out after 25 minutes.`
The step spans23:24:52–23:50:00UTC. Artifact16467664990, SHA256
`1db1b10ca66e3437c955109ac0bbd7a7d7ab1bc332d2764587ec9f6339a3fd80`, binds the same SHA:
standard12612/root1009/snapshot31498/native314370 contexts all return0, complete context
coverage passes, and command/tee/console pipeline statuses are all0. Failure/error ID lists
are empty. This does not turn the failed workflow into PASS or qualify its skipped later
rendering/packaging stages.

Both identical full-context workflow steps receive a bounded35-minute allowance, leaving
roughly ten minutes beyond the measured runtime. The Linux job remains bounded60minutes.
No assertion, context, required fixture, exit-code propagation or release gate is removed.
This changes CI scheduling only, not production credential TTLs, RPC deadlines or history
limits. New-SHA workflows must still pass; no unchanged-run retries substitute for acceptance.
Focused workflow/source regressions pass:3 tests,8 deselected,0.57seconds in the offline
read-only checkout container. Index source-policy verification reports4857 entries,0 blocked.

Physical cohort integration is separately in progress; the failed isolated operations are
retained and not replayed. Production receives no writes/restarts. Exact five-service readbacks
at23:49:15UTC NL1/23:49:18UTC NL2 are active/running/result-success; NL2 load retains its11
historical restarts, all other selected counters0. This is not fresh traffic or renewal proof.

## Five physical closure domains and independent RU reader (23:19UTC)

Fresh `isolated-physical-closure-424f07d4ff8dfb46` / `closure-kernel-p` passes137.097seconds
on three independent KVM kernels/disks.28 preflights precede four witness preparations,
11 fence/preparation steps, eight real retirements and five final attestations (HTTP,
RU/NL1/NL2/chat). The mailbox runs as its own nonroot service on a persistent private ext4
volume with freshly generated identity and real pinned RNS/LXMF runtime. Accepted PAM
membership publication completes before retirement. Three reboots preserve mailbox volume,
member bytes, identity-backed runtime and old publication entry fences. HTTP's historical
UNKNOWN remains unchanged. Lost responses use signed result readback, not another action.

RU independently reads the four downstream proofs using its own fresh observer signing
and SSH keys. End-to-end pinned SSH reaches NL1 and NL2 through isolated routed links;
no shared filesystem, foreign PID or NL1 private controller key is used. Delivered hashes
match the NL1 controller's independent observations. Attempts to execute a business action
through each observation endpoint are rejected. This is NOT cohort/full capture/admission,
normal scheduler/API or production authority transfer; those remain the single NEXT.

The QEMU disk backend now uses a dedicated thread pool bounded1–4 instead of an implicit
large default. The outer160-task limit remains. A live retirement sample reports37 peak
tasks and zero limit events. All guests finish, unlike retained operation9926a263d6cd177e.
205 closure tests pass5.48s;81 generic RPC/resource tests pass94.93s. An initial extra-suite
attempt lacks `/etc/machine-id` in the disposable test image (209 passes/77 setup errors);
the corrected container supplies its own isolated machine identity, without changing tests.
Tested source hashes match the working fixture/runtime. No private inputs or keys enter Git.

Natural production operation `scheduled-1796944481-225d5b4579332b8c` is strictly
COMMITTED/CLEANED/no owners on all three nodes at23:16:21UTC, floor27551. Leaf/CRL expiry
is11December03:15:13UTC; next due~01:45:13. Directories extend to03:15:44/46. The five selected
services on each NL are active at23:17:28/29; actual post-renewal matrices pass on both NL.
Both gateways nevertheless stop during the offline barrier: PID1 intervals overlap30.624806s,
and both fresh connection samples fail during it. No zero-downtime or autonomy claim follows.
The completed credential observer is replaced by one finite01:35–02:35 observer under the
same lock; the current traffic observer remains finite. No development production mutation
occurs. Source-only rollback is an ordinary revert; production remains on RU/OWNER.

Private evidence: `physical-successor-20261210/closure-kernel-p`, `http-cli/resources-identity.log`,
`mesh-migration-20261210/renewal-watch-2250-verified.private.json`, `traffic-watch-2312`,
`services-2317-*.private.json` and `pid1-renewal-2315-*.private.json`. Failed operations remain
retained; stopped disks are compressed with decompressed checksums and metadata verification.

## Independent participant proof-only delegation (23:10UTC)

The old-writer cohort on RU must read NL proofs without holding NL1's controller private
key. A pinned host-local `proof_observers` mapping now grants an inventoried machine only
explicit local proof roles. Separate generated RPC profiles have no business actions or
closure-step preflight. Existing transport key authentication and exact target/boot/generation,
operation expiry, source graph, fresh observation and sealed-proof checks remain enforced.
The existing controller path is unchanged. Editing a grant after an effect invalidates the
old intent binding rather than authorizing replay.205 targeted checks pass5.48seconds,
including20 delegation checks. Physical cross-host composition remains to be demonstrated.

No deployment or production CLOSE occurs. Source rollback is an ordinary revert; existing
production is unaffected. `isolated-physical-closure-9926a263d6cd177e` is retained after QEMU
reports `qemu_thread_create: Resource temporarily unavailable`; the disposable harness has
a160-task limit, and its disk thread pools were unbounded by fixture configuration. The
correction will bound those pools instead of removing the process limit. No old uncertain
operation is repeated. The previous stopped disks remain checksum-verified compressed;
nine regenerable base-OS exports only are removed (1,967,233,579bytes), preserving complete
host disks, source templates and private operation evidence.

The22:57 observer terminates with six full passes and two authenticated/no-data failures.
Those precede any new renewal transaction and their cause is unverified. RU's22:59:40 timer
finishes before the due threshold (NOOP). A later finite23:12–23:28 traffic observer is armed
only after the previous observer terminates and the same exclusive lock becomes available.
The credential observer remains the original22:50–23:50 process. No future PASS is claimed.

## Mailbox verifier preflight dependency correction (23:00UTC)

Physical operation `isolated-physical-closure-8ab3289562bc843e` executes the real isolated
mailbox service on persistent storage, accepts its PAM membership publication, and retires
the old publication entrypoint. Chat proof attestation then becomes UNKNOWN because the
host-installed closure source graph omitted `messenger.membership`. Offline read-only disk
inspection confirms the expected published bytes and lock binding, but the verifier import
is missing. No result is rewritten and this operation is not replayed.

`mesh_closure_host.SOURCES` now pins `messenger/__init__.py` and `messenger/membership.py`.
Bootstrap rejects either missing or tampered dependency before any closure effect. The
185 host/RPC/proof/HTTP regressions pass4.94seconds in a root-owned private fixture. A fresh
physical composition must still prove the correction; the isolated mailbox fixture remains
in progress and production receives no deployment, restart or CLOSE.

Source rollback is an ordinary revert only; no production rollback is needed. Retained
private evidence lives under `physical-successor-20261210/closure-kernel-n` and
`physical-successor-20261210/http-cli/import-fix.log`. The stopped kernel disks are being
compressed with decompressed checksums and metadata verification, not discarded. No private
state or captured runtime archive is committed. NL1's22:58 traffic sample passes the full
authentication/4HTTPS/3DNS/expected-egress matrix; bounded observers remain live for the
next natural renewal. That pending cycle is not a PASS.

## Four actual physical closure domains (22:41UTC)

Fresh `isolated-physical-closure-d6fc4bc7cf14be65` / `closure-kernel-m` passes123.703seconds.
The source snapshot matches the tested files. Three independent KVM kernels/disks execute23
restricted preflights, real PID1/PAM/native writer draining, actual old HTTP service retirement,
and four authenticated proof deliveries (HTTP plus RU/NL1/NL2). HTTP retains one historical
UNKNOWN marker; neither the proof endpoint nor replay/readback settles it. Response loss uses
the retained signed result, not a second business request. All three guests reboot; old units
and entrypoints remain fenced. An attempted HTTP unit start is rejected by its durable
condition both before and after reboot, with the original pending inventory still intact.

This remains a four-domain component, not complete six-proof capture/admission, normal API,
signer/scheduler or production transfer. Cohort/chat and the complete composition are NEXT.
Neither the earlier failed k/l operation nor isolated1832 is replayed or relabeled. The fixture
installs only exact pinned retained code/runtime into guarded disposable kernels, initializes
fresh data and preserves original metadata; no production DB, signer key or user identity is
copied. The physical strict-store/runtime initialization check is retained separately.

4a020ce2 is pushed/remote-verified. No production modification/restart occurs. The original
22:50 renewal observer and separate22:57–23:12 traffic-only window are live, not future PASSes.
Storage cleanup retains complete per-host disks, original failures, private state and source
templates while removing ten regenerable base exports (2,426,290,906 bytes; private checksum
receipt `retired-base-exports.json`). Closed k/l images are compressed with decompressed hash
checks; l's template is independently metadata/content-verified after interrupted compression.
Source-only rollback remains available before any installation; production CLOSE stays gated.

## Physical HTTP CLI boundary (22:36UTC)

New separate-kernel operation `isolated-physical-closure-1a89612d5ee882b9` executes actual
HTTP retirement and attestation, but restricted proof delivery fails because the child CLI
omits `http` from its role choices. A regression through `main()` reproduces argparse exit2;
the fix takes choices from the existing authenticated six-role map, leaving ownership,
source, boot, operation, sealed-result and UNKNOWN checks unchanged.181 targeted checks pass
5.59seconds (`physical-successor-20261210/http-cli/after-complete.log`). Initial local test
environment errors are retained separately; the actual before-fix receipt is `before-rooted.log`.
The physical operation is retained, not rerun or relabeled PASS. A fresh operation must qualify
the corrected boundary; physical cohort/chat/full capture/admission remain open.

The fixture now uses pinned retained code/runtime only, fresh disposable databases and an
UNKNOWN marker, not production user state. Its first setup failure was a fixture installer
attempting to pin legacy group-writable metadata as already hardened; the strict-store check
now verifies all captured code hashes and metadata without weakening runtime readers. Fixture
integration remains uncommitted pending its new physical result. No production service was
changed or restarted.22:16:10/11UTC bounded readback has the five selected units active on both
NLs, not a new traffic PASS; NL2 load restart count11 is unchanged. The original22:50 observer
is live, not duplicated.8f99e9f6 is pushed/remote-verified; its Android CI passes while other
required jobs are pending. Rollback is source-only before deployment; no authority transfer.

## Admission clock consistency (22:12UTC)

The authenticated remote proof reader already bounds independent clocks; admission no longer
adds a contradictory same-clock lower bound for explicitly RPC-delivered proofs. Local proofs
still require observation after the local request. Future, stale, wrong source/identity and
incomplete closure remain refused; the total configured five-second gate now uses monotonic
elapsed time.156 admission/transfer/domain checks pass39.16s (`admission-clock/result-c.log`).
Initial test-fixture errors (unloaded plan and global clock replacement) are retained and fixed,
not weakened assertions. cd7998c0 is pushed/remote-verified; its Android CI is SUCCESS,
phase0/Linux pending. No production writes or admission; rollback is source-only before install.
NEXT is complete physical composition, not another unchanged native three-proof run.

## Actual three-host domain proof delivery (22:06UTC)

`isolated-physical-closure-485c2dd2d8785eaf` / `closure-kernel-j` passes119.675seconds.
Independent KVM kernels/disks for RU/NL1/NL2 execute21 real restricted preflights, prepare
actual PID1 job witnesses before closure, drain accepted local and authenticated PAM native
registrations, preserve paid-watch and produce three real sealed CLOSED proofs. NL1 obtains
each original proof and fresh live verification through the authenticated restricted RPC,
without a shared filesystem, foreign PID or /proc access. Retained response-loss evidence
is recovered by signed readback, not another business request. All three guest reboots retain
the permanent old-entry/unit fences and correctly deny stale boot-bound paid leases.

This is not canonical six-proof capture/admission: HTTP/cohort/chat, full state, normal API,
signer/scheduler and production gates remain. The native three-proof component need not be
repeated unchanged. Earlier h refused invalid endpoint naming before closure; i completed
real attestations but lacked its local delivery destination. Both operations are retained,
not relabeled or replayed; j provisions the private destination before any remote mutation.

HTTP now has an explicit local `attest` step after retirement in the pinned sequence. It
rechecks the actual completed retirement, seals the exact proof once, refuses replacement
of changed sealed bytes, and offers a read-only host observation only after the matching
durable intent/result. Existing static-close, UNKNOWN inventory, source and fresh domain
checks remain; a caller cannot select a path or settle historical pending work.187 regressions
pass5.39s in `http-host-proof/result-b.log`; the first test-fixture import error is retained.
These unit fixtures do not claim physical HTTP admission. Full executable CI remains required.

No production writes/restarts/CLOSE or OWNER withdrawal. 23237694 is pushed and remote-verified;
rollback is source-only before installation. The existing22:50–23:50 observer is not duplicated.
NEXT: physical HTTP/cohort/chat plus complete canonical transfer/API/scheduler composition.

## Executable RPC names and CI mount boundary (22:01UTC)

Actual physical proof preparation refuses `closure-proof-nl2` under the existing RPC name
grammar. Fixed role mapping uses nl-one/nl-two; the grammar is not widened. A regression
constructs the real Host for every ordinary proof role. The failed operation remains retained
as `closure-kernel-h`; the next operation uses fresh state, not a replay.

CI50cf phase0 run48651937191 tests job fails before root collection: its copied interpreter
cannot execute beneath /run (EACCES). An isolated noexec /run reproduces that exact error
despite root ownership and0755 mode. CI staging and native test directories now use private
temporary directories in /var/lib, checking root-only ownership/write policy and ST_NOEXEC
before use; no remount, chmod of shared paths or relaxation of runtime pins is performed.
Actual interpreter copying/execution and RPC/domain checks pass177 tests100.91seconds with
/run still mounted noexec. Local context tests pass35; the remaining dependency-specific
context check passes separately in the prepared control/identity environment. The bare host
Python lacks RNS, which is not a product failure. No unchanged workflow reruns are used.

Evidence: `physical-successor-20261210/proof-names-noexec/{result-b,context}.log`,
`ci-noexec-before.log`, private downloaded CI50cf full log. Full new-candidate CI is still
required. b381398f is pushed and remote-verified. Production is unchanged; rollback is a
source revert before deployment. NEXT remains physical canonical composition, not admission.

## Completed local attestation proof RPC (21:47UTC)

The host-local closure runner now creates fixed read-only proof observation profiles for
its own explicitly configured roles. The remote peer cannot choose a path, namespace,
foreign role or payload. An attestation must be part of the pinned local sequence; its
original durable intent and successful exact result must exist, and its result must equal
the retained sealed proof. That proof's exact bytes are pinned before the existing domain
observer independently rechecks the live gate, producer, machine/boot and deadline state.
Authorization retains controller/generation/configuration/boot checks. Missing or uncertain
completion is not converted into CLOSED and never triggers another business action.

`physical-successor-20261210/host-proof-b.log`:222 regressions pass45.32seconds, including
foreign role, caller payload/path, old boot/generation, missing intent/result, changed effect,
changed sealed bytes and unresolved gate effects. The first unit-fixture attempt omitted
its required source field and is retained; the field was supplied, not bypassed. Native
three-kernel step acceptance remains separately scoped; actual physical proof publication
and the complete six-proof canonical transfer are the next gate, not declared PASS here.
No production changes. Rollback is a source revert before installation. d91bae89 is pushed
and remote-verified; final executable CI remains mandatory.

## Actual independent-kernel native closure steps (21:42UTC)

`scripts/test_mesh_closure_kernel.py` uses three independent KVM kernels/disks, private
point-to-point links without a public default route, actual machine/boot identities,
strict SSH host/key pins and separate controller/participant signing identities. The
fixture refuses execution outside the named private virtio channel and KVM/PID1 boundary.
It copies a bounded source set, verifies every installed source hash, and checks disk
headroom before creating guests. It does not access production data or network endpoints.

New `isolated-physical-closure-5bd7829bcdc28f2b`, private
`physical-successor-20261210/closure-kernel-g/result.json`: **PHYSICAL_NATIVE_CLOSURE_STEPS_PASS**,
100.106seconds.15 actual typed preflights precede closure; held native local PID1 and
authenticated PAM registrations finish through real AWG/Xray/paid components.15 typed
RPC steps complete; loss of a returned retirement response is recovered by signed result
readback, without executing the business action again. All three guests actually reboot;
old systemd and native entrypoints refuse, registry and terminal receipts remain intact.
Old-boot paid leases correctly fail closed in AWG and TCP. That is a required safety check,
not resumed user service: new-owner admission/publication and canonical transfer are absent.

Earlier failed attempts remain retained with original receipts and checksummed compressed
disks. They exposed the private virtio-port enumeration, PAM-scope construction race,
independent-clock handling, and inconsistent fixture-created paid decisions. Native paid
conflict/boot checks remain unchanged. The controller now issues one identical fixture
decision to both already accepted writers; receipts retain the exact delivered input.
Historical UNKNOWN operations are neither replayed nor rewritten.

This acceptance covers receiver/PAM closure steps only: HTTP/cohort/chat producers, all
six closure proofs, independent complete capture, canonical admission and autonomous
API/signer/scheduler composition remain mandatory. No production CLOSE, restart, deployment
or OWNER removal occurred. Rollback is stopping disposable guests; all guests are stopped.
Production five-unit readback per NL at21:38:37/39 is active/running, not fresh traffic.

The CI-directory fix's local root run records923 passes/3 skips and13 missing-artifact
failures; after provisioning the exact retained snapshot and current renewal package,
those13 pass7.97seconds. Both Git-dependent context tests pass0.31seconds.50cf1c3a is
remote-verified; Android48651937178 succeeds, Linux48651937189/phase048651937191 remain
pending. Do not substitute these split checks for the final candidate's required CI.

## Independent host-clock observation correction (21:29UTC)

The fresh three-KVM-kernel closure fixture reached real restricted RPC, then refused the
first preflight: RU's signed observation was ahead of NL1's response-file timestamp by
0.09177seconds. All operation/role/manifest/step/participant bindings matched. The failed
operation and disks remain retained; it is not replayed. A new operation after the fix
passes all15 actual preflights and9 fence/prepare business RPCs. That attempt later refuses
inconsistent paid-until values at the same revision in the isolated native test input;
the native paid conflict check is not weakened. Complete physical closure remains pending.

The reader waits for a future signed observation only within a5-second monotonic window
and the unchanged operation budget. A new nonce-bound read permits at most the existing
5-second skew/freshness bound; future observations are not accepted before local time
reaches them. Sealed bytes, signatures, boot/generation and replay checks remain exact.
Clock rollback, nonfinite values, excessive skew, expired budgets, stale observations and
slow readback fail closed. No clock, TTL, certificate or operation expiry is changed.
Executed results retain their original signed receipt, including after response loss.

Private `physical-successor-20261210/clock-bound-b.log`:209 checks pass48.57seconds,
including both skew directions, immutable execution receipts, stale/rollback/frozen clock,
budget/roundtrip exhaustion, lost response and host replay/archive cases. This is a source
correction, not a deployment or canonical transfer PASS. Rollback is a source revert before
installation; no uncertain historical operation is reopened. Exact e7cca286 source push is
remote-verified; its Android CI passes while other applicable runs are still in progress.
The independent local root selection completes359.98seconds:923 pass,3 skip,13 fail for
missing required retained snapshot/renewal fixture variables. These checks are not waived;
the actual CI fixture-provisioning contract remains mandatory, not a full-suite PASS here.

## CI temporary-directory lifetime correction (21:23UTC)

Exact62ef Android48642803754/native support48642803639 pass; phase048642803638 and
Linux48642803762 fail. Linux's standard fixture expected the installed-root branch but
implicitly entered the runtime-staging branch; it now explicitly selects the intended unit
context, with actual ownership tests unchanged. The nested root-runner test also exposed
an actual leaked TMPDIR/cache pointing at its deleted temporary directory. The root-owned
reproducer fails before restoration and passes afterward, including the exception path.
The root runner restores both globals in finally. Its outer directory is0711 so exact
service-UID DAC checks can traverse it without listing/writing; child permissions stay intact.

Private `physical-successor-20261210/ci-temp-before-root.log` retains the reproduction;
`ci-temp-verified.log` records60 targeted passes, and `ci-temp-root-complete.log` records
34 context passes before the full root selection. The local minimal image needed its
Python interpreter exposed at the required `/usr/bin/python3` path for real setpriv checks;
five earlier local DAC failures were missing that test prerequisite, not waived assertions.
Two Git-history-dependent context checks require a Git checkout and are not represented by
the capsule run. Full root selection and new-SHA CI are still pending. No production source
installation or service operation occurred. Rollback is a source revert, not a server restore.

## Distributed closure execution and actual renewal observation (20:38UTC)

`mesh_closure_host.py` executes only a pinned local finite sequence through the existing
typed HTTP/cohort/receiver/PAM/mailbox/proof implementations. No namespace, foreign PID,
shared producer path, arbitrary command or signer material is accepted. Machine/boot,
generation, operation, manifest, expiry, interpreter and source/dependency pins remain
mandatory. Each step retains an immutable intent before execution and a durable result
afterward; partial execution is UNKNOWN/no replay. Local predecessor completion is required.

The normal composer accepts remote step bindings without reading their filesystem. Every
remote source graph is checked before any preparation/mutation; all five witness roles still
precede closure. Controller intents retain the original signed request; after response loss,
only an independently signed COMPLETED result for that exact request permits continuation.
NOT_FOUND, changed boot/generation, partial receipt and controller death before send never
authorize another dispatch. Finalization still requires all six actual fresh closure proofs.
Dedicated observation-only RPC configurations allow RU downstream verification with its own
read-only controller identity, not a copied NL1 signing key or a fictitious mutating action.

Private `physical-successor-20261210/closure-host-h.log`:122 checks pass3.77s; eight initial
context-routing checks pass. The broader prior run records361 passes and one fixture mode
refusal under077umask; the exact affected capture test passes under the CI022 contract, with
metadata assertions unchanged. Earlier setup/refusal logs and source capsules are retained.
`ci-root-fix-b.log`:150 RPC/receiver/issuer/runtime-installation checks pass49.06s. These are
source/component tests, not canonical separate-kernel transfer or production acceptance.
Final combined RPC/observation/closure/CI-installation selection passes214 checks100.52s;
nine routing checks pass. Seven direct root-installation checks, ten context/inventory checks
and the isolated CLI help invocation also pass. Evidence: `closure-final-a.log`, `ci-root-fix-c.log`.

Actual CI evidence:0c591f18 phase048632090652 fails;599a9372 Linux48634543404 fails and
Android48634543241 succeeds. Archived logs show interpreterINPUT_BINDING after the size fix,
the native subreaper refusing pytest's timeout thread, and a test assuming random request-ID
sort order equals submission order. Root CI now installs a byte-verified copy of the actual
interpreter and tracked source privately when their original metadata is unsuitable, preserving
the runner checkout/runtime. Native root execution has no in-process timeout thread; external
CI lifecycle supervision remains. The deadline regression uses a dedicated real subprocess;
archive assertions select an actually retired record and still require48 archived/18 active
records and replay refusal. All original trust/fence/anti-replay assertions remain enabled.
Root routing explicitly includes closure proofs and successor receiver tests. Await final-SHA CI.

Natural production timer operation `scheduled-1796934575-241a09434b5bbc41` starts20:29:35UTC.
Strict20:32:25 readback confirmsCOMMITTED, allRU/NL1/NL2CLEANED, no owners, matchingCRL/floor27550
and SHA256`32bb8c9ca000ea2e0fe5b3f0a8fa8c09a8706b7512b911922240018990405c25`.
New leaf/CRL expiry11December00:30:14UTC, due~10December23:00:14UTC; directories00:30:47/50.
This remains RU/OWNER-driven, not independent renewal. Private strict receipt:
`mesh-migration-20261210/renewal-watch-2000-verified.private.json`.

The serialized, bounded20:27 traffic observer uses the accepted binaries/identity without
the earlier probe CPU quota. Before renewal each NL passesFamily auth/4HTTPS/3DNS/egress.
During renewal NL1 authenticates then loses HTTPS/DNS; the next NL2 fresh bootstrap receives
HTTP502 before a traffic receipt exists. Afterward repeated full matrices pass on both NL.
Bounded PID1-only journal observations confirm NL1 stopped20:30:09.554792–20:30:47.363101
(37.808s), NL2 stopped20:30:13.109884–20:30:49.922550(36.813s), overlap**34.253s**.
These are unit downtime intervals, not a measured upper bound for complete user/API recovery.
All five checked NL services (bootstrap/AWG/TCP/paid-watch/load) are active at subsequent
readback. No development deployment, server restart, CLOSE or OWNER withdrawal occurred.
Evidence: `traffic-watch-2027`, `traffic-2027`…`traffic-2034`,
`renewal-2032-NL1-services.private.json`, `renewal-2032-NL2-services.private.json`.
The offline renewal barrier and HTTP outage remain open; do not claim continuity or autonomy.

## Explicit proven-effect recovery on separate kernels (19:58UTC)

The host RPC contract accepts a fresh signed `reconcile` request only for a configured,
read-only, pinned domain verifier. It first requalifies the actual local environment and
authorizes the controller. The successor verifier requires the original immutable activation,
exact certificate/request binding, actual admission time within the original request window,
current boot qualification and all old fences. Missing/partial/mismatched effects refuse.
An expired original grant can only prove an already accepted effect; it cannot activate anew.

Settlement atomically records the original request with a new signed reconciliation request
and domain proof, preserving the original sequence floor and recording the actual new boot.
It does not fabricate an old response. Crashes before commit leave EXECUTING; crashes after
commit use independent result readback. The explicit distributed recovery path requires an
independent matching ACTIVE observation first. Ordinary observation and boot startup never
settle UNKNOWN automatically. Historical isolated1832 is untouched and not eligible for this
new host-v2 contract. Original uncertain outbound evidence is retained, not silently deleted.

192 RPC/receiver/issuer/history regressions pass165.56s, including SIGKILL at both transaction
boundaries, missing/forged/stale evidence, disk reserve, two history rollovers and the existing
10,081-cycle synthetic seven-day-equivalent case.19 final outbound tests pass7.31s after
adding archive validation for reconciliation receipts; the3MiB pin correction also remains
in this candidate. This is not seven real production days or a full native coordinator soak.

Private kernel-m first proves the recovery boundary111.669s. Final kernel-n repeats only
after the outbound contract changes and adds actual RPC rollover:136.738s, four archive
generations,24 active records. On three independent kernels/disks, RU/NL1 activation uses
real restricted SSH; NL2 receives a signed request through the fixture fault injector, which
SIGKILLs the real Host dispatcher after actual local activation but before journal commit.
After kernel reboot, the generated RPC boot unit correctly refuses unresolved ownership.
NL1 then reconciles through real restricted SSH and qualifies the journal, without executing
activation again. Subsequent native registration/paid enforcement/idempotence/revocation and
all three clean kernel reboots pass. All guests stop, zero production writes; source/driver
hashes and raw private evidence are retained under `physical-successor-20261210/kernel-n`.

Admission still uses a bounded fixture issuer. Canonical full closure/capture/permit,
normal API/chat/scheduler composition and production OWNER-independent renewal remain gates.
The latest earlier pushed/verified executable0c591f18 has Android48632090647 SUCCESS;
phase048632090652 and Linux48632090622 were running19:55UTC. New code requires new exact-SHA CI.
No installed runtime/app versions or production paths change; rollback is source-only.

## CI interpreter pin construction correction (19:46UTC)

Actual fdd26baf phase0 tests/failover root contexts fail in `receiver.pin(sys.executable)`:
the helper incorrectly uses the2MiB JSON document reader for a native executable. A bounded
3MiB fixture reproduces INPUT_BINDING before the fix (1 failed/3 passed). Pin construction
now explicitly uses32MiB, matching the existing executable pin consumer. Ordinary document
reads retain2MiB. Root ownership, nonwritable mode, one link, safe path and bounded reads
remain mandatory; regressions reject oversize, writable and hardlinked runtime inputs.

221 receiver/host/distributed/retirement/transfer/admission tests pass31.76s. Evidence remains
private under `physical-successor-20261210/pin-bound-{before,after}.log`. The prior automatic
RPC boot change7d2b92a450e16be8e60eac9d736ea67affa27c0d is pushed/remote-verified. New exact-SHA
CI must qualify this fix; old CI failures are preserved, not reclassified or rerun unchanged.
No installed runtime/app versions, credentials, production units or OWNER paths change.
Rollback remains source-only. Next: canonical independent-host composition and uncertain
effect recovery; production admission is still blocked on those mandatory gates.

## Automatic local RPC boot qualification (19:45UTC)

`mesh_successor_host.py` now generates a separate hardened PID1 RPC qualification unit.
It requires the exact successful local successor qualification unit and pinned fragment,
local machine/role/generation/controller, local journal/key custody and exact handler set.
The unit has no capabilities, no network families beyond AF_UNIX and only its local state
root writable. It never activates a successor. `Host.qualify_local()` takes the execution
lock, validates durable journal integrity and refuses any unresolved operation.

Private `physical-successor-20261210/kernel-l/result.json` passes103.335s on three independent
KVM kernels/disks. Initial and reboot qualification runs under the actual generated PID1
profiles, with **no explicit controller RPC qualification**. Real native registration,
paid enforcement, duplicate registration, terminal revocation and old writer refusal still
pass. All guests stop; production writes remain zero. Canonical capture/admission, scheduler,
uncertain-effect settlement and normal API composition are not accepted by this fixture.

141 root regressions pass72.02s (`auto-boot-c.log`). Earlier PID1 pytest runs retain four
native precondition failures: a two-test reproduction records a killed adopted child in
`/proc/.../children`. The descendant-timeout test now reaps its child under a bounded
subreaper; the whole crash suite runs with Docker `--init`, like a normal non-PID1 test
process. No native admission assertion is weakened; original logs remain private.

CI fdd26baf phase048623038208 fails both tests/failover at a separate interpreter pin-builder
2MiB limit. Artifacts16446488288/16444659723 are retained with SHA256
`d24bbdcab8f6345938ae54e003345482543d7e7bd96672f6415f32ca35188c1d` /
`a9efd06b76bc23a42e04fefbe68f7b63bc31bc3b04ec0c8f17de3a68c4d0a26d`.
Its native48623038161 passes. This defect is the immediate next correction, not a reason
to rerun unchanged CI. Source rollback only; no installed runtime or public app version changes.

## Independent-kernel receiver boundary (19:30UTC)

`scripts/test_mesh_successor_kernel.py` executes the actual host-local receiver and forced
SSH/RPC handlers on three KVM guests with distinct machine IDs, boot IDs and independent
ext4 disks. No shared guest filesystem or production network exists; resource/deadline limits
are enforced. Private `physical-successor-20261210/kernel-k/result.json` reports
**PHYSICAL_RECEIVER_BOUNDARY_PASS**,102.818s, all guests stopped, zero production writes.

- Actual generated PID1 units with empty capability sets qualify all local receiver inputs.
- NL1's test issuer and every receipt signer use distinct keys; signer private material is
  never distributed. Current-boot signed activation and independent observations use real SSH.
- Exact pinned RU/NL AWG and paid archives execute actual registration against real AWG/Xray
  processes. Repeated successful registration keeps one identity row/paid record/engine peer.
- Independent NL2, NL1 and RU kernel resets preserve certificates, requalify local runtime
  automatically and retain fences. Actual old native wrappers return75 after every reboot.
  The fixture controller explicitly requalifies each RPC journal; automatic production RPC
  and scheduler restart is still a separate gate.
- Fresh paid decisions restore applicable access after each reboot. A terminal revocation
  removes actual engine access while retaining the identity/registry record on all three hosts.

Limits: the admission signer is a bounded **fixture issuer**, not the canonical full-state
claim/permit issuer. The result explicitly says canonical_transfer=NOT_RUN and does not permit
authority transfer. No full mailbox/business chat, normal API, controller-loss composition,
scheduled renewal or seven-day production acceptance is inferred from this result.

Retained failed attempts identify and correct the2MiB RPC snapshot defect (runtime58e3feb8),
fixture key separation, virtual socket listener startup ordering (PCAP proves an undelivered
ARP path), production120s paid-envelope validation and extra AWG interface enumeration after
reboot. No historical UNKNOWN is erased or replayed. Failed disks and build templates are
archived only after checksum/content comparison; raw private logs/keys never enter Git.

The latest executable58e3feb8 is pushed and remote-verified. Android48627039345 succeeds;
phase048627039226 and Linux48627039885 remain running. Native support48623038161 succeeds
forfdd26baf. These results are SHA-specific, not automatic acceptance of a later runtime.
NEXT: canonical distributed closure/capture/admission and autonomous RPC/scheduler recovery.
No production changes, downtime tests, RU-client diagnosis, app release or OWNER removal.

## Actual physical RPC file-limit incompatibility (19:21UTC)

Private three-kernel `physical-successor-20261210/kernel-d` reproduces EFBIG in
`capture_receiver.pinned`: Host.invoke's2MiB RLIMIT_FSIZE also applies to sealed memfd copies
of the installed system Python executable. Removing pinning or hardening is not the fix.
The child file ceiling is now the larger of2MiB and the largest verified action pin (existing
64MiB maximum). Input and each output stream still have an independent1MiB bound. Nonblocking
pipes avoid input/output deadlock and output-file growth; the finite deadline and whole-child
process-group cleanup remain mandatory, including inherited pipes held by a descendant.

57 RPC tests pass, including actual large memfd, independent stdout/stderr exhaustion,
write-before-read and descendant deadline regressions;76 successor/issuer/receiver tests pass.
Initial runner errors (nonroot image default, missing machine ID, group-writable source
capsule) are retained and corrected in the isolated fixture, not hidden by security waivers.
Actual generated PID1 units qualify RU/NL1/NL2 local receivers with empty capabilities. The
three-kernel experiment still fails at isolated network reachability before full business
qualification; no canonical full-transfer or production admission PASS is claimed.

No production changes/restarts, deployment or RU-client diagnosis. Rollback is source-only;
existing RU/OWNER remains the operating control path. New exact-candidate CI is required.
Private raw logs, failed operation disks and keys stay on LinuxData; completed disks are
compressed only after verifying the decompressed checksum. Existing UNKNOWN history is untouched.

## Native CI trigger coverage (19:00UTC)

Inspection after the lifecycle correction finds that native support CI does not trigger on
`tests/test_support_lifecycle.py` changes. Both push and PR filters now include that file.
The settlement selection adds `native_marker_creation` while retaining `settlement or v1_`;
all six required suite receipts and zero-skip checks remain intact.17 CI fixture/receipt
checks pass0.26s, including actual path matching for both triggers. This sends a changed
candidate through the mandatory native workflow, not an unchanged rerun or old-SHA waiver.
No production changes. Finished source capsules are compressed only after verifying their
decompressed SHA256; failures, private evidence and original operation history are retained.

## Actual failover CI live-marker race (18:56UTC)

e57d5318 phase048612945407 fails in failover job149389962207, while the ordinary job passes.
The build log identifies `test_v1_live_marker_is_not_a_durable_retirement_witness`: its first
`markers(plan)` snapshot fails `INPUT_CHANGED`. The idle worker's ongoing poll can create or
remove a native marker during that unfenced read. The log does not reveal which exact stat
field changed; it is not evidence to waive this check or call the test merely flaky.

A deterministic regression holds the actual `Gate.operation` between marker creation and
write, then permits the native write between the reader's before/after stat checks. The
existing production reader MUST reject the changed input, and the admitted operation remains
present until released. The original witness test now uses the existing real exchange barrier
before snapshot and explicitly releases after stop. Its marker/exit/data assertions remain.
No production reader, retirement rule or UNKNOWN settlement behavior is changed.

16 lifecycle tests pass14.57s using the maintained LinuxData environment (rns1.5.1/lxmf1.1.1).
One owned user-systemd drain test is explicitly NOT_RUN locally to avoid owner service changes;
its required native CI gate is not waived. Retained initial validation failures are missing
LXMF in the root receiver container and an overly long local AF_UNIX fixture path, corrected
by reusing the dependency-equipped environment and a short LinuxData test directory.

Private downloaded artifact SHA256
`5b659f6378de2d346dbb05d917c5dcaf68c20bb988234afc50438feb2dce29c3` and complete log are under
`physical-successor-20261210/ci-e57d`; local logs are `lifecycle-{a,b,c}.log`.
469ae9ac Android CI passes; phase0/Linux run at18:51. A new exact-candidate CI result is
required after this test correction. No unchanged workflow rerun or production mutation.

## Explicit non-replaying forward recovery (18:48UTC)

Distributed `recover` independently reads every participant. Exact signed ACTIVE certificates
are kept; only an INACTIVE host with no attempt marker may receive its first request, after
revalidating the original canonical permit, pinned runtime/routes, prepared endpoints and
unexpired certificate. All recipients are checked before any continuation. An attempted but
unconfirmed host, remote unresolved journal, changed inputs or expired grant stops recovery.
No expiry rewrite, new admission, old-writer reopening or implicit retry is added.

If all hosts already accepted and only the final response was lost, recovery may record the
local completed receipt after grant expiry without another remote activation. A pending remote
journal still requires a separate proven-resolution contract; this implementation does not
erase or settle it.147 root regressions pass15.02s; the final prepared-input/schema tightening
passes18 focused tests1.16s. These are mocked-peer/synthetic-state tests, not physical acceptance.
Final capsule SHA256 `354a136ceb5e9397ab355c6b4a0f4f40c6bc55d88e8d81b78f91513db76bfc69`;
private `physical-successor-20261210/recovery-{a,b}` retained. Production writes remain zero.

## Canonical distributed issuer and local boot integration (18:39UTC)

`mesh_successor_distributed.py` keeps the normal-target prepare/observe/activate contract,
but reads authenticated host-local state via restricted RPC rather than namespaces/PIDs.
NL1's existing actual canonical claim, separate permit and mapped inactive snapshot validator
must succeed before any certificate or mutating RPC. Each host has a distinct machine/role,
copied public configuration, exact source/config/generation and current-boot response binding.
Native paid/chat/API routes retain strict pinned SSH and must use the private key matching
that receiver's forced-command public fingerprint. Private signer material is not copied.

Activation first verifies every old local fence and prepared endpoint, then stores immutable
intent/certificates and per-host attempts before sending each mutation exactly once. A lost
last response can be independently observed as all three certificates accepted; observation
does not rewrite receipts. Partial acceptance or unresolved RPC is not replayed, settled or
called complete. Explicit partial forward-recovery integration remains a mandatory gate.

The host engine now supplies pinned RPC qualification, authorization, read-only observation
and activation actions. Authorization binds exact current host/boot/generation and admits only
the signed activation or two named read-only observations. Boot-unit generation uses root with
empty CapabilityBoundingSet, NoNewPrivileges, ProtectSystem=strict and only the local state
directory writable. It requalifies actual local fences/gates and never invokes activation.
The unit is generated only: actual PID1 sandbox/boot qualification remains NOT_RUN.

142 root tests pass14.85s and6 CI-routing checks pass0.10s. The issuer tests invoke the actual
canonical permit/claim validator but use synthetic state and mocked RPC peers; no physical
authority-transfer PASS is inferred. The first run's13 failures are a fixture serialization
mismatch (newline-bearing peer JSON versus the existing exact canonical RPC format); corrected
fixtures keep the strict parser unchanged. Retain all logs/capsules locally under
`physical-successor-20261210/distributed-{a,b,c}`. Changed source needs its own CI.

e57d5318 native CI48612945380 succeeds; Linux48612945318 is cancelled after supersession,
not PASS, and phase048612945407 still runs at18:37. Production remains unchanged, with the
last verified17:44 scheduled operation and the single20:00–21:00 observer. No CLOSE, deployment,
service restart, route removal or production rollback. Continue actual physical qualification.

## Host-local successor engine (18:27UTC)

`mesh_successor_host.py` separates each machine's endpoint/gate/forced-key configuration
from foreign namespaces, PIDs, shared files and outbound SSH private keys. Admission requires
an Ed25519 certificate from the separately trusted NL1 receipt identity, bound to the exact
host, role, generation, local configuration, effect, runtime/admission/snapshot and durable
old-fence profiles. Initial acceptance has a bounded600s maximum lifetime. An already accepted
immutable certificate is retained after that grant expires; it cannot be activated again.
No MESH signer private key is delivered to another role.

Every dispatch checks the durable local old gate and pinned entrypoints/PID1 profiles.
Reboot makes the qualification stale; explicit local qualification checks current machine,
boot, sources, endpoints, old stopped units and real native pending markers before replacing
the boot checkpoint. It does not erase UNKNOWN or reissue admission. Status remains read-only;
active native effects are not drained by normal observation. Partial prepare/activation is
retained and refuses replay. Automatic PID1 boot integration is still pending.

The legacy v1 authority validator is extracted without weakening its canonical exclusive
claim, separate permit and applied-snapshot checks. Default v1 endpoint/route validation is
unchanged.120 root tests pass13.95s;5 CI-routing checks pass0.10s. Tests use synthetic signed
admission/native child fixtures, including mocked PID1 profiles: they are NOT genuine physical
authority-transfer/reboot acceptance. Initial40 tests passed with one regex warning, corrected
in the accepted candidate. Capsule SHA256
`d787d147718955fe810a4ed566f0befe772c291f488ccce79619963981b2d10b` and logs are retained under
LinuxData `physical-successor-20261210`; no private artifacts enter Git.

NEXT is the canonical NL1 certificate issuer and restricted distributed RPC orchestration,
then complete independent-kernel qualification. Current e57d5318 CI remains running for
phase0/Linux/native at18:27; Android previously passes. No production installation/restart,
CLOSE, operational rollback, extra observer or RU client investigation was performed.

## Point-in-time traffic and source handoff (18:12UTC)

One finite serialized NL2 matrix, after a pause from the earlier failed setup, passes at
18:09:09UTC: fresh authenticated HTTPS readiness/native import, bootstrap and dedicated Family
authentication,4HTTPS,3DNS and expected egress. Accepted binary SHA256 remains
`e113e7e9266419ab4a845a19a5538b4d59a6eed599ad68d071afe65f251afe05` and existing identity
is unchanged. There is no CPU quota on this diagnostic, no production service/configuration
change and no parallel same-identity probe. Private receipt `traffic-1809` and bounded wrapper
`post-renewal-nl2-1809.json` remain alongside the17:48 failed sample. Do not infer the cause,
continuous availability, physical-device acceptance or OWNER independence from this PASS.

Executable e57d5318570ae55edac806ad9d4c5237195240b9 is pushed non-force and remote-verified.
At18:12UTC Android48612945319 succeeds; phase048612945407, Linux48612945318 and native
48612945380 run. Earlier ba111c1b Linux is cancelled after supersession, not PASS. The single
20:00–21:00 credential observer is asleep; no future scheduled result is claimed. Test/probe
containers are stopped; the existing unrelated control-plane containers are untouched.
LinuxData has47GiB free. No production rollout or operational rollback is performed.

## Distributed closure proof delivery (18:09UTC)

`mesh_closure_rpc.py` now invokes actual local `mesh_closure_proof.observe` or HTTP retirement
readback under a pinned, non-mutating RPC observation profile. It validates local machine/boot,
role, producer plan, operation/manifest/deadline and exact sealed proof bytes. The controller
verifies authenticated peer identity/current boot, freshness within five seconds and unchanged
sealed fields. Every existing whole-state HTTP/PAM/PID1/receiver/cohort proof assertion remains
in use; the new delivered-bytes input does not replace these predicates.

Downstream cohort joins, capture-plan finalization and all-six-role admission live readback
can now use independently delivered RPC bytes, not foreign `/proc`, `setns` or shared paths.
A pinned finalizer can run on NL1 with its actual local machine/boot rather than hardcoding
OWNER. Original sealed observations and UNKNOWN inventories are retained. Conflict/partial
delivery is never overwritten; a read-only observation never creates a missing delivered
proof. A missing participant refuses capture completion. New-boot proofs must be qualified
against a fresh valid plan; no boot check is skipped.

29 domain tests pass1.61s, including local native gate drain, unchanged original files,
stale observations, wrong role/machine/boot, pending native effects, expired plans,
delivery conflict, all-six-role joining, remote unavailability and no read-side materialization.
The root-owned immutable candidate capsule passes97 domain/admission checks22.40s (26 domain
at that point plus71 admission); the final three new reader tests pass in the29-test run.
Whole-state/closure tests also pass in the retained broader run. Test-context routing checks
pass4/0.07s;31 context cases are verified across host30 and dependency-equipped container1,
not represented as a single full-suite run.

Retained harness failures: initial nonroot skip, unsafe default tmpfs permissions, missing
canonical newline decoding (fixed in the adapter), a too-small256MiB test tmpfs, host-owned
source mounts rejected by admission, missing container Git and missing host RNS. The actual
root-owned source capsule removes neither runtime ownership checks nor security assertions.
Synthetic unit contract fixtures are labelled as such; they are NOT accepted actual legacy
closure or a full independent-kernel domain transfer. Existing transport/native-gate KVM
evidence is not promoted to that stronger claim. Private evidence: LinuxData
`domain-rpc-20261210`, `candidate.tar.sha256`, `root-g.log`, `unit-i.log` and prior failures.

No production installation, CLOSE, restart or rollback. The previous credential observer
has completed; one new bounded read-only observer is armed20:00–21:00UTC, baseline17:44
operation,120s polling and a single-instance lock. Next actual renewal remains pending.

## Phase0 source-shape regression (18:03UTC)

Actual06fb4cfc run48602585418 fails in standard context solely at
`tests/test_ci_support_fixture.py::test_native_ci_keeps_gil_systemd_and_zero_skip_gate`.
Both ordinary pytest and failover Docker-build artifacts show the same literal assertion:
the workflow no longer contains the old inline `case.find('skipped') is None` loop because
06fb extracted the stronger six-suite receipt validator. The actual native qualification
48602585266 succeeds. The test now checks the workflow invokes that validator, then executes
it on all six complete reports and on one skipped native case, which MUST return FAIL.
No assertion about GIL, systemd, forbidden sysctl/ptrace changes or zero skips is removed.

16 targeted tests pass0.23s with the host's available Git. The first container attempt retained
15 passes/one missing-Git fixture failure; it is not acceptance. Downloaded CI artifact hashes
verify, with private evidence under `domain-rpc-20261210/ci-06fb`. No unchanged CI rerun, runtime
security relaxation or production mutation. The new source still requires applicable CI.

## Native gate readback and natural renewal (17:51UTC)

An optional trusted host-local observation allowlist now supports an authenticated `observe`
RPC with current machine/role/generation/configuration/boot, signed request/response bindings
and bounded freshness. No arbitrary commands or foreign PID/filesystem are accepted. Readers
must be pinned, declared non-mutating and have an exact terminal-result contract. A shared
execution lock refuses concurrent mutation. Observing an actual effect after UNKNOWN does not
settle the journal, reset its pending marker or replay the business action.

The native adapter drains the actual local gate and verifies the exact policy/operation/fence
bytes. It reports `RECEIVER_CLOSED_QUIESCENT`, explicitly `legacy_workloads=NOT_ATTESTED` and
`activation_permitted=false`. A real fresh-boot read remains possible before mutation boot
requalification; old-boot requests remain refused. Full legacy closure is a separate gate.

89 combined root tests pass108.96s and3 test-context checks pass. Both observation/history
modules are explicitly routed to root CI rather than silently skipped. Real independent KVM
kernel/forced-SSH/native-gate regression passes48.496s, including response loss, partition,
fresh-boot readback and durable old-writer fencing. Both guests stop afterward. A distinct
immutable changed-core receiver soak runs100,801 signed synthetic requests in584.595s:
100,784 archived/17 active,239,665,152 bytes,44,412KiB RSS, replay floor100801 and verified
archives. This is accelerated journal work, not native business or actual production days.
Private evidence: `host-rpc-history-20261210/native-observation-*` and
`host-rpc-kernel-20261210/native-observation-kernel`; production writes0.

The existing finite credential observer sees a NEW natural timer operation
`scheduled-1796924668-a9c72abedcb9b182`, not a NOOP/manual replay. Strict readback17:47:25UTC
verifies COMMITTED, three CLEANED archives, no operation owners, CRL27549 and matching SHA256
`a5e7d93b1f5b8dc9cae5de6a98c4b9e8eb6347d7ed3c506fb6192ee08a3216cd`.
Actual leaf/CRL expiry is21:45:09UTC; directories validate until21:45:40/42UTC. Both bootstrap
units resumed17:45:40/42UTC; AWG/TCP/paid-watch/load are active with unchanged starts. This
renewal still depends on RU/OWNER and does not satisfy autonomous acceptance.

Eight serialized bounded traffic samples17:38–17:45 retain failures: NL1 passes Family auth
but only2/4 HTTPS before renewal; NL2 passes the full matrix before renewal. Both fresh samples
fail during the offline barrier. The observer imposes0.3 CPU on the local probe, a changed
input, so causality is not inferred. A single serialized post-renewal matrix without that CPU
quota passes on NL1 (17:48:29); NL2 (17:48:52) reaches bootstrap Family authentication but
refuses the subsequent protocol before dedicated traffic. Preserve every failed sample.
No gateway restart, clock change, manual renewal or enforcement relaxation is performed.
This establishes neither continuous availability nor the maximum simultaneous downtime.
Private evidence: `mesh-migration-20261210/renewal-watch-1730-verified.private.json`,
`traffic-watch-1738`, `traffic-1749`, `traffic-1750`, and bounded unit observations.

## Outbound RPC history lifecycle (17:49UTC)

The controller now uses the durable history engine for completed signed request/response
pairs. Target, controller key, role, generation, configuration and receipt identity are bound
to the checkpoint. Active completions roll over at32 in batches of16; unresolved records
are never collapsed and refuse new work at256. Partial responses, transport uncertainty and
business UNKNOWN remain intact. Archive cleanup verifies exact original signed bytes; durable
sequence and retired-request tombstones survive restart. This does not resolve UNKNOWN or
replay any historical operation, including isolated1832.

76 root tests pass (96.16s), covering real SIGKILL and SQLite-full boundaries, partial writes,
corruption, unresolved retention, unsafe child paths and retired replay. Actual separate-kernel
forced-SSH/native-fence/reboot regression passes42.052s. Immutable-source outbound soak processes
100,801 signed exchanges in1,231.064s, with6,299 archive batches,100,784 archived/17 active,
114,638,848 journal bytes and45,628KiB RSS. Full archive integrity verifies. At an assumed
10 requests/minute this exceeds seven days of journal work, NOT native business soak or
seven days of production. Source hashes are retained with the private receipt.

Two earlier incomplete performance runs are preserved, not labelled PASS. Profiling found
repeated path/signature work and a full historical scan for pending cleanup. Canonical archive
names retain traversal/ownership guards; incremental scrub remains enabled. A partial SQLite
index bounds the pending-batch query without deleting history or resetting generation/floors.
Existing database index creation is idempotent and tested. Disk-full remains fail-closed.

Private evidence: LinuxData `host-rpc-history-20261210/outbound-soak-c.log`, immutable capsule
and hashes, `outbound-combined-tests-c.log`, retained incomplete a/b runs; kernel evidence
`host-rpc-kernel-20261210/outbound-final-kernel`. No production rollout or operational rollback.
Actual domain integration, complete physical transfer, lifetime handling of unresolved native
effects, final candidate CI and OWNER-independent renewal remain open.

## Complete native CI evidence (17:19UTC)

Run48596618181 at08b71dc650365bbb5171d72b149967110403996e is CANCELLED, not accepted.
The25-minute job limit expires during legacy SSH qualification. Its retained log has58
progress markers but no final XML. Earlier mandatory suites finish:366 native support cases
in866.95s,21 settlement,202 production-profile,1 root-stage and28 OWNER-transition cases.
The formerly failing handoff case passes here, but added diagnostics do not establish or
fix the original cause. No unchanged workflow rerun is used as a remedy.

The source change increases the bounded whole-job budget to40 minutes, adds legacy stack
and slow-test diagnostics, and replaces the incomplete support-only receipt with an exact-SHA
gate requiring every one of six mandatory XML reports. Missing, truncated, skipped, failed or
empty suites cannot yield PASS.12 receipt regressions pass; the actual cancelled artifact
is independently evaluated as FAIL with legacy NOT_RUN. Shell syntax passes. This is not
acceptance of the new workflow, which must still execute fully. Private artifact checksum:
4385ad9090edc73f5c91d57587b857d395748da4d20e0b1066aba77cde6951c2, under LinuxData
`host-rpc-history-20261210/ci-08b`. No production changes or application versions change.

## Independent-kernel receiver qualification (16:47UTC)

New opt-in KVM qualification completes45.225s with independent Linux6.1.0-53 kernels,
systemd PID1, generated machine identities, boot identities and separate writable disks.
The networkless QEMU runner has1.5CPU/1800MiB/128PID limits; each guest512MiB/one vCPU.
No host ports, production hosts, signer-private materials, host namespace traversal or
shared guest filesystem are used. Private serial controls administer the fixture only;
the actual native `capture_receiver.close_admission` travels via strict forced-command SSH.

- Actual native fence plus controller SIGKILL after the effect, independent result readback,
  duplicate delivery, wrong SSH host identity, forbidden shell command and network partition
  are checked. Recovery reads state rather than re-running native closure.
- Receiver hard reset changes its boot ID, preserves its machine ID, durable signed journal
  and native fence. Old-boot requests refuse; current-boot requests refuse before fresh local
  qualification. Independent result queries show no intent for either refused request and
  read-only local probes verify their exact boot/qualification reason. Real local qualification
  then succeeds; the old native entry remains denied.
- Controller hard reset changes its own boot ID while retaining identity/key/counter; it reads
  the receiver's prior completion without replay. Both guests stop before the report completes.
- Final `run-g` preserves image IDs, kernel/initrd/source hashes and actual initial/rebooted
  identities privately. Kernel hash d66b8bc4…c48e704, initrd7e76d326…cbcbe6. The real container
  SSH regression also passes17.626s on the durable-key fixture source.

Original fixture failures are retained: missing virtio device symlink without udev (use actual
sysfs-discovered device), inherited D-Bus machine ID (generate genuine per-guest identity),
EOF while the serial controller was disconnected, non-durable ssh-keygen output lost on hard
reset (fsync files and directory), and missing positive RPC readiness before a negative host-key
probe. None is solved by accepting an unverified result, disabling boot checks or masking a
business failure. The endpoint intentionally emits a generic refusal; qualification proves
the reason with separate read-only local state, not by weakening the assertion to any SSH error.

Private evidence: LinuxData `host-rpc-kernel-20261210`, failed runs plus successful f/g and
SSH regression. All guests/containers are stopped. Regenerable exported rootfs copies may be
retired after this acceptance; raw private guest evidence is retained until compact extraction.
Production_writes0; no rollout or rollback. The harness explicitly does NOT attest full legacy
writer retirement, authority reboot, actual domain publications or a production transfer permit.
Full distributed domain adapters, outbound journal lifecycle, native support CI root cause,
normal API/client continuity and final composition remain the next mandatory gates.

## Native handoff refusal evidence and bounded observation (16:44UTC)

The failed a9e8000d native handoff CI result is not reproduced by the targeted local
Python3.14.4 run: real data-preserving handoff/reclosure and two new diagnostic checks pass
(3/8.42s). CI used Python3.14.10; this difference is recorded, not claimed as the cause.
The first local setup failed with AF_UNIX path too long; a fresh short LinuxData basetemp
fixes the fixture path only. No timing/assertion/security gate is relaxed.

`control_ha_handoff` now retains phase and a bounded uppercase refusal code (otherwise
exception class only) before its unchanged reclosure/MANUAL_RECONCILIATION_REQUIRED path.
This covers replacement, first witness and post-open witness. The fixture retains that
synthetic diagnostic on failure. It does not retry, settle UNKNOWN or open old ownership.
The CI failure remains unresolved pending evidence from the changed-source run.
Private local logs are in `host-rpc-history-20261210`; synthetic fixture units are torn down.

Receiver history commit724fc0c9720b0793287e274767686c350b1b1110 is non-force pushed and
remote-verified. A new locked, read-only observer sleeps until17:15UTC, polls the exact
credential unit/transaction every120s and ends by18:15UTC. Only a new scheduled COMMITTED,
unowned operation triggers strict three-node verification; a timer exit0/NOOP is insufficient.
It neither renews manually nor extends the OWNER route. No production modification/version
change or rollback occurs. Kernel fixture/domain/normal API/final CI gates remain unfinished.

## Receiver history, sequence floors and CI ownership (16:37UTC)

New receiver journal layout2 retains32 active completions and archives16 at a time in a
single FULL-synchronous SQLite transaction. Compressed original requests and signed receipts
are hash-checked and signature-checked before active blobs are retired. A signed durable
checkpoint binds count, generation/configuration, monotonic controller sequence, archive count
and pending request. Corrupt/missing replay evidence cannot lower that floor or unblock UNKNOWN.
Restart either observes the whole archive commit or its rollback; unresolved work is never
archived or discarded. One prior receipt is scrubbed per new operation. Old layouts fail closed,
without automatic conversion/reset. The existing isolated1832 UNKNOWN is untouched.

-36 root tests PASS in the locked-dependency fixture,89.43s. Includes two real SIGKILL archive
  boundaries, actual SQLITE_FULL after consuming the freelist, archive corruption, signed-floor
  corruption, replay-index corruption, old-layout refusal and UNKNOWN retention.
-100,801 actual signed requests with synthetic handlers finish in622.336s;100,784 archived,
  17 active,239,591,424 journal bytes,44,196KiB peak RSS. All archived receipts and SQLite
  integrity verify; sequence100,801 remains retired.6,299 batches exceed both former lifetime
  limits. This is a7.000069-day request-count equivalent at an assumed10 requests/minute,
  NOT native business/renewal soak or seven actual production days.
- The first long run exposed a linear full-index unresolved count. EXPLAIN evidence is retained;
  the corrected signed-pending/partial-index lookup is constant-sized. Another corrected run
  was deliberately stopped during the16:20 service observation, not counted as PASS. The final
  completed run is `soak-d.log`, core SHA256
  `a700dfffeae90aceadb9ddde1450bf72694232f66ad315e50a93cd642abbe13e`.
- Real forced-command SSH/native closure still passes16.645s on the same core source, including
  response loss, independent readback, duplicate refusal and network/container restart. It still
  reports shared kernel and no authority-transfer permission. KVM qualification is in progress.
-46b17398 phase0/Linux/Android CI succeeds. a9e8000d Android succeeds; phase0/Linux ownership
  fixtures fail because the Actions toolcache interpreter is runner-owned. The fixture now
  selects a truly root-owned stdlib handler interpreter and has a regression for runner-owned
  executable refusal. Production ownership checks are unchanged. The separate HA native run
  48586587985 fails `test_joint_handoff_reclosure_code_recovery_preserves_current_data[True]`
  with MANUAL_RECONCILIATION_REQUIRED, not expected HANDOFF_OPEN_CAPTURE_DENIED. Its cause is
  unresolved; it is not declared flaky, waived or accepted from a prior SHA.

Private reports stay in LinuxData `host-rpc-history-20261210`; CI artifacts are retained there.
No keys, raw receipts, databases or archives are committed. No production deployment/version
change or rollback occurs. Total retained archive storage grows; controller outbound archival,
full domain adapters, physical reboot/full composition, normal API/client continuity and final
CI remain gates. No production CLOSE follows from this component acceptance.

## Owner scope correction and production readback (16:20UTC)

The owner excludes investigation/recovery of RU client AWG/TCP, stating only they use them.
The suspected external cause is unverified. Read-only16:20 observation finds RU API active,
AWG failed/timeout since16:08:56, TCP inactive since16:08:53, paid-watch restart count17720.
Both actual NL bootstrap gateways, their AWG/TCP and paid-watch remain active. No production
mutation is performed. RU authority/credential/directory continuity stays in scope until
the safe transfer. Last strict renewal is still15:01:51 COMMITTED/all3 CLEANED/unowned,
floor27548, validity19:00:06UTC;16:14 timer exit0 is not a new renewal. Last real NL traffic
remains15:04/15:05. Continue isolated migration; do not spend this task recovering RU transports.

## Isolated host-local RPC foundation (15:55UTC)

Production stays unchanged after the owner's instruction to resume development. New root-owned
local configuration separates controller signing from host receipt signing and from MESH signer
custody. Canonical signed requests bind machine/generation/configuration/boot and a short deadline.
Fixed pinned handlers execute only after local qualification and exact admission authorization.
The durable journal records intent before dispatch; unresolved and zero-exit UNKNOWN effects
cannot be replayed or silently settled. Cached responses and independent readback are verified,
including after a boot change. The new journal is not yet an indefinite-production history store.

-25 root-owned tests pass, with no skipped ownership cases, in the prepared locked-dependency
  container. They cover actual child SIGKILL, stale/changed binding, corrupted result and missing
  journal/replay row, expired authorization, disk-reserve refusal, result size, forged signature,
  same-ID payload substitution and old-boot result readback. The latter models a boot identity
  change; it is not a real reboot. The file is added to phase0's mandatory root fixture partition.
- Real restricted SSH run `fc-host-rpc-8779aca963` passes in18.004s. Both containers have different
  machine identities, independent writable filesystems and private PID namespaces. No host binds,
  ports, Docker socket or production network/keys/state; each has0.5CPU/256MiB/64PIDs.
- The business-control effect is the existing native `capture_receiver.close_admission`, not a
  nonce or manufactured CLOSED receipt. SIGKILL of the controller after the actual durable effect
  loses the response; a fresh query confirms completion. Duplicate delivery returns the identical
  signed response without running the native operation again. A new native entry is refused.
- Host-key substitution and non-RPC SSH commands are refused. Network disconnect fails boundedly;
  reconnect restores readback. Container restart retains the exact fence and rejects old native
  entry. Cleanup PASS, production_writes0. The image has its retained native Python/cryptography
  environment; this interoperability fixture is separate from the locked-dependency unit run.
- Original fixture failures are retained: mount-root pytest basetemp, missing container machine ID,
  source ownership during Docker copy, and noncanonical fixture input. Source ownership and canonical
  requirements remain enforced; none was bypassed to obtain PASS.

Private evidence: LinuxData `host-rpc-20261210-1601` (label, not observation timestamp), earlier
failed runs and `watch-recovery-20261210/host-rpc-root-tests.log`. No private receipts/keys are in Git.
The historical isolated1832 UNKNOWN and all production fences remain untouched.

Remaining gates: bounded RPC active history and archival, real distributed domain admission/activation,
paid/chat/directory handlers, PID1 containment, independent-kernel boot qualification, full composition,
normal NL1 API/client handoff, final executable CI and production authority/OWNER-independent renewal.
Do not treat this fixture's local closure grant as a production grant or its root probes as full
runtime qualification. Prior46b watcher candidate Android wire48582350635 is successful; Linux48582350971
and phase048582350628 were still running at the last query. Its status cannot accept this new source.

## Isolated watch recovery candidate (15:34UTC)

Owner resumed development after the incident, with production kept unchanged. The watcher
validated startup state and announced READY but previously only waited for engines; systemd
BindsTo stopped those engines after watcher loss and restarting the watcher did not requeue
them. The fix submits exactly one bounded `systemctl --no-block start` for the existing two
engine units after preflight/READY. It never uses restart, unmasks units, bypasses paid preflight,
extends a lease or changes default `Restart=no`. Failed/uncertain dispatch remains fail-closed.

- Regression before the fix:3 failures/1 pass; missing dispatch and engine-start timeout.
-45 target tests pass using exact control/identity lock versions. Initial system Python
  lacked RNS; that collection failure is not counted as a test verdict.
- Real PID1 baseline with native AWG/TCP reproduces `CONTROLLED_RECOVERY_DID_NOT_START_ENGINES`.
  An earlier incomplete fixture archive lacked transport_reconcile and did not reach this gate;
  its failure is retained, not relabeled. Current-source complete fixtures resolve that packaging gap.
- Candidate controlled recovery passes for allowed and terminally denied subscriptions.
  A separate fixture-only policy (`Restart=on-failure`,2s delay,3 starts/30s) proves automatic
  recovery after actual SIGKILL:3.387s allowed/3.121s revoked to observed active units, one restart.
  Subsequent real traffic still honors terminal deny and noncohort behavior. These durations
  describe isolated service recovery, not production renewal downtime or client reconnect time.
- Corrupt state does not start engines. Persistent masks remain intact with zero engine MainPID;
  dispatch cannot reopen a fenced unit. Per-record decisions/preparation/boot/deadline are preserved.
- Five disposable containers use internal networks, private PID/mount/cgroup namespaces,
  no host binds/socket/ports,0.6CPU/448MiB each. Cleanup PASS, production_writes0.
  This is shared-kernel lifecycle qualification, not physical-host/reboot acceptance.

Private evidence: LinuxData `watch-recovery-20261210`, including original failures, complete
source-only fixture kits and sanitized-observable receipts; no product state or production keys
are used. Existing incomplete physical-RPC sources remain separate and are not deployed.

Renewal continuity boundary: production_controller.run still requires every participant stopped
before prepare/stage/promote/readback and COMMIT, then resumes NL/NL2 before RU publication/API.
Simply resuming one gateway early would violate that transition contract. The existing separate
`MESH_SAME_HOLDER_ONLINE_V1` path requires activated membership, same holder/authority/grants,
no predecessor revocation,1395s plus schedule lateness, and authenticated live-reader receipts.
Reuse and qualify that path after physical receiver integration; do not silently select it or
weaken the offline checks. The11:31 incident's measured23s overlap remains historical; the14:59
renewal has post-operation traffic proof only. No zero-downtime production claim is made.

Previous candidate4a1f071d's phase0, Linux control preview, Android wire and native HA support
workflows now all succeed. These results do not accept this changed watch candidate. Production
installation remains gated on its CI and exact installed-source/package qualification; no live
watcher restart or service-policy change was performed. Next: physical-host business RPC.

## Production incident and diagnostic load (14:57UTC)

Repeated owner connection failures supersede migration work. No production migration code
was deployed during this incident, but diagnostic activity was not harmless: a remote
`journalctl --since ... -n160 -u 'family-connect-mesh*'` continued after its caller timed out.
Its verified process read5,592,383,488bytes. A line limit did not bound journal scanning.
RU I/O pressure some/full reached99.55%/74.72%, load exceeded20; readiness challenges
returned504 and429. Separately, laptop Wi-Fi disconnected at14:17:59UTC and OWNER
reconnected14:18:13. Do not attribute every interruption to one cause without evidence.

The exact reader was bound by PID start time, argv digest and SSH cgroup. The first
termination attempt returned UNKNOWN; independent readback showed the same process with
no pending signal before a guarded shell termination. The reader and its parent are now
absent. No global process kill, log deletion, production reboot or permission relaxation
was performed. The local isolated1349 container was stopped without deleting its state;
the finite traffic observer ended14:35. Its code0 is not a continuity verdict. Samples
include failed requests and dead persistent sessions; laptop connectivity also affects
this vantage. The original credential observer remained unique, with a15:30 deadline;
it completed early after the accepted natural renewal below.

AWG/TCP stopped14:20:09/14:20:05UTC after paid-watch failed; the dependency configuration
keeps them fail-closed but did not restore them automatically when watch restarted.
Fresh recovery `fc-ru-transport-recovery-20261210-145605` verifies unchanged source/unit
hashes, inactive engines and no native owner, saves current private configuration backups,
and dispatches one start of only AWG/TCP. Paid preflight and enforcement stay enabled;
the independent Docker TCP443 gateway and working NL gateways are untouched. Recovery
does not restore historical databases or old policy over newer decisions. At14:56:45UTC
API/AWG/TCP/watch are active, load1.45 and I/O pressure avg10 some9.08/full6.44.
The14:57 single NL1 check passes actual HTTPS readiness/native import, Family authentication,
4HTTPS/3DNS and expected egress. The native probe then uses the just-delivered bootstrap
material; its cache-loaded event is not evidence of an independent direct control lookup.

14:29 and14:44 scheduled launches failed without a new transaction or operation owner.
The next normal timer starts14:59:21UTC and finishes15:00:51UTC. The existing unique
observer independently verifies `scheduled-1796914762-40d65fcd76dde372` at15:01:51UTC:
COMMITTED/all three archives CLEANED/unowned, equal CRL/floor27548, valid directories,
leaf/CRL through19:00:06UTC. No manual renewal, replay or production CLOSE occurred.
At15:03:07UTC normal API is active, directory sync completed15:02:49, AWG/TCP remain
active and watch restart count remains17701; load1.21. This does not measure continuous
availability during the offline renewal. The earlier finite traffic observer ended before
this operation. Serialized post-renewal connections then pass for NL2 at15:04:11UTC and
NL1 at15:05:12UTC: each uses HTTPS readiness with TLS verification/native import,
Family authentication,4HTTPS/3DNS and the expected public egress. No SSH traffic forward,
TUN or global route change is used. At15:05:30UTC API/AWG/TCP remain active, watch count
still17701, directory sync succeeded15:05:11 and load1.48. The diagnostic reader/parent
remain absent; all probes and the credential observer have exited. Only normal local
control-panel containers remain active. AWG/TCP are verified at service level, not by a
fresh client traffic test. No physical owner-device acceptance is claimed.
ONE NEXT: qualify watch/engine recovery and renewal interruption remedies off production.
Migration remains stopped. Private `incident-*` and `renewal-watch-1243*` evidence is
retained on LinuxData, not in Git. Do not infer preserved product rows from this verifier:
its scope explicitly reports `NOT_ASSESSED_NO_ISSUANCE_PERFORMED` for those rows.

## Native completion-history candidate (14:09UTC)

`completed_history.py` moves only independently hash-verified CLEANED completion
metadata into a FULL-synchronous SQLite index before trimming the bounded128-entry hot
ledger. Native archive directories remain unchanged. Archived IDs remain replay tombstones;
recovery checkpoint lookup also reads that index. UNKNOWN, CLEANED_FENCED_ROLLBACK,
current ownership and unresolved effects are never compacted. Atomic checkpoint-before-trim
ordering tolerates process death; missing/truncated/corrupt established history fails closed.
The capture settlement guard verifies the index read-only under the existing native lock.
Packaging and node source allowlists bind the new module. No installed source changes.

Qualification:4100 completed records, four actual three-node native fixture renewals
across repeated hot-history boundaries, SIGKILL before/after durable checkpoint, actual
SQLITE_FULL, corrupted archives and missing/truncated index.50 root tests PASS; three
guardian tests PASS in their required non-root fixture environment (running them as root
first correctly refused mixed root/unprivileged launch bindings).32 packaging/dispatch
tests PASS. Earlier189 native/online regression tests PASS, one unavailable environment
test SKIP. Raw evidence stays in LinuxData `mesh-migration-20261210`.

Not a distributed-host, full native seven-day or production renewal acceptance. Existing
native online-history and recovery-request caps remain separate from this normal offline
scheduled completion path. Rollback is selection of the prior unadmitted source; after a
future admission, forward recovery must preserve this index and all current authority state.
8c892537 Android wire CI passes; phase0/Linux control remain in progress at14:08UTC.
Production stays RU/OWNER. The14:08–14:35UTC finite traffic observer does not dispatch
credential mutations; fresh authentication runs between persistent sessions for each NL,
not concurrently with the same device identity. Gaps between sessions are not outage proof.

## Runtime active-history lifecycle candidate (13:39UTC)

`mesh_runtime_history.py` replaces runner cycle/publication exhaustion with automatic
lossless archival under the existing exclusive coordinator or publisher locks. A batch
contains exact private file bytes, per-file SHA256, settlement evidence, admission/effect
binding and a hash-chain link. The SQLite FULL-synchronous transaction atomically publishes
the batch, anti-replay index and generation checkpoint before any original file is removed.
Cleanup rechecks archived/source hashes and resumes after process death. It does not rerun
a business operation. Active UNKNOWN or missing terminal results block new work; original
initial-publication and first-authoritative-effect references are not moved.

COMMITTED coordinator archival additionally requires actual CLEANED replies from all three
native participants; NOOP is separately required to have no recorded mutating signer RPC.
The checkpoint archives runtime evidence, not native live materials, floors, claims, signer
keys or databases. No archived state is ever substituted for current authority state.
Disk reserve,32-record/32MiB batches and2MiB SQLite cache bound per-pass resources. Full
archive verification is available; each automatic pass also scrubs the next historical batch.
Disk pressure/corruption refuses new work while retaining recovery evidence, not silent pruning.

Root qualification:17 PASS including four actual SIGKILL boundaries, SQLITE_FULL during
archive insertion, corruption before source cleanup, changed sources, wrong admission,
UNKNOWN retention, replay refusal and10,081 accelerated coordinator ledger records with
over600 rollovers.62 existing target tests PASS;3 installed native/system tests skipped in
this unit environment. An initial run lacked the fixture's `fc-load` OS account; the corrected
test environment supplies the documented UID/GID without changing assertions or production.
This is not a full native seven-day soak, publication soak, independent-host or reboot gate.
The separate installed native completed-ledger4096/recovery-request/online-history limits
are explicitly still open; do not treat this candidate as unlimited production operation.
No production deployment/CLOSE occurs. Rollback of this unadmitted source candidate is
selection of the prior candidate; after admission only forward recovery from current state
is permitted, never restoring an old database or replaying an uncertain operation.

## Restored context and production audit

Work continues in the existing feature/dad9 worktree. Main is not used as the source
of migration changes. The local load-fix commit `da386d32` and uncommitted successor
reader/TLS adapter work are preserved. Remote entry SHA is `c30a6e14`.
The7/8December tools and installed login launcher match their retained SHA256 manifests.
The requested week tool is executed in read-only status mode, never reinstalled.

[Current production state](../PRODUCTION_STATE.md) separates the real OWNER-assisted
COMMITTED/CLEANED operation, finite route deadline and renewed NL1 IP certificate from
unaccepted listener/reload, user traffic and autonomous renewal. Private diagnostics are
retained at `/mnt/data/family-connect-work/mesh-migration-20261210`, mode0700.
No production writer is closed and no historical admission is replayed.

## CI lifecycle failure: identified race, not a flaky waiver

Exact runtime210a2c69 phase0 run47555446822/job145784521384 failed one test with
11080 passed/1351 skipped. The archived full log shows **one additional pending marker**
after SIGKILL, not loss or settlement of the original marker. Artifact15948348584 ZIP
SHA256 `cbcb5ed33b7d6742a165bde670d51c3a47e98a9169f6569e57ce6f8d34abab2e` is retained.

The synthetic fixture publishes socket `ready` in `server_activate`, before main calls
`delivery.update`. The test snapshots pending markers while the asynchronous delivery
thread may still enter its genuine gate operation. A later SIGKILL then preserves both
markers, correctly contradicting the test's unsynchronized one-marker snapshot.

The kill test now waits for an explicit barrier **inside** the actual admitted exchange.
The exchange cannot return before the parent releases it. Marker equality, missing
finished/store-closed sentinels, SIGKILL status and UNSETTLED_OPERATION assertions remain
unchanged. A companion graceful-stop test verifies those same pending markers persist
while delivery is blocked and only disappear after release and real store closure.
No production support code or safety guard is relaxed.

Local lockfile environment: Python3.14.4, control/identity/provisioning pins and hashed
LXMF install. `tests/test_support_lifecycle.py`:15 PASS/1 existing archive-only skip.
The first local invocation fails because the chosen LinuxData test path exceeds AF_UNIX's
length limit; retained separately. The corrected short LinuxData base is `/mnt/data/fc-t10`.
This local result does not replace the required GitHub Python3.13/full-suite/root gates.

## RU-origin compatibility transport

The retained numeric-IP Python TLS adapter and its native matrix are now qualified
as a transport candidate, not installed on production. It uses CERT_REQUIRED,
hostname checking with IP SAN and no common-name fallback, the pinned CA bundle,
SO_PEERCRED on the nginx-only UNIX boundary, bounded framing and no upstream retry.
The exact retained RU nginx1.30.4 ELF capsule is used with network isolation.

Fresh `fc-ru-tls-adapter-20261210-exec` matrix: seven scenarios PASS. Correct IP SAN
delivers25 byte-checked requests; wrong IP, deceptive common name, DNS-literal SAN,
expired certificate and untrusted issuer consume zero upstream requests. A consumed
request with a lost response consumes exactly one and returns UNKNOWN/no automatic
retry. Plan SHA256 `80ac6facfbe7bbdcd3b3975cc785bde38f72c1fb477df0cab4abfa2972fc2027`.
Adapter SHA256 `b4eb69478335aac6f96c5c2c4ce1cbb5736bb3f1112faada29dd5cb0e5cc514e`;
nginx capsule SHA256 `90316b80debee7d659454edd01a426c3816cde13e609805f7554aaaca6253245`.
The first noexec-tmpfs preparation refuses execution and is retained separately.
No production TLS verification is disabled, origin changed or old API stopped.
Actual server-to-server ingress and signed existing-client compatibility remain gates.

## Successor reader recovery and actual sandbox

Retained post-checkpoint1852 evidence shows that the narrow load capability fix already
allowed isolated successor activation and real native cycles. Its subsequent reader failed
on timer vector parsing, the bounded procfs boot-id reader and an HTTP module/name collision;
existing uncommitted corrections are preserved and tested, not overwritten with older source.

The next existing-identity check incorrectly required a physical `restricted_grants` row.
The real pinned application uses `all_activated`: an activated, unrevoked device/invitation
is eligible without such a row. The reader now uses the **actual archived application's**
`activated_grant` on a read-only connection and verifies the captured admission policy and
delegation. It never inserts a grant or re-enrolls a user. Seven regressions cover missing
identity, device/invite/grant revocation, wrong family, revision floor and the valid no-row case;
database bytes stay unchanged. Original1852 failures remain untouched.

Local selection:319 PASS/89 root-only skips; isolated root context:405 PASS/3 skips, including
normal target, successor admission/reader and retained TLS adapter unit tests. Initial root
test execution rejects copied user-owned/group-writable Python packages; corrected metadata
applies only to the isolated test environment, without changing production or weakening guards.

Fresh1110 operation executes the exact PID1 namespace and load probes successfully before
CLOSE. The composer then rejects a user-owned unrelated adapter source copied for root tests,
before creating closure intent (`CAPTURE_BINDING_REFUSED`). No old-writer closure or successor
admission occurs. Preserve this failed preparation and its finite accepted-fixture workloads;
do not extend their deadlines. The next fresh stand must audit every candidate file's ownership
before staging late workloads and must not mix test-only copies with the source capsule.

Direct `User=fc-load` for the whole current load service is not compatible with its root-private
admission, pinned binding and append-only execution receipts. The narrow root supervisor drops
to the configured sampler UID with all five capability sets empty and NoNewPrivileges; the
actual pre-CLOSE PID1 probe verifies that boundary. No broad capability grant is introduced.
Architecturally the coordinator unit requires signer, not load; the activation routine still
orders initial load before coordinator dispatch. A separate failure-domain change should let
already-admitted maintenance continue on load failure while keeping initial load qualification
and fail-closed new-client placement mandatory. This report does not silently waive those gates.

## Versioned desktop preparation

Reserve Linux0.2.12 and Windows0.2.17 for the existing NL1-origin sources, without changing
package identity or storage locations. Linux support metadata advances to2012; the legacy
archive still contains exactly six files. Public0.2.11/0.2.16 bytes and signed catalogs remain
unchanged. Native Windows/Linux CI must supply accepted artifacts before any distribution.
No new download/hash is advertised before the artifact exists and is checked. RU/EN guides
explicitly distinguish this source preparation from an installed or public release.

The desktop VERSION file does not configure Android. CI scope now selects both desktop
jobs, not Android, for a desktop-only version change; shared carrier changes still select
all three. This avoids rebuilding the preserved signed127 without technical need.
In-place upgrades must preserve identity, keys, activation, settings, subscriptions and
history. No phone is attached; no physical preservation acceptance is claimed.

Selected version/package/scope checks:28 PASS using locked test dependencies plus system GI.
The initial test-venv run lacked GI; no application renderer or installed environment was changed.

## Production interruption and readback, 11:29–11:41 UTC

The automatic operation `scheduled-1796902179-06cb70f22c0cea4b` acquires all participants,
quiesces RU/NL1, then loses the NL2 quiesce response. The transaction records
`REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED`, `commit_decided=false`, ABORTED.
Systemd proves NL2 actually stopped at11:32:16UTC, but this does not authorize replaying its RPC.
The existing controller independently recovers and resumes NL1 at11:32:39 and NL2 at11:32:44.
The user reports VPN failure and then restoration. Underlying transport failure remains unproven.

Read-only verification at11:41UTC checks all three terminal ledgers/manifests: CLEANED, no
remaining owners. Current material still matches the previous committed archive and pinned
trust anchor; CRL/floor27546, leaf/CRL expiry12:59:54UTC, both signed directories PASS.
Strict COMMITTED-current acceptance correctly refuses the ABORTED latest operation. No manual
renewal, replay, altered old receipt, forced gateway restart or OWNER shutdown follows this incident.
Private evidence: `mesh-migration-20261210/incident-*` on LinuxData, never committed.

Separately, RU Friends engines were started once at11:27UTC after a guarded prestate/backup:
AWG had been failed and TCP8446 stopped, causing paid-watch startup's TCP query to fail.
The unchanged paid preflight succeeds; engines/watch remain active through11:32, restart count
17656 stable and transport-attempt applied. TCP443's separate canonical Docker gateway is untouched.
Recovery intent/prestate are retained at `/var/lib/fc-ru-transport-recovery-20261210-1127` on RU;
never restore old policy/database over later accepted changes. No enforcement bypass was introduced.

Fresh isolated1130 on545983d7 reaches `RUNTIME_READINESS_VERIFIED`, including two real scheduled
cycles, existing-identity HTTPS, API/signer restart and actual certificate reload. This proves
the isolated runtime gate, not production network, physical client preservation or OWNER autonomy.

## Natural recovery, traffic and final isolated checks, 11:44–11:56 UTC

The next normal timer creates `scheduled-1796903055-53a80a8e248f9555`; no manual renewal or old
RPC retry is sent. Strict cross-node verification at11:46:53UTC confirms COMMITTED, three CLEANED
archives/no owners, floor27547 and leaf/CRL validity through15:44:44UTC. The prior ABORTED record
remains historical evidence. OWNER remains required. Its current SSH stderr buffer contains no
connection error; this does not establish a cause for the earlier unknown response.

Production native traffic uses the existing retained probe identity and authenticated public RU
HTTPS readiness, then the real public MESH carrier without an SSH traffic forward. NL1 passes
at11:43 and11:50UTC; NL2 passes at11:47 and11:54UTC. Each sample has Family authentication,
4HTTPS,3DNS and the expected NL egress; reconnects and identity/key preservation are checked.
The first NL2 challenge during the offline renewal returns HTTP502 and is retained, not overwritten.
Later checks use fresh challenges after the operation is reconciled. This is native probe evidence,
not physical Android/Windows device acceptance or a laptop-off test.

Isolated1130 scheduler restart records a changed timer invocation, then a distinct naturally
scheduled NOOP; prior cycle records/admission are unchanged. Its earlier scheduled COMMITTED
operation is `scheduled-1796902290-4cae151287132286`; the separate NOOP is not renewal acceptance.
A real PID1 start attempt against the old HTTP writer is refused by the persistent fence:
inactive/PID0/ConditionResult=no, unchanged invocation, database and fence hashes. Neither proof
reopens the old writer or alters previous UNKNOWN attempts. After acceptance the coordinator timer
is deliberately stopped for teardown; the final teardown observation correctly reports timers
not qualified, with20 completed cycles/no unknown cycles. The complete container is stopped and
exported privately on LinuxData; original readiness and all later checks remain separate evidence.

Current source candidate b6e63b2c is pushed and remote-SHA verified. Its Android wire contract
and desktop visual checks finish SUCCESS; remaining platform/build/phase0 gates are pending.
No public installer, signed catalog, production authority, data or certificate lineage is replaced.

## TLS rotation in the full composition

Fresh1122 passes the real transfer/fault boundaries, scheduled renewal, existing identity,
API and signer replacement, and an actual TLS listener certificate replacement. The final
composer history read then refuses `CAPTURE_BINDING_REFUSED`: the fixture incorrectly copies
the initial renewable TLS certificate/key hashes into every immutable executable dependency
set. This rejects legitimate post-admission renewal, although the listener applies the new
certificate. Preserve1122 unchanged; no old certificate restoration or admission replay.

The next builder retains those two initial hashes in the immutable preparation manifest,
but excludes exactly `inputs/tls/fullchain.pem` and `inputs/tls/privkey.pem` from component
executable pins. Runtime TLS lineage, ownership, key matching and actual TLS probes remain
mandatory. All source, signing, chat/enrollment, lifecycle and other preparation pins remain.
187 focused checks pass. An initial static-contract test still expected the old spelling;
its replacement checks the classified call and explicitly tests retained chat/signing pins.
This changes only creation of a fresh fixture plan, never the existing1122 operation.

## Fresh1112 composition and signer observation

`isolated-native-transfer-20261210-1112` executes real writer drain/fences, full capture,
independent delivered verification, inactive apply, exclusive claim/admission and actual
successor activation. Controller SIGKILL/lost-reply reconciliation passes without repeating
the business operation. A genuine automatic operation
`scheduled-1796901125-ba6b2d4491b32161` is COMMITTED/CLEANED/unowned; later timer cycles
are explicitly distinguished from that renewal. Existing fixture identity uses two fresh
signed challenges through normal HTTPS with the same retained certificate and counters.
API restart retains admission and business records.

The signer restart really changes PID5708→9243 and InvocationID, but the checker expects
a different filesystem socket inode. Unlink/rebind can reuse that inode; it is not process
identity. The original intent has no result and remains UNKNOWN, without another restart.
An independent read-only observation binds SO_PEERCRED PID9243/UID0/GID0 to the fresh
PID1 invocation, live process start/boot/cgroup and pinned startup receipt. It sends no
business request and does not manufacture a terminal result for the earlier checker.

The corrected checker requires the changed InvocationID and kernel peer credentials,
then retains the existing admission, immutable-record and live-provenance checks. It also
persists pre-restart hashes for later reconciliation.164 focused checks pass, including
reused-inode acceptance only for the correct process and PID/UID/GID/non-socket refusals.
The1112 capsule and original UNKNOWN are preserved; a fresh complete run must finish the
restart/TLS gate. No production service is restarted by this isolated check.

No product or public application version changes. No signing, installer/catalog publication,
production data/key copy, database overwrite or authority transfer has occurred.
## Actual server-to-server TLS qualification and candidate CI

12:00–12:04UTC: a new immutable eight-minute qualification creates a separate TLS-only
NL1:8443 endpoint with a nonce/static response and no opened business state. Its PID1
listener has an empty capability set; a separate narrow gate owns only one RU-source
firewall rule. Actual RU invokes the pinned adapter's TLS/forwarding functions: system
CA trust, CERT_REQUIRED, check_hostname, no CN fallback and strict IP-SAN verification.
Three new TCP/TLS connections verify the current public certificate fingerprint
`3389dc87d98801269e10698eab6640eeb189b81c87a90e187e4440b4bcec3dab` and response binding.
No OWNER traffic forward, upstream verification bypass or business replay is used.

PID1's180-second runtime bound stops the listener; the separate gate removes its own
rule automatically. Independent readback finds closed listener, zero owned rules and
unchanged foreign rules. Exact-hash guarded temporary-unit retirement preserves their
original files, intent and readbacks privately. This is a real transport qualification,
NOT normal Friends API/client continuity or production authority transfer. Existing
RU ingress and business state are unchanged by this experiment.

As of12:21UTC all nine applicable b6e63b2c push workflows finish SUCCESS, including
[phase0](https://github.com/Joker20380/family_connect/actions/runs/48538489171),
[Linux control](https://github.com/Joker20380/family_connect/actions/runs/48538489175),
[native client builds](https://github.com/Joker20380/family_connect/actions/runs/48538489131)
and Android wire, desktop visual, Windows ordinary-user, Linux internal/voice and TCP gates.
Native Windows upgrade-preservation/ordinary-user/UI checks and Linux GTK/layout/install
checks pass. Android APK/release jobs are skipped;127 is not rebuilt or signed.

The downloaded CI archives match their GitHub SHA256; extracted files match their
manifests. Linux's six-file legacy updater layout, NL1 origin and existing public key
verify. The application reports0.2.12; CI package metadata reports0.2.12~ci.preview.1.
An initial check incorrectly expected the CI suffix inside APP_VERSION; the separate
application/package versions are recorded rather than relabeling these immutable bytes.

| Private candidate | SHA256 |
| --- | --- |
| Linux0.2.12~ci.preview.1 tar.gz | `27355f3db1e07994a0fcb58b8e25b564a1c714c991e36a9a1680bdefec84a89b` |
| Linux0.2.12~ci.preview.1 AppImage | `fcb76fca81ff2338756caaece6760104bebca57cf1694b1d32a81baf7f13c79e` |
| Linux0.2.12~ci.preview.1 amd64 DEB | `7be64f23a2e8df5dda3fd94e013933d0e399ed7288d0cae1a4caed54390761b7` |
| Windows0.2.17 unsigned installer | `446c51ed0a5bde0e26efa291e0ff9965158fedf0935ac96432121effb5f87151` |

No candidate is installed, signed or published and public catalogs remain unchanged.
No phone is attached; actual-device upgrade acceptance remains NOT_RUN.

## Current-state history, capture descriptors and PID1 accounting

12:09UTC read-only production preflight correctly refuses three unclassified recovery
directories added after the Git checkpoints:6December recovery,7December recovery and
8December incident. Fresh inventory verifies root-owned0700 directories/0600 files,
without symlinks. Each contains both original RECOVERY_REQUIRED/commit-decided evidence
and later forward COMMITTED results. The explicit247-entry projection now retains all
three recursively as opaque history, never active state or rewritten acceptance. Fresh
12:17UTC preflight passes with activation forbidden; it does not close writers or capture.

The root test run exposes real SQLite descriptor lifetime leakage: a Connection context
manager ends a transaction but does not close the handle. Capture/readback now explicitly
close handles on success and exception while retaining transaction boundaries. Four
deterministic regressions retain Python references (no reliance on GC); all four fail
against the old source and pass with the correction. Synthetic fixture writes also close
their connections explicitly. The initial corrected root run uses an invalid world-writable
`/tmp` ancestor and correctly fails13 target-ancestry checks; no guard is weakened. With
the required root-owned test path, all130 tests pass in457.80s at the default1024 soft
descriptor limit, including30,000 historical records through capture/verify/inactive apply.
The earlier descriptor exhaustion and invalid test-path outputs remain private evidence.

Actual NL1 PID1 runs two bounded transient, read-only probes using its existing dedicated
Python runtime and the current source. Namespace execution has no capabilities; the load
probe uses exactly the existing SETUID/SETGID/SETPCAP bounding set and SETUID ambient bit,
then drops to UID993/GID980, empty groups and zero capabilities. No database or business
state opens. Original intents, sources, unit invocation/cgroup evidence and results stay
root-private. These probes are not configured receiver/load-route or normal API admission.
Direct NL1→RU/NL2 SSH banner connections also succeed twice; authentication is not claimed.

Fresh isolated `isolated-native-transfer-20261210-1225` completes substrate/configuration
and inactive runtime staging, then refuses before CLOSE. Its successful namespace oneshot
uses2.980 CPU seconds; PID1 adds the documented resource-accounting MESSAGE_ID
`ae8f7b866b0347b9af31fe1c80b127c0` after the four mandatory start/output/deactivate/finish
records. The checker wrongly assumes exactly four. The corrected observer accepts only
that optional fifth record, verifies its exact PID1/UID/GID/executable/transport/unit/boot/
invocation provenance, preserves its cursor and hash, and still requires all four original
records in order. Unknown, duplicated, reordered, spoofed or replacement records refuse.
181 focused checks pass. The original1225 refusal/intent/journal remain unchanged; no
activation/admission is retried and a new full composition is required.

## Read-only first-effect observation versus busy native transactions

Fresh1233 performs actual closure/capture/independent verify/inactive apply, controller-loss
reconciliation, exclusive admission and native first ownership. The first read observes
that ownership correctly. The later lost-response fault child encounters
`FIRST_EFFECT_NATIVE_OPERATION_BUSY` while the real scheduled transaction holds its lock;
it exits before the planned SIGKILL. This is a legitimate concurrent read refusal, not
permission to retry activation or the business transaction. Original evidence is retained.

The fixture now uses one bounded observer for both first-read and first-response faults.
It calls only the existing read-only `first-effect` action, waits on exactly that native
lock-busy refusal or an unfinished observation, never extends the original deadline, and
persists every observation separately. All unrelated refusals remain terminal. No
admission/activation dispatch is retried and a late success does not pass.211 selected
checks pass.1233 separately completes real cycles, same-identity HTTPS, API/signer restarts
and actual TLS replacement with RUNTIME_READINESS_VERIFIED; this does not retroactively
make its unexecuted response-loss fault a PASS. A new complete operation remains required.

Production1234 read-only projection preflight also passes with the corrected capture
source; activation remains forbidden. Source review identifies two further production
qualification gaps, not accepted capabilities: receiver-v1 operates within shared host
namespaces and binds its original boot ID, while coordinator defaults to a60s timer and
1440 retained cycles (hard maximum10000). The physical deployment needs a qualified
distributed receiver/reboot contract and automatic bounded history management; simply
increasing a count or calling the isolated stand autonomous would not meet the task.
Do not CLOSE production writers until these runtime dependencies are resolved.

## Actual renewed TLS, inactive source staging and relay startup ordering

12:52:58UTC readback discovers a genuine intervening TLS renewal: the scheduled maintenance
invocation runs12:02:08–12:02:15UTC, changes the certificate PEM hash and closes the temporary
ACME firewall rule. Current certificate validity is10December11:03:42–17December03:03:41UTC,
fingerprint `2bf86f5b893afb5cd0a4f2a842b71f0bb898011780d449f99f79ef3db77a0836`.
The earlier RU-to-NL1 qualification observed the previous valid certificate in its temporary
listener; it does not prove that listener reloaded, or that a normal API exists. Next timer:
11December00:02:40UTC. Fresh public RU HTTPS load readback has current RU/NL1/NL2 samples,
without asserting that HTTP200 alone qualifies traffic or autonomy.

At12:49:13UTC,42 public source files from29179813 are create-only staged under NL1's separate
`nl-owner-20261210/source` generation. Original native input hashes remain unchanged;421
selected package/import files (28,921,614bytes) and exact locked versions are inventoried,
excluding the irrelevant pip census. This is explicitly not full configured app closure.
No target state exists and no new service, receiver, writer or signer is activated.

Isolated1243 refuses during configuration, before any CLOSE. PID1 starts its relay at
12:42:51.365796, starts the gateway at.366778; the gateway reports seed_creation_failed
at.387186, before the relay reports its listening socket at.387536. Requires/After with
Type=simple is not socket readiness. The fresh fixture adds a source-pinned, ten-second
ExecStartPre probe inside the same isolated namespace/UID. It connects without sending
business bytes, waits only on refusal/timeout and never extends its deadline or retries
gateway startup. All existing real-directory checks stay mandatory.91 root checks pass
(local39 pass/52 root-bound skips);1243's partial state and failed invocation are retained.
No production gateway startup policy is modified by this fixture correction.

## Complete fresh isolated composition and direct server transport

Operation `isolated-native-transfer-20261210-1259` uses pushed candidate082cbbd0.
Actual old-writer closure, receiver/PAM/PID1/cohort evidence, capture, independent delivered
verification, inactive apply, controller death, exclusive successor claim/admission and
the first-effect lost-response boundary complete without synthetic CLOSED receipts.
Its normal scheduler performs `scheduled-1796907599-413c8e6db249f873`: COMMITTED,
all three archives CLEANED, no remaining owners. Later NOOPs are separate observations.

The first read-only HTTP observation meets the genuine offline renewal barrier and gets
ConnectionRefused; preserve `observe-0-1259.stderr`. Independent subsequent observation
verifies settled runtime. No activation/admission/issuance is repeated because of that error.
Existing-identity normal HTTPS, API and signer restart, real changed TLS certificate and
listener reload pass. Scheduler restart creates a new invocation/natural cycle with unchanged
prior records; an actual PID1 start of the permanently fenced old writer is refused with
unchanged database/fence. Final post-restart readiness is verified with no blockers.
Private evidence and the full stopped-stand archive remain under the dated LinuxData root.
This closes the fresh isolated gate, not physical-host reboot or production autonomy.

The retained3December inactive controller references an absent NL1 private key. No historical
grant or deadline is reused. A NEW ten-minute diagnostic operation at13:06UTC generates its
key on NL1 without exporting it. NL2 grants only a fixed nonce command, restricted to NL1's
source address, with SSH expiry and a pre-installed exact-prestate cleanup timer. Three
fresh NL1→NL2 connections pass using existing strict host pins and explicit no-agent,
no-proxy/no-multiplexing options. Arbitrary requested commands still return only that nonce.
No native/business request or authority action is allowed. At13:07UTC authorization is restored,
independent hash readback matches the original, the cleanup timer is inactive and a fresh
connection with the retired key is denied. Original production grants remain unchanged.

At13:09UTC actual public main catalogs verify against the existing Ed25519 update anchor;
the advertised bytes are downloaded and checked against signed sizes/SHA256: Android126,
Linux0.2.11 and Windows0.2.16. Sequences remain9/9/12. Public Linux catalog expires
25December14:33:17UTC; Windows31January2027 12:17:17UTC; Android14February2027 15:30:30UTC.
This does not publish candidates, modify catalogs or establish physical-device acceptance.
Candidate082cbbd0 Android wire48550478193 passes; phase048550478253/Linux48550478212
are still running at13:10UTC. b6e63b2c native desktop artifacts retain their separate accepted CI.

Fresh production traffic at13:12:24UTC on NL1 and13:13:13UTC on NL2 independently passes
Family authentication,4HTTPS,3DNS, expected egress and native mux. Both probe processes
are reaped, use no traffic SSH forwarding and preserve existing identity bytes. This confirms
current recovered service, not laptop-independent maintenance or physical Android acceptance.

## Operational boundary

No operational rollback is necessary for the source/test changes. The separately described RU
transport recovery retains its guarded prestate and recovery intent. Production remains on
its current RU authority and finite OWNER route; subsequent transfer must use fresh backups,
fences and forward recovery after any successor write. The new full isolated operation passes;
final CI, the physical receiver/reboot/history contract, normal NL1 API/client compatibility
and natural OWNER-independent renewal remain open. No laptop-off acceptance is claimed.
