# NL1/NL2 repeat expiry outage — 3 December 2026

## User result and scope

At06:53UTC, both NL pass verified directory HTTP200/native import, Family authentication,
four HTTPS requests, three DNS requests and their expected public NL egress. NL1 passes again
with the unchanged accepted CLI. Three later public load samples are fresh and advance on both
nodes; final sample18.5% NL1 /9.7% NL2. There is no SSH carrier for user traffic.

**OWNER is still required for maintenance.** This is bounded manual restoration, not permanent
autonomous recovery. The replacement control lease ends **12:00UTC /13:00Europe/Brussels today**;
its forwarding unit stops11:59:59UTC and has Restart=no. Loss of the laptop or forwarding connection
can therefore remove maintenance earlier. No hidden reconnect or indefinite extension is installed.

[Immutable sanitized receipt](2026-12-03-mesh-expired-owner-recovery.receipt.json) binds installed
files, operation, independent archives, native tests and private evidence hashes. Work starts at
feature03a09ebddfb09f6fd9df2bd3bf3b530a44987ab0; main remainsda94566acb770dc758a1e057f02bfef784585a75.

## Established failure chain

- Previous forward `fc-mesh-owner-control-continuity-20261202.service`, invocation
  `fd388a65264046428538246d999288f0`, stops03:59:59UTC with Result=timeout at its finite limit.
  Its grants and adapter lease expire04:00UTC; keeping the laptop on does not renew them.
- The overnight scheduled operation `scheduled-1796260598-9f90a96a789d2941` is independently
  COMMITTED/CLEANED on all3. Its floor27496 material expires05:17:18UTC. Its systemd invocation
  has not been recovered: **UNKNOWN**, not the earlier45d9 invocation or an old manual ID.
- Fresh06:24 preflight finds expired profiles/CRL/directories, both NL gateways failed/PID0,
  no current ownership and only completed coordinator/node records. Authority remains valid.
- This is an operational outage, not a planned HA stop. The original network interruption's
  responsible actor remains UNKNOWN. No subsequent PASS retroactively attributes it to expiry.

## Bounded changes and independent readback

Only the renewal/directory maintenance timers are temporarily held after current oneshots finish
and terminal ownership is checked. Existing policy and all relevant bytes are preserved privately.

New immutable packages use unchanged accepted root8258/low-overhead-load8578 adapter code:

- `/var/lib/fc-profile-control/owner-control-e68f85796712-recovery-20261203`
- `/var/lib/fc-profile-control/owner-control-a19aca2a8438-recovery-20261203`

They contain a new explicit issuance/12:00UTC expiry, source/interpreter/SSH/host/key/output bindings
and per-node sockets. Root coordinator, authority, locks, identities, floors and signing keys stay
on RU. Exact expired OWNER grant lines are retained; separately bounded copies retain their source,
restricted forced command and key. Original unrelated authorized-key lines are unchanged.

`fc-mesh-owner-control-recovery-20261203.service`, invocation
`4e6d514621484680b39584a4f35cfb59`, supplies new UDS endpoints from OWNER. All3 RU consumers replace
only their own `99-owner-continuity-20261202.conf` with `99-owner-recovery-20261203.conf`, with the
old files preserved in audit custody. There is no firewall, general Docker or resource-limit change.

Before switching, real renewal-sandbox authenticated public-authority/gateway/inspect/reconciliation
passes. Six load calls pass in3.80–5.00seconds under **UID994/GID982, CPU5%, MemoryMax96MiB,6s deadline**.
The installed lightweight load service is restarted once for its new mount namespace. Independent
post-delivery hashes/modes, NeedDaemonReload=no, effective mappings and actual process-mounted
launcher are verified. No root-outside-unit result substitutes for these checks.

## New manual operation and forward completion

The accepted bounded publisher first stages/promotes new signed directories on each NL using the
real family-restricted UID/GID and `provider.env`, while expired readers remain stopped. Temporary
publisher configuration is retired only after checked successful completion; original history stays.

Operation **`owner-mesh-20261203-expired-owner-channel-recovery`** runs in ordinary operator mode
with maintenance authorization, not force, old-operation replay or expired-authority recovery.
Transient unit `fc-mesh-owner-operator-20261203.service`, invocation
`e35b5cb4eea04da192cd7ce713280513`, runs06:30:38–06:35:10UTC. Its first result is retained:
runtime exit75, wrapper exit1, commit_decided=true, `NEW_DIRECTORY_NOT_READY` /RECOVERY_REQUIRED.

