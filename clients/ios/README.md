# Tact VPN for iPhone

Version **0.2.0 (build 4)**, task IOS-APP-20261224: the application an owner can use, with
activation by invitation and three modes: MESH, HTTP/2 and HTTP/3. It is a **source candidate**:
built unsigned by CI, never installed on an iPhone, never run through a system VPN, a real
gateway or Telemost.
Reports in Russian: [0.2.0, HTTP/2 and HTTP/3](../../docs/releases/2026-12-24-ios-http.ru.md) ·
[0.1.0, the application and MESH; what an installation needs](../../docs/releases/2026-12-24-ios-app.ru.md).

The same sources, with screens of their own, are the application for Mac:
[`clients/macos`](../macos/README.md). What differs there is behind `#if os(macOS)` in the
Swift sources and behind start mode 6 in the library, and nothing of it changes the iPhone.

The laboratory candidate 0.0.1 (build 2) that imported hand-made test material is replaced.
Its receipts stay as history: [bridge](../../docs/releases/2026-11-17-ios-mesh-bridge.md),
[development handoff](../../docs/releases/2026-11-17-ios-development-handoff.md).

## What the owner sees

The look the other applications have, approved on 25 December 2026
([report in Russian](../../docs/releases/2026-12-26-iphone-look.ru.md),
[design](../../docs/design/android-terminal.ru.md)): thin frames with everything inside, a menu of
four sections below, the round button with the load of the server on its ring, the old flat map on
the main page and the globe on «Маршрут».

| Page | Content |
| --- | --- |
| Главная | The load of the server and the switch «Простой режим»; the wheel, which connects, disconnects and, without access, opens the invitation; the state and the reason of a failure in one line; network, signal, traffic, server, protocol; the flat map. |
| Простой режим | One large button, few large words, and two lists below: server and protocol. |
| Чаты | Says that messages work in the applications for Android and Linux. |
| Маршрут | The globe, which a finger turns; server and protocol; the approximate place of the phone, only after a press; details of the connection. |
| Настройки | «Подписка» (whether the access is open, a new invitation), «Подключение» (protocol, activation files for HTTP/2 and HTTP/3, the device code, which apps use the VPN, limitations), «Вид» (mode, language, movement), «Помощь» (support, device number, diagnostics the owner sends by hand, the last failure), «О приложении» with «Для специалистов», «Пригласить друга» with a QR code. |

Sheets over a page: server, protocol, invitation, the last failure, the steps of a connection,
limitations. The page follows the size of text of the system up to 200 %, turns with the phone and
stands in the middle of an iPad. VoiceOver labels are set; none of this was tried on a real device.

Every sentence is written in Russian and English side by side, `T("…", "…")`; those about codes live in
`App/Texts.swift`. Codes come from the shared Go code and from the system; no sentence carries an
address, a key or a system dump. The language follows the system unless one is chosen in «Вид».

| File | What it holds |
| --- | --- |
| `Look.swift`, `Parts.swift` | Colours, letters, icons, the logo; frames, rows, buttons, switches. |
| `Wheel.swift` | The round button. It moves for three rounds after a press and then stands. |
| `Earth.swift`, `Globe.swift` | The land, the flat map, the globe. |
| `Signals.swift` | The kind of the network, the load of the server, traffic of the session, the approximate place. |
| `Shell.swift` | Which page and sheet is open, how the window looks, and what the pages say about the VPN. |
| `Home.swift`, `Pages.swift`, `Sheets.swift` | The pages. `Room` in `Home.swift` finds all sizes from the size of the window. |
| `AppModel.swift`, `Control.swift` | The state of the application and its questions to the Go code. |
| `Scenes.swift` | States of the pages over fixtures, for the pictures a build takes. |

**The load of the server** comes from the public file the other applications read,
`https://185.251.89.19:8443/status/server-load.json`, asked for every 15 seconds while «Главная» or
«Маршрут» is on screen, without cookies, a cache or anything about the device. It exists for MESH only;
nobody has told where the server of an activation file stands, so the page says «Сервер из файла».

**The approximate place** is asked for after a press of «Показать моё место». The system decides
itself; the place is rounded to about ten kilometres, lives in memory and is neither saved nor sent.
Only the wish to see it is remembered.

