# VPN reliability, diagnostics and measured performance — 22 December 2026

**PUBLIC129 / optional catalog10 — 23 December 00:02UTC.** Owner instruction to publish before
further phone tests has been fulfilled. Exact APK/source/audio, both invitation pages,
legacy discovery and signed sequence10 are publicly verified. APK`44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2`,50515459bytes;
source`2e802782c1d28f8eaf93d89799933a3eca491af1`, CI51193785055. Same Android signer, no phone installation.
Physical/field/performance acceptance remains DEFERRED_BY_OWNER, and known RU/NL2 limits
below remain open. [Public delivery and recovery](2026-12-23-android129-publication.md).

## Journal storage correction and paid-layer readback — 23:06UTC

Code inspection found a concrete diagnostic-loss path: `beginAttempt` created an in-memory
record, then returned an empty ID if writing the legacy ring or journal failed. All later
events using that empty ID were ignored. The created ID now survives a persistence failure;
legacy-ring IO failure is caught independently so the attempt journal still gets its own
write. Transport/access decisions and the report schema are unchanged. This preserves an
in-memory record while storage is unavailable; it cannot promise durability across process
death when the filesystem refuses writes.

The mandatory Friends runtime class adds a real Android filesystem regression: a regular
file occupies the no-backup directory path; AWG/TCP/Auto/MESH attempts must keep distinct
IDs, later stages/state and original CONFIG_SERVICE cause despite failed writes. Removing
that owned obstruction restores persistence; reloading the actual AtomicFile must retain
all four attempts and the original cause. Disposable emulator test data only, prior static
store restored, no production identity/profile/consent changes. The test is selected in
both API35 and API27 Friends gates; compilation alone is not runtime acceptance.

86 release/online diagnostic Python checks pass (journal-storage-python-1.log). Local
app/instrumentation compilation,523 unit checks (zero failures/skips) and lint pass in39s
(journal-storage-android-1.log). Earlier source91a8af34
CI51187722995 has passed the API35 lifecycle/Friends/consolidated/per-app step and entered
API27. Its Python job reports6092 passed/277 skipped/356 deselected plus258 and98 focused
checks; these figures retain the suite's explicit skips/selections. A fresh complete run
is required for the additional source change. No129 APK/signature/install/distribution.
The isolated91a8af34 source checkout is retained privately as previous candidate provenance.

Read-only paid-layer inventory22:56 verifies actual HTTPcc04e4d5, operator19efd0b4 and
reconcilerff4601aa. All contain exact main paid-module SHA
`fa15713bc9a7e8d1dedc19824508bdee61ff948239eb1b3e2c2fc563bd486e76`; future exact129 descriptor
can therefore be qualified as a one-member delta after signing. The root-owned operator
current symlink still resolves to19efd0b4; a separate historical paused symlink is dangling
and was preserved. No archive replacement or source-pin update. Collector remains on its
separate4e2df679 archive. An initial inventory reader refused the dangling path; distinct
bounded read classified it without modifying it.

The paid-reconcile timer remains active, but observed runs exit1. Two retained23:01 active
journal cycles show gateway-ru unavailable and both nl-amsterdam-1/nl-amsterdam-2 applied.
Do not call this an all-node outage or an all-node PASS. Earlier whole-journal reads timed
out; the read-only remote timeout has no intended mutation. A subsequent independent read
found zero remaining journal readers, unchanged HTTP PID/invocation/zero restarts and
5,333,229,568bytes free. IO-pressure avg60 was some34.44%/full27.54%, one bounded observation,
not an established root cause or resource-upgrade threshold. Restricting the read to the
current system journal returned the above cycles promptly. No forced reconciliation,
restart, paid-watch change, new lease or denial bypass. Private evidence: paid129-preparation-*,
paid129-active-journal-1 and ru-read-health-1 under the task root.

At23:01 the current visible phone Support ID was mapped read-only to one canonical device:
registration/invitation not revoked, version126 previously observed, no paid record/events.
Public identity/binding values and subscription prestate are kept privately for later
comparison. Last support observation is older; no retained used support challenge is
present. This is not fresh phone authorization or proof of local key/history preservation.
Initial reader refused its wrong argv-based registry-path assumption without querying;
the corrected reader validates the exact loaded archive's fixed ROOT before opening the
registry query-only. No DB export, write, registration or synthetic payment occurred.

Remaining: fresh complete129 CI/artifact/signing/exact paid compatibility, phone input and
authorization/data-preservation gates, real baseline/field tests, RU reconcile diagnosis and
the retained MESH intermittency gate. Source rollback is ordinary revert before distribution;
installed126 and server archives are unchanged by this checkpoint.

## Physical prestate and bounded watchdog timing — 22:54UTC

One authorized physical USB Android12/API31 connected22:42. Installed package
`com.familyconnect.app.friends` is0.1.18-beta126/code126. Pulled installed bytes are
50,478,496bytes/SHA256`4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134`,
matching the published126 artifact. Actual certificate SHA256 is
`67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a`.
The first local verifier launch lacked Java on PATH and did not verify anything; the
distinct trusted-JDK invocation passed. This was a tool-environment failure, not a bad APK.
Battery59%/33.4°C with external power; Wi-Fi/mobile-data settings both enabled, which does
not establish the active physical underlay or a valid battery-discharge baseline.

The preexisting permissionless read-only probe matches its accepted SHA
`ce146d0edea882d9cea5e96edea7c8abc201f3adfdcf699ee25abbb7ba5063bb`. It was neither replaced
nor removed. Fresh `captured_read_only` receipts precede each public UI capture: home35,
settings45, contact-list17 and subscription16 nodes. Normal exported navigation extras only;
screen resource checks pass. One Support ID is visible privately. This is bounded visible
prestate, not full history/database, pinned-key equality or completed activation/identity
preservation. Private identifiers/text remain outside Git and command output.

One harmless settings-navigation tap used its freshly observed public bounds and failed
with exit255/INJECT_EVENTS. Further injected actions stopped. Owner was asked to enable
MIUI's separate security-debugging permission or perform required actions manually; no
reply/permission is inferred. The temporary in-app USB support status read is denied because
its grant is disabled. No bypass, consent toggle, profile change, installation, clear-data,
key export or production APK replacement. Private evidence lives under ignored
`state-client-build/android-reliability-20261222/physical-preflight-1/`.

