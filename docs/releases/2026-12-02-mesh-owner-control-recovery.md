# 2 December — bounded OWNER control route and production MESH recovery

## Final20:24UTC — user access restored, autonomous maintenance not yet accepted

| Check | NL1 | NL2 |
|---|---|---|
| Verified HTTPS directory delivery / native import | HTTP200 / PASS | HTTP200 / PASS |
| Native MESH / Family authentication | PASS | PASS |
| HTTPS / DNS / expected egress | 4/4 /3/3 /PASS | 4/4 /3/3 /PASS |
| Fresh public load after load-only delivery | 3 advancing cycles PASS | 3 advancing cycles PASS |
| Gateway | PID3800258, no restart | PID134361, no restart |
| Leaf and CRL expiry / floor | 23:48:44UTC /27494 | 23:48:44UTC /27494 |

New operation `owner-mesh-20261202-owner-control-recovery`: **COMMITTED19:59:03UTC, CLEANED on
RU/NL1/NL2**; independent strict readback20:00:01, verified archives, no unresolved owners. Authority
remains valid until2027-01-16 22:36:48UTC. Initial invocation
`f0d5c926b9ca4c99a3f3e3fc9d5f6d4b` retains native RECOVERY_REQUIRED/NEW_DIRECTORY_NOT_READY.
Its outer response was lost; no repeat of the original operator command was performed. Independent
stopped-controller/current-state checks preceded the exact locked forward procedure, not rollback.
The original expired predecessor, prior manual operation and historical scheduled UNKNOWNs remain.

The load-only8578fb8d package is independently checked in the actual PID1412742 mount namespace:
UID994/GID982, NoNewPrivs1, launcher SHA8d0bc52f…, invocation
`1290a3273bcb4ba7bd8a7f73d204a615`. Root renewal/directory units retain8258a48a. Only three scoped
SSH bind drop-ins change; all effective commands, sandbox constraints, writable/output mappings,
UID/GID, deadlines and limits are preserved. No support authority, Docker, firewall or architecture
change. Initial delivery verification refusals are retained: resetting BindReadOnlyPaths also resets
BindPaths (fixed before load restart), and an omitted empty EnvironmentFiles property caused a
verification KeyError before the successor restart. Independent readback proved unchanged constraints
and the original PID before the single reconciled successor restart; neither failed script was replayed.

135 focused tests pass. Six post-qualification load calls pass3.596–4.400s under the native6s deadline;
three **post-installation** public observations20:21:12,20:21:47,20:22:23UTC show advancing samples for
both nodes, maximum observed age33.70s, no unavailable reason. Last measured loads18.5% and9.0%.
The prior intermittent/aged observation is retained, not replaced. This bounds observed behavior,
not an attribution of all network latency to CPU overhead.

Devices/invitations remain identical. A literal certificate-table comparison correctly refuses:
ordinary readiness fetches prune18 already expired cache rows and add3 certificates for existing
identities (one probe certificate reused for both tests, two other existing identities). Every added
certificate matches its existing public key/subject, current authority/CRL and a readiness-fetch witness;
retained old rows are identical. Both failed overly broad comparisons and the successful scoped
reconciliation are preserved; the original full private DB snapshot remains. No invitation, recipient,
message, device identity or signing authority was created for these tests.

### Automatic maintenance and remaining gate

- Renewal timer: OnBootSec120, OnUnitActiveSec900; directory timer: OnBootSec30,
  OnUnitInactiveSec30. Both active/enabled, own holds removed; bounded publisher configs retired.
- Natural invocation92ade9bc1c56476dbe3b39005ea434cb: NOOP20:01:34.932953UTC.
- Natural invocation10dfc65dfc2f4c9abf56d3ba4d16dfc7: NOOP20:16:31.326193UTC.
  Both explicitly report zero remote writes, file changes and restarts. Their generated operation IDs
  are not persisted in NOOP output and remain UNKNOWN; the manual ID is not substituted.
- Directory invocationdc285e90e78749a985412c3b46d3fe20 exits0/success20:12:04UTC. Load collection
  is verified through its public output and actual service sandbox, not merely active/running.