What the build does **not** do: reconnect by itself, connect on demand, block traffic while
it is off (`includeAllNetworks` and `enforceRoutes` are refused), carry UDP other than DNS,
or carry IPv6 (IPv6 is routed into the tunnel and dropped there, so it does not go around it).
A change of network, for example from Wi-Fi to mobile data, ends the session.

## How a session is made

1. **Device key.** On the first activation the application asks the Go code for a new key
   (X25519, Ed25519 seed and WireGuard key, 96 bytes) and stores it in the Keychain group
   shared with the packet tunnel. It is created once and never replaced (`SecureStore.create`).
2. **Activation.** The Go code talks to the Friends service the same way the other clients do:
   challenge, Ed25519 proof bound to the device keys, `activate`. An invitation link is
   exchanged for its code first. The application keeps a note that this device is activated;
   after a reinstall the Keychain still holds the key and the note is restored by a status
   request.
3. **Saved VPN configuration.** It holds `{version: 2, mode}` and nothing else. Keys, access
   data and profiles stay in the Keychain. One configuration is reused; the one the laboratory
   build left is taken over.
4. **Start.** The packet tunnel reads the mode, builds the start request from the Keychain
   and starts a product session (mode 3 of `fc_ios_start`). It needs nothing from the
   application, so a start from the system settings works too.
5. **MESH access data.** The session asks the Friends service for them through the bound
   physical interface, checks them against the Family trust anchor (`bridge/update.pub`, a
   copy of `clients/desktop/update.pub`; a test compares the files) and hands the new state
   back; the tunnel stores it in the Keychain within a second. While saved data still work, a
   new request is made at most once in five minutes; with nothing usable saved it is made at
   once, because the owner asked to connect now.
6. **Gateway.** `desktopmesh.Dial` and `Connection.Activate`: the code path of the Linux and
   Windows MESH worker. Speed profile P0. The session begins in the meeting of МТС Линк where
   the gateway waits, and keeps Telemost in reserve
   ([order](../../docs/releases/2026-12-26-mesh-mts-first.ru.md)). It knows the meeting from
   the last session: the tunnel keeps what the Go code hands over, in the Keychain, and puts it
   into the next start request. The first session of a device goes through Telemost.
7. **Packets.** As before: `NEPacketTunnelFlow` → gVisor channel endpoint → the patched Xray
   packet engine → `wholedevice.Session` (IPv4 TCP and DNS).