Read-only server checks22:41 retain current27652/expiry23December01:51:43UTC, actual four
consumer bindings/timers,43 local pins and independently accepted recovered NL processes.
Bounded old watchdog timing reads20:59:30–21:02:00: NL1 last completed progress21:01:04.346731
to watchdog timeout21:01:36.127345 is31.780614s wall/31.780613s monotonic; NL2
21:01:05.393215–21:01:36.049968 is30.656753s in both clocks. Prior reported progress gaps
were below4s. No real/monotonic jump is observed in those pairs. Bounded kernel query found
no matching clock/OOM/blocked/stall record; absence there does not rule out a host issue.
The simultaneous gap does not prove a scheduler, hypervisor or network cause. Current
watchers retain recovered invocations/zero restarts and12s watchdog; no policy/unit changes.
An initial reader had a local helper-name collision and failed without effects; corrected
separate evidence retained under `watchdog-timing-2/`, original failure under `-1/`.

Source/tool checkpointf929d065196ce36101b55e84a9d2b2f6151fe7dd pushed and remote-main SHA
verified. At this checkpoint91a8af34 readiness wire and phase0 Python job pass; complete
Android runtime and isolated failover still run.129 remains source-only: no accepted APK,
signature, installation or distribution. Exact signed129 paid-policy compatibility is also
required: current release descriptors end at126; preserve legacy/replay/deny behavior and
qualify actual serving archives before an exact-hash addition. Existing active access is
version-independent; do not insert an unsigned/placeholder hash or relax payment eligibility.
MESH intermittency, physical baseline, data preservation and all later specified gates
remain open. Phone needs no rollback because installed126 is unchanged; existing bounded
server recovery paths below remain applicable only after fresh ownership reconciliation.

## Baseline preparation and phone availability — 22:39UTC

Owner explicitly agreed to connect the physical Android over USB for installation/testing
after APK preparation. Last ADB read found0 devices; no phone command, installation, test,
data reset or real baseline has run. The affected Russian Android remains unavailable.
Android129 source91a8af349d48378e40296a9b3660c750e102339e is pushed and remote-main SHA
verified. Fresh Client builds51187722995 is running; no129 release artifact accepted yet.

[Offline matrix/report helper](../../scripts/vpn_baseline_report.py) prepares five rotated
rounds for Wi-Fi/cellular, no VPN and AWG/TCP/MESH on both NLs:70 trials/14 conditions.
Fixed technical fields cover all specified baseline metrics and interruptions/exposure.
It rejects duplicate/mixed-device/private-shaped/invalid/nonfinite/contradictory inputs,
preserves failed/aborted attempts in the denominator and report, and leaves missing values
missing. Median/p05/p95 use explicit nearest rank and per-metric counts; five samples are
observed extremes, not precise tail estimates. Numeric completeness is not release or
optimization acceptance. The helper has no network/device/server actions and cannot choose
a tuning change; matched before/after15%/5% decision remains a separate evidence gate.

17 tests pass (baseline-report-python-3.log). Actual generated blank baseline-template-1.csv
and baseline-not-run-1 report under ignored task evidence correctly say INCOMPLETE,0 attempts,
70 NOT_RUN. No performance number is invented. [Bilingual procedure](../vpn-baseline-2026-12-22.md)
defines fixed conditions, private raw evidence, retained failures and comparison limits.
The version task's all-docs gate passes916 documents/5921 links after the recorded historical
anchor correction. No new APK/checksum/signature/catalog/installed or invitation version.
Tool/source rollback is ordinary revert; measured/private evidence, once captured, is retained.

## Android129 source candidate and correlated NL2 observation — 22:34UTC

Gradle now selects **0.1.18-beta129/versionCode129**, the owner's chosen number. Package
`com.familyconnect.app.friends`, intended ARM64 Android8.1+ distribution; no129 APK has
yet been built/downloaded/verified/signed/installed/published. Size/SHA256 are unavailable,
not copied from126. Existing signer remains required. Public/installed/invitation Android
126/catalog9 and all desktop versions remain unchanged. RU/EN client guides distinguish
the source candidate; public URLs/catalogs/checksums are unchanged. Serving diagnostics
candidatecc04e4d5 already accepts both formats, independently verified above/below.

Previous c9f7f7d2 Client builds51182743084 **FAILED** at API35 Friends runtime. The summary
contains101 instrumentation cases and one failure: ConnectionAttemptsRuntimeTest line37
asserted the mode-choice callback immediately inside the UI-thread `performClick()` call.
Android AlertDialog queues that listener through its handler. The corrected test clicks
the same actual button, exits the UI callback, waits for main-loop idle, then requires the
callback. It still checks RU/EN messages, first CONFIG_SERVICE cause, HTTP503, send/choice
labels and no mode change before explicit choice. No assertion is removed or test skipped.
Earlier native compilation/provenance, control/cache/race, Java/unit/lint and transport
lifecycle steps passed; full runtime/legacy/API28/API31/release payload gates remain required.

Local129 checks:26 Android release contracts pass; debug app/instrumentation compilation
passes (version129-python-1.log, version129-android-1.log in ignored task evidence). These
are not runtime PASS. All-docs gate initially found one preexisting stale iOS historical
link; its destination is corrected to the existing development-signing section, with no
iOS implementation change. Fresh full CI must run from the committed candidate. Before
signing, download/check exact artifacts, native/ABI/source provenance and package/version;
preserve the accepted unsigned input. Device installation preserves identity/data. Public
publication requires its remaining gates and immutable new assets/catalog sequence; no
automatic publication follows this checkpoint. Source rollback is ordinary revert before
distribution; installed126 needs no rollback. Never relabel a126 artifact as129.

The initial22:18:36 NL2 failure has no descriptor/session tag in its old observer output;
no server session is assigned by timestamp alone. One distinct diagnostic session uses
the already qualified observeradf9708c and unchanged existing identity, fresh public
challenge/delivery200, native import0 and no administrative forwarding.22:28:50–22:30:54:
Family authentication, initial HTTPS4/4, DNS3/3, expected egress, continuation DNS6/6,
same persistent HTTPS6/6 and new HTTPS6/6 pass, exit0. New-connection latency6151–7922ms
in some rounds remains material; the result does not establish a performance target.

Bounded `journalctl --all` retains only this descriptor-derived tag:138 trace records,
one session profile and one terminal record. LEGACY64 unchanged, DNS9 responses/0 errors,
TCP-open/admission errors0. Terminal snapshot also contains5 protocol errors; their timing
and cause are unproven and retained, not erased by client PASS. Terminal IO_CLOSED at
22:31:15 occurs after client shutdown. No gateway
restart, counter-window change or repair was performed. The earlier failed2/4 session and
historical sustained failures remain; this different successful session establishes
intermittency, not unconditional restoration/stability acceptance. Private evidence:
`mesh-nl2-correlation-1/` under the task root; no profile/key/session tag enters Git.

