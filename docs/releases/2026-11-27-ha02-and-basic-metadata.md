# HA-02 continuation and separate basic metadata candidate

## 28 November final technical result — automatic VM application and B CI PASS

Final tested source is `c39d50963ffa80130003baa270874e4633a81976`, pushed and remote-verified on
`feature/device-technical-metadata-20261115`; main remains `da94566acb770dc758a1e057f02bfef784585a75`.
The following documentation-only checkpoint does not alter those source/image bindings.

| Exact-source workflow | Result |
| --- | --- |
| Client46164967375, Android job141040385762 | SUCCESS; API35/27 lifecycle, API35/27/28/31 routing, ARM64 build and payload verification reached and passed |
| phase046164967303 | SUCCESS |
| Linux46164967335 | SUCCESS |
| readiness46164967382 | SUCCESS |

Independent downloaded-artifact readback (not recovery-kit verification):
- Routing15272781460 ZIP SHA256 `ca6455cbd969d1407ceaf805a5ca7921f233da8ae0359eb7dc94c7598e31912e`.
  Each API has10 passing cases,75 positive probes,3 explicit owned-TUN deny probes,68 synthetic
  DIRECT queries and empty cleanup failures. API35/27/28/31 elapsed177.526/255.526/254.236/164.164s;
  maximum positive DNS4181/4259/40/574ms, all below the unchanged8s contract. No public-name
  interception remains. These routing tests use the documented substitute MESH carrier, not MESH wire.
- ARM64 artifact15272671873 ZIP SHA256 `e65c87438039f1f4d4477586dc9bc0c9505d29da7f2af810c8591667ac230e9c`.
  APK `bf6d1ed957c185007c38e26c4789155fa7c5d0b1307b53061478cbee41bd1319`, package
  `com.familyconnect.app.friends`,126 /`0.1.18-beta126`, exact ABI `arm64-v8a`, unsigned. Separate reader
  validates source tree, restricted native bytes/producer/patch and normal-native assets, and confirms
  the missing signature using apksigner. Its first invocation's JAVA_NOT_ON_PATH/status127 is retained;
  supplying the explicit prepared JDK path resolves that local tool failure, not an APK failure.
  This is build/payload acceptance, not physical ARM64 runtime, product signing or production upgrade.

The separate metadata-enabled candidate remains `com.familyconnect.app.metadata`,126 /
`0.1.18-beta126-basic-candidate`, x86_64/debug, APK
`fca1edd8926ad17fa3255859ed1267bf8cc8274fcc2bcca899d1e4421f2a50d1`, test APK
`7871d9aa2f88adf7f90e95bd1d79fc9dfdbc9d39683d2f0057d72ee4065e177a` (rebuiltc3585681;
client sources unchanged throughc39d5096). Its authenticated endpoint→collector→panel and real
IPv4/IPv6 VPN fault/revoke/late-floor acceptance are described below. Public basic remains false;
no B schema/server/client installation or public signing occurs. Original API28 timeout and API31
ENETUNREACH first causes remain unproved; repaired fixture side effects and new PASS do not erase them.

A application coordinator/fixture source71b2f367 is unchanged in this final source closure. It
automatically restores the marked VM's pinned PG→NEW native support authority/IPC→console/publisher→
authentication/pages/collectors/timers, with actual independent readback. Common-origin interruption
to verified application:101.661554s normal,117.515979s accepted-effect SIGKILL/new-controller,
133.039017s next normal reboot. Same-boot Docker domain capture/release returns the app without a
new reboot or inherited capture lease. External business mappings, historical markers and exact
accepted receipts remain preserved. The lab's host-network/loopback topology is an explicit delta
from production, not an exact production network acceptance. Original VM disk and local dependencies
remain; all owned active lab restrictions/fixtures are removed and the VM is shut down normally.

**Single main engineering NEXT:** qualify the explicit offline enrollment and bounded recovery of
the14 neighboring workloads in the selected fresh shared runtime, including retained business-data
mappings, exact configuration/dependencies and bounded runtime-layer retention. The impact decision
and FC measurements exist; the host-wide installation packet is NOT yet installable/qualified.
No production stop/reboot, neighbor operation, AuthZ install, working-vault replacement or owner-app
replacement occurred, and expanded production permission is not requested here.

No coherent RU/NL1/NL2/OWNER encrypted kit, independent kit verification or linked fleet resume was
performed. HA-02 remains open. External custody, source-host-free current/post-ACK restore, production
reboot startup and FLEET-PRODUCTION-ONBOARDING-1 remain separate open acceptances. Mandatory product
result stays: «Подготовил VPS → указал IP, доступ и роли → запустил ввод → получил проверенный активный узел».

## Historical28 November — scoped fixture native acceptance

Sourcec39d50963ffa80130003baa270874e4633a81976 is pushed and remote-verified. Disposable API31 on
NVIDIA/KVM/emulator37.3.10 passes all10 routing cases207.852s and both visual runs. Its independent
receipt reader verifies75 positive samples,3 explicitly expected owned-TUN denials, same Beta
UID10148 across39 samples/27 DIRECT paths and68 DIRECT DNS requests with zero public-name
interceptions. This source also passes the focused API28 service→pending selection→resume/reconnect
case24.55s: same Beta UID10070 DIRECT DNS2/15/8/5ms and VPN26ms. Assertions, UID and8s contract stay
unchanged. No private-DNS/external DNS/ARM64 acceptance follows from the controlled fixture.

Guest DNS settings and owned rules are independently read back after cleanup. Own emulators and
VM are stopped; no application VPN or fixture process remains. Original AVDs/VM disk and failed
records remain; API31's final disposable AVD is privately archived before releasing temporary RAM
storage. The local exit139 and CI refusal are distinct, preserved failures. This PASS alone does not
prove that the repaired broad-DNS side effect caused either historical timeout or CI ENETUNREACH.
Exact-source Client46164967375, phase046164967303, Linux46164967335 and readiness46164967382 are
the final CI gate; their later final outcomes are recorded above, not inferred from local acceptance.

Separate offline source readback confirms all473 manifest-pinned support helper files match
8b9355db6a114e13f53d3d7298060057acb06da8. The small application evidence tar deliberately does not
contain every binary/image/runtime dependency: an all-files reader reports incomplete coverage,
retained as `application-offline-source-readback.json`. It is neither a distributable installation
package nor a recovery kit. Exact VM source/config/archive bindings and live independent IPC checks
remain the application component proof; the VM and original local dependencies are preserved.

## 28 November — exact API28 PASS, distinct API31 failure and bounded follow-up

Sourcec358568150f8d31fa94b54c21d0a23825fa1aee2 is pushed/remote-verified. Phase046157393690,
Linux46157393731 and readiness46157393684 SUCCESS. Client46157393694 FAILS API31, job141017072515;
preceding API35/27 transport/lifecycle and API35/27/28 routing succeed. ARM64/restricted build stages
are skipped, not qualified. API28 local exact-source10-case routing and both visuals pass278.319s.
The independent receipt reader retains3 intentional owned-TUN deny probes rather than treating every
probe as positive; its initial overbroad positive-only assertion is preserved as a reader refusal.

API31 routing artifact15270382158 is downloaded and independently SHA256-checked:
8e9473eb9bb519a039c3bc3c37350667262d437a5b0b07684ef9162cc291bf2c.
The same Alpha/Beta UIDs fail native VPN and DIRECT traffic. netd reports physical-resolver
ENETUNREACH and transient tun0/interface-rule failures; lastanr records no ANR. These observations
do not establish the first cause or explain historical API28's8001ms timeout. A local API31 targeted
service method passes19.711s. The subsequent full diagnostic run loses emulator37.2 with exit139
and GLES context failures; instrumentation/failed DNS cleanup receipts remain retained. A cold
disposable-emulator recovery restores the saved null private-DNS setting and verifies no old rules.
This host emulator failure is distinct from CI's live resolver/interface failure.

The probe now atomically publishes complete receipts and records bounded errno/category, routes
and link addresses; failure capture includes kernel rules/interfaces/routes. No deadline, assertion,
UID or ordinary InetAddress path is relaxed. The prior broad fixture redirected public NetworkMonitor
queries as well as synthetic names (58 validation queries in the failed CI artifact). That concrete
side effect is removed: only UDP queries with the `.routing.test` wire suffix are redirected;
public names and TCP DNS retain their destination. A TCP-only guest cannot obtain a fallback PASS.
12 focused wire/scope/cleanup/diagnostic tests pass. This is not a proven root-cause fix for API31.
Updated-source native/full Client results are recorded separately when complete.

Privatec3585681 candidate remains code126 /0.1.18-beta126-basic-candidate /
com.familyconnect.app.metadata /x86_64/debug. Application APK fca1edd8926ad17fa3255859ed1267bf8cc8274fcc2bcca899d1e4421f2a50d1
is identical to the actual metadata traffic-qualified bytes; rebuilt instrumentation
7871d9aa2f88adf7f90e95bd1d79fc9dfdbc9d39683d2f0057d72ee4065e177a.
Routing probe-only changes do not represent a new public application version. No ARM64/upgrade,
B-schema deployment, legal/store approval or source-host-free kit verification follows.