Steps 5 and 6 are those of MESH. [HTTP/2 and HTTP/3](#http2-and-http3) replace them with a
signed activation file and a gateway of their own.

### The one-minute rule

iOS ends a tunnel whose `startTunnel` has not completed after 60 seconds (iOS 16.5 and later,
[Apple DTS](https://developer.apple.com/forums/thread/731820)); a MESH start is allowed 150.
`PacketBridge` therefore gives the session 20 seconds (`grace`). If it came up, the tunnel is
configured and admitted as before. If it failed, the start fails with its reason and the
tunnel never exists. If it is still starting, the tunnel is configured and reported started
with nothing passing: packets read before admission are dropped, not held. When the session
is ready it is admitted (`fc_ios_commit_start`) and packets pass; if it fails, the tunnel is
cancelled with the reason. During that time the system shows the VPN as connected; the
application reads the stage from the tunnel once a second and says «Подключаемся…» until
the stage is `on`.

### Reasons

Stages of the status record (`fc_ios_info`, read through `handleAppMessage`): `access`,
`gateway`, `check` (HTTP modes), `routes`, `on`, then `failed` or `stopped`. A failure keeps the
first reason and a technical detail such as `STARTUP/STARTUP_BUDGET`, `PROFILE`,
`CONNECT/CERTIFICATE_HOSTNAME`, `HTTP_404`, `REFUSED` or `PROBE/NO_ANSWER`, without addresses
or names. While a session runs the detail `MEMORY` says that connections were ended to keep the
tunnel within its memory. In MESH `MTS_USED` says that the session goes through МТС Линк, and
`MTS_` with a reason (`MTS_SILENT`, `MTS_MEETING_403`), alone or after the detail of a failure,
why no meeting led to the gateway.

| Code | Meaning |
| --- | --- |
| -1 … -9 | The existing ABI: invalid, closed, queue full, unsupported, wait timeout, startup, transport, underlay, material. |
| -10 | The gateway or the family refused this device. |
| -11 | Access data could not be obtained and nothing usable is saved. |
| -12 | Device key or profile missing, damaged or made for another device. |
| -13 | The gateway did not answer in time. |
| -14 | The network failed while connecting. |
| -15 | Connected, but the check through the tunnel got no answer (HTTP modes). |
| -16 | Access data or certificates outside their validity: the device clock. |
| -17 | TLS trust was refused. |

After the tunnel has ended the system keeps only the error; its code is one of these
(`fetchLastDisconnectError`), and the application turns it into a sentence.

## HTTP/2 and HTTP/3

The two modes carry VLESS over the XHTTP transport of the pinned Xray to a gateway of the
family (`scripts/xhttp_gateway_config.py`): HTTP/2 on TLS 1.3 over TCP, HTTP/3 on QUIC. They
are the modes the Windows client has, with the same profiles and the same gateways.

**Activation file.** The operator issues a signed file for one device
(`scripts/activate_windows_tcp.py`, grant version 3) from the device code the application
shows: `FC1-` and the WireGuard public key of the device key. The application passes the file
to the Go code (`http-import`), which accepts it only if the signature is the one of the
activation anchor (`bridge/activation.pub`, the key of `clients/windows/activation.pub`; a test
compares the files), the grant names this device, every field has the exact form the signer
writes, the file is not past its acceptance deadline and is not older than the record already
kept for the same mode. What is kept in the Keychain is the signed file itself, at most 8 KiB;
the packet tunnel checks signature and device again at every start. Files of the TCP modes of
other platforms are named as unsupported, anything else as rejected.

**Start.** `access`: the key and the record are opened. `gateway`: a connection to the
gateway of the record. `check`: a DNS question through the tunnel; only its answer makes the
session ready, so a gateway that accepts connections and carries nothing fails the start with
-15. A wrong certificate, an expired one, an unknown path or a device the gateway does not
know end the start with their own reason. A start over HTTP/3 that gets nothing through goes
on over HTTP/2 when a record for it is loaded, as the other clients do; the screen then says
so. Nothing is retried after that: the owner decides.

**Transport.** Xray's XHTTP client is used as a library (`transport/internet/splithttp`); the
proxy layer above it, which the other clients run as a whole Xray process, is the code in
`bridge/http.go`: a VLESS request in front of each stream, the half-second in which the first
payload joins it, and the timeouts of Xray's default policy (300 seconds idle, one second
after one direction ended). Every TCP connection of the device is one stream with its own TLS
or QUIC connection; at most 64 exist at a time (256 in the session of a computer), and a 65th
waits up to ten seconds for a free one. When the device ends a connection, however it does it, the gateway is told at once and
lets go of the target: over HTTP/2 the socket closes, over HTTP/3 the QUIC connection is closed
first, because a gateway hears nothing from a UDP socket that is gone and would keep the
connection to the target for its idle timeout of 30 seconds. The end of the whole session is
the exception: its sockets close at once and nothing more is sent, so what was open over
HTTP/3 at that moment stays at the gateway for those 30 seconds. DNS questions of the whole device share one VLESS UDP stream per resolver (`1.1.1.1`,
then `9.9.9.9` after 1.5 seconds without an answer). Sockets are made only for a stream of
the running session, only to the gateway of its record, and only bound to the physical
interface; Xray's own dialer and logger are replaced process-wide for that.

**When a session ends by itself.** A target that does not answer or that the gateway refuses
says nothing about the gateway. The session ends with -13 or -14 only when six streams in a row
failed at the gateway, for at least 45 seconds, and nothing at all came from the gateway in
that time; with -10 when the gateway stops knowing the device. HTTP/2 connections use TCP
keep-alive (45 seconds idle, three probes 15 seconds apart), QUIC its own. As in MESH there is
no reconnection.

**Settings that differ from the other clients, all for memory.** The packet tunnel has about
50 MiB. `bridge/httpconfig.go` writes out the transport settings the other clients let Xray's
configuration reader fill in; a test compares them with what that reader builds
(`bridge/testdata/xhttp-golden.json`). Five values differ on purpose: a connection carries one
stream and is not reused; the receive window of a stream is 512 KiB and does not grow (HTTP/2
would keep up to 4 MiB of a stream nobody reads, the QUIC of the pinned Xray 2 to 6 MiB; the
QUIC values are visible in its handshake and equal the defaults of quic-go); an upload request
of the packet-up mode carries 128 KiB instead of 1 MB; at most eight upload requests are
unanswered at a time; HTTP/2 sends no PING of its own. The comment in that file gives the
reason and the measurement for each.

**What a stream holds**, measured in the tests against a gateway: about 0.7 MiB when the
device stopped reading a download, 0.1 to 0.5 MiB when the target stopped taking an upload,
about 0.1 MiB when idle, nothing once closed. 64 stalled streams still exceed what the tunnel
has, so a guard watches the Go heap: above 20 MiB it collects garbage and, if that was not
enough, ends the oldest quarter of the connections that have held data for a second; above
28 MiB it ends all that hold data. The device sees those connections reset; the session goes
on. The thresholds are estimates: the extension's memory has not been measured on a device.

**Changes to Xray**, each a patch file applied by `build.py` and shipped with the notices:

| Patch | What it does |
| --- | --- |
| `xray-transport-without-sing.patch` | The system dialer and listener took one function type from sing; they declare it themselves. No behaviour changes. |
| `xray-xhttp-client.patch` | HTTP/2 obeys the receive windows of the stream settings; a single-use HTTP/2 connection has no idle timer that would keep it in memory after it closed; a client that carries one connection closes its transport with it, which over HTTP/3 is the QUIC packet that tells the server; the packet-up client stops sending while `scMaxBufferedPosts` requests are unanswered (stock Xray sends on without limit when the target is slower than the sender); two data races in the client are closed. |
| `xray-xhttp-without-reality.patch` | Under the build tag of this client XHTTP links no REALITY: no mode here uses it, and its server library brings a module under LGPL-3.0. Settings that ask for it fail instead of going on without TLS. Without the tag nothing changes. |

Not part of this client: the AWG and TCP (REALITY) modes, a gateway reached by name instead of
by IPv4 address, IPv6 to the gateway.

## Build and checks

`iOS MESH unsigned boundary` (`.github/workflows/ios-mesh.yml`) runs for changes under
`clients/ios`, the letters and maps of `clients/assets`, `carrier` and the packet engine. No Apple account, device, certificate,
signing key or profile is used.

Pins: macos-15 arm64 runner, Xcode **16.4 (16F6)**, both iOS SDKs **18.5**, minimum iOS 16.0,
Go **1.26.1**. Both native targets are GOOS=ios/GOARCH=arm64 with the clang triples
`arm64-apple-ios16.0` and `arm64-apple-ios16.0-simulator`. Simulators, all with iOS 18.5: iPhone 16,
iPhone SE and iPad.

On the matching Mac, from a clean committed checkout:

```sh
export DEVELOPER_DIR=/Applications/Xcode_16.4.app/Contents/Developer
python3 clients/ios/build.py --out /tmp/fc-ios-result
python3 clients/ios/simulator.py --out /tmp/fc-ios-result
```

Linux, Go tests only: `python3 clients/ios/build.py --go /path/to/go1.26.1/bin/go --out /tmp/fc-ios-host --host-only`.
Use a fresh output directory each time. `project.py` generates the Xcode project, the plists
and the entitlement declarations; the version is `VERSION`/`BUILD` there. Declarations are
not entitlement grants; `CODE_SIGNING_ALLOWED=NO`.

What the workflow checks:

- Before anything is built, the module list of the iPhone library is checked: no
  `sagernet/sing`, `xtls/reality` or `juju/ratelimit` (`linked` in `build.py`; this also runs
  with `--host-only` on Linux).
- Go tests of `bridge` with the race detector: everything but the HTTP modes three times,
  then the HTTP tests once (they take most of a minute), and the shared packet engine.
- The HTTP tests run a gateway in a process of their own: the XHTTP listener of the pinned
  Xray with TLS 1.3, as a real gateway is configured, in both transports and both modes.
  They cover the start check and every refusal it names, TCP and DNS through the tunnel, the
  fallback from HTTP/3, the end of a session whose gateway is lost or forgets the device,
  that no socket is made outside a session or to another address, and the memory a stalled,
  blocked, idle and closed stream holds.
- `TestHTTPThroughTheRealXray` runs the client against **Xray itself**: `build.py` builds the
  server from the untouched pinned sources and starts it with the inbound
  `scripts/xhttp_gateway_config.py` renders (VLESS, XHTTP, TLS 1.3), a freedom and a blackhole
  outbound. Both transports and both modes: start check, DNS, 3 MiB echoed in pieces of every
  size, a target that speaks first, 6 MiB down with a pause and 6 MiB up to a slow target with
  a digest, 24 connections at once, a target the gateway is told to refuse and one that
  refuses, a connection the device closed and one it reset (the target must see each end
  within five seconds), a device the gateway does not know. The server is a tool of this
  test; it is neither linked nor part of the output. To run it elsewhere:
  `FC_XRAY=/path/to/xray`.
- Both targets build; the linked binaries contain the session, MESH and control symbols; the
  Mach-O platform is right.
- The application runs in the simulator with `--self-test`: seventeen groups of isolated checks.
  Twelve cross Swift, C and Go for real (packet copy and queue, cancellation, the slow start
  behind a configured tunnel, provider lifecycle, Keychain store with a fixture driver, the
  start request, the control call, the application model with fixture VPN preferences, an
  activation file nobody signed and a session on a stored record that does not open). Five are
  about the look (`LookTests.swift`): the words in both languages, three rounds of the wheel and
  no more, the sizes of the pages in windows of many sizes, the maps, the answer about the load.
  They touch no VPN configuration, no Keychain and no network; zero native handles must remain.
- The application draws its real pages over fixtures with `--preview all`, or with the names from
  `Scenes.swift`: every page and sheet, both languages, text twice as large and a phone that lies
  on iPhone 16, the main ones on iPhone SE and iPad. A page that is not drawn or is empty fails
  the run. The PNG files are in `screens` of the artifact; the main ones are also in the log, each
  as base64 after a line `picture <name>`.

`tests/test_ios_project.py` (Linux): the project lists every Swift source once, the header
matches the Go exports and what Swift calls, both anchors equal the ones of the other clients,
every patch beside the build is applied in order and shipped, the excluded modules are
refused, the modes the screens offer are the ones the library starts. `tests/test_apple_look.py`:
every sentence has its English, every character has its glyph in the letters that are shipped, letters
and maps are resources of the application and not of the tunnel, the application itself asks only the
address of the load, the build draws every page.

Artifacts: unsigned application with the embedded extension, native archives, link maps,
symbol and platform inventories, package and module closure, source archives, notices,
toolchain and SHA manifest, logs, simulator receipt and screenshot.

## Reuse and dependency closure

The `restrictedandroid/packet` engine has no JNI dependency; a bounded gVisor channel
endpoint replaces the OS descriptor. The MESH session is `carrier/desktopmesh` (readiness
cache, receipt, dial), the same package the desktop worker uses: signed bootstrap, Room Broker
admission, Family TLS, ReliableStream, mux, DNS and Telemost VP8/RTP are unchanged. The
Friends client in `bridge/friends.go` follows the wire format of `control/friends/access.py`;
its proof is byte-equal to the carrier client's (test). The HTTP modes use the XHTTP client of
the same pinned Xray; what is written for them is described [above](#http2-and-http3).

Xray pin `d2758a023cd7f4174a5a5fa4ff66e487d4342ba0`; gVisor pin
`v0.0.0-20260122175437-89a5d21be8f0`. The Android packet patch is unchanged;
`xray-endpoint-only.patch` adds the build tag `fc_packet_endpoint`, which leaves out the
dispatcher and the platform TUN constructors; three more patches serve the HTTP modes. Left
alone, the dispatcher and the system dialer import **GPL-3.0-or-later sing**, and XHTTP
imports REALITY with **LGPL-3.0 juju/ratelimit**; the closure check rejects all three. The
closure of 41 modules keeps Xray MPL-2.0, gVisor and gRPC Apache-2.0, permissive transitives
(quic-go of the pinned Xray, uTLS, qpack, x/net and others) and the Go runtime notices; the
[audit](../../docs/legal/DEPENDENCY_LICENSE_AUDIT.md) lists what the HTTP modes added. CI
archives the dependency sources (modified Xray included), every patch and the repository
sources at the exact commit. MPL modifications are not relicensed.

## ABI

`Shared/Bridge.h`: fixed-width integers, monotonic handles, copy in and copy out, no retained
Go or Swift pointer.

| Call | Use |
| --- | --- |
| `fc_ios_start(config, size, mode)` | Mode 3: a product session from JSON (`transport` `mesh`, `http2` or `http3`, `interface`, `identity`, `version`, `build`, `attempt`; `cached` and `meetings` for MESH; `profile` and, for HTTP/3, `spare` for the HTTP modes). Unknown fields, unknown transports and mode 0 are refused. Mode 6: the same session on a computer, asked for by the application for Mac: 256 HTTP streams instead of 64, no guard of the memory, no soft memory limit, and `-macos` instead of `-ios` in the version told to the MESH access service. Modes 1, 2, 4 and 5 are fixtures of the isolated checks: synthetic DNS, a start that never ends, a start that takes a second, a refusal after a second. |
| `fc_ios_state`, `_write`, `_read`, `_cancel`, `_stop`, `_commit_start`, `_handles` | As before. States 1/2/3/4: starting, packet engine ready, failed, stopped. |
| `fc_ios_info(handle, out, capacity)` | The status record as JSON. |
| `fc_ios_take_cache(handle, out, capacity)` | Once, the access state to store. Zero: nothing; more than the capacity: the size needed, still pending. |
| `fc_ios_take_meetings(handle, out, capacity)` | The same for the meetings of the gateway and how the last connections went, at most 8 KiB, once per change; also after the session has failed, until `fc_ios_stop`. |
| `fc_ios_control(request, size, out, capacity)` | One question of the application, JSON in and out: `identity`, `describe`, `http-import` (offline), `activate`, `status`, `refer` (a link for a friend and how many are left; the service gives it to an active device only). Blocks while it talks to the Friends service; never called on the main thread. |
| `fc_ios_control_cancel()` | Ends the control requests running now. |

Limits: MTU 1280, 64 input packets, 64 output packets, 4 handles. A full input queue returns
-3; this is bounded loss, not backpressure. Swift arms one read at a time. The first failure
survives stop; stop releases everything and removes the handle. Cancellation unblocks startup
and read. Late callbacks cannot restart a pump. The first product session of the phone (mode
3, not mode 6) sets a soft Go memory limit of 36 MiB: the system ends a packet tunnel above about 50 MiB (iOS 15 and later,
[Apple DTS](https://developer.apple.com/forums/thread/73148); not measured on a device). The
HTTP modes add bounds per stream and a guard of the heap, see [above](#http2-and-http3).

## Underlay boundary

`NWPathMonitor` selects Wi-Fi or cellular. Every socket of the Go code still passes
`underlay.New` before bind or connect. The iOS hook requires an up, non-loopback `en*` or
`pdp_ip*` interface with IPv4, applies `IP_BOUND_IF` and reads the index back; anything else
denies the socket. The resolver is the first usable IPv4 one of the physical network, read
with `res_ninit` before the tunnel's own DNS exists (`1.1.1.1` otherwise). No private API, no
hidden TUN descriptor.

This scoping is the anti-recursion path, **not** proof of routing on an installed provider.
With a slow start the tunnel's routes exist while the session is still connecting; its own
sockets stay on the physical interface by the same scoping. Path change or loss cancels.
`includeAllNetworks` and `enforceRoutes` are refused: enforced routing can supersede interface
scoping. Default routes do not override more specific or local routes. This is not a
leak-proof system policy.

Numeric IPv4 DNS, tcp4 and udp4 only. IPv6-only networks, DNS64 and NAT64 are unsupported.

References: [NEPacketTunnelProvider](https://developer.apple.com/documentation/networkextension/nepackettunnelprovider),
[routing](https://developer.apple.com/documentation/networkextension/routing-your-vpn-network-traffic),
[IPv6, DNS64 and NAT64](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/NetworkingOverview/UnderstandingandPreparingfortheIPv6Transition/UnderstandingandPreparingfortheIPv6Transition.html).

## What is stored

| Where | What |
| --- | --- |
| Keychain group `$(AppIdentifierPrefix)<bundle>.materials`, shared by the application and the packet tunnel | `device-identity` (96 bytes, created once), `mesh-access` (the signed access state, written by the tunnel), `mesh-meetings` (the links of the meetings and how the last connections went, written by the tunnel), `http2-profile` and `http3-profile` (the signed activation file of each mode, written by the application on import). |
| Saved VPN configuration | `version` and `mode`. |
| Application defaults | The chosen protocol (`mode`), the number of the activated device, and how the window looks: `view`, `motion`, `language`, and `place`, which says only that the owner wants to see it. |

Keychain items are `AfterFirstUnlockThisDeviceOnly` and not synchronized: the tunnel can start
in the background after the first unlock, and nothing moves to another device through a
backup. Before the first unlock after a reboot the start fails with a sentence saying so. An
unsigned build has no Keychain group and says so on the invitation screen. Swift, JSON and Go
can leave copies in memory; erasure of every copy is not claimed.

## Development signing and installation — owner's Mac only

CI stays without an account and without secrets. What an installation needs:

- A **paid Apple Developer Program team**: the Network Extension entitlement is not part of
  free provisioning on iOS ([Apple DTS](https://developer.apple.com/forums/thread/825136)).
- A Mac with an Xcode that supports the phone's iOS. Xcode 16.4 with SDK 18.5 is what CI
  qualifies; a newer pairing needs its own build and launch check.
- App ID `<bundle>` and `<bundle>.tunnel`, both with Network Extension (packet tunnel) and
  Keychain sharing, two development profiles for the same team and the registered device.

Keep certificates, keys and profiles outside Git and CI; no passwords or private material in
chat. From a clean checkout of the exact commit and its verified unsigned output:

```sh
export DEVELOPER_DIR=/Applications/Xcode_16.4.app/Contents/Developer
python3 clients/ios/development.py --unsigned /private/tmp/fc-ios-result \
  --out /private/tmp/fc-ios-development --team "$APPLE_TEAM_ID" \
  --bundle "$APP_BUNDLE_ID" --app-profile "$LOCAL_APP_PROFILE" \
  --tunnel-profile "$LOCAL_TUNNEL_PROFILE"
xcrun devicectl device install app --device "$TEST_DEVICE_ID" \
  /private/tmp/fc-ios-development/products/FamilyConnect.app
```

The helper checks source and hash provenance, team, App IDs and prefixes, the development,
device, expiry, Network Extension and Keychain grants, builds and verifies the signature and
the shared group. The installation command is explicit, not run by the helper.

Distribution beyond registered devices is a separate decision and is not prepared here:
uploads to App Store Connect must be built with Xcode 26 and the iOS 26 SDK or later
([Apple, 28 April 2026](https://developer.apple.com/news/upcoming-requirements/?id=04282026a)),
VPN applications may be offered only by developers enrolled as an organization and must show
what data they collect before use (App Review Guideline 5.4), and the application has no icon.

## First signed-iPhone acceptance (NOT_RUN)

1. Record the phone model and iOS build, the Xcode, the team and the profiles. Install. Deny
   and then allow the VPN configuration prompt; reopen the application; check that there is
   one own configuration; press «Отменить подключение» during a start.
2. Activation with a real invitation on the phone; relaunch; reboot and start before the first
   unlock (expected refusal) and after it; reinstall and see the activation restored.
3. On controlled IPv4 Wi-Fi, one bounded real MESH start for a device the gateway admits.
   Note how long it takes and whether it crossed the one-minute rule; compare the system
   state, the stages in the application and the gateway's own observation. Then a device
   without MESH access: the refusal sentence.
4. Captured traffic: no signalling, DNS, ICE, STUN, TURN or media of the session inside the
   tunnel; TCP and DNS pass; other UDP and IPv6 do not leave around the tunnel. Stop frees
   resources and restores ordinary routing. Memory of the extension during a session.
5. Bounded restart, background, sleep and Wi-Fi to cellular change (expected: the session
   ends with the network sentence).
6. HTTP/2 and HTTP/3: copy the device code, load the activation file the operator issued for
   it, one bounded start of each mode against a gateway of the family, then a file of
   another device (refused) and a start in a network that blocks UDP (HTTP/3 goes on over
   HTTP/2 and says so). With many applications open, a large download and a large upload:
   the memory of the extension, and whether the detail `MEMORY` ever appears.

No always-on or kill-switch claim follows from any of this. The simulator is not a VPN proof.
