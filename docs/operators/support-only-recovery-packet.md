# OWNER/NL1 support-only recovery packet — after7bcf839f

## Production-shaped successor75cbad43 — qualified and ready for a separate decision

This is the concrete successor packet, not instructions to execute it during this engineering turn.
Source `75cbad43e46ddf2535b51c6db02f875b9540b5c8`, explicit profile
`owner-production-collectors-20261202-v1`,202 components and a NEW isolated root b7 operation pass.
Real automatic successor cycles consume generation2 aliases, advance cursor/jobs1→2, and pass
new-controller completed repeat. Twelve refusals run inside the actual service sandbox.
[Qualification and limitations](../releases/2026-12-02-recovery-settlement.md),
[source/closure manifest](../releases/2026-12-02-production-collector-profile.manifest.json),
[root receipt](../releases/2026-12-02-production-collector-profile.qualification.json),
[final exact-source CI](../releases/2026-12-02-production-collector-profile.ci-final.json).

Three separate states:
1. **Specific production-decision packet: READY**; root/profile/closure and applicable CI qualified.
2. **Permission to stop support after separately authorized delivery and all checks: NOT_RUN**.
3. **Production support recovery performed: NOT_RUN**.

Future delivery receipts are not required to review this packet. They are required before stop.
Current operational refusals include production NeedDaemonReload=yes and failing RU→NL management/
load channels during the due MESH renewal. They are not bypassed by laboratory acceptance.
At16:42:20UTC the sixth due invocation is independently confirmed FAIL_CLOSED; last checked leaf/CRL
expiry is16:45:45UTC. READY means ready to review the bounded proposal, not current operational
health, delivery permission or permission to stop. Refresh these management/credential gates before
any later execution decision; retain unknown outcomes instead of silently retrying them.
Independent16:47:13UTC readback now confirms both NL leaf AND CRL expired at that boundary.
No replacement credentials observed; earlier authenticated probes are not post-expiry acceptance.
No production delivery, daemon-reload, stop/restart, authority or generation change occurred here.

### Immutable payload and preserved profile

- Archive `support-source-75cbad43.tar.gz`: SHA256
  `ef78e52e16a3a34c37dadef7512727bf7c970336aa222d1b9d9adcd6625c5586`.
- Closure manifest SHA256 `995736f5454cff6465511fa4bd9eb73a61eb128ce5ddbedcb29327ecd284aae8`.
  The separate cf9 contents receipt remains unchanged. This manifest is not a production installed receipt.
- Private staging/evidence root:
  `/mnt/data/fc-lab-storage-20261129/results/production-collector-profile-20261202`.
  Proposed config `production-publications-75.proposed.private.json`, SHA256
  `ec9a918bd5fd7ca76dae0b838f71dde4c9329569a3790d17c7f6a0b7b7ca924f`, binds the read-only observed
  production keys/host pins/alias digest and accepted predecessor5eb719fb…; contains no key bytes.
  Do not substitute the synthetic laboratory config, credentials, aliases, data or identities.
- OWNER source: `/opt/family-connect-support/ha02-recovery-production-20261202`;
  NL1 source: `/opt/apps/family_connect/state-ha02/tools-recovery-75cbad43`.
  Source files root:root0644, directories0755. Private JSON0600; preserve service-owned modes.
- Existing interpreter resolves to `/usr/bin/python3.14`, SHA256
  `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`.
  Keep `/opt/family-connect-support/venv`, accepted archive621009b8, original192 plan and effective
  mandatory b7 baseline. Never unpack qualification runtime/baselines tarballs over production.
  Production dependency map1083 files is pinned separately in the closure; no pip/OS upgrade.

Only **ExecStart** changes in `family-connect-support-bindings.service` and
`family-connect-subscription-notifications.service`, rendered by the pinned
`control_ha_support_profile.render`. It becomes the existing venv Python with `-I -B -c`, explicit
`sys.path[:0]=[BASELINE,SOURCE]`, journal main, exact `--configuration` and bindings/notifications kind.
Import origins must independently resolve to the delivered candidate for the journal/profile/recovery,
and the accepted baseline for the native collector; do not rely on an environment PYTHONPATH.

Preserve both timer bytes: bindings OnBoot15/OnUnitActive30; notifications OnBoot25/OnUnitInactive30.
Preserve both exact94-byte hmac-generation.conf files/root0644 under root0700 directories,
aliases997:9800600, generation2/current channel contract, root collector identity, working directory,
source.env,20s/25s start deadlines,90s stop deadline, output mappings/null-journal settings and all
hardening. No generic drop-in allowance. Registry/staging/witness is exclusively
`/var/lib/fc-support-bindings/recovery-publications-20261202` (root:root0700), inside the existing
ReadWritePaths. Parent remains root:9790750 and outputs root:9790640; support997:980 retains
SupplementaryGroups=fc-support-read/GID979. Do not widen writable paths or use `/root` for the journal.

### Authorized delivery preparation — future only

First verify an independent pinned management path to OWNER and NL1, checked prestate and rollback.
Retain exact current fragments/drop-ins, modes, loaded state, enablement/timer state, old capsule,
control receipts and data. A separately approved delivery may briefly pause only these two producer
timers while staging; it must not restart the support/mailbox worker to manufacture recovery state.
Deliver the two full source capsules, root0700 empty journal directory, private proposed config, and
new endpoint/channel below. Atomically replace only the two service fragments using the renderer;
preserve timers/HMAC. Resolve daemon-reload only in that authorized window and independently check
NeedDaemonReload=no, exact loaded argv/fragment/drop-in order/bytes and effective limits. Restore
the original timer enablement and require genuine automatic publications from both30s semantics.

