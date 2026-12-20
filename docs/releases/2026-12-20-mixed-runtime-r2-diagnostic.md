# Mixed runtime R2 preparation and bounded diagnostic — 20 December 2026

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
retained losslessly. Fresh images, not edits to an executing operation, are required next.

Lossless archive and duplicate-file work is ongoing at this checkpoint. Full decoded hashes/length,
actual restoration, original receipts/authority, metadata and reference checks are retained privately.
Nonmatching packaging copies are retained, not declared duplicates. Historical UNKNOWN remains UNKNOWN.
Final-image/preboot/resource admission and the one full KVM3 diagnostic are NOT_RUN at this checkpoint.

Historical full run:129.830371s to refusal, readbacks67.566416s, commands32.198799s,
authorization16.517152s, ledger2.430365s, fsync3.467807s, gaps7.649831s. QUALIFY_CONSUMERS was
accepted113.339393s after collection. These are disjoint historical categories, not a new budget PASS.
Current full-login, actual SWITCH, confirmation, restore and cleanup costs remain UNKNOWN until run.

## Production and remaining gates

No activation/renewal/observer replay. Read-only21:08:07 schedule observation shows renewal started
21:07:05 and exited0 at21:07:14, before actual policy due21:07:37. Last independently accepted
materials remain CRL27635, expiry20December22:37:37; last NL1 client proof19:42:25. The original
observer UNKNOWN remains separate. OWNER21December08:59:59/cutoff06:59:59 and NL2 trafficFAIL remain.
One completed post-due result will be checked at a suitable boundary; a cadence forecast is not a trigger.
Natural-run, full R2 acceptance and laptop-off server autonomy remain unproven.
