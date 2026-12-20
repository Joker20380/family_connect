# 20 December — full executor login/timer integration checkpoint

## Final selected-block result — one physical diagnostic, no SWITCH acceptance

**Production observation:** NEW recovery-20261220-090544-1c6a81ae, OWNER deadline
**21December08:59:59UTC**, HTTP08:59:30, grants/carriers09:00:00; organizational cutoff06:59:59.
At09:23:20 the finite OWNER SSH process exits255 after server-not-responding; its already accepted
Restart=on-failure policy reconnects09:23:25–27. No manual restart/replayed effect. New PID2748643,
NRestarts1 and invocation1f8f0f93d48849ec820b6e9772bf6970 are independently bound to the unchanged
finite configuration/deadline. Underlying timeout cause remains UNKNOWN, not a full-login lifetime PASS.
The custom build preflight's zero-restart assumption refuses first; it is replaced only after fresh
independent route/bindings/HTTP/load/timer/unchanged-strict verification09:31:56 by an exact verified
current-identity check. No finite security guard is changed. Strict waits through RENEWAL_WRITER_ACTIVE
within its existing bounded mode, then verifies the existing scheduled1797757748 transaction/CRL27632;
this is not another issuance. Material expiry20December13:09:36, next due11:39:36 remain unchanged.
Fresh existing-identity NL1 client09:35:18 passes profile200/import0/authentication, DNS3/3, HTTPS4/4,
mux/expected egress and exit0. OLD remains unextended; NL2 trafficFAIL is separate. No future PASS.

**Preparation:** the fresh isolated parent below passes the exact formerly failing preparer.
Final source13bf6bb4137285aa4ab2215f4fc42d90b8ac5ec6 is rebuilt in77.603444s, exit0,51-file capsule,
new preview-sandbox-39391e5377174968/test authority, no production credentials. Final-image import,
PAM, agent binaries, SSHD configs, source/runtime/key custody and consumer-unit checks pass.
A custom read-only check incorrectly expected fc-login/bash already installed; its refusal is retained.
The actual install_native_session contract requires unused UID/GID993, absent home/linger and /bin/sh:
those exact final-image prerequisites are independently confirmed. Installation/agent/PAM activation
stay at their existing runtime positions; no prerequisite is moved out of the full collect clock.
The final actual storage gate is14,526,885,888B (>12GiB),18,516,904 free inodes; OWNER reserve84,061s.
Fresh forecast, exact image seals, preservation and host admission all pass before boot.

**PHYSICAL:** exactly one full-native technical=True KVM3 run, operation
recovery-20261220-094151-6f6aa4ee; no component/tail substitution, fault injection, retry, rollback or
in-operation code change. Original live collection begins at guest monotonic126535223242ns and
takes5.461237s. Candidate/native plan, authorization, durable checkpoints and stage work remain
inside that original clock. Seven durable APPLIED stages end at QUALIFY_CONSUMERS; its successful
accept_command_stage return is collect+107.587913s. The next stage is not accepted.

First command-level refusal: **FULL_LOGIN_CONTROLLER_START_UNKNOWN**. The separately owned live
controller writes **REMOTE_REFUSED:RU:exit=255** during its real authorization read, before ready
and INSTALL_ACK. The command result retains UNKNOWN, no response, no readback and replay=false.
The later verify_live call sees absent evidence and raises FULL_LOGIN_CURRENT_PROOF_UNAVAILABLE:TypeError;
that is secondary, not the initial cause. The outer launcher reports
ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY. The precise SSH refusal cause is UNKNOWN;
missing controller environment/agent custody is a question to qualify, not a proven diagnosis.

Login dispatch begins collect+116.607690s, returns UNKNOWN at+119.967788s; failed readback ends
+120.731283s, executor exception at+120.746534s. No install ACK/witness or login APPLIED is claimed.
SWITCH, four successor bindings, ordered timer holds, writer/HTTP drain and own-timer restore are
**NOT_RUN**. Independent controller exit/descriptor-cleanup proof is **UNKNOWN**; later VM shutdown
does not manufacture it. Full collect→SWITCH inside120s is **not measured/not achieved**.
No new modifying effect follows the refusal or original deadline. Natural-run was not entered.

