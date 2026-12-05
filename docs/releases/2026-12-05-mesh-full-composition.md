# MESH RU → NL1: executable composition checkpoint, 5 December 2026

## 18:52 exact load sandbox qualification

The read-only1829 diagnostic reproduces missing effective SETUID under systemd259 despite that
capability being in the bounding set. The systemd seccomp setup drops SETUID unless explicitly
retained for execution. A separate new diagnostic unit changes only AmbientCapabilities=CAP_SETUID
and then clears ambient capabilities, drops the bounding set, changes groups/UID, and explicitly
clears inheritable/effective/permitted sets. Actual PID1 execution verifies UID993:GID980, empty
supplementary groups, all five capability sets0, NoNewPrivileges1 and the2MiB file-size limit.
It performs no sample, SSH, state write or activation retry. The original admitted unit is unchanged.

The next target source applies that narrow load-only policy and requires a separate load-probe
unit before closure. It uses the actual staged runtime, same hardening and exact pinned sampler
inputs but performs only read-only exec/input checks. Trusted PID1 terminal provenance is retained,
including collected one-shots; the independent acceptance reader verifies child UID/capabilities,
executable, cgroup and input pins. Admission adds exactly the configured load-probe.service role,
not an arbitrary-unit exception.192 root target/reader checks PASS9.52s and133 root
composer/admission checks PASS18.24s. Two earlier local test-harness refusals (image default UID,
then world-writable temporary ancestor) are retained; guards and source were not weakened.

Source pins: target `43a12712d8f02e4b42dee21c4fffd99c2d7e18e8f9e3ae69898ba2740a57db4c`,
runner `ee3c6a1bd25879124844982f888f6a0ef76ea948ce07327fdebd75c20ac40030`,
admission `4e9193c05b4045219bf91826870d63f3553776481e07201334d83c4d6c670498`.
Evidence: `C-load-pid1-192-1852.log`, `B-load-probe-root-1849.log` and
`native-1829-partial-activation/`. The retained stopped1829 state archive is
`6bd8020a346c0b92166f4eadfb879ad9d28a66207e9e47f8973703f1c3a9e0f2`; its canonical authority archive
is `1a1a9e6664392ee9efbf2dc90c82326f15b6bffe352a1c4172df398ee1f9271f`.
The fresh1844 stand starts operation isolated-native-transfer-20261205-1852 with root-owned exact
source pins and automatic pre-CLOSE probes. Component checks do not predict or replace its result.

## 18:45 partial successor activation, not completed admission

Operation `isolated-native-transfer-20261205-1832` uses top plan
`c371649167f4b81871fb1c7d1cc76d3cb25f0dd28fceb84cf190f3f0d028c2d0` and manifest
`726d810184e52c22cb5179afba068cd073ca0377039da252698145c079ad0668`.
Full real closure, controller replacement, capture, delivered verification and inactive apply
complete again. Capture is `21a26dce95ade22423016faa11da9d294c1ae3b841b518cc39fbc5bc1f2e998f`,
applied receipt `edba48b7001adda388c5c6559d38ae0d001ba2024a0f8fd42af3addf96d2f0a1`.
The separately checked admission reserves the canonical successor claim and issues permit
`e12a86775aa70123fa315f23ede2fb79ec941bdb62a118236c566ea30d96806c`. New receiver gates activate;
API and signer actually run on the mapped state, and paid/chat/directory initial publications
have durable real results. These effects must not be discarded or replayed.

Activation stops before coordinator startup: the load oneshot raises SubprocessError before its
sampler executes. Its output is absent. A different, explicitly read-only diagnostic unit copies
the exact hardening and records bounding capabilities01c0 but effective/permitted0140; dropping
bounding capabilities and switching groups succeed, while setuid993 fails EPERM. Python has no
file capabilities. No load sample, activation retry or authority change is performed by that
diagnostic. C status is ACTIVATION_UNKNOWN and B status ADMISSION_UNKNOWN_NO_REPLAY. Neither
activated.json nor the B admission terminal exists. Native-owner NOT_ATTEMPTED has only native
scope and cannot negate already accepted API/publication effects. The original18:43:01 deadline
is preserved; subsequent inspection is historical and cannot complete admission or reopen RU.

Private evidence locators under `mesh-composition-20261205-1334/` include
`chain-1829-activation-readonly.private.txt`, `chain-1829-admission-status.private.txt`,
`chain-1829-load-drop-diagnostic.private.txt` and `chain-1829-load-cap-inputs.private.txt`.
The next source must pass the real load unit sandbox before CLOSE and then complete a fresh
operation with successor cycles; this is not a full rehearsal or production acceptance.

Fresh production18:43:46–47 verifies the same real OWNER-assisted renewal27515, all three CLEANED
archives and no owner, with leaf/CRL expiry21:27:51UTC. RU paid-watch6316 restarts remains UNKNOWN;
both NL watches are active without restarts. Production writer/signer stays RU, no production CLOSE
or target activation occurs, and OWNER19:00 cleanup is unchanged. The proposed23:00 continuation
still has no approval. Exact df61682d workflows47552539133/47552539135/47552539144 all finish SUCCESS
without cancellation. Completed local changes through210a2c6980d17096ab5d6106164d1b9b5ebef80f are
ordinary-pushed and remote-verified; subsequent changed-input CI remains a separate gate.

## 18:30 actual closure, transfer recovery and rejected direct TLS route

