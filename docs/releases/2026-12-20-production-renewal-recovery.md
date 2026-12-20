# 20 December — targeted production renewal recovery

## Result and scope

**PRODUCTION recovery confirmed**, with fresh NL1 client acceptance. R2 development is paused.
No new full VM attempt, images, natural-run R2, finite successor, operator-admin package or unfinished
R2 derivative was applied. Product versions, public catalogs/installers and release signatures did
not change. This report supersedes the12:10 incident status, not historical UNKNOWN evidence.

- Failed operation: `scheduled-1797767659-ad772f08916614ab`.
- Original transaction SHA256: `767b06ffa888d26c5fa431a6174f59098096b6fd1725336eecd18c479917478f`.
- New successful issuance: `scheduled-1797772002-fee659554644c494`.
- New transaction SHA256: `78ef7a06dcdeb0a4ec127a5093a4aed68b2ebacfec98705799ba8ef562f3f85e`.
- CRL27633 and both new leaf certificates: issued20December13:07:27UTC, expire17:07:27UTC.
- Next policy due15:37:27UTC: expiry minus installed90-minute leaf/CRL threshold. Future issuance
  is not observed or claimed. A read-only installed-policy evaluation returns NOOP, not new issuance.
- Finite transport OWNER unchanged: `recovery-20261220-090544-1c6a81ae`, expiry21December08:59:59UTC,
  HTTP stop08:59:30, organizational cutoff06:59:59. No extension of old resources or receipts.

## Established failure boundary

Fresh independent RU/NL1/NL2 observations at12:56UTC still find RECOVERY_REQUIRED,
commit_decided=false, first_cause=STALE_NODE_STATE. The last failed service exits75; materials
are still CRL27632/leaf expiring13:09:36. These are fresh observations, not the09:31 strict PASS.