Proposed NL1 endpoint: `/opt/apps/family_connect/state-ha02/legacy-recovery-75cbad43/endpoint.json`;
OWNER channel: `/opt/family-connect-support/recovery-endpoint-75cbad43.json`.
Construct schema `fc-legacy-mailbox-v1` with `initial` and its SHA from the frozen accepted remote
control `/opt/apps/family_connect/state-ha02/forward-support-20261127-panel01/control.json`;
use new namespace `legacy-75cbad43e46ddf2535b51c6db02f875b`. `sources` includes the delivered
legacy endpoint, rollover and every `rollover.SOURCES` file; hash after full archive verification.
`Endpoint(endpoint_path)` must validate locally on NL1. Copy the accepted OWNER mailbox channel,
preserving host, interpreter, local_uid, SSH key and known_hosts; replace only entry/plan with the
new delivered endpoint/config paths. Do not edit the existing remote control, ticket or consumed record.
Endpoint construction/delivery receipts are a future verification gate, not evidence already claimed.
The accepted channel is root@185.10.158.212 with local_uid1000; preserve that credential-custody
boundary, not the synthetic root-only loopback channel used in the stand.

Before executing candidate code, an independent reader must compare every source member against
the pinned archive, root ownership and0644/0755 modes on both hosts. Verify current production
dependencies against the1083-file private manifest and the executable hash above. A minimal
source check on OWNER, with the verified archive retained at the stated root-only staging path:

```sh
ARCHIVE=/root/fc-recovery-75cbad43/support-source-75cbad43.tar.gz
printf '%s  %s\n' ef78e52e16a3a34c37dadef7512727bf7c970336aa222d1b9d9adcd6625c5586 "$ARCHIVE" | sha256sum -c -
/usr/bin/python3.14 -I -B - "$ARCHIVE" /opt/family-connect-support/ha02-recovery-production-20261202 <<'PY'
import hashlib, os, stat, sys, tarfile
from pathlib import Path
root = Path(sys.argv[2])
with tarfile.open(sys.argv[1]) as archive:
    for member in archive.getmembers():
        path = root/member.name
        assert not path.is_symlink() and '..' not in Path(member.name).parts
        info = path.lstat()
        assert (info.st_uid, info.st_gid) == (0, 0)
        if member.isfile():
            assert stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o644
            assert path.read_bytes() == archive.extractfile(member).read()
        elif member.isdir():
            assert stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o755
        else:
            raise ValueError('UNREVIEWED_ARCHIVE_MEMBER')
print('INDEPENDENT_SOURCE_BYTES_AND_MODES_PASS')
PY
```

Run the same archive comparison on NL1 against its exact source destination. Check source ancestry
for symlinks/writable parents, actual service UID/GID/supplementary groups and no foreign controller.
Use `runuser` under actual service accounts for source/entry readability and installed IPC access;
the actual collector unit must prove registry/staging/witness writes under its preserved sandbox.
Root outside systemd is not sandbox acceptance. Record fresh per-filesystem space/quota, available
memory, live cgroups and retained source/store/journal growth budgets. Keep the existing1GiB disk/
256MiB memory remote refusal floors, resource limits and a working independent management route.
Neither the small laboratory disk cap nor a desktop free-space total is a production budget.

```sh
systemctl show family-connect-support.service family-connect-support-bindings.service family-connect-subscription-notifications.service -p Id -p User -p Group -p SupplementaryGroups -p MainPID -p MemoryMax -p MemoryCurrent -p CPUQuotaPerSecUSec -p ReadWritePaths -p NeedDaemonReload
id fc-support
stat -c '%u:%g %a %n' /var/lib/fc-support-bindings /var/lib/fc-support-bindings/current.json /var/lib/fc-support-bindings/subscriptions.json
runuser -u fc-support -g fc-support-ipc -G fc-support-read -- test -r /opt/family-connect-support/ha02-recovery-production-20261202/scripts/control_ha_support_recovery.py
runuser -u fc-support -g fc-support-ipc -G fc-support-read -- test -r /var/lib/fc-support-bindings/current.json
findmnt -T /var/lib/family-connect-support
df -B1 /opt/family-connect-support /var/lib/family-connect-support /var/lib/fc-support-bindings
grep -E 'MemAvailable|SwapFree' /proc/meminfo
```

On NL1 independently inspect `family-connect-mailbox.service`, its actual996:982 process credentials,
source/entry readability under fc-mailbox, resource/space/quota budget, and the unchanged strict
management pins. Treat missing accounts/properties, failed runuser access or stale samples as refusal.
Swap is not an available-RAM budget. These checks do not authorize a service start or limit change.

### Read-only preparation and preflight — future delivered candidate

Do not precreate RECOVERY, SUCCESSOR or participant. Every command uses a new controller process.
The following variables also apply to the separately approved stop/apply block.

