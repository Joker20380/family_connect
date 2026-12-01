# Dedicated legacy arming and effective b7 recovery — afterf79e00f9

Status: ROOT ARMING COMPONENT PASS atf769cf44; loaded-unit hardening PASS at26f95e6d;
effective b7 recovery FAIL at an exact proof-binding boundary. Full application/boot NOT_RUN.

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

## Exact qualification scopes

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
retroactively rebind the f769 root receipt to the later source. Source26f95e6d520ef501cf1eec0df94dbfff816b3f68
also ran its actual system_readback against the published root units from an independently checked
root-owned source closure outside the developer checkout. An actual unplanned systemd drop-in caused
LEGACY_ARM_SYSTEMD_PUBLICATION. The test drop-in was retained outside the unit directory; a fresh
read-only observation then passed. No application start occurred. This is not whole26 package arming.

Source26 dedicated candidate manifest1e9537db3731683ce339b86050a5c2f2283a1af32e1071e3a0df0b4733a31a34
is independently contents-verified at `/home/joker/.cache/fc-legacy-arming-package-26f95e6d`.
Its immutable contents receipt remains installation_qualified=false. No full installed successor
application acceptance or production package is asserted.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/legacy-arming-afterf79e00f9`.
The small root stand has its own2GiB disk/2GiB guest/4GiB RAM reserve/1GiB ancillary budget.
The first nonroot allocation failed despite filesystem space: tmpfs has a12829888-KiB per-user quota,
with12836839424 bytes already charged to UID1000. The independent root-owned lab allocation succeeds;
no quota, old reservation or protected leaf was changed. Original allocation/fixture refusals retained.

-27 addressed arming unit cases PASS: repeat, interrupted intent/each publication/staged/reload/
  completion, replacement controller, drift in package/source/config/manifest/preparation/mapping/unit/
  blueprint, partial bootstrap refusal, modelled new-boot bootstrap and unchanged-source guard.
-Initial/legacy/stage/reader/notification context101 PASS/1 explicit root prerequisite skip after the
  loaded-unit hardening. The skip is not counted as root qualification. Python3.14.4 local environment.
-Real root staging/arming/repeat PASS and same-boot bootstrap refusal PASS are separate from these
  unit tests. New-boot bootstrap progress is modelled in unit tests only; no actual reboot.
  The stand's initial VM startup is not an application cold-transition proof; it was never booted
  again after arming. Its final poweroff preserves the armed-but-not-application-accepted disk.

## Effective b7: retained technical refusal

The final independent fixture uses exact owner-collectors-b7f4cbd2 four-file hashes, real mandatory
gate/binding with MANDATORY_BOUND_NO_ENVIRONMENT, support997:980 and mailbox996:982. It obtains actual
Handoff/Resume history, seeds one synthetic message and one blocked notification job via the normal
owner ingestion path (cursor1), and starts systemd timers, not manual collector invocations. Timers
use the b7 scripts through a restricted SSH source, cadence20 seconds/AccuracySec1/TimeoutStartSec25.
This verifies the effective collector/gate interaction, not the complete installed system/user unit set.
The lab's accepted predecessor already records b7, following a genuine baseline→b7 Resume. It does
not fabricate a historical192 plan. Production's retained192/effective-b7 transition remains an
additional exact history binding for the eventual qualified recovery, not a rewritten old receipt.

Both collectors completed once before preparation/stop. Mailbox restart then happened before first
recovery preparation. Preparation/preflight correctly returned RECOVERY_REQUIRED; apply with the old
writer alive refused RECOVERY_STOP_REQUIRED. Clean stop produced genuine CLEAN_UNIT_EXIT. The first
post-stop apply refused RECOVERY_SUCCESSOR_CHANGED before remote reclosure/generation/new authority.
The immutable successor predecessor proof differs from stopped.json only by the exact b7
baseline_transition annotation added by Resume.prepare. All core absence fields and actual source
pins match. Independent readback verified unchanged old accepted history, same CLOSED/uninvalidated/
consumed=null remote ticket, no successor authority/open/complete, and unchanged stopped semantics.

This failure was not rerun. Failed root is `/root/root-endpoint-b7-fixed/recovery` in the preserved lab;
successor `/opt/family-connect-support/root-b7-fixed-recovered` is an incomplete preparation, not
accepted authority. Its predecessor is `/opt/family-connect-support/root-b7-fixed-first-resume`.
While support remained stopped,20 further binding invocations succeeded and19 notification IPC
invocations failed. Those failures remain in journals, not hidden by recovery/repeat. Timers were
then stopped and the owned VM powered off normally; disk/reservation and original records retained.
No collector deadline/cadence or runtime memory/CPU limit was changed.

Recovery.observe with a live successor was NOT_RUN, so its empty-publication semantic contract is
not certified sufficient and no source-evolution defect is assumed. The independent [] check on the
unchanged stopped store passed only that narrow case. Known-public/terminal job evolution, fresh/
expired pending branches and completed recovery repeat are not newly claimed. Existing receipts
retain their original scope. Original setup refusals (UID collision, binding encoding, root projection
ownership, and MAILBOX_APPLICATION_PIN in a different failed operation) are retained, not rewritten.

Evidence: `b7-fixed.log`, `b7-refusal-readback.log`, corrected `b7-shape-and-timeline-corrected.log`,
`final-root-readback.private.tar.gz` SHA256
`c107aa0f98af739df2f440962c86fce529d7662560122d75e48a2faf6794090e` in the private evidence directory.
The first diagnostic used a wrong job prefix and reported zero; its unmodified log is retained, and
the corrected diagnostic imports the actual subscription-job prefix and reports one blocked job.
The archive holds exact operation/source/publication/store evidence and must not enter Git or CI.

## Result matrix

| Boundary | Implemented / actually run | Result and limit |
| --- | --- | --- |
| Dedicated staged→armed→bootstrap | f769/c877 root stage/arm/repeat and same-boot refusal;26 loaded-unit guard actual root test;27 unit cases | PASS component. Complete stage, durable records, no writer startup; actual new-boot bootstrap NOT_RUN |
| Effective b7 support-only | f769 delivered recovery + exact b7 source; real root/systemd/SSH/UID997:980 and996:982 | FAIL RECOVERY_SUCCESSOR_CHANGED after clean retirement, before new remote effect |
| Support-only packet decision | Candidate commands/anchors and three states documented | NOT READY due reproduced proof-contract defect; production pre-stop delivery/resource checks NOT_RUN, not falsely required to preexist |
| Automatic collectors/full reader | Both automatic timers ran before prepare/stop; post-stop failures retained | PARTIAL. Successor cycles/repeat, full PostgreSQL/console/publisher/network/notification reader NOT_RUN |
| Actual cold/ordinary boot | Strict BOOT_CHANGED unchanged; no genuine new boot performed | NOT_RUN; do not substitute CLEAN_UNIT_EXIT or modelled tests |
| Successor package/CI |26 manifest1e9537db contents verified; final test-sourceaa32 mandatory CI PASS with exact HA26/publisherdae5 reuse | Package contents PASS, installed full application NOT_RUN; no package rebinding to aa32 |
| Capacity/placement | Small root lab budget PASS; durable full scenario absent; three named old leaves measured | Full gate FAIL; concrete12GiB ext4 placement below, no archive/unlink/reservation change |

## Historical26 changed-source CI

At26f95e6d: Linux control46754127733 SUCCESS, all actual render/interaction, paired build,
extracted-outside-checkout and extracted GTK/digest steps SUCCESS (not skipped). Full pytest
coverage_pass=true, failure/error IDs empty, separate standard/root/snapshot314/native314 contexts
complete. Full uploaded log and all three artifacts retained with API SHA256 verification.
HA-native46754127536 SUCCESS:362 native +28 preparation +36 legacy process/SSH tests, zero skips.
Initial46754127538 SUCCESS all9 jobs, exact-source/completeness checks succeeded; metadata/digests
retained for its9 remote artifacts. Readiness46754127555 SUCCESS. Phase046754127740 tests/Cargo PASS,
but its Docker build FAILS one existing observer test; provision/failover/auth/offline/revocation were
skipped, cleanup succeeded. No all-CI claim at26. The f769 Linux run was cancelled by the substantive26 source
push, not reported as PASS. The original e5 accepted scopes and historical refusals are unchanged.

### New exact CI failure and test correction

Original artifact15545807950 SHA11252c49077adb9d56cf41c79d246d53f8a42741168803d411fe16fecad52316
and raw job/step metadata retained. `test_observer_export_uses_remaining_application_deadline` expected
the exact primary ValueError using an anchored pytest regex. In this execution the primary error was
indeed READER_APPLICATION_DEADLINE, but an already-expired export also attached the intended bounded
diagnostic note. Pytest matches exception notes too; the anchored match incorrectly rejected it.
The recorded application.feed.after lock elapsed407ms, crossing the original150ms application bound.
No claim is made about why this runner was delayed or about historical FD44/45.

A forced primary-deadline-before-export reproduction fails the original assertion. One preliminary
diagnostic plugin had a missing keyword-argument parameter and failed TypeError; that log is retained
separately, not used as the reproduction. The exact corrected reproduction and original CI log agree.
Only the test changes: exact error.args equality, the same150ms deadline and800ms elapsed assertion,
separate diagnostic-note shape/size checks, and an added forced primary-deadline case. Runtime code,
locks, cleanup, timer cadence and rejection guards are untouched. Observer+arming context57 PASS,
no skips. The failed26 workflow is not rerun; the substantive test correction has its own new-source
CI result below. No old installed acceptance or historical FD diagnosis is rewritten.

## Final applicable CI ataa32c582

Exact test-source `aa32c5825d84d86daac975a80403fdacde6a10c3`; runtime remains26f95e6d, package1e9537db
retains its own source binding. All four selected workflows finished attempt1 SUCCESS:

- Linux46759254382: full suite10461 PASS/1024 skips/724 deselected/7 subtests, root258 PASS,
  snapshot31498 PASS, native314210 PASS/158 skips; coverage_pass=true, failure/error IDs empty.
  Render/interaction, paired build, extracted-outside-checkout and extracted GTK/digest all SUCCESS.
  Preview manifest35 file hashes independently checked; legacy artifact remains six files.
- Initial46759254119: all9 jobs SUCCESS with exact-source/completeness checks. Core artifact verifies
 134 PASS/zero skips, including both deadline cases. Other8 artifact IDs/digests and successful
  completeness steps retained; their ZIPs remain remote, no unsupported aggregate XML count claim.
- Phase046759257195: both jobs SUCCESS. Full tests have the same10461/258/98/210 PASS contexts,
  with recorded skips and coverage PASS; Cargo succeeds. Docker build, provision, failover, auth,
  offline, revocation and cleanup all actually SUCCESS, not skipped. BuildKit clipping is not used
  to infer an independent internal Docker pytest count.
- Readiness46759253891 SUCCESS. No runtime source, host configuration or production state changed
  to obtain these results; no failed operation/workflow was simply repeated for PASS.

HA-native26 run46754127536 retains362+28+36 PASS/zero skips;338 exact scoped inputs are unchanged at
aa32, with an additional whole-tree diff guard showing only docs and the Initial observer test changed.
Publisherdae5 run46710236830 retains its accepted component result over25 exact unchanged inputs.
Both are NOT_RUN ataa32, not relabelled new tests. Scoped reuse receipt
`component-reuse-aa32-complete.json` SHA083377c5b9c1e44b302f31e2702905bcae1fa55c606b57068e63fd62836cc61d.

Final private `final-ci-aa32-summary.json` SHA256
`772cb0b39244873c4ed451842591748b9f8609d1c184b96678b853cc6c905f74` records exact jobs/steps/artifacts,
local retention versus remote-only artifacts and limits. Complete uploaded pytest logs are retained;
no claim of complete raw runner job-log retention. The component evidence index covers25 selected
files/archives/budgets, SHA`a24c4dfd79aee9d4d712cfb205380d7a01515b316c97704165fd471c4252be8d`.
Both indexes live under the private evidence directory above, outside Git/CI. All original failures
remain; CI success does not resolve the independently reproduced b7 recovery refusal.

Support-only packet readiness must distinguish ready for a decision, ready to stop after future
delivery/preflight, and actually recovered. Production delivery receipts cannot already exist for an
unexecuted authorized sequence. A remaining b7 semantic gap must instead be qualified or reproduced.
OOM evidence remains; memory growth/host pressure UNKNOWN, no memory/CPU/OS changes.

27fa installed remains DONE. Working support admission remains CLOSED, no production effects.
HA-02, kit, custody, source-host-free restore and onboarding remain open.

## Concrete placement, not an all-disk audit

Fresh per-filesystem available bytes at22:01:39UTC: `/tmp`1434488832, LinuxData1469669376,
root1926422528. These are not additive. `/tmp` is tmpfs with user quota; its allocation also consumes
RAM/swap. The successful new root stand retains its own2GiB reservation and2GiB guest allocation;
the earlier5/2/2GiB leaves remain unchanged and stopped. No allocation was reduced or unlinked.

Only those three named old leaves were read through zstd1, then decompressed in a pipe and compared
against their complete original SHA256 and logical size. Exact compressed stream sizes:

| Leaf | Retained allocation | Lossless stream bytes |
| --- | ---: | ---: |
| `/tmp/fc-legacy-root-after05a85b39/candidate.qcow2` |5368709120|1077497144|
| `/tmp/fc-legacy-root-component2/candidate.qcow2` |2147483648|416846931|
| `/tmp/fc-legacy-root-component3/candidate.qcow2` |2147483648|417764352|

All three have only the same read-only clean base as their observed backing chain; no current QEMU
command references these leaves. This is bounded ownership/consumer evidence, not a global proof
that arbitrary undiscovered files cannot reference them. Records, keys, receipts and failed operations
are still needed for evidence; stopped does not mean disposable. No archive file was written.
Restoration requires the exact recorded bytes/base SHA plus reinstatement of the original allocation,
not merely decompression into a smaller reservation. Total measured archive bytes1912108427.

**One durable full-application target proposal:** a separate ext4 filesystem of at least12GiB mounted
at `/mnt/fc-lab-legacy-app`. It is not currently present. Require at least11575784843 available bytes
on that single mount:8589934592 for the selected full scenario (5GiB leaf,2GiB staging/runtime,
1GiB evidence/business growth),1912108427 for an optional explicitly approved archive of the three
owned leaves, and1GiB extra reserve. The clean base remains at its existing pinned read-only locator.
Existing root/LinuxData cannot provide that durable capacity; archiving tmpfs leaves does not create
LinuxData space. Optional leaf archival is a separate decision and is not required to manufacture
a PASS now. There is no hidden GC or protected27fa/6f consumer change.

After the source/package/CI and whole-application input gates, validate the actual mount and quota,
recalculate memory with retained tmpfs pages and guest RAM, and only then admit the full run. The
proposed mount/capacity check must reject an ordinary directory that falls back to root/LinuxData.
Private `capacity-placement.json` and `owned-leaf-archive-measure.json` retain the numbers, chain,
roundtrip hashes and limits. Actual legacy cold/ordinary boot remains NOT_RUN.
