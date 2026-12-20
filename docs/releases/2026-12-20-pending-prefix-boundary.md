# Pending accepted-prefix boundary — 20 December 2026

## Scope and immutable predecessor

Selected work continues from b077c0d21d26b2ed85bb80ae7edd1cb808ebf91d. Historical operation
`recovery-20261220-213604-ad7e2361` remains UNKNOWN/NO_GO; its execution and receipts are not
resumed or rewritten. A separate, single full-disposable diagnostic is authorized only after
the addressed integration, exact-source final-image/preboot and unchanged storage gates.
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
with the required private077 umask. No security guard was weakened. No KVM launch is claimed here.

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

## Continuity and remaining acceptance

Last independent production strict remains21:38:52UTC: CRL27636,
`scheduled-1797801727-5a7f729e9564aa79`, COMMITTED/CLEANED3/3, no owners/current materials.
Expiry21December01:22:36UTC; due20December23:52:36UTC. OWNER expiry21December08:59:59UTC;
organizational cutoff06:59:59UTC. The later21:37 service invocation is not evidence identifying the
issuance trigger. Last NL1 client remains19:42:25 PASS, not a new test against CRL27636.
NL2 trafficFAIL and the original observer UNKNOWN remain separate.

R2, natural-run and laptop-off autonomy are unaccepted. Autonomy still requires server renewal,
directory, registration and necessary control operations to continue with the laptop powered off.
Private evidence is under `pending-prefix-20261220T2215Z`; authority, source capsules and raw readings
remain outside Git.
