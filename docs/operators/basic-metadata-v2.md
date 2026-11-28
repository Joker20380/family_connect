# Automatic basic technical data — separate, non-public candidate

This is Part B, separate from HA-02. Do not install its server/console migrations or clients
inside A's qualification/capture. A continues using its accepted source/image closures. This
candidate is not published, signed for release, or evidence of a completed HA recovery kit.

## Current technical acceptance (28 November)

Exact sourcec39d50963ffa80130003baa270874e4633a81976: Client46164967375, phase046164967303,
Linux46164967335 and readiness46164967382 all SUCCESS. Full Client reaches API31 and ARM64;
downloaded routing and ARM64 artifacts are independently checked, not just workflow status.
The ARM64 output is **unsigned Friends**, com.familyconnect.app.friends /126 /0.1.18-beta126,
SHA256bf6d1ed957c185007c38e26c4789155fa7c5d0b1307b53061478cbee41bd1319. It is not the private
metadata-enabled candidate, a signed upgrade or physical-device runtime acceptance. No release or
public enablement occurs. The historical failures described below remain evidence, not active CI gates.

Current private rebuilt candidate: `com.familyconnect.app.metadata`, code126,
`0.1.18-beta126-basic-candidate`, x86_64/debug only. APK SHA256
`fca1edd8926ad17fa3255859ed1267bf8cc8274fcc2bcca899d1e4421f2a50d1`; native-test APK
`7871d9aa2f88adf7f90e95bd1d79fc9dfdbc9d39683d2f0057d72ee4065e177a` (rebuiltc3585681;
the application APK is byte-identical to the traffic-qualified36efdcff candidate).
The final cleanup-preservation variant also passes the real traffic test; its owned fixture cleanup
receipt is empty. No ARM64/signed upgrade or public distribution is implied.

The candidate now has actual API35/NVIDIA/KVM VPN-traffic qualification, not just status checks.
`basic_metadata_android.py --traffic-peer` starts the pinned AWG memory-TUN peer and isolated TLS
Access/metadata endpoint. A real synthetic identity signs the reports. The peer forwards only its
explicit loopback fixture endpoint; full-tunnel IPv4/IPv6 UDP echo continues concurrently through
the real VPN. DIRECT setup redirection is limited to the emulator's observed physical interface.
No synthetic request/key goes to production. Seven phases require completed nonce-matching packets:
accepted sample, unavailable endpoint,429,500, offline revoke, delivered revoke and rejected late
old-epoch sample. There is no reconnect to hide a metadata failure and no retry of a lost traffic
packet. Each phase requires at least6 completed packets and zero traffic errors. Backend final
payload is empty at epoch2; collector/panel rejects late data and retains basic policy/floor/expiry.

The fixture explicitly advances the **test** scheduler between injected failures to avoid waiting
minutes; it does not change production rate limits/backoff or claim wall-clock backoff qualification.
The installed-v1 schema is untouched; B snapshots feed a separate disposable PG cluster, never
the A recovery database. Local pipeline/traffic PASS is not ARM64, production signing/upgrade,
public-basis approval or new-schema HA restore acceptance.

Historical API28 DNS failure remains unexplained: the same Beta UID early diagnostic run passes with
native system resolver/observed opportunistic DoT and the original8s deadline. That does not establish
why the historical CI lookup timed out. Diagnostic Client46151784966/a03f2400 fails earlier, on API35
`AppVpnRejectedPolicyTest.invalidIncludeThenAllDisconnectConnectWithoutRestart`:60,013ms focus-event
ANR in AppVpnActivity after9 successful routing cases. Earlier native transport/system-handover XML
has no failure. API28/API31/final ARM64 were not reached. This new refusal is not the old DNS cause.
Routing15266308202, diagnostics15267261108 and debug15266927020 are retained and independently hashed.
The existing early log collection contains no stack for that later ANR; the harness now saves bounded
post-routing lastanr/activity/input/connectivity/logcat evidence before cleanup, without replacing the
original exception. Full exact-source Client acceptance is still required; no unchanged retry is PASS.