```sh
TOOLS=/opt/family-connect-support/ha02-recovery-production-20261202
PREVIOUS=/opt/family-connect-support/ha02-forward-20261127-panel01
RECOVERY=/opt/family-connect-support/ha02-recovery-required-75cbad43
SUCCESSOR=/opt/family-connect-support/ha02-forward-recovery-75cbad43
PUBLICATIONS=/etc/family-connect-support-bindings/recovery-publications-20261202.json
PY=/opt/family-connect-support/venv/bin/python
cd "$TOOLS"
"$PY" -I -B -c 'import sys; sys.path[:0]=["/opt/family-connect-support/app","/opt/family-connect-support/ha02-recovery-production-20261202"]; from scripts.control_ha_support_publications import Journal; journal=Journal(sys.argv[1]); journal.validate(); print(journal.digest)' "$PUBLICATIONS"
"$PY" -B -m scripts.control_ha_support_recovery prepare --root "$RECOVERY" \
  --previous "$PREVIOUS" --channel "$PREVIOUS/mailbox-channel.json" \
  --endpoint /opt/family-connect-support/recovery-endpoint-75cbad43.json \
  --successor "$SUCCESSOR" --participant /var/lib/family-connect-support/ha02-forward-recovery-75cbad43 \
  --collector-baseline owner-collectors-b7f4cbd2 --collector-publications "$PUBLICATIONS"
"$PY" -B -m scripts.control_ha_support_recovery preflight --root "$RECOVERY"
```

Expected RECOVERY_REQUIRED includes genuine changed process/challenge, retained durable identity/
generation/floors, CLOSED unconsumed/drained remote state and original normal observer refusal.
Unexpected accepted/open state is **not** permission to restart a mailbox and force this workflow.
Any missing source/alias/loaded/management/capacity/history evidence blocks the support stop.

### Separately approved bounded support interruption — NOT executed

```sh
"$PY" -B -m scripts.control_ha_support_recovery stop --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_recovery apply --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_recovery observe --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_observe --root "$SUCCESSOR" \
  --mailbox-channel "$SUCCESSOR/mailbox-channel.json" --collector-baseline owner-collectors-b7f4cbd2
```

Retain original stop intent/companion readiness and CLEAN_UNIT_EXIT. Require reclosure, drain,
rollover, one process-bound authority/Resume and authenticated/semantic observation. Then record
post-open invocation IDs, wait at most80s for both actual automatic successor services to complete
successfully within20s/25s, and correlate each InvocationID to a completed journal witness. Require
another automatic pair and source-driven semantic verification; producer success before stop is
not enough. Do not send a test message to a real recipient or synthesize a production payment.
Use independently observed legitimate source events when assessing any cursor/job change.

After `complete.json` exists and independent observation passes, repeat `recovery apply` in another
controller. Hash complete/stop/authority/history before and after; verify unchanged remote ticket/
consumed/generation. Re-run semantic observation. Only journal-witnessed automatic business progress
is allowed; repeat must not signal, roll generation, reopen authority or duplicate jobs/messages.

```sh
"$PY" -B -m scripts.control_ha_support_recovery apply --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_recovery observe --root "$RECOVERY"
```

### Failure and lost-response handling

Keep original refusal/receipt bytes. Pre-stop refusal means no SIGTERM. Stop response loss requires
readback of exact intent, process/start/boot identity, clean unit/UID census and scoped settlement;
never send SIGTERM again merely because an answer was lost. After rollover/authority/open, preserve
forward-only state: never restore an old DB, copy an old authority or start the old writer.
Transport ambiguity remains UNKNOWN unless exact durable readback reconciles it under the existing
contract. `INITIAL_CONTROLLER_BUSY` permits a separate bounded read-only observation after a new
automatic witness; it does not permit broad retries or editing a failed operation. Semantic refusal
is not automatically a transient busy condition. Original4f2 failed operation was not replayed.
Before authority effects, a reviewed delivery rollback restores saved unit/config bytes and original
timer states without changing the support process. After effects, retain the forward-recovery state
and independent management path; use a separately reviewed recovery plan, not old-writer rollback.

## Historical cf9 candidate — root accepted, exact production profile refuses

**Decision packet: NOT READY for production execution approval.** Root support-only recovery,
journal-backed semantic observation, automatic successor cursor/jobs1→2 and completed repeat pass
on cf9acc39069228beafdd92883d4ca11157e44da5. Original c469 pre-signal failure and read-only busy
observation remain retained. Exact cf9 HA-native/full Linux/phase0/readiness gates are SUCCESS;
unchanged Initial/publisher components retain their original runs and exact input scopes.
[Source/root/CI evidence and limits](../releases/2026-12-02-recovery-settlement.md).

The one reproduced remaining contract mismatch is the **existing collector unit profile**, not
missing receipts from an unapproved production delivery. Fresh read-only systemd evidence gives:

| Existing production unit | Preserved configuration | Current journal validator |
|---|---|---|
| `family-connect-support-bindings.timer` | OnBoot15s, OnUnitActive30s | Requires exact rendered20s timer |
| `family-connect-subscription-notifications.timer` | OnBoot25s, OnUnitInactive30s | Requires exact rendered20s timer |
| Both corresponding services | `hmac-generation.conf`; aliases `/etc/family-connect-support/pseudonym-aliases.json` | Requires no drop-ins |

The strict comparisons deterministically refuse `RECOVERY_PUBLICATION_UNIT/LOADED_UNIT`. They must
not be bypassed by replacing30s with20s, dropping HMAC configuration or running duplicate collectors.
The isolated root result uses20s/no-drop-in units and does not qualify this different production profile.
Next work is that single exact profile qualification, followed by updated source/closure bindings.

