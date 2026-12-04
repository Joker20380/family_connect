# NL1 MESH control relocation — preparation checkpoint,3 December2026

## 4December02:08UTC — finite reconnect, natural renewal and exact composition check

During the source work the original OWNER2232 process exited255 at01:21:51UTC with an SSH
server-alive timeout to RU. This is the observed transport failure, not proof of a provider cause.
Renewal invocations577f08f2c6354cf5b26ba8a514a17b46 and5ac699afac3f42fdb5fbb4dff2efd88d returned
FAIL_CLOSED/REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED. Their operation IDs remain UNKNOWN.
Fresh coordinator and all three independent node readbacks retained scheduled1796338366
COMMITTED/CLEANED/unowned; no old manual/scheduled operation was replayed.

Recovery stayed inside the existing permission: after retaining prestate and briefly holding only
renewal/directory timers, verify no active oneshots/ownership, verify stale socket inodes have no
listeners, unlink only those owned sockets, and reconnect the same pinned SSH command/endpoints.
New user unit `fc-mesh-owner-control-reconnect-20261204-0145.service` has invocation
d1ddc194056b4d65af6ecb0470f7559b, Restart=no and a remaining RuntimeMax ending before the original
04:30UTC authorization. No new grants, key/route/source/SSH-policy/resource changes or automatic
extension. Independent readback confirms all grant and route bytes unchanged. The load service
was restarted once to remount replacement socket inodes; UID994/GID982, CPU5%,96MiB,6s stay intact.
An initial post-restart guard compared volatile ExecStart status fields; its refusal is retained.
Read-only reconciliation checked stable argv and actual mount inodes, without another restart,
then restored original timer policies. No own holds remain. The original failed2232 unit is retained.

The next **natural**, unforced poll01:52:52 invoked e67634c21a0d475998b4cf2131010313 and created
scheduled-1796349172-8eb005b411f46d2e. At01:54:23 it reported COMMITTED. Independent terminal archives
verify CLEANED and no owners on RU/NL1/NL2, floor27504, leaf/CRL through05:53:33UTC. Authority and
identities are preserved. A read during NL2_QUIESCED was retained as in-progress, not classified as
a failed renewal or reused as terminal evidence. This successful renewal is still **through OWNER**.
Next due opens04:23:33, estimated natural poll04:37:52, after the current transport hard stop.
The concrete08:30 continuation remains only a proposal requiring a separate decision.

One private source-bound NL1 diagnostic, after this renewal, preserves existing protocol checks and
timeouts, adds only safe stage/category/duration/session-hash observation, and leaves public APK127
unchanged. Exact common-source manifest c0007c08 is verified file-by-file; pinned original tcp/mux
inputs are reused. The private overlay passes bootstrap and native probe tests. Initial noexec fixture
and invalid synthetic HELLO-ID fixture failures remain preserved; only those fixtures were corrected.
The resulting binary aa35836b accepts HELLO, TRANSPORT_READY, BYE and complete in5.076s, correlated
with56 events in gateway invocation35cc319599bd451eb6b268ccd8dcdad9. This one observation passes
directory/import, Family authentication, HTTPS4/4, DNS3/3 and expected egress. A subsequent single
NL2 probe on unchanged binarye113e7e9 passes the same full path. Both preserve the existing identity,
use ordinary MESH for user traffic and reap their processes. There is no retry-to-green, gateway
restart or timeout increase. The earlier bootstrap rejection/EOF causes remain UNKNOWN; this PASS
does not explain them. These are readiness/bootstrap paths, **not normal NL1 API acceptance**.

Load recovery is not declared stable: two restricted reads under the real lightweight sandbox pass
in4.100s/4.900s, but the live collection window includes a one-node sample followed by two complete
fresh samples, and the01:55 observation again has nodes={}. All samples remain retained, cause
UNKNOWN. No resource/deadline relaxation or substitution of the root reader for load acceptance.
[Independent operational evidence](2026-12-04-mesh-owner-reconnect-renewal.receipt.json).

Migration runtime ab10ee0187d5a0c2770bcb38129601ffbaa039c7 has216 scoped root and26 context PASS.
The final exact mailbox/PAM fixture0200 is repeated only because shared dependency files changed
after0114; loaded native/late effect/discarded ACK/replacement controller and readonly repeat pass.
Independent strict-SSH readback verifies all10 delivered mailbox files and3 static/HTTP files
against the exact candidate capsules, ownership/modes/nlink and cleanup. Production mailbox,
paid-watch and gateway invocations remain unchanged by the fixtures. This remains partial operation
qualification: **no production entrypoint is closed, no full closure/capture/admission or cutover**.

phase047244815269 (both jobs) and wire47244815434 succeed. Linux47244815414 remains pending.
Separate native-support47244815440/job144745257364 fails at unchanged handoff setup in
test_native_sigkill_capture_controller_preserves_partial_and_releases_owned_locks[True]: expected
HANDOFF_OPEN_CAPTURE_DENIED, observed MANUAL_RECONCILIATION_REQUIRED, before its SIGKILL scenario.
Artifact15792693036 (SHA2564f91f058…) is retained. The underlying setup refusal is not established by
that assertion; do not call it flaky, retry it unchanged, weaken guards or reopen support-only75.
Writer/signer/all authoritative state stay RU. Normal API8443, rollout and complete sender/receiver
proof composition remain unaccepted. Single engineering NEXT: installed sender-unit/lifetime and
alternate-path/downstream closure composed with these actual components, then capture/verify/live-fence
admission. OWNER cannot be switched off. Main and separate HA/support/custody/onboarding are unchanged.

## 4December01:33UTC — static/HTTP and mailbox/PAM composition checkpoint

The fixed RU source set is independently read from installed paths: active HTTP58c5, legacy
HTTPef9f, access-api16e5, chat-sync7423, paid-reconcileff46 and disabled restricted-sync9faa.
No excluded host is contacted and the disabled sync is never started. New static CLOSE preserves
these exact originals and atomically denies canonical Python/archive dispatch after accepted local
HTTP retirement. Controller loss after replacement continues the same intent; completed repeat never
replaces files. This is not a complete sender or loaded-session proof and does not touch paid-watch.

Small NL1 stand0124 uses all six actual RU generations in isolated mount/network namespaces and
the exact HTTP infinite-stop/mixed/no-SIGKILL lifecycle. Premature static CLOSE refuses before any
replacement. Genuine HTTP retirement then permits static closure, all six canonical manual commands
return75, the original unit cannot start, and the composed HTTP proof verifies original archive bytes,
current closed dispatch and unchanged seven UNKNOWN markers. Production gateway/mailbox/paid-watch
invocations are independently unchanged; own HTTP/anchor units are inactive and removed. This is
not a full cohort proof, production capture or activation. No synthetic CLOSED documents were used.

Mailbox stand0114 uses a separate exact NL1 SSH/PAM wait-only profile, the actual venv/-B/native shape,
journal/key/lifetime binding, late accepted write after CLOSE and discarded ACK. Its controller dies
after wait-intent; replacement observes the completed session and repeats without signals/RPC/effect.
The generic register argv contract is not broadened. Original historical outcomes remain UNKNOWN.

Four direct regressions reproduce the previous full-proof parser accepting expired/future observations,
foreign participant and missing deadline. The same proof schema now requires the exact operation
deadline and physical role; partial static/mailbox/PAM proofs still fail. Whole-state `continue` and
read-only `reconcile` distinguish not-started, retained partial and independently verified completed
capture after response loss. No discarded partial state, repeat business effect or admission token.
216 scoped root checks and26 host-context checks PASS; mandatory CI for the successor remains pending.

The actual production sender-unit and alternate-launch cohort is not retired. In particular canonical
CLOSE cannot certify already-loaded chat-sync/paid-reconcile SSH work or a generic launcher bypass.
No full closure producer, capture/verify or live-fence admission has passed for production. The next
engineering step is exactly that missing cohort/lifetime composition, not another HA campaign.
Normal API8443, client rollout and full NL1 traffic remain open independent acceptance requirements.

## 4December01:12UTC — mandatory actual mailbox, not full closure

New `capture_mailbox` pins the installed7e575dd6 native and5276c4de/a0c7513c messenger modules.
After admission, the child preloads these sealed modules before executing native bytes; the native
`ROOT/app` sys.path insertion cannot redirect the imports. The ordinary lock, sequence/expiry,
atomic replacement, fsync,0640/group and ACK algorithm is unchanged. Register matching is unchanged.
Canonical installer validates exact source/import/interpreter/policy/package bindings and preserves
the SSH `python -B accept_membership.py` contract. It does not attest alternate launch paths or
already-loaded code. Generic launcher bypass and sender/static closure remain required inputs.

41 targeted root checks PASS. Private small real NL1 SSH/PAM fixture0111 uses exact installed bytes
and a mount-isolated mailbox with synthetic keys only: packaged nonempty publication and exact ACK,
stale refusal, old Python loaded before replacement/CLOSE completing its late sequence2 write with
discarded ACK, subsequent SSH/manual refusal, replacement-controller CLOSE with unchanged durable
marker, and changed import rejection before effect. Original production gateway, mailbox and
paid-watch invocations remain unchanged; own SSH unit/processes removed. Fixture0110's comparison
incorrectly included volatile observed_at in repeat equality; its failed evidence is retained, and0111
checks stable fields plus exact marker bytes. No production receiver installation or full closure proof.

01:01UTC readback independently verifies the same scheduled1796338366 COMMITTED/CLEANED archives,
unowned all three, floor27503, leaf/CRL02:53:17UTC. Latest00:52 invocation
dad526cbf30b4c69976c1dc4a9bc413c is NOOP; true next due remains pending. Load ages26.95/25.95s.
OWNER2232 remains original invocation, Restart=no, stop04:29:59/grants04:30; no extension installed.
Normal API8443, rollout and complete transfer are unaccepted. Signed127 is not rebuilt or signed.

Correction to prior NL1 wording: absence of bootstrap_descriptor_received does not prove that the
descriptor was never received; the event follows requestTransport including BYE. Preserve raw receipts,
classify the exchange substage UNKNOWN and dedicated auth/traffic NOT_REACHED. The later gateway
RELIABLE_HANDSHAKE_TIMEOUT still does not establish cause of the earlier client rejection.

## 4December00:45UTC — source gates closed, production handoff still blocked

Runtimef47b61a8a0e64bdc174d7c0f112b3c2e320f89a0 passes phase047234816255 (tests and failover),
Linux47234816238 and wire47234816242 on first attempts.123 scoped root and26 host-context tests pass.
The earlierfdeed phase0 also succeeds; its Linux cancellation after the new source push is not reused
as a PASS. Complete non-doc Git-tree records match the documentation-only successor, so no additional
unchanged runtime build is required. [Final CI/source receipt](2026-12-04-mesh-pam-ci-final.receipt.json).
Independent strict-SSH readbacks after cleanup verify all12/12/14 delivered capsule files against
retained archives, root ownership/non-writable modes and no remaining fixture processes. Dedicated175,
native/Android artifacts, signed127, TLS lifecycle and main remain unchanged; no release was published.

00:40 independent readback retains scheduled1796338366 COMMITTED/CLEANED on all three nodes, no
owners, floor27503, leaf/CRL through02:53:17UTC. Latest poll invocation9c3dd4f2862342ec8125ca11421c076d
is NOOP (terminal00:38:01), not due-renewal acceptance. Directories validate and HTTP200 load contains
both nodes, ages40.81/24.81s. OWNER2232 remains active with its original invocation, Restart=no,
04:29:59 stop/04:30 permission expiry. Natural due01:23 opening/~01:37 poll remains PENDING.

Production paths closed: **none**. State/online signer remain RU; only isolated fixtures installed
canonical fences. No full mailbox/sender-cohort proof or NL1 admission exists, so cutover would be
unsafe. Normal NL1 API8443/reload and real126/desktop rollout are not accepted; APK127 remains signed
but uninstalled. NL1's new bootstrap refusal and historical EOF/load failures are preserved separately.
Authorized readiness probes produced their ordinary effects under the existing RU owner; no production
configuration, admission fence, writer-transfer or new transport grant was applied. All diagnostic
native processes and isolated units are accounted for; no background renewal/retry loop is left.
The finite08:30UTC fallback is only a prepared option for a separate decision, not an installed extension.

## 4December00:23UTC — fresh traffic is not uniformly accepted

Exactly one actual native attempt per NL uses the retained authorized probe identity and unchanged
source/binary pins. A first local harness launch omitted repository PYTHONPATH and refused during
import before identity access or networking; both logs are retained. Restoring that required context
did not change transport, deadlines or credentials. Native processes are reaped and identity hashes
unchanged; no SSH user-traffic carrier, gateway restart or retry-to-green.