Outer worker OS exit1 is independently observed/reaped, publication_error=null, worker_stopped=true.
All three guests acknowledge flush and report GRACEFUL_POWEROFF; host process cleanup confirms no
remaining guests. Flush/shutdown durations are UNKNOWN, not zero. Aggregate lifecycle process_evidence
remains UNKNOWN. Host acceptance is NO_GO/NATIVE_FULL_PHYSICAL_VALIDATION_FAILED. Full host span is
252.398625s, including setup; it is not the successor120s budget. Sandbox production connections/
mutations are **0/0**. Failed images, authority and UNKNOWN are retained; there is no second attempt.

### Actual call map and timing

`owner_week_issuance_launch.host → admitted_host → inside → run_native_executor`
uses genuine initial fixture setup/schedule, then `issuance-native-runner-start → run_native_executor
→ native_executor_request → full collect → native plan/admission/signed authorization → StageExecutor`.
`continue_native_execution(technical=True) → execute_native_stage → DurableDispatch → independent
readback/resolve → accept_command_stage → collect_boundary` reaches the full login dispatch.
`PinnedPrimitives.prepare_login_launcher → full_login.prepare → systemd-run controller → serve
→ StageExecutor.from_native_context → FullLifetimeController → FullContext.controller_scope
→ executor.authorize → verify_disposable_environment → RU read` is the observed failing branch.
Thus actual reconstruction is exercised, but continuation with proven live controller is not qualified.
Source/offline repeated inspect, history/fresh-readback separation remain qualified by earlier tests;
this full physical run does not reach successful login resolve/repeated inspect or cleanup acceptance.

The existing native_execution_timing records45,387 main-runner spans plus the separate controller
stream. The following is one disjoint wall-clock partition of collect→exception, not a sum of
inclusive function spans. Priority: fsync, ledger IO, authorization, command/result intervals,
other independent/boundary reads, then unattributed gaps. Controller work overlaps the parent
command wait and is not added again. Workload is idle/no external client load, not zero internal work.

| Disjoint measured interval class | Seconds | Qualification |
| --- | ---: | --- |
| Commands/dispatch bodies | 32.680810 | Includes native read-only commands; not proof of APPLIED |
| Independent/boundary readbacks | 57.900393 | Same-boundary nested reads counted once |
| Admission/authorization checks | 17.431543 | Includes actual signature/target checks, no off-clock relocation |
| Durable ledger IO, excluding fsync | 2.595948 | Existing ledger only |
| fsync wall intervals | 3.096750 | Excluded from all other rows |
| Other work/unattributed gaps | 7.041090 | Internal composition/profiler cost not independently separated |
| Total collect→exception | 120.746534 | SWITCH NOT_RUN; not a successful budget |

Stage envelopes (subsets, never added to the table): QUALIFY_CONSUMERS33.392329s,
VERIFY_NEW_ROUTE18.299336s, STAGE_NEW_ROUTE18.094328s. Real command boundaries relative to collect:
NL1 grants18.304708→19.355220s; NL2 grants22.693995→23.638853s; route prepare29.633485→33.134357s;
forward38.473251→41.277627s; stage consumers68.162279→72.780453s; qualification87.217964→105.413812s.
Those command completion boundaries are diagnostic; independent resolutions supply the seven
accepted stage records. No dispatch timestamp substitutes for SWITCH.

Concrete next optimization after correcting/qualifying controller authorization: consolidate repeated
authenticated same-boundary readbacks (57.900393s) into independently nonce-bound batch observations,
preserving each command/source/identity check and not caching through lifetime loss. The actual
qualification command alone consumes18.195848s; measure its physical subprocess/read costs rather
than claiming local microbenchmark savings. No optimization or second VM is performed in this run.

### Evidence, preservation and remaining boundary

Private root: continuity-full-20261220T0903Z/single-pass. `physical_counterexample.py` is an executable
read-only check of the actual retained failure/UNKNOWN/absent ACK/no-second-attempt chain; it does
not rerun an effect. `shutdown-readonly` extracts receipts with debugfs after confirmed shutdown;
original disk inode/size/mtime remain unchanged. `full-timings.json` SHA256
07b6051bf9d7f62a031b6e9f10f65c20f0ab83f2e561a76b47d04ae292eb7640 contains all measured boundaries.
Host preservation verifies42 pins/19 historical images/3 retained failure images unchanged.
The broader protected registry additionally retains43 pins,65 historical CAS, existing archives,
new authority/manifests and all UNKNOWN. Obsolete unbooted images are losslessly archived after
decoded hash/size/stable-original/fsync checks. The initial stat-check refusal is retained and
reconciled by independent archive verification, not recompression/replay. Only own reproducible
scratch is retired; no protected authority or uncertain physical image is removed.