Independent host readback additionally confirms all4 phase receipts completed before the VM
coordinator SIGKILL are byte-identical afterward. A's automatic application/normal reboot budget
remains101.661554/117.515979/133.039017s. The host-wide14-neighbor offline enrollment/retention
package remains the next A engineering gate; no production stop/reboot/scope expansion is requested.

## Historical28 November interim — controlled DIRECT resolver qualification

Private `api35-routing-current` preserves the local10-case run with DIRECT DNS failures and
no ANR. `api35-direct-dns-packet` proves that the same Beta UID10228, outside VPN on net100/wlan0,
receives NXDOMAIN replies to both A/AAAA example.com queries from10.0.2.3 (94ms); HTTPS to the
literal-IP local TLS fixture is independent. This is a concrete external fixture dependency,
not evidence explaining the original API28 timeout or earlier CI focus-event ANR.

The disposable-only routing harness now supplies UDP/TCP DIRECT DNS with unique nonce names,
198.18.0.1/fd79:fc::2 answers distinct from VPN198.19.1.1/fd79:fc::1, and mandatory positive assertions.
The actual independent UID still calls InetAddress with its original8s deadline. Guest private-DNS
prestate, owned DNAT rules/counters, response records and cleanup receipts are retained; host and
production resolvers are untouched. VPN fixture's existing non-routing health-query behavior is
preserved. First setup's missing protocol refusal is retained, with successful own cleanup; the
protocol-scoped version passes10 API35 routing cases plus both visual runs and empty cleanup failures.
11 narrow wire/cleanup/diagnostic checks pass. Exact final-source API28 and full Client remain pending.
CI now uploads the failure-time stacks and DNS receipts, not just early transport logs.

Source71b2f367 phase046154354796 SUCCESS. Source36efdcff Linux46155433237 SUCCESS and readiness
46155433181 SUCCESS; its phase0/Client are not yet final at this checkpoint. No production changes.
The A evidence-only package (not a recovery kit) SHA256
ef3275cfb557f2e4360d6e8494a977561e4334d3c434a4e38bacf25b5c454713 was independently compared with
the VM bytes. A final separate reader confirms native support/sealed business, login/pages/timers
and no inherited capture lease before the owned VM's normal shutdown. No business/history GC.

## Historical28 November interim — metadata faults with actual VPN traffic

A application source71b2f367511d769f5d2d12e34e2cfb90d8e7b092 is pushed and remote-verified.
B rebuilt private candidate is `com.familyconnect.app.metadata`, code126,
`0.1.18-beta126-basic-candidate`, x86_64 debug. APK SHA256
fca1edd8926ad17fa3255859ed1267bf8cc8274fcc2bcca899d1e4421f2a50d1;
final instrumentation APK e5d59c230c305a8527c2c161eea1017e24ccddd97575c1cd4223010604851b0b.
The final native test passes and owns no remaining VPN/routing fixture restriction. The separate
collector/panel readback uses archive d2740e927482539305508ac8e2bba1f42a9f7db507c1c3bb2fe44fdb44b96cd6
and collector cecc0f9ee2fb21734e223c95f9ef282036e21fbcf43f8de09a5be084ed013037.

Separate B synthetic API35/NVIDIA/KVM qualification now holds a real AWG tunnel throughout accepted
authenticated sample, unavailable endpoint,429,500, offline revoke, restored delivery and an explicitly
authenticated late old-epoch sample. Each phase completes at least6 nonce-matching IPv4/IPv6 UDP
packets with no traffic error/reconnect. The existing Access/metadata endpoint validates identity;
final payload stays revoked/empty at epoch2. The pinned collector reads captured bytes into a NEW
separate PG17 cluster and the real panel fragment; original expiry/basic policy/revoke floor and
late-sample refusal pass. A's existing application PG/SQLite schemas are not modified.

The source-only fixture can proxy only to an explicit host-loopback endpoint. Physical-interface
redirection protects initial synthetic enrollment; no owner identity/working application/production
endpoint is used. Scheduler advancement is a test seam between failure cases, not relaxed product
backoff. The public flag remains false.47 focused protocol/diagnostic checks pass; test-side cleanup
retains the first exception and clears owned VPN/profile state. Original build ABI-selection/offline
dependency and test-variable compile failures, emulator capacity refusal and initial B-PG-not-ready
connection failure remain separate evidence, not unexplained successful repeats.

API28 historical cause remains unproven. Client46151784966 on diagnostic sourcea03f2400 fails BEFORE
API28 at API35 `AppVpnRejectedPolicyTest.invalidIncludeThenAllDisconnectConnectWithoutRestart`:
FocusEvent(hasFocus=true) waits60,013ms in AppVpnActivity. Nine preceding routing cases passed; prior
transport/system-handover XML has no failure. This is not a carrier/permission/DNS diagnosis.
Artifacts independently retained: routing15266308202 SHA256e8826708503ab8dae126c293f1dbec2db297b01931199f972773e1bb47b949e3;
diagnostics15267261108 SHA2560467dd629dcc89e0849dd4c1edeb16d0724fefec9ee6f7776b7ed7eec02a965f;
debug15266927020 SHA256ef2dc5b489994ce67b31ea549a7eaf656bc63854843380be0d1e5205037f44af.
Those early logs do not contain the later ANR stack. The harness now captures bounded lastanr,
activity/input/connectivity/logcat at the actual routing refusal before cleanup, preserving the first
exception. API28/API31/final ARM64/full Client remain unaccepted pending that exact-source gate.
Neither artifact verification nor local traffic qualification is independent recovery-kit verification.

## 28 November — whole-application VM recovery, source-only

The concrete marked-VM APPLICATION adapter now runs automatically after the accepted fresh-runtime
dispatcher. Exact offline images18cfe3ef/3af9fbf9/35158514, original external PG/SQLite/aliases/support
business paths, NEW accepted support authority/generation, independent native IPC, authenticated
existing pages and normal automatic collector/timer cycles are verified. See the finite mapping and
impact package in `docs/operators/docker-initial-transition.md`; production topology/secrets are not
silently replaced by the laboratory loopback configuration.

| VM operation/evidence | Result |
| --- | --- |
| boot2028fd2d, operationaa1ae58290d14c9ff601bfe7714f3792 | initial normal callback EXIT1 retained; actual effect read-only reconciliation by a new process completes, no effect replay; NOT an automatic first-attempt PASS |
| boot6d07070f, offline manifestcb6f3cb45b47bf9d1eb45836a6a3515946af4eefaa92fd0b07fb8b841b6808fa | automatic application + independent reader PASS,101.661553823s from common host interruption origin |
| bootfafb4c16, SIGKILL controller1391 after accepted console | new controller verifies previous phase receipts, no inherited capture lease;117.515979201s to independent application PASS |
| same-boot application executor cycle | all three domains empty/frozen, start403, exact own release, PG/native data and authenticated application return; not stopped-support/common capture |
| subsequent boot3c480ac5, operation7cc935da57af8f0fe4295624f87cc6a7 | automatic NEW support recovery and full application PASS,133.039016565s including independent reader |

33 selected coordinator/runtime tests pass. The fixture previously treated a changed service start
timestamp plus its still-old Result=success as completion; a deterministic regression now requires
inactive/success/exit0 before accepting the cycle. The first VM callback's exact stderr was not
retained, so this defect is not presented as a proven historical exception. New bounded category
receipts retain subsequent failures. Earlier baseline permissions, LXMF, synthetic-store, expiry,
stale socket, unit-accounting and missing subscription-feed refusals remain; correction used a NEW
lab prestate with the old accepted plans/data retained. No production support reinstall occurred.
The independent-reader initial configuration-key mistake is retained separately; corrected reader
compares preserved SQLite logical bytes/aliases and decrypts the known sealed synthetic marker via
read-only SQLite, without emitting the key or payload.

Production installer/host-wide14-neighbor enrollment/retention is still NOT qualified; no shared
OWNER change, reboot, secret rotation or production schema change. Main A NEXT is that finite
package, not another hot-transition census. No common RU/NL/OWNER encrypted kit, independent kit
verification or linked fleet resume is claimed. HA-02/custody/source-host-free restore/production
panel reboot-startup/onboarding retain their separate open gates.

## 28 November continuation from82acde38 — application coordinator checkpoint

### API28 diagnostic source, not a historical-cause claim

The existing probe now records its own UID-visible active network/netId, LinkProperties DNS servers,
interface and private-DNS status before/after `InetAddress.getAllByName("example.com")`. The external
Future deadline remains8s and all route/DNS assertions remain. No application, VPN policy, resolver,
public approval flag or basic UX change. The original15263598062 artifact remains unchanged.

One disposable API28/NVIDIA hardware run of `rejectedIncludeRecoversThroughScreenServiceAndTraffic`
passes26.022s. Beta keeps UID10070: VPN net102 returns the fixture answer in32/39ms; excluded Beta
uses net101/wlan0, DNS10.0.2.3, opportunistic private DNS, and returns DIRECT in73/7/10ms across the
policy/reconnect observations. Packet capture retains bidirectional TCP853: this local direct DNS
path is DoT, not the literal-IP HTTPS assertion. The old CI failure lacks equivalent observations,
so its root cause is still unknown. This is not retry-until-pass or metadata-fault traffic acceptance.
The initial AVD start refused insufficient space; its own retained failed-VM disk was moved with
identical before/after SHA256, not deleted, to allow one hardware emulator. Public artifacts unchanged.
The full Client workflow on this diagnostic source is required; no ARM64/API31 acceptance is inferred.

