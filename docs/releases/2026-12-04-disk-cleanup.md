# Checked disk cleanup — 4 December 2026

Follow-up: [13December bounded general cleanup](2026-12-13-storage-cleanup-r1.md).
The measurements below remain the original4December baseline, not current free space.

User requests: identify growth, remove unnecessary old allocation, and make the later Linux
data partition visible in the file manager. Work started on feature
`7f2e733d2a1c516d7c6d43e91ad8af2e322eb5d8`, clean worktree; main remains
`da94566acb770dc758a1e057f02bfef784585a75`. No runtime/version/deployment change.

## What grew

Initial allocated sizes, rounded GiB. Nested rows are not additive; permission-limited
top-level `du` observations are not a complete privileged host inventory.

| Location | GiB | Contents / disposition |
| --- | ---: | --- |
| Main `state-client-build` | 150.76 | Historical builds, Android SDK/tool copies, emulator states, artifacts and private evidence; not one disposable cache |
| Its `field65-export16` | 46.79 | Includes source freezes, SDK/system images and historical test states |
| Its `mesh-core-runtime-20261105` | 29.39 | Multiple old Android test generations and emulator disks |
| `fc-lab-storage-20261129` | 62.56 | VM operations, saved packages, archives and evidence; VM/backing/reservation bytes retained |
| Home `.cache` | 42.01 | Mostly VM disks despite the cache directory name |
| Two large `.cache` VM disks | 35.82 | `fc-only-package-vm-20261128/guest.qcow2` and `fc-cold-vm-20261128/guest.qcow2`, retained |
| Home `.codex` | 18.84 | Worktrees, their old build/test states, session history and tool packages |
| `/tmp` | 15.04 | Includes12GiB allocated test-VM disks/reservations; tmpfs consumes memory/swap, not either SSD filesystem |
| Common Git metadata | 0.26 | Not the source of the large growth; preserved |

Inodes were plentiful: root17%, LinuxData11% used. This was byte exhaustion.

### Complete LinuxData follow-up

After the user asked whether all of this allocation is necessary, a bounded privileged
read-only directory census completed without permission errors. This corrects the earlier
unprivileged inventory's undercount; in particular root-owned emulator contents were omitted
there. The following post-cleanup rows are decimal GB and do not overlap:

| LinuxData allocation | GB | What it represents |
| --- | ---: | --- |
| Main `state-client-build` | 188.24 | Historical builds, SDK copies and many Android emulator generations |
| Rest of the main repository | 1.88 | Source checkout, Git, client outputs and other project files; Git itself is0.284GB |
| `fc-lab-storage-20261129` | 42.49 | Operations23.04GB, results12.76GB and archive6.68GB |
| `/mnt/data/joker` | 38.29 | Additional project/diagnostic/tool trees, plus personal files; not all disposable project data |
| `fc-cold-vm-20261128` | 8.39 | Retained test disks, AVDs and diagnostics |
| `fc-app-vpn-20261108` | 7.36 | Older emulator generations, dependencies and diagnostic builds |
| Other directories | 24.44 | Additional dated FC experiments and small retained directories |
| Total allocated file blocks | 311.09 | Matches filesystem-used allocation closely; filesystem capacity339.45GB |

Within `state-client-build`, `mesh-core-runtime-20261105` alone occupies60.54GB and
`field65-export16`47.57GB. These are nested quantities, not extra usage. Thus the growth is
primarily retained local experiment environments, not the source or a requirement to run FC.
Keeping every historical environment indefinitely is not a runtime requirement. This finding
does not establish that each old emulator disk is disposable: a further retirement must separate
reproducible SDK/build copies from unique identities, captured state, backing dependencies and
required current qualification targets. The completed cleanup already released31.783GB on SSD;
this follow-up census performs no additional deletion. Private complete inventories are retained
as `du-data-root-followup.private.txt` and `du-builds-root-followup.private.txt` in the audit directory.

## Completed cleanup

| Selected objects | Released allocation / result |
| --- | ---: |
| 21 Android `build/intermediates` directories with retained output APKs | 3592781824 bytes |
| Two explicit Gradle `caches` directories | 613818368 bytes |
| Two explicit Go compilation caches | 451334144 bytes |
| Unused Docker builder cache older than48h; retain512MB | Docker reports1.487GB reclaimed |
| Inactive Codex standalone0.169.0 and daemon0.162.0 packages | 949837824 bytes |
| Exact duplicate `/tmp/fc-legacy-package-e5e574e5` | 608374784 tmpfs bytes |

