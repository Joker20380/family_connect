# FAMILY-CONNECT-STORAGE-GENERAL-CLEANUP-R1

13December2026, bounded storage maintenance. VPN development remains paused.
Baseline checkpoint6431c48a; LOGIN RECOVERY-R1 executable5ff057f5 unchanged.
No production connection/mutation, VM, emulator, APK build, renewal, migration or manual CI.
No repartitioning, filesystem/fstab change, service restart, worktree removal or global prune.

## Capacity and the reported800GB

There is one physical NVMe:1,024,209,543,168bytes. Existing Linux partitions total
516,293,656,576bytes, **not800GB**. Windows/NTFS partitions retain507,791,802,368bytes.
Only2,449,408bytes lie outside partitions; there is no large unallocated Linux reserve.
Filesystem block counts exactly cover their partitions. The difference between partition
size and `df` capacity is filesystem overhead, not a missing resize. NTFS filesystems were
not mounted or modified; their free/used space was not measured.

| Partition / use | Partition bytes | Filesystem capacity bytes | Available before → after bytes |
| --- | ---: | ---: | ---: |
| p1 EFI |104857600|100663296|57123840 →57123840|
| p2 Microsoft reserved |16777216|not a mounted filesystem|not applicable|
| p3 NTFS |467614564352|not measured|not mounted / unchanged|
| p4 NTFS |39451623424|not measured|not mounted / unchanged|
| p5 NTFS |725614592|not measured|not mounted / unchanged|
| p6 root |170263576576|166453948416|2051883008 →9947910144|
| p7 LinuxData |346030080000|339452428288|11021328384 →42342658048|

Baseline08:14UTC; post-cleanup observation approximately08:35UTC. Root now9.26GiB free;
LinuxData39.43GiB. Net SSD availability gained**39,217,356,800bytes /36.52GiB**.
Concurrent application writes mean later free-space readings can differ slightly.
100GiB LinuxData /30GiB root objectives remain unmet; remaining gaps60.57/20.74GiB.
Existing >12GiB admission is satisfied by storage alone, not by a new physical qualification.
Inodes remain ample: root18%, LinuxData13% used. Root's1% ext4 reserve is unchanged.
Active8GiB swap is preserved. Open deleted files total only31,850,496allocated bytes;
no process was stopped to reclaim them. No native Btrfs/ZFS/LVM snapshot layer was found;
Docker/containerd snapshots, Snap revisions and retained VM/AVD state remain separately accounted.

## Growth since4December

Compared with the final relocation receipt, LinuxData usage grew57,774,796,800bytes and
root usage65,415,061,504bytes before this cleanup. The4December free-space checkpoint was
68,796,125,184bytes on LinuxData and67,466,944,512bytes on root.

- The new physical-successor collection alone occupied about41.69GB, including17.79GB
  of content-addressed retained disk chunks. Week-successor operations and other new
  operation/dependency/source/evidence trees explain most of the remaining LinuxData growth.
- Root acquired24.17GB of `family-connect-retained` and4.38GB of `fc-test-archive-20261212`.
  These are real physical locations, not another charge for their LinuxData compatibility links.
- A separate personal import occupies19.28GB on root; it was measured, not cleaned.
- Docker's stopped-container writable-size report grew7.689→18.05GB; containers177→210
  and images191→198. These figures are **not added** to shared image/layer sizes.
- Tools, application data and logs also changed. The older evidence does not provide a
  complete per-file baseline for attributing every remaining byte; no exact residual claim.

## Verified cleanup

Largest remaining consumers, GiB allocated. Rows below are **disjoint**, with explicit
subtractions instead of double-counting nested directories. Full per-filesystem top40directory
and top40file rankings remain private. Small later writes can change these census figures.