Documentation checkpoint2dd59429c4b927d15f3d5c4556255bb322c80461 was pushed and its remote
main SHA verified. Mandatory remaining work: exact129 full native/runtime CI and artifacts,
physical underlay/affected-network matrix, baseline measurements, excluded-UID DATA route,
Н4 two-origin stall policy, durable С2 recovery and approved permanent custody under С1.

## Normal transports restored; diagnostics returned; NL2 MESH failed — 22:26UTC

Existing watcher/AWG/TCP coordinated recovery completed NL1 22:13:59–22:14:35 and NL2
22:15:07–22:15:43. Each passed18 two-second observations and independent22:17 readback.
Exact accepted source/native/unit bytes,12s watchdog, enforcement dependencies, denial
checks, identity and healthy68/16 peer rows are preserved. No timeout increase or new
recovery policy was installed; the repeated-watchdog root cause and С2 remain open.

| Post-recovery check | NL1 | NL2 |
| --- | --- | --- |
| Fresh signed configuration22:16:39–43 |200;1.486s |200;1.827s |
| AWG22:17:33–34 |fresh handshake, DNS2/2, HTTPS2/2, expected egress |same |
| TCP |HTTPS2/2, expected egress |same |
| MESH22:17:36–22:19:51 |authentication, HTTPS4/4, DNS3/3, egress PASS |authentication; HTTPS2/4; gate FAILED |

NL2's first two HTTPS streams received zero application bytes and reached remote half-close;
the other two completed. Its mux result is FAIL, DNSRequests/DNSResponses both0: subsequent
DNS/egress stages were not reached, not observed DNS timeouts. No causal filtering conclusion,
blind MESH restart or retry-until-PASS. Original traces and failure remain under private
`post-recovery/client-after/`; VR-0 and sustained MESH acceptance stay OPEN. The AWG harness
first refused its public worker file0600 before any network probe; a distinct run corrected
only that unchanged public worker to0644. Profiles remained0600, failed evidence retained,
own containers absent and host routes/rules unchanged.

A distinct HTTP return staged the identical candidate, then completed a successful graceful
drain/install22:21:05. Serving archive:
`/opt/apps/family_connect/private-attempt-diagnostics-20261222-cc04e4d5-return1/friends-http.pyz`,
SHA256 `cc04e4d54271bc30fa154fc27d325062a41e8540f914bf02b727866ae4a3de06`.
PID3047497/invocation429d902128b8485ab67fabe1714241e2/zero restarts. Independent22:24:47
readback verifies loaded argv/hash, exact owned drop-in, prior58c5fde9 unchanged and empty
diagnostic403. Capture path, bound wrappers/sockets, user/group and runtime bounds unchanged;
historical uncertain markers preserved. This is component acceptance, not full MESH/HA PASS.

Existing-lab-identity synthetic new129 report accepted200/replay403 at22:24:53; both signed
configuration APIs200 at22:24:54–58 (1.992s/1.660s), keys unchanged. Legacy canary sent only
31.5s later hit the existing rate limit; original response retained. Distinct legacy canary
after71.7s accepted200/replay403 at22:26:05. No phone/new registration was used. Ordinary
monitor22:25:55 imports RU/NL1/NL2 and technical metadata without errors or production writes;
its two source pins still reference separate unchanged4e2df679 collector archive.

Independent strict22:25 read verifies COMMITTED_CLEANED_CURRENT scheduled operation
`scheduled-1797976275-8ee6fd1426a0c67b`, expiry23December01:51:43UTC. Four actual consumer
bindings, timers, recovered NL invocations/native/code/peer rows and43 local pins pass.
OWNER remains PID2694518/zero restarts, deadline23December20:09:59UTC; predecessor unchanged.
The reader explicitly uses independently accepted recovery and scheduled MESH invocations,
not the obsolete pre-recovery PID pins. Private evidence: `diagnostics-return-1/`,
`diagnostics-return-live-*`, `transport-recovery-1/`, `*-return-final-*` in the task root.

HTTP rollback remains a checked successful drain followed by removal of only the exact
return1 drop-in and start/readback of preserved58c5fde9. The private `diagnostics_return.py`
rollback has exact preimage/one-use guards; reconcile any uncertainty before invoking it.
Do not replay earlier install/rollback intents, restore databases or erase pending history.

Corrected c9f7f7d2 readiness wire run51182743067 passes. Android run51182743084 passed control,
cache/race/contracts, native builds, Java/unit/lint, APK provenance and TCP fixture gates;
emulator runtime/full completion is still pending. Source0316a80c was pushed/remote verified.
Android129 remains reserved, not version-bumped/built/signed/installed/distributed. Public
Android126/catalog9, Linux0.2.11/catalog9 (owner0.2.12~l03.2.13), Windows0.2.16/catalog12 and
invitation links remain unchanged. No physical/Russian-network or performance acceptance.

## HTTP rollback and independent NL watchdog outage — 22:13UTC

Post-transition22:08:32–35 both configuration challenges200 but deliveries503. The all-six
traffic driver stopped before starting any VPN probes, preserving first failures. HTTP
rollback22:09:49 completed a successful graceful drain, removed only the exact owned drop-in
and restarted original58c5fde9. Independent22:10:22 argv/hash read confirms rollback, PID
3035949/invocation4b7b5629663b4fcaa9865a6ae9ff668c/zero restarts. Original archive and pending
history retained. Old126 synthetic diagnostic canary200/replay403 passes22:10:27. Both
configuration APIs remain503 after rollback; no new-validator deployment acceptance.

Fresh NL service state identifies AWG/TCP exit21:01:16–22UTC, **before** the22:07 HTTP
transition. Bounded20:59:30–21:02:30 journal windows show both paid-watch12s watchdog failures,
followed by dependent engine shutdown and repeated watcher startup failures. The underlying
simultaneous stall is unproven. HTTP source rollback cannot repair stopped VPN dependencies.
Do not attribute the outage to the validator or claim rollback restored configuration.
The earlier final-read comparison correctly refused NL_SERVICE_CHANGED; RU actual consumer
mounts/sockets and active timers pass. MESH bootstrap restarted during the observed normal
renewal21:52, so older process pins are historical, not a basis for a false preservation PASS.

Fresh transport preflight independently verifies accepted gateway69f32dbf, paid archive
f7571bd4, actual unit sources/conditions/BindsTo, immutable config/native hashes and healthy
peer databases68 NL1/16 NL2. RuntimeMax is infinite; watchdog remains12s, no timeout increase.
A distinct coordinated existing-unit recovery uses the retained qualified primitive with
additional exact unit-source hashes and new one-use intents. It refuses failure latches or
changed bytes/prestate; no replay, policy/dependency change, new code, credential rotation,
registration reset or database restore. Recovery and subsequent configuration/real traffic
acceptance are **in progress**, not PASS. Evidence transport-recovery-1 under the private task
root; original failed post-diagnostics and rollback-api directories remain unchanged.