Local/remote feature HEAD matched82acde381e7ec9b6d533ed8ed109ba23e743a7d1; main remains
da94566acb770dc758a1e057f02bfef784585a75. No later changes were discarded. New source-only
application coordinator runs six bounded, pinned phases beneath the selected runtime operation.
Readback after a lost response reconciles the accepted effect without re-execution; absent/changed
effects refuse and preserve the original failure. Completed repeats read independently, never
recover a capture lease. Replacement persistent directories and incomplete normal/collector status
refuse. A timed-out callback kills its own process group; stderr/payload are not emitted.
32 focused checks pass (application coordinator plus accepted runtime tests). The initial added test
syntax error is retained separately from the corrected run. Exact-source CI follows the source push.
This is a component checkpoint, not an application VM acceptance, kit or production installation.

Concrete VM integration uses real accepted support archive and native startup/generation/IPC,
not a supplied support hash. Bootstrap permission/dependency/fixture refusals are retained privately;
no retry of the terminal short-budget probe is accepted. A new operation uses the accepted bounded
support budget. The final automatic application cycle, independent readback and single-origin downtime
measurement are still pending. No business rollback, working vault, owner application or shared Docker
change. The current PLAN no longer describes already accepted authenticated synthetic upload as absent.

## 28 November continuation from b3d66cb5 — runtime checkpoint

### Exact-source CI, native handover and candidate receipt

Source changes are pushed normally in the existing feature branch:1ca5faef (cold interlock),
c7afd5fe (draw-driven basic UX and handover),8e215349 (VM replacement/domain cycle),
e1c2a578d290b03097d9c61128c256bc751cf068 (authenticated pipeline and Android synchronization),
and6dcafa7b1eef2d9bacd1a3cec4c182284bbef84e (per-boot dispatcher/PG VM qualification).
No Android/carrier source changes occur between e1c2a578 and6dcafa7b. Main remainsda94566a.

| Exact source | Workflow | Result |
| --- | --- | --- |
| e1c2a578 | phase046142616329 | SUCCESS |
| e1c2a578 | Linux46142616254 | SUCCESS |
| e1c2a578 | readiness46142616237 | SUCCESS |
| e1c2a578 | Client46142616256, Android job140971754017 | FAILURE, API28 routing DNS; API35/27 native phases succeeded |
| a978197e docs | phase046143218759 | SUCCESS |
|6dcafa7b | readiness46146531623 | SUCCESS |
|6dcafa7b | phase046146531702 (full pytest + isolated failover) | SUCCESS |
|6dcafa7b | Linux46146531636 | SUCCESS |

Independently downloaded/hashed artifact15264220929
SHA25604be68abbf7e2bc0a29520f62066305b8e29443206555856eccd6b556634c409
contains exact-source native XML: both VpnHandoverRuntimeTest cases (fresh/prior test APK and active
application AWG handover) and AutoRuntimeTest cancellation/revoke/cleanup PASS on API35 and API27.
That closes those current scenarios, **not the original missing-dialog cause**. The earlier c7afd5fe
lint refusal and original46090897516 artifacts remain history; no unchanged retry is called a fix.

The same workflow fails on API28 in `serviceConnectPendingAndResumeUseDifferentSnapshots` and
`rejectedIncludeRecoversThroughScreenServiceAndTraffic`: the separate Beta UID has no VPN capability,
valid DIRECT IPv4 TLS response, but `InetAddress.getAllByName("example.com")` times out at8001ms.
The fixture configures emulator DNS1.1.1.1; evidence does not distinguish Android resolver, network
selection, forwarding or upstream failure. Do not claim a provider/root cause or weaken the DNS
assertion. Routing artifact15263598062
SHA25611ac6d24e9fdbf770d602509b6e37ccd902181c1af0cf34e2a50ba8fb654ae24
preserves both failures and the other routing receipts. API31 and final ARM64 build stages did not
run. These are CI-artifact checks, **not independent verification of a recovery kit**.

Current private APK identity remains `com.familyconnect.app.metadata`,126,
`0.1.18-beta126-basic-candidate`,x86_64/debug. Main APK
SHA256a2e9979306a1b2413805d6e6e8ba7ee2a124201870ed115383657b4334ebf7a0;
current instrumentation APK7c4ad51b1ac6a0ee2b5773b83ae281cafca0932b95c59660e06aa7b519953ef2.
They are retained in the private `candidate-e1c2a578` directory, not distributed or installed on the
owner's phone. Public flag remains false. Local NVIDIA/API35 basic-enabled UI and authenticated
sample/revoke→collector→panel checks are distinct from public-disabled CI. Real VPN traffic during
metadata success/unavailability/rate-limit/offline-revoke, physical ARM64 and installed-client upgrade
remain unaccepted. The new B server schema still requires its own HA capture/restore contract.

### Fresh-root boot dispatcher and persistent PG follow-up

`control/docker_boot.py` separates immutable boot preparation from policy/runtime dispatch. Every
kernel gets a new operation and EMPTY Docker data-root; images and container definitions are loaded
through supported APIs, business binds remain outside runtime metadata. The dispatcher never
inherits a capture lease, never reopens old Docker/containerd task roots, and never replays unknown
effects. This is an executable runtime component, **not the application boot coordinator**.

Source dispatcher SHA2568304498c91cb45cf6a25afc5e4e39e5a3599d5a93b4d68562e63403ec3eb96d4;
guest recovery readerb22c344c702f739e5e962b1e2c5dbef3eeb9e18b7f56ddde74df52d4e97c256c.
The pinned runtime capsule and corrected recovery-reader capsule are separate; the original failed
capsule/blueprint/operation are retained, not edited to accept later source.21 focused tests pass.

| Evidence | Actual result |
| --- | --- |
| First dispatcher boot | e2e1c25d-d5f2-4d84-8f2e-95d16c8fdcbe; operation3a67fcc59e5626b94804de138ad9d437; new mandatory runtime, PG via supported API |
| Next ordinary reboot | 4b80fb82-615f-4651-a2b5-729576c47377; operation07007fa57fcee159d2c629e2aab8f474; DIFFERENT empty runtime root, same business bind/value |
| PG image | sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73, PostgreSQL17.11 |
| Runtime timing |16.716286s then15.824622s after guest boot, NRestarts0 |
| PG recovery timing |14.325467982s for first-controller reconciliation;32.749057068s for subsequent image load/enrollment/readback; not total application downtime |
| Replacement controller | actual accepted create then SIGKILL137 and a separate accepted create/TimeoutError; replacement exits0, exact ID/config readback, no repeated effect/lease adoption |
| Independent runtime reader | `docker_boot_verify.py`; exact full cgroup, pinned policy/config/source, different roots, preserved PG value, unchanged earlier operation, all legacy units inactive |
| Reader receipt SHA256 |44d7d397ca3c6398908d9d0867ac519d844241d2c901bf2f74b6c55bc073b78e |
| Immutable lab records archive SHA256 |3c45350c2b82c8b42f0112686a5f9d2359626d2ad26deba3ba590023c4044eb1; excludes business/runtime data; not a kit |

Initial dispatcher startup exposed a real orchestration defect: policy and runtime both tried the
nonblocking prepare lock after Type=simple activation. Preserve `fresh-boot-first-refusal.log`;
only the prepare unit now writes, dispatchers verify its completed receipt. The separate PG helper
originally ran SQL before PG startup readiness; retain that exit2 and native PG startup log. The
corrected reader uses bounded pg_isready before SQL. A verifier initially compared a short Docker
ID to a full physical cgroup and refused; `--no-trunc` corrects the input, not the exact assertion.
SSH startup connection failures are retained and are not counted as recovery success.

All changes remain source-only/disposable-VM only. No production daemon, boot configuration,
neighbor, data, vault or installed A/B binding changes. The VM is normally powered off after
readback, retaining its disk and interlocks. **Next:** fresh support operation/authority/generation
and independent IPC, then exact-image console/publisher, login/pages and ordinary collectors/timers
within this boot path. Full application interruption/recovery budget and whole-host/session/14-neighbor
impact packet are not accepted. No production scope extension requested; no common kit/linked resume.

### Subsequent boot refusal and exact remaining A integration

After the accepted runtime/domain cycle, a normal `systemctl reboot` was issued **only in the
marked disposable VM**. New boot51583f83-9253-41ee-b032-0c3086310fff refuses the old operation
9fd9171a01717f98f6c1cc73f51ea043 with COLD_NEW_OPERATION_REQUIRED. The runtime exits1, both old
and new sockets are absent; legacy Docker/service/socket/containerd remain inactive. No old lease
is adopted and no terminal rerun is attempted. Independent bounded readback SHA256
80b8083d18138ed5784613a3bae265678f1905b0f6133200868f97118828f9a8 retains the original exception
separately from Ubuntu apport's secondary missing `-m` executable-path diagnostic. Both are kept.