NL2 at00:19:06UTC passes readiness HTTP200/import, dedicated Family authentication, HTTPS4/4,
DNS3/3 and expected NL2 egress. NL1 at00:18:03UTC has HTTP200/import and bootstrap_family_auth,
then `room broker: bootstrap_protocol_rejected`, no bootstrap_descriptor_received. Dedicated
Family authentication, HTTPS, DNS and egress are NOT_REACHED. This is not the earlier HTTPS header EOF,
not certificate-expiry evidence, and not a passed full user path.

Bounded existing NL1 journal readback00:17:30–00:19:00 has one session trace under unchanged gateway
invocationeb248a6c8bcc49a4bafa034a8e7c7252 (started22:53:47,NRestarts0). It records authorization,
room creation, ICE/peer connection established, descriptor issued and bootstrap_handoff. Later at
00:18:17.248, CARRIER fails RELIABLE_HANDSHAKE_TIMEOUT/RELIABLE_EXHAUSTION with ack_seen=false,
20,000ms ack age and zero payload counters. This follows the earlier client rejection; it may be a
consequence and is **not assigned as its cause**. The client binary lacks the exact receive/parse
substage in this output. No payload was collected. The immutable private journal and hashed session
tag are bound in the [operational receipt](2026-12-04-mesh-pam-operational.receipt.json).

A separate post-traffic public load read returns HTTP200 with both NL and ages<18s. This does not
explain the new rejection or historical empty-load/EOF failures. Credentials/floors/ownership and
the finite OWNER expiry remain as independently observed00:11. No production configuration or closure
change; authorized readiness probes retain their normal effects under the existing RU owner.
The single engineering NEXT remains full actual receiver/static/chat/sender-cohort proof composition;
NL1's incomplete traffic, normal API/rollout and autonomous due remain separate acceptance gates.

## 4December00:15UTC — completed-repeat boundary repaired

A root regression against sourcefdeed reproduces a late completed-receipt read returning PASS:
the budget check preceded the file read. The successor reads the retained receipt, compares all its
bindings/result fields with the live observation (preserving the original timestamp), and only then
checks the absolute deadline. An unrelated retained plan also refuses. Original receipts and business
state remain unchanged; neither error causes signal/RPC replay or reopening.123 root checks pass.
Fresh real PAM cases2371(NL1/shared sibling),2372(NL2) and2373(distinct RU bytes on isolated NL1)
repeat response-loss/replacement, late writes, descendants/PID1, paid cycles, manual and own-sshd-restart
checks using the exact new adaptercf809d7439baf775c242548430a912ec667a5f4311c3652af86189a2bf6ae26a.
All fixture cleanup is verified; production gateway invocations remain unchanged. No physical reboot
or full receiver closure is claimed. [New qualification receipt](2026-12-04-mesh-pam-repeat.receipt.json)
preserves the prior receipt and failed regression log hashes. New mandatory CI is required.

00:11 independent production readback still finds scheduled1796338366 COMMITTED/CLEANED and no owners
on RU/NL1/NL2, floor27503, leaf/CRL02:53:17UTC.23:52bb01ebbbd68f4872b94221f231c6cf06 and
00:07b6d24cefe02b4273ab1068ed4e40f652 are NOOP, not new renewals. Directories validate, HTTP200 load
has both nodes with ages20.36/19.36s. Original OWNER invocation remains active with Restart=no and
04:29:59 stop/04:30 expiry. No fresh native traffic test or normal API acceptance is inferred from this.

Actual mailbox library readback now also pins installed messenger/__init__.py and membership.py,
both exactly matching repository bytes. The native receiver inserts its installed app directory on
sys.path; a future canonical wrapper must bind those imports as well as native code and mandatory
admission. Merely supplying a generic launcher library is not a full installed mailbox closure.
No mailbox/state/production writer changes were made. Full loaded/static-path and sender coverage,
actual closure proofs, API ingress and client rollout remain open; old RU remains authoritative.

## 4December00:09UTC — final real PAM qualification, no production closure

Sourcefdeeddbd/adapter18aa34509c7bc9d159a60c994e1b16253cab190abb132ec8a4e41f2e14c6ff3b
passes fixtures2366(NL1),2369(NL2),2368(distinct RU receiver on isolated NL1) and2370(shared PAM
master negative/recovery). The last case first refuses the additional admitted sibling without
signals, lets that command complete, then binds the remaining invocation. After both commands exit,
the fixture's own client closes its master; retirement never signals or stops the shared scope.
Other cases retain their unrelated authenticated master. Administrative management SSH and actual
production gateway invocations remain unchanged. Fixture processes are accounted for and cleaned up.

Accepted late prepare writes remain intact. Lost stdout is not replayed or classified as business
success: independent state is read back, historical UNKNOWN remains. Native setsid descendants and
ready-before-work PID1 jobs outlive the SSH client; exact JobRemoved outcomes are done. The separate
synthetic file effect is independently verified. Three actual paid-archive cycles run while old stdin
waits. This does not requalify real AWG/Xray engines or complete receiver retirement. Canonical manual
dispatch stays closed after the fixture's own sshd restart, not a physical host reboot.

Original2365/2367 refusals are preserved: connection attempted before the private fixture listener
was ready. The harness now observes LISTEN within the original five-second absolute startup budget;
no production timeout/resource/transport policy changes.2362 remains non-acceptance for NL2 because
its participant was NL1 and its early synthetic sentinel could be consumed by paid-watch.
[Exact qualification receipt](2026-12-04-mesh-pam-qualification.receipt.json) binds plans and private
evidence hashes; activation=false throughout.121 root and26 host-context tests pass. Sourcefdeed
phase047231993139/Linux47231993199 are pending; wire47231993029 succeeds. Source5058 Linux cancellation
is not a PASS. Native/Android inputs and APK127 are unchanged; no rebuild/sign/install/publication.

All production admission remains open under RU, with no transfer or new grants. Original OWNER2232
stops04:29:59UTC, permissions expire04:30UTC; Restart=no. The operator plan now contains an explicit
08:30UTC alternative for a separate decision, not an installed or automatically authorized continuation.
The next01:23 opening/~01:37 poll is still future, not accepted renewal. Normal API/rollout remain open.

## 23:53UTC — shared-sibling refusal and actual installed observation

A source5058 counterexample in the isolated root fixture proves that the original ancestry check
accepted a sibling of the selected receiver under the same authenticated leader. It did not send
signals or authorize activation, but did not prove exclusive FC lineage. The successor now verifies
the exact pinned SSH ancestor chain and permits additional processes only below the selected receiver.
Unrelated sibling and shell ancestors refuse; native descendants retain coverage.121 scoped root
tests pass, with the original acceptance reproduction retained privately. Dedicated17585011 and
the independent PID1 observer remain byte-identical. New runtime workflow outcomes are still pending.

The [installed observation](2026-12-03-mesh-installed-launch-observation.json) binds the three actual
read-only collections, unit snapshots/source hashes and per-key forced command lines. It explicitly
denies capture and is not an authoritative CLOSED manifest. Unrelated pressure/HA units in the
observation are not thereby selected for retirement. NL1 mailbox receiver source exactly matches
`pilot/messenger/accept_membership.py`, SHA2567e575dd6d3f030b1fc5e6398491088ad5e5a29a99331c14afa99f0d20f2d0023;
its forced command includes the mailbox venv and-B, unlike register. No generic register profile
is claimed to cover this receiver or the old chat sender. Full sender/static/manual coverage remains open.

23:48 independent continuity readback verifies current route/config/launcher bytes, all three effective
consumer sandboxes and the live load namespace, UID994/GID982,5% CPU,96MiB,6s. Both nodes' exact new
grant lines remain once, old grant lines absent, expiry04:30UTC. OWNER user-unit remains active under
its original invocation and absolute stop04:29:59UTC; Restart=no. No extension or production mutation.
NL1 ingress preflight finds no nginx binary/service, no control HTTP service and no8443 listener;
the existing TLS renewal timer is active. Thus TLS lifecycle remains accepted, normal API/ingress/reload
and rollout remain unaccepted. Existing127 APK rehash matches9f4a17f3…e90fecc; no signing/rebuild/install.

## 23:37UTC — separate SSH/PAM wait-only retirement candidate

`scripts/mesh_ssh_retirement.py` adds a separate profile, not a relaxation of the dedicated-unit
adapter. It binds root-owned canonical dispatch/admission files, exact restricted key line/fingerprint,
the live PAM session/leader, trusted journal authentication PID/boot/executable/starttime, receiver
argv/UID/GID, pidfds and the exact existing session cgroup inode. It waits for the entire bound scope,
including setsid/orphan descendants; it never sends signals, stops a scope or moves processes.
The deadline remains absolute across replacement controllers. A lost prepare rebinds still-live work;
missing provenance after exit refuses. PID reuse, scope replacement/escape, foreign principal/member,
changed fences and a readback after deadline refuse. Completed repeat does not recreate a removed lock.

The new receipt is deliberately `fc-mesh-ssh-local-retirement-v1/SESSIONS_QUIESCENT`, with UNKNOWN
history, downstream/full-launch coverage NOT_ATTESTED and activation=false. An Accepted publickey
journal event proves authentication, **not the loaded forced command**. Current on-disk key bytes
cannot fill that historical gap. Five additional whole-state composition cases reject this partial
receipt for RU/NL1/NL2/chat/cohort; ordinary Gate.drain and opaque UNKNOWN markers stay unchanged.

Fresh private observations use the existing read-only SSH/writer tools on all three nodes; unit
snapshots are stable (RU33/NL111/NL25). Actual RU/NL1 processes include sshd-session/sshd-auth;
NL2 uses sshd. Preauthentication occupies shared ssh.service, authenticated commands PAM scopes.
No production path is declared fenced by that inventory. The actual NL1 chat forced command is still
mailbox-pilot/accept_membership.py, not chat-sync.py. RU receiver/archive pins differ from NL pins.
The first local OWNER query accidentally addressed the system manager: its inactive result is retained
but is not the forwarding state. Correct user-manager readback confirms invocationc8e7d89dba904358991478fec4c5909a
active/PID2205043/Restart=no. A comma-joined loginctl selector returned no properties; it is not session
evidence. The new adapter uses show-session --all and validates the complete required property set.

Small NL1 stand2358 passes real PAM + actual pinned legacy Python late write/replacement controller.
Stand2359 refuses before witness readiness: its fixture unit name is outside the existing PID1 witness
allowlist; original receipt remains (witness stderr was not retained). Corrected names use the existing
fc-mesh-downstream namespace, not broader production permissions. Stands2360/2361 additionally prove
SSH-client exit before setsid-child completion, PID1 terminal job plus independent synthetic effect file,
unchanged repeat, preserved preauthenticated master and three paid-watch cycles.2361 binds source
SHA256a9bbb870b3b2942809454ef6bec22ec98208d6af52469583def47512d2ee6826.
Production gateway invocation remains unchanged; fixture cleanup reports no remaining owned processes.
These are synthetic engine commands with real receiver/archive/PAM/PID1, not a replacement for the
previous actual AWG/Xray dedicated-domain qualification or a full production closure proof.

118 scoped root tests and26 host context tests pass. The first combined local Docker check also tried
two Git-dependent context tests in the existing no-Git image; both refuse with FileNotFoundError:git.
They pass in the actual host Git context; the image/toolchain was not changed. The new tests are explicitly
assigned to the mandatory root CI partition, not silently skipped in the unprivileged partition.
Checkpoint16fb phase047224803005 is SUCCESS; successor workflow outcomes remain PENDING.

Production23:23 readback: scheduled-1796338366-124eb0a8963837fd remains COMMITTED and all three
participant terminal archives verify CLEANED/unowned, floor27503, expiry4December02:53:17UTC.
23:07 invocationa1d0eff314224586a3603a7b2e190037 and23:22 invocation9fa988ba683d4aa08ced0c010c83ae2f
are NOOP. Current directories validate; both public load ages are below18s. No new traffic probe or
normal API acceptance is inferred from this readback. OWNER stop04:29:59, grants04:30UTC are unchanged.
Full installed launch closure/chat/cohort producers, normal ingress/client rollout and NL1 admission
remain open. No authoritative state, signer, gateway identity or production receiver was changed.

## 23:08UTC — final applicable successor CI accepted

