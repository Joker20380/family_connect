# Pending accepted-prefix boundary — 20 December 2026

## Scope and immutable predecessor

Selected work continues from b077c0d21d26b2ed85bb80ae7edd1cb808ebf91d. Historical operation
`recovery-20261220-213604-ad7e2361` remains UNKNOWN/NO_GO; its execution and receipts are not
resumed or rewritten. A separate, single full-disposable diagnostic is authorized only after
the addressed integration, exact-source final-image/preboot and unchanged storage gates. That one
allowance is now consumed by the separately retained run documented below.
Natural-run, production successor, production repair and manual renewal are excluded.

## Contract and executable reproduction

The original backend is loaded directly from the published Git blob for the baseline test.
Eight expected refusals cover empty/partial prefixes on both PREPARE_NEW_GENERATION and
STAGE_NEW_ROUTE, with absent samples and the genuine wall-age2/monotonic-age1.5s fallback.
Each refusal leaves the pending command intent/result count unchanged and performs no next effect.
The initial, unmodified-code run also records four explicit failing assertions/tracebacks.

Real call map:
`dispatch_reserved_native_stage → DurableDispatch.continue_commands → boundary → fresh_boundary
→ collect_boundary → refresh_readbacks → pending_resource_readback/resource_readback
→ check_stage_boundary → invoke_locked → resolve_locked → accept_command_stage`.

Pending refresh requires the entire contiguous independently accepted prefix, not a filter of
APPLIED records: exact dispatch context/catalog/stage, matching intent/result counts and indexes,
resolution chains and semantic evaluation, with no unresolved tail or UNKNOWN. Empty refresh still
checks the ledger before and under the writer lock; it writes no resolution or stage terminal and
is not substantive acceptance. Inventory remains independent and detects foreign/missing resources.
Completed stages retain full-command and terminal-prefix proof requirements. Pending resource facts
also require the existing strict2s resolution age. Original120s admission, both prepared-sample clocks,
flock/fsync, exclusive execution, and the prohibition on effect replay remain intact.

SOURCE tests use actual StageExecutor, DurableDispatch, DurableLedger, scoped command catalogs,
NativeCommandAcceptance and reconstruction. Doubles are explicitly limited to authorization delivery,
remote command effects/observations and resource inventory. The authorization double still validates
the original admission. These are historical SOURCE fixtures, not a full disposable admission or
physical process/systemd qualification. Diagnostic-format unit tests are separate from these paths.

Final addressed integration:56 cases PASS, including38 negative cases with exact refusal and no
next intent/effect. Four additional actual profiled fallback cases PASS across both stages and
empty/partial prefixes. Each positive stage has exactly one modifying call per catalog command;
repeated readbacks do not repeat effects. Original clocks/catalog survive real reconstruction.
Six diagnostic-format tests,20 existing refresh/boundary regressions and17 mixed-profile regressions
PASS. An initial diagnostic callback NameError was found before KVM, corrected, and its six format
tests plus four real profiled paths rerun successfully. The earlier failed test receipt remains.
A mixed-profile fixture setup refused permissive temporary-file metadata; the unchanged test passes
with the required private077 umask. No security guard was weakened.

## PHYSICAL — one full diagnostic, UNKNOWN / NO_GO

- Executed source: `49244b0abf14a637648275b05804783b9f74426a`.
- Exact capsule: `b45b655a913ae855a8148827546f317bf34157c203078c11eccf3f67bfcc15d5`.
- Operation: `recovery-20261220-224335-60039503`; fresh isolated parent/test authority.
- Mixed RUcandidate/NLbaseline, full-loginv4 and ordered timers retain their qualified composition.
  Final images pass UID993/PAM/agent/SSHD/consumer/import/source gates. Actual launch free bytes
  **13,984,829,440 > 12,884,901,888**. Production connections/mutations **0/0**.
- PREPARE_NEW_GENERATION and STAGE_NEW_ROUTE both reach full APPLIED terminal. Their modifying
  commands each execute once: grants-NL1, grants-NL2, prepare, forward. Partial refresh requests
  only index0 and accepts only index0 before command1. Raw dispatch effect_outcome UNKNOWN is not
  rewritten; independent resolutions and terminals supply acceptance, not the transport ACK.
- A real VERIFY_NEW_ROUTE command0 fallback has **wall age2s, monotonic1.478502988s**. It performs
  fresh collection and reaches stage acceptance at **collect+82.161664591s**. SOURCE fixtures
  separately prove this fallback on empty/partial resource-bearing pending stages.
- First native refusal at **collect+89.565259461s** is `NATIVE_RESOURCE_READBACK_STALE`:
  `execute_native_stage(STAGE_CONSUMERS) → fresh_boundary → collect_boundary →
  resource_readback(completed PREPARE_NEW_GENERATION)`. No STAGE_CONSUMERS intent or command exists.
  Host summary `ISSUANCE_NATIVE_TECHNICAL_NOT_COMPLETED_NO_REPLAY` does not replace that first reason.