SOURCE: full-login v4/full timers are wired, production callers/frozen pins unchanged. OFFLINE:
24 parent/capsule checks and14 affected technical-launch tests pass; unchanged large suites not rerun.
PHYSICAL: exact preparer plus one full run as recorded, login startup UNKNOWN and SWITCH NOT_RUN.
PRODUCTION: separately qualified finite continuity/client observation above, no R2 derivative deployed.
Remaining: successful full controller authorization/lifetime and repeated-inspect/fresh-observation/
reconstruction qualification, successful original120s SWITCH+bindings+restore+cleanup, then separately
authorized natural-run/full R2 gates. Laptop-off renewal/directory/registration/control autonomy is
still the explicit final criterion in PLAN, not proven by this finite channel or diagnostic.
The single diagnostic allowance is consumed; a new physical attempt needs new authorization.
No product version, release artifact, deployment or rollback changes accompany this checkpoint.

## Prelaunch technical-mode regression — reproduced and fixed before any boot

The exact full preparer actually completes with fresh isolated parent: all three final role images
PASS, exit0,91.390485s, physical_attempts0. This closes the original expired rendering-parent gate.
Source preflight checks51 exact capsule files/imports/binaries/libsystemd/pidfd. Fresh storage forecast
is18,165,891,072bytes free,8.5GB peak increment,2.8GB retained images plus0.95GB archive reserve;
OWNER remaining85,088s exceeds the two-hour organizational reserve.

Before KVM, actual native_configuration and full launcher counterexamples reproduce an independent
technical-mode bug: configuration still contains four intentional interruptions/concurrency probe,
and the full launcher starts a second executor after the first interruption. Two tests fail on the
delivered source; this is SOURCE, not an actual VM failure. The correction only excludes injected
faults/concurrency and automatic restart for technical=True. Nontechnical qualification and all
security/admission/clock guards remain unchanged.14 affected configuration/entrypoint tests pass.

No stale image is launched. The original unbooted images/authority are retained via the existing
lossless zstd contract: original seals, decoded size/hash, stable-original check, fsync, durable proof,
then removal only of own raw representation. Reproducible clean-base/empty overlays/rootfs scratch
is removed only after reference checks; keys, archives, receipts and UNKNOWN remain. A fresh exact
capsule build and actual >12GiB/final-image launch gates still precede the one unused KVM allowance.

## Fresh isolated rendering parent — SOURCE/OFFLINE checkpoint

`owner_week_disposable_parent` constructs a new rendering-only descriptor from approved code and
schema inputs. It does not update the12December seed or call it current. Four new test keypairs
are generated inside an inspected networkless, unprivileged container with only its own key directory
mounted; actual exit0 is checked and the stopped container removed. Test key custody and authority
remain outside Git. Source-only historical inputs supply runtime/helper bytes and rendering schema,
never test grants or an accepted predecessor. New grant fingerprints and OWNER public identity
are disjoint from the historical production inputs. Actual image/VM authorities remain separate.

New parent preview-isolated-parent-7f72d5f1d0754493 is created20December09:18:02UTC, with coherent
seven-day rendering windows. This is a disposable rendering contract, not the24h production scope.
Its source/custody/manifest hashes, files/config/wrappers, OWNER/watchdog, grant roles and runtime
are validated before unchanged prepare_generation/validate_parent_window. Flags explicitly state
rendering-only, NOT_INSTALLED and NOT_COLLECTED; none grants full admission.
The failed exact private preparer has a separately hashed derivative `prepare_full_v2.py` that accepts
this validated input; historical preimage/provenance remain retained. Its real parent-only host
entrypoint passes fresh input and refuses expired/future/mismatched/foreign inputs before any image
or KVM.24 addressed tests pass,80 unrelated cases deselected; full-login/timer suites were not rerun.
Actual final-image preparation, final prerequisites/storage and one KVM diagnostic remain pending
at this source checkpoint. No full clock has started; component timings are not full measurements.