Three statuses are separate:
1. Candidate prepared for technical review: **yes; execution decision NOT READY** for the mismatch above.
2. Ready to stop after authorized delivery/installed-byte/UID/resource/management checks: **NOT_RUN**.
3. Production support restored: **NOT_RUN**; last confirmed admission remains CLOSED after OOM/restart.

### Pinned candidate and private inputs

- cf9 source archive `support-source-cf9acc39.tar.gz`: SHA256
  `f96f0e5765c9467bf97a9ec9a4cd3db1f8a7d6e7a0221b7f704c15c83b9ef97d`.
- Complete isolated qualification closure `support-package-cf9acc39.json`: SHA256
  `cedf4ce70812c39fd3f7d170aed87ad33dea076b7abfbb5d1ff4eb49abe68b08`; its immutable contents-only
  `installed:false` is not rewritten. Separate root receipt is77785260… (full hash in report).
- Private root: `/mnt/data/fc-lab-storage-20261129/results/recovery-marker-afterd4297fce`.
  `production-collector-readonly.private.json` and `production-collector-profile.private.json` retain
  exact read-only observed units; `production-collector-profile-exact-refusal.json` binds the mismatch.
- The accepted OWNER predecessor is still `ha02-forward-20261127-panel01`, with hashes in the
  frozen baseline section below. Keep its archive621009b8, original192 plan and effective b7 sources.
  The laboratory runtime/baseline tarballs are qualification inputs: **do not unpack them over OWNER**.
  Future delivery must independently verify the already installed accepted interpreter/dependency/
  archive/baseline bindings and refuse any difference; no pip/OS update or baseline rewrite is implied.
- Future unused local source path: `/opt/family-connect-support/ha02-recovery-cf9acc39`;
  NL1 counterpart `/opt/apps/family_connect/state-ha02/tools-recovery-cf9acc39`.
  Endpoint configuration `/opt/apps/family_connect/state-ha02/legacy-recovery-20261202/endpoint.json`;
  local channel `/opt/family-connect-support/recovery-endpoint-20261202.json`.
  These are proposed destinations, not claimed deliveries or installed-byte receipts.

### Exact blocked sequence for the next decision

No command here was executed on production. After a separately reviewed candidate closes the
profile mismatch, delivery must verify full source bytes against its own immutable manifest, set
root0755 directories/0644 source files and0600 private configuration, and test actual997:980 and
996:982 read/execute access. Never execute from a mutable checkout. Retain the original capsule,
receipts, controller and management tools. Do not copy laboratory keys/identities/seed data.

The endpoint/channel construction preserves the frozen accepted remote control, strict SSH pins,
interpreter and local_uid; only the new delivered endpoint and private configuration are selected.
Configuration pins the exact predecessor control/manifest/source hashes. Existing ticket/challenge/
consumed/history are not edited. The two collector wrappers must use the same host, readonly key,
known_hosts, output mappings and alias manifest, with source-publication journal and **the unchanged
existing cadence/drop-ins**. That is precisely what currentcf9 cannot yet validate.

Mandatory pre-stop read-only commands for a delivered candidate, run through normal local root
authentication and independently retained output:

```sh
TOOLS=/opt/family-connect-support/ha02-recovery-cf9acc39
PREVIOUS=/opt/family-connect-support/ha02-forward-20261127-panel01
RECOVERY=/opt/family-connect-support/ha02-recovery-required-20261202
SUCCESSOR=/opt/family-connect-support/ha02-forward-recovery-20261202
PUBLICATIONS=/opt/family-connect-support/recovery-publications-20261202.json
PY="$(python3 -c 'import json; print(json.load(open("/opt/family-connect-support/ha02-forward-20261127-panel01/plan.json"))["executable"])')"
cd "$TOOLS"
"$PY" -B -c 'import sys; from scripts.control_ha_support_publications import Journal; Journal(sys.argv[1]).validate()' "$PUBLICATIONS"
"$PY" -B -m scripts.control_ha_support_recovery prepare --root "$RECOVERY" \
  --previous "$PREVIOUS" --channel "$PREVIOUS/mailbox-channel.json" \
  --endpoint /opt/family-connect-support/recovery-endpoint-20261202.json \
  --successor "$SUCCESSOR" --participant /var/lib/family-connect-support/ha02-forward-recovery-20261202 \
  --collector-baseline owner-collectors-b7f4cbd2 --collector-publications "$PUBLICATIONS"
"$PY" -B -m scripts.control_ha_support_recovery preflight --root "$RECOVERY"
```

Currentcf9 must refuse the production profile; **stop here**. A revised candidate must replace the
source/hash/path bindings explicitly, not silently reuse the cf9 label. After every pre-stop gate
passes and the exact bounded interruption is approved, the supported command chain is
`recovery stop → recovery apply → recovery observe`, then independent `control_ha_support_observe`
with successor/channel/b7 and a new-controller completed `recovery apply`. Observe actual successor
automatic invocation IDs and source-witnessed semantics, not just support-open or old producer success.

### Refusal, management and resources

The prospective companion is installed/attached only inside approved `stop`, before its one pidfd
SIGTERM. Its3s readiness and30s clean-exit limits are unchanged. Missing/unclassified/historical
markers, unproven descendants/persistence, stale inode/process/source or incomplete terminal/unlink
evidence refuse. Lost response is reconciled from exact immutable intent/receipts and actual state,
not a repeated signal. After lawful retirement, the endpoint independently invalidates/drains/seals,
advances generation, and Resume issues process-bound authority once. CLOSED alone grants nothing.
After generation/authority effects, never simply start the old writer or restore an old business DB.

