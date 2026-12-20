# Runtime14 preacquire: isolated activation qualification — NO_GO

## Decision and scope

Candidate `e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575`
is **not READY_TO_APPLY**. The useful path works across real systemd/SSH, including an actual
baseline→candidate ExecStart change. A required failure case exposes an unclosed operator-recovery
boundary. Production was not changed; the previous REVIEW_ONLY package remains immutable.
This is neither R2/KVM3 acceptance nor laptop-off autonomy.

The fixed inputs remain installed runtime14
`e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`, API
`1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4`, and serializer
`9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353`.
No maintenance24 substitution or candidate runtime modification occurred. NL1/NL2 remain on the
baseline closure. Source/config preimages and the separate assessment package are indexed in
[the qualification manifest](runtime14-preacquire-activation-manifest.json).

## Reproduced deployment blocker

On fresh disposable authority and SQLite state:

1. Baseline runtime14 issues and independently reaches COMMITTED/CLEANED3/3.
2. The owned drop-in activates candidate RU, retaining baseline NL1/NL2 and the serializer.
3. Candidate validates the local snapshot, then fsyncs its marked ACQUIRING transaction.
4. While its native RU operation lock is held, a separate process completes a real allowed
   registration. This DB writer does not take that operation lock. The controller exits73 before
   writing the RU owner; no participant has an owner, material effect, completion or archive for
   the interrupted operation.
5. The next distinct timer invocation returns OPERATOR_RECOVERY_REQUIRED_NO_REPLAY. Transaction
   bytes and all native state files remain unchanged; the old auto-recovering ExecStart is not enabled.
6. Explicit installed-candidate `runtime_controller.py --mode recover --operation OP` runs under
   the native coordinator lock. Actual RU acquire raises STALE_NODE_STATE at production_node.py:274.
   Fresh inspect differs from record.before only in database_sha256. The recovery command exits75,
   returns RECOVERY_REQUIRED/CONTROLLER_INTERRUPTED, and preserves the registration and materials.

This is not the historical incident's unidentified row. It is a new, synchronized and retained
counterexample. The exact exception is captured before the native recovery handler catches it.
The previous incident remains ABORTED with its original STALE_NODE_STATE; no consumed operation
was resumed or replayed.

The missing deployment prerequisite is a qualified **explicit** continuation for this precise
post-intent/pre-owner state with a changed registry. The pre-intent NOT_STARTED contract does not
authorize clearing it. The old incident-specific abort and expired-material overlay are not silently
substituted. Do not rewrite first_cause, create an owner, restore the historical DB, enable the old
runtime, or retry the failed recovery automatically. A separately specified bounded recovery contract
must preserve registrations and prove absence of remote effects, with durable intent/terminal and
lost-ACK/crash tests. Until then this concrete package is NO_GO.

## Actual activation and useful result

The final fixture starts with a real baseline timer invocation, not a fabricated terminal JSON.
Root-owned candidate files and both RU configs have separate paths. Before activation, independent
material/terminal reads confirm COMMITTED/CLEANED3/3; own timer prestate, definitions and enablement
are captured. Timers are held, writers checked inactive/MainPID0, and the actual coordinator and RU
operation flocks are acquired. The exact proposed ExecStart drop-in is installed, daemon-reload runs,
and independent effective-unit reads verify the serializer→child argv and unchanged hardening/binds.
Only captured own timer holds are restored and checked. No fallback is installed.
The proposed production config bytes/preimages are checked offline and retained unchanged in the
private package. Physical configs substitute only explicitly recorded disposable state/authority,
profile paths, test identities and loopback SSH pins/targets. They are not represented as the exact
production config bytes or as fresh production admission. The ExecStart drop-in itself is byte-exact.