Sourcea4a4e6bf801243286a13626ffac20ea4e29b35d3 completes phase047220397944 SUCCESS
(tests144660806658 and failover144660807062), Linux47220398020/job144660807868 SUCCESS,
and wire47220398257/job144660808568 SUCCESS. All are first attempts, not unchanged retries.
Runtime17585011 remains byte-identical; a4 adds15 partial-proof refusal cases,52 whole-state
checks total. The complete non-doc `git ls-tree -rz --full-tree` records match the docs-only93186f21
successor, not merely a selection of known paths. See the [CI binding receipt](2026-12-03-mesh-retirement-ci-final.receipt.json).
Public source guard checks4726 index entries with zero blocked files; JSON invariants, local links
and whitespace pass. Native/Android inputs and the already signed127 APK remain unchanged.
Original b888/555 failures and root-fixture failures are retained; this does not change their cause
or elevate partial retirement witnesses to full production CLOSED proofs. No cutover/issuer change.

## 23:01UTC — finite continuity, actual due renewal and fresh user traffic

The single authorized OWNER continuation is delivered and independently read back. New unit
`fc-mesh-owner-control-continuity-20261203-2232.service`, invocation
`c8e7d89dba904358991478fec4c5909a`, started22:30:10UTC; RuntimeMax5h59m49s and Restart=no
give04:29:59UTC stop, with route and restricted grants expiring04:30UTC4December.
The absolute authorization is not extended by credential renewal, a running laptop or reconnect.
Loss of this forwarding stops the management path; no automatic reconnect or indefinite extension
was added. The sole finite-extension permission for this iteration has been consumed.

Transition checks ran between operations: original ownership/prestate and effective consumer policies
were saved, root/directory and six load RPCs were qualified, only the renewal/directory timers were
briefly held, and their original policies were restored. Only the load monitor was restarted to adopt
the new mount binding. Independent bytes/config/UID/resource/namespace checks preserve its actual
UID994/GID982, CPU5%, MemoryMax96MiB and6s RPC limit. Monitor source is unchanged. No production
receiver wrapper, gateway identity, authority, writer fence or MESH control role was changed.

Natural invocation `fd0e21fcef3842439140f2bd7deec64d` produced
`scheduled-1796338366-124eb0a8963837fd`, terminal COMMITTED at22:53:59.066666UTC.
Readbacks22:55:22–25 independently verify all three terminal archives CLEANED and no ownership,
floor27503, current signed directories and valid successor material. Leaf/CRL expires
4December02:53:17UTC; both unchanged authorities expire16January2027 22:36:48UTC.
The22:37 invocation `6ae2b0ad090b40b5bdb098e331239bf0` was NOOP and is not this renewal.
This accepted renewal uses **physical RU plus the new finite OWNER path**, not NL1 autonomy.
Next due opens01:23:17UTC; with unchanged15-minute policy the due poll is estimated near01:37:46,
not yet observed. No TTL/threshold/clock/cadence was changed or renewal manually replayed.

After the independent terminal readback, only old1855 OWNER forwarding and its exact owned00:30
grant lines were retired. Original unrelated authorized-key lines and new04:30 grants remain.
Independent SSH configuration, grants, delivered bytes and actual consumer mount checks pass.
Directory invocations `f6fa72b239bf4f8583fe54ef5dd8611a` and
`3b8196327b434d9fb8dc0b1b03a23933` report DIRECTORIES_SYNCED after old forwarding retirement.
Three new post-retirement load samples at23:00:01/23:00:36/23:01:11 have both fresh NL entries.
This is a distinct topology acceptance, not an explanation of the preserved20:49/22:34 failures.
The22:34 helper asserted before saving its failing payload: the exact missing node set is UNKNOWN.

Exactly one fresh native user test per NL after this renewal succeeds: readiness challenge/delivery
HTTP200, checked import on the existing probe identity, Family authentication, HTTPS4/4, DNS3/3 and
expected NL-egress; completed22:56:54(NL1) and22:57:57(NL2). User traffic used native public MESH,
not SSH forwarding. The existing diagnostic probes intentionally use a newly fetched/imported
directory and a disabled normal-control endpoint; they do not prove127 deployment or the future
NL1 issuer's normal API. Identities are unchanged and probe processes reaped. Historical NL1 header
EOF, NL1/NL2 HTTPS3/4 and the original network cause remain unexplained; one subsequent PASS is not
a reliability repair. [Exact sanitized receipt](2026-12-03-mesh-owner-continuity-2232.receipt.json).

**Production cutover is not performed.** Runtime17585011 remains a qualified dedicated-domain
retirement candidate, not full closure of actual historical SSH/PAM/preauthentication, alternate
manual/boot paths, chat and the fixed old sender cohort. No synthetic partial proof permits capture
or NL1 admission. That full closure is the next executable boundary; accepted capture/verify follows
it. Permanent NL1 API ingress/reload and explicit126/desktop compatibility/rollout remain separate
cutover prerequisites. Signed127 is retained unchanged, neither installed nor publicly distributed.
Writer/signer/authoritative state remain RU and OWNER cannot yet be switched off.

## 22:43UTC — partial proofs refuse composition; finite route installed

Fifteen explicit cross-scope tests bind the actual partial producer schema/source to a transfer plan:
ADMISSION_CLOSED, RETIRING/local QUIESCENT and OBSERVED_JOBS_DRAINED each refuse RU/NL1/NL2/chat/
cohort capture before creating an output. Seven nonempty opaque UNKNOWN markers remain byte-identical.
The whole-state selection passes52 tests in the root Docker context. Runtime17585011 is unchanged;
this is additional refusal coverage, not a new receiver closure producer or activation permit.

Authorized finite continuation has been staged and installed on the actual three consumers. The
new OWNER invocationc8e7d89dba904358991478fec4c5909a started22:30:10UTC, RuntimeMax5h59m49s,
Restart=no: intended stop04:29:59UTC, route/key grants expire04:30UTC4December. Root restricted RPC,
directory inspection and six lightweight load RPCs pass their checked sandboxes before switching.
Only renewal/directory timers were briefly held; original policies are restored, and actual directory
invocationsba5e170c63484960be69086a8a1dd5b0/5a21cef7f5c84cdfb0419c7e7bb9bc0a report DIRECTORIES_SYNCED.
Load remains UID994/GID982,5% CPU,96MiB,6s per RPC; its real namespace has the new pinned adapter.
No authority/profile/identity move or MESH gateway restart was performed.

The subsequent three-sample load observation is NOT accepted: first two HTTP200 payloads contain
both NL, but the third around22:34:41UTC fails the exact node-set assertion. The observation helper
wrote only after validation, so that failed response was not retained: exact missing keys and cause
are UNKNOWN. The exception and preceding samples are preserved; an independent22:35:37 HTTP200
payload again has both NL. It is not a diagnosis of the failed sample or of20:49 nodes={}. Future
observers must persist before validating. Old forwarding/grants remain temporarily present until
the scheduled due readback; consumers already use the new path. No renewal is forced or replayed.

## 22:27UTC — actual engine qualification and exact CI completion

Runtime17585011 now passes phase047211907690 (tests and failover), Linux47211907861 and
wire47211907667. Automatic support47211908076 also succeeds within its existing scope.
The saved full-pytest artifact15779426399 records standard11796 collected, root330 passed,
snapshot31498 passed and native314210 passed/158 context skips, all four return codes0.
It confirms the previously ambiguous predicates: shared pytest has3 threads/subreaper0/no children;
CI Python is UID1001/GID1000/mode0777/nlink1, and the root temporary fixture filesystem is noexec.
The strict launcher/installer are unchanged by the fixture corrections. The scoped composed total
is108 (the earlier106 count omitted the two final unit/cgroup-disappearance regressions).
Native/Android/package inputs remain byte-identical to their accepted source; no new signing/build.

The small isolated fixture now uses the installed pinned AWG CLI/amneziawg-go/Xray, not synthetic
engines. Exact NL1 and NL2 sources run on their own hosts; the different RU source9023d2c3 and paid
archive125c796a run in an isolated NL1 namespace, explicitly not a RU-host acceptance. A legacy
Python loaded before CLOSE consumes its late register and produces one actual peer and Xray user.
The independent readbacks match that synthetic identity. A dedicated D-Bus witness follows the
specific TCP restart job to its real terminal result; disappearance of its client is not used as
completion. Separate late prepare and revoke/reconcile scenarios retain nonempty cache changes and
the required empty runtime projections. Actual paid-watch advances three cycles while admission is
closed. No application.lock migration fence, production gateway restart or real recipient is used.

One controller is terminated by its checked pidfd after durable fence creation while legacy stdin
still waits. A replacement continues the same absolute plan, accepts the original late effect and
does not resend it. Completed retire/observe leaves its private retirement files unchanged; manual
unit start refuses. A separate target requesting the unit as a boot-style dependency is skipped by
the persistent ConditionPathExists fence. This tests that systemd activation boundary, not a host
reboot. Fixture units are stopped and their owned failed-unit prestate is retained before cleanup.

Original NL2 failures remain separate:2226 copied NL1 group981, but actual fc-friends is995, so Xray
could not read its0640 config;2230 queried gRPC before listener readiness and hit its one-second
per-query limit. The corrected fixture uses the actual service group and waits for the scoped kernel
listener before the query, within the same five-second overall readiness deadline. It does not
increase production resource limits or deadlines. Successor2234 passes; the failures are not erased.

[Exact qualification receipt](2026-12-03-mesh-native-retirement.receipt.json) binds delivered fixture
bytes, runtime, native engine binaries, actual PID1 outcomes and private evidence hashes. The local
runtime deliberately still returns RETIRING/QUIESCENT, not a full receiver closure. Current read-only
origin inspection finds SSH in actual PAM session scopes and preauthentication in shared ssh.service;
initial sshd-only filtering missed newer sshd-session/sshd-auth names and is superseded by the retained
corrected observation. No process census is used as retirement proof. Historic SSH/session origin,
alternate/generic/manual paths, chat and the complete RU writer/sender cohort remain unclosed.
Therefore no synthetic CLOSED document, whole-state production capture or NL1 admission is issued.
Writer/signer/state remain RU. The authorized04:30UTC OWNER continuation is prepared separately;
its installation and the next natural due are not implied by these engineering results.

## 21:53UTC — bounded local legacy retirement; downstream scope remains explicit

`mesh_receiver_retirement` adds prepare/retire/observe for an already isolated, source-pinned legacy
register unit. It requires exact root process/boot/starttime/session/cgroup/argv/executable bindings,
dedicated protected cgroup, unchanged unit fragments/drop-ins and their metadata, mandatory CLOSED
entrypoint, no automatic restart or SIGKILL. It does not move a live process into a cgroup and call
that complete history. Unknown/shared domains refuse before signals. Persistent ConditionPathExists
and RefuseManualStart fence survives controller loss. The one qualified stdin SIGTERM uses pidfd;
a persisted intent without a sent receipt refuses replay and requires readback. Accepted effects
may finish after CLOSE. Empty MainPID is insufficient: setsid descendants must leave the original
domain. One absolute budget bounds command I/O, waiting and terminal acceptance; late readback refuses.

`mesh_receiver_jobs` subscribes to systemd D-Bus before initial ListJobs and records the actual
JobNew/JobRemoved IDs, units and terminal outcomes. Its finite independent observer survives migration
controller loss; it never cancels jobs or replays operations. Job observation is not AWG/Xray engine
readback. `OBSERVED_JOBS_DRAINED` explicitly leaves engine_effects NOT_ATTESTED. The local operation
likewise returns RETIRING/local_workloads QUIESCENT, never the existing whole-state CLOSED schema.
These are real limited witnesses, not fabricated activation receipts.

Small private-network/mount fixtures on NL1 retain exact69f32 receiver/f757 paid archive:
late failure after accepted state triggers real PID1 stop jobs for isolated fixture units; local
exit precedes their actual JobRemoved(done). Separate blocked-stdin pidfd termination makes no
fixture state change. A setsid descendant lives beyond native exit and keeps retirement pending
while the actual paid archive advances three cycles; after explicit fixture release it completes
its late write, then the domain becomes quiescent. Replacement observe leaves receipt bytes unchanged;
manual unit restart refuses. No production gateway or shared sshd is stopped. Engine commands in
these fixtures remain synthetic: no claim of actual AWG/TCP acceptance, reboot acceptance, RU receiver
qualification, chat closure, general root-SSH history or production cutover. Initial stand failures
(empty ExecStartPre omitted by systemctl; shim omitted is-active) are preserved, corrected explicitly.
106 composed Docker tests,25 context tests and33 noexec/executable-root separation checks pass.
Final108 composed checks add the observed unit-read/cgroup-disappearance race: a fresh independent
empty-unit readback may continue retirement; a missing domain with a live PID refuses. Original2162
failure is preserved;2163 qualifies the successor. Exact per-case/source hashes and partial scope:
[local retirement receipt](2026-12-03-mesh-legacy-local-retirement.receipt.json).

