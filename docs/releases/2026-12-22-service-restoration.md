# Service verification and restoration — 22 December 2026

Selected task: **CLEANUP-SERVICE-20261222**. Owner reported that nothing worked and the
Android app could not obtain the server list, then explicitly requested verification
and recovery. Cleanup stopped. **Configuration delivery and both NL transports restored;
owner confirms everything works.** This is an operational recovery with unchanged
application versions, installed service code, policy and credentials.

## Observed failure and attribution

The initial local Docker/OWNER check during cleanup did not prove end-to-end availability.
Fresh pinned RU/NL1/NL2 reads and actual authenticated client requests established:

- Both `/friends/challenge` requests returned200, but both explicit NL
  `/friends/gateway-configuration/…` requests returned **503**. The app uses the generic
  server-list error for this configuration-fetch failure. This was reproduced using the
  retained test identity, not a reset or impersonation of the owner's phone.
- Both NL AWG/TCP units had stopped at **15:01:20–15:01:41UTC**, before this cleanup
  session. The journals show paid-watch watchdog expiry (12s), followed by dependent
  AWG/TCP stop timeouts and process termination. The underlying watchdog stall is not
  diagnosed; timeout is not proof of any missing file or specific host-pressure cause.
- Paid-watch subsequently restarted repeatedly. Its startup waits for both engines;
  engines stopped through `BindsTo` were not automatically returned to stable operation.
  The missing engines also caused the normal configuration-registration path to fail.
- MESH scheduled renewal had already succeeded at16:06–16:07UTC. Operation
  `scheduled-1797955561-6e6f9035e51ac773` is COMMITTED/CLEANED on all three nodes,
  CRL27650/leaf expiry20:06:32UTC; directories valid through20:07UTC. Current authority,
  source/config custody and all43 protected local pins verify. No expired-state restore,
  reissuance or replacement OWNER was needed.

The demonstrated AWG/TCP failure predates deletion. This does not turn the earlier
process-only cleanup check into a sufficient service test. The removed archives were
not restored to fix this failure; the current dependency pins remained available.

## Checked recovery

Pinned installed gateway wrapper is SHA256
`69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf`,
paid transport archive SHA256
`f7571bd42bbd583017fc590b20c7c7097059d7f202fef8323558c4fa8f47885d`.
Peer databases pass read-only quick-check,68 NL1 /16 NL2 rows. Actual systemd dependencies,
activation conditions, private configuration metadata and engine binaries were captured
before effects. A generic small-file evidence helper initially rejected a large binary;
no effect occurred. The corrected inventory separately reads bounded regular binaries.

- **NL1 17:57:21–17:57:40UTC:** started the existing AWG/TCP units with their original
  paid-watch dependencies. All three units became active. Configuration API changed503→200.
- **NL2 17:57:59–17:58:17UTC:** first start returned0 and briefly started both engines,
  but the old watcher's30-second startup wait expired less than one second later. The
  watcher stopped both dependents again. This failed recovery attempt remains recorded.
- **NL2 17:59:11–17:59:46UTC:** a distinct coordinated restart of the existing watcher
  and both dependents supplied a new watcher startup window. All three units remained
  active through the bounded observation and subsequent independent verification.

No configuration, timeout, dependency, code or policy was replaced. Paid-watch remained
in the dependency graph; no deny/paid checks were disabled, failed operations erased,
credentials rotated, registry reset or database snapshot restored. Native startup and
ordinary authenticated configuration requests retain normal membership reconciliation.
The independently verified peer-row counts remain68/16.

## Acceptance and preservation

- Both authenticated configuration requests return **HTTP200**, valid JSON and the expected
  selected gateway; the existing test identity's two key files are unchanged.
- Both signed catalogs/profile bindings verify against the application's existing offline
  public anchor. With the retained pinned Xray binary, independent public TCP probes on
  **both NLs** fetch HTTPS successfully and report each expected NL egress. Their local
  SOCKS listeners/processes were stopped after the probes. No host routing was changed.
- Public `/status/server-load.json` returns200 and valid JSON.
- Final independent reads verify active watcher/AWG/TCP/MESH units on both NLs and unchanged
  invocation IDs since the accepted starts. Eight protected code/config/binary files per
  node match prestate, as do the peer-row counts; paid-watch dependencies remain intact.
- Strict MESH readback passes COMMITTED_CLEANED_CURRENT with more than two hours of
  headroom;43 local pins still match. OWNER and MESH control paths were not restarted.
- One bounded public MESH check per node reused the previously pinned client/importer,
  existing identity and readiness exchange. NL1 passes Family auth, DNS3/3, HTTPS4/4 and
  expected egress (exit0). NL2 authenticates but only HTTPS2/4 passes; DNS and expected
  egress are not reached (exit1). Both keys remain unchanged and both probe processes
  exited. No retry-until-PASS or gateway restart followed. This retains the pre-existing
  MESH data-plane degradation recorded at13:43UTC; **full MESH acceptance is not claimed**.
- **Owner confirmation:** “работает все” after being asked to retry the application.
  This is actual owner-reported recovery, not an independently attributed four-route
  Android matrix or proof that the older sustained MESH latency issue is resolved.

Installed Linux remains0.2.12~l03.2.13; recorded public Android126 and other platform
artifacts/catalogs remain unchanged. No APK, package, release tag or public rollout.

## Evidence, rollback and remaining work

Private prestate, unit source/config metadata, start intents/receipts, failed NL2 attempt,
API bodies, verified profiles and traffic receipts remain outside Git in
`/mnt/data/family-connect-work/storage-incident-20261222T1752Z/`.
The initial journal reader returned a list where its wrapper requires an object; captured
bytes were retained and wrapped locally without replaying a remote effect.

There is no code/configuration rollback because none was deployed. Stopping restored
engines would deliberately reintroduce the outage; do not do that as routine cleanup.
If enforcement verification fails, preserve current state and use the native fail-closed
recovery procedure, never an old database/profile snapshot or disabled watcher.

The original watchdog stall and automatic dependent-service recovery remain engineering
limitations requiring a separately selected corrective task. Older sustained-MESH-latency
and dual-underlay gates remain open. No automatic implementation is started here.
Laptop cleanup remains paused; privileged remnants are documented in
[the cleanup checkpoint](2026-12-22-laptop-storage-cleanup.md).
Final18:03UTC local read confirms zero own live probes and the same active OWNER PID
with zero restarts. Documentation links/whitespace and staged publication guard pass;
operational acceptance is the live evidence above, not an application test-suite claim.
