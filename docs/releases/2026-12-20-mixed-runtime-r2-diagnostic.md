# Mixed runtime R2 preparation and bounded diagnostic — 20 December 2026

## Outcome

One authorized full-disposable KVM3 attempt **was executed and is consumed**. Result:
**UNKNOWN / NO_GO**, not R2 acceptance. Executed source
`e2b1a3274679bcb6d788cc3597dfd8c5dfb7da9f`; sealed53-file capsule aggregate
`09c23f6baa3de4a22ff71cf06db19254c02b74ef6a48c87ee220147380ad9c39`;
native operation `recovery-20261220-213604-ad7e2361`, fixture `preview-sandbox-6ecccc6ca0db46fb`.
Last accepted stage LIVE_PREFLIGHT. Actual SWITCH and independent confirmation are NOT_REACHED.
There was no second boot/run, replay, code edit inside the operation, natural-run or production apply.

## Source checkpoint

The original unversioned candidate-RU profile still fails `NATIVE_RUNTIME_PROFILE_LAYOUT`.
`owner_week_mixed_runtime` adds a separate simulation-only v1 composition, not a two-hash allowlist.
`production_authorization=False` and disposable predecessor provenance remain mandatory.

| Role / consumer | Executed source / configuration |
| --- | --- |
| RU renewal | candidate e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575, versioned runtime14-preacquire directory and its two configs |
| RU directory/control | baseline e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc, original node/routes/control config |
| NL1/NL2 control | same baseline, role-specific live/state/config paths; no candidate package |
| RU HTTP | friends-http.pyz 58c5fde9, existing scoped HTTP/carrier manifest |
| RU load | monitor.py f9ec91fb, existing scoped monitor/config/carrier bindings |
| API / serializer | API1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4; unchanged serializer9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353 |

The primary native material/control reader remains baseline on RU: it is not the candidate renewal
entrypoint. Separate explicit renewal bindings prevent conflating these consumers. Disposable configs
retain isolated DB/authority/state and test SSH identities. NL2 production package relocation, fixture
publisher, loopback load configuration and accelerated fixture timer schedule remain simulation
differences; matching runtime bytes is not production deployment/admission acceptance.

Call path: preparer `derive_audit/prepare_inputs` → `install_config_paths/install_configs` → image
`stage_guest_payload/stage_overlay` → independent `native_runtime_binding` → native-plan
`disposable_runtime_profile/disposable_layout` → scoped catalog/readers/semantic acceptance →
persisted `StageExecutor.from_native_context`. Actual imports and stable descriptor-based file reads
are checked separately from reported hashes. No frozen helper or production caller is switched.

44 addressed tests pass, including wrong role/runtime/config/source/profile/provenance, changed
consumer map, actual full catalog reconstruction and preservation of the original collection clock.
The isolated exact preparer performs real test DB/material creation and fourteen-module imports for
both source directories, generated config comparison and exact serializer/child/directory argv.
A first precheck failed on its local `exec` namespace; a fresh isolated precheck fixed that setup error.
No failed precheck is relabelled as physical acceptance.

Consumer sample v2 retains the previously qualified batching and adds explicit sleep intervals bound
between independent samples, with writer PID/InvocationID and start/exit clocks. A real isolated
SSH/user-systemd fixture has 12 successful alternating idle/active baseline/batched readings. These
are fixture measurements, not full-path savings. An addressed test exposed rejection-reason wrapping;
the verifier now preserves its original semantic rejection before handling malformed input.

## Storage and physical gates

The first image preparation reached the actual pinned NL1 SSH restricted-sync receiver and failed
`ISSUANCE_RECEIVER_REFUSED:SOURCE:UNKNOWN_NO_REPLAY` before any KVM boot. The selector was inside
root0700 `/opt/fc-test`, inaccessible to UID991. Moving only this public source manifest to root0644
`/opt/fc-root-runtime/mixed-runtime.json` fixes the demonstrated access boundary; private test state,
authority and root-only configs are not relaxed. A fresh isolated exact snapshot/API import under
real UID/GID991 passes. The first preparation remains failed and its complete partial RU disk is
retained losslessly. A fresh second preparation passes all three final-image gates, real pinned SSH
receiver checks, exact config/import/source/serializer/unit composition and final UID993/PAM/agent
prerequisites. UID993 is deliberately free before the existing native session installer runs; this
does not move the full-login stage outside the clock. All three guests subsequently boot with KVM,
systemd PID1 and independent boot/runtime bindings. These are PHYSICAL preparation checks, not R2 PASS.

