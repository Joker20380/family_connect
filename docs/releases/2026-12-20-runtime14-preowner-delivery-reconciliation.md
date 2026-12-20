# Runtime14 pre-owner delivery and explicit reconciliation — 20 December 2026

## Scope and classification

Continuation of `5eadb7c6`; same worktree, no delegation. Candidate `e286fc42` and baseline
`e9fd3175` are unchanged. Production remains on baseline. This is installation/recovery
qualification, **not production acceptance, R2 acceptance or laptop-off autonomy**.
No production apply, holds, manual renewal, finite successor, VM images or full KVM run.
Earlier assessments `cf062f2d`, `2bb2eeea`, `f46e9693` and their UNKNOWN/NO_GO outcomes remain immutable.

New private package **268a01346896d0a92ac23ad8134abec9ee1603ed7b29f77ec23a132c049ed558** is
**READY_TO_APPLY**, subject to fresh live admission; it is NOT_INSTALLED. Its exact source/qualification hashes
are in [the sanitized manifest](runtime14-preowner-delivery-manifest.json). Credentials, test
authority, configuration bytes, full commands and raw receipts remain outside Git.

## Actual observation path

The accepted NEW `fc_week_route` adapter exposes the frozen transport's `remote_json` and
`_ssh_argv`. Qualification compares their code/constants/names with that frozen implementation,
including `local_binding`, `write_new`, `canonical` and `require`. The existing operator root-SSH
channel sends the sealed reader via stdin to the pinned interpreter. It checks SSH executable,
identity and known-hosts bindings, exact target/argv, source bytes, bounded subprocess exit and
JSON result. ForwardAgent remains disabled. No privileged action was added to baseline credential
RPC; no helper was installed on production NL and no operator key/agent was transferred to RU.

Real production read-only capability checks used that NEW adapter: NL1 1.152335s and NL2 1.384797s;
remote reader intervals 0.471046s and 0.440682s. Both verified actual baseline/config bytes and
authenticated interval containment. These are capabilities, **not closure admission**.

`runtime14_preowner_delivery.py` implements only the one-shot observation mailbox. The lock-owning
RU process writes a fresh post-intent challenge; the operator makes new independent NL reads and
delivers one response through the same root channel. Operation/transaction/scope/phase/challenge/
sequence/role/target/reader/runtime/config/path bindings and authenticated intervals are checked.
The original 30s scope is never renewed. Admission observations cannot be resent as post-intent
observations. RU facts are read inside the existing coordinator/RU locks, not through an external
reader recursively acquiring the RU lock. Partial/stale/foreign/late responses retain UNKNOWN and holds.

## Reconciliation and no replay

| State | Actual action | Preserved / prohibited |
|---|---|---|
| A: original intent, no terminal | Fresh admission, fresh NL reads; one metadata terminal and native receipt | Original intent/before/first cause unchanged; no acquire/prepare/promote |
| B: terminal, missing receipt | Verify original intent→terminal; invoke native receipt writer only | Terminal bytes unchanged; no closure repeat |
| C: terminal and receipt, reply/restore uncertain | Verify history and current resources; reconcile readiness only | Neither terminal nor native receipt rewritten |

Every reconciliation has its own durable intent/proof and a new admission referencing the original
intent hash. A new scope does not refresh the original history. Changed transaction, owner, participant
effect/completion, material/policy/gateway, source or expired scope refuses continuation.
The empty operation remains ABORTED / MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS, not NOT_STARTED
and not CLEANED3/3. Only the subsequent real issuance has participant cleanup receipts.

The unchanged serializer runs in an owned transient service with checked hardening/transport and
exact parent/child argv. Launcher success is not child success: actual ExecMainCode/Status,
InvocationID, PID and cgroup are read independently. `--remain-after-exit` retains the identity;
file stdout/stderr replaces the unsafe `--pipe --wait` combination for this retained unit.

Directory restore checks the original owned prestate, unchanged definition/enablement, successful
C wrapper exit, empty workers and confirmed terminal/receipt. Cleanup verifies typed empty D-Bus
ExecStop/ExecStopPost before stopping only owned invocations; failed owned units need reset-failed,
not restart. The D-Bus property shape was also checked read-only on production systemd259.
An independent guarded renewal-release command requires the same fresh C proof and confirmed wrapper
cleanup; it restores only the recorded own prestate. A durable release intent prevents blind replay.
An unknown start/restore requires readback, not another start. No old auto-recovering runtime is enabled.

## Qualification

**SOURCE/OFFLINE:** 57 addressed cases pass against exact candidate/baseline/API: real SQLite writes,
native durable state/receipt writer, process exits at intent/proof/terminal/receipt, and delivery
binding/freshness negatives. Transport/barrier doubles in this tier are explicit; they are not SSH proof.

**PHYSICAL_FIXTURE:** eleven final core scenarios use real systemd, pinned SSH, processes, filesystem,
native controllers/signers/validators and disposable authority. Six positive scenarios (direct,
post-failed-recover, A, B, C, failed restore→C) each reach a separate timer-triggered issuance:
COMMITTED/CLEANED3/3, CRL2→3, signatures/floors/directories and concurrent registration retained.
Five negatives (old challenge, operator death/timeout, real RU owner, real NL acquire/quiesce,
changed transaction) retain UNKNOWN/no replay and do not request a subsequent issuance.

