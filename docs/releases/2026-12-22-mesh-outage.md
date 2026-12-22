# MESH outage — 22 December 2026

## Current result — 13:43UTC

**CONTROL_RECOVERED / DATA_DEGRADED / OPEN.** The expired-management/material outage is
repaired with a finite new OWNER path and authenticated credential renewal. Both gateways
are running. Fresh client authentication and public traffic are demonstrated, but HTTPS
failures/latency remain and neither node passes sustained acceptance. This is a partial
operational repair, not a fully fixed MESH service, permanent-management solution or release.
The initial no-effects diagnosis below is historical; the bounded recovery and traffic
sections record subsequent production effects and failures without erasing that checkpoint.

## Initial diagnosis checkpoint — 13:08UTC

**NOT RESTORED. Diagnosis checkpoint, not a release or acceptance PASS.**
The owner asked to repair MESH in this session, not delegate it. Starting main commit:
`adcc792979fbf29ea77db29b33b69d1f897d9d82`; working tree was clean. No runtime source,
application version, APK/catalog, server configuration, key, grant, profile or database
was changed. No deployment, service restart or credential issuance was attempted.

## Fresh observations

All times UTC on22December. Direct reads used the existing pinned administrative SSH
paths to RU/NL1/NL2; local observations used systemd and the retained read-only verifier.
Private readbacks are retained in the private work area `mesh-recovery-20261222T1310Z`.
Raw journals, profiles, configuration and transaction contents are not in Git.

| Observation | Evidence / checked time |
| --- | --- |
| OWNER unit `fc-mesh-owner-recovery-20261221-075435-d688ef5c.service` failed, PID0, exit78 | Local systemd13:06; configured expiry and actual exit both07:53:59 |
| Both corresponding RU control sockets absent | Direct RU read13:05:57 |
| Renewal and directory-sync failed with exit226; HTTP and server-load still active | Direct RU unit read13:05:57; journal read exceeded its bounded budget, so no successful journal read is claimed |
| Both NL MESH gateways failed, exit1 | Direct NL1/NL2 reads13:05:58–13:06:00; exits10:41:06/10:41:07 |
| Current transaction `scheduled-1797921457-3d90e18b74a6533c` COMMITTED | RU read13:05:57 |
| Its three archives verify CLEANED,9/8/8 members; no node owner; read inputs stable | Retained observer13:08:17–13:08:19 |
| NL1/NL2 leaf certificates and CRL27648 expired10:38:05 | Material observer13:08:17–13:08:19; issued06:38:05 |
| Both gateway profile issuers remain time-valid through16January2027; leaf/CRL signatures match their profile issuer | Same observation; this diagnostic is not independent trust-anchor acceptance |
| NL1/NL2 directories expired10:38:34/10:38:36 | Same observer; directory signature verification NOT_PERFORMED by this diagnostic |
| Unchanged strict current verifier refuses `CURRENT_VERIFY_REFUSED:RU:LEAF_EXPIRED_OR_FUTURE` | Independent verifier invocation13:06; not converted to PASS |
| NL AWG/TCP and paid-watch services active | Direct unit reads13:05:58–13:06:00; not client traffic acceptance |

These observations establish an internal availability failure: finite OWNER transport
expired, its sockets disappeared, scheduled consumers fail before execution, and the
last issued MESH material subsequently expired. They do not establish or exclude Russian
network filtering. Restarting a gateway with expired material is not a correction.
The earlier Android dual-underlay source fix and sustained-latency incident remain
separate; no phone state or successful phone connection was observed here.

## Initial recovery admission blocker — superseded by cleanup

The reviewed retained emergency builder was derived locally for the actual predecessor
and new, distinct route ports, preserving the original guard logic and maximum24-hour
window. Its local build stopped at `STORAGE_ADMISSION`: the work volume had
11,111,321,600 available bytes (about10.35GiB), below the existing12GiB requirement.
**No bundle, recovery plan, journaled effect or remote mutation was produced.**
The new source/provenance files and diagnostic evidence are retained privately; do not
rerun the create-only preparer over them or treat them as an accepted recovery.