Storage work completed without global prune or removal of shared/running resources:
- Previous full-run three raw failure images → zstd: **1,883,652,096B net**, full decoded hash/length,
  actual restoration, metadata/custody/fsync/reference checks; UNKNOWN and authority retained.
- Proven own packaging duplicates: **816,545,792B**. Nonmatching files remain, with refusal receipts.
- Historical technical36/37 gzip representations → qualified CAS: **943,329,280B net**, after new
  chunk allocations. All six images were actually restored and full decoded bytes verified.
- Total net original archive/CAS/duplicate work: **3,643,527,168B (3.393GiB)**. The approximate4GiB
  orientation is not a guard or a justification to delete protected data.
- New failed-preboot RU raw → verified archive reclaims612,663,296B; own exact OS/dependency scratch
  reclaims823,058,432B. These concern newly created preparation resources, not additional old-image savings.
  Hardlinked clean-base `du` totals are not presented as physical free-space gains.
- Fresh build forecast peak8,500,000,000B; observed filesystem growth peak**6,220,705,792B**, sampled0.5s.
  Build start free17,037,901,824B. Own final preboot scratch is retired only after source/image/reference
  checks and retention of test keys. Actual launch gate: **14,294,855,680B free**,18,518,057 free inodes,
  unchanged >12GiB requirement; OWNER reserve41,268s. Existing resource admission also passes.
- After run/readback, free**14,251,237,376B**,18,517,687 free inodes; initial free14,010,875,904B.
  Net filesystem delta **+240,361,472B** includes new retained images, failed preparation and evidence,
  plus background activity. Root remains separate, with7,484,923,904B free; no load was moved there.

The completed reader fixture container alone was removed after identity/exit/mount/evidence checks.
An initial cleanup comparison refused reordered mount entries before effects; exact destination-keyed
comparison confirmed identical mounts. No volume, shared dependency, production OWNER or agent was removed.
New protection registry binds3516 retained files plus948 external CAS manifests/chunks and verifies43pins
and its parent registry: `a6fbee09e0c0e4e3b956858d247906ab34d80925be54e1f3a5dd77f5976199e3`.
Private evidence root is `mixed-r2-20261220T2050Z`; original manifests/outcomes remain immutable.

Historical full run:129.830371s to refusal, readbacks67.566416s, commands32.198799s,
authorization16.517152s, ledger2.430365s, fsync3.467807s, gaps7.649831s. QUALIFY_CONSUMERS was
accepted113.339393s after collection. These are disjoint historical categories, not a new budget PASS.
Those historical intervals are not directly comparable to the new early-refusal interval.

## Exact refusal and measurements

The real path was `continue_native_execution(technical=True)` → VALIDATE_PREDECESSOR → LIVE_PREFLIGHT
→ PREPARE_NEW_GENERATION stage intent → `dispatch_reserved_native_stage.boundary(index=0)` →
`fresh_boundary` → `collect_boundary` → `DurableDispatch.refresh_readbacks`.

Prepared sample age was **1,423,634,267ns**, but integer wall age was **2**. The unchanged two-second
guard therefore selected `EXPIRED_OR_FUTURE` and correctly demanded a fresh observation. That path
included the newly persisted stage's **empty pending dispatch**. Its accepted prefix/readings were
`[]`; refresh requires `['APPLIED','APPLIED']` and both command indexes. It refused
**BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS**, before a grants command intent/result/effect.
`02-dispatch` contains only lock files. The first two stage terminals remain APPLIED. The exception
trace, stage intent hash, exact source and ledger files form the retained executable counterexample.

This is not NATIVE_RESOURCE_READBACK_STALE and not exhaustion of120s. Wall rounding is demonstrated
only as the trigger of the legitimate fallback; it does not justify weakening freshness. The outer
runner's secondary `ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY` does not replace the first native
reason. No new-generation modifying command occurred; the run's broader UNKNOWN verdict is not upgraded.

Native timing stream has4836 spans. Disjoint wall-clock partition from original full collection to
the exception (nested/concurrent spans counted once):

