[Русская версия →](README.ru.md)

# Tact VPN

_Formerly Family Connect. The LICENSE, package identifiers, addresses and file names keep the earlier name._

The accepted restricted-chat API/mailbox adapter now exists in shared Go and the
native VPN worker uses its coordinator. Linux now has a separate bounded private
parent/native chat IPC lane. UID/device-bound user-service admission now connects
API/mailbox requests to an existing MESH exit, with local socket/proof/cancellation
checks. Protected-underlying DIRECT, Linux service-only orchestration and the
Windows broker endpoint are **not integrated yet**. Installed restricted messaging
is NOT_RUN; this is not a completed parity release.

**Desktop parity106 is in progress, not released.** The accepted Android capsule
is pinned; both native workers build. Shared readiness and Linux atomic-cache/backend
integration pass targeted tests; health102 and GTK MESH/cancel/profile wiring now exist.
Linux native JSON projection and explicit seven-day online support consent are now
implemented/tested locally; no production uploads occurred. The independent user
service now owns collection after GUI exit; real private D-Bus/systemd restart and
revoke checks pass. Installed service/upgrade and Windows support remain open.
[RU/EN guide and limits](docs/clients/DESKTOP_DIAGNOSTICS106.md).
Exact APK emulator and real GTK screenshots are retained; remaining visual differences
are explicit. An unsigned offline system-component bundle exists.
RNS bootstrap now has a bounded native adapter and a locally wire-tested packaged runtime;
installed/live acceptance and the Windows runtime package remain outstanding.
Linux/Windows MESH, messenger, UI and installed-package acceptance are not complete.
GTK now has actual encrypted contacts/text/history controls and a locally tested
RNS mailbox path, with a Secret Service storage key. Linux voice now has bounded
Opus/Codec2 recording, preview and explicit send with local synthetic-audio checks;
notification acknowledgement/navigation and service notices now have local GTK/D-Bus checks.
An unprivileged user-session chat service now continues enabled delivery after Quit;
isolated real systemd/Secret Service/RNS checks cover crash recovery without replacing identity.
Linux announcement administration now uses this computer's authenticated proof,
explicit preview and server-side role/revision checks; local API/GTK tests pass.
No production role has been granted and no announcement has been published.
The shared Auto policy matches17 accepted-Java scenarios and now runs in the native
worker over bounded private IPC. Linux guard/cancellation checks use real isolated
kernel/TUN resources. A single-attempt MESH adapter shares the manual packet path;
protected normal configuration and AWG/TCP attempts now reuse the native signer
and existing helper engines. Linux now has the root Auto coordinator/capability
host, UID-bound command socket and memory-only systemd recovery intent. Local
checks cover explicit cancellation and manager restart/revocation, not installed
VPN acceptance. GTK now uses the authorized Auto client, synchronizes the signed
root/user catalog floor and shows Auto separately from its actual AWG/TCP/MESH
transport. The option requires a verified installed Auto capability, not a label
over TCP. Installed handoffs and Windows broker remain incomplete; no full parity
installer or public update is delivered by these internal components.
AWG teardown now retains an ownership journal after TUN death; real isolated
AWG3.1 checks cover daemon crash, resolver/routing/firewall restoration and preserving
foreign rules. This is not installed-host MESH/P1 or automatic-recovery acceptance.
Hardware audio/Android interoperability, installed service/upgrade acceptance,
restricted service-only delivery and the Windows messenger counterpart remain open.
[Full feature/status matrix](docs/releases/2026-10-23-desktop-parity106.md).