55582b32 phase0 artifact now resolves original integration predicates: shared standard process has
three threads, subreaper0 and no children; root-context Python is
/opt/hostedtoolcache/Python/3.13.18/x64/bin/python3.13, UID1001/GID1000,0777,nlink1,regular,17752bytes.
Both owner and writable-mode predicates reject it. Sealed subprocess tests pass. The first copied
runtime fixture introduced an executable-in-noexec temporary-root problem; the corrected fixture
uses the pre-existing FC_TEST_SNAPSHOT_ROOT executable location, probes the actual runtime and keeps
private state in the original root temp area. No production trust or global CI toolchain is relaxed.
Exact successor full workflows remain required. Native/Android artifact inputs are unchanged.

## 21:29UTC — integration-context correction and enforcement separation

Original b888 phase0 full-pytest and failover build artifacts are retained privately, unchanged.
The Docker build fails in its full-suite step, not in recorder cost guards. Two sealed-byte tests
call a one-shot launcher inside the shared pytest process; seven root entrypoint tests fail in
the aggregate pinned-file guard. Original logs do not identify the individual predicate. New tests
record host subreaper/thread/children and interpreter path/UID/GID/type/mode/nlink/size, without secrets.
Full-collection-only local Docker has one thread/no children/subreaper0 and a root-owned interpreter:
that narrower context does not reproduce the original complete-suite state and is not root-cause proof.

The sealed-byte tests now actually load sealed descriptors, replace original entry/library paths,
verify a write to the sealed descriptor refuses, and execute in a fresh process. The root fixture
copies its interpreter into a private root-owned runtime (including shared library where required).
Production trust predicates/toolchain remain unchanged. Actual packaged dispatch tests additionally
prove that damaged admission policy/binding/launcher refuses register but not run/paid-watch/preflight;
their own native/paid/interpreter corruption still refuses, and SSH enforcement dispatch stays denied.
85 scoped tests PASS under Docker Python3.13.15. First fixture run retained: a noexec64MiB tmpfs
refused the copied executable and per-case copies exhausted tmpfs; explicit executable fixture mount
and per-case cleanup correct that test setup, not production permissions or resource policies.

Fresh21:23 readback independently validates all three CLEANED/unowned archives for the real20:07
operation, floor27502 and signed directories.21:07 poll is NOOP;21:22 was still activating at initial
readback. Leaf/CRL expire4December00:08:19UTC; OWNER active/Restart=no stops00:29:59/grants00:30UTC.
21:24 public load contains both actual gateway IDs with ages6/5s. No user traffic retry or gateway
restart. No production receiver change/cutover. Native/Android inputs and signed127 remain unchanged.
An explicitly authorized single OWNER continuation to04:30UTC remains to be installed if needed.

## 20:57UTC final observation — retained load exception and exact successor status

Independent RU/NL1/NL2 readbacks remain CLEANED/unowned for scheduled-1796328462-f38f2f5bbc7cff12,
floor27502/leaf-CRL4December00:08:19UTC; directories validate. The last three-load sequence fails:
20:49:37 publicHTTP200 contains only RU and nodes={}. Its original receipt and observer KeyError
are retained. Installed monitor silently omits a node on RPC/parse/freshness error, and its journal
has no corresponding diagnostic. That cause is UNKNOWN, not attributed to the transport or fixture.
One bounded diagnostic uses actual load UID994/GID982, CPU5%,96MiB, unchanged6s deadline and
current BindPaths/BindReadOnlyPaths. Both restricted load RPCs succeed (3.935/4.016s; sample ages
9.8/11.8s), with empty stderr.20:57 independent publicHTTP200 again has NL1/NL2 (ages22.85/20.85s).
No collector restart, policy/resource/clock change or retry loop is used. This observation does not
erase the missing-node sample and cannot establish sustained availability.

Independent root readback verifies deterministic delivered receiver package
1d02c52a025707e70d0da5e173691da519549ef9cf96863499300b625d2f9fdd, owner0:0/mode0600;
zero loaded owned fixture units. MESH bootstrap, paid-watch, AWG and TCP remain active, no restarts
caused by this fixture. OWNER ecf0d9b8 remains active/Restart=no, stop00:29:59/grants00:30UTC;
no continuation was installed. About3h32 remains at this observation.

Source b888fe4a is pushed with matching remote; main remains da94566a. Current phase047200296792,
Linux47200297052 and automatically triggered support47200296905 are running; wire47200296785
SUCCESS.49ea support47196966466 SUCCESS/phase047196966388 still running/Linux cancelled by the
successor, not failed. Parent composition b15 phase0/Linux SUCCESS is independently retrieved.
No new manual Android/native build or HA VM campaign was started. Signed127 remains exact
9f4a17f3…e90fecc, uninstalled/unpublished. Production writer/signer/state remain RU; no synthetic
proof has been used to activate NL1. Full transfer, permanent API ingress/reload and rollout remain
open; the next engineering boundary is actual initial legacy/downstream retirement.

## 20:50UTC — descendant defect fixed; initial legacy transition still refuses

[Successor receipt](2026-12-03-mesh-receiver-descendants.receipt.json) preserves the prior receipt.
The actual packaged49ea launcher could return0 and let ordinary Gate.drain succeed while a detached
native grandchild was waiting to write. A bounded predecessor/candidate experiment reproduces that
specific defect. The successor becomes a Linux child subreaper before native execution and waits for
all adopted descendants before settling admission. A failed descendant retains UNKNOWN; unrelated
existing children/multithreaded contexts refuse. No kill, resource-budget change, retry or weakening
of Gate.drain was introduced. 81 root tests PASS; the25 unchanged CI-context checks are reused.

Final isolated v7 uses exact69f32dbf receiver/f7571bd4 paid archive and an authenticated SSH master;
fallback is disabled for late exec. It verifies nonempty prepare, active native-command child/drain
refusal, completion after CLOSE, replacement-controller repeat with identical durable bytes, and
refusal after a new service invocation. Three actual paid-watch archive cycles proceed with CLOSE;
their AWG/TCP commands are synthetic, so this is not native engine or production enforcement
acceptance. The original loaded legacy Python still changes prepared state after CLOSE and exits0.
It remains a concrete retirement refusal, not an accepted closure producer. All owned fixture units
are removed/stopped; production gateway invocation/PID/restart state is unchanged.

Evidence correction: v3/v4 used a ControlPath colliding with the source `control` directory; their
late request was not proven to use a preauthenticated connection. That classification in the first
receipt is withdrawn, not silently rewritten. V5 preserved a startup-observation failure; Type=exec,
actual listener readiness, a distinct socket and master check fix the harness binding. V6 retains a
bounded native-child setup failure; v7 uses the already authenticated channel for that scenario,
keeps the same wait/resource limits and forbids fallback. No unchanged retry is declared acceptance.

Saved19:09 NL1 evidence establishes TLS4/4 but lacks HTTP error detail. One existing source-bound
diagnostic-only binary observation at20:31 gives auth/TLS4/4, HTTPS3/4: stream1/example.com fails
inside HTTP response-header parsing with unexpected EOF, without a deadline/reset/TLS error. Other
three requests returnHTTP200. It neither explains the historical initial network outage nor proves
the root cause of this EOF. NL2's single20:34 unchanged native probe also gives auth/TLS4/4, HTTPS3/4;
its current exception is not captured, so remains UNKNOWN. Neither probe reaches DNS/egress acceptance.
Both probes reap their native processes, preserve the existing identity and use no SSH traffic carrier.

Parent composition b15 phase047190090503 and Linux47190090194 are now SUCCESS. Current successor
needs its own applicable CI; no Android rebuild/signature or release replacement was requested.
20:37 invocation4a9f2c4e47a7482d961286445b0ea795 is NOOP, not another renewal. Real20:07 operation
scheduled-1796328462-f38f2f5bbc7cff12 remains COMMITTED, floor27502/expiry4December00:08:19UTC.
No production writer/receiver fencing or API activation occurred. RU remains authoritative;
API ingress/reload and old126/desktop rollout are still open. OWNER stop00:29:59/grants00:30UTC,
Restart=no: lost forwarding will not restart automatically. At20:50 about3h40 remains. If this
boundary is still open near23:30, the concrete finite continuity option is a new checked route/unit/
grants through04:30UTC using the accepted between-operations procedure. This option is NOT applied
or promised as background work; no hidden lease extension has been installed.

## 20:35UTC — mandatory admission installed in isolated SSH fixture, legacy gap reproduced

[Exact component/operational receipt](2026-12-03-mesh-receiver-admission.receipt.json).
The existing `capture_receiver`/deterministic package is reused, not replaced with a capture framework.
An optional pinned policy and durable operation/manifest-bound CLOSED record serialize admission
against CLOSE. Closed requests do not execute native code, consume stdin or add ambiguous markers.
Ordinary Gate.drain remains strict; admission CLOSE never settles historical pending work.
The canonical entrypoint installer preserves pinned native bytes, pins interpreter/archive/launcher/
binding/policy, and routes only register through admission; run/paid-watch/paid-preflight stay separate.
Installer/CLOSE receipts explicitly do not attest legacy workloads or authorize activation.

47 tests PASS in bounded root Python3.13 context;56 gate/context checks PASS in Git-equipped context.
On NL1, a dedicated loopback sshd in a private network and mount namespace uses the exact actual NL
receiver69f32dbf and paid archive f7571bd4. No general sshd or production gateway is stopped/changed.
New SSH, SSH authenticated before CLOSE with exec after CLOSE, and local/manual register return75
without output. A legacy Python process observed waiting for stdin before installation subsequently
accepts reconcile, changes its isolated state and returns success **after CLOSE**. This is a concrete
counterexample to claiming closure from launcher installation/key replacement alone. Its outcome is
REFUSED_LEGACY_GENERATION_WAS_ADMITTED_BEFORE_LAUNCHER, not whole-state capture permission.
Native engine commands in this fixture are synthetic; it does not accept real AWG/TCP/paid-watch
preservation. The exact production restricted-bootstrap invocation/PID/restart state is unchanged.
Owned fixture unit/processes are stopped and its unit removed; files/evidence remain private.
Earlier fixture v1 (kernel wait-name observer) and v2 (inherited SSH environment in a local test) failures
are retained; v3 fixes those harness bindings, not timeouts or the installed legacy receiver.

20:14–16 independent operations readback: invocation0fda8d7bff354106aae044d7a4cb52e3 maps to real
scheduled-1796328462-f38f2f5bbc7cff12 COMMITTED/CLEANED RU/NL1/NL2, no owners, floor27502,
leaf/CRL00:08:19UTC4December. Directories validate and three public load observations advance.
OWNER remains ecf0d9b8, Restart=no, stop00:29:59/grants00:30UTC; this task has not extended it.
CI107 phase047187650615 is now SUCCESS; b15 phase047190090503/Linux47190090194 were still running
at this read, wire47190090621 SUCCESS. No Android/native release inputs changed or signing repeated.

## 19:55UTC final readback — natural renewal still pending

RU readback binds19:52 invocation `cef0f3c9a3664800a5740041a6f6a155` to NOOP, zero files/remote
writes/restarts; no new operation is invented from the previous transaction ID. Current coordinator
transaction remains scheduled-1796318552-83a4b72f9b4ad8b7 COMMITTED; the three independent19:43–44
archives/ownership readbacks remain the latest CLEANED/unowned evidence. Leaf/CRL21:23:04UTC and
floor27501 are unchanged. Natural due window is open; next scheduled poll20:07:39UTC is PENDING.
OWNER remains active until the explicit4December00:29:59 stop/00:30 grant expiry, Restart=no.

CI retrieved without reruns:4b capture phase047185998877 SUCCESS;107 phase047187650615 still running.
Latest source b15ac7a7 phase047190090503 and Linux47190090194 still running, wire47190090621 SUCCESS.
Their result cannot be replaced by an earlier green source. Local/remote b15ac7a7 agree, main remains
da94566a. No production cutover/issuer activation/old-client shutdown; root/state qualification files
remain isolated and private. No diagnostic containers or newly unbounded processes remain.

## 19:52UTC — actual local proof composed; full legacy closure still required

