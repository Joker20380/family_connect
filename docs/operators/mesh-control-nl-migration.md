# MESH control relocation — NL1, not a second authority writer

## Planned old-unit retirement profile

When closure uses `mesh_receiver_retirement`, each corresponding physical host unit
binding must predeclare `retirement_fence(unit, closed_path)` before CLOSE. This pins the
exact `90-legacy-retirement.conf` bytes/path and the local old receiver's closed marker.
It does not install a fence or permit a write. Preparation can observe the original unit
profile only while that marker and the future drop-in are absent. An installed drop-in
must match the predeclared pin and the exact effective PID1 drop-in list, with no pending
daemon reload. Once the marker exists, missing/removal of the drop-in is a refusal,
including after reboot. Closed/activation checks additionally retain inactive PID0,
empty-job, old-gate, plan and admission requirements. Never add an arbitrary observed
drop-in to an old plan after CLOSE or rewrite a retained failed operation.

## Physical maintenance admission gate

Separate-host coordinators must configure the distributed receiver's `maintenance` routes
for both NL participants. Each route uses a dedicated restricted SSH identity and root-pinned
`mesh_successor_maintenance.py` policy, local native Node/locator, interpreter and archives.
Only the bounded read-only inventory contract is available without signed cycle evidence.
Mutation requires local boot qualification, durable successor admission and an exact NL1
signed cycle binding. Never substitute access to NL1 files/PIDs, disable boot checks, copy
the issuance key to gateways or fall back to the legacy unsigned receiver. Pin the receiver's
own interpreter independently of the normal API interpreter.

Preserve native operation journals/UNKNOWN receipts. A timeout or lost response requires
independent native readback; signing the same request is not permission to repeat its effect.
The existing120-second readback grace permits no new mutation. Full physical composition,
restart and scheduled-renewal acceptance are required before production CLOSE; source-only
regressions do not satisfy that gate.

## Physical capture execution — pre-CLOSE gate

For separate hosts, pin `scripts/mesh_capture_rpc.py` with independent host/client policies,
the same null-proof capture template, original operation/deadline and physical participant
identities. Prepare and qualify the restricted source endpoint before CLOSE. The canonical
executor's optional `steps.capture` runs `--plan POLICY --plan-sha256 HASH run` on NL1;
its `status` is independent readback. The preflight requires no source RPC owner and
`NOT_STARTED` capture state. It must not be bypassed after a preparation failure.

Only the actual six closure-proof hashes may fill the template after closure. Keep capture
intent, request, signed response, full sealed output and any uncertain partial output.
When a response is lost, query the original result rather than resending capture. A proven
complete sealed capture may reconcile its original RPC owner; partial or inconsistent state
stays UNKNOWN and does not permit replay. This component grants no admission or activation.
Follow capture with the independent delivery/verification/inactive-apply gates below.

## Restricted snapshot delivery — source contract, not production admission

`scripts/mesh_capture_delivery.py` provides root-pinned RU export and NL1 recipient policies.
Use a dedicated authenticated host-RPC endpoint whose only observations are `capture-info`
and `capture-chunk`; its action set is empty. Bind the original operation, expiry, generation,
physical machines, exact source boot and plan/capture hashes. The target policy pins its
peer, interpreter, source/dependencies and a new private destination outside active/apply roots.
The recipient command is `--config POLICY --sha256 HASH receive` with canonical `null` stdin.

Only sealed inventory objects are exported; no arbitrary remote path is accepted. Each chunk
is128KiB, with512MiB total/100016-object bounds and64MiB disk headroom. Keep the whole original
deadline: do not extend it to finish a slow copy. A matching partial byte-copy may be resumed;
changed prefixes/destination files are retained and refused. This permission never applies
to capture, activation, admission or other business RPCs. Preserve UNKNOWN outcomes unchanged.
`DELIVERED_VERIFIED` means independently verified inactive material, not current live fences,
admission, applied state, working API or autonomy. All remaining production gates still apply.

## Production diagnostics safety — incident override, 10 December

Physical successor pre-CLOSE qualification must install its scoped inactive units and
execute the actual PID1 namespace/load probes with their unchanged sandbox and provenance
checks. A successful stage-only subprocess is insufficient. A legacy user-writable paid
archive is not a trusted successor executable: stage a separate root-owned copy only from
the pinned accepted code capsule and verify its hash. Do not chmod the old writer's artifact
or replay the failed preflight operation. The independent-host integrated result is still
required before any production CLOSE.

Read [PRODUCTION_STATE](../PRODUCTION_STATE.md), [STATUS](../STATUS.md) and the current
PLAN priority before treating any dated procedure below as current. A production incident
stops development/qualification until recovery is verified; read-only does not mean cheap.
Latest owner exception,10December16:20UTC: RU client AWG/TCP serves only the owner;
do not investigate or recover those transports. Continue isolated migration development.
This does not waive NL continuity, RU authority/renewal checks or production admission gates,
and does not establish the proposed external cause of RU stops.

- Never use wildcard unit names in production `journalctl` queries. Enumerate exact unit
  names from cheap systemd metadata first. `-n` limits returned lines, not journal I/O.
- Under I/O pressure, use bounded `/proc`/cgroup samples and exact unit state, not journal
  scans, recursive hashes, archive verification or repeated authentication matrices.
- Bound diagnostic work on the remote host as well as at the SSH caller. A local timeout
  alone may orphan the remote reader. Use an owned remote timeout/process group and verify
  its termination; retain unknown outcomes instead of launching duplicate work.
- Retire only processes bound to the diagnostic operation by start time, command and
  cgroup. Never use global `pkill`, stop production consumers to silence errors, or weaken
  paid-watch/revocation enforcement. Preserve original evidence and recovery records.
- Keep one finite credential observer. Serialize any necessary post-recovery connection
  verification; do not run same-identity setups concurrently or loop on failed admission.

