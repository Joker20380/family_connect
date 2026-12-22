# Laptop storage cleanup — 22 December 2026

## Authorization and scope

Owner selected local disk cleanup, including old containers and versions, then explicitly
expanded it to old test archives. This supersedes historical test-evidence retention for
these retired local trials. It does not authorize deleting current credentials, product
volumes, installed applications or active management dependencies. The initial17:50 pass
did not contact remote hosts; resumed cleanup adds read-only remote checks and client probes.
No production deployment, release, version or catalog change was performed.
Initial checkout was clean on `main`, commit `c604ccdd`, tracking `origin/main`.
Latest engineering result remains MESH control recovery with data acceptance OPEN, as
recorded in [the incident report](2026-12-22-mesh-outage.md); cleanup is not tunnel acceptance.

## Initial measured result — 17:50 UTC

Initial-pass local readback: **22 December 17:50 UTC**. Available filesystem space increased by
**222.08 GiB** during this task (about 238.46 GB). These are filesystem observations, not
an addition of image sizes or apparent sparse-file sizes.

| Filesystem | Available before | Available after | Used after |
| --- | ---: | ---: | ---: |
| System `/` | 6.48 GiB | 60.91 GiB | 61% |
| Work `/mnt/data` | 13.16 GiB | 180.80 GiB | 43% |

Before: 6,956,306,432 and 14,125,457,408 available bytes respectively.
After: 65,404,440,576 and 194,137,243,648 bytes respectively. Small subsequent filesystem
activity can change these values. Unmounted Windows partitions were not mounted or modified.

Removed:

- **213 stopped test/build containers**, using ordinary `docker rm`, without force or
  volume removal. Three running containers and two stopped HA rollback containers remain.
- **102 old test/build image tags**, plus old dangling image layers and unused build cache
  older than seven days. Docker's size summary changed from 41.8 GB images / 14.87 GB
  container layers to 11.8 GB images / 127 kB container layers. Shared layers are not counted
  as separately recoverable copies. Current runner and rollback images remain.
- **463 old Family Connect APK copies**, manifest-identified as
  `com.familyconnect.app.friends`, versionCode below 125, approximately 23.10 GiB of file
  allocation. APK125 rollback copies were retained. APK126/public distribution was not
  modified. Unrecognized or unreadable APK files were not guessed to be obsolete.
- Retired local test archives, VM/AVD snapshots, image chunks and generated rehearsal,
  fixture and native-preboot runs: approximately **172.81 GiB** of file allocation across
  three bounded batches. This includes the December11 retained archives, December12 test
  archive, November28 cold/package VMs, November29 lab archives and December trial images.
  File-allocation tallies are descriptive; the filesystem delta above is the net result.

## Preservation and verification

Read current STATUS/PLAN and the prior cleanup receipt before selection. Inspected disk
usage, Docker inventories and writable diffs. Archive deletion used explicit root lists,
file metadata checks, mount checks and readable process argument/cwd/open-file checks.
Permission-denied paths were retained; no privilege workaround was used.

Final Docker comparison confirms unchanged container IDs, image IDs, configuration,
mounts, PIDs, start timestamps and restart counts for all five retained containers.
The three running control-plane containers are healthy. The two stopped rollback
containers retain their previous stopped state and stale unhealthy health field;
no claim of rollback runtime qualification is made. All 24 Docker volumes remain.
OWNER remains active/running, PID2175096, zero restarts, started13:19:03UTC, with its
current recovery package and referenced administrative public key preserved. This
verifies local process continuity, not current remote material validity or traffic.

One additional archive selector also matched ten tracked `fleet/templates/rehearsal`
files inside an archived source worktree. Those files were restored from that worktree's
own HEAD, with recorded sizes and modes; Git reports no changes for those paths.
The main checkout's source files were unchanged. Private restoration receipts were saved.

Installed Linux package readback remains **0.2.12~l03.2.13**. Recorded public Android126,
Windows/Linux public downloads and invitation versions are unchanged by this task;
public artifacts were not fetched or requalified. Offline signing keys, active profiles,
product databases, Docker volumes, non-test backups and current recovery/source packages
were excluded. Neighbouring MicroTrader services were not operated.

## Privileged cleanup pending at 17:50 UTC

At this checkpoint accessible cleanup was complete; **ROOT_CLEANUP_PENDING** remained
(completed in the resumed pass below):

- First archive batch encountered 44 unreadable directories and 7,924 file deletion
  failures. Their private inventory is retained; inaccessible content size is not claimed.
- Two selected old APKs could not be removed due to directory permissions. Earlier
  root-owned installer leftovers were not treated as deleted.
- Fifteen disabled Snap revisions occupy approximately 3.41 GiB. They were identified
  but not removed: `sudo -n true` reports that interactive authentication is required.
  Current Snap revisions remain installed.

Private manifests, deletion receipts, errors and readback summary are outside Git at
`~/.local/share/fc-disk-cleanup-20261222/`. A local
`remove_disabled_snap_revisions.sh` rechecks each exact revision is disabled before
removal; it requires the owner to run it with sudo. No password was requested or stored.

## Recovery and completion gate

Deleted trial snapshots/raw evidence are intentionally retired and are **not recoverable
from Git documentation**. Historical reports preserve conclusions, not those underlying
local bytes; old paths must no longer be assumed available. Future acceptance requires
fresh trials when raw evidence is needed. Generated installers and build images require
rebuild or retrieval from an existing immutable release; no rollback of this deletion is
claimed. Current installed apps and active management need no rollback because they were
not replaced or restarted.