The predecessor readers were stopped at entry, so the existing resume contract does not auto-start
them. Current-commit forward completion checks controller/node reconciliation equality, valid current
successor material, exact stopped/service-before/start-intent predicates and binary pins, then starts
the committed NL readers once. Fresh signed directories appear; the same operation completes forward.
No second certificate generation or replay of uncertain effects occurs. Protected product tables
remain unchanged. All3 independent archives validate CLEANED; current owners are absent.

Current material:

- shared CRL/floor **27497**, minimum revision1;
- leaf/CRL expiry **2026-12-03 10:31:15UTC /11:31:15Brussels**;
- CRL SHA256 `5bee8a9cc4ead45523aca1897af496ddbcb99a8699ff5dffae18e2b627414773`;
- authority remains valid through **2027-01-16 22:36:48UTC**;
- RU/NL directory hashes match; current cryptographic/profile/directory validations pass;
- both gateways and RU HTTP distribution run without new automatic restarts.

## User traffic, refusals and maintenance

The first simultaneous node probes authenticate and verify destination TLS, but NL1 completes only
2/4 HTTPS and NL2 0/4. DNS/egress are not reached, not proven DNS failures. Client observations show
retransmissions/window stalls; their cause remains UNKNOWN. Direct same-UID gateway-namespace HTTPS
controls reach example.com and the expected Cloudflare egress. These controls do not replace MESH.

A CLI-only error observation overlay passes targeted Go tests, without changing deadlines, transport
or acceptance. Sequential native tests pass both complete paths; NL1's subsequent unchanged-CLI
repeat also passes. No gateway restart or production source change is made to obtain PASS.
This does not prove that concurrency caused the earlier failures or guarantee sustained availability.
NL2's optional diagnostic build passes tests but cannot copy its binary due to local ENOSPC; it is
not executed or installed. Further small private evidence goes to a separate existing filesystem;
no old artifacts/evidence, VM backing or reservations are deleted.

Original timers are enabled/active again: renewal OnBootSec120/OnUnitActiveSec900/AccuracySec10,
directory OnBootSec30/OnUnitInactiveSec30/AccuracySec1. Own holds are removed. Subsequent scheduled
renewal services exit0 without a new transaction; bounded RU journal reads time out, so an exact
stdout/NOOP identity is not invented. This is **not due-renewal acceptance**. The new material becomes
due09:01:15UTC, with the current cadence's first later poll about09:06:53UTC. That result is PENDING;
no clock, TTL, renewal threshold or cadence is changed to manufacture an automatic PASS.

A bounded direct-path read under the real renewal UID/hardening still refuses all4 public-gateway /
inspect RPCs. The diagnostic's first local import error is separately retained and corrected before
RPC in its second version. No production consumer switches to this refused direct path; the retired
reverse candidate is not restarted. No provider message or unprovided server is used.

## Failure handling, next gate and checks

Do not roll back to the expired04:00 route/grants or pre-recovery profiles. On lost mutation response,
inspect this operation's current coordinator, all3 owners/readbacks and terminal archives before any
effect; reconcile this actual operation, not a historical manual ID. On transport loss, preserve valid
profiles, establish a still-authorized pinned channel and check actual state before resuming. Never
replay the now-COMMITTED manual operation as a health check. Retire only exact owned grants/drop-ins
after a replacement has passed, retaining original lines and audit records.

**One NEXT:** obtain the explicit authorized always-on server address, existing access and trusted
host pin, then qualify the [service-relay contract](../operators/mesh-service-relay-contract.md) before
this finite lease ends. All3 consumers, loss/reconnect/lost-response handling, OWNER-off directory /
load/native traffic and natural due renewal are mandatory before autonomy acceptance. No suitable
server has been supplied; no arbitrary/retired VPS is inferred. Until then OWNER dependency remains
visible, finite and operationally blocking; another outage remains possible at its expiry or loss.

Phase0 run46993291358 at03a09ebd completes SUCCESS. Runtime/test source remains unchanged; accepted
focused adapter/renewal tests retain their scope, with new real-sandbox configuration qualification.
Documentation/receipt checks cover this checkpoint; a source push does not claim another deployment.
Main, cf9/27fa/arming, historical UNKNOWN/failures and support75 READY/not-delivered stay intact.
Full installed application, boot/HA-02 and support75 delivery remain deferred.