`INITIAL_CONTROLLER_BUSY` is a preserved read-only fail-fast result, not a successful observation or
an automatic retry permission. A separate observer may read after a specific later automatic
invocation finishes, checking the same completed operation and unchanged authority/history/ticket.
It does not reopen a failed operation. Unknown effect/reclosure/source state stops the procedure.

Before stop, independently verify local console/root tooling and strict NL1 SSH access without the
support process, including the delivered endpoint and controllers. If startup fails, these remain the
management route; inspect the retained forward-only operation and repair under a new reviewed plan.
No Docker, network/VPN, laptop-session, safe/HA-key or general host collector restart is required.
The bounded interruption affects the support process/IPC/remote support link and these two support
projection producers; services may retain post-stop IPC failures. It does not prove a whole-VPN outage.

Budget each filesystem separately:19,207,279B source archive plus measured unpacked closure/staging,
old capsule retained, journal/operation/store growth, and a fresh1GiB free-space/256MiB available-memory
refusal floor already used by the remote contract. Measure exact installed dependencies/mappings and
quota before stop; never sum OWNER and NL1 free space or infer production capacity from the root VM.
Keep current CPU/MemoryMax; OOM evidence is retained, memory-growth/host-pressure cause UNKNOWN and
recurrence risk remains. No retention GC or leak fix is claimed. No isolated time is production RTO.

## Historical afterd4297fce decision gate — superseded by cf9 above

**NOT READY pending ONE NEW root b7 acceptance of the v2 settlement companion and consumption replay.**
The prospective witness applies to an existing v1 worker; it does not attribute the historical missing
marker. New `stop` stages pinned companion inputs under the predecessor participant, observes the live
admitted generator via CPython3.14 remote execution, and requires readiness before SIGTERM. This is
an explicitly scoped process modification in the future approved stop sequence, **not read-only prepare**.
Complete terminal/unlink evidence and independent CLEAN_UNIT_EXIT are both required. A separate exact
retirement-boundary receipt seals the raw proof before successor preparation; subsequent observation
checks the selected successor and old-process absence, not absence of the legitimate successor unit.
Old v1 recovery
plans/refusals are not upgraded or replayed. [Current contract/evidence](../releases/2026-12-02-recovery-settlement.md).

The first newc469 operation refuses INITIAL_PATH_OWNER before SIGTERM in service-owned companion
staging. Its operation/store/receipts are retained. The corrected writer is separately root997:980
component-tested; this is not permission to replay the old operation or claim full recovery acceptance.
Package decision readiness: pending root qualification/CI. Readiness to stop after future authorized
delivery, installed-byte/UID/resource/management checks: NOT_RUN. Production restored: NOT_RUN.
No production delivery or process modification is authorized by this source checkpoint.

## Historical d4 continuation — previous decision gate

The exact proof mismatch is fixed: raw stop evidence is preserved, and the complete annotated proof
is derived from the accepted predecessor/effective source-validated variant, not the successor.
Root46449b25 actually reaches lawful Resume/authenticated observation, then refuses
LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED on a genuine automatic binding update. Its failed operation
and exact source witnesses remain immutable. Source d4d24385 adds an explicitly pinned publication
journal;23 targeted tests and actual root automatic producers run, without weakening semantic checks.

**One current technical refusal: RECOVERY_UNCERTAINTY_LOST.** The NEW journal-backed operation
prepares/preflights, sends one SIGTERM and proves CLEAN_UNIT_EXIT, but13 observed markers become12.
All4 accepted historical markers remain. The missing marker's owner/effect/settlement is UNKNOWN;
do not infer that it is transient or remove it from the prepared plan. The refusal precedes stopped
receipt, successor preparation, remote reclosure, generation, authority and open. No completed repeat
or journal-backed successor acceptance is claimed. [Exact matrix/evidence](../releases/2026-12-02-recovery-proof.md).

1. **Package ready for a specific working decision: NOT READY**, solely for that reproduced boundary
   and its uncompleted root acceptance. Candidate source d4d243853647728e2b878be8a52d750d278c2e4e;
   private contents manifest0e1ff0089e0e4ce92e1cd579eed1f0d99e841e137b4867e6b88ec030353a8321.
   This is its own complete source/dependency closure, not renamed package1e9537db or an installed receipt.
   Applicable changed-source HA-native, phase0, readiness and full Linux gates now PASS; neither CI nor
   the unchanged accepted arming/27fa components replace the refused b7 root acceptance.
2. **Ready to stop after future delivery/pre-stop checks: NOT_RUN.** Future authorization must cover
   delivery → independent installed-byte/source/unit/UID verification → per-filesystem/resource and
   independent-management checks → read-only recovery preparation/preflight. Every failure must stop
   before SIGTERM; these production receipts do not already need to exist for packet preparation.
3. **Production support recovered: NOT_RUN.** Working OWNER/NL1 remains last-confirmed CLOSED after
   OOM/restart. No production delivery, stop, restart, authority, generation, open or capture ran.

