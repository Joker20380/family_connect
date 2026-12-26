# Tact VPN for Mac

Version **0.1.0 (build 1)**, task MACOS-APP-20261224: the application of the iPhone on a Mac,
with activation by invitation and three modes: MESH, HTTP/2 and HTTP/3. It is a **source
candidate**: built unsigned by CI, never installed on a Mac, never run through a system VPN, a
real gateway or Telemost.
Report in Russian: [0.1.0, what it is and what an installation needs](../../docs/releases/2026-12-24-macos-app.ru.md).

## One application for two systems

The packet tunnel, the Go library, activation, storage, the reasons of a failure and the
isolated checks are the sources of the iPhone application in [`clients/ios`](../ios/README.md);
that guide describes how a session is made, the modes, the ABI and the dependency closure, and
all of it holds here. This folder adds what only a Mac has:

| File | What it is |
| --- | --- |
| `App/FamilyConnectMac.swift` | The entry point and the two screens, written for a window instead of a phone. |
| `build.py` | The unsigned build for both kinds of Mac and its checks. |
| `development.py` | Signing for the owner's own registered Macs. |

`clients/ios/project.py` generates the Xcode project of either system (`platform='macos'`);
the version is `MAC_VERSION`/`MAC_BUILD` there. The shared sources say `#if os(macOS)` in the
five places where the systems differ.

## What the owner sees

One window, in Russian, with the wording of `clients/ios/App/Texts.swift`.

| Screen | Content |
| --- | --- |
| Invitation | A field for the code `FC-XXXX-…` or the link from the invitation page, «Вставить из буфера обмена» and «Активировать». A refusal is explained in words. |
| Main | State, the mode (MESH, HTTP/2, HTTP/3; locked while connected), the current stage, one button, the reason of the last failure; «HTTP/2 и HTTP/3» with the device code `FC1-…`, «Загрузить файл активации…» and «Вставить активацию из буфера обмена»; the device number, the version and «Проверить доступ устройства». |

The connection is the system's VPN: it goes on when the window is closed or the application
quit, and can also be switched off in System Settings, VPN. The saved configuration is named
Tact VPN.

## What differs from the iPhone

