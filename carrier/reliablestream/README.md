# Experimental 5N-REL-1 ReliableStream

`application → Family TLS 1.3 → ReliableStream → unchanged VP8/RTP → Telemost`.
The plaintext 5N.1/5N.2 path is unchanged. `familysession.Open` now always uses
this adapter; there is no silent unreliable fallback. No DataChannel substitution,
TLS tolerance change, TCP compatibility, FEC or mux. The only congestion response
is the sender's bound on bytes in flight described under backpressure.
Both disposable endpoints must use FRS1; old raw-TLS diagnostic peers are not
wire-compatible. The TLS ALPN/identity profile itself is unchanged.

## Framing and session scope

One carrier message contains one frame. All integers are big endian. Header:

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 4 | `FRS1` protocol/version |
| 4 | 1 | OPEN=1, DATA=2, ACK=3, RESET=4 |
| 5 | 1 | Reserved, must be zero |
| 6 | 2 | Exact payload length |
| 8 | 16 | Source random epoch |
| 24 | 16 | Destination random epoch |
| 40 | 8 | DATA sequence, starting at zero |
| 48 | 8 | ACK cumulative next-to-consume sequence |
| 56 | 4 | ACK selective bitmap, bit0 = cumulative sequence |
| 60 | 2 | OPEN receive window |
| 62 | 2 | OPEN maximum block payload |
| 64 | length | DATA bytes only |

Unused type-specific fields must be zero. Invalid types, lengths, source zero,
oversized frames and impossible ACKs fail closed. No extra checksum: the existing
carrier already has diagnostic CRC32; **only TLS authenticates bytes**.

Each endpoint generates a fresh 128-bit epoch with crypto/rand. Initial OPEN has
zero destination; the peer replies with its epoch and the requester's destination.
Only an OPEN addressed to our freshly generated epoch pins the peer; a peer then
confirms its OPEN. Lost negotiation is retried within MaxAge. Once pinned, the
peer/parameters cannot change. Every DATA/ACK/RESET requires both matching epochs.
Old addressed frames are ignored/count as stale. Old untargeted OPEN can provoke
a bounded challenge, not delivery. Each Family session gets its own adapter,
including the pre-authentication TLS handshake. Reconnect creates new epochs.

Epochs are not authentication or secret capabilities: an active SFU can observe
them, forge ACK/reset/OPEN and cause denial of service. It cannot make forged
application plaintext pass mutual TLS. TLS admission, gateway pin, expiry, CRL,
identity/revision checks and application replay sequencing remain unchanged.
The adapter is not an authorization layer; malicious loss/alteration can still
terminate TLS. The invariant concerns recovery of lossy/reordered carrier data,
not availability against an active Byzantine peer.

## Selective repeat and backpressure

DATA uses independent monotonic sequence spaces in each direction. Receiver
buffers only `[next, next + receiveWindow)`, never delivers across a gap, and
suppresses duplicates. ACK cumulative progress advances **on upper-layer
consumption**, not arrival. Selective bits mark buffered blocks without releasing
their sender-window slots. Therefore a slow TLS reader cannot cause unlimited
receive buffering even if SACKs keep arriving.

The sender permits `next - cumulativeACK < min(sendWindow, peerReceiveWindow, sendAllowance)`.
Full window blocks SendContext; there is no internal producer queue. Configurable
defaults: payload16KiB, sender8, receiver16, initial/minimum RTO1s, maximum8 retransmissions/block,
maximum20s from first send. MaxAge also bounds a SACKed but unconsumed block.
Negotiation chooses the smaller maximum payload. Larger TLS writes are split;
only contiguous reassembled bytes reach the TLS bridge. This is not stop-and-wait.

The local allowance begins at at most4 blocks even for the32-block P1/P2 profiles.
One fully consumed allowance earns at most one additional slot, up to the negotiated
limits, while smoothed RTT remains below MaxAge/4. Timeout halves the allowance once
per outstanding flight, retaining every pending block and its original deadline.
Repeated/SACK-only ACKs cannot grow the allowance or release unconsumed data.
The advertised windows and on-wire OPEN/DATA/ACK/RESET format are unchanged.