The next bounded API35 reproduction has no ANR but exposes a separate external DNS failure. Packet
capture proves Beta UID10228 sends A/AAAA example.com queries outside VPN and receives NXDOMAIN
from10.0.2.3 (94ms). The controlled routing fixture now uses unique synthetic names through the same
system resolver, distinct positive DIRECT/VPN answers and unchanged8s deadline; see
`pilot/android-app-vpn/README.md`. API35's10 cases and visuals pass with guest DNS restored. This is
not an explanation of the historical API28 timeout, nor a public/external DNS availability claim.
Exactc3585681 API28 full routing passes locally and in Client46157393694. That workflow fails API31
with ENETUNREACH/interface setup refusals and no recorded ANR; ARM64 stages are skipped. Phase0,
Linux and readiness on that exact source succeed. Targeted API31 service diagnostics pass locally;
the full diagnostic attempt loses the emulator (exit139), not an accepted test result. Narrowed DNS
rules now intercept only synthetic UDP names, leaving public NetworkMonitor names/TCP connections
untouched. This repairs a demonstrated fixture side effect, not a proven explanation of the CI
failure. Updated-source full Client/API31/ARM64 acceptance remains the release gate.
Sourcec39d5096 subsequently passes the complete local API31 routing/visual gate207.852s and API28's
focused same-UID service/policy/resume case24.55s, with original DNS settings restored. The independent
reader checks all positive/explicit-deny receipts and zero intercepted public DNS names. This does
not explain the earlier CI failure. The subsequent full exact-source workflow also succeeds as
recorded at the start of this guide; original failures are retained separately.

## User experience and processing contract

Ordinary setup displays an informational disclosure before any basic sample, without a support
enable switch or enabling click. A visible/focused draw plus a successful durable notice commit
starts basic automatically, **not consent**. Closing after that display does not revoke basic.
An undisplayed notice remains pending. «Возражаю / Object» and Support → Privacy stop collection and
queue a payload-free revoke. These choices do not gate VPN, payment, updates or support. Existing
optional diagnostic controls remain independent. A review/resume after objection requires the
previous revoke acknowledgment first, then a new notice; the epoch is never raised to bypass it.

Earlier28 November disclosure-only candidate: information is committed only after a visible/focused draw of
the disclosure, then basic starts automatically; no Understood/enabling click is required. Close
only dismisses; Object revokes and reentry does not undo it. Failed notice persistence stays closed.
API35/NVIDIA native tests cover automatic reservation with the notice still open, explicit objection,
oldOFF and a drawn-notice storage failure. This remains a source-only private candidate, not public
processing-basis approval or VPN-traffic acceptance. Candidate126 x86_64 debug
SHA256a2e9979306a1b2413805d6e6e8ba7ee2a124201870ed115383657b4334ebf7a0.

The explicit candidate-only `src/metadataTest` and `tests/fixtures/basic_metadata_android.py`
now enroll a disposable real device identity, validate its challenge/signatures at the real Access
endpoint over pinned local TLS, and accept a basic sample and revoke. The private fixture redirects
only the emulator's exact endpoint; it never sends its synthetic identity to production. Its own
rules/input are removed and the candidate is stopped before removing the redirect.
`tests/fixtures/basic_metadata_projection.py` exports the actual captured SQLite bytes using the
pinned collector, imports into separate disposable PG17.11 and renders the real panel fragment.
It verifies unchanged observation expiry/source, basic policy, no extended profile/geography,
payload-free revoke and explicit rejection of an old sample without changing the retained floor.
This paragraph records the earlier authenticated-only qualification. The subsequent controlled
traffic qualification is described above; A schema restore acceptance is still absent.
B migration/installation, public enablement and legal/store gates stay closed.

Exact cliente1c2a578: Client46142616256 completes API35 and API27 native phases successfully;
checked XML includes active-app/fresh/prior system VPN handover and Auto revoke/cleanup. The overall
workflow is **FAIL**, not accepted: API28 `serviceConnectPendingAndResumeUseDifferentSnapshots` and
`rejectedIncludeRecoversThroughScreenServiceAndTraffic` both observe DIRECT HTTPS but an8001ms
default-network DNS timeout for the separate Beta UID. No missing-system-dialog failure is reported
there. No cause is inferred from the timeout; API31 and final ARM64 stages are skipped by failure.
Preserved routing artifact15263598062 and diagnostics15264220929 are independently SHA256-checked.
Public-disabled CI cases do not replace the local basic-enabled candidate UI/upload qualification.

