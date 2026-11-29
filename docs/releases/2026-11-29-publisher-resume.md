# FC publisher continuation — 29 November 2026

## Current continuation after0299a55a — offline package capacity gate

Accepted dd50 VM continuation/ordinary boot below remains unchanged. The next software-package pass
verifies current177/3/174 and existing selected image closures, but refuses new allocation:8388608000
bytes required versus2676584448 available. The exact54-file/1201872896-byte generated duplicate batch
is prepared, not deleted: local sudo authentication did not complete, no delayed helper remains.
Even nominal reclamation leaves4510150656 bytes missing. No package/contents-verification/offline-install
PASS is claimed. [Current A/B/C draft, capacity stages and local command](2026-11-29-fc-offline-payload.md).

## Accepted VM successor aftercac11d92 — unchanged dd50f537 source

One new isolated attempt completes the requested scenario. Application/native source remains
`dd50f5377727172b6da5cd1bffef43b808ffceb4`; no publisher command/image/spec/mount/Healthcheck change,
deadline extension, phase-selected retry or repeated unchanged CI is used. The already accepted
45s observation /15s freshness /10s I/O /55s application /60s SSH contract is unchanged.

### Finite capacity repair and preflight

Normal local sudo authentication runs one bounded batch on LinuxData. Root observation finds no IDE/build
process or open/mapped consumer of the selected files, and no current or stopped Docker mount consumer.
Only generated JetBrains VFS/index files and regular single-linked Go compiled archives (`!<arch>` format,
with the cache README identifying reproducible build storage) are removed. No general cache/prune command.
Exact paths, inode/hash/size, authorization, process scan and preserved-file list are in the private manifest.

Paths relative to the LinuxData user home:

| Selected files only | Files | Allocated bytes removed |
| --- | ---: | ---: |
| `.cache/JetBrains/PyCharm2025.3/index` |1592|71942144|
| `.cache/JetBrains/PyCharm2025.3/caches` |8|164634624|
| `.cache/JetBrains/PyCharm2026.2/index` |1618|169783296|
| `.cache/JetBrains/PyCharm2026.2/caches` |8|164634624|
| `PycharmProjects/.fc-xhttp-build/cache`, ordinary archive entries only |679|399740928|
| `.cache/go-build`, ordinary archive entries only |301|153731072|
| **Finite executed batch** |**4206**|**1124466688**|

8391 other files/symlinks independently match before-state: LocalHistory, plugins/models, source/results,
non-archive cache entries and all unselected content remain. APKs, capsules, recovery-locator JNI copies,
ambiguous builds/emulators, protected disks/reservations, business data and174 inactive objects are untouched.
Manifest SHA256`ace5b2dd3a042f63da21d44e419c46ed5bd40a4f3e911a36447341f15c67e643`.

| LinuxData / guest observation | Bytes |
| --- | ---: |
| Host immediately before deletion |6936358912|
| Host after deletion/readback |8057307136|
| **Actual filesystem free-space gain** |**1120948224**|
| Fresh host preflight available / required |8057266176 /7583301632|
| Frozen backing guest available / required |5641080832 /5100273664|
| Host after reservation and seed |2688032768|
| Host at final disk/evidence preservation |2685423616|

Free-space gain is measured separately from removed allocation; private receipts themselves consume
space. The ext4 mount/UUID is verified, not inferred from the directory name. Free inodes exceed19million.
No cross-filesystem capacity summation or fallback write under an unmounted `/mnt/data` occurs.

The prior finite plan is used unchanged:5GiB overlay5368709120 +2GiB preparation reserve2147483648
+64MiB outside allowance67108864 =7583301632 bytes. The full keep-size allocation is checked before
launch. Existing source/image capsules are read in place; no duplicate full disk or offline export is
created. Full backing SHA256 is verified before and after the run. QMP confirms both backing nodes read-only;
QEMU RLIMIT_FSIZE remains5GiB, RLIMIT_CORE=0, with stop-on-write-error. Growth/reserve checks remain active.

### Actual operations and independent acceptance

Private operation root:
`/mnt/data/fc-lab-storage-20261129/operations/publisher-cadence-dd50f537`.
New source/home/coordinator bindings are installed only in this new disposable overlay. Bootstrap disables
the old lab runtime, arms the new pinned coordinator, then shuts down. The qualification boot executes the
first four phases and stops at the durable publisher pre-create crashpoint; a replacement controller fences
the old dispatch. Ordinary reboot is issued only after the first full independent acceptance and normal
cycle checks. Nothing manually starts or repairs the application after that reboot.

| Gate | Result |
| --- | --- |
| Same-boot operation |`aeec7a6c9c1be5626e53000811187192`, boot`018c8645-95d8-4d93-b7b3-be783b73eefc` |
| Four pre-interruption complete receipts | Byte-identical after replacement |
| PG/console/support same boot | IDs/config/mappings/StartedAt preserved; support authority, process binding and mailbox generation match accepted support receipt |
| Publisher each boot | Exactly1 create,1 second-network connect,1 start;0 restarts; exactly3 FC containers |
| Network-before-start proof | Ordered durable admission/response records plus pinned start precondition requiring both networks; independent final network/spec/mapping checks |
| Independent application reader | PASS on first invocation in each boot; two advancing current-process samples, no timestamp/complete-receipt substitution |
| Other application state | PG seed and empty synthetic queue; native SQLite/aliases and encrypted synthetic business marker preserved; IPC, login and existing pages pass |
| Normal phase | New successful automatic bindings/notifications service invocations versus recorded baseline, enabled waiting timers in both boots |
| Ordinary-boot operation |`2c64c68ecf9095d177f1e8e2ae40e8a8`, boot`ef0e2b97-24ba-4781-b0dd-394ae611deec` |
| Boot transition | New runtime, operation, authority and mailbox generation; previous runtime absent from process list; seven persistent filesystem identities/data preserved |
| First-operation history | All6 complete receipts retain exact hashes after ordinary boot |
| Isolation | Two accepted bridges and127.0.0.1:8765→console:8000; no inactive-object enrollment or inherited capture lease |

The separate scenario reader checks live-reader outputs, original receipts, ordered journals in both
operation archives, source validation, identities and cross-boot preservation. This proves the selected
pre-dispatch interruption/resume scenario; other crash windows retain their earlier native qualification,
not a claim that each was repeated in this VM. The synthetic queue is empty: no real-message delivery or
nonempty-queue deduplication acceptance is implied.

### Successful timing and storage measurements

| Measurement | Result |
| --- | ---: |
| Interruption request → full independent application acceptance |113.473881s|
| Ordinary reboot request → full independent application acceptance |169.631979s|
| New kernel boot → full independent application acceptance |151.588123s|
| Independent reader, same-boot / following-boot |18.977742 /18.115953s|
| First / second runtime generation allocation |1734606848 /1734553600 bytes|
| Sampled peak overlay allocated / final allocated |5368766464 /5368766464 bytes|
| Final apparent overlay length |2056519680 bytes|
| Minimum sampled host available |2687381504 bytes|
| Minimum sampled guest available |3739529216 bytes|