The validator candidate remains staged for a later checked return after a working baseline.
Current serving archive is the old58c5fde9, new optional attempt schema is NOT_INSTALLED.
Android129 remains unbuilt/unsigned/uninstalled/unpublished; c9f7f7d2 source pushed/verified,
corrected Android CI still pending. No new public links/checksums/catalogs.

## HTTP validator installed; post-transition checks in progress — 22:08UTC

22:07:17UTC: HTTP-only graceful drain completed with success/exit0; installed a distinct
archive at `/opt/apps/family_connect/private-attempt-diagnostics-20261222-cc04e4d5/friends-http.pyz`,
SHA256 `cc04e4d54271bc30fa154fc27d325062a41e8540f914bf02b727866ae4a3de06`. A dedicated unit
drop-in changes only the archive argument. Capture path, bound wrappers/sockets, user/group
and runtime bound are unchanged. Original58c5fde9 archive remains byte-identical; historical
uncertain marker sample is unchanged. No deletion/replay, issuer/transport/enforcement
restart, database restore or full HA capture acceptance. Source856f4183 pushed/remote verified.

22:08:05 independent actual argv/archive readback confirms the candidate; empty report403.
22:08:06 public HTTPS challenge200/new129 report200/replay403 succeeds with the existing
lab identity, keys unchanged. This is a synthetic compatibility canary, not an installed
Android129 or phone diagnostic measurement. Legacy live report, ordinary monitor and all-six
post-renewal/post-transition traffic checks are still in progress at this checkpoint.

First admission refused historical pending markers before any remote install intent.
Second distinct admission refused MATERIAL_WRITER_ACTIVE before effects during a normal
scheduler cycle. Independent read confirms both material writers inactive/success and the
same old HTTP process; third admission used that fresh quiet state. All refusals/intents/
receipts remain in the private task root. No failed effect was replayed.

Recovery uses the preserved prior artifact plus removal of only the exact owned drop-in
after a checked successful HTTP drain, daemon reload/start and independent old-argv/hash
readback. `diagnostics_install.py rollback` in the private task directory has a one-use
intent and exact-content guards; do not invoke after uncertain effects without fresh
reconciliation. It does not restore databases or remove pending markers. The staged source
and both serving archives remain available. No public catalog/signing/version change.

Hosted802bf262 readiness wire51179458827 and Client builds51179458838 failed at the JVM
control-project compilation: its explicit source list omitted new DataTransferProbe, while
the full Android project and adapter runner had included it. Added the pure source and its
8 tests to that project; exact `test goldenClasspath` now passes225 tests, zero skips/failures.
Evidence data-control-project-1.log. Linux, Windows, Windows compatibility and paid release
compatibility jobs passed; full corrected Android/native/runtime CI remains OPEN.

## Genuine renewal and compatible diagnostics candidate — 21:59UTC

Independent strict observation21:56:20UTC confirms **COMMITTED_CLEANED_CURRENT** for new
operation `scheduled-1797976275-8ee6fd1426a0c67b`, CRL27652, leaf/CRL expiry
**23December01:51:43UTC**, headroom14123s. This is a genuine scheduled issuance through the
new OWNER route, not a NOOP or manual/forced renewal. Both-node post-renewal data checks
remain before closing the operational gate; earlier six short checks retain their scope.

Actual HTTP archive: `/opt/apps/family_connect/private-ha02-receiver-0d181404201b8d27/activation/friends-http.pyz`,
SHA256 `58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627`,46 members.
Its diagnostics module30d25321 contains accepted capture-gated, non-daemon retention
absent from main. A wholesale main replacement would remove that lifecycle behavior.
[Overlay builder](../../scripts/package_attempt_diagnostics_overlay.py) pins both actual
archive and old member, applies the validator-only patch and preserves every other member,
authentication/database/retention suffix, ZIP metadata/comment and executable prefix.

Qualified candidate SHA256
`cc04e4d54271bc30fa154fc27d325062a41e8540f914bf02b727866ae4a3de06`;
patch SHA256 `39df3ce97e7aa325574f4129f8796b8cfd3bef6d0297241cf351f5c8b7742ecb`.
65 source/overlay tests pass. [Exact runtime checker](../../tests/check_attempt_diagnostics_runtime.py)
runs60 authenticated diagnostics tests using candidate modules, validates the2636-byte
Java-produced report and exercises retained retention admission/non-daemon termination.
Real loopback HTTP accepts old126 and new129 reports, persists identical data, refuses replay
and absent proof403, returns503 under the real capture lock, then drains all request threads.
Initial harness attempts failed on operator-only imports deliberately absent from the ZIP;
only the existing two enrollment/proof fixture functions are now loaded, production imports
remain pinned to the candidate. Original failures retained. Private archive/manifest/readback
and logs stay in the task evidence directories; none are added to Git.

The actual readonly-monitor unit uses the separate collector-runtime tree. Both private
subscription and metadata sources currently pin `/opt/apps/family_connect/private-paid-transport-v2/friends-http.pyz`,
SHA2564e2df679, a separate unchanged collector module source. They do not pin the serving
58c5fde9 archive. Preserve them and verify ordinary collector results after installation;
blindly updating them would alter an unrelated accepted dependency. HTTP stop timeout is
infinite to drain admitted writers: any deployment must use bounded observation and stop
on uncertain drain, never kill writers or silently extend deadlines.

**NOT_DEPLOYED**: this checkpoint qualifies the one-member candidate only. Before install,
re-read actual PID/archive/capture/material state, preserve rollback bytes, perform only a
bounded HTTP service transition, verify live old/new diagnostics and independent control/
transport/monitor readbacks. No VPN/enforcement/issuer restart, DB restoration or policy
change is authorized by this source checkpoint. Android129 remains unbuilt/unpublished.
802bf262ca387431422ccb0021a9f09c50a094fb is pushed/remote verified; source rollback is an
ordinary revert. After installation, rollback must preserve accepted data and restore only
the exact prior HTTP archive after an independently checked drain.

Initial install admission at22:02UTC refused HTTP_PENDING_WORK **before** remote install
intent, drain or drop-in creation. Independent read confirms old archive/PID3018151 and
original invocation, no service effect. A subsequent unbounded marker inventory reader
timed out; retained. Bounded eight-entry read22:04:14 finds36-byte historical markers aged
roughly4.7–19.9days. These are retained uncertain operations, not evidence of live threads.
The HTTP lifecycle's normal graceful shutdown waits for admitted requests independently
of full HA capture acceptance. Exact candidate runtime60 tests plus HTTP check now prove
that shutdown joins threads while preserving old markers, and Gate.drain still refuses
UNSETTLED_OPERATION. No marker deletion, request replay, capture acceptance or guard change.
A distinct checked transition may use that normal graceful drain, requiring successful
process exit and unchanged historical marker sample; the initial refusal remains recorded.