## Continuation from d3c1f174 — production continuity first

At09:03:46UTC the old organizational cutoff had passed; no build/VM began. Fresh bounded NEW
adapter/unchanged strict09:04:32 confirms scheduled1797747841, CRL27631, COMMITTED/CLEANED3/3,
no owners/active writers, four bindings and live OWNER1364353 with original20December10:44:59 expiry.
The immutable new finite plan is recovery-20261220-090544-1c6a81ae, SHA256
7c27d871140612298b0f9662d29843e8aac7cbebc8c804a87a3b7f2dccb75343; review hash
cff33d681c3671f89f905a6b62f0f9a514825a54f714488cb6172bbc8f3d5bbb.
All exact resources, commands, source/preimage hashes, expiry and own cleanup are retained privately
in continuity-full-20261220T0903Z/review-before-effects.json before effects. The accepted17December
live-successor admission passes; seven derived programs normalize to19December sources, and the
finite services/verifier/observer remain byte-identical. No full-login/timer derivative is deployed.

New55212/55196 routes/grants/OWNER are independently verified, four consumer probes pass, rebind
is independently CONSUMERS_REBOUND, and accepted finish-current restores only recorded own holds.
Post-readback09:09:05 confirms original timer definitions/enablement, HTTP/load, bindings and strict.
OLD remains live/unchanged. NEW OWNER expires21December08:59:59UTC, HTTP08:59:30, grants/carriers
09:00:00, within24h from fresh creation; organizational cutoff21December06:59:59UTC.
Actual automatic scheduled-1797757748-aeeb4933fdd6373c passes strict09:12:01: CRL27632,
COMMITTED/CLEANED3/3, material expiry20December13:09:36, next due11:39:36. This is issuance, not
NOOP; no manual renewal or directory effect. Future observer outcomes are not claimed.

Existing-identity NL1 client09:13:22 passes profile200/native import0/authentication, DNS3/3,
HTTPS4/4, mux/expected egress and exit0. Initial system-Python RNS import refusal occurred before
any request; the next sample recorded HTTP502 and no traffic run. Both remain intact. Bounded
journal reads timed out and remain UNKNOWN; later independent state confirms listening HTTP and
new natural transaction. The new post-stabilization client is not a replay of an uncertain mutation.
NL2 trafficFAIL is separate and unrepaired. CA/trust/client identities and protected receipts stay
unchanged. No release/version/public artifact changes; no production rollback was executed.

SOURCE full login/timers remain integrated. Disposable parent initialization, exact preparer gates
and the single unused KVM3 diagnostic remain unfinished at this continuity checkpoint. Natural-run,
R2 and laptop-off server autonomy remain unproven. Continue only this selected block.

## Earlier continuation from aad48242 — source integrated, mandatory preboot refusal

**Final state: INCOMPLETE / PREBOOT_BLOCKED / KVM NOT_RUN / R2 NOT_ACCEPTED.** Source integration
is published as `d7d44636019b15d40ce79712beace33d75e19860`, with the remote SHA verified.147 addressed
tests pass in the existing locked environment; one separate exact expired-parent regression passes.
Full UID993 admission and reconstruction with a surviving broker are not physically qualified.
The one permitted full technical KVM3 diagnostic remains unused, not failed or retried.

Fresh full prebuild checks verify the50-file delivered capsule, full backend import hashes,
libsystemd symbols and real pidfd support. Capacity before build: LinuxData18,182,000,640B/free
inodes18,518,647; root8,064,208,896B/free inodes8,558,330. Conservative forecast is8.5GB peak,
2.8GB retained images plus0.95GB archive headroom; forecast post-build headroom exceeds12GiB.
OWNER remaining lifetime is explicitly checked against the unchanged two-hour organizational reserve.
No complete images exist, so final-image UID993/PAM/agent/SSHD and actual pre-VM >12GiB admission
are NOT_RUN, not inferred from that forecast.