137 observations run throughout qualification; maximum observed interval is5.008s including SSH/boot
gaps. These are sampled minima/peaks, not an assertion of continuous guest telemetry. The allocation
includes the retained preallocation beyond EOF; it is not discarded after acceptance.57344 allocation
bytes beyond the nominal cap are covered by the outside allowance. Additional stage/operation allocation
at preservation is8097792 bytes, below64MiB; index receipts add only small metadata. The2GiB host and512MiB
guest reserves remain satisfied, and both generations stay below their2GiB allowances. No ENOSPC/EFBIG,
storage-stop, primary failure or cleanup error occurs. These measured successful intervals are distinct
from coordinator completion and from every earlier failed recovery timing; they are not a fleet SLA.

### Preservation and next gate

The VM shuts down normally; no next attempt is launched. Read-only QCOW2 check passes. The preserved
dependent overlay SHA256 is`ea8a212508ce58a4e5766a6c6812fd2fa33d9e149e38f3b5429c58f276373444`.
Absolute backing remains`/home/joker/.cache/fc-only-package-vm-20261128/guest.qcow2`, full hash unchanged:
`289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375`.
Its identity/mtime and all older accepted/failed disks, pins, UNKNOWN and receipts are preserved. The old
adbf4a0a independent refusal, absent failed.json and unattempted next boot are not revised. Original
Docker admission failure and successful retry remain separate, with first cause still unestablished.

Private evidence:`/mnt/data/fc-lab-storage-20261129/results/publisher-vm-dd50-20261129`.
Finite70-file/8832383-byte index SHA256
`6af1293b24b30aa0f1cfc440bc20848d510e6d9e31476aed3a4b542c5fab8630`; separate index reader SHA256
`49a87ccea048102611773f4ceaba575f14cba6081a00288f9dd66b44bb0d8593`.
Scenario reader SHA256`760e1f273c946acf5e4d04a23a063df9b422d712de8a49d1f94cd63699391640`.
The index references disk preservation hashes rather than embedding the chain. Raw configuration, keys,
private logs/receipts and disks remain outside Git. Only sanitized documentation changes in the feature
checkpoint; accepted dd50f537 source/native CI5/5 is reused without manually repeating unchanged suites.

Production before/after remains177 objects/3 healthy FC/174 inactive, with exact IDs/images/config,
normalized mappings, StartedAt and restart counts unchanged. Common Docker, working host services,
vault, HA key, public B and main are untouched. This closes **FC-only VM continuation and ordinary-boot
acceptance for this exact scenario**. It does not close production installation or general fleet recovery.

**Single NEXT:** complete the pinned FC-only offline installation payload and independent contents/offline
qualification, with a separate export/packing capacity preflight. This successful lab still depends on its
backing and on existing capsules; it is not a self-contained installation package or transferable backup.
Production impact/installation, coherent encrypted fleet kit, custody, linked resume, source-host-free
restore, HA-02 and onboarding keep their own gates. The mandatory result remains: «Подготовил VPS →
указал IP, доступ и роли → запустил ввод → получил проверенный активный узел».

## Accepted source/native observation contract — dd50f537

The owner authorizes correction of the phase-dependent15s observation window, not hidden extension
or a change to the production publisher. Source`dd50f5377727172b6da5cd1bffef43b808ffceb4`
separates these bounds; this is source/native acceptance, not a new VM/application PASS:

| Bound | Contract |
| --- | --- |
| Independent observation |45s from invocation, including container/image/network identity prechecks; clipped to the application's remaining budget |
| Accepted second-sample age |15s, unchanged; two independent samples and forward progression are still mandatory |
| Publisher I/O |10s maximum, additionally clipped to the absolute deadline; the whole two-inspect process sample also shares this cap |
| Whole independent application |55s absolute, including source/mapping checks, cycle, SQL/IPC/login/pages/timers; no renewal per call |
| Host SSH envelope |60s, unchanged;5s transport/exit margin, not more observation time |

The committed VM harness and the retained private `vm-session.py` both used60s. This successor does
not edit the historical private harness or its receipts. HTTP, subprocess and SQLite waits in the new
reader receive the remaining budget, with an outer Linux deadline guard; Docker API requests use an
absolute guard in addition to socket timeouts so slow/trickled responses cannot renew the budget.
If earlier checks consume time, a cycle gets less than45s; if no time remains, it refuses rather than
starting a new window.45s is a bounded acceptance criterion, not proof that publish work has a global
16–19s maximum. An existing fresh first marker is not progress. The second must advance, belong to
the current run, be nonregressing/not in the future and remain at most15s old.

Dynamic evidence records the selected bounds, absolute deadline, start/end/elapsed, process-bound
samples and concrete refusal. Immutable operation result fields remain unchanged. Primary errors
survive a diagnostic-write error. The old adbf4a0a coordinator/normal completion, four preserved
receipts and single publisher effects remain separate from its failed independent acceptance.
Its source pins, absence of failed.json, unattempted following boot and unknown successful end-to-end
budget are not changed by this successor. Diagnostic advancement never changes that failed acceptance.

### Focused and real Engine acceptance

114 focused tests PASS, including virtual16/19s cycles starting immediately after, midway through and
just before an update. The old15s window reproducibly refuses the adverse phase; the explicit45s window
accepts progression. Separate cases retain15s freshness, stalls, updates after the global deadline,
truncate/write, regression/invalid timestamps, late I/O and precheck time charged to the same budget.
One late blocking result cannot become PASS. Primary diagnostic failures are preserved.

The local exact Engine29.1.3 fixture completes in175.006913s. This is fixture duration, not application
recovery time. A synthetic command-like6/9s operation writes the numerical marker only after completion,
then sleep10. A host-visible synchronization marker starts both reader processes within0.5s of the
same observed update; each independently reads that first marker and the next marker from actual tmpfs.
This is controlled adverse phase, not a random sleep or delayed formal timer. No production publisher
command, image, mounts, Healthcheck or sleep changes. The queue is empty and synthetic.

| Exact scenario | Local adapter / independent | Native CI adapter / independent | Result |
| --- | --- | --- | --- |
|6s work + sleep10 |16.033 /16.032s |16.029 /16.029s | Two fresh advancing samples, PASS |
|9s work + sleep10 |19.013 /19.012s |19.040 /19.040s | Two fresh advancing samples, PASS |
|9s mode, next update withheld |45.009 /45.009s |45.002 /45.002s | Both refuse `PUBLISHER_CYCLE_NOT_ADVANCING_DEADLINE` |

Eight accelerated lifecycle/fencing cases remain bounded protocol checks, not cadence maximum claims.
Eighteen fault observations, archive404/cp refusal on the same real tmpfs process, stable complete
results after subsequent cycles, unchanged StartedAt/zero restarts, single create/connect/start and
arbitrary-exec denial remain verified. Separate readers check local and CI evidence, distinct observer
PIDs, phase markers, source hashes, samples and cleanup. No native workflow timeout was increased.

### Exact-source CI and preservation

All on`dd50f5377727172b6da5cd1bffef43b808ffceb4`:

