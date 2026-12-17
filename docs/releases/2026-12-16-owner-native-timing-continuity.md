# OWNER native R2 — continuity and composition, 16 December

17December continuation is recorded separately in
[continuity and owned restore](2026-12-17-continuity-owned-restore.md). The following results, source
hashes and UNKNOWN outcomes remain historical; they are not replaced by the new reader qualification.

## Ordered renewal/timer acquisition — source/offline checkpoint

Base `698e9292d3e86425c1df19de7b0f11aaa288fa83`, same session/worktree; no delegation.
**VM/images/new authority/component/bounded/natural-run0; production mutations0.** No continuation,
replay, rollback or reinterpretation of recovery-20261216-215215-627b54ec. Its physical login remains
confirmed; local rebind intent remains consumed UNKNOWN, no remote hold intent or SWITCH. The outer
guest runner exit of09 is still UNKNOWN; a future diagnostic fix does not recover that historical exit.

### Exact conflict and ownership sequence

Frozen `run_serialized_renewal.py` SHA256
`9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353` reads directory timer state,
stops it, waits for its writer, invokes the controller and synchronously restarts the timer in `finally`
when originally active. It has no transition hold receipt/lock protocol. `CONSUMER_STAGE_PRESTATE`
requires quiet writers and active/waiting timers; that snapshot does not reserve them.
Frozen HOLD source SHA256 `618a9204534636b0a42de08bc6fc48e9cb4ed875eb7906d44718b9c6ff4269f9`:
compares current activity with staging, writes hold intent, stops both timers together, waits for writers.
The latter wait does not prevent renewal's finally from restoring directory after that stop.

Both counterexamples are deterministic real-systemd executions of those exact sources. Explicit socket
barriers hold the inert controller; instrumentation at actual systemctl/read boundaries establishes
ordering. Already-running renewal reproduces TIMER_STATE_CHANGED before remote intent. The inverse
case returns OWN_TIMERS_HELD while independent actual directory state is active.09's journal correlates
renewal start/directory stop, but its exact initiating actor was not traced and remains UNKNOWN.

| Participant / boundary | Intent and ownership | Exclusion / independent evidence |
|---|---|---|
| Existing renewal serializer | Its own initial active-directory observation; not transition authority | Exact pinned finally finishes before renewal service/job/cgroup becomes quiet |
| Derived rebind | Existing frozen `_phase('rebind')` intent and local no-replay lock | This lock is **not** claimed to serialize renewal |
| Stop renewal timer | `timer-renewal-stop.intent` before effect; separate ACK linked to intent | Completed systemd timer stop removes its scheduled trigger; drain already-started/queued service, MainPID/job/cgroup |
| Drain renewal | `timer-renewal-drained`, original definitions/enablement still bound | **Exclusion point:** renewal trigger stopped AND service/job/cgroup quiet; serializer finally has completed |
| Stop directory timer | Original staged prestate retained; require directory active again; hold intent plus per-stop intent/ACK | Never adopt renewal's inactive timer; stop its trigger, drain already-active directory writer |
| Before worker | Separate remote readback of real state and bound records; existing quiet/material checks | New effects require original remaining admission; independent failure/UNKNOWN prevents dispatch |
| Restore | Existing strict-current/finish intent plus per-timer start intents/ACKs | Only confirmed own holds; directory first, renewal last; exact original definitions/enablement, independent final reader |

This supports the admitted timer-driven writer graph, not arbitrary concurrent administrative starts.
Extra triggers/restart policy, changed definitions/enablement, active writers, foreign/unproved receipts
are rejected. systemd259.9 may drop the reverse `TriggeredBy` edge when a stopped timer is unloaded:
only an empty edge with independently inactive timer is accounted for; it **never establishes hold
ownership**. The positive stop-before/ACK/original-scope evidence is still mandatory. No prestate is
replaced, timer enablement/schedule is not changed by acquisition, and no global lock is invented.

### Derived composition and source identities

`owner_week_timer_coordination.bind_component` attaches only to the verified disposable composition,
not production callers. It records definition inventory at the original staging point (before carrier
work), links it to the immutable staged record, renders the exact frozen HOLD preimage, and binds a
derived rebind using existing frozen phase/receipt interfaces. Reader/worker/finish use the same narrow
protocol. Actual old/new unit definitions are checked against original files and planned drop-in bindings;
no arbitrary current-definition adoption. Early/ambiguous partial acquisition has no automatic restore.
Successful post-switch restoration retains existing strict-current/ownership checks. All raw observations
and per-effect records remain; no fake APPLIED/full-R2 terminals are created.

- Final module SHA256: `9f7a6c26a4069a219a84d43984a0103370d960c487de04bee7f3a95508daa613`.
- Derived common program: `6b6aac6acba36e3e79d75a2be6b877c9ec5b3f7dbfe472440e85e35e98f2f5ed`.
- Derived HOLD: `f5dd721833836017edddd4f3d3c2ed93599fc1d82b4d11d98606bbe892ab7dbb`.
- Guest execution source: `c3dd092bc45260e482e101444c147e541e14e6051fdb27eb022b3cf3911136b3`.
- Tail composition: `68b7c781df3b6e8c3f0366a2b5f5ec2fbcc587fad11e44c398d10fdfe5d9570c`.
- Final47-file import closure manifest: `6c96062a6956965f23bb9779d6e9f7705b4288055dee4848157b6cbd63c43690`.
  This is source/offline provenance, not a new authorization or historical46-file capsule identity.

Outer guest runner diagnostic now retains its actual Popen handle and a wait/reap worker, publishes OS
returncode/signal separately, and exposes publication/worker-stop state. Component host success requires
the confirmed OS exit0 as well as independent component result; a worker JSON exit is not substituted.
Actual child failure remains primary if diagnostic publication fails. Missing handle/evidence stays UNKNOWN.

### Verification and limitations

Final matrix summary SHA256 `5a20090c84c94467edbc4122de708a5f996c498a123d4373e33560a66ba07210`:
**21 real isolated scenarios PASS**, container exit0. Includes two frozen RED counterexamples, quiet
hold/restore, renewal already running/start at observation-acquisition boundary/finish during acquisition,
directory writer, foreign inactive timer/receipt, definition/enablement change, lost stop ACK/missing
receipt, actual coordinator SIGKILL9 with reap, expiry during drain and between durable intent/effect,
restore/rebind replay refusal, linked derived rebind using frozen `_phase`/receipt, independent-readback
ACK loss and expiry after hold before dispatch, and planned writer drop-ins plus independent restoration.
Failure scenarios confirm absence of the next modifying dispatch. Earlier diagnostic failures are kept,
including fixture cleanup interrupting an inert controller; cleanup was corrected to await its completion.
The sealed real-runtime module is retained separately asf222ff8b…; the final additive change rechecks
the same admission immediately before `systemd-run`, after validation/launch intent. Its exact frozen
program compilation and117 targeted tests were rerun; unchanged acquire/readback/restore scenarios
were not redundantly rerun. Neither revision is attributed to the old accepted helper identity.

**117 targeted tests PASS;1 skipped** (unchanged isolated publication-image test lacking its explicit
environment input). Selection: timer coordination, tail component and disposable admission; includes
real OS exits0/23/SIGTERM, reaping, diagnostic publication failure, missing handle, source closure,
actual frozen-program compilation and unchanged production module. No thousands-test rerun.

Existing image `7110fc4a…` reused, no build/pull/new image. Private root user-manager, network none,
private cgroup/runtime/tmpfs; no host bus/agent/production credentials. Actual systemd259.9:
manager SHA256 `a37f481da20c11ba2b5d06fcf549f3a0afdbfd903c7694411295e39f11f34234`,
systemctl SHA256 `639bce3ce5c06b605079ea56f74e3f08216ddffcfa76e11f62073aa775180082`.
Substitutions: systemctl user-manager transport; inert controller with explicit barriers; offline plan,
route/PKI quiet/material boundaries; inert worker/SWITCH and planned no-op writer drop-ins. Test timer
definitions use1h intervals and explicit service-start barriers, without hiding timer state/ownership.
These are coordination tests, not scheduled issuance, actual mount/SWITCH, UID993 three-VM qualification,
production259.5 validation or latency measurements.

### Production, retention and remaining budget

Read-only RU22:35:56 and conditional bounded reads22:41:29/22:45:47 confirm same real
scheduled-1797451505-d4cda2ec58c4e05c, coordinator COMMITTED/no owner, both timers active. Latest renewal
invocation22:35:09–22:35:21UTC precedes due22:35:34; directory invocation22:41:14–22:41:19 completed.
The conditional checks exit PENDING_POST_DUE_COMPLETION_NO_WAIT without running strict: no completed
post-due invocation yet, no new issuance/PASS or failure claim. Last strict21:43:08 and expiry
17December00:05:34 remain historical evidence, not fresh trust qualification. No renewal/restart/reload/
repair/tick wait. NEW local PID/invocation/NRestarts6 match entry; OWNER expiry17December09:59:59 unchanged.
NL2 traffic FAIL remains separate. Current client traffic is not newly qualified.

First storage sample22:24:26: Data14,945,910,784B/18,530,669 inodes; root10,562,637,824B/8,574,728.
Closeout22:40:04: Data14,930,391,040B/18,527,992; root10,557,706,240B/8,574,370.
Filesystem deltas −15,519,744B/−2677 inodes and −4,931,584B/−358; not all background delta attributed
to this task. Own private retained evidence15,478,784B at closeout (subsequent small monitoring/closure
receipts separately retained); no image/archive copies.12 stopped own diagnostic containers removed
only after exact ID/image/mount checks, PID0 and no running process; no force/global prune.
43pins/65 historicalCAS/64 protected registry files, historical timeline evidence, working containers
and SSH agents preserved.
21 previous archive paths/custody and09's3 exact retained metadata checked; no redundant24-payload
rehash or repacking. Authority09 retained; all prior UNKNOWN/receipts and other worktrees unchanged.

**SOURCE/OFFLINE:** qualified for this narrow composition; **PHYSICAL:** no new attempt;
**PRODUCTION:**0 mutations, post-due observation pending; **R2:** NOT_ACCEPTED.
Original collect→SWITCH120s is never restarted. Both stops recheck admission after durable intent,
immediately before dispatch; writer drain and fresh checks consume remaining original budget.
An already-sent ambiguous effect stays UNKNOWN, not a replay opportunity. Post-SWITCH ownership recovery
does not authorize new SWITCH effects. No claim about laptop independence.
Worksheet remains139.473228s historical41 refused-qualification prefix + successful-qualification delta
UNKNOWN − net physical savings G UNKNOWN + physical09 login3.463790850s inclusive + successful
coordination/drain/worker/SWITCH/checkpoints UNKNOWN + extra StageExecutor costs/variance UNKNOWN.
No container duration is substituted; no UNKNOWN=0. Full120s/42/43/natural-run remain NOT_READY.
A fresh physical component requires separate authorization, unchanged guards and new source/storage gates.

## EXACT-TAIL-COMPONENT09 — one physical attempt, login accepted, rebind refused

Selected block completed in the same session/worktree. Documentation checkpoint
`5fa433f8d59f9f2fc2d5fc2c9161860120c9cb0d`; executable login source remains
`db98cb5eb3fb5155fd69fda0dfee86cca31b1462`. **One fresh three-VM component attempt**, not bounded42/43,
full natural-run or production apply. Production mutations0. No second attempt, replay, rollback or
code repair inside the operation. Result: **TAIL_COMPONENT_TECHNICAL_FAILURE_LOGIN_MEASURED**,
not COMPONENT_MEASURED_NOT_R2 and not full R2 acceptance.

### Host prefix, source and unused08 retirement

The retained corrected08 driver still hashes to
`c3eeb18ea397b264bbd60a0cc68da36e6b7f8862a3dbc2f0f81afdc21eef730e`; its original faulty bytes reconstruct
exactly to `a3843231cf9333fd8bb35ceb178ca016552885af1554a3b31a8bc2dae2450035`. Both source copies and
the original five receipts/refused admission remain unchanged. No failed host invocation was replayed.

The fresh09 driver has its own identity
`e7da5ab70d5224fb72349572088f1961047534067a2bc72854bcc124971e23c8`: explicit absolute evidence paths,
containment/custody checks, explicit Git CWD, fresh host09 namespace and documentation HEAD assertion.
Its complete orchestration prefix was exercised with **real filesystem operations from two CWDs**,
including scratch retirement, key-placeholder relocation and all five receipts. Expensive image
preparation was represented by small non-image files and only the host-entry boundary was substituted;
the physical host entry was never called as a test. Five negatives reject relative/checkout/escaping/
symlinked/insecure paths. Git status remains unchanged. This tested driver, not an untested replacement,
was then used for the real invocation. No ignore rule or clean-source guard changed.

For `preview-sandbox-bf32e30e012d491b`/host08, manifest/hash/custody checks confirm refusal before
launch/boot/native operation/grants. Live process/FD/mount/loop and all-container checks found no
references. A read-only scan of426,083 regular text files found only08's own evidence, this retirement's
evidence and documentation; no foreign executable/prepared-input references or symlinks. Binary/
dependency/Git-object exclusions are recorded; archives are self-contained full-raw zstd, not backing
chains. Only the160 exact manifest-listed files were removed:3 unbooted archives,18 unused test key/
public-key files, and139 reproducible boot/HTTP payload files. No whole08 directory deletion.

Allocated removal883,904,512B; immediate df gain883,740,672B; post-retirement free15,869,538,304B.
Old source/capsule, manifests/checksums, refusal, admission.intent, five receipts and restoration records
remain. Original `authority_removed=false` is unchanged; removal is a separately recorded subsequent
event.08 remains host FAIL/component NOT_RUN. Historical UNKNOWN/authority are not covered by this
retirement.43pins/65 historicalCAS/21 preceding archives are independently preserved.

### Fresh preparation and executable binding

Fixture `preview-sandbox-5a0d6d3f201241ad`; native operation
**`recovery-20261216-215215-627b54ec`**; plan SHA256
`a7db5a05bd141385bb60c054a418209a8ded06d50e1f5b63ec62daa89bd86828`.

| Binding | SHA256 / result |
| --- | --- |
| Retained checkpoint source manifest | `18b52cd826d577a91bcc1c7d2fa993e2bf5b0b6c690454a8225817b29bded979` |
| Unchanged46-file capsule | `0e7e344e02e12095cf03f12127eec10058fa2ee0eba2f60e053d6097e9cb2232` |
| New operation-bound login composition | `7d549bb641d0637b7df3233374f89d86308c02b949a037b04396362eed837e51` |
| Protocol | `e4b26d83abf4db4acef16a1db48606d274b8b12977785f7dc96026afa5596002` |
| Actual derivative installer | `6e42f37ccb53aa68d63e460c8189c54054eca03649d6c5836faaa80d99d6c52a` |
| Derived acceptance method | `827c4059591c2e91e5883465db02fe512427eb664c514d3f0024fb85f687a768` |
| Import closure |30 actual origins; per-file hashes retained |

Operation/path-dependent composition hash is correctly different from the old offline fixture; no
old operation/admission is reused.223 retained tests, final container composition, five reload cases
and lifecycle RED/green receipts verified by hashes; unchanged large suites not rerun. Frozen helpers,
43pins and production callers remain untouched.

Final filesystem preboot executes `/usr/sbin/sshd -t` and
`/usr/sbin/sshd -t -f /etc/ssh/sshd_config.fc-test` successfully on RU/NL1/NL2. Original per-role host
identities/custody and image seals pass. Actual import/libsystemd API/pidfd checks run offline; independent
debugfs reads confirm the same libsystemd bytes in all3 final disks. Dynamic UID993/private manager/
PAM/test-agent bindings then pass in the real runtime, not by inheriting container substitutes.

### Physical boundaries and first failure

| Boundary | Actual outcome |
| --- | --- |
| Baseline/PAM/initial scheduled issuance | Observed; outside component budget |
| Both grants | Applied with independent acceptance/readbacks |
| Prepare route/OWNER/carriers/qualification | Completed with independent receipts |
| Post-setup collection/component authorization | Completed, own600s setup and original120s collect clock retained |
| DisposableLoginContext/derivative installer | Real physical path, child exit0/reaped, no truncated output |
| Lifetime/independent reader/native acceptance | Confirmed; reader exit0/reaped; component-only qualification |
| Controller cleanup/login resolution | Worker stopped; own descriptors4/5 closed; no loss/foreign close/errors; resolution durable |
| Rebind dispatch | RU exit1: `RuntimeError:TIMER_STATE_CHANGED`, stderr stdin line379 |
| Remote timer hold/rebind worker | Not started/dispatched; corresponding durable records absent |
| HTTP drain/SWITCH/post-switch bindings | NOT_RUN; successful timings UNKNOWN |
| Own timer restoration | NOT_RUN; no own remote hold was created |

The real login accounting reset is preserved in raw and typed evidence: OWNER MainPID5008,
InvocationID`ece3d9d614dd4e749d82e3d91d688913`, start timestamp and held lifetime identity remain
unchanged; raw ExecStart accounting changes from populated start_time/pid5008 to n/a/pid0. Typed
executable/argv/flags, protected effective unit properties, file/config/executable bindings and
independent nonce/sequence/peer observations pass. This qualifies **one disposable systemd259.9 login
instance**, not production259.5 behavior, production latency distribution or full StageExecutor admission.

First failure is in `Recovery.rebind()` → `remote(PREDECESSOR_GUARD + HOLD_TIMERS, timeout=700)`.
The source-derived transport is `/usr/bin/ssh -F /dev/null -T -i /home/fc-login/identity.pub`, strict pins,
BatchMode/no agent forwarding, IdentitiesOnly, `root@185.251.89.19`, remote `/usr/bin/python3 -E -s -B -`.
That address is the isolated guest address, not a production connection. The exact call-program body
hash is `9fc5023a5c13d00e58eb87b80c203a5a09d8c53c99d57fd171df4a66ef079469`; its native-layout remote
source hash matches the retained phase provenance. The original helper deliberately does not log the
dynamic stdin payload: plan/provenance/fresh-route/admission inputs are retained, but a reconstructed
argv/program is **not** presented as an independent execve/full-stdin capture.

The substantive precondition compares current timer ActiveState with staged ActiveState. Both staged
timers are active. Independent failure snapshot has renewal timer active/service activating and
directory timer inactive. Guest journal21:53:16 records renewal starting and directory timer stopping,
immediately before refusal. This establishes the state discrepancy/concurrent invocation; the exact
initiating actor is not independently traced. Do not assign the cause to login reload without proof.

The assertion precedes remote `timers-hold-intent.json`, `systemctl stop`, rebind launch and worker.
Read-only extraction of the stopped RU filesystem confirms those records, `actual-switch-intent`,
`http-stop-intent` and `consumers-rebound` are absent. Local `successor-services-rebind.intent.json`
exists and remains consumed UNKNOWN/no-replay. No after-the-fact repair, hold, replay or rollback.
The successful login facts do not promote the entire operation to PASS or rewrite06/07/39/40/41.

### Measured intervals — idle HTTP workload

Workload: `IDLE_NO_INJECTED_HTTP_NO_PRODUCTION_CLIENTS`. This is not a globally quiescent system:
the real native scheduled services exist and a renewal invocation is observed at the refusal boundary.
No in-flight HTTP drain measurement or production latency upper bound is obtained.

| Interval | Seconds | Basis / inclusion |
| --- | ---: | --- |
| Baseline/PAM/initial schedule |119.386887043 | Host outer monotonic span; individual subspans unavailable; outside component, not G |
| Setup grant NL1 |0.728103358 | RU measured action including independent readback |
| Setup grant NL2 |0.734272563 | Same |
| Setup prepare route |3.027272220 | Same |
| Setup OWNER/route verification |2.565185146 | Same |
| Setup carriers |8.596300085 | Same |
| Setup qualification |14.944063095 | Same |
| Six setup action sum |30.595196467 | Non-overlapping actions only |
| First grant start→qualification finish |34.806642572 | Includes4.211446105s unallocated gaps; full setup start/finish unavailable on failed result |
| Post-setup collection |8.717541267 | RU original collect monotonic clock |
| Collection end→login span start |1.113816885 | Unallocated authorization/context/source-check interval; not a separately measured signing latency |
| Login install, protocol/acceptance/cleanup/resolution included |3.463790850 | Successful outer RU span |
| Independent login readback |0.832821364 | **Nested in login**, do not add |
| Protocol observation window |2.244788553 | **Nested** begin independent read→last collector read; not pure protocol overhead |
| After reader→login completion |0.380047896 | **Nested**, acceptance/context/cleanup/resolution not separately apportioned |
| Login end→dispatch start |0.011864464 | Unallocated gap |
| Refused dispatch |1.950047732 | Failure span, not worker execution/drain |
| Original collect→first refusal |15.257061198 | Sum of collection + two gaps + inclusive login + refused dispatch, no nested double count |
| Actual worker/drain/SWITCH/bindings/restoration |UNKNOWN | Not reached; NOT zero |
| Full successful component elapsed |UNKNOWN | Failure path does not persist original component_started/result aggregate |
| Host inside-run duration |210.985319621 | Separate host monotonic scope, including setup/finalization; not added to guest spans |

Original collect189646803929ns, unchanged deadline309646803929ns; refusal204903865127ns.
The refusal occurs within120s, **not** a SWITCH within120s. The controller does not restart this clock.
Independent confirmation after a valid SWITCH never occurred and therefore cannot be called admission
extension. Missing timings are not filled with receipt mtimes, wall-minus-monotonic arithmetic, polling
intervals or container measurements. Successful cleanup is observed, but its isolated latency is UNKNOWN.

### Storage, shutdown and retention

