# 21 December — emergency MESH service verification

## Follow-up22 December — owner workaround and source fix

The owner reports everything working after the proposed Wi-Fi-only workaround. No new
authenticated session readback is claimed. The first-network HTTPS defect reproduces in
isolation and a source-only underlay fix is tested; installed/public beta126 is unchanged.
See [22 December follow-up](2026-12-22-android-underlay-selection.md) for precise checks,
legacy fixture limitations and pending physical dual-network qualification. This does not
erase the earlier sustained-latency failures or claim a production gateway repair.

## Owner-supplied saved incident — 23:59UTC

The owner voluntarily provides a local diagnostic JSON. Its selected file is copied into
private evidence with digest/provenance; neither the private path, identifiers nor raw
diagnostics are published. Both ring and incident are beta126 with null Support ID fields.
There is no session tag or exact match to the retained current-device challenge/fetch IDs.
The user's file attribution is retained; no authenticated device/session binding is invented.

The preserved failed attempt starts21December23:10:13.484UTC and completes at23:10:29.002:

- Cached provisioning validates READY, including certificate/CRL/directory. Selected source
  is CACHE despite an unsuccessful refresh. Later ring FETCH_FAILED does not mean the cached
  material was rejected or expired during this attempt.
- Startup fails at SEED_CONNECT with DEADLINE after15518ms. At observation the outer context
  is LIVE and local stop is NONE; CLEANUP follows the failure. No Family authentication or
  dedicated-session descriptor is reached in this reported attempt.
- Native protect counters are3 accepted/0 denied. They do not prove successful DNS, correct
  physical-network selection, Telemost connection or receipt at the gateway.
- Readiness HTTPS_UNDERLAY explicitly selects CELLULAR, reaches CONNECT_TLS_WRITE, then
  reports SOCKET/http_status0. The fallback RNS route is unavailable. The coarse temporary
  challenge-failure code is not an observed HTTP503 or proof of a server-side denial.
- The overall app snapshot observes WIFI. That observation and per-request CELLULAR are
  different scopes, not a basis to rewrite either as a phone source address.

Canonical Go directory serialization of the retained NL1 directory matches the exported
startup fingerprint; a fresh actual-process read confirms the same current NL1 directory,
PID3139992 and accepted70e6c0fc... binary, expiry22December02:08:40.307178204UTC. The NL2
directory does not match. This binds the shared bootstrap configuration, not the user or a
particular gateway authentication event. No extra MESH client test is run.

Review is pinned to published beta126 sourceba3e93703d407c945350c1187e3738d25a3c9eab from its
publication receipt. All11 relevant reviewed Java/Go/C files match that source. Direct
readiness and Support ID refresh use `ChatNetworkAndroid.openHttps`, which takes the first
INTERNET+NOT_VPN network, without active/Wi-Fi preference or VALIDATED requirement. Referral
and online diagnostic requests normally use the default network, explaining why their
success does not establish health of the forced-underlay route. The MESH resolver is also
selected from the first eligible network, while native sockets use VpnService.protect rather
than binding to that Network. The export does not expose the resolver address; a wrong-network
resolver causing SEED_CONNECT timeout remains a concrete hypothesis, not a proven diagnosis.

No registration repair, service restart, production configuration or Android code change
is justified by these observations. The minimal proposed discriminating probe is to retain
the same Wi-Fi, temporarily disable mobile data, and refresh Support ID exactly once before
any new MESH attempt. No ID copying is required; the actual current-device row can be read
server-side. Baseline23:59 has last_seen/observation_source unset. User action/result remain
pending; mobile-data disable is not claimed to have happened or to guarantee Wi-Fi-only
network enumeration. No repeat-until-PASS, APK, ADB, gateway restart or new VPN test.

Evidence remains under `state-client-build/owner-registration-20261222/`:
`owner-shared-diagnostics.private.json`, its intake receipt, `shared-export-assessment.private.json`,
`published126-source-comparison.private.json`, `shared-export-nl1-directory.private.json`
and `before-wifi-only-support.private.json`. Native source and directory correspondence plus
documentation checks only; no build/deployment/rollback or broad suites.

## One authorized online report — 23:53UTC

After the investigator requested a narrow exception to the no-Android-diagnostics scope,
the owner explicitly enabled online diagnostics. One freshly accepted server snapshot was
read for the already bound device only, with a matching Support ID. The running HTTP archive
still matches58c5fde9..., and the read uses mode=ro/query_only. No handler/proof is replayed.
Private evidence: `state-client-build/owner-registration-20261222/one-authorized-support-report.private.json`.