| Consumer | GiB |
| --- | ---: |
| Main `state-client-build`, excluding field65 and mesh-core |47.24|
| Root `/var/lib/containerd` |39.36|
| LinuxData `/mnt/data/joker` |32.01|
| Main `state-client-build/field65-export16` |31.36|
| Root `family-connect-retained` + `fc-test-archive-20261212` |26.59|
| LinuxData `fc-lab-storage-20261129` |24.55|
| `physical-successor-20261210`, excluding chunk store |22.26|
| Root personal import directory |17.96|
| Relocated `fc-only-package-vm-20261128` |17.13|
| `retained-image-chunks-v1` |16.57|
| Relocated `owner-home`, excluding the two named VM directories |14.62|
| Relocated `fc-cold-vm-20261128` |14.05|
| Other `family-connect-work`, excluding owner-home and physical-successor |13.61|
| Root `/usr` |11.26|
| Other root home data, excluding archives/import/Blender/Codex |10.76|
| Main `state-client-build/mesh-core-runtime-20261105` |9.77|
| Root Snap packages/cache/seed |8.26|
| Active root swap |8.00|
| LinuxData top-level `fc-cold-vm-20261128` |7.82|
| Root `.codex`, including active tools and history |6.78|

The next consumers include personal Blender projects6.55GiB and Docker metadata/volumes
about5.38GiB after the separate Go-cache deletion. These are not added into the rows above.

| Category | Objects | Released selected allocation / bytes |
| --- | ---: | ---: |
| Regenerable Android intermediates |16 directories|5680209920|
| FC Go compilation caches on LinuxData |7 directories|186155008|
| Old FC Gradle caches |3 directories|851951616|
| QCOW reservation beyond EOF |8 files|17136721920|
| Allocated zero ranges, two older QCOW files |2 files|7483314176|
| Completed isolated PASS test containers |20 containers|3488829440 writable bytes|
| Unreferenced FC Docker-volume Go compilation cache |1 directory|470032384|
| Inactive Codex0.177.1 package |1 directory|497524736|
| Unlinked, unused Snap download cache |3 files|1617305600|
| Disabled Pycharm155 / Blender7998 and their cached payloads |2 revisions|1946689536 cached bytes|

Selected allocation is not the final filesystem delta: metadata, hardlinks and concurrent
writes are accounted by the independent `df` measurement. No new full archives were made.
No Docker image or volume was deleted. Three original running FC containers remain healthy;
their IDs are unchanged. Test logs/configuration/diffs remain private, and bind-mounted source
and outputs were preserved. Containers with failure, interrupted or ambiguous outcomes remain.

Privileged read-only process/fd/mapping/mount observers found no selected consumers or errors.
Cache targets were explicitly bounded, inventoried and rechecked;30 retained APK checks passed.
Unused tool removal retained current Pycharm161, Blender8106 and Codex0.177.3. Active Codex0.174.0
and0.175.0 were deliberately retained after detecting live executable/mapping references.

All eight beyond-EOF releases preserve size, SHA256, inode, ownership and mode, with QCOW
checks before/after and saved restoration instructions. The two older sparse conversions
also preserve exact file bytes and logical size. A backed candidate was initially refused;
only a separate checked backing-chain observation allowed its conversion, with the backing
file's hash/metadata unchanged. No protected13 image was involved. Reservations must be
revalidated/restored under the original resource contract before any future authorized boot.

## Preserved and deferred

- All13 explicitly protected LOGIN/historical UNKNOWN raw images remain untouched as cleanup
  targets; their sizes/allocations match the existing registry:11,286,945,792allocated bytes.
-42 pinned inputs pass fresh hash/owner/mode checks. LOGIN fixes, SWITCH-CONSUMERS-R2 evidence,
  current SDKs, source worktrees, keys, product stores and recovery infrastructure remain.
- The17.79GB chunk store contains19,064chunks, all referenced by126restoration manifests;
  there are no unreferenced chunks to discard. Root's28.55GB retained archive stores remain.
  These stores plus the13raw images are a lower bound, not a complete total of protected data.
- Six656MB Docker rootfs exports have different SHA256 values. Their expanded trees can
  contain injected authority/configuration; neither was declared an exact disposable copy.
-61large source archives were checked for same-size duplicates. The two exact duplicate groups
  belong to published/qualified corresponding-source packages; retained rather than deleting
  release/legal source material just for about0.18GB.