| Phase / cost | Bytes / result |
| --- | --- |
| Entry recorded free |14,986,055,680B;18,531,302 inodes |
| Explicit08 retirement allocated / actual df gain |883,904,512B /883,740,672B |
| Post-retirement free |15,869,538,304B |
| Previous observed prepared allocation / conservative preparation |2,741,899,264B /2,800,000,000B |
| Forecast post-image free |13,069,411,328B; forecast only |
| Conservative intermediate build allocation bound |8,500,000,000B; rootfs/trees/overlay/extraction accounted separately |
| Separate runtime reserve / sequential archive overlap reserve |600,000,000B /350,000,000B; not added to the earlier build peak |
| Actual build duration / sampled filesystem allocation delta |93.750844207s /6,220,115,968B |
| Sampled build minimum |9,647,599,616B;12GiB is **not** a throughout-build threshold |
| Actual prepared allocation after own scratch retirement |2,741,899,264B |
| Actual post-image launch admission |**13,125,619,712B**, strictly above12GiB by240,717,824B |
| Sampled minimum after admission through retention |12,820,520,960B; threshold applied at admission, not claimed throughout runtime |
| Three new archives allocated |785,571,840B; full decoded SHA256 and2,147,483,648B length each verified |
| Own raw blocks released minus archives |1,866,534,912B; no additional full raw restore |
| Retained host09 |921,116,672B, including archives, public payloads and physical evidence |
| Private09 evidence at publication |5,570,560B before its publication index; about5.6MB |
| Compact retained host08 / original private08 evidence |4,026,368B /655,360B |
| Final22:04:05 Data / root free |14,947,037,184B /10,564,931,584B |
| Final Data / root free inodes |18,530,680 /8,575,092 |

339 build samples, maximum gap0.340376s. Root-owned construction trees prevented complete `du` in320
samples: the6.220GB value is a filesystem-wide sampled allocation delta, not an exact own instantaneous
peak. The post-build sampler begins before scratch retirement; its earlier11,785,031,680B minimum is
not mislabeled as post-admission free. Data delta from recorded entry to publication is−39,018,496B;
root delta−15,552,512B is filesystem-wide, not attributed solely to this task. No large root scratch.

Actual exits: host driver1, failing RU command1, installer0, independent reader0. Both login children
are reaped with complete bounded stdout/empty stderr and no finalization errors. The outer guest runner
terminal result is retained; its OS exit code is not durably recorded and remains UNKNOWN rather than
being inferred from that JSON. Flush3/3 ACK PASS, graceful poweroff3/3, no forced fallback, harness
container removed, no own QEMU/process/socket references. The read-only sampler also exits0.

Archive integrity test plus full independent streaming decode/hash/length, unchanged raw metadata,
custody, external key bindings and live-reference checks precede each raw unlink. Durable restoration
manifest preserves authority and original technical failure; authority_removed=false. No CAS mutation,
global prune, shared-image deletion or old UNKNOWN retirement. Own preboot/prefix scratch removed only
after reference checks; test receipts retained. Physical evidence/raw observations were not rewritten.

### Separate current production snapshot

The old local preservation helper's historical `NRestarts=0` assertion failed: before entry, the host
network interruption caused six **automatic** OWNER restarts; journal contains `Network is unreachable`.
NEW reattached21:34:46. This historical assertion remains a failure, not a revised PASS. Immutable
preservation checks were independently completed; no existing physical host-admission guard was changed.

This concrete change justified one bounded read-only check, without waiting for due22:35:34.
Unchanged strict at **21:43:08UTC** confirms current scheduled-1797451505-d4cda2ec58c4e05c,
COMMITTED/CLEANED3/3, no owners, installed leaf/CRL27602/signatures/trust/floors and both directories.
Expiry17December00:05:34,8546s remaining; next due22:35:34. It is the same issuance, not a new one or a
NOOP promoted to issuance. Four NEW bindings, active HTTP/load and timer states read independently.
NEW PID1752575/InvocationID`284b249b037d4ffdad428b2f28bd9a65`/NRestarts6 stay unchanged from this fresh
entry through closeout. No manual renewal/restart/reload/repair, client change or authority mutation.
Historical orphan-intent completeness and fresh client traffic are not newly qualified; NL2 traffic
FAIL remains separate. Sandbox production connections/mutations **0/0**.

### Full-path budget and next decision

```text
139.473228s historical41 prefix through refused qualification
+ delta(successful qualification versus that refusal) [UNKNOWN]
- physically established full-path net savings G [UNKNOWN]
+ 3.463790850s observed exact login inclusive of its nested reader/cleanup [one sample]
+ successful drain/worker-to-SWITCH and required remaining tail checkpoints [UNKNOWN]
+ additional full StageExecutor authorization/ledger/checkpoint/readback costs [UNKNOWN]
+ in-flight/scheduling/IO variability and safety allowance [UNKNOWN]
= collect→SWITCH [NOT YET BOUNDED BY120s]
```

Post-SWITCH bindings and timer restoration remain additional unmeasured obligations. Component
post-setup collection is not automatically added to a historical prefix that already contains
collection, nor subtracted as savings. Baseline119.386887s and separate prerequisite setup are not G;
host microbenchmarks are not multiplied into savings. Historical40→41 spread8.252s is not a latency
bound. The idle login measurement removes one UNKNOWN only; it does not close the tail/full budget.

**Next full run NOT_READY; R2 NOT_ACCEPTED.** The concrete next dependency is a focused offline
reproduction of the hold precondition versus concurrent renewal/directory timer state, including the
remaining actual composition, without weakening guards. No further task or physical experiment starts
automatically. A future corrected component requires explicit authorization and fresh gates/resources.

Private evidence root: `/mnt/data/family-connect-work/exact-tail-component-20261216/login-physical09`;
retained runtime: `.../host09/fixture01`. Entry/prefix/negative/provenance/retirement records,
`measurements.json`, `physical-diagnosis.json`, `case09-restoration-manifest.json`, `closeout.json` and
`publication.json` bind this report. Source/capsules, exact argv/payload bindings, raw/typed observations,
authority and private state stay outside Git. SOURCE/OFFLINE preboot PASS; PHYSICAL login one-instance
accepted but component FAIL; PRODUCTION read-only current strict confirmed, apply0; full R2 NOT_ACCEPTED.

## Earlier EXACT-TAIL-COMPONENT — preboot host refusal, no physical attempt

Base/executable source **db98cb5eb3fb5155fd69fda0dfee86cca31b1462**. Single existing session/worktree;
no delegation/new worktrees. One new three-image preparation and one host invocation, **zero VM boots,
zero physical component experiments**, no bounded42/43/full natural-run. Production mutations0.
This block did **not** achieve the requested physical login qualification. The physical slot was not
consumed; the concrete refusal and preservation below are not a successful component or full-R2 result.

### Source and preboot

The supplied checkpoint manifest SHA256
`18b52cd826d577a91bcc1c7d2fa993e2bf5b0b6c690454a8225817b29bded979` was verified against its retained
bytes, all46 checkpoint capsule files and current source. Canonical46-file capsule digest:
`0e7e344e02e12095cf03f12127eec10058fa2ee0eba2f60e053d6097e9cb2232`.
Saved223-test log, both lifecycle REDs, final17+3 container cases and five reload scenarios were checked;
unchanged suites were not rerun. No frozen helper, pin, production caller or contract change.

Source preboot executed the real30-module import closure in the network-none base container at
`/opt/fc-source`, checked libsystemd symbols and a real owned pidfd. Final disks independently contain
the same libsystemd bytes. Both exact `/usr/sbin/sshd -t` and `-t -f /etc/ssh/sshd_config.fc-test`
executed successfully for all three roles, with expected host public identities/custody and independent
final-image source/config/metadata checks. Default-config RED reproduction also remained enabled.
UID993/private manager/PAM/agent/dynamic properties remain **RUNTIME_NOT_RUN**, not preboot acceptance.
DisposableLoginContext remains the physical entry; no SourceOfflineContext/container child boundary
was substituted. Test keys/anchor are separate; preparation had network=none/no production credentials.

Prepared fixture marker: `preview-sandbox-bf32e30e012d491b`. A real native recovery operation/plan,
post-setup collection, signed component authorization and operation-bound login manifest are created
only inside the prescribed runtime; none was reached. No old offline operation/path digest was demanded
of a new plan, and no fabricated manifest/admission was emitted to fill this gap.

### First refusal and exact correction

After the actual storage gate passed, unchanged `owner_week_issuance_launch.host` exited1 with
`ValueError:ISSUANCE_UNCOMMITTED_SOURCE`, stage `RESOURCE_SOURCE_IMAGE_ADMISSION`, physical_attempts0.
There is **no** harness `launch.intent.json`, VM container, boot intent, grant intent or component child.
Host admission elapsed1.078199945s. This is a preboot refusal, not an installer exit or partial login.

Cause was my private orchestration script, not the accepted login contract: it reused `save(path,value)`
from the retention utility as though it accepted a basename relative to its private directory. Five
host receipts were created in repository CWD, and the clean-tree guard correctly refused. The exact
original receipts were moved without rewriting into private evidence; the Git tree became clean.
The fix binds `save(name,value)` to `BASE/name`. Actual-file regression runs the original and corrected
functions in fresh isolated directories: RED writes in CWD; corrected code writes only in private BASE.
No guard was changed, no admission record deleted/reset and this namespace was **not retried**.

| Private driver provenance | SHA256 |
| --- | --- |
| Executed faulty launcher |a3843231cf9333fd8bb35ceb178ca016552885af1554a3b31a8bc2dae2450035 |
| Corrected, not physically executed launcher |c3eeb18ea397b264bbd60a0cc68da36e6b7f8862a3dbc2f0f81afdc21eef730e |

These are distinct operator-driver identities, not replacements under the accepted46-file capsule.
The rejected host invocation is durable and consumed as a host namespace, **not** as the authorized
physical experiment. Another preparation needs fresh resources and new admission, not receipt removal.

### Physical matrix and timing boundaries

| Requested interval/boundary | Actual result |
| --- | --- |
| Baseline/PAM/initial schedule and prerequisite setup |NOT_RUN |
| Grants, independent route, OWNER/carriers/qualification |NOT_RUN |
| Post-setup collection/authorization |NOT_RUN; original component clock never started |
| Disposable context/admission/source checks in guest |NOT_RUN; source/preboot checks are separate |
| Login install including protocol/cleanup |NOT_RUN; no child exit/signal to report |
| Nested independent login readback |NOT_RUN |
| Worker dispatch / drain / actual SWITCH |NOT_RUN, no effect timestamp |
| Switch confirmation / post-switch bindings |NOT_RUN |
| Own timer restoration / independent readback |NOT_RUN |
| Full component elapsed / unallocated remainder |NOT_APPLICABLE; no component entered |

Preparation child exit0; host admission exit1; component child absent. No VM means flush3/3, graceful
poweroff and forced fallback are **NOT_APPLICABLE**, not PASS. Independent reference/process/container
checks confirm no own VM runtime/sockets. Intended workload was idle/no injected HTTP/no production
clients; it was not physically exercised. No container/preboot duration is substituted for tail costs.

### Storage and retention

Only94 identical reproducible readiness-test binary cache copies were retired after SHA256/length,
metadata and live-reference/container/loop checks, retaining one complete copy per content hash and
restoration records.720,289,792B reclaimed. Test databases/configs/evidence, other images/volumes and
personal data untouched; no global prune. The private root is `exact-tail-component-20261216/login-physical08`;
prepared artifacts are `host08/fixture01`, both under `/mnt/data/family-connect-work`.
No large temporary archive/rootfs/extraction was placed on root.

Prior07 observed build peak6,219,321,344B and post-scratch2,741,542,912B informed the forecast; the old
incomplete4.2GB prediction was not used. New conservative peak8.5GB includes final disks/inputs2.8GB,
rootfs/base1.4GB, role tree/overlay1.5GB, debugfs extraction2.2GB and source/evidence margin0.6GB.
Runtime growth0.6GB and sequential archive overlap0.35GB were separately reserved/recorded. Role trees
and overlays are removed before extraction; each extraction is removed before the next role; rootfs/
clean-base are retired before VM admission, with test private keys retained separately.

Actual build minimum free **9,657,585,664B**; the12GiB launch gate is not a throughout-build threshold.
Actual post-image/scratch-retirement free **13,135,609,856B**, margin **250,707,968B** over12GiB;
prepared host allocation **2,741,899,264B**. This storage gate passed; the later clean-source gate did not.
Root-owned temporary trees made some host `du` samples unavailable. Sampled filesystem free minimum
is retained, but exact instantaneous exclusive-own allocated peak is UNKNOWN, not fabricated from `df`.

All three unbooted images were losslessly archived using the existing streaming reader: full decoded
SHA256 and2,147,483,648-byte length each, zstd integrity, metadata/custody, source bindings, reference
checks before unlink, durable restoration manifest. No large raw restore was created. Authority remains
retained (`authority_removed=false`); archival does not authorize removal or reclassify any old UNKNOWN.
43pins,65 historicalCAS and21 prior archives preserved;3 new unbooted archives counted separately.

Final measured free/inodes, retained sizes and the next-fresh-build deficit are recorded in the closeout
table below. A forecast is not another actual post-image admission. No further build/VM was started.

| Storage closeout,21:24:23UTC | Bytes / qualification |
| --- | --- |
| Entry LinuxData free / inodes |15,159,181,312 /18,531,754 |
| Final LinuxData free / inodes |14,990,868,480 /18,531,485 |
| Observed LinuxData free delta |-168,312,832; includes concurrent host allocations |
| Entry / final root free |10,586,308,608 /10,578,833,408 |
| Final root free inodes |8,575,415; no large archive scratch on root |
| Build filesystem peak delta / sample count |6,220,042,240 /323; filesystem-wide sampled value |
| Largest readable own allocated sample |4,082,511,872;305 samples unavailable, not an own-peak claim |
| Maximum storage sample gap |0.328752518s; instantaneous extrema not guaranteed |
| Own host08 retained / private evidence |887,930,880 /638,976 |
| Three new archives, included in host08 |783,704,064; raw images0 |
| Duplicate preboot-source scratch retired |1,671,168; matching retained capsule/reference checks |
| Forecast next fresh build at observed2,741,899,264B |12,248,969,216B left, below strict12GiB |
| Minimum additional bytes for that strict forecast |635,932,673, before further margin |
| Conservative2.8GB next-build deficit |694,033,409, before further margin |

The completed image preparation took89.339936537s on the host monotonic clock. It is not component
latency or savings. Next-build deficits are forecasts only; do not generate another triple merely to
repeat this known capacity refusal. Concrete retained objects are the three08 archives plus their fresh
test keys/anchor,46-file capsule, immutable failed host admission and custody/restoration manifests.
Protected earlier archives/CAS/authority were not deleted or repacked to make a new gate appear to pass.

### Production and full-path decision

No new strict call before due22:35:34UTC; the mandatory preservation check sees the unchanged local NEW
OWNER PID1038539/invocation, no restarts, existing healthy containers/agents. Last actual strict remains
**20:09:52UTC**, scheduled-1797451505-d4cda2ec58c4e05c, COMMITTED/CLEANED3/3/CRL27602,
expiry17December00:05:34UTC. It is not presented as a fresh material/bindings/timer PASS. No renewal,
restart/reload/repair, observer replay or production connections/mutations from the sandbox. NL2 traffic
FAIL remains separate; no claim about new issuance from service exits or NOOP.

```text
139.473228s historical41 prefix through refused qualification
+ delta(successful current qualification versus historical refusal) [UNKNOWN]
- physically proven full-path savings G [UNKNOWN]
+ successful exact login/drain/worker-to-SWITCH [UNKNOWN, not run here]
+ additional full StageExecutor authorization/ledger/checkpoint/readback costs [UNKNOWN]
+ in-flight workload and scheduling/IO/process variability [UNKNOWN]
```

Independent post-SWITCH bindings and timer restoration remain separate unmeasured obligations.
Historical8.252s variation is not an upper bound; baseline101.411s/113.825s and setup/host microbenchmarks
are not savings. **Next full run NOT_READY; R2 NOT_ACCEPTED.** The contract remains SOURCE/OFFLINE
qualified at the prior checkpoint, PHYSICAL_NOT_RUN, PRODUCTION_NOT_APPLIED. Do not automatically start
another component, bounded42/43 or natural-run after this closeout.

## LOGIN-CONTRACT-BINDING-R1 — lifecycle corrections and executable binding

Base819b3ece189c54f4643c03ae3c4e6f8c03f3960e. Same session/worktree; no delegation. New VM/images/
authority/component/bounded/natural-run **0**, production mutations **0**. Frozen helpers/pins and
historical06/07/39/40/41 outcomes are unchanged. No replay, rollback, raw-image copying or repacking.

### Current production, one due-triggered read-only block

At entry20:09:23UTC, due19:50:41 had passed. One bounded read-only block used the accepted NEW adapter/
plan and unchanged strict helper, with its existing90s bounded wait; no observer duplication/tick wait.

| Check | Independently observed result |
| --- | --- |
| RU clock / strict snapshot |20:09:42 / **20:09:52UTC** |
| Real new scheduled issuance |`scheduled-1797451505-d4cda2ec58c4e05c`, different from baselineedc81afb |
| Transaction / terminals / owners |COMMITTED, commit_decided; CLEANED verified3/3, owners absent3/3 |
| Installed material / validation |Leaf/CRL27602, signatures/trust/floors and both directories verified |
| Expiry / headroom / due |17December00:05:34UTC /14142s /16December22:35:34UTC |
| Latest completed renewal |20:05:05–20:06:14UTC, invocationd1f712c30bcd490ca908994f7ef94171 |
| Latest completed directory |20:09:08–20:09:13UTC, invocationebe4edfda8cc4aca88511d39e4cb561a |
| NEW OWNER |Active/running PID1038539, invocation6909ee0035c34e358862be30371abf59, NRestarts0 |
| Consumers / timers |Four bindings plus live HTTP/load; renewal/directory active/waiting, definitions retained |

Service success is not the issuance proof: strict reconciled the actual new generation/material.
Current transaction intents are covered, not a global orphan-intent inventory. Product rows/client
traffic are not newly qualified; NL2 traffic remains a separate FAIL. No manual renewal, restart,
reload, repair, grant/authority change or second strict query. Production259.5 reload remains NOT_RUN.

### Deterministic RED and corrected lifecycle

Private `reproduce.py` ran original819b3ece methods, with only external observation boundaries isolated.
The real child wrote stderr and exited23. A process-start boundary explicitly waited/reaped before
the actual `/proc/<pid>/exe` read; no sleep lottery. Original run_child raised FileNotFoundError,
left failure=None and only installer.intent.json; exit/stderr were recoverable solely by the diagnostic
caller. Original close also returned normally after closing a pipe occupying its lost pidfd number.
`red.json` preserves both observations; these are not historical-operation reclassifications.

Corrected spawn, identity registration, communication and finalization share one failure boundary.
Popen failure returns no child handle (not a fabricated exit/reap); early exit/signal and failed identity
reads retain actual returncode/signal, bounded stdout/stderr and reap status. Pipe output is drained
with at most4MiB retained per stream; truncation refuses acceptance. Timeout terminates the owned child
group and performs bounded reap/drain. Unconfirmed cleanup is UNKNOWN. Primary error is latched;
diagnostic-publication errors are separate and have a best-effort finalization record. If all storage
writes fail, in-memory diagnostics/previous durable intent remain, never a successful terminal.

OwnedPidfd holds a private duplicate of the original kernel object, checks descriptor type/device/inode,
and latches detected loss. It never substitutes the duplicate/new pidfd to continue acceptance. Close
only closes matching owned objects, leaves a reused pipe/socket untouched and is idempotent. The trust
model is the existing trusted controller: no hostile concurrent same-process close/dup2 is claimed to
be prevented. Its own close paths are serialized. Normal close releases both descriptors without leaks.

Cleanup shuts down a pending socket request and checks that its worker actually ended. A timed join
with a live worker returns worker_stopped=false, retains its pidfd and latches UNKNOWN. Repeated cleanup
can finish after that worker stops. Even a late refusal after native validation prevents a component
login resolution/receipt and the subsequent switch. Cleanup success never changes an operation outcome.

### Executable call map and real context provenance

`tail.component_tail → post_setup_collection → existing signed component authorization →
DisposableLoginContext → measured(login-install) → login_binding.execute → derivative installer →
LifetimeController → independent LOGIN_READBACK → DisposableComponentAcceptance → verified cleanup →
command resolution + existing component receipt → existing rebind/status/bindings/timer-restoration`.

The production backend/primitives/accepted installer/native acceptance remain untouched. Only the
disposable component call site selects the new implementation; it no longer calls install_bound_login
or read_bound_login. No global monkeypatch or dispatch through the former login implementation.

| Input / boundary | Actual source and enforced binding |
| --- | --- |
| Plan/config/operation/target |Existing native-plan bytes/SHA, candidate generation,0400 owner config, actual OWNER unit |
| Original collect clock |Existing post-setup-collection started_monotonic_ns and boot_id; signed inventory hash; exactly the same component admission120s |
| Scope/admission |Existing root-owned fixture marker, UID993/home/runtime, exact role network, capsule and existing test-anchor signature; production credentials excluded |
| Source custody |46-file capsule verification and30 real import origins under /opt/fc-source; frozen inputs and new derived hashes distinct |
| Installer / reader argv |`/usr/bin/python3 -I <native-plan>/owner-package/scoped-login.py --install`; `/usr/bin/python3 -I -c <unchanged LOGIN_READBACK>` |
| Reader payload |Exact script path and hash of newly rendered derivative; no former login bytes fallback |
| Intent/resolution |Existing measured login-install intent; actual command/admission/intent hashes in native envelope, one-shot live witnesses, component-only resolution; no APPLIED/full-R2 stage |
| Runtime prerequisites |Required libsystemd symbols, pidfd, UID993 /run/user/993 mode0700/private manager, exact requested systemd properties/typed reads |

DisposableLoginContext checks the actual persisted collection/plan, existing signed authorization,
source capsule and sandbox network. It does not manufacture a full StageExecutor execution context.
Controller creation reuses that verified context's collect_ns; it does not start a new deadline.
The separately named SourceOfflineContext is accepted only at the existing isolated-container test
boundary and is rejected by DISPOSABLE_COMPONENT controller/acceptance. Neither a mode string nor a
JSON object grants admission. Separate acceptance classes share substantive predicates; no offline
verdict is relabeled physical/full-R2 acceptance. Production callers still use their original guards.