| Workflow | Run | Result / retained artifact |
| --- | --- | --- |
| phase0 |46273784728 | SUCCESS; full-suite15315886966 |
| Linux control preview |46273784792 | SUCCESS; full-suite15315534384 |
| Readiness wire contract |46273784735 | SUCCESS; not a full Android/B rerun |
| Publisher finite resume |46273784771 | SUCCESS;15315661152 |
| Docker executor admission |46273784747 | SUCCESS after one failed-job retry;15315766305 |

The first Docker admission job141380322618 failed with a retained `CalledProcessError` after preparation
of that separate synthetic domain fixture. Artifact15315770074 and available log remain; the exact child
exception is not established from them. Do not label it a proven unrelated/flaky defect. Only the failed
job was retried on unchanged source; original failure is not replaced by the successful retry.

Retained artifact SHA256:

- Native15315661152:`d6d3f28447aaf9b918ea161e67a5328af45fcf4f4ac702e76fc39c280063f216`.
- phase015315886966:`d40644443a2c06a3dc09c1fbc5c8e6f4e0349af308246a50a3cbcfe4bdbb7b88`.
- Linux15315534384:`9f959fc2344818d70c5020a98b895b8254951db64275921a893a74e511887515`.
- Original admission failure15315770074:`b5ac5cdca8f9056acd9008b6b6075bf5a86ef63d3eb6d1ff87e4dd96fb0b38c0`.
- Admission retry15315766305:`bcf787f38593c1ce0e95f05309c48274207be1c98816cce4312121daeb27d34d`.

Separate full-suite readers verify source, completed pipeline, coverage, empty failure/error IDs and
successful standard11004/root258/snapshot31498/native314368 contexts. Private evidence root:
`/mnt/data/fc-lab-storage-20261129/results/publisher-cadence-20261129`.
Finite index155 files/7736536 bytes SHA256
`b893598f8a260f45959fa0a63958b8938fe4ac1a86bb3552e6b247e41fe2e2a5`, independent reader SHA256
`749e75767cf196c4344c833da673d037b973a5444d2d1af85fc5d81b142ffad2`.
This index covers selected receipts/source capsule/artifacts and prior index links, not full runtime
stores, VM payloads, coherent data capture or backup. No prior operation/source/receipt is repinned.

Production before/after is exactly177 objects/3 healthy active FC/174 inactive, with IDs, full config,
normalized mappings, StartedAt and restart counts unchanged. Only the fixture's two unused DOWN bridges
were torn down after exact creation ID/MAC/ifindex/no-ports/common-consumer checks; no storage cleanup,
production network/container change, reboot or migration. Vault, HA key and public B remain untouched.

### One next-operation storage plan — not launched

The finite plan is`next-vm-plan.private.json`, SHA256
`511f2b773ac4ee81abb5b3d8d80636dd8724cfdc895e92a8906411873b5001da`, with separate readback.
Target is`/mnt/data/fc-lab-storage-20261129/operations/publisher-cadence-dd50f537`; it does not yet exist.
Mount guard remains LinuxData ext4 UUID`555f6113-dfe5-4df8-9ce4-7ea92be8c1b3` via`next-lab.env`.

One explicitly dependent QCOW2 overlay uses the unchanged absolute read-only backing
`/home/joker/.cache/fc-only-package-vm-20261128/guest.qcow2`, freshly rehashed as
`289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375`, with unchanged dev/inode/mtime.
Both backing nodes must be read-only in QMP. It is not an autonomous transferable disk; a transfer
requires the full chain and dependencies. Existing accepted/failed disks and reservations stay intact.

| Next-operation capacity | Bytes / basis |
| --- | --- |
| Two new runtime generations |4294967296;2GiB each versus one measured1734574080-byte generation |
| Other changed guest blocks |536870912; source below8MiB, synthetic persistent state, logs/ext4 journal and metadata |
| QCOW allocation/rounding margin |536870912 |
| Bounded overlay reservation |5368709120;5GiB, not the old3.75GiB cap |
| Host preparation reserve |2147483648; not business-storage reserve |
| Additional outside-host allowance |67108864; seed and bounded evidence/logs |
| Host total |7583301632 |
| Measured LinuxData available after source capsule |6938431488; **preflight FAIL, deficit644870144** |
| Frozen guest available / required |5641080832 /5100273664; arithmetic PASS |

Guest arithmetic is tied to this exact rehashed backing and its saved superblock, not a different guest
snapshot. It budgets two2GiB generations,256MiB other guest growth and512MiB guest reserve. The host's
512MiB changed-block allowance is more conservative than net guest growth, not extra guest free space.
The two-generation peak is still unmeasured; this is a conservative capped test proposal, not a proven
global growth maximum. Full keep-size reservation, actual allocated-block verification, existing QEMU
RLIMIT_FSIZE=cap/RLIMIT_CORE=0, per-generation allowance checks and retained failure on ENOSPC/EFBIG are
mandatory. No cap/reserve may be silently relaxed to launch. A fresh mount/free/inode check must pass.

The106-file exact-source capsule is already saved and verified against Git objects, reused in place;
existing image/runtime archives are not counted again as new host copies. No offline export/packing
is part of this scenario or claimed covered. Evidence sealing leaves6938419200 bytes free; plan-time
space is a dated observation, not a reservation or future launch authorization. No new large disk/VM
is created and no cleanup/AVD/reservation reclamation is attempted in this iteration.

**Single NEXT:** after capacity is available, use this new operation/source/home/coordinator to verify
first four phases → deterministic publisher interruption → replacement → independent acceptance and
normal automatic cycles → one ordinary reboot with new runtime/support/operation and preserved data.
Require four byte-identical receipts, no repeated effects, single publisher, proper boot identities,
IPC/login/pages/timers and no excluded-object enrollment/capture-lease inheritance. Measure end-to-end
application recovery only after that complete acceptance; no such successful budget exists yet.
Full offline package, production impact/installation, encrypted fleet kit, independent custody,
linked resume, source-host-free restore, HA-02 and onboarding remain separate open gates.

The mandatory end result remains: «Подготовил VPS → указал IP, доступ и роли → запустил ввод →
получил проверенный активный узел».

## New tmpfs VM result — source69ab2345

Source69ab234598cc2f6a9531ad99051c43d29b823669 qualifies both live readers on real tmpfs with exact
Engine29.1.3 locally (49.725s) and CI46265173809. Separate archive reader checks8 windows,18 faults,
27 advancing sample receipts, stable results, no extra accepted effects and retained exec denial.
Artifact15312295629 SHA256`103b24d2d73d24710d6a67ad515236e9bd69d75eb44cc6d92837e3ac02fa1db6`.
The first local41d0d1e1 run failed before start on cross-store manifest/config identity; its UNKNOWN,
logs and image store are retained. The corrected import verifies saved config bytes and rootfs layers.

Fresh LinuxData host preflight:32947298304 free against27988590592 required (25773998080 fully
allocated candidate +2147483648 preparation reserve +67108864 outside ancillary allowance). The actual
same frozen backing is read-only: ext4 clean,5641080832 available,2349731 free inodes. Guest budget is
5100273664: two new runtime generations at2147483648 each,268435456 other growth and536870912 guest
reserve. Historical runtime measurement1487466496 is tied to this same backing's retained boot, not
borrowed from a host-network snapshot. New observed generation1734574080 stays below its allowance.
No offline export/packing is performed or counted twice. The overlay explicitly depends on the pinned
read-only failed backing; it is not an independent transferable disk or a fleet kit.

