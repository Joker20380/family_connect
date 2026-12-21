# Own-identity incident probe instrumentation

This is an offline transformation of a **separate retained-source copy**, not a
production client update, transport repair, or permission to launch a probe.
It accepts only the 283-file inventory
`9f3340d6a69af54759433e2196373270b4c5f78cc39461c8f6f374945d1a7a19`.
Inventory encoding is sorted relative-path → SHA256 JSON with compact separators.
Symlinks, extra/missing/changed files and repeated instrumentation are refused.
All preimages are checked before the first write.

That complete source rebuilt with Go1.26.1, `-trimpath -tags fc_perf_diagnostic`,
matches original NL1 binary
`344db2c25d978473a096f70e83d23fe8a9ee618f4ac1951e330bfc9fee0b5a02`.
Keep the original binary, source and historical receipts unchanged. Retained
NL2 source did not reproduce its historical pinned binary; this tool does not
claim that provenance.

## Offline qualification

1. Copy the exact retained source to a new private task directory on LinuxData.
2. Run `python3 scripts/incident_probe/instrument.py COPY` once.
3. Copy `diagnostic_test.go` to `COPY/cmd/telemost-binary/`.
4. With the existing pinned Go toolchain/module cache and no network, run
   `go test -tags fc_perf_diagnostic ./cmd/telemost-binary -run '^TestDiagnostic' -count=1 -timeout=30s`.
5. Build with the original flags; record full derived inventory and binary hash.

Tests exercise the actual instrumented `tcpHTTPS` over TLS/net.Pipe, including
success, EOF before headers, malformed response, short body and cancellation.
The test CA is test-process-only. The injected terminal snapshot in that fixture
is a diagnostic sink check, not a real Mux/production transport qualification.

## Diagnostic contract

No changes to trust, TLS settings, flow control, retries, deadlines, request
order, four-stream concurrency or PASS predicates. Existing generic return
errors remain unchanged; observations preserve underlying errors separately.
Each stream retains its own stage/error list, UTC/monotonic elapsed, original
deadline remainder, context error, stream counters and existing Mux terminal
cause/time. Mux is sampled at the stage before body/stream cleanup; promoted
stream methods delegate to the original object. First failure is not overwritten.
Error chains are bounded to eight errors and 256 characters per message.
The existing domain-separated session tag is emitted after bootstrap for precise
future server correlation; the setup identifier, room URL and credentials are not.

These observations have cost and are not an acceptance replacement. Preserve
original non-diagnostic four-stream acceptance separately. Do not retry until
green. Use only the authorized own identity and named public test endpoints;
keep raw diagnostics, profiles, identity, inventories and receipts out of Git.

The first live derivative on21December recorded stage errors before cleanup but
sampled Mux only after `tcpHTTPS` returned. Its successful results are retained
unchanged. The final stage-local Mux/session-tag refinement is offline-qualified,
not retroactively attributed to those live executions.
