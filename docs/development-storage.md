# Development storage / Хранение материалов разработки

Owner policy, 4 December 2026: large Family Connect development data belongs on
LinuxData. Retain what is needed to continue development, not every historical
SDK copy, build intermediate or emulator generation.

## Locations and capacity

- Repository: `/mnt/data/PycharmProjects/family_connect`; keep the current feature/main boundaries.
- New large scratch/build/test storage: `/mnt/data/family-connect-work`, with private state in
  owner-only directories. Do not copy entire SDKs into each task directory.
- Existing relocated OWNER data uses `family-connect-work/owner-home` with recorded compatibility
  paths. A relocation receipt, not the existence of this directory, proves which paths moved.
- Keep common OS/application settings and unrelated projects outside this operation.
  Do not move the shared Docker daemon or stop other applications to relocate FC caches.
- Before large downloads, builds, VM reservations or copies, measure free bytes and inodes on
  the actual filesystem. Account for simultaneous old/new copies and leave an explicit reserve.
  Stop before ENOSPC; a free-space figure on another partition is not a capacity PASS.
- Confirm `/mnt/data` is the mounted LinuxData filesystem, not an ordinary directory on `/`.
  Missing storage must fail closed instead of silently filling the system partition again.

As of4December12:19UTC,60 retained FC directories, including17 Git worktrees and the cleanup
audit, have moved from the system filesystem into `family-connect-work/owner-home`. Old OWNER
paths remain compatibility symlinks. Git registrations point to the relocated worktrees; the
active feature worktree is `owner-home/.codex/worktrees/dad9/family_connect` beneath that root.
The main repository/common Git metadata were already on LinuxData and remain there.
Shared Docker, OS/tool configuration and other projects were not moved or restarted.

## End-of-task cleanup

The13December cleanup strengthens this contract for **every** subsequent FC task:

- Record before/after `df -B1`, `df -i` and the mounted filesystem, including root even
  when the nominal output directory is on LinuxData. Resolve compatibility symlinks.
- Report net growth above1GiB, or a loss of more than10% of available headroom. Explain
  each retained object above1GiB, its operation, required consumers and retirement gate.
- Reuse shared SDKs and immutable base images. Do not copy the full repository, dependency
  environment or Docker export unless the execution contract requires that exact copy.
- Preserve minimal sufficient original evidence, manifests, hashes and unavailable inputs.
  A Git commit alone does not reconstruct untracked/ignored files or external dependencies.
- Clean up the task's own verified reproducible scratch after preserving its results.
  For a retained VM, name the unresolved effect and the evidence/authorization required
  before retirement. UNKNOWN is never removed to improve an exit code or free-space gate.
- Record physical allocation, not apparent size. Symlinks, hardlinks, shared layers and
  nested directory totals must not be added repeatedly. Sparse disk images still require
  the launcher's existing worst-case resource admission; sparse storage is not a new gate.

Read-only census: `python3 scripts/development_storage_audit.py /mnt/data --limit 30`.
Use a sufficiently privileged **read-only** observer for otherwise inaccessible directories;
`complete=false` and reported errors mean a partial inventory, not zero usage. The tool never
deletes or classifies a candidate as disposable. Directory rankings are nested/non-additive;
filesystem totals deduplicate hardlinks and do not traverse symlinks or different devices.
Keep raw inventories private because their filenames can disclose personal or test data.
No daemon, cron, automatic prune, image retirement or filesystem change is installed.

The13December cleanup recovered verified caches and unused reservations without deleting
the13 protected LOGIN/UNKNOWN disks. See
[`2026-12-13-storage-cleanup-r1.md`](releases/2026-12-13-storage-cleanup-r1.md).

13December R2 checkpoint: a fresh allocated-block census and narrowly scoped deletions recovered
574754816 net filesystem bytes.75 javac/test-extraction temporary trees were removed only after checking
their content types, packaged-library equality, retained APK hashes and live process/file/mapping references.
One completed compile container, two PASS fixture images and three exclusive COPY intermediates were removed
through Docker; no shared toolchain/base, volume or global cache prune.106 APKs and all current protected
chains remain. Root8.360GiB/LinuxData28.867GiB free at21:54UTC; development stays paused.
The R2 addendum in the same report records remaining consumers and exact retirement blockers. Deleting a
Snap download hardlink would not release its installed payload; Docker logical sizes are not filesystem gains.

1. Retain source changes in the correct Git branch and verify push; Git is not a backup of ignored files.
2. Record the current accepted artifact, source/hash, required inputs and compact test/failure receipts.
3. Remove superseded regenerable compilation caches/intermediates and checked duplicate downloads.
   Preserve published immutable versions and needed release/rollback binaries.
4. Retire unused emulator/VM instances when their named task ends. Keep only the active reference
   environments and any specifically required backing/state chain. Device state inside a deleted
   emulator is lost; state explicitly when it is intentionally retired rather than recoverable.
5. Preserve original UNKNOWN/failure evidence, but do not retain a full machine indefinitely merely
   because it once produced a report. Separate necessary evidence from disposable execution storage.
6. Report retained large objects and the reason/retirement condition. Do not create a new full backup
   of everything during cleanup, or silently start an age-based deletion daemon.

Before deletion, verify process, open-file, mount and backing dependencies; absence of a familiar
process name alone is insufficient. Preserve keys, vaults, product databases, current identities,
uncommitted source, current migration inputs and required release-signing/recovery material.
An ambiguous state directory is retained until its role is established, not deleted by filename.

## Relocation

Copy to LinuxData while retaining the original. Verify file contents, permissions, ownership,
symlinks, relevant attributes and any required reservation/backing bindings. Switch paths only
after verification and a fresh no-writer check, then remove the verified old copy. Use Git's
worktree repair/move mechanisms where applicable; do not reset/clean or reconstruct indexes.
Record changed storage bindings. A compatibility symlink preserves path resolution, not historical
inode or no-symlink qualification: revalidate strict launch gates before future use.
Do not treat relocation as deployment, authority transfer or acceptance of a historical operation.