- SDK/API variants, old failed VM/AVD state and unreconciled containers need individual retirement
  evidence. Other projects and personal data were measured only. No Even/Android-YouTube change.
- Shared Docker build cache is not pruned without FC-specific ownership. No global pruning.

Further large recovery needs explicit retirement decisions for unique older test state, or
an owner-directed storage allocation/relocation decision. The current disk layout cannot provide
800GB to Linux. Personal imports, other projects and historical UNKNOWN are not spare capacity.

## Checks, evidence and next boundary

New read-only `scripts/development_storage_audit.py`:7 focused regressions PASS. It counts
allocated blocks, deduplicates hardlinks, avoids cross-filesystem/symlink traversal, distinguishes
logical sizes, reports observation errors and never grants deletion authority. Private full
root/LinuxData before/after censuses each report zero traversal errors and include top40files/dirs.
Nested rankings are not additive. Raw filenames, container logs and manifests stay out of Git.

Evidence: `/mnt/data/family-connect-work/storage-cleanup-20261213/` (owner-only directory).
Includes before/after filesystem and Docker inventories, immutable intent/result journals,
process-reference checks, archive hashes, QCOW preservation/restoration records and pin checks.
Storage policy now requires per-task before/after measurements, named retained large objects,
retirement conditions, shared dependencies and reporting significant growth. No cleanup daemon.

LOGIN RECOVERY remains PARTIAL overall; R1 physical execution NOT_RUN;2B.1 NOT_ACCEPTED.
The previous capacity-only blocker is cleared, but no VPN task resumes automatically.
This is useful audit/policy source maintenance, not another physical acceptance checkpoint.

## R2 addendum — actual targeted cleanup,13December21:54UTC

Baseline source653873f7, existing dad9 only. The R1 record above is historical and unchanged.
PROCESS-OBSERVER is paused; production connections/mutations0/0. No VM/emulator/build/renewal,
service stop, new worktree, backend work, integration or manual CI. R1.1/c18bf7c9 remains untouched.

### Measured result

| Actual filesystem | Available before bytes | Available after bytes | Net gain bytes |
| --- | ---: | ---: | ---: |
| root, ext4 p6 |8917168128|8976867328|59699200|
| LinuxData, ext4 p7 |30480449536|30995505152|515055616|

Total net gain**574754816bytes /548.129MiB /0.535GiB**. Root8.305→8.360GiB;
LinuxData28.387→28.867GiB. These are independent filesystem observations, including concurrent writes,
not a sum of Docker logical layer sizes. Free inodes: root8544526→8548110;
LinuxData18475618→18476901. No relocation or historical-image compression is counted as deletion.
Root remains95% used; this does not establish a new capacity or physical-qualification PASS.

### Removed, with bounded proof

-75 generated Android `app/tmp` trees:517922816 allocated bytes. Only javac class/incremental records,
  test extraction intermediates and expanded native libraries matching retained APK entries qualified.
  Fresh inode/metadata recheck preceded removal; no symlinks, active process/fd/mapping/mount references,
  selected pin, unique authority/database or backing image.106 APK SHA256 checks remain PASS.
  Telemost/YouTube/Even paths, APKs, source and corresponding-source bundles were excluded.
- One completed compile-only container: immutable committed input, successful `set -e` build and exact
  retained output package hash; writable changes were frozen source/Go telemetry, not unique recovery data.
  Its61800448 writable bytes are a Docker observation, not an additional filesystem delta.
- Two isolated enforcement fixture images with independent PASS and cleanup PASS receipts. All12 kit
  hashes still match retained inputs. No container or descendant uses them. Three exclusive COPY-only
  intermediate images were separately removed; the shared tagged base and current guest images remain.
  No direct Docker/containerd file deletion, force removal, volume deletion or global prune.

### What grew and what remains

Since R1's final measurement, pre-R2 availability fell by about0.960GiB on root and11.048GiB on LinuxData.
The fresh census places11.025GiB of allocated growth under FC work storage, which now includes the later
retained failure chains. Root home growth is0.911GiB, including0.514GiB in Codex state; no exclusive
attribution of every concurrent write is claimed. No new files exist beneath the unmounted LinuxData
mountpoint on root, verified through a read-only nonrecursive root view without altering host mounts.

