# 5N-BOOT-1: cached restricted rendezvous

Implementation and deterministic checks do not establish physical acceptance.
**30 September: isolated physical BOOT-1 PASS**, cached-state Redmi cellular →
real Telemost bootstrap → separate dedicated DNS/HTTPS; no forwarding/manual URL.
See the [dated report](../../docs/releases/2026-09-30-webrtc-5n-boot1-bootstrap.ru.md).
No production deployment, client version change or full-device integration.

## Boundaries and trust

`directory.go`: strict version-1 JSON directory, Family binding, issued/expiry
times, 1–4 seeds (`transport`, `join_url`, expected gateway identity). Only exact
Telemost HTTPS `/j/` URLs; no query, fragment, userinfo, alternative port or host.
8 KiB maximum; maximum age/lifetime four hours in the local04.10 diagnostic candidate;
accepted beta61 r2 still permits only one hour. No future issuance. Credentials,
private keys, provider OAuth and dedicated descriptors are not directory fields.
Duplicates, unknown fields, stale/equal conflicting replacements are rejected.

Timestamp contract (5N-TIME-COMPAT): absolute RFC3339 instants, accepting uppercase
`T`/`Z` or numeric `±HH:MM` offsets. Canonical Family Connect directory JSON uses
UTC with trailing `Z`; offsets are converted arithmetically, never relabeled.
The shared Go/Python wire profile supports optional1–9 fractional digits
(nanoseconds), clock hours00–23, minutes/seconds00–59, and valid calendar dates;
naive timestamps, malformed offsets, leap seconds, extra precision and junk fail
closed. Expiry is exclusive and future issuance forbidden. The local04.10 candidate
raises the validation ceiling to4h, not the default issued lifetime; incompatible
clients must be upgraded before long directories or CRLs are activated.
Python compares exact UTC nanoseconds rather than truncating fractions to seconds
or microseconds; integer readiness envelope expiry remains conservative seconds.
Go seed publication explicitly converts the inherited context deadline to UTC,
and every `Directory` JSON serializer canonicalizes both timestamps. Python
delivery emits normalized UTC timestamps; sync/cache may preserve authenticated
input bytes rather than silently rewriting a snapshot. No standalone directory
signature/MAC binds a timestamp spelling. Issuer signatures/X509/CRLs are separate
and unchanged. Replay ordering uses instants; equal-issued changed content still
fails. Android additionally preserves its stricter equal-issued JSON equality
check; normalization occurs before new delivery, not inside the encrypted vault.
Shared fixture: `tests/vectors/bootstrap-timestamps.json` (repository root), with
the real failure's timestamps and synthetic Family/gateway/seed values only.

Attempt #4 clock-precision regression: a valid live seed can have fractional
`issued_at` within the receiver's current second. Python callers must not truncate
their current clock before comparing with that exact timestamp. Live validation
uses nanoseconds sampled after reading the bytes; there is no future-issuance
grace window and expiry stays exclusive. Producer and native validation are
unchanged. The synthetic `tests/vectors/bootstrap-live-issuance.json` preserves
the live field/value classes and precision. Tests exercise real `SeedManager`
publication → Go JSON serialization → isolated Python → native parsing and
synthetic signed Python delivery → Android's native `ValidateDelivery`.
The closed Python `directory-check` CLI persists bounded error categories before
exit; see the [operator contract](../../deploy/friends/restricted/README.md).

Delivery is `GET /v1/bootstrap/directory` on the existing Room Broker TLS1.3/mTLS
control trust model, using `RequestAuthorizer`, not the application update key or
a new signing root. The Android diagnostic native core obtains it directly while
ordinary control works. A protected cache uses mode0600, nonblocking cross-process
flock, one fixed staging file/write/fsync/rename/directory-fsync (a crash cannot
accumulate staging files). A corrupt/expired
cache is unusable; a rejected refresh preserves a valid cache. An identical
refresh is a no-op. Android supplies `getNoBackupFilesDir()`; backup is disabled.
File-system protection is the authenticity boundary after authenticated delivery;
the directory is **not independently signed** and not claimed confidential.