This is a concrete normal-reboot integration failure, not a completed application recovery. A
separate durable boot coordinator must create a fresh operation from accepted enrollment, preserve
the approved data-root/business volumes, establish the new runtime domain, issue new support
authority/mailbox generation via the accepted procedure, independently read IPC, then start the
exact-image console/publisher and normal collectors. Merely creating the runtime directory or
replaying completed Resume.run is not this coordinator. Support/IPC, authenticated console pages,
full application recovery times and the complete host/session/14-neighbor impact packet remain
unqualified. No production scope expansion is requested. Initial transition is implemented and
runtime-partially-qualified, not full acceptance; the common encrypted kit remains absent.

The pre-reboot private archive also contains live disposable runtime data; it is retained only as
lab evidence, NOT an atomic snapshot or recovery kit. No production secrets/data were copied into
the VM. Read-only inspection confirms the accepted working console/publisher image IDs and command/
mount structure for subsequent fixture work; container health is not relabeled as a new user-service
baseline. No production changes or holds occurred. Own emulator exits normally after verified
NVIDIA/KVM tests, no fixture NAT chains remain; VM is powered off, with its interlocks and refusal
preserved on disk. No normal application baseline is claimed for that stopped VM.

### Authenticated B pipeline and bounded Android synchronization

Candidate-only `BasicMetadataUploadRuntimeTest` and `basic_metadata_android.py` use real Android
identity activation, challenge/signature checks and TLS hostname verification against a private
synthetic endpoint. No production identity or server is used. An actual automatic basic sample and
revoke succeed; no AUTH_OR_CONTRACT_REFUSED is counted as upload. The fixture retains endpoint
receipts and exact SQLite sample/revoke snapshots. `basic_metadata_projection.py` runs the actual
SSH collector in the disposable VM with archive SHA256
d2740e927482539305508ac8e2bba1f42a9f7db507c1c3bb2fe44fdb44b96cd6 and collector SHA256
cecc0f9ee2fb21734e223c95f9ef282036e21fbcf43f8de09a5be084ed013037. Separate PG17.11 and the real
panel template retain exact observations/original expiry, source/UNKNOWN, automatic_basic,
basic-2026-11-v1 and not_requested. Revoke empties payload; delayed sample explicitly refuses and
does not change the policy/counter floor. No extended profile/city/geography appears. The rendered
fragment is not acceptance of a recovered application's login/pages or real VPN traffic.
Private projection receipt SHA256fa1ac2edc028503bd48b0f8d7f59818590ffda9e13ef9f04d0337831d5e135f7.

Preserved fixture errors: first DNAT command omitted `-p tcp`; corrected exact command rather than
retrying until success. The first projection run treated the expected delayed-sample SnapshotError
as a fixture error; its DB is retained separately, and the corrected fixture requires that explicit
refusal and verifies unchanged data. Synthetic keys, identities, observations, DBs and TLS material
are private, not Git artifacts. Cleanup receipts contain no failures; the candidate is stopped
before removing its exact emulator-only NAT chain. Working vault/production data are untouched.

Client c7afd5fe run46139803419/job140963023401 fails lint before native tests:
UnspecifiedRegisterReceiverFlag in the API<33 helper branch. Retained artifact15261885415 SHA256
53aefd693239857ad913a5afa77c1f6deb3b09ca9a2ad39a2631260256177ed5 is independently checked.
ContextCompat registration now declares RECEIVER_EXPORTED across supported versions. Local lint,
unit/build checks pass; the original failure is not explained by rerunning unchanged CI.

Additional real API35 evidence:12:47:03.806 guest time InputDispatcher rejects a gesture to
ActivityRecordInputSink with NO_INPUT_CHANNEL; injection still returns success and the dialog stays
visible. The helper now synchronizes accessibility idle before reading button bounds, retains the
original15-second bound, and still requires the nonce-matched RESULT_OK and destroyed activity.
On failure it closes only the test activity; cleanup errors do not replace the primary assertion.
Fresh/default and previously allowed test-APK system dialogs pass after this change. Historical
46090897516 had no system roots in its retained trace; its root cause is still not established by
this different local failure. Active-application VPN handover/Auto/full Client remain required.

The first post-emulator-restart UI group also preserves a failure: its five-second notice check
expired before the manifest activity's first Displayed event (+5.545s). First launch now waits for
Instrumentation's actual activity launch; reentry separately waits for RESUMED before checking the
notice, without increasing notice timeout. Four native UI/system cases pass (8.653s) and69 focused
Python contract/release checks pass. The separate emulator exit139/null GL context log is retained;
the next run still verifies NVIDIA hardware rendering and KVM, never a software fallback.

Main private APK remains `.metadata`,126/0.1.18-beta126-basic-candidate, x86_64/debug,
SHA256a2e9979306a1b2413805d6e6e8ba7ee2a124201870ed115383657b4334ebf7a0; production Java bytes
are unchanged from c7afd5fe. Final instrumentation SHA256
7c4ad51b1ac6a0ee2b5773b83ae281cafca0932b95c59660e06aa7b519953ef2;
the final rebuilt UI/system group also passes9.831s after the cleanup-error preservation change.
Authenticated fixture's executed instrumentation SHA256
b6a6b15f6884abe0ad05542cf50e70a63019d6d50bf7e054301fc91558a095c0 has identical upload-test and
production-client source; its later unrelated handover cleanup is not relabeled as executed then.
No ARM64,
production identity/signing upgrade, VPN fault-traffic acceptance, public release or B schema
installation is claimed. B's HA-schema capture/restore and processing-basis/store gates stay closed.
Exact c7afd5fe phase046139803389 and Linux46139803340 succeed; Client fails as retained above.
New exact-source full Client results remain mandatory. No production installation or wider scope.

### Replacement controller and ordinary enrolled-domain cycle

Executable `tests/fixtures/docker_cold_reconcile.py` runs against the same disposable VM operation
9fd9171a01717f98f6c1cc73f51ea043. An actual Docker create completes before SIGKILL (exit137);
a new process reconciles its exact container/image/label/resource/parent evidence and the completed
repeat does not issue another create. A separate create deliberately loses its reply (exit1,
SYNTHETIC_RESPONSE_LOST_AFTER_CREATE); a replacement process preserves that first failure record
and reconciles the actual effect. Neither returns the deceased controller's capture lease.

The ordinary enrolled-domain cycle uses a fresh physical lease without another reboot. AuthZ
closes admission, the graceful writer exits0, the entire domain drains and freezes, start is403,
files remain unchanged, the same lease checks continuously, release is idempotent and the writer
starts normally afterward. Private `replacement-and-cycle.log` and guest operation receipts retain
all exits and exact bindings. This qualifies only executor-domain composition, NOT OWNER PG/SQLite,
support, a coherent kit or whole-application recovery. No own domain hold remains. The previously
reported VM core hash is unchanged; the later error-record defensive patch remains unit-only.

Whole-application support/IPC recovery, console/publisher user checks, subsequent reboot ordering,
boot-interruption qualification and measured full-host impact packet remain the single A NEXT.
No production daemon, application, boot configuration or wider scope was changed.

Local/remote entryb3d66cb59c92c9ad1a60a06f27232e8593be935b matched; no reset or installation.
New A sources: durable `control/docker_cold.py`, lazy pre-daemon AuthZ activation wrapper,
guest-only `tests/fixtures/docker_cold_guest.py` and regression tests. New-controller reconciliation
does not replay an unknown effect or adopt a capture lease; atomic records retain first failures.
Eight isolated journal/controller tests pass, including actual SIGKILL after a published effect
and failure-record I/O preserving the original exception. The latter defensive error-record change
is unit-qualified after the VM run, not retroactively included in its executed source closure.

Private QEMU/KVM Ubuntu26.04 base SHA256
7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9;
Engine29.1.3 executable8f1c19d27e182ce6c82ddfd900d596195b0fd9d6740a9ff1ccac584e04355cb0.
Image transfer80d175a2713f4e2b6c2f287a5368be1a249fe57a3041150358b0fa2ae37f10d3 contains the
accepted console3af9fbf9/publisher35158514 and disposable PG/Python images. Loading those images
is NOT restoring those applications.

Actual cold runtime operation9fd9171a01717f98f6c1cc73f51ea043:
oldboot392fb7de-7c4e-4b04-82ac-1cdb09fbf6b8 → b3f68919-fa73-457f-8fa6-5131ab4bd887.
Old handler callbacks enter before reboot; persisted unless-stopped containers/old data-root
are never reopened. New API denies unenrolled protected create, then starts a supported enrolled
container; independent readback confirms its physical root cgroup, systemd driver, pinned AuthZ,
exact sources and old-runtime inactivity. Runtime active10.404432s after boot; reader image/load/
enrollment stage29.343414288s. Application/support/IPC recovery is explicitly false, not measured.
Private independent runtime readback SHA256
91ef17db9cccee473739d3054471814a2135c903c146db2c255ef6139af532cd;
executed docker_cold.py5d495a6aa55f446ece5b2420c2b8492b948500288b0ba228e529d061659dce75.
This is neither independent kit verification nor whole-transition acceptance.
One local combined test run reports two207-container unit refusals (False/True); a targeted
diagnostic run subsequently passes22/22. The first trace was not retained beyond failing test
names, and the later success does not establish its cause or replace the exact-source CI gate.