New [component receipt](2026-12-03-mesh-http-state-composition.receipt.json) binds the exact
retirement/proof/capture runtime fb5c42b7/e2f04057/73ec23fc and unchanged state contract.
The read-only proof producer requires an actual completed retirement and independently revalidates
the unit, archive, persistent fence, stopped workload and UNKNOWN inventory. Completed repeat now
refuses missing marker/drop-in without recreating either. The capture rejects substituted unit,
retirement/dependency/deadline and missing/added/modified historical markers.

Qualification:61 tests PASS in bounded root Python3.13 Docker;25 CI-context tests PASS in the normal
Git-equipped environment. An earlier combined run correctly exposed two context tests requiring
Git absent from the root image; the original failure is preserved, not labelled flaky or retried with
unchanged inputs. NL1 actual root/systemd proof of the accepted isolated1910 retirement composes
with the synthetic27-table registry and related stores; all38 original pending markers survive an
independent delivered-directory verification. Repeat changes no retirement files or signal state.
Other cohort/RU/NL1/NL2/chat closure proofs remain **synthetic**: this does not accept actual legacy
receivers, activate NL1, settle UNKNOWN or permit the old general HA capture. A separate exact
restricted-bootstrap readback matches19:43 prestate; the first v6 harness queried a nonexistent
gateway unit and that sample is explicitly not used as gateway evidence. Final v7 directly checks the
correct active restricted-bootstrap invocation/pid before/after. Proof read-only mode cannot fall back
to sending a stop if the terminal record disappears; it refuses before any retirement effects.

CI retrieved, not relaunched: phase047179256719 on6463 and47182603226 on6e both SUCCESS. The exact
composition successor still needs its own CI result. Native/Android a56 inputs are unchanged: the
only source differences since a56 are server retirement/capture, test-context routing, fixtures/tests
and documentation. Signed127 remains NOT_INSTALLED/NOT_PUBLISHED;126/desktop retain RU endpoint.
Fresh19:41 NL1 preflight confirms no API8443 listener/nginx service, valid IP certificate through
10December05:35:56UTC and enabled TLS timer next4December00:08:24UTC. No ingress mutation was made;
certificate maintenance alone is not API readiness/reload integration.

19:43–19:44 RU/NL1/NL2 are CLEANED/unowned for scheduled-1796318552-83a4b72f9b4ad8b7,
floor27501/leaf-CRL21:23:04UTC. Three fresh public load cycles and signed directories validate.
19:37 renewal invocation ead18f5c3b334ab3883790060f40e815 is NOOP, not a new renewal.
Natural due19:53:04/eligible poll about20:07 is still pending. OWNER ecf0d9b8 remains active,
Restart=no, planned stop4December00:29:59/grants00:30UTC. No holds or production writer transfer.
The19:09 NL1 HTTPS failure is not erased by management/readback PASS;19:10 NL2 full traffic PASS
is retained separately. The primary NEXT is actual full-cohort/legacy receiver closure and admission;
API/rollout/fresh issuance remain required cutover gates, not silently waived.

## 19:38UTC — exact capture dependency and delivery set

Capture source `2a86accb975e65cbf2da48096d3a875c9b354d47348dff985da4ef71a37b9ffa`
pins retirement dependency `1f8206e7718376d6859f157dea60f9e23023dfe28ae7e09ee738720c453befac`
and rejects unbound delivered roots/proofs.26 root tests PASS under the same bounded Python3.13 Docker
context. Independent NL1 root verification of `synthetic-transfer-operation-v5` PASS:
plan `d26ca9ff44ccd45efdc2702ec897aa34f1749b9d9a798166d849c7ed9f2b539a`,
capture `222e4adf7781439c0e2ddbd6e28c2b2ab0873ffaff79b24cd52a270719acc7b1`,
archive `707d7c7f96ac8e1d50b463cc555081f16684e8b108723065a64d05a66c99c488`.
All closure proofs in this fixture are synthetic; it does not prove production receiver retirement.
No production data/keys transferred, gateway invocation unchanged, activation forbidden. Historical
v4 evidence remains immutable. Real full-cohort/receiver closure is still the primary open boundary.

## 19:31UTC — whole-state copying is executable; receiver closure/admission still open

New `scripts/mesh_whole_state.py` source b84cd6b7bda653b6ff96ebb6218d361f3181118a5e0b66b321cf4f8c9f44d33b
implements create-only private capture and independent inactive-target verification. It requires the
exact state contract7598b61a, full27-table registry and related stores/schema pins; SQLite backup includes
committed WAL rows, files/history preserve bytes/modes/UID/GID, pre/post inventory/proof changes refuse.
One absolute deadline covers the copy/readback; no old marker deletion, outcome inference, mutation
replay, general HA capture or activation. Exact operation/manifest/source/schema/receiver pins are checked.
RU9023d2c3/paid125c796a remain distinct from NL69f32dbf/paidf7571bd4. No production proof is invented.

23 explicit root tests cover complete/nonempty history, all27 tables, related stores/WAL, changed schemas,
delayed write during snapshot, partial capture/controller loss, incomplete or foreign proofs, altered
payload/modes/UNKNOWN and missing closure.25 context tests pass; the new tests are assigned to required
root CI, not silently skipped in standard context. Combined Docker/Python3.13.15 selection:96 PASS,
7 existing private historical-archive skips, bounded256MiB/one CPU/64 tasks/network none.
Independent root verification on NL1 accepts exact synthetic operation-v4:
plan a300e17dd4e1a78be98cea322e3f490ab5101768a264abac69834091368a7fb1,
capture0832f741c0d6df1e7b47fe94aab25b3912a634e02f68de63d655bca363ae8ec9.
Its closure inputs are explicitly SYNTHETIC. First delivery correctly refused changed directory modes
from tar's data filter; original refusal retained, corrected delivery preserves verified metadata.
A separate fixture preparation refused mixed operation IDs; original remains. Gateway unchanged.

**This is not a qualified whole-state transfer or activation controller.** Actual old service/manual/boot
fencing and admitted legacy register/prepare/reconcile/chat completion still lack accepted executable
closure proofs. In particular, delayed stdin in the old receiver has no generation guard. Grant revocation,
an empty process sample or local HTTP retirement cannot substitute for that missing proof. Production
authority/27-table database/related stores/signing keys remain on RU; none were captured or moved here.
Next work is this precise closure producer and its actual pinned receiver qualification, then live
successor admission. API ingress/reload, desktop rollout and production127 issuance remain dependencies.

b6 phase047168585597 finished failure. Verified artifacts15763631566/full9b5cf8c1 and
15758492294/failover55a6eed2 contain exactly the same six chat/notices fixture failures; root,
snapshot314 and native314 contexts pass. The recorder-specific build gate is not the failing test.
6463/6e successor CI was started normally by source pushes; no duplicate Android rebuild/dispatch.
Source-specific CI acceptance remains pending. Signing/artifact reuse is restricted to unchanged a56
client/native/package inputs; it is not acceptance of these server-side transfer components.

## 19:14UTC — finite continuity, signed127, bounded retirement windows

New OWNER operation `fc-mesh-continuity-20261203-1855` stages exact source-bound root and lightweight
adapters with expiry4December00:30UTC. Real renewal/root and directory sandbox RPC pass, load6/6
samples pass with UID994/GID982, CPU5%, MemoryMax96MiB and6s per call. Between completed operations,
only renewal/directory timers were held; exact prestate/effective units were verified, mappings moved,
load's own service restarted, original timer policies restored. No authority/gateway/HTTP restart.
New forward invocation ecf0d9b8cfa640cb862be2f9b2831be4 starts18:56:12UTC, RuntimeMax5h33m47s,
Restart=no: planned stop00:29:59UTC. Its expiry does not move on transport loss. Only the exact old
1450 unit and owned20:30 grants were retired after fresh automatic directories passed. First journal
query selected a future window and was empty; preserved separately, not called a service failure.
The subsequent query/readbacks and three load cycles pass. Laptop is still required; no autonomy.

19:06–19:07 RU/NL1/NL2 remain CLEANED/unowned for scheduled-1796318552-83a4b72f9b4ad8b7,
floor27501/leaf-CRL21:23:04UTC. Next natural due opens19:53:04; eligible poll about20:07 is PENDING.
Native19:09 NL1 obtains/imports directory and Family auth; all4 end-site TLS handshakes verify but
HTTPS assertions fail, DNS/egress are not reached/accepted. No gateway restart or timeout increase.
Native19:10 NL2 independently passes directory/import/auth/HTTPS4/DNS3/expected egress. Original
failures and previous full PASS are retained; management continuity does not resolve native EOF/HTTPS.

Local retirement now persists `deadline.json`; recovery cannot silently allocate a new deadline.
Every systemctl call uses remaining budget and is checked on return before terminal acceptance.
An intent without accepted stop plus still-active unit refuses `STOP_DELIVERY_UNKNOWN_READBACK_REQUIRED`;
it never reissues SIGTERM. A stopped independent readback within budget may complete the same operation.
Expired attempts remain refused, with their fence/history intact; no late PASS by retrying with larger seconds.
16 component tests pass. Small NL1 root/systemd qualification uses the actual58c5 archive and installed
infinite-stop/mixed/no-SIGKILL lifecycle: controller death immediately after intent refuses until the
fixture supervisor explicitly stops its own unit; late stopped readback refuses with no terminal receipt.
37 original markers are hash-preserved; gateway invocation unchanged. Initial harness had a wrong literal
marker expectation, retained as refusal; corrected harness compares actual prestate hashes. No production
writer retirement, receiver closure, whole-state acceptance or activation is implied.

Accepted Android artifact15759547892 from47165960770/a56 is downloaded and ZIP SHA256e9403f5c verified.
Unsigned APK dba714c8,50462105bytes; signed **9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc**,
50482592bytes, package com.familyconnect.app.friends/code127/ARM64/16KiB, payload unchanged. Certificate
67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a matches published126.
Signing uses the user-specified working vault, local entry selection/password and existing signing helper;
historical126 receipt actually referenced a backup vault, which was **not substituted**. First selected
attachment failed validation; its safe refusal remains, second exact selection passed. Secrets/entry/member
metadata remain private. APK is local in `fc-mesh-transfer-20261203-1845`, not installed/publicly distributed.
Do not uninstall/clear data/downgrade old clients. Production127 issuance follows real NL issuer activation;
no old126/desktop endpoint shutdown is authorized by this signing result alone.

## 18:54UTC — explicit publication fixtures, accepted Android artifact

Reproduced b6's six chat/notices failures locally:6 failed/48 passed/7 historical private-archive
skips. Corrected fixtures bind the exact keyword-only chat root and explicit NOTICES_EXPORT;
the negative chat test proves synchronize and the intended publication failure both occurred.
Actual packaged dispatcher and HTTP CLI checks exercise the root/export mappings, publication
gate lifetime and both notices exports before ACK. Successor selection:57 passed/7 same skips.
No waits/resource limits or runtime sources changed. Existing proof, lost-ACK/export-error UNKNOWN
checks remain. Private logs are in `fc-mesh-transfer-20261203-1845`; no original receipt changed.

Client47165960770/a56e7929 is SUCCESS (Android finished18:36:54UTC), native47165960913 SUCCESS.
This tests/docs-only change does not alter their source/package closure; reuse those exact artifacts,
not an unverified rebuild. Android signing/install/publication and desktop rollout remain pending.
b6 phase047168585597 failover is failed and tests still running; do not describe the whole gate as PASS.

18:46–18:48 independent readback confirms all3 unowned/CLEANED for the17:22 scheduled operation,
floor27501 and leaf/CRL21:23:04UTC, valid directories and advancing load.18:37 invocation
9dd56fde20784d8c9c311a792fb563ac was NOOP. OWNER forward dd1f3382 remains active/Restart=no,
absolute stop20:29:59/grants20:30UTC. No production writer or receiver changed in this checkpoint.
Removed only the verified unused reproducible Playwright chromium-1255 cache and repository pytest
cache: root reserve about600MiB, common Git25MiB; artifact reservation220MiB/Git8MiB, scratch512MiB.
Protected objects, indexes, evidence and VM reservations are intact. No local Android rebuild.

**Active control remains RU; no production ownership transfer.** New owner direction selects an
existing NL, not a new VPS or another unchanged RU↔NL network experiment. Starting feature is
`5b16033347c30568821ac200dc1adc6d3cf0f5f5`; main and support75 remain untouched.
[Migration/state/writer manifest](../operators/mesh-control-nl-migration.md).

##17:57 local retirement history recovery and exact native CI