The synchronized **pre-acquire** registration then produces NOT_STARTED/exit75, preserves the
previous terminal transaction byte-for-byte, and changes no material or ownership. A subsequent,
separate **timer-triggered** candidate operation issues new material, advances the floor, reaches
COMMITTED/CLEANED3/3, and preserves the registration. Independent native validator reads check trust,
signatures, the two distinct gateway bindings/shared CRL, and directory equality with RU.
NOOP, NOT_STARTED, ABORTED, RECOVERY_REQUIRED and COMMITTED remain distinct outcomes.

## Checks and boundaries

Final addressed qualification: **9 verifier tests and 6 fresh systemd/SSH cases completed**, all with
the same input source manifest `a1cbb7809637d3ee5edceb11d4a9548b9528eaa4ef41ea76dcedd446ceb63679`.
The immutable separate assessment SHA256 is
`2bb2eeeabca3237ca06f95874f6daf5b2b18d091f0697f421da9c5aefbcebcc9`; its verdict is NO_GO.

| Isolated case | Actual outcome |
| --- | --- |
| Registration before local acquire | NOT_STARTED/75; previous terminal preserved; next timer COMMITTED/0 |
| Death before credential effects | Exit73, no new credential transaction; next timer COMMITTED/0 |
| Death after intent plus registration | Exit73; next scheduled refuses; explicit recover75/RECOVERY_REQUIRED — deployment blocker |
| Owner created, response lost | Exit73; next scheduled refuses; serialized explicit recover75/ABORTED/CLEANED3; next timer COMMITTED/0 |
| NL2 stage completed, response lost | RECOVERY_REQUIRED/75; next scheduled refuses; serialized explicit recover75/ABORTED/CLEANED3; next timer COMMITTED/0 |
| Death after durable COMMITTED | Exit73 does not rewrite COMMITTED/CLEANED3; next timer NOOP/0, not issuance |

- SOURCE: new `runtime14_preacquire_verifier.py` hashes actual root-owned source/API bytes against
  the two fixed aggregates, checks exact config/argv/serializer bindings, and rejects a different
  mixed-runtime combination. Node-reported hashes alone cannot pass. It explicitly does **not**
  turn a source or terminal-only check into material acceptance or deployment admission.
- OFFLINE: addressed verifier tests cover source bytes, exact mixed scope, changed controller
  preimages, nonterminal/NOOP/NOT_STARTED classification, pending owners and missing cleanup.
- PHYSICAL FIXTURE: actual systemd, daemon-reload, mount hardening, private files, native flocks/fsync,
  SQLite/signing, pinned OpenSSH and three native role state roots. No Barrier or RPC result doubles.
  A test-only Python trace probe synchronizes or terminates the real child; a forced-command adapter
  unwraps the authenticated RPC envelope and calls unmodified baseline node.py. Lost responses are
  suppressed only after the actual remote action has returned, with independent native state retained.
- PRODUCTION: read-only unit/pin observations only. No runtime replacement, credential effect,
  manual renewal, finite successor or client repair. Frozen verifier sources/pins were not edited.

Fixture cases include pre-effect process death; death after durable intent with a concurrent
registration; owner creation followed by lost response; successful NL2 staging followed by lost SSH
response; and process death after durable COMMITTED. Unfinished marked operations refuse subsequent
scheduled effects. The latter terminal case stays COMMITTED and the next invocation is NOOP, not a
new issuance. The owner-ACK and staged-ACK cases exercise explicit recovery, ABORTED/CLEANED3/3 and
a subsequent fresh timer issuance **only with the tested unchanged-registry preconditions**. This is
not blanket authorization to roll back a live DB containing later user writes.

An earlier isolated bare-recover command exposed a separate procedure defect: recovery fenced the
directory timer using the original in-operation inactive prestate, without an outer finally to
restore the now-active timer. The real timer-restoration assertion failed and that receipt is retained.
The qualified procedure therefore runs explicit recovery through the **unchanged serializer's
run_serialized** in an owned transient service with the checked renewal hardening/SSH bind properties.
Its actual command, child exit, effective unit and restored timer are retained; the assertion is not
removed or weakened. This fixes the operator wrapper, not the remaining post-intent DB-drift blocker.