Original lab failures are retained: missing docker-proxy with default proxy=true; vfs capacity
failure (full failed VM compressed and compared identical before reclaiming its uncompressed
copy); cgroupfs physical-parent mismatch in operation6ef2e419577ff094b7269a7a70b0c920, whose
first reason and internal disk snapshot remain. The corrected operation uses the actual installed
systemd driver, not an expanded accepted-parent allowlist. No shared production daemon, neighbor,
owner session, keys, data, boot units or gates were modified. No production holds or new baseline.

Remaining A gate: executable whole-application recovery with real support new authority/generation,
IPC and exact images/configuration, bounded VM fault/replacement matrix, normal capture/release,
future reboot order and measured host-wide impact packet. No installed adapter/common kit/
independent kit verification/linked resume or HA-02 acceptance. B changes are kept separate.

## B separate follow-up: displayed notice and permission-result boundary

New basic UX commits notice only after the visible, focused message view draws; successful commit
automatically schedules basic without a button. Close only dismisses, not consent or enablement.
Object/OFF, pending revoke, restore and storage-fault guards remain. API35/KVM renderer is actual
NVIDIA GTX1650Ti, not software. Native tests pass automatic reservation while the notice remains
visible, objection/reentry, oldOFF and drawn-notice commit failure. The earlier combined-case refusal
was isolated to the fixture retaining an activity across tests: completing that lifecycle makes
the combined sequence pass without enlarging its bounds. Initial failures/logs remain private.
Public flag is unchanged false. Rebuilt `.metadata`126/0.1.18-beta126-basic-candidate x86_64 debug
APK SHA256a2e9979306a1b2413805d6e6e8ba7ee2a124201870ed115383657b4334ebf7a0; this is neither
ARM64 physical-device nor production-identity/signature upgrade acceptance.

Original debug artifact15241842209 is downloaded and independently SHA256 checked:
b3ef806fb112e9f5f22e72178b18d04fc4c48119c5eb8b76097eef7193e4089a.
Its crash log is empty; the retained bounded app log starts after the failing handover began.
Suppressed teardown reports off vs cleanup-required; missing system roots do not prove why the
permission activity was not observed. Historical46090897516 root cause remains unproved.
New bounded diagnostics record appops/am status, package/UID, prepare-null/Intent, result/lifecycle,
VPN owner network and ControlOperations occupancy without credentials/profiles. An isolated repeat
demonstrates that injected touch alone can return while appops still says deny. The helper now
waits for a nonce-matched RESULT_OK and destruction of that permission activity, before returning.
Fresh/default and previously allowed test-APK cases pass with real system dialogs; the existing
15-second bound and permission assertion remain. Added active-application case is still pending
native/full Client qualification. No carrier change or historical-cause inference.

25 source release guards pass. New exact-source Client workflow is required; old native/source
PASS is not relabeled as new source. Authenticated synthetic upload/collector/panel and real VPN
traffic under endpoint faults remain open; no successful upload is inferred from an auth refusal.
No production schemas/writers/bindings, owner application, working vault or release flag changed.

## Historical entry and earlier checkpoints

Current entry: feature/device-technical-metadata-20261115, local/remote
8fa79a1307c1332d22560cb2145949402fab56a0; no newer change at entry. Earlier
fa27314589a8c1ce611913dedbaa7e4da421aa02 entry remains historical evidence below.
Main remains da94566acb770dc758a1e057f02bfef784585a75. Accepted installed components
and source-only Docker111866ae are not reinstalled. A has production priority;
B changes are separate source/candidate work, never a production binding change during A.

## Current follow-up —28 November (source-only)

### Current result and acceptance boundary

All changes below are source/isolated qualification, not a production installation. Accepted
console/publisher/collector/manual bindings, business data and the existing HA key are untouched.
No production gate/hold was acquired. Own disposable PG container/volume and emulator are cleaned
up; the emulator lock is released. There is no fresh production panel/MESH baseline assertion.

| Result | Exact evidence / limitation |
| --- | --- |
| A/B compatibility | 0dc11ad9 plus f3777381: installed-v1 frozen source aa9ca52f9d4a36bf0c0dc5740f81cc83cb8a6262a5aefbc1a7862b01abe87205, unchanged HA pins/importer; native PG17.11 import/business/replay passes. B schema2 migration is explicit and disposable-only; A refuses it. No implicit request/read ALTER. |
| Projection policy | Higher-counter v1 sample after basic refuses; valid v1 revoke clears payload while retaining basic mode/policy floor. Endpoint/collector/panel checks retain revoke, replay and original expiry semantics. |
| Carrier cancellation | 91641224 checks the OpenTCP context synchronously before enqueue, even while Reset is delayed. After an actual peer commit, the changed peer generation remains recorded and both sessions close; no false rollback or live unilateral authority. |
| Docker component | a72dfed5592ff5e36da4cf00811cd59c2454ef83, native46090457835 SUCCESS; real207 registered/17 running, setup15.10311823s, enrolled-domain acquisition0.489574299s. Original2s/4s policy bounds and death/hang assertions retained. |
| Initial transition | NOT QUALIFIED. af113b02 native46086314293 proves shim-owned FD/mmap/rename writes continue after dockerd/containerd retirement. Lab API return10.115281063s is not console/support or replacement-controller recovery. |
| B native subset | fcb25335d7a714be0dd9c23e734486702aff51c7, NVIDIA/KVM emulator: durable storage faults/process restart, restored binding, OFF/revoke, disclosure/Back/reentry, late ACK and public-disabled branch. Actual manifest launchers; no test skip. |
| B release/install | CLOSED: separate HA schema capture/restore contract, authenticated synthetic upload, VPN traffic independence, production-ID/signing-chain upgrade, per-field basis/store conditions remain unaccepted. BASIC_METADATA_APPROVED=false for friends/release. |
| Fleet result | No installed OWNER adapter, shared held interval, fresh stopped-support component, encrypted kit, independent kit verify or linked resume. HA-02 remains open. |

Independent reader verifies artifact15240514416, ZIP SHA256
42b6d47ec728e78c2a4be6e3e11e0c100be5f81531801a3b72bbc15b2031b2a3, all eight exact a72dfed5
source hashes against both Git and the unchanged current component closure, measured inventory,
normal/domain-loss/release/resume receipts and own-process cleanup. The component explicitly retains
initial_admission_coverage_proven=false. This is independent **CI artifact** verification, not a
recovery-kit verification. Prior fixture refusals and their artifacts remain below without inferred
historical causes or retry-until-PASS.

Final source CI: a72dfed5 Linux46090457807/phase046090457821 SUCCESS. fcb25335
Client46090897516 FAILURE; phase046090897840 SUCCESS, including both tests and failover jobs.
f3777381 phase046087459691/native-support46087459733 and a72dfed5 native46090457835 SUCCESS;
fcb25335 readiness46090897618 SUCCESS. A workflow on an earlier source is not relabeled as HEAD.

Final client failure is retained separately from the original carrier and candidate-only test
failures: job140811336327 passes carrier race/JVM/builds/lint and the new basic storage/UI cases.
The first recorded failing lifecycle case is AutoRuntimeTest's system VPN handover:
`System VPN confirmation not found: roots=441, system_roots=0, buttons=0, enabled=0,
interactive=true, locked=false`. Later failures report VPN remaining/operation ownership, including
the underlay observation's no-active-VPN precondition. Eleven failures are recorded; they are not
called eleven independently explained defects. Artifact15241932100 SHA256
a36d6fec2eff53d3f93e1cbd656fd5baf0d509afe2925d00455595a4e40c5238 is independently read and
preserved, along with the exact failed IDs. The dialog's original absence is not explained by the
passing local B tests or by unchanged carrier source. No unchanged rerun, timeout increase, skip or
unrelated VPN behavior patch is used. Full client acceptance remains blocked on that native gate;
Android8.1/9/12 and release-payload downstream stages did not run in this failed workflow.

Single next engineering step: executable **cold kernel-generation transition with boot-time Docker
interlock**, qualified in a disposable VM with replacement-controller recovery and exact installed
console/publisher configuration plus support runtime-directory/IPC. The old dispatch generation
must be unable to run, and persisted restart policy must not launch protected containers before
mandatory enrollment. The impact packet is not ready for production scope approval: all17 running
containers/14 excluded neighbors and, for this fallback, other host services would be affected;
their bounded application recovery/downtime is unqualified. No shared stop, reboot or AuthZ install
was attempted. External custody, source-host-free restore, panel reboot-startup and onboarding
remain separate acceptance items, not consequences of these component results.

### Historical qualification sequence within this iteration