New operation`adbf4a0a5dfff8be9a49f9ae84188708`, boot`fa5f1044-888e-40c4-b7d5-c89ae2eb0b6b`:

| Gate | Observed result |
| --- | --- |
| Durable interruption/replacement | New pre-create crashpoint, new fenced controller; all4 earlier complete receipts byte-identical |
| Prior accepted effects | PG/console IDs, full Config/HostConfig/mappings/StartedAt and support authority unchanged |
| Publisher effects | Exactly1 create,1 connect,1 start;2 networks,0 restarts; current cycle samples advance |
| Normal phase | Automatic collector/timer cycles independently compared with recorded initial invocation; complete coordinator receipt present |
| Whole-app independent reader | **FAIL** `PUBLISHER_CYCLE_NOT_ADVANCING_DEADLINE` in its unchanged15-second window |
| Concrete cause/limit | Full loop includes publish-command execution, not just sleep10. Adapter samples show16–18s gaps; subsequent read-only diagnostic shows19/19s, reads under24ms |
| Following ordinary boot | Not attempted after independent acceptance failed |
| Successful recovery budget | **Not established**. Coordinator136.139s / boot151.897s are not successful whole-app acceptance budgets |

The diagnostic does not overwrite the failed independent reader or turn this operation into PASS.
No `failed.json` is fabricated: the coordinator completed, while the independent acceptance did not.
The VM is shut down normally; full candidate, operation archive, raw primary stderr and sources remain
private on LinuxData. No protected older disk, source pin, production container, key or data is modified.
The synthetic queue remains empty. This is not nonempty-message delivery/deduplication qualification.

Exact69ab phase0 tests job141353446426 finds a separate test bug: the NOT_ADVANCING test's timestamp
was evaluated during collection and became older than the execution-time process fixture in the long
suite. Artifact15312666359 SHA256`1fab81a5018b8d5d44f44a5476b66d5cb046c8bcd045cd6c543f11ae285def04`
preserves that failure. The correction constructs the synthetic timestamp at test execution; it changes
no application code, accepted VM source or deadline.

### Corrected-source CI and final preservation

Corrected test source`4de612758643ee448c6bc73e501bcddbbca6af15`:

| Check | Exact result / artifact binding |
| --- | --- |
| phase0 | Run46266909894 SUCCESS; full-suite artifact15313381012 SHA256`5c63461e798b7599b84bed42241506746725b51b3e8ebac45ec5da4f678b0e70` |
| Linux control preview | Run46266909857 SUCCESS after one failed-job retry; successful job141365618374, artifact15313674783 SHA256`4d9539827df36229c82d8cf487f6785202fd6b9f328a2ea476dfdb3b2458b2d2` |
| Readiness wire contract | Run46266909854 SUCCESS; no complete Android/B acceptance rerun |
| Focused preparation |85 checks PASS;2 actual VM-driver bounded-diagnostic checks PASS |
| Timing diagnostic model |2 deterministic virtual-clock checks demonstrate phase-sensitive refusal with19s cycles and15s observation; not Engine/VM acceptance |

Separate readers verify both successful full-suite artifacts: exact source, completed successful
pipeline, coverage and standard/root/snapshot314/native314 context returns, with no failure/error IDs.
The first Linux job141358911237 failed an unchanged
`test_readiness_bounded_and_no_retry_in_gate` HTTP timing assertion (one observation in its0.15s window).
Original artifact15312758970 SHA256`dfa7f21ba729fa7da2c8d03c93886c4dc71baced2657f10c79320225e0b1f2e7`
and logs remain. Only that failed job was retried on the same source; no Friends/B change, timeout change,
new native acceptance, Android acceptance or VM rerun was used to hide it.

Native/VM source remains69ab234598cc2f6a9531ad99051c43d29b823669. Ten application/native fixture files
are byte-identical on4de61275; only the synthetic timestamp test and documentation changed. This
equivalence is checked against Git object bytes, not inferred from a documentation checkpoint.

Private evidence root:`/mnt/data/fc-lab-storage-20261129/results/publisher-tmpfs-20261129`.
The finite `evidence-index-v1.private.json` seals147 files/34264365 bytes, SHA256
`9104b4a3717c1e82d00efd6f4b40bf1eb00c7fcf2eea3713f9150d4ea924880c`.
Its separate reader rehashes every indexed file, checks source equivalence, focused results and the four
original complete receipts against the retained operation archive. It preserves the independent refusal,
`following_boot_attempted=false` and no successful recovery budget. This index covers selected evidence,
source/seed capsules and CI artifacts, not the raw native stores or a complete offline payload/backup.

The stopped candidate
`/mnt/data/fc-lab-storage-20261129/operations/publisher-tmpfs-69ab2345/candidate.qcow2` has SHA256
`cb26d248d86484afd2655b78e93b034b667c371eebe82d5fb608c8f5c919cc9d` and25774043136 allocated bytes.
Read-only QCOW2 check passes; its sole absolute backing still resolves to the preserved failed base
with SHA256`289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375`, unchanged after the run.
Reservation beyond apparent EOF is retained. LinuxData at sealing has7138873344 bytes available;
another27988590592-byte full candidate screen would lack20849717248 bytes. The completed preflight
authorized this attempt, not a second disk. No new cleanup or evidence compaction is performed.

Production readback remains177 objects/3 healthy FC/174 inactive: exact IDs, images, Config/HostConfig,
normalized mappings, StartedAt and restart counts unchanged.73 Mounts-array order-only differences are
recorded, not mistaken for mapping drift. Four unused DOWN bridges created by the two finite native
fixtures are removed only after exact ID/MAC/ifindex, no ports and no common-Docker consumer checks;
no production network, container or storage object is changed. Working vault/HA key/public B remain
untouched. No deployment, rollout or rollback of production is performed; the new lab VM is powered off
and preserved, not reused as a recovered installation.

**Single next engineering row:** reconcile independent cycle progression with the actual16–19s full
cycle using a deterministic adverse-phase fixture and an explicit bounded observation contract. Do not
silently raise the15s timeout or modify the immutable command. A later VM attempt must be a new operation
with a fresh capacity check; this stopped candidate is retained. Full offline packaging, next-boot
acceptance, production impact packet, HA-02 and encrypted fleet/custody/onboarding remain open.

## Tmpfs reader successor afterca6c2685 — source checkpoint

Exact source41d0d1e1 native CI46264884252 passes8 real-tmpfs windows and18 fault observations. Local
fixture stopped in create before observer execution: installed containerd image ID was a manifest digest,
but the separately loaded overlay2 Engine resolves the config digest. The successor fixture verifies
`manifest.json`'s config bytes and rootfs diff IDs, rather than assuming cross-store image-ID equality.
It does not rebuild, retag or change a production image. Local failure/UNKNOWN and logs are retained.