Operation `isolated-native-transfer-20261205-1826` has top plan
`e8b2977f1bae87a0030ff01d94dffd2f46d0e47c30ce08ea481aa514adcace79` and manifest
`edd86d8da4a35721ee2078f38b886dfd540a6d8452d6f74e1df0f037b98e9bd0`. All35 closure steps finish
from real installed runtime observations, held effects, PAM/cgroups and witnessed PID1 jobs.
The finalizer emits all six http/cohort/RU/NL1/NL2/chat proofs and capture plan
`efeb82e396164d2c7df0996373f1f41a138b608ba2b86e7d30f56539d0f801f9`. The original controller is
actually SIGKILLed while accepted effects are held; its independently running closure completes
after the authorized release. Subsequent controllers are SIGKILLed after durable capture and
target apply; completed continuation verifies existing results without repeating business effects.

Capture SHA256 is `835c70209ab0926c640b024f692d4570bf34411e375e2ddd48a269615990982a`.
Delivered independent verification returns `WHOLE_STATE_VERIFIED_INACTIVE`; inactive apply retains
the required databases, history and UNKNOWN with configuration
`1435dfbf416820e9e67d9e3554c968b1c310bc2d8c785512bd59b9e14f51fa22`. These are actual isolated
results, not production acceptance or fabricated CLOSED receipts. Admission stops at
`ADMISSION_FRESH_INACTIVE_RUNTIME`: all16 units are loaded/inactive, service MainPID is0, but
timer/path units correctly omit that service-only property. No authority claim/admission or
successor effect occurs. The original source-bound operation is retained, not patched or replayed.
Evidence: `mesh-composition-20261205-1334/native-1825-admission-unit-refusal/`, including original
terminals, SIGKILL receipts, current readiness and the complete private retained archive.

The successor-admission correction derives the exact expected unit identities from pinned normal
configuration. Every observed role, fragment name, loaded/inactive state, no-reload status and
absence of drop-ins must match. MainPID remains mandatory0 for services; only identified timer/path
units can omit the property. Explicit null, live PID, active state, missing/extra role or wrong
schedule alias still refuse.123 focused root tests PASS in18.09s, and a read-only host check accepts
the retained real16-unit observation. Source SHA256 is
`cae31780f134d884a3aecc2331334aa9cea2a147fba62ec7c235ad0e2fa42fca`; evidence is
`B-inactive-unit-root-1832.log` and `B-inactive-unit-types-host-20261205T183205Z.log`.
This does not retroactively admit1825. A fresh1829 stand runs a new source-bound operation.

The independent RU-origin compatibility experiment uses the exact deployed nginx1.30.4 and all
six mapped ELF inputs (capsule SHA256
`90316b80debee7d659454edd01a426c3816cde13e609805f7554aaaca6253245`). The first preparation image
lacks a machine identity; the next attempt exposes incomplete synthetic certificate extensions.
Both refusals are retained. The corrected synthetic certificates pass strict OpenSSL chain,
purpose and numeric-IP checks; no TLS verifier guard is relaxed (56 regression tests PASS).
The actual matrix then returns `DIRECT_NGINX_IP_TLS_NOT_QUALIFIED`: correct IP SAN is refused,
wrong-IP/deceptive-CN and DNS-literal certificates each consume a request, while wrong-IP-only,
expired and untrusted certificates are refused. Direct nginx numeric upstream-name validation
therefore cannot qualify this migration route. It was never installed in production. Preserve
the existing authority/certificates and qualify a separate numeric-IP-verifying transport adapter;
never disable verification or claim that this negative result accepts existing-identity rollout.
Signed existing-identity traffic and current-load acceptance remain pending independently.

Compatibility evidence is under `task-c-ru-compat-20261205-1726/native-matrix-{1820,1822,1827}`;
only public source/tests are committed, not capsules, generated keys or private responses.
Fresh production18:25 confirms the same real COMMITTED/CLEANED/unowned renewal27515 and21:27:51UTC
credentials. RU paid-watch is auto-restarting with6284 restarts; causeUNKNOWN is retained.
The19:00UTC OWNER ending and the unapproved23:00 proposal are unchanged.

## 18:21 common-operation preflight and retained partial closure

Checkpoint `df61682d11cecc81cd4c72457e8f54b9217e103f` is pushed and remote-verified. All three
2742450c attempt1 workflows now finish SUCCESS: Linux47549157003, phase047549156936 and
wire47549157100. Original f157 failures remain unchanged; new changed-source gates are separate.

Operation `isolated-native-transfer-20261205-1802`, top plan
`92398866110f4cb732fff8e28f018ebba047e229d68f795e7670ada9555c87b6`, passes actual namespace and
load preflights and executes closure sequence steps00–19: witnesses, permanent finite-cohort and
sender fences, HTTP retirement, static15 replacement and register/mailbox admission closure.
The next mailbox/PAM prepare refuses `MAILBOX_OPERATION_BINDING`: its entry plan names
`fixture-staging`, not the common operation. A bounded read-only bind diagnostic confirms this;
the failed step is not replayed. No held valid request is released, no full closure is formed,
and capture/apply/admission do not occur. The stopped1757 stand retains its partial fences,
UNKNOWN, original receipts and expired requests.

The new preparation explicitly propagates the common operation into every entry plan. The
closure executor's `preflight` CLI validates all typed child plans, exact source/runtime/native
wrapper pins and operation/participant bindings before its first intent or fence. `run` performs
the same check. Local cohort unit observations retain exact D-Bus ExecStart/ExecStartPre arguments
but exclude execution timestamps; timer MainPID absence is allowed only with inactivity, no job
and an empty cgroup. Service and generic process/authentication guards stay strict. The initial281
checks do not expose a missing local sequence binding in `run` after preflight extraction. The1820
native attempt records that exact NameError before sequence dispatch; its UNKNOWN is not replayed.
A narrow local binding correction and three positive executor-dispatch regressions bring the
selection to284 root PASS in6.42s across closure, fixture, SSH, cohort and sender tests.