Native inventory follow-up adds207 disposable containers,17 running, to the exact-Engine domain
fixture. It exercises the actual API rather than treating a fake207-row list as latency proof.
Normal setup budget becomes120s solely for206 additional container creates; policy2s/4s and fault
phase45s/<6s bounds remain unchanged. Final acquisition measurement/native CI is pending at commit.
This does not improve initial_admission_coverage_proven or authorize shared-runtime maintenance.
The first native207/17 run46088511450 fails with TimeoutExpired and clean own-process cleanup;
artifact15240022429/fbbc60b7ce0d3528a7c7e282ba049c00dcf5b529ed281ad22f6ab837833cfe11 is retained.
It does not produce a HELD/domain result. The vfs fixture copied the whole Python rootfs for all
206 rows, including190 never-started ones. Use a deterministic empty image only for those stopped
synthetic records, retain the real17 running containers, and record immutable setup milestones.
The120s outer bound and policy2s/4s remain unchanged. This fixture correction needs a new native
result; it is not proof that the historical timeout occurred in a particular API call.
42cbe406 native46089264309 fails after setup reaches201 rows in18.07s; artifact15240164406 SHA256
0e350420d0412a98ab7b19d974ba88b0a38bd2ea30eb5f4fd406dfc7e2ace796 retained. Exact daemon log records
two DELETE denials by the old failed policy after SIGHUP; the fixture previously ignored those
statuses and waited only on always-readable `/version`. Fix that proven setup defect: await a new
completion record from that same daemon after SIGHUP, require each DELETE204 and empty readback;
no replayed unknown mutation. Exact Moby docker-v29.1.3 source3ac93092 emits completion after
SetPlugins, whereas `/info` still uses the old config AuthorizationPlugins; it cannot be the
effective reload observer. A deterministic regression ignores the earlier completion record and
another proves a refused DELETE stops once. The artifact also retains an EMPTY_JSON_RESPONSE during
cleanup; its cause is not inferred. Full207-row count is now recorded before its assertion.

### Native B runtime and disclosure correction

ba25c054 client46088130879: carrier race, JVM, builds and lint PASS; full Android lifecycle gate
FAILS the new BasicMetadataUiRuntimeTest candidate-only `.metadata` assertion in ordinary `.pilot`.
Artifact15240886398 SHA2565341af88f6539dbb047c796988bb40d8f804efc60aec0546e63aeed3b2f33e80
retains the exact single failure (78 instrumentation cases). This is a test applicability defect,
not a reproduced transport failure. Replace the unconditional package assertion with the exact
flag/package relationship and real public-disabled checks: no notice, no sequence reservation or
network callback even after a stored notice. Candidate branch keeps its Back/reentry/upload-order
assertions; no Assume, skip or assertion deletion is used to claim native acceptance.
Local real NVIDIA/KVM qualification passes both public-disabled and candidate branches. The first
public-disabled attempt also exposed that `.pilot` declares MainActivity, not FriendsActivity;
the test now launches the actual manifest launcher instead of assuming the candidate's activity.
That ActivityNotFoundException is retained separately. The changed instrumentation is rebuilt and
rerun; it does not replace or update the owner's application. Final exact-source client CI follows.

The isolated x86_64 API35 emulator uses KVM and actual guest NVIDIA GTX1650Ti GLES, one emulator
under the shared qualification lock. Storage prepare3/verify1 pass in separate instrumentation
processes with an intervening force-stop; all eight before/after-publication fault states stay
closed on reopening. Existing native API4 tests pass. OldOFF/pending revoke, missing installation
binding, positive initialization and rejection of late sample ACK are exercised on real storage.

A synchronized native UI test waits for notice dismissal and the actual launcher before reentry.
The earlier APK then deterministically fails to show notice again; onPostResume instead of
onCreate-only scheduling fixes this. The final UI test passes: sequence1/NOTICE_PENDING before
and after Back; Understood persists the policy before sequence2, then the real consumer returns
local AUTH_OR_CONTRACT_REFUSED for absent test identity. Another callback respects backoff; VPN
status/health do not change. This does not establish authenticated backend upload or VPN traffic.
Earlier unsynchronized Home/reentry attempts failed on both builds and remain as test evidence,
not a claimed application cause. No timeout was increased or assertion dropped to obtain PASS.

Source-only client change; no owner application/data touched. Public BASIC_METADATA_APPROVED stays
false. Matching production application/signing upgrade, authenticated synthetic backend flow,
legal/store basis and a new HA schema contract remain separate release gates. Final-source APK
is rebound after this commit; ba569748/af113b02 APKs cannot prove the changed UI source.

### 28 November follow-up (source-only qualification)

Entry8fa79a1307c1332d22560cb2145949402fab56a0 equals remote feature SHA; no rollback/newer work lost.
Completed215c7fcb phase046080709385 and Linux46080709373 FAIL, including schema incompatibility;
phase0 failover has a separate build failure, not explained by the schema trace.61537b1f phase0
46081203525 also fails. Client46080709374 carrier failure remains an independent mandatory gate.
No original failure/artifact/UNKNOWN removed or classified as resolved by a retry.

Request/read/retention no longer ALTER the installed SQLite schema. Joint HA fixture loads exact
111866ae metadata source (SHA256 aa9ca52f9d4a36bf0c0dc5740f81cc83cb8a6262a5aefbc1a7862b01abe87205),
not the evolving B implementation; importer contracts/pins unchanged. Disposable B fixture makes
the migration explicit (user_version2, policy/mode columns), with negative A capture/import checks.
Its production installation remains closed until a separate versioned HA capture/restore contract
preserves policy/revoke/floors/expiry. Internal replay reports now include schema1, external validator
unchanged. Panel refuses higher-counter legacy samples after basic and keeps basic floor on revoke.
127 focused schema/protocol/capture/restore checks pass;12 PG-dependent checks skipped locally,
not claimed as native acceptance. Follow-up panel/full CI and carrier/transition/Android remain.
Source rollback only; no installed image, data, schema, key or gate was changed.
Native disposable PG17.11 qualification55/55 passes, including installed-v1 import and continued
business/replay operations; panel34/34 passes including both higher-counter downgrade cases.
Initial lab Docker bridge setup failed (docker0 absent); no host network repair was attempted.
Only the disposable test container was recreated on loopback port53487. The first psql setup used
the wrong default port; retained separately, corrected to53487. Neither is a production outage claim.

### Carrier cancellation correction

Original client artifact15236672338/275a2697 remains unchanged. A deterministic test holds the
context's asynchronous Reset callbacks, cancels at the client-commit Write boundary, and demonstrates
that old MuxStream.Write still admits it. This identifies a transport admission defect, not a claim
that the historical CI scheduler followed that exact interleaving. MuxStream now remembers its
OpenTCP request context and checks cancellation synchronously under its queue lock before enqueue.
No timeout increase, retry, removed assertion or change to renewal commit semantics.
Post-transfer cancellation is not retroactive: another deterministic barrier at server-committed
proves the peer generation advanced, client generation did not, and both sessions close. Existing
corrupt/lost-confirmation and partial-commit runtime tests remain. Focused Go race qualification
passes both tcpforward and roombroker. A broader single go test -race ./... retains separate failures
in publisher-recovery's configuration test and Telemost local process/idle fixtures (including an
unsynchronized diagnostic bytes.Buffer read). These are not silently rerun to PASS or attributed to
the repaired metadata/renewal defect. Exact client workflow remains mandatory.
Phase0 failed artifact15237149062 is retained/read (SHA256
6f3d6b8351817a4b9f7dad84f1a0ed750dfc452532836c66223c5524ca3c20a2), Linux15237569058 retained/read
(414eab843a69484386af903f0ce974aa1fa19eddc58ea9c9a578edd600cde446). Source-only; no carrier installed.

### Historical B native-storage source checkpoint (superseded by native results above)

BasicMetadataStorageRuntimeTest compiles against the actual Android SharedPreferences/AtomicFile
consumer, with test-only Context wrappers. Init/notice/reserve/ACK errors are injected both before
publication and after a real successful write with a lost success result. The existing consumer's
durable fault marker must close sampling; prepare/verify are separate instrumentation invocations
with an intervening process stop. OldOFF/pending revoke, absent installation binding and late sample
ACK are covered. Compilation passes; runtime/device/UI/backend/upgrade acceptance is not inferred.
No production code or public flag changed in this checkpoint. A new source-bound APK is still
required because carrier code changed; the earlier ba569748 APK is not evidence for this source.

### Docker inventory and finite retirement investigation

Full inventory covers207 rows, including a protected unenrolled final row; duplicate/over1024/
changed sets refuse terminally under4MiB/2-second work bounds (the failed8s extension is historical).
Exact-Engine46086314293 SUCCESS, independently checked artifact15239555906 SHA256
0f761c3849cb89c96f3957a8707aeee206d7be593e9043fb097f111ce50ca7e7 and five af113b02 source hashes.
Old shim-owned FD/mmap/rename effects continue after both control processes die: retirement
0.005498427s, disposable API recovery10.115281063s. Initial coverage/maintenance remain false.
Local normal-sudo run exits0, but its root-owned receipt was not independently reread; CI artifact
is the accepted negative evidence. No production daemon touched. Lab API recovery is not panel/IPC
or a replacement controller/application transition proof. No recovery kit was verified.
Finite fallback is cold kernel-generation retirement plus a boot interlock, not an invented narrow
online proof. It needs isolated VM/new-controller/application recovery qualification and explicit
broader scope review before installation. No measured production outage budget is claimed.