## Bounded DATA measurement checkpoint — 21:51UTC

One64KiB HTTPS measurement starts after connected readiness, without delaying VPN_READY.
It uses the exact assigned-source VPN Network, disables redirects/cache/compression and
has a15s total deadline plus cancellation socket closure. One process-wide worker with no
queue bounds stuck work; late results cannot enter another service/session/attempt. Missing
VPN Network or own UID excluded by per-app policy records ROUTE_UNAVAILABLE, never a
physical/default-route request. This boundary is explicit: native excluded-UID HTTP support
and full physical/network/runtime acceptance are still open.

Fixed DATA outcome and byte count join the bounded journal, online schema and RU/EN view.
An incomplete measurement or missing test resource does not mark the VPN failed, replace
its first cause or change modes. Two independent origins plus fresh DNS,10-minute repeat
policy and Auto/manual stall handling remain Н4 work. Cold control-only requests no longer
create a spurious VPN attempt. Existing control operation/transport behavior is unchanged.

Checks53 actual adapter/readiness/journal/data,523 Android JVM and143 Python pass
(2 Windows deselected); debug app/instrumentation compile/lint pass. Regressions cover16KiB
then timeout, trickle deadline, blocked-read cancellation/expiry, route loss, redirect/404/
503/wrong size/encoding and a larger stream bounded at65536bytes. Cross-language report
now includes DATA. Evidence data-java-1, data-android-1, data-python-1 in the ignored task
root. Initial candidate Cloudflare resource returns403 on the local network and is retained
as an unavailable resource; selected https://httpbin.org/bytes/65536 returns200/exact65536
bytes632ms. Independent httpbingo probe also returns200/exact65536bytes1276ms. These are
local resource checks, not tunnel or physical-phone performance acceptance.

b3d610b9d5616eec221bf7fabdf968ba3408c8ae pushed and remote verified. Hosted readiness wire
51177159319 and paid compatibility51177159606 pass; Client builds51177159385 Linux/Windows
jobs pass and Android native compilation is in progress. No full Android acceptance yet.
Read-only21:48:12 strict current still operation scheduled-1797966371-c865a3874b0ff7e6,
headroom4709s/expiry23:06:41UTC; next genuine issuance has not been observed. No operational
effects, APK129/version change, signing, install or public delivery in this source slice.
Optional server DATA schema remains NOT_DEPLOYED; compatible server installation/readback
precedes129 delivery. Source rollback is ordinary revert before distribution.

## Termination attribution checkpoint — 21:40UTC

Terminal events now optionally identify USER, SYSTEM, SERVICE, ACCESS or UNKNOWN. User
notification/UI stop, observed Android revocation/destruction and access refusal preserve
the owning attempt; the cause remains a separate fixed code and its original first failure
is retained. Unknown cancellation is not guessed to be a user action. The strict server
validator accepts this optional field only on TERMINATED; old reports/journals remain
compatible. RU/EN last-attempt rendering includes the stop origin.

44 actual adapter/Java,514 Android JVM and128 Python checks pass (2 Windows deselected),
including strict actor values/placement and first-cause retention. Debug app/instrumentation
compile/lint pass. Evidence: actors-java-1, actors-android-1, actors-python-1 under the ignored
task directory.18aad534f1734e7fb18bf1e42eda79b682d3a905 pushed/remote verified; hosted
readiness wire51175789110 passed, Client builds51175789191 reached native compilation.
No APK129, version bump, install, signing, public distribution or server schema deployment.
Source rollback before distribution remains an ordinary revert; installed state is untouched.

Read-only strict observations21:36:29 and21:37:30UTC remain COMMITTED_CLEANED_CURRENT on
scheduled-1797966371-c865a3874b0ff7e6; latter headroom5351s, current expiry23:06:41UTC.
These are continuity checks, not a new renewal. No forced issuance, clock/lifetime change,
service restart or replay. Next genuine scheduler operation remains to observe.

## Linux/Windows configuration defect review

The same online dependency exists in reviewed source. Linux FriendsOwner.configuration
always calls FriendsConfigurationStore.accept with an authenticated fetch; its normal Auto
owner explicitly persists only catalog floors, not reusable device configuration. Existing
cached-catalog regression refuses NETWORK failure. Windows FriendsOwner likewise always
invokes the supplied fetch inside FriendsConfigurationVault.Accept before returning a grant;
existing vault tests explicitly reject network failure with both legacy and explicit-node
cache while preserving the encrypted bytes/floor. This is source/test evidence, not a fresh
installed desktop outage. No desktop implementation, artifact, version or rollout is changed;
the specification requests this separate check, while its repair scope is Android.

## Selected MESH stages and timing checkpoint — 21:35UTC

MESH returns the immutable diagnostic trace alongside the exact selected readiness result.
This prevents a later prewarm/renewal from being attributed to an earlier connection.
Only fixed source/result/HTTP/stage values and numeric timings enter the common journal;
raw trace fields are not copied. Native validation/floor checks and atomic save/readback
are observed at their existing boundaries. The optional observer cannot change import
success/failure. Tests preserve stale-input rejection, storage failure classification and
accepted material even when the observer itself fails. Cached fallback retains the original
fetch failure and records CONFIG_CACHED. Engine start, Family handshake/TUN attachment and
DNS outcome transitions are now attached to the same MESH attempt.

Normal readiness records the first observed current handshake and bounded DNS stage duration
without flooding the journal on every retry. A TCP handle cannot become handshake evidence
until fresh tunnel DNS succeeds. Cancellation/deadline are checked again after callbacks.
Configuration requests reset their own HTTP observation before opening the request, so a
successful challenge cannot turn a subsequent transport failure into HTTP200. Signature
verification and successful profile-save durations are measured independently.

Checks43 actual adapter/worker/readiness/journal,513 Android JVM and120 Python contracts
pass (2 Windows cases deselected); debug app/instrumentation Java compile/lint pass.
Initial Python provenance assertion still checked the prior underlay-only engine hash;
its historical pin is retained and the reviewed diagnostic overlay now applies to that
check. The existing access-before-native-start source guard was updated for the intervening
diagnostic stage call, preserving its safety assertion. Native TCP86ac48e2dfe6cf407e65c8a381525ea63bf4113a
is pushed/remote verified. Local evidence: stages-java-1/2, stages-android-1 and
stages-python-1/2 in the ignored task directory. No local emulator or native rebuild.

