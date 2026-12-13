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