Fresh remaining TOP below uses disjoint roots; nested breakdowns are not added again:

| Consumer | Allocated GiB | Disposition |
| --- | ---: | --- |
| LinuxData FC work storage |109.273|Current worktrees, inputs, failures, chunks and old VM backing chains retained|
| Main FC build/artifact tree |87.892|Release/APK/source bundles, SDKs and unique retained test state retained|
| Legacy mixed user tree on LinuxData |32.013|Mixed FC/personal/other-project data; not blanket-cleaned|
| Older FC lab storage |24.552|Indexed failed overlays, recovery results and dependent backing retained|
| Older cold VM/AVD set outside FC work |7.817|Original failed/accepted states and Android reference dependencies retained|
| Root containerd |39.303|Shared layers and unresolved containers retained; managed API only|
| Root FC retained store |22.506|Referenced original failure archives/templates, not disposable by name|
| Root Docker |5.434|Includes active databases/volumes; no service or volume pruning|
| Root FC test archive |4.082|Original host-RPC failure/retention chains remain|

Specific large-set decisions:

- `field65-export16`: shared multi-API SDK/tool variants and qualified packages remain. No exact duplicate
  temporary download was established; retirement needs a replacement/consumer map, not filename or age.
- `mesh-core-runtime-20261105`: removed only proven generated intermediates and the completed external
  compile container; APKs, corresponding sources, AVDs and failure records remain. Other containers can
  contain the only synthetic journal/database evidence; absent a retention decision they are not discarded.
- `fc-only-package-vm-20261128`: real QCOW header read confirms that the retained publisher overlay still
  directly depends on this17.129GiB backing. `fc-cold-vm-20261128` retains its base-backed guest and original
  failed/qualified AVD chain. No boot, repair, full-image rehash or reservation change was performed.
- `fc-lab-storage-20261129`: current PLAN explicitly preserves the unresolved publisher-resume overlay;
  individual outcome resolution and retirement of dependents are prerequisites to deleting its backing.
- `physical-successor-20261210`:126 current restoration manifests reference all19064 chunks
  (17788121088 allocated bytes); missing/unreferenced counts0/0. No chunk or manifest changed.
  Six expanded rootfs/export sets remain: injected state and recovery bindings prevent treating the whole
  trees as regenerable. Removing runtime-only subtrees needs exact manifest/authority separation first.
- `family-connect-retained` and `fc-test-archive-20261212`: live compatibility references and original
  UNKNOWN/failure chains remain. A name containing “retained” alone was not used as the retention reason.

### Preservation and limits

42 pinned input hashes/owner/mode,17 accepted executable-source hashes and current kernel/initrd hashes PASS.
The19 historical and3R3 image metadata match their retained audit. Additional3 host-preservation images
and latest3 fixture-route images/authority remain separately accounted; all91 additional compact files
match hashes. Huge image contents were not redundantly rehashed; deletion scope is disjoint from these chains.
126 restoration-manifest hashes and chunk existence were recorded. Historical UNKNOWN and verdicts stay intact.
Worktree registrations/HEADs and R1.1 status were unchanged before this documentation-only checkpoint.
All three initially running containers retain IDs/PIDs/start times/restart counts and healthy status.

Initial unprivileged discovery and restricted procfs scans were PARTIAL, explicitly recorded rather than
interpreted as empty. Privileged read-only full filesystem census and final selected-file reference checks
report zero errors. Old test-report discovery remains PARTIAL; unidentified images were not deleted.
Open deleted files total32423936 allocated bytes; their owners were not stopped. Snap cache entries are
hardlinked to installed payloads, so unlinking their cache names would not release those bytes.

Private owner-only receipt includes selection reasons, pre/post observations, immutable removal journals,
APK/pin checks and deferred-object blockers. About2.8MiB before final narrative; verbose new metadata was
losslessly compacted, not archived as a large new backup. No project test suite was needed or run.
Documentation-only diff/privacy checks apply; commit uses `[skip ci]`. **STOP: no development resumes.**