Still open: bounded64KiB DATA measurement and stop-actor detail, compatible diagnostic server
rollout/readback before129, full native/platform CI, actual same-phone performance baseline
and Russian/dual-underlay field checks. Genuine scheduled issuance through the new OWNER is
pending. No version bump, APK, installation, signing, public artifact or server change.
Source rollback before delivery is an ordinary revert; preserve installed identities/cache.

## Native TCP failure source checkpoint — 21:26UTC

The existing protected native TCP socket records only a fixed first cause: timeout, reset,
refused connection or actual TLS handshake failure. No native error strings/addresses are
exported. JNI lookup requires the exact current handle; cancellation/closed-session failures
cannot reach a new session. Read/write wrappers observe returned errors without altering
transport behavior. The pinned Xray patch notifies the owning socket at existing raw TLS,
Reality and configured XHTTP/uTLS failure returns; certificate validation, protocol behavior,
returned errors and retry rules are unchanged. No global log parser or new dependency.
Manual and Auto map native codes to the journal/RU/EN messages; CONNECTION_REFUSED is a new
strict server enum, distinct from access revocation. Server schema is still NOT_DEPLOYED.

Mandatory native builder runs the same host adapter race suite before platform compilation.
The patch is included with the existing MPL notice, hash-pinned in the native manifest and
verified in APK/physical provenance. Local8 Go race tests pass: wrapped classification,
first-cause retention/concurrency, cancelled-old-session isolation, exact handle, real refused
TCP, real read timeout/reset and actual pinned-Xray rejection of an untrusted TLS certificate,
plus existing profile/unsafe-option cases (8 test functions total). Initial fixture compile
used ParseDestination as a single-return function; corrected to check its returned error.
40 adapter/Java,510 Android JVM and89 Python checks pass;2 Windows cases deselected.
Debug app/instrumentation Java compilation and lint pass. Evidence remains ignored in the
same task directory (tcp-host-1/2 logs, tcp-java-1, tcp-python-1, tcp-android-1).

These host tests do not qualify Android VpnService/JNI or physical network operation. No
local native replacement or APK produced, no server install, version bump, signing or public
change. Full Android ABI/native runtime CI remains required. Journal commit2505762dd87791e282146d9e67032ccebef24700
is pushed and remote verified; CI51172747431 passed control/cache, remaining gates pending.
Rollback before delivery is an ordinary source revert; installed clients/servers unchanged.
Next: separate stage timing, MESH attempt completeness and compatible server rollout/readback.

## Attempt journal and presentation source checkpoint — 21:19UTC

All ConnectionService attempts receive a random ID before configuration. The durable atomic
journal retains20 attempts for7 days, at most32 events each and256KiB; stale session callbacks
cannot append to a replacement attempt. Strict enums/numeric fields include selected logical
node, physical network class, mode, stage/source/result/HTTP/duration, first failure and only
whitelisted native AWG handshake/byte counters. Keys, profiles, destinations and arbitrary
native error text are excluded. Manual attempts reset the old MESH diagnostic presentation.
First failure survives cleanup/Auto fallback; late access denial remains the displayed cause.
RU/EN last-attempt dialog and existing explicit-consent sharing include history. The alternate
mode action opens a choice and changes the mode only after the user's selection. No DPI claim.

Online projection adds at most8 events within the existing4096-byte bound only for version129
or later. Current126 source checkpoints keep the old report contract. Server source5f15baaf
is pushed and remote verified, but compatible production acceptance is still required before
app129 delivery. No server deployment, version bump, APK, installation, public asset/catalog
or signing operation occurred. Rollback before distribution is an ordinary source revert;
never reset client identity/cache to resolve a failure. Existing installed/public versions
and finite OWNER deadlines remain as recorded below.

Validation:39 actual configuration/worker/readiness/journal JVM tests;509 Android unit tests,
zero failures/skips;76 Python release/orchestrator/diagnostic contracts,2 Windows deselected.
Debug app and instrumentation Java compilation and lint pass (93 warnings, no errors).
An initial test compile used Files.writeString unavailable in Android's API surface; changed
to the supported Files.write call. Initial Python selection named a nonexistent test file;
no tests ran, then the correct selection passed. Original logs retained locally. A synthetic
Java129 report (8 events,2687 bytes) passes the actual Python server validator, now also a
mandatory CI cross-language check. Local evidence remains ignored under
state-client-build/android-reliability-20261222/. RU/EN actual dialog instrumentation was
added to Friends API27/API35 CI; compilation is not runtime acceptance. No local emulator.

Remaining Д/Н gates: exact session-bound native TCP timeout/reset/refused/TLS reasons;
MESH stage timing/detail; full native/platform CI and physical Russian-network/dual-underlay
qualification. DNS/handshake are measured together during the current normal readiness
window; finer per-stage timing is still pending. Н4 bounded data probes and actual speed
baseline remain later work. No full VR-1 or release acceptance is claimed. Genuine scheduled
renewal through the new OWNER remains to observe at/after21:36:41UTC without forcing issuance.

## Server diagnostic contract checkpoint — 21:02UTC

Optional `attempt` added to existing schema1 support reports. Exact fields and enums permit
only attempt ID, selected logical gateway/mode/network class, state/first cause and at most
8 stage records with bounded numeric duration/time/HTTP/handshake/byte counters. No arbitrary
text, keys/profiles, websites, user IPs or packet content. Existing4096-byte report cap,
consent, authenticated proof binding, replay/rate limit and7-day server retention unchanged.
Old reports remain accepted. Tests33 pass in a fresh environment installed from control and
identity lockfiles. Initial system Python lacked RNS; support operational venv lacked pytest;
neither was modified. Separate ignored test venv was created and all pinned dependencies
installed. This is source validation only; server rollout and compatible live readback are
required before app129 emits the field. No deployment, new version or public artifact.
Readiness source8b8f9a79 pushed/remote verified; Android journal/UI remain in progress.
Rollback before app emission: ordinary source revert. Once clients emit the field, retain
backward-compatible server acceptance rather than rolling back to unknown-field rejection.

## Verified-readiness source checkpoint — 20:59UTC

Manual normal engines no longer report VPN_READY immediately after engine start. A fresh
randomized DNS response through the actual VPN is required; AWG also checks the current
native handle's handshake timestamp against this engine start. The same predicate applies
to Auto, with its12s candidate budget; manual deadline is15s including engine startup.
Cancellation and late responses cannot pass. TCP's fresh tunnel DNS response establishes
server acceptance; local engine/handle creation alone cannot pass. Manual mode stays selected.
The specific no-reply message/action and diagnostic lifecycle are still pending, so full Н3
acceptance is not claimed. Existing long-session failures remain open.