All25 build/cache targets were inventoried before deletion, then stat/inode/tree bindings were
rechecked. Host-wide read-only process/fd/mapping/mount inspection found no references and no
inspection errors before either deletion batch. An initial restricted observer could not inspect
other processes; it did not authorize deletion. A narrowly read-only observer with the necessary
inspection permissions completed the check. No build/emulator was running.

37 output APKs were hashed before and after the first batch and remained identical. Sources,
build outputs/reports/test results outside the selected intermediates, signing material and
signed Android127 remain. APK127 still hashes to
`9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`.
Docker pruning changed no image IDs/tags, container inventory/status or volumes:191 images,
177 containers including3 healthy running FC containers,24 volumes remain. No container/image/
volume prune, service restart or unrelated application operation was performed.
Current Codex pointers remain standalone0.172.0 and daemon0.162.1; authentication, sessions,
worktrees and current executables remain. Git connectivity check passes; no reset/clean/gc.

The temporary package's3153 entries, contents, symlink targets and modes match the retained
`/mnt/data/fc-lab-storage-20261129/results/legacy-installed-after05a85b39/package-e5e574e5`.
Its complete retained copy was independently rehashed after removal. If that historical temporary
location is needed, restore with `cp -a --` from this retained directory after checking capacity;
restoration is not permission to replay its old operation. Compilation caches/intermediates and
Docker builder cache can be regenerated; Gradle dependency redownload may be needed. No final
release binary must be rebuilt or replaced merely because its intermediates were removed.

## Explicit follow-up: release unused historical reservations

After the initial safe batch, the user explicitly continued: «удаляй если они не нужны».
Inspection found a stopped old leaf with1.079GB logical contents but25.774GB allocated:
most of that was a keep-size reservation beyond EOF, not data. Its base image remains necessary
for retained chains and is not deleted. Four exact old targets were selected; no current75/27fa/6f
target or its reservation was changed.

| Historical target | Allocation released | Payload disposition |
| --- | ---: | --- |
| `operations/publisher-tmpfs-69ab2345/candidate.qcow2` in LinuxData lab storage | 24694759424 bytes | Entire logical file and pinned backing retained |
| `/tmp/fc-legacy-root-after05a85b39/candidate.qcow2` | 3182886912 bytes | Entire logical file retained |
| `/tmp/fc-legacy-root-component2/candidate.qcow2` | 1193213952 bytes | Entire logical file retained |
| `/tmp/fc-legacy-root-component3/candidate.qcow2` | 1189019648 bytes | Entire logical file retained |

No QEMU was running; the selected paths had no open/mapped/mounted consumers in the host-wide
observer. No autostart reference to the old large leaf was found in the inspected system/user
systemd and cron locations. The leaf matched its original shutdown hash. All four passed
read-only `qemu-img check` before and after the change. Tiny disposable ext4/tmpfs fixtures
qualified release and restoration first: punching beyond EOF did not release ext4 allocation,
so that method was refused before any real target mutation. Same-length `ftruncate` released
the reservation while preserving exact size/hash, and subsequent `fallocate --keep-size`
restored the fixture reservation. Only this qualified same-EOF method was applied to the four
locked files, with checked inode/size/hash, intent-before-effect and an absolute cleanup deadline.

All four post-change SHA256, logical sizes, inode, owner/group and modes match prestate;
QCOW check-errors=0. Physical allocation and filesystem timestamps change; this is not a claim
of unchanged storage reservations. Original operation receipts are not rewritten. Each target
has a separate `storage-reservation-released-20261204.json` with old/new metadata and exact
restoration command. These are storage-only records, not new business outcomes or replay rights.
Before a separately authorized diagnostic boot, recheck capacity, restore the original reservation,
verify bytes/backing and reapply the relevant launch gate. Historical UNKNOWN remains UNKNOWN.

## Measured result and retained boundary

| Filesystem | Available before cleanup | Final available11:31:46UTC |
| --- | ---: | ---: |
| `/` | 378097664 bytes | 4090925056 bytes /3.81GiB |
| `/mnt/data` | 272683008 bytes | 28342960128 bytes /26.40GiB |
| `/tmp` | 243400704 bytes | 6416883712 bytes /5.98GiB |