The first stale resolution is `02-dispatch/...00.resolution-007.json` (index0); index1's latest
`...01.resolution-006.json` has the same recorded_at **1797806705**. The final remote batch takes
**1.664990742s**, ending at+88.070485s. Grant refresh finishes+88.640975s, then route refresh
finishes+89.226837s: **1.156352920s** after the remote batch, before the resource check. The next
historical-chain inspect adds0.315362s; it does not refresh the remote observation.
Stored paired wall/monotonic samples correlate the end of all refreshes to UTC epoch
1797806707.044979–1797806707.044982, consistent with integer age2. The exact local `now` argument
was not separately persisted: this correlation is derived, not a fabricated clock receipt.
The direct guard refusal, record timestamps and ordering are retained. The guard remains unchanged.

| Disjoint collect→refusal partition | Seconds |
| --- | ---: |
| Readbacks | 33.348317 |
| Local semantic verification | 22.698550 |
| Admission/authorization | 15.310184 |
| Commands | 10.473742 |
| fsync | 3.015550 |
| Other/unattributed gaps | 2.860310 |
| Ledger I/O excluding fsync | 1.858607 |
| Total | **89.565259** |

Partition uses clipped wall-time unions and precedence fsync > ledger > authorization > semantic
verification > command/readback intervals; nested/concurrent spans are not added. Initial collection
**6.148286527s is nested**, not another row to add. Workload is idle, with no external load. The
versioned consumer-reader writer-wait boundary is NOT_REACHED, not zero; an independently retained
RU journal shows a scheduled renewal starting22:45:05 during finalization, but this is not evidence
that it caused the measured readback latency. Full-login/controller lifetime, ordered holds/drain,
actual SWITCH, independent confirmation and own timer restoration remain NOT_REACHED.

Native runner PID4375 is observed exited1/no signal and reaped by its owning Popen waiter. Flush is
acknowledged3/3; each systemd poweroff is followed by QEMU exit0 and retained kernel Power down logs.
Host runner exits1; container absent/runner exited/no shutdown errors are independently recorded.
The broader `process_evidence=UNKNOWN` is preserved, not converted into universal cleanup proof.
No full-login controller or R2-owned timer holds were started; shutdown is not claimed as their restore.
New images/authority and original UNKNOWN are retained. There was no code change, replay or second run.

The corrected contract advances past the old refusal, but89.565259s is **not comparable as a speedup**
to the historical32.488611s early refusal or129.830371s later path. There were30.434741s left on the
original120s clock, with login/SWITCH/confirmation costs still unknown. Next candidate work is bounded
reuse of verified local ledger snapshots within completed-stage proof, not remote response caching:
the measured22.698550s semantic partition bounds its possible area, not guaranteed removable work.
It needs independent concurrency/freshness qualification before another explicitly authorized full run.

## Storage preservation

Three stopped images of the historical full failure have complete decoded SHA256/length, custody,
reference and actual restoration checks before raw-representation retirement: net1,866,358,784B.
Four unpublished packaging staging copies contribute140,746,752B in exact duplicate files only;
retained installers/manifests and unmatched files remain. Three older gzip images are represented by
verified CAS manifests and actual restoration through the existing reader: net484,728,832B after
new chunks. Total net reclaimed allocation2,491,834,368B; no authority or historical outcome is retired.

Fresh capacity after cleanup:16,731,869,184B,18,525,468 free inodes on LinuxData. Forecast uses8.5GB
build peak increment,2.8GB new retained images and950MB archive/evidence reserve, leaving12,981,869,184B
against the strict >12,884,901,888B launch gate. This forecast is **not** post-image admission.
Root storage is not used for image relocation. One root-owned staging candidate was refused without deletion.
Actual build peak growth **6,222,520,320B** is below8.5GB forecast. New own preboot scratch retirement
adds **1,340,493,824B** separately, after reference checks and retained test-key/image seals. After
the physical run and read-only extraction, free space is13,896,396,800B with18,524,356 free inodes;
this is not the gross storage gain because new images/evidence consume space.

## Continuity and remaining acceptance

Last independent production strict remains21:38:52UTC: CRL27636,
`scheduled-1797801727-5a7f729e9564aa79`, COMMITTED/CLEANED3/3, no owners/current materials.
Expiry21December01:22:36UTC; due20December23:52:36UTC. OWNER expiry21December08:59:59UTC;
organizational cutoff06:59:59UTC. The later21:37 service invocation is not evidence identifying the
issuance trigger. Last NL1 client remains19:42:25 PASS, not a new test against CRL27636.
NL2 trafficFAIL and the original observer UNKNOWN remain separate.
Work completed before due23:52:36; no future timer tick was awaited, no observer/renewal replay and
no new remote PASS is claimed. Local OWNER identity remains active at the launch check22:40:18 with
37,180s to expiry; this is explicitly not a fresh remote material or client proof.

R2, natural-run and laptop-off autonomy are unaccepted. Autonomy still requires server renewal,
directory, registration and necessary control operations to continue with the laptop powered off.
Private evidence is under `pending-prefix-20261220T2215Z`; authority, source capsules and raw readings
remain outside Git.