The final activation CLI is separately exercised through the operator's real RU root-SSH path:
root-owned versioned payload, two configs, exact unchanged serializer/drop-in, native locks,
daemon-reload, effective protected properties, independent source readback and active own timers
restored. Expired admission, mismatched source and changed unit preimage refuse before install intent.
It requires the prior RU COMMITTED/CLEANED archive and independent NL cleanup/source proof.
Candidate execution is then followed through closure and another useful timer issuance.

The active renewal-hold release is separately qualified after C cleanup, followed by another timer
issuance; repeating release is refused. The fixture's 60s hold-testing schedule and 2s triggering
schedule are explicit test definitions, not changes to production cadence or claims about R2 latency.

Historical failed setup attempts are retained: transient-unit GC lost InvocationID; retained-unit
pipe lifecycle hung; systemctl omitted empty ExecStop properties; stopping a failed unit alone did
not clear failure. Fresh corrected fixtures qualify the final commands without replaying those attempts.

## Measured boundaries

Seconds, real isolated SSH/systemd workload. Parallel NL intervals are **not summed**. Lock time
includes other local/native checks; the observation interval is nested, not an extra additive cost.

| Path | NL authenticated parallel span | Challenge→NL return | Challenge→RU accepted | Native locks held |
|---|---:|---:|---:|---:|
| Direct close | 0.512818 | 0.542061 | 0.810133 | 4.052673 |
| Close after unsuccessful explicit recover | 0.662128 | 0.848838 | 1.159535 | 5.010923 |
| Reconcile A | 0.548338 | 0.781251 | 1.075573 | 3.231424 |
| Reconcile B | 0.557063 | 0.656820 | 0.952610 | 3.267177 |
| Reconcile C | 0.507442 | 0.831169 | 1.134580 | 3.354566 |
| Restore-failure reconciliation C | 0.502596 | 0.655077 | 0.930054 | 3.225346 |

C directory/unit cleanup held locks for 0.111633s; failed-restore case cleanup for 0.151258s.
Interrupted processes cannot write their final diagnostic interval: those full durations remain
UNKNOWN, not zero. Diagnostic timing is not an authoritative credential ledger. No full collect→SWITCH
budget was measured or inferred from these numbers.

Protection registry inherits the previous registry by hash and retains all new evidence/source
capsules/archives. Pins43 are rechecked. Thirteen completed owned containers were removed only after
stopped/PID0/network-none/no-mount/no-dependent-consumer checks and full archive hash/length checks;
their authority/state remain archived. Failed/UNKNOWN originals, shared images and shared services
were not removed. No global pruning or historical receipt rewrite occurred.

## Package and operational gate

Only RU changes: separate versioned candidate directory, two configs, one owned renewal ExecStart
drop-in, and separately hashed recovery/operator utilities. NL1/NL2 remain baseline; authority,
DB/coordinator paths, serializer, directory service definition, trust, keys and OWNER lifetime remain.

The immutable package contains exact qualified argv, payload hashes, source verifier, admission
preimages/schema, install/activate/readback, serialized closure, A/B/C, own directory cleanup and
renewal release. Runtime source matching alone does not grant admission. Every application must
materialize and check a fresh plan against live targets/configs/units/terminal/materials and its
finite operator channel. Private fixture targets/identities/paths are not production credentials.

On uncertainty: retain holds and original durable state; read independently and select A/B/C only
when its preconditions are proven. Never reinstall over an unknown activation, replay closure,
rewrite a confirmed terminal, or restore old ExecStart over an incomplete candidate operation.
Pre-effect fallback requires independent proof of no incomplete candidate operation; no automatic
rollback command is supplied or authorized. Completed owned scratch is removable only after custody,
reference and archival checks; unknown originals and authority remain protected.

Environment differences: fixture systemd255/Python3.12 versus observed RU systemd259; one isolated
container with separate roots and real loopback SSH rather than three hosts; test keys rather than
production agent/OWNER custody; test publisher and idle HTTP. Native material checks are real, but
these differences prevent calling the fixture production/material/client acceptance.

## Production, independently

One unchanged bounded strict completed **16:13:52UTC** through NEW:
`scheduled-1797781911-0a613d19f85d1b99`, **CRL27634**, COMMITTED/CLEANED3/3, no owners,
current trusted materials/floors/directories, baseline runtime, writers idle, pins43 unchanged.
Leaf/CRL expiry **20December19:52:20UTC**, next policy due **18:22:20UTC**.
This is a new post-due issuance, not a NOOP and not candidate qualification.

Unit readback16:12:35 observes renewal16:06:51–16:07:01 exit0 and directory16:12:23–28 exit0,
with active/waiting timers. The exact first timer trigger for the earlier issuance is **UNKNOWN**:
bounded historical journal reads timed out; neither the forecast nor an operation-name timestamp
is substituted for a trigger receipt. Material issuance time is independently evidenced by the CRL.
No further wait/tick/manual renewal was used. Last fresh NL1 client proof remains historical13:11;
NL2 trafficFAIL is separate. OWNER **21December08:59:59UTC**, cutoff **06:59:59**, HTTP **08:59:30**
are unchanged. Server renewal/directory/registration/control with the laptop off remains unproven.