Actual full-image preparation stops at **20December05:45:36UTC** with unchanged
`PREDECESSOR_EXPIRED_OR_FUTURE`. The path is `prepare_full.host → prepare_generation(rendering, now)
→ validate_parent_window → validate_window`. The historical rendering seed was created
12December08:32:54UTC and its forwarding window ended **19December08:32:53UTC**. This is the
fixture initializer's expiry, **not** the production OWNER expiry. Refusal occurs before image
generation, fresh VM authority, full collection or execution. No parent timestamp was rebased,
no alternate parent silently substituted, and no second preparation or launch attempted.

The executable private `preboot_counterexample.py` repeats the unchanged read-only guard with
the exact retained inventory/trust hashes and recorded failure time; `preboot-refusal.json`
contains its result. The next concrete prerequisite is a qualified fresh isolated rendering-parent
initializer/input satisfying the unchanged contract, not another controller review or a deadline
extension. No full-path largest-cost ranking or physical120s optimization can be justified yet.

| Classification / interval | Seconds | Evidence and limit |
|---|---:|---|
| PHYSICAL isolated v4 installer + signed ACK | 1.716775 | DurableDispatch effect boundary; source admission fixture, not full path |
| PHYSICAL first independent reader | 1.018093 | Adjacent non-overlapping interval; same isolated fixture |
| SOURCE full-image preparer until guard refusal | 0.465006 | Outside full collection; no images or VM |
| Full original collect → last confirmed stage / SWITCH | NOT_RUN | No full collection or confirmed full stage |
| Full command/readback/authorization/ledger/fsync/gaps | UNKNOWN | No full native_execution_timing stream exists |
| Full holds, writer/HTTP drain, restore | NOT_RUN | Idle fixture workload; no full transition or injected traffic |
| Full VM OS exits, flush, shutdown | NOT_RUN | No VM process; source fixture exits/cleanup are separate evidence |

These intervals are not summed into a full budget. The existing native_execution_timing includes
the new login/controller/protocol boundaries for a later admitted run; its absence is not zero cost.
Sandbox production connections/mutations remain0/0. Protected-registry closeout rechecks2,143 files,
43 pins,65 historical CAS manifests, six newer manifests and six archives, plus the prior129 evidence
files. All authority/UNKNOWN records remain;25 exact stopped own fixture containers are removed after
identity/network/mount/Pid0 checks. Shared images and external receipts/keys remain. No protected
file or authority was deleted. Closeout free space: root8,065,376,256B/inodes8,559,133;
LinuxData18,180,046,848B/inodes18,518,550. Small own failed-preboot/pytest scratch remains preserved.

Full-disposable login v4 is wired into the existing StageExecutor/DurableDispatch, not a parallel
APPLIED journal. Component v3, production callers, frozen helpers and pins are unchanged. The new
controller is a separate user service owning the live pidfd and witness worker until technical
completion after timer restoration. Its final close checks worker/descriptor cleanup and an actual
successful systemd process exit; late errors cannot produce technical completion.

The original conflict was reproduced through real DurableDispatch: install once, first resolution
APPLIED, then inspect raises `REVIEW_REFUSED:UNKNOWN_OR_CONSUMED_NO_REPLAY`. The original exact-type
stage gate also rejects the component verifier. These are isolated fixtures, not KVM attempts.

The replacement separates one-time install/live verification, signed historical evidence and fresh
read challenges. Historical checks verify authorization, original inventory/admission, persisted
native context, command/stage bindings, signed install ACK, signed semantic observation and causality.
They execute no installer or reader and do not consume a challenge. A current proof failure is a
continuation refusal, not a fabricated changed historical verdict. Request/ACK loss records a
fail-closed UNKNOWN marker, never APPLIED. Accepted terminal records remain unchanged.

```text
native_executor_request → full_timer_binding.bind + full_login.bind → signed command catalog
StageExecutor / from_native_context → same full catalog + original inventory/admission/collect clock
PREPARE_LOGIN_LAUNCHER → full_login.prepare → owned controller service → v4 installer
independent reader → controller(pidfd, typed command, protected properties/files) → signed observation
DurableDispatch.resolve → live challenge/ready check → authenticated semantic verification
DurableDispatch.inspect → deterministic historical verification (no installer/reader)
accept_command_stage → fresh readback + exact full verifier provenance + live terminal gate
collect_boundary → new independent challenged reading; no installer replay
SWITCH / VERIFY_BINDINGS / RESTORE_OWN_TIMERS → retained ordered timer integration
technical completion → controller worker/fd close + actual OS exit → stop before OBSERVE
```