- **Natural real due renewal remains PENDING.** The unchanged90min threshold opens22:18:44UTC;
  first later normal timer poll is approximately22:31UTC. No shortened TTL or forced renewal.
- **OWNER must remain online.** The control route/key grants/adapter expire01:15UTC3December
  (02:15Brussels). This is not permanent autonomous infrastructure. User traffic uses native MESH.
- One operational NEXT: qualify an OWNER-independent control path and observe its natural due cycle.
  Full application/boot/HA-02 remain queued; support75 READY/not delivered, cf9/27fa/arming unchanged.
  No new large VM, cleanup, provider message, release/public installer or main change.

### Change removal / continuity

Do not remove the OWNER path while it is the only accepted maintenance route. First qualify both
native restricted RPCs under the real renewal identity/sandbox, then record timer prestate, stop only
these timers and wait for current oneshots to finish. Reconcile any real unresolved operation before
changing transport. Remove only this task's exact `99-owner-control-20261202.conf` files from the
three named services after verifying their receipt hashes; reload and independently compare restored
bindings/constraints. Restart only the load collector as required, restore original timers, qualify
native reads/load and only then stop the OWNER forwarding unit and remove the exact appended leased
key entries (before/after/line digests are retained privately). Do not alter original authorized-key
lines, source pins, credential state or completed archives. Never restore expired predecessor profiles.
Lease expiry fails closed; it is not proof that the original route works.

[Machine-readable source/installed/qualification receipt](2026-12-02-mesh-owner-control-recovery.receipt.json).
Private evidence root below retains failed attempts, originals, per-node audit archives and successful
readbacks; no raw credential, provider environment or DB content is committed. Diagnostic probes are
reaped and transient diagnostic units gone; only the explicitly leased OWNER control unit remains.

## Earlier20:18UTC — user access restored; load-only successor qualified

New operation `owner-mesh-20261202-owner-control-recovery` reaches COMMIT_DECIDED, then retains
NEW_DIRECTORY_NOT_READY/RECOVERY_REQUIRED because the predecessor readers were inactive. A lost
outer operator response is not replayed: independent transaction and stopped-unit readback gates
the existing current-commit forward procedure. Under coordinator/node locks, exact equal readbacks,
valid successor material, no prior start intent and pinned binaries, each NL starts once. Forward
result is COMMITTED at19:59:03UTC; all three terminal archives verify/CLEANED, current owners absent.
Strict independent readback20:00:01 confirms leaf/CRL23:48:44UTC, floor27494 and unchanged authority.
Both native probes pass HTTP200/import, Family authentication,4HTTPS/3DNS/expected egress; neither
uses the control tunnel. Own holds and temporary publisher configurations are retired. First natural
renewal invocation92ade9bc1c56476dbe3b39005ea434cb reports NOOP20:01:34UTC, not a due-renewal PASS.

Both public load samples initially return, but later bounded observation loses NL2 and sees aged
NL1. The original5.282–6.084s sandbox observations had insufficient margin under the unchanged6s
caller deadline and CPU5% limit. A small load-only successor removes argparse startup and disables
site initialization (`-I -S`); cryptographic/file/UID/argv/socket/lease checks remain unchanged.
Source SHA256 `a19aca2a84386ef0140d3f74f3054a37fb4d955a1b2923381e2f4d45b0e46dea`, unchanged
stream helper `ff1e3d8937a0c07aa402937e3eea379bd19c7baf90d6c5895f8a2f7245087e94`;
package `/var/lib/fc-profile-control/owner-control-a19aca2a8438`, exactly two UID994 load routes,
configuration `920976ff8aa20909d841fdeb886f8c2debc9ef55fa26e5e3bee03e08f66eefb5`, launcher
`8d0bc52f965d55cb95ace173c5ff3bb4526951fedeb00bb91d639cf23ab45866`. Same01:15UTC lease.
135 focused tests PASS; six actual-sandbox load calls PASS3.596–4.400s, measured child CPU0.111–0.179s.
This checkpoint qualifies the load-only delivery; its installed readback/public samples are still
required. Renewal/directory-sync keep their already qualified8258a48a adapter, not this successor.

## Earlier19:47UTC — source qualification, not restored user service