The beta126 report contains DISCONNECTED, WIFI, vpn_capture_open=false and UNKNOWN readiness,
speed/mux profiles and terminal reason; there is no session_tag or session observation time.
Its new sample/receipt times do not make a past MESH failure observable. UNKNOWN here is
not a revocation, readiness rejection or invalidation of the earlier accepted READY ACK.
The bounded reader stops after the first eligible report and exits0; no observer remains.
The owner is immediately asked to disable online diagnostics. Actual phone-side disable
requires user confirmation and is not claimed complete; no ongoing collection is started
by the investigator and no new VPN attempt is requested in this turn.

Source review distinguishes the online `supportSnapshot` projection of the current in-memory
ring from the standard diagnostic share export, which reads saved ring/incident records.
The existing incident may retain the prior session even when this online snapshot does not;
its existence, age and tag are not assumed. The proposed next user action is voluntary sharing
of one saved diagnostic JSON through the normal export, without ADB, APK changes or another
VPN connection. No export has yet been obtained. No production modification or repair;
current-device Family authentication remains unconfirmed. Documentation-only validation:
whitespace/diff and private-data exclusion checks; no large suites or deployment.

## Current owner registration verified — 23:48UTC

The owner supplies the personal invitation link copied from the current installation.
The investigator does not fetch, redeem or publish it. Its digest resolves read-only in
the actual RU registry to the authenticated referral sponsor. This is the current owner
device, not either Russian device or the test identity. It differs from the historical
owner registration established by the retained physical-owner receipts. The same-phone
history rests on those receipts and the owner's explicit data-clear/re-registration account,
not an IP/model/name match or a claimed cryptographic lineage across erased app data.
The raw invitation capability is not added to local evidence or Git; its digest and exact
device binding remain in ignored private evidence.

| Check | Fresh result |
|---|---|
| Enrollment timing | Incoming referral claim21December22:04:13UTC; active by successful challenge22:37:36. Registry has no exact activation timestamp. |
| Activation/invitation | Device and assigned invitation exist, neither revoked; Support ID allocated, no accepted Support refresh metadata recorded for this identity. |
| Effective admission | Actual all_activated policy; absent restricted_grants row is valid. No paid-cohort subscription row, hence no paid-cohort denial. Native `_grant` passes. |
| Latest readiness | Challenge22:37:36, fetch22:37:37, ACK22:37:38UTC; beta126 READY/import, provisioning/bootstrap PRESENT_VALID, usable=true, failure_reason=NONE. Primary/NL1 binding. |
| Current issued recipient | Stored certificate signature, device subject, identity URI, public key, family/revision/role and non-revocation all verified for the newly bound device. |
| Validity | Leaf and CRL expire22December02:08:06UTC; revision1, CRL27645. Native installed trust and current directory checks pass. |
| Actual gateways | Both use family-connect-restricted-bootstrap.service, accepted binary70e6c0fc..., PIDs3139992/103957, NRestarts0. Live authority/CRL/family match RU and both floors permit this material. |
| Exact device Family authentication | UNKNOWN, not FAIL: no retained authenticated device/session-tag correlation is available. |

Native functional verification uses the running HTTP archive58c5fde9... and its actual
`friends-access/venv/bin/python`, with SQLite mode=ro/query_only and only `_grant`, `_trust`
and directory validation. It does not call challenge, fetch, ACK, enrollment or issuance.
Private issuer key remains on RU and is loaded only by the installed trust-check routine;
it is never exported. No new proof/nonce, modifying RPC or service operation is performed.
The first reader stopped on an absent optional online-delivery.json; the first native
check used system Python without RNS. Both tool failures are retained and are not reported
as production faults. The subsequent actual-runtime checks pass.

Gateway journal inspection is bounded and filters device/serial matches in memory, saving
only target projections and unattributed aggregate event counts. NL1 hits6000 records
(coverage begins after the readiness event); NL2 returns273. Neither contains a target
marker, but this is not evidence that the phone never authenticated. The retained accepted
gateway binary matches the live binary; its ordinary event/trace schemas do not expose a
device-to-session mapping. Research peer/admission observers are not enabled in the actual
arguments and are not enabled here. The exact device has no retained diagnostics correlation
record. Do not assign other sessions, successes or rejections by time alone.

No inconsistent registration or material issuance is demonstrated, so no repair, restart,
revocation, replacement identity or grant is applied. Existing OWNER remains active with
NRestarts1 and an SSH child; its real agent socket responds to a read-only identity listing.
No phone, ADB, APK, new Android collection, VPN connection or generic test identity check.
The remaining specific observation is an authenticated current-device-to-session-tag binding
needed to attribute its gateway Family authentication outcome. The MESH incident stays open.

Private evidence: `state-client-build/owner-registration-20261222/`, especially
`current-owner-second.private.json`, `current-admission-final.private.json`,
`gateway-material-comparison.private.json`, both `*-current-binding.private.json` files and
`owner-preserved-final.private.json`. No production build/deployment/rollback; existing
RU baseline is not changed. Validation: native read-only checks, both live profile comparisons,
accepted gateway artifact hash and docs whitespace/diff review.