Already-provisioned devices must cache state **before** a restriction event.
Fresh install while completely restricted is out of scope. Expiry, changed trust
or loss of the sole seed fails closed; obtain a new directory through ordinary
authenticated control. No recovery from a stale seed, automatic transport policy or
multi-seed failover is claimed. A restart of the gateway does not end a seed, see below.

## Seed and carrier

`SeedManager` uses the existing `RoomProvider` once to create a separate seed,
then joins through the existing Telemost VP8 adapter. The directory is published
only after `Connect` returns READY, and withdrawn on failure/exit/expiry. This is
not a normal per-device ten-minute broker setup. One published seed at a time, no
pool, no promise to delete provider conferences on shutdown. The gateway asks for two
rooms at a time and asks a busy service again after 0.5, 1 and 2 seconds.

The connection of the gateway to its seed can be lost without harm to the devices in
rooms of their own. The gateway goes back into the same room, which the devices know;
if that is over, it opens and publishes another one, valid no longer than the first.
It waits 1, 2, 4, 8, 16 and then 30 seconds between attempts, checks its own profile
before each, and goes on for as long as the seed lives. The first room of a process is
different: if it cannot be opened, the process ends, unless it still has a room of a run
before. Events: `bootstrap_seed_lost`, `bootstrap_seed_rejoined`, `bootstrap_seed_ready`
for a published room and `bootstrap_seed_unavailable` with an allowlisted reason for a
failed attempt.

A gateway that exports its directory also remembers its shared rooms, the last eight whose
time is not over, in `<directory>.rooms` (mode 0600, as sensitive as the directory). Some
devices know only such a room and cannot reach the control service to hear of another. So
the next process goes back to each of them until its time is over, beside the new room that
it opens and publishes as before. A published room therefore lasts for its whole lifetime
and not only until the end of the process. A remembered room is neither published again nor
prolonged nor replaced, and a device proves its access there as anywhere, against the
current profile. If the gateway cannot join one, it waits 1, 2, 4 and so on up to 300 seconds
between attempts and tells the reasons of the first five only. While it has such a room, it
asks for a first room of its own every 30 seconds instead of ending.
`bootstrap_previous_seed_retired` is the end of a remembered room and
`bootstrap_seed_not_remembered` a memory that could not be written. To leave all earlier
rooms behind, remove the directory and `<directory>.rooms` before a start. Programs other
than `bootstrap-broker` set `SeedManager.Rooms`, see `carrier/gatewayruntime`.
[Reasons, figures and rollout](../../docs/releases/2026-12-24-mesh-same-room.ru.md).

The existing adapter consumes SFU video slots, not authenticated per-device
connections. **A shared raw ReliableStream is unsafe.** BOOT-1 wraps carrier
packets in a small `FCB1` envelope: kind, random32-byte client exchange identifier,
random32-byte server lease identifier, payload. OPEN/ACCEPT select a lease;
lost OPEN is retried once per second within the admission deadline; ACCEPT
replies for that same lease are rate-limited to two per second, not new workers.
client/server DATA directions and both identifiers must match. This is routing,
not authentication or cryptography. Family TLS provides the security boundary.
Up to eight leases exist at a time, as many as the gateway can hear participants, each
with its own exchange. The devices after them are not queued: they repeat OPEN, take the
next free place, or observe `seed_busy_or_unavailable` at admission timeout.

Since 23 December 2026 the envelope travels under the [veil](../veil/veil.go): the
conference service sees random bytes instead of `FCB1`, the lease identifiers and
the opening TLS messages, and every participant is called «Гость». The key comes
from the room URL and a secret both ends know: the Family and gateway identifiers
in a seed room, the certificate from the signed locator in a provisioning room, the
setup ID in the dedicated room. The veil hides whose traffic this is. It admits
nobody and replaces no check; everyone with access to a seed knows its secret.

Seed and provisioning rooms are shared with versions that know the open envelope
only, so new ends speak both there. A gateway tells the room once per second, under
the veil, that it is present (kind `G`: gateway identifier, no client, no payload).
A device sends OPEN under the veil from the start. It repeats OPEN in the open format
only if it has seen video of others for four seconds, or has waited eight seconds
without any, and heard no gateway under the veil. A gateway answers in the format of
the OPEN it accepts; the whole lease keeps that format, and packets in the other one
are ignored. A lease under the veil proves that both ends are new, so the dedicated
room then takes sealed messages only; after an open lease it stays open.
[Reasons, compatibility and rollout](../../docs/releases/2026-12-23-mesh-privacy.ru.md).