The composer allows only exactly pinned empty operational inputs, never empty executable/source
or generic capture files, and checks all component inputs before new mutation intents. Historical
status does not require missing or changed operational inputs and remains read-only. Failed child
execution now retains bounded private stdout/stderr and a `DIAGNOSTIC_ONLY` receipt tied to the
intent, argv, plan, source, PID, return code and original deadline. Truncation/partial evidence are
explicit; these diagnostics never attest absence of effects or authorize replay.92 root checks
pass in17.90s, including historical recovery and late diagnostic fsync.

The1806 attempt then catches a separate operator-side package error: six updated candidate source
files were copied as1000:1000 rather than root-owned. The original guard refuses before chat
dispatch. No guard or production metadata is changed to hide it; the partial preparation is
retained/stopped. Both1820 and the next1825 substrate use verified root-owned tar extraction;
1825 is prepared for the corrected full operation, not a repeat of1820.

Private evidence under `mesh-composition-20261205-1334`: `native-1757-mailbox-refusal/`,
`A-cohort-preflight-20261205T180127Z.log`, `A-operation-preflight-20261205T181405Z.log`,
`B-diagnostics-history-root-1812.log`, `native-1806-source-owner-refusal/`,
`native-1820-sequence-name-refusal/`, `A-run-dispatch-20261205T182514Z.log` and the1825 bootstrap
logs. Fresh18:25 readback confirms the same real COMMITTED/CLEANED/unowned operation, floor27515
and21:27:51UTC credentials. Full-chain and all production acceptance remain open. No production service/policy changes
or OWNER extension occur; the23:00UTC continuity proposal requires a separate answer and is not
installed. Existing19:00UTC cleanup remains mandatory.

## 17:57 live enrollment, target namespace and retained pre-dispatch refusal

Checkpoint `2742450c17359795978674d43aa592a6818da125` is pushed and remote-verified. Its
wire47549157100 succeeds; Linux47549157003 and phase047549156936 remain running at17:54.
No workflow is cancelled to replace its result.

The new live enrollment captures the authenticated receiver, parent chain, namespace, scope inode,
clock binding and pidfds before the SSH parent can exit. Later retirement permits only the same
receiver reparented to PID1 with all recorded parents absent, the same scope and permanent entry
gates. Direct process/authentication guards stay unchanged. `enroll` and `enrollment-status` are
explicit CLI actions; historical observation neither admits work nor grants transfer authority.
103 SSH,49 native-fixture and22 chain root checks pass (174 total). The original1717 UNKNOWN is
not retrospectively enrolled or replayed.

The namespace-probe terminal reader preserves raw systemd properties and derives a collected
one-shot outcome only from the exact trusted PID1/runner journal.110 regression checks pass;
the actual PID1 shape probe also passes with empty current InvocationID. Its archive SHA256 is
`b468694f17949bf43da95d7cbe9b5e63e0d498315c80781c801636e9cb5195a1`. This is not a full-chain proof.

Actual cap-empty UID993 cannot execute the private canonical venv. The load-only child now uses
the separately pinned public system interpreter, drops all retained execution capabilities before
exec, and performs a read-only input/identity preflight before staging. API/signer venv and private
state permissions are unchanged.62 exact root tests pass in8.93s. The preceding missing-SSH test
image failure is retained, not hidden by changing a guard.

Operation `isolated-native-transfer-20261205-1753` constructs exact plan
`1a8fc1af27d50481685c5edde39113c4cf42b4c52bb7bc37fb4cb0f8d59e6836`; actual enrollment, installed
paid completion, inactive staging and PID1 namespace observation pass. Before spawning closure,
`capture_receiver.pinned` refuses three zero-length installed inputs: cryptography's `py.typed`
and the two Python compression package initializers. All are root-owned0644, single-link, with
pinned bytes. No future fence is installed by the closure producer and no capture/apply/admission
occurs. The shared `closure-intent.json` remains UNKNOWN; late requests are not renewed or replayed.
The stand is retained/stopped. A component-specific bounded reader and pre-intent validation are
the next integration fix; the generic capture guard must remain unchanged.

The original f157 Linux47546048797 fails in its standard suite (10914 PASS/1 FAIL/1269 SKIP);
root563, snapshot31498 and native314368 pass, while render/build/extracted gates are not reached.
`test_wrong_or_stale_sample_refuses` computed `time.time()+600` during collection; after the long
suite that value was no longer future, so the runtime correctly accepted it. The test now computes
its timestamp at execution and includes the exact collection-delay counterexample;28 targeted
checks pass. No runtime freshness rule changes. Artifact15944702995 SHA256 is
`560799db26f703bcfebb2553459d4578a98f8172071eff589e64206ac3c29e91`.

Production17:44:53 verifies real renewal `scheduled-1796491640-0833ea8d6ac2848d`, COMMITTED with
checksummed CLEANED archives and no owner on RU/NL1/NL2, floor27515 and leaf/CRL through21:27:51UTC.
It remains OWNER-assisted. RU paid-watch is running with6217 restarts, not a healthy prestate;
the cause stays UNKNOWN. No production service/policy changes or OWNER-window extension occur.
Dispatch18:59:30, forwarding18:59:59 and cleanup/CPU restoration19:00UTC remain mandatory.

Private evidence under the existing `mesh-composition-20261205-1334` locator:
`A-orphan-cli-20261205T174011Z.log`, `C-load-cap-62-attempt2.{log,xml}`,
`chain-1732-build-1753.log`, `chain-1732-faults-1753.log`,
`native-1732-preclosure-refusal/`, `ci-f157-linux/`,
`load-ci-execution-clock-regression.log`, and `readback-1745/`.
The standalone namespace regressions/manifest are in `task-c-namespace-gc-20261205-1740/`.
Component checks, full native acceptance, production cutover and autonomy remain distinct.

## 17:31 collected-unit terminal and retained orphan refusal