## Current activation label and alternative binding

Owner confirms the current Settings action is Invite a friend. This is evidence of the
local activated flag, not proof of the current production identity's MESH readiness.
Read-only inspection of the actual HTTP service PID1639349 and its installed archive
confirms the referral implementation matches the reviewed source. Private receipt:
`state-client-build/owner-registration-20261222/referral-binding-contract.private.json`.
The invitation screen obtains a personal link through authenticated referral issuance;
its stored token digest identifies the sponsor device. It does not reuse a cached link.
Opening the screen can create a referral capability, so it must not be called read-only.

Next owner action, if taken: copy the personal link freshly from this installation, keep
it private, and resolve the binding server-side without fetching/redeeming the link.
An incoming invitation or old saved link is not evidence of this installation's identity.
No link has been received or issued by the investigator, no old identity revoked, and no
service, OWNER, profile, permission or registration changed. Current admission and repair
remain unproven; no deployment/rollback or additional VPN test performed.

## Data-clear clarification — 23:35UTC

Owner explicitly confirms clearing all app data before the reported re-registration.
The historical owner's healthy registration is not acceptance of the current installation.
Client contract creates a new identity only when the vault is absent; it does not silently
rotate a damaged existing vault. A completed new server activation is not yet demonstrated.
Installed Access challenge/complete/binding/status functions match reviewed source ASTs;
the entire installed Access file is not claimed equal to checkout. Support requires an
activated identity, whereas a fresh unactivated installation cannot obtain its Support ID.
This is a possible explanation, not a diagnosis of the phone without its current binding.

Next requested observation is only the Settings button text: Get access means the local
activated flag is false; Invite a friend means it is true. Do not press it yet: pressing
the latter normally calls referral issuance, which is not a read-only identity lookup.
No referral/invitation is issued, no old identity revoked, no registration or permissions
changed, and no new VPN attempt, phone diagnostics, ADB, APK or restart is performed.

## Historical owner binding — 23:31UTC, not replacement acceptance

User reports a browser response from the exact API URL with VPN off. The response code was
not supplied independently; this is reachability evidence, not authenticated API success.
Two retained physical-owner118 receipts (installation and final overnight readback) agree
on one Support ID. It is neither Russian target. Alias and device reference remain private.
Fresh query-only production read of this **historical** binding establishes:

- Device and consumed invitation exist, neither revoked. No restricted_grants row and no
  paid_beta_subscriptions row. Current admission file is version2/all_activated.
- Process-selected archive's admission_policy, activated_grant, _activated_grant, _grant
  and _legacy_grant ASTs match the reviewed local functions; installed paid_beta source
  matches. The entire restricted.py differs and is not represented as the current checkout.
  Missing grant is therefore not a defect; no subscription row leaves legacy admission.
- Latest retained readiness challenge/fetch21December16:42:28/29, signed READY/import ACK
  16:42:30, version126, revision1/CRL27643. Its historical delivery expiry20:37:49 is not
  current material expiry and is not restored. Latest accepted metadata receipt21:38:07;
  last successful support observation18December13:04:10. None proves the later phone state.
- Client source's ordinary activation reuses an existing loadable vault; a repeated
  invitation does not itself establish a newly generated identity. This is contract
  inspection, not proof of the phone's installed bytes, retained data or current keys.

No revocation, issuance, admission change, APK/ADB action, phone-diagnostic collection,
new VPN attempt or service restart. Evidence joins the existing private registration
directory. Next clarify whether app data were removed during re-registration and obtain
an authenticated current binding before attributing gateway state or applying recovery.

## Support endpoint continuation — 23:27UTC

Owner confirms ordinary Internet access with VPN off. One public request to the actual
support endpoint sends only `{}` and receives403/`access-rejected` in0.33s. The inspected
installed schema guard rejects this shape before `access.complete`; no device identity,
proof, challenge or nonce is supplied, generated or replayed. Native HTTP gate bookkeeping
is exercised; this is not described as an entirely read-only HTTP operation. No registration,
admission, material, configuration or service repair is performed. Receipt remains private.
The result proves that this public handler can reject a request promptly from the operator
network, not that the owner's authenticated operation or MESH admission works. Next needed
observation is phone reachability of this exact HTTPS API; an ordinary browser GET should
receive405 and requires neither a VPN attempt nor another activation. Never bypass TLS
warnings. Current owner identity and failed proof/registration boundary remain unresolved.

## Owner registration continuation — 23:24UTC, identity binding unresolved

User-selected priority is the Belgian owner's current registration, not another generic
public MESH test. User reports Support ID unavailable even after refresh. No Russian device,
test identity, latest-created row, IP/model/name or old owner installation is substituted.
New versus retained identity, activation and MESH admission remain **UNDETERMINED**.

