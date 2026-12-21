# 21December — HTTPS incident diagnosis, current NL1 PASS without repair

## Outcome and limits

From a9d8b428, same worktree/session, no delegation. Original pinned NL1 public client
control12:14:24–12:15:21UTC passes profile/native import → bootstrap → Family auth →
HTTPS4/4 → DNS3/3 → expected NL1 egress → actual exit0. No corrective deployment or
recovery effect occurred. Current own-client availability is confirmed; historical
root cause and Russian customers' path remain OPEN/UNKNOWN. This is not a claim that
instrumentation repaired the service. No transport policy, trust, paid enforcement,
identity, deadline or retry changed. Relay/R2/staging/cleanup development stays paused.

## Historical four-stream result, unchanged

All four end-site TLS checks passed. The original source emits only an aggregate
`HTTPS response invalid` for http.ReadResponse errors and overwrites the aggregate
with the last failing result. It cannot identify the original error of each stream.

| Stream | Host/path | HTTPS | Body bytes | Raw received bytes | Result UTC |
|---|---|---|---|---|---|
|1|example.com /|FAIL|UNKNOWN|5668|11:50:18.839213386|
|3|speed.cloudflare.com /__down?bytes=1024|FAIL|UNKNOWN|3969|11:50:18.839144089|
|5|example.com /|FAIL|UNKNOWN|5668|11:50:18.839190430|
|7|speed.cloudflare.com /__down?bytes=2048|PASS|2048|7437|11:50:20.815484683|

Raw stream bytes include TLS traffic; they do not establish HTTP body length or a
size-dependent failure. Per-request start/error-chain/deadline remainder was not
retained for these failures. No claim is made that the earliest event is the stream
which produced the final aggregate error.

The retained bounded receiver interval11:49:10–11:50:25 has77 trace records across
four session tags and one initial session_profile; no close/non-NONE trace reason is
present. The profile is initial, not a terminal counter snapshot. Client output lacks
setup/session tag, so exact client↔receiver binding, outbound destination address,
first closer, session-specific lease/enforcement changes and byte-loss boundary
remain UNKNOWN. Time proximity is not substituted for identity. No broad journal
scan or unrelated traffic capture was added.

## Source/probe qualification

The complete283-file retained NL1 source inventory
`9f3340d6a69af54759433e2196373270b4c5f78cc39461c8f6f374945d1a7a19`
rebuilt byte-identically to pinned binary
`344db2c25d978473a096f70e83d23fe8a9ee618f4ac1951e330bfc9fee0b5a02`
using existing Go1.26.1/bookworm, `-trimpath -tags fc_perf_diagnostic`, network-none.
The original binary/source/results were not changed.

`scripts/incident_probe/instrument.py` creates only a derivative of a separate exact
copy. It verifies the complete inventory and three target preimages before writes;
changed target/non-target, missing/extra file, symlink and already-derived input refuse
without source mutation. The actual tcpHTTPS TLS/net.Pipe tests cover success, EOF
before headers, malformed response, short body/read error and cancellation. A later
cleanup cancellation does not overwrite the first cause. Wrapped errors retain their
chain. Test-only CA and injected terminal snapshot are not production admission.

Every stream records its own stage/error list rather than only the last aggregate:
TLS, request write, response headers, body, drains, return and stream close. UTC,
monotonic elapsed, original deadline remainder, context.Err and stream counters are
retained. Error output is bounded; no body, keys, tokens or profiles enter Git.
Final derivative samples existing Mux terminal cause/time at each stage before
cleanup and emits only the existing domain-separated descriptor tag for correlation.
It delegates to the original stream methods and preserves TLS, windows, retries,
180s duration, request order, four-stream concurrency and PASS conditions.

Final binary `2974a3d627ea729617e8f69be9faa8ab6aea9cec4f2d750cb07703732b4d1162`
is build/test-qualified but **NOT_RUN live**. Earlier live derivative20ebc514 retained
stage error/counters before cleanup, but sampled Mux only after tcpHTTPS returned;
the later refinement must not be retroactively attributed to those receipts.
One local intermediate transformation refused a nonunique replacement before any
live execution; its partial private scratch/build failure is retained, not a PASS.

Historical NL2 source rebuild does NOT match pinned0552949c. The node comparator
therefore deliberately uses the same proven NL1 source/transport with only expected
egress changed to NL2; it is not acceptance of the old NL2 binary/source composition.