Tests33 adapter/refresh/readiness and58 Python contracts pass. One local Xray executable
fixture is skipped (mandatory in Client builds); one Windows-only test deselected. Debug
Java compilation succeeds. Earlier local
compile failure identified a stale ignored generated GoBackend without ownedHandle, already
required by prior app-VPN code. Only the exact existing accessor in pilot/android-awg/build.py
was applied to that local generated Java, with before/after hashes and backup in ignored
local evidence; native binaries/manifests unchanged and not accepted for a release. This is
Java compilation, not a platform/native build, emulator run or phone acceptance. No local
emulator started. Checkpoint d0473e20a761cac0a5a58932213fe489a5629fcd pushed/remote verified.
Version129 remains reserved, no bump/APK/install/publication. Source rollback is an ordinary
revert before distribution; server/installed clients unchanged.

## Background configuration source checkpoint — 20:55UTC

Н1/У2 source implementation continues, not release acceptance. A bounded single-worker queue
owns each refresh. Foreground waiting uses a monotonic3s budget; a verified cache checked
less than24h ago returns immediately. Its age does not otherwise expire it. Fresh validated
results are stored for the next connection; the selected session map is immutable. Late
401/403 persists refusal and notifies only the still-owned session. Manual mode cancels its
active service; Auto interrupts AUTH and uses its normal guarded cleanup/polling path.
Disconnect cancels owned HTTP/future and prevents a late callback affecting a replacement.

Before the exchange, an encrypted unique pending intent is committed. A failed refusal write
therefore leaves a durable indeterminate marker; process restart cannot reuse that cache.
A failed intent write prevents any request. Network errors preserve an older unresolved
intent; only a fresh verified response clears it. Device identity and current shared floor
are re-read before saving. Network I/O runs outside ControlJournal.OWNER; private identity
copies are closed by the owning worker. Existing encrypted cache is migrated in place.
Manual Friends configuration now runs inside ConnectionService after terminal begin,
removing the pre-service generic-error blind spot. Detailed diagnostic schema/stages and
manual verified-connected behavior remain the next work; no claim that Д1/Н3 is complete.

Checks:28 actual adapter/pure worker tests and44 Python contracts pass. Tests include
bounded real waiting, immediate fresh cache, unchanged active profile after background
success, late denial, cancellation/old-owner isolation, intent write failure, indeterminate
restart, denial write failure plus process-memory loss, same identity and cross-node floors.
The first async test iteration exposed a test cancellation race (task had not started);
explicit entered synchronization now tests an actually late result. Compile-only fixture
missing throws declaration was corrected; original logs retained. Initial full local Gradle
compile cannot resolve offline AGP8.9.2; online resolution succeeds, then the native provenance
source-cleanliness gate correctly rejects uncommitted changes. This is not compile PASS.
First source checkpoint `c548e69654ab3f7c15f6c1ba5628c92ce177f6f3` is pushed/remote verified.
CI run51165819237 has passed control/cache/race/contracts; full native/runtime result pending.
No version bump, APK, release/catalog, installed app or server policy change. Source rollback
is an ordinary revert; never reset device identity or publish checkpoint binaries as129.

## Android source checkpoint — 20:46UTC

User explicitly continued the same specification. Source checkpoint only; VR-1 is not
accepted and Android129 is reserved, not built or distributed. Public/installed Android126,
Linux0.2.11/owner0.2.12~l03.2.13 and Windows0.2.16 remain unchanged.

Actual `FriendsAccessAndroid` now accepts verified explicit-node cache on network/5xx failure,
with3s request I/O budget, unchanged signature/device/node/shared-floor checks and no age
expiry. HTTP400 is a service failure;401/403 remain terminal. Encrypted denial tombstones
preserve signed entries/floors and prevent later outage fallback until fresh verified success.
Failed tombstone persistence retains process-local refusal; restart durability under that
storage-failure case is still a release gate. No identity regeneration or cache reset occurs.
Auto records configuration failure and skipped AWG/TCP before trying MESH, keeps auth/cancel/
invalid configuration terminal, and gives normal candidates12s. Cleanup/guard ownership and
MESH budget are unchanged. Existing metadata/UI provenance test now reverses a pinned safe
source patch before checking the unchanged beta126/beta125 baseline; it is not deleted.

Tests use actual adapter, identity, signature, catalog/profile validation and synthetic
Android storage/HTTPS/clock. Initial10-test run reproduced5 failures; subsequent16/16 pass.
Initial related104-test run reproduced2 Auto defects; final104/104 plus both actual Java
network/underlay fixtures pass. Python release/orchestrator contracts44 pass (Windows-only
case deselected). Initial Python provenance failure identified the intentionally changed
source hash; the pinned reversible overlay preserves previous acceptance hashes.
CI now runs the adapter fixture and saves its logs/receipt, with fixture-only path routing.
Local evidence: `state-client-build/android-reliability-20261222/` (ignored); baseline
compile-only refusal for omitted disabled ProvisioningTestGate was fixed before behavioral
reproduction. No local emulator or native/platform acceptance is implied by these JVM tests.

Still required: a hard wall-clock deadline with background refresh and generation-bound late
401/403 cancellation; fresh-under24h immediate path; denial persistence failure/restart gate;
Н3 actual readiness; Д1–Д4 diagnostics and server schema acceptance before app delivery;
full Android CI/native runtime and owner-device/Russian network matrix. Source rollback is
an ordinary revert before distribution; no server or installed-client rollback is needed.
No APK, release tag, update catalog, public link/checksum or server policy changed here.

Strict read20:37:33 verifies the same COMMITTED/CLEANED generation through the new OWNER;
new scheduled issuance has not yet occurred. Observe normally at/after21:36:41UTC threshold.

## Current result — 20:30UTC

**Finite continuity and all six short traffic checks PASS; full specification OPEN.**
New OWNER expires **23December20:09:59UTC**, transport/grants20:10UTC; HTTP stops dispatch
at20:09:30UTC. Operation `recovery-20261222-202003-6d0d28a6`, plan SHA256
`f265585a7d8b3466482fe0d7c7cb23f5ffebd704cbaeb7d4898120fcdb98a05c`.
This remains a finite laptop/agent-dependent path, not permanent management or R2.
The initial checkpoint below is historical; this section records subsequent authorized effects.

Fresh strict admission20:23:28–31 verified COMMITTED/CLEANED current material, quiet writers,
absence of operation owners, exact prestate,43 local pins and live unchanged predecessor.
Seven effect/read/cleanup programs match the retained procedure after only port substitution;
consumer/verifier bytes are identical. Wrong predecessor/hash/ports/schema and expired/
oversized windows all refuse. Actual pre-cutover API/TCP/MESH checks were retained.