Fresh read-only observations:

- Actual RU `family-connect-friends-http-candidate.service`: PID1639349, active,
  NRestarts0, port18086, default access root. Process-selected archive SHA256
  `58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627` contains the
  support handler. This HTTP archive is separate from the retained renewal baseline.
- Query-only registry read:83 devices, all assigned a Support ID. No inventory repair
  predicate is established. An unregistered identity on the phone is not excluded.
- Nginx configuration check succeeds and routes support/challenge/activate to18086.
  Configuration read is not proof of every loaded worker directive. Live public GET on
  the support path returns405 with TLS verification0; backend GET returns501. Neither
  read exercises authenticated POST, consumes a nonce or demonstrates phone connectivity.
- Installed handler suppresses ordinary access logging and returns generic503 for most
  internal failures; ordinary support rejection cannot be reconstructed from that source.
  Two bounded journal reads expire at12s/20s; empty retained counts are **not** absence
  of errors. Bounded container-log parsing finds no attributable support exchange.
- Read-only gate snapshot23:24:32UTC: expected lock-file modes, no observed held locks,
  35446 existing pending markers. Pending is not a proven active writer or a demonstrated
  cause of this refresh failure. No markers, ledger or locks are removed or rewritten.
- Local support worker is failed, MainPID0, exit78; its IPC socket check does not confirm
  availability. Do not promise support-chat correlation without qualifying that path.
  This separate observation is not attributed to the phone's Support ID or MESH failure.
- Laptop mesh OWNER remains active, PID708817, NRestarts1. No service restart, issuance,
  profile/identity/permission change, API POST, phone diagnostics, ADB or VPN attempt.

Private readbacks and retained source inspection are under
`state-client-build/owner-registration-20261222/`, excluded from Git. No repair, new build,
deployment or rollback occurs; there is no new acceptance PASS. Next establish the current
owner identity through authenticated evidence and distinguish the failed refresh's network
and registration boundary. Do not require repeating an unavailable Support ID or assume
that re-registration completed merely because an invitation was opened.

## Current continuation — 22:55UTC, reverse delivery localized, incident OPEN

The requested service restoration is **not complete**. No phone/ADB/APK work, delegation,
worktree, relay/R2, candidate runtime, fleet issuance or product configuration deployment.
No gateway restart is performed: the observed failures establish delayed reverse delivery
inside an otherwise exchanging session, not a stuck whole process or lost shared carrier.
Restarting the gateways again merely to seek a PASS would not be a demonstrated repair.

### Fresh control and service state

- Strict current read22:44:59: `COMMITTED_CLEANED_CURRENT`, same operation
  `scheduled-1797890840-602a28301109e12e`, CRL27645, CLEANED3/3, valid trust/floors/directories.
  Leaf/CRL expiry22December02:08:06UTC; policy due00:38:06. No expired-state restoration.
- Actual NL1/NL2 unit remains `family-connect-restricted-bootstrap.service`, executable
  SHA256 `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6`.
  PIDs3139992/103957, NRestarts0, starts22:08:40/22:08:43UTC are unchanged.
  Actual process argv, profile and namespace are read, not inferred from repository files.
  Gateway socket observations alone are not substituted for the public test below.
- Fresh OWNER read finds parent708817/SSH child708818 and the actual service agent/socket
  with required identity present. Four consumer namespace checks and the configured
  adapter read exit0. No binding, route or transport replacement.
- Installed-policy read22:54:30 returns NOOP/due=[], no alerts, first_cause null, state only
  archive/completed.json/operation.lock. Latest renewal exits0 at22:52:41UTC and directory
  exits0 at22:54:28UTC; both timers enabled/active/waiting. RU source remains e9fd3175.
  This is not a new row-by-row product DB audit; no DB writes are performed by this work.

### Corrected diagnostic collection

The existing accepted gateway has `fc_perf_diagnostic` stream counters. Its
`FC_DIAGNOSTIC_CONTROL_DIR` is relative to the **process working directory**, and owned by
the service account. Two preparatory guards fail before writes: unresolved relative path,
then wrong observer UID. A corrected read finds existing `mux-counters=OFF` and
`mux-profile=LEGACY64`; earlier absent-file observations from the wrong cwd are not live
configuration evidence. Neither failed preparation starts a client test.

A dedicated transient observer runs as the actual service user with a240s internal bound
and270s systemd bound. It holds its own flag-file lock, temporarily sets only the existing
counter export to ON, and restores the original OFF bytes after checking file ownership.
It does not change mux profile, service unit, credentials, permissions or transport policy.
Ready22:48:10; explicitly stopped22:50:59 after collecting the completed client session.
Readback confirms restored bytes, unchanged profile/PID/LEGACY64 and no remaining observer
units. The actual gateway is not restarted; transient observer stop is not service repair.

