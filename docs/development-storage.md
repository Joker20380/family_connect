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