## Comparable controls, not retry-to-green

| Control | UTC | HTTPS / DNS / egress | Original context after bootstrap | Exit |
|---|---|---|---|---|
|Diagnostic NL1, one four-stream run|12:07:52–12:08:43|4/4;3/3;NL1|161.972889s left of180s; bootstrap18.027288s|0|
|Same-source diagnostic NL2, node-comparison hypothesis|12:11:18–12:12:11|4/4;3/3;NL2|161.573315s left; bootstrap18.426813s|0|
|Original pinned NL1, instrumentation-dependence control|12:14:24–12:15:21|4/4;3/3;NL1|180s unchanged; no instrumented remainder assertion|0|

Fresh delivery/import is used each time, never an old cached profile. Own identity is
unchanged. Public telemost-webrtc bootstrap/dedicated path is used, not admin forwarding.
The accepted loopback broker refusal selects the freshly fetched public bootstrap
directory. The four concurrent requests remain example.com / twice and Cloudflare
1024/2048-byte endpoints. Diagnostic first-failure chains are absent because every
request succeeded; no historical cause is inferred from that absence. NL1 diagnostic
original deadline12:10:52.744308972; NL2 deadline12:14:18.556390986. Preparation is
inside that clock, not hidden or restarted. Original pinned NL1 acceptance separately
shows that current PASS does not require the diagnostic binary. No sequential variant
or repeated identical failed request was used to obtain PASS.

Direct NL1 root/default-network-namespace requests preserve TLS certificate checking,
GET, SNI/path, HTTP/1.1 and IPv4. Initial four calls returned HTTP200; their curl Host
omitted explicit443 unlike Go. One corrected control supplies `Host: host:443`:

| Stream | IPv4 destination | Body bytes | Total seconds | HTTP / TLS verify |
|---|---|---|---|---|
|1|104.20.23.154|577|0.046923|200 / 0|
|3|162.159.140.220|1024|0.065611|200 / 0|
|5|104.20.23.154|577|0.050792|200 / 0|
|7|172.66.0.218|2048|0.058706|200 / 0|

These are full direct request intervals, not a transport latency comparison. DNS/CDN
choices differ across calls; historical gateway destination IP/family is unrecorded.
Root direct connectivity cannot qualify service UID/namespace or explain a transient
gateway failure. No endpoint-size, Russia-blocking or Telemost-outage diagnosis follows.

## Integrity, continuity and next action

Private task root: `client-https-diagnosis-20261221T1203Z` on LinuxData. Full source,
binaries, raw results, fresh private profiles, failed local transformation and historical
correlation audit retained. Provenance SHA256
`f65dee843b6761c7b3187e8da61b18dfdd7abc2303d0cb3cec2a53495957893c`;
protected registry SHA256
`33c3bba62c10aac8b35e2149a5f038c0608b011382f81a23aae6ae93267fbdd7`.
Own probe processes exited and executable census finds none remaining. Only completed
reproducible Go cache was removed after container/consumer checks and inventory:
397,065,482 logical bytes. Initial local removal lacked permission on its root-owned
cache; the existing network-none toolchain removed only that mounted cache. No global
prune/shared resource deletion. All derived source/binary evidence is retained.

Fresh12:14 native importer validates minimum CRL27641, expiry21December15:08:20UTC,
usable profile with10464s remaining. Existing strict11:33 is not a new strict or new
issuance. OWNER22December07:53:59, HTTP07:53:30, grants07:54:00/cutoff05:53:59 remain
last accepted deadlines, not a renewed channel. No due-triggered action is needed in
this short block. No admin configuration mutation, renewal, restart, route/paid/trust
change or staging action occurred; ordinary authorized own-client delivery/auth only.

**Next applicable action:** on recurrence, one fresh exact-source diagnostic session
with the new descriptor tag, then bounded receiver/counter readback for that exact
session to distinguish remote EOF/reset/parser error from Mux/context closure. An
unattributed old journal or blind renewal cannot supply the missing evidence. There
is currently no proven fault-specific corrective effect to apply. Current original
NL1 path is confirmed; transient historical cause and Russian path remain open.
Russian sample requirements remain time/network/node/transport/error/internet without
VPN, never keys/profile, and do not block work on an own reproduced refusal.
Historical NL2 trafficFAIL/observer UNKNOWN and inactive staging resources remain.