After the marker contract is qualified, the final procedure must include exact journal configuration
and automatic source/unit/credential bindings (`--collector-publications`), clean retirement,
reclosure/drain/rollover/Resume, independent ticket/consumed/IPC/semantic checks and completed repeat.
Until then, do not execute the historical commands below on production. General Docker/HA-02
completion is not required for this bounded recovery, and future delivery receipts are not the
present technical blocker. OOM evidence is retained; memory-growth/host-pressure remain UNKNOWN;
no memory/CPU limit change or leak-fix claim.

## Historical candidate and refusal — not current instructions to deploy

## Historical reproduced pre-decision blocker — fixed by46449b25

Do not deliver/stop/apply this candidate on production. Effective b7 root qualification atf769cf44 /
c8774461 (same recovery source in26f95e6d) reached RECOVERY_SUCCESSOR_CHANGED after a proved
CLEAN_UNIT_EXIT. Resume.prepare legitimately adds the exact b7 baseline_transition/source_pins to
predecessor.absence; Recovery.apply currently compares it to the unaugmented stopped.json. The
independent diagnosis proves that this annotation is the sole difference. Original historical192
plan is untouched. No new generation/open/authority was issued; remote stayed CLOSED, consumed=null,
invalidated=false; accepted history and stopped store/job/cursor were independently unchanged.

This is a concrete source-contract defect, not an operator permission, capacity or memory-growth
blocker. Do not repair the failed operation by editing its proofs, stripping the annotation, changing
old plans or rerunning apply. A source fix must bind both the unchanged absence proof and the exact
permitted collector transition, then qualify a new operation. Subsequently test the live successor's
Recovery.observe `notifications.verify(anchor,current,[])` under automatic source evolution; that
boundary was not reached here and is neither certified sufficient nor declared defective.

Actual mandatory MANDATORY_BOUND_NO_ENVIRONMENT and production-shaped UID/GID were verified. Both
20-second timers completed once before preparation/stop. After support was stopped, bindings kept
publishing, while notification IPC invocations failed; those terminal failures are retained and are
not masked by a later success. Completed recovery repeat and successor automatic cycles are NOT_RUN.
Only one blocked job/nonempty message fixture was exercised; no known-public/terminal coverage is
attributed to it. [Exact evidence/matrix](../releases/2026-12-01-legacy-arming.md).

The procedure below is the checkable candidate interface, **not an approved executable production
packet** until this technical gate closes. Existing production inputs remain private locators; this
iteration did not freshly deliver or mutate them. The immutable e5 root result remains non-b7 only.

**CHECKABLE, NOT READY / NOT AUTHORIZED for production.** The actual root support-only sequence is
qualified on the separate e5 lab; effective b7 automatic semantic acceptance is still a technical gate.
Future production delivery/management/resource receipts are pre-stop conditions, not documents that
must already exist before submitting a ready packet for a specific decision. This packet does not require
completion of HA-02 or the Docker cold transition. It must not be used to call the completed panel01
Resume again. Its executable path is `scripts/control_ha_support_recovery.py`, distinct from normal
application preparation and from `Legacy.retired`/BOOT_CHANGED. No production recovery ran here.

## Historical three decision states — superseded by the current states above

1. **Ready to request the bounded delivery/recovery decision: NOT READY** until the effective b7
   automatic-cycle contract is qualified, including semantic readback/repeat. This is an engineering
   prerequisite, not a request for permission to bypass it.
2. **Ready to stop the selected support writer: NOT_RUN.** After a separately approved delivery,
   the commands below must produce exact installed-byte, UID-access, independent-management,
   per-filesystem/resource and live pre-stop receipts. Any refusal ends the sequence before `stop`.
3. **Support restored in production: NOT_RUN.** Only independent joint ticket/consumed/IPC/semantic
   acceptance of the new operation can establish it. Neither source/package contents nor preparation
   alone changes this state.

The host-profile/full-Docker transition/retention gates must not be used as substitute blockers for
this independent support-only decision. Its own interpreter, dependencies, b7 source and resource
contracts still need exact bindings; no Ubuntu VERSION gate is silently widened.

## Selected baseline and refusal

Last accepted OWNER root, selected from installed entry/authority, not directory age:
`/opt/family-connect-support/ha02-forward-20261127-panel01`.
Plan SHA256 `5eb719fb02428ca0198e53e9d2777837920f66894ea8099cc333c1b99b7b50db`;
accepted receipt `22ecf3da4ec96248f7a1170767ccbdbbfe5e721d68bab97dddbd91d48db162d6`;
opening receipt `c74698874221ddebcc03e6f1061ae87a025f7b0a42bfbd0cffbac275632d78c6`;
resume request `168bbf85e21cb71683427baa9a8211643f36a9a01cf59f399dc54310cee7c584`.
Support archive621009b8 and business identity remain unchanged. The original plan's collector
baseline192343eb remains historical; the effective selection is **owner-collectors-b7f4cbd2**.

Current accepted channel locator: that root's `mailbox-channel.json`; remote control:
`/opt/apps/family_connect/state-ha02/forward-support-20261127-panel01/control.json` on NL1.
The December1 bounded diagnosis proves OOM/SIGKILL11:58:34UTC, restart1/start11:58:40, new
process/challenge, consumed=null, CLOSED, invalidated=false, no reclosure seal. Normal observer
refuses OBSERVER_REMOTE_BINDING. These are retained observations, not a new normal acceptance.
Memory-growth cause/host-pressure cause remain UNKNOWN; CPU100% and768MiB limits are not changed.
No proof of failure of the whole VPN follows from this support admission refusal.