The earlier journal reader also missed large fields: default `journalctl -o json` substitutes
null for oversized MESSAGE fields. A bounded read with `--all` parses in memory and retains
only the exact descriptor-derived own session tag. It recovers128 trace entries,52 stream
performance samples, one session profile and one terminal report. This corrects the earlier
diagnostic gap; absence of those records in a default JSON read was not absence of logging.
No other user's reports, raw traffic payloads or private configuration are committed.

### One additional public NL1 session

22:48:21–22:50:18UTC, same existing identity and previously qualified observer binary
`adf9708c6c323610feaabb891a3a7648540a2af44cae398f2ed6a4c3a965853c`, unchanged.
Public challenge/delivery200, native import0, bootstrap and Family authentication pass.
Delivered authority/family/gateway/revision/CRL/revocations match actual gateway profile;
identity hash unchanged. Ordinary administrative fallback is disabled in this client.

| Check | Result |
| --- | --- |
| Initial parallel HTTPS |4/4 PASS|
| Initial DNS A/AAAA/NXDOMAIN |3/3 PASS|
| Expected NL1 egress |PASS|
| Same-session DNS |6/6 PASS|
| Same persistent HTTPS connection |6/6 PASS, no replacement|
| New HTTPS connections |4/6 PASS; rounds3 and5 exceed8s diagnostic deadline|
| Aggregate continuation |16/18, exit1; **not stable PASS**|

All failures remain recorded. Round3 at22:49:58.505 reports
`HTTPS response invalid: TCP forwarding reset`; round5 at22:50:18.505 reports
`end-site TLS handshake failed`. Both are bounded by the observer cancellation. These
messages alone do not prove a server-originated reset or a universal browser failure.

### Narrower failure boundary

Session identity is bound by the exact descriptor-derived tag, not timestamps. The pinned
client allocates odd stream IDs in a fixed sequence: four initial HTTPS, egress, persistent
HTTPS, then six new HTTPS streams. Independent gateway records contain exactly those12
opens/IDs, with no admission errors. This binds rounds3/5 to streams19/23 through code and
observed IDs, not temporal coincidence alone.

- Before round3 cancellation, gateway stream19 has queued6663 upstream bytes;5667 have
  reached the successful Mux handoff counter. The remaining996 bytes are already read
  from the upstream socket. The client verified endpoint TLS but missed the response
  deadline. No zero-credit blockage is recorded for this stream.
- Before round5 cancellation, stream23 has handed5668 upstream bytes to the session.
  Same-session delivery records independently show reliable block94 written to carrier;
  the last client receive record is block93, and block94 is unacknowledged before deadline.
  This is not a claimed byte-exact mapping of block94 to one Mux frame, nor proof that a
  carrier write reached the client. It narrows the failing path beyond upstream TCP/DNS.
- Gateway terminal report occurs22:50:32.991, after client shutdown. It reports no DNS,
  TCP-open or admission failures; carrier recovery exhaustion after shutdown is not the
  initiating cause. Initial historical AAAA timeout still lacks a retained session tag;
  no retrospective correlation is manufactured for it.

The observed fault boundary is delayed **gateway Mux / reverse reliable-media delivery /
client receipt**, not expired issuance or failed Family admission. The missing observation
for a narrower causal repair is client RTP reception/reassembly for the same gateway-written
block before cancellation. Existing snapshots cannot distinguish provider/network delivery
from client receive/reassembly on that block. No network operator attribution is made.
Neither NL node receives an unconditional stable-service acceptance; NL2 was not retested
in this continuation, and its earlier17/18 result remains historical. Public NL1 accepts
sessions and carries DNS/HTTPS data, but the user's incident is still OPEN.

Private evidence: `state-client-build/mesh-service-20261221c/`, including fresh strict/control
reads, the exact own-tag full journal, client outputs, counter-window guards/restoration,
profile contract, assessment and independent cleanup readback. This is an incomplete
incident checkpoint, not a release, deployment or restoration PASS.

## Current continuation — 22:20UTC, incident OPEN

The owner still reports MESH unavailable. Phone access, ADB, APK installation and Android
diagnostic collection are excluded. This continuation uses the same checkout/session and
existing test identity; no delegation, new worktree, VM, relay/R2 or product deployment.

**Public MESH establishes and transfers data, but the sustained latency gate does not pass
on either node. No causal service repair is claimed.** The20:54 short PASS below is historical,
not closure of the user incident. There is no justified additional restart of a gateway that
has just been replaced by normal maintenance and continues passing authenticated traffic.

### Current service and actual automatic renewal

At21:59UTC independent strict reads find CRL27644 still valid and the previous operation
CLEANED3/3, not expired or RECOVERY_REQUIRED. The actual OWNER agent environment and current
consumer paths work. A material-refresh recovery is therefore not substituted for MESH repair.

