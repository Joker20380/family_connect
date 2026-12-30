# Try Family Connect

Windows0.2.16 targets Windows10 1809+ /11 x64 and bundles .NET.
After a failed0.2.13 installation, run the new installer over the remaining files.
No manual service setup is needed. Affected Windows10 device acceptance is pending.

[Русский](getting-started.ru.md) · [Home](../README.md)

## First activation

Android8.1+, ARM64; access is invitation-only. Installing the APK does not grant access.

Invitations and the in-app updater offer **beta134**, optional catalog12 (30 December). MESH can run one
connection over several rooms where the gateway offers them; everything of beta133 is included
(the new Tact VPN look, the messenger with voice). The owner requested release
before physical-device, Russian-network and performance checks; these remain deferred.
Android8.1/API27 and ARM64 are required. MESH still requires current admission.
[Artifacts and limits](releases/2026-12-23-android129-publication.md).

1. Ask a participant for their link/QR from **Settings → Invite a friend**. Keep it private.
2. Download the APK and install **Family Connect Test**, allowing installation from your
   browser when Android asks. Update an existing installation in place.
3. Return to the original full invitation link, mark **Application installed** and choose **Open application**.
   Allow Family Connect to open. Activation happens inside the app; no manual code is needed.
   If Telegram's embedded browser does not open the app, use an external browser.
4. Select a country and transport beside the battery panel, enable VPN and accept Android's
   VPN prompt. Check the external IP on the Route screen, then open a normal website.
   In the next version these are the fields Server and Method below the round button; in the
   simple view the server stands at the very bottom of the screen.

## Update an existing app

The [older beta118 field material](releases/2026-11-05-android118-field.md) is retained
as history, not a downgrade instruction for129. Restricted-network field testing is
separately coordinated; an ordinary Wi-Fi test does not replace it.

[Download beta134 — 51.0 MB](https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.18-beta134.apk).
Version `0.1.18-beta134`, code134, ARM64,51012730 bytes; SHA256:

```text
f5a17f3a943c886e438ea6e984ae5d057d68b2eb253c5871d2d57cda968cd33e
```

The app also checks for updates. An update restarts the VPN; tap Connect again if needed. Open the APK and select **Update** in Android’s system
prompt. Do not uninstall or clear data: activation, keys and history must be kept.
A CI debug APK may use a different signature. Each other device needs its own activation;
do not copy another device’s profiles or keys.

The [older universal beta13](https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.12-beta13.apk)
remains available for other architectures,240.5 MB. It lacks current features and is not
an equivalent alternative to133.

[Complete134 application source](https://185.251.89.19:8443/downloads/FamilyConnect-Android-0.1.18-beta134-source.tar.gz) ·
[Exact134 audio corresponding source and licenses](https://185.251.89.19:8443/downloads/FamilyConnect-Android-0.1.18-beta134-audio-source.tar.gz)
are available with the release. Installation requires Android confirmation; it is not forced.

Update over the existing app via **Settings → Check for updates → Install beta134**.
In 133 the button is in **Settings → About**.
If the old updater fails, download the APK above in a browser. Do not uninstall, clear
data or reenroll. Catalog10 is optional; publication does not mean other users have
already installed129. [Public108 rollback evidence](https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.18-beta108.apk)
remains immutable; no paid event or canary replay accompanies this update.

## Text and voice

Add a contact and verify the full key/fingerprint through a trusted channel. The arrow
sends text; long-press your own text message to edit. Hold the microphone to record,
release to send. Swipe up to lock recording, then use the arrow to send or cross to
cancel. Swipe left while holding to cancel. Recording is limited to60s/128KiB.
Android8.1–9 uses Codec2 (default3200bit/s); confirm Codec2 support with your contact
first. Normal Opus recording requires Android10+. After granting microphone access,
hold again to start. At the limit,
recording stops and waits for sending. Leaving the app cancels an unsent recording.
Use the current version on both phones for the same interface.

The background service receives messages and posts notifications without an active VPN
when the message server is reachable. Check the service and notification settings in the
messenger menu. Screen-off delivery was tested; immediate delivery during deep Doze is
not established. [Notification and announcement guide (RU)](testing/messenger-notices.ru.md).

## Troubleshooting

- No invitation: ask a participant/operator; the APK alone is insufficient.
- VPN without Internet: check the public IP and try another region/transport.
- Missing messages: check connectivity, both registrations, contact keys, background
  service and notification permission. Open the app again after a system force-stop.
- Missing location on the map or the globe: allow approximate location; VPN does not require it.
- Update failure: record the error and versions; do not erase data to bypass a signature mismatch.

Report model, Android/app version and network type. Exclude invitations, keys, profiles
and messages. [Beta129 publication and deferred checks](releases/2026-12-23-android129-publication.md).

## Desktop clients

[Linux0.2.11 / Windows0.2.16 previews](clients.en.md) also accept invitation links. Linux needs
operator-assisted dependency and VPN-helper setup. Desktop messenger parity with Android
is not claimed. Direct invitations and referral claims use separate pools; limits are not
current availability counts.

## Server load display

The dashboard shows **Server CPU** and the server list shows **CPU N%** when
channel capacity is unknown. CPU is not channel utilization or the monthly traffic quota.
Known-capacity servers retain their combined CPU/channel indicator; stale/missing samples show No data.
[Release status](releases.md).

Auto/AWG/TCP/MESH share Russia, Netherlands and Netherlands2; the next version calls the last
two Amsterdam 1 and Amsterdam 2, the servers are the same, and has no Russia in the list: nobody can
connect to it, and a saved choice of it becomes Amsterdam by itself. Switching mode keeps the
chosen node. Both NL nodes have MESH paths, subject to admission/readiness; Russia/MESH
is explicitly unavailable. This release does not claim sustained MESH stability.
Each row uses that node's measurements: green squares below85%, orange from85%, grey
and a dash without fresh data, never an inferred country CPU value. CPU-only and estimated
capacity values remain labelled; the two NL channel capacities are assumed5000Mbps,
not a measured connection speed.
## Technical information for support

A fresh129 installation keeps this setting OFF by default; updates preserve your choice. Explicit opt-in shares model/Android/app,
connection/available operator and radio, VPN/gateway, bounded errors and approximate
IP geography/ASN. This is not GPS or proof of physical location. Consent lasts until
disabled; latest groups, including hardware, independently expire within7days, without
movement history. Off immediately stops collection; offline revoke visibly awaits
server delivery/deletion. Previous seven-day diagnostics consent is not reused.
Refusal does not restrict services. RU/AWG peer attribution, local DB-IP lookup and
deletion were accepted [on16 November for126](releases/2026-11-16-android126-publication.md);
that is historical evidence. NL/TCP/MESH have no qualified direct-IP source.129 field checks
are deferred. [Privacy](privacy.md) ·
[Release and acceptance limits](releases/2026-12-23-android129-publication.md).