## Exact prospective inputs

Candidate source `e5e574e5e25d561b0fecddf82a036631b283202b`, package manifest
`801cb6b28c31ca1301dd67e1181b2faccf7e73c64879b07fb1f4b6bded9dc715`.
Private source/package/evidence locators are recorded in
`/mnt/data/fc-lab-storage-20261129/results/legacy-installed-after05a85b39` and
`/mnt/data/fc-lab-storage-20261129/results/legacy-installed-after05a85b39/package-e5e574e5`.
The retained copy was independently reverified; contents verification is not application qualification.
The immutable27fa installation receipt is not changed or reused as successor acceptance.

Prospective, currently **not deployed** paths:

- OWNER verified source capsule: `/opt/family-connect-support/ha02-recovery-e5e574e5`.
- NL1 equivalent capsule: `/opt/apps/family_connect/state-ha02/tools-recovery-e5e574e5`.
- NL1 root endpoint configuration: `/opt/apps/family_connect/state-ha02/legacy-recovery-20261201/endpoint.json`.
- OWNER endpoint channel: `/opt/family-connect-support/recovery-endpoint-20261201.json`.
- Recovery preparation/stop ledger: `/opt/family-connect-support/ha02-recovery-required-20261201`.
- New Resume root: `/opt/family-connect-support/ha02-forward-recovery-20261201`.
- New service participant: `/var/lib/family-connect-support/ha02-forward-recovery-20261201`.

Do not precreate the last three directories. Source capsules must be root-owned, exact-byte
verified, outside the editable checkout; service-readable files/directories must have explicit
0644/0755 delivery modes, not accidental umask0077 defaults. Do not copy rootless tar ownership.
Private JSON/keys stay0600; mailbox service directories/selected files use existing service GID
0750/0640. Full source/dependency closure is required; the endpoint's small bounded source table
is not a substitute for that closure. Control JSON must fit its existing16384-byte reader bound.

Endpoint configuration uses schema `fc-legacy-mailbox-v1`, `initial` equal to the exact remote
control locator above, its actual verified SHA256, a new `legacy-` plus32-hex namespace, and the
exact required delivered sources from `Endpoint.__init__`. No mutable checkout paths. The endpoint
channel copies the accepted channel's host/interpreter/local_uid and strict SSH pins, replacing only
entry with delivered `scripts/control_ha_legacy_mailbox.py` and plan with the new endpoint configuration.
No ticket, challenge, manifest, authority, consumed record or accepted history is edited.
Endpoint/configuration assembly and independent installed-byte verification remain a required
pre-window delivery receipt; this document is not such a receipt.

## Future commands — not executed on production

Run only after exact packet approval and verified source/endpoint delivery. `PY` is read from the
accepted plan's executable and independently verified against its retained executable hash; do not
guess an interpreter or install/update the OS. Use normal local authentication, no sudoers exception.

```sh
TOOLS=/opt/family-connect-support/ha02-recovery-e5e574e5
PREVIOUS=/opt/family-connect-support/ha02-forward-20261127-panel01
RECOVERY=/opt/family-connect-support/ha02-recovery-required-20261201
PY="$(python3 -c 'import json; print(json.load(open("/opt/family-connect-support/ha02-forward-20261127-panel01/plan.json"))["executable"])')"
cd "$TOOLS"
"$PY" -B -m scripts.control_ha_support_recovery prepare --root "$RECOVERY" \
  --previous "$PREVIOUS" --channel "$PREVIOUS/mailbox-channel.json" \
  --endpoint /opt/family-connect-support/recovery-endpoint-20261201.json \
  --successor /opt/family-connect-support/ha02-forward-recovery-20261201 \
  --participant /var/lib/family-connect-support/ha02-forward-recovery-20261201 \
  --collector-baseline owner-collectors-b7f4cbd2
"$PY" -B -m scripts.control_ha_support_recovery preflight --root "$RECOVERY"
```

Only RECOVERY_REQUIRED is expected. Preparation is private read-only observation of live support,
history, authority, store anchors/floors and exact durable remote binding. It must retain the original
normal refusal. Changed generation/identity/manifest/OWNER-plan, another process since preparation,
unknown remote state, missing history or changed mappings refuse; no ignore flag or normal proposal.
Do not call normal `owner_transition.prepare` or `resume.prepare` against live panel01.

After the separately approved support interruption:

```sh
"$PY" -B -m scripts.control_ha_support_recovery stop --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_recovery apply --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_recovery observe --root "$RECOVERY"
"$PY" -B -m scripts.control_ha_support_observe \
  --root /opt/family-connect-support/ha02-forward-recovery-20261201 \
  --mailbox-channel /opt/family-connect-support/ha02-forward-recovery-20261201/mailbox-channel.json \
  --collector-baseline owner-collectors-b7f4cbd2
```

`stop` binds the accepted PID through pidfd, records intent and sends SIGTERM once; it never calls
systemctl stop with a forced-kill fallback. It requires the accepted service's last PID/clean status,
empty service/control cgroup and service-account census via existing CLEAN_UNIT_EXIT evidence.
Absence of IPC or one PID census alone does not pass. It preserves UNKNOWN/pending marker groups.
If the signal reply is lost, the replacement controller inspects actual absence; it does not resend
the signal. Alive/unclean/unknown predecessor blocks `apply`; no generation request is sent.