| Category | Seconds |
| --- | ---: |
| Readbacks | 15.111207 |
| Admission/authorization | 8.231402 |
| Local semantic verification | 4.833703 |
| Ledger I/O excluding fsync | 0.318256 |
| fsync | 1.007736 |
| Commands (two read-only commands) | 0.042811 |
| Other instrumented/unattributed gaps | 2.943496 |
| **Total collect→exception** | **32.488611** |

Initial collection is7.339869s, **inside** that total, not added. Last accepted LIVE_PREFLIGHT is at
collect+22.798483s. Four collection-boundary envelopes are1.257637,1.773216,3.233647 and4.212601s;
the last is the rejected PREPARE command0 refresh. These envelopes also overlap the partition and
must not be summed into it. Remote-reader envelopes and command/readback boundaries are saved.

Latest alternating isolated SSH/user-systemd fixture: idle reader0.115078→0.087018s
(gain**0.028060s**), active-writer3.038670→2.958270s (gain**0.080400s**). Full SSH fixture boundary
means0.340191→0.303936s /3.260729→3.198287s include variable transport. Active example has34 samples,
16 waits and1.601697s explicit sleeps, with actual PID/InvocationID/start/exit samples retained.
These are real fixture results, not full-path savings. The new full run **never reaches the expensive
consumer/login boundaries**: their waits/costs remain UNKNOWN/NOT_REACHED, not zero. No idle result
is substituted for active-writer behavior.

Full login/controller lifetime, ordered holds/drain, SWITCH, confirmation and own timer restore are
NOT_REACHED. No full-login controller was started, so shutdown is not claimed as controller-cleanup
proof. Native runner OS exit1 is independently reaped; all three guests acknowledge flush and exit0
through verified systemd poweroff; host runner exits1 and its container is absent, cleanup errors empty.
Read-only debugfs extraction after shutdown verifies unchanged image inode/size/mtime. Final preservation
audit is PASS/unchanged. Production connections/mutations inside the sandbox are **0/0**.

The next required change is **correctness**, not a speculative microoptimization: qualify refresh of
the empty/partial accepted prefix for a pending stage, while retaining full-command proof for completed
stages and all semantic/causal/ledger/freshness guards. Test the actual expiry fallback, not only the
prepared-boundary fast path. No code change or replay was made after this run. Readbacks15.111207s are
the largest observed category in this short interval; the total remaining login/SWITCH/confirmation
budget cannot be inferred. Whole120s feasibility requires those missing intervals in a future separately
authorized full diagnostic after the correctness regression is closed.

## Production and remaining gates

No activation/renewal/observer replay. Initial21:08:07 schedule read showed21:07:05–21:07:14 exit0,
before due21:07:37. One bounded independent strict at**21:38:52UTC** now confirms new operation
**scheduled-1797801727-5a7f729e9564aa79**, candidate protocol `local-validated-intent-v1`, COMMITTED,
CLEANED3/3/no owners, CRL27635→27636, current signatures/pinned trust/floors/directories.
New leaf/CRL expiry **21December01:22:36UTC**; due **20December23:52:36UTC**, derived from the unchanged
pinned90-minute policy. Latest observed renewal timer/service21:37:06–21:37:18 exit0 is later than the
new operation's21:22:07 identifier; it must not be labelled the issuance invocation. One bounded
historical journal query timed out at5s and was not replayed; exact first post-due invocation linkage
therefore remains UNKNOWN. Current terminal and strict material proof are independently confirmed.
Both timers active/waiting; directory21:38:34–21:38:39 exit0. Last actual NL1 client proof remains
**19:42:25 PASS**, not a new connection against CRL27636. No current service incident is established.
Earlier candidate scheduled-issuance/client acceptance remains valid; original observer UNKNOWN stays
separate. OWNER **21December08:59:59**, organizational cutoff06:59:59 and HTTP stop08:59:30 unchanged.
NL2 control/material checks are separate from retained NL2 trafficFAIL. SOURCE/OFFLINE qualifications,
PHYSICAL preparation/failed full execution and PRODUCTION continuity are not interchangeable.
Natural-run, full R2 acceptance and server renewal/directory/registration/control with the laptop off
remain unproven. No next queued task is implicitly authorized by this report.