See the [10 December incident](../releases/2026-12-10-mesh-migration.md#production-incident-and-diagnostic-load-1457utc).

## Host-local RPC foundation — not yet a production receiver

`control/mesh_host_rpc.py` and `scripts/mesh_host_rpc.py` provide a separately pinned,
host-local protocol (`family-connect/physical-host-rpc/v2`). They do not activate the
successor, replace v1 admission, install keys or extend production grants.

- Each host owns its private configuration, journal and distinct receipt-signing key.
  Requests bind controller machine identity, target identity/role configuration, generation,
  local boot, exact action/payload, random request ID and a maximum90s validity. The controller
  key is not the MESH signer key; never distribute signer-private material to receivers.
- Strict forced-command SSH pins the host key and disables agents, forwards, proxy and
  multiplex reuse. The endpoint source and every configured local handler are root-owned
  and hash-pinned. The SSH command must be exactly `mesh-host-v2`; stdin is bounded canonical
  signed JSON, not shell arguments. Configuration supplies fixed argv, not client-selected paths.
- Qualification executes a pinned local environment probe. A new boot requires a fresh
  qualified local identity. Every new mutating request also requires its exact local admission
  proof; unresolved execution blocks both new business work and requalification.
- Intent is durably committed before the handler runs. A zero exit is insufficient: only
  declared terminal results settle it. Duplicate delivery returns the identical signed result;
  a different payload under the same ID is refused. Lost responses use a fresh signed result
  query. UNKNOWN, an expired request or a missing journal never authorizes reexecution/reset.
- Wrapper deadline110s, handler deadline at most60s, bounded outputs and64MiB disk reserve
  are transport limits, not complete PID1/cgroup descendant containment. Qualification must
  still bind actual local units and domain effects. Receiver journal layout2 bounds active
  completions to32; it archives16 original requests/signed results atomically in FULL-sync
  SQLite. A signed checkpoint preserves generation/configuration, monotonic sequence floor,
  count and pending owner. Incremental receipt scrubbing is bounded to one archive per write.
  Only verified COMPLETED records are archived; UNKNOWN and unresolved evidence stay active.
  The compact replay index and archived originals are retained, not age-deleted.64MiB free
  reserve fails closed. Total durable storage grows: it is not bounded total disk usage.
  Existing layout1 journals refuse without reset; no in-place production migration is supplied.
  The controller serializes sequence allocation/dispatch and retains its durable counter.
  Outbound request-directory lifecycle and the successor domain adapter are implemented;
  full canonical physical composition and production scheduler acceptance remain gates.

The opt-in `scripts/test_mesh_host_rpc.py` harness requires an existing isolated image with
Python/cryptography/OpenSSH and a new private LinuxData evidence directory. It creates two
limited disposable containers on an internal-only network, with no host volumes or ports.
It performs actual native `capture_receiver.close_admission`, controller loss/readback,
duplicate delivery, network partition and container restart, and retains private evidence.
It explicitly reports `legacy_writer_retirement=NOT_ATTESTED`, `shared_kernel=true` and
`authority_transfer_permitted=false`. A native receiver fence is only one part of whole-writer
closure; no full CLOSED proof, actual publication, reboot acceptance or migration permit follows.

`scripts/test_mesh_host_rpc_kernel.py` is the separate opt-in independent-kernel qualification.
It requires KVM (no software fallback), cached guest/runner images and a fresh private LinuxData
directory. It exports independent disks, launches two actual systemd kernels under a networkless
bounded QEMU runner and exposes no host TCP ports. Only a private guest-to-guest Ethernet link
and owned serial test controls are present; guests have no shared filesystem. The serial agent
is fixture administration, not the business transport. Actual native receiver closure is sent
over the same strict signed SSH RPC. Hard receiver/controller resets must retain machine IDs,
change boot IDs, retain the native fence and require fresh local qualification before new work.
Old-boot and unqualified-new-boot refusals require independent NOT_FOUND readback (no intent)
and read-only local verification; a generic SSH error alone is not proof of the refusal cause.
Generated SSH keys and their directory must be fsynced before crash qualification. Keep failed
reports/evidence; retire only stopped, owned, regenerable fixture material. This test still
reports `legacy_writer_retirement=NOT_ATTESTED`, `physical_authority_reboot=false` and
`authority_transfer_permitted=false`: no domain-admission gate is replaced by a transport PASS.

## Historical procedure — 5 December, full composition not yet admitted

Current readback18:43:46–47UTC: actual operation `scheduled-1796491640-0833ea8d6ac2848d` is
COMMITTED with verified CLEANED archives and no owner on RU/NL1/NL2; floor27515 and leaf/CRL
through21:27:51UTC. This is OWNER-assisted. OWNER readback18:46 has invocation
732b115d0ffc48babff9937b186321cd, PID859788, NRestarts29 and bounded `Restart=on-failure`;
preserve stable consumer sockets. Re-read all of these observations before a modifying step.
Fresh window-unit reads preserve18:59:30 dispatch,18:59:59 forwarding and19:00UTC cleanup/CPU10→5%.
Neither this source checkpoint nor the elapsed fixture preparation extends that authority.
The finite cohort/proof producer, composer, separate admission, disjoint successor receivers and
mapped runtime now execute real isolated closure through delivered verify/inactive apply. The1832
operation additionally reserves exclusive authority and starts receivers/API/signer plus initial
publications, but activation remains UNKNOWN after a load sandbox failure; coordinator cycles are
not accepted. Preserve its permit, effects and old fences without replay or snapshot rollback.
Do not treat this partial activation as full rehearsal acceptance or freeze production yet.
NL1 readback17:17UTC confirms actual `fc-load`993:980, active TLS maintenance and its certificate
through10December05:35:56UTC, but no normal API unit or8443 listener. Before CLOSE, use the staged
read-only namespace probe to verify the canonical interpreter/venv/import origins under the private
app mount, and the separate load sandbox probe under the exact load-unit policy before CLOSE.
The latter must execute as993:980 with no supplementary groups, all five capability sets empty
and NoNewPrivileges, without SSH, samples or business writes. Admit only the exact configured
17-unit set when load is enabled; services still require MainPID0 while inactive. Preserve whole
SQLite-directory/WAL semantics in the mapped application.
See [current composition evidence and remaining gate](../releases/2026-12-05-mesh-full-composition.md).

At17:59UTC a separate continuity window **through2026-12-05T23:00:00Z** (00:00Brussels6December)
is proposed to OWNER, **not approved or installed**. The proposal keeps the same finite NL1/NL2
routes, strict host/key pins, stable consumer sockets and transport-only bounded reconnect;
no application replay, arbitrary SSH route or authority migration is added. Its proposed stop
boundaries are22:59:30 dispatch,22:59:59 forwarding and23:00 grants/cleanup/CPU10%→5%.
Before any installation, require that separate decision, a fresh actual operation/owner/consumer
readback, reconciliation rather than replay of unfinished work, and a new immutable package/receipt
with the exact future expiry and operation-owned cleanup. Independently verify the installed route,
grant and consumer pins plus all stop timers. Without that decision and verified installation,
the existing19:00UTC end and cleanup stay authoritative. Do not edit an old plan's expiry.

Historical15:32 readback: scheduled-1796481743-8d184ef3eda3def7 was COMMITTED/CLEANED/unowned,
floor27514, credentials through18:44:22; OWNER349b87bc/PID828460/NRestarts12. Superseded, not replayed.

Historical12:48 baseline (superseded by the readback above):

12:48 readback: actual renewal `scheduled-1796472726-b501caecf37fb4cd` is COMMITTED/CLEANED/unowned
on RU/NL1/NL2, floor27513 and leaf/CRL through16:12:38UTC. It uses OWNER. RU HTTP has changed to
16b606b7a141472ab424e6ae9bbbf261/PID3754774; bind the next operation freshly, not to11:54 or night PIDs.
OWNER905d0a1014714ce0b3e82029a258c467 has bounded `Restart=on-failure`, NRestarts7, unchanged
f952cf91 configuration and19:00 authorization.12:45 reads verify RU expiry timer18:59:59UTC,
load-budget restoration19:00UTC, and both NL grant-cleanup timers19:00UTC. Current RU load10% is
temporary; both NL remain5%. Do not replace these with historical18:00 cleanup instructions.
Source2f180a49 fixes the capture boundaries below but adds no full composer, actual admission or
normal API activation. The independent NL1 delivered fixture proves recovery only, not CLOSED.

12:18 capture/recovery correction: new captures use `fc-mesh-whole-state-intent-v2` and
`fc-mesh-whole-state-capture-v2`. The terminal pins the original inventory/logical-database manifest;
verify compares every transferred entry to that manifest, not just to hashes of the delivered copy.
WAL is merged into standalone SQLite and checked logically; SHM is not authoritative. Legacy v1
terminals are not rewritten or promoted to source-bound evidence. Keep their original source capsule.
Inventory receipts alone have a32MiB/100,000-entry/4096-byte-name reader; generic control files keep
their2MiB limit. Preflight reports doubled-inventory plus4MiB-envelope capacity against the limit.
Do not treat entry count as byte size, or skip this gate before closing writers.

After the original deadline, `mesh_whole_state verify` or `reconcile` accepts `--history` and uses
a separate120s **read-only** budget; wrap remote execution in an external130s timeout. It preserves
the original plan/expiry/terminals and reads delivered proof copies, not a new successful operation.
`mesh_target_apply --history` verifies an already applied inactive target only; absent/partial target
is retained/refused. Historical success never admits NL1 and cannot begin capture/apply. A subsequent
modifying operation needs its own live authorization and fresh old-writer fences; this patch does
not implement that separate admission executor. Never extend `expires_at` in the old plan.
The [source/capacity/recovery report](../releases/2026-12-05-mesh-capture-recovery.md) keeps unit-test
synthetic proofs separate from actual cohort/engine acceptance. The production chain remains open.

02:03 update: the old recursive inventory refusal now has an executable
[state projection/inactive apply component](../releases/2026-12-05-mesh-state-projection.md).
Use the247-entry template `deploy/friends/restricted/ru-state-projection-v1.json`, bind fresh
namespace/target identity inputs, and pin it in `fc-mesh-whole-state-plan-v2`. Never run the public
template as an operation: it deliberately lacks live machine/process bindings and closure proofs.
Preflight: `python3 -m scripts.mesh_whole_state preflight --plan "$PLAN" --plan-sha256 "$PIN"`.
Only after actual complete closure use the existing capture/continue/reconcile and independent verify,
then `python3 -m scripts.mesh_target_apply --plan "$PLAN" --plan-sha256 "$PIN" --capture "$CAPTURE" --capture-sha256 "$CAPTURE_PIN"`
on the bound inactive target. Apply is not admission; its output explicitly forbids activation.
Keep the separate live-old-fence admission gate and prepare actual normal API/runtime dependencies
before CLOSE. The successful production preflight is not a new whole-cohort closure certificate.

Previous runtime5c5b3902:252 root +27 context tests pass; its read-only projection preflight
passes19,451 selected entries/four SQLite/all27 tables. This is NOT a CLOSED/capture/admission receipt.
At02:08UTC the real current operation remains CLEANED/unowned27509 on all three nodes; the existing
19:00UTC authorization and stop/cleanup boundaries remain unchanged. Current source CI is separate.

Historical source0a9070a6 (deadline fix98566158): at01:19UTC a three-participant readback
verifies scheduled-1796433098-891d11034b13b664 COMMITTED/CLEANED/unowned, floor27509 and material
through05:12:35UTC. HTTP now9254432c; do not use the earlier ae37adec invocation or floor27508.
This natural renewal uses OWNER and does not change the authorized19:00UTC boundary. Re-read all
bindings for a real operation; these observations are not future plan constants.

Before a real freeze, complete the remaining [whole-cohort writer matrix](../releases/2026-12-05-mesh-writer-cohort.md);
the old state-layout component refusal is superseded by the projection checkpoint, not by full closure.
The installed-generation local fixture is not a substitute for complete receiver/engine proofs.
Capture v1 cannot recursively consume the real access root including its venv symlinks, nor the
994:982 load export under its current root-only state guard. Do not copy to an unaccounted staging
tree, normalize metadata or manufacture successful closure proofs to get past those refusals.

Baseline source is7656af20 and documentation checkpoint c932d818. The successor source adds
post-I/O sender deadline checks, not a new deadline or an outage-cause claim. At00:48UTC fresh
readbacks independently verify scheduled-1796423191-2e95a35964994e91 COMMITTED/CLEANED on all
three nodes, no owner, floor27508 and leaf/CRL through02:27:09UTC. These values are observations,
not constants for another operation. Re-read current operations/archives/owners/credentials,
directory, unit invocations and consumer bindings before any change; reconcile unfinished work.

The **already authorized and installed** OWNER window ends **2026-12-05T19:00:00Z /20:00 Brussels**.
Dispatch stops18:59:30UTC, forwarding18:59:59UTC; grants/cleanup and load CPU10%→5% restoration
remain19:00UTC. Do not request this same window again or extend it. Use the exact stable sockets,
four consumer bindings and operation-owned cleanup in the
[installed continuity receipt](../releases/2026-12-04-mesh-day-continuity-readback.json).
Reconnect is transport-only; it cannot replay application publication/issuance/renewal or reset
an absolute expiry. A later window requires a separate OWNER decision. The04:30/08:30 material
below is explicitly historical, not a currently executable plan.

`scripts/mesh_static_close.py` v3 has a closed **15-path** RU allowlist (six canonical plus nine
observed alternates), not a general host fencer. Use the v3 before/after contract: the two legacy
1000:1000/0664 archives and root-owned0664 alternate transition to protected dispatchers inside
the operation, with original bytes/metadata/intent retained. The app parent1000:1000/0775 moves
to0:1000/0755 inside that same operation. No preliminary chown/chmod, recursive normalization
or weakening of generic read/post-CLOSE guards is permitted.
Its plan binds exact installed hashes, ownership/modes, operation/manifest, one absolute deadline
and the local HTTP retirement root/plan/source. `prepare --root "$STATIC" --plan "$PLAN"
--plan-sha256 "$SHA"` saves private originals without closing dispatch. `close` with that root/hash
requires an already accepted local HTTP retirement; it never stops HTTP itself. It atomically closes
the canonical sources/archives and preserves durable intent across controller loss. `observe` and
completed `close` reread the fences and HTTP retirement without sending stop, SSH or business RPC.
Sender `prepare`/`fence` precedes replacement while original bytes are still required. Its terminal
reads and saves must finish within the original budget; a terminal saved before a late return stays
durable. A timeout does not authorize another stop/publication or a longer deadline.
It returns STATIC_ADMISSION_CLOSED, **not** whole-cohort CLOSED. Loaded senders, alternate dispatches,
remote receiver lifetimes and downstream effects remain separate mandatory evidence.

After static CLOSE, ordinary HTTP proof intentionally rejects the changed archive path. The exact
composed invocation adds `--static-root "$STATIC" --static-plan-sha256 "$SHA"` to
`python -m scripts.mesh_http_proof ...`: it checks the saved original archive and exact generated
closed canonical bytes, operation/manifest/deadline, original unit/fence/workload/history readback.
This does not allow arbitrary replacement archives or relax HTTP stop/marker guards. Stage every
dependency before a real window; the new static close executor is not permission to stop writers now.

The mailbox installer is `python -m scripts.mesh_mailbox_entrypoint --plan "$PLAN"
--plan-sha256 "$SHA"`. Its launcher is produced by `scripts/package_mesh_mailbox.py`; admission
policy is mandatory, including direct launcher use. Exact sealed native/messenger modules execute
only inside admitted one-shot lifetime. The separate `fc-mesh-mailbox-ssh-retirement-plan-v1` profile
accepts only NL1's explicit Python/-B/mailbox shape. It preserves the register profile and waits only;
no signals, sshd stop or scope reassignment. Result is local SESSIONS_QUIESCENT, not chat CLOSED.

`python -m scripts.mesh_whole_state reconcile --plan "$PLAN" --plan-sha256 "$SHA"
--output "$CAPTURE"` is read-only. `continue` creates a capture only when not started; an already
completed response loss is independently verified without copying again. Partial/unbound directories
remain retained and refuse automatic continuation. None of these commands admits or starts NL1.
Fresh live full fences and single-writer activation remain a separate mandatory gate. No production
cutover window is ready while full installed-generation closure, admission and normal API dependencies
are missing. Phone absence blocks physical client upgrade, not backend preparation/rehearsal.

## Historical 4 December continuity proposal — superseded, never execute now

4December02:08 update:2232's SSH process failed at01:21:51, exit255/server-alive timeout. The channel
is currently supplied by `fc-mesh-owner-control-reconnect-20261204-0145.service`, invocation
`d1ddc194056b4d65af6ecb0470f7559b`, with the **same2232 grants/routes and04:30 expiry**. Reconnection
recomputed only the remaining RuntimeMax to the original04:29:59 target, not a fresh six-hour lease.
The old failed invocation and both FAIL_CLOSED polls remain preserved. One load restart remounted
new socket inodes; no gateway restart was used as a probe. Renewal's own normal stop/start effects
belong to scheduled1796349172, independently CLEANED all three at floor27504/expiry05:53:33.
The next due opens04:23:33 and the unchanged poll is expected around04:37:52: current permission
will end first. A working laptop, fresh leaf or this reconnect does not authorize an extension.

The authorization at that historical checkpoint ended4December04:30UTC/05:30Brussels; the forwarding unit stopped one second
earlier and has Restart=no. The migration is not ready to replace it. A concrete fallback for a
**separate owner decision** is one new continuation ending4December08:30UTC/09:30Brussels.
This proposal creates no key, grant, route, unit, timer hold or background renewal process.
It is not approval to extend the current unit or restart it with a fresh relative RuntimeMax.

If explicitly selected, begin between operations at04:00UTC, not at expiry: retain current
coordinator operation/three archives/owners and all timer/unit/key/route prestate. Reconcile any
unfinished operation first. Use the same qualified OWNER→RU reverse Unix-socket control topology
and exact final NL host/forced-command/source pins, but new operation-owned socket/package/key
bindings, never a replay of2232. Candidate socket suffix is `continuity-20261204-0400`; candidate
user-unit is `fc-mesh-owner-control-continuity-20261204-0400.service`. All new grants and route
configs must contain the same absolute08:30UTC expiry. Compute its one-shot RuntimeMax from
the absolute08:29:59 stop at actual launch; keep Restart=no. Reconnection cannot extend permission.

Qualify renewal and directory RPC under their actual sandboxes plus load UID994/GID982, CPU5%,
96MiB and6s, then switch only between completed oneshots with no ownership. Independently verify
bytes, mount bindings and loaded units, restore exact original timer policies, observe directory
and several fresh load cycles. Only then stop the actual current reconnect forwarding unit after
verifying its invocation and remove the exact retained2232 grant lines;
preserve unrelated original keys and all operation records. Before04:30, a failed transition may
return to the still-valid2232 route after readback; it must never replay an uncertain renewal.
No fallback using an expired route is allowed. Aim to finish these checks by04:15UTC.

If no additional decision is made, **04:30UTC remains the hard boundary**: management RPC/directory
refresh/load will lose this path even if the laptop remains on and MESH leaf certificates are still
valid. Fresh renewal does not extend transport permission. This option remains temporary OWNER
dependence, not NL1 autonomy, client rollout or production cutover.

## SSH/PAM retirement profile — bounded local evidence only

Runtimef47b61a8 now has successful phase0/Linux/wire gates and independent delivered-byte checks;
see [final CI receipt](../releases/2026-12-04-mesh-pam-ci-final.receipt.json). This does not authorize
installing a partial CLOSED proof. Production dispatch and authoritative state remain on RU.

Completed repeat must finish its receipt read within the original deadline and match its retained
plan/source/result fields to a fresh observation. It preserves the original receipt timestamp and
never substitutes a newly generated success for the old evidence. Sourcecf809d74 corrects a reproduced
late-read acceptance; the earlier qualification receipt remains immutable. No completed repeat admits NL1.

`python -m scripts.mesh_ssh_retirement prepare --root "$RETIREMENT" --plan "$PLAN"
--plan-sha256 "$PLAN_SHA"`, followed by `retire` or read-only `observe` with the same root/hash,
handles an explicit nonempty root register PAM session. Canonical JSON plan keys are validated by
`load_plan`; its maximum window is600s and the deadline never moves on repeat. Bind the actual
entrypoint plan/native/archive/interpreter, authorized-key bytes/line/fingerprint, journal file,
sshd or sshd-session executable, manifest, session ID and exact live receiver lifetime. The profile
does not discover arbitrary sessions and trust them automatically. It refuses own/shared/unattributed
work and has **no termination mode**: unknown or hung work times out with CLOSED preserved.

The canonical CLOSED dispatch is persistent; no transient PAM scope drop-in substitutes for it.
No shared sshd/administrative session/OWNER route is stopped. An authenticated master whose future
command is not proved canonical remains a separate unresolved launch path. Accepted-publickey logs
do not attest loaded command options; an INFO-level historical session cannot gain that proof from
today's authorized_keys. Whole-scope quiescence is still useful bounded local evidence, not a permit
to activate NL1. Full closure must also bind static/manual/boot paths, all other masters/receivers,
ready-before-work PID1 witnesses and independent engine readbacks. Seal witnesses only after their
covered producers stop. Do not present synthetic engine fixture receipts as actual AWG/Xray outcomes.

## Historical 3 December finite operational boundary — superseded

Readback3December23:01UTC: production writer/signer is still RU. Natural renewal
`scheduled-1796338366-124eb0a8963837fd` is COMMITTED/CLEANED/unowned all participants,
floor27503, leaf/CRL through4December02:53:17UTC. Both fresh native traffic tests pass,
but historical EOF/load failures are not explained. The2232 OWNER unit alone provides temporary
management: stop04:29:59UTC, route/grants04:30UTC/05:30Brussels, Restart=no. Old1855 unit/grants
are retired; original consumer policies restored. OWNER uptime does not guarantee forwarding.
The one authorized continuation is consumed; do not extend it silently or restart a relative-runtime
unit as an indefinite lease. Next due opens01:23:17UTC, estimated timer poll01:37:46, still PENDING.
Use the [continuity receipt](../releases/2026-12-03-mesh-owner-continuity-2232.receipt.json) for exact
bindings/readbacks. Do not replay the completed operation, reopen old receivers or infer NL autonomy.

## Bounded legacy-local retirement candidate

Runtime17585011 is CI-qualified and has real native-engine dedicated-domain fixtures for NL1/NL2
and the distinct RU source/archive on isolated NL1. See the
[qualification receipt](../releases/2026-12-03-mesh-native-retirement.receipt.json).
These fixtures prove local/domain and specific downstream job behavior, not origin/closure of
production SSH sessions. Production PAM scopes and preauthentication in shared ssh.service require
their own exact-principal coverage; never stop shared ssh.service or move a process and infer that
all prior work moved with it. Full receiver/cohort producers remain required before capture/admission.

`python -m scripts.mesh_receiver_retirement prepare --root "$RETIREMENT" --plan "$PLAN"
--plan-sha256 "$PLAN_SHA"`, then `retire` or read-only `observe` with the same root/hash, handles
only an already dedicated `fc-mesh-legacy-*.service` whose main process is the exact pinned legacy
register. The plan binds the nonempty process cohort and the installed entrypoint/admission policy.
It does not retroactively classify a shared production sshd/session cgroup, migrate a process or
admit arbitrary unit names. `wait-only` allows completion; `qualified-stdin-sigterm` is qualified
only for the exact isolated legacy stdin binding. Do not deploy this termination mode against a
different workload on the strength of its name. Timeout/unknown signal delivery preserves CLOSED
and the original receipts; never delete intent and resend. No application.lock migration fence.

The independent finite `mesh_receiver_jobs` observer must be ready before the work whose job lifetime
is to be covered. It records only the two explicit AWG/TCP or isolated fixture units. It observes
real job IDs and outcomes, not current active state; it cannot attest engine projection or effects
accepted before its observation window. Its completion and local quiescence are NOT whole-state
closure proofs. The current candidate deliberately remains RETIRING until those missing scopes
are proven. Existing `mesh_whole_state.proofs_read` refuses these partial schemas. Production
admission still requires the complete actual RU/NL/chat/cohort proof set and continuous old fences.

## Mandatory receiver entrypoint candidate (not a retirement permit)

The successor launcher also waits for adopted native descendants with Linux subreaper semantics.
This closes early settlement for workloads admitted by that launcher, not retroactive ownership of
legacy Python/SSH or asynchronous server effects. A whole-state closure must still prove those
separate lifetimes. Root qualification v7 uses a checked SSH master with fallback forbidden; v3's
earlier preauthenticated-session classification is withdrawn because its ControlPath collided with
a directory. Persistent CLOSE survives a service invocation replacement; no host reboot was tested.

`scripts/mesh_receiver_entrypoint.py` installs a pinned register-only dispatcher at the exact
canonical path. Keep a separate immutable native source copy and the participant-specific paid
archive, packaged capture launcher, binding, interpreter and admission policy. The installation plan
binds all their paths/hashes and the original source; an already different canonical entrypoint refuses.
Run only against an isolated/prepared target until initial legacy retirement is proven:

```sh
python3 -m scripts.mesh_receiver_entrypoint --plan "$PLAN" --plan-sha256 "$PLAN_SHA256"
python3 "$LAUNCHER" --binding "$BINDING" --binding-sha256 "$BINDING_SHA256" \
  --admission-policy "$POLICY" --admission-policy-sha256 "$POLICY_SHA256" \
  --close-operation "$OPERATION" --manifest-sha256 "$MANIFEST_SHA256"
```

Policy schema1 contains `generation` and `capture_gate`; policy/binding files are owner-only0600.
CLOSE is durable and repeat-bound to the same operation/manifest/policy. It is not a request to stop
already admitted work. The canonical wrapper preserves run/paid-watch/paid-preflight dispatch and
never holds application.lock as a migration fence. Standard local invocation has no inherited SSH
forced-command environment; genuine SSH uses the exact existing restricted command contract.
`ENTRYPOINT_INSTALLED` and `ADMISSION_CLOSED` both have activation=false and NOT_ATTESTED legacy/
descendant scope. **Neither may replace a `mesh_whole_state.proofs_read` closure proof.**
The actual isolated SSH qualification demonstrates why: a Python process loaded before installation,
waiting on stdin, can still mutate after CLOSE. Previously authenticated sessions whose exec starts
after installation do refuse. Initial transition still needs actual legacy process/descendant and
downstream-effect retirement, plus complete manual/boot/SSH binding checks. Do not copy fixture
receipts into a production transfer plan or reset retained Gate pending markers.

Status: **PREPARATION / NOT CUT OVER**. Owner decision3December supersedes the earlier requirement
that the physical RU remain coordinator. No new CA, device identity, gateway identity or offline-root
operation is needed. Support75, full HA/application qualification, console/fleet/custody and onboarding
are outside this task. The [operational report](../releases/2026-12-03-mesh-nl-control-migration.md)
records actual effects; this manifest is not permission to skip its remaining acceptance gates.

The HTTP proof is now executable, not an operator-authored LOCAL_RETIRED assertion:
`python -m scripts.mesh_http_proof --root /PRIVATE/COMPLETED_RETIREMENT
--retirement-plan-sha256 RETIREMENT_PLAN_SHA --retirement-sha256 RETIREMENT_SOURCE_SHA
--operation RELOCATION_ID --manifest-sha256 MANIFEST_SHA --expires-at ABSOLUTE_UNIX_DEADLINE`.
Capture stdout as a new private0600 receipt; preserve any failed attempt instead of overwriting it.
This command requires an existing terminal retirement and revalidates loaded/disk unit bindings,
archive, persistent fence, stopped local workload and exact pending inventory. It neither sends stop
nor recreates missing fences. It explicitly does NOT attest manual writers or remote effects.
Bind its exact output/hash/source plus retirement plan/unit in `proofs.http`. Set
`http_pending_relative` to the journals-relative pending directory. Its resolved source must match
the retired gate, and every marker hash/count must match the accepted retirement inventory before
capture and independent delivery acceptance. All components use the same relocation expiry.
The final delivered runtime also includes the pinned `scripts/mesh_http_proof.py` dependency.

19:31 executable component: `python -m scripts.mesh_whole_state capture --plan /PRIVATE/plan.json
--plan-sha256 PLAN_SHA --output /PRIVATE/NEW_CAPTURE`, then independently on the inactive target
`python -m scripts.mesh_whole_state verify --plan /PRIVATE/plan.json --plan-sha256 PLAN_SHA
--output /PRIVATE/DELIVERED_CAPTURE --capture-sha256 CAPTURE_SHA`. These are command templates,
not a supplied/accepted production plan. Both require root and the exact source/retirement-dependency/
contract pins. The delivered payload and proof sets must contain exactly the bound roots and roles;
unbound extra entries refuse independent verification.
The operator manifest must bind the full nonoverlapping access/restricted/journals/exports roots,
all SQLite schemas, and six exact operation/source/schema-bound proofs: HTTP, whole cohort,
RU/NL1/NL2 register/prepare/reconcile receivers, and chat lease publisher. Each actual receiver
retains its own baseline/paid-archive pin. Local HTTP retirement alone is insufficient.
No producer for the full production closure proof is accepted yet: **do not synthesize CLOSED
receipts or treat this component as successor admission**. Its result is always inactive, with a
separate live old-owner-fence/admission gate required. It does not relax ordinary Gate.drain.
Partial capture retains its intent/files and cannot be overwritten by repeat. Inspect that operation;
do not replay opaque effects. A committed capture can be verified read-only by its exact hash.
Expired attempts refuse instead of extending their deadline. Delivery must preserve all file AND
directory modes/owners; default safe tar extraction can change directory modes and correctly refuses.
The qualified fixture contains synthetic closure receipts; it proves copying/verification, not legacy
receiver retirement, production activation or a general HA capture. Real scopes remain unclosed.

17:57 correction: the local retirement candidate f350a870 also reconciles controller death between
`pending-inventory.json` and `local-retired.json`. It compares the complete saved inventory with the
current immutable history before emitting a terminal record; mismatch refuses, never overwrites.
Its terminal record still denies activation and does not attest the whole writer cohort/remote effects.
The exact a56e7929 native CI is now accepted; release Android and phase0 checks are separate pending
gates. Signing requires the operator-selected existing vault path/entry and local unlock; no credentials
are guessed or requested in chat. Published126 and desktop clients retain their original rollout state.

17:43 refinement: all delivered fc-mesh readiness/normal/protected-chat/DIRECT paths now share the
build-bound NL1 origin. Candidate51f2dddc has an independent complete native closure and actual-package
acceptance, not a rewritten106 reference.0a52 Android CI is SUCCESS only for its own earlier inputs;
the new native change needs successor CI/signature. Public126 and desktop versions are unchanged.
Before a user-visible outage, finish signed compatible deliveries and agree their installation order;
there is no verified RU frontend backend path. Current ADB list is empty; device upgrade cannot be claimed.

Fresh remote receiver inventory17:29 confirms both NL forced registration commands execute
`/usr/bin/python3 /opt/apps/family_connect/friends-awg/awg-gateway.py register` with source69f32dbf
and paid archivef7571bd4. RU local registration source9023d2c3/archive125c796a differs. Current process
samples contain paid-watch/AWG run, not register; **this is not a durable retirement proof**. An accepted
SSH command can still start later. Bind those receivers/source generations and settle/fence admitted
work before full-state capture. Preserve paid-watch and RU-local deny enforcement; do not stop them
merely because their command names share the gateway path. No receiver grants or code changed here.

16:46 refinement: `scripts/mesh_http_retirement.py` is an executable **local-unit-only** component,
not the relocation controller. It binds the installed58c5 archive, exact disk/loaded unit, process and
invocation; records a persistent unit-start fence before one stop intent; bounds observation and keeps
separate refusals. Completed repeat rechecks fence/source/full local workload and the pending inventory.
Its terminal record always says `activation_permitted=false`, `downstream_effects=NOT_ATTESTED` and
`whole_writer_cohort=NOT_ATTESTED`. Do not use it to bypass the missing manual-entrypoint or remote
receiver fences. Ordinary `Gate.drain` is unchanged. Current source candidate HTTP51f88ecf must run
with `--local-gateway 185.10.158.212` on NL1: local register is selected by physical placement, not
`country=='ru'`. RU legacy registration is a separately pinned remote effect, not a local NL operation.

15:27 placement refinement: `/opt/apps/family_connect/mesh-control` already contains the preserved
historical `server-control-552fbdfeb5ef` reverse-candidate files. The initial create-only staging guard
refused before writing anything. Use the distinct root
`/opt/apps/family_connect/mesh-control/nl-owner-20261203` for this new owner. Its18-file source-only
`runtime/e9fd31754bdf-inactive` is independently verified; node/controller drafts point at that root's
future `restricted`, `access` and `keys`, which **do not yet exist**. `approved_leaf_crl_schedule=false`,
no units installed. The drafts are not the complete writer-cohort activation manifest.
Public-TLS synthetic issuance qualification uses a separate root-private `/var/lib` fixture/runtime,
not a production registry replica. Its transient TLS test wrapper is not a permanent public ingress.

## Host-local domain closure observations — source qualification only

Use a pinned `fc-mesh-domain-closure-observation-v1` handler configuration containing `role`,
the common finite operation `plan`, a host-local `producer` root/plan pin and the exact local
`proof` binding. The handler accepts only a null payload through an explicitly allowlisted
non-mutating host-RPC observation. Local producer validators must attest real HTTP retirement
or the complete native/legacy closure; a gate-only observation is insufficient.

On the controller, each remote proof binding retains its ordinary proof predicates and a
local delivered destination `path`, plus `rpc={peer:{path,sha256},observation}`. The peer file
contains the existing strict SSH/identity/generation contract. Never include a remote PID,
namespace or shared producer path. Preserve exact sealed bytes and compare a fresh signed
observation with them. `finalize` may deliver absent proofs once; live readback may not create
them. Partial/conflicting files remain evidence and refuse continuation.

All six role proofs, existing expiry/source/effect predicates and five-second live freshness
still apply. No old boot is accepted as current. This adapter does not authorize CLOSE or
replace physical receiver/admission/reboot qualification. Its unit fixtures are not a full
distributed acceptance; mutating successor integration and real separate-kernel composition
remain required before any production change.

## Host-local distributed closure execution — source-qualified

Configure `mesh_closure_host.py` separately on each physical host with its local finite
finalizer context, source/interpreter/dependency pins, controller identity and generation.
Its local sequence contains only local roots/plans; no `namespace` or `rpc` child is allowed.
Use the generated pinned `closure-step-check` observation and `closure-step` action profiles.
The immutable step digest selects an existing local action, never an incoming path or argv.

In the normal finalizer, a remote sequence item is exactly
`{kind,action,role,step_sha256,rpc:{peer:{path,sha256},preflight,execute}}`, with fixed action
names `closure-step-check` and `closure-step`. Source-graph preflight, five witness roles,
per-host step order, all six final proof validators and finite deadlines remain mandatory.
The controller retains original signed requests beside step intents. Recovery uses signed
result readback only: a missing/UNKNOWN request is not resent, even when it may never have
reached the participant. A local intent without a result requires independent domain recovery;
this closure adapter does not provide generic reconciliation or erase uncertain effects.

RU's downstream proof observations may use separate observation-only RPC configurations
(`actions={}` with nonempty pinned observations), dedicated controller/receipt identities and
strict SSH pins. Such a peer must have no business capability. Do not copy NL1's controller
or MESH issuer key to make cross-role reads work. The original host identity, boot and
generation requirements apply equally to these readers. Endpoint installation and full
canonical execution on independent kernels remain gates; unit PASS is not production CLOSE.

For host closure adapters, declare `proof_observers` in the immutable local configuration
before any effect: keys are inventoried participant machine IDs, values are nonempty unique
lists of locally bound proof roles. The main controller must not appear in this mapping.
Generate a separate endpoint with `bindings(..., observer=machine_id)` and its own pinned
controller public key, journal and strict forced SSH key. This endpoint exposes only those
proof observations, never a business action or closure-step preflight. It retains the original
host plan/configuration binding; do not change the main controller or rebind old effect receipts.
Independent RU-key reads of RU/NL1/NL2/chat are physically qualified by424f07d4ff8dfb46,
without sharing NL1's controller key. Full canonical cohort/capture/admission remains a gate.

## Distributed RPC history — source-qualified, not production admission

Physical closure proof delivery/finalization and admission fence reads use a bounded
three-host batch, serial per physical host. Local namespace-dependent checks finish before
RPC workers start. This is latency reduction, not a freshness waiver: every proof and clock
check remains required and one refusal aborts acceptance. Cutover must retain headroom for
actual paid leases; if unchanged enforcement expires a lease during closure, preserve the
refusal/UNKNOWN and use a separately qualified recovery path. Never extend the old lease,
disable paid-watch, or reinterpret a changed engine readback as an unchanged fence.

The outbound controller archives only exact signed completed request/response pairs. Active
completed exchanges roll over at32 (batches16); partial/UNKNOWN exchanges remain live, with
new work refused at256 unresolved records. Never remove these records to clear the limit.
Retain the history database, archives, durable sequence and replay tombstones together.
Crash recovery finishes only already-committed cleanup after verifying the original files;
corruption or insufficient space refuses dispatch, not evidence retention. The indexed pending
cleanup query and incremental integrity scrub must remain enabled.

The100,801-exchange accelerated qualification and actual two-kernel reboot/SSH regression
are transport/history evidence only. They neither settle historical isolated1832 UNKNOWN
nor authorize production CLOSE, legacy writer retirement or a seven-day autonomy claim.
Use the dated10December release report for source hashes, test counts and evidence routing.

## Placement and indivisible state

| Logical component | Current physical owner | Intended owner/path | Constraint |
|---|---|---|---|
| Renewal role `RU`, coordinator and online issuer | RU185.251.89.19 | NL1 185.10.158.212, `/opt/apps/family_connect/mesh-control/nl-owner-20261203/restricted` | Preserve historical logical role; no network call to physical RU in renewal |
| NL1 gateway role `NL` | NL1 | Existing canonical profile/locator and unit name retained | Control role must not overwrite gateway identity/state; separately bind any `--chat-api-target` change |
| NL2 gateway role `NL`/slot `NL2` | NL2 | Existing canonical profile/locator and unit name retained | Preserve slot, gateway ID, service UID and floors; explicitly relocate API target |
| Authoritative Friends registry | RU `friends-access/access.db` | NL1 `/opt/apps/family_connect/mesh-control/nl-owner-20261203/access/access.db` | Transfer the whole consistent database, not the five-table renewal projection |
| API/readiness/activation/subscription/revoke writers | RU HTTP archive and authorized maintenance entrypoints | One NL1 writer cohort, explicit relocated root/environment | No independently writable RU database after NL1 acceptance |
| Source/runtime and operation history | RU pinned receiver/renewal packages and state | Dedicated NL1 versioned packages and control state | Preserve original transaction/terminal archives; new relocation ID, never replay a completed renewal |
| Public issuance and load | RU HTTPS8443 | NL1 HTTPS8443, valid public IP certificate | Existing trust anchors/identities retained; no redirect or expired certificate acceptance |
| RU remaining public role | RU static invitation/download/update content and RU-local VPN services | May remain RU | No hidden mandatory RU/OWNER request in NL credential lifecycle; RU-specific operations require an explicit supported route |

The installed renewal `GrantDatabase.TABLES` projection includes devices, invites, restricted_grants,
restricted_certificates and restricted_crl_sequence. The live database has **27 tables**, including
activation challenges, referrals, paid subscriptions/events, chat bindings/sequence, support IDs,
gateway assignments/selection and readiness/owner-handoff ledgers. A projection snapshot is **not** a
complete migration backup. An empty open-file scan is not evidence that short-lived/manual writers
do not exist. Current installed HTTP and legacy CLI/boot/capture entrypoints must be enumerated and
fenced together before the final SQLite snapshot; that exhaustive fencing gate remains open.

15:34 read-only inspection observes7,526 retained pending HTTP capture markers. Their constant opaque
payload carries no request/operation identity, and presence does not prove a still-running business
operation. Do not map them to renewal owners or erase them for drain PASS. The exact installed gate
source refuses drain with `UNSETTLED_OPERATION`; admission alone can still work. Current HTTP stop
timeout is infinite, KillMode=mixed, SendSIGKILL=no. A transfer contract must bind and preserve this
history and qualify actual writer retirement/forward recovery; the synthetic empty-gate test does not.
The earlier prose count28 was a counting error: both saved initial and current schemas contain the
same27 table names, not an observed dropped table. Original raw observations are unchanged.

Transfer set: whole consistent registry and its exact schema; issuer signing key plus signed primary
and secondary delegations, admission, revocations and monotonic CRL/revision/certificate counters;
gateway membership; signed catalogs/directories and publication metadata; required RPC keys/host pins;
coordinator/node histories, completed ledgers and recovery bindings. Additional writable DBs referenced
by the moved HTTP archive (notices/diagnostics/technical metadata) require consistent placement or an
explicit preserved API boundary. Do not copy a running SQLite file or silently omit WAL/SHM state.
No production authority/database copy has been activated on NL1 in the preparation checkpoint.

The machine-checked candidate [route/state contract](../../deploy/friends/restricted/nl-control-state-contract.json)
lists all27 observed table names and exactly every actual Friends POST route. It binds candidate API
bytes, not a fresh installed atomic snapshot. Final transfer must refresh the schema/state after the
whole-cohort fence; none of these tables may be replaced by the five-table renewal projection.

| Route group | Authoritative state at new owner | Additional effect / receiver |
| --- | --- | --- |
| challenge/activate/status/subscription/referral/support | Whole access.db; referral key | Proof consumption, identity, entitlement/referral/support transactions |
| restricted-readiness/challenge/ack | access.db plus existing issuer/anchor/admission/CRL/directories | Certificate/grant/floor and signed delivery; preserve all gateway identities |
| configuration and gateway-configuration | access.db, catalog, transport-enforcement, gateway-routing files | Exact selected RU/NL register receiver; peer/TCP stores are not the central registry |
| chat/challenge/register | access.db plus chat-node, keys/pins, publishers/support and sync lock | Configured mailbox chat-sync lease; sequence/support publication also writes locally |
| notices/publish/device operations | access.db and notices.sqlite | Explicit configured public event export, not an accidental old physical path |
| diagnostics and technical metadata | access.db and their separate SQLite stores | Proof consumption, retained diagnostics/metadata and retention workers |

Candidate8dc28681 adds explicit chat registry-root plumbing for both HTTP and timer, and
`--notices-export` for the HTTP constructor. Its isolated actual-package TLS/issuance/restart test passes;
this does not qualify every production remote receiver. `paid-reconcile` is a read-only central
projection with downstream enforcement effects; `paid-watch` remains local deny enforcement. Neither
may be stopped merely because its name appears in a broad writer grep.

The installed writer inventory additionally includes chat-sync and paid-reconcile timers/services,
RU-local paid-watch, and a disabled legacy restricted-sync entrypoint pointing at a retired host.
Never start that legacy entrypoint. Shared subscription/chat writers and local RU enforcement are not
equivalent: preserve enforcement, relocate authoritative changes, and bind any residual RU read path
explicitly. Current failed chat-sync/paid-reconcile states are retained, not repaired by this migration.
The actual active HTTP archive is `friends-http.pyz` SHA256
`58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627`, with `friends_http.py` entry
and a capture gate. Repository access-api.py alone does not establish its installed closure.

NL1 public IP TLS material is issued and independently verified. At16:57 the normal certificate
maintenance service/timer is installed: `family-connect-nl-control-tls.{service,timer}`, root/strict,
128MiB/32tasks/190s, writable only `/var/lib/fc-mesh-control-tls-20261203`. It uses the existing
hash-locked certbot5.4.0, due policy and shortlived profile, no force/TTL change. Twice-daily checks
have15min jitter. A dedicated exact NL1/eth0/TCP80 rule exists only while the challenge helper runs;
ExecStopPost reconciles its exact expression/ownership after interruption. Real dry-run and interrupted
cleanup PASS; independent bytes/modes/effective bindings verify. Normal valid-cert execution is NOOP.
No permanent API ingress/reload integration exists yet; do not treat this timer as issuer activation.
Inspect with `systemctl status family-connect-nl-control-tls.timer` and the private invocation result
under `/var/lib/fc-mesh-control-tls-20261203/lifecycle/`. Rollback stops/disables only this new timer,
stops its service (owned-rule cleanup), verifies the prior firewall and preserves all cert/key/evidence
files. Never disable the existing MESH renewal or gateway to roll back this TLS-only dependency.

## Compatibility prerequisite

Public Android126 hardcodes RU HTTPS8443 in FriendsAccessAndroid and ServerLoad; its public build
uses provisioningDisabled. Desktop readiness/load and the readiness relay also have RU bindings.
Changing only a timer, gateway `--chat-api-target`, a DNS record, HTTP redirect or server-side directory
cannot move those old clients. A proposed RU HTTP frontend has no qualified RU→NL server path and
must not be claimed working. Old APK126 is not silently made compatible by the candidate sources.

The new source candidate routes direct Friends API, load and readiness relay to
`https://185.10.158.212:8443`. It has **one build-bound owner**, unchanged TLS validation and request
proofs, no origin fallback/retry and no identity recreation. Android candidate is127; published signed
126/catalog9 and all current installed apps remain unchanged. Candidate127 must not be installed or
published while the NL1 TLS/API path is unavailable. Desktop sources are candidates only; immutable
published desktop releases must not be replaced under their old versions.

Before a production writer switch: qualify the NL1 TLS/public endpoint, obtain exact platform CI and
signed release packages, verify existing-identity fresh issuance in the transfer rehearsal, and arrange
the required client update without uninstall/data deletion. Android production signing uses the
existing vault workflow and existing signer pin; no signing secret goes to NL/CI. ADB was absent in
this checkpoint; no physical installation can be inferred from a compiled or signed artifact.

Current signed catalogs still name Android126, Linux0.2.11 and Windows0.2.16; source changes and CI
artifacts do not update those installations. Do not publish changed desktop bytes under those names.
The pre-cutover update packet must contain an accepted signed127 and separately versioned desktop
assets, their hashes/signing receipts, download path and preservation instructions (in-place upgrade,
no uninstall/profile deletion). These assets are not yet all prepared. If no tested RU compatibility
frontend exists, old clients lose fresh API/bootstrap after old-writer retirement until updated; disclose
that interruption and arrange the update before the actual cutover. Existing sessions are not proof
that old126 remains compatible. Production127 fresh issuance is a post-activation check, not an impossible
pre-activation prerequisite. No user interruption is being scheduled or imposed by this candidate.

## Transfer/recovery gate

1. Prepare exact runtime/config/units inactive under dedicated control paths. Keep current OWNER/RU
   service live; monitor its finite permission and the real next scheduled operation.
2. Qualify co-location, all affected writers and client path on isolated synthetic state. Test loss of
   controller/response at the actual transfer commit, repeated reconciliation and stale-writer refusal.
   Read-only SSH reconnect success alone does not satisfy this business-effect gate.
3. Between operations, reconcile any real owner, retain timer prestate, drain writers, and establish a
   persistent old-writer prohibition across timer/service/manual/boot paths. Stopping one timer or
   chmod on a root-writable database is insufficient. Verify final full-state digest/floors and transfer.
4. Activate only the new writer after independent old-fence and installed-state checks. Once NL1
   accepts a write, recovery is forward from that state; do not restart RU against its old database.
5. Restore original maintenance cadence, retire only this operation's temporary artifacts, then test
   OWNER-off directory/load, real scheduled COMMITTED/CLEANED renewal, no owners, fresh client
   bootstrap/readiness and full4HTTPS/3DNS/egress for both NL. Preserve historical traffic refusals.

This document does not supply an executable production cutover command before the fencing/client
gates exist. The accepted renewal controller keeps its source, role, operation and state guards.
## Physical receiver boundary qualification — 10December19:30UTC

The bounded `scripts/test_mesh_successor_kernel.py` runner requires KVM and LinuxData,
the existing private kernel/runner images, and exact-pinned RU/NL native source archives.
The three one-vCPU guests have a3CPU aggregate limit,2400MiB memory and160PIDs. Refuse
creation unless the owner host exposes at least6affinity CPUs, <=50% load and6GiB available
memory, in addition to the12GiB storage reserve. Retain cgroup CPU accounting; capacity is
not a reason to extend grant/lease validity or skip any admission/readback gate.
Use a fresh private evidence directory and `--nl-archive` / `--ru-archive`; no production
address, profile, grant or user database is an input. It creates three separate-kernel guests
with private point-to-point links and stops them at the end. Failed directories are retained.
The accepted kernel-k receipt and driver hashes are under private
`physical-successor-20261210`; do not rerun it without changed inputs/regression need.

This boundary proves native receiver business registration/paid enforcement/revocation,
per-host boot qualification and old native refusal. It uses a bounded fixture admission
issuer and cannot authorize production CLOSE. Canonical full-state capture/permit,
automatic scheduler reboot, controller/response loss, normal API, mailbox and real
OWNER-independent scheduled renewal remain mandatory. Never promote its receipt to a
synthetic canonical CLOSED/admission proof. See the19:30 dated migration report for scope.

The19:45 kernel-l successor evidence additionally qualifies automatic local RPC recovery
after a clean journal reboot. Generate `rpc-boot-unit` with an immutable `--boot-binding`
and its SHA256: it binds the RPC configuration and exact local qualification unit fragment.
Install the local qualifier first; the RPC unit requires its successful current PID1 state.
Pending effects, changed sources/configuration, missing fences or a failed predecessor cause
refusal, never automatic activation, replay or journal reset. Keep such failures for explicit
proof-based recovery. This is not yet a production scheduler startup contract.

The19:58 contract adds explicit signed `reconcile` for an exact pending request ID. Its
locally pinned domain handler may only prove the already durable immutable activation;
it must not execute it. Fresh controller/boot/environment checks and original admission
time/certificate/fences are mandatory. Settlement keeps the original request and a separate
signed reconciliation proof in the durable journal and archives. `recover` independently
observes matching ACTIVE state before requesting settlement. Unproved/partial activation
still blocks recovery; do not reset its journal, extend its grant or open the old writer.
The kernel-n evidence includes actual SIGKILL/reboot/reconciliation SSH and history rollover,
not a canonical full-state transfer or permission to operate production.
