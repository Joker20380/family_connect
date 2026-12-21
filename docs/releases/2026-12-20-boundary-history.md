# Boundary-local verified history — qualification in progress

Scope: sequential work in the existing worktree, starting at1ad71cc6. No delegation, production
mutation, natural-run or reuse of a consumed operation. The latest allowance permits one new full
disposable diagnostic only after source, integration, capsule, preboot and storage gates.

## Historical refusal, read-only reconstruction

Operation recovery-20261220-224335-60039503 remains UNKNOWN/NO_GO. Its final
`collect_boundary(STAGE_CONSUMERS)` lasted6.742786845s and rejected the completed
PREPARE_NEW_GENERATION resource proof. The first latest resolution is command0/sequence7,
recorded_at1797806705; command1/sequence6 has the same recorded_at. The sequential route refresh
has recorded_at1797806706. Actual remote observed_at, resolution recorded_at and verification time
remain distinct. Exact guard-now was not persisted; the inferred whole-second rollover is not
presented as a newly observed historical timestamp.

The original stream contains19 backend inspect_locked calls,159 historical evaluations,
four new-evidence evaluations,179 semantic verifier calls including nested evaluations,
256 DurableLedger.read calls, four writes and60 fsync calls in that boundary. Original inspect,
terminal-prefix, canonical/hash and all source-file read counts were not instrumented separately;
their exact counts remain UNKNOWN. New diagnostics capture the actual supplied guard-now,
wall/monotonic check times, resolution identity, recorded_at and age without changing the guard.

| Historical interval | Seconds | Interpretation |
| --- | ---: | --- |
| Full initial collection → first refusal |89.565259461|Not collect→SWITCH |
| Last boundary |6.742786845|Includes nested intervals below |
| Remote command batch |1.664990742|Fresh reads, not cached |
| Sequential grant/route resolution refresh |1.156352920|Before resource proof |
| Full-prefix local semantic partition |22.698549708|Not an achievable-saving claim |

## Candidate contract

An ephemeral in-process scope fully validates grant/route history before the command live-read.
Later checks compare original ledger files' exact bytes, identity and custody, directory and lock
identities, catalog/admission/stage bindings, verifier implementation and source bytes. Matching
dependency readers share only this same scope; target or command text alone is insufficient.
There is no serialized verified flag or cross-boundary cache.

Any historical UNKNOWN excludes the entire chain from reuse, even if a later record is APPLIED.
A new UNKNOWN invalidates all aliases of the active scope; normal complete journal verification
resumes. Records are not filtered out. An addressed regression exposed an invalid interval-only
check of malformed UNKNOWN evidence; it is fixed by this conservative eligibility rule, not by
inventing an observation or suppressing semantic verification.

Fresh readbacks still receive normal semantic evaluation. Durable write/fsync is unchanged.
Own resolution additions enter the scope only after a complete old-content comparison, exact
new-file comparison and sequence validation. Unexpected append, old-record mutation or uncertain
write prevents continuation. Cached terminal-prefix proofs describe the originally accepted prefix,
never a new remote observation. Expiry predicates are rechecked, not memoized.

Initial/predecessor, consumer and full-login verifiers with external dependencies are deliberately
not treated as pure grant/route history. Historical login verification does not recover a controller,
pidfd or fresh witness. Reconstruction starts without verified history. Frozen primitives and pins
remain byte-identical; only the backend's versioned composition and diagnostics are changed.

## Qualification and deployment boundary

SOURCE fixture transport, resource inventory and authorization delivery are explicit doubles;
executor methods, catalog, semantics, durable ledger and locking are real. The36-case matrix passes,
including completed history with empty/partial/full pending prefixes, repeated inspect, alias expiry,
reconstruction, actual other-process mutation, same-size changes/replacement/deletion, unexpected
append/sequence and source/catalog/admission/terminal mismatches. Missing/short/contradictory new
readbacks remain UNKNOWN; an own new resolution cannot conceal an old-record change during fsync.
The next modifying call is absent on rejection; successful modifying calls occur exactly once.
All60 pending-boundary cases pass on the final code, plus27 targeted semantic regressions and23
mixed-runtime/lifetime regressions. Six diagnostic-format cases and11 refresh regressions also
passed during qualification. A legacy
collector fixture returned fake dispatch namespaces without execution locks. Its nine scenarios
are migrated to real dispatches/initial-stage ledgers; no target method, terminal or semantic result
is stubbed. Only external transport/inventory/authorization and injected I/O/clock faults remain
fixture boundaries. Final qualification includes the tightened dependency-source/UNKNOWN rules:
90 combined cases plus six reconstruction/inventory cases, and a separate four-case matched run.

