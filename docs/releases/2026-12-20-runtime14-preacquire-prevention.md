# Runtime14 pre-acquire DB-drift prevention — 20 December 2026

Status: **SOURCE_FIXTURE_QUALIFIED / REVIEW_ONLY / NOT_INSTALLED**.
Selected continuation from `e6f38fa6daa8d356872d59938e4bd135ef62498d` in the same worktree.
No agents, new worktrees, production effects, full VM/images, R2 natural-run or finite successor.

## Exact baseline and scope

- Installed14-module closure: `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
- Installed API archive: `1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4`, 97,595 bytes.
- Separate candidate: `e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575`.
- Private review manifest: `cf062f2dbdf45a0a55a5db789339e9f100e972735f2f33e6c14d9be279413087`.
- Frozen runtime/helper bytes and existing pins are unchanged. No maintenance24 substitution.
  The first fixture-only runs used repository API imports; they are superseded for exact-origin
  qualification by runs loading the verified installed API archive. An unnecessary test-module
  import of current `restricted_admin` was removed by extracting the unchanged activation fixture;
  no production API was patched to make the fixture work.

Historical `scheduled-1797767659-ad772f08916614ab` stays ABORTED with STALE_NODE_STATE. Its precise
changed database row/time remains UNKNOWN. The new synthetic registration proves a failure class,
not the identity of that historical write. Consumed emergency recovery is not repeated.

## Reproduced defect and candidate

Baseline native sequence:

`ProductionController.run(scheduled=True)` → full read → second read under coordinator lock →
persist ACQUIRING → `LocalNode.call(acquire)` → `ProductionNode.acquire` → actual inspect differs
in database snapshot → STALE_NODE_STATE, before owner creation → RECOVERY_REQUIRED → native recover
tries the obsolete expected state again. The next scheduled invocation recovers the same transaction
instead of issuing a new one. All node owners/material effects remain absent in this counterexample.

Candidate sequence:

`run` → same full/admission reads → `LocalNode.acquire_scheduled` → **real native acquire**, holding
the existing nonblocking RU flock → completed/owner/artifact checks → unchanged full inspect equality
including database_sha256 → callback persists ACQUIRING with existing atomic/fsync → native owner
creation → remaining participants/quiesce/prepare/sign/stage/promote/readbacks/commit/cleanup unchanged.

A synchronous STALE_NODE_STATE before that callback writes the existing coordinator receipt as
**NOT_STARTED**, with original cause/before binding. It does not create or rewrite transaction.json,
does not claim a global ABORTED terminal, and does not retry acquire or start another operation in
the same invocation. The prior COMMITTED transaction is preserved byte-for-byte. The existing CLI
success whitelist does not include NOT_STARTED, so it remains a non-success exit75, not NOOP.
A separate future scheduled invocation collects fresh state and creates its own operation.

The protocol marker `local-validated-intent-v1` identifies new scheduled transactions. Exceptions
after intent but before confirmed terminal persist RECOVERY_REQUIRED, without automatically calling mutating recovery. An
incomplete marked transaction blocks the next scheduled entry with
`OPERATOR_RECOVERY_REQUIRED_NO_REPLAY`; explicit evidence-driven operator recovery remains separate.
Transaction preimages are checked under the coordinator lock, again immediately before intent,
after intent, and before failure persistence. A changed transaction is not overwritten.
An error after the durable COMMITTED terminal returns TERMINAL_RESULT_READBACK_REQUIRED without
rewriting that accepted terminal; the late-ACK test independently verifies the retained transaction.

This is **not atomic exclusion of database writers** and not universal abort/rebase. Lock order is
coordinator flock → RU native flock → ordinary database snapshot read; no database write lock is
held across remote calls or service quiescence. A real write after durable intent is deliberately
tested: it survives, later quiesce rejects stale state, and recovery requirement remains. The change
addresses the proven pre-acquire validation refusal, not every possible later database race.
No DB rollback, ignored hash, validity adjustment, new authority, new ledger or uncertain RPC replay.

## Qualification and measured boundaries

The launcher verifies every imported runtime module's origin and the installed API digest/origins.
Registration uses real Access invite/challenge/transport proof/completion and SQLite commit in a
separate process, synchronized by a bounded pipe between final collection and actual native acquire.
Signers, authority, user identities, databases, filesystem states and material validation are real
but disposable; credential time is the existing controlled fixture clock, not production time.

| Check | Result and boundary |
| --- | --- |
| Exact installed baseline | 1 deterministic counterexample; RECOVERY_REQUIRED survives next scheduled invocation |
| Candidate | 29 addressed cases, no skipped checks; fresh issuance COMMITTED/CLEANED3/3 |
| Existing shared activation fixture | 3 targeted regression cases pass |
| Registration preservation | Concurrent devices/invites preserved; leaf/CRL advance; signatures, floors and directories independently read |
| Mixed sources | Candidate RU plus unchanged baseline NL1/NL2 in separate OS processes; 20 real dispatch calls per remote node |
| Crash/reconstruction | Actual exit73 after intent, owner, terminal, refusal receipt and terminal receipt; incomplete history blocks replay |
| Worker completion | Both remote fixture workers exit0 on stdin EOF; waitpid confirmed |
| Negatives | Lost ACK after RU/NL owner, partial artifacts, foreign/completed operation, other participant owner, changed transaction, later-stage error and receipt failure |

Transport doubles: original in-process Rpc for most cases; framed stdio instead of SSH for the mixed
source case. Systemd is the existing Barrier double, including directory generation on resume.
These tests do not qualify SSH authentication, real systemd service draining, installed root-owned
construct/config gates, or a full UID993/KVM composition. No expected APPLIED/STALE return is injected:
the actual equality check and runtime state machines produce the results.

Single comparable in-process fixture observations, including collection and the synchronized writer:

| Interval | Baseline | Candidate |
| --- | ---: | ---: |
| First scheduled refusal, wall monotonic elapsed | 42.605 ms | 36.781 ms |
| Native RU acquire invocations during that first call | 2, both pre-owner refusals | 1, pre-intent refusal |
| Next separate scheduled invocation | Remains RECOVERY_REQUIRED | COMMITTED/CLEANED3/3, 414.938 ms |

These are retained fixture measurements explaining control-flow differences, **not an SSH/systemd
latency improvement claim**, production budget, or evidence for full collect→SWITCH120s. No R2
profiling, transport reuse or caching change was made.

## Reproducible candidate and review package

Sources:

- `scripts/runtime14_preacquire_candidate.py`: rejects any non-exact baseline and mismatched textual
  preimages; derives14 files into a new private directory with independent manifest/fsync.
- `scripts/qualify_runtime14_preacquire.py`: fresh interpreter, exact runtime/API/remote source checks,
  addressed tests and retained import-origin report. Baseline and candidate run in separate processes.
- `scripts/runtime14_preacquire_review.py`: validates observed installed config preimages and prepares
  private versioned runtime/config/unit inputs. It has no network or apply operation.
- [Public source provenance](runtime14-preacquire-manifest.json) contains no authority or state.

Changed derived entrypoints:

| File | Candidate SHA256 |
| --- | --- |
| production_controller.py | 66514f66df8f13f28525087381c950ffc876c09a7b6728c9ded79597cf0c3d81 |
| production_node.py | 8af87d7bee80d7c507314094ee8f767f621971a9cf895edbbb9f3993d6c35203 |
| runtime_controller.py | bd72d156cbbed96b407bcf6e1c9015eabef8246f9f05b61139cd99dfdeb07c96 |

Example offline qualification, with existing private retained inputs (never commit these directories):

```sh
python scripts/runtime14_preacquire_candidate.py --baseline /private/runtime14 --output /private/candidate
python scripts/qualify_runtime14_preacquire.py --runtime /private/runtime14 --baseline --remote-runtime /private/runtime14 --api /private/installed-api.pyz --evidence /private/baseline-proof
python scripts/qualify_runtime14_preacquire.py --runtime /private/candidate --remote-runtime /private/runtime14 --api /private/installed-api.pyz --observations /private/observed-bindings --evidence /private/candidate-proof
python scripts/runtime14_preacquire_review.py --candidate /private/candidate --observations /private/observed-bindings --output /private/review
```

The package proposes **RU-only** staging at
`/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270`, preserving every frozen directory.
It includes14 source files, a new RU node config (only source_files/source_sha256 changed), a new
controller config (only node_config path changed), and bytes for one owned renewal.service ExecStart
drop-in. Installed serializer, API, database/coordinator paths, authority, directory service definition,
SSH key/host pins and OWNER lifetime remain unchanged. NL1/NL2 stay on the original closure/configs;
controller `nl_source_sha256` and `secondary.source_sha256` deliberately remain e9fd3175. This mixed
binding is actually exercised, not hidden behind a claim that one file updates the whole fleet.

Potential effects, **not executed or admitted here**:

1. Fresh terminal/owners/artifacts/source/unit/config readbacks and expiry/admission review.
2. Capture exact timer definitions/enablement/prestate; acquire only own renewal/directory holds and
   drain current writers with the accepted serializer/locks. Do not stop a writer just to pass.
3. Stage root-owned versioned RU files/configs, install the reviewed owned ExecStart drop-in, daemon-reload.
   No NL source binding or dispatcher update. Do not edit frozen observer pins; qualify a separate
   versioned RU verifier referencing the new package/config/source hash and effective unit command.
4. Independent source/import/config/unit readbacks, own-hold restoration, then actual scheduled material
   issuance/COMMITTED/CLEANED3/3 verification. Preserve NOOP versus issuance distinction.
5. Unknown outcome: stop effects, read native persisted state; no replay or automatic rollback. Before
   credential effects only, a separately admitted removal of the owned drop-in can restore old unit
   prestate. Never switch to the old auto-recovering runtime over an incomplete candidate operation.

Remaining rollout gates are exact versioned RU verifier/finite-scope admission and real installed
systemd/SSH activation. This concrete package is **NOT_ADMITTED / NOT_APPLIED**, not production GO.
The source task is complete; it does not silently select deployment or resume R2.

## Production and preservation

Read-only13:37:02–04UTC through the current NEW adapter confirms unchanged installed runtime14 and
the three pinned configs. Renewal timer enabled/active/waiting,15min OnUnitActiveSec; latest service
13:36:43–13:36:55UTC exit0, no current PID. Directory also completed13:36:46UTC. This service exit
is **not** independent proof of a new issuance, and is not reported as one.

Last independently accepted materials remain operator-triggered
`scheduled-1797772002-fee659554644c494`, CRL27633, strict13:11:31UTC, expiry17:07:27, due15:37:27.
Last NL1 client proof13:11:00 remains historical, not rerun here. First completed scheduled run after
15:37:27 is **PENDING**. The observed timer's next slot is around13:51:43; continuing that observed
cadence projects the first post-due slot around15:51:43, but future drift/start/result are UNKNOWN.
Do not wait for a tick or claim its result. NL2 trafficFAIL is separate.

OWNER expires21December08:59:59UTC, HTTP08:59:30, organizational cutoff06:59:59. No extension or new
finite scope. Protected authority, pins, CAS, raw retained failures, receipts and historical UNKNOWN
remain retained; private fixture/evidence/review files stay outside Git. No images or disk cleanup.
Autonomy still requires server renewal, directory, registration and required control operations
continuing with the laptop off; this block does not establish that, natural-run, or R2 acceptance.