Historicalfcb25335 native candidate checks used an isolated `.metadata` package, NVIDIA host GPU and KVM.
Disclosure was invoked onPostResume, not only onCreate: Back kept NOTICE_PENDING, and returning
to the same activity shows it again before sampling. The synchronized old-APK regression fails;
the fixed UI passes. Native SharedPreferences/AtomicFile checks cover init/notice/reserve/ACK
failure before and after publication, separate-process reopen, oldOFF/revoke and missing binding.
After Understood, the real consumer reserves only after storing notice, rejects absent synthetic
identity locally and retains backoff/VPN status. No authenticated synthetic backend transmission,
VPN traffic independence or production-package/signature upgrade acceptance is implied.
Final private candidate sourcefcb25335d7a714be0dd9c23e734486702aff51c7 is rebuilt as
com.familyconnect.app.metadata,126/0.1.18-beta126-basic-candidate,x86_64/debug;
APK SHA256f0742dfa195864f5921b46a737a00c0cf9db9d88431b61e9b0c29b367be3adc2.
The rebuilt APK's native UI passes. The ordinary public-disabled variant also passes a separate
native branch: no disclosure, reservation or network callback, even with a stored notice. Both
use their real manifest launcher; no skipped test or replacement of the owner's app is involved.

Wire schema2 on the existing authenticated `/friends/device/technical-metadata/v1` endpoint:
`processing_mode=automatic_basic`, `policy_version=basic-2026-11-v1`, receipt
`consent=not_requested`. The retained `consent_epoch` wire name is only the monotonic decision
generation for v2, not proof of consent. Existing identity/proof digest, rate limits, bounded
integers, backoff, freshness and same-generation replay/revoke protection remain. New sample bytes
are strict: extended fields are rejected, not silently dropped. Old v1 clients remain compatible
with the new server for identities not transitioned to basic. Once basic is accepted, a late or
restored v1 sample cannot downgrade that identity back to extended, even with a higher epoch;
payload-free v1 revokes preserve the basic policy floor. Old v1 servers reject schema2; the new client backs off without falling back
to an extended v1 sample or affecting VPN. Revokes intentionally use payload-free v1 for backwards
compatibility. The canonical synthetic PG repository explicitly refuses v2 until separately
migrated; this change supports the actual SQLite metadata endpoint, not an HA-03 database cutover.

## Fields, sources, retention and release basis

| Basic field | Purpose | Actual source and UNKNOWN rule | Retention | Processing basis / release condition |
| --- | --- | --- | --- | --- |
| Android OS/version, app version | Version-specific support/compatibility | Build/package APIs; null has bounded reason/status | Latest only, up to7 days | Owner/controller must document necessity, applicable jurisdiction and basis; not presumed consent |
| Connection type | Explain active connection failures | Default non-VPN network or unambiguous VPN underlay capabilities; ambiguous remains UNKNOWN | Same | Same necessity/basis assessment; notice and objection required |
| SIM operator | Distinguish subscription operator | Public TelephonyManager for default data SIM; no SIM/permission/service reason | Same | Separate necessity and local-law review; public activation blocked pending review |
| Registered network | Distinguish actual registered operator | Public network operator for same subscription; absent/ambiguous UNKNOWN | Same | Same separate review; never inferred from SIM or ASN |
| Actual transport/gateway/state, bounded error/time | Explain current transport outcome | ConnectionService/ConnectionTerminal, not preferred route; old error expires | Same | Necessity/proportionality and error-category review required |
| ASN/organization | Identify network-level compatibility | Local pinned DB-IP ASN database from fresh authenticated RU/NL1/NL2 AWG peer; TCP/MESH relay/service IP is not substituted | Same; full IP ephemeral, never stored in metadata | Network observation's lawful basis and objection handling must be documented; no external GeoIP service |

