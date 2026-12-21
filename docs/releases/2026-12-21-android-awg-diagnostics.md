# Android AWG incident: exact beta126 and diagnostic candidate

Date:2026-12-21. Parent checkpoint:b6d55407. SOURCE/OFFLINE qualification only;
Russian client/network incident OPEN. Relay/R2/staging remain paused.

## Continuation from556eddaf: persistence and per-sample network

Confirmed source defect: the Diagnostics singleton recreated an empty ring and its first
readiness/save overwrote persisted AWG history. Initialization now bounded-reads AtomicFile
and restores only allowlisted AWG samples before any save. Restored records carry
RESTORED_HISTORY; original attempt, sequence, UTC and monotonic times stay unchanged.
Engine/live counter state is never restored. Corrupt/oversized history blocks writes rather
than silently erasing evidence. Manual export first saves the reconstructed view.

The physical-network observation shares the sample's attempt/sequence and has separate
observation times. It accepts a single Wi-Fi/cellular/Ethernet transport class only from
stable capabilities of the actual VPN selected by its source address. Missing, ambiguous
or changing observations are UNKNOWN. No global class, arbitrary physical Network, SSID,
operator identifier or previous sample is substituted. VPN_CAPABILITIES describes an OS
report, not independent proof of a particular packet's physical route.

40 targeted JVM checks pass, including file write → new ring → readiness/save → manual
export → second restart, unchanged times, no inherited live deltas, malformed-history
refusal and network ambiguity/change cases. These use JVM file IO, not Android AtomicFile
or real radio/network behavior. Full API35 Java/resource compile passes. Own Android is
not connected; installation and real attempt/export tests remain NOT_RUN. Packaging is
in progress; this source checkpoint is not a distributable APK or a recovery PASS.

## Findings and scope

| Boundary | Evidence | Limitation |
| --- | --- | --- |
| Native EU/RU × NL1/NL2 | Existing four-route acceptance retained | No repeat; not Android or Russian retail-network acceptance |
| Affected device A | Independent RU/NL reads13:56:34–35UTC: assigned NL1, not revoked, peer registered/applied/allowed | Last NL1 handshake20Dec14:19:12, not a new attempt |
| Affected device B | Separate assignment and peer checks: NL1, not revoked, registered/applied/allowed | Last NL1 handshake21Dec07:13:04; old endpoint is not used as current evidence |
| Device A technical observation | Sample14:07:37.323, received14:07:38: beta126, WIFI, AWG preference, DISCONNECTED/NONE/UNKNOWN gateway | No contemporaneous native endpoint, handshake or DNS result; not evidence of sending UDP |
| Device B technical observation | No current metadata row | Do not substitute A's report or static transport metadata |
| NL2 records | A retains an allowed registered peer with a historical handshake; B has no applied peer | Both assignments are NL1; B's NL2 absence is not identified as a new failure |
| Android in this workspace | `adb devices -l` empty | Ordinary own-identity Android AWG test NOT_RUN; no emulator started |

The two support IDs, public-peer bindings and detailed outputs stay in private evidence,
not this report. Neither device's current loaded profile is independently available.
No changed AWG artifact is causally linked to the reported failure; no rollback target.

## Exact distributed artifact

Fresh certificate-verified HTTPS download of the public beta126 APK:

- Package `com.familyconnect.app.friends`, versionCode126, version0.1.18-beta126.
- APK length50478496; SHA256
  `4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134`.
- Android SDK35 `apksigner verify --verbose --print-certs`: v2/v3 verify;
  signer SHA256 `67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a`.
- ARM64 `libfc-awg.so`, length46517824, SHA256
  `5d7f6f4a2858b28ccf6a4f0a12f442ac7288a8fea02f3c72bea5a92eddce8d8b`,
  matching `assets/awg-build.json`. No replacement binary built.
- Published source archive SHA256
  `3bcf9a6ff44e8d65b80cf8f3c6436c873040bbebaec4cbfe016d78b4079d764e`,
  source ba3e93703d407c945350c1187e3738d25a3c9eab / same accepted merge tree.
- Pinned Android engine API5420011143f9dd42831cc95fcdb0d6ac9bde868f;
  Go engine b5928efb6ca19f0153958460c3d141f04abc5c2e. Builder and interface patch
  match archive and current sources; patch SHA256
  `ae27306d7d0031f9ae89776a3dab173eef95f1e5a805557a93b0eab2618c3982`.

These are checks of public bytes, not proof of what either phone currently executes.
Checkout version127 remains a source candidate; no version, catalog or distribution change.

## Profile path

1. `ControlFriendsCatalog.verify` checks signature, trust, sequence, node binding,
   protected AWG template and placeholder/cardinality requirements.
2. `FriendsAccessAndroid.materialize` checks reply identity/assignment/catalog; replaces
   only local key and assigned address, then invokes `ProfileValidator`.
3. `ProfileValidator` validates all allowed fields and normalizes whitespace/comments;
   it does not select a reduced subset of AWG parameters for serialization.
4. `ProfileStore` encrypts the UTF-8 profile with Android Keystore and AtomicFile;
   save checks exact load equality. Actual phone Keystore/storage execution NOT_RUN.
5. `ConnectionService` validates stored profile; `Config.parse` and `AppVpnAndroid.awg`
   preserve the AWG interface while adding application-routing policy, retaining peers.
6. `TunnelEngine` calls the pinned GoBackend with that Config/native userspace string.

AwgParameters/ProfileValidator/ProfileStore/AppVpnAndroid/ControlFriendsCatalog/
TunnelEngine at parent b6d55407 are byte-identical to published126 sources.
FriendsAccessAndroid differs in later endpoint indirection/technical-metadata handling;
the materialization method is unchanged. No claim that every current app source equals126.