## Matched SOURCE measurement

Exact original backend743763a6 is loaded from checkpoint1ad71cc6; final candidate and original use
the same fixture, callbacks and workload. Runs are sequential with no concurrent archive workload.
Both histories contain the actual first five completed stages, are larger than the retained
1,661,855-byte/32-resolution history, and perform one real fresh STAGE_CONSUMERS boundary.
No remote-response cache or semantic APPLIED stub is used. Transport/admission remain SOURCE doubles.

| History / metric | Original | Candidate | Difference |
| --- | ---: | ---: | ---: |
|44 resolutions,1,725,062B: full boundary |2.948260s|2.446803s|0.501457s less |
|64 resolutions,2,042,424B: full boundary |3.708472s|2.481597s|1.226875s less |
|Historical evaluations,44 /64 |324 /484|50 /70|274 /414 fewer |
|New-evidence evaluations |4|4|unchanged |
|Terminal-prefix evaluations |9|5|four repeated validations avoided |
|inspect / inspect_locked |20 /26|24 /32|extra content checks, not skipped reads |
|Ledger reads,44 /64 |564 /724|234 /254|330 /470 fewer |
|File read calls,44 /64 |9,070 /9,230|9,746 /10,026|exact source/content checks retained |
|canonical calls,44 /64 |4,730 /6,730|1,185 /1,435|3,545 /5,295 fewer |
|sha calls,44 /64 |3,804 /5,484|878 /1,088|2,926 /4,396 fewer |
|digest calls,44 /64 |10,305 /14,145|3,330 /3,810|6,975 /10,335 fewer |
|fsync calls |20|20|unchanged |

These are instrumented SOURCE boundary costs, not full-R2 savings or uninstrumented latency.
Separate deterministic runs advance the test clock by80ms per actual historical evaluation:
the original completed proof rejects NATIVE_RESOURCE_READBACK_STALE for both history depths;
the candidate completes the same genuine boundary without changing timestamps or guards.
Those clock-injection runs are correctness counterexamples, not physical timing estimates.
The historical22.698550s semantic partition is not claimed as eliminated. Login, SWITCH and final
independent confirmation still require physical measurement; unobserved costs remain UNKNOWN.

## Storage and continuity

Qualified lossless work reclaims2,886,148,096 allocated bytes net: previous stopped failure images
1,874,837,504B, six capacity gzip→XZ representations526,524,416B and three stopped native18 images
to existing CAS484,786,176B. Full decoded hash/length, custody, stable originals, references and fsync
are checked. Failure archives and CAS have actual complete restoration/reader proofs; capacity XZ
uses the existing qualified full decode-to-hash/length restoration reader. Logical image bytes,
original receipts, authority and UNKNOWN outcomes remain unchanged. No shared prune/root migration.
Fresh post-work free space16,777,756,672B projects13,027,756,672B after2.8GB retained images and950MB
evidence/archive reserve. Build peak forecast8.5GB; actual final-image >12GiB remains mandatory.

PHYSICAL: new diagnostic NOT_RUN; allowance UNUSED. Capsule/final-image/storage gates pending.
PRODUCTION: bounded unchanged strict through the current NEW adapter at21December00:08:46 confirms
scheduled-1797811634-4667f3a3c04d37ba, CRL27637, COMMITTED/CLEANED3/3, no owners, pinned trust and
current matching directories. Actual renewal invocation00:07:14–00:08:22 exits0; directory then
completes00:08:27 and both timers are waiting. Expiry21December04:07:42UTC, due02:37:42UTC.
OWNER expiry21December08:59:59UTC; cutoff06:59:59UTC. No manual renewal or observer replay.
NL1 last separate client result19:42:25 remains historical. NL2 traffic FAIL and old observer UNKNOWN
remain separate. R2 acceptance and laptop-off autonomy are not established.