The normal renewal timer subsequently fires22:07:20UTC. Its installed serializer completes
22:08:53UTC with operation `scheduled-1797890840-602a28301109e12e`, CRL27645 and no first_cause.
This is not an operator launch: no start/restart/issuance command is issued in this block;
the observed timer trigger agrees with the service start. Independent strict read22:09:02
confirms COMMITTED/CLEANED3/3, no participant owners, trust/signatures/floors and published
directories matching the current material. RU and both node source closures remain e9fd3175.

| Current item | Fresh readback |
| --- | --- |
| Leaf/CRL issued / expire | 21December22:08:06 / 22December02:08:06UTC |
| Next90-minute policy threshold | 22December00:38:06UTC; not a promised exact timer execution |
| NL1 directory expiry | 22December02:08:40UTC |
| NL2 directory expiry | 22December02:08:43UTC |
| Actual gateway unit, both nodes | `family-connect-restricted-bootstrap.service` |
| NL1 / NL2 new process | PID3139992 at22:08:40 / PID103957 at22:08:43UTC; NRestarts0 |
| Executable | Accepted unified-a597d2a gateway, SHA25670e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6, unchanged |
| Actual bindings | `/proc/MainPID/cmdline` selects the canonical profile and directory paths; actual process namespaces read independently |
| Maintenance22:15 read | Native-lock evaluation NOOP, due=[], alerts=[]; current transaction COMMITTED |
| Automatic servicing | Renewal exits0; directory22:14:49–22:14:55 exits0; both timers enabled/active/waiting |

The gateway process changes belong to that normal issuance. Their effective arguments and
accepted executable remain unchanged; profiles/floors advance normally, never by snapshot
restore or expiry editing. The strict helper reports protected product row comparison
NOT_ASSESSED_NO_ISSUANCE_PERFORMED; it must not be presented as a fresh row-by-row DB audit.
No operator DB, registration, identity, authority, permission or firewall edit occurs.

### Public tests, including failures

All profile deliveries use fresh normal authenticated challenges and the existing own test
identity. Native import validates the public delivery. Delivered authority/family/gateway,
minimum revision/CRL and revocations match the running gateway's actual profile. The common
Family protocol and LEGACY64 Mux contract authenticate successfully; no field/contract mismatch
is found on this route. This does not inspect an unavailable user's cached client profile.
The probe disables ordinary broker fallback and traverses the public bootstrap/carrier, not
an administrative SSH tunnel. End-site TLS and expected node egress are checked separately.

| Test | Result |
| --- | --- |
| Original retained NL1 client22:03:10–22:04:17 | Family auth PASS; HTTPS3/4, one `HTTPS response invalid`; DNS/egress not reached; exit1 |
| Correlated NL1 diagnostic22:09:12–22:10:17 | Initial HTTPS4/4, DNS A/AAAA/NXDOMAIN3/3 and expected egress PASS; continuation new HTTPS reaches8s limit; exit1 |
| Original retained NL2 control22:12:01–22:12:53 | Profile/bootstrap/auth, HTTPS4/4, DNS3/3 and expected NL2 egress PASS; exit0; not a sustained acceptance |
| Complete NL1 same-session window22:14:12–22:16:10 | Initial public checks PASS; continuation DNS6/6, persistent HTTPS6/6, new HTTPS5/6; all18 outcomes retained; exit1 |
| Complete NL2 same-session window22:16:38–22:19:12 | Initial public checks PASS; continuation DNS6/6, persistent HTTPS6/6, new HTTPS5/6; all18 outcomes retained; exit1 |

Each complete continuation is one bounded session, without replacement of its persistent
HTTPS connection. Its six rounds retain successes and failures rather than reconnecting
until a PASS. Both failed new-HTTPS samples reach exactly the observer's8s per-round deadline,
with `context deadline exceeded` and `HTTPS response invalid: TCP forwarding reset`.
That reset can be produced by the observer's cancellation; it is **not proof of a server-
originated reset or that the browser could never complete with a longer deadline**.
No deadline is enlarged to manufacture success. Both full-window verdicts remain FAIL.

The first correlated diagnostic stopped collecting the round on the first failure, retaining
only two outcomes. It is not called a complete window. The observer was corrected to collect
all three outcomes in every round and retain a failed aggregate verdict. One complete window
per node follows, with the same8s budget. No further live retries are performed.

### Correlation and the unrepaired boundary

The diagnostic harness emits the existing descriptor-derived session tag, not a time-only
guess. Exact tags match64,80 and89 live gateway records for the correlated diagnostic and
the two full windows. Tags and raw records remain private. For the full windows, server
carrier terminal events occur22:16:31 and22:19:31UTC, after client shutdown22:16:10 and22:19:12.
They cannot be used to claim that a gateway carrier failure caused the earlier client deadline.
The existing session and DNS continue working during other rounds; a hung whole gateway,
lost ongoing carrier or expired admission is not established.

