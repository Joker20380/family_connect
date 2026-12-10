# Production state — observed, not inferred from source

Last actual observation: **10 December 2026, 11:00 UTC**. This supersedes the
5 December continuity deadlines in historical reports, not their failure evidence.

## Source and versions

- Working branch: `feature/device-technical-metadata-20261115` in the retained
  LinuxData `dad9` worktree, not main. Recovered HEAD `da386d32369b003bafc5dbcd4f7662eb110ffa4c`;
  remote at session entry `c30a6e1416ef9099154b2ca4f2345a1d7162eb1a`.
- Neither SHA proves a production deployment. Installed native renewal source
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`
  is verified through the retained recovery verifier. Full installed-version inventory is pending.
- Last documented public clients: Android126, Linux0.2.11, Windows0.2.16;
  fresh public distribution/catalog verification remains open.
- Android127 remains prepared, not installed/published. Existing signed APK rehash matches
  `9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`.
  No phone is attached; no uninstall, data reset, rebuild or signing is performed.
  Desktop NL1 candidates remain distinct from immutable public versions.

## Roles and continuity

| Participant | Actual role / observed state |
| --- | --- |
| OWNER | Required management forwarding; user unit active, zero restarts in current invocation. Login launcher matches the retained 8 December source. Laptop/network/login/SSH-agent dependence remains. |
| RU | Canonical coordinator/signer and old-origin normal API. No production CLOSE or authority transfer has occurred. |
| NL1 | MESH gateway/participant and prospective control target; no listener on normal API8443, no production authority admission. |
| NL2 | MESH gateway/participant, not an authority writer. |

- Current finite route: `recovery-20261207-120248-7f4c1fd3`, expiry
  **14 December 2026 12:02:48 UTC / 13:02:48 Europe/Brussels**. Dispatch ends30s
  and forwarding1s before expiry. No automatic route extension exists.
- The8 December `VPN_SERVER_RECOVERY_AND_SCHEDULED_RUNS_ACCEPTED` is a historical
  server recovery, not client traffic or laptop-independent acceptance.
- Fresh strict cross-node verification at10:53UTC: operation
  `scheduled-1796893155-640d3ea52046a52c`, COMMITTED, all three archives CLEANED,
  no operation owners, verified equal CRL/floor27546 and valid directories.
  Leaf/CRL expiry10December12:59:54UTC; authority expiry16January2027 22:36:48UTC.
  Subsequent strict sampling during a writer invocation correctly refuses; no renewal is replayed.
- Renewal/directory timers remain enabled and use OWNER sockets. An exited successful
  timer invocation is not by itself proof of a real renewal.
- RU API public server-load HTTPS returns advancing NL data. Panel and authenticated
  native client traffic are not yet requalified in this session.
- RU paid-watch repeatedly restarts (fresh count17602); stderr is configured null.
  Root cause remains under investigation; deny enforcement has not been disabled.
  Both NL paid-watch units are active without restarts. RU's named old AWG unit is failed
  since22November and old TCP unit inactive since5December; actual transport-role mapping
  and client traffic must be checked before interpreting these historical units.
- Available space: OWNER LinuxData64GiB/system35GiB, RU5.2GiB, NL1≈34GiB,
  NL2≈35GiB; inodes are not exhausted.

## NL1 public TLS

The production certificate was genuinely replaced: current IP-SAN185.10.158.212
certificate begins6December23:02:06UTC and expires **13December15:02:05UTC**.
SHA256 fingerprint `3389dc87d98801269e10698eab6640eeb189b81c87a90e187e4440b4bcec3dab`.
The twice-daily certificate timer is enabled. Its standalone maintenance code writes
certificate material; the normal API listener and its applied reload are not yet accepted.
No current HTTPS8443 peer certificate can be claimed when no listener exists.

## Remaining gate and next action

**One next action:** finish the fresh complete isolated transfer on corrected source,
including actual due renewal, existing-identity API use and restart/replacement checks.
Preserve1832's claim/permit/publications and UNKNOWN; never replay it or reopen its old writer.
Production transfer remains blocked on that composition, client compatibility, actual
NL1 HTTPS/reload, fresh production capture/admission and OWNER-free natural renewal.
Until those gates pass, **do not turn the laptop off for a week**.

Continuity contingency: if production admission is not accepted by13December12:00UTC,
prepare a new immutable bounded continuity operation and its exact grants/cleanup before
the14December deadline, preserving the existing route until independent verification.
Do not edit any old expiry or replay a historical installation. This contingency still
requires the laptop and is not the autonomous outcome requested.

Details: [10December work and evidence](releases/2026-12-10-mesh-migration.md),
[operator procedure](operators/mesh-control-nl-migration.md),
[retained complete-operation attempts](releases/2026-12-05-mesh-full-composition.md),
[client handoff](releases/2026-12-04-mesh-client-handoff.md).