The networkless physical fixture reaches resolve → three stable inspect calls → another fresh
observation → actual accept_command_stage → idempotent terminal read → actual next collect_boundary.
It also verifies history after controller close and DurableDispatch reconstruction. One installer,
four successful readers, then one rejected read after close; worker stopped, both owned descriptors
closed. **Its full admission/predecessor are source fixtures**, not qualified UID993 full admission.
Separate real process/filesystem cases reject descriptor loss, OWNER death, source/config/unit change,
controller close, partial install, lost ACK and a late result-publication collision. Actual controller
SIGKILL after the installer exited leaves no login resolution and no login stage terminal (OS137).
Earlier fixture setup errors remain preserved separately, not counted as positive qualification.

Native-context source reconstruction restores the exact full catalog and original monotonic clock;
it creates neither installer state nor a controller, and still rejects a new effect at +121s.
Its explicitly substituted admission fixture is not a full admission claim. The actual full
authorization/preboot/physical route still has to pass in the single diagnostic.

Private continuation evidence: `/mnt/data/family-connect-work/full-login-continuation-20261220/`.
No product version, installed/public artifact, production helper or security guard changes. KVM3
allowance remains unused. Latest production read remains04:22:43UTC; no manual
renewal, no post-due observation yet, and no new issuance claimed. OWNER10:44:59/cutoff08:44:59UTC.

## Earlier timer-only checkpoint (retained evidence)

## Result and scope

**FULL-EXECUTOR-LOGIN-TIMER-INTEGRATION-R1 is incomplete.** Ordered timer source wiring is
implemented; full login lifetime wiring is not. No full diagnostic attempt was made, and no new
collect→SWITCH number or120s claim exists. Natural-run and R2 remain NOT_ACCEPTED.

The requested branch exists in the existing dad9 worktree, at initial clean
`28552781b686550e7255f64109fb8b879d245265`. The project-root checkout was separately on main;
it was only inspected, not changed. No branch switch, new worktree/session or delegation occurred.
Product versions, installed services, public artifacts/catalogs and invitation downloads were not
changed. This is a source checkpoint, not a deployment or release. No production authorization
was issued; no old consumed effect, manual renewal or directory repair was executed.

Private evidence is outside the checkout at
`/mnt/data/family-connect-work/full-executor-login-timer-r1-20261220/`.

## Fresh continuity — PRODUCTION read-only

One bounded block uses the current19December adapter/immutable plan and unchanged strict helper
with its accepted90s bound. RU04:22:34UTC shows scheduled-1797737934-f79b5eb7fa40a73a COMMITTED,
no owner. Strict04:22:43UTC verifies CLEANED3/3, CRL27630, current trust/material and directories.
Leaf/CRL expiry is07:39:34UTC; policy due06:09:34. This is a real scheduled transaction, not a NOOP.
Four NEW consumer bindings and independent HTTP/load process/socket bindings pass. Both timers
are enabled/active/waiting. No fresh client data-path test was run; NL2 trafficFAIL remains separate.

Current generation is recovery-20261219-110403-7dc65abe, ports54212/54196. OWNER PID1364353,
InvocationIDa55e64e11746463cb748a26f3aaf6c8b, NRestarts0 is active/running. Its config hash is
`2be3c80d96777d764e906ed60405e8268e4cfb9f2f344b40d6e4eab0c628628a`.
Expiry remains **20December10:44:59UTC**; HTTP10:44:30 and grants/carriers10:45:00. At the OWNER
read04:22:46UTC, remaining time was22,932s. The organizational long-work cutoff is08:44:59UTC;
it does not alter any security deadline. No incident or exhausted reserve was observed, so no
successor proposal/apply was performed. These observations are timestamped, not an end-of-day PASS.

## Timer changes — SOURCE

`owner_week_full_timer_binding` binds methods only on a full disposable `PinnedPrimitives` instance
whose predecessor has DISPOSABLE_BASELINE and the checked disposable runtime profile. The frozen
class, production callers, existing emergency adapter, login implementation and pinned hashes stay
unchanged. Binding occurs before catalog signing, at StageExecutor construction and before rebuilding
the signed catalog during `from_native_context`. Late binding to an already-built old composition and
replacement of bound methods refuse. Source manifests and the delivered-capsule file list include the
new module and ordered implementation; preboot compiles the actual reader and verifies provenance.

