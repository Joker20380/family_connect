# MESH outage — 22 December 2026

## Result and scope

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

## Recovery admission blocker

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

## Continuation and acceptance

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

No production rollback is required for this turn because there were no production
changes. Subsequent repair needs its own qualified forward-recovery/rollback handling;
never restore an expired predecessor or replay an uncertain effect. A finite recovered
OWNER lease still has a deadline: it does not finish server relay/R2 or eliminate the
laptop/SSH-agent dependency. Do not label such a repair permanent.

## Checks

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
A frozen-source output was excluded. APK selection used existing output metadata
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
