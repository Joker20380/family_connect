# 21December — controlled real AWG EU/RU matrix

## Result

The controlled AWG path passes from both the owner's European connection and the
authorized RU server to both current NL nodes. This excludes a total current failure
of either tested AWG server path/configuration for the own diagnostic identity.
It does not establish availability from the affected Russian residential/mobile
networks, equivalence of the affected Android client's imported configuration, or
intentional filtering. The customer incident remains OPEN; no rollback is justified.

| Source → target | Client UTC interval | Fresh handshake UTC | DNS / HTTPS | Egress | Native RX / TX bytes |
| --- | --- | --- | --- | --- | --- |
| EU → NL1 | 13:37:45.592–13:37:46.157 | 13:37:45 | 2/2 / 2/2 | expected NL1 | 13694 / 5834 |
| RU → NL1 | 13:42:17.063–13:42:18.328 | 13:42:17 | 2/2 / 2/2 | expected NL1 | 14711 / 8354 |
| EU → NL2 | 13:43:45.260–13:43:45.738 | 13:43:45 | 2/2 / 2/2 | expected NL2 | 12289 / 5720 |
| RU → NL2 | 13:45:17.100–13:45:17.835 | 13:45:17 | 2/2 / 2/2 | expected NL2 | 14768 / 8851 |

These are real native AWG connections, not ping/banner checks or synthetic verdicts.
Each independent NL read identifies the exact own peer, its new handshake and the
observed source tuple. Queries go to example.com and the Cloudflare trace endpoint;
DNS uses the tunnel, HTTPS keeps certificate verification, and trace must match the NL
egress. This is not the previous four-stream MESH probe or Android application acceptance.
Intervals are client execution windows, not the longer independent observation windows
and not a throughput/latency benchmark. Historical NL2 MESH failures remain separate.

## Inputs and runner scope

- Existing own diagnostic identity is registered/applied/allowed on both nodes, with
  the exact live assigned address. No user keys/profiles are copied; no peer registration,
  paid-state or product-DB mutation is performed. Each peer is used from one source at
  a time; the preceding client and independent observer finish before the next test.
- Native engine SHA256 `e7f00e47d6df853ade5dcd2fe79240f01ff897d75088c768316a444c27c87e0f`
  and tool `906d6795af1dd4adee7b11bf1e7fa133d4795c8a8d6e2099b34a026f810a3278`
  are checked against the accepted installed binaries. No build or VM is created.
- Exact signed catalog inputs are NL1 `214cb6a3611b5c05117dd2ddfbfbb2f8add0603c680368a9299b34cd28214922`
  and NL2 `f543fb9c0d3b54a4436a7468376bf22980214422720c4103c11f8fcaf7e038a6`.
  Signatures, public-key/endpoint and live J/S/H parameters are checked. Actual live
  HeaderProtectionKey and ContentPaddingAddition also match each node's complete
  signed template; sensitive values stay private. This is not just a config-file check.
- The narrow private runner reuses the accepted native binaries and namespace method;
  it is an orchestration adaptation, NOT an unchanged historical full acceptance runner.
  Historical scripts with retired endpoints or reserved-peer/NL1 exclusions are not run
  or weakened. Complete signed templates substitute only the own key/address and a
  dedicated test listen port. The existing strict profile parser remains unchanged.
- EU runs in the existing isolated container base. RU uses an anonymous network
  namespace for TUN, address, default route and explicit DNS tests. The engine's UDP
  sockets use the existing source route; no host route/rule/resolver changes are made.
  Only own temporary config is sent on the pinned administrative channel's stdin and
  stored mode0600 in temporary runtime storage. No agent/admin/signing key is transferred.

## Packet boundaries and observer limitations

Metadata-only observers retain IPv4/UDP headers, timestamps, lengths and exact own test
tuples, never application payload. Final peer endpoint/handshake binds the tuple; time
alone is insufficient. Bounded collection has no recorded capacity drops.