The binding manifest records module paths/origins/hashes, frozen tool/login inputs, review require/
digest/command_record function hashes, protocol bytes, derivative bytes, transformed native method,
and exact argv/payloads. All new lazy imports are explicitly covered and regression-checked. Existing
frozen dynamic helpers retain their original pins. Protocol remains v3; binding schema is
`fc-disposable-login-binding-v1`, with distinct source hashes rather than borrowed acceptance.

### Checks and remaining qualification boundary

**223 targeted pytest cases PASS**: lifecycle, binding, contract, component, image/capsule checks and
affected original adapter/native predicates. Real OS regressions cover deterministic exit23/signal/
identity loss, Popen failure, diagnostic-write failure, pipe/socket FD reuse, sticky descriptor loss,
repeat close, real worker termination versus join timeout, bounded output and timeout/reap/no replay.

Final sealed isolated systemd259.9 run passes **17 prior composition cases +3 bound-composition cases**
(positive, lost ACK, late foreign request), and preserves **five reload/enable scenarios**. The positive
bound path executes the shared new binding pipeline, actual installer/catalog/readers/native predicates
and schema round trip. Both negative bound paths leave no resolution or component receipt; no next
effect executes. Real manager/processes/FDs/IPC/files are used. Explicit substitutions: inert OWNER,
agent-selection/logind boundaries, synthetic SOURCE_OFFLINE context, and child wrapper for those
OS/auth boundaries. Intended exact argv/payloads are recorded independently of wrapper argv. This is
not UID993 guest admission, actual SSH/PAM/transport qualification or full component performance.

Retained failed diagnostics include a too-long Unix socket test path, a test-only NUL environment
address, and an initial overly eager closure importer loading an unused host-only test module without
control. Final closure covers real top-level imports plus the enumerated new lazy dependencies;
the actual new pipeline was rerun on sealed bytes. These were source/offline iterations, not VM attempts.

- SOURCE: lifecycle fixes and exact disposable call site/manifest implemented; original guards preserved.
- OFFLINE: targeted tests and real isolated four-participant/binding integration qualified as described.
- PHYSICAL: NOT_RUN; no new VM/image/authority or component/bounded/natural-run.
- PRODUCTION: fresh material/control proof20:09:52, mutations0; candidate not installed.

Ready for review/delivery into a freshly authorized exact component, not automatic physical dispatch.
There is no remaining unimplemented login linkage primitive. Remaining gates are the fresh disposable
operation/authority/images, actual post-image storage/admission/UID993 checks and physical qualification.
Successful exact login/drain/SWITCH timings, variability, missing full StageExecutor costs and120s
collect→SWITCH budget remain UNKNOWN; container durations are not substitutes. **R2 NOT_ACCEPTED**.

### Source identity and preservation

| Source | SHA256 |
| --- | --- |
| owner_week_login_contract.py |833a856e3dc6af27c8910c1a669566f2b72a08d0a71b33ce07c191ab22396e17 |
| owner_week_login_lifecycle.py |0f075535bfaa872276378e5c4da1d0b66860fc384e91bc605f784db57dfd55ab |
| owner_week_login_binding.py |c93d4ec371747ce0c75a622ba247f3324539d9bc84c14054bc30482ae00d7841 |
| owner_week_login_contract_adapter.py |73feaced6b1a1570e3003613457b81c557f249cc358ff4a6a9974725276fe8cd |
| owner_week_tail_component.py |0f717aff736b95e500fc58845606030ed04fe93adada7cc24dbb97e0e4a761d7 |
| owner_week_issuance_runtime.py |14f7633da132b5d77a74db6f5083cd3961b7a0e88e5619d81373f0a33ccd748d |

Private retained root: `/mnt/data/family-connect-work/exact-tail-component-20261216/login-contract-binding-r1/`.
`source-manifest.json`, read-only46-file source capsule, test-source manifest/copies and final
`sealed/binding-positive/login-v3/composition.json` bind the exact bytes and integration evidence.
No private observations, state, keys or source capsule enter Git.43pins,65 historicalCAS manifests,
21 archived-image hashes,459 historical files and executed07's40-file capsule rechecked unchanged.
OLD uses its already-retained failed baseline, not a fabricated live status. NEW identity, original
containers and SSH-agent preserved; no authority removed or old outcome altered.

Four own stopped diagnostic containers retired after exit/PID0 checks; no shared images/volumes
deleted. Six own completed scratch trees (31,498,240B) removed after process/fd/map/mount/loop and
active-container reference checks. Retained evidence/source19,173,376B at20:28:43UTC.

| Snapshot | LinuxData free bytes / inodes | Root free bytes / inodes |
| --- | --- | --- |
| Entry20:09:23UTC |15,179,579,392 /18,532,966 |10,590,728,192 /8,574,983 |
| Closeout20:28:43UTC |15,160,291,328 /18,531,780 |10,577,854,464 /8,575,550 |

Whole-filesystem free deltas: Data−19,288,064B, root−12,873,728B; concurrent host writes are not
attributed to this task. Later small documentation/Git/publication writes are outside this snapshot.
No archive scratch on root and no post-image admission claim: no images were prepared in this block.

## LOGIN-INVARIANCE-CONTRACT-R1 — coordinated source/offline candidate

Base626676ef415dbd42bc976866bb65635d3f6f0f40. Single session, existing worktree/branch. New VM,
images, authority, component, bounded42/43 and natural-run attempts **0**; production mutations **0**.
Historical06/07/39/40/41 outcomes are unchanged; no replay, rollback, receipt rewrite or authority removal.

### Current production, independently observed first

One accepted NEW adapter/plan read-only block **18:35:25–18:35:34UTC**, no future tick wait or duplicate
observer. Unchanged strict helper returns **COMMITTED_CLEANED_CURRENT at18:35:31UTC** for real issuance
`scheduled-1797441601-edc81afba6adbb6a`, different from the17:11 baseline852f2bdc8c926522. The actual
RU clock read is18:35:26UTC. Current transaction is COMMITTED/commit_decided, CLEANED receipts3/3
verified, owners null3/3. Installed leaf/CRL, signatures/trust/floors and both RU↔NL directories pass;
CRL sequence27601. Leaf/CRL expiry **21:20:41UTC**, remaining **9910s** at strict read; due **19:50:41UTC**
under the existing90m policy. Directory expiries21:21:11/21:21:13UTC, not substituted for leaf expiry.

NEW recovery-20261216-105023-0d047486 is active, PID1038539, invocation6909ee0035c34e358862be30371abf59,
NRestarts0. Four bindings and actual HTTP/load process/socket namespace checks succeed. Both timers
are active/waiting/enabled, no drop-ins or NeedDaemonReload. No renewal/restart/repair/reload/grant/
client/authority change occurred. Successful service exit/NOOP is not the issuance proof: the fresh
committed transaction, installed material and independent terminals are. Current transaction intents
are reconciled by those terminals; absence of every unrelated historical orphan intent was **not
enumerated**. No new client traffic or product-row proof; NL2 traffic remains its separate FAIL.
No new claim about production259.5 reload behavior is made.

### Review findings and one supported contract

Original before/after raw ExecStart equality is invalid across reload on the qualified259.9 build.
Frozen originals remain unchanged. Existing login/catalog/acceptance code had **no mandatory effective
Restart/UMask comparison**; hashing the unit does not alone protect effective manager properties.
RED tests reproduce that the old review predicate accepts changed Restart/UMask, and rejects an
unchanged lifetime merely because now is >5s after its initial read.

`fc-owner-login-invariance-v3-source-offline` supports the intended **transient Type=exec** OWNER only:
Restart=on-failure, RestartUSec=5s, RestartPreventExitStatus=78, StartLimitIntervalUSec=0, UMask=0077,
and **empty DropInPaths**. This is not a universal systemd property validator. Persistent controls
remain useful reproductions, not supported production OWNER contracts. Typed planned executable/
argv/flags must match the exact OWNER command; flags are empty. Both loaded executable identity and
its current on-disk binding are checked, together with source/config/unit bytes and metadata.

| Invariant | Trusted source | Checking participants | Negative coverage | Version/binding |
| --- | --- | --- | --- | --- |
| Effective command and declared semantics | Independent typed D-Bus reads, original bound plan, fixed OWNER command | Installer before/after; catalog; reader; native acceptance through common controller | Executable/argv/flags, Restart/UMask/other declared properties, drop-in changes | v3 witness/catalog; typed ExecStart and ExecStartEx, raw preserved |
| Continuous OWNER identity/lifetime | Controller-owned pidfd, kernel /proc and SO_PEERCRED, boot/starttime/invocation/cgroup | All four, including final independent process read | Owner death, descriptor loss, PID/invocation/start/executable changes, actual collector SIGKILL | Scope-bound one-shot live channel, not JSON liveness |
| Protected resources | Race-checked file reads, metadata/hash; original catalog predicates | Installer/catalog; independent installed_status; original native resource checks | Source/config/unit/path/hash/mode/inode and disk-executable substitution | New derived source SHA; existing installed receipt format remains source-bound |
| Freshness and causality | Trusted caller's original collect monotonic clock, controller action timestamp, separate final reads | Every controller checkpoint and native acceptance | Old/future baseline/final, expired window, invalid order, original120s exhausted | No admission-clock reset; authority expiry checked separately |
| Operation/plan/target and provenance | Bound plan/config and derivative constants, peer PID/start/executable, nonce/sequence | Installer/catalog/readers and native resolver input | Foreign plan, forged collector, foreign nonce/peer, substituted witness | New schema and honest renderer/acceptance-method hashes |
| Completion vs UNKNOWN | Durable exclusive intent, actual helper result, independent reader, live controller registry | Catalog finish/status plus derived native acceptance | Partial install, lost ACK, absent terminals, collector loss, witness replay, raw contradiction | SOURCE_OFFLINE_ONLY; no APPLIED/full-R2 stage terminal |

Baseline freshness is **≤5s at the start of the permitted action**, not ≤5s at installation completion.
Final read freshness is separately≤5s against the controller's current wall and monotonic clocks.
Observations must be nonfuture, internally ordered and within the original caller-supplied collect
interval capped strictly below120s. The same pidfd remains held throughout; its descriptor/proc
identity is checked at each boundary. No separate login admission clock is started. Plan/authorization
expiry is independently enforced. The synthetic source/offline execution context is explicitly not
a full StageExecutor admission; production must still supply its original admitted context.

### Concrete connected implementation and trust boundary

`owner_week_login_contract_adapter.render` derives from the unchanged accepted installer and existing
scoped adapter using checked preimages. It injects one shared reader/protocol and replaces only the
cross-install raw-equality rules. Original accepted_inputs, agent requirement, scope/expiry, exclusive
files, unit/enablement, linger and resource predicates remain. Catalog prestate/finish/status carry
the new version and live witness. LOGIN_READBACK remains the actual original program and executes
the new source-bound installed_status/r1_owner_process. The separate cold-launch r1 process check is
retained for its original launcher context; its within-one-read consistency check is not substituted
for installation lifetime evidence and does not restore cross-reload raw equality.

Derived `SourceOfflineAcceptance.login` executes the original native acceptance implementation with
its single raw comparison replaced by live-controller validation; all remaining original resource,
scope, source, settings, launcher and process predicates execute. Adapter and transformed method have
their **own source hashes**, not the original acceptance identity. Production resolver/StageExecutor
imports remain unchanged. No caller receives production admission or full acceptance from this class.

The finite `LifetimeController` is a trusted caller-owned object, not a new service/PKI. It reads the
actual plan/config/source, captures baseline and opens the OWNER pidfd before any installer writes.
It records a durable exclusive operation intent, owns a private Unix SOCK_SEQPACKET endpoint, and
spawns the two exact composition children. Kernel peer credentials plus registered child PID,
starttime, executable and argv bind each request to the child actually launched by this controller.
The reader checks its actual parent/boot/start/source/executable and server SO_PEERCRED. Each scope-
bound nonce/sequence is single-use; an independent reader takes its own real D-Bus/proc/file snapshot,
which must agree with the collector's separately captured facts. The final acceptance object compares
the returned witnesses with the live registry, not merely a producer hash or boolean.

The trusted boundary is the already-authorized controller and its source-bound child execution path;
same-UID code execution inside that controller is not an untrusted JSON interface. The protocol is
not standalone authorization, and the SOURCE_OFFLINE context does not replace full admission. A fake
JSON boolean/digest/review verdict cannot instantiate the required controller or satisfy the live
channel. A missing channel/ACK/descriptor, changed parent, stale/foreign/reused proof or inconsistent
read produces UNKNOWN/no replay; no next modifying call or native acceptance follows. Timeout kills
only the controller's own child process group. Source-level intent/result records are diagnostics,
never fabricated full-R2 APPLIED terminals. Closed or dead collectors cannot later be reconstructed
from their JSON files to authorize replay; ordinary reconciliation remains read-only/UNKNOWN.

### Executed checks and explicit substitutions

Final `entry-qualified` container run uses the existing immutable base7110fc4a, no new image.
Systemd **259.9-0ubuntu0.1**, manager SHAa37f481d and systemctl SHA639bce3c (full hashes retained).
Unlike the initial diagnostic bootstrap, exact installer composition runs as isolated UID1000 with
its own user-manager, home/runtime directories and delegated container-only cgroup subtree. Network
none, read-only image, private namespaces; no host bus, host agent, credentials, device/KVM mount or
host manager action. Root bootstrap capabilities are restricted to its own namespace setup/custody;
the actual composition children are unprivileged.

Real boundaries: transient OWNER, systemd-analyze/daemon-reload/enable--now, installer/catalog files,
independent reader subprocess, kernel peer credentials, held pidfd, source/native predicates.
Explicit substitutions: inert Python OWNER/config instead of transport, synthetic original context/
envelope instead of admission, agent-selection boundary returns an inert path (no authentication
claim), and logind Linger=no boundary because this container has no login session manager. No authority
or SSH key is generated. There are no production clients or HTTP requests; this is not a tail workload.

Final matrix: **17 cases =2 positives +15 negatives**, plus **all five existing reload/enable cases**.
Both ordinary and >5s positive cases reach begin → catalog prestate → install finish → catalog finish
→ installed status → independent read-status → independent read-process → source-only native acceptance.
Restart/UMask effective changes, lost descriptor and owner death refuse before installer effects.
Partial install and lost-ACK cases preserve real partial files/enablement without installed/resources
terminals. Lost collector, foreign peer/nonce, forged/reused witness and contradictory outer raw reads
cannot yield native acceptance even where installer files already exist. Actual SIGKILL of the
collector closes its lifetime; the independent child rejects the changed parent, and reconciliation
retains UNKNOWN. All five reload/enable cases still refute raw ExecStart invariance.

**172 distinct targeted regressions** across retained logs:56 current-contract,47 prior-review,
56 original adapter/native-acceptance and13 actual-child cases. No unchanged large suite rerun.
An initial run under inherited umask002 produced9 child-fixture UNSAFE_LOCAL_FILE failures (0664
plan files); those logs remain. The13 child cases pass under required private umask077 without any
guard relaxation or unrelated fixture edits. Early private container diagnostics also retain root-UID
refusal, missing synthetic config path and wrong harness reader key; the final composition uses UID1000
and the actual reader payload contract. Historical06's lost inner error is not reinterpreted.
Both parent and child test entrypoints enforce private-container prerequisites before dispatch;
the actual child-entry regression rejects an attempted host execution. The final container run
repeats the17 composition cases and five reload/enable scenarios after this fixture-only hardening.

The >5s interval proves only corrected freshness semantics under continuous observation. It is not
successful exact login/drain/SWITCH timing, a production latency bound, full R2 savings or an admission
extension. Successful exact tail, G, missing full StageExecutor checkpoints and variability remain
UNKNOWN; no zero substitution and no closed120s budget.

### Result boundary and next gate

- SOURCE: coordinated, versioned derivative implemented; frozen inputs and production paths unchanged.
- OFFLINE: targeted tests and real disposable four-participant integration verified with stated substitutions.
- PHYSICAL COMPONENT: NOT_RUN in this block; no new timing acceptance, no VM/images/authority.
- PRODUCTION: current material/control readback verified at18:35:31; mutations0, candidate not installed.

The selected source/offline composition has no missing lifetime primitive. Before an exact component,
review/authorize the new source/protocol and bind its distinct hashes into a fresh permitted disposable
composition using the original execution context. Do not silently substitute it for frozen accepted
helpers/pins. Physical auth/PAM/transport/tail and full-R2 qualification remain outstanding. No fresh
component,42/43 or natural-run is automatically authorized; **R2 NOT_ACCEPTED**.

Private evidence root: `/mnt/data/family-connect-work/exact-tail-component-20261216/login-invariance-contract-r1/`.
Production snapshots, actual typed/raw witnesses, child streams, failed diagnostic iterations and
final entry-qualified integration are retained locally, not committed. Preservation/storage closeout
is recorded separately alongside source/custody hashes and reference checks.

### Source identity and preservation closeout

| Candidate source | SHA256 |
| --- | --- |
| owner_week_login_contract.py | d7342a1b7c339bed49de26ab7e8f3646f2cdd784bebee17ee33db16ac5c183c9 |
| owner_week_login_contract_adapter.py | e4499182c5621356fbbfe0089b27bad34f618e7408a4fa16fd4c46288d2d1b4d |
| owner_week_login_systemd_probe.py | b8dae755ae440ed15cad434bf710ce48dd87d18c40b287514b7254cdaba0e431 |
| login_contract_runtime.py (test only) | 1772ef71c56abafcabcfa1699e2ccf6442cacf96a543c8a9c5f9efae6f8106f0 |

`source-manifest.json` binds nine retained source/test files and the transformed native method;
`sealed-source/` holds read-only copies. `source-manifest-entry.json` retains that manifest's digest
and updates only the two test files; their read-only copies are in `sealed-entry-source/`. Final
runtime provenance and acceptance-source hash match the unchanged candidate bytes. Baseline native
acceptance57bd00d2 and adaptercdb83fe7 remain unchanged. No new helper is assigned an old pin or
accepted production identity.

43pins,65 historicalCAS manifests,459 historical files,21 prior archive compressed hashes and the
executed07's40-file source capsule rechecked unchanged. This reuses prior verified lossless custody;
no image decode/repack/copy, CAS deletion or authority removal. The preservation audit explicitly
compares OLD against the previously retained failed/MainPID0 baseline, not its obsolete active state;
the original audit source is unchanged. NEW identity, existing healthy containers and agent processes
are preserved. Ten **own stopped diagnostic containers** (including retained failed iterations) were
removed only after independent exit/PID0 readback; no shared images/volumes were deleted.

All seven own pytest scratch trees were checked with the established process/fd/map/mount/loop
reference auditor, plus active container mounts, before deletion: **10,063,872B** retired. Retained
private evidence/source **29,151,232B** at19:12:17UTC includes raw/typed observations, all debug and
qualified child streams/results, closed-channel records, source/provenance and preservation receipts.
Large archive scratch was never placed on root; no new VM/image/authority allocation occurred.

| Snapshot | LinuxData free bytes / inodes | Root free bytes / inodes |
| --- | --- | --- |
| Entry18:35:25UTC | 15,209,926,656 /18,535,025 | 10,604,113,920 /8,575,553 |
| Closeout19:04:23UTC | 15,184,400,384 /18,533,231 | 10,589,069,312 /8,575,451 |
| Supplement19:12:17UTC | 15,180,656,640 /18,532,993 | 10,592,088,064 /8,575,401 |

Final LinuxData free delta−29,270,016B; root delta−12,025,856B. These are whole-filesystem observations,
not an attribution of concurrent host writes to this task. Own retained/scratch allocations are
reported separately. Subsequent small documentation/Git writes are outside this timed snapshot.
No post-image admission gate was needed or claimed: there were no new images or physical attempts.

## CURRENT-READBACK + LOGIN-SYSTEMD-INVARIANCE-R1 — no new component attempt

Base **34b7585fcba854d9a53f41c3d90b858a571e2022**, same session/existing worktree. New VM/component/
bounded/natural-run attempts **0**, new images/authority **0**, production mutations **0**. No delegation,
new worktree, replay, repair or rollback.07 remains partial login UNKNOWN/NOT_ACCEPTED; its original
before/after, child result, partial files/enablement, absent terminals, authority and compressed images
are unchanged.06's lost inner reason remains UNKNOWN; this experiment does not rewrite either outcome.

### CURRENT_PRODUCTION_HEALTH — current material/control proof, not traffic acceptance

Bounded control work ran17:09–17:15UTC, within8minutes. The accepted NEW adapter/immutable plan
recovery-20261216-105023-0d047486 /5a993e20 and unchanged strict verifier were used, with its existing
bounded read-only wait90s. No previous observer was restarted or duplicated; no future timer tick was
awaited. Fresh result **17:11:31UTC COMMITTED_CLEANED_CURRENT**, not the previous13:16 PASS:

| Check | Fresh result |
| --- | --- |
| Current actual issuance | `scheduled-1797431693-852f2bdc8c926522`; different from old observer's transaction |
| Coordinator / terminals / owners | COMMITTED, commit_decided=true; CLEANED verified3/3; owners absent3/3 |
| Installed leaf/CRL / signatures / trust / floors | Strict validated on RU/NL1/NL2, matching current archive and trust anchors; CRL sequence27600 |
| Material expiry / remaining | Leaf and CRL18:35:33UTC;5042s headroom at17:11:31 |
| Both directories | RU and respective NL hashes/validation agree; NL1 expiry18:36:03, NL2 expiry18:36:06UTC |
| Fresh RU clock | Independent read17:15:00UTC; calculated remaining4833s at that clock, not a second strict proof |
| Policy due |17:05:33UTC from expiry−90m existing policy; already due, not permission to renew |
| Renewal last completed invocation |17:04:58–17:05:09UTC, inactive/success/exit0; invocationdaa4f00d5ad84a318c19997b5980ba84 |
| Directory last completed invocation |17:10:45–17:11:27UTC, inactive/success/exit0; invocationf70efb4dbfc74cf7ba6072a10264ed84 |
| NEW OWNER | Active/running, unchanged PID1038539/invocation6909ee0035c34e358862be30371abf59/NRestarts0 |
| Four consumers | Existing substantive BINDING_READBACK validates definitions; live HTTP/load namespaces/sockets and scheduled renewal/directory NEW bindings verify |
| Timers | Renewal/directory active; no holds, restart, definition/enablement change by this task |