The pinned deployment has no explicit Healthcheck; its marker writer is `date +%s` after a successful
empty synthetic queue cycle, every10 seconds. The unchanged `/tmp` tmpfs and read-only root are retained.
The successor reads only `/proc/<exact-pid>/root/tmp/publisher-cycle`, checks container/run/spec bindings,
pidfd/start ticks/cgroup, mount namespace/root identity and the tmpfs mount ID across each bounded read.
Missing/empty or concurrently changing writes may be observed again within the original deadline;
permissions, identity, symlink/type/size/format conflicts refuse specifically. A second advancing current
sample is required. Dynamic samples use separate evidence files, never stable complete-receipt fields.
Independent readback validates admission-created identity/spec/networks itself and takes fresh samples.
Its original15-second bound and the adapter45-second bound are not increased.

The actual `publisher_vm_driver.py` now retains a bounded diagnostic before exit, and the coordinator
stores phase/operation/source/exit/category and allowlisted stderr codes without private configuration.
Cleanup errors do not replace the first timeout. The old missing child exception remains UNKNOWN.
85 focused checks pass locally. Native real-tmpfs qualification and exact-source CI remain pending;
no new VM launched and no storage/normal/ordinary-boot PASS claimed by this source checkpoint.
An initial local mock test exposed a diagnostic access to an absent mock `returncode`; the observation
now uses optional status while preserving the exact original TimeoutExpired instance. No production
code/spec/image, common daemon, business paths, keys, old operations or completed cleanup changed.

Started from clean local/remote ede5b4295cf85325f64a4f799343ca1bd349eb82 on the existing feature
worktree. Main da94566a stays unchanged. Cleanup/successor177/3/174 is complete and is not reopened.
Production OWNER/FC/common Docker, vault, HA key and public B are not changed.

Subsequent [LinuxData build-storage audit and cleanup](2026-11-29-build-storage.md) records the newer
free-space measurement and completed owner-approved eight-tree100–107 cleanup. The relocation and application evidence below
retain their historical measurements; no publisher or VM qualification was rerun for storage work.

## Verified storage relocation afterd525e27a

The owner explicitly permits relocating stopped lab disks/evidence to LinuxData and removing their
precise originals after a complete verified copy. This supersedes location-only preservation, not
content, dependency or historical-evidence preservation. Feature/main start clean atd525e27a/da94566a;
application source797fb8e9 remains unchanged. No publisher implementation, native fixture or VM runs
in this storage task. The main repository already resides on LinuxData through the home symlink.

### Placement and finite selection

`/` and `/mnt/data` are distinct mounted ext4 filesystems, partitions6/7 of the **same physical NVMe**.
LinuxData partition capacity is346030080000 bytes, not400GB of free space or another physical disk.
Exact source/destination UUID, device/inode identities and free inode observations are in the private
receipt. Every new placement checks the mounted `/mnt/data` target and expected UUID; no writes fall
back to an unmounted directory on `/`. No formatting, partitioning or production storage change.

| Object | Observed allocated bytes | Decision and dependency |
| --- | ---: | --- |
| Closed `publisher-vm-797fb8e9` lab |4028428288|Move31 files/two directories to the dedicated private LinuxData archive; absolute failed backing stays on `/`.|
| Full failed `fc-only-package-vm-20261128` directory |25775382528|Keep: protected backing/evidence; cannot fit destination with reserve.|
| Accepted `fc-cold-vm-20261128` directory |15327924224|Keep: accepted VM, base and toolchain; cannot fit with reserve.|
| Active feature worktree |592322560|Keep: current task consumes it; no bulk worktree/cache migration.|
| Exact npm registry-cache allowlist |57139200|Remove253 verified reproducible download blobs only; not installed modules/environments.|

The new private root is `/mnt/data/fc-lab-storage-20261129`, mode0700, with `archive`, `operations`,
`large-tmp`, `results` and `evidence` children. Destination was created exclusively, without overwrites.
No QEMU/build/npm process, accessible open descriptor or Docker mount consumes the selected batch.
All177 current container mappings were considered. Privileged `/proc` descriptor gaps are recorded;
this is not a fresh global root launch/watch audit. All source files are owned by the current user,
single-linked regular files; no symlinks, special files, external hardlinks or ACL/xattrs were present.
Bounded reverse-chain inspection of the known non-AVD lab images finds no dependent image pointing
at the moved overlay's old path. The overlay itself uses an absolute backing path, not a relative one.

Additional cleanup is exact, not an expansion of the old Android list.253 cache blobs under npm
`_cacache/content-v2/sha512` match checksum-verified cache index records from `registry.npmjs.org`,
their full SHA512 and recorded sizes. No observed active consumer or reference in the bounded known
source/manifest/service scan uses them. A private allowlist precedes per-file unlinks. Independent
post-readback confirms all253 paths absent. Index metadata, unmatched cache entries, `_npx` and
installed environments remain. Final APKs, eight uncertain Android candidates,100+ builds, capsules,
SDK/NDK/AVDs, failure evidence, keys and business data are untouched. No Docker object or image cleanup.
Fresh unprivileged `state-client-build` inspection reports205561450496 allocated bytes **as a lower
bound**; protected entries produce EACCES, not proof of absence or new cleanup authority.

### Completed copy, reservation and independent readback

The precise moved directory is `publisher-resume-afterede5b429/publisher-vm-797fb8e9`: formerly under
private `fc-input-staging-20261128` on `/`, now under the new LinuxData root's `archive`. The relocation
record stores exact full old/new paths. `rsync -aHAX --numeric-ids --sparse --fsync` preserves structure,
ownership, modes and timestamps. Destination-only `fallocate --keep-size` restores the original
4026531840-byte allocation coverage, including reservation beyond EOF; file/directory fsync follows.
No rebase, convert, commit, resize, repair, truncate or punch-hole is performed on either image.

The independent reader verifies full membership, size, SHA256, modes/owners/timestamps/xattrs and
source stability before removal. It rereads the destination again after removal; all31 files match.
The original37-file evidence index remains byte-identical and all its entries verify through the
explicit relocation mapping. Historical root/receipt/pin identities remain historical; new device
and inode identities are separately recorded, not represented as an old physical-identity match.

The overlay EOF remains1073348608 bytes, SHA256
`e2e6ba586d5edce6beb87bb3865dc4178b1846a98698392447f95eadb0ccb91e`.
Read-only `qemu-img info --backing-chain` and `qemu-img check` pass; no corruption/leak/check errors.
The absolute backing is still the standalone failed `fc-only-package-vm-20261128/guest.qcow2`, SHA256
`289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375`, independently fully reread.
Extent inspection proves uninterrupted destination allocation through4026531840 bytes. Total new
batch allocation is4027998208 bytes; the small extent-metadata difference is not lost reservation
or a claim that preallocated failure evidence was garbage. Source/destination SHA256 remains equal.

Only after the durable independent pre-removal receipt are the31 exact original payload files and
two empty directories removed. This is a completed move, not a duplicate left occupying `/`.
No compatibility symlink is installed. Old path-bound launchers/readers remain immutable historical
records and are not rerun; the new independent reader uses explicit relocation and validates the
old index. Subsequent forensic access uses the new location. Autonomous transfer to another host
must include the exact25.77GB backing and QEMU/tool dependencies; this dependent archive is not a kit.

