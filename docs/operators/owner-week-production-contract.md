# OWNER-CONTINUITY-PRODUCTION-CONTRACT-R1.1

Historical R1.1 source/offline contract, based on `2f68f85c3f45266c50901f2d1e4b73ef8ca9320d`.
This document is not a production runbook or permission to operate.
That original revision provided no SSH/systemd backend, grants installer, renewal invocation or execution CLI.
The original R1.1 `authorize_production()` was a rejecting boundary. The scoped development update
below adds signature verification, not an accepted production executor.

Current R2 implementation/physical status is maintained in the single
[native completion matrix](owner-successor-from-emergency.md#native-completion-matrix).
Native receipts/resolutions, generation writer/reader and lifecycle composition now exist in source;
physical19 is NO_GO and production applicability remains unqualified. Historical missing-feature
descriptions below are not current NOT_IMPLEMENTED claims.

## Backend checkpoint — 14 December 2026 (historical)

The paragraph above describes R1.1 itself. Its strict contract/ledger are integrated into dad9.
Companion `scripts/owner_week_backend_primitives.py` and `scripts/owner_week_production_backend.py`
provide concrete pinned helper calls, private byte-for-byte component preparation and the durable adapter,
but **not a complete applicable production backend**. See the [dated14-stage matrix](../releases/2026-12-12-owner-week-successor.md#owner-continuity-production-backend-r1--partial-source-checkpoint-14-december).

The only new CLI is a source/offline review. It installs an audit hook rejecting subprocess/network/exec
effects, writes a new private0700 directory's0600 files, and returns `status=NOT_READY` even on exit0.
`--apply` is not accepted. Inputs are retained source evidence, not fresh inventory or operator authorization.
The trust digest is the canonical JSON digest of the selected predecessor trust document; it grants no right
to execute a plan. The historical inventory timestamp is explicitly recorded, not silently refreshed.

```sh
PYTHONDONTWRITEBYTECODE=1 "$LOCKED_PYTHON" -B -m scripts.owner_week_production_backend \
  --trust "$RETAINED_TRUST" --trust-sha256 "$CANONICAL_TRUST_SHA256" \
  --inventory "$RETAINED_INVENTORY" --tools "$PINNED_WEEK_TOOLS" \
  --login-source "$PINNED_LOGIN_SOURCE" --output "$NEW_PRIVATE_REVIEW_DIRECTORY" \
  --operation "$UNUSED_SOURCE_REVIEW_ID" --nl1-port 50212 --nl2-port 50196
```

The review is **DIAGNOSTIC_RECIPES_NOT_AN_APPLICABLE_PLAN**. In particular:

- Unchanged `WEEK_GUARDS` requires the7December predecessor/SHA and ports49212/49196.
- Legacy `apply_phase(grants)` requires an earlier prepare receipt; the R1.1 resource/stage order cannot
  be implemented by blindly invoking these high-level phases in the new order.
- Legacy `build_carriers` requires a day-ceiling preimage. Existing weekly sources reject with
  `DAY_SOURCE_PREIMAGE`; use the accepted week-to-week renderer, not a second duration substitution.
- The accepted installed login source has fixed generation bindings; the qualified generalized installer
  is guest-only. Neither is silently repurposed as a production installer.
- Existing helper deadlines are unchanged. A120s check before dispatch is not a guard at the worker's
  actual switch; no inventory renewal/extension scheme is introduced.

`Backend` implements the five R1.1 protocol methods, preserving `OFFLINE_CONTRACT_ONLY` and authorization
`NONE`. `inspect` reads its local ledger; it does not pretend to have read production. `execute_once` and
all native primitive entry points keep the rejecting authorization boundary. A JSON boolean, CLI flag,
SHA, `OfflineEvidence`, source snapshot or fixture receipt cannot unlock them.

Each dispatch has an exclusive fsynced intent before an action and separate independent readback data.
Missing ACK, process death, incomplete terminal, changed source/target/argv or contradictory evidence
blocks replay. An observed native response is not `CONFIRMED_APPLIED`: its effect remains UNKNOWN until
the missing native semantic/provenance bridge exists. It cannot authorize the next modifying command.
R1.1-validated APPLIED terminal receipts also prohibit repeating that stage. No automatic rollback or retirement.

Timer readbacks preserve actual `UnitFileState`, own hold/prestate bindings and exact two-timer scope;
foreign, missing, already-restored or changed holds reject. Binding readbacks call the accepted verifier
for all four units and both live consumers, compare PID/InvocationID, and omit environment/raw argv.
WAITING requires the admitted timely switch and current stage/resource proof; NOOP is not issuance.
The final saved generation receipt is explicitly **offline**, not a production accepted-generation receipt.

## Scoped successor update — 14 December 2026

See the [current scoped matrix](owner-successor-from-emergency.md#native-completion-matrix).
The legacy diagnostics above remain historical limitations of the unchanged helper entrypoints,
not instructions to call them with a new schema. The scoped adapter now provides a native plan issuer,
finite/week rendering, grants-first composition, explicit current bindings, direct live collection,
worker-side same-RU-boot120s deadline and a bound login installer with stronger no-replay history.
At that checkpoint, native stage terminal translation and scoped finish/verifier integration were
incomplete. R2 subsequently implements them; final physical acceptance is still missing, and there
is no qualified APPLY CLI or production accepted-generation receipt.

`authorize_production(request)` now verifies a canonical effect-bound detached SSH signature against
the existing pinned operator public key, with a restricted namespace and expiry. No signature was
created in this development block. Without a real request it still rejects; test keys and
`OfflineEvidence` do not authorize production. Both StageExecutor and scoped primitive entry points
also require readiness, which remains NOT_READY. Native admission requires directly collected,
immutable in-process evidence, not deserialized offline JSON. This does not change `OFFLINE_CONTRACT_ONLY`
receipts into production receipts or grant acceptance to any historical UNKNOWN operation.

## Historical R1.1 status and trust boundary

- SOURCE: candidate issuer, strict completed inventory, isolated admission, generation reader,
  fourteen typed stage interfaces and conservative recovery classifiers implemented.
- OFFLINE: exercised against retained accepted inputs and deliberately synthetic successors.
- PHYSICAL: NOT_RUN. Production collect-to-switch timing and actual stage effects are not qualified here.
- PRODUCTION: NOT_ACCEPTED. This task does not complete 2B.1 or start 2B.2.
- Separate SERIALIZED-PROCESS-EVIDENCE-R1 work, shared STATUS/PLAN/release report, existing execution,
  issuance, launch, sandbox, runtime14 and serializer implementations are unchanged.

`OfflineEvidence` is an explicitly constructible **test double**, not an attestation from a
running host. Its hash check proves only that the test evidence did not change. It never proves
owner consent, an SSH-agent signature, crypto validity or execution authority by itself.
All positive synthetic receipts retain `OFFLINE_CONTRACT_ONLY`, including NEXT WEEK.
Changing a marker cannot authorize anything. The scoped signature verifier described above is a
separate requirement; it does not attest or upgrade these test-double records.
Production code MUST reject these schemas/scopes as authorization, rather than relabel their records.

The future executor must obtain an operation-specific owner authorization through the existing
trusted operator approval channel, independently of submitted JSON. That authorization must bind
the exact candidate, accepted predecessor, effect scope, trusted evidence provenance, deadlines
and consumed-operation ledger. It must not be inferred from knowledge of SHA256, a CLI flag,
arbitrary private file ownership, a successful simulation or this source commit. This iteration
introduces neither a long-lived key nor a separate PKI.

## API and immutable dependency graph

Implementation: `scripts/owner_week_production_contract.py`.
Tests: `tests/test_owner_week_production_contract.py`.

1. `load_legacy_predecessor()` delegates to the unchanged accepted legacy reader with an externally
   selected trust digest. It rejects a simulation descriptor. The resulting `Predecessor` is a
   source-analysis handle, not a bearer capability. Directly constructing the dataclass gives no authority.
2. `issue_candidate()` creates `fc-owner-production-candidate-v2` before inventory collection.
   It invokes unchanged `prepare_generation()` and `prepare_consumer_transition()` / approved
   AST renderer. The inner preparation retains all original simulation/install-disabled flags.
   The independent outer candidate binds the accepted operation, original plan/evidence hashes,
   lineage, owner/watchdog/agent configuration, distinct NL ports and identities, paths, units,
   sockets, proxies, grants restrictions, login launcher, four consumers and cleanup ownership.
3. `FrozenDocument` stores canonical immutable bytes; `.value` returns a new decoded value.
   `validate_candidate()` deterministically rebuilds the candidate against the predecessor and
   pinned renderer, checking the complete byte sequence, not selected permission flags.
   The actual OWNER runtime and approved helpers are retained byte-for-byte; controller runtime14
   has its distinct pinned aggregate `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
4. The unchanged collector still receives the inner generation. Its native `candidate_sha256`
   therefore remains the digest of that generation. `bind_collector_inventory()` wraps its
   **unmodified** output in `fc-owner-final-inventory-v1`, binding the exact outer plan and
   predecessor, plus the complete original collector digest. No timestamp is rewritten.
5. `validate_final_inventory()` checks this wrapper and every required native observation.
   `issue_offline_admission()` binds plan → final inventory → predecessor; the plan never embeds
   inventory or admission. `fc-owner-offline-admission-v2` has no execution authorization.

The candidate's consumer template is captured before final inventory. Its mounts, ExecStart and
EnvironmentFiles must match the later real observations. Templates are not reservations.
All dependent pinned source/helper hashes, the login source hash and this contract's own source
hash are embedded. A contract source change invalidates prior candidates; it does not upgrade them.
The generic NEXT WEEK reader still reuses the retained approved renderer bundle as immutable
software provenance, not as the next predecessor or a hardcoded 7 December operation.

## Final inventory: legacy observations and stricter boundary

On synthetic copies of a retained complete inventory, the original `validate_inventory()` admits
missing `result`, missing `finished_at`, a future `finished_at`, and missing `occupied.ports`.
These are reproduced in tests and are **not a production incident**.

The external collector supplies additional guarantees: it obtains strict current material proof,
the actual pinned OWNER/agent and launcher observation, reads RU and both NL, verifies accepted
grant receipts, four consumer namespaces and metadata, checks the OWNER again, then records finish.
It writes `readback.private.json` **before** its final validation and PASS marker. Therefore that
intermediate file is not completed inventory, even if its other hashes match.

New validation requires:

- Native schema, `read_only is True`, `reservation is False`, exact final result, integer timestamps
  (not bool), `plan.created <= started <= finished <= now < expires <= started + 120`.
- All four occupied categories at aggregate, RU and both NL scopes, with exact list element types;
  no missing list is defaulted to empty. Occupied staged or foreign resources cause refusal.
- RU/NL1/NL2 observations, accepted grants/expiry, active expiry timers, exact bound carrier bytes
  and ownership, all four consumer templates, actual load/HTTP process and wrapper evidence.
- OWNER runtime/config/InvocationID consistency with launcher readback; owned agent socket metadata
  and accepted public identity, supplied by the unchanged signature-checking collector.
- Both route sockets, all required maintenance/proxy units, scheduled scope, coherent nested
  diagnostic observations, observation timestamps within collection and no credential owners.
- Strict material source aggregate, COMMITTED transaction/custody, CLEANED3/3, common increasing
  sequence where required, trust-anchor evidence, unexpired leaf/CRL/CA and matching RU/NL directories.
  Floor/crypto verification remains the pinned strict verifier's responsibility, not a new fake verifier.

Arbitrary JSON without the explicit external evidence input is refused. In offline tests that input
is deliberately synthetic and grants **only offline validation**. A future live provenance adapter
must verify the pinned collector execution and its independently captured outputs; replacing that
adapter with a constructor accepting an arbitrary JSON digest is forbidden.

## Temporal contract

`WEEK=604800`, `MIN_HEADROOM=1800`, collector `MAX_AGE=120` are unchanged.
New expiry is creation + one week, forwarding expiry is expiry − 1, HTTP stop-dispatch is expiry − 30.
Overlap is not an extension of the old grant. Headroom 1800 passes; 1799 refuses.
Inventory age119 passes when other evidence remains current; age120 refuses. A16-second collection
leaves104 seconds; collection taking121 seconds refuses. No test refreshes old evidence timestamps
to obtain a new admission. Synthetic future scheduled materials are explicitly separate receipts.

`check_stage_boundary()` checks admission and stable predecessor OWNER/carrier/route bindings
before every stage through SWITCH_CONSUMERS. Occupied resources are checked separately against the
host-scoped candidate catalog and the ordered journal, rather than compared to an empty fingerprint.
Every stage, including post-switch stages, requires a complete independent resource readback.
The future backend MUST read this state independently,
compare immediately before effects and check a fresh clock at the actual switch linearization point.
A successful entry check is not proof that a long-running effect completed before expiry.

After **confirmed complete** switch, only the prescribed verification/own-hold-restoration/acceptance
stages may proceed beyond the old inventory TTL. They require the original hash-bound admission,
a switch receipt inside its original window, all four bindings and fresh NEW readback. Old inventory
is not reissued. Waiting3–3.5 hours is modeled; old predecessor expiry while waiting forbids rollback
but does not by itself invalidate the still-current successor. No scheduled receipt means WAITING,
not acceptance. NEW expiry, missing evidence or ambiguous bindings means STOP/reconciliation.

### If staging does not fit120 seconds

STOP before another modifying action. The initial final-inventory path rejects occupied candidate
resources; stage boundaries allow only proven own staged resources inside the original window.
No recheck epoch or timestamp extension is enabled. A future **separate recheck epoch** must:

1. Preserve original candidate, inventory, admission, intents and the fact of already-created effects.
2. Collect new independent observations with a new collection start/finish and its own <=120s window.
3. Partition observed resources into foreign, verified-own staged and genuinely absent; never erase
   own resources from occupied to make them look free. Check each owned resource against durable
   intent, exact bytes/metadata and readback, retaining all predecessor resources.
4. Bind the new epoch to old admission/intent receipts and exact candidate, forbid repetition of applied
   stages, reject unresolved/UNKNOWN, re-evaluate headroom and obtain separate owner authorization.
5. Qualify this protocol physically before production. It is **not implemented or permitted by R1.1**;
   merely making the old inventory's timestamp newer is not an implementation.

Total historical VM orchestration100–250s is not evidence that collect-to-switch exceeds120s.
Measure the actual interval after pure payload preparation, including collection and pre-switch effects.

## Accepted generation and recovery

`load_accepted_generation()` accepts only the known version and offline provenance. It reconstructs
the exact candidate, validates lineage, actual OWNER/launcher/agent bindings, all four consumers,
ordered stage terminals with durable intent hashes for mutations, both NL route proofs, exact own
timer restoration, authority/resource preservation readback and absence of UNKNOWN/unresolved intents.
It requires a distinct natural scheduled operation **after switch**, bound to NEW, a changed transaction,
COMMITTED/CLEANED3/3/no owners, increased common CRL, valid current materials and corresponding directories.
NOOP, an old-channel scheduled receipt, or missing evidence never establishes acceptance.
The accepted descriptor remains `OFFLINE_ACCEPTED_GENERATION`; OLD → NEW → NEXT WEEK tests do not
mint production authority or flip the inner preparation flags.

R1.1 uses `fc-owner-accepted-generation-v2`; unknown versions and old v1 receipts are not upgraded.
The reader takes the original completed inventory, its independent evidence and exact admission.
There is **no caller-supplied baseline argument**: baseline is extracted from that inventory at its
original admission time. Final CRL equal to the true baseline is NOOP even if a caller knows an older CRL.
Receipt → admission → inventory → candidate → predecessor, every intent/terminal and confirmed switch
are checked end-to-end. Switch must be at/after admission, strictly before its expiry, with1800s headroom
at the effect itself. Later observation does not revoke a timely switch or permit another switch.

`owner_week_transition_evidence.py` classifies ABSENT / VERIFIED_OWN_STAGED / FOREIGN / UNKNOWN.
An ownership label or matching port never suffices: the complete catalog, creating stage, operation,
plan/admission, intent scope, terminal digest and independent facts must agree. Facts bind metadata,
inode, component manifest, process PID/start ticks/boot/invocation or unit readback. Socket group identity
is retained from the admitted predecessor. A vanished confirmed resource, foreign owner, changed
metadata, missing readback, altered predecessor bindings or repeated completed stage refuses.
These are offline materialization constraints, not evidence that these paths/units are installed.

ACK requires `acknowledged is True`, exact operation/admission and durable switch intent/terminal,
with an agreeing independent four-consumer readback. Wrong types, missing/foreign receipts, identical
OLD/NEW, contradictory ACK/readback or lost ACK return RECONCILIATION_REQUIRED. No replay is offered.

Timer receipts require exactly two unique timer pairs: original state → own hold → restore → final
independent readback. Original states are in the switch intent; holds and restorations are in their
durable terminals. Enabled-runtime and disabled-but-manually-active remain distinct, and actual active
state must be restored. The retained collector does **not** collect UnitFileState: the future backend
must collect the additional original timer-state evidence independently, not default it from a label.

Journal sequence is a single local durable-ledger causal domain, not cross-machine monotonic time.
Intent precedes effect, terminal follows effect, and prerequisites precede the next intent; equal UTC
seconds are permitted only with ordered sequence values. No effect precedes admission. `effect_at`,
`terminal_at`, immutable `observed_at` and later `read_at` are distinct. Original receipts are not rewritten.

Pinned `fc_week_verify.strict_verify_current()` sets `started_at` immediately before its reads and
`observed_at` after them. Neither field is the scheduled-operation start. Its retained receipt does not
prove serializer/child execution or natural timer dispatch. R1.1 therefore requires separate correlated
launcher/child execution observations, operation start/finish and strict-verifier invocation/result
observations. `ExecutionObservation` is explicitly an **offline test double**, not production attestation.
Omitting it while supplying only a strict-result SHA refuses. Production provenance collection remains
unimplemented; no tests here execute a renewal or claim a real verifier invocation.

NEXT WEEK models49 intervening ordinary renewals, then a newly completed inventory with current
materials, a new OWNER invocation, generation-specific login/route bindings and a new admission.
Four-hour materials from the prior week, old admissions and old scheduled receipts cannot authorize
the second transition. Ancestor resources and RU-only authority are retained throughout.

`classify_switch()`, `waiting_state()`, `recovery_policy()` expose:
PRE_SWITCH, PARTIAL_SWITCH, SWITCHED_NOT_ACCEPTED, WAITING_FOR_SCHEDULED_RECEIPT,
ACCEPTED and RECONCILIATION_REQUIRED. A lost ACK always requires independent reconciliation,
even if a caller reports four NEW bindings. There is no automatic replay or destructive cleanup.
Pre-switch rollback eligibility additionally needs intact route/material/resource/hold evidence and
must precede the earliest HTTP dispatch boundary. This eligibility is not a rollback executor.
Partial switch and post-switch recovery are not automatically treated as rollback-safe.

## Fourteen-stage backend interface

`ProductionBackend` is a Protocol only: `inspect`, `persist_intent`, `execute_once`, `verify_readback`,
`persist_terminal`. R1.1 itself has no concrete implementation; R2 uses the existing `StageExecutor`,
not a replacement protocol. `Intent` / `build_intent()` bind stage,
operation, immutable plan, exact own resources, consumers where applicable and ancestor preservation.
Each `StageContract` requires independent readback and terminal receipt; every changing stage
requires durable intent, explicit scope, UNKNOWN handling and no automatic replay.

| Stage | Additional mandatory boundary |
|---|---|
| VALIDATE_PREDECESSOR | Accepted chain, approved immutable helpers |
| LIVE_PREFLIGHT | Complete final inventory, real agent signature, no writers |
| PREPARE_NEW_GENERATION | Accepted restrictions, fresh own paths, RU authority unchanged |
| STAGE_NEW_ROUTE | Actual grants, parallel OWNER, distinct ports/sockets |
| VERIFY_NEW_ROUTE | Both exact NL routes, stable OWNER InvocationID |
| STAGE_CONSUMERS | Four approved payloads, no live rebinding |
| QUALIFY_CONSUMERS | Four consumers × two NL, no mutations |
| PREPARE_LOGIN_LAUNCHER | Captured preimage; never restart an already-loaded OWNER |
| SWITCH_CONSUMERS | Durable own holds, no writers, HTTP drain, deadline at linearization |
| VERIFY_BINDINGS | Actual namespaces, all four NEW, no partial result |
| RESTORE_OWN_TIMERS | Exact own hold receipts only; foreign holds unchanged |
| OBSERVE_SCHEDULED_SERVICES | New natural operation, no manual renewal |
| VERIFY_CURRENT_MATERIAL | Independent pinned strict reader, CLEANED3/3, rising floors |
| ACCEPT_NEW_GENERATION | Every terminal, no UNKNOWN, all ancestors preserved |

## Remaining production functions / next task

First blocker: a separately reviewed trusted authorization/provenance adapter and a concrete narrow
backend; R1.1 cannot authorize or perform the transition. 2B.1 acceptance remains an independent
deployment prerequisite. Proposed next task: **OWNER-CONTINUITY-PRODUCTION-BACKEND-R1**, separately authorized.

Still missing (interface names, not claims of existing code):

- `load_owner_authorization`, `verify_live_collector_provenance`, production ledger integration
  (the offline local ledger is not a network port reservation), `collect_stage_readback`.
- `install_successor_grants`, `start_parallel_owner`, `install_ru_route`, `verify_actual_agent`.
- `stage_consumers`, `qualify_consumers`, `install_login_launcher`, `restore_login_launcher`.
- `hold_owned_timers`, `drain_http`, `switch_consumers_once`, `verify_live_bindings`, `restore_owned_timers`.
- `observe_natural_scheduled_receipt`, `verify_current_material_independently`, `persist_accepted_generation`.
- `abort_before_switch`, `reconcile_partial_switch`, `reconcile_lost_ack`, `inspect_expiry_cleanup`,
  `retire_predecessor` with exact ancestor/successor ownership preservation. No eager retirement required.
- Binding the offline ledger to trusted production provenance and its deployment custody; live recheck epochs only
  if measured bounded collect-to-switch cannot satisfy the original120s contract.

Estimate, not a guarantee: narrow backend source/offline4–8h; recovery/expiry work3–5h sequentially
after agreeing this interface; integrated physical qualification2–4h, then natural scheduled evidence
may require3–3.5h. Repeating unrelated accepted suites is not part of this estimate.

## Reproducible offline gate

Use the existing control + identity locked environment, not a new dependency bundle. Set
`FC_WEEK_SUCCESSOR_TRUST`, `FC_WEEK_SUCCESSOR_TOOLS`, `FC_WEEK_SUCCESSOR_INVENTORY` to retained private
accepted sources and the historical completed inventory. Missing private inputs are explicit SKIP,
never simulated PASS. No live collector is invoked.

```sh
PYTHONDONTWRITEBYTECODE=1 "$LOCKED_PYTHON" -m pytest -q -p no:cacheprovider \
  --basetemp="$OWN_PRIVATE_SCRATCH" \
  tests/test_owner_week_production_contract.py \
  tests/test_owner_week_durable_ledger.py \
  tests/test_owner_week_successor.py tests/test_owner_week_integration.py
git diff --check
```

The new test module forbids subprocess creation, sockets, os.system, spawn/exec/fork for every
positive and negative test. Reused fixtures are read-only; synthetic successor materials stay in memory.
Private reader and ledger tests write their own small disposable files. The ledger process-death test
starts two bounded local Python writers, denies network/system effects in each and exits one with37
after durable intent; this is not a development session, VM or renewal. No images, authority, grants,
accepted receipts or pins are patched. Results and storage accounting are retained privately outside
the worktree; integration into shared status documents is a later task.

Recorded offline gate, 2026-12-13: **259 PASS / 0 FAIL / 0 SKIP**, including115 new contract tests
and144 targeted successor/integration regressions (34.44s). Both control and identity lockfiles
match the reused interpreter environment. The four legacy omission reproductions are expected
synthetic accepts followed by strict-boundary refusals, not production findings. Production
connections/mutations: **0/0**. Physical qualification: **NOT_RUN**. This result is not production acceptance.

## Local durable ledger (R1.1)

`scripts/owner_week_durable_ledger.py` implements `reserve_operation_id`, `persist_intent`,
`persist_terminal`, `inspect_operation`, `load_pending`, `classify_recovery` on real private files.
Reservation and stage files use exclusive creation, O_NOFOLLOW directory traversal, UID/GID/mode and
hardlink checks. An advisory flock serializes independent cooperating writers. Files and directories
are fsynced; pending/uncertain markers survive interrupted writes. Original receipts are immutable:
no overwrite, automatic retry, destructive cleanup or automatic rollback. Truncated records and
unresolved intents classify RECONCILIATION_REQUIRED; unreadable pending state is not an empty list.
Even complete APPLIED records yield READBACK_ONLY, not permission to replay. APPLIED requires an
independent readback. UNKNOWN, PARTIAL and NOT_APPLIED prohibit the next modifying stage.

Scope remains OFFLINE_CONTRACT_ONLY. This ledger does not defend against the authorized filesystem
owner deliberately replacing all evidence, does not create owner authorization, and has no production
backend connection. Process termination, competing writers, fsync failure, symlinks, hardlinks,
permissions, foreign bindings and immutable-receipt preservation are tested on disposable directories.

R1.1 final source/offline gate, 2026-12-13: **341 PASS / 0 FAIL / 0 SKIP**, 119.21s;
the original259 cases remain covered, with82 additional cases (including19 real filesystem ledger cases).
The strengthened evidence-free PASS refusal was also checked separately:1 PASS (not an additional unique case).
All six retained R1 counterexamples now refuse or accept the corrected honest transition as intended.
Control24 and identity3 dependency pins match the reused interpreter. Diff/privacy checks PASS.
SOURCE PASS / OFFLINE PASS; PHYSICAL NOT_RUN / PRODUCTION NOT_ACCEPTED; connections/mutations0/0.
Single-session work only; no merge or automatic continuation is authorized by this result.
