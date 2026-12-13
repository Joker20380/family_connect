# OWNER-CONTINUITY-PRODUCTION-CONTRACT-R1

Source/offline contract, based on `2f68f85c3f45266c50901f2d1e4b73ef8ca9320d`.
This document is not a production runbook or permission to operate.
No SSH/systemd backend, grants installer, renewal invocation or execution CLI is provided.
`authorize_production()` always refuses with `PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED`.

## Status and trust boundary

- SOURCE: candidate issuer, strict completed inventory, isolated admission, generation reader,
  fourteen typed stage interfaces and conservative recovery classifiers implemented.
- OFFLINE: exercised against retained accepted inputs and deliberately synthetic successors.
- PHYSICAL: NOT_RUN. Production collect-to-switch timing and actual stage effects are not qualified here.
- PRODUCTION: NOT_ACCEPTED. This task does not complete 2B.1 or start 2B.2.
- Parallel SERIALIZED-PROCESS-EVIDENCE-R1, shared STATUS/PLAN/release report, existing execution,
  issuance, launch, sandbox, runtime14 and serializer implementations are unchanged.

`OfflineEvidence` is an explicitly constructible **test double**, not an attestation from a
running host. Its hash check proves only that the test evidence did not change. It never proves
owner consent, an SSH-agent signature, crypto validity or execution authority by itself.
All positive synthetic receipts retain `OFFLINE_CONTRACT_ONLY`, including NEXT WEEK.
Changing a marker cannot authorize anything: no production authorization provider exists.
Future production code MUST reject these schemas/scopes, rather than relabel their records.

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
2. `issue_candidate()` creates `fc-owner-production-candidate-v1` before inventory collection.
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
   inventory or admission. `fc-owner-offline-admission-v1` has no execution authorization.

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

`check_stage_boundary()` checks admission and the captured resource/OWNER/carrier/route fingerprint
before every stage through SWITCH_CONSUMERS. The future backend MUST read this state independently,
compare immediately before effects and check a fresh clock at the actual switch linearization point.
A successful entry check is not proof that a long-running effect completed before expiry.

After **confirmed complete** switch, only the prescribed verification/own-hold-restoration/acceptance
stages may proceed beyond the old inventory TTL. They require the original hash-bound admission,
a switch receipt inside its original window, all four bindings and fresh NEW readback. Old inventory
is not reissued. Waiting3–3.5 hours is modeled; old predecessor expiry while waiting forbids rollback
but does not by itself invalidate the still-current successor. No scheduled receipt means WAITING,
not acceptance. NEW expiry, missing evidence or ambiguous bindings means STOP/reconciliation.

### If staging does not fit120 seconds

STOP before another modifying action. The existing final-inventory path intentionally rejects even
own staged occupied resources. A compatible future **separate recheck epoch** must:

1. Preserve original candidate, inventory, admission, intents and the fact of already-created effects.
2. Collect new independent observations with a new collection start/finish and its own <=120s window.
3. Partition observed resources into foreign, verified-own staged and genuinely absent; never erase
   own resources from occupied to make them look free. Check each owned resource against durable
   intent, exact bytes/metadata and readback, retaining all predecessor resources.
4. Bind the new epoch to old admission/intent receipts and exact candidate, forbid repetition of applied
   stages, reject unresolved/UNKNOWN, re-evaluate headroom and obtain separate owner authorization.
5. Qualify this protocol physically before production. It is **not implemented or permitted by R1**;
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

`classify_switch()`, `waiting_state()`, `recovery_policy()` expose:
PRE_SWITCH, PARTIAL_SWITCH, SWITCHED_NOT_ACCEPTED, WAITING_FOR_SCHEDULED_RECEIPT,
ACCEPTED and RECONCILIATION_REQUIRED. A lost ACK always requires independent reconciliation,
even if a caller reports four NEW bindings. There is no automatic replay or destructive cleanup.
Pre-switch rollback eligibility additionally needs intact route/material/resource/hold evidence and
must precede the earliest HTTP dispatch boundary. This eligibility is not a rollback executor.
Partial switch and post-switch recovery are not automatically treated as rollback-safe.

## Fourteen-stage backend interface

`ProductionBackend` is a Protocol only: `inspect`, `persist_intent`, `execute_once`, `verify_readback`,
`persist_terminal`. There is no concrete implementation. `Intent` / `build_intent()` bind stage,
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
backend; R1 cannot authorize or perform the transition. Parallel 2B.1 acceptance remains an independent
deployment prerequisite. Proposed next task: **OWNER-CONTINUITY-PRODUCTION-BACKEND-R1**, separately authorized.

Still missing (interface names, not claims of existing code):

- `load_owner_authorization`, `verify_live_collector_provenance`, `reserve_operation_id` (durable
  consumed-operation ledger, not a network port reservation), `collect_stage_readback`.
- `install_successor_grants`, `start_parallel_owner`, `install_ru_route`, `verify_actual_agent`.
- `stage_consumers`, `qualify_consumers`, `install_login_launcher`, `restore_login_launcher`.
- `hold_owned_timers`, `drain_http`, `switch_consumers_once`, `verify_live_bindings`, `restore_owned_timers`.
- `observe_natural_scheduled_receipt`, `verify_current_material_independently`, `persist_accepted_generation`.
- `abort_before_switch`, `reconcile_partial_switch`, `reconcile_lost_ack`, `inspect_expiry_cleanup`,
  `retire_predecessor` with exact ancestor/successor ownership preservation. No eager retirement required.
- Real filesystem-durable intent/terminal implementation behind the Protocol; live recheck epochs only
  if measured bounded collect-to-switch cannot satisfy the original120s contract.

Estimate, not a guarantee: narrow backend source/offline4–8h; recovery/expiry work3–5h can overlap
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
  tests/test_owner_week_successor.py tests/test_owner_week_integration.py
git diff --check
```

The new test module forbids subprocess creation, sockets, os.system, spawn/exec/fork for every
positive and negative test. Reused fixtures are read-only; synthetic successor materials stay in memory.
Only private reader tests write their own small disposable files. No images, authority, grants,
accepted receipts or pins are patched. Results and storage accounting are retained privately outside
the worktree; integration into shared status documents is a later task.

Recorded offline gate, 2026-12-13: **259 PASS / 0 FAIL / 0 SKIP**, including115 new contract tests
and144 targeted successor/integration regressions (34.44s). Both control and identity lockfiles
match the reused interpreter environment. The four legacy omission reproductions are expected
synthetic accepts followed by strict-boundary refusals, not production findings. Production
connections/mutations: **0/0**. Physical qualification: **NOT_RUN**. This result is not production acceptance.