Feature starts at aa454fccb7e4040a5a9396fb51631bcb7f709b4d; main and accepted support75
are unchanged. Owner authorizes this temporary control-only path and ordinary operator recovery.
Original scheduled failures, UNKNOWN operation IDs, expired profiles and historical manual operation
are retained. The historical outage/network actor remains UNKNOWN.

Fresh19:27 direct renewal-sandbox probes fail three of four NL RPCs before a complete reply.
The19:41 OWNER path completes RU public-authority, all participant inspect, both NL public-gateway,
and native reconciliation: RENEWAL_REQUIRED for leaf/CRL. This is not a forced renewal or user carrier.

## Exact temporary route

RU authority/coordinator/keys/locks remain in place. OWNER forwards encrypted end-to-end SSH bytes
from RU root:fc-load0660 Unix sockets under root:fc-load0750 `/run/fc-mesh-owner-control-20261202`
to the real NL22 endpoints. No TCP listener, firewall change, CA copy or host-key substitution.
The actual restricted service key, pinned real NL host keys and forced command remain mandatory.
NL1's existing key is RU-source-only: append an identical restricted entry for exact OWNER source
with OpenSSH expiry01:15UTC3December. Equivalent source-only expiring load-key entries are appended
on both NL. Original authorized-key lines are unchanged; private before/after/intents are retained.

Candidate `scripts/owner_control_ssh.py` SHA256
`e68f857967120f2035520ea3e75803170460b0096290565cd22df477392e4a09`;
stream helper `scripts/owner_control_stream.py` SHA256
`ff1e3d8937a0c07aa402937e3eea379bd19c7baf90d6c5895f8a2f7245087e94`.
RU package `/var/lib/fc-profile-control/owner-control-e68f85796712`, route configuration SHA256
`f402030f52cf6da825f5962c5831ee12dd7e7f7901110dbe7fa489c900a55e12`, launcher
`20ada67d8b9c79f235c257a921a86d978af66ad0b78d51d7a5516cd30de51606`.
Lease ends01:15UTC3December. Exact argv/UID allowlist has four routes only; source/config/interpreter,
keys/known_hosts/modes/socket permissions are pinned. One exec, no retry/fallback/RPC replay.
Installed maintenance runtime remains
`e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.

Initial nc proxy refused in the strict sandbox; its package and failure are retained. The Python
Unix-stream helper passes without weakening NoNewPrivileges, hardening, writable paths or deadlines.
Initial fc-load read refused the root-only source parent. A read-only view containing only this
public adapter package, mounted over that parent in the load sandbox, avoids opening private runtime
state. Actual UID994/GID982, CPU5%, Memory96M read both nonempty NL snapshots within the native call.

Physical forward termination makes read-only RPC fail closed; reconnect restores all readbacks.
Replacement OWNER user unit `fc-mesh-owner-control-reconnected-20261202.service`, invocation
`40b07606702742df9fa438ca4de02c50`, is bounded to the same lease. Original forwarding invocation
`3bb6bab78d234a0289bfb3e6cce6f317` is stopped. Neither is autonomous permanent infrastructure.
131 targeted tests pass (adapter, multi-gateway renewal, connection recovery, serialized renewal),
including loss after promote/commit-decision/resume/cleanup and no repeated effects on terminal recovery.

## Restoration gates still open

Two RU timers are held with durable prestate, no running service killed. Refresh all participant
ownership/profiles/archives before any new operation; use a new ID, never replay the historical manual
operation. Accepted bounded publisher must run under family-restricted and actual provider EnvironmentFile.
Only valid successor material and the applicable committed-state contract may start readers.
Full native per-NL directory/import/authentication/4HTTPS/3DNS/egress/load remains required, independently
of this control route. Restore original timer policies and only our holds. Manual recovery is not a
natural automatic due-renewal PASS; no TTL, clock, expiry, deny or strict-pin changes are allowed.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/mesh-owner-control-20261202`.
Rollback for control delivery removes only this task's exact drop-ins/key lines and owned forward;
reload and read back original policies. Do not remove control access during unresolved ownership.
Do not roll valid committed profiles back to expired predecessors.
