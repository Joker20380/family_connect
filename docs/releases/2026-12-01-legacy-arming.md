# Dedicated legacy arming and effective b7 recovery — afterf79e00f9

Status: ROOT ARMING COMPONENT PASS atf769cf44; b7 and full application qualification incomplete.

## Implemented boundary

`control/application_legacy_arm.py` is a separate installed-only entrypoint. Initial continues to refuse
`INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED`. It verifies delivery/source closure, immutable stage
completion, preparation, configuration, manifest, mappings and rendered unit bytes before publication.
The stage now pins the cold blueprint and explicitly requires the contract path actually embedded in
the runtime prepare unit. This prevents declaring one contract while bootstrapping another.

Intent is durable at `runtime/application-arming/arming-intent.json`. Units and legacy Docker drop-ins
are published atomically without overwriting conflicting bytes; directories/files use explicit modes.
Only the application next-boot wanted-by link is enabled. No start/restart/authority/open is performed.
File readback and loaded systemd fragment/NeedDaemonReload checks precede immutable completion.
Replacement controllers reconcile actual bytes and the same intent; completed repeat does not reload
or republish. Bootstrap refuses partial arming and requires a different boot before backend validation.
The strict later `Legacy.retired` BOOT_CHANGED proof is unchanged.

Future installed command (not executed on production):

```sh
/opt/basic-python/bin/python -I -B /opt/fc-legacy-source/control/application_legacy_arm.py \
  --contract /etc/fc-installed/application.json --inputs /etc/fc-installed/inputs.json \
  --manifest /etc/fc-installed/manifest.json
```

## Qualification in progress

Real root-installed component: sourcef769cf44a1d3782d0df8c40299beece299ef431b, dedicated manifest
c877446135416071f3f16bc914cc823fcc5642e7819685293cea5c9bb9062f98. Genuine accepted Resume history,
production-shaped support UID997/GID980 and mailbox UID996/GID982, real isolated PostgreSQL17 initdb
from the packaged image (not started), actual stage/declaration/arming publication and completed repeat.
Same-boot bootstrap refuses INSTALLED_BOOTSTRAP_ARMED_BOOT and leaves the support PID unchanged;
application/runtime units remain inactive. Console/publisher acceptance inputs are not provisioned:
this intentionally limited declaration must never be treated as full application acceptance.

Post-review source hardening additionally requires loaded systemd units with no unplanned drop-ins;
reload/readback now precedes next-boot enablement. Bootstrap rechecks those properties. Two additional
regressions prove a parse error/foreign drop-in leaves enablement and completion absent. This does not
retroactively rebind the f769 root receipt to the later source.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/legacy-arming-afterf79e00f9`.
The small root stand has its own2GiB disk/2GiB guest/4GiB RAM reserve/1GiB ancillary budget.
The first nonroot allocation failed despite filesystem space: tmpfs has a12829888-KiB per-user quota,
with12836839424 bytes already charged to UID1000. The independent root-owned lab allocation succeeds;
no quota, old reservation or protected leaf was changed. Original allocation/fixture refusals retained.

-25 addressed arming unit cases PASS: repeat, interrupted intent/each publication/staged/reload/
  completion, replacement controller, drift in package/source/config/manifest/preparation/mapping/unit/
  blueprint, partial bootstrap refusal, modelled new-boot bootstrap and unchanged-source guard.
-Initial/legacy/stage/reader/notification context90 PASS/1 explicit root prerequisite skip before
  adding9 staged-file drift cases. This is not root-installed or actual reboot evidence.
-Effective b7 automatic recovery, installed arming and full application reader NOT_RUN at this source
  checkpoint. Package and changed-source CI not yet accepted. Original e5 delivery/root recovery and
  closed Linux/Initial/phase0/readiness/HA scoped evidence remain unchanged.

Support-only packet readiness must distinguish ready for a decision, ready to stop after future
delivery/preflight, and actually recovered. Production delivery receipts cannot already exist for an
unexecuted authorized sequence. A remaining b7 semantic gap must instead be qualified or reproduced.
OOM evidence remains; memory growth/host pressure UNKNOWN, no memory/CPU/OS changes.

27fa installed remains DONE. Working support admission remains CLOSED, no production effects.
HA-02, kit, custody, source-host-free restore and onboarding remain open.