The current scheduled transaction is genuine issuance with independently checked archive/current
material, not a NOOP inferred from service success. Conversely, last completed service success is
**not** another issuance: current committed generation remains the one above. Renewal/directory journal
queries timed out (including12s/45s journal bounds and corresponding transport limits); stderr/timeouts
are retained. Exact latest NOOP stdout and historical post-due invocation ID/start are **UNKNOWN**.
Strict's trust/floor proof uses the pinned node validator and CURRENT_CRL_FLOOR_MISMATCH check, not
service statuses. Protected product rows explicitly remain NOT_ASSESSED_NO_ISSUANCE_PERFORMED.
No new client DNS/HTTPS/egress test was run; **NL2 traffic FAIL remains separate**.

Observer timing has concrete but limited evidence. Its final14:31:07 snapshot has renewal timer
LastTrigger14:19:50UTC and completed service14:19:50–14:20:01, inactive, before due14:20:25. Thus no
post-due timer trigger was yet witnessed when it ended. The newly verified scheduled operation embeds
14:34:53UTC in its ID, after that observer ended. That ID timestamp is **not** a measured systemd
invocation start. The exact first post-due invocation timestamp could not be recovered in the bounded
journal reads; no unsupported exact causal timeline or manual-renewal recommendation follows.
No assertion about material/traffic after the explicitly timestamped snapshot is made.

### Exact isolated runtime and trigger

Existing guest base image reused, without creating an image:
`sha256:7110fc4a8e406dc110113d8e51d3934a41908a8a51eade613ac778ad5305179b`.
Temporary container has network=none, private PID/mount/cgroup namespaces, read-only rootfs and own
tmpfs `/run`, `/tmp`, `/root`; own user manager/runtime under `/run/user/0`. Only probe/review code and
the frozen public helper source are read-only bind mounts; its own evidence directory is writable.
No host user-manager/D-Bus/SSH-agent socket, production credential, KVM/device, published listener or
host cgroup namespace is connected. SYS_ADMIN permits remounting only its private cgroup subtree;
DAC_OVERRIDE permits reading the fixed0400 source bind and writing its own host-owned evidence folder.
Not privileged; no host PID namespace in the reproducer. The separate existing reference auditor is
read-only and is not the systemd test runtime.

Manager/build **259.9-0ubuntu0.1**, executable SHA256
`a37f481da20c11ba2b5d06fcf549f3a0afdbfd903c7694411295e39f11f34234`;
systemctl SHA256 `639bce3ce5c06b605079ea56f74e3f08216ddffcfa76e11f62073aa775180082`, exactly matching07
preboot's pinned guest executable. The same immutable base supplies the manager/libraries; no new
guest image extraction was performed. An isolated manager Version read also reports259.9.
Production OWNER manager reports **259.5-0ubuntu3.4**, observed read-only; on-disk manager SHA256
`3c4b78ddb68e29e23da0465dd273f1ee82f5b9439ebfcec9798b395c05a2c1e3`, systemctl
`6394f5e8df92878184de9d4dfb7ac242471cb09daf89d23be4e81ae17e9c03b2`.
Reading that running manager's `/proc/6270/exe` was permission-denied: running-process binary hash
**UNKNOWN**, not replaced by the on-disk hash. Production reload/enable behavior **NOT_RUN**.

Concrete reproducer: `scripts/owner_week_login_systemd_probe.py`, executed **inside the isolated
container only**. Fresh inert OWNER is `/usr/bin/python3.14 -I /tmp/fc-invariance/owner.py --config
/tmp/fc-invariance/owner.json`; fresh launcher is an inert oneshot `/usr/bin/true`. Baseline has nonzero
start/PID accounting. Each case holds the original pidfd until after observations/review and stops
only its own test unit. Both original split sequence and final review candidate execute real systemd:

| Fresh case | Sequence after starting OWNER | First accounting-changing command |
| --- | --- | --- |
| transient-split | daemon-reload → enable launcher → start launcher | daemon-reload |
| persistent-split | daemon-reload → enable launcher → start launcher | daemon-reload |
| transient-enable | enable launcher → start launcher | enable (implicit reload) |
| transient-exact | systemd-analyze --user verify → daemon-reload → enable --now | daemon-reload; verify alone unchanged |
| transient-intended-exact | Same exact commands; intended Restart/UMask properties | daemon-reload |

Intended transient creation includes Type=exec, Restart=on-failure, RestartSec=5,
RestartPreventExitStatus=78, StartLimitIntervalSec=0 and UMask=0077 from frozen route.forward's
systemd-run composition. Actual production OWNER is also transient Type=exec under
`/run/user/1000/systemd/transient/`, with no drop-ins. Its unchanged process/source/config/typed command
were read independently without invoking reload/enable. Persistent control needs configuration load
**before the process starts**, not a pre-reload of a live OWNER to erase its baseline.
The exact installer command tuple is AST-selected from source pinned to
`5ffbcad535d7d576f5d1ffbe87880bf8e21c4c79286bb943a121131f65aad7f2`; no command is omitted or replaced
with a successful stub. This executes the actual systemd command composition, **not** full installer
authorization/agent/file-protocol acceptance. Substitutions are explicit: inert process/config and
launcher, container root user rather than PAM login, no real SSH-agent/credentials, no real consumers.

Final intended source run contains five cases/19 observations. Every step retains full raw ExecStart,
typed D-Bus ExecStart `a(sasbttttuii)` and ExecStartEx `a(sasasttttuii)`, confirmation reads, flags/argv,
runtime timestamps/PID/status, MainPID/InvocationID/ExecMainStartTimestampMonotonic, boot ID, /proc
starttime/argv/executable/hash/cgroup, unit/source/config hashes/metadata and pidfd evidence. Typed
reads use libsystemd's direct private D-Bus connection, not parsed/truncated systemctl text.
Early harness probes retained their own failures (0400 bind permission, unavailable session-bus
registration); direct private-bus typed reading resolved that harness access issue. They are not07
failures, VM/component attempts, or evidence that production is unhealthy.

**RAW_EXECSTART_INVARIANCE: REFUTED on259.9.** Reload resets both start timestamps and execution PID
to zero, leaving end/status fields zero; command/argv/flags remain identical. MainPID/InvocationID,
ExecMainStartTimestampMonotonic, /proc starttime/executable/argv/cgroup and source/config/unit bytes
remain equal, and the continuously held pidfd stays non-readable. This is systemd accounting reset,
not a configuration or process replacement.07's raw before/after is consistent with this reproduced
trigger, but07 has no newly invented intermediate observations and keeps its original refusal.

