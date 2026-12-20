# Runtime14 marked pre-owner closure — isolated useful path qualified, deployment NO_GO

## Decision

The separate recovery code closes the reproduced post-intent/pre-owner DB-drift state in isolation,
without changing candidate `e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575`.
Both required entries pass through actual systemd/SSH, the unchanged serializer, native coordinator
and participant locks, SQLite, signer and independent material validation. Both are followed by a
new **timer-triggered** issuance, not an operator invocation, NOT_STARTED or NOOP.

The activation package is nevertheless **NO_GO / NOT_ADMITTED / NOT_APPLIED**, not READY_TO_APPLY.
Its remaining concrete boundary is production-compatible delivery of fresh independent participant
artifact/source observations to RU while its locks are held. The fixture reader's privileged route
is not available as a baseline credential RPC. A real pinned-SSH call to unchanged baseline node.py
with `action=preowner-observe` produces `RPC_SCHEMA`. The closure refuses with
`FRESH_OBSERVATION_UNKNOWN`; its original ACQUIRING transaction remains unchanged and the next
scheduled operation refuses replay. This is a demonstrated **adapter incompatibility**, not a new
production incident and not evidence that every possible operator read channel is unavailable.
The existing operator NEW adapter can read privileged state, but its bounded evidence delivery into
this RU recovery scope has not been implemented/qualified here. No new NL RPC privilege, NL source
update, credential transfer or general source-mismatch bypass is substituted.

New immutable review assessment:
`f46e9693ef4761db97d383bd117b1f4f77ae57ce6121b9ef72bdc23605c91b6c`.
The previous `2bb2eeeabca3237ca06f95874f6daf5b2b18d091f0697f421da9c5aefbcebcc9`
NO_GO and `cf062f2d…` REVIEW_ONLY packages are unchanged. The new package includes their candidate
payload, separately versioned recovery sources, executed fixture argv/unit readbacks and the new
counterexample. It does not label fixture `/lab` paths as production install commands.

## Exact closure contract and effects

`scripts/runtime14_preowner_recovery.py` accepts only schema1 records with the exact native field
set and `acquire_protocol=local-validated-intent-v1`:

- ACQUIRING with original first_cause null, or RECOVERY_REQUIRED with CONTROLLER_INTERRUPTED;
- acquired/quiesced empty, commit_decided false, exact operation and transaction SHA;
- original before_sha256 still hashes the unchanged before object;
- no owner, pending preparation/staging state, same-operation completion or archive on any role;
- unchanged predecessor material, policy and gateway identities; only RU database_sha256 may differ;
- fixed candidate RU / baseline NL and NL2 sources, current native admission and a fresh root-custodied
  operator scope (nonce, operation, paths, source/config bindings, observations, controller exit and
  owned renewal hold), bounded to 30 seconds. This is not a new credential lifetime or R2 clock.

The executable CLI hashes actual root-owned sources/API/configs and checks import origins. Independent
reader code checks file custody and actual bytes against the fixed source aggregates; it does not
accept an arbitrary node-declared source hash. The root-owned scope is a privileged operator input,
not an untrusted JSON authorization token. Its creation/delivery requires the qualified operator
channel; this missing production integration is why the package remains NO_GO.

Under the existing coordinator and RU native flocks, the procedure checks the original transaction,
reads/validates current native material, persists its own recovery intent with the original record,
then repeats native state and independent remote artifact observations before terminal. It rechecks
transaction identity, freshness, actual controller/cgroup exit, renewal hold, directory drain and
source/config binding. A separate bounded diagnostic preserves observer exit/stderr/response hash;
an absent reply never becomes fabricated evidence. No database or participant mutating RPC is called.

The only successful semantic change is native transaction metadata:
`ABORTED / MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS`, linked to the durable recovery intent.
The original before/before_sha256/first_cause remain unchanged. The new operator reason is separate.
The native last-receipt writer is used; there is no parallel ledger declaring APPLIED. No participant
owner, completion or archive is created, so participant cleanup is **NOT_APPLICABLE**, never CLEANED3/3.
DB, authority, user keys, grants, CRL/floors, policy, material and directory definitions are untouched.

### Why absence is sufficient in this narrow state