Bounded directory-size checks found predominantly retained VM/source/evidence state.
No cache, VM, CAS, evidence, user file or authority was deleted, moved or compressed.
No storage threshold or certificate/expiry check was weakened. Request at least2GiB
additional free space on the work volume, with headroom rechecked before proceeding.

## Initial continuation gates

1. Provide safe work-volume space; preserve all existing protected state and parallel work.
2. Re-read current units, exact source/config/pin bindings, terminal archives, intent/owner
   absence and material. Historical observations in this report are not admission later.
3. Use a fresh bounded expired-channel recovery plan with distinct resources and qualified
   prestate/UNKNOWN handling. The expired predecessor is not a working rollback target.
4. Qualify **expired-material** recovery before effects. The previous live-successor and
   directory-only procedures are insufficient: current strict material validation fails.
   Renew through the established authenticated authority workflow, not by extending
   timestamps, restoring old profiles or bypassing signature/revocation enforcement.
5. Verify all real HTTP/load/renewal/directory consumer namespaces and own timer holds;
   confirm current material/directories and strict three-node acceptance independently.
6. Confirm both MESH gateways and attributable fresh DNS/HTTPS/expected egress/continuity;
   then obtain the owner's device result. No attached ADB device was present at entry.

At the initial diagnosis checkpoint, no production rollback was required because there
were no production changes. Subsequent repair needs qualified forward-recovery handling;
never restore an expired predecessor or replay an uncertain effect. A finite recovered
OWNER lease still has a deadline: it does not finish server relay/R2 or eliminate the
laptop/SSH-agent dependency. Do not label such a repair permanent.

## Initial diagnosis checks

Read-only remote observations and the unchanged strict verifier were executed; the
strict check failed as recorded. Local builder admission failed as recorded. MESH traffic,
phone acceptance, fresh-environment onboarding, release and deployment checks NOT_RUN.
Documentation target links, whitespace and public-source/public-document guards pass;
no application tests or operational acceptance are implied.

## Authorized storage cleanup

Owner explicitly authorized deleting old application versions and old containers.
22December13:15:47UTC final cleanup receipt records54 removed generated artifacts,
3,019,968,732 bytes:28 older Android build outputs and26 older Linux installers.
The immutable private manifest records paths, versions, sizes and SHA256 before deletion.
Sources, build metadata, evidence and current/rollback candidates were not removed.
Two frozen-source outputs were excluded. APK selection used existing output metadata
for `com.familyconnect.app.friends`, versions60–118; Linux selection was generated
`0.2.12~l03.2.1` through`l03.2.9` installers, not installed`l03.2.13`.

The first deletion pass stopped on a root-owned output directory after28 files.
Independent reconciliation confirmed exactly those absences; a separate guarded pass
deleted26 still-matching writable files. Six root-owned installers remain; noninteractive
sudo was unavailable and no privilege workaround was attempted. Cleanup did not replay
the first deletion intent or remove directories recursively.

Four stopped, six-week-old test-origin containers were removed without force or volume
removal: `fc-mesh-android-gpu35-origin`, `fc-mesh-android-gpu27-origin`,
`fc-mesh-android-partial-origin`, `fc-mesh-android-routed-origin`. Their writable diffs
contained only mountpoint entries; logs and selected metadata were retained privately.
All bind sources, images, volumes and the three running control-plane containers remain.
Stopped composition containers containing receiver/key/state material were not selected.
Docker is on the root filesystem; installer deletion freed the required work volume.

Private cleanup receipts: ignored `state-client-build/cleanup-20261222/`.
Work-volume readback:14,130,794,496 available bytes (13.16GiB). The unchanged finite
builder then completed locally, still explicitly NOT_AUTHORIZED_OR_QUALIFIED; no remote
effects are implied. Deleted generated copies require rebuilding or retrieving matching
retained release artifacts if needed; historical reports no longer imply these local
build-output paths exist. Public releases/catalogs and installed application are unchanged.