Official semantic references, also retained locally with hashes:
[systemd259 D-Bus interface](https://github.com/systemd/systemd/blob/v259/man/org.freedesktop.systemd1.xml)
defines ExecStart as command plus runtime timestamps/PID/status;
[systemctl259](https://github.com/systemd/systemd/blob/v259/man/systemctl.xml) documents enable's
equivalent daemon-reload. Historical upstream issue numbers are not used as proof. A mock returning
a constant ExecStart string cannot qualify this contract.

### Contract map, fixture compatibility and unwired candidate

| Existing path | Contract / remaining problem |
| --- | --- |
| Frozen install(), lines403–409 | Actual verify/reload/enable--now then raw MainPID/InvocationID/ExecStart equality; rejects accounting reset |
| r2_catalog_prestate / r2_catalog_finish | Binds operation/plan/config/expiry, file custody/unit/enablement/linger; finish repeats the same raw comparison |
| NativeCommandAcceptance.login | Independent source/settings/unit/catalog/scope/boot/starttime checks, but repeats raw ExecStart equality against original owner |
| LOGIN_READBACK → installed_status/r2_catalog_status → r1_owner_process | Independent source-bound reader and fresh pidfd/proc identity; its pidfd is local to that read, not automatically held across installation |

Fixing only the frozen install comparison would leave catalog/acceptance failing. Effective command
must be established by typed executable/argv/flags; source/config/unit by immutable bindings; live
OWNER by invocation plus boot/starttime/cgroup/executable and continuous pidfd; authorization by the
original independent operation/plan/expiry/admission chain. None of these replaces another.

**FIXTURE_COMPATIBILITY:** unit class/creation properties agree with intended path and the exact guest
build reproduces the failure even with the persistent control. No specific fixture divergence explains
the accounting reset; no fixture-only fix is justified. Container/PAM/agent and production259.5
differences remain limitations, not grounds for claiming full production reproduction. No preliminary
reload to zero owner_before, omitted reload/enable, raw rewriting, accepted-helper change or pin change.

Variant2 source-only candidate: `scripts/owner_week_login_invariance_review.py`, **not imported by
production execution**. It compares typed ExecStart/ExecStartEx command/argv/flags, independent digest-
bound before/after observations and confirmation reads, immutable file/metadata/unit bindings,
operation/plan/target/config/expiry, observer/boot/monotonic ordering/freshness, MainPID/InvocationID/
ExecMainStartTimestampMonotonic and exact /proc identity/cgroup. A continuous pidfd witness must be
alive across both reads. Raw text is retained and bound, never sliced by regex to manufacture equality.
The only newly allowed accounting transition is the actually observed all-zero reset with every
effective-command/resource/process check intact; contradictory nonzero PID/status/times refuse.

The candidate returns **REVIEW_ONLY_OWNER_INVARIANT**, full_r2_acceptance=false and
production_admission=false. Its trusted expected context, observation digests and lifetime witness
are explicit inputs; hashes alone do not authenticate their producer. A production authenticated
reader/resolver/lifetime-witness protocol has **not** been implemented or authorized here. Existing
production ledger/admission, all external guards and original120s remain unchanged. No caller may
promote this pure review verdict to execution permission or apply it to historical07.
Probe review operation/plan bindings are synthetic (the inert source digest supplies its plan ID),
not native operations/admissions; captured raw/typed OS observations remain the actual readbacks.

**47 focused tests PASS**, including replay of actual retained raw/typed container observations,
executable/argv/flags changes, source/config/unit bindings, invocation/PID/starttime/cgroup/executable,
actual pidfd death, foreign operation/plan/target, stale/missing/tampered/contradictory reads, lost
digest, expiry and causal-order refusal. Actual final isolated scenarios all pass only the review
predicate while their original raw invariance check fails. No unchanged large suite rerun.
No successful login/drain/SWITCH timing is obtained: all historical timings remain failed/setup-only.
G, successful tail, full StageExecutor/checkpoint costs and variability remain UNKNOWN; full120s
budget unproven,42/43/full natural-run NOT_RUN, R2 NOT_ACCEPTED.

Next gate is coordinated review/versioning of the contract and trusted observation protocol across
installer/catalog/independent acceptance/readers; any future helper/pin replacement needs its own
approval and qualification. This block does not authorize another component or production change.

### Preservation, cleanup and evidence

43pins,65 historicalCAS manifests,459 historical files and executed07's40-file capsule rechecked;
all21 compressed archive hashes agree with prior verified decoded-byte custody. No raw image or
authority was created/removed; no historical UNKNOWN or receipt changed. Three existing production
containers, NEW OWNER identity and SSH-agent preserved; other worktrees unchanged.
OLD was already failed/MainPID0 at entry. The prior preservation script's assertion against its OLD-
active baseline therefore failed; original audit/source/error are preserved. A separate read-only
reconciliation records that outdated baseline explicitly while retaining all pin/CAS/evidence checks.
It does not claim OLD stayed running or establish the exact time/cause of its exit. No manual OLD action.

Entry17:09:46 free Data **15,214,309,376B /18,535,155 inodes**, root
**10,630,234,112B /8,575,641 inodes**. All own runtime containers stopped and were removed after
independent Docker exit/PID readbacks; private tmpfs disappeared. Existing reference auditor confirms
no process/mount/loop references before removing **98,304B** reproducible pytest scratch. No shared
image/volume prune, archive scratch on root or large suite/build allocation. Final17:32:18 free Data
**15,211,565,056B /18,535,054 inodes**, root **10,616,094,720B /8,575,556 inodes**. Private retained
**2,650,112B** at that snapshot: actual/failed probe outputs, typed/raw observations, container configs,
official docs, production reads, source/test hashes and preservation/reference receipts. Subsequent
small source/docs/Git allocations and concurrent host writes are separate from that timestamped snapshot.

Private evidence root: `/mnt/data/family-connect-work/exact-tail-component-20261216/login-systemd-invariance-r1/`:
`production-current/{strict,scheduled,bindings,timers,clock}.json` and explicit journal failures;
`production-owner-contract.private.json`; `runtime-intended-final/result.json`,
`runtime-intended-{before,after,final-state}.json`, `tests-qualified.log`,
`preservation-final.json`, `final-summary.json` and reference proofs. Original probe captures and
bootstrap failures remain retained. Only safe sources/tests, an inert-process observation fixture
and this documentation enter Git; production/private records, keys and capsules do not.
The public inert fixture redacts the shared host boot ID and omits unused /proc stat text; its review
digests are recomputed. Raw/typed ExecStart stays unchanged. Full unredacted runtime evidence remains
private; the sanitized fixture is not an authenticated receipt or fresh admission.

Publication check17:40:50: sanitized fixture still **47 PASS** (`tests-sanitized.log`), no runtime
experiment repeated. Its24,576B test scratch was independently reference-checked and removed;
total own scratch retired122,880B. `publication-summary.json` supplements, not overwrites, earlier
source/hash/storage receipts. Data free **15,210,557,440B /18,535,041 inodes**, root
**10,619,195,392B /8,575,518 inodes**; retained diagnostics2,670,592B before that summary write.

## Experiment07 — exact login refusal diagnosed; no complete tail

**TAIL_COMPONENT_TECHNICAL_FAILURE / partial login UNKNOWN; R2 NOT_ACCEPTED.** The user's subsequent
explicit authorization was used for exactly one fresh three-VM attempt, fifth component total, not42.
No second attempt, replay, rollback, repair inside07, delegation or new worktree. Production mutations
**0**. Earlier sections are historical checkpoints, not additional active authorizations or NEXTs.
Historical04/05/06 outcomes, authority, original receipts and executed capsules are preserved;
successful flush/shutdown and archival do not upgrade operation outcomes.

### Frozen source, preboot and actual admission

- Executed clean published source: `fa68b40400a801eaea570d6667b98d2ecf15dc8e` (executable source936c7019).
- Fresh40-file source capsule SHA256: `5961c325755df990ceaddcfa0f7ff1d9426b60abb1de579643a1a83fe004884f`.
- Fixture: `preview-sandbox-95e1479cb0d149c6`; operation: `recovery-20261216-162500-0902994a`.
- Native plan SHA256: `539cb2aff1d874b4e721bbd83b29e7e7bda67d8944a4b5821ea30f3b64380b80`.
- Rendered login installer SHA256: `66c3f55998a6697d2498cc6786df005f6a6984ebd1739d2276cb2921b49ff01f`.
- Frozen installer template SHA256: `5ffbcad535d7d576f5d1ffbe87880bf8e21c4c79286bb943a121131f65aad7f2`.

Fresh18 selected cases pass (13 child diagnostics plus5 actual composition cases, including UNKNOWN
stopping the effect chain). Prior179 distinct source cases remain evidence for unchanged executable
source, not18 additional distinct tests or a new physical acceptance. Mandatory40-source/pin gates,
actual raw/CAS readers and full decoded SHA256/length checks of all18 previous zstd images pass before
building. No unchanged large suite was substituted for the physical experiment.

On fresh trees the exact `/usr/sbin/sshd -t` RED reproduces `no hostkeys available` on RU/NL1/NL2.
Final filesystem checks execute both `/usr/sbin/sshd -t` and
`/usr/sbin/sshd -t -f /etc/ssh/sshd_config.fc-test`: exit0, empty stderr on all three roles.
Final-image config/Includes/metadata/public host identity and per-role key custody checks pass;
no extra host identity or second daemon is introduced. Concrete executable/config/unit prerequisites
are checked. Fresh live read-only prerequisites on all three roles run before successor grant writes.
This verifies the accepted SSH fixture contract, not all systemd runtime behavior of the login tail.

Test-only setup authorization remains600s (`1797438309..1797438909`); separate component/native-switch
authorization120s (`1797438351..1797438471`). Neither is a full StageExecutor admission or an extension
of its original120s. Production execution context, ledger, fresh resolver, UNKNOWN/no-replay and all
admission guards are unchanged. Strict post-image/scratch-clean host admission is detailed below.

### Physical boundaries and independent failure diagnosis

| Boundary | Physical07 result |
| --- | --- |
| Baseline/PAM/initial test scheduled material | Complete; outside component metric |
| NL1/NL2 grant acceptance | Both independent confirmations complete |
| Prepare/forward/OWNER and route verification | Complete with independent prepare resolution/receipts |
| Carriers and qualification | Complete with real resources and independent receipts |
| Post-setup collection and test-only authorization | Complete, not full-R2 admission |
| Exact login installer | Exit1; partial intent/files/unit/enablement, no installed/resources terminal |
| Independent login reader | Exit0 JSON `AUTOSTART_NOT_INSTALLED_OR_INCOMPLETE`; wrapper rejects |
| Own timer holds/drain/rebind/SWITCH | NOT_REACHED; no modifying call after failed login |
| Post-switch live bindings/timer restoration | NOT_REACHED, not PASS from stopped files |
| Flush/graceful poweroff/process cleanup | Confirmed separately; authority retained/removal false |

Actual child argv:

```text
/usr/bin/python3 -I /home/fc-login/native/recovery-20261216-162500-0902994a/native-plan/owner-package/scoped-login.py --install
```

Durable child result is exit1, stdout reason **LIVE_OWNER_CHANGED_DURING_INSTALL**, stderr **0 bytes**.
Outer refusal is `LOGIN_INSTALL_UNKNOWN_USE_READBACK`. The one independent read-only reconciliation
executes the real reader, returns incomplete JSON and produces `LOGIN_READBACK_INCOMPLETE`, not a
successful installed terminal. Its exit0 only means the reader returned an observation.

The preserved install intent's `owner_before` exactly matches the independent resource-catalog
prestate. Comparing it to the independent live after-read reproduces the frozen installer's actual
predicate: MainPID4536 and InvocationID`2f54ce2b887f4027bca924c294dc8347` are unchanged; OWNER stays
active/running. ExecStart's executable/argv/ignore_errors prefix is byte-identical, but its runtime
annotations change from `start_time=[Wed 2026-12-16 16:25:19 UTC] ... pid=4536` to
`start_time=[n/a] ... pid=0`. Both have `stop_time=[n/a]`, `code=(null)`, `status=0/0`.
Frozen installer lines403–409 perform user daemon-reload, enable/start the launcher and then compare
the whole MainPID/InvocationID/ExecStart strings. The full ExecStart comparison therefore really
fails; this is not evidence that the actual command, PID or invocation changed. No normalization
was used for acceptance, and the guard/frozen helper was not modified. The precise trigger inside
the reload/enable sequence still needs isolated systemd reproduction before selecting a fixture fix.
**This is07's diagnosis only;06's lost inner output remains UNKNOWN.**

Stopped-image extraction independently preserves child intent/result/stdout/stderr, readback,
installed files/stat, component failure interval and original UNKNOWN entry. It confirms absence of
hold/rebind/switch/restoration records and unchanged pre-failure consumer files. Live consumer bindings
after failure were not collected before runtime shutdown: no invented live-binding or restoration
PASS. The modifying sequence stopped at its first refusal, with no attempt to complete the partial
installation or remove authority. Host execution FAIL, flush, process cleanup and authority retention
are separate classifications, not a single misleading acceptance flag.

### Monotonic timings — idle workload, failed login only

Workload is **idle**, without injected HTTP requests or production clients. Each interval comes from
one identified process/boot's monotonic clock. No cross-process clock subtraction, polling interval
as action time, receipt-mtime inference or double-counting of nested intervals is used.

| Span | Seconds | Boundary/limitation |
| --- | ---: | --- |
| Baseline/PAM/initial scheduled setup | 101.793689221 | Host outer span; outside component; not R2 savings |
| setup-grant-NL1 | 0.673555676 | Action with independent confirmation |
| setup-grant-NL2 | 0.737140119 | Action with independent confirmation |
| setup-route | 2.839425044 | Recorded setup action/receipt |
| setup-owner | 2.493364581 | Recorded setup action/receipt |
| setup-carriers | 6.577279531 | Recorded setup action/receipt |
| setup-qualification | 13.194176557 | Recorded setup action/receipt |
| Six disjoint successor action spans | 26.514941508 | Sum of above six, not complete setup elapsed |
| Post-setup collection/checks | 8.147036365 | Includes nested pure collection5.413048992s |
| Failed login action, inclusive | 0.479717654 | Includes diagnostics and failure readback |
| Independent login read action | 0.166970330 | Nested in failed login; ends in refusal |
| Installer subprocess dispatch→return | 0.268300399 | Nested, includes subprocess overhead, exit1 |
| Reader subprocess dispatch→return | 0.149918029 | Nested in independent read, exit0/incomplete |
| Successful login / drain / SWITCH / switch confirmation / restoration | UNKNOWN | Not completed/reached; never0 |

Login outer monotonic endpoints are174049750742..174529468396ns; nested read endpoints
174356378232..174523348562ns. Their difference0.312747324s is wrapper remainder, not pure installer
time. Diagnostic child start/dispatch/result clocks and parent PID/boot bindings remain in the private
records. The complete setup interval is unavailable on the failed path; gaps/authorization work are
not silently folded into26.514941508s. An idle failed install supplies neither a successful tail
baseline nor an in-flight drain or production-latency distribution/upper bound.

### Storage sequence, preservation and retained bytes

Entry LinuxData free **14,844,841,984B**, root **10,621,218,816B**. The unchanged image layout would
not leave the strict >12GiB admission reserve. Before creating another triple, full-stream sparsity
analysis of existing06 found insufficient potential savings; no historical image was modified and
no sparsification was used. Instead, only completed own **public boot/HTTP dependency duplicates**
were losslessly consolidated into the existing checked content store. Selected roots: technical
29/30/31/33/34/35/37/38/39/40/41 and host06/fixture01;32/36 were excluded because completion evidence
was missing. No image, authority, receipt, source capsule, pin or historical CAS chunk was deleted.

Full bytes/SHA256/length, mode/uid/gid/xattrs/mtime and directory metadata are preserved in per-root
`build-input-dedup.verified.json`/result/restoration records; all other files hash equal before/after.
Host process/open-fd/cwd/root/maps, mounts/loop and container references were checked with sufficient
read access, not inferred from directory names or absence of a VM. Source copies were retired only
after verification and a second reference check. Gross duplicate allocation1,202,466,816B; measured
free increase **1,198,817,280B**, from14,844,796,928B to16,043,614,208B. Existing shared content store
100,143,104B was reused unchanged, not counted as new retained data. No global prune/root archive.

Conservative phase-aware forecast was8.5GB for concurrent base/tree/overlay/images/extraction/runtime
allowance, with sequential350MB archive overlap after shutdown, not the earlier incomplete4.2GB.
Fresh preflight free16,024,240,128B. Observed own build allocation peak **6,219,321,344B**, minimum
Data free **9,817,133,056B**. These are sampled extrema (maximum free-sample gap0.300248623s;
13 allocation samples unavailable during tree changes), not a mathematical instantaneous peak.
After images but before scratch retirement free was11,954,507,776B: **not enough for admission**.
Only after retiring1,340,407,808B own reproducible build/extraction scratch, retaining test key custody,
actual admission measured **13,294,903,296B**, exceeding12GiB=12,884,901,888B by **410,001,408B**.
The real host admission, not the forecast or pre-build df, permitted the one VM launch.

After confirmed3/3 flush, graceful poweroff and process/container cleanup, fresh07 public build inputs
were consolidated by the same verified method. Each stopped07 raw image was then sequentially zstd
encoded and fully decoded in a stream: SHA256/length match, archive integrity/custody and durable
restoration manifest, plus no-live-reference checks, precede raw unlink. No extra huge raw restore.
Archive allocation **785,440,768B**; raw→archive transition freed **1,865,306,112B** allocated bytes.

| Image | Full decoded SHA256 (each2,147,483,648 bytes) |
| --- | --- |
| RU | `d2e37a1d80dfa34c3a42d104304e3ae49180cf73e495c4dfde8180b778bc8ac3` |
| NL1 | `76ca1944895edd6c49ffdbfc7da5037d5a4131a4a3bba24b13a1a44fd863f594` |
| NL2 | `fa0fdcf70f46b29388e46ec3e62cc9268e52e7012307034c2ac5d1f6911fe728` |

All18 previous compressed archives match their preserved hashes;3 new archives make **21**, zero raw
images.43pins,65 historical CAS manifests,459 historical files, proposals/capsules/authority and other
worktrees remain intact. Authority retained=true, authority_removed=false for07; original UNKNOWN
is retained. Final16:31:49UTC statvfs: Data **15,215,288,320B /18,535,167 free inodes**, root
**10,627,043,328B /8,572,914 free inodes**. Net Data free versus entry increased370,446,336B (host
concurrent allocations can contribute). New retained host07 **820,912,128B** plus review **7,811,072B**
= **828,723,200B**, including the three archives, custody, authority, source and diagnostics.
Git documentation allocation is separate; no unaccounted new raw triple remains.

Private evidence under `/mnt/data/family-connect-work/exact-tail-component-20261216/`:
`login-physical07/{authorization-scope.json,preboot-tests.log,preflight.log,build-summary.json,
storage-samples-final.jsonl,public-input-dedup-result.json,case07-restoration-manifest.json,
final-storage-preservation.json}`; `host07/{actual-post-images-admission.json,single-component-launch.intent.json,
forensic-result.json,independent-component/,independent-login-diagnostics/,independent-post-failure/,fixture01/}`;
and `preservation-login-physical07-{entry,after-storage,final}.json`. Raw diagnostics, keys and capsules
remain outside Git. Existing historical restoration manifests/custody are not replaced.

### Production observation and full-path decision

Production effects0. Existing NEW recovery-20261216-105023-0d047486, ports51212/51196, OWNER
PID/invocation/NRestarts, three pre-existing containers and SSH-agent remain unchanged. No manual
OLD stop, consumer/grant/timer/client mutation or renewal. Existing13:16:13 post-OLD-expiry continuity
PASS is separate from the already completed NEW-bound due14:20:25 observation: **14:31:07
OBSERVATION_UNKNOWN**, `BOUNDED_OBSERVATION_NO_NEW_STRICT_YET_NO_MANUAL_RENEWAL`. No duplicate observer
or claim of later issuance/material validity from OWNER status. NL2 traffic remains a separate FAIL.

Full collect→actual SWITCH worksheet remains:

```text
139.473228s historical41 through refused qualification
+ delta(successful current qualification versus historical refusal) [UNKNOWN]
- G physically established full-path net savings [UNKNOWN]
+ successful exact login/drain/worker-to-SWITCH tail [UNKNOWN]
+ full StageExecutor authorization/ledger/checkpoint/independent-reader costs not in component [UNKNOWN]
+ in-flight workload and scheduling/IO/process variability [UNKNOWN]
```

Failed login0.479717654s is now measured, including its diagnostics/reconciliation; it cannot replace
the successful tail term. Full-path durable diagnostics/checkpoint/fsync costs are not assumed zero.
Post-SWITCH independent terminal confirmation, real bindings and own timer restoration are additional
unmeasured obligations, not hidden inside SWITCH. Historical40→41 staging spread8.252s is observed
variation, not a bound. Baselines113.825s/101.411s/104.141615295s/**101.793689221s**, component setup
and host microbenchmark sums are **not G**. The historical prefix already exceeds120s by19.473228s
before unknown remaining terms; no defensible new120s upper budget follows from this failed component.

Decision: **next full run NOT_READY; bounded42/43/full natural-run NOT_RUN; R2 NOT_ACCEPTED**.
Next development gate is an isolated exact systemd reload/enable reproduction and a supported fixture
prestate before the immutable owner snapshot, without weakening the frozen guard or changing installed
production. It is not started in07 and is not authorization for a sixth component attempt. If that
contract is unsupported, retain the blocker rather than normalize away the discrepancy. This report
records a real technical refusal, not COMPONENT_MEASURED_NOT_R2 or full acceptance.

## Login diagnostic follow-up — offline gate, no new physical attempt

Continued from **e15b70697c46406f65f76628cca073a9c3f1d491** in the existing feature worktree,
single session, no delegation. This implements the next development gate recorded after06; it does
not consume or invent another physical authorization. **New VM attempts0, production mutations0**.
No images/source capsule/test authority were created for an operational run. Historical04/05/06,
their UNKNOWN outcomes, authority, receipts and executed capsules remain unchanged.
Completed source checkpoint **936c70196a90dd8ce3117d4945b8be6bd6f33d59** was normally pushed and
remote branch SHA verified. CI read once without waiting: Android wire49841605328, phase0
49841604555 and Linux preview49841604646 were all in_progress, conclusions unavailable. This
documentation receipt does not change executable source and does not imply CI/physical acceptance.

### Change and real-code coverage

The shared scoped-login wrapper now creates an exclusive durable0600 diagnostic intent before
dispatch, binding operation/plan, exact argv, stdin digest, script/config hashes, parent PID and boot.
It retains full child stdout/stderr bytes and digests, numeric returncode, or explicit timeout/spawn
uncertainty. Install is single-use; read-only observations get distinct records. Existing private-root
checks, script/config validation,90s installer/45s reader timeouts and full-R2 original120s remain.
Production execution-context/ledger/admission/resolver guards are not bypassed or extended. The pinned
backend-primitives source hash is updated; installed production and frozen helpers are not changed.

On nonzero/unconfirmed install, exactly one independent read-only observation is attempted and retained.
It cannot turn the command into acceptance, even if it observes an installed state. Failed reads retain
their child diagnostics and explicit LOGIN_READBACK_INCOMPLETE or other refusal. No retry, rollback,
hold or switch follows. Failure intervals are separate UNKNOWN records, not synthetic APPLIED terminals.
Diagnostic persistence failure before child dispatch cannot execute the child.

`LoginChildOS` executes the actual rendered installer's `main(--install)`, the installed launcher's
`--run` existing-owner branch, and the exact LOGIN_READBACK program. Real filesystem writes, hashes,
custody, symlink checks, catalog/intent logic and `/proc`/pidfd process checks run. A disposable sleeping
process supplies only the OS process identity; AF_UNIX socket plus SSH-agent/systemd/loginctl command
responses are isolated test boundaries, not a real OWNER, real signing agent or physical systemd.
No producer/reader acceptance JSON is substituted in the successful child path. Full component
composition retains its real wrappers/serialization/predicates through own timer restoration, while
external SSH/systemd effects remain fixtures. A login-enable failure in that full chain proves the
last effect is login; hold/SWITCH/restore never execute.

Negatives include unit verification refusal, enable failure after a real link write, changed live
OWNER invocation, timeout/spawn uncertainty, a successful independent read after a nonzero response,
changed installed files/source and a dead OWNER process. These are deterministic coverage faults;
**none establishes the missing inner reason from physical06**. Initial test-harness errors from the
existing network blocker were resolved by using a captured AF_UNIX-only socket constructor, not by
enabling network access or weakening product predicates. That harness error is not physical06 RED.

### Checks and measurement limits

Targeted login adapter/acceptance/child/component/composition selection:114 PASS. After test additions,
complete composition5 PASS covers four repeats plus the new login-failure stop case; child tests13 PASS
cover eleven repeats plus two diagnostic durability/custody cases. Profiled production backend/contract
selection (original admission, UNKNOWN/no-replay, pinned sources, compound stages and dispatch):62 PASS.
Thus **179 distinct tests**, not the sum of repeated executions. Exact source-pin verification and
whitespace checks pass. No unchanged large release suite substitutes for physical measurement.

Monotonic diagnostic timestamps belong to the parent process identified by PID/boot. The dispatch→return
interval includes subprocess overhead, not just child action CPU time; start→return includes the durable
intent. Result/stdout/stderr persistence happens after that endpoint and is included by the outer
component action interval. Failure readback has a separate interval nested in that action. Do not add
these nested spans. Offline test durations are not login/drain/SWITCH latency measurements. No fresh
physical login/readback/drain/SWITCH/restoration cost, in-flight workload or production distribution
has been obtained;06 remains the last physical experiment, total4, idle workload, no completed tail.

Full collect→SWITCH worksheet stays:
`139.473228s historical41 refused-qualification prefix + delta(successful qualification vs refusal)
 - G(UNKNOWN physical net savings) + exact tail(UNKNOWN)
 + full StageExecutor/independent checkpoints(UNKNOWN) + variability(UNKNOWN)`.
New durable diagnostics have unmeasured fsync overhead; it is not assumed zero. Post-SWITCH independent
confirmation/bindings/own-timer restoration remain separate unmeasured obligations. Baselines113.825s,
101.411s and104.141615295s are setup, not G; host microbenchmarks are not physical savings. Decision:
**full run NOT_READY;42/43/natural-run NOT_RUN; R2 NOT_ACCEPTED**. A future component needs fresh
authorization and all unchanged source/storage/preboot/live admission gates; this entry is not one.

### Storage, preservation and production observation

Entry LinuxData14,853,885,952B / root10,795,114,496B free. No image build or VM admission occurred;
the previous post-image value is not reused as a new admission. Own accumulated test scratch allocated
50,241,536B was removed after tests stopped, mount/readable-process-reference checks and retention of
diagnostic files plus a hashed scratch inventory. Inaccessible unrelated process IDs are explicitly
recorded, not represented as a global absence proof; no VM/image/production resource was retired.
Sampled minimum LinuxData14,798,577,664B includes diagnostics copies before scratch retirement, not a
measured VM-build peak. Final16:04 preservation snapshot: LinuxData14,846,742,528B/18,533,797 free inodes;
root10,685,984,768B/8,569,373 free inodes. Global df deltas include concurrent host activity and are not
claimed as exact task allocation. Retained new private logs/diagnostics/retirement records7,098,368B
on LinuxData; no large root scratch. Source/docs Git allocation is separate.

Both preservation checks pass43pins,65 historical CAS manifests,459 historical files, accepted capsules
and predecessor proposals; three existing containers and NEW OWNER invocation/PID remain unchanged,
SSH-agent processes remain alive, no qemu.18 prior image archives and operational authority were not
rewritten/deleted; their earlier full decoded-byte verification is preserved, not rebranded as a new
stream verification. Private evidence: `login-child-diagnostics-20261216/{targeted,chain,diagnostics,
backend}.log`, `retained-offline-diagnostics/`, `scratch-retirement-{intent,result}.json`, and
`exact-tail-component-20261216/preservation-login-diagnostics-{entry,final}.json`, all under the existing
LinuxData work root. Raw diagnostic content and keys stay outside Git.

The already-running NEW-plan observer for due14:20:25 finished **14:31:07UTC OBSERVATION_UNKNOWN**,
reason `BOUNDED_OBSERVATION_NO_NEW_STRICT_YET_NO_MANUAL_RENEWAL`. Its immutable result remains in
`emergency-owner-20261216T1105Z/policy142025-observer.result.json`, bound to operation
recovery-20261216-105023-0d047486 and plan5a993e20. This is no confirmed new issuance in that bounded
window, not a statement that later issuance did or did not happen. Earlier13:16:13 continuity PASS
is separate; live OWNER status does not establish current material/client validity. No duplicate
observer, manual renewal, service/timer/client mutation or NL2 repair. NL2 traffic remains FAIL.

## READBACK-COMPOSITION-R1 — experiment06, first refusal retained

**Result: TAIL_COMPONENT_TECHNICAL_FAILURE; partial login installation UNKNOWN, not
COMPONENT_MEASURED_NOT_R2. R2 remains NOT_ACCEPTED.** The one authorized fresh physical attempt
(fourth component experiment, not bounded42) is consumed. There was no second attempt, replay,
rollback, operation repair, new worktree or delegation. Production mutations: **0**.

Executed source **2cb453fbd1ece32a24e8b7c81acdba888f297c0f**,40-file capsule SHA256
**b1134c19a3097e1215e4cca6058c5663677b69d509f57a49d5c328cc369a5593**. Fresh fixture
`preview-sandbox-8a66927c60e04b09`, operation **recovery-20261216-140702-25eeb118**, native plan
SHA256 **3d635c4067920a80d93a5d76c62a67b9744b9fdf0e92e2c817727af0a998ff75**. Source was frozen,
normally pushed and remote-verified before image preparation/admission. All authority is test-only;
setup600s and separate component/native-switch120s do not renew or satisfy full-R2 admission.

### RED, corrected composition and coverage boundary

The diagnostic RED executes actual `route.verify_route(plan)` and generated VERIFY_RU with the
original raw transport: missing `verified_stage` raises KeyError before a verified receipt. The
shared resolver is now captured before bridge/verifier/Recovery construction, including the diagnostic
try-wrapped verifier. Component double-reads the exact ROUTE_PREPARE_READBACK, applies substantive
`NativeCommandAcceptance.route_prepare`, checks scope/identity/boot/time/resources and compares the
bound genuine prepare receipt. Producer-only, stale, foreign, changed or UNKNOWN evidence cannot
authorize the next effect. Production keeps its execution-context/ledger/fresh-readback resolver.

Actual callback map remains:

| Caller | Retained binding |
| --- | --- |
| route.verify_route | route.remote_json → shared prepare resolver → exact VERIFY_RU |
| bridge | captures that same adapted remote_json before construction |
| Recovery | successor=bridge, route=the same route; freshness uses the captured callbacks |
| verifier / diagnostic observe_status | bridge/EvidenceRoute and exact wrapped-verifier recognition |
| component post-setup collection | test authorization + independent route/grants/carriers/qualification + exact occupied-resource multiset |
| production collection | original identity/material/expiry/empty-resource validation and LiveInventory/original120s |

Another real offline RED, post-setup RESOURCE_CONFLICT, was corrected before this attempt without
relaxing production resource admission. Offline integration reaches timer restoration through actual
composition/wrappers, serialization and payload contracts. **Coverage limitation:** the child login
installer and LOGIN_READBACK subprocess results in that integration test are process-boundary fixtures;
their internal runtime branches are not thereby executed or accepted. This physical refusal exposes
that remaining coverage gap. No claim of complete executable/runtime qualification follows from the
offline PASS. A future gate must execute those rendered child Python paths with only OS boundaries
isolated, and persist nonzero-child diagnostics before another physical authorization.

Targeted source run229 PASS/8 skipped; retained-inventory run15 PASS covers seven of those skips
(eight repeats), isolated publication-image/network prerequisite1 PASS covers the last. Thus **237
distinct selected cases are covered**, not245 new tests.40-file capsule/hash/compile gate and actual
retained raw/CAS readers plus15 full zstd decoded streams pass before build. The mandatory host gate
is repeated at admission; unrelated large suites are not substituted for this experiment.

Both exact `/usr/sbin/sshd -t` and `/usr/sbin/sshd -t -f /etc/ssh/sshd_config.fc-test` return0 on
**RU/NL1/NL2** in the final preboot filesystem and again live before successor grants. Public host
identity/executable/config custody remain bound. This uses the accepted fixture prerequisite fix,
not modified frozen helpers, another daemon or weaker SSH/production guards.

### Physical boundaries and first failure

| Boundary | Independent result |
| --- | --- |
| Baseline/PAM/initial natural schedule | complete; fresh disposable predecessor |
| NL1/NL2 grants | both genuine terminals and independent acceptance |
| Prepare + forward/OWNER | genuine receipts; six double-read prepare observations retained |
| Route verification | genuine route-verified receipt, unlike historical05 |
| Stage carriers / qualify | genuine receipts and independent substantive predicates complete |
| Post-setup collection / authorization | complete, separate test-only120s; not full admission |
| Login installer | invoked once, nonzero; partial files/unit/enablement, UNKNOWN |
| Independent login verify | NOT_REACHED after child refusal |
| Drain / rebind / SWITCH | NOT_REACHED; no dispatch/worker/switch intents |
| New live bindings / own timer restoration | NOT_REACHED; no own hold records |

Exact failed command:
`/usr/bin/python3 -I /home/fc-login/native/recovery-20261216-140702-25eeb118/native-plan/owner-package/scoped-login.py --install`.
Rendered script SHA256 **41d0530a1b2ab35784a75ee66a460fd02a33c724bce74c8ac41d2fe3da327c6e**.
Outer refusal is `Rejected:LOGIN_INSTALL_UNKNOWN_USE_READBACK`. The shared wrapper captures child
stdout/stderr but checks returncode before persisting either; **the exact numeric child returncode,
child refusal text and child stderr are unavailable**. The top-level runner stderr is retained and
empty; that is not proof the child stderr was empty. No guessed inner cause is reported as fact.

Independent stopped-image reads bind the entire raw images to retention hashes. Before-state login
catalog records all target resources absent. After-state contains catalog intent, install-intent,
script/settings, user launcher unit and enablement symlink; `installed.json` and `resources.json`
are absent. The RU journal independently records launcher start and `EXISTING_OWNER_PRESERVED`.
These are observed partial effects, not installation acceptance. Stopped-image checks confirm
previously observed carrier/view/consumer-record hashes unchanged and no rebind/hold/SWITCH/restore
records. A live post-failure bindings snapshot was not collected before automatic runtime shutdown;
filesystem/journal observations must not be relabeled as live service acceptance.

Execution FAIL, flush PASS3/3, graceful poweroff3/3, process/container cleanup PASS and authority
retention are separate verdicts. Host verdict remains TAIL_COMPONENT_TECHNICAL_FAILURE.06 entry and
login intent remain UNKNOWN; no fabricated APPLIED/component success terminal. Historical04
UNKNOWN_PARTIAL_EFFECTS_NO_TERMINAL and05 setup-owner UNKNOWN are untouched, including authority.

### Timings: idle workload, no completed tail measurement

No injected HTTP requests or production clients; qualification/control probes still run. All completed
action spans below use their executing process's monotonic clock. No host microbenchmark is substituted.

| Measurement | Seconds | Boundary / qualification |
| --- | ---: | --- |
| Baseline/PAM/initial scheduled setup |104.141615295|outer host monotonic interval; outside tail, not savings |
| NL1 grant + independent readback |0.701649907|RU component span |
| NL2 grant + independent readback |0.693676992|RU component span |
| Prepare/route action + independent reads |2.747888556|nested resolver reads included |
| OWNER/route verification |2.512310894|nested resolver reads included |
| Carriers |7.104489401|real staging and its reads |
| Qualification |13.086788021|real qualification and its reads |
| Six disjoint successor action spans |26.846803771|sum only, excludes setup collection/signing/network gaps |
| Post-setup collection and substantive checks |8.395148254|outside component metric; actual test admission starts here |
| Pure inventory collection within preceding row |5.439930220|nested, do not add twice |
| Login completion / independent read |UNKNOWN|no completed monotonic receipt |
| Drain / actual SWITCH / confirmation / restoration |NOT_REACHED|not zero-cost measurements |

First prepare resolver's two remote intervals are0.266966117s and0.271389840s, nested inside the
2.747888556s route span. Other resolver observations remain separately recorded, never added again.
Login intent starts at RU monotonic177566522639ns. Journal receive timestamps show launcher Started
at177800237000ns and EXISTING_OWNER_PRESERVED at177912338000ns on the same boot. These cross-process
journal milestones are **not** installer completion or action timings. Full setup start/end and failed
login finish were not persisted on the failure path; no precise complete interval is invented.
There is no worker/receipt-mtime drain metric in06. Polling cadence is not an action latency.
Even a completed idle tail would not establish in-flight drain or a production latency upper bound.

### Storage, custody and restoration

Entry Data free15,340,425,216B. Own completed boot/dependency duplicate retention recovers454,750,208B
net, retaining100,139,008B in its private content-addressed store with hashes/lengths/metadata and
restoration records; this store is separate from the65 historical image CAS manifests. No image bytes,
authority or historical UNKNOWN evidence were deleted. No shared image/volume/global pruning occurred.

Prebuild free15,786,995,712B; conservative own-overlap forecast8,500,000,000B includes base/rootfs,
per-role trees/overlays, all finished images, debugfs extraction and archive overlap. Role/extraction
scratch is retired sequentially; no large root-filesystem scratch or raw restore is created.

| Storage observation | Bytes |
| --- | ---: |
| Sampled own build peak allocation |6,219,194,368|
| Minimum sampled Data free during build |9,567,674,368|
| After images, before scratch retirement free |11,704,885,248|
| Own retired preboot scratch |1,340,485,632|
| Actual post-image/pre-VM free |13,045,350,400|
| Strict12GiB threshold |12,884,901,888|
| Actual admission headroom |160,448,512|
| Three06 lossless archives, allocated |785,444,864|
| Verified raw representation retirement net |1,865,342,976|
| Final preservation readback Data free |14,855,147,520|
| Final preservation readback root free |10,935,832,576|

Free sampling:304 build samples, maximum gap0.305397s;12 allocation samples were unavailable during
tree changes. These are sampled extrema, not proof of an instantaneous mathematical peak; host df
includes unrelated concurrent allocations. Admission is an actual post-image statvfs/resource read,
not the forecast. All three raw logical images remain2,147,483,648 bytes each in lossless archives.
Each has full independent decoded SHA256/length, zstd integrity, original metadata/xattrs, source
capsule/custody and durable restoration manifests. Root-visible process/fd/maps/mount/container/loop
audits precede deletion; the archive is rehashed before each raw unlink. No hole-punching was used.

Final own tree allocated5,320,347,648B vs4,836,126,720B at entry: net retained delta484,220,928B.
06 subtree931,225,600B includes archives, fresh authority/source, journals and diagnostic observations.
All18 image archives (15 previous +3 new), failed-preboot tree archive,43pins,65 historicalCAS,
459 historical evidence files, original proposal, three healthy containers and existing SSH agents
are preserved. Raw image count is0.06 restoration manifest binds332 nonimage files and18 separately
retained test-key files; no private key material is printed or committed. Authority_removed=false.

### Full-path decision, production and evidence

The budget remains an **unknown expression**, not a numerical120s claim:

`139.473228s historical41 refused-qualification prefix + delta(successful qualification vs refusal)
 - G(physically established net savings, UNKNOWN) + exact tail through final SWITCH(UNKNOWN)
 + missing full StageExecutor/checkpoint costs(UNKNOWN) + variability(UNKNOWN)`.

Historical41 is not a successful current prefix.06 setup/qualification and separate post-setup
authorization are not a full StageExecutor execution;26.846803771s/8.395148254s cannot replace its
historical prefix or be subtracted as savings. Baselines113.825s/101.411s/104.141615295s are not G.
Full command/stage ledger, production authorization/source/admission checkpoints, durable fsync and
independent reads are not all represented by the component. Observed40→41 staging spread8.252s is
not a validated upper bound; in-flight drain/network/load variance remains unmeasured. Mandatory
post-SWITCH confirmation, bindings and timer restoration remain separate unmeasured obligations.
Decision: **next full run NOT_READY**.42/43/full natural-run NOT_RUN; no conditional gate is opened.

Production NEW recovery-20261216-105023-0d047486, ports51212/51196 and OWNER process/invocation remain
unchanged. Existing NEW-bound13:16:13 observer PASS after OLD expiry is not duplicated. One bounded
read-only NEW-plan observer is retained for due14:20:25, starting14:21 with600s observation window;
at this checkpoint it is **PENDING**, not issuance PASS. It selects a fresh scheduled COMMITTED
operation after due and checks strict material; NOOP is not issuance. No manual renewal or timer/client
mutation. NL2 traffic FAIL remains a separate incident. Development did not wait for the tick.

Private evidence root: `/mnt/data/family-connect-work/exact-tail-component-20261216/`:
`readback-composition-r1/{build-summary.json,host-only-preboot/result.json,case06-restoration-manifest.json}`;
`host06/actual-post-images-admission.json`, `host06/fixture01/{result.json,retention.json,component-host-verdict.json}`;
`host06/{independent-component,independent-login-failure,independent-post-failure}`. Raw journals,
authority and captures stay private, outside Git. Existing and future observer receipts remain under
`/mnt/data/family-connect-work/emergency-owner-20261216T1105Z/` with exact NEW plan binding.

CI was read **once**, for executed source2cb453fb: Android Friends readiness wire contract
49813599416 success; phase0 49813599545 and Linux control preview49813601702 in_progress. No waiting,
second CI read or claim of all-green acceptance. The final documentation commit does not change the
executed capsule or retrospectively alter its evidence.

## Earlier READBACK-COMPOSITION-R1 — source checkpoint, physical slot not yet used

Entry a89a3cfb9aa419147bcc9b03d7c40b98fa303a23 was clean. Production effects0; no new worktree,
delegation, replay, rollback,42/43 or full natural-run. Historical05 setup-owner UNKNOWN and missing
route-verification terminal remain facts;04 partial grants/no terminal remain UNKNOWN. Cleanup does
not upgrade either operation, and authority is retained.

The original raw composition is reproduced offline through actual route.verify_route and generated
VERIFY_RU: KeyError verified_stage, with no route-verified receipt. The common transport adapter now
binds its resolver before consumer imports/bridge/verifier/Recovery construction. The production resolver
still uses execution context, durable command/stage resolution, fresh acceptance and UNKNOWN/no-replay.
Component resolution uses the exact ROUTE_PREPARE_READBACK twice, local RU boot/monotonic and wall
freshness, candidate/plan/operation bindings, NativeCommandAcceptance.route_prepare, stable resource
facts and the matching producer receipt. It persists separate test-only independent evidence, not an
APPLIED/full-R2 stage. Diagnostic observe_status's try-wrapped verifier was also found to require the
same binding and is covered structurally, rather than silently accepting a missing-key diagnostic.

Callback map: route.verify_route → route.remote_json → resolver → exact VERIFY_RU; bridge.remote_json
captures that same adapter; Recovery.successor is the bridge and Recovery.route is the same route;
verifier defaults to the bridge, with its causal EvidenceRoute unchanged. Recovery freshness, stage,
qualification, rebind, strict material and timer finish use these real wrappers in the integration test.

The next composition defect was reproduced before any VM: the original collect_authenticated path
requires every candidate resource to be free after setup has intentionally created those resources.
Pure read-only collection is now factored from acceptance. Production collect/LiveInventory still apply
all prior identity/material/expiry/empty-resource checks and original120s. The component has a separate
post-setup collector: signed setup scope, unchanged predecessor, substantive independent grants,
prepared route, raw qualification/carriers, exact occupied-resource multiset, then its own120s monotonic
admission. It neither creates a production LiveInventory token nor changes full R2 admission.

Offline integration executes actual setup_effects and component_tail with pinned composition, actual
generated VERIFY_RU predicates, real serialization and payload contracts, real test signatures and
shared login wrappers; SSH/systemd/process outcomes are isolated fixtures, not physical measurements.
It reaches grants→prepare→forward→route verify→carriers→qualification→post-setup collection→login/read→
rebind/status→worker/bindings→own timer restoration. Negatives cover missing resolver/stage, producer-only,
foreign plan/operation/candidate/target, stale/substituted observations, inter-read resource drift,
producer contradiction/UNKNOWN, foreign post-setup resources and wrong setup authority. Refusal prevents
the next modifying call. No offline duration or mocked worker mtime is a physical tail result.

Targeted source run:229 PASS/8 skipped; supplying the retained historical inventory then gives15 PASS
for initial-acceptance regressions and covers the seven missing-fixture skips. The remaining publication
image/environment test was not claimed passed. Full-source hashes/compilation pass. Physical slot4 remains
UNUSED until exact capsule, host representation/preboot and actual post-image >12GiB gates pass.

Storage entry15,340,425,216B Data. Completed own01–05 boot/dependency duplicate copies were retained in
a content-addressed private store, with full hashes/lengths/metadata/restoration records, two root-visible
reference/mount/process audits per tree, and protected non-input files checked unchanged before deletion.
All15 image archives and the failed-preboot tree archive remain, as do original authority/receipts and
43pins/65 historicalCAS. This is not deletion of image/evidence bytes or removal of authority.
Actual next-build peak/admission and physical tail are still pending at this source checkpoint.

## R1 experiment05 — final technical refusal, independently retained

Entry HEAD97296642249140a72f68db499985c46fb5436029 was clean. SINGLE SESSION, no delegation/new
worktree. Source commitsb7b113cf and ebed6fa5 were normally pushed and remote SHAs verified. Final
executed source **ebed6fa50a4e3813d16a62ddcecc8c90f02206bb**,40-file capsule SHA256
**34efdb0101ead9943737118be55d12dff41a88d58fe5a8e30e0f9d04be786afa**. Only disposable images/tail
harness and tests/docs change; frozen grant helper, production guards, full-R2 original120s,
authenticated remote RTT/local RU freshness, authority/identity/network checks remain intact.

Exactly **one** new physical three-VM experiment (third component total, not bounded42): fixture
`preview-sandbox-0cb724d6d74b48b5`, operation `recovery-20261216-131157-2472ac8a`, native plan SHA256
`da3f0ad2bb93e33a03a2e00819353f6c61c69dd8201c5d37fcd7c142cdbce012`. No second physical attempt.
Original04 `recovery-20261216-122142-34166e16` remains UNKNOWN_PARTIAL_EFFECTS_NO_TERMINAL;
its bytes, receipts, source, authority and archives are unchanged. Neither operation was replayed.

### Source and exact-command checks

Default config now includes only the existing fc-test config and its fresh per-role host key.
No additional private host key, authentication/forwarding relaxation, daemon/listener or production
SSH change. Common validation precedes RU's early return. The completed filesystem reproduces the
original default-command failure before the fix, then executes both exact commands successfully.
Independent image hash/stat checks cover default config and Include target, and derive host public
identity against separately retained expected public keys. Custody sets remain RU11/NL1 2/NL2 2.

| Role | Original default exact command | Final `/usr/sbin/sshd -t` | Final `sshd -t -f /etc/ssh/sshd_config.fc-test` | Live before grants |
| --- | --- | --- | --- | --- |
| RU | exit1, no hostkeys | PASS | PASS | PASS, units/executables/configs checked |
| NL1 | exit1, no hostkeys | PASS | PASS | PASS |
| NL2 | exit1, no hostkeys | PASS | PASS | PASS |

The running fixture uses `fc-test-sshd.service`, explicit fc-test config, and `/run/sshd`; native
APPLY_GRANTS still invokes the unmodified default `sshd -t`. No sshd reload is added. Load/HTTP
rendered unit verification passes with actual systemd-analyze; required interpreters, ssh/ssh-add,
systemctl/systemd-run/systemd-analyze/socket-proxyd, PAM and consumer inputs are checked. All-role
pre-grant readback matches independently extracted sshd binary hashes and unchanged config/key hashes.

Source regressions **120 PASS,1 skipped** (optional isolated iproute/tun test lacked
FC_TEST_PUBLICATION_IMAGE); actual three-VM isolation checks remain separate. Real network-none
binary regressions also reject valid fc-test/broken default, missing/insecure required key and wrong
identity on every role. RU-early-return and before-first-grant-refusal regressions pass. Unchanged
178/666/97 suites were not rerun wholesale. Before image construction the real retained-image reader
checks1785 entries in34.658999972s and all12 prior zstd streams are decoded/verified; actual host
admission repeats its mandatory preservation gate. No source/offline check is called physical PASS.

One preliminary unbooted RU tree caught generated pycache before any image was created. Corrected
no-bytecode invocation passed the final frozen build; no immutable-capsule guard was relaxed. That
failed tree, source and fresh unused test authority are retained losslessly, separately from05.

### Physical boundary and first refusal

| Boundary | Independent result |
| --- | --- |
| Fresh baseline/PAM/initial scheduled setup | Completed;113.825088311s monotonic |
| All-role exact SSH/executable/config/unit prerequisite | PASS before successor grant intent/write |
| NL1/NL2 grant acceptance | Both genuine grants-installed terminals; planned afterimages and independent receipts match |
| Route preparation | Genuine prepare receipt and RU route-prepared record |
| OWNER launch | Genuine forward receipt and launch-command intent; no successful route verification terminal |
| New route independent verification | FAIL: composed VERIFY_RU receives only plan, missing verified_stage |
| Carriers/qualification/post-setup collection | NOT_REACHED; no component/native-switch120s admission issued |
| Login/drain/SWITCH/bindings/own-timer restoration | NOT_REACHED; timings UNKNOWN, not zero |

Exact failed remote executable argv: `/usr/bin/python3 -E -s -B -`, through the existing pinned
SSH root@RU transport. Stderr: `<stdin>, line157`, `KeyError: 'verified_stage'`, SHA256
`c2b31979762a740dd94ed3a3399afd66c1ce7b6d12def37bbedbf5b128d0faa4`.
`owner_week_native_plan.programs()` deliberately requires `P['verified_stage']` in VERIFY_RU.
The production backend's composition wrapper injects its freshly resolved native prepare receipt;
the component's direct `route.verify_route(plan)` path lacks that wrapper. This is a concrete
component readback integration failure, not another sshd failure or permission to bypass the reader.
No fix was applied inside the consumed operation. Future repair must resolve the genuine independent
prepare receipt in the component scope, not invent APPLIED/full-R2 stage terminals or weaken VERIFY_RU.

`setup-owner.intent.json` remains UNKNOWN with start_monotonic_ns156769350352 and no completed
component receipt; the native forward receipt separately proves its launch command returned.
There is no route-verified or component success terminal. Live OWNER/new-path qualification after
the failed independent read remains UNCONFIRMED, not inferred from a service launch receipt.

| Measured interval | Seconds | Boundary/limitation |
| --- | --- | --- |
| Baseline/PAM/initial schedule setup |113.825088311| Runner monotonic; outside component metric, not R2 savings |
| NL1 prerequisite grant + independent readback |0.875875886| RU component monotonic; combined producer/reader |
| NL2 prerequisite grant + independent readback |0.769796771| RU component monotonic; combined producer/reader |
| Route preparation + independent status |2.310327634| RU component monotonic; not successful route qualification |
| OWNER wrapper |UNKNOWN| Intent only; no fabricated elapsed interval |
| Runner through first failure / through shutdown |161.204717857 /164.491973223| Whole-run monotonic boundaries, not exact tail costs |
| Login/independent login/drain/worker/SWITCH/readbacks/restoration |UNKNOWN| Not executed |

Workload remains idle: no injected HTTP workload or production clients, ordinary fixture control/
qualification activity only. No in-flight-drain or production distribution claim. No nested spans
are added twice; polling intervals are not action timings. No worker receipt-mtime metric exists,
because no switch worker ran. Cross-process/host clocks are not subtracted to manufacture durations.

Execution FAIL / host TAIL_COMPONENT_TECHNICAL_FAILURE (TAIL_HOST_EXECUTION_FAILED) is separate from
flush ACK PASS3/3, graceful shutdown3/3, process cleanup and absent runtime container. Original
transaction_cleanup=UNCONFIRMED/process_evidence=UNKNOWN remain unchanged. Authority retained,
authority_removed=false. No rollback, blind reconciliation replay, bounded42/43 or full natural-run.

### Storage and retained evidence

| Checkpoint | Bytes |
| --- | --- |
| Entry LinuxData free |16,578,785,280|
| Conservative full-overlap build forecast |7,900,000,000 allocated increment; not an admission readback |
| Peak sampled allocation of final build `/work` |6,219,104,256|
| Minimum sampled LinuxData free during final build |10,034,814,976|
| Finished images before own scratch retirement, free |12,172,185,600|
| Own base/rootfs/overlay scratch retired before VM |1,340,235,776|
| **Actual post-image admission free** |**13,512,392,704 >12,884,901,888**|
| 05 raw allocation reclaimed by lossless representation |1,862,070,272|
| New three image archives allocated |785,055,744|
| Failed unbooted complete RU-tree archive allocated |254,816,256|
| Final LinuxData free / root free |15,341,371,392 /11,046,805,504|
| LinuxData free delta from entry |−1,237,413,888|

The peak sample includes base+rootfs, all ready images and debugfs extraction (offline-NL2), not
just the finished images. Trees/overlays are retired immediately after mkfs before extraction.
Free sampling maximum gap0.320853s; extrema are sampled, not a proof of an instantaneous maximum.
Twelve allocation samples were unavailable during tree replacement; complete root-side samples and
continuous free samples are retained. The first failed preboot monitor had a permission gap; final
build monitoring starts afresh and covers its complete build window. Build free may be below12GiB;
VM launch is gated independently after scratch retirement, never by the forecast alone.

New05 images:2,147,483,648 decoded bytes each. Full zstd integrity tests, independent streamed
decoded SHA256/length, unchanged raw bytes/metadata and process/fd/map/mount/container/loop checks
precede durable verification/custody records and raw unlink. No full raw restore or archive scratch
on root. Failed unbooted tree has full decoded tar SHA256/length and tar comparison against original
bytes/metadata/xattrs/ACLs/links before reproducible scratch removal. All15 image archives (old12+
new3), original authority/evidence and the additional tree archive are retained on LinuxData.
No new CAS manifests/chunks; historical65 and pins43 unchanged. Three new image restoration records
are separate from historical CAS. No raw image trio or clean-base/rootfs/tree scratch remains.

Private evidence: `exact-tail-component-20261216/default-sshd-r1/` contains final source freeze,
build samples/summary, retention manifests and final inventory. `host05/fixture02` contains frozen
source/launch/admission/runtime receipts and image archives; `host05/independent-component`,
`independent-state`, `independent-owner-boundary` contain stopped-image readbacks. `host05/fixture01`
retains the preliminary unbooted failure and its tree archive. None is added to Git.

### Production observation — separate PASS, no mutations

Existing observer (not duplicated) completes **13:16:13UTC**, within360s, bound to NEW
`recovery-20261216-105023-0d047486` / plan5a993e20f30427d1dff09652dee4da213e48c471f21668c2156f5294793fa777.
Both NL grants/routes and all four consumer bindings pass. HTTP PID2265464/invocationb8f5bb3a5f214731a40e7c3c60ec19f1
and load PID2211428/invocation5ad8f14b83184f17ad07c1a4ac067f3e remain active/unchanged. Both original
timer definitions/enablement are unchanged, enabled/active. NEW OWNER PID1038539/NRestarts0.
OLD observed failed/MainPID0/NRestarts0 after its scheduled expiry; no manual stop or removal.
This verifies NEW after OLD expiry, not a blanket claim that every OLD cleanup terminal was inspected.
Strict scheduled operation is still scheduled-1797421788-e9f34b6ceedce520, headroom9256s. This read-only
observation is not new issuance/renewal. Next policy due14:20:25, no manual renewal. NL2 traffic FAIL
remains separate from NL2 control-path PASS. Working production/consumers/timers/SSH-agent unchanged.

### Full collect→SWITCH budget and next-run decision

Historical41 prefix139.473228s ends at refused qualification, not successful current qualification.
Physical net savings G remain UNKNOWN. New113.825088311s fixture baseline is not G and not a full-R2
prefix; neither host microbenchmarks nor its comparison with04 baseline101.410749946s establish G.
New measured grant/route prerequisite intervals do not substitute for the missing exact tail.

Worksheet remains `139.473228 + delta(successful qualification vs refusal) - G + exact tail to last
SWITCH effect + remaining full StageExecutor/checkpoint costs + variability`. G, delta, tail and
unmeasured outer costs remain UNKNOWN, not zero. Required outer work includes complete source/
admission verification, login/switch stage boundaries, fresh authorization, command/stage ledgers,
independent checkpoints and fsync. Do not double-count historical prefix work as additional tail.
Reference prefix already exceeds120s by19.473228s before unknown remaining terms; observed8.252s
staging spread is retained, not a worst-case bound. In-flight drain/production variance are unmeasured.
Post-SWITCH proof, four bindings and restoration remain separate mandatory obligations.

**Decision: next full run is not justified; bounded42 remains NOT_READY/NOT_RUN.** No43 or natural-run.
First repair the component's independent prepare-receipt binding in a separate authorized block,
then measure a newly authorized fresh component; a component PASS alone still cannot open42.
R2 remains **NOT_ACCEPTED**. No release/version/deployment or production rollback occurred.
CI read once for executed sourceebed6fa5: Android wire contract success (49803019742); phase0
(49803019823) and Linux preview (49803019814) in_progress. No waiting, rerun or second CI query.

## TAIL-COMPONENT-DEFAULT-SSHD-R1 — source checkpoint,13:00UTC

First preboot-only tree (no image and no VM created) caught ISSUANCE_CAPSULE_UNMANIFESTED:
new prerequisite import lacked -B and generated pycache. Exact RU sshd checks and consumer-unit
verify had passed. Corrected invocation uses -I -B; authenticated remote code disables bytecode
before importing. Existing immutable-capsule guard is preserved, not relaxed. Failed preparation
source/authority/checks remain retained independently of the final fresh preparation.

Base97296642 is unchanged on entry. Only disposable images/component harness change. Operation04
is not resumed: UNKNOWN_PARTIAL_EFFECTS_NO_TERMINAL, NL1 partial writes, authority retained.
The new default config has exactly `Include /etc/ssh/sshd_config.fc-test`; that existing config uses
the original fresh per-role host key, per-account grants, PAM, password/interactive authentication
disabled, root prohibit-password, forwarding remote on RU and disabled on NL. No additional key,
listener or production configuration change. `/run/sshd` remains a required runtime directory.

| Role / primitive | Exact executable / argv | Config / keys / permissions | Required unit |
| --- | --- | --- | --- |
| NL1/NL2 APPLY_GRANTS | `/usr/sbin/sshd -t` after writes; now also checked read-only before any grant | default Include → fc-test; existing root-owned0600 `/opt/fc-test/host`; two scoped authorized_keys files | own finite grant-expiry timer via systemd-run; no sshd reload in helper |
| RU/NL1/NL2 fixture daemon | `/usr/sbin/sshd -t -f /etc/ssh/sshd_config.fc-test` validation; existing daemon uses this config | same expected public identity and unchanged known_hosts/custody | existing fixture bootstrap; no second daemon |
| RU route / OWNER | systemd-analyze verify; systemctl daemon-reload/start; systemd-run --user | pinned route/proxy units, socket-proxyd, exact owner config | own route sockets/expiry timer and user OWNER |
| RU login installer | `/usr/bin/python3 -I scoped-login.py --install`; systemd-analyze --user verify, systemctl --user daemon-reload/enable --now | fresh test login home/key/agent; pinned rendered installer | own login launcher, existing user manager |
| RU drain/rebind/restore | exact native worker: systemctl stop timers; daemon-reload; restart load; stop/start HTTP; restore owned timers | original consumer definitions and staged scoped overrides | four consumer services plus renewal/directory timers |

Frozen programs are not patched. Preboot checks both exact commands on every role (before RU early
return), executable/config prerequisites and rendered load/HTTP units. Independent image hash/stat
checks include default config, exact Include target, and host identity derived from the private key
compared with separately retained public key. Runtime all-role read-only checks finish before the
first setup-grant intent/route._once. Source regressions119 PASS/1 environmental skip; separate real
binary container test passes all three roles and rejects broken default, missing/insecure required
key, wrong public identity. Initial read-only-container harness attempt refused /etc writes before
tests; retained separately, corrected ephemeral container succeeds. Neither is a VM experiment.
Working trees, pins43, CAS65, original459 historical files, production containers and agent preserved.
Source checkpoint is not physical acceptance; one new05 build/run remains pending. Ready trees are
retired immediately after mkfs before debugfs extraction, reducing unnecessary overlap. Actual
post-image >12GiB gate is still mandatory. Existing NEW observer13:16 remains PENDING, not PASS.

## Corrected component experiment04 — final12:29UTC, technical failure retained

Exactly one new three-guest physical experiment ran in this block (second component experiment total),
not bounded42. Fresh fixture `preview-sandbox-da06aaaddd604a27`, new test authority, operation
`recovery-20261216-122142-34166e16`, native plan SHA256
`b98fd96366e73082a382000eb1f5dd6bbfef26492d8b38d938e6b38e8848db5b`.
Executed source HEAD `03ffd35dbdfeddc52ecdf59c1677b6ff6549b2d1` adds only documentation to the requested
7d75c2e2 base; runtime code is unchanged. Frozen40-file capsule SHA256
`c48899bd26063bc6440ff535edc575a792d6c5c67ab17253c15b506f67b475fc` matches preboot and actual images.
The e189→current code diff remains authenticated remote RTT plus separate execution/cleanup verdict,
with local RU wall freshness, identity/boot/authority/network checks, certificate validity, authorization
expiry, full R2 guards and original120s unchanged. Existing178/666/97 source results were not rerun.

### First refusal and independent reconciliation

Corrected environment reads pass and a genuine test-only600s setup authorization is signed. First
NL1 grant action consumes a native durable intent, writes its cleanup source/intent and both target
authorized_keys afterimages, then `/usr/sbin/sshd -t` exits1. Original RPC evidence says
`RuntimeError: COMMAND_FAILED:sshd:1`; component result is `RecoveryError:REMOTE_REFUSED:NL1:exit=1`.
No grant terminal, independent grant acceptance, setup completion or component120s admission is issued.
No modifying action is repeated. NL2 grant stage, RU route/OWNER/carriers and the entire tail are not
started; this is NOT a no-effects failure.

Independent debugfs reads of the stopped original images verify NL1 files against exact planned
afterimages and audit before/after bytes; NL2 files still equal their preimages, and RU successor audit
is absent. Grant intent/cleanup source exist, grants-installed terminal does not. Preserve
UNKNOWN_PARTIAL_EFFECTS_NO_TERMINAL, original UNKNOWN and all consumed receipts, without rollback.
The fixture's default `/etc/ssh/sshd_config` has no available default host keys. A separate read-only,
network-none container runs the byte-matched sshd binary with the extracted exact default config and
empty observed config.d: exit1, `sshd: no hostkeys available -- exiting.` This diagnostic boots zero
VMs, issues no component effects and is not another physical attempt. The preboot check had exercised
the distinct `sshd_config.fc-test`; that did not validate the default command actually used by grants.
The needed next correction is fixture-only fresh-key/default-config compatibility plus the exact
preboot invocation, not skipping sshd validation, importing production credentials or replaying04.

Private evidence: `exact-tail-component-20261216/host04/independent-component/summary.json`,
`independent-grant-refusal/summary.json`, original runner-failure result/stdout, and grant refusal
stderr. Native plan, authorization, intent and original disk hashes are retained privately.

### Timings and scope

| Interval / obligation | Actual04 evidence |
| --- | --- |
| Host admission, outside guest component/full R2 metrics | 43.692368318s; strict capacity gate passed |
| Real baseline/PAM/initial scheduled setup | 101.410749946s monotonic; outside component metric, not accepted R2 stages |
| Successor prerequisite setup with independent receipts | INCOMPLETE; first NL1 writer refused, no completed setup action span |
| First grant intent | RU started_monotonic_ns133594606664; no finished span, duration UNKNOWN |
| Post-setup collection/authorization | NOT_REACHED; no component/native switch admission issued |
| Login installation / independent login readback | NOT_REACHED / UNKNOWN |
| Switch dispatch / HTTP drain / actual worker-to-switch | NOT_REACHED / UNKNOWN, not zero |
| Independent switch confirmation / bindings / own-timer restoration | NOT_REACHED / UNKNOWN |
| Runner first-failure boundary / runner total through shutdown | 135.719003919s / 138.522054194s; whole-run clocks, not action/tail durations |

Configured workload is idle: zero injected HTTP requests and zero production clients. Even an idle
component success would not establish in-flight drain or production latency distribution; here no
drain or switch ran. No polling interval is labelled action latency, no nested spans are summed,
and no worker receipt-mtime metric is available because the worker was never dispatched.

Execution FAIL and host TAIL_COMPONENT_TECHNICAL_FAILURE/TAIL_HOST_EXECUTION_FAILED are distinct
from flush ACK/PASS3/3, graceful shutdown3/3, process cleanup and absent runtime container. Original
execution_outcome.transaction_cleanup remains UNCONFIRMED; independent preservation/cleanup does
not promote the transaction. Test authority is deliberately retained; authority_removed=false.

### Full R2 budget decision

Historical41's139.473228s through refused qualification is the prefix reference, not a successful
current prefix. Proven physical net savings G remain UNKNOWN; baseline setup101.410750s is neither
G nor a substitute prefix. Exact component tail T remains UNKNOWN because04 failed in prerequisites.
Remaining full StageExecutor login/switch boundaries, fresh authorization/command/stage ledgers,
independent checkpoints and fsync costs absent from the component remain required. Do not double-count
historical prefix costs as new tail overhead or multiply host medians by historical call counts.

Worksheet to actual switch: `139.473228 + delta(successful qualification vs refusal) - G + T +
remaining full-executor checkpoints + variability`. All unmeasured terms stay UNKNOWN. Reference
excess is19.473228s before the unknown tail/remaining costs; observed8.252s staging spread is retained,
not a proven bound for idle or in-flight traffic. Post-switch proof/bindings/timer restoration are
separate remaining obligations, without inventing a global120s cleanup limit. No defensible positive
admission reserve: bounded42 NOT_RUN, no automatic43, no full R2 natural-run. R2 NOT_ACCEPTED.

### Final storage and production separation

Earlier4.2GB peak forecast omitted temporary per-role tree/extraction overlap and is not a valid
peak bound. Late build sampling saw minimum free11,085,713,408B, a6,401,241,088B free-space drop from
prebuild; sampling began late and is not a complete global peak measurement. Prepared images/scratch
occupy4,081,483,776B with13,404,135,424B free. Retiring only own reproducible preboot scratch precedes
actual host admission:14,744,276,992B free, strictly greater than12GiB/12,884,901,888B. No threshold
was relaxed or admission inferred from the earlier df. Runtime minimum observed free14,718,996,480B.

After independent reconciliation and confirmed runtime shutdown, all three04 raw images are
losslessly represented as zstd using the same full decode/hash/length/integrity/custody/reference
checks as02/03.04 saves1,861,160,960B. Original partial-effect image bytes, test authority, keys,
capsule and failure receipts remain; original outcome is not rewritten.02/03/04 together save
5,575,979,008 allocated bytes, with nine new custody records and three restoration manifests separate
from65 historical CAS manifests.01–04 now retain12 archives, zero raw images; no raw restore, shared
image/volume prune, historical CAS mutation or root archive scratch.

Final12:29:11 snapshot: root free11,080,871,936B/8,575,877 inodes; LinuxData16,579,739,648B/
18,535,504 inodes. Relative to block entry, free delta root−5,468,160B/Data+2,800,201,728B; filesystem
delta is not attribution of every byte. Entire component tree3,600,576,512B;04 fixture905,363,456B
(01/02/03 respectively891,641,856/887,595,008/904,806,400B). Production evidence tree3,117,056B.
All four40-file capsules,12 compressed-image hashes, original225/283/283 file inventories for02/03/04 and external
test keys verify.43pins,65 historical CAS manifests,459 original41 evidence files, original healthy
containers, both OWNER states and SSH agents are unchanged. Main4055470d and contractc18bf7c9 remain
clean/untouched; active dad9 holds safe source/docs commits. No delegation/new worktree.

Production mutations this block0. NEW recovery-20261216-105023-0d047486, consumers, timers and existing
client results remain preserved; OLD is not manually stopped/deleted and NL2 incident is not repaired.
NEW-bound after-OLD-expiry observer is running as a bounded pending process for13:16UTC,360s budget,
retaining its intent/result separately under emergency-owner-20261216T1105Z. It checks NEW routes/
grants, four bindings, HTTP/load/timers and observes OLD state. Result is PENDING, not PASS; development
did not wait for it. Next production policy due14:20:25, no manual renewal. Product versions, release
artifacts, catalogs and production policy remain unchanged; no deployment/rollback is performed.

## Authorized corrected component retry — storage checkpoint

Base7d75c2e2023c48b24e920c42f099a2d99368546d. Exactly one new physical component experiment is
authorized, second total; it is not bounded42. Production remains read-only. NEW-bound after-OLD-expiry
observer is scheduled13:16UTC with360s bound and the unchanged exact post-readback program/hash,
except OLD is observed rather than required to remain active. Result PENDING, not PASS. NEW plan
5a993e20 remains the target; next policy due14:20:25, no manual renewal or OLD stop/delete.

Storage at block entry: root11,086,340,096B and LinuxData13,779,537,920B free. Only own02 (unbooted,
no admission) and03 (executed failure before successor effects) are re-represented. Read-only host
PID/fd/maps/mountinfo/argv audit, active-container mounts and loop backing checks pass before
compression and again before each raw unlink. zstd integrity plus independent full decoded SHA256
and2,147,483,648-byte length checks pass for each disk. Raw inode/mtime/ctime/ownership/xattrs/hash
are checked again; durable verified receipt/custody manifest precedes unlink. No full raw restore.
Original225/283 evidence files, source capsules and external test keys are hash-preserved;03 failure,
UNKNOWN, retention and acceptance receipts unchanged. authority_removed=false/authority_retained=true.
Own02 saves1,853,685,760B;03 saves1,861,132,288B, total3,714,818,048B. Six new per-image zstd custody
records and two restoration manifests are distinct from the65 untouched historical CAS manifests.
Private root: `/mnt/data/family-connect-work/exact-tail-component-20261216/retry-20261216T1208Z/`.

Before another image build, the actual historical/retained host reader passes1785 entries in
28.688607s, including full retained CAS streams. Full checks of all nine own01/02/03 zstd streams,
40 source files and offline image/tool/KVM prerequisites pass. Frozen capsule SHA256
`c48899bd26063bc6440ff535edc575a792d6c5c67ab17253c15b506f67b475fc`.
Peak model: images2.8GB + max(preboot scratch1.4GB, runtime growth reserve0.6GB) =4.2GB, because
own preboot scratch is retired before runtime. Available17,486,954,496B leaves13,286,954,496B,
strictly above12GiB (12,884,901,888B); actual admission after prepared images remains mandatory.
No source modification
since b60a0895's178 targeted regressions; unchanged178/666/97 gates are not rerun without cause.
New physical attempts in this block:0. Original source/guards, setup600s and switch120s are unchanged.

## Final NEW observation and client checkpoint,11:51–11:55UTC

Production recovery `recovery-20261216-105023-0d047486` remains active on NEW51212/51196,
bound to immutable plan SHA256 `5a993e20f30427d1dff09652dee4da213e48c471f21668c2156f5294793fa777`.
The NEW-specific observer starts11:50 against due11:35:13 and observes actual scheduled issuance
`scheduled-1797421788-e9f34b6ceedce520`, started11:49:48. It first sees CLEANING with an owner,
waits without effects, then completes11:51:29 with strict COMMITTED_CLEANED_CURRENT, CLEANED3/3,
no transaction owners, CRL27599 and leaf/CRL expiry16December15:50:25UTC. Headroom14336s.
Private `new-observer.result.json` is NATURAL_SCHEDULED_STRICT_OBSERVED; independent strict material
is retained under `natural-renewal-1797421800/`. This is not the unchanged OLD observer, NOOP,
manual renewal or full R2 natural-run acceptance. Production observer remote_mutations=false.

One fresh NL1 check on the existing authorized test identity receives profile200/challenge at
11:51:31, fetches current bootstrap and establishes a new authenticated connection. It finishes
11:52:30 with DNS3/3, HTTPS4/4, expected NL egress verified and mux PASS/exit0. Private evidence:
`client-NL1-after-natural-1797421890/sample-summary.json`. Original identity/key custody and device
settings remain unchanged. The earlier post-cutover NL1 HTTPS3/4 failure remains evidence; this
successful sample neither identifies its cause nor guarantees continuous traffic. NL2 traffic
remains FAIL and was not repaired/reclassified using control-path or service health.

Final independent `post-readback-1797421971/summary.json` completes11:53:08:
CUTOVER_BINDINGS_OWN_TIMERS_STRICT_VERIFIED,43pins, all four NEW consumer bindings and live HTTP/load
namespaces verified. HTTP now PID2265464/invocationb8f5bb3a5f214731a40e7c3c60ec19f1, replacing the
immediate post-cutover PID after natural issuance; load remains PID2211428/invocation5ad8f14b83184f17ad07c1a4ac067f3e.
Both renewal/directory timers remain enabled/active with original definitions/enablement, no held
own timer left behind. Final strict11:53:04 is the same scheduled operation, CLEANED3/3/no owners,
headroom14241s. OLD PID3671802/invocationaabf97c0/restarts0 remains unchanged, not manually retired.
Finite bounds are unchanged:17December HTTP09:59:30, OWNER09:59:59, grants/carriers10:00:00UTC.
Any uncertain future action requires independent reconciliation, not automatic effect replay,
blind rollback or editing old expiry/receipts. No additional deployment or release is implied.

Preservation rechecked11:55:43:43pins,65 unchanged CAS manifests,64 registry files,459 original41
evidence files,28 original proposal files, three original healthy containers, SSH agents and both
untouched worktrees. OLD/NEW OWNER state matches the post-cutover baseline; zero live VMs. New retained
component tree6,402,048,000B and production operation tree3,104,768B. Free root11,098,841,088B/
8,576,321 inodes; LinuxData13,780,471,808B/18,536,032 inodes. Relative to10:48 entry, free-space
delta is root−303,104B/Data−6,409,924,608B; this is filesystem free-space change, not attribution of
every byte to this task. Private preservation receipt is `preservation-after-observer.json`.
Source/tests/docs are committed separately from private authority, images and operational evidence;
product versions, installers, catalogs and signing material remain unchanged.

A is complete within its finite scope, with NL2 traffic failure explicitly outstanding. B has an
implemented exact entry and one reproduced pre-tail technical failure, documented below. Corrected
source is not physically validated; exact tail costs/full120s budget remain UNKNOWN. No second
component attempt,42/43 or full R2 natural-run is started automatically.

## Single physical component refusal and source-only correction,11:37–11:40UTC

Actual first VM/component attempt is host03, source `e18919fc4d50a4aa71bc8dcbe9695f59065d1a70`,
fresh fixture `preview-sandbox-7687bd1728ba455c`, candidate `recovery-20261216-113711-daa911b4`.
Its native plan SHA256 is `997c11c91246f8a696679228bb81067cdecf533a8545e16e675b88445e91fd31`;
the executed40-file capsule SHA256 is `3862034fdb56c49b117fc553ac4cf2a8a9b371dcf0a4d92970cc93a25efe4710`.
01 consumed only preboot host admission;02 was never admitted. Fresh authority/PAM/initial OWNER,
real initial scheduled issuance and independent disposable baseline are created. Initial setup
takes113.565388025s, outside the component metric and NOT accepted first stages of R2.

Component request fails in its first all-target environment read, before signed successor setup:
`DISPOSABLE_TARGET_IDENTITY:NL2:freshness:observed_at=1797421041:verified_at=1797421040`.
The component adapter incorrectly used cross-guest integer wall age instead of the existing
authenticated monotonic round-trip mode already used by the normal disposable authorization reader.
Guard refusal is retained; no clock clamp/tolerance, admission extension or replay. First-to-last
runner polling interval9.228321544s is a polling interval, NOT an exact tail/setup duration.

Independent read-only debugfs inspection of the three stopped original images verifies matching
retention SHA256, empty candidate native journal/receipts, absent setup/component authorization,
absent setup completion/component terminal, and absent candidate RU/NL grant/route audit directories.
No successor prerequisite effect or login/drain/switch/restore ran. All3 flush ACKs and graceful
shutdowns, process/container cleanup and pre/post preservation are confirmed. The original host
verdict label TAIL_HOST_CLEANUP_UNCONFIRMED bundled nonzero producer exit with cleanup; it is not
evidence that cleanup failed. Raw verdict stays unchanged; current source distinguishes producer
failure from cleanup failure.

Minimal source correction measures each authenticated remote read's monotonic RTT and passes it
to the existing `<30s` disposable freshness verifier, just as the full reader already does. Local
RU observation still requires its original wall freshness.178 targeted regressions pass4.31s,
including negative/expired RTT, future local timestamp and producer/cleanup classification. Full
R2 outer guards and original120s remain unchanged. The executed e189 capsule is immutable; the
corrected source has NOT been physically tested. No second component boot, bounded42/43 or natural
R2 run is authorized by this result. This is an implemented fixture with a reproduced technical
failure, not a report that the fixture is absent.

### Full-path budget decision after the experiment

| Obligation | New evidence |
| --- | --- |
| Fresh fixture baseline/initial scheduled setup, excluded from component metric | 113.565388025s |
| Candidate setup collection/environment admission | Refused;9.228321544s polling interval, not exact setup latency |
| Exact login installation and independent confirmation | NOT_REACHED / UNKNOWN |
| HTTP drain, zero injected requests/zero production clients | NOT_REACHED / UNKNOWN, not a zero-duration drain |
| Actual native switch worker and independent terminal | NOT_REACHED / UNKNOWN |
| Post-switch bindings and own timer restoration | NOT_REACHED / UNKNOWN |
| Net post41 VM savings G | UNKNOWN; no physical speedup established |

Historical41's139.473228s through refusal is a reference, not a successful new-path prediction.
Budget worksheet to actual switch remains `139.473228 - G + login + login/switch checkpoints +
drain + actual worker-to-switch + variability`. G also cannot silently absorb unmeasured differences
between refusal and successful-stage finalization. Reference required savings exceed19.473228s
plus those unknown added terms; observed staging spread8.252s is retained, not a proven worst-case
tail bound. Separate switch proof/terminal, binding and restoration costs remain required; they do
not acquire a new global120s cleanup limit. Component setup time is not a claimed optimization.
Consequently no defensible positive120s reserve exists: bounded42 is NOT_RUN, no automatic43 and
no full natural-run. A future corrected component experiment requires a fresh authorized attempt.

## Exact tail component implementation checkpoint

Storage/preservation snapshot11:44UTC: all43pins,65CAS manifests,64 prior registry files,
459 original41 evidence files,28 original proposal files, three original healthy containers and
existing SSH agents remain unchanged. OLD and NEW OWNER PID/invocation/restart state is unchanged
against the post-cutover baseline. No live VM remains. Main4055470d and contractc18bf7c9 worktrees
remain clean/untouched; active dad9 contains the committed changes. No new worktree or delegation.
Each of the three newly retained source capsules verifies40 files:01 `6d911694`,02 `18178def`,
03 `3862034f`; only03 booted. The failed03 images and test authority remain original and private.
01's own unbooted disk bytes are retained in fully decoded-SHA-verified zstd representations on
LinuxData, saving1,853,612,032 allocated bytes;02 remains raw/unbooted. Only reproducible own
preboot scratch is retired, with own keys preserved separately. No historical raw restore, CAS
deletion/change or root archive scratch. Newly retained component tree6,402,027,520B; production
operation tree2,510,848B. Free root11,082,297,344B/8,576,480 inodes and LinuxData13,781,225,472B/
18,536,121 inodes. These are11:44 observations, before the pending natural/client readbacks.

New `scripts/owner_week_tail_component.py` is an explicit disposable-only entry, not StageExecutor
continuation and not an acceptance mechanism. The existing fresh image/PAM/initial-schedule setup
creates its own test CA, SSH keys, initial OWNER/carriers and independent baseline. Component setup
then signs a separate test-only statement and executes actual grants/routes/OWNER/carrier staging
and four-consumer qualification with independent readbacks. No historical39/40/41 terminal is
used as executable setup, no fictional APPLIED record and no production authority is imported.

Entry requires UID993, fixed private paths, root-owned component image marker/public key, exact
source capsule, fresh three-guest boot/authority bindings and isolated link/MAC/no-default-route
proof. Input/image mode is bound; the normal full executor explicitly rejects component requests.
Setup has a separate600s test authorization. Following setup, current authenticated preflight
supplies the unchanged native120s switch admission and a distinct120s component authorization.
Neither changes or extends full R2 admission. There is no force/skip-guard mode.

The exact login installer/independent reader are minimally factored into shared functions; normal
production entry retains its original full native-plan/authorization guards before calling them.
Native worker, HTTP drain, binding readers and own timer restoration are reused unchanged. Idle
workload is explicit: zero injected HTTP requests, zero production clients; fixture publishers
remain active. Timings distinguish fresh prerequisite setup, subsequent precomponent checks,
login and nested independent read, dispatch, actual worker/drain receipt intervals, terminal
readback, live bindings and timer restoration. Production latency distribution, full R2 boundary/
authorization/ledger costs, natural issuance and process-death/login acceptance are not measured.

One fresh component run is selected after targeted offline checks. The host retains all test
authority/evidence and returns only COMPONENT_MEASURED_NOT_R2 on successful component checks;
full qualification explicitly rejects this result. A failure is retained, not replayed. The
source pin for the refactored backend is updated in the candidate contract only; original43pins,
65CAS manifests, published/consumed source capsules and the production emergency bundle are not
changed. Exact-source targeted locked-interpreter gate666PASS/0SKIP in184.70s covers component,
login adapter, production backend/contract, native plan/qualification and affected issuance
entrypoints/images/runtime/launch. A retained schedule is read only as an offline format regression,
not used as executable setup. Earlier missing-test-path/no-tests invocation and SOURCE_CHANGED
failures before refreshing the candidate backend pin are retained, not physical failures. Intermediate
gate451PASS/1SKIP is superseded by the exact-source result. Whitespace/syntax checks pass.
At this source checkpoint physical measurements were pending; the single later physical refusal
is recorded above, with exact tail costs still NOT_REACHED rather than an acceptance PASS.

First component host admission (sourceb74180c7) fails in1.660941s at PRESERVATION, before
`boot.intent.json`, VM or component effects: R3 retained `RU.img` is already represented by its
verified CAS manifest. Historical19 handling supports CAS, but retained3 still assumes raw images.
Original admission, unbooted images/source/test authority are retained; no replay. The narrow host
fix uses the same bound pointer/manifest/chunk readback for retained images, additionally requires
the CAS decoded SHA to equal the original retention SHA, and preserves raw-image hash verification.
All three actual retained manifests match their original retention hashes;92 affected offline tests
pass3.35s, including wrong decoded-hash rejection. No CAS deletion, raw restore or weakened gate.
Next package uses fresh images/authority and fresh host admission; this is still the first selected
physical component attempt, not bounded42 or a repeated native effect.

Pre-physical review additionally requires the retained raw-image cryptographic gate, not merely
the CAS manifest's assertion. Final host reader now bounds each zstd decode to4MiB, verifies each
decoded chunk SHA and the entire retained decoded byte count/SHA, preserving stable manifest and
chunk custody and the existing180s host deadline. No raw image is materialized.97 targeted tests
pass3.30s, including corrupted chunk/full digest/length/deadline. The actual read-only base-image
helper verifies all6,442,450,944 decoded retained bytes and three original digests in34.699160s.
Intermediate9da6f2e0/02 images remain unbooted, with no host admission; they are superseded before
any physical effects, not treated as a successful measurement. Fresh03 must retain12GiB headroom;
only this task's own unbooted01/02 representations may be losslessly archived on LinuxData with
full-stream verification. Historical65CAS manifests/chunks and executed39/40/41 remain untouched.

## Applied finite continuity,10:54–11:00UTC

The subsequent explicit owner instruction authorizes this separate production operation,
not R2 production apply. Existing dad9 and contract worktrees retained; no delegation/new worktree.
Actual operation `recovery-20261216-105023-0d047486`, immutable plan SHA256
`5a993e20f30427d1dff09652dee4da213e48c471f21668c2156f5294793fa777`.
Private reviewed root `/mnt/data/family-connect-work/emergency-owner-20261216T1105Z/`;
its directory label is not a collection timestamp: the actual plan was collected10:50:23.
Earlier10:15 proposal and its28 files remain unchanged. The new bundle matches its five
reviewed executable hashes exactly.12 targeted source tests pass with bound private inputs;
the initial unbound run1PASS/11SKIP is not counted as that gate. Source applicability is not
new physical acceptance. No product version, installer, catalog, CA or enforcement changed.

Fresh strict10:54:42 and three-node direct admission10:54:43–45 verify43 pins, unchanged
predecessor/transaction, absent owners/intents, quiet writers, exact grant preimages and free
NEW51212/NL1,51196/NL2/resources. First effects occur10:54:51 within the original11:20:23
first-effect deadline. Prepare/grants/forward/independent route verification complete10:55:04.
Real root/root-directory/load/HTTP contracts pass both NLs before single rebind. Durable intents,
original ACKs and independent receipts are retained; no effect replay or manual issuance.

Worker terminal10:57:01 follows normal HTTP drain. HTTP PID2211569/invocatione1c771ab and
load PID2211428/invocation5ad8f14b independently bind NEW socket inodes52488254/52488255.
Strict current verification releases only this operation's two timer holds10:57:46. Independent
11:00:39 read confirms all four unit bindings, live namespaces, timer definitions predating
collection, unchanged enablement(enabled), active timers and strict scheduled1797411883/
CLEANED3/3. An intervening read-only RU SSH banner timeout is retained; no modifying phase was
repeated. OLD OWNER PID3671802/invocationaabf97c0 and all original carriers/receipts remain.

Finite NEW deadline17DecemberUTC: HTTP stop09:59:30, OWNER09:59:59, grants/carriers10:00:00.
Old finite cleanup remains; new cleanup owns only exact new units/sessions/added grant hashes.
No manual OLD retirement. Any uncertain cutover requires state-bound independent reconciliation,
not automatic rollback, expiry editing or consumed-plan reuse. Read-only entrypoints remain
the new bundle's route `--status`, service `status` and strict verifier against its plan03.

Existing authorized test identity/key custody and device settings are unchanged. Before effects,
NL1 passes DNS3/3,HTTPS4/4,egress/mux; NL2 authenticates but HTTPS1/4,mux FAIL, DNS not reached.
After effects, both receive current profile/bootstrap and establish new authenticated connections,
but NL1 HTTPS3/4,mux FAIL and NL2 HTTPS0/4,mux FAIL. Detailed event read clarifies the original
DNS-success counters0: DNSRequests0, no mux_dns or egress events. DNS and expected egress were
NOT_REACHED/UNKNOWN after HTTPS failure, not independently failed DNS queries. This is verified control
continuity, not full client traffic acceptance in this initial sample; neither failure is erased or
attributed without evidence. The separate post-natural NL1 PASS is recorded in the final checkpoint.
No NL2 repair was attempted. Existing180s native probe budget, no administrative tunnel.

`new-observer.intent.json` binds NEW operation/plan/source, baseline scheduled1797411883,
due11:35:13 and11:50 read start; bounded600s with separate90s strict budget. It is not the
unchanged OLD11:50 observer. No NOOP or manual renewal counts as issuance. It later completes11:51:29
with the genuine NEW-bound scheduled operation/strict material recorded in the final checkpoint.

Storage at entry: root11,099,144,192B/8,577,044 free inodes; LinuxData20,190,396,416B/
18,537,457 free inodes. No image restore/repack/CAS deletion or root archive scratch.
New retained data is private operational plans/readbacks/client evidence, not committed secrets.
Final storage and retention accounting is in the final checkpoint. Exact tail implementation and
the single physical technical failure are recorded separately;42 gate unmet, R2 NOT_ACCEPTED.

## Historical10:34 source-only checkpoint

Single session, existing dad9 checkout; starting published HEAD24aa445c. No new worktree,
delegation, dispatcher, production mutation or physical42. R2 remains NOT_ACCEPTED.
This is a source/analysis checkpoint, not a completed physical timing qualification.

## Production and continuity decision

The00:50 observer actually completed00:50:44UTC: scheduled-1797382166-f1310d2a25523c89,
COMMITTED/CLEANED_CURRENT, CRL27595. This is now historical, not the current health proof.
Fresh strict10:10:09UTC observes scheduled-1797411883-583288e3326f2e4f,
COMMITTED/CLEANED3/3, no owners, verified installed leaf/CRL27598, expiry13:05:13UTC;
headroom10504s. Directory expiry NL1 13:05:42.754/NL2 13:05:44.905UTC. Both bootstrap
services run without restart.10:12 route/consumer readbacks confirm actual15December OWNER
active, same PID3671802/invocation, NRestarts0; HTTP/load active, both scheduled timers active,
writers quiescent/successful. This is control/material health, not a new client traffic test.
Final strict10:32:08 confirms the same operation/CRL and CLEANED3/3, headroom9185s;
10:32:16 route/grant/consumer readbacks again confirm the live channel and active timers.
NL2 trafficFAIL remains its separate open incident; NL1's earlier traffic PASS is historical.

Actual current config: OWNER ends today13:14:59UTC, HTTP stop13:14:30, grants/carriers13:15:00;
1800s headroom boundary12:44:59. About3h remained at the fresh read, less than the approximately
4h55m of two natural waits alone, before development, native transition and final acceptance.
Completing R2 is explicitly NOT the continuity strategy. Read-only follow-up is scheduled11:50
against the working15December plan;11:35:13 is the expected expiry-minus90m threshold, not a
guaranteed issue timestamp. The actual configured OWNER deadlines above do not depend on it.

Concrete separate emergency proposal:
`/mnt/data/family-connect-work/emergency-owner-review-20261216T1015Z/OPERATOR.md`.
New operation recovery-20261216-101544-1f712fb0, plan
1a9080cf90d2c061838f0bfed449f2891f4dbd8851313c579819d32c9abfe059, exact current predecessor
62e8dc910cbfae487a8800d3903468f74a63879372635fd643f496af654a2a7e. NEW51212/51196 are separate
from working OLD50212/50196. New finite expiry17December10:00:00UTC; OWNER09:59:59,
HTTP09:59:30. Seven native programs match applied15December after explicit port substitution;
services/verifier/observer are byte-identical. Positive three-node guard, six negative guards,
43 preserved pins and12 targeted tests checked. New-plan collection/admission observations are
read-only, not an actual new overlap/cutover. No additional physical continuity acceptance claimed.

10:21 direct admission verified quiet/current state and absence of own resources. Its immutable
legacy receipt covers42 files; a separate checked current OWNER config supplies the43rd pin.
The old apply wrapper's literal42 is not a current gate. Fresh strict/admission <180s and all43
bindings are required immediately before a separately approved apply. This collected plan also
has first-effect limit10:45:44UTC; after that or any input change, collect/review a new unused plan,
never extend this one. The private proposal enumerates exact resource ownership, phases,
independent readbacks, own-timer restoration, no replay and UNKNOWN recovery. OLD remains live
before cutover. No automatic rollback after uncertain cutover and no premature OLD retirement.
Production effect scope must be explicitly approved: this block is read-only. Adapter applicability
is checked; current permission is not being used to conceal an unimplemented adapter.

## Accounting: historical41, not reconstructed40

Original41 collect1797379131, expiry1797379251; operation recovery-20261215-235850-34c704ce.
Disjoint wall intervals through refusal total139.473228s:

| Interval | Seconds |
| --- | ---: |
| Collect and preparation | 8.648960 |
| Commands, including native calls/local preparation | 51.129557 |
| Direct command readbacks | 6.909437 |
| Fresh boundaries, including their nested reads | 37.634814 |
| Other stage work | 35.150460 |

The last row includes terminal read batches14.517132s and live environment authorization
reads5.744669s. It is not all CPU or avoidable overhead. Historical40's30.537384s remains UNKNOWN.

### Obligation → callers → actual verification

Counts and inclusive/exclusive seconds below come from41's existing trace. Exclusive is per-thread
excluding recorded child intervals, NOT additive wall time across threads. No sum of these rows
is used as a budget. Worker overlap is not demonstrated A/B savings.

| Obligation / callers | Calls; inclusive / exclusive s | Treatment |
| --- | --- | --- |
| Fresh authorization: stage entry, command boundary, native_plan | authorize17:9.099/.015; authorize_disposable23:12.435/.005 | Retained at distinct boundaries; no live PASS cache |
| Signature: authorize, initial acceptance/recovery | 123:3.393/.694 | Current signature/expiry checks retained |
| RU/NL1/NL2 environment: verify_disposable_environment → read_disposable_targets | 23:11.006/.086; batches23:8.310/8.310 | Already parallel,69 authenticated target reads; worker inclusive20.571 is not wall |
| Scoped inputs: commands, acceptance, native/read_only_plan, readers | scoped451:13.860/1.738; load_bound_plan466:5.833/4.281; verify_sources733:5.426/5.426 | Share verified immutable preparation within one call; still recheck next read/boundary |
| Command catalog / acceptance / dependency construction | 168:9.933/3.953;169:9.655/.433;169:2.761/.104 | One catalog/composition through recursive dependency construction; no dependency proof cache |
| Native receipt: Recovery.fresh/verify route, grant proof, prepare proof | Receipt helper itself not selected in41 trace: count/exclusive UNKNOWN | Post41 grant dedup retained. Current diagnostics now select the helper |
| Dispatch chain: recovery, resolve, resource/terminal proof | inspect440:35.350/8.258; semantic verify3079:24.986/16.924 | Full chain verification retained, including changed chain/restart. No memoized live evaluation |
| Stage ledger: inspect_operation | inspect187:.649/.179 | Retained flock and before/after chain checks |
| Stage-terminal independent checkpoint: accept_command_stage → read_command_batch | accept7:19.007/.127; extra batches14.517 wall | Not merged with earlier effect read or a different boundary |
| All command read batches | 19:23.376/23.376 | Nested in multiple phases; not an extra23.376s on top of wall table |
| Durability | fsync1044:2.992/2.992 | Intents, immutable resolutions, fsync and no-replay unchanged |

No safe evidence supports deleting a required checkpoint or reusing an old authenticated PASS
after an effect, boot/restart, ledger change or boundary change. Ledger verification also checks
current monotonic freshness; naive evaluation caching is not a pure immutable computation.

### STAGE and qualification

STAGE_CONSUMERS13.001s (40:4.749s, observed spread8.252s): native_plan .510,
Recovery.fresh5.297, stage RPC7.150. Fresh's NL1/NL2/RU prepare/RU verify calls take
.353/.329/.357/.274s; intervening time includes local proof preparation. It is not proved CPU
time, and the difference between40 and41 is not a controlled A/B experiment.

Qualification23.121830s: native_plan .560; first live proof4.640; source-before .330;
actual four-consumer native qualification10.992; source-after .376; second live proof5.822;
publication .351; small residual local work. Two live proofs straddle actual probes/publication:
they cannot be collapsed into one cached result. OLD/NEW/four consumers/both NL coverage stays.

Prepared first-command boundaries used monotonic ages .575/.653/.631/.947/.612/.754s.
VERIFY_NEW_ROUTE was rejected EXPIRED_OR_FUTURE at1.300466s monotonic and recollected;
its wall age was NOT RECORDED and remains UNKNOWN. Both clocks must satisfy0≤age<2s.
Later commands have no reusable prepared snapshot. New diagnostics record both clocks and
the reason; the freshness limit and authorization ordering were not changed.

## Source changes and measured savings

`PinnedPrimitives` now carries a checked composition/catalog through private command-reader and
recursive acceptance/dependency preparation rather than re-entering the same public preparation.
Each public read still collects a new authenticated response and revalidates source/plan inputs
after it. No response cache, worker increase, ledger cache, fsync removal or earlier effect.
The source pin is updated; executed41's capsule is untouched. Readback tests enforce two input
checks, one catalog construction, one actual reader call, rejection on changed inputs, and a fresh
read on the next invocation. Diagnostic helper coverage/both-clock reporting is extended.

Alternating24-sample host-only pure preparation measurement (no mock RPC timing and no effects):

| Pure work only | Before median | After median | Median difference |
| --- | ---: | ---: | ---: |
| Acceptance preparation, no stage dependency | .015969s | .013173s | .002796s |
| Reader preparation segments, excluding observation | .055567s | .038544s | .017022s |

Reader preparation ranges .051981–.060579s before and .035393–.070973s after: even this local
measurement has an outlier slower than before. Do not multiply medians by historical call counts
to claim physical savings. Post41 grant dedup physical savings remain UNKNOWN; recursive
dependency savings and current total VM path also remain UNKNOWN. No physical speedup is claimed.

## Tail capability and budget decision

Exact tail component physical attempts:0. Bounded42 attempts:0. Natural-run:NOT_RUN.
Existing emergency/combined fixtures execute their own combined-bind/drained/switch sequence;
they do not execute current PinnedPrimitives login installation plus the native rebind worker and
its independent terminal. Existing login fixture adapts the accepted launcher, not the current R2
catalog/ownership extension. Calling those fixtures would produce a different component timing.

The current exact tail is available through the native issuer runner, whose fresh signed request
starts the original collector and complete stage chain. It has no independently admitted tail-only
entrypoint. Login requires the bound NEW owner package/PAM manager/agent; rebind requires actual
route/grant/staging/qualification receipts and the original switch admission. Reusing41's UNKNOWN
chain, installing NEW before its admission, inventing APPLIED prerequisites or refreshing the same
operation's admission would violate this task. No historical image restore is needed to establish
this code-path gap. Implementing a dedicated component setup in the existing disposable fixture,
with real native prerequisite effects/test authority and independently verified receipts, remains
engineering work; it was NOT implemented or physically measured in this checkpoint.

| Missing exact tail cost | Result |
| --- | --- |
| Login boundary, installation, independent read/terminal | UNKNOWN;40's boundary6.116668s is historical only |
| HTTP drain | UNKNOWN, not zero; workload dependent |
| Native switch worker, excluding separately reported drain | UNKNOWN |
| Independent switch readback and terminal | UNKNOWN |
| Post-switch bindings / own-timer restoration / finalization | UNKNOWN separately; no new global120s cleanup limit |

Budget before actual SWITCH is139.473228 − G + remaining login boundary/install/read/terminal
+ switch boundary + drain + worker-to-switch, with G the as-yet UNKNOWN physical savings.
Independent switch proof/terminal cost must additionally be measured under its existing causal
upper-bound contract; subsequent issuance observations/cleanup do not receive a new120s deadline.
Required savings exceed19.473228s plus that missing pre-switch tail and variability reserve.
Expected reserve is UNKNOWN, not positive. The observed8.252s staging spread cannot be ignored.

Useful conditional floor, NOT a new performance claim: keeping41's measured first four wall rows
unchanged gives104.322768s. Keeping only the independent terminal batches14.517132 and environment
reads5.744669 from other-stage work gives124.584569s, already4.584569 over120 before any tail.
Even eliminating every other outside-phase cost would not close that reference composition.
Savings must therefore also come from measured work inside the major phases, not just a small helper.

Decision:42 is not justified by available measurements. Minimal next composition work is the exact
isolated tail fixture described above, then an input-bound preparation context for a whole protected
native proof call (catalog/dependency traversal shared, changed chain always reverified). It must not
cache live PASS across boundaries or remove the stage-terminal checkpoint. Contract/deadline changes
are NOT proposed as silently applied fixes; if later measurements still exceed120, any change to
checkpoint composition requires a separate explicit review. Historical39/40/41 remain unchanged.

## Verification and storage

Targeted native plan/backend/acceptance/approval tests280PASS; emergency applicability12PASS in
its own process (combined execution exposed the existing frozen-import namespace/location guard,
not permission to weaken it). Both-clock/trace tests4PASS. Host pure-preparation comparison1PASS.
Exact-source49-file gate2641PASS/1 root-only skip/4 subtests in355.93s; separate root gate3 tests,
7 real credential variants PASS in .441s. The added both-clock test passes separately (4 timing tests
total); no changed executable after that full gate. Tests are not physical or performance acceptance.
No runtime image, VM, large backup or root archive scratch was created.

Private evidence: `/mnt/data/family-connect-work/physical-successor-20261210/timing42-20261216/`.
Storage baseline10:10:04: root11,122,180,096B; LinuxData20,193,312,768B. Final df, private receipt
allocation, test-scratch retirement,43 pins/65 CAS manifests, original OWNER/agents/containers and
both checkout preservation are recorded in its final storage/preservation receipt. CAS untouched;
no raw restore/repack/chunk deletion or inter-filesystem archive transfer.

Storage checkpoint10:34:31UTC, after completed offline scratch retirement196,079,616B:

| Filesystem | Free bytes before → after | GiB before → after | Net df change |
| --- | --- | --- | ---: |
| root | 11,122,180,096 → 11,105,976,320 | 10.358337 → 10.343246 | −16,203,776B |
| LinuxData | 20,193,312,768 → 20,191,227,904 | 18.806488 → 18.804546 | −2,084,864B |

Free inodes root8,577,424→8,577,270; Data18,537,652→18,537,467. Measured new retained private
checkpoint/review/read-only evidence978,944B at that snapshot, before this final text receipt;
background writes/Git metadata are included in df, not relabeled as cleanup gains. Repack/transfer0.
All43 pins,65 manifests,459 original evidence files and executed/post41 source capsules checked;
three original containers retain identical image/mount records/PIDs/start times and healthy status.
OWNER/SSH agents unchanged;11:50 observer pending. Source commit e070f80f is pushed/remote verified.