The exact native local-validated-intent-v1 transition persists ACQUIRING while holding the RU node
lock, after validating inspect but before writing its owner. Remote acquire follows successful RU
acquire. Native release/cleanup cannot erase an acquired owner without leaving durable completion
and archive evidence. The checked state whitelist excludes partial preparation and owner artifacts;
the same-operation archive/completion checks exclude a completed effect cycle. The transaction hash,
empty acquired/quiesced lists, no commit decision, source closure, finished controller/native locks,
two material observations and independent participant-state observations are all required together.
An absent owner alone is insufficient. For the post-recover entry, actual native recover fails at
RU acquire on the changed DB; attempted fences without owners reject, and current independent
observations still must prove the same empty state. Historical STALE_NODE_STATE incident rows are
not inferred from this newly generated registration.

### Wrapper, uncertainty and continuation

Bare closure is rejected. The CLI verifies its actual serializer parent process/argv, unchanged
serializer bytes and exact child argv. It runs in an owned transient service with checked
hardening and SSH binds. The serializer owns the directory-timer hold/drain/restore; the outer
operator owns the renewal hold. Successful child return is not successful restore or readiness.
`--read-terminal` verifies the original intent → terminal → native receipt chain as history,
without refreshing old observation timestamps or replaying effects. It grants no current admission.

| Failure boundary | Persisted outcome | Allowed next step |
| --- | --- | --- |
| Owner/partial/completion, foreign op/source/protocol, changed facts or transaction before intent | Original transaction; no closure intent/terminal | Retain own hold, independently inspect actual native effects; choose their applicable explicit recovery, not this closure |
| Transaction/state changes or observer loss after closure intent | Intent retained; marked nonterminal; next scheduled refuses | Independent readback and a new explicit reconciliation admission; **no rerun/automatic resume implemented** |
| Actual process exit after closure intent | ACQUIRING + intent, no terminal | Preserve evidence/hold; separate reconciliation required |
| Actual process exit after terminal, before receipt | Valid ABORTED terminal; missing/mismatched receipt remains UNKNOWN | Independently confirm terminal; do not replay closure or release hold as if receipt/restore were confirmed |
| Reply lost after durable receipt | Terminal and receipt verify as history | Read back wrapper/process/owned timer state before any release; never reinstall/reclose |
| Real directory timer restore failure | Terminal preserved; wrapper exit1, timer inactive/masked in fixture | Keep renewal inactive; independently restore only the recorded own definition/prestate under explicit cleanup, then read back; no next issuance was run |

The current package intentionally has no automatic continuation for an interrupted closure intent
or a missing receipt. Those states remain explicit operator reconciliation gates, not a false
successful terminal or automatic fallback to the old auto-recovering runtime. A deployment review
must not hide these limitations. Pre-effect return to the old ExecStart remains forbidden over an
incomplete candidate operation; no rollback command was executed in this block.

## Qualification of the final code

Final common source capsule manifest:
`4ff7f87e222c1a5c48501436905190aadb8cad2d4c1b07539983268ec5199268`.
The installed 14-module baseline, API and serializer are the same fixed inputs as the preceding
activation report; no maintenance24 or production runtime substitution occurred.

**SOURCE / OFFLINE:** 27 addressed exact-runtime tests pass. A separate process commits a real
registration after native fsync(ACQUIRING); the actual controller exits73 before owner. Tests cover
both entries and subsequent native issuance; existing/remote owner, partial artifact/completion,
material/policy/gateway difference, foreign operation/protocol/source, stale/mismatched observation,
transaction changes before/during closure, lost response and three actual exit77 crash boundaries.
They retain real SQLite/filesystem/native-lock outcomes. Their Rpc and Barrier objects are explicitly
source fixtures; they are not physical systemd/SSH admission. No unchanged large historical suite
was rerun. Existing candidate late-COMMITTED semantics remain byte-identical and are not reclassified.

**PHYSICAL FIXTURE:** four new final cases run with real systemd, OpenSSH/pins, native processes,
root-owned files, mount hardening, real signing/DB and independently validated material:

| Fresh case | Actual closure/wrapper | Following operation and material | Timer result |
| --- | --- | --- | --- |
| Direct ACQUIRING after controller death + real registration | Exit0; ABORTED, no participant effects | Distinct real timer issuance COMMITTED/CLEANED3/3; CRL2→3; registration retained | Directory active/restored; renewal own prestate retained until explicit next test timer |
| After unsuccessful old explicit recover | Old recover75/CONTROLLER_INTERRUPTED; new closure0, original cause retained | Distinct real timer issuance COMMITTED/CLEANED3/3; CRL2→3; registration retained | Directory active/restored |
| Restore failure after durable terminal/receipt | Child terminal valid, serializer exit1 | NOT_RUN; terminal not rewritten | Real owned fixture timer definition masked at synchronized boundary; inactive/UNKNOWN restore, renewal held |
| Baseline native RPC used for new independent reader | RPC_SCHEMA → FRESH_OBSERVATION_UNKNOWN; wrapper exit1 | No terminal; subsequent actual scheduled invocation refuses/no replay | Directory restored; renewal remains inactive |

Both positive cases include actual baseline issuance/CLEANED3, candidate activation, exact ExecStart
drop-in, daemon-reload, effective serializer/child argv, original controller exit, blocked scheduled
invocation, new explicit serialized closure, independent terminal readback and the next separate timer.
They verify signatures/pinned trust, increasing CRL, gateway/floor coherence and both directory
copies against RU. This is not a product client test, full KVM3 run or production acceptance.

Fixture differences remain explicit: Ubuntu24.04/systemd255/OpenSSH9.6, three separate role roots and
host keys on loopback in one isolated container rather than separate production hosts, own disposable
authority/identities/DB, idle HTTP/sync workloads, two-second test timer, aged-but-valid newly generated
test material and a test directory publisher. No OS-clock change. The privileged fixture-only reader
envelope is not an installed production action; the fourth scenario proves why that distinction is
material. OWNER socket/PAM/agent custody and production publisher behavior are not qualified here.

## Package, preservation and production

`scripts/package_runtime14_preowner_review.py` validates the unchanged previous assessment, final
source manifests, archived actual command/results and all four outcomes before creating a new
exclusive, fsynced package. It includes the unchanged RU candidate payload and three separately
hashed helper/verifier files. Proposed additional helper location is
`/var/lib/fc-profile-control/preowner-closure-3389930b033daab5`;
all new target preimages still require **actual absence at fresh admission**. No live absence or
installation is inferred from this offline preparation. Source checksums are in
[the safe manifest](runtime14-preowner-closure-manifest.json).

The minimal eventual scope remains RU-only, with separate versioned helper bytes, the original
two proposed candidate configs and one owned ExecStart drop-in, existing serializer/coordinator/
native locks and no NL source/config change. A complete production command set is **not admitted**
until the observer transport and explicit uncertainty-continuation gates above are closed. The
package contains the commands actually executed in isolation, not shell-syntax-only claims of
production readiness. Do not copy fixture credentials or broaden the RPC allowlist to make it pass.

Private capsules, scope/intent/terminal/native receipts, RPC/journals, authority/DB, OS exits, archive
metadata and historical UNKNOWN/NO_GO are retained outside Git. Seven proven completed own containers
were removed after stopped/mount/label/reference checks and full archive byte/metadata verification;
their authority remains in private archives. Failed/unknown originals remain stopped and retained.
The new registry verifies 5,344 inherited protected files and adds 1,671 files, retaining43 pins.
Shared images/volumes and historical CAS/pins are untouched. No VM image was built or removed.

**PRODUCTION:** only a bounded read-only unit/pin observation at15:26:53UTC. Installed baseline
renewal remains unchanged, last actual invocation15:21:49–15:22:05UTC exit0, directory
15:26:33–15:26:39 exit0, both timers enabled/active/waiting. This is not new issuance/material/client
proof. Last accepted CRL27633 still has expiry20December17:07:27UTC and due15:37:27UTC. First completed
post-due strict observation remains PENDING; about15:51:49 is only a cadence forecast. No tick was
awaited, no manual renewal or production apply occurred. OWNER21December08:59:59UTC,
HTTP08:59:30/cutoff06:59:59 and separate NL2 trafficFAIL are unchanged.

R2 remains its saved checkpoint. No delegation/worktree, full VM image/run, R2 natural-run or finite
successor was started. Server renewal/directory/registration/control with the laptop off remains the
autonomy completion criterion; an operator-dependent recovery fixture cannot establish it.