New [history-loss receipt](2026-12-03-mesh-retirement-history.receipt.json) preserves the prior
local-retirement receipt unchanged. A deterministic reproduction shows that controller loss after
persisting `pending-inventory.json` but before the terminal receipt raises `FileExistsError` on the
next controller. Both new regression tests fail on the predecessor. Successor f350a870 reads and
compares the already captured inventory instead of creating it again; different history is a refusal,
not an overwrite or a reason to clear opaque markers.12 component tests PASS.

Separate NL1 root fixture `/var/lib/fc-mesh-http-retirement-20261203-1757` binds installed HTTP
archive58c5 with `TimeoutStopSec=infinity`, `KillMode=mixed`, `SendSIGKILL=no`. Only the test
controller receives SIGTERM after durable history capture; the writer follows its original lifecycle.
A new controller finishes and repeats with the same stop intent/history,37 historical and one newly
disconnected UNKNOWN. Independent readback confirms source f350a870,38 exact marker hashes,
inactive/empty workload, persistent restart refusal and `activation_permitted=false`. Original
refusals and v4 evidence remain; production gateway invocation and production state are unchanged.
This is not full writer retirement: all manual/boot entrypoints and admitted remote register effects
still need independently accepted closure before a consistent full27-table/related-store transfer.

Exact native source a56e7929 CI47165960913 completed SUCCESS: Windows protocol144466002598,
Linux protocol144466003255 and isolated Linux144466003245, including kernel/DIRECT and real
service-lifetime tests. No unchanged retry was submitted. Android47165960770/job144466124032
and phase047165960843 (tests144466001973/failover144466001436) are still in progress at17:57.
This retirement-only change leaves native closure/package/client workflow inputs unchanged; preserve
that ongoing client run. Previous0a52 Android SUCCESS does not substitute for changed native inputs.

Read-only production observation17:55–17:57 independently confirms all3 CLEANED/no owners,
current directories, floor27501 and leaf/CRL expiry21:23:04UTC. Three public HTTP200 load samples
advance; final NL1/NL2 ages17/14seconds. Full native traffic acceptance remains the separate
17:26/17:27 observation. OWNER forwarding is active at its original invocation, Restart=no,
absolute stop20:29:59UTC/grants20:30UTC. No timer hold, lease extension, receiver grant change,
new authority writer, signed release or old API shutdown occurred. Next due remains PENDING.

Local/remote a56e7929 were independently matched before this correction; main remains da94566a.
Common Git has20MiB free with387KiB worktree index (separate build tmpfs was removed); root has208MiB.
This is sufficient for the small source checkpoint, not a local APK/VM build reservation.
Alternate objects, saved indexes, private source packages and original failures remain preserved.

##17:43 exact native successor and preserved production availability

[Renewal receipt](2026-12-03-mesh-renewal-1723.receipt.json) links invocation
`8c1e27d086614d30bce3ccca4a220640` to real scheduled operation
`scheduled-1796318552-83a4b72f9b4ad8b7`: COMMITTED, CLEANED all3, no owners. CRL/leaf expiry is
21:23:04UTC, floor27501; authority remains16January22:36:48UTC. Native user tests pass NL1 at17:26:40
and NL2 at17:27:53UTC, each fresh HTTPS directory/import, Family auth, HTTPS4/4, DNS3/3 and expected
egress. Three independently fetched load samples advance. This is RU/OWNER acceptance, **not NL1
cutover or127 issuance**. Historical HTTPS/EOF failures remain unexplained separate observations.
OWNER unit is active, Restart=no, planned stop20:29:59UTC, grants20:30UTC; no extension/restart/hold
was introduced. Loss of forwarding needs guarded repair. Next due opens19:53:04UTC and is PENDING;
estimated first eligible poll20:07. No persistent watcher or future continuity guarantee is installed.

[Native successor receipt](2026-12-03-mesh-native-unified.receipt.json) binds binary
`51f2dddccc75df0f52793a1dbd5b0f86482b871a02ef75af6ec76ea9c696b132` and full source inventory
`631aae79bb26938ae4409d4ac4828a5285d5da664656d6adc6a1f8b29d8d9634`.
One carrier constant now supplies readiness/normal, restricted chat HTTP and desktop protected DIRECT
address/origin. Actual constructor/proof/TLS/redirect/no-replay checks and all worker race tests pass.
Delivered binary materials/normal stdio reaches only the NL1-addressed synthetic TLS peer. Actual
root-owned packaged DIRECT passes real proof exchange, guarded underlay/mailbox, identity reopen,
revocation and fatal-TLS no fallback in a disposable namespace. Neither test sends production messages.
The fixed native lifetime fixture passes15 tests on the exact successor build, plus46 scoped Python checks.

6dd native bridge47154865681/job144425999331 failed15 lifetime tests. Reproduction observes native
materials READY/VALIDATED_CACHE and lease events, but no fixture transport-open event; requests expire.
`OpenProvisioned` now calls `openDirectoryWithTransport`, bypassing the fixture's old `openDirectory`
hook. The fixture now replaces the common boundary, still using real FamilyTLS/mux/refcount behavior;
no production networking, resource guard or deadline is weakened. Initial fixture interruption and
container setup refusals remain private evidence; the corrected run completes15/15 in119.40s.
The existing source build/source-package failures are retained, not relabeled as network outages.

Correction to17:26 wording: the92/1 Docker run skipped nginx because FC_TEST_NGINX was absent.
Explicit root nginx fixtures fail to read a private pytest snapshot (permission denied); UID1000
with the real nginx executable passes both selection cases2/2, matching unprivileged CI execution.
No product service/permissions changed. Current feature CI must still accept the precise successor.

Already running Android0a52 run47149420852/job144406559499 completed SUCCESS17:18UTC, including
Android15/8.1/9/12 runtime gates and unsigned ARM64 release payload verification. Artifact15753613035
is57,494,599bytes, published CI digest09596bc13f7e28915d08d5594181b01946151249c4fcf0a08b75905570497ca8.
It is **not selected for signing** after the new native change. No duplicate manual workflow was started.
New client CI is required; release signing still needs the operator-selected existing vault/local unlock.
ADB reports no devices. No127 installation/publication or desktop version replacement occurred.

Remaining transfer boundary: local HTTP retirement is executable/qualified but its terminal result
explicitly refuses activation. Complete manual/boot writer fencing and late register receiver closure
are still absent, so no consistent final27-table/related-store transfer or production cutover was tried.
Receiver readbacks pin NL source69f32dbf/paid archivef7571bd4, distinct RU source9023d2c3/archive125c796a;
an empty instantaneous register-process census does not close late authenticated SSH work. Paid-watch
and RU-local deny enforcement remain running. No secondary authoritative database or signer was created.

##17:26 catalog dispatch correction — successor, not a replayed CI job

6dd00b5e phase0 run47154865834/job144425999921 reports4 failed,10682 passed,1063 skipped,
724 deselected. The four failures are gateway-routing proof, gateway-selection proof with/without
nginx, and own-status/subscription configuration guard. The new physical-local-placement whitelist
incorrectly rejected legitimate catalog-selected192.0.2.* remote test targets before strict SSH.
Remote catalog target validation now follows canonical unicast IPv4 restrictions, with retired and
excluded addresses denied; local placement remains explicitly bound to one of the three known nodes.
No fallback origin, SSH pin weakening or blind mutation replay was introduced.

Scoped local result93 PASS/1 skip; DockerPython3.13.15/nginx result92 PASS/1 skip under768MiB/2CPU.
The three prior container collection failures (noexec temporary dependency mount, missing LXMF,
mixed hashed/unhashed dependency install) are preserved separately; none executed these tests.
The corrected environment installs unchanged control/identity locks and the independently hashed
messenger lock. Full exact-source CI remains required. Original CI artifact15752243692 has SHA256
`c63917a99fbcdb52ea6c9b9aae81ef9b9e7f028f337a47137d07c6ffdc22d4bf`.
The recorder41 checks pass in that failed job; this is not recurrence of its old batch CPU refusal.

New HTTP closure/archive SHA256:
`99bf48a23fcc0b5fed3791d10eb7ab17b806100f6d37cb85f1f0bb49526ca7f2`.
Private artifact/source inventory: `fc-mesh-transfer-20261203-1600/http-catalog-candidate`.
Built and isolated-import checked, not installed as production writer. Prior8dc/51f/58c receipts
are immutable. No production timer/service, registry, authority, grant or floor changed in this fix.

## Fresh state and selected target

13:51UTC strict-pinned reads confirm operation `scheduled-1796298731-99c7f354ed37cb1b`
COMMITTED, independently verified CLEANED archives on all3, no current owners. Floor27499 and
leaf/CRL15:52:40UTC remain valid; authorities expire16January2027 22:36:48UTC. Directories validate,
gateways remain on their11:53 invocations without restart. OWNER invocation
`0cdcc70a1afc4f4db98c94aabc41b959` remains active, Restart=no, stop16:44:59UTC/permission16:45UTC.
Next natural due is still expected around14:37UTC, not a forced operation or an accepted future PASS.

**Selected target: NL1 185.10.158.212.** Ubuntu26.04.1/Python3.14.4 and resolved interpreter SHA
`52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41` match RU's installed runtime.
Two CPUs, available RAM1,190,516KiB, free disk35,292,745,728bytes; measured load0.87/0.72/0.76.
Current Family Connect cgroups report oom/oom_kill0. This is current-cgroup evidence, not proof of no
historical OOM. NL2 has more free RAM/disk but a different Python3.12.3/Ubuntu24.04.5 baseline; NL1
avoids an unnecessary interpreter/dependency migration. Production API co-location remains unqualified.

## Authenticated server-only RPC qualification

At14:11UTC NL1 executes real source/role/operation-bound restricted RPC against **both NL1 and NL2**
using the preserved RPC key and existing strict final host pins, without RU or OWNER as carrier.
Invocation `6651f23c0ce54c658d62fca05acedb8e`, UID/GID0, ProtectSystem=strict,
ProtectHome=yes, PrivateTmp=yes, NoNewPrivileges=yes, AF_INET/INET6/UNIX; only dedicated probe state
writable. Renewal's actual10min start/90s stop bounds are retained. The bounded unit completes0 in
19.520s, peak17MiB. `inspect` and `public-gateway` pass, including a new SSH connection after an
intentionally terminated response stream; pre/post inspect hashes match. Wrong source is rejected
with RPC_RESPONSE_BINDING. Mutation RPC count is **zero**; this does not qualify loss after a business
effect or production writer transfer. No broad management key or firewall permission was introduced.

NL1's own forced-command grant was temporarily extended only for its exact source IP with16:45UTC
expiry, then restored byte-for-byte. NL2's existing restricted grant already permits this route.
Only a root-private copy of existing RPC credentials and two pinned runtime modules was staged under
`/var/lib/fc-mesh-control-move-20261203-1351`; no authority/private signer/registry was copied there.
The first both-node harness kept RemainAfterExit and its waiter timed out: terminal exit0/read-only
state was reconciled, its own unit stopped and exact grant restored before the corrected qualification.
Original failed harness outputs are preserved; they are not reported as network failures.

Private evidence: `/home/joker/.local/state/fc-mesh-control-move-20261203-1351`.
Other retained read-only failures: symlink rejected by the capacity helper; bounded RU journal timeout;
one RU SSH readback timeout; optional missing RU family-restricted account lookup. No service restart
or unsafe recovery was applied in response. Corrected NL capacity read uses current cgroup counters.

## Client candidate and remaining gates

Implemented source-bound **NL1 endpoint** for Android Friends API/load, desktop Friends API/load,
chat HTTP request identity and readiness relay. TLS verification, proof semantics, identities, caches,
floors, redirect refusal and no replay are preserved. No new discovery/cryptography mechanism.
Android127 is a **source candidate**, not signed/installed/public. Public126/catalog9 is immutable.
Exact previous Android UI/native source guards remain checked through the narrow reversible endpoint
projection; accepted code is not replaced by an old main snapshot.

98 focused Python checks PASS;96 adjacent client/readiness checks PASS (overlapping selections, not
194 unique tests). Platform CI, signed packages, NL1 public TLS/API, full-state fencing/transfer and
co-located production writers are **PENDING**. Existing release clients cannot be silently redirected.
Current owner phone has no ADB connection; no install or fresh native user-path acceptance is claimed.

**Next:** qualify the NL1 client-delivery and single-writer transfer boundary before changing ownership.
Do not disable current RU/OWNER maintenance merely because the NL-to-NL read-only path passed.
Natural due after migration, OWNER-off maintenance and both full native tests remain mandatory.
Historical NL1 HTTPS failures/NL2 EOF, original UNKNOWN and all earlier acceptances remain in scope.

## Client packaging follow-up,14:25UTC