Checkpoint `f157eb03d8fda4135e19ec796983365d13b2f3c3` is pushed and remote-verified. Its
wire47546048824 succeeds; Linux47546048797 and phase047546048816 are still running at17:26,
not cancelled or treated as successful. The previously accepted capture implementation is unchanged.

The real1658 operation `isolated-native-transfer-20261205-1708`, manifest
`3b78addd7cad8d2a82d0d28dffb1e45d9be360a942313df5df0e063059aa755e`, has actual paid sender
invocation `6587283cfbd146feb26bacd0c9c9d03a`: retained live PID/start/runtime observations,
three native acknowledgements and the matching trusted PID1 start/deactivate/finished job3965.
Systemd subsequently collects the inactive one-shot unit and clears its reported InvocationID.
The earlier observer correctly retained UNKNOWN rather than guessing success from the empty unit.

`mesh_transfer_paid_terminal.py observe` now independently verifies that exact bounded journal,
retained live identity, installed runtime, drained source/PAM work, unchanged engine/allocator
baseline and live job witnesses. Its actual17:15:31 read-only result is
`SOURCE_PAID_TERMINAL_VERIFIED_NOT_CLOSURE`, with activation and continuation both forbidden.
The original UNKNOWN, deadline and candidate sources remain unchanged. The separate receipt is
`native-1658-paid-refusal/reconciliation.private.json`, SHA256
`d13ba92d647076b65521d00cff90c0ef4a65a751efb353b4d4ed6c933b3910f2`.
The stopped stand's retained operation archive has SHA256
`fdb04298543f0e1c67f71b12a54a7dbc238c74fe4c65ce3649198c25c5059e37`.

Future source preparation pins this verifier in its immutable producer contract, actual receipt
and every component step. Completed-source reads require the same journal identity; no source
invocation is replayed.46 retirement plus22 terminal root checks pass in0.69s, and20 chain checks
pass in0.33s. A final same-budget check after the observer's own last source read adds two focused
expiry regressions (24 terminal tests pass). The exact staged46+24+20 selection then passes all90
root tests in1.09s using the real SSH key generator. The first test image lacked that binary
(89 PASS/1 environmental failure), and the native image lacked pytest; both unsuccessful harness
attempts remain recorded. `GC-staged-root-complete-20261205T1735Z.log` identifies the actual image
and binary. These component tests do not attest full closure.

Fresh1717 operation `isolated-native-transfer-20261205-1718`, manifest
`d7275c2149fd66a2f171585ef5ae5107ce4dd5f07140d8c47af25e138958f172`, passes the actual collected-unit
boundary and creates its single newer manual requests. Before installing receiver entry fences,
it refuses `LEGACY_PROCESS_BINDING_CHANGED`: authenticated mailbox receiver1930 in sessionc21
keeps its boot/start/executable/argv/UID/cgroup identity, but its parent changes1929→1 when the
source SSH client times out. Refreshing that PID or removing the PPID guard would not establish
the required authenticated lifetime. A separately implemented pre-parent-loss enrollment is needed.
There is no full operation plan, capture, target or admission. The expired requests are not renewed.
The stand is stopped and retained; `native-1717-orphan-refusal/` contains the exact observations,
source receipt, real engine readback, journal and archive with SHA256
`b66053678e119674de989e542baa1e456e989d5fa629d171745952b042b12480`.

Fresh17:26:56 production readbacks in `readback-1727/` still verify
`scheduled-1796481743-8d184ef3eda3def7`, COMMITTED/CLEANED/unowned on all three nodes,
floor27514 and leaf/CRL expiry18:44:22UTC. RU remains the authoritative side; OWNER assistance
continues. No production CLOSE, capture, verify, apply, admission or client rollout has occurred.
The original18:59:30/18:59:59/19:00UTC stop/cleanup schedule is unchanged.

The17:17:11 bounded NL1 readback separately verifies the existing18-file inactive native package,
HTTP8dc and TLS material/pins; the public certificate expires10December05:35:56UTC. Normal API
units and8443 listener remain absent. The generic venv inventory cap is not a complete operational
import closure. Concrete target staging, effective UID/namespace probes and legacy126/desktop
RU-origin continuity are still pre-CLOSE gates, not inferred from these reused bytes.

## 17:08 fixture source checkpoint — native operation not yet accepted

Four disposable-only executables are now retained in source: `mesh_transfer_native.py` stages the
exact installed runtime and real namespace/systemd/SSH/PAM/engine substrate; `mesh_transfer_chain.py`
builds the common operation and real mapped state; `mesh_transfer_retirement.py` produces scoped
observations and late native effects; `mesh_transfer_faults.py` injects controller SIGKILL only after
real durable boundaries. The fault driver is create-only and does not synthesize closure receipts.
No executable fixture is permission to replay a retained attempt or to modify production.

The ordering checkpoint pins chain source
`18bdf97f9e02cbff340968f1d37e389503cfe57a1bf8bf3d85485cadd5b0fb99` and retirement source
`ef99f10b84a1167f18419582bfd3e1be862386a4790a86bac54fc949cb1f6820`. Its immutable producer contract
precedes the common600-second budget and actual paid sender. Three real PID1 witnesses start before
that sender; a successful terminal, three native ACKs, complete PAM drain and independent cache/
engine observations precede the strictly newer manual snapshots. The later build consumes the
same witnesses and never starts that sender again. Actual payload/receipt hashes are pinned in the
child plans and operation steps. Historical non-cohort peers remain in the expected engine union.

The completed invalid-input mailbox probe is never repeated. Before starting held work, a new
bounded read-only census waits for logind's naturally delayed teardown; the existing A preflight
guard remains unchanged. This wait is outside transfer authority and does not extend an old deadline.