20:23:40–52: installed distinct route/grants and new OWNER, independently verified it.
20:24:06–58: staged and qualified all four real consumers across both NLs.
20:25:51–20:26:43: held only own timers, drained/rebound consumers, independently observed
CONSUMERS_REBOUND.20:27:12: unchanged strict verification passed and own timers restored.
20:28:22–30: independent actual HTTP/load mount/socket/wrapper and all four declared
bindings verify; timers active, public server-load200, current OWNER PID2694518/zero restarts.
Old OWNER PID2175096/invocation/expiry/cleanup unchanged. NL AWG/TCP/paid-watch invocations,
enforcement dependencies, gateway/source bytes,68/16 peer rows and43 local pins preserved.

| Post-cutover check | NL1 | NL2 |
| --- | --- | --- |
| Fresh configuration, signed catalog/profile/device binding |200,1.678s |200,1.454s |
| AWG, isolated Docker client with existing identity |fresh handshake, DNS2/2, HTTPS2/2, expected egress |same |
| TCP, pinned Xray/loopback SOCKS with remote hostname resolution |HTTPS2/2, expected egress |same |
| MESH, existing public bootstrap/native importer |Family auth, DNS3/3, HTTPS4/4, expected egress;57s |same;66s |

AWG checks use separate network namespaces, exact native hashes and only the existing test
identity. Host routes/rules and both identity keys are unchanged; own containers absent.
TCP processes/listeners and both MESH probe processes exited. No physical phone, Russian
network, sustained-session, throughput, battery or leak-matrix acceptance is claimed.

Current credential operation remains `scheduled-1797966371-c865a3874b0ff7e6`;
CRL27651/leaf expiry22December23:06:41UTC. A successful strict proof or scheduled NOOP is
not a new issuance. Observe the next genuine scheduled renewal via the new route; the
normal90-minute threshold would first be reached21:36:41UTC, with actual timer eligibility
and prestate checked then. Do not force earlier issuance, alter clocks/TTLs or bypass gates.
Earlier long-session MESH failures, unavailable Russian Android and dual-underlay delivery
remain separate open work.

Owner decisions in this session: **Android versionCode129**; **allow verified cached
AWG/TCP configuration without an age limit until denial/revocation**, preserving signature,
identity/selected-node/version floors and401/403 refusal. No129 build/version bump yet.

### Retained failures and recovery boundaries

Initial plan collection refused OWNER_ROUTE_SCOPE before creating a plan: the retained
function's default argument still referred to its original owner. Explicit current-owner
input succeeded without changing that guard. First local applicability script failed on
its old bundle pathname; the corrected separate reader passed. Neither caused remote effects.
The pre-cutover MESH wrapper initially rejected NL2 egress because its binary emits
`mesh2_probe_egress/expected_ams2_egress`, while the wrapper assumed NL1's field names.
Independent parsing of the original authenticated events verifies TLS and expected egress;
original failure is retained, no traffic retry. Post-cutover observer uses explicit per-node
event/field mappings and both checks pass. No production effect was replayed.

Private plans, original scripts/provenance, failure receipts, API bodies and raw evidence:
`/mnt/data/family-connect-work/vpn-reliability-20261222T2025Z/` (directory name is an identifier,
not an effect timestamp). Single-use intents and receipts are retained. The bounded
successor was installed using the already qualified finite primitives, not new product code.
Before a future operation re-read actual state; the old route is valid only until its
original deadline and is not an automatic rollback target. After any uncertain cutover,
independently reconcile ownership/current state before scoped forward recovery. Never
restore old DB/materials or delete uncertain intents. No signing/private keys entered Git.

## Selected work and initial checkpoint

**VPN-RELIABILITY-20261222 / VR-0: STARTED, not accepted or released.**
Owner supplied [this specification](../vpn-reliability-spec-2026-12-22.ru.md) and asked
to begin. The copied document preserves its original bytes. Its reference baseline is
`7190c84d`; actual initial main is `3f2e541d`. Existing untracked
`deploy/friends/ssh-admission/` and `scripts/qualify_ssh_admission.py` are separate work
and remain untouched. No subagents are used.

First dependency is continuity before the existing OWNER deadline23December12:59:59UTC
(transport13:00UTC; an HTTP consumer may stop30seconds earlier). The supplied local-time
deadline must not obscure this exact recorded UTC bound. Fresh local systemd observation
confirms current OWNER active/running, PID2175096, zero restarts. This is process evidence,
not fresh remote admission, certificate renewal or traffic acceptance.

The retained22December expired-material recovery wrapper cannot be replayed against a
working predecessor. Check applicability of the retained live-successor procedure, create
a distinct finite plan with fresh prestate and keep the original deadline/cleanup intact.
No deadline, certificate, access policy, private key or customer identity is changed at
this initial checkpoint. No production effect has yet occurred.

## Completion gates and outstanding decisions

1. VR-0: independently verify the new finite deadline, configuration from both gateways,
   authenticated MESH renewal and actual AWG/TCP/MESH DNS/HTTPS/egress. Keep failures;
   active units or a configuration200 are insufficient.
2. VR-1: implement the specified cache, Auto, connection truth and diagnostic contracts
   with regressions that demonstrate the original failures; include required Android CI.
   Baseline throughput and time-to-DNS require the specified real phone/network matrix.
3. VR-2: field qualification in the affected Russian network and dual-underlay delivery;
   VR-3: approved permanent custody and bounded server recovery/monitoring/fallback;
   VR-4: one measured performance change at a time; VR-5: new ingress only after evidence.

Owner decisions still needed at their dependent gates: permanent service-key location,
affected-network test device/operator/person and second hosting budget. Cache policy and
Android129 were selected above. The current finite procedure's maximum24-hour
window is preserved; no permanent-management acceptance is inferred from renewal.

## Versions, validation and recovery

Recorded distribution remains Android0.1.18-beta126/catalog9, Linux0.2.11/catalog9,
Windows0.2.16/catalog12; owner Linux0.2.12~l03.2.13. These are existing recorded versions,
not a fresh download/device verification. No build, installation, public distribution,
invitation link, catalog, release signature or release tag changes at this checkpoint.

Initial validation: source/specification comparison, current task/dependency review,
local OWNER process read; documentation/link/whitespace and staged publication checks.
Application/native/platform and live data acceptance have not yet run for this task.
This documentation checkpoint rolls back by ordinary Git revert, with no production
rollback. Operational continuation must retain prestate, single-use intents and receipts;
uncertain effects require independent reconciliation, never replay or blind rollback.
Private state, source capsules, test profiles and raw evidence stay outside Git.