The common ordered composition builder is shared with the existing component, but neither component
execution nor component admission is called. No `full_r2_admission=False` value is promoted. The full
runner continues to use its original collection, authorization and durable ledgers in their existing
positions. SWITCH's signed catalog hash now binds its hold/start/worker/reader chain, not just worker
text. All derived programs retain their own provenance; frozen programs remain unchanged.

`persist_intent` records verified staged-active originals and the independent ordered prestate while
renewal can temporarily hold directory inactive. This is expressly `own_hold=False`; the later
ordered acquisition must still drain renewal, observe directory restored by its finally, and obtain
its own stop intent/ACK. An arbitrary inactive timer, missing writer PID/invocation, changed enablement,
foreign plan or prior hold cannot be used. The existing active-original requirement remains for
unbound/production paths. No inactive state is relabeled as an applied own hold.

The full timer reader uses ordered independent hold validation. After restoration it uses the
existing bounded ordered confirmation before/after the native projection, waiting read-only for a
real automatically running renewal/finally. Partial restore/lost ACK remains unconfirmed. Restore
itself still runs through the existing StageExecutor, DurableDispatch and durable ledger; no parallel
APPLIED journal was introduced. Original RU boot/window/inventory hashes are retained for late
read-only checks; effect admission still rejects an expired original120s clock.

## Actual call map and remaining login gap

```text
native_executor_request
  → PinnedPrimitives → full_timer_binding.bind → signed full command catalog
  → StageExecutor → persist_intent → DurableDispatch → native actions
from_native_context
  → original saved inventory/admission → full_timer_binding.bind → rebuilt catalog
STAGE_CONSUMERS → derived recovery.stage → tc_stage / bound original definitions
SWITCH_CONSUMERS → switch_consumers_once → ordered_rebind
  → renewal stop/ACK → renewal drain/finally → directory stop/ACK → independent held reader
  → guarded native worker → existing independent SWITCH/VERIFY_BINDINGS acceptance
RESTORE_OWN_TIMERS → restore_owned_timers → finish_current → tc_restore
  → full read_holds → ordered before/native projection/after → verify_restored
PREPARE_LOGIN_LAUNCHER [STILL OLD]
  → prepare_login_launcher → install_bound_login / owner_week_login_adapter
  → read_bound_login → NativeCommandAcceptance.login [raw ExecStart equality]
```

The last line is **not integrated**. The unchanged LifetimeController rejects a full-executor mode
before filesystem/process effects with `REVIEW_REFUSED:PRODUCTION_ENTRY_DISABLED`. This was recorded
as a source integration refusal, **not** a KVM preboot/attempt or a production rejection. The accepted
component context binds post-setup/component collection and is not full admission.

Important remaining work is not a flag change: full-context inventory/authorization/stage/command
intent verification; typed-command login catalog/readers; live controller/pidfd across the required
independent reads; and cleanup/late-error gating. DurableDispatch reevaluates saved resolutions and
StageExecutor independently rereads accepted resources. The current component controller consumes
its one reader proof; directly substituting it would break those full entrypoints. Persisted JSON
cannot resurrect a lost controller/pidfd, including after an intentional executor interruption.
These requirements are not implemented or qualified by this timer-only checkpoint.

## Validation — OFFLINE and PHYSICAL kept separate

The existing mesh-migration test environment exactly matches both `control/requirements.lock` and
`device_identity/requirements.lock`; no environment or image was installed or built.

- 180 addressed full-timer/backend/durable-recovery/initial-context cases PASS, no skips. This includes
  the actual StageExecutor preboot/candidate/catalog composition without effects, actual
  `persist_intent` branch, source guards and original-clock reconstruction negatives.
- 18 ordered timer tests PASS, no skips, in a separate process with its exact frozen fixture bundle.
- 17 login binding/capsule/import/source-composition tests PASS, no skips. They check import closure
  and preserve component-only refusal, not full login acceptance.