The windows count blocks, so on a path that delivers little the same number of
blocks is a long queue in the carrier: every new request waits behind it, and
Telemost discards a queue that is still long when a key frame arrives.
`Config.FlightSlack` (default250ms, zero disables) therefore also bounds the
payload bytes sent and not yet acknowledged, selectively or cumulatively, by what
the path delivers in its shortest recent round trip plus `FlightSlack`, and never
by less than the initial allowance (4 blocks). It only ever holds the sender back
further than the windows do.

- Delivery rate: the highest sample of the last2–4s. A sample is the bytes
  acknowledged between the sending of a block and its first acknowledgement, over
  the longer of the two intervals in which those bytes were sent and acknowledged,
  so acknowledgements that arrive together after a pause are not read as a fast
  path. Retransmitted blocks are not sampled.
- Only a block sent with at least the initial allowance in flight is sampled. A
  sender with less than that to send is not bounded at all: after an idle or
  quiet time the first burst has the whole window, as before, and the bound
  starts with its acknowledgements.
- Round trip: the shortest of the last10–20s. Every block of a bounded sender
  waits in the queue the bound allows, so the shortest round trip would grow by
  `FlightSlack` every period and the bound with it. A period whose round trips are
  all longer than the period before by a quarter (at most `FlightSlack`/2) gets
  one hold when half of it has passed: nothing more is sent until half of what
  the path carries without a queue, one block at least, is in flight, and the next
  block measures the path. A hold ends early when nothing has been acknowledged
  for1s. The carrier's own pause before a key frame empties the queue too, and
  then no hold is needed.

The bound is the sender's alone: receiver, wire format and advertised windows are
unchanged, and a peer without it interoperates.

SACK is also gap notification: missing bits below a later received block identify
holes. Only unsatisfied, non-SACKed blocks retry after their own RTO; no go-back-N
or resend-all. ACK loss may necessarily cause harmless duplicate DATA. A current
cumulative/SACK refresh once per RTO repairs lost final ACKs even when all DATA was
SACKed and no additional DATA exists. No PING/PONG or NACK protocol is needed.
RTT is estimated from the first unretried negotiation and new, unretransmitted DATA
acknowledgements, including first SACK receipt. Duplicate ACKs, already-SACKed blocks
and retransmitted DATA cannot train the estimator (Karn ambiguity). Smoothed RTT and
variation use1/8 and1/4 weights; base RTO is at least the configured RTO. Each timed-out
block backs off exponentially, capped at4 times that base,10s and MaxAge. Fast head-gap
recovery remains single-shot and does not itself count as an RTO backoff. ACK refresh
still uses the configured RTO, independently of sender congestion or slow consumption.

No catch-up retransmission flood: at most one retry per outstanding block per current
retry interval, bounded by the sender window. MaxRetries/MaxAge exhaustion is observable and terminal.
Carrier writes have a2s maximum deadline (or smaller MaxAge); a stalled queue
aborts rather than accumulating unlimited pending calls. WebRTC retains media
congestion control; this adapter adds bounded reliability and ACK-driven admission,
not a measured-bandwidth guarantee: the measured delivery rate limits only the
queue this sender builds. An indefinitely dead path still closes.

## Bounds and shutdown

- Idle liveness also uses the existing `MaxAge` bound (20s by default). When no
  DATA remains outstanding, absence of valid non-stale ACK refreshes for that
  interval terminates with `RELIABLE_IDLE_TIMEOUT`. Before the first ACK, the
  interval starts at completed negotiation, not at stream creation. Repeated
  OPENs and foreign/obsolete ACKs cannot extend it. A quiet live peer keeps the
  session through its existing periodic ACKs; no new wire message or application
  replay is introduced. Pending DATA retains its existing age/retry rules.
  This source change closes a dead-idle ownership gap; it does not explain the
  initial physical Android115 media loss or constitute deployed acceptance.
  [Reproduction, qualification and delivery boundary](../../docs/releases/2026-11-04-mesh-idle-ack-cleanup.md).