Source checkpoint `4b306f455f73392c3a47c67610aa33f520d8b2e5` is pushed and remote-verified.
CI47124762924 exposed a real new closure omission: Linux bundle imported the new endpoint module
without packaging it. Both explicit Linux package manifests now include `control_endpoint.py`, with
an isolated bundle-import regression.91 focused package/endpoint/owner/readiness/vector checks PASS
using the locked environment plus the matching system GI bindings. Initial local environments lacking
GI or LXMF failed distinctly; no dependency failure is called a product PASS.

Android readiness wire47124763120 and Windows control conformance47124763151 PASS on4b306f45.
Desktop Auto47124763003 refuses48 existing Android106 carrier-source mismatches; these carrier inputs
and reference manifests are unchanged by this endpoint change. That refusal is preserved, not waived
by modifying accepted hashes. Platform build/release gates remain pending; nothing is signed/published.
The legacy readiness installer accepts a three-file closure and is not applicable unchanged to the
new endpoint-dependent relay. Any new server package must explicitly include that dependency.

## TLS and second packaging boundary

NL1's installed distro Certbot4 is too old for IP certificates. A separate root-private Certbot5.4
environment was staged under `/var/lib/fc-mesh-control-tls-20261203`, using a hash-locked dependency
resolution (`4b2d28d66669c0332bfebc44378339543e80578c8ed1b00d34dfe501d20f9801`). No global package,
Docker, gateway service, MESH key or registry change. First ACME staging invocation
`5567cdaf7b4b489e8dd0174ebd5e3825` fails connect; independent listener/curl/nft readback identifies
the specific local ingress policy lacking TCP80. This is **not** the cause of the historical RU↔NL loss.

With an exact temporary eth0→NL1:80 rule, new staging invocation
`433a26fc9822474da5c85345f5f15db6` succeeds. Production ACME invocation
`a2667802e7994e6885bcb226f24704ad` issues an IP-SAN certificate, valid through
**10December2026 05:35:56UTC**. Independent default-trust HTTPS8443 nonce verification passes;
certificate SHA256 `c27a9f225100c43ae5aa258b23a7ffa15a36df9eb0bc42e4dc2a6883437cbe3f`.
Only the verifier's OWNER source was allowed on8443. All own probe services/listeners/rules are retired
and exact firewall prestate restored. This is staged TLS material, **not an active API or an installed
TLS renewal service**. Those lifecycle/binding gates remain before production use.

CI47126627401 Linux voice PASS after the first closure fix.47126627387 exposes the separate privileged
system-component closure, which also imports chat_direct. Its installer inventory now includes the
endpoint module; the internal candidate requires it. Legacy six-file load stays self-contained, with
an origin-equality test rather than a new missing-package dependency.98 focused closure/endpoint/
owner/readiness/vector/CI checks PASS. Android source inputs remain unchanged since4b306f45; cancelled
builds are not acceptance. Release/signing/installation and fresh client issuance remain pending.

14:39 independent reads confirm the next real scheduled operation
`scheduled-1796308645-9b87ed066fbc87b7`, invocation `d4a0a71036f040eabe4b87e721c0b6ce`,
COMMITTED/CLEANED all3/no owners, floor27500, leaf/CRL **18:38:07UTC**. This still uses RU/OWNER,
not the proposed NL control role. The preceding14:22 NOOP remains distinct.

## Explicit finite continuity and final operational acceptance

The move cannot yet replace the only compatible issuer: client signing/delivery, full shared-state
writer fencing and fault-qualified transfer remain open. To avoid the known16:45 channel deadline,
the accepted unchanged OWNER adapters were source-bound into a new **20:30UTC** continuation, with
new exact grant lines and sockets. No cadence, TTL, clocks, authentication, runtime limits or automatic
renewal policy changed. This is continuity, **not NL autonomy**. New OWNER invocation
`dd1f3382abb6400ca1b232fa9cf6d5ae`, PID1645957, started14:41:04UTC, RuntimeMax5h48m55s,
planned stop20:29:59UTC, Restart=no. Loss requires guarded repair; no RPC replay/reconnect daemon.

First load qualification hits its original6s deadline, retained with original output. Existing live
load was still fresh; added bounded deadline/exit observation then measures six authenticated reads
at4.49–5.29s, unchanged UID994/GID982, CPU5%, MemoryMax96MiB,6s deadline. No claim that the first
timeout's root cause was identified. Root and directory contexts pass; before transition current
oneshots finish and no ownership is present. Exact drop-ins, dependencies, UID/resource and mounted
sockets are independently checked. Original timer policies are restored, all own holds removed.

Only the old1045 forwarding unit and exact owned16:45 grant lines are retired. Its first retirement
guard refused changed dynamic ExecStart telemetry; same InvocationID/MainPID, actual `/proc` argv,
executable and lifetime/policy were independently reconciled before retirement. No guessed PID stop.
New directory invocations advance;14:52 invocation `8c64ce52ef9c4a52bd9f685ae7bccc9d` is successful
**NOOP**, not a second renewal. The14:37 real renewal used the old OWNER topology;20:30 continuation
has not itself reached a natural due yet. Next due opens17:08:07UTC, eligible poll expected17:22.

Fresh existing-probe-identity issuance still uses RU HTTPS, then native directory import and normal
MESH, not the management tunnel: **NL1 14:51:11UTC / NL2 14:52:10UTC**, both authentication PASS,
HTTPS4/4, DNS3/3, expected egress. Three independent HTTP200 public-load samples advance for both.
These are real current user paths, **not a fresh NL-issued bootstrap**. Historical intermittent NL1
HTTPS and NL2 EOF remain unresolved separately. No production control cutover or new-writer recovery
acceptance is claimed. [Sanitized receipt](2026-12-03-mesh-nl-control-migration.receipt.json).

Private continuation evidence: `/home/joker/.local/state/fc-mesh-continuity-20261203-1450`.
Initial native harness imports failed before any probe effect; corrected locked Python/import path
uses the original pinned native probes. No credentials/identities/failed receipts are overwritten.

## CI and local checkpoint boundary

Phase0 47126626935 on370595ab is FAILED, not reused as PASS. Its full-pytest artifact15735078893
identifies `tests/test_ru_attribution_recorder.py::test_real_burst_eviction_and_tracer_error_visible`;
root, snapshot314 and native314 contexts pass. The failover image gate also fails its full suite.
Those unchanged recorder/failover inputs are retained separately; the changed packaging failures
are addressed locally, with98 focused checks passing. Android build/release acceptance remains pending.

The Git metadata filesystem `/mnt/data` reached ENOSPC during checkpoint. Only this worktree's
backed-up index was converted with Git's supported v4 format; no data/evidence/backing cleanup.
If the final fast-forward is pushed using preserved alternate Git objects, ordinary local HEAD/ref
updates still need free space and explicit readback reconciliation. Keep the saved object store and
index under the private migration evidence root; never reset/clean or force-push to hide divergence.

## 15:11 exact Linux candidate source bindings

Checkpoint79a38b0e39d0b193de2af90561b19433ff6af031 was fast-forward pushed and independently verified
at the remote feature ref. Local HEAD remains370595ab because the common metadata filesystem cannot
write ref updates. The complete public object store and checkpoint index are retained; main is unchanged.

CI47133133571 now passes packaging/privilege regressions and system smoke, then refuses the old
`system-reference.json` Python-source pins. Only installer, backend load origin, chat issuer and the
new endpoint dependency differ. Their exact hashes are updated; native/RNS/carrier pins are untouched.
A new regression compares the entire installer Python closure to that explicit reference.56 focused
endpoint/packaging/owner/readiness tests PASS. An initial invocation selected a nonexistent test file
and ran no tests; the corrected selection is the56-test result. No production service changes here.
Published126 and client installation are unchanged; successful unrelated jobs do not satisfy signing,
fresh NL issuance or the single-writer cutover gates.

## 15:29 inactive runtime and bounded NL1 HTTPS qualification

Linux internal candidate47135436355 on62ac68cdfccd508a369a9495b7ae22d4c88660bd is **SUCCESS**, including
the real isolated packaging/privilege gates that previously refused the incomplete source closure.
Client builds47135436055: Linux/Windows/Windows-compatibility SUCCESS; Android still running its real
emulator lifecycle at15:29. Phase0 and Linux control remain in progress. No signed127/package install
or publication is claimed; original126/catalog9 remain immutable and current for users.

NL1 has an isolated root-private26-package Python3.14 environment at
`/var/lib/fc-mesh-control-api-20261203-1525`, installed from the existing control/identity version locks
and a resolved hash lock `3eee3cd6425ac51710316b9e9de9063b4a582f21af80679361f74ba92c520096`.
Pip dependency check and the exact installed HTTP archive's isolated import PASS. The archive remains
`58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627`; no production state/key is copied.

15:19 synthetic qualification uses this real archive, separate fixture issuer/identity/registry and
the publicly trusted NL1 IP TLS certificate. Unit UID/GID0, ProtectSystem=strict, ProtectHome=yes,
NoNewPrivileges=yes, explicit EnvironmentFile and only fixture-state/gate writable mappings;
MemoryMax192MiB, CPU20%, RuntimeMax180s, stop15s. These are bounded **test** units, not an accepted
permanent ingress or the load consumer's limits. Initial invocation
`17ee4add5da84c5faec3d418c03f36b0` and restart `fbcc312b2f1b4140b6c782cd9e219a71` pass:
HTTPS fresh challenge/issuance, delegated-signature/leaf/directory validation, used-proof403,
fresh challenge after discarding the previous application result retains one certificate, and a
service restart preserves that certificate and fixture identity/grant. Independent SQLite readback
has1device/1grant/1certificate and no pending gate marker; peak26,038,272bytes. This does **not** simulate
a lost SSH handoff reply after an ownership effect, nor accept fresh production-identity issuance.

Original failures are retained: first client receives connection-refused after a fixed one-second
startup wait; no certificate issued and no recorded server exit failure. A new fixture waits for the
actual bounded listener. Its test then incorrectly expects identity in certificate CN; this service
uses SERIAL_NUMBER. It issued one synthetic certificate before that harness assertion. A third fresh
fixture corrects that assertion and passes. No production gateway is restarted to obtain the PASS.
All own transient units/listeners and exact source-restricted8443 rules are removed; original firewall
and production gateway invocation `3e3463732b4a4fd4a05be994e412515e`/NRestarts0 are independently retained.

Controller staging initially refuses an existing `/opt/apps/family_connect/mesh-control`; inspection
finds the historical reverse candidate, not an active relocated authority. Nothing there is erased or
replayed. A separate `nl-owner-20261203/runtime/e9fd31754bdf-inactive` subtree now holds18 exact public
source/API/anchor/host-pin files, logical-role-preserving drafts and no signer, registry or RPC private
key. Import uses the actual renewal interpreter contract `-E -s -B`, not an invented isolated-script
import policy. Independent readback validates delivered bytes/modes/UID/interpreter/drafts and the
absence of active units, state roots and scheduling permission. Stage-manifest SHA256:
`1fb35cdfc75c0da87f2bdaafa6495b594212e8d922624a85fe8ae7214ce2957b`.

15:21–15:23 independent RU/NL1/NL2 observations still confirm27500,18:38:07UTC, COMMITTED/CLEANED
`scheduled-1796308645-9b87ed066fbc87b7`, no owners, valid directories and three advancing HTTP200 load
cycles.15:29 journal readback identifies15:22 invocation `e8cfc61a96224fcbb2b7f1df7bf3c74a` as **NOOP**,
not another renewal. Current OWNER1450 is active, Restart=no, absolute expiry20:30UTC. Natural renewal
on NL is not accepted; production control remains RU. The last full native tests are14:51/14:52 PASS,
not replaced by this synthetic test. Historical NL1 HTTPS/NL2 EOF causes remain separate.

Remaining transfer gate is still substantive: complete shared writer-cohort binding/persistent old
fence, consistent whole-state transfer and fault-qualified forward recovery, permanent NL ingress/TLS
lifecycle, and a signed/installed compatible client before fencing its old issuer. These have **not**
been executed. No production authority transfer, automatic NL renewal or OWNER independence is claimed.
[Additional sanitized qualification receipt](2026-12-03-mesh-nl-api-qualification.receipt.json).

## 15:38 actual writer retirement boundary

The additional scoped RU read is **read-only**, with unchanged HTTP invocation and no production
drain/fence/stop. It observes7,526 retained markers in the active HTTP capture gate, each36bytes with
SHA256 `c4e67451aea52629858944ca2f0625f159cf1d15beb32c04e2bd60603a4fc957`; oldest25November15:04:28UTC,
newest3December15:34:21UTC. This is a live observation, not an atomic quiescent marker snapshot.
The payload is the same opaque capture-operation marker; it does not identify a request, outcome or
scheduled operation. No guess or replay is permitted, and these must not be described as7,526 current
renewal owners. Current renewal remains COMMITTED/CLEANED/unowned independently.