- One existing-image networkless container exercises the **new full timer reader entrypoint** under
  a real private systemd user manager, real processes/files and unchanged serializer. Eight cases
  PASS: automatically triggered renewal/finally, independent post-finally restore, foreign inactive,
  both start-ACK losses, incomplete restore/no next effect and acceptance negatives. Actual container
  exit0/Pid0/not-running is independently recorded. This fixture has inert PKI/SWITCH and a private
  root user manager, **not** the UID993 full executor or KVM3. Sandbox production connections/mutations0/0.

Initial exploratory system-Python results are not the locked gate. A combined run also refused97
fixtures with LEGACY_TOOL_LOCATION because two different retained tool roots shared one process's
pinned import cache; its log is retained. The final gate separates those roots without changing the
guard. One new test initially expected the wrong authorization refusal; the actual unchanged refusal
was PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED, and the assertion was corrected. No effect was retried.

## Measurements and diagnostic allowance

No KVM image set, fresh full test authority or native operation was created. Integration prerequisites
are open, so the one permitted KVM3 allowance is **unused**, not failed or silently consumed by the
systemd fixture. Full-native original collection→SWITCH, command/admission/ledger/fsync costs, drain,
final timer restoration, OS exits/flush/shutdown are **UNKNOWN/NOT_RUN**. No previous component number
is reused as a fresh full measurement. No physical120s saving or largest-full-cost ranking is claimed.

Earlier read-only intervals (not repeated in the continuation) were RU1.455441s, strict aggregate
8.621641s including its internal reads, scheduler0.946765s, four bindings/HTTP/load1.221929s,
timers1.140754s and local OWNER0.026963s. Earlier isolated timer restore confirmation was0.541016s,
including fixture renewal/finally wait, not full restore cost. None establishes a full budget.

Next engineering work is full lifetime integration, not a performance claim. Once safe and admitted,
measure the single full path with existing `native_execution_timing` (now also names the new timer
adapter functions), retain disjoint costs and stop at first refusal. Natural-run and exact-source
full R2 still require their own gates; this block cannot establish laptop-independent autonomy.

## Preservation, delivery and rollback

Initial storage: root8,061,706,240B/8,559,325 free inodes; LinuxData18,260,017,152B/18,524,321.
The systemd check reuses the already present pinned image. A fresh capacity check reserves512MiB
for this bounded test and still leaves strictly more than12GiB; this is **not** a KVM3 image-build
forecast or post-image launch admission. No images, archives, CAS chunks, keys or authority were
deleted, repacked or changed. Original UNKNOWN/lost-ACK failures remain in private evidence.

The protection registry and final cleanup/storage receipt are kept with the private task evidence.
Closeout verifies43 pins,65 historical CAS manifests, six newer manifests, six archive hashes/custody
records and2,143 protected file hashes, including retained authority and original UNKNOWN evidence.
Archive bytes are checked without decoding or recreating raw images; the prior full decoded
verification remains historical, not repeated. The task's exact stopped, exit0/Pid0 container is
removed after checking image/network/mount identities; its shared image and external evidence remain.
The first retirement check stopped before deletion because Docker returned identical mounts in a
different order; exact destination-keyed equality then passed. Both check records are retained.
Final filesystem observation: root8,047,579,136B/8,559,175 free inodes and
LinuxData18,240,331,776B/18,522,987. Task allocation is19,632,128B; no1GiB growth or10% headroom loss.
Small reproducible pytest fixtures remain private because a complete privileged reference census
is unavailable; retire them only after preserving failure receipts and checking process/open-file/
mount/backing consumers. No blanket prune or deletion of ambiguous state was performed.
Only safe source/tests/docs enter Git. No release key, client profile, product database, test private
authority or raw private readback is staged. No production rollback is needed because nothing was
deployed. To withdraw this source-only timer checkpoint, use an ordinary reviewed revert; do not
rewrite history or reuse any operation/capsule compiled against the changed source manifest.

The earlier timer-only checkpoint state was **INCOMPLETE / full login OPEN / KVM NOT_RUN / R2 NOT_ACCEPTED**;
the continuation and its exact preboot refusal are recorded at the beginning of this report.
The PLAN autonomy criterion explicitly requires server renewal, directory, registration and necessary
control operations to continue with the laptop off; the finite production channel does not prove it.