Net SSD availability increased31783104512 bytes (31.783GB/29.60GiB); tmpfs increased6173483008 bytes.
Filesystem net changes include small concurrent writes; Docker's accounting is not an exact
physical-filesystem delta. The first batch ended11:21:37UTC; the final observation follows the
explicit additional reservation cleanup. Root98%, LinuxData92%, tmpfs61% used. Root remains tight;
do not infer authorization or capacity for a new VM/build from this maintenance result.

No historical VM/AVD payload, backing image, original failure/UNKNOWN receipt, database,
credential/profile, vault, Git object store/index/checkpoint or support-only75 package was removed.
All reservations other than the four explicitly listed remain. The next large opportunity is a
separately selected retirement/lossless archive of old
test disks with dependency checks. Protected disks are not ordinary caches simply because they
reside in `.cache`, `/tmp` or `state-client-build`. No automatic retention/deletion policy was added.

Private allowlists, independent checks, event logs and before/after receipts are retained in
`/home/joker/.local/state/fc-disk-cleanup-20261204` (not Git). First allowlist SHA256
`e33bca4a7141b04f3fed57faab1d1a1551ca199da6c7d54b1f12e0815f17d785`;
second allowlist `fd4b99ca1fb1729f952da081f28aef0a2d2effeedfe26e5c20b49493da787a37`.
Reservation receipt SHA256`ded98bfd2c9156a38280717d23d3e3b4922bcc431d6a57f5634bf6540f5bc7a1`.
Documentation-only checks: whitespace, local links, public-source guard and Git connectivity.
Unchanged application/platform CI was not rerun.

## LinuxData visible in GNOME

The existing physical NVMe is1.024TB decimal. Linux uses the existing root and LinuxData partitions;
NTFS Windows/recovery partitions are separate and unchanged. The roughly165GB system view was not
the whole drive. LinuxData was already mounted at `/mnt/data` with a339.45GB usable filesystem.

Only `x-gvfs-show,x-gvfs-name=LinuxData` were added to its existing `/etc/fstab` entry, preserving
UUID, filesystem, mountpoint, `nofail`, device timeout and boot-check policy. The original file is
backed up privately; exact prestate was checked before atomic replacement, preserving owner/mode.
`findmnt --verify` reports no parse/errors (existing unprivileged type/swap warnings remain).
`systemctl daemon-reload` succeeded; no mount/unmount, service restart, repartition, formatting,
ownership expansion or data relocation occurred. GVFS reports an unshadowed device mount
`LinuxData -> file:///mnt/data`; its folder was opened with `gio open /mnt/data`.
This makes the second Linux filesystem visible; it does not merge its capacity into `/`.
For rollback, remove only these two display options after a fresh fstab comparison; do not overwrite
later unrelated changes with the saved complete file. Automatic mounting already existed and remains.

## Later explicit retirement of obsolete development environments

After the11:31 cleanup, the owner explicitly requested maximum cleanup of obsolete development
data while keeping everything needed for further work. A separate exact allowlist selected69
inactive Android emulator directories,33 Go caches and13 Android intermediate directories.
The selected objects' latest modification was15November; newer candidates were left alone.
The second Android batch recognizes the custom `build/android/app/intermediates` layout and
preserves its sibling APK outputs, sources and receipts.

Two completed batches released94895468544 and8809353216 allocated bytes. The115 selected paths
had no open/mapped/mounted consumers in an independent privileged observer. No tracked source
was selected by the first batch; paths are regenerable intermediates or explicitly retired old
test-device instances, not production stores. All52 retained output APKs verified unchanged.
The signed127 APK, working shared SDK and running ADB, vault and release signing key also remain
unchanged. Git connectivity passes; worktree source changes are preserved.

This changes the earlier retention boundary deliberately: the69 retired emulators' guest/device
state is deleted, not recoverable from Git. Small AVD configuration metadata and private file
inventories were retained, along with existing external failure/UNKNOWN reports. No historical
business outcome is reclassified. Current VM/backing chains, reservations, installed clients,
production identities, product stores and current migration inputs were not retired.

At11:51:23UTC root had10002403328 bytes available and LinuxData126118002688. Combined SSD free
space increased by about135.47GB from the initial observation; tmpfs recovery remains separate.
The subsequent request to move retained FC data off root is a new storage step, not yet performed
by this retirement receipt. The ongoing storage policy is documented in
[`development-storage.md`](../development-storage.md) and AGENTS.