| Filesystem | Available before | After cache cleanup | After completed transfer | Final free inodes |
| --- | ---: | ---: | ---: | ---: |
| System `/` |2654113792|2707460096|6708203520|8723162|
| LinuxData `/mnt/data` |12629266432|12627066880|8597741568|19010330|

Net observed root relief is4054089728 bytes. Cache deletion makes space available; transfer moves
allocation between filesystems. These free-space snapshots include evidence writes and concurrent
ordinary host activity, so they are not equated to sums of selected file sizes. No virtual QCOW2
size or shared-image sum is claimed as reclaimed bytes. UUID/free bytes/inodes were rechecked.

### Future placement and remaining capacity gate

Private `next-lab.env` directs new operation roots, large temporary files and results to LinuxData.
`next_lab_capacity.py` requires this exact configuration, checks mount/UUID, prevents fallback to `/`
and reports a capacity refusal without launching anything. It does not rewrite old operation
configuration, open the failed operation or constitute a general cleanup/retention mechanism.

Fresh read-only QEMU measurement for the24GiB guest gives25773998080 bytes fully allocated. Adding
2147483648 preparation reserve and67108864 ancillary planning allowance yields27988590592 bytes.
Against the final filesystem snapshot, LinuxData lacks **19390849024 bytes** for even this conservative
screen. The64MiB allowance is planned headroom for source/seed/evidence/temporary files, not a measured
full packaging peak. No new payload copies were placed. Existing archives used in place are not
charged again; any new offline export/copy/unpacking/packing requires its separate measured budget.

The full failed backing's historical guest-free observation is5624446976 bytes; a historical runtime
generation allocated1487466496. Two such generations would leave2649513984 before other guest growth,
not proof of the new scenario. The moved failed overlay separately recorded4676112384 guest-free bytes.
These different snapshots are not mixed or upgraded into a new resume/normal/following-boot PASS.
Actual changed-source guest/runtime growth and temporary peak still require qualification after the
observer/native fix. The old6241124352-byte attempt cap is not reused as that budget. No tight VM run.

The feasible batch is finished. Moving the remaining failed backing alone with reserve/allowance
still lacks19390799872 bytes on LinuxData; moving just the accepted guest disk needs6301544448 more,
before relocating any of its dependencies. Keep both in place. Concrete next capacity option:
provide at least19.40GB additional free space on LinuxData for the conservative screen, plus separately
calculated offline-payload/packing space; or provide authorized durable capacity for the full required
chain. Do not obtain this by deleting protected VM/evidence or automatically broadening build cleanup.

Production readback compares all177 exact IDs/images/commands/Config/HostConfig/normalized mappings,
network bindings/ports/StartedAt/restart counts with this task's before snapshot: unchanged;3 healthy
FC/174 inactive. No production restart/migration, Docker/data-root mutation, vault/HA/B change or new
root/IPC acceptance is claimed. MicroTrader remains deleted/excluded; no reconstruction is queued.

Private evidence bindings, outside Git:
- 30-entry evidence index SHA256`36c117012397629b04911bca0f2c72a57bb09b4c6f3dc1878522b24c4c5b88c2`;
- relocation record SHA256`27715e44a62a6e3c29b1fca4f3b8d9f8397742f6920c586f5e7187f0d58abb24`;
- independent post-move result SHA256`37e42cbfc5d97de95309dbfe09cf718237876b58cba954f954b2d81148f1a787`;
- cache allowlist SHA256`9807332fe391ff9edf0fc7b247dba9c1dfe0918c3fc23142b15292345a53ed75`;
- production/cache readback SHA256`9391681e51b1a92a01b299cc3a1c1801aca83d9ecbd46e6b0be043c5503a63a5`.

Only sanitized documentation enters Git. Application source797fb8e9 and its accepted CI remain
unchanged; no Android/B or application qualification is repeated for relocation. Documentation gets
whitespace/link checks and an ordinary feature checkpoint/push. Main and other work remain preserved.
**NEXT: correct publisher tmpfs readiness and the independent cycle reader, then small native tests.**
Full new VM resume/normal/following boot waits for that PASS and a complete storage preflight.
Installation package, production impact packet, fleet kit/custody/linked resume/source-host-free
restore and HA-02 remain open. Final outcome: «Подготовил VPS → указал IP, доступ и роли → запустил
ввод → получил проверенный активный узел».

## Owner-directed storage follow-up after2344f1a6

The owner confirms LinuxData (`/mnt/data`) as the intended larger partition and authorizes removal
of obsolete builds below Android versionCode100. The main repository was already on this filesystem;
the user-facing home project path is a symlink to it. No repository, active deployment, protected VM
or backing chain was moved. Read-only allocated-size inspection found219247767552 bytes in the main
project, including216526602240 in `state-client-build`; these totals are not deletion permission.

The executed allowlist is narrower than the directory inventory:15 completed Android builds, one
each of versionCode85–99, with only `build/android/app/intermediates` (or the corresponding recorded
`android-build/android/app/intermediates`) removed. Actual APK versionCode/package is read with the
retained aapt2; APK bytes match the completed build receipt. Gradle configuration explicitly directs
generated outputs to each selected tree. Source inventories contain no selected generated inputs.
No selected direct pin reference was found in the accessible known manifests. Processes and active
container mounts do not consume these trees. Stopped containers with broad source-root views are
recorded in the private allowlist, not discarded or represented as independently restored deployments.
No specific stopped-container mount or command input is deleted. A scan of accessible exact-path
launcher references has no match.562 permission-denied pin-scan entries lie outside selected trees;
three protected FC service drop-in directories remain EACCES in this scan. These observations are
retained, not reclassified as absent. This is not a new global privileged launch/pin audit.

Before deletion, a separate reader accepts the exact allowlist; the executor repeats content, inode,
tree membership, APK/receipt and Docker drift checks. It uses only individually allowlisted unlinks
and empty-directory removal, not recursive arbitrary removal, Docker prune or an installed cleaner.
Private helpers are one-off operation records, not a new universal cleanup/retention mechanism.

Result:15400 generated files and5460 directories removed,10965151744 allocated bytes. Independent
post-readback confirms all21299 retained regular files byte-for-byte, including15 APKs, source
inventories, receipts, native libraries, build logs, reports and test results. The files needed for
Gradle's intermediate output must be regenerated if these old builds are run again; final artifacts
and build evidence remain available. No SDK/NDK/interpreter, source/image/offline capsule, AVD,
personal data, VM disk, vault or HA key is removed. All versionCode100+ builds are untouched.

Eight candidates are preserved with exact reasons: three receipt/APK hash mismatches, two copied or
otherwise unproven Gradle output-directory bindings, two without a completed build receipt (including
the failure fixture), and one with no intermediate tree. Unknowns do not become deletion permission.

| Filesystem | Available immediately before deletion | Available at independent readback | Observed delta |
| --- | ---: | ---: | ---: |
| LinuxData `/mnt/data` |1664651264|12629803008|+10965151744 bytes|
| System `/` |2650996736|2649411584|-1585152 bytes|