`features` in the exchange JSON is where a device tells an end under the veil what else it
can do; one that is not known is ignored. `packets1`: it follows the `packets` of a
descriptor. `meetings1`: it keeps `meetings`, the standing meetings where the gateway waits
for its devices, and whether it shall look for the gateway there before it does so in
Telemost (`first`). In such a meeting the two
have the same exchange over a `packetstream`, without leases and without a room: the
descriptor then names the transport `mts-link` and the meeting itself, and the session stays
there. `Reach` finds the gateway in the shared room, `Contact.Introduce` tells it who asks, so
that a device can look for it on two ways and be introduced on one.
[Details](../../docs/releases/2026-12-24-mesh-standing-meeting.ru.md),
[which way comes first](../../docs/releases/2026-12-26-mesh-mts-first.ru.md).

An authenticated exchange waiting for an earlier active setup also ends when its
Family stream closes; it must not retain its place until the120-second deadline
after its caller has gone away. This cancellation does not preempt that active setup.
The client drains secure-stream RESET writes before closing its owned carrier and
lease reader; all existing admission/authentication deadlines still apply.
No packet from a different lease enters the admitted byte stream. Malicious SFU
or participants can still deny service; confidentiality/integrity/authorization
do not rely on room secrecy. SFU slot selection can cause bounded failure, not a
claim of safe simultaneous multi-party service. Bootstrap-only track readers are
capped at eight, the number of slots that the gateway asks for; normal dedicated
carrier configuration is unchanged.

## Authenticated protocol and handoff

1. Lease → existing ReliableStream → existing Family TLS1.3 (no new stack).
2. `SessionAuthorizer` reuses the control authorizer with the original Family
   ALPN, certificate chain, role, Family, identity, revision, CRL and expiry checks.
3. `Broker.ChallengeAfterCleanup` ends what this authenticated identity has left
   behind, waits if it still uses an active session, then uses the existing
   `Broker.Challenge` to generate the one-use server setup ID, sent in `HELLO`. The
   client echoes exactly that ID in `REQUEST_TRANSPORT`.
4. Existing `Broker.Create` waits for dedicated gateway READY. `Claim` binds the
   same authenticated identity. Only then `TRANSPORT_READY` carries the descriptor.
5. Client `BYE`, server `BYE`, final client `BYE`; server permits up to3s final
   drain for ReliableStream retransmission. Failed exchanges return generic
   `ERROR` without provider details. A successful transfer closes bootstrap.
6. The existing diagnostic CLI joins the **different dedicated room**, calls
   `familysession.Open` and `roombroker.BindClient`, then the unchanged Mux proof.

The server creates no Mux on a bootstrap session. Raw Mux, TCP OPEN, DNS QUERY,
DATA, arbitrary proxy bytes, unexpected messages, oversized JSON and duplicate
REQUESTs fail closed. A duplicate/reconnected old setup ID cannot create another
room. No client-chosen idempotency key or unbounded replay tombstones are stored.

Failure before confirmed handoff cancels the setup through Broker semantics.
After descriptor delivery, a crashed client/failed dedicated join/admission is
bounded by the broker's unused60s expiry; bootstrap is already closed and does
not secretly call ordinary control to cancel. Once bound, normal dedicated
gateway/Mux cleanup applies. This deliberately favors bounded cleanup over
pretending that a disconnected receiver's delivery state is knowable.