After clean retirement, `apply` creates a new Resume plan on the same store/key/runtime mappings.
The actual root endpoint performs accepted rollover.prepare/activate: independent reclosure,
durable invalidation seal, in-process drain/work0, guarded closed generation advance and independent
readback. CLOSED alone cannot satisfy that sequence. Only then may Resume issue process-bound
authority and admit the new support process; old request/ticket is not transplanted.

Restoration requires independent authenticated IPC **and** exact new ticket/consumed request,
OPEN_LOCAL_ONLY support fence, actual accepted successor history, unchanged identity/archive/store
anchors, preserved jobs/payload/expiry/cursor/pins/revocations/floors/terminal states. The semantic
check cannot silently bless unexplained notification evolution: an unaccounted source event refuses.
No capture permission, business snapshot restore or full application acceptance is granted.

## Failure/replacement controller procedure

- Before stop intent: abandon only this unexecuted proposal; keep it and the original refusal.
- After stop intent with a live writer: UNKNOWN; inspect existing intent/actual clean-exit proof.
  No repeated signal, SIGKILL, altered deadline or forced old-process restart for PASS.
- Partial new Resume directory without a valid plan: RECOVERY_PREPARATION_UNKNOWN, preserve it.
  No regeneration over that directory. Diagnose and select a separate legitimate operation.
- Lost SSH reply: retain the operation. `apply` reconciles the deterministic generation through the
  endpoint's intent/advanced record and independent observation; no second advance/open.
- After reclosure/invalidation: the old generation cannot simply be reopened. After new authority,
  the old writer cannot be started from its old authority. Forward recovery only; no data rollback.
- Completed `apply`: read-only verification of the actual successor; never completed Resume.run.
- Startup/readback refusal after an effect: keep all terminal receipts; do not treat UNKNOWN as
  permission to replay. Maintain local console/strict SSH access; inspect root-owned receipts and
  service state before any separately approved next operation. No automatic Docker/VPN fallback.

## Impact, prerequisites, resources and remaining gates

Only support IPC/writer and the selected NL1 support link are interrupted. The mailbox process is
not restarted by rollover; non-support clients are not deliberately stopped. Existing panel containers,
PostgreSQL, publisher, host collectors, SSH, Docker/containerd, VPN clients and laptop user session
are not restarted or reconfigured. Panel support features can be temporarily unavailable/stale;
collectors retain their original cadence and may report admission refusal during recovery. This is
not a claim that every external client is unaffected by every failure; observe the selected link.
The last inventory177/3/174 remains scoped: no enrollment/deletion of174 inactive objects or MicroTrader.

Keep the current mounted store/runtime and credentials references available; validate source/interpreter
readability under support UID997/GID980 and mailbox UID996/GID982 before stopping. Keep recovery tools,
source package, direct root/local management and strict SSH credentials accessible independently of
application startup. No capture lease crosses operations. No safe/HA-key changes or new authentication policy.

Unchanged executable limits: stop wait30s without forced kill, SSH response20s, native mailbox probe5s,
rollover available-memory minimum256MiB and existing CPU100%/MemoryMax768MiB. These are refusal bounds,
not an end-to-end outage promise. Native isolated timings31.15s/611.73s and historical410.113/303.233s
are **not production RTO**. Real root support-only recovery passes on a non-b7 laboratory baseline;
mandatory b7 collector interaction and live memory-growth risk remain separate qualification/operational
gates. No memory leak is claimed fixed. The root run performs an actual mailbox process restart, not
a cold Docker transition or ordinary-boot application acceptance; it proves no historical OOM cause.

## Applied isolated qualification, not production authority

`root3-result.json` in the private evidence directory binds sourcee5e574e5 and manifest801cb6b2.
The installed endpoint is the delivered `scripts/control_ha_legacy_mailbox.py`, not the user fixture;
real GenerationControl, rollover.prepare/activate, root/system units and service UID999 are used.
The bounded root SSH transport drops a reply only **after** real generation advance and again after
real Resume opening. Two new controllers recover by observation; repeat leaves old/new receipts,
authority, generation, ticket/consumed and semantic message/job/cursor state unchanged. Four real
SSH negatives reject changed initial/source pins, unrelated lineage and malformed OWNER binding.
Live-predecessor `apply` refuses RECOVERY_STOP_REQUIRED before a remote effect. Preparation records
RECOVERY_REQUIRED with the original OBSERVER_REMOTE_BINDING, never fabricated normal acceptance.

Native recovery tests additionally cover changed durable identity/generation/manifest/OWNER-plan,
UNKNOWN remote state, a lost signal reply and controller death. Those are source0e/e5 unchanged-input
component proofs, not a claim that every negative was rerun on root. Root qualification retains the
two earlier distinct failed setup operations; neither was repaired/replayed into PASS. Full automatic
collectors, known-public/terminal notification evolution and independent application reader are not
attributed to this blocked-job root recovery fixture.

Support-only storage needs: exact delivered source closure, new immutable operation/source copies and
private semantic anchor/evidence, plus business growth. Pre-window measurement on the actual OWNER/NL1
filesystems and retained prior-operation references is still required; no number from the disposable VM
is substituted. No current+one-prior GC exists. The general Docker transition additionally remains blocked
by host-profile26.04 versus pinned26.04.1, management recovery, runtime retention/storage and full
successor application/ordinary-boot acceptance. These do not redefine support-only recovery as all HA-02.