LinuxData free inodes increase20860 to19010406. No cleanup ran on `/`; private operation receipts and
ordinary host activity consume space there. This table measures filesystem free space, not virtual
QCOW2 sizes or sums of shared images. All177 container identities/images/configuration/commands/
mappings/process-start records are unchanged;3 FC remain healthy and174 objects remain inactive.
Protected accepted/base/both failed VM stat identities, allocated sizes and modification times match
the pre-cleanup observation. Existing baseline/root evidence is not rewritten. No new IPC probe or
full protected-disk content rehash is claimed by this cleanup readback.

Private evidence is in `fc-storage-cleanup-20261129`, outside Git:
- 43-file evidence index SHA256`5c9a547d609a2f41f205f70748cc8305886c68e72e187c55c451471c532f015f`;
- exact15-target allowlist SHA256`bb67ccbc5e5277f7d6a681288564f35cade50b6b904e7beb01ef4cd064dabea4`;
- independent result SHA256`d597caebf19fa30442255394bb8aa695d5bfac1932eab27b5bcaf4fc15201da1`.

The publication is documentation-only. Application source797fb8e96c790a242a77e6e1d9eedb67bbccbb40 and
its four accepted CI results below are unchanged; no Android/B/VM suite is repeated for file cleanup.
The main checkout remains clean at da94566acb770dc758a1e057f02bfef784585a75. Documentation receives
whitespace/link checks and the existing feature branch is pushed without rewriting history.

**NEXT remains the publisher tmpfs observer and independent cycle-reader correction, then focused/
native qualification.** LinuxData can be considered for the new lab operation, but no complete VM
preflight is claimed: resume, normal cycles, next boot, guest/runtime growth, temporary files and
reserve must be budgeted together. The full-allocation independent-disk reference27921481728 bytes
still exceeds current free space by15291678720 bytes, before additional payload and packing. Do not
silently substitute the former bounded overlay estimate or delete protected evidence to close this
gap. No new VM operation ran during cleanup; application recovery and all package/fleet gates remain
as recorded below. Final project outcome stays: «Подготовил VPS → указал IP, доступ и роли → запустил
ввод → получил проверенный активный узел».

## Current result — source797fb8e9

126 focused checks pass in14.87s. Exact native46205797830 passes8 controlled windows with two binds,
physical parent/restart verification, both networks before first process, one start and late old
request fencing. Independent reader verifies source hashes and exact effect/identity receipts.
Artifact15287169040 is SHA256371f3707af59fb189f6846ea55069a3bd7f88ac217741642a4c5d3ed3088bad3.
Exact source797fb8e9 CI4/4 SUCCESS: phase046205797921 (tests and failover), Linux46205797953,
native46205797830 and readiness wire46205797855. Full pytest artifact15287879172 (SHA256
19e106970f5074902a5515c9a0511454c83b95124a8035f50c447c886aad1162) independently confirms pipeline
completion, required context coverage, source SHA and no failure/error IDs.
Unchanged Android/VM/B acceptance was not manually rerun.
The intermediate c21e7b4f failover build failed an existing full-stat assertion in
`test_current_custody_does_not_relax_gate_drain` when atime changed; artifact15288285220 is retained
(SHA2569d2d6695efdd7d245a8a25ae34b777f6a41edb3bba2ef9a3f569d40fa854563e). Its tests job passed;
this intermediate refusal is not hidden or used instead of final797fb8e9's successful gate. No
unrelated Gate.drain code/test was weakened or repaired.

Private immutable evidence index `publisher-vm-native-evidence-v1.private.json` binds37 artifacts,
readers and source capsule: SHA256174cd62dae0fe2a123724a8ef93e03409b9fcc40fdba1f6fc80615f16b430eff.

| New isolated VM observation | Result and limit |
| --- | --- |
| Operation / boot | 51144fd70547cb7496785e5bd9360322 / fc9ed2a2-05b6-46b3-8e9b-fd17f3958fa7; new source/home/coordinator root; predecessor sources untouched |
| Deterministic interruption | Durable publisher intent, `before-create` hook;4 complete receipts and empty accepted-effect ledger at107.942s; controller1404 killed, replacement6210 |
| Continuation effects | New fenced epoch; create/connect/start each admitted and completed once; exactly one publisher with correct bindings, two networks and0 restarts |
| Earlier effects | All4 receipts byte-identical; PG/console IDs/config/StartedAt and support authority unchanged; independent common SQL/IPC/login/pages/sealed-state readback passes |
| Concrete new blocker | Pinned `GET /containers/<id>/archive?path=/tmp/publisher-cycle` returns404 for actual tmpfs; PID/starttime-checked `/proc/<pid>/root/tmp/publisher-cycle` exists and advances without restart |
| Preserved refusal | PUBLISHER_READBACK_UNKNOWN; callback exit1 is known, but original child stderr was discarded by the lab wrapper. Do not retroactively invent its precise exception |
| Acceptance limit | Exact pinned publisher observe returns null; normal phase not entered; full application receipt absent; following ordinary boot not attempted |
| Data scope | Queue independently confirmed empty; no nonempty-business-publication deduplication claim |

The independent archived-operation reader verifies exactly3 accepted/response records, replacement
epoch, the4 original receipt bytes and preserved failure. The read-only process-root probe diagnoses
the observer incompatibility; it is **not** a qualified replacement observer or a manually supplied PASS.
165.35s is the new failure time, not recovery budget. The first diagnostic host reader used a wrong
console alias and its refusal is retained; the corrected reader selected actual deployment names.
The host SSH call waiting on a systemd oneshot also timed out after15s; it was not replayed. Remote
unit/journal and durable operation were reconciled instead. Neither host observation failure changes
the pinned guest source or reopens a failed operation.

### Durable storage actually used

The earlier4GiB-overlay proposal refused6509559808 required versus6425726976 free. A separate explicit
3.75GiB capped attempt passed6241124352 required versus6412976128 available on `/`:4026531840 file
growth cap +2147483648 preparation reserve +67108864 ancillary/extent-metadata/capsule allowance.
`fallocate --keep-size` reserved actual blocks without extending QCOW2 EOF. A synthetic write/read and
overflow probe verified the growth cap, base preservation and readable QCOW2 after refusal. Its first
overly strict allocated<=file-cap assertion failed because extent metadata used4096 extra bytes;
that failure is retained and metadata is explicitly included, not hidden as virtual capacity.
QMP confirmed both base nodes read-only; original failed-base SHA remains
289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375 after shutdown.

New failed overlay is fully retained with its backing dependency: file1073348608 bytes, allocated
4026642432 bytes, SHA256e2e6ba586d5edce6beb87bb3865dc4178b1846a98698392447f95eadb0ccb91e.
This is **not an independent disk**, backup or source-host-free restore. Only the disposable VM was
powered off after evidence capture. End measurements: `/`2684858368 free/8723518 free inodes;
`/mnt/data`1665159168 free/18989553 free inodes. Another same-bound attempt requires3556265984
additional bytes on `/` at that observation; filesystems are not summed. Protected accepted/original
failed/new failed disks remain out of cleanup.2GiB is a preparation reserve, not business storage.