Private receipts: `development-retirement-receipt.private.json` and
`android-development-retirement-receipt.private.json` in the audit directory. An initial audit
could not write its plan with read-only privileges and stopped before effects; the successful
audit used an explicitly writable evidence directory, with candidate storage still read-only.

## Retained OWNER data relocated to LinuxData

The owner separately requested moving project-related storage off the system partition while
preserving everything needed for development. Completed at12:19UTC:59 selected directories
(57447772160 allocated bytes in the pre-copy inventory) plus the small cleanup audit directory.
The destination is `/mnt/data/family-connect-work/owner-home`, preserving the relative OWNER-home
layout. This includes17 FC Git worktrees, VM/backing files, private migration/recovery evidence,
the vault, local FC state and retained packages. Main/common Git metadata were already on LinuxData.

Each directory followed copy → checksum/content and mode/UID/GID/link/ACL/xattr comparison →
fresh process/fd/mapping/mount check → compatibility-path switch → recheck → original removal.
Sparse copies restore required QCOW/beyond-EOF allocation before acceptance. A small fixture
confirmed regular-file, closed UNIX-socket and FIFO preservation. No live database writer or VM
consumer was admitted for relocation. The otherwise idle ADB server had zero attached devices;
it was restarted with cwd on LinuxData to release the active worktree directory, preserving keys
and the existing SDK. No emulator, gateway, shared Docker service or new VM was started/restarted.

The first copy refused a destination timestamp changed by reservation allocation, before path
switching. Source timestamps were restored after allocation and the same copy was verified again.
A later observer refused an exiting process's EINVAL mountinfo read after29 completed moves;
recovery skips completed moves by path/Git readback and ignores EINVAL only for an independently
absent or Z/X process. Original data remained until each respective verification succeeded.
These storage refusals and their exact recovery records remain private; neither caused data loss.

Old paths are owner-owned symlinks to the new copies. Git's worktree repair updates registrations;
each worktree's HEAD and complete porcelain status matched before/after. No branch reset, clean,
object deletion or history rewrite was used. Historical source/path receipts remain unchanged.
Filesystem inodes and canonical paths necessarily change: compatibility is not a new strict
no-symlink/inode launch qualification. Recheck those gates before future use, including VM capacity.

Independent final checks:52 retained APKs and the separately pinned signed127/vault/signing key
match their saved hashes; both base images pass `qemu-img check` with0 errors; Git connectivity
passes; the existing3 Docker services remain healthy. An audit-home scan finds no remaining real
FC directories in the selected root-home categories or FC worktree locations. Shared Docker,
Codex/application configuration, unrelated projects, Windows and partition layout were not moved.

| Filesystem | Available12:19:00UTC |
| --- | ---: |
| System `/` | 67466944512 bytes /67.47GB |
| LinuxData `/mnt/data` | 68796125184 bytes /68.80GB |
| `/tmp` | 6416773120 bytes /6.42GB |

Relocation redistributes retained data; it is not additional deletion. The preceding cleanup
reclaimed about135.5GB net SSD availability and6.2GB tmpfs. The shared disk is not resized.
The canonical final private readback is `final-after-relocation-v2.private.json`, after the audit
itself moved; the earlier readback's60-directory count was provisional until that last move.
An initial audit-move helper failed importing Python modules after chroot, before effects; running
the host interpreter completed the same checked move. `relocation-receipt.private.json` records
the59 main moves; its before/after space is the last resumed segment, not the entire relocation.
The prior cleanup observation and final readback bound the overall space change.

Future storage use follows AGENTS and `docs/development-storage.md`: verify the LinuxData mount,
budget peak use, share SDK/caches, retire replaced intermediates and unused test instances, and
retain only named current environments plus required unique state and compact evidence.
Rollback of a storage move requires fresh free-space/in-use checks and a verified copy back;
do not simply remove compatibility links or reactivate any historical operation.

## Separate operational warning

At11:10UTC the local OWNER reconnect unit was failed/inactive, MainPID0, Result=timeout.
The previously authorized04:30UTC transport deadline is past. Cleanup did not extend grants,
restart forwarding, contact/change production or revalidate credentials/user traffic. Earlier
renewal/traffic receipts remain historical. RU→NL1 migration is not complete and is not resumed
by this storage task; its existing engineering queue and all unrelated gates remain unchanged.