The cleanup wait is part of the existing120s authenticated exchange budget (or
the caller's earlier deadline), not an additional timeout or client retry. It
waits for gateway close and broker slot removal. A device that changes its network
comes back while its old session is still there: an unfinished setup of the same
Family/device/key ends at once, an active one if it has heard nothing for three
seconds. A session in which the device still speaks is never ended by a new one.
The same authorization is rechecked at the broker's existing interval and before the
new challenge. Revocation, changed identity, cancellation and expiry fail closed.
HTTP challenge semantics and outstanding limits are unchanged.
`bootstrap_exchange_rejected` logs only UTC, a fixed stage and an allowlisted reason
on the server; unknown/raw errors become `unknown`. No descriptor, URL, identity,
key or certificate details are included. The wire still carries only generic ERROR,
and the existing `bootstrap_exchange_failed` event is retained.

## Limits

| Resource | Limit |
| --- | --- |
| Directory / seed count / validity | 8192 bytes / 4 (one published) / ≤1h |
| Active bootstrap exchanges | 8 per seed; no pending queue |
| Bootstrap carrier connect / unauthenticated admission | 45s / 30s |
| Exchange / final BYE drain | 120s / ≤3s |
| Control request / READY reply | 256 bytes / 4096 bytes |
| Routing envelope / payload / inbound queue | 69 bytes / 33000 bytes / 16 packets |
| Bootstrap VP8 readers / cache-prep HTTP sockets | 8 / 8 |
| Provider / dedicated READY | 15s / 45s (existing broker) |
| Dedicated outstanding / per-device | 32, `-devices` up to 256 / 1 (existing broker) |
| Dedicated unused / lifetime / auth recheck | 60s / 10min / 1s |

Existing bounded Telemost reassembly and ReliableStream windows remain in force.
Revocation requires publication of the existing fresh signed CRL/profile; no new
instantaneous ProductStore-to-gateway revocation distribution is introduced.
A rejected or timed-out exchange keeps its place until its worker has ended. Seed
shutdown joins owned exchange workers.

## Isolated physical acceptance (PASS, 30 September)

Prerequisites: physical Redmi Note9 Pro/Android12/arm64, cellular ON/Wi-Fi OFF,
no active VPN, no existing diagnostic installation, disposable ProductStore
profiles, Linux bootstrap-broker binary and diagnostic APK built from this tree.
Only server/runner environment may contain `YANDEX_TELEMOST_OAUTH_TOKEN`.
Do not print environment, upload credentials to CI, use a live URL as an argument,
or use the historical Room Broker forwarding runner for this gate.

Build `./cmd/bootstrap-broker` with Go; use the existing
[Android build procedure](../../clients/android/telemost-runtime/README.md).
Generate disposable profiles with `python -m pilot.telemost_family_fixture --out`
pointing to a new private directory outside Git. Then run:

```sh
python pilot/android-telemost/bootstrap_acceptance.py \
  --adb "$ANDROID_HOME/platform-tools/adb" \
  --binary /tmp/fc-bootstrap-broker --apk /tmp/fc-bootstrap-diagnostic.apk \
  --family-dir /tmp/fc-bootstrap-profiles --out /tmp/fc-bootstrap-evidence
```

The runner uses only authorized Amsterdam `186.246.45.246`, task-owned `/tmp`
processes and a temporary mTLS listener on port18444 (override `--port` if needed).
It does not change firewalls, systemd, product databases or production services.
SSH carries server setup/evidence only, **no forwarding flags**. Android's prep
HTTP goes directly over cellular to that listener. If inaccessible, stop; do not
substitute adb reverse, SSH control ingress or paste a room URL.

Phase A: automatic seed READY → authenticated directory fetch/cache → successful
diagnostic process exit → force-stop and check process absence. No room enters
Android/test inputs. Phase B: replace diagnostic ordinary control endpoint with
`https://127.0.0.1:1`; the core explicitly proves `control_unavailable` before
loading cached state. No other normal endpoint is configured for recovery.
Phase C: cached seed → real Telemost → Family TLS → broker request/descriptor.
Phase D: bootstrap closes, dedicated carrier/admission/setup binding follows.
Phase E: short existing public Mux A/AAAA/NXDOMAIN + four verified HTTPS200.

Runner evidence requires ordered events and process restart, never promotes
unit tests to live PASS, and only writes PASS after cleanup succeeds. Final gateway
evidence is read after shutdown and SSH/log closure: dedicated resource closure
may occur during that bounded shutdown, not immediately after Android exits. ADB is for
diagnostic installation/config/start/restart and bounded evidence; it is not a
transport. Set radios beforehand; the runner does not modify radio settings.
Cleanup stops the exact task-owned remote executable, removes its directory,
uninstalls the diagnostic app and waits for the SSH child. Preserve allowlisted
evidence, then remove task-owned disposable profiles/binaries/logs locally.

No TUN, orchestrator, second carrier, generic UDP, HA, stream migration, field
coverage, production capacity or beta rollout follows from this gate.
