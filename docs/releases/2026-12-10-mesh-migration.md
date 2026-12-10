# RU → NL1 migration continuation — 10 December 2026

## Restored context and production audit

Work continues in the existing feature/dad9 worktree. Main is not used as the source
of migration changes. The local load-fix commit `da386d32` and uncommitted successor
reader/TLS adapter work are preserved. Remote entry SHA is `c30a6e14`.
The7/8December tools and installed login launcher match their retained SHA256 manifests.
The requested week tool is executed in read-only status mode, never reinstalled.

[Current production state](../PRODUCTION_STATE.md) separates the real OWNER-assisted
COMMITTED/CLEANED operation, finite route deadline and renewed NL1 IP certificate from
unaccepted listener/reload, user traffic and autonomous renewal. Private diagnostics are
retained at `/mnt/data/family-connect-work/mesh-migration-20261210`, mode0700.
No production writer is closed and no historical admission is replayed.

## CI lifecycle failure: identified race, not a flaky waiver

Exact runtime210a2c69 phase0 run47555446822/job145784521384 failed one test with
11080 passed/1351 skipped. The archived full log shows **one additional pending marker**
after SIGKILL, not loss or settlement of the original marker. Artifact15948348584 ZIP
SHA256 `cbcb5ed33b7d6742a165bde670d51c3a47e98a9169f6569e57ce6f8d34abab2e` is retained.

The synthetic fixture publishes socket `ready` in `server_activate`, before main calls
`delivery.update`. The test snapshots pending markers while the asynchronous delivery
thread may still enter its genuine gate operation. A later SIGKILL then preserves both
markers, correctly contradicting the test's unsynchronized one-marker snapshot.

The kill test now waits for an explicit barrier **inside** the actual admitted exchange.
The exchange cannot return before the parent releases it. Marker equality, missing
finished/store-closed sentinels, SIGKILL status and UNSETTLED_OPERATION assertions remain
unchanged. A companion graceful-stop test verifies those same pending markers persist
while delivery is blocked and only disappear after release and real store closure.
No production support code or safety guard is relaxed.

Local lockfile environment: Python3.14.4, control/identity/provisioning pins and hashed
LXMF install. `tests/test_support_lifecycle.py`:15 PASS/1 existing archive-only skip.
The first local invocation fails because the chosen LinuxData test path exceeds AF_UNIX's
length limit; retained separately. The corrected short LinuxData base is `/mnt/data/fc-t10`.
This local result does not replace the required GitHub Python3.13/full-suite/root gates.

## Scope, rollback and remaining checks

No product or public application version changes. No signing, installer/catalog publication,
production data/key copy, database overwrite or authority transfer has occurred.
No operational rollback is necessary for these source/test changes. Production remains on
its current RU authority and finite OWNER route; subsequent transfer must use fresh backups,
fences and forward recovery after any successor write. Final CI/full isolated operation,
normal NL1 API/client compatibility and natural OWNER-independent renewal remain open.