## Bounded production recovery — 13:19–13:37UTC

This continuation supersedes the initial no-effects/storage-blocked checkpoint, not
its historical observations. Source checkpoint before effects: main`d858a2d4`.
Fresh expired-predecessor admission proved terminal CLEANED archives, no active operation
owner, valid authority and unchanged protected source/config/SSH bindings. The new finite
plan is `recovery-20261222-131628-6b4a648e`, SHA256
`c0b50773d4ce51ac53b48b84dd7e949712bda97750e3f8674f7207a09a96b6e6`.
Its maximum24-hour guard and all original certificate/authority checks remain unchanged.

- 13:19 new OWNER/control paths prepared, granted and verified; distinct route resources
  replace the expired predecessor. This is not a permanent relay or R2 implementation.
- Four real consumer namespaces were staged, read-only-qualified, drained and rebound;
  only this operation's renewal/directory timer holds were acquired.
- Accepted finite publisher recovery made both directories available for expired-material
  recovery. New issuance used the existing authenticated authority workflow, not altered
  timestamps, old-profile restore, registration reset or verification bypass.
- 13:22:38 the initial isolated worker failed before controller dispatch: its `operator.py`
  filename shadowed Python's standard module. Independent terminal/cgroup/files/ledger
  checks proved no controller intent or effects. The failed unit and logs remain retained.
  A local fixture reproduced failure and proved Python`-P` fixes import isolation. A distinct
  journaled continuation used the same pinned worker bytes with only safe-path launch;
  started13:28:26. One local preflight result-shape error occurred before this launch and
  before any continuation intent/effect; it was corrected without replaying production.
- The new transaction required the accepted forward path at`NEW_DIRECTORY_NOT_READY`
  after commit decision. One guarded forward completed; independent readback is COMMITTED.
  The original first-cause field remains preserved rather than rewritten as a clean run.
- 13:35 unchanged native verification and independent strict three-node verification pass
  `COMMITTED_CLEANED_CURRENT`; operation
  `owner-mesh-recovery-20261222-131628-6b4a648e`, all three archives CLEANED and no node owner.
  Native renewal verification separately confirms protected product rows unchanged.
  CRL27649 and leaf material expire22December17:29:08UTC; authority remains valid through
  16January2027 22:36:48UTC. Subsequent normal renewal is needed before leaf expiry.
- Own temporary publisher configurations retired; own timer holds restored13:35:58.
  Scheduled renewal and directory services subsequently exited0 at13:36:12/13:36:02;
  both timers active. This does not claim another scheduled issuance: transaction unchanged.
- 13:37:24–26 independent strict verification passes again; both MESH gateways active with
  zero automatic restarts and unchanged executable SHA256
  `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6`.
  RU HTTP/load/paid-watch active; NL AWG/TCP/paid-watch invocations and PIDs unchanged.
  OWNER active with zero restarts;43 protected pins unchanged. Two read-only strict attempts
  first refused an overlapping timer writer; the retained bounded race-aware observer then
  obtained a fresh strict proof. A local timer-display KeyError was corrected; no remote
  effect or verifier relaxation resulted.