Installed `control/capture_gate.py` equals current tested source SHA256
`da28d940e2e17e2dbb1fbbde8cc04c59d29cffc8762ada717135504e2ffa4906`. The three existing focused
ambiguous/unknown-marker tests pass and demonstrate `UNSETTLED_OPERATION` without marker removal.
The installed HTTP writer additionally has TimeoutStopUSec=infinity, KillMode=mixed, SendSIGKILL=no.
Neither a new empty gate nor the synthetic bounded unit proves safe production writer retirement.
This establishes the next concrete implementation/qualification boundary: operation-bound persistent
fencing and a complete state/history handoff that retains historical ambiguity, prevents stale-writer
restart and supports forward readback without repeating unknown effects. It is not authorization to
delete the markers, declare their business effects complete, or require unrelated full HA acceptance.

Independent schema comparison corrects the earlier prose count28 to27; initial/current table-name
sets are identical. Original private observations/failed receipts are not rewritten.

At15:38: Linux internal47135436355 and Linux control47135436303 SUCCESS. Phase0 tests job144356125777
SUCCESS; failover144356126481 fails the same unchanged
`tests/test_ru_attribution_recorder.py::test_real_burst_eviction_and_tracer_error_visible`.
Downloaded artifact15744820194 SHA256
`dc0afaf72354b0ba3e91f7037b15f7dab4795df419fdb91cdcc595903a313d29` confirms the specific failure.
Neither recorder source nor its test changes in this migration. Android144356680875 is still running;
no fabricated build/signing/installation PASS. OWNER1450 remains active at15:38 with unchanged absolute
20:30 expiry. No service state is changed by this read. Main/support75 remain untouched.
[Writer-boundary receipt](2026-12-03-mesh-nl-writer-boundary.receipt.json).

## 16:00UTC Git recovery and current scope

Common Git filesystem had zero available bytes but18,992,856 free inodes. The exact already-inventoried
`state-client-build/mesh-perf-3/cache` was copied to private local storage, all6169 file hashes/modes
verified, then its original path replaced by a symlink. No cache content, evidence, Git objects or
reservations were discarded. Private receipt/index backups live in `fc-mesh-transfer-20261203-1600`.
Fetch obtained the four linear descendants of370595ab; saved checkpoint index and worktree match
f9957469. Object connectivity passes. A retained stash preserves the original index/worktree/untracked
files; `merge --ff-only` leaves local/remote feature equal atf99574699f8a24d3967b1f2c12d87b7923857575
with clean status. Main is unchanged. Approximately24MiB remains for Git; do not build into that reserve.
Bounded ephemeral Docker/tmpfs scratch is the intended separate native-build allocation; a successful
allocation/build is not yet claimed. Root storage has approximately393MiB, not enough for a full APK build.

Fresh readback:15:52 invocation62014dba60f940908eaf09b5f9f46cca is NOOP. Coordinator still records
the real14:37 scheduled operation as COMMITTED. OWNER1450 remains active under its original finite
20:30UTC authorization and Restart=no; no continuity policy was changed. The new user explicitly scopes
the native omission and recorder resource refusal into this task. Neither is waived by older CI passes.

## 16:20UTC native candidate and recorder correction

`readinessOrigin` is corrected to NL1; `NewNormalHTTPS` consumes that same binding. Real constructors
are exercised without changing their origin: protected sockets reach a local TLS server holding a
synthetic certificate for the NL1 IP. Tests verify unchanged proof bytes, redirect refusal, one request
after response loss, and untrusted-certificate rejection. Desktopmesh/underlay race tests PASS; all
worker packages also PASS race tests in the candidate package build. Historical106/native references
are not rewritten. `--control-candidate` selects the exact separately sealed source inventory; the
default historical builder remains strict. Candidate reference is `nl-control-native-candidate-v1`.

Built Linux binary SHA256 `367332b8aa43a834106a9d8d69729d5fedfe0e8cc32aa1bd0e548693db78eec2`,
29,163,055bytes, source digest `22f257439070277a453146a1a919e330253f3268e0c579118485aa02c903d505`,
Go1.26.1. Build/source/dependency/license manifests remain with private build evidence, not Git binaries.
`tests/fixtures/nl_native_package.py` verifies binary/source hashes, then actually invokes both stdio
entrypoints in a disposable loopback-only network namespace with a synthetic NL1-IP interface/TLS
certificate. Observed paths are `/friends/challenge` and `/friends/restricted-readiness/challenge`;
public synthetic identity is unchanged. This verifies shipped transport, not real production issuance.
Original harness framing error remains retained; corrected framing matches the existing four-byte
length protocol. The new source-closure/package-adjacent Python selection passes37 tests.

The recorder's read quantum was equal to its65,536-byte line bound: one batch parsed thousands of
records before checking0.2CPU/10s limits. In Docker/Python3.13.15, a controlled150µs/event workload
reproduces batch_cost_limit/SIGINT/4299events/missingEND/partial23bytes at65,536-byte reads. With the
same producer/cost/limits and4,096-byte reads,5001events/905evictions/4096retained/END/full-drain PASS;
maximum batch CPU0.022702s versus0.332322s in the reproduction. The64KiB line bound and all resource,
stop, accounting and eviction policies stay intact. This reproduces the mechanism, **not** the unknown
origin of CI's0.238118543 CPU cost or historical3846/5001. A separate bounded heap diagnostic does not
establish GC as that cause.41 scoped recorder/protocol tests PASS in the corresponding Python Docker
version; the full-suite successor job is still required.

The focused run also exposed two test-fixture races: injecting CPU exhaustion before producer-ready,
and SIGINT during interpreter teardown after the synthetic producer had already completed. Injection
now follows the existing ready witness; only the completed synthetic burst ignores the late signal.
Incomplete-prefix/forced-stop fixtures and production SIGINT/SIGKILL policy remain unchanged.
The original failing runs/receipts are preserved, not reclassified as PASS.

Previous Android job144356680875 on62ac completed SUCCESS at16:02:31UTC. No duplicate job was launched;
its success does not cover the new native inputs or imply signing/install/publication. No APK, catalog,
old126/desktop installation, online authority or production service is changed by this checkpoint.

## 16:46UTC executable local retirement and physical dispatch

The exact installed58c5 archive, not the older bridge, is exercised on two isolated NL1 units with
its real infinite stop timeout, mixed kill mode and SendSIGKILL=no. A partial HTTP request remains
admitted during SIGTERM. The bounded controller returns a retained refusal in2.18s; it never kills
the writer. Once that connection closes, another controller observes empty local workload and finishes.
The second case kills only the synthetic migration controller after its durable stop-accepted witness;
a new controller continues the same plan. Both completed repeats issue no new stop, preserve history
and revalidate source/fence/workload. A persistent ConditionPathExists fence survives daemon-reload
and refuses systemd restart. No actual machine reboot is claimed.

Source97254f8c binds the root qualification and independent readback. All37 original opaque markers
remain byte-identical; the disconnected HTTP request adds one more unresolved marker.38 is the actual
final count, not37. The earlier fixture's incorrect37 assertion and first EnvironmentFiles observation
refusal are retained separately. No historical business outcome is inferred. The ordinary strict Gate
is unchanged. This component explicitly reports activation false, downstream effects NOT_ATTESTED
and full writer cohort NOT_ATTESTED. Manual entrypoints, delayed remote register and full27-table plus
related stores remain the transfer gate; **this is not executable full relocation acceptance**.

Physical dispatch now uses the selected host and explicit local gateway placement. On NL1, RU requests
use the existing pinned remote registration path rather than running RU's register role locally.
Candidate HTTP archive SHA25651f88ecfcb434baf8b978e1166485e10ce81b87afcb3d1bcd69ba89a3558d5d0
has a deterministic source/dependency closure and isolated import PASS.17 dispatch tests include the
actual handler and archive bytes.10 retirement tests cover repeat, source/drop-in/marker drift, active
or detached workload and unknown stop response without another SIGTERM. No production dispatch delivery.

0a52 phase0 full-pytest and Docker failover build now pass; remaining steps are observed rather than
retried. Native bridge CI144406405903 refused the old shared106 reference before building. Its workflow
now explicitly selects the separately sealed control candidate; historical106 pins remain immutable.
Previous section's16:29 heading was a prose clock-label error, corrected to16:20; raw evidence unchanged.

## 16:57UTC normal NL1 TLS lifecycle and current availability

Installed source3cfe3d66, unit05dbdacb, timer82a23ff0; hash-locked certbot5.4.0 lock4b2d28d6.
Actual system service runs root with ProtectSystem=strict/ProtectHome,128MiB,32tasks,190s deadline and
only its TLS state directory writable. ACME staging dry-run invocation6b53038b07b34bad81853b052ab09376
PASS preserves the production certificate. Interruption test0e8bddf8148149c6b639357d801edd64 terminates
only a no-certbot challenge-rule fixture; ExecStopPost removes precisely the helper-owned rule.
The original gateway invocation/firewall are independently unchanged. Normal invocation
08bc151eeeb644de9a2a692145b48c7d succeeds without replacing the still-valid certificate (NOOP).
Timer enabled, next4December00:04:32UTC; no qualification drop-ins remain. Certificate still expires
10December05:35:56UTC. No long-lived TCP80 allow rule or public API8443 listener was installed.
Future ingress reload integration and permanent API serving remain required; no fresh NL production
issuance is claimed. [Independent lifecycle receipt](2026-12-03-mesh-nl-tls-lifecycle.receipt.json).

16:53–16:55 exact current profiles/directories validate on RU/NL1/NL2, all unowned with CLEANED archives
for scheduled-1796308645-9b87ed066fbc87b7, floor27500, leaf/CRL18:38:07UTC. Three HTTP200 load samples
advance. Native approved-identity tests at16:54:08/16:55:10UTC pass both directories/import, Family auth,
4HTTPS/3DNS/expected egress. This is the existing RU-issued topology, not candidate127 or NL issuance.
Historical traffic failures remain independently unresolved. OWNER1450 remains active and finite to
20:30UTC; Restart=no means lost forwarding does not self-repair. Next eligible MESH due around17:22UTC
is still PENDING, not the current16:52 poll or TLS NOOP. No holds or production gateway changes.

0a52 phase0 full-pytest144406404866 and complete failover144406405352 now SUCCESS. The exact recorded
Docker/full-suite CPU refusal gate is therefore passed on the bounded-quantum successor, without
raising limits or retrying unchanged source. Android144406559499 remains running (Android15 accepted,
8.1 stage ongoing); no signing/publication or overall Android PASS is claimed.

## 17:07UTC shared state placement, not a projection-only transfer

The relocated API previously retained a hidden chat-sync ROOT and hardcoded notices export. HTTP and
the chat timer now pass the selected registry root to the existing pinned/forced-command chat publisher;
its lock/key/known_hosts follow that root. HTTP exposes a bound absolute notices-export argument.
Default old placement remains compatible; future NL1 units must explicitly bind root/export and
physical local-gateway. No arbitrary request field can select these administrative mappings.

Archive8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe is built with its full
deterministic source/dependency closure and isolated import PASS. NL1 runs those exact bytes under
the existing root/strict synthetic fixture and verified public IP TLS. Fresh synthetic issuance,
used-proof refusal, unchanged certificate after application-discarded result, and control restart PASS;
all own temporary public ingress/unit changes are removed, gateway invocation unchanged. This is not
production client issuance or actual ownership-transfer response-loss qualification.

The checked route/state contract covers every allowed Friends POST and the27-table production census,
plus notices/diagnostics/technical metadata, routing and chat sources/effects. It explicitly requires a
fresh consistent full-state capture after cohort retirement and does not permit activation. Central
paid-reconcile projection and RU-local paid-watch are classified separately; no deny enforcement is
disabled. The exact manual/boot writer census and delayed accepted remote-register fence remain open.
Original HTTP51f88ecf and58c5 receipts remain immutable; no production DB/key copy or writer switch.

96 scoped checks PASS with53 environment-dependent skips;51 HTTP/lifecycle checks PASS with17 fixture
skips. Real root/TLS fixture supplies the specific package/issuance/restart evidence, not coverage for
the skipped entire platform/HA suites. Additional constructor/route tests verify CLI root/export and
physical dispatch. Old126 and published desktop versions are unchanged; signed rollout remains open.