### Exact follow-up refusals and corrections

0dc11ad9 broad CI46084776329/46084776392 fails because recovery/native capsules intentionally carry
Python sources, not tests/*.txt: the new frozen fixture was absent after source removal. Artifact
15239067681/adace812745433b59468a7fdef702e849179fde340603005338d0fba16b64ca1 preserves the exact
FileNotFoundError. f3777381 moves the identical aa9ca52f bytes into control/friends/technical_metadata_installed_v1.py,
an existing supported source-root/type; no source/import allowlist is widened. The fixture remains
explicitly loaded under its pinned legacy identity, never the production endpoint.

Native Docker46086314275 fails after the changed12s control timeout violates the existing <6s
enforcer-hang gate. Artifact15239236864/ede5565e9bffbd64319e0c3fbb3d4795bf6e8132a83c26c6e382a86a1b1ef03d
retains the failure and successful normal-domain phase/cleanup. Restore original2s work/4s control
deadlines and retain complete207-row traversal; new real hung-socket regression enforces the bound.
No test deadline is increased or assertion dropped. Follow-up native46087459683 SUCCESS;
independent artifact15240255408 SHA2567580178d660f55469dadfe1a0164f90a20086be3387ba6288e060fe1c22d6235
matches all eight source files atf3777381, domain loss/cleanup receipts and unchanged coverage=false.
56 local closure/domain checks pass. This is CI artifact verification, not recovery-kit verification.
The0dc11ad9 failover build artifact15239267123 SHA256
9e739591141364f6381f9b3a675ff859ba8a286baa587e3fd77604251bc57e7d independently shows the same
missing frozen fixture in its root-owned source capsule. It is not guessed from the ordinary job.

A is **not complete**: no installed OWNER executor adapter, common held interval, new stopped-support
snapshot, encrypted fleet kit, independent kit verification or linked normal resume. The concrete
unclosed channel is create/start already accepted before first AuthZ attachment, with downstream
containerd/shim work outside the mandatory parent. Online reload is disproved by the native test;
finite old-generation retirement/recovery is not qualified. A shared-window proposal affects14
excluded neighboring containers and cannot be executed under project-only authorization. Next step
is that isolated generation-retirement/recovery qualification, not another census or production stop.
Existing HA AES key native read/preservation/real consumer now pass; it is not the current blocker.
Production is untouched in this iteration; no new live-baseline PASS is claimed. The27 November
NL1/NL2/panel/collector observations below are historical, not a fresh maintenance preflight.
No own production restrictions were acquired. Own synthetic PG container/volume and NVIDIA emulator
are stopped/removed (AVD/evidence retained); shared emulator lock is released. No reboot-startup claim.

Current private B candidate: sourcefcb25335d7a714be0dd9c23e734486702aff51c7,
com.familyconnect.app.metadata,126,0.1.18-beta126-basic-candidate,x86_64/debug.
APK SHA256f0742dfa195864f5921b46a737a00c0cf9db9d88431b61e9b0c29b367be3adc2;
instrumentation SHA25664736b7bbeae660fa24d1e5da7ac3aed531c1761d6a9890667bddaa5c2ca6c13.
Independent ZIP/native-library and apksigner readback confirms source closure and debug signer
a159f53e421755eea528fa0af5d5cd34ef39892bf514b237aa65871cf6fffe64. Native restricted/awg closure
at af194acb is unchanged through this UI source. This rebuilt target APK was installed only on the
isolated emulator and its native UI passes; earlier ba25c054 APK6d99e0d7 is historical, not proof
of the new bytes. Initial apksigner invocation lacked java in PATH;
correct JDK-path verification is recorded separately, not hidden. Generated friends/release
BuildConfig both retain BASIC_METADATA_APPROVED=false even with the debug-candidate property true.
No public artifact, version catalog, installed client, server schema or binding changed.

## Historical27 November23:20UTC checkpoint

B has actual implementation and a privately retained arm64 debug candidate, **not public rollout
acceptance**. Sourceba56974853b69e37330dc210edb678cd79cd6cb9, candidate SHA256
33e29f759a5740af98d028d15795d3483713931726f7ce11740059e9c1e8730e (52692778 bytes);
a separate reader checks exact bytes, ZIP integrity, package/version and arm64 candidate build.
215c7fcb9174588c4cfa43e9545cd83e9cbf0d97 changes fixtures/docs only;61537b1f5b7df2ecf0faf221a6d2bfedf8521923
adds CI path coverage, not runtime code. Both pushes and remote feature SHA are verified; main remains
da94566acb770dc758a1e057f02bfef784585a75. All actual installed A images/bindings remain unchanged.

| Exact source | Gate | Observed result |
| --- | --- | --- |
| 894ffed3 | native-support46075423497 | SUCCESS; independent362-case artifact, zero skips |
| da551d55 | native pre-hook46076761745 | SUCCESS as counterexample only; five source hashes/cleanup independently checked |
| 274499b7 | Docker46079367737 / phase046079367830 / readiness46079367713 | SUCCESS |
| 274499b7 | Linux46079367749 | FAILURE in root-owned Python3.14 launcher setup; not explained away |
| ba569748 | readiness46079823247 | SUCCESS |
| ba569748 | panel46079823152 / client46079823170 | FAILURE; old installed-fixture/source-guard assumptions corrected separately |
| 215c7fcb | readiness46080709370 | SUCCESS |
| 215c7fcb | client46080709374 | FAILURE: carrier/roombroker TestCredentialExchangeCancelBeforeCommit, cancellation extended the generation |
| 61537b1f | panel46081203523 | SUCCESS, including full corrected installed-custody qualification |
| 215c7fcb / 61537b1f | phase046080709385, Linux46080709373 / phase046081203525 | IN_PROGRESS at23:17 readback, not PASS |

Failed Android artifact15236672338 is downloaded and independently SHA-checked:
275a2697374550995587f0ac9f66c06bd541fb028027407ead55c0d5bd032164. Its actual log reports
TestCredentialExchangeCancelBeforeCommit at credential_exchange_test.go:364, not a guessed cause.
The carrier source is unchanged in B; no retry, skip, timeout increase or unrelated repair is made.
Local candidate compilation/18 JVM checks and96 protocol/collector,32 disposable-panel checks do not
override that full-client gate. Native UI/restore/storage-fault acceptance, per-field processing
basis and store declaration remain open; public BASIC_METADATA_APPROVED stays false. No public
version/catalog/signature changes. External custody, source-host-free restore, reboot-startup and
FLEET-PRODUCTION-ONBOARDING-1 remain separate open criteria.

## A: atomic native fixture receipt

Native-support46072376405 at111866ae failed359/360 in
test_all_staged_sources_and_requests_are_pinned[exit.py], JSONDecodeError char0 in
check_hooks before threads==6. Artifact15234561169 is retained privately; ZIP SHA256
4e8fe8251831cc182017475abbe57037c10be93aa89a66e2c9b5f0d7c3d52c30 matches GitHub.
The preserved artifact proves that failure, not the exact historical scheduler interleaving.
A controlled writer paused after opening/truncating its target reproduces the visibility
window; the same pause while writing a temporary file leaves the receipt absent. Atomic
same-directory replace publishes only the flushed complete JSON. No JSON retry/timeout
increase/skip; the original runtime-hook checks, source/request pins and threads==6 remain.
47 focused CPython3.14 native quiesce/exit checks pass without skips. Exact-source CI follows push.
Only tests/docs changed; rollback is source-only. Production support and all installed images
remain unchanged; no capture or holds were initiated.

At entry,111866ae Docker46072376420 and Android46072376388 succeeded;
native-support46072376405, phase046072376425 and Linux46072376409 failed.
The latter two failures are not explained by the native fixture trace without their evidence.

## A: prestate reconciliation and pre-hook counterexample

Prestate identity is retained privately (306750 bytes, KDBX signature, inode/mode/SHA256).
Original activation records contain no independent prestate digest; this new identity receipt is
not a historical integrity anchor. One fresh local unlock gives PRESTATE_FD_NATIVE_READ exit0;
the existing full staged reconciliation then passes both exports, both real consumers and preservation
comparison. Prestate and working encrypted bytes remain unchanged. The existing journal now contains
reconciled.json, alongside all original failed records. No XML, stderr, record contents or keys are
reported; no new key, activation/import or whole-vault replacement. External custody is not proved.

Isolated stock Engine29.1.3 q4 delays actual pre-hook Create/Mount handlers inside a disposable volume
driver, not an AuthZ proxy. Original containers use empty parent/unless-stopped. After hook/CLOSE,
new protected create gets403, while the two released old handlers complete201/204 with an actual
protected write. Own containers/processes are cleaned up. q1 driver-method parsing failure, q2 probe
timeout against the in-flight container and q3 incorrect reload-log expectation remain preserved.
New native CI records exact source closure; this is a counterexample, not a shared-window PASS.

Read-only daemon prestate shows17 running containers:3 FC plus14 MicroTrader; live-restore=false.
The [concrete proposed transition](../operators/docker-initial-transition.md) needs expanded scope
approval and isolated old runtime-generation/recovery qualification. No shared stop/reload, product
hold or application recreation occurred. Native-support fix894ffed3 is pushed/remote-matched;
run46075423497 is in progress, Android46075423494 SUCCESS, other applicable runs pending.

## B: separate implemented candidate, not public enablement

The prior B prompt was not implemented at entry. This change adds automatic_basic/schema2,
basic-2026-11-v1 across Android, authenticated endpoint, receipt, SQLite store, RU/NL collectors
and console model/projection/template. Console migration0016 is source-only. No working database,
writer closure, image or collector is updated. HA03 canonical PG intentionally refuses schema2;
the actual SQLite endpoint remains the candidate's supported server path.

Ordinary foreground setup presents notice before any sample, without the old support enable Switch.
Acknowledgment records notice, not consent. Privacy objection/offline revoke does not gate VPN,
payment, updates or support. Positive epoch/sequence and installation binding commit before collection;
legacy enabled becomes basic NOTICE_PENDING, absence is explicitly LEGACY_UNDECIDED, prior refusal/
pending revoke survives, failed commits fail closed, restored installation is blocked. A late ACK
cannot clear revoke; no epoch advance bypasses pending revocation. Late/restored v1 samples cannot
downgrade an identity already accepted as basic, including after a payload-free v1 revoke.

Basic fields are OS/version/app, connection type, separate public SIM/registered-network sources,
actual transport/gateway/state and bounded error/time; local ASN/organization only from qualified
ephemeral direct AWG peer observation on RU/NL1/NL2. TCP/MESH intermediary IP is not substituted.
Model/manufacturer/radio/readiness/geography are excluded from automatic payload/enrichment;
ASN-only lookup never queries city records. Latest-only observations expire within7 days, old/future
samples cannot refresh their age; replay floors are payload-free. Panel preserves UNKNOWN/reason,
source and age, policy identity and not_requested instead of consent=enabled.

Local checks:96 Python protocol/collector tests;32 panel tests against disposable PostgreSQL17.11;
18 Android JVM tests (7 policy,11 existing wire/schedule); arm64 debug and instrumentation APK builds
PASS. Real device instrumentation/UI/storage fault/restore acceptance is NOT_RUN. The legacy validator
fixture is the validation prefix of111866ae technical_metadata.py (trailing blank lines removed), SHA256
c0adf82aee5afd4fb71a51ba7b13ebe25f4ccab62eb4ffbde1ae72e59c49734a;
compatibility runs without relying on CI fetching old Git history. Candidate package
com.familyconnect.app.metadata, version0.1.18-beta126-basic-candidate, debug signing only;
APK SHA25633e29f759a5740af98d028d15795d3483713931726f7ce11740059e9c1e8730e.
Native library rebuild was needed because the historical generated GoBackend lacked ownedHandle;
fresh builder closure atda551d55 retains engineb5928efb/Android54200111 pins. Initial stale-library,
offline dependency, Python environment and disposable Docker network failures are retained privately;
successful corrected builds do not erase them. No emulator, phone install or transport release claim.

Public release/friends builds keep BASIC_METADATA_APPROVED=false. Only explicit separate debug
qualification enables it; no new public version/catalog or signing. Per-field necessity/legal basis,
native acceptance and store declaration remain mandatory before public enablement. Rollout/rollback
requires A completion and renewed exact source/image closures, API/collectors/console first; no database
rollback from old bytes or automatic interpretation of basic rows as old consent. See the
[field purposes/sources/retention/basis and migration contract](../operators/basic-metadata-v2.md).

## Outstanding acceptance

### Follow-up: immutable A and accepted Android source fixtures

B ba56974853b69e37330dc210edb678cd79cd6cb9 is pushed/remote-matched; readiness46079823247
SUCCESS. Control panel46079823152 fails specifically in installed-custody fixture setup: it reads
the new B inventory collector (cecc0f9e) against the unchanged installed pin0f0c07e9. Failed artifact
15236991068 is retained and independently read, SHA256
8c728a058a788ff58dc873b6de0a395f7a940aa98675693f079258eccde1123f.
The installed manifest/validator is NOT relaxed. A new fixture retains the exact old collector bytes
from274499b7; substituting real B bytes explicitly raises HOST_SOURCE_CHANGED. Separately, the
Android accepted-source guard failed on the intentional v2 receipt parser delta. It now reverses
only a separately SHA-pinned basic-candidate.patch, then verifies the original unchanged126/125
pins and original reverse patch. Neither fixture adjustment is an installation/public acceptance.
127 relevant custody/source-closure checks PASS, zero skips. The first added negative test's wrong
legacy unpacker (DOCUMENT_SCOPE) is preserved; it now uses the existing current unpacker.

274499b735ef686ba3b8a688f31b98cb0ef755be exact Docker46079367737 and readiness46079367713
SUCCESS. Linux46079367749 failed earlier in isolated root-owned Python3.14 launcher setup;
artifact15236955292 remains separate, not explained by the Docker fixture correction. Its download
attempt failed in connector transport; no local readback of that artifact is claimed. Do not claim
full broad CI success from component passes. Follow-up source215c7fcb preserves all installed pins.
Readiness46080709370 SUCCESS on215c7fcb; the panel workflow previously did not trigger on its own
custody fixtures, so no panel PASS is inferred. Its path coverage now explicitly includes those
fixtures and metadata/GeoIP contracts; the same full panel gate runs on this exact follow-up source.

Independent local reader also checks pre-hook artifact15235576433 SHA256
cbe34fa3c59ece596b24c86b47f422f35f9d801db9c3604ecbf05284b90cd84e,
all five source hashes atda551d55, real pre-hook create201/start204 effects after CLOSE, new create
refusal and own-process cleanup. Both initial_admission_coverage_proven and maintenance_window_qualified
remain false. The shared-generation maintenance plan is still NOT_QUALIFIED and NOT_AUTHORIZED.

Fresh normal service evidence: qualified observer8b9355db22:45 PASS (supportPID240065 and original
archive/authority/NL1 generation/history unchanged); real login/five existing pages/logout22:46
PASS without messages/business mutations. NL1 23:00:55 and NL2 23:02:00 native probes each pass
4HTTPS/3DNS/authentication/expected egress; identities unchanged and own probe children reaped.
An initial local probe launch lacked RNS in system Python; it never reached a network test and is
retained separately from the subsequent correct native-environment runs. No MESH recovery/restart.
Root collector cycles23:01 and user cycles23:04–23:05 complete0; all four timers enabled/active/
waiting. Own root session closed; no production holds, daemon reload/stop, accepted image changes
or linked resume occurred. This is normal baseline preservation, not capture acceptance/reboot proof.

The private B candidate APK and instrumentation APK plus native-build receipt are retained under
/mnt/data/fc-ha02-followup-20261127/basic-candidate-ba569748/, not Git/public downloads. Client source
at215c7fcb is byte-identical toba569748; the follow-up changes only test fixtures and documentation.

### Exact-source follow-up and distinct broad-CI failure

894ffed37d21553dfb508609002227aa3c7949df native-support46075423497 SUCCESS;
independent ZIP reader checks artifact15234942307 SHA256
9595597e7edde17eb7faa9c43ddb1d52e19ad19dffbceaa3d7aa8053329e96b4,
362 tests/zero skips and exact receipt source. Android46075423494 SUCCESS.
da551d55fd3b2289d6b373048f39ef54c47445c5 pushed/remote-matched;
native pre-hook46076761745 and Android46076761677 SUCCESS. Native pre-hook artifact15235576433
is retained by CI with exact source closure; this does not qualify shared generation retirement.

Original111866ae phase0 artifact15233678699 (SHA256
9563fa078cd23a95754dcdd535a18a5f00091d04e787578602cbea0d1ccb0283)
and Linux artifact15234710775 (SHA256
5cc3505a913e047d756f8e75c130e8954cf2ca51e18e99b5efc92266c27c487e)
are independently retained/read. Their14 failures are Docker unit fixtures traversing the host's
root-owned /run/docker/plugins; Python3.13 raises PermissionError, so neighboring/allowed requests
are refused before their expected result. This is separate from the support JSON race and is not
a production AuthZ bypass. Fake Engine fixtures now use disposable control-runtime paths, keeping
/proc,/sys,/dev and testing inaccessible control paths still refuse.37 focused checks PASS on3.14;
exact broad CI on its own3.13 context remains required. No production code or installation changed.

Initial pre-hook create/start outside the enrolled parent remains unclosed. A shared Docker
generation maintenance window is not automatically authorized; first qualify its exact impact,
old runtime completion and bounded recovery. Existing HA key reconciliation now passes;
independent external custody remains open.
No installed OWNER adapter, coherent encrypted kit, independent kit verification or linked resume.
Part B has an implemented/tested source and debug candidate, not native/public rollout acceptance.
External custody, source-host-free restore,
console reboot-startup and FLEET-PRODUCTION-ONBOARDING-1 remain separate and open.
Required product outcome: «Подготовил VPS → указал IP, доступ и роли → запустил ввод →
получил проверенный активный узел».