| | iPhone | Mac | Why |
| --- | --- | --- | --- |
| Networks a session runs on | Wi-Fi, mobile data | Wi-Fi, the cable (`wiredEthernet`) | `SystemPathWatcher.physical`. The interface must still be an `en*` one with IPv4, and every socket is bound to it. |
| Keychain | the only one | the data protection keychain (`kSecUseDataProtectionKeychain`) | A Mac has two; only this one knows access groups, which is how the application and the packet tunnel share the device key. |
| Sleep | not applicable | the system ends the VPN (`disconnectOnSleep`) | The connections of a session are gone when the computer wakes; a tunnel that carries nothing would be left. |
| HTTP streams of a session | 64 | 256 | A computer keeps more connections open than a phone, and the 65th would wait ten seconds and fail. |
| Guard of the memory, soft Go memory limit | 20 / 28 MiB, 36 MiB | none | macOS imposes no memory limit on a packet tunnel ([Apple DTS](https://developer.apple.com/forums/thread/800887)). What one stream holds is bounded as on the phone, so 256 stalled streams hold about 180 MiB at most. |
| Version told to the MESH access service | `0.2.0-ios` | `0.1.0-macos` | |
| Sandbox | the system's | App Sandbox entitlements on both bundles | On a Mac the App Sandbox is mandatory for a Network Extension application extension ([Apple DTS](https://developer.apple.com/forums/thread/784800)). The application may connect out and read the file the owner picks; the tunnel may connect out and accept. |
| Binary | arm64 | arm64 and x86_64 in one | Apple silicon and Intel. |

The packet tunnel asks the library for the session of a computer with start mode 6 of
`fc_ios_start`; mode 3 stays the session of the phone. The request itself is the same JSON and
cannot name a computer: `bridge.Start.Desktop` is set by the native layer from the mode
(`TestStartNamesItsSystemOnlyThroughTheNativeLayer`). `TestHTTPStreamsAreBounded` runs the
bound of both.

## What the build does not do

Everything the iPhone application does not do: it does not reconnect by itself, connect on
demand, block traffic while it is off (`includeAllNetworks` and `enforceRoutes` are refused),
carry UDP other than DNS, or carry IPv6 (routed into the tunnel and dropped there). A change
of network ends the session, and so does the sleep of the computer; the owner connects again.
AWG and TCP (REALITY) are not part of it. There is no icon in the menu bar and no update check.

**It cannot be downloaded from a page and opened, as the Windows client can.** The packet
tunnel is packaged as an application extension, the way the iPhone has it. Apple allows that
packaging on a Mac for the Mac App Store and for development signing only
([TN3134](https://developer.apple.com/documentation/technotes/tn3134-network-extension-provider-deployment)).
A download signed with a Developer ID needs the tunnel as a system extension, which runs
outside the owner's login and cannot read the Keychain group the application writes; where the
device key lives would have to be decided anew. That is a separate task and is not prepared
here.

## Build and checks

`macOS app unsigned boundary` (`.github/workflows/macos-app.yml`) runs for changes under
`clients/macos`, `clients/ios`, `carrier` and the packet engine. No Apple account, certificate,
signing key or profile is used.

Pins: macos-15 arm64 runner, Xcode **16.4 (16F6)**, macOS SDK **15.5**, minimum macOS **13.0**,
Go **1.26.1**. The library is built twice, GOOS=darwin with GOARCH=arm64 and amd64 and the clang
triples `arm64-apple-macos13.0` and `x86_64-apple-macos13.0`, and joined with `lipo`.

On the matching Mac, from a clean committed checkout:

```sh
export DEVELOPER_DIR=/Applications/Xcode_16.4.app/Contents/Developer
python3 clients/macos/build.py --out /tmp/fc-macos-result
```

Linux: `python3 clients/macos/build.py --go /path/to/go1.26.1/bin/go --out /tmp/fc-macos-host --host-only`
runs the module list and the Go tests only. Use a fresh output directory each time.

What the build checks, in this order:

- Both targets pass the Swift compiler alone, for both architectures, before anything else is
  built.
- The module list of the library for darwin/arm64 and darwin/amd64 holds no `sagernet/sing`,
  `xtls/reality` or `juju/ratelimit`, and is the same for both.
- Go tests of what a Mac changes, with the race detector: the bound of the streams of the phone
  and of a computer, the system named to the access service, and, on a Mac only, the binding of
  a socket to a physical interface with read-back. The whole suite of the library, the real
  Xray server included, belongs to `iOS MESH unsigned boundary`, which runs on the same macOS
  for every change of the shared sources.
- The application and the packet tunnel build; both binaries hold both architectures, the
  session, MESH and control symbols, the Mach-O platform macOS and the minimum 13.0; the bundles
  say the version, the identifiers and the extension point the project declared; the icon is in
  place.
- **The isolated checks run in the built binary itself**: `FamilyConnect --self-test <file>`,
  without a window. They are the twelve groups the iPhone application runs in the simulator:
  packet copy and queue, cancellation, the slow start behind a configured tunnel, provider
  lifecycle, the Keychain store with a fixture driver, the start request, the control call, the
  application model with fixture VPN preferences, an activation file nobody signed, a session
  on a stored record that does not open; on a Mac also that the store asks for the data
  protection keychain and that the cable counts as a network. They cross Swift, C and Go for
  real and touch no VPN configuration, no Keychain and no network; zero native handles must
  remain. They run natively and, where the build machine can translate Intel code, in the
  Intel half too; the manifest says which.
- **The screens are drawn**: `FamilyConnect --preview <folder>` shows the real screens over the
  fixtures of the checks and writes three pictures: invitation, disconnected, connected. They
  show how the application looks; nothing in them is a connection. A picture as small as one
  of an empty window fails the build.

A Mac starts only signed code, so the two runs use a copy signed for the build machine alone
(ad hoc, without entitlements, so outside the sandbox); what is delivered stays unsigned.

`tests/test_macos_project.py` (Linux): the project lists every source once and shares all but
the screens with the iPhone, the iPhone project knows nothing of the Mac, both bundles are
sandboxed with nothing granted beyond what the code uses, the sources differ between the
systems exactly where this guide says, the excluded modules are refused for both architectures,
the workflow pins its actions.

Artifacts: the unsigned application as a zip, the universal library, link maps, symbol and
platform inventories for each architecture, package and module closure, source archives,
notices, toolchain and SHA manifest, the results of the isolated checks and the pictures.

## Development signing and installation — owner's Mac only

CI stays without an account and without secrets. What an installation needs:

- A **paid Apple Developer Program team**, the one the iPhone application needs: the Network
  Extension and Keychain group entitlements must be authorised by a provisioning profile
  ([TN3125](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles)).
- A Mac with Xcode 16.4, registered in that team; every Mac the build is to run on must be
  registered and named in the profiles.
- App ID `<bundle>` and `<bundle>.tunnel` for macOS, both with Network Extension (packet
  tunnel) and Keychain sharing, and two Mac development profiles for the same team.

Keep certificates, keys and profiles outside Git and CI; no passwords or private material in
chat. From a clean checkout of the exact commit and its verified unsigned output:

```sh
export DEVELOPER_DIR=/Applications/Xcode_16.4.app/Contents/Developer
python3 clients/macos/development.py --unsigned /private/tmp/fc-macos-result \
  --out /private/tmp/fc-macos-development --team "$APPLE_TEAM_ID" \
  --bundle "$APP_BUNDLE_ID" --app-profile "$LOCAL_APP_PROFILE" \
  --tunnel-profile "$LOCAL_TUNNEL_PROFILE"
ditto /private/tmp/fc-macos-development/products/FamilyConnect.app /Applications/FamilyConnect.app
```

The helper checks source and hash provenance, team, App IDs and prefixes, the device list,
expiry, Network Extension and Keychain grants, builds, and verifies the signature, the
embedded profiles, the sandbox and the shared group of both bundles. The copy into
`/Applications` is explicit, not run by the helper. **The helper has never been run**: it
follows the one of the iPhone application and what Apple documents for macOS, and its profile
rules are tested against a model (`tests/test_macos_project.py`), not against a real profile.

The first «Подключить» makes macOS ask whether the application may add a VPN configuration.

Distribution beyond registered Macs is a separate decision and is not prepared here: the Mac
App Store and TestFlight take this packaging but need a distribution certificate and profile,
review and an organisation account (guideline 5.4 for VPN applications); a download from a page
needs the system extension described above.

## What is stored

The same items as on the iPhone, in the Keychain group `$(AppIdentifierPrefix)<bundle>.materials`
of the data protection keychain of the owner's login: the device key, the MESH access state, the
meetings of the gateway and the signed activation file of each HTTP mode; the saved VPN
configuration holds `version` and `mode`; the application defaults, in its sandbox container,
hold the chosen mode and the number of the activated device. An unsigned build has no Keychain group and says so on the invitation
screen.

## Not checked anywhere

A signed build, a Mac, the system VPN and its permission prompt, routes and DNS on a Mac, the
physical resolver, sleep and wake, a change of network, the sandbox of both bundles (the runs in
CI are outside it), the Keychain group, a gateway of the family, Telemost, an activation file
from the real key, memory and battery over hours.