## Diagnostic implementation, not a transport repair

`AwgDiagnosticSample` parses the existing process-owned JNI `awgGetConfig` result in
memory for the expected single peer. Raw UAPI, keys and complete profiles are never
persisted. Missing, foreign, duplicate, short or malformed required facts produce
UNAVAILABLE, not zero or a reused earlier observation. Zero handshake remains an
explicit observed value. Counter resets/lost readings break delta continuity.

The explicit/manual AWG path samples after startup, after the existing DNS health
check and before cleanup. Fields: attempt UUID/sequence, UTC and monotonic sample
time, selected gateway, numeric native endpoint, handle UP/DOWN, last handshake,
RX/TX and same-attempt deltas, VPN routes/DNS and DNS health. Network facts are read
from the matching VPN Network with a second identity check. Configured timeouts,
retries, packet parameters, TLS/trust and DNS PASS criteria are unchanged. No new
HTTPS or network probe. Auto-orchestrator forwarding is not implemented by this patch.

History is capped at16 samples; evictions counted. Aggregate export budget retains
first/last detail and accounts for additional omissions. A second allowlist is applied
at the ring boundary. Manual export consent text in RU/EN now discloses VPN endpoint,
routes/DNS and counters. `SupportSnapshot` automatic upload projection is unchanged
and tests confirm these fields are excluded. This does not remotely enable new phone
diagnostics: the candidate has not been packaged, installed or released.

UP means an owned native handle, not a handshake. DNS health is not HTTPS acceptance.
Native TX does not identify a particular outbound UDP initiation or prove operator-path
delivery. These distinctions remain necessary even with the new export.

## Addressed checks

- 37 JVM tests: AwgDiagnosticSample, DiagnosticRing, DiagnosticRecordBudget,
  SupportSnapshot, AwgProfile and Awg31Profile; positive statistics, foreign/duplicate/
  missing/invalid data, clock/counter reset, privacy, history/export budget and profile
  reparse under all/include/exclude app policies. All20 AWG extension field names are
  present before the reparse comparison, avoiding an equality-of-two-lossy-values test.
- 14 AWG profile tests against the extracted published126 app sources and matching
  pinned generated Config/Interface implementation pass. JVM harness uses explicit
  Build/InetAddresses/annotation shims, not Android execution or real JNI networking.
- Full main/publicStartup/provisioningDisabled Java source compilation against actual
  Android API35 and actual pinned library APIs passes. `aapt2` resource compile/link
  passes. Harness uses generated R and a minimal manifest/BuildConfig; not a Gradle
  release, merged-manifest, native packaging, UI or device acceptance.
- Initial local fixture refusals (missing mounted symlink/dependency versions and a
  duplicated synthetic I1) are retained; they are not reported as product defects.

## Prepared single-attempt procedure

Before distribution of this diagnostic candidate, complete normal APK packaging/signing
qualification and an own-identity ordinary Android AWG test; do not overwrite beta126
or claim this source checkpoint is installed. No Android is attached here.

For one agreed Russian attempt, select exactly one of the separately bound devices:

1. Confirm app build, NL1/AWG selection, Wi-Fi/mobile and UTC window; preserve current
   profile/keys on that phone. Confirm internet without VPN. No other location uses its peer.
2. Independently sample that exact NL1 peer before/after, with current server-observed
   endpoint, handshake and RX/TX. Do not select packets by timestamp alone or reuse07:13
   endpoint. If attributable packet metadata cannot be obtained, mark that field UNKNOWN.
3. User connects once, waits for existing health observation and performs one HTTPS
   control through an app actually included by VPN policy; records outcome and exports
   diagnostics with consent. Collect the bounded before-close sample, not keys/profile.
4. Correlate attempt UUID/sequence/build/selected node/native endpoint/UTC with that
   peer's fresh handshake and counters. Preserve client/server clock uncertainty.
5. Report CLIENT_SEND / SERVER_UDP_IN / SERVER_UDP_OUT / FRESH_HANDSHAKE /
   DNS_OR_HTTPS separately. Backend UP or counters alone cannot fill CLIENT_SEND.
   Server ingress absence without source UDP evidence leaves client-versus-network
   UNKNOWN; a handshake followed by DNS failure moves the boundary beyond authentication.

This procedure prepares discrimination, not a finding of intentional filtering. No
Russian packet attempt was run by this block; the native matrix remains a separate control.

## Production and preservation

Accepted NEW adapter, pinned sources and unchanged bounded strict used read-only:
14:10:49UTC confirms scheduled-1797861167-faff97f4c88ccc6e, COMMITTED/CLEANED3/3,
owners absent, CRL27642, trust/signatures, matching current directories and materials.
Leaf/CRL expiry17:53:14UTC replaces the old15:08:20 material observation. Policy due
was not separately read in this block. Timer status shows both waiting, renewal last
14:07:48–14:07:58 exit0 and directory14:10:32–14:10:37 exit0; that service exit is not
misrepresented as another issuance. Accepted OWNER deadline22Dec07:53:59 preserved.

Private evidence: android-awg-incident-20261221T1400Z under the existing private work
root, including separate device reads, APK/signature/source proof, test/compile receipts
and fresh strict. No customer key/profile copied. Transient compiler containers used
network-none/read-only mounts and exited; no persistent device/service was started.
No production registration, restart, rollback, renewal or relay/staging mutation.
Historical NL2/MESH traffic failures and UNKNOWN receipts remain separate and unchanged.