Default-discovery entrypoints retain44 retirement-fixture and19 chain checks. The combined root
SSH/fixture run has113 PASS in2.98s (`A-paid-ordering-20261205T170316Z.log`); default fixture discovery
has44 PASS in0.61s (`A-default-discovery-20261205T170636Z.log`); the chain selection has19 PASS in0.32s
(`B-fresh-ordering-final-20261205T170425Z.log`). These are component checks. The fault driver has
syntax/CLI checks but still requires the actual native operation. Fresh1658 uses the same bounded
image/resources after capacity preflight; the stopped1622 state and deadline refusal remain intact.

All three exact-source1d132247 gates finish SUCCESS: Linux47542804239, phase047542804243 and
wire47542804359. Documentation-only successor `1d5d74e81f9a82e65cce143e6097463599ddd349` is pushed and
remote-verified without rerunning unchanged source checks. The new fixture inputs require their
own applicable CI and, independently, the requested complete native rehearsal.

## 17:00 retained native refusal — no production change

The1622 holder starts at16:30:13UTC and reaches its existing20-minute limit at16:50:14:
`FIXTURE_HELD_INPUT_DEADLINE`. The common manifest, late-input intent, release and operation plan
are absent. It is not safe to manufacture their missing observations or restart the held sessions.
The stopped container retains its state; `native-1622-terminal/` contains independent final engine,
session and process readbacks and retained receipts. The receipt archive SHA256 is
`22c7951faac04c55eccbd78f809cf74b587c887305f57d2475a42e5985360093`.

Before that limit, exact post-config recovery preserves all22 pinned earlier files, the source-chat
attempt and the private0700 authority parent. Its subsequent refusal is
`FIXTURE_EXPIRED_PROBE_NOT_SETTLED`. Read-only inspection of both installed paid archives establishes
the cause: `Gateway.allowed()` deliberately does not expire an allowed, unprepared non-cohort record.
The initial `b` probe is such a record. The correct expected engine state preserves it and adds only
the new client; disabling enforcement, clearing engines or changing its policy is not a remedy.
See `native-1622-noncohort-policy.private.json` and `native-1622-late-baseline-refusal.private.json`.
The unused exact tail inventory is retained, not executed after holder expiry.

A separate source-order audit confirms that the actual paid-reconcile launcher snapshots each node
before its SSH dispatch, and the installed register receiver accepts reconciliation requests. The
receiver reads input before taking its serialization lock. Launching that sender after preparing
the manual request can therefore install a newer decision first and correctly reject the older
request. The next fixture must settle a real, witnessed paid cycle before generating the manual
request; it must not guess timestamps, weaken stale-decision guards or substitute a denied dispatch
for a successful remote effect. Neither finding explains historical production outages.

Fresh production16:52:49–50UTC (`readback-1654/`, a locator rather than an observation timestamp)
again verifies COMMITTED/CLEANED/unowned `scheduled-1796481743-8d184ef3eda3def7` on all participants,
floor27514 and NL leaf/CRL through18:44:22UTC. RU paid-watch is `activating/auto-restart`,6131 restarts,
`Result=exit-code`; its discarded-error UNKNOWN remains. Both NL paid-watch units are active with
zero restarts. OWNER16:58 readback retains invocation732b115d, PID859788 and29 restarts. The approved
dispatch18:59:30, forwarding18:59:59 and cleanup/CPU restoration19:00UTC limits are unchanged.

All three5f3b20bf workflows finish SUCCESS. On remote-verified
`1d1322478b00587d1e1d7bbd5b728f55203c3ad9`, Linux47542804239 and wire47542804359 succeed;
phase047542804243 has successful tests/cargo but its failover job is still running. No workflow is
cancelled to start another. Main's independently advanced `d232a7c47c281ebf3255d4c9c2a2ce19496c034f`
and its unrelated uncommitted changes remain untouched. No production closure/capture/verify/apply/
admission, normal API rollout or OWNER-free acceptance is claimed.

## 16:33 native observation checkpoint — full operation still open

Two distinct native refusals are retained. The disposable OpenSSH deployment uses the pinned
`sshd-session` process for PAM leaders, not the listener executable. After correcting that fixture
binding, the lifetime guard refuses a real clock-domain mismatch: process birth ticks use BOOTTIME,
while authentication journal records use MONOTONIC. This laptop has approximately8608 seconds of
accumulated suspend. Neither failure is established as the cause of earlier production outages.

`mesh_ssh_retirement` now accepts an optional immutable `clock_anchor:{path,sha256}`. The executor
observes it before covered SSH processes are born, with ordered MONOTONIC/BOOTTIME/MONOTONIC reads,
boot/time-namespace/journald identity, zero namespace offsets and a checked live offset interval.
The authentication timestamp must follow a conservative upper birth bound. Old plans retain their
strict unconverted comparison; an absent historical anchor cannot be reconstructed from today's
offset. There is no tolerance-based bypass, retrospective permission or deadline extension.

Exact source `e855a09b4201dd76900d83a58f97cf59f556be72e5fed3a99fad3f00e6394b92` has69 focused
SSH checks; the retirement fixture adds35 checks. The combined104 checks PASS in2.76s, recorded in
`mesh-composition-20261205-1334/A-clock-anchor-20261205T162722Z.log` under the existing private
evidence root. Fresh1622 also verifies the real four held PAM sessions and the installed chat
invocation:52 observations, one bound source SSH/PAM session and sequence1. Publication remains
`UNKNOWN_NOT_ACKNOWLEDGED`; the held native mailbox lock still prevents its downstream effect.
This is native preparation evidence, not full closure.

The1539 attempt lacks the historical source socket/PAM link after its failure. Its original
UNKNOWN, sources, journal and state are retained in the stopped container; no successful receipt
is manufactured and no sender is replayed.1622's completed invalid-input mailbox probe is recovered
read-only after logind's natural user-manager teardown. Its next refusal is a requested0755 parent
created0700 under umask077. The private directory is not normalized out of band. Explicit recovery
must verify the prepared config and sender bindings before executing only the missing tail.