Documentation links, whitespace and staged public-source guard are the applicable checks.
No application test suite, phone qualification, server repair or deployment was run.
Further privileged deletion remains blocked on local administrator authentication;
this task does not automatically resume the engineering queue.

## Owner-reported service interruption — 17:51 UTC

Owner reports that a service stopped working and requests immediate verification and
recovery. Further deletion stopped. The local process checks above are not an end-to-end
availability result. Fresh pinned server/material/renewal checks and comparison with
deleted dependencies are in progress. A cleanup cause is neither established nor ruled
out at this checkpoint; no restoration is claimed.

### Follow-up outcome — 18:01 UTC

[Fresh service verification and recovery](2026-12-22-service-restoration.md) reproduced
configuration503 on both NLs and established a paid-watch/engine failure beginning15:01UTC,
before this cleanup. Existing-unit recovery restored both configuration APIs and both
public TCP data checks; the owner confirms everything works. Current source/config pins
were present; no deleted archive was needed for this recovery. The original process-only
check remains explicitly insufficient. Cleanup paused at this checkpoint; the owner
subsequently requested continuation below.

## Resumed cleanup — 18:13UTC

Owner explicitly requested continuation after confirming service recovery. Started with a
clean checkout on `main`/`origin/main` at `820a6c10`; read current STATUS/PLAN and the
cleanup/recovery receipts. Retained all active services, credentials, databases, source
packages, rollback containers and current installers.

Additional bounded removals:

- **71 old build artifacts:**34 manifest-identified old/debug APKs and37 inspected CI ZIPs,
  approximately8.65GiB allocated. Archives containing source/state and SDK/tool downloads
  were excluded; current125 rollback/126 distribution were retained. Two permission-denied
  APKs were deferred to the privileged pass, counted there only.
- **Five privileged old archive remnants:**66,512 regular files, approximately6.82GiB
  allocated, including previously unreadable directories. Exact roots were checked against
  mounts, process references, container mounts, protected files and source-checkout markers;
  inventory was captured before deletion. No broad name-based recursive selector was used.
- **Eight old installers:** the two deferred APK69/70 copies plus six previously blocked
  Linux0.2.12~l03.2.3/4 DEB/AppImage files. Metadata and SHA256 matched their retained manifests.
- **15 disabled Snap revisions**, with all23 active revisions unchanged. The first script
  completed archives/installers, then stopped at `SNAP_NOT_DISABLED`: Snap returned Russian
  `отключено` despite `LC_ALL=C`. No Snap was removed by that attempt. A separate Snap-only
  continuation recognized the localized status, rechecked each exact revision and completed
  all15 removals with exit0. Original failure receipt remains retained. Owner entered sudo
  authentication in local terminal windows; no password was read, stored or sent to Git.

Unused Docker builder-cache check older than24hours reclaimed **0B**; it contributes nothing
extra to the result. File-allocation figures above are not additive net recovered space:
shared/hard-linked files and concurrent filesystem activity affect the measured delta.

Final filesystem observation at **18:13:40 UTC**:

| Filesystem | Initial available | Final available | Available bytes |
| --- | ---: | ---: | ---: |
| System `/` | 6.48GiB | **63.08GiB** | 67,736,846,336 |
| Work `/mnt/data` | 13.16GiB | **192.87GiB** | 207,088,812,032 |

Net recovered since the original inventory: **253,743,894,528 bytes / 236.32GiB**,
including **14.24GiB** after the17:50 checkpoint. All five selected archive roots and eight
privileged installers are absent; all15 selected Snap revisions are absent. No remaining
item in the selected deletion manifest; this does not assert that every other laptop file
is expendable. Preserved current/rollback versions, source, private state and recovery
packages remain intentionally.

Functional verification after artifact/archive deletion:

- Both existing-identity authenticated configuration requests return200; identity keys
  remain unchanged. Public server-list endpoint returns200 and valid JSON.
- Both signed TCP configurations verify, and isolated local clients pass HTTPS plus
  expected NL1/NL2 public egress. Temporary clients terminate after the checks.
- Fresh pinned read-only checks confirm all four relevant services active per NL, accepted
  watcher/AWG/TCP invocations unchanged, eight protected files per node unchanged, product
  peer databases healthy with68/16 rows. No remote mutation or service restart in this pass.
- All43 local protection pins pass. Five retained Docker containers have unchanged IDs,
  images/configuration, mount mappings, PIDs/start times and restart counts; three running
  containers are healthy, two rollback containers remain stopped, all24 volumes remain.
  OWNER stays active at PID2175096 with zero restarts. Installed Linux package remains
  **0.2.12~l03.2.13**; recorded public Android126 and other releases/catalogs were not changed
  or requalified. Existing MESH latency/field-acceptance and watchdog-cause issues stay open.

Applicable final checks: documentation content/links, whitespace and staged public-source
scan. No application source changes or platform release tests were needed. Private plans,
receipts (including the failed Snap guard), inventories and test responses remain under
`~/.local/share/fc-disk-cleanup-20261222/resume/`, outside Git. Deletion remains irreversible;
rebuilding/retrieving generated artifacts or running fresh trials is the recovery path.
This completes selected local maintenance and does not resume a queued engineering task.