The isolated OS is Ubuntu24.04/systemd255/OpenSSH9.6 with Python3.12. All roles share one private
container kernel/mount namespace but have distinct state roots and pinned loopback SSH host identities.
Production OWNER sockets/agent custody/PAM and separate-host isolation are not reproduced. The fixture
SSH bind wrapper delegates to a read-only-mounted real ssh binary; production finite transport remains
unchanged and is not qualified anew. HTTP/sync workloads are idle systemd services; NL directory
publication is an explicit test publisher, not the production client/bootstrap implementation.
The fixture starts with independently generated aged-but-valid test leaves to make renewal due,
uses real current wall time and a two-second one-shot timer. No production clock is changed; these
durations do not establish production cadence or the R2 120-second budget.

## Reproduction and retained package

`tests/fixtures/runtime14_activation/Dockerfile` derives a small SSH layer from the pinned existing
systemd fixture base. It creates no VM image. `scripts/qualify_runtime14_activation.py` verifies all
input hashes, delivers only enumerated sources/API/serializer, creates fresh test authority, and
launches one network-none container per case. It never mounts a checkout or production credentials.

```sh
docker build -t fc-runtime14-activation:20261220 - < tests/fixtures/runtime14_activation/Dockerfile
python scripts/qualify_runtime14_activation.py \
  --baseline /private/installed-runtime14 --candidate /private/candidate-final \
  --api /private/installed-api.pyz --serializer /private/verified-serializer.py \
  --dropin /private/review-only-renewal.conf --image fc-runtime14-activation:20261220 \
  --output /private/fresh-qualification --case intent-death
```

Other cases: registration, before-effects, owner-ack, partial-stage, terminal-death. Each output must
be new; an old operation is never replayed. A completed **negative test** is not production GO.
Retained private capsules, unit/child-argv readbacks, journals, RPC action records, DB/authority,
exception records and native receipts are protected. Stopped container state and byte/metadata-verified
archives preserve failures; container shutdown does not reclassify their logical UNKNOWN/recovery state.
After archive/reference checks, five completed final-case containers were removed without force or
shared-image/volume deletion. The incomplete intent case and earlier refused cases remain stopped
and retained. Their receipts are not rewritten; cleanup has separate private receipts.

Potential production scope remains exactly the separate versioned RU directory, two RU configs and
one owned renewal ExecStart drop-in; no NL files, directory definition, authority, DB/coordinator path,
serializer, trust or OWNER lifetime changes. A full production activation/admission command set is
**not admitted** while this blocker remains. The new assessment is separate from the original
cf062f2d REVIEW_ONLY package and never relabels that old package as admitted.

## Production and remaining gates

Accepted materials remain the previously verified operator-triggered operation
scheduled-1797772002-fee659554644c494, CRL27633, expiry20December17:07:27UTC,
due15:37:27UTC. This block finishes before due: post-due observation is **PENDING**, not a future PASS.
Fresh read-only14:27UTC unit/pin observations show the old renewal entrypoint, last run14:21:48–14:22:00UTC
exit0, and both timers active/waiting. The observed15min cadence suggests roughly15:51:48 for a
post-due run, but only its actual future trigger/start/result can establish that. No fresh client or
material PASS is inferred from this unit observation.
Check the first completed normal timer invocation after due with the unchanged bounded strict helper;
do not wait in this session, force renewal or count a NOOP as issuance. Any such success would still
qualify the old installed runtime, not this candidate. OWNER21December08:59:59UTC,
HTTP08:59:30 and cutoff06:59:59 remain unchanged; NL2 trafficFAIL is separate.

Remaining: qualify the specific post-intent recovery branch, then complete fresh versioned mixed-runtime
production admission and the full immutable activation command review. No installation is authorized
by this checkpoint. R2 stays paused; server renewal/directory/registration/control with the laptop off
remains the autonomy completion criterion, not a result of these fixtures.
