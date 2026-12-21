# Controlled production runtime rollback — 21 December 2026

Selected task: **SERVER-ROLLBACK-20261221**, explicitly authorized by the owner.
Result: **server rollback and bounded server verification complete; affected Russian
Android attempt PENDING**. Same session/check-out; no delegation or new worktree.
Times below are UTC. This is not a client release, whole-host snapshot restore or HA cutover.

## Installed difference and retained changes

Local main/remote main initially ended at4055470d and the documentation at5 December.
Those commits were not used to invent a20 December runtime. Actual RU systemd bindings,
installed files and retained runtime14 activation receipts establish the transition:

- Previous/baseline: `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
- Replaced runtime: `e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575`.
- RU-only installation20 December17:34UTC; receipt
  `runtime14-activation-receipt-ff035ccc637880bd14970826d8cb3e6b.json` reports
  `RU_ONLY_ACTIVATED_OWN_TIMERS_RESTORED`. NL1/NL2 retained e9fd3175.
- Three changed modules: `production_controller.py`, `production_node.py`,
  `runtime_controller.py`. The aggregate covers14 modules. Per-file hashes are in the
  [sanitized manifest](2026-12-21-server-runtime-rollback.json).
- The saved baseline is `/var/lib/fc-profile-control/mesh2-fcb3116414571654/renewal`,
  with its original `controller-fleet.json` and `node-fleet.json`. Their hashes still
  match the activation plan, not a reconstruction from a date or Git commit.
- The current21 December recovery wrappers/socket bindings for renewal, directory,
  HTTP and load consumers remain installed. They supersede the20 December bindings;
  reverting them would break current OWNER/transport, not restore application code safely.

The separate21 December server-relay staging receipt says
`STOPPED_RU_PREPARE_PARENT_CUSTODY`, activation **NOT_RUN**, consumer cutover **NOT_RUN**.
Prepared files are not treated as deployed running-service changes. Its retained NL1
prepare residue is **not cleaned or declared settled**: old cleanup expects a missing
`NL1-activate.receipt.json`; no activation is fabricated to satisfy it. This is distinct
from the terminal renewal operation checked below. Source-only work/beta128 is not
counted as a running production change. No APK, catalog, invitation page, release tag
or versioned public artifact is changed in this task.

## Preconditions and one actual switch

Independent root readbacks verified current operation
`scheduled-1797861167-faff97f4c88ccc6e`: **COMMITTED**, `commit_decided=true`, no first cause.
RU/NL1/NL2 state directories contain only `operation.lock`, `archive`, `completed.json`;
each ledger says **CLEANED**. Every archived member matches its manifest:9/8/8 files.
This assertion concerns current renewal owners/effects, not unrelated historical work.

The retained baseline's native constructor verifies source/API/config pins and all14
import origins. Its read-only controller evaluation through the **current effective
OWNER SSH/socket bindings** succeeds: NOOP, no due renewal, no pending revocations and
more than900 seconds of authority/CRL/leaf headroom. It validates current materials
on both NL nodes and all-activated membership. Baseline accepts the terminal record
containing `acquire_protocol=local-validated-intent-v1`; no nonterminal record is replayed.

The first preflight refused `FILE_PERMISSIONS` on a newly transported evidence file,
before an apply intent or ExecStart mutation. Its receipt records `changed=false` and
both own timers restored. That attempt remains at
`/root/fc-runtime14-rollback-20261221`; it was not hidden, restarted or relabelled PASS.
The corrected evidence transport uses private permissions and explicit JSON parsing.

At **15:21:48**, with independent NL1/NL2 node locks held and the RU coordinator/node
locks held, the bounded operation:

1. Saved current unit definitions/drop-ins, effective properties, both runtime trees
   and their configs to `/root/fc-runtime14-rollback-20261221-r2/bindings-before`.
2. Held only its own active renewal/directory timers, waited for writer exit and
   revalidated terminal state, immutable sources, current materials and independent reads.
3. Atomically replaced only
   `/etc/systemd/system/family-connect-credential-renewal.service.d/zzzzzzz-runtime14-preacquire.conf`.
   It did **not** delete the drop-in or expose an unexamined lower-precedence command.
4. Reloaded systemd and verified the effective command and unchanged protected properties:

   ```text
   /opt/apps/family_connect/friends-access/venv/bin/python -I
   /var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py
   --runtime /var/lib/fc-profile-control/mesh2-fcb3116414571654/renewal
   --config /var/lib/fc-profile-control/mesh2-fcb3116414571654/controller-fleet.json
   ```

5. Verified immediate native DB/material inspection equality and unchanged transaction;
   restored both own timers at15:21:49 to **enabled/active/waiting**.

Exactly **one actual ExecStart transition** occurred. No service-data rollback,
old grant/snapshot restore, legacy pre-issuance rollback, authority change, owner
replacement, consumer restart, paid-watch/deny bypass or operation erasure occurred.
No application binary was rebuilt. The serializer remains SHA256 `9a0df90f…` and API
archive `1f1d2c8e…`; full pins and receipt digests are in the manifest.

## Independent result and preservation

- **Actually executed baseline:** observed the real serializer PID1244826 and child
  PID1244869 with baseline `runtime_controller.py`, original controller config and
  `--mode scheduled`. Invocation `500b7dea9164492dbdc48d28bddacd68`,15:22:04–15:22:15,
  completes **NOOP/exit0**. Independent imports on all three nodes resolve to their
  verified baseline trees. This is not merely a configured future ExecStart claim.
- **Current state:** transaction and three terminal manifests unchanged; independent
  post-readbacks verify every9/8/8 archived file again. RU material/policy hashes and
  both NL profile/floor inspections remain equal. All five database projections match
  immediately across the switch:80 devices,139 invites,9 certificates,1 CRL-sequence
  row,2 grants. A later live read has10 certificates, with the other counts unchanged;
  this later database hash is explicitly different and is not restored to9. No claim
  of an indefinitely frozen live database is made.
- **Consumer bindings:** HTTP/load and both NL bootstrap invocations remain the same;
  current OWNER process/transport is retained. NL1/NL2 running gateway binary hash is
  `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6`.
- **Normal servicing:** directory-sync15:24:47–15:24:53 completes0; both timers are
  enabled/active/waiting. OWNER monitor/probe latest readbacks also complete0.
  Next due credential issuance was **not forced and has not yet been observed after
  rollback**; a successful NOOP is not mislabeled a new issuance acceptance.
- **Administration:** actual authenticated login, overview, subscriptions and payments
  each return200; logout200. Credentials/cookies and page bodies are not published.
- **MESH:** one retained test identity, freshly delivered NL1 profile, native import0,
  Family authentication,4HTTPS/3DNS, mux PASS and expected NL1 egress PASS; exit0 and
  identity unchanged. No administrative SSH forwarding or ordinary-broker fallback
  carries this probe. This is a separate single-path server check, not the Russian
  Android acceptance or the old four-route matrix. The first local probe launcher
  lacked RNS; the retained dependency environment was used without installing packages.

**Existing limitation:** RU `family-connect-friends-awg.service` was already failed
with `Result=timeout`, exit9, invocation `c214baf094564d718cda5053d3afcc56` before the
rollback and remains unchanged. NL1/NL2 AWG services are active with unchanged
invocations. Do not interpret the bounded rollback as an all-services-green claim.

## Same Russian Android / NL1 AWG

The exact previously recorded affected user's WG peer is still present on NL1.
The AWG userspace executable/tool/wrapper and server configs match the earlier same-day
incident bytes. The last observed handshake is **21 December07:13:04UTC**, not a new
post-rollback attempt. The phone is unavailable for a controlled same-network attempt;
no Android is attached locally. No beta128 installation or distribution was performed.

**Result: PENDING**, including fresh handshake and site loading. Absence of a new
handshake without an actual attempt is **not FAIL**. Completion requires one attempt
from the previously installed Android, same user/NL1/AWG/network, timestamp-correlated
with that exact peer and the user's observed website loading. Do not substitute the
successful retained-identity MESH probe or another client/network for this result.

## Return point, evidence and remaining work

The pre-change e286fc runtime/configs and exact previous drop-in remain intact in the
root-only checkpoint above; e286fc's original installed directory is also retained.
Returning to it would require a **fresh** compatible terminal/material check, current
bindings, independently verified absent renewal owners/effects, bounded writer drain
and restoration of only the saved ExecStart bytes. Never restore the saved DB/profile
state or replay expired grants. No automatic reverse attempt is scheduled or performed.

Private receipt/source capsule: repository-local
`state-client-build/production-rollback-20261221/` and the two root-only RU checkpoints.
The public [manifest](2026-12-21-server-runtime-rollback.json) contains sanitized hashes,
counts and outcomes only. Keys/profiles/databases/client identifiers/raw evidence remain
outside Git. Relevant checks were native live pin/terminal/readback checks, one scheduled
NOOP, one MESH path and authenticated panel checks; no full VM/release suites or four-route
matrix were repeated. Documentation/link/whitespace checks apply to this source change.

Remaining: same Russian Android attempt; observe the next ordinary due renewal without
forcing it. RU AWG and relay prepare residue are separate retained issues, not authority
to start another task. This rollback does not establish that e286fc caused the Android
connectivity problem.
