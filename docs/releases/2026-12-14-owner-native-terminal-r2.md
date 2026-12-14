# OWNER-NATIVE-TERMINAL-CONTINUATION-R2

Base `00bbbf5c26e3b4f0669dbc2b6f9dd8c096602727`, existing dad9 worktree and upstream.
Development and isolated checks only. Emergency production OWNER is not replaced.
No product/client version, installed service, public artifact, catalog or policy changes.

## Intermediate source checkpoint

- `DurableDispatch` keeps the initial result immutable. Independent resolution records bind
  candidate, command/native-plan/source, admission, stage intent, command intent and original result;
  subsequent resolutions chain to their predecessor. The reader reevaluates semantic evidence.
- Missing ACK/result is UNKNOWN. A lost-process result can be recorded as UNKNOWN and independently
  resolved without changing history. No absence is classified NOT_APPLIED. A contradictory later
  observation supersedes effective acceptance with UNKNOWN, not rollback or replay.
- Existing directories are reused. Applied commands are skipped; a separate nonblocking execution
  lock excludes competing execution/resolution and is released on process death. The next unissued
  command requires a fresh boundary callback; independent late resolution does not renew120seconds.
- Stage ledger resolutions retain primary UNKNOWN/PARTIAL terminals and link original/evidence hashes.
  These are **storage primitives**, not a substitute for the still-missing native semantic terminal bridge.
- The NL-grant collector checks actual authorized-key content against exact scoped additions and
  preserved preimage, duplicate lines, file ownership, durable intent/backups, cleanup source,
  systemd unit ownership, executable and timer calendar. ACK/exit0/JSON verdicts are insufficient.
  Other native command stages explicitly reject `NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED`.
- Login installation records original absence, parents, file identities/hashes/modes, unit,
  enablement symlink, original OWNER identity and linger. Runtime entries require scoped paired
  records. Foreign/partial/unknown resources cannot authorize cleanup or restore.

## Checks and boundaries

436 targeted tests PASS,0 skips, with existing control+identity lockfile environment
`mesh-migration-20261210/test-venv`; both lockfiles independently match installed versions.
This run precedes a small additional login-reader hardening; its final focused99-test rerun PASS/0skips
includes command semantics, real process-death continuation, ledger and login catalog checks.
Initial exploratory system-Python runs were36PASS/4SKIP and56PASS/4SKIP; these are not the locked gate.
One new catalog-test run had21PASS/2FAIL from fixture mode/write permissions; fixtures were corrected,
and the complete436-test run includes those cases. Original logs remain private.

Real disposable child processes exercise death after effect/before ACK, after command result/before
acceptance, after first subcommand and after all commands/before stage terminal; restart and competing
processes never duplicate their filesystem effects. Late resolution cannot dispatch a new effect after
the original deadline. These tests are explicitly **OFFLINE_DISPOSABLE_FILES_ONLY**, not a physical
systemd/SSH/consumer switch, login, issuance, or full-native recovery qualification.

Private evidence: `/mnt/data/family-connect-work/owner-native-terminal-r2-20261214T1730Z/`.
Initial capacity: root8857276416bytes/8541348inodes; LinuxData21142167552bytes/18481481inodes.
LinuxData ext4 mount confirmed,42 retained pins reverified. No new VM, authority or image yet.

## Remaining mandatory gates

1. Per-command native semantic adapters for route, consumers, login, switch/bindings and timers;
   stage-terminal creation must consume their verified chain, never just command transport results.
2. Compound-stage fresh resource checks and downstream legacy-receipt views after a lost ACK.
3. Strict disposable admission with its own authority, target/runner/source bindings and network isolation;
   production signature/scope guards remain unchanged and readiness remains NOT_READY.
4. Native accepted-generation producer **and independent reader**, final live bindings/login/timers,
   actual new scheduled issuance/materials, and fresh next-generation health after intervening renewals.
5. Sealed final capsule and full physical `StageExecutor` execution, requested native process-death
   scenarios, OLD preservation, NL1/NL2, COMMITTED/CLEANED3/3/no owners, measured collect→switch and worker TTL.
6. Fresh immutable review packet. Earlier draft recovery20261214-164656-2eb2a2f9 is not an admission.

**Current verdict: PARTIAL / NO_GO.** No full physical report or native accepted-generation receipt
exists for this checkpoint. It must not be used as an APPLY packet. The selected task continues.
Production remains on emergency recovery20261214-123559-259a9be5/source9a110069,
forward expiry15December12:29:59UTC. Its last strict observation is16:31:05UTC, CRL27583,
expiry19:48:42UTC, due18:18:42UTC; the first subsequent natural issuance is not yet observed here.
Rollback is source-only to the recorded parent if separately selected; no production rollback is needed
or authorized. UNKNOWN/disposable failures must retain their exact state, not be retried under the same ID.