The separate successor acceptance reader now verifies namespace-probe pins, live publisher timers
and current API/signer invocation/process identities.62 repository regressions pass on synthetic
public records and read-only local process observations. Evidence is
`task-c-sidecar-review-20261205-1620/repository-regressions`; actual admitted-runtime acceptance is
still outstanding. Reader failures/earlier UNKNOWN never authorize replay or RU reopening.

Fresh production16:10:46UTC (`readback-1614`, whose filename is only a locator) still verifies
`scheduled-1796481743-8d184ef3eda3def7` COMMITTED/CLEANED/unowned on all three nodes, floor27514 and
leaf/CRL through18:44:22UTC. RU paid-watch is running with6061 restarts, not a healthy prestate;
its discarded-stderr UNKNOWN remains. OWNER invocation732b115d/NRestarts29 uses bounded reconnect.
No production closure, capture, target apply, admission or rollout occurred.19:00UTC cleanup and
the18:59:30/18:59:59 stop times remain unchanged. Main's newer independent changes are untouched.

CI for unchanged target checkpoint5f3b20bf: Linux47539728744 and wire47539728652 SUCCESS;
phase047539728637 remains in progress, not cancelled manually. All three a23d7d91 gates finish
SUCCESS. Changed clock/acceptance-reader inputs require their own applicable gates.

## 16:02 integration checkpoint — not full acceptance

The pre-admission runtime audit found that a whole-access-directory bind hid the canonical venv.
The corrected target keeps runtime separate from mapped state: exact operational file pins,
original8dc root arguments and an explicit pinned74234 chat ROOT adapter preserve the mapped
SQLite/WAL directory without installing runtime into captured state. A real, read-only
`namespace-probe.service` is staged for PID1 qualification before CLOSE. Timer startup follows
all three confirmed initial publications; the actual native barrier's directory-timer resume also
restores chat. A durable, same-admission publication marker is validated, not trusted by existence.
Timer/path readbacks explicitly handle their absent MainPID property without relaxing service guards.

59 focused root tests PASS in8.40s on exact target source
`7002f2e3438dc7bb7198bd7137e24888a18ef7d7a81ce8de7bb2d1206c4b63f5` and runner
`60cd077d3aa1a8f79e8f0260ed9317d711c63188e53e23b92e0d1b7e8c40bd09`.
Retain `C-namespace-59-attempt1.log/xml`: the test archive preserved UID1000, so root-owned source
guards correctly refused (19 PASS/40 FAIL). Attempt2 uses root-owned extraction and reports54 PASS/
5 FAIL: one unmapped-host exception contract and four fixed-port test-isolation failures. The
unmapped-host guard is explicit; isolated component probes use a separate loopback address while
the actual TLS test retains8443. Attempt3 records child exit0, seven TCP TIME_WAIT records and no
LISTEN socket, then59 PASS. Production socket/ownership guards were not weakened. The JUnit
record-property warning is retained. These are component checks, not the native chain result.

The stopped1500 fixture, synthetic credentials and all earlier refusals remain retained. Fresh1539
passes first-attempt substrate, actual PAM/engine registration, installed runtime,27-table business
preparation, native read-only/crypto checks and inactive successor-input staging. Its first common
build fails before creating a build/operation intent: the pin-audit helper passed an empty plan to
`step()`. No full closure or admission is inferred; the exact refusal is `chain-1539-build.log`.

Fresh production evidence under `readback-1534/` observes15:31:57–58UTC:
`scheduled-1796481743-8d184ef3eda3def7`, COMMITTED/verified CLEANED/unowned, floor27514,
leaf/CRL18:44:22UTC. Both NL directories match their RU exports. Public load contains current
samples for both NL; this does not prove a full client path. OWNER has a new bounded-reconnect
invocation349b87bc/PID828460/NRestarts12. RU paid-watch NRestarts5995 remains UNKNOWN despite
running.15:40 NL1 preflight confirms TLS maintenance, actual fc-load993:980 and no8443 listener
or normal API unit. No production mutation, capture, admission or rollout is performed.

## Scope and baseline

Selected branch: `feature/device-technical-metadata-20261115`. Starting checkpoint
`80d5665f2426221f5b445c99941c83568f592a25`; accepted capture runtime
`2f180a49bcc4a6edb59a221deea146eda4c4595e`. Main remains `dee8f899` and is not changed.
Accepted Linux47519180318, phase047519180507 and wire47519180347, attempt1 SUCCESS,
remain evidence for unchanged inputs; they do not qualify the new source or the migration.

At13:35UTC all three nodes report operation
`scheduled-1796472726-b501caecf37fb4cd` COMMITTED with verified CLEANED terminal archives
and no current owner. Floor27513; leaf/CRL through16:12:38UTC. This is OWNER-assisted,
not OWNER-free acceptance. At14:05 RU HTTP invocation remains16b606b7/PID3754774;
OWNER has changed to68d74f8b/PID679026, NRestarts11. Consumers retain their stable sockets
and bounded reconnect. RU paid-watch reports5849 restarts: its discarded diagnostic
UNKNOWN is preserved, and running does not establish a healthy prestate.

Approved stop times remain18:59:30UTC dispatch,18:59:59 forwarding and19:00 grants/cleanup
and temporary RU CPU10%→5% restoration, 5December2026.19:00UTC is20:00Brussels.
No extension or production policy mutation is performed by this checkpoint.

## New executable interfaces

