# Family Connect for iPhone

Version **0.1.0 (build 3)**, task IOS-APP-20261224: the application an owner can use, with
activation by invitation and the MESH mode. It is a **source candidate**: built unsigned by CI,
never installed on an iPhone, never run through a system VPN or Telemost.
[Report in Russian: what was done, what was checked, what an installation needs](../../docs/releases/2026-12-24-ios-app.ru.md).

HTTP/2 and HTTP/3 are prepared in the storage and in the start request but their transport is
not in this build; the application does not offer them (`TunnelPlan.offered`).

The laboratory candidate 0.0.1 (build 2) that imported hand-made test material is replaced.
Its receipts stay as history: [bridge](../../docs/releases/2026-11-17-ios-mesh-bridge.md),
[development handoff](../../docs/releases/2026-11-17-ios-development-handoff.md).

## What the owner sees

| Screen | Content |
| --- | --- |
| Invitation | A field for the code `FC-XXXX-…` or the link from the invitation page, paste and «Активировать». A refusal is explained in words (wrong or used code, no connection, device clock). |
| Main | State («Отключено», «Подключаемся…», «Подключено»), the current stage («Получаем доступ к MESH…», «Соединяемся со шлюзом MESH…», «Работаем через MESH.»), one button, the reason of the last failure, the device number, the version and «Проверить доступ устройства». |

All wording is Russian and lives in `App/Texts.swift`. Codes come from the shared Go code and
from the system; no sentence carries an address, a key or a system dump.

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
   Windows MESH worker. Speed profile P0.
7. **Packets.** As before: `NEPacketTunnelFlow` → gVisor channel endpoint → the patched Xray
   packet engine → `wholedevice.Session` (IPv4 TCP and DNS).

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
`gateway`, `routes`, `on`, then `failed` or `stopped`. A failure keeps the first reason and a
technical detail such as `STARTUP/STARTUP_BUDGET` without addresses or names.

| Code | Meaning |
| --- | --- |
| -1 … -9 | The existing ABI: invalid, closed, queue full, unsupported, wait timeout, startup, transport, underlay, material. |
| -10 | The gateway or the family refused this device. |
| -11 | Access data could not be obtained and nothing usable is saved. |
| -12 | Device key or profile missing, damaged or made for another device. |
| -13 | The gateway did not answer in time. |
| -14 | The network failed while connecting. |
| -15 | Connected, but the check through the tunnel got no answer (reserved for HTTP modes). |
| -16 | Access data or certificates outside their validity: the device clock. |
| -17 | TLS trust was refused. |

After the tunnel has ended the system keeps only the error; its code is one of these
(`fetchLastDisconnectError`), and the application turns it into a sentence.

## Build and checks

`iOS MESH unsigned boundary` (`.github/workflows/ios-mesh.yml`) runs for changes under
`clients/ios`, `carrier` and the packet engine. No Apple account, device, certificate,
signing key or profile is used.

Pins: macos-15 arm64 runner, Xcode **16.4 (16F6)**, both iOS SDKs **18.5**, minimum iOS 16.0,
Go **1.26.1**. Both native targets are GOOS=ios/GOARCH=arm64 with the clang triples
`arm64-apple-ios16.0` and `arm64-apple-ios16.0-simulator`. Simulator: iPhone 16, iOS 18.5.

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

- Go tests of `bridge` with the race detector, three runs, and the shared packet engine.
- Both targets build; the linked binaries contain the session, MESH and control symbols; the
  Mach-O platform is right; the module closure has no `sagernet/sing`.
- The application runs in the simulator with `--self-test`: twelve groups of isolated checks
  that cross Swift, C and Go for real (packet copy and queue, cancellation, the slow start
  behind a configured tunnel, provider lifecycle, Keychain store with a fixture driver, the
  start request, the control call, the application model with fixture VPN preferences).
  They touch no VPN configuration, no Keychain and no network; zero native handles must remain.