**MESH (Media Encapsulated Secure Hop)** is Tact VPN's secure media
transport. Its current carrier is VP8/RTP and its current media provider is
Telemost; the product name does not depend on that provider. It is not a
decentralized or multi-hop mesh network. Android108 includes this media path;
desktop media integration remains incomplete. See the
[transport model and limits](carrier/README.md#mesh-product-contract) and
[current status](docs/STATUS.md) and release details below.

Public Android **beta134 / Android8.1+ / ARM64**: [download and update in place](docs/getting-started.en.md).
Invitations and optional signed catalog10 offer verified cached AWG/TCP configuration,
connection deadlines and a local attempt journal. The Wi-Fi/mobile selection correction
is included. Exact-source CI, the original signer and public HTTPS delivery are verified.
The owner requested publication before physical-device, field and performance testing;
those checks are deferred. RU transport degradation and NL2 MESH intermittency remain open.
[Artifacts and limits](docs/releases/2026-12-23-android129-publication.md).

**Resilient connectivity for families and personal devices.**

Tact VPN helps people stay connected without having to understand which
transport or server works today. It is not a protocol picker or just another VPN:
connection continuity and automatic recovery are the product direction. Fast,
inexpensive VPN transports remain the normal path; a restricted service carrier
is a fallback, not the default.

The initial target is a technically capable family member helping relatives and
devices stay connected without repeatedly explaining configurations. Families
split across countries, including people with relatives in Russia, are a common
starting context—not a limit to the product's geography.

**[Try the Android beta](docs/getting-started.en.md)** · [Desktop installation](docs/clients.en.md) · [How it works](#how-it-works) · [Security](SECURITY.md)

## Current usable beta — implemented

Device Identity, Family admission, invitations and provisioning exist. Beta users
already use normal AWG/TCP connectivity; Android already has a VpnService/VPN
lifecycle. Automatic orchestration across normal and restricted transports is
**not product-complete**. Current clients still expose region/transport choices.

| Platform | Latest documented distribution and limits |
| --- | --- |
| Android8.1+ / ARM64 | **0.1.18-beta134 / code134**; optional catalog12; MESH can run over several rooms where the gateway offers them; the new Tact VPN look, messenger with voice, servers Amsterdam 1/2. Same signer/public bytes verified. Physical/field/performance tests deferred by owner. RU degradation/NL2 MESH intermittency open. |
| Linux | **0.2.11**, GTK 4/libadwaita; AppImage and DEB, legacy archive retained for advanced/manual use and updater compatibility. System dependencies and VPN helpers still require setup. |
| Windows 10 1809+ / 11 x64 | **0.2.20**; the new Tact VPN look, MESH mode with the engine of 30 December, explicit Amsterdam1/2 for AWG/TCP, invitation activation, independent signed update catalog16; installer has no trusted publisher signature. Prior installers remain immutable; affected Windows 10 device acceptance is pending. |
| macOS / iOS | No client release. iOS: source candidate **0.2.0** with invitation activation, MESH, HTTP/2 and HTTP/3, unsigned and never installed on an iPhone ([record](docs/releases/2026-12-24-ios-http.ru.md)). macOS: source candidate **0.1.0**, the iPhone application as a system VPN for Mac with the same three modes, unsigned and never installed on a Mac; an installation needs a paid Apple Developer account ([record](docs/releases/2026-12-24-macos-app.ru.md)). |

These are the last documented public/invitation versions, not a new artifact or
installed-device audit. See [versions and checksums](docs/releases.md),
[cross-platform release evidence](docs/releases/2026-09-26-server-list-crossplatform.ru.md)
and [Linux packaging](docs/linux-appimage-deb.ru.md). Windows 0.2.12 and earlier
need one manual transition before using the independent update catalog.

Windows 0.2.20 (30 December) is the current version: its MESH engine can run one connection over several rooms where the gateway offers them; the invitation page offers it.
Windows 0.2.19 (27 December) brought the new look and a newer MESH engine.
Windows 0.2.18 (24 December) replaced the slow MESH engine of 0.2.17, which brought HTTP/2, HTTP/3 and MESH; the new modes
have not yet run against a production gateway or on a real computer.
[Checks and limits](docs/releases/2026-12-23-windows-http-mesh.ru.md).

Desktop feature parity with Android messaging is not claimed. Android screen-off
notifications were confirmed; deep Doze latency and broader offline/restart
acceptance remain open. This remains a pilot, not a production-ready service.

## Restricted-network R&D — proven experimental

Isolated engineering acceptance passed on a **physical Redmi Android → real
Telemost VP8/RTP carrier → Amsterdam EU gateway → TCP/DNS Internet** path:

- Family TLS 1.3 authentication over a selective-repeat ReliableStream, real RTP
  gap recovery and long-duration reliable goodput.
- Multiple simultaneous public HTTPS streams with verified end-site TLS, mixed
  TCP + Family DNS workload, exact byte delivery, fair scheduling and bounded buffers.
- Destination DNS containment/hardening in the tested core path.
- Automatic Room Broker using the official Telemost API with server-side OAuth
  only: Amsterdam joins first and reports READY; Android receives the dedicated
  descriptor and joins without an operator-supplied room URL.

[5N.5 acceptance](docs/releases/2026-09-28-webrtc-eu5-mux-dns.ru.md) ·
[Room Broker PASS](docs/releases/2026-09-28-webrtc-5n-room-broker.ru.md) ·
[Reliability and sustained goodput](docs/releases/2026-09-27-webrtc-5n-perf2-reliable-envelope.ru.md)

**This is not yet the released whole-device restricted Android VPN.** The accepted
Room Broker run used temporary control ingress (SSH forwarding + adb reverse),
not production restricted-network bootstrap. If the ordinary Family API is
unreachable, the device cannot yet independently obtain its first dedicated room.
5N.6 full-device integration and Krasnodar FIELD-1 have not run; restricted mode
has not been rolled out to existing beta users. There is no generic UDP support
in this path; global ReliableStream head-of-line blocking remains, and no
production capacity or universal allowlist availability is claimed.

In one user-reported Krasnodar cellular restricted/allowlist condition, Family
AWG 3.1 and TCP were unavailable while Telemost communication remained available.
This is one field observation—not a claim about every network, operator, region
or time, and not a Family restricted-VPN field acceptance.

## How it works

**Target experience (planned across transports):**

```text
INSTALL → accept family invitation → CONNECT
        → Tact VPN selects/recovers an available path → CONNECTED
```

The normal user-facing states should be **CONNECTING**, **CONNECTED** and
**RESTORING CONNECTION**; protocol details belong in advanced diagnostics.
The mental model is **Family → people/devices → connectivity**, not account →
server → configuration file. A shared family dashboard is not implemented by
this diagram or claimed here.

**Today:** obtain an invitation, install the client, return to the original link
and open the application to activate it. Accept Android VPN permissions and use
the current region/connection controls. Fresh sideload installation still needs
the return to the invitation; end-to-end automatic activation is not claimed.
Messaging is a separate feature, not a consequence of connecting the VPN.

**Next:** restricted bootstrap (`5N-BOOT-1`) → Android full-device integration
(`5N.6`) → minimum viable Connectivity Orchestrator → Krasnodar FIELD-1 →
50–100-user product beta. [Authoritative roadmap](docs/PLAN.md).

## Security & privacy

Third-party carriers are untrusted. The restricted path's security boundary is
**Device Identity / Family admission / Family TLS**, not Telemost room secrecy.
Telemost is the first proven restricted carrier, not the product or a permanent
architectural dependency; carriers remain replaceable adapters.

The gateway is trusted and can observe destination metadata. No anonymity,
zero-logging, guaranteed bypass or guaranteed availability is promised. Future
connection-success metrics must not collect traffic content or browsing history;
they are planned, not presented as an existing telemetry system.

[Security boundaries](SECURITY.md) · [Privacy](docs/privacy.md) ·
[Update verification](docs/updates.en.md)

## Architecture

The architecture distinguishes the **control/product plane**, the missing
**restricted bootstrap/recovery plane**, and the proven experimental **data
plane**. A planned Connectivity Orchestrator selects among available capabilities;
normal AWG/TCP paths do not run through the experimental 5N mux.

[Architecture and product decisions](docs/architecture.md) ·
[Device Identity](docs/adr/001-identity-provisioning.en.md) ·
[Provisioning](docs/provisioning-provider.en.md) · [Current state](docs/STATUS.md)

## Development

Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [documentation map](docs/README.md).
Source, CI builds, installed clients and public artifacts are separate states;
CI test signing does not reproduce the distributed friends APK. The current main
CI has open failures documented in STATUS; repository synchronization is not a
release or a deployment.

| Area | Source |
| --- | --- |
| Android / Linux / Windows | [Android](clients/android/) / [Linux](clients/desktop/) / [Windows](clients/windows/) |
| Identity and provisioning | [control](control/) / [device_identity](device_identity/) / [provisioning](provisioning/) |
| Experimental restricted core / Room Broker | [carrier](carrier/) / [roombroker](carrier/roombroker/) |
| Messaging / separate QUIC relay lab | [messenger](messenger/) / [core](core/) |

## Contributing

Bug reports, documentation and scoped patches are welcome. Include platform and
exact version, and remove private data. Follow [contribution guidance](CONTRIBUTING.md)
and [security reporting](SECURITY.md).

## License

Tact VPN is source-available proprietary software. The source repository
being public does not make Tact VPN open source. All rights are reserved
except where explicitly stated for third-party components. See [LICENSE](LICENSE),
[Third-Party Notices](THIRD_PARTY_NOTICES.md) and the [license audit](docs/legal/DEPENDENCY_LICENSE_AUDIT.md).
Public visibility grants no general reuse, derivative distribution, resale,
substantial republication or branding permission. Existing third-party rights and
prior valid grants are preserved. Classic smiley redistribution rights remain unresolved.

Tact VPN — проприетарное ПО с публично доступными исходниками (source-available).
Публичный репозиторий не делает Tact VPN open source. Все права сохранены,
кроме явно установленных условий сторонних компонентов. См. [LICENSE](LICENSE),
[Third-Party Notices](THIRD_PARTY_NOTICES.md) и [аудит](docs/legal/DEPENDENCY_LICENSE_AUDIT.md).
Публичность не разрешает использование кода в другом продукте, распространение
производных, продажу копий, перепубликацию существенных частей или использование
бренда. Права третьих лиц и ранее выданные разрешения сохраняются. Права на
распространение классических смайликов остаются неустановленными.