No application/native gateway version, public artifact/catalog, signing key, device
identity or registration changed. Source/native14 hash on all three nodes remains
`e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
Public Android126 and the separately unqualified dual-underlay source candidate remain
distinct; installed Linux`0.2.12~l03.2.13` is unchanged.

Private evidence and retained one-shot recovery wrappers remain in the existing private
work area `mesh-recovery-20261222T1310Z`: plan/journal/receipts, safepath launch and local
fixture, renewal/strict proofs, publisher retirement, timer restoration and fresh postreads.
Do not replay these one-shot launch/effect commands. No private payload is published here.

### Client traffic and remaining failure

One bounded initial check per node reused the existing test identity, obtained fresh RU
readiness challenge/delivery over verified TLS (HTTP200), and passed the pinned native
profile importer. It uses public bootstrap/carrier, not an administrative SSH data tunnel.
One separate full continuity window per node uses the retained pinned observer, unchanged
8-second sample budget and one persistent connection without replacement. Failed outcomes
are retained; no loop retries until PASS and no production restart/config tweak follows.

| UTC window | Actual result |
| --- | --- |
| NL1 13:36:21–13:37:25, original pinned client | Family auth, DNS3/3, HTTPS4/4, expected NL1 egress PASS; exit0 |
| NL2 13:37:25–13:38:32, original pinned client | Family auth/Mux opens succeed; HTTPS0/4, DNS/egress not reached; exit1 |
| NL1 13:38:46–13:40:46, complete same-session observer | Initial DNS3/3, HTTPS4/4 and expected egress pass; continuation DNS6/6, new HTTPS3/6, persistent HTTPS0/6;9/18, exit1 |
| NL2 13:40:46–13:42:42, complete same-session observer | Initial DNS3/3, HTTPS4/4 and expected egress pass; continuation DNS6/6, new HTTPS3/6, persistent HTTPS6/6;15/18, exit1 |
| Direct NL1/NL2 HTTPS controls13:41:32–33 | Both tested targets return200 with TLS verification,25–113ms; no configuration changes |

The first NL1 persistent request hits the8s sample deadline; the observer then closes that
connection. Its later closed-connection errors are cascading, not six independently
attributed server resets. Fresh HTTPS failures also reach the8s budget. DNS and, on NL2,
the existing HTTPS connection continue. The initial NL2 failure has no carrier reconnect
or disconnect and some TLS/data progress; it is not evidence that the whole gateway or
server egress is blocked. A later successful initial check does not erase its earlier FAIL.
Neither these probes nor the controls reproduce the unavailable phone's Russian network.

The remaining causal boundary is post-authentication HTTPS response/latency: capture
gateway upstream read/write progress for the exact failed descriptor/session/Mux stream
**before** the client deadline, separate it from carrier delivery/queueing, then qualify
the smallest justified correction. Existing client session-correlation records are private;
this turn does not claim matching gateway upstream-progress evidence. Keep the prior
[sustained-latency incident](2026-12-21-mesh-emergency.md) open. No speculative gateway
replacement, enlarged acceptance deadline, phone reset or new APK is justified by these data.
Physical-phone/dual-underlay qualification remains NOT_RUN. All own probe subprocesses
are bounded and their exits/cleanup are checked; test identities and protected evidence stay.
Final13:43:13–15 strict/unit readback again passes: current COMMITTED/CLEANED material,
active gateways without restarts, restored active timers, unchanged unrelated NL service
invocations and43 protected pins. Own live probe process count is zero. This confirms
control-state preservation after failed traffic tests, not successful data-plane acceptance.

### Deadline and failure handling

**OWNER expires23December12:59:59UTC; transport expires13:00:00UTC.** An HTTP consumer
may stop30seconds earlier. This recovery still depends on the owner's laptop/SSH-agent;
server relay/R2 is unfinished. It is not a permanent availability solution or permission
to extend an expired lease. New finite-plan admission or a separately accepted persistent
management design is required before that deadline. No automatic R2 work is authorized.

Expired prior OWNER/material are not valid rollback targets. After a committed issuance,
retain current authority, profiles, product DB and terminal evidence; reconcile receipts
and actual transaction/owner state before any further effect. Use the existing qualified
forward-recovery gates, not service-restart loops, old DB/profile restoration or intent
deletion. Revoking the new management path now would deliberately break scheduled
consumers; do so only as a separately checked owner-directed operation. Deleted generated
installers can be rebuilt/retrieved; containers' bind sources/volumes were preserved.
