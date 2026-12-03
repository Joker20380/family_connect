# Morning due renewal and bounded OWNER continuity — 3 December 2026

## Current user result

Latest unchanged native probes pass the complete sequence: directory HTTP200/verified import,
Family authentication, HTTPS4/4, DNS3/3 and expected public egress. NL1 passes at **11:05:01UTC**;
NL2 at **11:10:16UTC**. Public load at11:12:38UTC is fresh on both: NL1 18.6%, NL2 10.8%, with
observation ages31.5/26.5seconds. User traffic remains native MESH, never the SSH control carrier.

**This is not a claim of sustained NL2 stability.** Its earlier unchanged probes fail HTTPS3/4 then0/4;
a source-bound observation-only CLI records HTTPS3/4 and `unexpected EOF` while reading the first
example.com HTTP response after verified destination TLS, with a remote-half-closed stream.
Those failed runs never reach DNS/egress; they do not prove a DNS failure. The later unchanged CLI
passes without gateway restart, altered timeout, relaxed acceptance or production source change.
Original failures remain. Their cause, and the historical network actor, are **UNKNOWN**.

**OWNER is still required.** The checked replacement lease/grants expire **16:45UTC /17:45Brussels**;
the forwarding unit stops16:44:59UTC. Restart=no, no automatic reconnect or lease extension.
Do not treat a powered-on laptop as proof that forwarding remains alive.

[Immutable sanitized receipt](2026-12-03-mesh-morning-renewal-continuity.receipt.json) binds all
readbacks, packages, effects, tests and private evidence hashes. Start checkpoint is
13dbe8e334032de6d58f02a31f0a2a174374f2a3; main remainsda94566acb770dc758a1e057f02bfef784585a75.

## Actual morning due result

The current RU journal file independently links:

- Start09:07:00.850966UTC, invocation **`8cf2f27219cc417a87c74df5b2fbdc49`**.
- Actual operation **`scheduled-1796288826-cd0437383d77c31a`**, not a historical manual ID.
- Scheduled stdout09:08:15.430806UTC: **COMMITTED**, first_cause=null, receipt_written=true.
- Systemd deactivated successfully/finished09:08:15UTC. This is a real due renewal, not NOOP.
- Coordinator remains COMMITTED/commit_decided; all3 terminal ledgers/archives independently verify
  CLEANED. Current state directories contain only operation.lock/completed.json: no owner, pending
  plan or current start intent. Archived start-intent witnesses are retained, not deleted.
- CRL/floor **27498**, shared SHA256
  `1a112fe0ffaa59c8285dae3b2a3087c0116911e2ecb88d5b9c03cd478d69ef70`.
  Both leaf certificates and CRL expire **13:07:34UTC /14:07:34Brussels**. Minimum revision1;
  unchanged authority/issuer valid through **16January2027 22:36:48UTC**.