- Local beta62 diagnostic candidate records exact handshake, outstanding-frame-age
  or retry-budget exhaustion in sessiontrace **before** sending RESET/closing the
  carrier, so later TLS/cleanup errors cannot hide the initiating failure. Failure
  metadata includes outstanding count, selected block's age/retries/SACK state,
  received ACK count, and time since last valid non-stale ACK/cumulative progress
  (since stream start when none). Zero-valued native fields are omitted. No payload,
  packet bytes, epochs or credentials are recorded; timers/retry/wire rules unchanged.
- Payload hard maximum32KiB, each window1–32, maximum framed size32KiB+64B.
- Default retained DATA bytes ≤(8+16)×16KiB =393,216; hard config bound2MiB.
- The first128 numeric gap/retry events and a separate rolling tail of the latest128
  later events. `EventsDropped` still counts events omitted from the first list;
  monotonic `index` lets an observer merge snapshots and detect missed telemetry.
  This changes diagnostics only, not delivery/retry/ACK behavior. Each stats copy
  owns both bounded lists; a complete long-run recovery percentile requires full
  index coverage, not just the final tail.
- Header decoding allocates no payload; validation precedes cloning/buffering.
- Huge sequence jumps, receive-window overflow and conflicting buffered duplicates
  reset the session. No sequence wrap or resizing to a peer-provided distance.
- Existing carrier queues remain bounded:256 outgoing fragments and16 messages;
  they are not hidden in ReliableStream's byte accounting. Encoding, the64KiB
  TLS bridge and one delivered block are additional fixed/temporary allocations.
- Two owned goroutines: one state/IO loop, one carrier reader with a1-slot channel.
  All public waiters select cancellation/terminal state. Close joins both workers.
- Context cancellation, carrier/WS/PC termination, TLS termination, local Close,
  remote RESET, idle ACK expiry and retry exhaustion abort the stream and clear
  retained buffers. RESET is best-effort: at most five sends within500ms total,
  with100ms per-write caps. It is an abort, not a reliable FIN or graceful drain.
  If RESET is lost, peer DATA or idle ACK liveness expires, or its parent context
  ends. There is no automatic reconnect/replay within ReliableStream.

Stats include DATA/ACK/SACK, retransmitted bytes, duplicates/stale frames, gaps,
per-gap detect/recover timing and sequence, queue high-water, retained bytes,
timeouts and fixed terminal categories. `FlightHighWater` is the most payload bytes
sent and not yet acknowledged; `FlightLimit` is the bound at the time of the copy,
zero while there is none. `Reordered`/`WithheldBytes` mean arrival
ahead of the delivery frontier (including a slow reader), not proof of wire
reordering. `DeliveredBytes` counts ciphertext handed to the TLS bridge, not
decrypted application goodput. Reset counts include normal final local aborts.

## Validation

`engine_test.go` runs virtual-time loss/reorder/duplicate/delay/ACK-loss/burst cases;
every delivered prefix and final stream must match. `flight_test.go` runs the bound
on bytes in flight in virtual time over paths of a fixed rate: queue and speed with
and without it for64s, the initial allowance on a path slower than that, a sender
with little to send, acknowledgements held and released together, an idle path, and
the beginning and end of a hold. `stream_test.go` tests real
adapter cancellation, full-window blocking, stalls, reset/exhaustion and payload
negotiation. `familysession.TestReliableTLSFaultMatrix` exercises207 exact encrypted
echoes (canonical sizes and100×1/16KiB) with bidirectional faults. Raw TLS replay
tests still inject **above** reliability so duplicate suppression cannot mask a
TLS-security regression. Live fault injection exists only in `_test.go`.

Results, failed attempts, physical evidence and limits:
[5N-REL-1 report](../../docs/releases/2026-09-27-webrtc-5n-rel1-reliable-stream.ru.md).