Direct same-host HTTPS controls to the same four targets all return200: NL1 68–94ms,
NL2 147–216ms. These isolate basic server Internet reachability; they do not replace MESH
checks. NL1 has77 descriptors,29MB RSS and8 threads at the sampled instant; no saturation
predicate for a service restart is found in that short observation.

The original20:48 AAAA error is retained unchanged: `context deadline exceeded` at5000.69ms,
while A and NXDOMAIN passed. That old client output has no descriptor/session tag; the exact
historical server session cannot be reconstructed from timing alone. New receipt timestamps
do not make its attribution stronger.

**First observed failing application boundary:** after successful Family authentication/Mux,
an HTTPS response fails or exceeds the diagnostic deadline. **Missing causal observation:**
gateway-side upstream read/write progress for that exact failing session and Mux stream,
before the client deadline. Existing live records do not separate that progress from carrier
delivery delay. A further blind restart/configuration change is not a qualified repair for
this evidence. Neither node is labelled unconditionally ready for stable ordinary use.

### Custody and cleanup

The original pinned clients are retained. The bounded continuation reuses the existing
renewal-traffic observer and the283-member pinned native source closure, adding only harness
correlation, complete result collection and error reporting. No production transport source
or binary is replaced. Local focused harness checks pass; no broad suite or VM is launched.
Private source/build attempts, including failed preparation/build guards, are retained and
not confused with live VPN attempts. The intermediate collector variant with a deferred
diagnostic-map write is never run live; the actual window emits it before channel transfer.

Final OWNER process/invocation/restart count and real agent identity remain unchanged;
expiry22December07:53:59UTC. Both actual consumer-adapter inspections pass, and socket access
works in all four consumer namespaces. RU listener/session/socket custody remains intact.
At22:20UTC own clients/build containers and transient checks are gone, no timer holds created.
No phone action, new APK, manual gateway restart, operator fleet issuance or recovery replay.

Private evidence: `state-client-build/mesh-service-20261221b/`. Raw profiles, identities,
session tags, addresses and network/journal details are not committed. The incident remains
OPEN; automatic maintenance is verified, but a causal MESH repair and steady acceptance are
not achieved. AWG/TCP, Android, relay/R2 and unrelated queued tasks remain paused.

## Historical operational result — 20:54UTC

The owner reports that MESH stopped working and authorizes applicable production recovery.
The Russian phone is no longer available. AWG/TCP investigation, Android and relay/R2 work
are paused. Work stays in the same session/checkout without delegation, VMs or broad suites.

**Fresh public NL1 MESH acceptance passes; no production repair mutation was required.**
The expired historical snapshot is not the installed current state. At inspection the
control plane and current materials are healthy. The first client check does reproduce
one DNS AAAA timeout, not a complete MESH outage; the focused repeat passes without a
server restart or configuration change. This proves current service availability from the
existing test environment, not a causal repair or recovery of the unavailable phone.

## Actual issuance and installed materials

Fresh independent RU/NL1/NL2 reads and the unchanged retained strict verifier establish:

| Item | Observed result |
| --- | --- |
| Current operation | `scheduled-1797880933-77ee366f9d4ffba0` |
| Actual material issuance | 21 December19:22:58UTC |
| Current CRL / floors | CRL27644; both gateway CRL floors27644, minimum revision1 |
| Leaf and CRL expiry | 21 December23:22:58UTC on both NLs and RU current material |
| Authority expiry | 16 January2027 22:36:48UTC, unchanged |
| Coordinator / participants | COMMITTED, first_cause null, CLEANED3/3 with verified archives |
| Current node ownership/effects | No owner or pending operation artifacts; roots contain archive/completed.json/operation.lock |
| Trust and signatures | Strict current validation PASS on all three nodes, matching CRL |
| Directory | Both validate and match RU published copies; observed expiry23:23:30/23:23:32UTC |
| Running source custody | All node constructs verify e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc |
| RU ExecStart | Existing serializer with retained mesh2-fcb3116414571654 baseline/controller config |

The old operation/CRL27643/20:37:49 expiry remains historical, not restored or edited.
Strict observation20:49:45UTC returns COMMITTED_CLEANED_CURRENT with9193s minimum headroom.
The19:22 issuance predates this emergency work; no operator issuance is performed here.
Its scheduled-* name alone is not proof of who initiated that historical run. A bounded
19:21–19:25 journal query times out after15s and is not expanded into an unbounded scan.

The cited20December narrow recovery report is read directly from checkpoint e6f38fa6,
without checking out or deploying that branch. Its RECOVERY_REQUIRED/STALE_NODE_STATE
predicates do not apply to the observed COMMITTED/CLEANED current operation; neither its
helper nor consumed recovery receipts are replayed. No new issuance is due at inspection.