- `scripts/mesh_transfer_operation.py --plan PATH --plan-sha256 SHA ACTION` uses one
  pinned operation, participants, manifest and original deadline. Native closure/delivery
  adapters have separately pinned argv, plans and sources; shell evaluation is forbidden.
  The existing capture, delivered verifier and inactive target-apply implementations are
  called directly. Only the six final proof hashes may fill the frozen capture template.
- `scripts/mesh_successor_admission.py --plan PATH --plan-sha256 SHA ACTION` is a separate
  admission gate. It binds the verified capture/applied mapping/runtime, rechecks actual
  inactive target units and fresh six-role old fences, and reserves the canonical
  `/var/lib/fc-mesh-successor/authority` registry. A different target/controller root does
  not create an independent admission registry.
- Durable intent plus read-only status/reconciliation preserves uncertainty after a lost
  response. `--history` does not extend capture authority or permit another admission.
  New normal-runtime cycles require their own bounded cycle record and the retained exact
  admission permit, rather than editing the transfer expiry.
- First-effect verification reads the real signer request/result chain and native owner
  or checksummed terminal history. Listener startup is not a write. Native owner acquisition
  is an authoritative effect and forbids automatic RU rollback, but is explicitly NOT a
  completed migration or completed credential issuance.

The new cohort/proof producer, mapped runtime and native-chain fixtures are still under
integration. Their presence in a working checkout is not an accepted executable chain.

## Composer/admission component checks

37 focused root tests PASS in23.68s, including actual SIGKILL/lost responses, retained
UNKNOWN/no replay, immutable proof-slot materialization, target/apply recovery, stale and
foreign live fences, canonical-registry exclusivity, rejection of already-live target
writers, post-expiry read-only cycle evidence and the final post-I/O budget check. Durable
terminals survive a late reply. These tests deliberately use component adapters and do
not replace the native receiver/engine chain. Both isolated `-I -B --help` entrypoints
pass. The exact test command, image ID and four source hashes are retained in
`B-checkpoint-37-tests.log` at the private evidence locator below.

Checkpoint `d80c2f4452275349d0577ccbaa46ed82439e3d67` is pushed and its remote branch SHA
verified. Its wire47530315909 and phase047530315869 finish SUCCESS; Linux47530315855 is
CANCELLED after the subsequent source push, not PASS or manually rerun to hide a failure.
The next checkpointcd6cf2c55950f8ef84085cfbfd892d4f44ab74fc is pushed and remote-verified;
its Linux47531097038 and wire47531096985 are SUCCESS, phase047531096971 remains IN_PROGRESS
at14:55UTC. No unchanged workflow was manually restarted.

## Permanent admissions and proof producer component

`scripts/mesh_cohort_retirement.py` exposes `prepare`, `fence`, `observe`, `settle` for
the pinned finite renewal/directory/manual/RPC cohort. It retains original source/config
bytes, uses permanent launch tombstones and effective unit conditions, inspects accepted
invocations/descendants and native renewal history, and never promotes COHORT_QUIESCENT
to a complete downstream proof.

`scripts/mesh_closure_proof.py` exposes witness preparation, attestation, finalization,
`run` and fresh `live-status`. Its producer requires the exact component set per role,
live gate drains, finite-launch census, pre-producer PID1 witnesses, post-producer sealing
and actual independent AWG/Xray/mailbox observations. A witnessed engine restart requires
the pinned immutable runtime/profile, a sealed successful job and a verified final process;
it is not accepted merely because a different PID appears. The fixed capture template's
proof-hash slots are finalized only after the accepted whole-state proof reader validates
the produced evidence.

50 focused root fence/proof tests PASS in1.27s, recorded with exact four source/test hashes
in `A-checkpoint-20261205T143013Z.log`. This is a separate component result, not a native
full-chain PASS. The create-only native fixtures are still under integration and are not
part of that component acceptance.

The first native preparation failed because the new isolated mailbox forced command's
SSH mount namespace lacked its exact writable mailbox directory (`EROFS` before stdin).
The fixture now adds only that directory to its own disposable unit; production sshd and
installed receiver bytes are untouched. The failed stand remains retained. A second
business-preparation refusal, `snapshots.support` NOT NULL, is retained rather than
replaying completed issuance/migrations. At14:26UTC fresh three-node production reads
still show the same CLEANED operation, no owner, floor27513 and16:12:38 expiry.

## Separate successor receivers and derived load

`scripts/mesh_successor_receiver.py --plan PATH --plan-sha256 SHA prepare|observe|activate`
creates a disjoint receiver cohort. Activation additionally requires the exact runtime plan,
separate admission, canonical successor claim and inactive target-apply snapshot. Its native
register/mailbox dispatchers preserve the old permanent fences instead of reopening the old
keys or canonical paths.19 focused root tests PASS in1.00s, including actual native-child
effects, changed permit/dependency/key refusals and retained UNKNOWN/no replay. Exact hashes
and command are in `A-successor-checkpoint-20261205T145400Z.log`. This is not a full native
multihost transport or composed closure result.

`scripts/mesh_successor_load.py --config PATH --config-sha256 SHA --output PATH sample|status`
uses three explicit pinned read-only SSH bindings under targetfc-load993:980. Each source's
physical role and original timestamp are checked; stale, incomplete or malformed observations
produce UNAVAILABLE, never a historical capture relabelled as fresh. Capacity-unknown stays
unknown. The output is separate derived state, not immutable authoritative capture.27 focused
tests PASS in0.39s (`load-component-1.log`); an actual UID993:GID980 read-only preflight reaches
all three isolated endpoints (`load-native-uid-readonly.log`). It does not publish before
admission; the API load result remains unavailable until its first valid admitted sample.