Installed ExecStart invokes the existing RU serializer and runtime14. All three live node constructs
verify source digest `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
Controller config remains `a3fae10e013b770bf4edf1e18ceec3046c4670feee784f3f567ea0a256c30801`;
serializer remains `9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353`.
The installed14-module closure was fetched/verified privately. Several repository maintenance
modules differ; they were **not** substituted for installed runtime14.

The recorded acquired/quiesced lists are empty. Runtime14 orders local RU acquire before any remote
acquire. Its STALE_NODE_STATE check precedes the owner write; controller exception handling retains
that cause. No node has the operation's owner, pending/preparation/staging artifacts, completed entry
or archive. The retained coordinator plan belongs to a different historical operation. No readiness
claim is inferred merely from absent owners: source order, transaction, state inventories and current
material equality are checked together.

Current inspect differs from record.before only in RU database_sha256; files, policy and gateway
identities match on all nodes. The precise historical row/change and first failing inspect timestamp
were not retained and remain UNKNOWN. A bounded journal query timed out; this does not establish a
transport cause. OWNER NRestarts37 is not attributed as the cause. The proven currently blocking
boundary is RU acquire against the stale database snapshot, before ownership/material effects.

## Narrow recovery contract and effects

The old helpers do not fit: reconcile requires ACQUIRED RU ownership; abort_unacquired requires
OPERATION_BUSY, not STALE_NODE_STATE; connect recovery requires a COMMITTED predecessor.
Neither first_cause nor owner was fabricated to satisfy them.

Separate `scripts/abort_unstarted_runtime14.py` requires RU-first three-node/all-activated context,
exact transaction hash/shape, unchanged original before hash, empty ownership/artifact/completion
state, independent source-bound fresh per-node observations with one request nonce, unchanged
non-database facts/predecessor/grants and no pending revocations. Native coordinator and node locks
protect the decision. The caller must supply independently authenticated observations and exclude
writers; arbitrary caller JSON is not an admission mechanism or a standalone production CLI.

The reviewed wrapper uses the current NEW pinned adapter, owns explicit timer holds and executes
the utility **on RU**, in a separate transient service with the existing service's exact transport
mount bindings. It imports the installed runtime, not a host coordinator. One durable recovery intent
retains the original record and observations; the existing coordinator transaction becomes ABORTED
with the original STALE_NODE_STATE. Existing coordinator receipts are used. No new production ledger,
DB restoration, authority/trust/key changes, grant edits or reader changes are performed by closure.
Any existing recovery intent prohibits blind replay. A crash before terminal requires independent
reconciliation; a missing terminal receipt cannot report success. The utility is not a general
automatic retry or a preventive fix for normal acquire races. Applied utility SHA256:
`edfd9d5c40e28ef160b4bcf817ca8a8e03e89f1f046606b7fb38c70e95219c36`.

Before modifying effects, immutable review v2 SHA256 is
`35338e864c4f7ac51497a8c97cbf29cb1fc9322895217a1c833c22ae53bc62fc`.
It binds exact resources, transaction/config/source/entry hashes, ownership/preconditions and cleanup.
A separate immutable review binds the issuance/restore programs. The first wrapper's pre-write
timer-definition collection encountered an absent ExecStart property on a timer; independent
readback confirmed audit absent and timers still active. The corrected v2 explicitly handles
properties not applicable to timers; no consumed effect was repeated.

Dry-run and apply both exit0 with real installed RU→NL RPC reads. Independent observation confirms
ABORTED, original cause and absent owners3/3. A local summary assertion initially omitted the new
required terminal_result field; its retained readback was valid. The shell continued to the separate
issuance command, whose own exact terminal-hash/state guards passed. The assertion was corrected
against the complete expected terminal record; no false evidence or recovery replay was created.

Exactly one `systemctl start family-connect-credential-renewal.service` invokes the unchanged
ExecStart/serializer. This is **operator-triggered**, despite the controller-generated `scheduled-`
operation prefix. Full native acquire/quiesce/prepare/promote/commit/readback/directory/resume/cleanup
remains in the installed runtime. No prerequisites or guards are bypassed. All effects finish before
the old13:09:36 material expiry; the actual recovery did not require a fabricated validity extension.

## Independent acceptance

| UTC boundary | Evidence/result |
| --- | --- |
| 12:56 | Fresh RECOVERY_REQUIRED, CRL27632; no current operation archive3/3 |
| 13:05:00 | Own renewal/directory timer holds recorded; writers drained, definitions retained |
| 13:05:30 | Installed-runtime dry-run UNSTARTED_ABORTABLE, transient service exit0 |
| 13:06:21 | Narrow closure UNSTARTED_ABORTED, transient service exit0; original cause retained |
| 13:06:42.566–13:08:10.741 | One operator-triggered RU service run,88.175s, OS exit0 |
| 13:07:27 | Actual new CRL27633/leaf issuance, validity through17:07:27 |
| 13:08:41 | Unchanged strict helper: COMMITTED_CLEANED_CURRENT, trust/signatures/directories3/3 |
| 13:09:30 | Own timers restored; original file hashes, definitions and enablement unchanged |
| 13:11:00 | Fresh NL1 client PASS, unchanged own identity, exit0 |
| 13:11:31 | Post-restore unchanged strict PASS; same new committed issuance, no invented renewal |

Both gateways' leaf/CRL floors advance27632→27633; minimum_revision stays1. Pinned anchors and
authority validity remain unchanged. Both current directories validate and match RU copies.
Three independent node-state checks find only operation.lock/completed.json/archive at the active
state root; the new operation has CLEANED receipts and verified archives3/3, no current owner/intents.
Four NEW bindings, HTTP/load and current control route are verified. Both timers are active/enabled;
directory executes successfully after restore, including the13:14:50–56UTC run. Independent13:15:08
readback finds both transient recovery units unloaded, inactive and MainPID0. A future automatic
due issuance remains unproved.

The new issuance's before-database hash equals the recovery's fresh observed hash, **not** the failed
historical record.before hash. Independent current read verifies preservation of79 devices,
138 invites and2 restricted grants from the issuance preparation snapshot. User registrations were
not rolled back. Unrelated payments/subscriptions tables were not independently snapshotted; the
recovery performs no DB writes and installed renewal retains its existing restricted SQL scope.
The frozen strict helper's `NOT_ASSESSED_NO_ISSUANCE_PERFORMED` protected-row label describes that
read-only verifier's scope, not this operator action; it is retained unchanged, not promoted to PASS.

Fresh existing own-identity NL1 check obtains challenge/profile HTTP200, imports pinned bootstrap,
authenticates, passes DNS3/3 and HTTPS4/4, verifies expected NL1 egress and unchanged identity, exits0.
NL2's historical trafficFAIL is separate; its full repair or a fresh traffic PASS is not claimed.

## Qualification, custody and remaining work

SOURCE/OFFLINE:15 targeted tests pass before apply on the exact fetched installed14-module runtime,
using disposable fixture state and real durable filesystem operations. Positives cover current and
expired material under runtime14's existing all-activated predecessor contract, then real controller
issuance. Negatives cover foreign operation, owner/partial effect, changed transaction/source/material,
missing/stale/wrong-nonce observation, lost ACK and crashes after intent/terminal/receipt, with no replay.
Three additional closeout cases cover post-intent owner/transaction changes and failed terminal receipt:
18 tests total. The same18 cases also pass against repository runtime for compatibility, separately
from the installed-runtime qualification. This is not a full KVM admission or R2 natural-run test.

PHYSICAL R2: NOT_RUN in this block. Prior UNKNOWN/NO_GO and consumed attempts are unchanged.
PRODUCTION: actual applied recovery/issuance/strict/client results above. SOURCE fixture success alone
was not used as production acceptance.

Private evidence, exact runtime copies, immutable plans, original transaction, timer prestate, remote
audit, OS results and client receipts remain outside Git. Existing pins/CAS/authority/failure archives
are retained; no disk cleanup, raw-image removal or global pruning occurred. Only safe source/tests/
documentation are published. Frozen helpers, production sources/configs and signer custody stay intact.
There is no automatic rollback: after committed issuance, lowering floors or restoring the old
transaction/materials is forbidden. A future incident requires fresh independent state and an
applicable recovery branch; this consumed action must not be replayed.

Remaining: independently observe the next actual automatic due issuance when separately requested;
select a preventive fix for the runtime14 acquire race rather than repeated emergency rebasing.
R2 stays paused. Full server renewal, directory, registration and necessary control operations with
the laptop off remain the autonomy criterion, **not proved** by this finite recovery.