All3 runtime aggregate pins remain
`e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
Signed directories validate, NL profiles cryptographically match the current successor, gateways
and RU HTTP distribution are active. The morning renewal used the previous valid OWNER route;
it is neither autonomous acceptance nor proof of a later renewal through the extended route.

Broad bounded journal reads time out with zero output. The original refusal is preserved; selecting
the observed current system.journal file recovers the exact invocation and terminal result promptly.
No guessed operation, replay, renewal trigger, TTL change or clock/cadence change is used.

## Finite continuation and actual effects

At10:49UTC two new immutable packages use unchanged accepted root8258/lightweight-load8578 code:

- `/var/lib/fc-profile-control/owner-control-e68f85796712-continuity-20261203-1045`
- `/var/lib/fc-profile-control/owner-control-a19aca2a8438-continuity-20261203-1045`

Both configs are issued10:49:28UTC with expiry16:45UTC, within the existing six-hour maximum.
Exact source/interpreter/SSH/key/known_hosts/route/output bindings remain mandatory. New restricted
NL key-grant lines retain the verified source address, original key and forced command, with matching
absolute expiry. No CA or RPC key moves to another host; RU retains authority/coordinator/locks/state.

New OWNER unit **`fc-mesh-owner-control-continuity-20261203-1045.service`**, invocation
`0cdcc70a1afc4f4db98c94aabc41b959`, starts10:49:30UTC. Its fixed remaining RuntimeMax5h55m29s ends
16:44:59UTC; config/grant expiry is independently absolute16:45UTC. It is not automatically restarted.
New RU UDS endpoints `nl1-continuity-20261203-1045.sock` and `nl2-continuity-20261203-1045.sock`
are root:GID982 mode0660 in the existing0750 directory. Inner SSH still authenticates the real NL host
and restricted service identity. No firewall, VPN route, general Docker or resource-limit change.

Before consumer switch:

- Real renewal-sandbox authenticated RU public-authority, both NL public-gateway/inspect and
  reconciliation PASS; read-only protected state remains consistent. Rechecked before and after switch.
- Directory's first diagnostic refuses **OPERATION_BUSY** before remote read because the ordinary
  oneshot owns its lock. That receipt remains; after current oneshot completion and bounded timer hold,
  a separate qualification passes4.32seconds under actual root UID,60s deadline, strict hardening and
  its narrow friends-restricted writable mapping. No publication/effect is added by that diagnostic.
- Six load calls pass4.07–5.04seconds under **UID994/GID982, CPU5%, MemoryMax96MiB and6s call limit**,
  using the lightweight adapter and actual readonly package view/output bindings.

Only renewal/directory timers are held, with full prestate/policy captured; current oneshots finish
and current terminal/no-owner state is checked. All3 consumers replace only owned
`99-owner-recovery-20261203.conf` with `99-owner-continuity-20261203-1045.conf`. Old bytes remain
in private audit custody. One load-service restart installs its new mount namespace. Independent
hash/mode/dependency/UID/resource checks and actual process-mounted launcher/socket inode comparisons
PASS; NeedDaemonReload=no. ExecStart, deadlines, EnvironmentFile bindings, hardening, writable paths
and output mapping are preserved. No gateway/readers restart or new credential operation is issued.

Original timers are restored before retiring the old forward. Automatic directory cycles return
DIRECTORIES_SYNCED and public load advances through three independently sampled cycles. The old
`fc-mesh-owner-control-recovery-20261203.service` is stopped with its exact invocation/PID checked;
only the exact owned12:00UTC grant lines are retired afterward. Unrelated and historical grant lines,
identities and all earlier receipts remain. Old drop-ins/packages/preimages remain in audit custody.

## Loss behavior and remaining schedule

Renewal policy remains OnBootSec120/OnUnitActiveSec900/AccuracySec10; directory remains
OnBootSec30/OnUnitInactiveSec30/AccuracySec1. Both timers enabled/active, own holds removed.
The normal **11:07:07UTC invocation `2264e896e45542bbaf1719451cf4a126`** finishes11:07:17UTC,
NOOP/exit0 through the extended path. It does not create another transaction and is **not due acceptance**.
Next due opens **11:37:34UTC**; unchanged cadence currently places its first later poll about**11:52UTC**.
This future due result is PENDING, not forced or promised. The next immediate timer readback is11:22:07UTC.

If the forward/OWNER/network disappears, Restart=no means no reconnection. Renewal, directory-sync
and load lose their management path; current user sessions are not deliberately stopped, but no
successful future refresh can be assumed, directories/load age and current credentials eventually expire.
Adapters, stream helper and grants fail closed at expiry. No automatic RPC/business replay is added.

Do not restart the transient unit blindly with its old relative RuntimeMax. An operator must inspect
the actual connection/listeners, remaining absolute lease, current transactions/owners and pins, then
use a newly checked bounded transport replacement. Lost delivery response requires independent
bytes/unit/operation reconciliation, not replay. Transport rollback is permitted only to independently
verified, still-authorized material; restoring a removed old grant requires its exact preserved preimage
and an unexpired reviewed authorization. Never roll credentials back to an expired predecessor.

## Diagnostics, CI and next gate

The NL2 observation-only CLI uses the unchanged a597d2ad native source capsule, manifest
`c0007c082072e2968598f62ff88f4b395d7c0a7ccc9fb1d5fdaed261255f8545`; targeted Go tests pass.
It changes only response-error observation, not transport/deadlines/policy, and is never installed.
Its native binary SHA256 is`3838911892ccbff1abba47bbb3ca87478ab8a1d19f304b9ddd7be4f9217fd175`.
Same-UID gateway-namespace controls reach example.com HTTP200 and NL2 egress HTTP200; a Cloudflare
download returns HTTPError with unrecorded status. These controls are not substitutes for native tests.
Bounded gateway journals confirm authenticated sessions and subsequent cleanup; they do not identify
the upstream cause of the earlier HTTP truncation. No speculative gateway restart or source fix.

15 focused owner-adapter tests PASS, including lease/pin/UID/argv refusals and one-exec lost-response
behavior. No reconnection implementation was introduced or qualified. Runtime/test/CI inputs are
unchanged:03a09ebd→13dbe8e3 changes only documentation, as does this checkpoint.

Prior phase0 **47054097839 /13dbe8e3 is completed FAILURE**, not pending or green. Tests job
144073050104 passes. Failover job144073049800 fails during the Docker full-suite build at unchanged
`tests/test_http_transition.py::test_failed_real_switch_restores_routing_before_candidate_stop`:
line374 did not raise ConnectionRefusedError;10628 tests pass in that context. Subsequent failover
steps are skipped. The exact artifact/hash is retained. This unrelated HTTP-transition refusal is
not repaired as part of MESH continuity, nor hidden by the older accepted CI. A new documentation
push may start another CI run; no success is claimed before its result.

**Single operational NEXT:** supply an explicitly authorized always-on server address, existing
SSH user/port/local key reference and independently trusted host pin, then qualify the
[service-relay contract](../operators/mesh-service-relay-contract.md) before16:45UTC. Do not send
private keys in chat. Required gates remain all3 real consumers, loss/reconnect without RPC replay,
OWNER-off directory/load, natural due renewal and both complete native paths. The NL2 intermittent
refusals remain visible in that traffic gate; a later single PASS is not a sustained-stability claim.
No supplied server is assumed, no unchanged reverse retry or provider message is made.
Main, support-only75 READY/not-delivered, cf9/27fa/arming and queued full application/boot/HA-02 remain
untouched. This checkpoint prevents the known noon lease expiration; it does not remove OWNER or
silently authorize maintenance beyond16:45UTC.