**Single NEXT:** qualify the narrow publisher readiness readback for the real tmpfs shape, then
perform new-operation resume/normal cycles/following boot on suitable durable storage. No broad exec
allowance, readiness restart, old-operation source replacement or cleanup is authorized by this result.
Complete offline dependencies/export/packing, installation acceptance, impact/recovery packet and
fleet recovery remain open. Source797fb8e9 and this documentation checkpoint are not a release.

## Original refusal: exact limit

Private evidence is separate under `~/.local/share/fc-input-staging-20261128/publisher-resume-afterede5b429`.
The original operation ac2b8ace9c8433bc63252571eb35495e, failed.json, publisher intent, four complete
receipts, source pins and full failed disk remain unchanged. The retained admission archive contains
25 permit hashes and25 matching response hashes. Those records lack the request preimages, route,
role, operation and response status; there is no durable publisher-adapter launch record. They cannot
prove whether publisher apply started, create was sent/admitted, or old publisher dispatch settled.
All three historical claims remain UNKNOWN. Neither container absence nor cgroup death repairs them.

## Narrow candidate protocol

The optional boot blueprint pins publisher name/spec/two networks. Prepare binds it to a fresh
operation, boot and runtime, with mandatory labels. The existing AuthZ service hosts a finite publisher
ledger: durable admission precedes each exact create/connect/start; matching response plus independent
effect inspection records creation's full effective Config/HostConfig/mappings/identity. Subsequent mutation first
compares that immutable observation, network identities and never-started state. Foreign names,
changed bindings, previously started/stopped processes and unsupported mutations are refused.

Replacement fences the prior dispatch epoch while keeping any already accepted request PENDING.
Late, unaccepted old requests are denied; accepted old requests must produce their own matching
response before the next transition is permitted. Each effect can be admitted once only. Missing
objects after accepted create, missing observations, unreturned requests and non-success responses
remain UNKNOWN. A crashed/restarted plugin cannot reopen the existing admission directory as an
empty ledger. Generic pending=0 is not a publisher receipt and generic Transition.step is unchanged.

Only the explicitly pinned publisher phase has a continuation callback. It configures both networks
before first start, observes running-but-not-ready within the existing45s deadline, and never restarts
for readiness. Completed application receipts remain on their strict observe-only path. Source-only
checks exercise controlled before-dispatch, create/response loss, created/not-started, partial-network,
start/response loss, ready/not-complete, late-old-request and competing-controller windows.

## Diagnostic source checkpoints (historical)

99 focused checks pass in16.37s; real Engine29.1.3 controlled-window CI is pending this push. The new native fixture
uses only synthetic empty-queue behavior and exact pinned interpreter-image/Engine dependencies in
an isolated CI daemon. It does not claim business-publication deduplication for nonempty queues.
Full FC VM resume, independent publisher readback, normal collector/timer convergence and following
boot have not yet passed on this source. Original host-network and B acceptance remain unchanged.

First native CI46203193068 on e46bb848 refuses at the initial bridge readback before publisher dispatch:
`DOCKER_BRIDGE_CONFIGURATION_CHANGED`. Artifact15285909378 (6882 bytes, SHA256
68092db50d0635623ffe9df5a15311babc512ec477ba97e8b6e7bdc591466ecb) is retained privately.
The fixture now records requested/actual network prestate and pins Engine-expanded empty IPAM fields,
while requiring original subnet/gateway values and refusing nonempty unexpected additions. The
production bridge policy is not loosened; this is a synthetic-fixture correction, pending new CI.
Successor native46203368418/eb32792a confirms the extra empty frontend IPRange field and passes that
binding, then retains a connect response-hook KeyError / PUBLISHER_DISPATCH_RESPONSE_UNKNOWN.
Artifact15286956501 is preserved (SHA256 ea4cffa78f84f540949f4be5fe9fd19986f2f38ced6b9cf3de92cf872b89b8bf).
The isolated fixture adds exact synthetic response-shape diagnostics before changing protocol checks;
no response is marked DONE from a guessed field or a generic pending count.
Diagnostic native46203571390/a48aeaa2 preserves artifact15287040520 (SHA256
8695b3126dc2363c1ce4e4fff9d5456c083518fcac77b320be7d8b32d93576cf). For network connect, Engine AuthZRes supplies
request identity and ResponseHeaders, but neither ResponseStatusCode nor ResponseBody. Create/start
do supply status in the successor observation. The successor
keeps missing status unknown rather than manufacturing HTTP success: a matching response boundary
must also independently read back the exact created specification, connected endpoint or first start.
A missing/mismatched effect remains UNKNOWN.100 focused checks pass in8.185s, including this real
response shape and a matched response with no effect; native qualification of the change is pending.
Native46204097305/e43fed34 confirms create/connect receipts but refuses the start response's full
identity/spec comparison. Artifact15286083882 (SHA256
5aa88efc94c208e893edbacb28365e566a5349842cd7ff28e8e0278c3bb4ec7f) is retained. The ledger now retains
the observed immutable projection for exact before/after diagnosis; no drift exception is guessed.
Diagnostic native46204243494/ef8235e8 retains artifact15286594633 (SHA256
b60274393e9512af781185dce6bc9fe76f9939e541a24c2a1de30732addf1cad). The only projection difference is
Engine's first-start OomKillDisable false→null: both mean OOM killing is not disabled. The semantic
projection normalizes only that null to false, retaining the raw field in response evidence. True,
other HostConfig fields, IDs, configuration and mappings still compare strictly. Native recheck pending.
Exact native46204565675/bce804c7 now passes all8 controlled windows, physical parent/restart, both
networks before first process, one start and same-boot observation without repeated effects. Artifact
15286729814 is SHA256 a8044a6ee343acbe1db24a569b4983f5370c559ac4fa24a9d936a4c2e0ec3177.
The new VM fixture uses separate source/application/coordinator paths, never rewrites predecessor
pins, and pauses deterministically after publisher intent before first dispatch. A separate reader
checks the three effect receipts, binding, advancing publisher cycle and empty synthetic queue.
VM execution/storage qualification is still pending; this fixture is not an installation package.
Exact c21e7b4f native46204975331 also passes8 windows; artifact15286658854 is independently verified
(SHA2567536ff0f93a84efe37a3c7cd380f3fc068337678d6d4d645b8327b5bc806f16c). Fresh read-only production
inspection then identifies nondeterministic Mounts array order: both FC publisher/console retain the
exact mapping multiset. The candidate now sorts only that array, retaining every mapping field and
duplicate; its native fixture uses two distinct read/write and read-only binds. Exact-source recheck
is required for this correction, not an unchanged VM/B rerun.

## Initial capacity observation (historical)

Fresh `/` free6686908416 bytes,8721232 inodes; `/mnt/data` free1669591040 bytes,18989657 inodes.
Protected accepted and failed disks are not cleanup candidates. A full independent24GiB copy plus
reserve does not fit. Any bounded alternative needs an explicit growth cap, independently read-only
base-chain identity and durable evidence before use; no silent thin/RAM/reflink substitution.
Full offline dependencies/export/packing peak, coherent capture, production impact/recovery packet,
encrypted kit, independent custody, linked fleet resume and source-host-free restore remain open.
The final project outcome remains: «Подготовил VPS → указал IP, доступ и роли → запустил ввод →
получил проверенный активный узел».