Native integration caught an archive-role mismatch: the installed maintenance node requires
`api.pyz` SHA1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4,
not normal HTTP8dc28681. The installed read-only snapshot is separately pinned at
6dd51ead36a977abd4e6afee978d81df229ac767a6315bc4b2347328bde60c84. The create-only isolated
correction retains prior configs, keys and refusal evidence; it does not rewrite either archive,
rerun business initialization or issue credentials. Both actual native read-only participant
preflights pass (`chain-1436-bind-native.log`, `chain-1436-preflight-native.log`).

At14:55:53UTC the fresh production readback establishes a new actual renewal,
scheduled-1796481743-8d184ef3eda3def7, COMMITTED/CLEANED/unowned on all three nodes, floor27514
and leaf/CRL through18:44:22UTC. Evidence is `readback-1458/` (directory name is only a locator;
the actual timestamps are inside its readbacks). This remains OWNER-assisted. No production
grant, route, writer or window was changed by these read-only checks.

## Mapped target component

`scripts/mesh_normal_target.py --plan PATH --plan-sha256 SHA` exposes `stage`, `bind`,
`readiness`, `activate`, `status`; activation requires the separately produced admission.
`stage` prepares the pinned runtime and inactive unit artifacts. `bind` materializes only
the two allowed capture-hash slots after actual inactive apply. `readiness` and `status`
are read-only. Effective API/coordinator/signer and publisher units are checked, real UID
input access is tested, and the original deadline is checked after terminal I/O.

The delivered runtime keeps normal HTTP8dc28681 separate from native maintenance1f1d2c8e,
uses actual mapped paths, and dispatches native chat/paid/directory producers only after
separate new-receiver admission. The HTTPS listener has actual reload handling; its new
path/timer observes the retained TLS lifecycle rather than replacing it. The fresh derived
load route is `/status/server-load.json`. Actual installed venv256+101 runtime bindings,
native archives, receiver dependencies, TLS and load inputs remain explicit external package
requirements, not hidden imports supplied by a repository checkout.

47 focused root tests PASS in12.12s on final component source, including actual accepted HTTP
existing-identity issuance, replay refusal, preserved certificate serial, TLS reload, installed
RU acquisition, UID traversal, source/transport pins and post-fsync deadline crossings.
Evidence: `/mnt/data/family-connect-work/task-c-review-20261205-1504/pytest-47-final.raw.log`,
its JUnit file, `C-files.sha256`, `review-manifest.json` and source-only package. The package
does not contain private archives, state, keys or client identities. The earlier47-test run
is retained with its earlier source scope, not relabelled as the final source.

First-effect observation explicitly covers native signer dispatch only. API and publication
writes may occur earlier; absent dispatch is not proof of absent authoritative effects.
Every target result forbids reopening the old writer. Native owner acquisition still does
not establish completed issuance. Runtime cycle/publication bounds are finite and documented
in the target README; no indefinite-autonomy or automatic history deletion is claimed.

Receiver/load checkpointf34cbd770c9cf2a95ef394b4237982fae8bebafe is pushed and remote-verified.
Wire47533404749 is SUCCESS; Linux47533404772/phase047533404706 are IN_PROGRESS at15:08UTC.
The preceding cd6cf2c5 Linux/wire/phase0 all finish SUCCESS. Native fixtures remain uncommitted
work in progress until the single-operation integration is qualified.

The isolated1436 fixture's real installed Validator rejects its synthetic authority duration
as `AUTHORITY_VALIDITY`. Its state is retained unchanged. A new small1500 fixture, after a scoped
capacity check, uses corrected synthetic input construction and passes both actual native
Validators. The1500 partial receiver preparation then exposes group-writable code introduced
by the local source-package extraction, not production permissions. Only that candidate source
package is corrected to its intended root-owned read-only metadata with unchanged hashes.
Keys, identities and earlier chat registration are retained; recovery must validate them and
must not repeat key generation, key append, unit restart or completed business registration.

## Evidence and retained boundaries

Mapped-runtime checkpoint6c0691ef4889651a18e374fe3f2c9ab018881b2a is pushed and remote-verified.
A subsequent narrow admission-observer correction makes its `NATIVE_OWNER_ONLY` scope explicit
also for NOT_ATTEMPTED/UNKNOWN. It reports possible earlier API/publication effects, does not claim
their absence, and never authorizes reopening RU.38 focused composer/admission tests PASS in24.17s;
exact source/command/image and retained first test-expectation refusal are in
`B-native-effect-scope-tests-2.log` and `B-native-effect-scope-tests.log`. No accepted capture,
sender deadline or generic-reader guard is changed by this correction.

Private evidence locator: `mesh-composition-20261205-1334` under the existing
`/mnt/data/family-connect-work` evidence area. It contains bounded operational readbacks,
the fresh256-binding sender runtime match, actual installed receiver/mailbox/runtime
capsules, and native substrate observations. Keys, profiles, databases and raw capsules
remain outside Git.

The disposable stand has real PID1, SSH/PAM/logind, actual installed AWG/Xray/receiver
and mailbox applications and isolated synthetic state. It has no production network
route. Its native directory publisher uses the existing real gatewayruntime/SeedManager/
FamilyTLS core with the isolated packet provider; this does not attest production Telemost
or the full production MESH user path. Earlier preparation failures remain in the evidence
directory; they are not erased by a later successful preparation.

No full operation/evidence PASS is claimed yet. Production closure/capture/independent
verify/apply/admission are NOT_RUN. NL1 normal8443/API and client rollout are not accepted.
APK127 remains unchanged; physical upgrade requires the absent phone. Old126/desktop
RU-origin transition and an immutable new Linux version/catalog remain separate rollout
requirements; existing0.2.11 bytes must not be overwritten. RU remains sole writer/signer.
OWNER-free due renewal, reconnect and both-NL user paths remain NOT_ACCEPTED; OWNER-off
is unsafe. Do not start production CLOSE until the entire downstream chain and recovery
have passed, and do not reopen RU after an accepted successor authoritative effect.
