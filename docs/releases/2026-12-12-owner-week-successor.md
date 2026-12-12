# OWNER week-to-week successor — 12 December 2026

Selected task: `OWNER-WEEK-SUCCESSOR-1`; VPN branch only, source/preparation scope.
No application version or public artifact changes. No production deployment,
renewal/replay, traffic probe, VM, Docker, CI wait or OWNER/timer change.

## Implementation

`scripts/owner_week_successor.py` adds a versioned offline preparer with an explicit
externally pinned predecessor contract, exact source/runtime/receipt/metadata
checks, conflict and UNKNOWN refusal, independent generation resources and cleanup
scope, preserved weekly carriers and a generation-bound login integration interface.
The accepted legacy and incident tools remain unchanged. No production apply
entry point exists.

The real accepted predecessor is bound to the owner-supplied plan digest
`f26b0dd7d8cd0e695b114730f5a90889e0432c33636996aee6df63b5ebada515`.
The old mechanism actually refuses it with `PREVIOUS_PLAN_IDENTITY` and
`DAY_SOURCE_PREIMAGE:http-registration`. The new path reconstructs the exact
accepted carrier manifest, preserving approved helper/zipapp bytes and the
HTTP30s stop-dispatch boundary, then prepares two successive independent previews.
The NL2 grant receipt groups two grants in one authorized_keys file; validation
checks destinations and total accepted grants instead of assuming one entry per grant.

## Offline acceptance

The focused suite passes **60 tests, no skips**, using the existing test environment
with every package in control and identity lockfiles verified at its exact version.
It uses retained private production inputs and isolated external
dependencies, not only synthetic plans. Negative cases cover hashes, receipts,
metadata, runtime/helpers, windows, resources, cleanup and login. The CLI denies
process/network operations and refuses output replacement. Private preparation
payloads, trust contract, source hashes and test evidence stay on LinuxData.
Exact test counts and final package hashes are recorded in the private task
receipt; no private configurations or receipts are committed.

## Readiness and rollback

- IMPLEMENTATION: offline construction/validation/component preparation implemented.
- OFFLINE ACCEPTANCE: PASS on actual retained inputs, with two successive generation
  previews and60 negative/positive checks; no missing-input skips.
- INTEGRATION READINESS: component/manifest/predecessor/login interfaces prepared;
  live sandbox qualification and reviewed apply/rollback integration NOT_RUN.
- PRODUCTION READINESS: NOT_ACCEPTED; no production plan or installation produced.

No production rollback is needed because no production mutation occurred. Discarding
private previews leaves the accepted predecessor intact. Any future rollout must
be separately authorized and preserve the original generation until live acceptance.
No queued task starts automatically.

See [operator contract and commands](../operators/owner-week-successor.md).