## Current control and automatic servicing

OWNER remains `recovery-20261221-075435-d688ef5c`, valid through22December07:53:59UTC.
Actual parent708817/SSH child708818 and invocation remain live, NRestarts1. The actual
process command contains the retained owner config. Its agent socket is accessible,
required identity present, and child agent environment agrees with the parent. An
interactive terminal agent is not substituted as evidence.

Independent RU administration finds both forwarding listeners56212/56196 owned by the
same live SSH session, with current generation socket/proxy pairs active. Socket checks
pass for all four consumers: live namespaces for active consumers, reconstructed current
bindings for idle oneshots. One bounded read-only inspect through each actual configured
consumer adapter succeeds, including response/source binding checks for NL1 and NL2.
Administrative SSH success is separate from both these checks and the public client test.

Renewal's actual20:52:17–20:52:28UTC service run exits0; directory20:53:18–20:53:23 exits0.
Both timers are enabled/active/waiting. Installed-policy evaluation20:53:46UTC under the
native node lock returns NOOP, due=[], alerts=[], with current transaction unchanged.
The90-minute leaf/CRL threshold is **21:52:58UTC**. Renewal timer cadence is15minutes;
its observed next check is21:07:17UTC, not a promise of issuance at that time or exactly
at the due threshold. A later due issuance has not yet been observed in this block.

Two supplementary reads refuse OPERATION_BUSY while normal maintenance runs. Independent
unit readback identifies the renewal tick and an active directory writer. No lock is
bypassed; a bounded read-only wait for both inactive services precedes the successful
native-lock read. There is no application effect replay, fabricated terminal or hold.

## Public client path and first observed failure

The retained existing test identity, pinned importer and verified client binary are reused
with the retained dependency environment. Only evidence destinations change. Profiles are
freshly obtained by the normal challenge/proof/delivery path; no new identity, administrative
forward or ordinary-broker fallback carries the probe. Raw profile/proof material stays private.

| Boundary | First check20:47–20:48UTC | Focused repeat20:50:59–20:51:32UTC |
| --- | --- | --- |
| Challenge / profile / native import | 200 / 200 / exit0 | 200 / 200 / exit0 |
| Public bootstrap / carrier / Family auth | Connected, authenticated | Connected, authenticated |
| HTTPS | 4/4 PASS, end-site TLS verified | 4/4 PASS, end-site TLS verified |
| DNS | 2/3; AAAA times out at5000ms | 3/3 including AAAA and NXDOMAIN |
| Mux / client exit | FAIL / 1 | PASS / 0 |
| Expected NL1 egress | Not reached by the failed acceptance sequence | PASS |
| Existing identity | Unchanged | Unchanged |

Between checks, bounded TCP DNS queries to the actual same-namespace resolver for
example.com A/AAAA both return NOERROR with two answers and0ms query time. This does not
identify whether the earlier client deadline came from resolver delay, carrier scheduling
or delivery. The failed run is retained, not relabelled PASS; no unsupported root-cause
claim or DNS/server configuration change is made. The repeat is justified by that concrete
failure and stays on NL1 only, not a four-route matrix or another Russian-phone attempt.

NL1's actual service is `family-connect-restricted-bootstrap.service`; it is active with
gateway PID2954593, invocation7817fbe539d7494398bc205fe9173ba2, NRestarts0, unchanged at
closeout. The similarly named inactive friends-restricted-bootstrap unit is not the live
gateway and is not restarted as a supposed fault.

## Preservation, cleanup and evidence

No deployment/version/APK, production configuration, permissions, firewall, registrations,
identity, authority, floors, DB snapshot, existing OWNER bindings or RU baseline is changed.
No service restart, operator renewal, recovery closure or timer hold is performed. Normal
maintenance continues; public test uses only the existing test identity. No claim is made
that ordinary live database contents freeze during normal service operation.

At20:54UTC no own probe processes or own transient consumer-check units remain. Both timers
remain enabled/active; actual OWNER/SSH agent binding and NL1 gateway invocation still agree.
No automatic retry, queued investigation or future monitoring task is created. Finite OWNER
expiry remains an operational limit; laptop-off service autonomy is not newly established.
Russian-phone result is **UNVERIFIED — unavailable**, not inferred from own-client PASS.

Private evidence: `state-client-build/mesh-emergency-20261221/`.
Strict receipt SHA256: `cb7453f50746b231863f8fcca9b62bb71ae7d1f96481aa6524cf4b664c5bfb0c`.
Successful client receipt SHA256: `b69b83b1f1fec1d4c8dee156ca99a7d606e41e8644f3bf215269e6208bb06bb7`.
Final maintenance read SHA256: `922de02edf57135b57d0f34ced61eacb393f57eb1402e3c0072ca1c604d3ce82`.
Addresses, identities, profiles, raw journals/network evidence remain outside Git.