«For quality of service» is not a completed legal basis. Until this table's required decisions and
store disclosures are accepted, `BASIC_METADATA_APPROVED=false` in friends/release. Only a separate
debug application ID `.metadata` accepts `-PfcBasicMetadataCandidate=true` for qualification.
This is a compile-time release safeguard, not the removed user-facing enable switch.
Model/manufacturer, detailed geography, radio and readiness are outside automatic basic. No phone
number, IMEI, SSID/BSSID, cell IDs, app lists, messages, payloads, browsing, GPS or location/IP history.

## Durable initialization and migration

Before collecting, one synchronous preferences commit stores contract, processing state, positive
epoch/sequence and a random no-backup installation binding. Every upload reserves its sequence
synchronously before sampling. A commit failure immediately closes collection; a separate local
no-backup storage-fault marker attempts to preserve that refusal across restart. If both storage
mechanisms fail no software can claim a durable write: the client remains disabled in the process,
and storage recovery is a release acceptance item, not a fake successful revoke.

| Prior state | Transition |
| --- | --- |
| Proven fresh package install, no identity/metadata, firstInstall=lastUpdate | FRESH → NOTICE_PENDING; positive counters committed first |
| Legacy enabled=true with existing counters | LEGACY_ENABLED → NOTICE_PENDING; same epoch, never auto-extended |
| Legacy explicit disabled/refused | OFF, never enabled by migration/notice |
| revoke_pending | Preserve original epoch and pending revoke; no sample or resume before ACK |
| epoch0 with pending revoke, invalid counters or storage failure | STORAGE_FAULT; no sample |
| Old installation with no saved decision (including old Cancel/Back) | LEGACY_UNDECIDED → basic notice; absence is not fresh-install evidence or consent |
| Restored v2 preferences with missing/different no-backup binding | RESTORED_BLOCKED; no sample/epoch escape; existing pending revoke may finish |

Android backup remains disabled; restoration of arbitrary raw filesystem/Keystore clones is not
proved by the binding check. A normal app-data restore must not silently recover the notice as
authority for another installation. Storage/restore UI recovery and native platform tests must
be completed before public release. Clearing app data/uninstall is not a recommended recovery.

## Server, collector and console rollout (NOT EXECUTED)

**Deployment gate: CLOSED.** Installed-v1 SQLite has user_version=0 and seven metadata columns.
Request/read/retention never migrates it. V2 samples on that schema fail without changing its
schema. The disposable B fixture explicitly migrates to user_version=2 and nine columns; this is
not a production migration entrypoint. Installed A capture/import rejects it as unsupported.
Before deploying B API, any migration, collectors or console0016, qualify a separate versioned
HA contract with capture/restore of policy, revoke, replay floors and original expiry. The Android
public flag is not a server migration barrier. No accepted importer allowlist/pins are widened.

The candidate SQLite schema adds explicit processing_mode/policy_version columns; tombstones contain
no observations. Console migration0016 adds the same policy identity. Collectors pass these fields
without translating them into consent; basic queries ASN only, never city. Panel rejects basic
rows containing geography/extended fields, displays source/reason/age and distinguishes UNKNOWN
from not collected. Transition to basic must not reuse an earlier extended geographic projection.
Seven-day expiry is retained during projections/restore, not renewed from old bytes.

Deploy only after A completes and exact source/image bindings are renewed: qualified API/collector/
console first, then a new separately accepted signed client release. The current twelve-file A
overlays are immutable history, not this candidate's closure. Preserve database prestate and replay
floors; rollback to v1 source must first stop v2 admission/collection and use a reviewed migration,
not silently interpret automatic rows as opted-in extended data. No production rollback is executed
in this source task.

## Draft store disclosure, not a submitted declaration

For this candidate: basic OS/app/network/operator/transport/error and network ASN information,
linked through existing device identity, for technical support/compatibility; encrypted in transit;
latest observations up to7 days; no advertising/sale/third-party analytics, precise location or
browsing/message content added. Users can object in Privacy; offline deletion waits for delivery.
Minimal payload-free anti-replay floors last with device registration. Exact Google Play/other
store category mapping, legal basis and deletion/contact disclosures need owner review before
submission; no store form or public privacy-policy acceptance is claimed here.