| Test | CLIENT_SEND capture | SERVER_UDP_IN | SERVER_UDP_OUT | Source return | FRESH_HANDSHAKE / DNS_OR_HTTPS |
| --- | --- | --- | --- | --- | --- |
| EU → NL1 | UNKNOWN: outgoing tap blind spot | observed | UNKNOWN: outgoing tap blind spot | observed | PASS / PASS |
| RU → NL1 | observed | observed | observed | observed | PASS / PASS |
| EU → NL2 | observed | observed | observed | observed | PASS / PASS |
| RU → NL2 | observed | observed | observed | observed | PASS / PASS |

The original ETH_P_IP packet tap did not capture outgoing frames. Its successful EU→NL1
functional result is retained, without converting missing capture into packet loss or
inventing outgoing evidence. Subsequent tests use ETH_P_ALL with exact IPv4/UDP/tuple
filtering and the same header-only read limit. No AWG parameters/retries changed.
Source/client and server windows differ; post-client server traffic is included in the
longer server window. Their counts cannot be subtracted to claim network loss.

## Setup refusals and cleanup

Pre-traffic setup refusals are preserved: manually incomplete profile extraction failed
the unchanged parser; public binary-directory permissions prevented the first container
runner; an assumed RU interface name did not exist. Corrected preparation uses the full
signed template, accessible own public binaries and actual `ip route get` interface.
These were not failed AWG traffic tests repeated until green. No production custody,
listener policy, trust or access predicate was weakened.

All four actual engines exit0. Namespace keepers exit by the planned SIGTERM; their
network namespaces are destroyed. Independent final reads find no own RU processes,
IPC sockets or private temporary directories, no surviving NL observation processes,
and no local labeled test containers. Production AWG MainPID/InvocationID remain the
previous values with NRestarts0 on both nodes. No OWNER/consumer/restart effects.

RU→NL1 initially returns cleanup refusal because textual IPv6 route equality includes
RA expiry countdown. That original failure/exit1 is NOT rewritten. Separate independent
readback finds exactly two expiry fields decreasing38seconds over38.598seconds; route
attributes, IPv4 routes, rules and resolver remain identical, and own resources are gone.
Thus functional success and independently confirmed cleanup are recorded separately.
The later observer records raw before/during/after and allows only matching RA routes
with the measured bounded countdown, rejecting other differences. No network repair
or repeated RU→NL1 traffic run was performed.

## Remaining customer/network evidence

The only affected device with confirmed support/assignment binding still has its
historical handshake at the final read. It has no fresh successful AWG session in this
observation. This is not proof of client send, packet loss or authentication rejection.
Other active peers are not labeled Russian by IP guesswork. No additional fresh successful
customer session with independently confirmed Russian origin is available; the RU source
success in this report is specifically our diagnostic server, not a customer substitute.
External Russian-ASN probes are NOT_RUN: no existing applicable authenticated probe or
comparable fresh result was found. Ping/traceroute would not qualify AWG in any case.

There is no first failed boundary in the controlled matrix. For the affected device,
CLIENT_SEND → UDP arrival/return → fresh handshake remains unattributed. The next
discriminating action is an actual imported-parameter/build comparison and bounded
single-attempt UDP/handshake correlation on that device's confirmed node. Do not ask for
private keys/profiles. Network unavailability and intentional filtering remain distinct.

## Continuity and publication

Last independently observed material expiry remains21December15:08:20UTC; no old strict
is relabeled current. Bounded final RU read shows scheduled renewal13:37:45–13:37:55UTC
exit0 and timer active/waiting; this alone proves neither a new operation nor issuance.
OWNER deadline22December07:53:59UTC is unchanged. No manual renewal or observer replay.

Private evidence retains exact per-test source bytes matching pre-execution intent hashes,
signed input proofs, client/independent-server results and cleanup/refusal records. No
customer identifiers, endpoints, profile values, private keys or raw output enter Git.
Only this sanitized report, STATUS and PLAN are published. No product/source deployment,
registration effect, shared-image deletion, relay/R2 resumption or staging cleanup.