`tests/test_ios_project.py` (Linux): the project lists every Swift source once, the header
matches the Go exports and what Swift calls, the trust anchor equals the Family one.

Artifacts: unsigned application with the embedded extension, native archives, link maps,
symbol and platform inventories, package and module closure, source archives, notices,
toolchain and SHA manifest, logs, simulator receipt and screenshot.

## Reuse and dependency closure

Nothing of the transport is new. The `restrictedandroid/packet` engine has no JNI
dependency; a bounded gVisor channel endpoint replaces the OS descriptor. The product session
is `carrier/desktopmesh` (readiness cache, receipt, dial), the same package the desktop worker
uses: signed bootstrap, Room Broker admission, Family TLS, ReliableStream, mux, DNS and
Telemost VP8/RTP are unchanged. The Friends client in `bridge/friends.go` follows the wire
format of `control/friends/access.py`; its proof is byte-equal to the carrier client's (test).

Xray pin `d2758a023cd7f4174a5a5fa4ff66e487d4342ba0`; gVisor pin
`v0.0.0-20260122175437-89a5d21be8f0`. The Android packet patch is unchanged;
`xray-endpoint-only.patch` adds the build tag `fc_packet_endpoint`, which leaves out the
dispatcher and the platform TUN constructors. Without it the dispatcher imports
**GPL-3.0-or-later sing**; the closure check rejects that. The closure keeps Xray MPL-2.0,
gVisor Apache-2.0, permissive transitives and the Go runtime notices. CI archives the
dependency sources (modified Xray included), both patches and the repository sources at the
exact commit. MPL modifications are not relicensed.

## ABI

`Shared/Bridge.h`: fixed-width integers, monotonic handles, copy in and copy out, no retained
Go or Swift pointer.

| Call | Use |
| --- | --- |
| `fc_ios_start(config, size, mode)` | Mode 3: a product session from JSON (`transport`, `interface`, `identity`, `version`, `build`, `attempt`, optional `cached`). Unknown fields, unknown transports and mode 0 are refused. Modes 1, 2, 4 and 5 are fixtures of the isolated checks: synthetic DNS, a start that never ends, a start that takes a second, a refusal after a second. |
| `fc_ios_state`, `_write`, `_read`, `_cancel`, `_stop`, `_commit_start`, `_handles` | As before. States 1/2/3/4: starting, packet engine ready, failed, stopped. |
| `fc_ios_info(handle, out, capacity)` | The status record as JSON. |
| `fc_ios_take_cache(handle, out, capacity)` | Once, the access state to store. Zero: nothing; more than the capacity: the size needed, still pending. |
| `fc_ios_control(request, size, out, capacity)` | One question of the application, JSON in and out: `identity`, `describe` (offline), `activate`, `status`. Blocks while it talks to the Friends service; never called on the main thread. |
| `fc_ios_control_cancel()` | Ends the control requests running now. |

Limits: MTU 1280, 64 input packets, 64 output packets, 4 handles. A full input queue returns
-3; this is bounded loss, not backpressure. Swift arms one read at a time. The first failure
survives stop; stop releases everything and removes the handle. Cancellation unblocks startup
and read. Late callbacks cannot restart a pump. The first product session sets a soft Go
memory limit of 36 MiB: the system ends a packet tunnel above about 50 MiB (iOS 15 and later,
[Apple DTS](https://developer.apple.com/forums/thread/73148); not measured on a device).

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
| Keychain group `$(AppIdentifierPrefix)<bundle>.materials`, shared by the application and the packet tunnel | `device-identity` (96 bytes, created once), `mesh-access` (the signed access state, written by the tunnel), `http2-profile` and `http3-profile` (unused in this build). |
| Saved VPN configuration | `version` and `mode`. |
| Application defaults | The chosen mode and the number of the activated device. |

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

No always-on or kill-switch claim follows from any of this. The simulator is not a VPN proof.
