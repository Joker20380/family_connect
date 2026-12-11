# Production state — current verified facts

## NL2 diagnostic readback — 11December2026 09:50–09:56UTC

Live and installed gateway SHA256 both match70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6.
The saved297-file source capsule and both retained identical builds are verified; current
HEAD is not the installed implementation. Effective duration4h/seed TTL4h, one rotation
after3h and Restart=always/30s exclude scheduled lifetime/rotation at the09:34 failure.
The pre-failure directory snapshot expires11:31:53UTC, not the new13:34 directory.
The narrow failed-invocation journal contains only the generic stop message. No recorded
kernel OOM appears; current cgroup counters are not retrospective proof about the old process.
At09:56:18UTC PID2931092/invocation remain active, NRestarts2: no additional restart observed.
The live process lacks FC_FATAL_RECEIPT_DIR; the installed optional first-cause receipt
cannot be assumed to have been saved. Root cause remains unresolved between seed/runtime
and HTTP-serving error paths. No current source patch has been installed by this task.
RU timer read09:56:40UTC: next normal renewal poll10:00:05UTC; credential due10:00:44UTC,
expiry11:30:44UTC remain from the09:43 material verification. Do not equate poll with issuance.
[Source/diagnostic distinctions](releases/2026-12-10-mesh-migration.md#nl2-second-exit-diagnosis-11december0956utc).

## Operational readback — 11December2026 09:41–09:43UTC

**New confirmed NL2 bootstrap failure, recovered:** exit1 at09:34:13.258798UTC,
automatic start09:34:43.298885UTC (30.040087seconds). NRestarts1→2, PID2846617→2931092,
InvocationID changed; this is not the old counter and not a planned renewal stop.
Only "bootstrap broker stopped" precedes exit1; underlying error remains unknown.
At09:41/09:42 the new invocation is unchanged and active; all five checked NL services
(bootstrap/MESH, AWG, TCP, paid-watch, server-load) are active/running/success on both NL.
Fresh traffic NL1 09:39:39 / NL2 09:40:21UTC passes Family auth,4HTTPS,3DNS and expected
egress; cached-bootstrap fallback remains, not normal-NL-API or continuity acceptance.

No new issuance: current operation remains scheduled-1796974201-fcc97410d3f25e71,
COMMITTED, independently verified CLEANED archives on RU/NL1/NL2, no owners before/after.
All three materials validate against trust anchors and share CRL27554; both NL floors27554.
Strict verifier still REFUSES CURRENT_VERIFY_REFUSED:NL2:BOOTSTRAP_NOT_STABLY_ACTIVE,
now with a confirmed new crash, not merely the historical NRestarts1.

Leaf/CRL expiry remains11December11:30:44UTC; valid directories expire NL1 11:31:15UTC,
NL2 13:34:43UTC. Fresh installed policy gives leaf/CRL threshold5400seconds and approved
scheduled renewal=true, hence due10:00:44UTC. Both actual RU timers are enabled/active.
09:30:05–09:30:16UTC timer invocation reports NOOP, due=[], writes/restarts0; directory
sync succeeds, latest observed trigger09:42:07UTC. Renewal timer is every15min, accuracy10s,
next observed scheduled poll09:45:05UTC; issuance is expected at a later due-eligible poll
(approximately10:15 if this cadence persists), not guaranteed at10:00:44.
Remote alert delivery is UNAVAILABLE. Owner should supervise the next due-eligible cycle
well before11:30:44UTC and separately diagnose recurring NL2 exit1; no manual replay or
restart/counter reset is warranted by this check. Migration remains PAUSED.
[Read-only evidence and interruption limits](releases/2026-12-10-mesh-migration.md#operational-renewal-check-11december0943utc).

**11December09:32UTC manifest-only update:** Step4.3 refreshes exactly2bootstrap source
hashes in the NL native candidate manifest; no binary is rebuilt, installed or published.
Historical Android106 references/build evidence and production_acceptance=NOT_CLAIMED
are preserved. No production probe, service/timer/verifier/forwarding, VM, renewal or
migration change; operational observations retain their original timestamps.
[Manifest checkpoint](releases/2026-12-10-mesh-migration.md#step-43-nl-candidate-hash-refresh-11december0932utc).

**11December09:26UTC test-only update:** Step4.2 separates the nonroot interpreter unit
test from root-only runtime-history integration. HISTORY_DIRECTORY_OWNER and all production
code remain unchanged. No production probe, installation, service/timer/verifier, forwarding,
VM, renewal or migration change; prior operational timestamps are not refreshed.
[Test scope](releases/2026-12-10-mesh-migration.md#step-42-load-test-history-context-11december0926utc).

**11December09:12UTC test-only update:** Step4.1 corrects the witness-preflight test's
global-order assumption and verifies failure before closure execution/intents. No
production algorithm, installed binary, deployment, service/timer/verifier, forwarding,
VM or renewal is changed. Prior observations keep their original timestamps; migration
remains PAUSED. [Test checkpoint](releases/2026-12-10-mesh-migration.md#step-41-witness-preflight-test-contract-11december0912utc).

**11December09:04UTC source-only update:** RU independent closure-reader ordering and safe
Host RPC diagnostics are patched/tested locally, **not installed in production**. The
deterministic source-level lock conflict does not prove the cause of the last physical
run. No production probe, service/timer/verifier/OWNER forwarding change, VM or renewal;
prior observations keep their original timestamps. Historical UNKNOWN is untouched.
Migration and autonomy remain PAUSED, and the known phase0 gates remain open.
[Source-only scope and tests](releases/2026-12-10-mesh-migration.md#ru-reader-lock-ordering-and-safe-rpc-diagnostics-11december0904utc).

**11December08:43UTC isolated-only update:** verified archive relocation provides13.11GiB
for one fresh normal-runtime run atf38ebeed/executable7725e6ac. Operation
`isolated-physical-closure-ef33beb62817cc5a` fails before capture at independent RU cohort
proof read (host-RPC exit75, underlying exception unavailable). All guests are stopped;
no test processes remain. Canonical admission and isolated scheduled renewal are NOT_RUN,
not accepted. New UNKNOWN, aq/ar and all historical evidence survive. No production host
access, deployment, forwarding/service/timer/verifier change or renewal occurs; production
facts below keep their previous observation times. Migration/autonomy remain PAUSED.
[Storage, exact refusal and shutdown](releases/2026-12-10-mesh-migration.md#storage-recovery-and-one-isolated-run-11december0831utc).

**11December08:25UTC isolated-iteration update:** the requested fresh three-kernel run
is blocked before VM/operation creation by the unchanged >12GiB free-space gate; only
7.68GiB is available. Source7725e6ac, CPU/RAM/KVM and four normal-runtime input pins were
checked; no physical closure, transfer or scheduled renewal ran. All fixture guests remain
stopped. No production host access, deployment, forwarding/service/timer/verifier change
or renewal occurred. Prior production observations retain their original timestamps;
this is not fresh production health evidence. Migration/autonomy are not accepted.
[Isolated preflight and saved evidence](releases/2026-12-10-mesh-migration.md#isolated-run-blocked-by-storage-preflight-11december0825utc).

**11December source-only update:** safe bootstrap exit diagnostics are implemented and
targeted tests pass, **NOT installed in production**. No new live readback, runtime/client
version change, service action or renewal accompanies this change. The07:58 observations
below remain time-scoped evidence, not a fresh production health claim. Migration and
verifier changes remain outside this iteration; the original NL2 cause stays unknown.
[Implementation and checks](releases/2026-12-10-mesh-migration.md#bootstrap-exit-diagnostic-11december-source-only).

**11December07:58UTC diagnostic update — migration remains PAUSED.** Fresh NL2 reads
07:53:54–07:56:45 and existing RU observer07:57:10 supersede only the diagnostic facts
below; other hosts' full state has not been re-audited. One NL2 startup exited1 at07:31:23;
the actual error/stage was not logged. Configured automatic retry recovered07:31:53.
Same PID/invocation and NRestarts=1 through07:56:45: no ongoing restart loop observed.
Verifier requires absolute NRestarts=0, not no new restarts over an interval. Strict
acceptance remains REFUSED; neither counter nor predicate is changed. Latest existing
NL2 complete traffic PASS is07:38:41, not a fresh probe during this diagnosis.
Installed controller records the count but does not reject it; successful07:45 timer
check and current COMMITTED/no-owner state show no confirmed next-renewal blocker,
not guaranteed readiness. Fresh NL2 leaf/CRL expiry11December11:30:44UTC;90-minute due
boundary10:00:44UTC. No immediate production intervention is established as necessary.
The proposed sanitized startup error/stage logging is now implemented in source only;
production installation and qualification have not occurred.
[Exact evidence and limits](releases/2026-12-10-mesh-migration.md#nl2-bounded-read-only-diagnosis-11december0758utc).

### Retained full-state baseline

Observed **11December2026 07:36:08UTC** (exact service/transaction readback),
**07:36:40UTC** (coherent terminal archive/material observation).
**Session paused at the owner's request; historical engineering NEXTs are not active.**
Last fully accepted strict credential proof remains04:48:21UTC; the new operation below
has a consumer-stability refusal, despite terminal archives and passing traffic.
This is not a production authority-transfer acceptance.

## Source, installation and clients

- Working branch: `feature/device-technical-metadata-20261115`.
- Saved executable: `cba045a72cb2ed3d38b2042641c5d2f1ddddc3a9`, ordinary push and remote
  SHA verified. Source only, not a production deployment; fresh physical qualification
  and final CI are outstanding. No production mutation or isolated guest remains running.
- Latest physical run: ar / `isolated-physical-closure-60f292eb8ac82667` at
  `2b9426fc33feb7a0c91e7c54f682dfd026636114`, remote verified. Stops before CLOSE because
  the fixture supervisor imports RNS outside the installed authority runtime. No production
  changes; the accompanying correction uses the installed authority interpreter and accepted
  API source imports, with7 focused tests passing. Fresh physical qualification remains.
  The native CI status78 cause
  is not reproduced locally (one exact native test passes10.25s); bounded candidate source
  locations and exact-invocation refusal readback are added,21 checks pass, not a bug fix claim.
- Historical physical run: aq / `isolated-physical-closure-23a820bd15e0a904` at
  `ed6bd76300bfb805afd524406e993fea7a0fd6a5`, pushed/remote verified, stopped07:09UTC.
  Inactive apply, fresh live fences, admission permit, receivers, API/signer and paid publication
  pass; initial chat rejects sequence1 already applied by the old receiver. The fixture's
  source DB had never advanced that fabricated snapshot's sequence. The accompanying fix
  uses native source ChatAccess and an enrolled existing chat identity, not a rewritten
  target counter.6 focused checks pass with the accepted API archive. Keep aq UNKNOWN;
  no replay, final physical acceptance or production change. New executable CI is required;
  ed6 native run48732256173 fails clean-stop status78/LIVE_COMMAND_MISMATCH (under diagnosis).
- Historical physical run: ap / `isolated-physical-closure-cdceea0bb9d7ee6c` at
  `d2e94454c70996ce1989fb1f7c3f1ce2f2506b3f`, pushed and remote verified. Inactive readiness
  passes; live engine/fence validation refuses near the unchanged120-second lease expiry.
  No accepted production/isolated authority activation follows. A fresh resource-qualified
  run is required; the earlier3-guest test used only1.5CPU collectively. No production change.
- Latest completed physical candidate: `23e73db96c249b28ee00b95178ba5ad9ae13cd38`,
  remote verified. Source batching correction `b9d2abde203cd6603f1df0d9fc5ef03fe21d8fa9`
  is also pushed/remote verified, not deployed. ao passes inactive readiness, then refuses live fences before claim,
  permit or activation: the original120-second paid lease expires and unchanged native
  enforcement records `lease-expired`, allowed=false. Preserve its admission UNKNOWN.
  Host-bounded parallel proof reads pass200regressions; full fresh qualification is pending.
  No production deployment or alteration of lease/deny semantics accompanies this fix.
- Earlier physical candidate: `036fa2442f9f2a41fabd5713afe3b41d93d46712`, pushed and
  remote-verified. Its al operation reaches verified inactive apply after29.50seconds
  complete preflight and70.72seconds pending-input headroom. Readiness refuses before
  activation because a7,477,160-byte interpreter is checked against the2MiB document limit.
  The reproduced executable-pin correction is source-only;119tests pass/2native skips.
  Earlier ak's pre-CLOSE refusal and aj's inactive intent remain retained, never replayed.
  Fresh am at `55df1e60d3e501c7083dd7963b5e3a7c22804177` stops before activation;
  all guests are stopped. Retained outbound evidence identifies RU successor-observe
  refusal after successful RPC status. Its UNKNOWN_NO_REPLAY remains unchanged.
  Copied UID/load/runtime-input checks pass, not physical readiness or admission.
  `77d4d4075fc907632b7365bcbe0abc250423c20c` is pushed and remote-verified.
  That source-only change puts periodic startup provenance inside cycle intents,
  retaining pre-dispatch identity verification and all historical/unknown evidence.
  an at `dd8fe77af80f7beb33c32c10061cede149a20ca2` again reaches inactive apply, then
  reports HOST_SUCCESSOR_OLD_UNIT_PROFILE: the retirement step has installed its required
  pinned drop-in, absent from the pre-CLOSE successor profile. No activation accepted;
  all guests stopped. A source-only load-history implementation separately passes54
  checks, including20161 derived load samples and10081 coordinator NOOP records.
  This is accelerated component coverage, not native or production seven-day acceptance.
  The source receiver contract now binds that exact planned retirement drop-in before
  closure and refuses its removal after closure.95 regressions pass; fresh physical
  composition remains required. Nothing in this source change is installed in production.
- Installed renewal source on RU/NL1/NL2 remains
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
  Complete installed application-version inventory remains a production gate.
- Last public artifact verification10December13:09UTC: Android126/sequence9,
  Linux0.2.11/sequence9, Windows0.2.16/sequence12. Catalog expiry respectively
  14February2027 /25December2026 /31January2027. Not a new rollout observation.
- Prepared, NOT published: signed Android127 SHA256
  `9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`;
  Linux0.2.12/package0.2.12~ci.preview.1 (six files); Windows unsigned0.2.17.
  No re-signing, public catalog update, application removal or identity reset.
- Final executable CI is pending. b0bcfc85 native support fails on a reproduced Linux
  exit-observation race, fixed in72c6262d without weakening clean-exit attestation.
  Its native workflow48714245728 succeeds.6229fd54 native48715666893, phase048715666749
  and Android48715666812 also succeed; Linux was cancelled, not passed. These older SHAs
  do not accept the latest executable candidate.

## Actual roles and continuity

| Role | Actual responsibility | Remaining dependency |
| --- | --- | --- |
| RU | Sole current authority/writer/signer and old-client API | NL still uses its control state |
| OWNER | Existing SSH forwarding/login launcher | Laptop, login, SSH-agent and home network |
| NL1 | MESH gateway, AWG/TCP; isolated migration work only | Not admitted as production authority |
| NL2 | MESH gateway, AWG/TCP | RU/OWNER maintenance |

OWNER route `recovery-20261207-120248-7f4c1fd3` expires **14December12:02:48UTC**.
No automatic extension exists. By **13December12:00UTC**, without accepted production
admission, prepare a NEW bounded continuity operation. Never edit old expiry/grants.
The owner excludes investigation/recovery of RU client AWG/TCP stops; their cause remains
unverified. Bounded control supervision is still necessary. No development deployment,
manual renewal, working-service restart or production CLOSE was performed in this work.

## Latest genuine scheduled renewal

- Operation **scheduled-1796974201-fcc97410d3f25e71**, actual RU timer service
  **07:30:00–07:32:01UTC**, invocation `13764605303c47a78babe2e1660a9b5a`.
 07:36 readback: COMMITTED; all RU/NL1/NL2 CLEANED archive manifests independently verify,
  coherent unchanged coordinator and no owners before/after. This is not a NOOP.
- Matching CRL/floor **27554**, CRL SHA256
  `b7b4c71fc071397fe6eeb4f66fb75e7d944a4f207b60ae969982a25608031ffb`.
  Observed NL leaf/CRL expiry **11December11:30:44UTC**; directories11:31:15/53UTC.
  Approximate next credential due10:00:44UTC is not a guaranteed timer execution time.
- **Strict current verification is NOT accepted:** NL2 BOOTSTRAP_NOT_STABLY_ACTIVE;
  its running bootstrap has NRestarts=1, start07:31:53UTC. Do not clear the counter or
  restart/reissue merely to pass. Diagnostic material read verifies leaf/CRL signatures
  against the profile issuer, not full trust-anchor/directory acceptance.
- RU API/load remain running; actual `family-connect-restricted-directory-sync.timer`
  and credential-renewal timer are enabled/active, last directory sync07:36:15 succeeds.
  The similarly named `family-connect-directory-sync.timer` is not the installed timer.
- Existing credential observer PID1059628 remains bounded to08:05UTC and traffic observer
  PID1326795 to07:50UTC; both checked07:35:24. No duplicate or replacement is started.
  Evidence: `mesh-migration-20261210/pause-0737-observation.private.json`,
  `pause-073607-{RU,NL1,NL2}.private.json`, and existing observer logs. The pause does
  not stop production timers, the login launcher or OWNER forwarding.

### Previous fully accepted renewal (historical baseline)

- Operation **scheduled-1796964293-e9dc30252310e154**, timer04:44:52–04:46:13UTC.
- Strict04:48:21UTC: **COMMITTED / CLEANED on RU, NL1, NL2 / no operation owners**.
- Typed D-Bus trigger matches completed service invocation
  `f02ccad086d14f60a691e5515a922cb6`; this is real issuance, not timer NOOP.
- CRL/floor **27553**, matching SHA256
  `faaefe5f46865fb8367a39d12a9b8980110cc2a2d2082c3bdec9c0c76a5230a8`.
- Leaf/CRL expiry **11December08:45:33UTC**; due approximately**07:15:33UTC**.
  Directories expire08:46:01/04UTC; authority expires16January2027 22:36:48UTC.
- The first readback refused RENEWAL_WRITER_ACTIVE; the same observer retried read-only
  and independently verified settled state. No business operation was repeated.
- The04:20 observer is finished. One exclusive read-only observer is running
  **07:10–08:05UTC**,120-second cadence, PID1059628 checked07:10UTC;
  `mesh-migration-20261210/renewal-watch-0710.log`. That original headroom is historical.
  Stop/rebind it if authority changes before that window. This observer is not autonomy.

## Traffic and renewal interruption

- Current exact07:36:07UTC readback: both NL MESH/AWG/TCP/paid-watch/load running/success.
  NL2 bootstrap restarted once during the latest cycle; its cause/stability gate is open.
  Existing observer receipts **NL2 07:33:41UTC / NL1 07:34:59UTC** confirm Family auth,
 4HTTPS,3DNS, expected egress and unchanged identity, using authenticated HTTPS readiness
  native import. The07:30 NL2 and07:31 NL1 challenge_HTTP_FAILED samples remain retained.
  This is post-renewal recovery, not proof of continuous service during renewal.
- Exact06:45:26UTC service readback: MESH, AWG, TCP, paid-watch and server-load all
  active/running/success on both NL. Restart counters unchanged (NL2load11 historical;
  all others0). Free space35,003,310,080 /37,364,490,240bytes, inodes3,038,020 /3,061,648.
  This is service-state evidence, not a new successful client connection.
- The04:25 bounded observer terminates after24sequential samples:16PASS/8FAIL.
  One new bounded traffic observer PID1326795 is live from07:10 to07:50UTC, at most24
  sequential alternating NL samples under the shared identity lock, unchanged probe hash
  e6f1ec0daeadb07ac57e522baa53815d9035af8d55404d628d92bd6cd3c07653.
  Evidence: `mesh-migration-20261210/traffic-watch-0710.log` and private per-attempt results.
  This does not measure existing-connection continuity or bound simultaneous unavailability.
  All failed samples remain retained alongside subsequent PASS; do not infer acceptance
  merely from observer liveness or successful process exit.
- Post-renewal complete matrices: NL2 **04:47:31UTC**, NL1 **04:48:40UTC**;
  repeat NL2 **04:49:45UTC**, NL1 **04:50:51UTC**. Family authentication,4HTTPS,3DNS,
  expected egress pass using unchanged binaries/identity. Normal control still falls back
  to cached bootstrap; these passes do not qualify the normal NL1 API.
- The bounded sequence also has pre-renewal HTTPS/reset failures on both NL and one NL2
  descriptor-protocol rejection after bootstrap authentication. Cause is unproven; do not
  erase them after later PASS or attribute them to the new renewal.
- During renewal, NL1's fresh challenge fails at04:45:47UTC. PID1 events show NL1 stopped
  **04:45:30.159459–04:46:01.809993**, NL2 stopped**04:45:33.421031–04:46:04.022030**.
  Both processes are absent simultaneously for **28.388962seconds**. This is not an upper
  bound on user/API outage. Existing-connection continuity is NOT measured.
- The current offline controller deliberately quiesces all participants before the global
  credential barrier. Rolling/reload continuity is not qualified; revocation/fencing
  guarantees must not be weakened. Historical overlaps30.625s/34.253s remain in the report.
- Latest bounded pre-cycle service check04:37:22/23UTC: MESH/AWG/TCP/paid-watch/load running;
  restart counters unchanged. Renewed consumers pass strict04:48 readback and later traffic.
- Fresh panel, subscriptions/support, physical Android and complete old-client compatibility
  remain outstanding. Identity/key bytes are preserved; no physical-device PASS is claimed.

## HTTPS and critical dates

NL1 disk HTTPS certificate renewed10December12:02UTC, IP SAN185.10.158.212, expires
**17December03:03:41UTC**, fingerprint
`2bf86f5b893afb5cd0a4f2a842b71f0bb898011780d449f99f79ef3db77a0836`.
11December00:03 readback sees a successful NOOP, not another issuance. Next observed timer
window is**11December12:11:57UTC**. Normal API8443, served certificate and reload remain
unaccepted; numeric-IP TLS verification is never disabled.

## Blockers and one next step

**PAUSED. The bounded NL2 diagnosis is saved; strict material/consumer acceptance remains
open.** Safe startup cause/stage logging is source-tested but not installed; any production
qualification/deployment needs a separate task. No replay, restart-counter reset, weakened verifier or
automatic continuation to physical qualification/production CLOSE is authorized.

Preserve ai's captured UNKNOWN, al/aj's verified inactive target/runtime intents and the original
isolated1832 UNKNOWN. Do not replay activation/admission or rewrite historical receipts.
Still required: full physical composition, automatic normal-runtime reboot recovery, bounded
history for every recurring record stream, native long-running soak, final CI, normal NL1
API/client compatibility, fresh backup/restore, production transfer and natural scheduled
renewal without OWNER. After the first successor write, RU remains permanently fenced and
recovery proceeds forward from NL1. Accelerated tests are **not seven production days**.

**Autonomy is NOT achieved. The laptop cannot yet be switched off for a week.**
Nearest observed credential expiry: **11December11:30:44UTC**; if the strict gate remains
unresolved, review the existing observer result before this deadline, not at expiry.
This is conditional operational attention, not a newly invented continuity grant.
The confirmed OWNER contingency decision remains13December12:00UTC, route expiry14December12:02:48UTC.
LinuxData has about7.9GiB free at pause; no further large work is started. Stopped fixture disks are retained by
full-disk SHA-verified deduplication, not deletion of uncertain/private state. Seven scoped
superseded pre-input Docker exports release1,402,142,390bytes; complete templates, all
three full-disk CAS images, source hashes and the pinned base image remain. aj/ak duplicate
native inputs release205,422,748bytes only after template-content verification.

Details: [migration evidence](releases/2026-12-10-mesh-migration.md),
[operator procedure](operators/mesh-control-nl-migration.md),
[client handoff](releases/2026-12-04-mesh-client-handoff.md),
[historical composition](releases/2026-12-05-mesh-full-composition.md).
