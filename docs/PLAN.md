# План / Android controlled beta and paused desktop queue

## Current engineering priority / Текущий critical path

**SERVER-LIST-20261226 — owner-requested; the programs learn the servers from a signed list instead of their code; CHECKPOINT, steps A–E done, SOURCE only.**
Dependency: PR 148 (the lists without «Россия»); the branch holds it. Gate of step A: every program judges every vector of `tests/vectors/server-list-v1.json`
as `provisioning/server_list.py` does: MET locally, CI of PR 149 pending. Gate of step B: Android offers the list, keeps the built-in servers without one, moves a
vanished choice: MET by 756 unit tests on Java, Gradle in CI. Gate of step C: Windows does the same: MET by the Tests project on Linux,
the window checks and DPAPI in the Windows CI. Gate of step D: Linux does the same beside the pinned files: MET by the tests of
`tests/` and the GTK window under Xvfb. Gate of step E: the settings server serves both schemas side by side, publishes the list and
takes the identifiers by their form, nothing installed: MET by `tests/test_server_catalog.py` and the tests of the changed modules, the
nginx matrix in CI. Gate of step F: the chain from a list signed with a test key to the settings of the third server in the program: MET in one
process (`tests/test_server_list_stand.py`); the real stand with a third server: NOT MET, nothing installed. Step G: iPhone and Mac have no
AWG or TCP, so a server of the list cannot be chosen there; the owner decided (27 December) to leave them unchanged: DECIDED.
Next: the merge into `main` (the owner's word: the whole result after D–G, when `main` is free), then the real stand. Gate of a release: the stand of step F. Open: a new engine pin for «Авто» on a server of the list (Linux, Windows); the schema-4
catalogue holds about eleven servers within the 8192-byte payload. The owner's word (27 December): the whole result merges into `main` after
steps D–G, when `main` is free of running checks. Rollback is one revert. [Record](releases/2026-12-26-server-list.md).

**SITE-LOOK-20261226 — employee-requested; the website after the look of the applications, with the new mark; PUBLISHED.**
Dependency: the looks of the five programs are in `main`. Gate: `tests/test_site.py`, every control pressed and ten widths of the
window looked at in Chromium, the word of the employee, the live files compared with `site/`: MET. Remaining: a look at it in
Safari, Firefox and on a real phone. The page touches no gateway, service or client. Rollback: one revert and another run of
`Publish website`.
[Report](releases/2026-12-26-site-look.ru.md).

**PANEL-LOOK-20261227 — employee-requested; the operator panel after the look of the website and of the applications; INSTALLED on the owner's laptop 27 December 11:03 UTC.**
Dependencies met: PANEL-REDESIGN-20261224, SITE-LOOK-20261226, the approved mock-up. Gate: the panel suite, every page compared with
the mock-up, 29 widths and every control in Chromium: MET; the image in `Control panel` of the pull request. Gate of the
installation: the six sections on a copy of the working database, then on the laptop of the owner: MET on the working database (ten pages, image `9b536f68`); the owner's own look in the browser is open.
Remaining: a look at it in Safari, Firefox and on a real phone; HA-02 takes in the new image. Rollback is the previous container,
no migration. [Record](releases/2026-12-27-panel-look.ru.md).

**WINDOWS-MESH-ENGINE-20261226 — the engine `2ca5cf37` for the next Windows version; SOURCE only.** Dependency: LINUX-MESH-ENGINE. Gate: the Windows checks of the
pull request. Gate of a release: MESH from a real Windows computer: NOT MET. Rollback is one revert. [Record](releases/2026-12-26-linux-mesh-engine.md).

**ANDROID133-WINDOWS0219-20261226 — Android beta133 and Windows 0.2.19; PUBLISHED 27 December 08:31 UTC.** Gate: green CI of the exact source, signed files equal to the CI build,
paid policy with 133, invitation page and both catalogues read back: MET. Open: the physical checks deferred by the owner; the website after «Publish website». [Record](releases/2026-12-26-android133-windows0219.md).

**ANDROID134-WINDOWS0220-20261230 — owner-requested («приложения пора выпускать»); Android beta134, Windows 0.2.20 and the Linux application with several rooms; PUBLISHED 30 December 22:04 UTC.** Dependency: PR 170, 171; the desktop engine pin `74df58a6` (branch `native/desktop-20261230`). Gate: green CI of the exact source, files downloaded and compared, Android signed with the existing key, catalogues signed offline with higher sequences, public files read back: MET; CI of the publication change: pending. Not checked: any phone or computer with these versions. Next, by the owner's word: rooms for more devices. Rollback: earlier files stay, catalogues can be signed forward to them. [Record](releases/2026-12-30-android134-windows0220.md).

**MESH-CLOSED-20261231 — owner-requested, done in the owner's session; MESH was shut on both servers from 31 December 13:38 UTC to 17:04:44 UTC by an operator file and is OPEN again by the owner's word; the gateways (`042aad6d`, `main-f4fda270`) kept running.** Shut gate: MET, the renewal after it committed at 14:23 UTC; the owner's announcement is published. Gate of the source: CI. Gate of shutting: gateway installed on NL2 and NL1, `ON` in `mesh-closed`, container check refused on both, settings, TCP and AWG pass, the renewal on the Russian server commits afterwards. Opened with `OFF` at 17:04 UTC, container check passes on both. Next after it: the owner's announcement that MESH is back; the owner's word on the reuse of rooms.
[Record](releases/2026-12-31-mesh-closed.ru.md).

**MESH-ROOM-REUSE-20261231 — owner-requested, done in the owner's session; a device finds its rooms again, the gateway counts its questions to the service by day; SOURCE only, switched off.** Reason: one account creates every room, and the service may limit it when the number grows. Gate of the source: CI. Gate of switching on: gateway on one NL, `mesh-room-reuse` for the test device only, repeated container connections that show `rooms_reused` and no failure, then the other NL, then `ON`. Each installation and each widening by the owner's word. Rollback: `OFF` in the file, or the previous gateway. Open: how long the service keeps an empty room (the field `rooms_reuse_failed` will tell); kept rooms do not survive the restart every four hours.
[Record](releases/2026-12-31-mesh-room-reuse.ru.md).

**MESH-ROOMS-20261230 — owner-requested, done in the owner's session; one MESH connection over several rooms of the service; gateway INSTALLED on NL1 and NL2, three rooms ON for every device since 30 December 22:21 UTC; apps PUBLISHED.** Measured 28 December on NL2: three rooms give 5.69 / 4.71 Mbit/s against 2.37 / 2.38 of `messages`. Done: `rooms` (1–4) in `mesh-packets`, capability `rooms1`, the gateway creates and enters the rooms, the app enters them at once and begins with the first, the stream asks a lane before it carries data. Old apps and old gateways keep one room. Gate of the source: CI: MET (PR 170, `d0568e51`). Gate of switching on: gateway on one NL (MET, NL2 30 December 14:45 UTC, `258e55ac`), `rooms: 3` for the test device only (MET), measured speed at least twice `messages` both ways (MET: 5.3–6.5 / 4.1–4.5 Mbit/s against 0.57 / 1.03, measured with `cmd/mesh-device-speed`, which opens the session with the apps' code), connection time and service memory read (MET: 13.8 s as before; 51 → 62 MB and a third of a core per loaded session), an app with it: MET (ANDROID134-WINDOWS0220-20261230). By the owner's word of 30 December: `{"rooms": 3}` for every device on NL2 (22:13 UTC) and the gateway on NL1 (22:19 UTC, `258e55ac`) with the same file (22:21 UTC; NL1 keeps its operator folder `diag67` of October); measured 4.18 / 3.44 on NL2 and 5.22 / 3.44 Mbit/s on NL1; an app built with the MESH code of beta133 still connects. Next: watch the gateway load as people update; a phone is not checked. Open: one or two runs per line; a third of a core per loaded device limits NL2 to about six loading devices at once; long sessions and several devices not tried. Rollback: `OFF` in `mesh-packets` (NL2 `/etc/fc-mesh-operator/`, NL1 `friends-restricted/diag67/`); gateway rollback with the installation tools; one revert. [Record](releases/2026-12-30-mesh-rooms.ru.md). 31 December: the intermittent container check failure is explained (the site closes a connection without a request after 15 s; the first client bytes take about 10 s) and the gateway fix `freshTarget` is in source; the rebuilt gateway `30a0a7ac` is INSTALLED on NL2 and NL1 (31 December 07:37 and 07:54 UTC, owner's word); HTTPS passed in 26 of 26 container runs; name queries of the one-room client still sometimes miss its 5 s limit.

**OWNER-SUCCESSOR-12-20261231 — the route until 1 January 13:09:59 UTC; INSTALLED.** Made with the predecessor alive, nothing interrupted. Gate: strict check, final readback, settings, AWG, TCP, MESH on both NLs: MET. Next: a thirteenth successor before 1 January 13:09:59 UTC (planned about 10:15 UTC) with `transition_main.py` from `mesh-rollout-20261231b/ops`, or the owner's decision about a permanent place other than the laptop. The eleventh successor is superseded.

**ANDROID135-LINUX22-20270102 — owner-requested; Android beta135 and the Linux build l03.2.22 with the messenger pacing; BEING BUILT, not published.** Dependency: PR 186, 187. Gate: green CI of the exact source, files downloaded and compared, Android signed with the existing key, the paid policy admits 135, the Android catalogue signed offline with sequence 13, public files read back: NOT MET. Rollback: earlier files stay, the catalogue can be signed forward to them. [Record](releases/2027-01-02-android135-linux22.md).

**FEWER-MESH-SESSIONS-20270102 — owner-requested; no MESH session that nobody needs. SOURCE DONE; GATEWAY INSTALLED ON BOTH NL; ANDROID NOT RELEASED.** Android chat pacing and the per-device tally of the gateway. Gate of the source: tests and CI. Gate of the task: the gateway with the tally on NL2, then NL1: MET 2 January 10:49 UTC (`0c72dd6a`, slot `main-f29ce3a6`); an Android release with the pacing: open; then a day of the tally read by device and the next needless source named: open. [Record](releases/2027-01-02-fewer-mesh-sessions.ru.md).

**CHAT-MESH-PACE-20270102 — owner-requested; the chat must not make a Telemost room for every look into the mailbox. SOURCE DONE, NOT RELEASED.** Gate of the source: tests and CI. Gate of the task: a Linux release with it installed on the owner's laptop, the chat service started again there, and the daily tally on NL1 (`directory.json.tally`, `created`) falling to the number of real sessions. Open: the cause of the failing direct path on the laptop; the Android path. [Record](releases/2027-01-02-chat-mesh-pace.ru.md).

**OWNER-SUCCESSOR-14-20270102 — the MESH route until 3 January 2027 08:09:59 UTC; INSTALLED.** Made 2 January 08:16–08:19 UTC with route 13 alive, nothing interrupted. Gate: strict check, final readback, settings, TCP, AWG, MESH on both NLs: MET. Next: the fifteenth route before that end.

**OWNER-SUCCESSOR-13-20270101 — the MESH route until 2 January 2027 10:09:59 UTC; INSTALLED.** Made 1 January 10:16–10:19 UTC with the predecessor (route 12, made 31 December, ended 1 January 13:09:59 UTC) alive, nothing interrupted. Gate: strict check, final readback, settings, TCP, AWG, MESH on both NLs: MET. Superseded by route 14.

**OWNER-SUCCESSOR-11-20261230 — the MESH route until 31 December 17:09:59 UTC; INSTALLED.** Made with the predecessor alive, nothing interrupted; the first route with different gateway programs on the two NL nodes. Gate: strict check, final readback and configuration, AWG, TCP, MESH on both NLs: MET (MESH on NL2 at the second run). Next: a twelfth successor before 31 December 17:09:59 UTC (planned about 14:15 UTC), or the owner's decision about a permanent place other than the laptop.
[Record](releases/2026-12-30-mesh-route-11.md). The tenth successor is superseded.

**OWNER-SUCCESSOR-10-20261229 — the MESH route until 30 December 20:09:59 UTC; superseded 30 December.** Made with the predecessor alive, nothing interrupted. Gate: strict check, final readback and configuration, AWG, TCP, MESH on both NLs: MET. Next: an eleventh successor before 30 December 20:09:59 UTC (planned 30 December about 17:15 UTC), or the owner's decision about a permanent place other than the laptop.
[Record](releases/2026-12-29-mesh-route-10.md). The ninth successor ([record](releases/2026-12-29-mesh-route-9.md)) is superseded.

**OWNER-SUCCESSOR-8-20261228 — the MESH route until 29 December 12:19:59 UTC; INSTALLED after an outage.** The seventh route expired before its successor was made; MESH was down 11:59–12:31 UTC and the settings service had no route from 09:30 UTC. Gate: strict check, final readback and configuration, AWG, TCP, MESH on both NLs: MET. Next: a ninth successor before 29 December 12:19:59 UTC, or the owner's decision about a permanent place other than the laptop.
[Record](releases/2026-12-28-mesh-route-expired.md). The seventh successor is superseded.

**OWNER-SUCCESSOR-7-20261227 — the MESH route until 28 December 09:29:59 UTC; EXPIRED 28 December, superseded.** Gate: final readback and AWG, TCP, MESH on both NLs: MET. The first scheduled renewal
through the new route passed (read 12:44 UTC, `COMMITTED_CLEANED_CURRENT`, revocation list 27691). Next: an eighth successor before 28 December 09:00 UTC, or the owner's decision about a permanent place other than the laptop.
[Record](releases/2026-12-27-owner-successor-7.md). The sixth successor is superseded ([record](releases/2026-12-26-owner-successor-6.md)).

**LINUX-MESH-ENGINE-20261226 — the MESH engine of `main` for Linux, pinned at `2ca5cf37` (branch `native/linux-20261226`); SOURCE only.**
Dependency: PR 140. Gate: the official build and its tests, connections from a container to the working gateway: MET; CI of the pull request. Gate of a release: MESH
from the window on a real computer other than the owner's laptop: NOT MET. Next: a Linux candidate with it; the same pin for the next Windows version.
Rollback is one revert. [Record](releases/2026-12-26-linux-mesh-engine.md).

**LINUX-TACT-OWNER-20261226 — owner-selected; the application on the owner's laptop, `0.2.12~l03.2.18` INSTALLED.**
Gate: AWG connects and disconnects: MET with l03.2.16. TCP on both servers, a message each way: NOT MET. MESH: connects from a container with the fix of
26 December 17:00 UTC; NOT MET in the window on a real computer. **Do not connect MESH on the owner's laptop (owner decision): it cuts the certificate
renewal route and the panel's collection.** Next: a build with the fix; MESH on another real computer before a public Linux release. Follow-up: a new
engine pin for Linux and Windows (the engine crashes instead of giving its reason); the spare login address in the next Android version. Owner decisions:
MESH beside Tailscale, another place for the OWNER route and the panel's collection than this laptop.
[Record](releases/2026-12-26-linux-tact-owner-install.md).

**LOGO-HEXAGON-20261226 — employee-requested; the new mark of Tact VPN in the five programs, their icons, the panel and the invitation page; SOURCE only.**
Dependencies: none; the website follows in the branch `claude/site-app-look`. Gate: every copy equals the given drawing
(`tests/test_tact_mark.py`, MET), the programs drawn with it (Android, Windows in Wine, Linux: MET), CI of the pull request with the
builds for iPhone and Mac. Remaining, with the next releases: builds, the panel and the invitation page put in place, the picture
of the support bot in BotFather (owner). Rollback is one revert. [Report](releases/2026-12-26-logo-hexagon.ru.md).

**MAP-WINDOWS-ANDROID-20261226 — employee-requested; the dark map of the main screen in Windows and Android, with the whole world and a window of 380 × 715 in Windows; SOURCE only, in `main` (PR 139).**
Dependency: the looks of the five programs are in `main`. Gate: the checks of the map, of the window at ten heights of the screen
and of the main screen on Android 8.1, 14 and 15, CI of the pull request, the word of the employee for the merge: MET. Gate of a
release: that of the looks, real devices. Rollback: Windows and Android are separate commits.
[Report](releases/2026-12-26-map-windows-android.ru.md).

**RETIRED-ADDRESS-20261226 — the retired Amsterdam address is out of Android and Windows; SOURCE only.** Gate: CI of the pull request. Gate of a release: the spare way
on a phone with the server in Russia closed: NOT MET. Next: the Android version after 132 and the Windows version after 0.2.18 carry it.
Rollback is one revert. [Record](releases/2026-12-26-retired-address.md).

**MAC-LOOK-20261226 — employee-requested; the approved look of the application for Mac in a small window of one size, step 5 of 5 of the look for all platforms; SOURCE only, in `main` (PR 135).**
Dependency: IPHONE-LOOK-20261226 is in `main`; the pages are the same files. Gate of this step: the isolated checks in both halves
of the binary, the real window pressed and carried with events of a mouse and keys, every page drawn and compared with the
mock-up: MET. Gate of a release: NOT MET; it needs the paid membership of the owner at Apple, a build signed for the Mac of the
owner and that Mac (the sandbox with its two new rights, the real VPN, the question about the place, two screens, VoiceOver).
Next: nothing of the look is left to write; the releases of the five programs and the open questions are the owner's, gathered on
[one page](releases/2026-12-26-look-before-release.ru.md). Rollback is one revert. [Report](releases/2026-12-26-mac-look.ru.md).

**LINUX-MAP-20261226 — employee-requested; the dark ground and the whole world on the map of the window for Linux, together with the answer to the third note of the gateway review in the window for Windows; SOURCE only, in `main` (PR 134).**
Dependency: the looks of Linux and Windows are in `main`. Gate: the checks of the map, of the layout at four sizes of text and of
the real window with a mouse and keys (MET), `/layout-test` of Windows with a service that refuses (MET in Wine), CI of the pull
request. Gate of a release: that of the looks, real computers. Rollback: each of the two is one commit.
[Report](releases/2026-12-26-linux-map.ru.md).

**IPHONE-LOOK-20261226 — employee-requested; the approved look of the application for iPhone, step 4 of 5 of the look for all platforms; SOURCE only, in `main` (PR 131).**
Dependency: LINUX-LOOK-20261226 is in `main`; the letters and the maps are shared through `clients/assets`. Gate of this step:
every page compared with the approved mock-up, the isolated checks pass in the simulator with the real library, every page is
drawn on a usual phone, the smallest one and a tablet, every earlier function has its place (the table is in the report), no
earlier check is lost: MET. Gate of a release: NOT MET; it needs the paid membership of the owner at Apple, a signed build and a
real iPhone (the VPN itself, the load over the real address, the question about the place, VoiceOver, smoothness, battery, an
update over an installed version). Next, each a pull request of its own: the dark ground and the whole world on the map of Linux,
which the employee asked for on 26 December (Android and Windows keep their map), then the Mac. Owner decisions: where the
program learns the date until which the access lasts, when chats and notifications appear, whether the service gives both
addresses so that a server can be chosen, consents for diagnostics, TestFlight. Rollback is one revert: the settings of the
earlier version are read and written as before. [Report](releases/2026-12-26-iphone-look.ru.md).

**LINUX-LOOK-20261226 — employee-requested; the approved look of the application for Linux in a small window of one size, step 3 of 5 of the look for all platforms; SOURCE only, in `main` (PR 126).**
Dependency: WINDOWS-LOOK-20261226 is in `main`; the letters and the maps are shared through `clients/assets` and packed into
`app.py`. Gate of this step: every page and every chat screen compared with the approved mock-up, the checks of the window pass
in both languages for every state and message at four text sizes, every earlier function has its place (the table is in the
report), no earlier check is lost: MET. Gate of a release: NOT MET; it needs a build signed by the owner and a real computer
(colours, Wayland, two screens of different scale, Orca, touch, the permission for the place, a Wi-Fi signal and a battery, an
older GTK, an update over an installed version), and the names of the buttons in `docs/clients.*.md` change with it. Next:
IPHONE-LOOK-20261226 above. Owner decisions: «Россия» in the list, where the program learns the date until
which the access lasts. Rollback is one revert: the settings of the earlier version are read and written as before.
[Report](releases/2026-12-26-linux-look.ru.md).

**WINDOWS-LOOK-20261226 — employee-requested; the approved look of the application for Windows in a small window of one size, step 2 of 5 of the look for all platforms; SOURCE only, in `main` (PR 125).**
Dependency: ANDROID-LOOK-20261226 is in `main`; the letters and the maps of Android are shared through `clients/assets`. Gate
of this step: every page compared with the approved mock-up, the check of the window passes in both languages for every
state, protocol and message, every earlier function has its place (the table is in the report), no earlier check is lost:
MET. Gate of a release: NOT MET; it needs a build signed by the owner and a real computer (colours, two screens of different
scale, Narrator, touch, the permission for the place, a Wi-Fi signal, an update over an installed version), and the names of
the buttons in `docs/clients.*.md` change with it. Next: LINUX-LOOK-20261226 above. Owner
decisions: «Россия» in the list, «Авто» in the list, where the program learns the date until which the access lasts, when
chats appear. Rollback is one revert: the settings of the earlier version are read and written as before.
[Report](releases/2026-12-26-windows-look.ru.md).

**MESH-TELEMOST-FIRST-ANSWER-20261226 — found on the stand of the two entries below; no wait for a key frame at the start through Telemost; in the gateway of NL2, no application yet.**
Dependency: none. Gate: Go tests of the carrier with the race detector, the model of the service, the real gateway and the
real program of Linux with a copy of Telemost in all four pairs of an earlier and this version: MET in the development
environment; complete `Client builds`: CI of the pull request. Nothing to switch on and no order of installation: it comes
with the gateway and the builds of the steps of MESH-MTS-FIRST. Open until a real phone: `seed_room.requests` in its
diagnostics before and after, one means that the first request was answered. Rollback: the previous binary or one revert.
The two notes of the gateway review on the code of MESH are answered in the [record](releases/2026-12-26-mesh-telemost-first-answer.ru.md).
**MESH-GATEWAY-20261226 — owner-selected; the gateway from `main` `13bddab3` for both NLs; INSTALLED on NL2 (26 December) and NL1 (27 December 09:33 UTC, [record](releases/2026-12-27-owner-successor-7.md)).**
Gate: NL2 with the client check (MET), a scheduled renewal (MET, 10:55 UTC), a day without an exit by itself (OPEN), then NL1. Rollback: the program
`ecd2654e…` and four files. МТС Линк: first try on 31 December refused by the service after the guest login (403), postponed by the owner; next the same run with the meeting started, see STATUS.
[Record](releases/2026-12-26-gateway-review.md).

**LINUX-TACT-OWNER-20261226 — owner-selected; Tact VPN 0.2.12~l03.2.15 on the owner's laptop; INSTALLED, VPN NOT TESTED.**
VPN could not be started because of a linked state folder; repaired at 10:14 UTC, the connection itself is still not tested.
Next, at a time agreed with the owner because it moves the laptop's whole traffic: AWG and TCP connect, traffic and
Disconnect, Amsterdam 1 and 2, one message each way. Public Linux stays 0.2.11.
[Record](releases/2026-12-26-linux-tact-owner-install.md).

**MESH-MTS-COMPUTERS-20261226 — employee-requested; МТС Линк first and Telemost in reserve on iPhone, Mac, Windows and Linux; SOURCE only.**
Dependency met: MESH-MTS-FIRST-20261226 in `main`. Gate: Go tests of the core and the worker, the tests of the Linux and
Windows services, the real Linux programs against copies of both services: MET in the development environment; the Windows
session pilot, the build and self-tests of iPhone and Mac, complete `Client builds`: CI of the pull request. Remaining with
the release owner beyond the steps of MESH-MTS-FIRST: for Windows and Linux,
[a new pin of the engine](releases/2026-12-26-mesh-mts-computers.ru.md#движок-для-windows-и-linux) before their next build,
as for Windows 0.2.18; iPhone and Mac get the change with their next build. Open until a real device: the engine of `main`
on a real computer, the memory of the packet tunnel on an iPhone while it looks for both ways. Rollback: the operator's
file, or one revert. [Record](releases/2026-12-26-mesh-mts-computers.ru.md).

**MESH-MTS-FIRST-20261226 — employee-requested; МТС Линк is the first way of MESH and Telemost the reserve; SOURCE only.**
Dependencies met: a gateway that waits in a meeting (MESH-STANDING-MEETING-20261224) and an application that keeps the
links (ANDROID-STANDING-MEETING-20261224). Gate: Go tests with a whole gateway and imitated services, the connection code of
the Android application against both imitations, JVM and contract tests: MET in the development environment; complete
`Client builds`: CI of the pull request. Remaining with the release owner, in this order: an account of its own with a
permanent meeting; `mesh-speed -mts` for five minutes on a Dutch server; a gateway built from `main` on both servers; the
file `mesh-meetings` with `"first": true` for one phone; a build after 132 and the check of
[step 4](operators/mesh-rollout.ru.md#шаг-4-мтс-линк-первым-путём); then the file for everybody. Open until measured on the
real service: whether it lets guests in from Dutch addresses, whether it ends a permanent meeting, how many meetings one
licence holds at once, what several phones in one meeting get. iPhone, Mac, Windows and Linux: the entry above. Rollback: `"first": false` or `OFF` in the file, or one revert.
[Record](releases/2026-12-26-mesh-mts-first.ru.md).

**ANDROID-LOOK-20261226 — employee-requested; the approved look of the Android application in the colours of the earlier one, step 1 of 5 of the look for all platforms; SOURCE only.**
Dependency: the three steps of 25 December (globe, main screen, settings) are in `main`. Gate of this step: every screen
drawn and compared with the approved mock-up, every state of both modes checked on seven sizes and three font sizes, no
earlier function lost, no earlier test removed: MET. Gate of a release: NOT MET; it needs a build signed by the owner, a
real phone with Android 8.1 and one with Android 15 (smoothness, battery, TalkBack), and an update over an installed
version. Next, in this order and each a pull request of its own: Windows, Linux, iPhone, Mac by their
[mock-up](https://claude.ai/artifact/KLzYKwqNthrnDXv7n2bTE3). Owner decisions, listed on the page «Для Владимира» of the
mock-ups: whether «Россия» leaves the choice of servers and the people who saved it move to Amsterdam once; who prolongs an
expired access; where the computer programs learn the date until which the access lasts; when chats appear in them; the
choice of the server on iPhone and Mac. Rollback is one revert: no setting, file or key changes.
[Report](releases/2026-12-26-android-look.ru.md).

**ANDROID-MESSENGER-IDLE-20261225 — owner-requested; what the Android messenger costs at rest and the corrections of the messenger report; DOCUMENT and a measurement tool, no application code.**
The messenger part of the owner's task on a faster MESH. Dependency: none, ANDROID-MESSENGER-VOICE-20261225 is in
`main`. Gate of this step: the three corrections of the messenger report made; the traffic of the kept connection
measured on the local stand for both formats of the node; the answer about the limit of MESH traced in the code: MET.
Battery: NOT MEASURED, a phone is needed. Next, each by a decision of the owner: a measurement on a phone by the steps
of the report; a longer interval of the TCP probes in the application and in the node program; a rarer renewal of the
registration and of the notices feed in the background; giving up the messenger's own MESH session when it is not
needed. Not covered by any check: a phone, a sleeping phone, the deployed node, a closed network. Rollback is one
revert; nothing is installed or deployed. [Report](releases/2026-12-25-android-messenger-idle.ru.md).

**MESH-UDP-20261225 — owner-requested; UDP through MESH by a channel of datagrams; DESIGN only, step 4 of 4 of the task on a faster MESH.**
Dependency for the code: `packets` switched on after the owner's measurement of step 1 (MESH-UPLOAD-20261225) and the
packet keys of step 3 (MESH-STREAMS-20261225). Gate of this step, a document that describes the unreliable channel of
datagrams over `packetstream`, the limits, the protection from abuse and the counters: MET. Owner decisions before any
code: HTTP/3 refused at first and let through only after a comparison in the simulation (proposed); whether calls are
worth it at the delay of the service, by the column `trip` of the measurement of step 1; the limits; a measurement of
whether the service passes longer frames, so that a datagram of 1252 bytes needs one packet; the order with the streams
of step 3. Gate of the code, when it is allowed: in the owner's model the datagrams beside a stream at full speed arrive
in the time of the path (no more than 85 ms at the middle and 90 ms at the 95th percentile), the stream loses no more
than the share the datagrams take, and every limit refuses, counts and keeps the session. Estimate: 14 to 18 working
days besides the packet keys. Not in the design: redundant packets, IPv6, connections from the internet to the device,
DNS past the resolver of the gateway.
[Design](design/mesh-udp-datagrams.ru.md).

**MESH-STREAMS-20261225 — owner-requested; independent streams in `packetstream`; DESIGN only, step 3 of 4 of the task on a faster MESH.**
Dependency for the code: the owner's measurement of step 1 (MESH-UPLOAD-20261225) and `packets` switched on; without
`packets` streams are of no use. Gate of this step, a document that says how the order stays inside one connection, how
TLS stays for the admission and the keys, how every packet is encrypted with the key of the session, how old
applications and gateways go on working and how to check it in the simulation: MET. Owner decisions before any code: the
Mux inside TLS with only the data on streams, or every connection whole in a stream of its own (proposed); the seal of a
packet with the key of the session in place of the veil (proposed) or inside it; the limits (64 streams, the window of a
stream by today's protocol name, 4 MB for a session); the order with step 4, whose datagrams use the same keys. Gate of
the code, when it is allowed: in the owner's model short messages beside a download arrive in 85 ms at the middle and 90
ms at the 95th percentile at 1% of loss (243 and 403 today) at the same throughput within 3%. Estimate: 18 to 23 working
days, each part a pull request of its own that changes nothing for people until the operator's file allows it. Not in
the design: redundant packets, removing `reliablestream`, streams for `messages`.
[Design](design/mesh-independent-streams.ru.md).

**AUTO-MODES-AT-ONCE-20261225 — owner-requested; Auto on Android asks the modes after the one it opens; SOURCE only, step 2 of 4 of the task on a faster MESH.**
Dependency: none; step 1, MESH-UPLOAD-20261225, is independent and has a pull request of its own. Gate of this step,
"the JVM tests show the time to a connection when the first mode is silent, about 12 s and more now, up to 2 s as the
aim": MET in the development environment for the usual order AWG, TCP, MESH (7.8 s and 12.8 s before, 1.45 s now); where
the next mode cannot be asked beforehand the model gives 2.3 s. The full build, lint and the runtime tests on emulators:
PASSED in the CI of the pull request on `f831a30`; the emulators ran the scenarios that existed, none was added for the
new rule. Owner actions: a phone check of the four cases named in the report; two decisions (whether MESH that leads
after a second and a half of silence teaches the 12-hour memory of closed networks; whether an empty connection to the
conference service at a slow start is acceptable); if the two rarer cases must fit into two seconds as well,
`SILENT_BESIDE_MS` from 1500 to 1200 ms after a measurement on a phone. The next steps of the same task are documents
only: independent streams in `packetstream` (step 3) and UDP through MESH (step 4); their code waits for the owner's
measurement of step 1. Not covered by any check yet: a real phone, three interfaces within about a second, the name of
the service asked outside the VPN. Rollback is one revert; nothing is written to the settings of the application.
[Report](releases/2026-12-25-auto-modes-at-once.ru.md).

**MESH-UPLOAD-20261225 — employee-requested; the way from the device with `packets`; SOURCE only, switched OFF, step 1 of 4 of making MESH faster.**
**Measured 28 December on NL2: gate NOT MET.** `+ refresh (ON)` carried nothing in four runs of four; `packets` gave 1.42/2.86 and 2.09/1.21 Mbit/s against 2.43/2.52 of `messages`. `mesh-packets` stays OFF; steps 3 and 4 keep waiting. Found the same day: the key frames stop it; they are out of the usual plan (source only). `in 3 rooms` measured 5.69/4.71 Mbit/s against 2.37/2.38 of `messages`. Next, owner's decision: several rooms in one connection for the applications and the gateway (employee's estimate 8 to 10 working days, new versions of both). [Figures](releases/2026-12-25-mesh-upload-speed.ru.md#измерение-28-декабря).
Dependencies met: MESH-PACKETS-20261224 and the owner's measurement of 25 December. Gate of this step: `go test ./...` in
`carrier`, the reproduction of the measurement in the simulation of `packetstream`, the comparison with `messages` in the
model of the service: MET in the development environment, except that on a near path without loss `packets` is 3% and 6%
below `messages`; `Client builds`: CI of the pull request. Remaining with the owner, in this order: merge; on a Dutch
server `mesh-speed -ways packets,on -order up,down` and then `mesh-speed` without flags, 13 minutes together; `ON` if the
row `+ refresh (ON)` gives at least 3 Mbit/s towards the device and 2.4 from it, is not below `messages` and has no zero
in `worst`; then an application build after 132, `mesh-packets` with `only` and the ten-minute check on one phone. If the
way from the device stays slow, the lines of every second tell whether the service limits a sender that was silent; the
workarounds and what they cost are in the report: the settings of `ON` (nothing), different ways for the two directions
(5–7 working days), several rooms in one connection (8–10). The steps after it, each a pull request of its own: Android
«Авто» tries the modes at once; a document on independent streams; a document on UDP through MESH. Rollback: `OFF` in the
file, or one revert. [Report](releases/2026-12-25-mesh-upload-speed.ru.md), [operators'
page](operators/mesh-rollout.ru.md#шаг-3-измерение).

**ANDROID-SETTINGS-20261225 — owner-requested, mock-up approved by an employee; the settings of the Android application by sections; SOURCE only, step 3 of 3.**
Dependency: ANDROID-HOME-20261225. Gate of this step: the Android contracts, the unit tests, every page and window of the
settings on seven window sizes with three font sizes in two languages on the classes of Android 15 and 8.1, a table of old
and new places: MET in the development environment; the full build, lint, the runtime tests on emulators and the tests of the
panel: CI of the pull request. Owner decisions for this step: who prolongs an expired access (now the app says to write to
the support or to the person who sent the invitation), the Support ID in «Помощь», the offer of the simple view to a phone
with a large font. A separate step after the owner agrees: «Россия» leaves the choice, and people who saved it move to
Amsterdam once, with an explanation. After it Windows, Linux and iPhone by the same mock-up. Not covered by any check yet: a
real phone, TalkBack on a phone, an update over an installed version. Rollback is one revert; saved settings are not
changed. [Report](releases/2026-12-25-android-settings.ru.md).

**ANDROID-HOME-20261225 — owner-requested, mock-up approved by an employee; the main screen in two views and «Маршрут» in the Android application; SOURCE only, step 2 of 3.**
Dependency: ANDROID-GLOBE-20261225. Gate of this step: the Android contracts, the unit tests, every state of both views on
seven window sizes with three font sizes in two languages on the classes of Android 15 and 8.1: MET in the development
environment; the full build, lint and the runtime tests on emulators: CI of the pull request. The step after it: the settings
by sections (ANDROID-SETTINGS-20261225) with a table of old and new places. Owner decisions for this step: which view opens
first (now the extended one), whether «Россия» leaves the choice, whether the link to the network settings stays. Not covered
by any check yet: a real phone, TalkBack on a phone, the battery use, an update over an installed version. Rollback is one
revert; saved settings are not changed. [Report](releases/2026-12-25-android-home.ru.md).

**ANDROID-GLOBE-20261225 — owner-requested, mock-up approved by an employee; a globe instead of the flat map in the Android application; SOURCE only, step 1 of 3.**
Dependency: the approved [mock-up](https://claude.ai/artifact/Hj8f7eWFeJ6PTkKBgAzypA). Gate of this step: the Android contracts, unit tests and
drawings of 24 places, eight states and five sizes: MET in the development environment; the full build, lint and the runtime
tests on Android 15 and 8.1: CI of the pull request. The steps after it: the main screen in two views with «Маршрут»
(ANDROID-HOME-20261225); the settings by sections (ANDROID-SETTINGS-20261225); then Windows, Linux and iPhone after the same
mock-up. Owner decisions, gathered on the last page of the mock-up: whether «Россия» leaves the choice of servers and people
who saved it move to Amsterdam, the city of the Russian server if it stays, who prolongs an expired access, the place of the
support code. Not covered by any check yet: smoothness and battery use on a weak phone with Android 8.1. Rollback is one
revert; saved settings are not changed. [Report](releases/2026-12-25-android-globe.ru.md).

**UPDATE-CATALOG-RENEWAL-20261225 — owner-approved; DONE.** Next renewal of `updates/pilot.json` before 25 March 2027 with
sequence 11 or higher. [Record](releases/2026-12-25-linux-update-catalog.ru.md).

**ANDROID-MESSENGER-VOICE-20261225 — employee-requested; Codec2 700C and 1200 in the Android application; SOURCE only, step 3 of 3.**
Dependency met: ANDROID-MESSENGER-SCREEN-20261225 in `main`. Gate of this step: the real codec code of the application
built for the development machine with `libcodec2` 1.2 (frames of both modes made and read back), the messenger suite
(437), the tests of what the application packages on Python 3.10 (142), the Android contracts with the subscription
tests and the messenger references (125), a Gradle build of the main code, the unit tests and the device tests with lint
(no error, no new warning; 716 of 717 unit tests, the remaining one needs the real VPN library): MET in the development
environment; the APK build with the Android build of the Codec2 library, lint and the runtime tests on emulators, among
them every radio mode through the native library and the settings with six modes: MET in the first CI run of the pull
request (55 device tests on each of the Android 8.1 and Android 15 emulators, none failed); the acceptance app on an
emulator (`messenger.yml`, by hand) with its seventh test of the list of modes through the real bridge: MET, all seven
tests passed on the Android 15 emulator. Not covered by any check yet: a real microphone and speaker, how intelligible
the two modes are, an exchange of light recordings between installed Android and Linux applications, a phone; a person
goes through the voice on a test build before a release. Candidate steps found here, to be decided: the core tells the
contacts again when the list of modes of an application changes (needed before a later version adds a mode, and for a
rollback of this step once it is released); the registration for delivery off the worker of the messenger. A Meshtastic
radio in the Android application: decided by the employee who requested the work on 25 December, it is not connected for
now; the radio stays in the core and in the Linux application, and Android comes back to it (Bluetooth or USB) after the
radio is checked with a real device. Rollback is one revert; the store, the keys and the conversations are not changed
by this step, and a chosen light mode falls back to the default by itself.
[Report](releases/2026-12-25-android-messenger-voice.ru.md).

**ANDROID-MESSENGER-SCREEN-20261225 — employee-requested; the messenger screen of the Android application without polling, with small files and deleting; SOURCE only, step 2 of 3.**
Dependency met: ANDROID-MESSENGER-CORE2-20261225 and ANDROID-SETTINGS-20261225 in `main`. Gate of this step: the
messenger suite with the support tests (425), the tests of what the application packages on Python 3.10 (115), the
Android contracts with the subscription tests (105), a Gradle build of the main code, the unit tests and the device tests
with lint (no error, no new warning; 712 of 713 unit tests, the remaining one needs the real VPN library): MET in the
development environment; the APK build, lint and the runtime tests on emulators, among them the new test of the
conversation view: CI of the pull request; the acceptance app on an emulator (`messenger.yml`, by hand) with its sixth
test of the new requests. Not covered by any check yet: **the screen as a whole with a real store**, a phone, the system
choosers of documents on different Android versions, TalkBack, an update over an installed build; a person goes through
the screen on a test build before a release. Next: step 3, voice modes 700C and 1200
(ANDROID-MESSENGER-VOICE-20261225). A candidate step
found here, to be decided: the registration for delivery off the worker of the messenger, so that a slow network does
not hold the screen (now up to a minute); it needs a check on a device against a real server. A Meshtastic radio on
Android needs a decision of its own (USB or Bluetooth) and is not planned as a step yet. Limits kept: a new message in
an open conversation scrolls the list to it; a file has no preview. Rollback is one revert; the store, the keys and the
conversations are not changed by this step. [Report](releases/2026-12-25-android-messenger-screen.ru.md).

**ANDROID-MESSENGER-CORE2-20261225 — employee-requested; the chat store and the mailbox of the Android application on the second core; SOURCE only, step 1 of 3.**
Dependency: LINUX-MESSENGER-RADIO-20261225. Gate of this step: the messenger suite with the support tests (418), the
tests of what the application packages on Python 3.10 (108), the subscription tests (72) and the `Linux voice and
encrypted messaging` list (185): MET in the development environment, after three faults of an exchange that the first
CI run found in the mailbox of the core were closed; the APK build with `verify-apk.py`, the application tests on emulators and
the upgrade check: CI of the pull request; the acceptance app on an emulator (`messenger.yml`, by hand), which holds the
test of the move with the real key store: MET in CI on Android 15, see the report. A repair of the mail node (it could
leave clients without an answer for 45 seconds after a start, or after a client that hung up before the node got to
its request) is in the source; deploying it is the owner's step. Two repairs of the mailbox and of delivery in the core,
found by the same search, are in this change for both applications. No
Java and no resource of the application is touched, so the work on the new design goes on in parallel. Next: step 2, the messenger screen without polling, files and
deleting (ANDROID-MESSENGER-SCREEN-20261225); step 3, voice modes 700C and 1200
(ANDROID-MESSENGER-VOICE-20261225). A Meshtastic radio on
Android needs a decision of its own (USB or Bluetooth) and is not planned as a step yet. Not covered by any check yet:
an installed build updated over an earlier one, a phone, a mobile network, battery use. Limits kept in this step: the
screens poll as before; a file from a contact is shown by its name and cannot be opened (both end with step 2); the
first store stays beside the new one.
Owner decisions as in MESSENGER-CORE2-20261224. Rollback is one revert; the application then shows the conversation as
it was at the move. [Report](releases/2026-12-25-android-messenger-core.ru.md).

**LINUX-MESSENGER-RADIO-20261225 — employee-requested; a Meshtastic radio by USB and network in the Linux application; SOURCE only, step 4 of 4.**
Dependency: LINUX-MESSENGER-VOICE-20261225. Gate of this step: the messenger suite (406), the `Linux voice and encrypted
messaging` list with the real codec (175), `clients/desktop/tests`, `test_messenger_ux.py` with a real window and the
real-window checks at scales 1, 1.25, 1.5 and 2: MET in the development environment; the tests with the native worker and
the packaged candidate on Ubuntu 26.04: CI of the pull request. With this step the Linux application is on the second
core. Next, a step of its own: the Android application on the second core (ANDROID-MESSENGER-CORE2-20261225). Not covered by any check yet:
a real Meshtastic device and air, the rights to a port on a real system, an installed application. Limits kept: no
Bluetooth; the first channel of the device; one device for an account; about 2.2 KB for a message by radio; no button to
send by radio while the server works. Owner decisions as in MESSENGER-CORE2-20261224, plus the 30-second channel of the
Linux system component. Rollback is one revert; the record `desktop-radio-v1` stays in the store unread.
[Report](releases/2026-12-25-linux-messenger-radio.ru.md).

**LINUX-MESSENGER-VOICE-20261225 — employee-requested; Codec2 700C and 1200 in the Linux application and a window without the network libraries; SOURCE only, step 3 of 4.**
Dependency: LINUX-MESSENGER-SCREEN-20261225. The earlier third step is two steps now: this one and the Meshtastic device.
Gate of this step: the messenger suite (380), the `Linux voice and encrypted messaging` list with the real codec
(158), `clients/desktop/tests`, `test_messenger_ux.py` with a real window and the real-window checks at scales 1, 1.25, 1.5
and 2: MET in the development environment; the tests with the native worker and the packaged candidate on Ubuntu 26.04: CI
of the pull request. The step after it: a Meshtastic device in the application (LINUX-MESSENGER-RADIO-20261225); then
Android. Not covered by any check yet: a real microphone and speaker, an installed application. Owner decisions as in
MESSENGER-CORE2-20261224, plus the 30-second channel of the Linux system component. Rollback is one revert; another voice
mode has to be chosen first where 700C or 1200 is selected.
[Report](releases/2026-12-25-linux-messenger-voice.ru.md).

**LINUX-MESSENGER-SCREEN-20261225 — employee-requested; the messenger screen of the Linux application on the second core; SOURCE only, step 2 of 4.**
Dependency met: LINUX-MESSENGER-CORE2-20261225 in `main`. Gate of this step: the messenger suite (369), the `Linux voice and
encrypted messaging` list, `clients/desktop/tests`, `test_messenger_ux.py` with a real window and the real-window checks at
scales 1, 1.25, 1.5 and 2: MET in the development environment; the tests with the native worker and the packaged candidate on
Ubuntu 26.04: CI of the pull request. The steps after it: Codec2 700C and 1200 (LINUX-MESSENGER-VOICE-20261225); a Meshtastic
device in the application; then Android. Not covered by any check yet: an installed application, the system file dialog, the replacement
of an older service under a real user systemd. Owner decisions as in MESSENGER-CORE2-20261224, plus the 30-second channel of
the Linux system component. Rollback is one revert; the store is not changed.
[Report](releases/2026-12-25-linux-messenger-screen.ru.md).

**LINUX-MESSENGER-CORE2-20261225 — employee-requested; the Linux application on the second messenger core; SOURCE only, step 1 of 4.**
Dependency met: MESSENGER-CORE2-20261224 in `main`. Gate of this step: the messenger suite (356), the `Linux voice and
encrypted messaging` list with its real GTK checks, `clients/desktop/tests`: MET in the development environment; the kernel
check of the protected route, the tests with the native worker and the packaged candidate on Ubuntu 26.04: MET in CI of
PR 96, merged 25 December. The steps after it: the messenger screen (LINUX-MESSENGER-SCREEN-20261225); Codec2 700C and 1200
(LINUX-MESSENGER-VOICE-20261225); a Meshtastic device in the application; then Android. Owner decisions as in MESSENGER-CORE2-20261224, plus the 30-second
channel of the Linux system component. Rollback is one revert; `history.sqlite` is not modified by the new service.
[Report](releases/2026-12-25-linux-messenger-core2.ru.md).

**MESSENGER-CORE2-20261224 — employee-requested; second messenger core with small messages, files and Meshtastic; SOURCE only.**
Dependencies: none; the first core and its pinned hashes are untouched. Gate of this step: `python -m pytest -q messenger/tests
tests/test_messenger_reference.py` (353) and `Messenger prototype` in CI: MET on `65c8be1`; merged 25 December. Remaining, each
a step of its own: the Linux application (started, LINUX-MESSENGER-CORE2-20261225) and the Android application on the new core;
Codec2 700C and 1200 in the applications; the owner's decisions on the compact form, on a node with the second request format
and on its limits for files; a pair of phones; a pair of Meshtastic devices. Rollback is one revert; nothing is installed.
[Report](releases/2026-12-24-messenger-core2.ru.md).

**RENAME-TACT-VPN-20261224 — employee-requested; the product is called Tact VPN and has a new mark; SOURCE only.**
On 25 December one beat of the mark became `#DBB674`, the yellow of the application (LOGO-YELLOW-20261225); on 26 December
another drawing took its place (LOGO-HEXAGON-20261226).
Panel: installed. Remaining: invitation page and bot put in place, new builds of the applications; LICENSE and guides.
Rollback is one revert. [Record](releases/2026-12-24-rename-tact-vpn.md).

**PANEL-REDESIGN-20261224 — employee-requested; the operator panel after the approved mock-up; INSTALLED on the owner laptop.**
Dependencies met: the approved mock-up, conversations from Telegram (TELEGRAM-SUPPORT-20261224). Gate: the panel suite and the
image in `Control panel`, every page compared with the mock-up in Chromium. Six sections open on working data: MET.
The new name and the dial that stops: INSTALLED, image `57a59258…`. Remaining: HA-02 takes in that image.
Rollback is the previous container, no migration. [Record](releases/2026-12-24-panel-redesign.md).

**TELEGRAM-SUPPORT-20261224 — owner-selected; INSTALLED on the owner laptop.**
Gate: tests against an imitated Telegram, suite equal to the previous image, both ways on the real one: MET. The website
links to it. Remaining: owner decision on pictures, HA-02 rebinding.
[Record](releases/2026-12-24-telegram-support.md).

**PUBLIC-SITE-20261224 — employee-requested; one-page public website on GitHub Pages.**
Dependency met: the approved mock-up. Gate: `tests/test_site.py`, comparison with the mock-up in Chromium, every control
pressed. Published 24 December 20:30 UTC at https://joker20380.github.io/family_connect/, support is `@connectfamily_bot` in
Telegram; the published files equal `site/`. Remaining: the download links opened once from an ordinary network.
The page touches no gateway, service or client; rollback is taking it off the host.
[Guide](../site/README.md).

**MESH-ROLLOUT-20261224 — employee-requested; one order for everything of 23 and 24 December that waits for the release owner.**
Step 1 is done on NL2 on 24 December 17:28UTC ([record](releases/2026-12-24-mesh-gateway-from-main.md)); on NL1 on 25 December 17:41UTC. Order: gateway on one node, then on the other; a build after 132;
ten minutes of `mesh-speed`; then, by its result, `mesh-packets` and `mesh-meetings`. Every step works with the versions
in use and has its own check and way back. [Page](operators/mesh-rollout.ru.md).

**ANDROID-STANDING-MEETING-20261224 — employee-requested; Android goes to МТС Линк when Telemost is closed; SOURCE only.**
Dependencies met: a gateway that waits in a meeting (MESH-STANDING-MEETING-20261224) and a phone that begins with kept
settings (MESH-LIMITED-NETWORKS-20261224). Gate: JVM tests, the key store on the emulators, Go and contract tests, complete
`Client builds` PASS. Remaining with the release owner, in this order: the measurement of MESH-MTS-LINK-20261224, the meeting
on one gateway for one device, a build after 132 with library and application from the same commit, one check on a phone
with `cloud-api.yandex.ru` closed on the home router. Since 26 December the meeting comes first: MESH-MTS-FIRST-20261226.
Rollback is one revert.
[Record](releases/2026-12-24-android-standing-meeting.ru.md).

**MESH-STANDING-MEETING-20261224 — employee-requested; a gateway waits in a meeting of МТС Линк for devices that Telemost does not let through; SOURCE only, switched off.**
Dependencies met: the entry and the media of the service (MESH-MTS-LINK-20261224) and single packets
(MESH-PACKETS-20261224). Gate: Go tests with an imitated service and a whole gateway, builds for all systems, complete
`Client builds` PASS. The application for it is ANDROID-STANDING-MEETING-20261224. Remaining with the owner: the
measurement of MESH-MTS-LINK-20261224 first, then the packages and one function of the program in the production gateway,
and `mesh-meetings` for one test device. Rollback is removing that file.
[Record](releases/2026-12-24-mesh-standing-meeting.ru.md).

**MESH-MTS-LINK-20261224 — employee-requested; МТС Линк as a second path for MESH; library and measuring program, not in use.**
Dependencies met: single packets that repeat only what is lost (MESH-PACKETS-20261224) and sealed content
(MESH-PRIVACY-20261223). Gate: Go tests with an imitated service, builds for all systems, complete `Client builds` PASS.
Remaining with the owner: a separate free account with a permanent meeting, then `mesh-speed -mts` for four minutes on a Dutch
server and, if possible, on a computer in Russia. The step in source that does not wait for it is
MESH-STANDING-MEETING-20261224. Nothing to roll back.
[Record](releases/2026-12-24-mesh-mts-link.ru.md).

**AUTO-CLOSED-NETWORKS-20261224 — employee-requested; Auto on Android begins with MESH where only MESH gets through and goes back to TCP; SOURCE only.**
Dependencies met: MESH starts with kept settings and through either Dutch server (MESH-LIMITED-NETWORKS-20261224). Gate: JVM
tests, the question to the real TCP server on the emulators, complete `Client builds` PASS. Remaining: a build after 132 by
the release owner; one check on a phone, twice in a network where only MESH works and once on the way to an open one. Next
step in source: prepare MESH while AWG and TCP are still silent, which takes the last ten seconds from the first start in
an unknown network. Rollback is one revert, the servers are not involved.
[Record](releases/2026-12-24-auto-closed-networks.ru.md).

**MESH-SAME-ROOM-20261224 — employee-requested; a restarted MESH gateway goes back to its earlier shared rooms; SOURCE only.**
Dependencies met: a gateway that opens a lost room again (MESH-MANY-PHONES-20261224) and an application that begins with
kept settings (MESH-LIMITED-NETWORKS-20261224). Gate: Go, contract and `fleet` tests, complete `Client builds` PASS.
Remaining, all with the release owner: carry `carrier/bootstrap` and four lines of the program over to the production
gateway, best in one installation with MESH-MANY-PHONES-20261224; restart it once and look for `bootstrap_seed_rejoined`,
which also shows whether Telemost keeps an empty room. Rollback is the previous binary.
[Record](releases/2026-12-24-mesh-same-room.ru.md).

**MESH-LIMITED-NETWORKS-20261224 — employee-requested; MESH on Android begins and returns without the settings server; SOURCE only.**
Dependencies met: the second server and the repeated starts (MESH-SECOND-SERVER-20261224, MESH-INTERRUPTIONS-20261224).
Gate: JVM tests, the main screen on the emulators, complete `Client builds` PASS. Remaining: a build after 132 by the
release owner; one check on a phone with the settings server closed on the home router and Wi-Fi switched off for a few
seconds. The gateway's half of it, back in its earlier room after a restart, is MESH-SAME-ROOM-20261224. Rollback is one
revert, the servers are not involved.
[Record](releases/2026-12-24-mesh-limited-networks.ru.md).

**MESH-MANY-PHONES-20261224 — employee-requested; a MESH gateway for many phones that outlives its shared room; SOURCE only.**
Dependencies met: clients that repeat a cut start and know the second server. Gate: Go and contract tests, complete
`Client builds` PASS. Remaining, all with the release owner: carry the packages and six lines of the program over to
the production gateway, install one server and a day later the other, then raise `-devices` in steps; decide about
`StartLimitBurst` and about the online renewal, without which both gateways stop together for 40–70 seconds. Rollback
is the previous binary. [Record](releases/2026-12-24-mesh-many-phones.ru.md).

**MESH-INTERRUPTIONS-20261224 — employee-requested; a cut MESH connection is repeated instead of being told as a refusal; SOURCE only.**
Dependencies met: the second server (MESH-SECOND-SERVER-20261224), which takes over a cut start at once. Gate: Go and
JVM tests, complete `Client builds` PASS. Remaining: a build after 132 by the release owner and one check on a phone
whose networks are switched off for a few seconds during a MESH start. Rollback is one revert, the servers are not
involved. [Record](releases/2026-12-24-mesh-interruptions.ru.md).

**MESH-SECOND-SERVER-20261224 — employee-requested; MESH on Android goes on to the other Dutch server; SOURCE only.**
Dependencies met: both servers accept MESH and the phone may ask for the settings of either. Gate: JVM tests, the main
screen on the emulators, complete `Client builds` PASS. Remaining: a build after 132 by the release owner and one check
on a phone with MESH stopped on one server; then a gateway that takes more than 32 phones and several of them at once
in the shared room. Rollback is one revert, the servers are not involved.
[Record](releases/2026-12-24-mesh-second-server.ru.md).

**MACOS-APP-20261224 — employee-requested application for Mac; SOURCE_CHECKPOINT, Mac NOT_RUN.**
Dependencies met: the iPhone application 0.2.0 (IOS-APP-20261224), whose sources it shares. 0.1.0 (1) with
invitation activation, MESH, HTTP/2 and HTTP/3 as the system's VPN; gate reached:
`macOS app unsigned boundary` PASS on `ab1abb6f`, run 51613646755 (both targets through the Swift compiler, Go tests
on macOS, unsigned build for Apple silicon and Intel, self-tests inside the built application in both halves, screens
drawn) and `iOS MESH unsigned boundary` PASS on the same commit, run 51613646409.
Remaining, owner side: a paid Apple Developer team (the one the iPhone needs), development signing on a registered
Mac with `clients/macos/development.py`, which has never been run, and the first acceptance on a Mac: the permission
prompt, each mode against a gateway of the family, sleep and wake, Wi-Fi to cable, the sandbox of both bundles.
Open decision: how it reaches other Macs. The Mac App Store and TestFlight take this packaging; a download from a
page needs the tunnel as a system extension and a new place for the device key. Not planned here: AWG and TCP, a menu
bar icon, updates. Rollback is one revert; `clients/macos`, its workflow, test and documentation are new, and the
shared sources change nothing for the iPhone. [Record](releases/2026-12-24-macos-app.ru.md).

**IOS-APP-20261224 — employee-requested iPhone application; SOURCE_CHECKPOINT, device NOT_RUN.**
Step 1, merged (PR 60): 0.1.0 (3) with invitation activation and MESH; `iOS MESH unsigned boundary` PASS on
`aed5e93f`, run 51480487512. [Record](releases/2026-12-24-ios-app.ru.md).
Step 2, merged (PR 64, `13729038`): 0.2.0 (4) adds HTTP/2 and HTTP/3 on the pinned Xray XHTTP transport, the
signed activation file of `scripts/activate_windows_tcp.py` and the gateway inbound of
`scripts/xhttp_gateway_config.py`; `iOS MESH unsigned boundary` PASS on the head `3ab83359`, run 51519124916 (Go
tests on macOS including the real Xray server, both targets built, module list without sing, REALITY and
juju/ratelimit, self-tests in the simulator).
Remaining, owner side: a paid Apple Developer team, development signing on the owner's Mac, the first
signed-iPhone acceptance with a memory measurement of the extension in every mode, one start of HTTP/2 and HTTP/3
against a gateway of the family with an operator-issued activation file; distribution beyond registered devices is a
separate decision. Not planned here: AWG and TCP for iPhone. Rollback is one revert; only `clients/ios`, its test and
documentation change. [Record](releases/2026-12-24-ios-http.ru.md).

**PARALLEL-ANDROID-CHECK-20261223 — employee-requested; the Android check on six emulators at the same time; CI only.**
Gate: one complete `Client builds` with all six emulators and `android-release` PASS. Remaining after the
merge: nothing for users. Rollback is one revert. Since 24 December the failover check also prints short names of
tests, which takes about twenty minutes less (CI-SHORT-NAMES-20261224).
[Record](releases/2026-12-23-parallel-android-check.ru.md).

**REL-WINDOWS0218-20261224 — owner-selected; PUBLIC, catalog 14.** New MESH engine for Windows.
Remaining: the tester's speed on 0.2.18 against AWG or TCP; the gateway update, then P0 against P1; the same engine for Linux.
[Record](releases/2026-12-24-windows0218-mesh-engine.ru.md).

**WIN-HTTP-MESH-20261223 — employee-selected Windows HTTP/2, HTTP/3 and MESH; PUBLIC 24 December, catalog 13.**
Dependencies met: accepted native sources and their Windows worker build, pinned Xray and Wintun, the existing
broker and DPAPI boundary. Gate reached: Windows CI on exact source `ffd5cb06` as listed in the record; no
release or installed gate is claimed. This delivers the VPN part of W01 for MESH P0 as source; W01 stays QUEUED
for P1, the D05 provider model and the chat endpoint, and W02 Auto is untouched.
Remaining: the owner's decision on review findings 6 and 7 in the record; a check on a real Windows computer (window, MESH to a gateway from an
authorized device, disconnect, sleep, network change); the HTTP/2 and HTTP/3 server
side, shared with the other platforms and not started; a new worker acceptance if its exit on a refused dial is to be fixed.
Follow-up `85227118` (24 December): a MESH session lost while its routes are set is retried, and review fixes 4, 5 and 8
have tests; Windows CI on that source is in the record.
[Record](releases/2026-12-23-windows-http-mesh.ru.md).

**PANEL-ANALYTICS-20261223 — owner-selected; INSTALLED on the owner laptop.**
Dependencies: the local panel and read-only SSH pins. Gate: suite equal to the old image except new passing
tests, backup restored, both pages answer on live data: MET. Remaining: first real city rows, owner review,
scanner threshold on more TCP clients, application text about the city, console rebinding before HA-02 resumes.
[Record](releases/2026-12-23-panel-analytics.md).

**OWNER-SUPPORT-RESUME-20261223 — owner-selected; COMPLETE23December23:33UTC.**
Gate: forward resume accepted, notifications complete: PASS. Each laptop reboot needs a new linked operation from
`ha02-forward-20261224-boot02`. Open, not selected: stopped capture with empty markers, marker growth, mailbox TasksMax.
[Record](releases/2026-12-23-owner-support-boot-resume.md).

**TRANSPORT-SELF-RECOVERY-20261224 — INSTALLED on NL1 and NL2 (never on RU) 24 December 15:10UTC.** Remaining: a healthy day
of observation and the first real failure. Alerts to a phone are a separate optional step.
[Guide](operators/vpn-recovery-and-monitoring.ru.md).

**OWNER-SUCCESSOR-20261225 — INSTALLED, deadline 26 December 13:09:59 UTC** ([record](releases/2026-12-25-owner-successor-4.md)).

**OWNER-SUCCESSOR-20261224 — SUPERSEDED, deadline was 25 December 14:29:59UTC.** Gate PASS on both NLs. Scheduled renewal PASS
15:09UTC. Remaining: another finite successor before the deadline or the owner's permanent custody decision; the
cause of the paid-watch stall with the hosting provider. [Record](releases/2026-12-24-owner-successor-3.md).

**OWNER-SUCCESSOR-20261223-2 — owner-selected continuity; INSTALLED, deadline24December20:09:59UTC.**
Gate: configuration, AWG and TCP on both NLs and MESH NL1 PASS; MESH NL2 first check FAILED and is
retained, one declared window passed. Scheduled renewal through the new route PASS22:38UTC. Remaining: another finite successor before the deadline or the owner's permanent custody decision; NL2 MESH
loss needs its own selected task.
[Record](releases/2026-12-23-owner-successor-2.md).

**OWNER-SUCCESSOR-20261223 — owner-selected continuity; COMPLETE, SUPERSEDED by the second successor.**
Dependencies met: live predecessor, strict current material, receipt-bound MESH pin transition.
Gate: configuration, AWG and TCP on both NLs and a genuine scheduled renewal PASS; MESH NL1 PASS;
MESH NL2 first check FAILED and is retained, a declared window passed with almost no latency margin.
Remaining: another finite successor before the deadline or the owner's permanent custody decision;
NL2 MESH latency needs its own selected task.
[Record](releases/2026-12-23-owner-successor.md).

**MESH-BOOT-RECOVERY-20261223 — owner-selected admin incident; RECOVERED / BOTH_NL_BOUNDED_DATA_PASS.**
Dependencies: fresh actual NL/OWNER/RU prestate, accepted unit/binary/profile bindings,
current COMMITTED/CLEANED material and existing activation conditions, strict SSH pins,
node operation lock and rollback of only the new start/enablement. All met before effects.
Both disabled MESH units had no invocation after the10:37UTC reboots. Existing units
started and enabled11:31–11:32UTC; actual executable, stable invocation/zero restarts,
fresh signed directories, full strict current verification and normal admin imports pass.
Completion gate required actual MESH traffic through both NLs. The first NL2 HTTPS3/4
failure is retained. Merged6f443f07 media fix was narrowly projected onto the accepted
canonical capsule, preserving its queue instrumentation and all admission/timeout rules.
Source/native/mixed-reader checks qualified; canonical bindings and owned rollback were
prepared before activation. Exact3730ca99/source8216779f installed NL2 at11:58:29UTC,
then NL1 at12:06:30UTC. Independent loaded-binary/config/current-material proofs pass.
Each old-client canary passes auth,HTTPS4/4,DNS3/3,expected egress and18/18 same-session
continuation at unchanged8s deadlines. Fresh panel shows both active; normal maintenance
resumed and ordinary service bindings preserved. Selected availability recovery COMPLETE.
Historical sustained latency and the isolated lease-fixture failure remain open; no
causal or long-term acceptance is inferred from these short windows. Concurrent long
download and actual reboot checks not run. Android129/public catalog10 unchanged;
physical tests remain owner-deferred. No additional queued work is automatically selected.
[Receipt and rollback](releases/2026-12-23-mesh-boot-recovery.md) ·
[Boot recovery procedure](operators/mesh-boot-recovery.md).

**REL-ANDROID132-20261223 — owner-selected build with PR54; TEST_LINK_PUBLIC, not advertised.**
Done: PR54 reviewed and merged by the employee; exact-source Android CI; artifact and payload
verified; local signing with the existing67a90d1b certificate. Do not sign these bytes again.
Installed on the owner phone and downloadable by direct link since20:41UTC.
Next: owner and outside testers: five AWG starts, ten minutes
of sleep in AWG and TCP, one MESH start. The paid descriptor, catalog and
invitations need their own selection after these results.
[Candidate](releases/2026-12-23-android132-candidate.md).

**REL-ANDROID131-20261223 — SUPERSEDED by132, do not sign; SOURCE_CANDIDATE.**
Dependency met: PR52 reviewed, merged and green. Gate: exact-source Android CI; downloaded unsigned
ARM64 APK matches its CI receipt, package/version/API27+/16KiB alignment verified; local signing with
the existing67a90d1b certificate, payload unchanged. The owner enters the vault password locally.
Then a phone check of an AWG start without saved settings. Exact paid descriptor, public files,
catalog and invitations need their own selection.
[Candidate](releases/2026-12-23-android131-candidate.md).

**REL-ANDROID130-20261223 — SIGNED_NOT_PUBLIC; phone acceptance FAILED; SUPERSEDED by 131, do not publish.**
Signed locally with the existing 67a90d1b certificate, installed over the previous version on one phone.
Gate not met: MESH and AWG got no server reply (causes open), and in both 129 and 130 the AWG/TCP settings
request never leaves the phone (fixed in 131). Next: attribution of the MESH and AWG failures, starting with
a repeat against the restored NL1; 131 has to pass the same phone gate. The exact paid descriptor, public
files/catalog/invitations and the PR46/PR49 server rollout need their own selection.
[Candidate and remaining checks](releases/2026-12-23-android130-candidate.md).

**GITHUB-WRITE-HANDOVER-20261223 — invitation SENT; acceptance PENDING.**
Owner explicitly selected employee/write/direct push without mandatory PR/review.
Dependency met: owner GitHub CLI authentication. Invitation API and pending-list
readback confirm write; effective access still read until acceptance. Remaining gate:
employee accepts and starts Windows work. Earlier fork-only recommendations are superseded
for this employee; no engineering queue continuation or deployment follows.
[Receipt and Windows instructions](releases/2026-12-23-github-write-access.md).

**SETTINGS-THROUGH-VPN-20261223 — AWG/TCP settings request blocked by its own attempt in129 and130; SOURCE_CHECKPOINT, application build NOT_STARTED.**
Source and tests exist for the request itself (Н1) and for renewing the settings inside a running
VPN, the part of С4 that needs no server change. The first fix belongs in the next application
build: without it AWG and TCP cannot start on a node that has no saved settings. Next, each with
its own gate and owner decision: review; an application build after130; a phone check of an AWG
start on a node without saved settings, `CONFIG_FETCH OK` with HTTP200 in its journal. Open in
С4: a reserve route for AWG/TCP settings without a working VPN needs application and server work.
Rollback is the previous application build, saved settings keep their format.
[Behaviour, checks and limits](releases/2026-12-23-settings-through-vpn.ru.md).

**REL-ANDROID129-20261223 — PUBLIC / selected delivery COMPLETE; field acceptance DEFERRED.**
Owner instruction to publish before further tests is fulfilled: exact-source Android CI,
downloaded/signed129 APK, three immutable public assets, paid129 compatibility, optional
catalog10, legacy descriptor and both invitation pages verified. Source2e802782c1d28f8eaf93d89799933a3eca491af1;
APK SHA44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2. Owner phone remains126. Physical identity/history/settings comparison,
Wi-Fi/mobile/Russian-network acceptance and70-trial baseline are deferred, not PASS.
Known RU transport degradation and NL2 MESH intermittency remain open. No automatic
VR-2/server recovery or further phone actions are selected by completion of this task.
[Delivery, checks and rollback boundaries](releases/2026-12-23-android129-publication.md).

**MESH-SPEED-20261223 — employee-requested MESH acceleration; SOURCE_CHECKPOINT, rollout NOT_STARTED.**
Source, tests and SFU-model bench exist for whole DATA frames, short frames first, the
ReliableStream bound on bytes in flight and the Telemost receive that releases a complete frame
behind missing packets. Next, each with its own gate and owner decision: review; gateway build with
re-pinned sources on one node and a test device (several downloads at once on a slow network,
`FlightLimit`/`FlightHighWater` over minutes, one long download against the previous build, loss
and jitter with `RECEIVE_QUEUE_FULL` closes and ReliableStream `Timeouts`, `Retransmissions` and
`Duplicates`); application build, which sends uploads and receives downloads, so under loss the
full gain needs both ends; P1 decision only from new live measurements. Rollback is the previous
build of either side; `FlightSlack = 0` disables the bound. Open after this task: requests whose
retransmission is lost again two or three times in a row (ReliableStream backoff, unchanged
without a new live measurement).
[Sender bench and live acceptance](releases/2026-12-23-mesh-speed.ru.md).
[Receive under packet loss](releases/2026-12-23-mesh-packet-loss.ru.md).

**HTTP2-HTTP3-20261223 — employee-requested HTTP/2 over TLS and HTTP/3 over QUIC; SOURCE_CHECKPOINT, rollout NOT_STARTED.**
Source, strict profiles, direct TLS/QUIC edge renderer, network-change socket replacement and
local loopback acceptance exist. Next, each with its own gate and owner decision: gateway
UDP/TCP443 edge with certificate and supervision on one canary node; per-device issuance/revocation
and catalog capability; Android native ABI build and device checks (protect, Doze, real network
change, UDP-blocked fallback to h2); Auto ordering; QUIC failure causes in diagnostics; Windows
activation version3; field measurement. Published129 and catalog10 are unchanged.
[Contract and remaining work](xhttp-implementation.ru.md).

**AWG-START-SLEEP-20261223 — first AWG handshake, DNS after the start and the sleep of the phone; SOURCE_CHECKPOINT, application build NOT_STARTED.**
Next, each with its own gate: review; the application build after131; on a phone five AWG starts in a
row that connect in a fraction of a second, then a page that opens at once after ten minutes with the
screen off, in AWG and in TCP. No server or catalog change. Rollback is the previous application build.
[Causes, figures and phone check](releases/2026-12-23-awg-start-and-sleep.ru.md).

**AUTO-WAITING-DNS-20261223 — DNS questions asked before Auto or MESH connects; SOURCE_CHECKPOINT, application build NOT_STARTED.**
Next, each with its own gate: review; the application build after 132; on a phone five starts of Auto,
each with a page opened at once, the same in MESH, and one start where AWG is blocked. No server or
catalog change. Rollback is the previous application build. Open after this task: where AWG and TCP are
blocked, Auto begins MESH only after about 30 seconds, because each of them is tried for twelve.
[Causes, figures and phone check](releases/2026-12-23-auto-waiting-dns.ru.md).

**MESH-PACKETS-20261224 — employee-requested; single packets and a speed that MESH finds by itself; SOURCE_CHECKPOINT, switched OFF, rollout NOT_STARTED.**
Depends on MESH-PRIVACY-20261223, whose sealed rooms carry the agreement. Next, each with its own gate and owner
decision: `mesh-speed` on a gateway host against the real service, which chooses the variant; a gateway build with
re-pinned sources on one node and an application build; `mesh-packets` for one test device, then for all. The
diagnostics server needs no change. Rollback is removing the file. Then, as a separate change, several rooms at once
for one phone, because the service limits each video; `mesh-speed` measures three already. [Causes, figures, switch and
rollback](releases/2026-12-24-mesh-packets.ru.md).

**MESH-PRIVACY-20261223 — employee-requested; names and service data of MESH hidden from the conference service; SOURCE_CHECKPOINT, rollout NOT_STARTED.**
Next, each with its own gate and owner decision: review; the gateway and `cold-provision-entry` with
re-pinned sources on one node; one MESH start with a public version, which keeps the open format, and one
with a test build of this source; the second node; the application build. The reverse order also works and
costs about three seconds per start. Rollback is the previous build of either side, the other end returns to
the open format by itself. When both gateways have the change and no return is planned, remove the open
request of the device. The same local stand serves the next MESH tasks: repeating single lost packets,
several videos per session, other conference services.
[What is visible, compatibility and rollout](releases/2026-12-23-mesh-privacy.ru.md).

**MESH-SEED-DIAGNOSTICS-20261223 — reason of an unanswered MESH start in the phone export; SOURCE_CHECKPOINT, application build NOT_STARTED.**
Follows the failed phone check of130 on23 December. Next, each with its own gate: review; the
application build after131; one MESH start on a phone with `seed_room.state` ANSWERED in its
export, and ABSENT while the MESH service of a test gateway is stopped. The desktop client drops
the field until its pinned source is advanced. Rollback is the previous application build.
[Fields, meaning and limits](releases/2026-12-23-mesh-seed-diagnostics.ru.md).

**VPN-RELIABILITY-20261222 — owner-selected supplied specification; VR-0_MESH_INTERMITTENCY_OPEN / VR-1_ANDROID129_PUBLIC_FIELD_DEFERRED.**
Source of scope: [unchanged original ТЗ](vpn-reliability-spec-2026-12-22.ru.md).
Current23December boundary:129 is built, signed and public under the completed REL task
above; it has not been installed on the owner phone. Physical/field/performance work and
remaining ТЗ stages are deferred. Earlier dated execution checkpoints below preserve
their observation-time failures/pending gates; they do not reopen publication or select
further server/phone work automatically.
Selected first task **VR-0 / OWNER continuity** depends on current finite-plan/strict-pin
bindings, fresh RU/NL1/NL2/OWNER prestate, accepted successor primitives and owned rollback/
forward recovery. Gate: new deadline independently verified, both configuration APIs,
normal authenticated MESH renewal and real AWG/TCP/MESH traffic on both NLs. Active units
alone do not pass it; retain all first failures and the sustained MESH incident.
The source request authorizes starting this work; prior audit/handover NOT_STARTED entries
below describe their own historical slices, not a prohibition on this new selection.
Then follow the specification's order: VR-1 Н1–Н3/Д1–Д4/У1–У2; VR-2 Н4/Н5 and Russian
field evidence; VR-3 С1–С3/С5 then С4; VR-4 measured У3–У9; VR-5 С6 only on filtering
evidence. Each keeps its dependency, regression, native/platform and field gates.
Owner selected Android129 and approved valid cached configurations without an age limit;
signature/device/server/floor/denial checks remain mandatory. Permanent key location,
field access/operator/device and second-host budget remain explicit owner decisions.
Completed20:23–20:30: distinct finite OWNER through23December20:09:59UTC, four actual
consumers qualified/rebound, strict material and owned timer restoration; both signed
configuration APIs and all six bounded AWG/TCP/MESH data checks pass. Original predecessor,
NL VPN/enforcement processes and identities preserved. Next actual scheduled issuance through the new route observed21:56:20: strict
COMMITTED_CLEANED_CURRENT operation scheduled-1797976275-8ee6fd1426a0c67b, CRL27652/leaf
expiry23December01:51:43UTC. Post-renewal NL2 MESH traffic gate failed (details below). Initial generation
CRL27651/expiry22December23:06:41UTC is historical.
Н1/Н2 source: verified encrypted per-node cache without age expiry, bounded3s foreground
wait/background refresh, immediate locally verified cache younger than24h, durable pending
intents/denial tombstones/shared floors and session-owned late401/403 cancellation. Auto
records failed/skipped normals, uses last successful normal first and12s normal deadlines.
Н3 source: current AWG handshake plus fresh tunnel DNS; TCP fresh tunnel DNS; manual15s,
Auto12s, ownership/cancellation guards and explicit manual choice. No device acceptance yet.
Д1–Д4 source: bounded20-attempt/7-day journal, stage/source/HTTP/timing, fixed native TCP
causes and safe AWG counters, selected MESH trace, termination actor, RU/EN last-attempt UI,
consented export and129-gated online fields. One bounded64KiB DATA measurement uses only
its VPN Network with15s deadline. Excluded own UID is explicitly skipped pending native
support; two-origin DATA_STALLED/10-minute/Auto policy belongs to the still-open Н4 gate.
Latest local checks:53 adapter/JVM,523 Android unit,143 Python; Java/instrumentation
compile/lint and exact control project225 tests/goldenClasspath pass. Native TCP8 real
socket/strict-TLS race tests pass. Exact-source runtime CI later passed; physical gates are deferred by the owner.
Additional journal correction retains the owning attempt ID after disk-write failure and
keeps legacy-ring IO independent of journal IO. New actual Android filesystem regression
covers four selection modes, first cause and recovery; exact-source runtime CI51193785055
has passed.

Compatible diagnostics-only overlaycc04e4d5 preserves actual58c5fde9 capture-gated retention.
65 source/overlay,60 exact-runtime and real HTTP old/new/replay/capture checks pass. Initial
HTTP installation was rolled back after both configuration APIs503; both remained503 under
old HTTP. Independent journal locates both NL watchdog/AWG/TCP stops at21:01 before HTTP
work; simultaneous stall cause remains unproven. Distinct checked recovery of existing
watcher/AWG/TCP completed22:14:35 NL1/22:15:43 NL2, preserving code/unit/deny/database checks,
12s watchdog and all policies. Both configuration APIs and both AWG/TCP traffic checks pass.
MESH NL1 passes; NL2 authenticates but only2/4 HTTPS streams pass. DNS/egress stages were not
reached. Retain the FAILED gate and attribute it without blind restart/retry-until-PASS.

A distinct HTTP validator return completed22:21:05. Loaded archive, new129/legacy126 report
200/replay403, both configuration APIs200 and ordinary monitor imports verify independently.
Original archive/uncertain history remain; a premature legacy canary rate-limit refusal is
retained. Full HA capture remains refused and is not part of this graceful code transition.
Strict22:25 verifies current27652 generation; actual consumers, recovered NL invocations,
68/16 peer rows and43 local pins preserved. Corrected readiness wire CI51182743067 passes;
full native Android/runtime CI51182743084 failed its new API35 dialog fixture's synchronous
click assertion. Wait-for-main-queue correction preserves behavior checks; fresh full CI is
required. Initial802bf262 failed the
control-project source list, now corrected with the required data tests included.

One distinct correlated NL2 diagnostic session22:28:50–22:30:54 passes initial traffic and
18/18 continuation checks; exact-tag server evidence has zero DNS/open/admission errors
but5 terminal protocol errors of unproven timing/cause. No service changes. Initial
2/4 failure lacks a retained session tag and cannot be retrospectively bound by time alone.
Intermittency/sustained gate stays OPEN; a successful different session is not a repair.
Selected129 is now publicly delivered as0.1.18-beta129/code129; RU/EN guides/downloads
and checksums are updated. Exact-source Android/native runtime CI51193785055 and27
publication contracts pass. Physical/field acceptance is deferred by the owner; MESH
intermittency remains an explicit limitation, not a closed gate.
VR-1 У1 physical baseline, excluded-UID DATA route and VR-2 Н4/Н5 remain open; VR-3 permanent
custody needs the owner's explicit location decision before work. 129 is built/signed/public; no129 phone installation, permanent lease, cryptographic
lifetime change or HA-03 cutover is claimed.
Owner agreed to connect a physical Android over USB; one Android12/API31 is now attached.
Installed126 APK/signature match the published artifact. Bounded public home/settings/
contact-list/subscription prestate captured; full identity/history preservation remains to
qualify. MIUI refused one known-target shell tap; no bypass/repeated attempts. Owner chose manual
input and then stopped further phone checks; existing USB support remains disabled.
У1 offline matrix/report helper and bilingual procedure prepared:70 rotated trials,
14 conditions, retained failed/aborted attempts and explicit missing data;17 tests pass.
Blank generated report is INCOMPLETE/NOT_RUN.129 source91a8af34 pushed/remote verified,
Client builds51187722995 passed API35 and entered API27 for the earlier source; it does not
qualify the additional journal fix. Fresh complete CI remains required. Python job/readiness
wire pass; isolated failover still pending at observation. Strict22:41/actual consumers and recovered NL invocations pass; bounded
old watchdog gaps30.66–31.78s do not establish cause or authorize changing enforcement.
Do not substitute server probes for this
[physical baseline](vpn-baseline-2026-12-22.md) or infer acceptance from the template.
Exact paid129 compatibility is now installed in serving HTTP/operator/reconciler and the
separate collector; only the paid descriptor module changed, old releases are retained.
Both local source pins and normal monitor restoration are verified. Previously observed
reconciler cycles apply both NLs but gateway-ru is unavailable; this limitation remains open.
Bounded canonical prestate matches the currently visible phone Support ID, registration not
revoked/noncohort; this is not a fresh phone authentication or full local data comparison.
[Execution, rollout/rollback and exact remaining gates](releases/2026-12-22-vpn-reliability.md).

**AWG-TCP-RU-20261222 — owner-selected provisioning checks; CONTROL_PATH_PASS / NL2_SSH_THROTTLING / FIELD_PENDING.**
Dependencies: current OWNER/HTTP consumer bindings, strict pinned RU/NL access, existing
test identity and both selected-node catalogs. Gate for this diagnostic slice: fresh
authenticated configuration requests, actual mounted channel attribution, service/identity
preservation and a separate statement of affected-device evidence. Completed19:54–20:00UTC:
both challenge/configuration200 and signed profiles pass; public status200, current HTTP
OWNER sockets/wrapper and unchanged processes/68/16 peers verify. Initial NL2 admin SSH
read fails before authentication; bounded journal confirms same-source MaxStartups drop
at19:57:29, effective10:30:100. Follow-up read succeeds with unchanged services; failure kept.
This establishes local SSH admission throttling, not the cause of the Russian Android
error. User currently has no access to that Android; actual network/node/version and
request outcome remain missing. Next: affected-client API/underlay/request attribution
when available, and separately qualify the observed SSH pressure/correction before any
policy change. No automatic repair, SSH-limit change, HA/relay or release follows.
[Evidence and limits](releases/2026-12-22-ru-provisioning-check.md).
[H4](handover/TASKS.md#h4--восстановить-awg-и-tcp-в-затронутой-российской-сети)
employee assignment and implementation remain pending. Full gate remains attributable
correction plus both protocols' real DNS/HTTPS/egress/continuity/reconnect acceptance in
the affected network and control non-regression; configuration PASS alone does not close it.

**VPN-VAULT-HANDOVER-20261222 — user-selected all-VPN vault copy; PREPARED_NOT_SENT.**
Dependencies: owner-controlled local unlock, project-only scope review, existing KeePassXC,
new independent delivery password. Gate met19:21UTC: separate encrypted KDBX,10 entries,
semantic entry/history/attachment equality, new-password open/old-password refusal,
unchanged source inode/hash, independent package checksum and private permissions.
Initial native metadata comparison refusal retained; incomplete artifact removed and
delayed-save/changed-content negative checks completed before successful continuation.
Owner will send the file personally. Remaining: delivery, recipient open and private
recipient/scope register. No email send, production/identity/key rotation, deployment,
release or engineering queue continuation. This explicit scope applies to this handover,
not automatic enlargement of every H1–H4 assignment. [Receipt](releases/2026-12-22-vpn-vault-handover.md).

**MESH-PHONE-20261222 — user-selected phone incident; WIFI_ONLY_RECOVERY / OWNER_CONFIRMED.**
Dependencies/gate: fresh server control/material check, exact Support-ID device binding,
consented diagnostic read, current readiness/admission and actual owner connection result.
Latest18:23:53 snapshot was NOT_READY; last prior readiness expired10:38:05. Both gateways
and strict current control pass; bounded independent clients pass auth/DNS/HTTPS/egress.
Requested Wi-Fi-only NL1 attempt produces fresh18:26:38 fetch and18:26:39 READY ACK;
all12 current native admission/certificate checks pass. Owner reports connected.
No newer online session snapshot obtained; no phone traffic/performance acceptance claimed.
No server, registration, installed/public beta126 or Linux version changes. No persistent
collector left. Gate met for workaround restoration only; dual-underlay candidate remains
source-only and its platform/native CI, new-version delivery and physical matrix are still
required. No automatic release or continuation of sustained-latency/engineering tasks.
[Phone incident and preservation](releases/2026-12-22-phone-mesh-readiness.md).

**VPN-REVIEW-20261222 — user-selected повторный анализ VPN; DOCUMENTED / implementation NOT_STARTED.**
Dependencies: current STATUS/PLAN, exact source base e6db3dc1, relevant architecture,
Android/fleet maps and last recovery/release evidence; no live state assumed from Git.
Gate: [15 evidence-linked findings](vpn-system-review-2026-12-22.ru.md), confidence/impact,
priorities, concrete changes and acceptance gates; source/public/installed distinctions,
documentation checks and safe commit/push. [Audit receipt](releases/2026-12-22-vpn-system-review.md).
Recommended next selection: R01 management continuity before recorded23December12:59:59UTC;
R10 tracked Linux catalog expiry25December14:33:17UTC; then watcher/storage/health,
Android underlay delivery and causal MESH/AWG/TCP field work per the audit dependencies.
R01 needs fresh prestate; audit does not renew OWNER or approve unfinished relay/R2.
R02–R15 are proposed improvements, not newly started implementation tasks. Existing
ANDROID-UNDERLAY/H1/H2, MESH-RECOVERY, AWG-TCP-RU/H4 and HA-02 retain their IDs/gates;
H4 handover priority is unchanged. No automatic queue continuation, deployment, release,
DB cutover or device work follows this documentation task. Runtime/version state unchanged.

**LAPTOP-CLEANUP-20261222 — user-resumed local maintenance; INVENTORIED_CLEANUP_COMPLETE.**
Dependencies/gate: current process/mount/container inventory, preservation of active OWNER,
product volumes, credentials, installed apps and recovery sources; bounded inventoried
removal, measured space, functional service checks and explicit raw-evidence retirement.
Final18:13UTC:236.32GiB net recovered since initial inventory; root63.08GiB and work192.87GiB
free. Initial213 stopped test containers/102 image tags/463 APKs and archived trials plus
resumed71 build artifacts, five privileged archive remnants, eight old installers and15
disabled Snap revisions removed. Owner provided local sudo authentication; localized Snap
status refusal corrected without deleting active revisions. All23 active Snap revisions,
three healthy running containers, two stopped rollback containers,24 volumes, OWNER and43
local pins retained. Gate passes: both configuration APIs200, public server-list200, both
TCP HTTPS/expected-egress checks, unchanged accepted remote invocations/code/config and
68/16 peer rows. No version, deployment, policy or service restart in resumed cleanup.
No remaining item in the selected deletion manifest. Current/rollback artifacts, source
and private state intentionally retained. Raw archives are retired irreversibly; Git docs
preserve conclusions, not deleted bytes. No automatic engineering task continuation.
[Cleanup result and evidence](releases/2026-12-22-laptop-storage-cleanup.md#resumed-cleanup--1813utc).

**CLEANUP-SERVICE-20261222 — user-selected immediate recovery; RESTORED / OWNER_CONFIRMED.**
Observed public configuration503 on both NLs; original paid-watch watchdog/engine stop
at15:01UTC predates cleanup. Checked existing-unit recovery restores both APIs200 and
both NL public TCP HTTPS/expected egress. Failed first NL2 start retained; coordinated
watcher/dependent restart accepted. Final invocations,68/16 peer rows, protected code/
config and43 local pins verify; strict MESH COMMITTED/CLEANED, material until20:06:32UTC.
Owner confirms everything works. No code/config/policy/version/identity/OWNER change.
Gate met for this outage: real API/data checks plus owner confirmation. Underlying watchdog
stall/automatic dependent restart and earlier sustained MESH latency remain separate open
issues, not an automatic implementation task. Bounded fresh MESH: NL1 passes; NL2
auth succeeds but HTTPS2/4 and no DNS/egress acceptance. No repeat until PASS and
no claim of full MESH repair. Owner subsequently resumed cleanup; see completed task above.
[Recovery and evidence](releases/2026-12-22-service-restoration.md).

**MESH-RECOVERY-20261222 — user-selected repair; OPEN / CONTROL_RECOVERED / DATA_DEGRADED.**
22December13:15 owner-authorized cleanup freed3.02GB and cleared the unchanged storage gate.
Fresh admission and bounded expired-material recovery then restored OWNER/control paths,
all four consumer namespaces and normal authenticated issuance. At13:35–13:37 the new
operation is COMMITTED/CLEANED, strict current proof passes, both gateways run unchanged
code, protected product rows match; own publishers retired and own timer holds restored.
CRL27649/leaf expiry22December17:29:08UTC; scheduled timer runs return0 without new issuance.
The original13:08 expired state is historical, not the current material state.
Initial NL1 traffic passes DNS3/3/HTTPS4/4/expected egress; NL2 auth succeeds but HTTPS0/4.
Full-window initial checks pass on both nodes, but sustained gates fail9/18 on NL1 and
15/18 on NL2; do not retry until PASS, enlarge budgets or restart blindly.
Remaining gate: attributable causal correction for the post-auth HTTPS failure/latency,
both nodes' DNS/HTTPS/egress and same-session continuity, then physical-phone acceptance.
Dependencies: retained exact-session/stream evidence, gateway-side upstream read/write
progress before the client deadline, current source/config custody and a safe correction
qualified before deployment. Direct egress200 is not MESH acceptance. No attached phone.
**OWNER expires23December12:59:59UTC; transport13:00UTC.** A checked new finite plan or
separately accepted persistent management solution is needed before expiry; no automatic
R2, lease extension, expired-predecessor restore or unrelated queued work. Preserve all
failed-attempt evidence, transaction first cause and UNKNOWN/no-replay rules. AWG/TCP,
paid enforcement, public artifacts and device registration remain unchanged.
[Recovery and remaining gates](releases/2026-12-22-mesh-outage.md).

**HANDOVER-20261222 — user-selected documentation preparation; PACKAGE_READY / ASSIGNMENT_PENDING.**
Dependencies: current source/runtime/release distinctions and existing access/custody rules.
Gate: usable five-document [handover](handover/README.md), bounded H1/H2/H3 task cards,
clean-environment instructions, least-privilege access/revocation, links and staged
publication guard; no secrets/production changes. H1/H2 are proposed slices of
ANDROID-UNDERLAY-20261222; H3 is offline evidence work for MESH-EMERGENCY-20261221.
They are NOT assigned or started. Next for this handover: owner selects recipient,
task/base and CI permissions. No automatic implementation, relay/R2, HA, phone or
release work; existing engineering gates below remain unchanged.

**ANDROID-UNDERLAY-20261222 — user-selected; SOURCE_COMPLETE / DEVICE_GATE_PENDING.**
Dependencies: current owner admission already verified; owner-supplied beta126 failure and
reported recovery after mobile-data-off; published126 first-network selection reproduced.
Scope: shared physical-network preference for HTTPS/RNS/provisioning, pre-TUN MESH network
retained for resolver and native socket protection/binding. No request replay, policy,
identity, artifact or production change. Gate passed: old HTTPS behavior fails the new
fixture; corrected network fixtures,101 JVM tests,51 Python contract checks, Android35 SDK
compile of network/JNI declarations. Legacy full pipeline fixture has baseline stub errors;
full app compilation and physical Wi-Fi+cellular/handoff remain unqualified. Do not publish
these sources under the existing126 version. No APK build/install requested in this block.
Next delivery requires a new version, applicable platform/native CI, same-device dual-network
and Wi-Fi-only/cellular-only/loss checks before distribution. No automatic server, relay/R2,
AWG/TCP investigation or phone action. This supersedes the pending Wi-Fi-only probe below;
the separate generic sustained-MESH-latency incident is not closed by this source fix.
[Result and qualification boundary](releases/2026-12-22-android-underlay-selection.md).

**OWNER-REGISTRATION-20261221 — user-selected; OPEN / CURRENT_ADMISSION_VERIFIED / EXPORTED_PREAUTH_FAILURE.**
23:59UTC supplied export preserves SEED_CONNECT deadline23:10:29 after valid cache/directory;
its directory fingerprint matches fresh NL1. Null Support ID/no tag limit attribution to
the owner's supplied file, not authenticated session correlation. Readiness HTTPS chooses
CELLULAR and fails before HTTP despite WIFI active-network observation. Published126 source
confirms first-eligible selection; do not claim that this proves the carrier's actual DNS
choice or root cause. Next proposed user probe: temporarily Wi-Fi only, one Support ID
refresh, then read the current registration's support row. No new MESH attempt yet, no APK,
code change or server restart. Baseline last_seen remains null. Missing tag is now explained
by the exported pre-descriptor failure, not proof of missing server entitlement.
23:53UTC narrow user-approved online-report exception completed: one accepted current-device
snapshot saved, no session_tag, disconnected/Wi-Fi. The bounded reader exited; user asked
to disable online diagnostics, not claimed disabled remotely. No new VPN attempt authorized
or made. Next proposed minimal observation: voluntary export of the existing saved incident
via the standard diagnostic share action, which differs from the in-memory online snapshot.
Do not assume the persisted incident exists, is current, or contains an attributable tag.
23:48UTC: freshly copied personal referral link binds the current registration, different
from retained historical owner identity. Incoming claim22:04:13 bounds enrollment before
the successful22:37:36 challenge; exact activation time unavailable. Native installed-code
admission/trust/directory and certificate recipient checks pass. Beta126 READY ACK22:37:38,
material expiry22December02:08:06UTC, matching both actual NL gateway profiles/floors.
No registration/issuance mismatch demonstrated; do not revoke or re-enroll. Missing gate:
authenticated binding of this device to a gateway session tag, then that session's Family
authentication outcome. Existing device diagnostics have no retained correlation record;
gateway ordinary events omit device identity. NL1 bounded journal cap retained explicitly.
No new phone diagnostics/VPN attempt or generic test identity substitute. OWNER preserved.
Earlier observations below are superseded where they describe the current binding as unknown.
Latest: user confirms Invite a friend, hence local activated=true, not independently
verified current server admission. Installed referral contract verified read-only. Next
obtain the personal link freshly through this installation, with disclosure that opening
the screen issues/retrieves an invitation; privately resolve its authenticated sponsor
without redemption. Do not substitute an incoming invitation or previously saved link.
No link received yet. No VPN attempt, service change or registration repair performed.
23:35UTC user confirms clearing all app data. Historical identity reuse is no longer an
acceptable working assumption. New local enrollment completion and its server binding
remain unproven. Next inspect only the visible local activation-state label (no click,
network request, diagnostics export or VPN attempt); preserve the old registration.
Takes priority over further generic MESH tests. Dependencies: authenticated current owner
registration binding, installed API and current policy; historical owner records are not
proof of a replacement identity. Gate: activation/invite/revocation, all_activated-aware
MESH eligibility, family/revision/subscription, exact challenge/delivery/ACK and recipient,
then gateway authentication for this device. Recover only a proven mismatch via the native
mechanism; never revoke the old identity or bypass admission to unblock investigation.
23:24UTC: user cannot obtain Support ID even after refresh. Installed support route exists,
registry inventory has no missing IDs, unauthenticated HTTPS responds; none proves phone
registration or authenticated route success. Ordinary request logs are disabled; journal
reads time out. Preserve existing gate pending markers and failed support worker separately,
without attributing either to this device. OWNER unchanged. Need current-device binding and
failed-refresh evidence, not another identity's PASS. No new VPN/ADB/APK work.
23:27UTC: ordinary phone Internet confirmed by user. A single empty-object public support
POST returns the expected403 before proof processing; no challenge or registration change.
Current-device identity remains unknown. Next phone-side observation is reachability of
the exact API URL using harmless GET, not a VPN trial or authenticated refresh replay.
23:31UTC: browser response confirmed by user, status not independently captured. Historical
owner alias recovered from two retained physical receipts and read in current production;
no revoke, no paid-cohort denial, all_activated permits absent grant. Latest READY is16:42,
not fresh post-registration evidence. Determine whether app data/identity were retained
during re-registration; do not relabel this historical binding as the current phone yet.

**MESH-EMERGENCY-20261221 — user-selected; OPEN / PUBLIC_DATA_AVAILABLE / SUSTAINED_LATENCY_GATE_FAILED.**
Gate: fresh control/material/terminal checks, a technically justified repair, then own existing
identity through public NL1 profile/bootstrap/Family auth/DNS A+AAAA/HTTPS/egress and bounded
same-session continuation. A short PASS alone does not close the user incident.
22:55UTC: one further NL1 session adds qualified existing stream counters and complete journal
fields (`--all`), rather than another uninstrumented repeat. Initial public checks pass;
continuation16/18 fails (DNS6/6, persistent HTTPS6/6, new HTTPS4/6). Own-tag gateway samples
show upstream response bytes reaching Mux before the client timeout, and an outbound block
written but not acknowledged before cancellation. The missing gateway-side progress below
is now observed; next gap is client RTP reception/reassembly of that same written block.
Do not equate gateway write with delivery, or the8s diagnostic budget with all browser use.
No whole-service hang/shared-carrier loss predicate supports another gateway restart.
No service repair claimed. Diagnostic OFF bytes restored, same PID/profile/policy, own
transient units absent. Fresh strict current/OWNER/adapters pass;22:54 maintenance NOOP,
timers enabled/active. No phone work, product deployment or automatic next test authorized.

Historical22:20 checkpoint:
22:20UTC: initial fresh NL1 HTTPS3/4 failure retained. Normal automatic renewal22:07–22:08
completes scheduled-1797890840-602a28301109e12e, CRL27645, CLEANED3/3; expiry22December02:08:06,
policy due00:38:06. Actual gateway units normally restart with unchanged accepted binary;
no operator restart/issuance/configuration change. Fresh initial checks pass on both nodes,
but complete same-session windows each pass17/18: DNS6/6, persistent HTTPS6/6, new HTTPS5/6,
one8s observer deadline. Both exit1. Exact session-tag correlation puts gateway terminal
errors after client shutdown, not at the first client failure. Neither node has steady PASS.
Next causal evidence is gateway upstream read/write progress for the failing session/stream
before the client deadline; do not treat diagnostic cancellation as proof of server reset.
No stuck service predicate is established for another restart of the already fresh gateway.
Current OWNER/agent/consumer paths, e9fd baseline and both enabled/active maintenance timers
are preserved; native policy NOOP/due=[]. Own workers/transient checks ended, no holds.
Original20:48 AAAA timeout remains unresolved; its retained client output has no session tag,
so historical server correlation cannot be manufactured from timestamps. Phone work excluded.
AWG/TCP, Android, relay staging/R2 and other queued work remain paused; no automatic next task.
[Fresh results and remaining limits](releases/2026-12-21-mesh-emergency.md).

AWG/TCP checkpoints below are paused historical work, not the current execution queue.

**ANDROID126-AWG-SOURCE-20261221 — current gate: CORRECTED_WINDOW_CLOSED / USER_REPORTED_NO_CONNECTIVITY / EMISSION_CORRELATION_MISSING.**
Fresh human-ready message gates one corrected window19:36:48–19:40:58UTC; immediate Connect
notice follows actual listening/child readiness.85 peer samples retain identity/admission,
no fresh handshake or RX/TX increment. Exact candidate-source capture:0 captured/0 filter/
0 kernel drops; independent cleanup19:41:00UTC confirms both PIDs/cgroup gone. Seven hashes
unchanged. User reports connection attempt/no connectivity, but exact tap/message receipt
times and overlap with window are unconfirmed; sites not separately reported. Historical
19:13–19:17UTC remains NOT_ATTEMPTED, address audit/capture defect retained separately.
No new attempt authorized implicitly. Missing next evidence is one device-bound timestamped
AWG emission trace correlated with server observation; source change/client/delivery remain
open alternatives. No operator-block attribution, production change or automatic next task.

Preparation checkpoint below is historical; its human-ready gate was consumed once.

**ANDROID126-AWG-SOURCE-20261221 — user-selected; ADDRESS_CHECKED / NOT_ATTEMPTED / OBSERVER_PREPARED_NOT_STARTED / AWAIT_HUMAN_READY.**
Dependencies: confirmed device, checkpoint eb5a9409 and private accepted HTTPS-source
receipt. Address-specific live chains/sets/prefixes, sourced return routes and namespaces
checked on both NLs; no applicable normal outer source deny or lookup error found.
Historical captures compared without rewriting UNKNOWN: no candidate UDP,281 NL1/TCP
candidate tuples, no device authorization. Existing observer reused with exact source/
NL1 UDP51823 filter; eight positive/negative filter cases pass locally and remotely.
Window19:13:10–19:17:20UTC closes once, with target handshake/RX/TX unchanged and admission
intact. User clarification recorded19:31UTC: no Connect tap; NOT_ATTEMPTED, sites not
measured. Preserve completed address audit separately from the capture defect.
0 decoded versus11 filter-counter packets
means no conclusive UDP absence; isolated shutdown test reproduces buffered tail and
qualifies immediate mode for a future separately authorized window. Own PIDs/cgroup
gone19:17:21UTC; production unchanged. No repeat attempt or next task starts automatically.
Corrected observer prepared19:32UTC without SSH/live capture:8 offline filter cases and9
fresh-message/no-launch/replay/finalizer checks pass. No activation receipt or launch claim.
Next gate: fresh user message «Человек у телефона, готов подключаться», then bounded
startup with identity/admission/hash/namespace/route checks; after actual capture readiness
immediately say «Нажимайте Подключить: NL1 → AWG». No live capture before that message.
Preserve separate message-receipt/tap times, candidate-only NAT attribution and independent
cleanup verification. VPN fault boundary remains unproven; no automatic repeat or TCP test.
[Operational result and limits](releases/2026-12-21-android126-awg-source-window.md).

**ANDROID126-INGRESS-REPORT-20261221 — user-selected; FRESH_REPORT_CORRELATED / HTTPS_SOURCE_PRIVATE / OBSERVERS_STOPPED.**
Gate: actual nginx overwrite/upstream/namespace, existing device binding, full same-TCP
request/response plus matching report ID/digest and query-only accepted record; no raw
request persistence or handler/proof replay. Gate complete in a separately authorized
second window18:47:06–18:48:12UTC after fresh live readback and21 isolated tests, including
real capture on an ephemeral synthetic-only loopback endpoint. One new authenticated
report received18:48:11UTC matches same-connection HTTP200, report ID/digest and independent
accepted record; source address stays private. Own observers/cgroup gone18:48:13UTC;
production unchanged. User-supplied address separately recorded18:48:30UTC matches the
request source, not a proven historical VPN endpoint. No new VPN attempt/APK/restart.
First empty window remains historical evidence; actual phone trigger behind the new
report is unconfirmed. No further observer/window or queued work starts automatically.
Incident remains unresolved; exact candidate-source host-policy/capture comparison is
now possible with historical-address/shared-NAT/RU-versus-NL attribution limitations.
[Evidence, result and source-labelled acceptance gate](releases/2026-12-21-android126-ingress-report.md).

**ANDROID126-SOURCE-IP-AUDIT-20261221 — ADDRESS_CHECKED_IN_AWG_SOURCE_TASK / HISTORICAL_SOURCE_UNPROVEN.**
Dependencies/gate: confirmed device preserved; provenance-labelled VPN-off IPv4, matching
prefix/set/rule applicability for TCP443/UDP51823, return path and candidate-only capture
comparison. Earlier incident observations lacked that IPv4; the18:48UTC accepted HTTPS
report now provides a private source candidate, independently matching the later user
message. It does not identify the historical AWG/TCP source. NL1/NL2 host-policy and
source-restriction reads complete18:01UTC; no applicable public-source listener ban found,
NL1 fail2ban only SSH22, NL2 absent. Hosting policy not accessible. Do not infer the old
address from a new observation or use MESH egress. Exact candidate address checks are
completed19:09UTC in ANDROID126-AWG-SOURCE-20261221; historical ownership stays unproven.
Device-side LAN capture/NAT or same-ClientHello correlation is documented for future
attribution; router access/capture readiness must be established before any invitation.
No new attempt, unban, configuration change, APK, restart or rollback; other work paused.
[Findings and remaining prerequisites](releases/2026-12-21-android126-source-ip-audit.md).

**ANDROID126-TCP-ATTEMPT-20261221 — user-selected; USER_REPORTED_VPN_AND_SITE_FAILURE / BOUNDARY_UNPROVEN.**
Dependencies/gate: retain confirmed phone/TCP identity, fresh issued endpoint and actual
listener/runtime admission, bounded observation, disclose limits before one same-network
beta126 NL1/TCP attempt of at most90s. Endpoint185.10.158.212:443 and matching live identity
verified; stock authorization logs/per-user counters unavailable, flow attribution unproven.
Start notification17:35:17UTC; owner reports tunnel on/no VPN health and nothing opening.
Whole-listener TCP traffic is not attributable to the target; session authentication and
authenticated VPN data remain unproven, as does a specific DNS/network failure boundary.
Exact-tuple capture correction17:36:52UTC discards unrelated outbound HTTPS metadata;
own observers signalled17:39:42UTC after the outcome. Final76 samples include after-state;
cleanup independently verified17:43:49UTC, production bindings/units preserved. Observation
gate complete, incident unresolved: later TCP/DISCONNECTED metadata is not send evidence.
Neither temporal
coincidence, TLS bytes nor TCP establishment prove identity or usable VPN. Do not retry AWG
or reconfirm the already-confirmed phone. No production changes/restarts/APK/rollback/relay.
Separate read-only materials check complete: latest issuance16:37:49UTC, current both-NL
leaf/CRL expiry20:37:49UTC, durable COMMITTED/three CLEANED; not the old17:53:14UTC expiry.
[TCP observation gate and limitations](releases/2026-12-21-android126-tcp-attempt.md).

**ANDROID126-AWG-ATTEMPT-20261221 — user-selected; OBSERVATION_COMPLETE / USER_REPORTED_NO_CONNECTIVITY / BOUNDARY_UNPROVEN.**
Dependencies/gate: requested Support ID bound to authenticated observations, saved prestate,
actual NL1 AWG peer and separate TCP identity, bounded metadata-only observer, phone-screen
ID confirmation and one coordinated90s attempt on beta126/same network. Server mapping,
prestate and final evidence saved; observer17:00:35–17:10:34UTC completed, cleanup independently
verified. User start notification observed17:06:19UTC; subsequent outcome: no connectivity.
122 samples: admission continuously allowed/applied/registered, no fresh handshake or RX/TX
delta. Listener traffic is not attributable to target; fresh phone reports show AWG preference
but DISCONNECTED/attempt NONE, without fresh transmission proof. Do not equate this with a
proven IP/network block. Canonical production units and five selected file hashes preserved.
Follow-up screen report: tunnel on / AWG no VPN response. Exact126 source distinguishes
engine-on from VPN DNS health. Owner confirms the requested phone Support ID and that this
screen was during the attempt, not current; later17:17:21UTC DISCONNECTED is not a simultaneous
contradiction. Phone-screen identity/state clarification is complete. Remaining evidence
limits: exact tap/stop/site details, phone emission and attributable packets/failure boundary.
No automatic repeat. Source-event ages take precedence over report receipt time. The later
separate TCP attempt is recorded above; no production edits/restarts/new rollback or resumed development.
[Observation outcome and evidence boundaries](releases/2026-12-21-android126-awg-attempt.md).

**OWNER-INCIDENT-20261221 — user-selected production incident; TRANSPORT_VERIFIED / CAUSE_UNPROVEN.**
Dependencies/gate: actual current OWNER unit/process/agent environment, independent RU
session/listener ownership, current four-consumer namespaces, one bounded read-only native
call per NL, separate direct administrative checks, current terminal/material/peer state.
16:20–16:36UTC verification complete: same generation automatically recovered from the
14:40:25 timeout by14:40:31; no manual restart or new generation required. Current routes,
agent, two forwards, two native inspections and consumer socket bindings pass. Applicable
current grants remain valid and do not bind the laptop source IP. One later admin-only
post-authentication timeout is retained as an unresolved transient, not hidden by successful
readbacks; IP/QoS causality is not proven. Current baseline/materials/terminal state and
renewal-directory remain healthy; same affected NL1 AWG peer is registered/applied/allowed.
Remaining: same Russian old-Android attempt/handshake/sites PENDING; precise original
network interruption cause unknown. Do not invent a failed attempt or rotate credentials
to manufacture acceptance. Further rollback, Android development and relay/R2 are paused
by the owner; this verification does not authorize resuming any queued work.
[Evidence and limits](releases/2026-12-21-owner-transport-incident.md).

**SERVER-ROLLBACK-20261221 — user-selected; SERVER_COMPLETE / ANDROID_PENDING.**
Dependencies/gate: actual installed bytes and saved activation receipts, original retained
baseline, terminal compatible current transaction, independent three-node cleanup,
preserved current DB/materials/OWNER/transport, reversible single code-binding change.
Completed15:21UTC: RU e286fc429f14→e9fd31754bdf through one ExecStart drop-in replacement;
no old state/grants, blanket drop-in deletion, legacy rollback or automatic replay.
All three native CLEANED archives/import closures verify; immediate data equality,
current consumer bindings and own timer restoration PASS. Baseline scheduled invocation
NOOP/exit0, directory-sync0, real authenticated panel and single NL1 MESH data path PASS.
Russian old-Android/same-user/NL1-AWG/same-network attempt remains PENDING; absent new
handshake without an attempt is not FAIL. Do not install/distribute beta128. Next due
credential issuance has not been observed after reversal; no manual rotation is needed
to manufacture acceptance. Existing RU AWG failure and separate relay prepare residue
are explicitly retained, not new tasks or permission to resume HA/onboarding.
[Evidence, exact limits and data-preserving return path](releases/2026-12-21-server-runtime-rollback.md).

**EVEN-CODEX-1 — user-selected personal integration, 5 December; OWNER_REPORTED_ACCEPTED.**
Prepare Even AI Custom Agent→local Codex→the existing Family Connect repository,
not a new HA/fleet task. Dependencies: existing ChatGPT login, compatible local
app-server, separate bearer token, owner-held persistent thread and reachable
phone network. Laptop implementation and safe live qualification are complete.
LAN Android reachability remains unresolved, but the selected Tailscale route now
passes physical Android HTTP checks, including mobile data with phone Wi-Fi off.
Both devices are enrolled/online; private TCP Serve is active without Funnel.
USB-forwarded Android HTTP passes; the owner also
reports success after manual Even entry, then loss on unplugging as expected.
Do not pursue account-gated MIUI injection: manual entry is the chosen path.
The actual assigned tailnet URL is supplied privately to the owner; token and
persistent Codex thread are unchanged. After the cable-free G2 voice/display test
instructions the owner confirms “все работает”; record this as owner-reported
acceptance, not an independently observed physical display. The VPN-slot conflict
has been disclosed; no automatic notifications are claimed. The subsequent busy
reply complaint is addressed in adapter1.0.1: scoped model metadata, local identity,
elapsed status and control aliases;32 focused tests and a4.62s safe live probe pass.
No refused task is replayed; no general latency guarantee follows from one probe.
Usage guidance is in the runbook. No further implementation is selected; do not start a queued HA or
production task because this workstation setup ends.
[Runbook](../integrations/even_codex/README.md) · [checkpoint](releases/2026-12-05-even-codex.md).

**FLEET-PRODUCTION-ONBOARDING-1 — принят 25 ноября, IMPLEMENTATION_PENDING.**
Владелец требует полный процесс VPS → IP/защищённый доступ/роли → штатный ввод →
проверенный активный узел. [Навигация и границы](releases/2026-11-25-fleet-onboarding-requirement.md);
[ONB-01..12 в рабочей ветке](https://github.com/Joker20380/family_connect/blob/1a9d84c9af8f38e4d51c991bc34c7ec67962ff71/docs/fleet-production-onboarding.md).
Приёмка включает production enrollment, внешний VPN-трафик и публикацию, динамический
реестр/клиентский каталог, повтор/замену/возврат без потери состояния. Новый сервер
не требует правки исходников и отдельной сборки совместимого клиента.
Это обязательный итог модернизации после нужных HA-03..05 зависимостей. Текущий HA-02
сохраняет свои четыре результата и выбранный runtime-шаг; новый подпункт HA-02 не создаётся.


**CONTROL-HA-20261123 / HA-02 — IN_PROGRESS.**
05:05UTC bounded current-profile MESH forward reconciliation COMMITTED; independent three-node terminal
archives/absent owners/retained intents PASS. Both NL fresh4HTTPS/3DNS/expected egress and real panel
five pages/logout PASS; normal dependencies0 and only own timer holds removed, enabled/active/waiting.
Observer8b support identity/history unchanged. Root119+41+11, inventory3+12+6+8+2, probe14/support33
retained separately. Source d7d8b9a9 explicit custody successor passes188 local checks/native image and
independent CI artifact101/0 skips. Existing installed components remain installed. Continue external/
historical-dispatch fencing and held common-cycle integration; no full all-writer or fresh capture PASS.
[Exact recovery, cause limits and remaining NEXT](releases/2026-11-27-mesh-forward-reconciliation.md).
Historical04:40UTC fresh MESH process readback found NL1 inactive/NL2 failed. Restore current availability first,
using exact failed-invocation diagnostics and current renewal/profile authority, not speculative provider
blocking or blind restart. Panel fresh authenticated five-page check04:25 PASS. Independent preparation:
explicit owner-all-writer-runtime-20261127-v1 custody successor,188 tests/0 skips and isolated native
new-image readback PASS; no common capture/permit. Existing accepted collector and installed images
remain installed. [Current source scope/outage handoff](releases/2026-11-27-owner-runtime-current.md).
04:14UTC host/manual component INSTALLED: owner-user-collectors-mandatory-v1/sourceb49c76c0, all4 CI PASS,
independent artifact154 tests/64 namespace cases. Three actual roots,16 source replacements,17/17/8 pins;
8 direct+8 CLI closed no-env refusals,64 installed-byte namespace cases and4 normal admissions PASS.
Normal+automatic monitor/probe0, own holds removed, both timers enabled/active/waiting. Seven live-observed
Docker import terminals0; real panel five pages/logout and observer8b support preservation PASS.
The accepted root collector and installed12-file images were not reinstalled. Remaining NEXT is external/
historical-dispatch fencing and common-cycle integration of the new explicit OWNER custody policy,
then the held common cycle. The intervening MESH outage is now boundedly recovered above; sustained
stability and initiating provider/network cause are not inferred from this successful recovery.
Retain original root119 plus41 later markers, inventory3+12+6 plus8 later, probe14 and support33 separately.
Intervening RU pressure/collection failures and successful bounded panel recovery are not erased or
misrepresented as sustained stability. Strict drain still refuses; no capture permit or new common kit.
[Host transition](releases/2026-11-27-owner-user-collectors.md).
03:10UTC installed component PASS: owner-console-publisher-7a91d127, console3af9fbf9/publisher35158514,
12/12 loaded source checks each; actual mounted gates, HTTP and no-env ORM/CLI negative+normal paths,
real authenticated panel, scheduler, normal user services/timers, observer8b9355db and22 stable-table
digest comparisons PASS. Original containers retained stopped, no DB restore/recreation. Seven normal
Docker imports have server create/start/exec_die0 receipts. Root119/inventory3+12+6/probe14/support33 retained.
The host/manual gap observed at03:10 is closed by the later installation above; recent Docker receipts
still do not settle older external uncertainty. No common capture permit yet.
[Installed component, rollback and concrete remaining gate](releases/2026-11-27-owner-installed-console-publisher.md).
02:31UTC: fresh panel and both authorized MESH traffic probes PASS after one bounded NL2 unchanged-runtime
recovery; prior two NL2 failures preserved. NL1 exact failed invocation correlates to WebSocket read
CONNECTION_RESET, not SIGTERM; reset initiator unproven. [Current operational checkpoint](releases/2026-11-27-owner-all-writer-next.md).
Mandatory successor INSTALLED01:53UTC: owner-collectors-b7f4cbd2 with exact8b9355db compatible observer,
stopped-capture and new-operation recovery tooling;all4 CI PASS/native360/0 skips plus5 sandbox cases.
New375-file OWNER/NL1 capsules independently verified; fresh panel01 operation installs mandatory binding,
12 installed no-environment negative cases PASS, preserved projections/support/authority/generation,
normal+automatic collector invocations and timer resume PASS; real authenticated panel remains available.
119 root-collector markers retained separately; strict drain still refuses. Source-only exclusive
maintenance does not settle external work or authorize capture. Original inventory3+12/probe14/support33
remain;6 later inventory markers00:43–01:10UTC also retained separately, predating this installation.
After the installed host/manual and console/publisher components, continue external-dispatch closure and
capture compatibility, then common capture/independent verify/normal resume. Never replay old Resume.run as health.
[Coherent transition and installed acceptance gate](releases/2026-11-27-mandatory-collector-transition.md).
27 November01:19UTC operational interruption: both Amsterdam MESH services recovered on their existing
installed70e6c0fc runtime; fresh directories validated and replicated, authenticated panel rows working.
Own RU renewal/directory timer holds removed. No collector/console/publisher candidate activation.
This interruption did not activate candidates; the subsequent mandatory-collector result is recorded above.
[MESH evidence and cause limits](releases/2026-11-27-mesh-recovery.md).
**Owner restoration override completed,27 November01:39CET:** existing console5ce82415 and dependencies
NORMAL BASELINE PASS. Fresh real login/5 pages/logout, independent IPC/NL1/history and normal notifications
PASS; both user collectors also completed normal and automatic cycles. Only our holds removed; three timers
enabled/active/waiting. PostgreSQL/publisher unchanged. Exact39caf062 all4 CI PASS, native351/0 skips;
new accepted support operation ha02-forward-20261127-panel01, fresh generation/authority, no data rollback.
All3+12 inventory,14 probe and33 support history markers remain separately unchanged, NOT settled.
**Restoration handoff, now completed for mandatory collectors:** fresh panel01 operation with exact8b9355db
tooling, not pre-boot collector-operation-bound or39caf062 on the new baseline. Current NEXT continues
remaining manual/external-dispatch closure and fresh common capture →
independent verify → normal resume. No new overlays/common capture occurred during panel restoration
or collector installation. KeePassXC custody remains nonblocking.
[Evidence and retained failures](releases/2026-11-27-control-ha-owner-resume.md).

**Historical00:05CET reboot checkpoint:** support refusal, missing runtime mount at Docker
startup and unavailable root authentication are resolved by the normal baseline above.
Refusals, prestate, held-unit records and unfinished installation phases remain retained;
empty Docker ExecIDs never establishes historical dispatch settlement.
[Recovery and preserved history](releases/2026-11-27-control-ha-owner-resume.md).

**Один NEXT:** установить и независимо проверить OWNER/all-writer barrier, затем получить
один свежий общий RU/NL1/NL2/OWNER capture → independent verify → normal resume.
После принятого комплекта — source-host-free isolated restore с current/post-ACK/stale-state checks.
Console/publisher, services/timers, CLI/manual/direct-ORM и dispatchers входят в обязательный охват.
Повторный drain работающего lifetime support writer не выполняется; Gate.drain не ослабляется.
Mandatory collector b7f4cbd2 и совместимость8b9355db уже приняты; повторная установка не требуется.
Точные12-file console3af9fbf9/publisher35158514 и host mandatory bindingsb49c76c0 установлены.
Остаются historical/external dispatch fencing и совместимый OWNER capture variant. Проверка console включает фактический
support runtime-directory mount; автоматический старт после reboot пока НЕ исправлен/доказан.

Владелец принял stopped-support stop/capture/forward-resume как завершённый компонент
в заявленном scope. e4eace1a… остаётся историческим sensitive local snapshot, НЕ свежим
fleet kit: общий цикл требует нового снимка внутри доказанного порядком действий и
состояниями всех участников интервала. UNKNOWN, markers, очереди/cursor и floors сохраняются.
Последний independently observed runtime: OWNER PID240065, authorityb0c470dc…,
linked operation ha02-forward-20261127-panel01/source39caf062, generationb75ef2a2…;
NL1 PID3705,100%CPU/768MiB. Эти pins — observation, не разрешение будущему процессу.
Support/IPC/NL1/history independently rechecked after both installations with observer8b9355db;
notifications success/0 observed again at03:54:38UTC. Перед новыми изменениями необходим свежий runtime readback.
The former2/12 census,94fe9760 failure and corrected7a91d127 candidate qualification are
[history](releases/2026-11-26-control-ha-owner-all-writer.md); installed runtime is now12/12 each.
Full OWNER/all-writer closure and the common interval remain incomplete within this same NEXT.
Original192343eb installation/EROFS rollback and source-only b7f4cbd2 states are
[historical evidence](releases/2026-11-26-control-ha-owner-all-writer.md), not the installed baseline.
Use only read-only observer8b9355db; never replay an old completed Resume.run as a health check.
Историческая квалификация25–26November: user inventory gate отказал UNSETTLED_OPERATION/3 unchanged markers;
probe local drain PASS/0. Fresh admission-only CLI refusal75 подтверждён для обоих;
manual paths без unit environment и Docker-side completion не считаются закрытыми.
Нужен сохранённый stopped/external-dispatch proof, не удаление UNKNOWN.
[Принятый компонент и ограничения](releases/2026-11-26-control-ha-stopped-support.md).

Joker назначен HA signer/хранителем независимого реестра pins/floors; ciphertext destination
NL2 `/opt/apps/family_connect/ha-recovery/`. Эти решения не открываются повторно и не
утверждают ещё не созданный checkpoint. KeePassXC известен; в истории Family-Connect.kdbx.
Уточняются только фактическая внешняя копия и восстановление доступа без ноутбука, без чтения секретов.
Допустимая custody не ограничена USB; каталог на OWNER сам по себе не независим.
Ключ HA не создан; off-origin custody не подтверждена. Это не блокирует engineering.
[Текущий all-writer checkpoint](releases/2026-11-26-control-ha-owner-all-writer.md).

Isolated replication PASS; остальные три прежних HA-02 критерия partial:
current inputs/trust/journal, installed all-writer coherent capture, independent full recovery.
WORKERS_REMAIN UNPROVEN с прежними evidence. HA-03 не начат; onboarding остаётся OPEN.

## 26 November component/resume observations — history only

Ниже сохранены прежние observation pins, не действующие разрешения или дополнительные NEXT.

**CONTROL-HA-20261123 / HA-02 — IN_PROGRESS; продолжение после обрыва26 ноября.**
**Тогдашний NEXT (история):** один актуальный coherent encrypted capture RU/NL1/NL2/OWNER, независимый reader
точных bytes/полноты/связей и штатное возобновление всех участников; после принятия — полный
isolated machine-loss restore с current/post-ACK/stale-state проверкой. Инвентаризация промежуточна.
18:52UTC: actual stopped-support component e4eace1a… independently verified,86 entries/494713 bytes,
16 original/current markers. Closed interval18:46:52.496839–18:46:53.730133UTC, UNKNOWN не закрыт.
Linked resume source2f4f83dd: support PID1051719/new authority04fb7553…/generation0b21197a…,
NL1 PID3705 unchanged, IPC/data/cursor4/jobs0/history preserved. Normal notifications18:50:15–16UTC
success/0, timer restored; own EX locks absent.4 exact-SHA CI/native342 PASS/0 skips.
Первый post-exit UNSAFE_CONTROL_FILE retained; same-operation reconciliation без нового signal.
Это sensitive local component, НЕ full/encrypted kit. Common OWNER gate/manual/direct-ORM paths
остаются открыты: свежий GET-only source census2/10 matches в каждом console/publisher.
Предыдущая принятая предпосылка и её evidence:
Непосредственная предпосылка выполнена16:57UTC: support PID757814 active/running с новой authority,
notifications oneshot success/0, timer enabled/active/waiting. Root-readback в той же аутентифицированной
PTY доказал старую boot authority и отсутствующий IPC. Source14d4dfad:9 exact-SHA CI PASS,
native323/0 skips; actual-root OWNER/NL1 synthetic qualification PASS. Сохранены60 root records,
21 records/12 сообщений, cursor4/jobs0 и UNKNOWN. Повтор recovery idempotent, без нового PID.
Controller source-pin refusal и post-effect response refusal reconciled по staged endpoint и свежему
readback без изменения authority/markers; follow-up исправляет путь helper и publication race.
Source0e4e85b5:7 exact-SHA CI PASS/native331 PASS/0 skips;370 files на OWNER/NL1 совпали.
Working operation остаётся14d4dfad; corrected tools и repeatable boot/resume runbook — для новой операции.
[Incident evidence и recovery gate](releases/2026-11-26-control-ha-owner-boot-resume.md).
Новая linked generation98aaff11… действительна; старые reservation/UNKNOWN не удалены.
Archive621009b8 неизменён; NL1 PID3705,
лимиты100%/768MiB, свежий independent observe OPEN_LOCAL_ONLY/work0/capture=false.
Свежий census16:35UTC и post-resume OWNER сверяют4 RU schema,32/9/5 remote units и11 OWNER units;
в OWNER common gate не установлен, match2/10 source/container. Manual/direct ORM/all-writer
и общий интервал ещё не доказаны. Реальный100ms support local-store barrier даёт DRAIN_TIMEOUT
с evidence, без рестарта/оставленной блокировки; remote pause его не заменяет.
Private preparation24 files проверена отдельно, не является полным зашифрованным комплектом.
26 ноября владелец назначил Joker HA signer/хранителем independent pins/floors и выбрал
NL2 `/opt/apps/family_connect/ha-recovery/` для ciphertext. Назначение не утверждает checkpoint.
Parent root0700/37.5GB free, история сохранена. Внешнего носителя не обнаружено: только
внутренний Micron2300 NVMe. Не хватает выбора/подключения конкретного внешнего носителя
для ключей/реестра/backup access; HA key ещё не создан. Это не блокирует engineering.
Stopped-support capture отдельно квалифицирован и выполнен:11 native synthetic checks/0 skips,
pre-stop markers/current UNKNOWN сохраняются, clean exit+remote reclosure+exclusive locks,
отдельный exact-byte reader, partial copy/SIGKILL/retry и linked forward resume с queue.
Обычный Gate.drain не ослаблен; повтор live drain не выполнялся. Root FD census не является
ограждением будущих privileged/manual writers.373 tool files сверены на OWNER/NL1;
working linked resume2f4f83dd принят в своём scope, но не заменяет all-writer coverage.
[Контракт и текущие ограничения](releases/2026-11-26-control-ha-stopped-support.md).
Private custody manifest44 references и точный allocation request проверены отдельным reader,
включая28 nested recovery records; предложены два раздельных offline media, выбор/transfer не выполнены.
[Точные препятствия, scope, custody proposal, rollback и tests](releases/2026-11-26-control-ha-coherent-resume.md).
Принятый support handoff не переоткрывается как незавершённый компонент; новый restart refusal
разобран и восстановлен отдельно. WORKERS_REMAIN UNPROVEN. Isolated replication PASS; три прежних HA-02
критерия partial. HA-03 не начат, FLEET-PRODUCTION-ONBOARDING-1 остаётся обязательным OPEN итогом.

## Accepted support checkpoint — history, not another NEXT

**CONTROL-HA-20261123 / HA-02 — coupled support result ACCEPTED at01:29UTC.**
На26 November01:29UTC завершены общий resumable handoff, применимый CI на точном source SHA
`57c19b1ccc5f97b650ed1e2382c40286bec7c950`, actual-root OWNER/NL1 qualification и рабочая установка/readback.
Старый OWNER2022541: exit0/workers0, три complete/non-atomic census. Candidate v2 621009b8 установлен,
PID3790078; NL1 PID3705 без рестарта, persistent closed-on-restart guard. Reservation/witness/open
подтверждены независимо. Capture=false;7UNKNOWN,21 records и notification cursor4 сохранены.
Terminal78 не выдаёт witness/open/capture/candidate и не запускает старый writer повторно.
Reclosure/drain/invalidation до code-only recovery, потеря ответа/контроллера и рестарты квалифицированы;
непустая очередь паузы проверена синтетически, реальная очередь пуста. Рабочий rollback не выполнялся.
[Точные CI, установка, retained failures и безопасный recovery](releases/2026-11-26-control-ha-joint-support.md).

**Один актуальный следующий результат:** доказанная готовность актуальных inputs и всех installed/manual/
OWNER writers к coherent capture в существующем HA-02, с независимыми trust/custody/authorization/journal
доказательствами и явным сохранением UNKNOWN до допустимого разрешения. Это следующая работа,
не начатая автоматически после support migration; capture permit пока запрещён.
Три прежних критерия остаются partial: (1) актуальные inputs и независимое доверие/полномочия/журнал;
(2) installed schemas, все writers и coherent capture; (3) independent machine-loss custody и полный
current-state post-ACK recovery. Isolated replication PASS. HA-03, DB cutover и data rollback не разрешаются
этим checkpoint. FLEET-PRODUCTION-ONBOARDING-1 отдельно OPEN: VPS → IP/access/roles → штатный ввод →
проверенный активный узел. Исторические разделы ниже не являются дополнительными NEXT.

Feature docs checkpoint `ede03b9f4f27a38747fad42ef412515850b22575` pushed/verified; installed and CI source57c19b1c; main remains documentation-only.

## Previous selected-result checkpoint — history

**CONTROL-HA-20261123 / HA-02 — one selected result, IN_PROGRESS.**
Finish and install the coupled resumable OWNER ↔ NL1 handoff/reclosure/recovery after applicable
exact-SHA CI and actual cross-host/root/service-UID qualification, then independently read back.
Include current closed/drained mailbox proof, old exit/candidate verification, authenticated
reservation-bound witness consumption, confirmed opening, selected-identity notification pause,
reclosure/drain/permit invalidation before code-only recovery. Preserve current data, UNKNOWN and others.
[Current combined evidence, CI failures and installation remainder](releases/2026-11-26-control-ha-joint-support.md).
v2 candidate621009b8:42 joint/native runtime PASS/0 skips, actual-root5 PASS; original v1/baseline retained.
Actual-root cross-host OWNER/NL1 joint synthetic procedure PASS at26 November00:07UTC (77.14s):
handoff/open, queue-preserving identity pause, mailbox restart, reclosure and current-data code-only recovery.
Working services remain unchanged; neither candidate is installed. Authorized NL1 manager reload only
clears a stale flag with exact loaded/configured equivalence, no process restart or configuration delta.
Original WORKERS_REMAIN cause stays unproven. Exactc4cc510f Linux-control PASS; native and Docker FAIL.
Controlled pre-exec startup authority and restrictive-root-umask fixture corrections are qualified locally.
Exact9a1a5509 native CI45726816731 PASS. Working NL1 read-only main-loop delay54.483s is independently
observed; bounded PID/start-bound wakeup and separated service-owned response directory pass controlled
tests and actual-root cross-host joint qualification (1 PASS78.50s), working services unchanged.
One remaining selected result: final exact-SHA applicable CI, guarded working installation and independent readback.
No reservation/legacy-controller bypass, HA-03, data restoration or paid-watch/deny relaxation.
Same three HA-02 criteria remain partial; isolated replication PASS. Onboarding remains separately open.

Feature `351f5e34277bb2e2929b36c282f036f0d86874c6` pushed/verified; main remains documentation-only.

## Сохранённые HA-02 checkpoint — история, не активные NEXT

**Предыдущий выбранный checkpoint, исторический.**
Завершить общий возобновляемый OWNER ↔ NL1 handoff/reclosure/recovery: независимый актуальный
closed/drained mailbox, старый OWNER exit и candidate, reservation-bound аутентифицированный witness,
подтверждённое открытие, pause выбранной support identity с сохранением очереди уведомлений,
reclosure/drain/инвалидирование старых разрешений до code-only recovery. Проверить потерю ответа,
смерть контроллера и рестарты mailbox/candidate; затем общий CI, разрешённая установка/readback.
Данные,7UNKNOWN и остальные клиенты сохраняются; reservation не удаляется и не обходится.
Featuref6c6171e опубликован/remote-SHA проверен. Shutdown/terminal исправления проверены, но
общий исполнитель и рабочая установка НЕ завершены. Новый314/GIL zero-skip workflow уже выполняет
native tests; незавершённые workflow не считаются PASS.
[Текущее evidence и CI](releases/2026-11-25-control-ha-support-stabilization.md).
Остаток без новых этапов: текущие inputs/trust, coherent all-writer capture, полное независимое
восстановление. Репликация PASS изолированно; onboarding requirement остаётся обязательным.


**CONTROL-HA-20261123 — historical checkpoint.**
25 November20:39UTC: OWNER witness/rollback reservation CHECKPOINT, feature595acebe pushed/remote-SHA
verified.57 distinct local and3 actual-root cases pass across scoped runs/0 skips; a failed native
WORKERS_REMAIN exit attempt is retained and not explained by the successful root retry.
[Source, proof boundary, exact checks and failure](releases/2026-11-24-control-ha-installed-recovery.md#owner-replacement-witness-and-retained-exit-refusal--25-november).
Independent OWNER quiescent/commit/persistence/clean exit/live-candidate evidence binds to a mailbox
ticket/plan/support identity. Shared-lock durable reservation prevents legacy rollback after issuance;
controller death, direct rollback races and restarted mailbox/candidate cannot silently reuse it.
No production opening or capture permit is issued. Next: diagnose the retained native exit refusal
with a thread/task census, then paired NL1 startup-unit/manifest/current-PID hold adoption, authenticated
witness transport/consumption with live mailbox drain verification, and combined reclosure/recovery.
Do not delete a reservation to make recovery pass. Then authorized OWNER activation/readback,
remaining writers, coherent capture and independent trust/custody/approval/full recovery. Same three
HA-02 gates partial, isolated replication PASS. Working OWNER prestate unchanged; NL1 observed
PID3705/0 restarts. Candidate9d7bf840 NOT installed, seven unknowns retained. No working injection/stop/
product write, RU/NL2/container/HA-03/version/onboarding operation or extra owner action now.

At the preceding startup/restart checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November20:12UTC: manifest-required restart fence COMPLETE IN ISOLATION; featurea39c74b9 pushed/
remote-SHA verified, no working installation.104 tests PASS/0 skips; actual NL1 fc-mailbox UID996/GID982
systemd crash/restart with authenticated native RNS keeps support closed, rejects the old root-owned
ticket, serves another sender and retains three rows. Publication waits for guard installation.
[Evidence and exact remaining boundary](releases/2026-11-24-control-ha-installed-recovery.md#mailbox-startup-and-restart-fence--25-november).
Next in the same settlement gate: paired NL1 startup-unit/manifest installation and current-PID hold
adoption, independent OWNER quiescent/exit/replacement-commit proof bound to the exact live mailbox
ticket, then combined controller/deployment failure recovery before authorized activation/readback.
Expected OWNER/plan hashes are not verified exit evidence; local qualification never authorizes working
activation/capture. Startup guards cannot be aborted away. NL1 PID3705/0 restarts/source/unit/process
pins unchanged; OWNER observed PID2022541/0 restarts. Candidate9d7bf840 unchanged/NOT installed.
Seven unknowns, remaining manual/OWNER writers, coherent capture and independent current trust/custody/
approval/full recovery remain. Same three HA-02 gates partial, isolated replication PASS. No new gate/
HA-03, working injection/stop/product write, RU/NL2/container/version change or extra owner action now.
Main remains navigation-only; the production unit and mounted-volume server CLI are not newly qualified.

At the preceding outcome-census checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November18:39UTC: actual read-only OWNER/NL1 outcome census COMPLETE as OBSERVED_UNFENCED,
not settlement/activation; feature5e898ad8 pushed and remote-SHA verified.12 messages/2 request
links,7 outgoing envelopes absent on NL1,0 extra sender rows/retained incoming raw ACKs. Local
status and stable snapshots do not prove old remote effects settled; historical unknowns retained.
[Actual paired evidence and26 native/observer checks](releases/2026-11-24-control-ha-installed-recovery.md#independent-support-outcome-census--25-november).
26 tests PASS/0 skips, including commit after sender disconnect/empty snapshot and indistinguishable
absence after native purge/expiry. Working OWNER PID2022541 and NL1 mailbox PID3705 retain0 restarts;
no injection/stop/replay/product write. Candidate9d7bf840 unchanged and NOT installed.
Next in the existing old-work gate: qualify independent NL1 support-scoped admission/drain for
delayed PUT and support-recipient purge callbacks, controller death/abort and unrelated-client
continuity, bound to OWNER quiescent generation/replacement commit. Empty spool, closed TCP,
local statuses or a SQLite lock are insufficient. Then authorized activation/readback, remaining
manual/OWNER coverage, coherent capture and independent current trust/custody/approval/full recovery.
Same three HA-02 gates partial; isolated replication PASS. GUI access works; no extra owner action
now, no RU/NL2/container operation, HA-03 or version change. Main remains navigation-only.

At the preceding replacement-supervisor checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November18:24UTC: independent support replacement/rollback supervisor COMPLETE IN ISOLATION at
feature76b32e35, ordinarily pushed/remote-SHA verified; not a working installation.16 user-systemd
plus2 actual-root/fc-support tests PASS/0 skips: crash/resume, real old exit0 with RemainAfterExit=no,
paired activation, native persistence beyond41s and rollback retaining new encrypted data.
[Mechanism, retained failed attempts and next gate](releases/2026-11-24-control-ha-installed-recovery.md#independent-support-replacement-supervisor--25-november).
Working PID2022541/19 sources/3 units/15 fields/interpreter digest/0 restarts unchanged;
candidate9d7bf840 unchanged and NOT installed. GUI access works; no additional owner input now.
Next: independently reconcile old support external outcomes and check fresh working prestate, then
authorized OWNER activation with the retained supervisor and installed UID/source/gate/sandbox
readback. Preserve uncertainty; do not substitute local exit0 or tests for external settlement/
capture approval. No repeat of the completed reversible probe or isolated kill-policy installation.
Remaining manual/OWNER coverage, coherent capture and independent current trust/custody/approval/
full recovery remain. Same three HA-02 gates partial, isolated replication PASS. No working
support/RU/NL/container operation, HA-03, version change or new ETA in this checkpoint.

At the preceding isolated-final-exit checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November17:52UTC: isolated irreversible old-support final-persistence/exit mechanism COMPLETE;
not an installed replacement supervisor. Implementation547f51ee/mergec92b735d pushed and remote verified;
parallel fleet requirements preserved without force/rebase.82 tests PASS/0 skips plus fc-support
systemd fixture: final write retained beyond41s, exit0/0 restarts/empty cgroup/fresh encrypted/native readback.
[Qualification, failures and exact remaining boundary](releases/2026-11-24-control-ha-installed-recovery.md#isolated-support-final-exit--25-november).
Working PID2022541/19 sources/3 units/15 fields/interpreter/0 restarts unchanged; candidate NOT installed.
GUI access works; no additional owner input currently required. Next: qualify resumable independent
replacement, preserve old uncertainty into the gate, observe actual exit/cgroup, pair source/kill policy,
verify startup and code/config-only rollback without data rewind. External settlement and installed
UID/source/gate/sandbox readback remain mandatory. Do not repeat the completed reversible live probe.
Then remaining manual/OWNER writer coverage, coherent capture and independent current-input trust/
custody/approval/full post-ACK recovery. Same three HA-02 gates partial; isolated replication PASS.
No working support/RU/NL/container operation, HA-03/version change or new ETA in this checkpoint.

At the preceding working reversible-pause checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November17:32UTC: working reversible application plus RNS idle boundary COMPLETE at feature1f339eb3,
pushed/remote-SHA verified; candidate NOT installed.120 tests PASS/0 skips plus actual fc-support
system fixture with native writer retained beyond41s/fresh readback. Working probe takes51.464s:
3 producers/1 inbound loop park and resume, same PID2022541/0 restarts/19 sources/3 units/15 fields/
interpreter digest. GUI authentication succeeds; no permanent access or sudoers change.
[Working result and remaining boundary](releases/2026-11-24-control-ha-installed-recovery.md#working-support-rns-quiescence--25-november).
No final exit persistence, stop, early wake of old sleep, cancellation or capture permission.
Next: qualify independently supervised irreversible commit from idle through final persistence/
fsync/store close, old-process exit/source-unit replacement and code/config-only rollback, keeping
current data and unresolved outcomes; independent external-work settlement before activation.
Do not repeat the completed reversible probe or deploy only a kill-policy change. Then installed
UID/source/gate/sandbox readback, remaining manual/OWNER coverage and coherent fleet capture.
Independent trust/custody/approval/full post-ACK recovery remain. Same three HA-02 gates partial;
isolated replication PASS. No RU/NL contact, container requalification, HA-03/version change or ETA.

At the preceding installed-shape candidate checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November: OWNER GUI sudo authentication and exact installed-shape support candidate qualification
COMPLETE at featurea2807348, pushed/remote-SHA verified.36 tests PASS/0 skips plus a separate actual
installed-UID/interpreter systemd fixture and fresh encrypted-store readback PASS. Working support
and the three OWNER containers remain unchanged at16:00UTC; support is not upgraded.
[Exact candidate, retained prestate and transition limits](releases/2026-11-24-control-ha-installed-recovery.md#authenticated-owner-support-candidate--25-november).
Technical privileged execution is available in the authenticated terminal with normal sudo expiry;
no renewed owner authorization is needed. Next: qualify old-support main-loop admission/drain and
independently supervised replacement/rollback, including Reticulum periodic/exit persistence closure.
Do not stop the old worker using its unsafe TERM/40s policy or install the kill policy alone.
Then installed/manual coverage and guarded OWNER integration, coherent fleet capture and independent
current-input trust/custody/combined recovery. Three HA-02 gates partial; isolated replication PASS.
No RU/NL contact, HA-03, public version change or new ETA in this candidate-only continuation.

At the preceding operator-CLI checkpoint:

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November: manual restricted/support/notices CLI source slice COMPLETE at171014ad, pushed and
remote-SHA verified. All17 actions honor configured admission.211 checks PASS/0 skips,89 new, including
native SQLite waits/process death, post-commit/rename/close uncertainty and isolated archives.
[Exact scope and remaining installation boundary](releases/2026-11-24-control-ha-installed-recovery.md#manual-operator-admission--25-november).
Do not equate this with installed manual-writer closure: no-option commands remain ungated,
effective CLI/forced-command/queue/source/UID bindings and remaining writer paths still need closure.
OWNER support and containers unchanged at15:39UTC. `sudo -n` still needs interactive authentication;
technical privileged execution, not renewed authorization, blocks guarded support activation.
Next: that transition/runtime closure, installed/manual coverage and guarded OWNER integration,
then coherent fleet capture and independent trust/custody/combined recovery. Three HA-02 gates
partial; isolated replication PASS. No RU/NL operation, HA-03, public version change or new ETA.

At the preceding support-lifecycle checkpoint:

**Owner publication request24 November COMPLETE.**
Safe pending files are checkpointed and both main histories merged;9aac6e16 is pushed and
remote-SHA verified12:06UTC.47 renewal tests and44-document/741-link checks pass. No force-push,
deployment or release; HA-02 implementation remains on its separately pushed feature branch.
Do not treat the former old-main divergence as an active blocker. Existing HA-02 scope below
remains selected; this publication task does not advance its acceptance gates.
[Reconciliation record](releases/2026-11-24-source-reconciliation.md).

**CONTROL-HA-20261123 — selected implementation IN_PROGRESS.**
25 November: support managed-worker/reader graceful-stop source slice COMPLETE at54d91ee3,
pushed/remote-SHA verified.106 focused tests PASS/0 skips, including actual systemd stop past
old31s/40s deadlines and encrypted-store readback. No working support deployment.
[Support qualification and precise access blocker](releases/2026-11-24-control-ha-installed-recovery.md#support-managed-worker-stop--25-november).
`sudo -n` currently requires interactive authentication on OWNER. Restore approved privileged
execution for exact installed-shape support activation with checked rollback; do not install
its kill policy alone or repeat the completed source slice. Exact runtime/background persistence,
manual writer closure, guarded OWNER integration and old external outcomes remain. Fleet capture,
independent trust/custody/approval and final recovery keep the same three HA-02 gates partial;
replication PASS in isolation. RU receiver activation remains complete; no HA-03 or new ETA.

At the preceding installed-receiver checkpoint:

25 November15:09UTC: paired RU receiver qualification/activation/independent readback COMPLETE.
Feature0394542a pushed and remote-SHA verified; source checkpoint05edd4be.88 focused checks
plus the final24-case controller rerun PASS/0 skips. Actual old PID43082 exits naturally; new
PID476518 is active on pinned58c5fde9, paired gate/graceful settings,0 restarts. Independent
400/503/400 and30s stability probes pass; original archive/15 unit files/legacy marker retained.
[Installed pair, independent deployment guard and data-preserving rollback](releases/2026-11-24-control-ha-installed-recovery.md#paired-ru-receiver-installed--25-november).
Do not reopen receiver qualification/activation as the NEXT task. Next bounded work is
support/manual and guarded OWNER integration plus old remote-effect reconciliation. Complete
fleet capture, independent custody/trust/approval and final current/post-ACK recovery remain
inside the same three partial HA-02 gates; replication PASS only in isolation. No HA-03,
automatic failover, client E2E or completion-date claim; no version/public artifact/NL change.

At the preceding legacy-bridge checkpoint:

25 November14:29UTC: native legacy drain bridge qualification COMPLETE; reversible RU probe
PASS. Featureae1b9e5c pushed/remote-SHA verified;64 focused tests PASS/0 skips,19 new.
[Main-thread admission/exit bridge, live evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#legacy-http-main-thread-bridge--25-november).
Confirmed probe resumes the same old PID/archive/unit,0 restarts. No stop/replacement; private
bridge/evidence staged only. Local handler completion does not attest historical external ACKs.
Next: qualify rollback-guarded paired archive/unit replacement, then activate using the tested
bridge instead of default TERM. Retain uncertainty and original serving prestate; no stale-data
rollback. Support/manual/OWNER integration, fleet coherent capture, independent custody/trust/
approval and full recovery remain in HA-02: replication PASS in isolation, three partial gates.
No measured finish date, HA-03 or automatic failover. Main remains navigation-only.

At the preceding installed-shape checkpoint:

25 November13:56UTC: installed-shape source qualification COMPLETE; featuref9520616 pushed and
remote-SHA verified. Pinned overlay changes6 members/adds2/removes0, preserving38 other entries;
no canonical adapter/schema migration.171 focused PASS/0 skips; identical129 archive-bound
legacy cases pass on both baseline and candidate, with native publication/child uncertainty and
actual user-systemd graceful-stop coverage.
[Closed delta, tests and rollback](releases/2026-11-24-control-ha-installed-recovery.md#installed-shape-receiver-candidate--25-november).
No deployment: RU still runs the same old ungated PID/archive with control-group TERM/90s.
Next: close legacy admission and independently settle old receiver handlers/children before
paired archive/unit activation. An empty new gate or thread count is not old-work settlement.
Remaining support/manual coverage and guarded OWNER integration precede complete fleet capture,
independent custody/trust/approval and final recovery. Replication PASS in isolated rehearsal;
the same three gates partial. HA-02 remains selected, no HA-03 or automatic failover.

At the preceding HTTP-lifecycle checkpoint:

25 November13:34UTC: featuread39881b is pushed/remote-SHA verified. Receiving HTTP graceful
stop closes admission, joins requests/retention and preserves admitted children under paired
systemd settings.269 focused tests PASS/0 skips,12 new, including actual user-systemd stop.
[Installed RU boundary, source qualification and rollback](releases/2026-11-24-control-ha-installed-recovery.md#receiving-http-drain--25-november).
Read-only RU inspection confirms an old ungated daemon-threaded archive and control-group TERM
policy; no restart performed. Full candidate changes21 Python members/adds3/removes1, so it
cannot be installed as a one-file hotfix. Follow-up installed PID/archive/health unchanged.
Next: qualify the installed-shape delta and independently settle old receiver work after closing
legacy admission; remaining support/manual coverage and guarded OWNER startup/abort integration.
Fleet, coherent capture, custody/trust/approval and final recovery remain in HA-02: replication
PASS in isolation, the same three gates partial. No HA-03, automatic failover or version change.

At the preceding receiving-export checkpoint:

25 November13:14UTC: featureabdce540 is pushed/remote-SHA verified. Receiving-export source
now preserves pending on caught partial-file failures and durably writes both feeds from one
SQLite snapshot/time.146 focused tests PASS/0 skips,18 new; native HTTP success/error/lost ACK,
receiver process death and isolated closed-package export covered. Candidate not installed.
[Reproduced bug, validation and rollback](releases/2026-11-24-control-ha-installed-recovery.md#receiving-notice-export--25-november).
No remote changes or main implementation merge; working OWNER healthy with0 restarts.
Next: qualify/adopt the receiver fix with independent old-work settlement and support/manual
coverage, then gate/runtime attestation and guarded startup/abort. New source cannot retroactively
fence old handlers. Fleet participation, coherent capture, independent custody/trust/approval and
final recovery stay in HA-02: replication PASS, same three gates partial; no HA-03 or new ETA.

At the preceding publication-database checkpoint:
25 November12:31UTC: featureb7930ba4 is pushed/remote-SHA verified. The short publication
PostgreSQL boundary is qualified and works with both existing admission guards.226 focused
tests PASS/0 skips,49 new; native late COMMIT and independent server expiry after controller
SIGSTOP/SIGKILL covered. Working ROLLBACK acknowledged; original console/publisher/PostgreSQL
healthy,0 restarts, six helpers absent and both collector timers active. No permanent install.
[Result, first abort reconciliation and rollback](releases/2026-11-24-control-ha-installed-recovery.md#publication-database-boundary--25-november).
This completes the short DB-boundary component, not external publication/support/manual
settlement. Next is that external gap, then actual gate/runtime attestation and guarded startup/
abort with already qualified ingress/dispatcher/stopped replacement. Remaining fleet writers,
coherent capture, independent custody/trust/approval and combined current recovery stay in
HA-02. Replication PASS; three gates partial, no HA-03 or new ETA. Main stays navigation-only.

At the preceding console-ingress checkpoint:
25 November11:58UTC: feature720a1a94 is pushed/remote-SHA verified. Working console TCP
admission/restore qualified: kernel-expiring scoped rule,175 focused tests/0 skips,63 new and
four native failure/rollback cases. Both OWNER roles healthy with original configuration/runtime
and0 restarts, both collector timers active; no persistent install or main implementation change.
[Result and rollback](releases/2026-11-24-control-ha-installed-recovery.md#console-tcp-admission--25-november).
Console admission, publisher dispatcher hold and stopped replacement are completed components.
Next is independent settlement of publication/support/manual effects, then real gate/runtime
attestation and guarded startup/abort. Remaining fleet writers, coherent capture, independent
custody/approval and final current recovery remain. Replication PASS; same three partial HA-02
gates, no HA-03/cutover or new ETA. Closed TCP/process exit is not settlement or capture permission.

At the preceding publisher-dispatcher checkpoint:
25 November07:49UTC: bounded publisher scheduler inhibition/resume is qualified on the working
runtime. Feature4597e672 is pushed/remote-SHA verified:159 tests/0 skips,47 new,4 native Docker
cases. A one-second working hold resumes with unchanged healthy containers; no child workload
is stopped, no image/config installation or container restart. Main remains navigation-only.
[Working evidence and failure boundary](releases/2026-11-24-control-ha-installed-recovery.md#publisher-dispatcher-hold--25-november).
Publisher dispatch inhibition and the prior stopped replacement/revert component are complete;
do not repeat them as new acceptance gates. Next is console ingress closure and independent
publication/support/manual completion, then actual gate/runtime/startup/abort integration.
Remaining fleet participation, coherent capture, independent custody/approval and final recovery
retain the same three partial gates; replication PASS. A dispatcher pause is not settlement,
and process death/empty queues do not authorize replacement. No HA-03 cutover, new stage or ETA.

At the preceding working-collector checkpoint:
25 November: owner authorizes selected HA-02 participant installation and bounded operational
work with rollback, superseding previous NL read-only scope. No HA-03 cutover or unsafe bypass.
Featurea1452aa1 is pushed/remote-SHA verified: both workstation collectors installed01:00UTC,
real cycles succeed with0 pending markers, original timers restored. Probe source stays in its
own capsule; original runtime/config/state base and main source preserved. First-attempt actual
rollback verified;68 source checks,6 filesystem fault/revert and5 isolated rollback cases PASS.
[Installed/rollback record](releases/2026-11-24-control-ha-installed-recovery.md#working-collector-installation--25-november).
Console namespace read access is observed from inside its existing unprivileged container.
Installed joint guardian integration at01:12UTC also passes: real running identities/runtime/
gates,120.511ms joint hold, both CLIs refused75, clean guardian exit and original timers restored.
Next: controlled OWNER drain/replacement/revert over retained effective configs; independently
settle old publication/support/manual work before stopping writers, never use default Compose
seeding or force-kill as settlement. Then remaining RU/NL/manual/transport participation, actual
coherent capture, independent signer/pin/floor custody and approval, final recovery. Replication
PASS; same3 gates partial. Do not repeat completed collector implementation as a new gate.

At the preceding signing checkpoint:
Feature67d39095 is pushed/remote-SHA verified. Existing current-input trust gate now has an
offline owner review/sign/verify CLI: independent request/public-key pins, external replay floor,
fresh validity, explicit offline scope and private-file rules. Wire format/full verifier unchanged;
231 tests PASS/0 skips,73 new signing cases, native CLI/full-verifier compatibility PASS.
[Workflow and scope](releases/2026-11-24-control-ha-installed-recovery.md#offline-owner-signing--25-november-workflow).
No real key created/read/enrolled, actual checkpoint signed, working OWNER/RU/NL service/config,
image or version change. The signing-tool code gap is closed, not actual independent approval.
Real signer/pin/floor custody and approval of a fresh coherent checkpoint remain unperformed.
Next also retains independent candidate/config/runtime acceptance and authorized actual OWNER
gate/guardian setup, existing-work settlement, RU/NL/manual/transport participation, coherent
capture and final independent recovery. Console namespace access remains unqualified; no
privilege bypass. Prior publication/overlay/cross-mount checks remain accepted, not repeat gates.
The private configuration
proposal remains uninstalled; no production gate paths created. Workstation packages remain uninstalled;
preserve original source/data roots and known-hosts argv. Direct ORM/DB/SSH/Docker bypasses
remain outside admission. Do not repeat completed overlay/cross-mount/config/build/collector/NL2 slices as
gates. Working-NL changes remain outside permission.
A host-wide daemon-reload may run generators/rebuild dependencies; it is not a per-service or
authorized read-only NL diagnostic. Its disposition still belongs to the exact activation scope.
Existing schema3 veto stays strict. No changes to working services, emergency stop, paid-watch,
recovery access or versions. Replication PASS; the same three gates partial, no new stage/ETA.
Installed admission and legacy inventory/package/announcement limits are not silently cleared.
Do not repeat AWG owned-child cleanup, environment/hook checks, reader cleanup, support admission, cache/runtime census,
source-chain/lock stand, SSH census or wrapper bridge as new acceptance work. Original four
acceptance gates are fixed; prior1–2/2–4 day estimates are withdrawn, not a rolling deadline.
Never delete transaction journals or chmod/reload working services merely to make checks pass.
Fixed cat routes are not Python receivers; no blind replacement/root-key removal.
Loaded-daemon policy and independent exact runtime/source/gate approval remain prerequisites.
Exact-command OWNER activation/revert already passes on disposable state; its post-upgrade
PG/SQLite writes and unknown markers survive rollback. Images5ce82415/50de6f25 remain the last
observed installed images without gates; candidatesb62e6693/2162635c and the normal prepared
image4392d4b7 are local, not approved or installed. Independently approve images and exact live
gate/config/mount bindings before any working-container replacement. No silent deployment or
repeat of the completed OWNER stand.
Do not widen0700/0600, change product/token ownership or treat a local receipt as approval.
Direct ORM/programmatic commands and actual installed support/transport bindings remain coverage gaps.
Do not reimplement completed timer/payment/renewal/OWNER/receiver source
slices or repeat inventory/NL2 recovery. Keep paid-watch running; current NL scope is not working-service deployment
permission. Independent current approval, coherent capture, off-laptop key/access custody
and final combined recovery remain the same three partial HA-02 gates; replication PASS,
no new lettered stage, HA-03 or cutover.
[Implementation and next boundary](releases/2026-11-24-control-ha-installed-recovery.md#mailbox-reader-cleanup--native-local-proof).

Owner-confirmed NL2 isolated retained-state recovery PASS14:12UTC, final cleanup/service
checks PASS14:20UTC; source/reporte353ff85 pushed and verified. Wrong-key refusal,50 focused
tests and encrypted off-machine custody pass without package installation or working-service
changes. Practical NL2 host/tool availability is no longer pending; do not repeat it.
Next critical path: coherent all-writer/in-flight capture and independent current approval.
Remaining full-recovery scope: independent off-laptop key/access custody and final combined
OWNER-PG/post-ACK/stale-copy recovery from that coherent point. Same three partial blocks;
replication PASS, no HA-03/cutover. Do not ask again for the confirmed NL1/NL2 host scope.
[Evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-nl2-recovery--1412utc).

Current source/reportbcb005a1 is pushed/remote-SHA verified; actual cold execution from8acc6bd2
passes12:31:38UTC.419 committed source files/28 offline wheels support native retained
canonical, three-node, worker and mailbox checks without original source/venv/network/Docker.
Changed kit/custody pins refuse;242 tests PASS,0 skips. Do not repeat this completed tooling/
Python-dependency availability check as pending. Remaining: actual approval-authority workflow,
coherent all-writer/in-flight capture, independent off-laptop key/access custody
and final combined post-ACK/stale-copy readback. Same three partial HA-02 blocks; replication
PASS, no HA-03..05, cutover or version change.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-cold-recovery-source-and-dependencies).
Earlier source2ea128af is pushed/remote-SHA verified. Actual OWNER image cold bootstrap passes
11:43UTC from encrypted custody without Docker, registry, working source or original volumes.
Three native runtime probes and independent authenticated readback pass;71 tests,0 skips.
Original containers unchanged; owned processes stopped. Do not repeat retained OWNER image
availability as pending. Recovery-host/fleet dependency coverage and independent custody,
coherent all-writer/dispatcher capture, actual approval workflow and final combined recovery
remain in the same three partial HA-02 blocks. Replication PASS; no HA-03 or live cutover.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-owner-image-cold-bootstrap).
Earlier source7b2fd1e1 is pushed/remote-SHA verified. Actual canonical/OWNER/legacy integration
passes11:10UTC:69 devices/4 paid events,39-table post-ACK restore and pre-ACK refusal;
103 real-PG tests,0 skips. Production untouched; synthetic/legacy identities stay separate.
Do not repeat this completed panel-projection integration as pending or treat it as every
OWNER writer. Three fixed acceptance blocks remain partial: actual independent trust,
coherent all-writer/in-flight dispatcher capture and complete machine-loss/final recovery.
Replication is PASS; no HA-03..05 or cutover. Remaining source/image dependencies and
the final coherent independently approved recovery remain inside the selected HA-02 scope.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-canonicalownerlegacy-integration).
Earlier source0ea7dbd5 is pushed/remote-SHA verified. Actual canonical/three-node integration
passes09:57UTC:207 decisions/82 peers, fresh PG parity, lab revocation recovery and stale/old
allow refusal;109 real-PG tests,0 skips. Production untouched. Next selected work remains
worker/OWNER joint integration, coherent all-writer/in-flight dispatcher capture, machine-loss
source/image custody and independently approved trust. No HA-03..05 or cutover.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-canonicalthree-node-integration).
Earlier source475e260b is pushed/remote-SHA verified. Actual610-row native canonical import
and49-table PG crash/fresh/new-ACK/stale recovery pass;249 focused real-PG tests without skips.
The66 mapped/3 new alias shape is supported without weakening the old adapter or regenerating
history. Next inside HA-02: joint receiver/worker/OWNER integration, coherent canonical/
all-writer/dispatcher capture, source/image custody and independent forward trust. No HA-03..05.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-native-canonical-pg-recovery).
Earlier source699ac9b1 is pushed/remote-SHA verified. OWNER runtime/synthetic capture and
native readback now PASS:20 files,9 tables/223 rows,24.374ms barrier,140 alias resolutions,
3 paid expiry denials;76 focused tests PASS. Existing3 containers unchanged, no dispatch,
default startup/migration, original volume mount or release/version change. Next inside
HA-02: native composite integration, coherent PG/synthetic/canonical/all-writer/dispatcher
capture and independently approved trust. No HA-03..05 or cutover selected.
[Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-owner-runtime-recovery).
Earlier source37230214 is pushed/remote-SHA verified. Actual legacy-worker DB/queue/persisted
intent is restored:19 files,13 tables/58 rows;41.191ms bounded barrier and native replay/
retry/restart/expiry checks, without Docker dispatch.206 combined tests PASS. OWNER runtime
preflight identifies exact configuration/HMAC/aliases/token plus a separate synthetic SQLite
store (9 tables/223 rows), not covered by its already restored PG database. That bounded
OWNER capture/native readback is now complete above, leaving native composite integration,
coherent all-writer/dispatcher capture and independent forward trust. No HA-03..05 or live
cutover. [Current evidence](releases/2026-11-24-control-ha-installed-recovery.md#actual-worker-and-owner-runtime-census).
Earlier source1d014f71 is pushed/remote-SHA verified. Actual node-local allocator/receiver
and mailbox custody/readback now pass:33 files,82 peer allocations,207 cached decisions,
mailbox sequence456216. Native lease/deny/replay/expiry checks and146 focused tests PASS;
no service start/stop, production restore or version change. Local barriers5.020–40.119ms.
At that point remaining work included legacy-worker and OWNER runtime/configuration custody, native composite import,
complete writer/dispatcher coherence and independent forward trust. Worker census identifies
13 tables/58 rows only; worker recovery now passes above, not an in-flight execution fence. Do not repeat
completed node/mailbox slices or start HA-03..05. [Evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-node-and-mailbox-authority).
Earlier source246e160b is pushed/remote-SHA verified. Actual three-node file custody/readback
passes8,731 files and key/profile/source/history checks, with unchanged observations around
the52.099ms SQLite point (34 tables/610 rows). Separate OWNER DB native restore passes
37 retained-data tables/1,907,455 rows plus3 consent floors, without metadata observations.
All owned lab resources are removed;108 focused source checks PASS. No live backend change.
At that earlier checkpoint, receiver/allocator/mailbox custody was pending; the08:10/08:18
results above close those local slices, not the remaining joint HA-02 gates.
Do not repeat completed DB/file slices as pending gates; HA-02 is not complete.
Earlier sourcee90f8f15 is pushed/remote-SHA verified. Owner explicitly authorized bounded
capture; the earlier permission-pending statements below are superseded. Actual04:58UTC
v2 capture/restore passes:61.694ms four-store lock barrier,34 tables/609 rows, metadata
consent/replay floors without observation payloads;79 tests PASS. No service stop/cutover.
Continue existing external authority/history/receiver/mailbox/legacy-worker and OWNER-panel
writer/coherent-capture/full-recovery gates; do not repeat the same permission question,
claim full stage2 completion or start HA-03..05. Removed ephemeral raw images are not
retained rollback state. The current encrypted v2 custody stays private outside Git.
Latest owner request24 November selects **completion of all HA-02**, not only the
journal slice. Current sourceafe4812e is pushed/remote-SHA verified in the metadata
worktree, not deployed. The encrypted handoff profile now reaches the signed portable
forward archive and source-removed fresh-process49-table PG restore:555 tests /0 skips,
native crash/current restore and stale-copy refusal PASS. Actual-current custody/live
barrier/full production recovery remain unqualified. Earlier source results follow.
Isolated strict replication gate PASS; handoff-preserving import/recovery now covers49
PG tables.199 import/census tests and28 guards /0 skips plus full crash/independent DB
restore/stale-copy refusal and extended Patroni fault run PASS. Read-only source census
recognizes34 installed application tables; all32/9/5 fleet unit observations and OWNER
panel containers are recorded.39 current census checks PASS /0 skips. Earlier9034163d's
905 repository contracts/two44-table replication runs remain their own historical evidence.
Remaining selected criteria: actual-current authorization/history custody; installed
schemas/all writers/coherent capture; independent complete recovery. Next: remaining
writer/queue/system-account coverage and bounded barrier design, real forward-checkpoint
approval/custody, full recoverable inputs. No service stops or production cutover implied.
Bounded additional account/system-cron and OWNER queue readback is retained; not a fence.
An explicit live-scope decision is needed before crossing the prior development-only
no-service-stop/no-server-change boundary. HA-02 is not complete; approval alone does
not close the remaining technical capture/recovery gates.
HA-03..05 remain unselected. Earlier chronological checkpoints below retain historical
scope/results; their old journal-only selection/four-open-block counts are superseded.
[Current all-stage2 scope, evidence and rollback](releases/2026-11-24-control-ha-replication.md).
[Installed schema/retention/discovery continuation](releases/2026-11-24-control-ha-installed-recovery.md).
HA-01 isolated foundation COMPLETE in metadata branchbbc0a9fb. HA-02 IN_PROGRESS:
HA-02A enrollment qualified in9d1219d8; HA-02B paid/subscription contracts and
recovery qualified/pusheda62b5b2e.89 contracts /0 skips and366 regression/runner
checks /20 optional skips PASS. Stale pre-payment restore refused; current nine-table
lab restore retains acknowledged events/revoke/proof. No production cutover.
HA-02C membership contracts qualified/pushed0ed728f0:131 PASS /0 skips;389 broader
checks PASS /16 optional skips /4 historical-overlay failures reproduced on the
unchanged baseline. Missing ACK/DB failure retains node denies without partial payment.
HA-02D referral contracts/recovery qualified/pushed22caaf6c:181 contracts /0 skips,
379 consumer/runner checks /21 optional skips. Atomic proof/link, invitation/claim,
pool500/daily20, sponsor-bound replay and exact nine-table/18-row restore pass;
stale pre-claim restore refused. No production backend change or full recovery claim.
HA-02E Support ID transactions/recovery qualified/pushed ed6a664f:155 contracts /0
skips (66 support +40 enrollment +49 paid),443 regressions /21 optional skips and
expanded packaged operator smoke PASS. Current12-table/19-row synthetic restore
preserves proof/alias/observation/paid state; restricted rows are read-side fixtures.
At HA-02E, grant/audit/CRL/admission writers were still pending.
HA-02F grant/revoke/audit DB transactions qualified/pushed20129a67:176 contracts
/0 skips (70 admin,40 enrollment,66 support),264 regressions /4 optional Go skips.
Exact12-table/20-row restore retains revokes/revisions, pending audit/proofs and paid
state; stale backup refused. APPLIED ACK loss triggers fail-closed SQLite compensation.
PG FIELD/CRL file publication stays blocked; no production backend or CLI switch.
HA-02G issuance/readiness DB boundary qualified/pushed e8240e81:163 contracts /0 skips,
521 focused regressions /36 optional skips,121 isolated-root maintenance /3 snapshot skips.
Atomic proof/certificate/ACK, safe readback, paid/node/revoke binding and exact16-table/
36-row crash/restore pass. Issuer keys ephemeral/retained, not restored; no production
selector, replication/RPO0 or fencing. Artifact-dependent package gates remain open.
HA-02H chat/support sender boundary qualified/pushed9a1f7f44:114 contracts /0 skips,
238 regressions /23 explicit optional skips and18 final runner guards PASS. Sender
validation/enrollment is atomic; proof/identity/revoke/sequence and exact15-table/
29-row restore pass. PG mailbox/support-file publication refuses before I/O. Keys/
policy retained, not recovered; no production backend, replication or fencing.
HA-02I gateway routing/selection DB boundary qualified/pushedb5cb676b:111 contracts
/0 skips (71 routing +40 enrollment),327 regressions /26 explicit optional skips.
Depends on HA-02A transactions and accepted offline-signed schema2/schema3 catalogs.
Atomic assignment/event, payload-bound retries, concurrent moves, revoke, read-only
selection/status, append-only triggers and exact15-table/28-row crash/restore pass.
Stale restore refused; prior-host rollback uses a newer catalog sequence. Signed
files/identity keys retained, not recovered. No production backend or HA cutover.
HA-02J CRL sequence/immutable signed outbox qualified/pushed019aa578:128 real DB
contracts /0 skips (88 CRL +40 enrollment),285 regressions /20 optional skips.
Depends on HA-02A/F/G transaction/grant/issuance boundaries. Gate: concurrent bound
operations, immutable bytes, rollback/ACK loss, expiry and file-failure reconciliation
PASS. Exact19-table/22-row SIGKILL/restore preserves pending receipt0; stale backup
refused, exact-byte repair and forward sequence pass. Keys retained, not recovered;
local receipt is not a remote gateway ACK. No production backend or cutover selected.
HA-02K metadata/consent DB boundary qualified/pusheda72941d0:120 real DB contracts
/0 skips (80 metadata +40 enrollment),152 regressions /16 optional skips /2 historical
overlay fixture failures reproduced on unchanged36c23756. Depends on HA-02A and
metadata-v1 consent/retention contract. Gate: atomic proof/report, concurrent revoke,
retained consent/version floors, TTL/rate/capacity, rollback/ACK loss/backend failure
and exact12-table/26-row SIGKILL/restore PASS; stale pre-revoke backup refused.
Legacy separate SQLite files unchanged; cross-store import/collector wiring and
physical-erasure policy pending. No production backend or cutover selected.
HA-02L diagnostics DB boundary qualified/pushed6cd46c93:113 real DB contracts
/0 skips (73 diagnostics +40 enrollment),217 regressions /16 optional skips.
Depends on HA-02A proof transactions, HA-02E Support IDs and schema1 snapshot
retention/privacy. Gate: atomic proof/report, binding/isolation, concurrent
requests/revoke/prune, limits/read-only TTL, rollback/ACK loss/backend failure and
exact12-table/19-row SIGKILL/current restore PASS; stale pre-prune/revoke refused.
Live separate SQLite and HTTP/CLI/worker wiring unchanged. No persistent diagnostic
consent epoch/replay floor: fresh signed resubmission after expiry remains allowed.
Cross-store import and physical-erasure policy still pending; no backend selector.
HA-02M notice authority qualified/pushed864dca64:119 real DB contracts /0 skips
(79 notices +40 enrollment),118 regressions /16 optional skips,8 legacy CLI commands.
Depends on HA-02A and accepted publisher-role/v1/v2/edit contracts. Gate: atomic
proof/role/event/revision/history, concurrency/idempotency/order/quota/expiry,
rollback/ACK loss/backend failure and exact16-table/26-row SIGKILL/current restore
PASS. Stale pre-edit/revoke refused; restored history/revision guards pass. Legacy
SQLite remains live; canonical file export refused until HA-03 fencing. Stored is
not delivery; no new delegation API/backend selector/full import is qualified.
We remain at stage2 of5, not production HA; HA-03..05 are pending.
HA-02N source file/CLI inventory qualified/pushed7b8d8efa:123 focused tests /0 skips.
Depends on A–M and accepted profile/HMAC/catalog/receiver contracts. Gate: traced
callers, authority/derived classification, private recovery inputs/freeze boundary,
five new synthetic alias/allocator checks PASS. Not a live writer census or importer.
HA-02O laboratory shape import qualified/pushed5bb61ccb:111 contracts /0 skips,
97 regressions /0 skips. Depends on native A–M factories and N external-authority map.
Gate: four explicit lab schemas/30 tables, typed preflight/eight declared-reference
roles, atomic data/schema/receipt, exact retry or refusal, sequence reseed, three
paid projections and43-table/47-row SIGKILL/current restore PASS. Not deployed SQLite
adapters, semantic full-system migration or actual external-file recovery.
HA-02P application SQLite adapters/joint semantic fixture qualified/pushed867c6854:
165 import contracts,128 CRL contracts and98 focused checks, all /0 skips. Depends
on A–O native storage and external-authority map. Gate: exact current-code schema
variant,29 source tables, immutable signed-CRL import anchor, semantic operations
after restore and44-table/82-row import →87-row current recovery PASS. Unknown
schemas fail closed; no live installed-schema census/full external recovery.
HA-02Q encrypted bundle/partial external recovery qualified/pushedd9ec4983:
154 bundle/adapter/enrollment contracts,165 parent import contracts and31 runner/
file guards PASS, all /0 skips. Depends on N external map and P application adapters.
Gate: versioned authenticated capsule, independent checkpoint/root, required roles,
artifact-bound import, issuer/referral consistency and source-directory removal
before reconstructed-authority crash/restore PASS (44 tables/82 then87 rows).
Four opaque external-role probes and byte-only non-issuer roles are not full DR;
key/checkpoint custody, live barrier and activation remain unqualified.
HA-02R five real external-role adapters qualified/pushed20698f66:161 contracts,
154 parent bundle regression contracts and90 consumers/runner checks PASS, all
/0 skips. Depends on N file map, P SQLite schemas and Q encrypted capsule.
Gate: captured-registry aliases/current HMAC, FIELD/grant, registered schema2
sender, signed routing and three node-local allocator schema/settings/high-water
bindings; adapter-bound receipt, source removal and44-table/82→87-row recovery PASS.
Actual alias/allocator consumers preserve history, IP/ID and deleted-ID floor.
Two opaque roles remain; no full DR, live identity/barrier or activation claim.
HA-02S receiver safety qualified/pushed05efe2db:170 contracts and53 native transport/
runner checks PASS /0 skips. Depends on N file map, P SQLite and Q/R bundle/roles.
Gate: all-three-node safety state, canonical decision/receipt bindings, mailbox
identity/config/member sequence, exact import/source removal/current/stale recovery
PASS. Native consumers preserve partial preparation/terminal denies and mailbox
floor; duplicates/reboots/expiry never renew paid leases. Clock/engine/root-SSH
conditions simulated; no live receiver activation/volume/ownership acceptance.
Broader routes64 PASS /1 unchanged fixture failure, reproduced separately.
HA-02T bounded maintenance preflight qualified/pushed8b04ef6c:187 mandatory real-PG
contracts,28 root and60 runner/transport checks PASS /0 skips. Depends on N source
inventory, P SQLite adapters and Q/R/S capsule/receiver checks. HMAC/config/path/
owner/floor/receipt checks, native root guards and44-table/82→87-row recovery PASS.
One canonical bounded operation/publisher contract per node, explicitly empty
separate renewal ledgers only.38 artifacts/no opaque probes in this pinned fixture,
not full maintenance recovery; unknown/missing/history/renewal variants refuse.
HA-02U separate online-renewal evidence checkpoint qualified/pushed9a9724a1:
162 final adapter/fault checks +97 native regressions PASS /0 skips, eight source
docs/1041 links checked. Depends on N caller inventory, T journal separation and
native online renewal contracts. Gate: all-three-node decision/plan/archive/receipt
binding, signatures/key/floors, private pending retention, lost-reply/cleanup and
abort/resume fault tests. One operation, simulated RPC/readers/barriers; no activation.
Same-evidence comparison is not resume authorization. T still refuses renewal ledgers.
HA-02V combined capsule qualified/pushedbce4df72; independent remote SHA verified.
Depends on Q/R/S/T/U:44 encrypted artifacts, exact native five-table after-state
and issuer/CRL/directory binding; pending and weaker receipts refuse.
162 PG contracts /0 skips +186 focused checks /0 skips; source removal and
44-table/81→86-row crash/current-state recovery PASS, stale restore/old import refuse.
One completed operation plus one bounded journal per node, not full DR or host resume.
HA-02V retained-history extension qualified/pushedcd995994; remote SHA verified.
Native predecessor retention and explicit v2 capsule gate check all-three-node
history, ordered successors, historical expiry versus current authorization and
exact latest DB/issuer binding.207 PG contracts /0 skips +281 targeted regressions
/0 skips; three sequential operations and44-table/81→86-row recovery PASS.
Source-only, not installed-history migration or host resume.
HA-02V completed stopped variants qualified/pushed1322c714; remote SHA verified.
Three native completed modes (stopped, offline authority handoff, emergency rollforward)
bind45 capsule artifacts and both NL publications to issuer/current five-table state.
333 PG17.11 contracts /0 skips +191 focused checks /0 skips; all three source-removed
crash/current restores PASS,44 tables each,81→86/88→93 rows. Missing original approval
or handoff-envelope bytes are not reconstructed or replayed. No host activation/full DR.
HA-02V installed-shape inventory COMPLETE, sourcebea5ab07 ordinarily pushed/verified:
366/366/172 RU/NL1/NL2 ledger entries with matching service-bearing archives;15/6/5
shapes and3/3/2 fenced rollbacks.172 common operations agree on result, current
COMMITTED scheduled operation is shared.194 RU/NL1 entries are outside NL2; no
canonical coordinator history,365 RU entries without current/history-name counterpart,
five adjunct JSON files not accepted as history. Installed e9fd3175 manifests omit
online_history.py.26 focused tests /0 skips; no application writes or recovery acceptance.
HA-02V legacy-prefix custody contract COMPLETE IN ISOLATION, source0ec3e5c9 pushed
and remote-SHA verified. Four explicit local trees, opaque bytes/basic metadata and
unequal cohorts are authenticated without fabricated approval/history or execution.
Sanitized actual shapes with generated bytes:904 archives,8546 files/917 directories
survive source deletion;45 custody +26 inventory +12 selected envelope/parser tests
/0 skips PASS. No production backup/off-host custody rollout or live writer barrier.
SELECTED / IN_PROGRESS: semantic validation of the actual installed completed scheduled/
service-bearing current operation, separately from opaque history. Gate: native current
operation/three-node receipts, original gate provenance, issuer/both publications/
five-table DB binding; refuse pending/unknown/stale input. Never replay approvals or
resume a host. Source174f525a pushed/remote-SHA verified: content-only audit now checks
native scheduled/service receipts and current bindings while preserving opaque history.
56 new /111 stopped /45 custody tests PASS;15 explicit PostgreSQL skips, no PG requalification.
Result always recovery BLOCKED: original approval/configuration provenance and actual
installed coherent capture remain open. Source1ecfda71 pushed/remote-SHA verified:
actual fleet observation now binds installed configs/unit order to the current operation,
observes active RU API/both NL bootstrap and matching issuer/material/publications.
Four DB projections match, but certificates advanced after renewal: three expired
baseline rows absent, one later-issued row present.112 focused tests /0 skips PASS.
Sourcecc4be524 pushed/remote-SHA verified:00:34:17–00:34:20UTC certificate-content
diagnostic confirms three expired removals/one signed addition, bound current
all_activated admission semantics and four unchanged DB projections.175 focused tests
/0 skips and six source docs/966 links PASS. Content compatibility is not consumed-proof,
paid-history or recovery authorization; strict five-table acceptance remains unchanged.
Source6eb4c2f3 pushed/remote-SHA verified: exact installed fcb31164 reconstruction
matches prior14-module e9fd3175 observations. Its native record does not retain original
approval/config, and seven selected retained artifacts do not establish that custody.
Bounded investigation complete, not an exhaustive search or journal PASS. Owner has
now approved forward-only development without server changes. Source38a3ac27 pushed/
remote-SHA verified: separate signed offline current-state contract and75 new tests,
independent request pin and sequence/CRL floors, exact current capsule/opaque history/
source/config/issuer/publication bindings. Native post-renewal issuance, source-removed
readback and isolated registry consumed/fresh-proof checks pass.251 selected tests PASS
/3 optional PostgreSQL skips; old equality/import implementations remain unchanged.
Follow-up sourceb105033d pushed/remote-SHA verified: both publication semantics now
checked offline against signed distinct gateway identities/delegations, native validity
at capture/verification, shared CA/family/minimum revision and independent sequence floors.
Mandatory gateway bindings tighten the unpublished contract, not a new phase or permit
to execute old archives. Caller map mutation cannot replace already pinned public bytes.
219 tests /0 skips (checkpoint86/publications77/current audit56); six docs/970 links PASS.
[Latest qualification and fixed stage2 remainder](releases/2026-11-24-control-ha-forward-publications.md).
Follow-up source77bc5a98 pushed/remote-SHA verified: exact saved renewal/config bytes
are mandatory for all three nodes; recomputed file/aggregate/config hashes and node/trust
bindings replace hash-only claims. Bounded local no-follow collection never executes
retained sources.329 tests /0 skips; six source docs/972 links PASS. Retained fcb31164
compatibility uses synthetic configs, not new host evidence. Controller config, API
binaries/dependencies, installed-process identity and coherent capture remain unqualified.
[Current source-custody contract and acceptance boundary](releases/2026-11-24-control-ha-forward-sources.md).
Follow-up source75ad8011 pushed/remote-SHA verified: all supported offline forward inputs
now fit one bounded encrypted archive, retaining both inner capsules and exact public/
source sidecars. External keys/trust/pins/time/floors remain mandatory; packing is not
approval and does not extend expiry. Fresh-process readback after source removal and
native portable recovery preserve exact bytes and consumed-proof refusal/fresh issuance.
261 tests PASS /2 old optional PostgreSQL skips;59 archive tests plus the added native
portable scenario run without skips. Six source docs/975 links and whitespace PASS.
No full restore/off-host/RPO0 qualification, extractor, host resume or production capture.
[Portable format, separate custody and rollback](releases/2026-11-24-control-ha-forward-archive.md).
Same selected task IN_PROGRESS: actual-current publication/source/capture bindings,
coherent capture and full recovery still open. Development decision is resolved, not
historical approval. No new signer, retroactive consent, old-row restore, production
capture/writer stop/deployment or automatic next block. No repeated provenance search.
[Implemented contract and exact remaining gates](releases/2026-11-24-control-ha-forward-checkpoint.md).
[Exact evidence and decision scope](releases/2026-11-24-control-ha-provenance-decision.md).
[Certificate-content evidence and remaining gate](releases/2026-11-24-control-ha-certificate-delta.md).
No speculative next variant, permissive flag or deployment is selected. Stage2 completion is
the joint PASS of four fixed blocks: journals (partial), schemas/writer barrier,
full off-host/current-state recovery and strict replication/RPO0 (other three open).
No calendar ETA is established; test/letter counts are not a completion percentage.
[Current installed evidence and next gate](releases/2026-11-24-control-ha-installed-current.md).
[Previous synthetic checkpoint and stage2 endpoint](releases/2026-11-24-control-ha-current-audit.md).
[Custody contract and gate](releases/2026-11-24-control-ha-legacy-custody.md).
[Observed inventory and gate](releases/2026-11-24-control-ha-installed-inventory.md).
Journal block remains partial; never infer empty journals,
reset unknowns or re-sign host bindings. This is not permission for live deployment.
Separately, installed-schema/live writer census and consistency barrier,
all-store import, PostgreSQL/Patroni strict replication and full
current-state recovery. Old SQLite is not safe after new writes; reverse
import is not implemented. Then HA-03 receiver-enforced
fencing (required for distributed CRL publication), HA-04 multi-endpoint API/clients,
HA-05 production shadow and guarded cutover.
Retain8/12/120s and offline signing. Do not promote this old main or copied SQLite.
All three serving-node ACKs remain mandatory; removing unavailable RU needs fencing.
New HA runtime package qualification is pending; do not weaken historical pins.
[Authoritative worktree, full plan and current receipt](releases/2026-11-23-control-ha.md).

**DEVICE-METADATA-NL-20261122 — selected follow-up COMPLETE / INSTALLED.**
Depends on the accepted metadata/HMAC2 runtime and22 November coverage audit.
The approved scope is both NL/AWG sources plus missing-data explanations, preserving
separate voluntary consent. Gates pass:69+92 relevant tests, exact three-file image,
fresh encrypted panel backup/isolated restore, protected old rows/configuration,
exercised file/image rollback, three normal source-`ok` imports and real owner UI at
1440/390px. NL2 city/ASN reaches the panel; NL1 physical-client sampling remains
unobserved, not a failed or invented acceptance. No desktop sender, TCP/MESH lookup,
consent change, client release, RU recovery or next queued task is selected.
Use the existing metadata worktree/branch for code; this main checkout is older and
divergent. [Implementation handoff and evidence](releases/2026-11-22-nl-geoip-rollout.md).

**DEVICE-METADATA-AUDIT-20261122 — selected read-only diagnosis COMPLETE.**
Compare live panel/canonical counts, collector freshness, consent/profile contract
and deployed GeoIP eligibility without changing consent or exporting raw IPs.
Evidence explains two OS profiles and zero locations: default-OFF Android-only
reporting plus RU/AWG-only geography, not an absent GeoIP database. Missing reports
do not prove users explicitly disabled collection. Potential follow-up: consent-
preserving NL/AWG enrichment, clear missing-data reasons, separately qualified
desktop/other-transport coverage. None is automatically selected or deployed.
[Current evidence and limits](releases/2026-11-22-device-metadata-audit.md).

**OPS-RU-NL-CHECK-20261122 — requested availability diagnosis COMPLETE; RU NOT_RECOVERED.**
Fresh direct unit/attempt evidence, signed configurations, panel and bounded AWG
activity counters distinguish RU transport failure from shared control and NL
availability. NL1 has observed live AWG traffic; NL2 has service/control checks only,
not new tunneled DNS/HTTPS acceptance. Preserve new04:20 TCP query exit1 evidence;
do not reuse the prior lock-timeout diagnosis. No fleet restart, recovery, migration
or software change is performed. RU restoration and initiating command-error cause
remain OPEN. [Scope and evidence](releases/2026-11-22-ru-outage-nl-check.md).

**OPS-RU-20261122 — selected evening recurrence recovery COMPLETE at server scope.**
Preserve the fresh lock-deadline receipt; pin runtime, back up/restore-test, fence and
drain only RU; restart unchanged bytes; verify exact sets, protected state and
process continuity. Gates PASS, with RU continuity still present after2.5hours.
Read-only lock sampling is complete without reproducing the8s contention; observed
watcher/reconciler lock ownership does not identify the historical holder. Separate
scheduled renewal commits normally; HTTP/NL MESH continuity is not claimed across
that maintenance. Public signed configurations and fresh panel checks PASS.
Permanent lock/deadline remediation and real owner-device traffic remain OPEN.
No queued implementation, timeout relaxation, automatic recovery or PR45 rollout
is selected by this recovery. [Evidence and boundaries](releases/2026-11-22-ru-lock-recovery.md).

**OPS-RU-20261121 — selected recurrence recovery COMPLETE at server scope.**
Preserve the new first failure, check live control/NL roles, take a fresh27-table
backup and isolated restore, fence/drain only RU, start unchanged runtime, then
verify exact sets/revisions, protected state, public configs and panel. Gates PASS.
Recorded trigger is a TCP query timeout, not the preceding incident's slow fsync;
do not attribute today's cause from yesterday's kernel trace. Current I/O pressure
supports further diagnosis, not a proven provider fault. Permanent prevention and
owner real-traffic confirmation remain OPEN; no automatic product work, PR45 rollout,
deadline relaxation, NL restart or scheduled auto-recovery is selected.
[Recovery, diagnostic timeout and stop path](releases/2026-11-21-ru-recovery.md).

**OPS-RU-20261120 — selected recovery COMPLETE at server-validation scope.**
Owner requests restoration and verification of impact on other gateways. Gates:
fresh failure/observer preservation; pinned runtime; fresh27-table backup and
isolated restore; RU-only fence/drain/PID0; unchanged-byte coordinated start;
exact actual/expected sets and revision freshness; shared HTTP/both-NL continuity;
public signed configurations and fresh panel readback. These checks PASS. Original
command map is restored; protected identities/terms/tables and timers remain intact.
Device reconnect/real tunneled traffic and permanent slow-fsync remediation remain
OPEN, not a full fleet acceptance. Retained observer now ties the initiating8.629s
fsync to ext4 writeback/journal waiting; provider/storage attribution remains unknown.
Do not automatically deploy PR45, change deadlines, restart NL or resume product work.
[Recovery evidence and operational stop path](releases/2026-11-20-ru-recovery.md).

**19 November — selected N185 rollback COMPLETE; outline revision REJECTED.**
The owner requests undo, not another refinement. Gate: preserve the rejected file,
restore the exact pre-outline checkpoint as the current file, reopen it and confirm
the revision marker is absent. File hashes and live Blender readback pass. Earlier
gold/end-rounding work remains; no further modelling or product task is selected.
[Rollback evidence](releases/2026-11-19-blender-outline-rollback.md).

**OPS-MESH-RU-20261118 recovery — OWNER-CONFIRMED, availability gate COMPLETE.** Unprepared
ownership cleanup, fresh normal renewal COMMITTED, current directories, both MESH
starts and shared HTTP restoration are complete without changing installed runtime.
RU and both Amsterdam signed configuration requests pass; original schedules are
restored and scheduled evaluation/sync succeed. Both Amsterdam public tests pass
independent auth/4HTTPS/3DNS/expected-egress checks. The owner's “все работает да”
closes the affected-device retry gate, without claiming a full device/transport
matrix. Initial registry-writer/fsync causes and the next future due rotation remain
open. No further server change, product task or observations-v1 deployment is
selected. [Recovery evidence](releases/2026-11-18-guarded-recovery.md).

**OPS-MESH-RU-20261118 — initial read-only diagnosis COMPLETE; historical entry.**
Recovery was not run during this initial phase; the separately authorized recovery
above supersedes its unexecuted gates. Fresh pinned observations establish renewal-driven
HTTP/both-NL fence17 November20:41 and separate RU fsync/deadline transport failure
18 November01:49. Panel/runtime mapping and timestamps agree; PR44 merge is not
deployment. No queued product task, restart or recovery is implicitly authorized.
Completion evidence: current units/timers/boot/runtime hashes, first-failure
invocation chronology, renewal ownership/material expiry and concrete guarded plan.
Initial recovery prerequisites were fresh RU backup/isolated restore, RU-only
fence/drain and coordinated unchanged-byte start; MESH additionally required a
qualified non-activating expired/unprepared completion, fresh crypto/directory,
terminal controller state and independent per-node traffic evidence.
Initial registry writer and device-level fsync cause remain UNKNOWN. No storage fix
or VPN acceptance PASS is claimed. [Report and explicit stop gates](releases/2026-11-18-mesh-ru-incident.md).

**18 November — selected N185 end curvature and fit, local visual checkpoint.**
Correct the overly flat front/rear plan silhouette and adjacent panel mismatches.
Dependencies: current gold facelift blend, existing local Blender/MCP and retained
Toyota references. Gate: shared corner sweep, fitted adjoining panels, inspected
front/rear/top/close views, paired-geometry/datum checks and rollback/save.
Local revision saved; owner likeness acceptance remains OPEN. No product task resumes.
[Evidence and remaining limits](releases/2026-11-18-blender-end-rounding.md).

**18 November — selected N185 headlamp correction, local visual checkpoint.**
The owner rejected the previous optics. Rebuild clear late-N185 headlamps and
corner lights from close references; verify symmetry, optical depth and panel fit
with rendered inspection, preserve rollback and save the editable revision.
Owner likeness acceptance remains OPEN; no product queue is resumed.
[Headlamp evidence and limits](releases/2026-11-18-blender-headlamps.md).

**18 November — selected N185 late-2001 exterior revision, local checkpoint complete.**
Requested headlights/bumpers, scoop hood, liftgate, gold paint, OEM five-spoke
wheels and two roof crossbars are implemented; the surfacing rollback is retained.
Front/rear details, orthographic and clay views are inspected. Exact likeness remains
OPEN for owner review, not an accepted engineering model. No Family Connect task
is resumed by this local Blender work.
[Facelift revision evidence](releases/2026-11-18-blender-2001-facelift.md).

**18 November — selected Blender N185 surfacing revision, local checkpoint.**
Address the owner's angular/uneven-body complaint by rebuilding the surfaces and
their joins, not adding detail over the rejected shell. Preserve rollback; check
colour, orthographic and clay renders. Owner likeness acceptance remains OPEN.
No Family Connect implementation or deployment gate advances.
[Surface revision evidence](releases/2026-11-18-blender-surfacing.md).

**17 November — selected Blender N185 rebuild, local reference checkpoint.**
Replace the rejected generic shell using N185-specific factory drawings and photos;
preserve the original draft, save an editable scene, inspect rendered views and
record measured anchors plus source uncertainty. Owner likeness acceptance remains
OPEN; do not label it an exact CAD replica. No Family Connect task is resumed.
[Evidence and remaining limits](releases/2026-11-17-blender-n185.md).

**17 November — selected local Blender integration DONE.** Gate: control the installed
GUI over local MCP, save a separate test scene, render it and inspect image readback.
All pass; a local skill, launcher and rollback instructions are installed. No Family
Connect implementation/release gate advances. Next Blender modeling task awaits the
owner's choice; do not resume the product queue automatically.
[Versions, limitations and rollback](releases/2026-11-17-local-blender-setup.md).

**15 November — selected local root-disk cleanup DONE.** Root readback:19GiB free,
89% used;18 containers remain running. No implementation/release gate advances.
Further `/mnt/data` cleanup is stopped. The separate37GiB NTFS volume remains
read-only pending Windows filesystem checking; no format, force mount or automatic
repair is authorized. [Receipt and boundaries](releases/2026-11-15-local-disk-maintenance.md).

**9 November — selected RU recovery complete at server-validation scope.**
Owner approved the previously proposed recovery. Exact accepted runtime retained;
RU-only fence removed, all three services stable, actual/expected sets and lease
renewal across120s pass, protected data unchanged. No NL deployment/client change,
watchdog relaxation or automatic recovery introduced. Physical RU AWG/TCP HTTPS
remains NOT_RUN; underlying slow-plan cause remains open. Do not automatically start
a new implementation task. [Receipt](releases/2026-11-09-ru-recovery.md).

**8 November — selected RU incident investigation: diagnosis complete, service NOT_RECOVERED.**
Read-only gate: preserve first failure, correlate watcher/engine chronology, check host
resources and distinguish known protective shutdown from unknown delay cause. Gate
met: plan9.368s/8s at21:02:26UTC, subsequent watchdog and both engine stops; recurring
watcher startup failures do not restore VPN. No deployment or engineering gate advanced.
Next only if selected: exact accepted RU stop/PID0/no-jobs/start recovery with retained
deny/cache, RU-only application fence and lease/readback/real-traffic verification;
separately qualify a root fix for the slow plan without weakening watchdog or leases.
[Current diagnosis and limits](releases/2026-11-08-ru-incident-diagnosis.md).

**7 November NL1 load diagnosis complete, read-only:** paid-watch polling overhead
and mailbox192MiB cgroup pressure explain substantial non-MESH load. No watcher,
memory/CPU limit, admission or deployment changes. Any optimization must preserve
revocation/lease enforcement and separately qualify mailbox sizing.
[Measurements](releases/2026-11-07-vpn-health.md#nl1-load-attribution).

**7 November20:04UTC MESH count complete:** journal-derived concurrent sessions
NL1=1/NL2=0, with fresh NL1 incoming heartbeat and stable process invocations.
No implementation/deployment or gate advancement; RU intent and NL1 load follow-up
remain separate. [Counting evidence](releases/2026-11-07-vpn-health.md#mesh-session-follow-up).

**7 November19:57UTC operational readback:** NL AWG/TCP/MESH active; RU AWG/TCP
masked and not running since19:04UTC. Read-only request complete, no repair authorized
by this check. Confirm intended RU disablement and investigate NL1 CPU/swap bursts
before claiming fleet health. Existing engineering priority and acceptance gates remain
unchanged. [Evidence](releases/2026-11-07-vpn-health.md).

**6 November20:05UTC operational refresh complete:** all AWG/TCP and both NL
bootstrap services active. No runtime changes; active state alone does not close the
automatic-renewal or sustained MESH gates. Selected work unchanged.
[Measurements](releases/2026-11-06-vpn-health.md#2005utc-read-only-refresh).
## Retained remote checkpoint history — integrated 24 November

The following remote-session records are preserved, not selected as new work. The current
owner request and HA-02 navigation above take precedence. PR45 is already merged in the
fetched remote main; its original review-only/no-merge wording below is historical evidence.

**PR45/P1 — preserve pre-lock participant failures, repeat review only.**
Continue the existing feature worktree from3f5698e4; mainbc8f7b5b and accepted PR44
are unchanged. Exact old source and installed-systemd reproductions demonstrate
the blocking shared-intent deletion race for expired open and immediate open error.
Separate active/failed state, serialize outcome publication and explicit recovery,
retain budget-before-open, final descriptor/deadline/ACK ordering and8/12/120.
Gate:213 source tests, including real process/flock and final-outcome ordering.
Require two reproducible bundles, new installed-systemd pending-stop scenarios plus
previous watchdog/generation/expiry/revoke/retained-authority rollback/cost matrix,
all applicable final-head CI and self-review. Panel fixture now matches the new
outcome-lock;320 panel tests pass. Record terminal hashes/results on PR45, including
the retained native recovery FAIL and stricter NRestarts=0 gate; old manifest/PASS
is only evidence for3f5698e4. No merge before repeat review.
Production **NOT_DEPLOYED**; no RU/NL operation or storage root-cause investigation.
[Repair evidence/contract](releases/2026-11-18-pr45-prelock-fence.md).
Android subscription-card auto-refresh remains the next product task, not this repair.

### Previous PR45 package qualification / historical gates

**RU-PERSISTENCE-READBACK-1 — coordinated package/systemd qualification.**
PR44 source/CI/merge COMPLETE: accepted `ea661996`, main `bc8f7b5b`, tree
`037783c0`; ten head and eight merge workflows SUCCESS. Do not repeat those gates.
Preserve the recovered legacy RU/MESH runtime and local recovery receipt `ef55433c`.
Selected continuation: reproduce watcher error/unlock/asynchronous-stop race;
close it without loosening8/12/120s or PR44 budget/ACK contracts; package node,
gateway, collector and units with explicit provenance; qualify installed bytes on
disposable real systemd with synthetic authority, actual allowed/denied traffic,
durable failures, generation/freshness and authority-preserving rollback.
Installed6aba3211 package/systemd/rollback PASS;197 transport/package source tests.
Final head closure/fixture receipts, applicable CI and review-readiness are tracked
on [PR45](https://github.com/Joker20380/family_connect/pull/45); no historical PASS
may be substituted. Package source/runtime mapping must remain explicit.
Finish self-review and a review-ready PR, not production delivery. Production
**NOT_DEPLOYED**; storage latency and initial renewal writer causes remain UNKNOWN.
Separate next delivery: explicitly authorized RU-only fence/drain/stop and qualified
bundle/rollback. Separate next small product task: Android subscription-card
auto-refresh. Do not reopen accepted support/notifications/split tunneling/beta126,
historical G4 RUNNING, deferred physical iOS, or paused desktop L04.2.
[Stage receipt and gates](releases/2026-11-18-readback-delivery.md).
[Future guarded delivery/rollback procedure](operators/transport-readback-delivery.md).

### Superseded PR44 source queue / retained evidence

**RU-PERSISTENCE-READBACK-1/P1 — selected / PR44 budget + panel clock repair.**
Reproduce slow successful application.lock open on exact cff3 and compare c086.
Start the shared budget before open; retain serialization through operation-exit
validation and guarded error handling.101 focused/182 transport tests pass, including
the prior barrier matrix. Separate test-only aware UTC clock fix passes exact
3600→3601 ages and clock-skew label;36 targeted/320 full panel, browser2 and
deployment-boundary1 checks pass locally. Final-head panel must execute browser,
deployment-boundary and build steps; recheck native artifact provenance and
six-cycle18-query/12→0-sync comparison. Record the pre-existing external watch
fail-closed/concurrent registration window separately before delivery qualification.
Keep PR44 draft; stop at repeat review, no merge/deployment or physical iOS.
[Current evidence](releases/2026-11-17-pr44-budget-clock.md).

Previous P1 checkpoint (retained evidence):
Preserve the accepted old-head receipts, closed historical fixture export and
opt-in persistence design. Reproduce premature application-lock release during
blocked failure-receipt fsync on `c086d131`, then fix operation body/exit handling
without losing the first error or ACK/deadline guarantees. Controlled real flock,
watch/notify and collector tests must observe the unsafe interval, not only final
cleanup.24 focused cases and179 transport/source-guard tests pass; finish exact new-head
CI, author self-review and repeat review. **Do not merge or deploy PR44.**
[Contract and remaining delivery boundaries](operators/transport-readback-candidate.md).
Source qualification never closes historical storage attribution or RU availability.

Documentation PR43 is integrated at main `380da279`; PR42 source
`af1b37b6`/merge `b3fefac1` is complete; do not reopen their CI.
The PR44 opt-in candidate retains durable
decisions/leases/denies, membership preparation and applied-change ACKs; bind
observations to revision, boot/runtime generation and completed real readback.
Gate: baseline/candidate counters plus crash, expiry/revoke, ACK, concurrency,
watchdog and collector safety, synthetic fixtures and all applicable exact-head CI.
Legacy mode and its two-write regression remain unchanged. Stop at PR44's repeat
review, NOT_DEPLOYED; no production SSH/deployment/restart or infrastructure work.
RU historical recovery is not durable stability. Physical iOS and Apple enrollment/
TestFlight are explicitly deferred; all physical iOS gates remain NOT_RUN.
[Incident mechanism and limits](releases/2026-11-17-ru-storage-stall.md).

### Superseded priorities / retained evidence

**PR42-CI-REPAIR-2 — native/TCP/DNS validated / restart reservation correction.**
815251a8 push passes full API35, then fails before API27 on reservation51900.
Reproduce closed-peer TIME_WAIT false rejection locally; match Go SO_REUSEADDR
with exclusive listen, preserving foreign-listener/child ownership checks.58 tests
PASS; bounded socket-state receipt distinguishes future live conflicts from
TIME_WAIT. Old actual conflict state/owner is not known. Final CI remains required.
b8b3dc05 passes actual iOS attempt1, Desktop Auto and real WG/AWG/TCP/Auto with three
successful system-consent transfers; old c568 consent cause remains UNKNOWN.
Push44109482163 later fails per-app API35 DNS8s while IPv4/IPv6 TLS succeed.
Logs prove853-to-HTTPS misrouting; actual pinned-Xray regression also reproduces
TCP53-to-HTTPS. Correct the synthetic DNS endpoint/rules and retain bounded DNS
diagnostics, with unchanged Android settings, deadline and routing assertions.
All final-head gates including full legacy Android/payload remain mandatory;
historical iOS/runtime PASS never substitutes for the new candidate.
Owner explicitly extends the repair boundary: Desktop Auto must build the immutable
accepted native closure via stage_linux_native, while current-head protocol,
frontend and intentional lifetime overlays retain their existing gates. Repair
Android TCP fixture readiness/ownership and port isolation; qualify actual runtime.
Desktop staging15 tests PASS; Android ownership/cleanup10 isolated tests PASS.
Current-code lifetime overlay bypass repaired: reproduced DEADLINE, then15 native
lifecycle and3 isolated system gates PASS; hook/staging regressions13 PASS.
Remaining integration gate: real Android and executed final-head iOS acceptance
(one justified retry of an unacquired runner is allowed, not retries of executed
failures for PASS).
Entry2b32b69e; remote mainbda954fb verified unchanged. Preserve FD/AppImage repairs
and their original UNKNOWN causes. Historical TCP port owner/reset sender UNKNOWN;
the API35 bind failure is separate from API27 DNS. No accepted106 rehash, transport
changes, product features, hosting, public releases or phone signing/install.
Gate: all retained Desktop Auto checks, real Android/full Client builds, executed
iOS and other applicable final-head push/PR gates; author self-review, normal merge
and remote/tree verification. Do not stop after the first partial repair.
[Live final gate/merge status](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6950900474)
is authoritative for terminal CI and integration; no follow-on product task starts
automatically after merge.
[Continuation evidence](releases/2026-11-17-pr42-final-ci.md).

### Historical two-blocker repair (superseded scope)

**PR42-CI-REPAIR-1 — fixes accepted; broader integration remained BLOCKED.**
This replaces the previous docs-only restriction for two confirmed CI blockers:
desktop resource-boundary diagnostics/repair (and runtime cleanup only if proven
defective), plus pinned AppImage dependency acquisition and its CI integration.
Dependencies: accepted iOS development implementation; entry690c9e57, mainbda954fb.
Desktop: deterministic false failure reproduced; owned-resource audit and82
targeted/context tests pass. Historical FD owner remains UNKNOWN; no runtime
cleanup defect established. AppImage downloader retains both pins; both full binary
downloads/hash verification and52 targeted downloader/workflow/scope tests pass.
Full final-head Linux packaging and broader CI are pending; preserve old failures.
Newly applicable Desktop Auto source verification fails49 reference entries (48
also on mainbda954fb). Its accepted106 baseline cannot be updated by blind rehash;
separate shared-transport reference reconciliation/qualification is outside these
two CI repairs. Preserve this blocker and draft status unless legitimately resolved.
Gate: negative tests, exact final-head phase0 push AND PR, Client Linux, Linux
control, Android/iOS and all other applicable checks, explicit self-review and
ordinary PR42 merge with remote verification. Do not retry unchanged CI for green.
No hosting, production, Android DNS investigation, new iOS features or phone work.
Next product step only after integration: separately agreed signed iPhone prototype.
[Repair evidence and outstanding gates](releases/2026-11-17-pr42-ci-repair.md).

### Historical iOS checkpoint (superseded repair boundary)

**IOS-DEVELOPMENT-HANDOFF-1 — iOS source gate PASS / integration BLOCKED, PR42 DRAFT.**
Owner resumes this stage17 November; hosting work is explicitly deferred.
Exact47e89416 now passes iOS, Client builds (including Android API27/28/31), phase0
and readiness. Linux control44038770715 fails unchanged desktop teardown:
prepare-CONFLICT observes13 process descriptors against14 at entry. Preserve the
earlier168f90c6 Android DNS failure too; a later success does not establish its cause.
Do not merge with a failed mandatory gate, retry for green, or weaken/change unrelated
desktop/Android runtime/assertions. Reconcile the completed evidence in one docs
checkpoint; its automatic CI receives its own exact-head review. Further outcomes
belong in the final PR receipt rather than repeated documentation pushes to rerun CI.

Base PR41 merge bda954fb, remote unchanged; its5 post-merge workflows PASS.
Gate: deterministic startup regression, generation-scoped provider lifecycle,
idempotent NETunnelProviderManager, shared app-specific Keychain reference handoff,
development signing parameters, exact-head unsigned device/simulator and isolated tests.
Historical RU readback:01:03:56UTC operation-deadline failure proven at file_fsync;
the later separate recovery is recorded in PR43. No new host access, repair or observer
is selected here; underlying latency remains open. Physical VPN,
Keychain sharing, routing, Telemost and whitelist remain a later device gate.
[Receipt](releases/2026-11-17-ios-development-handoff.md).

Development0.0.1/build2: startup commit/provider cleanup, manager, Keychain and
signing preparation implemented. Exactfb13d23b macOS PR44032183193/push44032176415
PASS both unsigned targets and nine isolated groups, zero handles;208 hashes
verified. Author self-review is explicit, not independent approval. Broader gates
and any subsequent documentation-head qualification/ordinary merge are recorded in
[the final PR42 integration receipt](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6940824604);
a pending receipt does not authorize merge. Prior failed runs remain evidence.
Next owner step: confirm actual phone/iOS/Xcode pairing, Team/capabilities,
development provisioning and disposable test identity, then separately authorize
the bounded signed-device plan in the iOS README. No real phone/Telemost/whitelist
trial or RU recovery is selected automatically. PR41 finald02fce99 remains accepted.

**RU-STABILITY-20261117 — explicitly selected by owner; availability recovery, cause open.**
Investigate and address recurring service stops before continuing the separate iOS
candidate. Entry main isbda954fb; iOS draft42 and the dirty checkout are preserved.
The01:03:56 trigger is now measured: state-file fsync9.538854s exceeds8s. Guest
ext4/jbd2 waits are also observed in a separate finite synthetic test, but the
historical storage-delay source is not established. Fresh guarded recovery starts
the accepted runtime at07:42:14UTC. Thirteen observations over474.358s and final
07:50:53 renewal/preservation checks pass; availability recovery is complete.
Durable fix is NOT_ACCEPTED: do not substitute successful recovery, relax8/12/120s,
drop durable ACK semantics, or introduce blind restarts. Next evidence needed is
hosting-side latency attribution/qualified storage, or a separately qualified
security-state/liveness design; no migration, purchase or unrelated task is implied.
[Current receipt and remaining gate](releases/2026-11-17-ru-storage-stall.md).

**IOS-MESH-BRIDGE-1 — explicitly selected17 November / technical gate COMPLETE.**
Dependency satisfied: PR40 exact3539ebe4 push/PR phase0 PASS, ordinary merge3468f828;
retain RECOVERED_CAUSE_OPEN without repeating recovery.
Gate: exact-head macOS unsigned iphoneos/arm64 and separate simulator builds,
linked/invoked MESH, isolated Swift/C/Go lifecycle, notices/source closure, underlay
limits and signed-iPhone prerequisites. No production/recovery/observer/next backlog
task. Exactfc08a50e macOS43991766964 passes both builds, linked/invoked shared code,
isolated Swift/Go lifecycle and closure checks; downloaded hashes verified. PR41
records final source integration, author self-review and exact-head applicable CI.
Do not substitute the earlierc125c0ea result or merge before those checks finish.
Next, only if separately selected: secure device configuration + development
provisioning and physical IPv4 underlay/NEPacketTunnelFlow/Telemost qualification.
IPv6-only/NAT64 and user VPN readiness remain unaccepted.
[Receipt](releases/2026-11-17-ios-mesh-bridge.md) · [Build](../clients/ios/README.md).

**17 November00:02UTC — owner-requested RU recovery COMPLETE / RECOVERED_CAUSE_OPEN.**
Fresh backup/isolated restore, RU-only fence/drain/stop, unchanged start, restored
command map and six strict actual/persisted observations pass. The203.900s window
crosses a lease deadline without process changes; final preservation and normal
imports/support checks pass. Keep current HMAC2, exact paid-v2, metadata tombstones,
public126/catalog9 and all current user data. No further recovery, runtime change or
observer is selected automatically. The initiating stall remains a separate open
cause, not a reason to claim this availability restoration is a durable fix.
[Recovery receipt](releases/2026-11-17-ru-recovery.md).

**Historical16 November22:47UTC — DEVICE-TECHNICAL-METADATA-1 public/source delivery completed;
separate RU availability is OPEN.** PR38 merge7123b95e is remote-verified with the
qualified588e793a tree. All ten source PR workflows and four push workflows pass.
Keep signed4f288cbb/sourceba3e9370, catalog9, exact paid-v2 and installed acceptance.
Do not select a CI APK, redo completed phone/HMAC/server stages or start another
queued product task. Final documentation records actual source/merge results,
observation limits and the new RU incident; it is not a production overlay.

The22:07:37UTC watcher watchdog again stops RU AWG/TCP on unchanged runtime. The
limited readback preserves support/HMAC2/tombstones and identifies recurring I/O/
reclaim pressure without this task's earlier journal-scan load. Initiating cause is
still open; no recovery or observer has been performed for this new incident.
Separate incident handling must use fresh backups/guards and its authorized scope,
not restore old data/keys or weaken paid deadlines. Do not call RU healthy merely
because source CI passes. [Evidence and remaining boundary](releases/2026-11-16-ru-recurrence.md#new-recurrence--16-november2207utc).

**Historical16 November21:45UTC — finish PR38 qualification; no blind rerun or merge.**
Public126/catalog9 remains immutable and available. Final-head a1d5f632 Android
push/API35 and PR/API31 fail separately; main99-case success does not cover the
independent per-app harness. API31 fails DNS presence after TCP resume; exact probe
details were lost because service.json was omitted from artifacts. Repair evidence
retention without weakening assertions/timeouts, qualify the test-only change and
retain the original failed attempts. No executable/candidate change or production
redeployment; no infrastructure cause or full current-head PASS is established.
[Evidence](releases/2026-11-16-android126-publication.md#final-head-ci-failure-and-evidence-repair).

**16 November20:42UTC — DEVICE-TECHNICAL-METADATA-1 PUBLIC / optional catalog9.**
The accepted signed126/4f288cbb is now the invitation and updater release. Full HTTPS
APK/source/audio hashes, signer/package/ARM64/API27, Range/resume, signed discovery,
legacy equality and both invitation/CSP paths pass. Installed metadata→API→HMAC2
collector→real panel, device preservation and consent/revoke acceptance remain valid;
phone consent is OFF. Exact paid-v2 retains108/119/123/125. No rebuild, signing,
server deployment, RU recovery/rotation or user broadcast in publication. The separate
watchdog initiating stall remains CAUSE_OPEN; fresh transport guards pass unchanged.
Pre-publication head43da3339 has all ten workflows PASS, Android133562778411. Final
source/catalog/docs integration uses PR38's own checks and ordinary merge, not inherited
artifact CI. [Public files, device scope, checks and recovery](releases/2026-11-16-android126-publication.md).

Do not automatically start another queued task after this delivery. RU recovery and
HMAC2 remain accepted stages; the unresolved RU cause is a separate investigation.

**Historical boundary — separate RU investigation/restoration selected by the owner,16 November evening.**
RECOVERED_CAUSE_OPEN: watchdog→dependent engine stop→watcher-only restart cascade is
established. The initiating stall is not conclusively attributed: the failure interval
shows I/O/reclaim pressure and concurrent broad diagnostic reads, without a surviving
pre-kill stack. Do not call correlation a provider fault, OOM or a complete cause fix.
Use bounded selected-file journal reads; no live overload reproduction, weakened
8s/12s/120s guarantees or unqualified recorder deployment. Fresh backup/isolated
restore and guarded recovery preserve current metadata/paid-v2/HMAC2. After explained
lease-expiry/renewal TCP restarts, six strict samples cross a lease deadline over
223.969s with exact20/20 bindings and66 records. Support/imports/baseline/cursor remain.
[Receipt and evidence boundary](releases/2026-11-16-ru-recurrence.md#watchdog-cascade-and-guarded-recovery--16-november-evening).

This incident task does not publish126 or reopen completed phone/signing/server gates.
Keep APK4f288cbb/sourceba3e9370 immutable. All ten entry-head2ec88d36 workflows pass,
including Android133491153349; do not transfer that result to a later documentation
head. Metadata publication/review/integration remains the selected product work after
this separate incident, with a fresh service guard; recurring-stall cause remains open.

**Historical boundary — DEVICE-TECHNICAL-METADATA-1 publication BLOCKED17:41UTC,16 November.**
Keep installed signed4f288cbb, exact paid-v2, metadata server/panel and HMAC2 unchanged.
Owner restoration and normal revoke are complete: OFF/NL1/VPN disconnected; canonical
and panel epoch6/sequence116 contain zero groups/no geography. Revoked browser24PASS.
ADB later disappears, without another phone operation; temporary probe removal and
USB-setting restoration are not observed. No repeat USB permission/device gate.
All ten applicable f781c77e workflows PASS, including Android133448566529 and
Windows/Linux. Keep artifact-source, test-only9c421a9d and documentation-head results
distinct; no duplicate manual rerun. Original125 JVM updater protocol and isolated
two-phase publication guards pass, not a physical updater UI installation.

Publication stops before its first write: new RU AWG timeout/TCP inactive/watcher
restart observed17:40:42UTC. This is not the separately reconciled17:10UTC HTTP
scheduled-renewal stop/start on unchanged accepted bytes. Public125/catalog8, both
invitations/CSP and all live ingress files remain unchanged; publication journal
absent. HMAC2, support IPC and original notification baseline/cursor remain intact.
Next external prerequisite: receipt of a separate RU recovery. Then short fresh
service/pin checks, publish the same immutable APK/source/audio and discovery, verify
public HTTPS/signature/Range/original125 protocol, review and ordinary integration.
Do not start RU investigation/recovery, observer work, HMAC rotation or a new build
inside this selected task. [Receipt](releases/2026-11-15-device-technical-metadata.md#restoration-ci-and-pre-publication-stop--16-november1741utc).

**Historical boundary — separate RU recovery16 November16:08UTC:** the owner's explicit
confirmation is executed on the accepted current paid-v2/metadata/HMAC2 foundation.
Fresh backup/isolated restore, RU-only fence/drain/stop/preflight, encrypted off-host
backup and sequential unchanged start pass. Six strict samples over224.856s cross a
lease deadline without process changes; final protected-state/unit checks pass.
Normal three-node transport and canonical subscription imports resume, support IPC
and original notification baseline/cursor remain. No active fence remains. Outcome:
RECOVERED_CAUSE_OPEN, not a runtime fix or physical traffic acceptance. See the
[receipt](releases/2026-11-16-ru-recurrence.md#authorized-recovery--16-november1608utc).

Historical16:08 boundary: DEVICE-TECHNICAL-METADATA-1 delivery stayed unpublished. Do not
rebuild/re-sign APK4f288cbb or repeat server/HMAC deployment. Remaining release work:
recheck intended phone country/network/consent (new enabled epoch5/sequence104 was
already received before the recovery pause), finish applicable CI and publish the
accepted immutable assets/catalog/invitations, then review/integrate. Earlier OFF
acceptance does not establish the current setting. No observer or new runtime work
is started automatically because the recurrence cause remains open.

**Historical interruption — RU outage16 November15:48UTC:** new owner report is confirmed:
AWG failed/timeout, TCP inactive, watcher restart loop and failed reconciliation.
HTTP/public125 and normal panel imports remain available, not proof of VPN health.
Bounded first-failure/journal evidence is preserved without restarting or changing
anything. DEVICE-TECHNICAL-METADATA-1 public delivery is held pending separately
coordinated guarded RU restoration/health and remaining CI. Do not reinterpret the
earlier successful recovery as current health, repeat it silently inside metadata,
introduce an observer, or publish staged126/catalog9 while this interruption is open.

**Historical boundary — online cleanup16 November15:38UTC:** offline OFF/pending becomes
an authenticated epoch4/sequence83 tombstone after normal connectivity returns.
Canonical and generation2 panel observations/GeoIP are empty; original card remains.
OFF without pending survives a new process, and the exact tombstones remain unchanged
over subsequent normal imports. Real revoked-card/filter UI passes24 checks at1440/390px.
The initial unfiltered first-page assumption failed twice; corrected handle selection
verifies retention without weakening the cleared-field/filter assertions.

Remaining phone action: restore original NL1 on the open home screen, leaving VPN
disconnected and consent OFF. Wi-Fi/mobile data are restored; USB remains until final
owner-approved restoration. Frozen signed4f288cbb/source/audio are verified unchanged.
Optional signed catalog9 and minimal privacy-preserving nginx delta are prepared only;
public125/catalog8 remain. Complete remaining source/current-head CI and public
APK/source/audio/catalog/invitation delivery, then normal PR review/integration.
Do not rebuild/re-sign, repeat server deployment/RU recovery/HMAC2 or reopen the vault.

**Historical boundary — durable offline revoke16 November15:12UTC:** real Wi-Fi→cellular
handover preserves established RU/AWG, independently confirmed by the app-owned VPN
capabilities and exact canonical/panel sequence71. Real cellular UI passes32 checks.
Controlled process restart retains consent/identity; canonical/panel sequence75
correctly changes to DISCONNECTED/NONE and cellular default network. The retained
GeoIP observation keeps its original age. Offline consent is now OFF/pending and
survives a new process; no new canonical report is received. Server/panel still hold
epoch3/sequence75 until the pending revoke arrives, not falsely claimed deleted.
Next owner action: restore Wi-Fi/mobile data, leaving consent OFF. Verify automatic
online cleanup and final country/network restoration, then public gates. Settings
remain open; no automatic taps/bypass or private preference editing.

Source9c421a9d native race/diagnostic CI steps pass; Android133378630911 full matrix
and phase0 remain in progress. Do not replace frozen signed4f288cbb or re-deploy the
accepted server/paid/HMAC2 stages. Public125/catalog8 and draft PR38 stay unchanged.

**Historical boundary — installed metadata chain16 November14:49UTC:** explicit consent
produces epoch3 and an authenticated body-bound report. Its exact observations and
received_at reach the original generation2 production card; Android properties and
Wi-Fi match independently. Real1440/390px card/list/filter/source/navigation checks
pass30 assertions. AWG/NL1 establishes over the owned VPN's observed Wi-Fi underlay;
preference, connecting attempt and established transport remain separate. NL1 city
stays unavailable. Real Russia/AWG peer geography now passes: canonical device/key
binding, fresh handshake, local DB-IP Lite2026-11 and panel fields agree, without raw
IP/coordinates. This is database attribution, not physical-location proof. Next
finish network/restart/online-offline revoke, restore initial settings/consent and
complete public delivery. MIUI still denies normal injected taps; no bypass.

Android133352606266 fails the batch cancellation harness before instrumentation.
The bounded test-only fix awaits actual transport closure, not only Done, retaining
timeouts/assertions. Local100-repeat race and full selected scope812/55 skips pass;
hosted corrected-head acceptance is pending. No native executable/APK change and no
rebuild/re-sign. Keep signed4f288cbb, loaded exact paid-v2, HMAC2, accepted server image
and public125/catalog8. Do not repeat RU recovery, rotation or server deployment.
PR remains draft; this is a successful installed metadata path, not a public release.

**Historical boundary — exact paid loaded16 November14:07UTC:** local support fingerprint
matches the preserved canonical key, without exporting it. The frozen installed4f288cbb
retains the completed bounded identity/settings/history acceptance. Exact paid-v2
overlays are now loaded in HTTP/operator/reconciler, preserving108/119/123/125; both
collector pins match the new HTTP archive. Only HTTP restarted. Protected canonical
data, all37 panel historical row/digests, generation2, labels/users/events and original
notification cursor/anchor pass. Three full automatic inventory/metadata cycles pass
through14:06:19UTC. Normal subscription imports continue; no real payment or message
fixture. This is not public126 delivery or corrected-byte metadata acceptance.

Settings are open, consent OFF and empty epoch2/sequence30 tombstone unchanged. The
next concrete owner action is enabling “Технические сведения для поддержки” and
confirming the explanation. No private-data transcription or new USB grant is needed;
MIUI input remains denied. Continue corrected installed APK → authenticated metadata
API → generation2 collector → real panel, then available sessions/network changes,
RU/AWG geography and online/offline revoke. Finish remaining release gates and public
delivery of the same APK/source/audio, signed catalog/invitations and ordinary merge.
No rebuild/re-sign, repeated server deployment, RU recovery or HMAC rotation. Keep
original125→old126 and old126→corrected126 evidence separate. PR stays draft until gates.

**Historical replacement boundary — settings checked16 November13:22UTC:** immutable4f288cbb
is installed over the earlier test126 without data clearing. Pulled bytes/signer,
UID/first-install time, network settings, bounded options/contact-list comparison,
fresh device/chat proof and canonical identity/activation/chat pin/subscription/event
preservation pass. Consent was already OFF with an empty epoch2/sequence30 tombstone;
both remain after replacement/restart. Do not attribute the earlier revoke to this test.
Normal exported tab/subscription intents remove unnecessary navigation prompts but
do not change consent, connect VPN or bypass denied input. The owner opened the
existing conversation; all four previously observed message/date/status pairs match
exactly and in order. This closes that bounded history-page comparison, not a full
local database or pinned-key comparison. The owner then opened the selected-only
display filter: both saved applications, INCLUDE mode and count match the original125
and earlier126 baselines, without invalid/unsaved/shared-UID ambiguity or policy save.
Fresh input remains denied by MIUI. Chats are open; next owner action is displaying
the existing support contact's “Verify fingerprint” dialog, not transcribing it.
Fresh27-table canonical/paid projection and37-table panel restore checks pass; both
dynamic metadata tables are excluded from the panel backup. Three exact paid-v2
overlays are server-staged and verified, NOT_LOADED; accepted live runtime/policy,
generation2 and services remain. Recheck live delta before loading. Then finish
affected data/session acceptance, exact paid loading, new-APK metadata
chain/revoke/RU-AWG geography and public delivery. No full-release or direct125→new
PASS; preserve the separate125→old126→replacement evidence. No new build/signing.

**Historical signature checkpoint:** signed ba3e9370/merge0a2863b3 candidate126 is frozen
at SHA4f288cbb/50,478,496bytes, accepted signer; retired SHA97513e3f stays unchanged.
Exact paid v2 and108/119/123/125 preservation pass153 focused/501 full locked tests,
plus7 tests on actual metadata-aware overlay packages. HTTP/operator/reconciler
overlays and matching source/audio assets are staged, NOT_LOADED/NOT_PUBLISHED.
Policy source408fb282 passes hosted paid43868845382/job133304328602, panel,
readiness-wire, notification-route and messenger contexts; remaining workflows
are still running. These checks remain separate from accepted Android sourceba3e9370
and do not establish full new-head CI PASS. Redmi is still on old test126: do not downgrade
or erase data to replay125. Fresh read-only home capture succeeds, but MIUI still
denies injected options taps and the temporary app USB grant is expired. Next owner
step is options/temporary USB support with no transcription; then finish the fresh
baseline, install replacement in place and compare affected state/session paths.
Old125→test126 evidence stays scoped to those bytes; do not call it direct125→new
acceptance. Unchanged Java DEX does not waive native/session or remaining release gates.

**Historical16 November12:23UTC — DEVICE-TECHNICAL-METADATA-1 resumed by owner.**
The stale subscriptions producer pin is corrected, not bypassed: provenance/live
hash, fail-closed mismatch and config restore/permissions checks pass. Three normal
imports are ok/66; existing handles/events/HMAC2/baseline/cursor remain. No server
restart or repeated RU/HMAC/server deployment. Sourceba3e9370 has10 hosted workflows
PASS, including Android133023081315 API35/27/28/31 and mandatory native race gate.
Download14190548672 has CI merge0a2863b3/tree equal toba3e9370. The distinct unsigned
replacement126 SHA2dd0729b/50,458,549bytes passes package/ABI/alignment. Preserve old
signed SHA97513e3f, its bounded acceptance and failed-source history; it cannot inherit
this correction. Next: sign this separately qualified replacement, record immutable
signed bytes/exact descriptor, and repeat affected installed acceptance without
downgrade or data clearing. Then remaining session/revoke/GeoIP, paid and publication
gates. ADB Redmi is present; signing/device acceptance is not presumed complete.

**16 November incident interruption: RU-INCIDENT-20261116 recovery complete.**
The owner separately authorized unchanged-runtime recovery. Fresh backup/isolated
restore, RU-only fence/drain/grouped stop/retained-state validation and sequential
start pass; original command map restored. After an explained first-renewal TCP
restart, six strict observations over210.483s confirm stable actual20 AWG/20 TCP,
66 applied records and admission renewal across the initial observed deadline.
The failed initial continuity check remains evidence, not PASS. Protected data,
generation2 and notification baseline/cursor are preserved; HTTP/peer were not
restarted. RECOVERED_CAUSE_OPEN is not a permanent latency fix or client-traffic
acceptance. No observer, restart loop, timeout change or recovery successor selected.
[Evidence and exact boundary](releases/2026-11-16-ru-recurrence.md).

**Product scope: DEVICE-TECHNICAL-METADATA-1 delivery.** Accept the completed RU
recovery, HMAC generation2 and minimal metadata server deployment without repeating
them. Frozen signed126 is now installed over original ARM64125. Finish its remaining
physical acceptance, then load exact paid126 and qualify the installed production
chain before optional public release in the agreed order.
Preserve aliases and existing paid descriptors. A connected device alone is not
data-preservation or installed-metadata acceptance.
No observer/recovery successor is selected. See the current metadata receipt.

Historical12:04UTC readback identifies a separate pre-existing subscriptions projection
gap: the producer still pins HTTP617c7d75, not installed70a924db. Last successful
snapshot is15November13:47UTC; fresh snapshots are unavailable, despite preserved
canonical subscriptions and enforcement. Before further metadata acceptance, validate
the installed archive/provenance, update only that exact collector pin atomically
with fields/permissions preserved, and verify ordinary imports and negative-pin
checks. Do not weaken the pin or claim earlier monitor completion proved fresh
subscriptions. This follow-up was not performed by the narrow RU recovery.

Current16 November00:38UTC: owner-enabled installed126 now reaches authenticated API,
canonical storage, normal generation2 import and the existing real device card.
Available model/OS/app/default-Wi-Fi/operator observations match; missing radio and
unqualified IP geography have explicit reasons. Real authenticated1440/390px layout,
filters and navigation pass. Consent survives process restart and stays ON by the
owner's explicit choice. Canonical identity/chat pin/subscription are preserved.
Physical established-session/underlay/RU-AWG city and offline-revoke/cleanup remain.
Wi-Fi→cellular reaches the same production card; original network settings are
restored. Do not confuse this disconnected default-network check with VPN underlay.
New mandatory CI failure133013037055 identifies a native batch/credential-renewal
data race also present in the frozen artifact source. Fix and qualify that bounded
defect; do not retry until green while ignoring it or transfer fixed-source results
to unchanged signed bytes. The old candidate remains immutable/test-only; a corrected
candidate needs its own source/hash/signature/exact paid descriptor and affected
device gates. No paid126 loading or publication until then. Linux's independent
pinned-appimagetool HTTP403 is separate. Accepted server/RU/HMAC stages are not reopened.

Historical16 November00:10UTC gate: in-place installation, exact installed bytes, fresh
device/chat proof, activation/canonical pin/subscription, four visible settings,
complete two-entry per-app choice and four observed history rows are preserved.
Normal relaunch and new metadata consent OFF pass. Five network settings remain
unchanged; VPN is OFF. Local displayed support fingerprint and actual VPN/metadata
opt-in/revoke/production-card/RU-AWG acceptance are still NOT_OBSERVED after upgrade.
The owner enabled in-app USB support: bounded status/snapshot succeed, but Android
still rejects ordinary taps with INJECT_EVENTS. It is not an absent ADB connection,
an expired release vault or permission to bypass input security. Do not keep asking
the owner for individual navigation taps after their explicit refusal. No support
messages or private-data entry forms. Keep technical consent OFF until a deliberate
authorized UI action can actually be performed and verified.
Android132995666033/run43773890962 on0610be56 is full PASS (API35/27/28/31,
separate per-app routing, final release payload). Keep prior failed/cancelled results
and distinguish later documentation-head checks from this qualification.
Three exact paid126 overlays now preserve the actual metadata/HMAC-aware runtime;
archive-origin policies agree and7 actual-package isolated tests PASS. No loading
before the outstanding device gate; fresh backups/delta checks still precede loading.
No APK rebuild/re-sign, server-stage repeat or public126 publication.
[Current receipt](releases/2026-11-15-device-technical-metadata.md#redmi-installed126--16-november).

Historical checkpoints below are superseded by this installed-device boundary.
Metadata HTTP/panel/collector/GeoIP are minimally deployed and normal
generation2 imports/real legacy-card layout pass. Public125 remains unchanged.
Vault-backed signing completed20:48UTC: frozen signed126 SHA97513e3f,50,478,496bytes,
accepted certificate/package/ARM64/alignment and unchanged payload verified. Its
exact paid126 policy is prepared with168 targeted/499 full isolated gate tests PASS;
corrected sourcee977 passes hosted paid/panel and phase0 push/PR. Its failed Android
transport probe and the earlier e7bd86c7 panel failure are retained separately;
the current0ecf Android job ends CANCELLED during API27. Production policy remains108/119/123/125.
Compatible ARM64125→126 precedes production paid loading; the installed
opt-in/revoke chain must then pass before public publication.
One authorized Redmi Note9Pro ARM64/Android12 is now connected; its original
public125 APK/signer match exactly. MIUI still blocks actual taps (INJECT_EVENTS)
after a completed normal reboot. Read-only local observations progress independently;
the remaining profile/history screens require owner-performed navigation, not private
data-entry forms. No install/data clear/network change yet. Do not claim an
unsigned candidate, empty metadata projection or a controlled MMDB fixture as the
required installed-device result. [Delivery/recovery plan](operators/technical-metadata-release.md).
Delivery sourcef42efdab is now CI-qualified: all13 applicable workflows PASS,
including phase0 and the Android matrix. Synthetic real-vault signing5 PASS.
Those results do not remove the physical-device gates. Signing is now complete;
do not rebuild or re-sign the selected artifact.
Historical continuation20:22–20:26UTC reverified the exact selected unsigned APK/provenance and
accepted runtime without redeployment. The actual KDBX chooser returned1/no selection,
with no GUI error output; ADB remains empty. Next: identify/select the existing
release vault locally, then sign the frozen artifact and perform ARM64 acceptance.
That vault-selection/signing boundary is superseded by the20:48UTC receipt. Public
descriptors remain125 until mandatory installed acceptance; no placeholder hashes.
Current23:05UTC device boundary supersedes the earlier empty-ADB instructions:
the selected original125 Redmi is authorized. A fresh support identity proof,
canonical chat binding/pinned sender, current non-paid-cohort subscription response
and bounded read-only UI baseline are saved privately. Full local chat profile,
pinned fingerprint/history and per-app choices still need observation before install.
The owner declines data-entry forms; do not ask for private values or screenshots.
One normal reboot completed. Wake-up succeeds but a real tap still returns
SecurityException/INJECT_EVENTS. Use specific owner-performed navigation, not a
permission bypass; read/compare the resulting screens locally. No126 installation,
data clearing, network/consent change, policy load or publication has occurred.
Current Android132971537546/source0ecf2fe8 passes API35 runtime/per-app/conformance,
then ends CANCELLED23:08UTC during API27 after the75-minute job window. Bounded
artifacts retain99 main cases (54 executed/45 conditional skips,0 failures), all
six metadata cases and the separate10-test per-app harness PASS. API27/28/31 are
not qualified by this attempt. No additional parallel retry was started; retain
the cancellation without guessing an infrastructure or Android-code cause.

Historical corrected-sourcee977119d hosted paid/panel checks PASS. The first Android job's TCP
Connection reset is retained separately; all three API35 metadata instrumentation
cases PASS. Retry132963251910 passes the main debug/Friends instrumentation but
fails the separate per-app TCP IPv6 probe with SocketTimeoutException; legacy stages
are skipped. Preserve this red gate, not just the main runner's zero-failure summary.
Android/native/workflow source is unchanged from selected61; do not rebuild the
frozen APK or weaken the probe to obtain PASS.

**RU-INCIDENT-20261115 — authorized recovery complete, RECOVERED_CAUSE_OPEN.**
First failure retained: local TCP engine-query timeout, not a demonstrated fsync
failure. Separate owner permission obtained. Fresh27-table restore/paid projection
and encrypted backup pass; RU-only fence, drain/PID0/no-jobs/zero handlers,
retained-state validation and unchanged-runtime sequential start complete.
Exact original command map restored13:03:16UTC; six observations over201.054s pass,
actual20 AWG/20 TCP,66 revisions, stable PIDs/restarts0 and admission renewal across
the initial120s deadline. Canonical protected data, generation2/aliases and units
remain. HTTP/peer worker not restarted; support active and panel RU/NL imports fresh.
No DB restore over live data, paid terms change, HMAC rollback or PR38 deployment.
Client traffic NOT_RUN; resource cause stays open. No unattended recovery, timeout
relaxation or recorder successor is selected automatically by this completion.
[Current diagnosis and recovery boundary](releases/2026-11-15-ru-recurrence.md).
The metadata product remains selected but is not advanced by this recovery.

**DEVICE-TECHNICAL-METADATA-1 — SELECTED / implementation in progress, 15 November.**
HMAC prerequisite is **SWITCHED / completed**: owner-approved source61b00409 minimal
overlay, generation2 keys/aliases, fresh full coverage, isolated restore/replay and
three automatic cycles pass. Original storage handles/history, identity blocks,
request/message IDs and notification baseline/cursor remain. Old key is not active;
private mappings stay private. Recovery retains generation2 and new data, never
reactivates the disclosed key or restores an old DB over current operations.
The strict worker exit/socket/lock gate passed. The
[generation runbook](operators/hmac-generation.md) records placement and recovery.
Track actual activation in the [cutover receipt](releases/2026-11-15-hmac-generation2-cutover.md),
not the historical rehearsal counts.
No paid/HTTP/VPN archive was replaced for this rotation; PR38 delivery is
still independent and NOT_USER_READY. [Receipt](releases/2026-11-15-hmac-migration-rehearsal.md).
Historical HMAC observation: RU AWG stopped with timeout, TCP became inactive and paid-watch/
reconcile failures occurred. This cutover issued no transport/HTTP/paid restarts;
the HTTP process and admission/reconciler archive pins remain unchanged. Do not
claim healthy VPN acceptance or assign a cause without evidence. RU CAUSE_OPEN
remains separate; this does not authorize unrelated repair or transport restart.
Android non-public test mutators corrected;20 JVM checks and419279c8 full hosted
Android matrix PASS on rerun. Source61b00409 also completes the full API35/27/28/31
matrix on exact-head rerun132675960943. Earlier failed attempts remain recorded.
Source61b00409 full Python/Cargo and failover CI PASS with
all6337 tests assigned to their normal contexts; explicit276 skips retained.
Original public125 ARM64 crashes under x86_64 translation; preserve immutable125
and qualify upgrade on compatible ARM64 rather than rebuilding the accepted APK.
Versioned API, consent/revoke/retention, GeoIP and collector/object UI/filter server
path are minimally deployed. Frozen release-signed126 is installed in place on the
authorized ARM64 Redmi; observed preservation passes with explicitly bounded scope.
Exact paid126 is loaded and the corrected installed metadata chain reaches its real
generation2 card. Draft PR38 is not completion: physical network/revoke and full
f781c77e CI now pass; public delivery and integration await the newer RU boundary
recorded at the top. CI test builds never
replace the selected immutable signed artifact.
Controlled local GeoIP IPv4/IPv6 lookup and actual installed-client/production
RU peer enrichment pass. RU/AWG source does not qualify NL/TCP or
MESH city attribution. Keep unavailable/aged semantics, not gateway geography.
Complete exact source/platform CI before signing/deployment; no acceptance waiver.
Implement separately consented, identity/content-bound technical observations,
bounded latest-only retention/revocation, honest underlay and IP provenance, local
GeoIP, collector/importer and production device UI, then qualify a new immutable
Friends APK and its exact paid descriptor before optional public publication.
Dependencies: serving-runtime baseline/restore rehearsal, Android public APIs,
existing device identity and pinned collector. Recorder architecture/failure-writer
and a physical phone are NOT dependencies. RU CAUSE_OPEN / PR36 NO_GO_PREFLIGHT remain.
Completion gate: authenticated installed APK → API → collector → production panel,
125→new in-place preservation, negative security/consent/TTL/GeoIP checks, exact
source/platform CI, minimal deployment and public HTTPS/catalog/invitation readback.
Do not call source preparation a user-ready rollout. No unrelated queued successor.
[Implementation and delivery receipt](releases/2026-11-15-device-technical-metadata.md).
Preparation checkpoint: baseline-derived HTTP overlay/TLS42PASS, synthetic panel
1440/390px PASS, public125 installed only on the isolated NVIDIA/KVM testbed.
Android permission/legacy allowlist corrections pass exact-source CI; APK
qualification, fresh backups/restore, minimal rollout and public delivery remain.
Preparation backups/isolated SQLite paid projection and network-isolated PostgreSQL
restore PASS; refresh baseline immediately before any switch. Capacity/privacy
follow-up is qualified locally, not a deployed API or installed/public126.
New-source gate also includes API30 ownerUid correction and panel log-query privacy.
The isolated125 bench was activated through the ordinary referral/identity path;
its incompatible ARM64 translation fails before126 installation. Own unused
emulator/devserver/test databases are stopped; private state/evidence retained.
No phone action, real payment/expiry mutation or user message is part of preparation.

**Selected correction qualified: attribution failure-publication / PR37.**
Deterministic empty/partial interprocess reproduction and atomic positive-fixture
repair implemented; strict invalid_failure, immutable first receipt and SIGINT tail
checks preserved. Sourcea5067ae2:100 scoped tests/6269 collection PASS. Hosted gate
COMPLETED: phase0/tests132612972198 including cargo AND Linux control132612972299
through GTK/render/build/extracted recovery. Context inventories and pipeline receipts
verified, source/PR test-merge trees identical. Own review explicitly labelled;
ordinary merge and remote-SHA receipt tracked in PR37, not a production rollout.
No production change; O_EXCL-only product failure publication remains a documented
future compatibility limitation, not permission to change it now. No recorder
architecture or Gates A–C work; PR36 NO_GO_PREFLIGHT / RU CAUSE_OPEN unchanged.
[Report](releases/2026-11-14-attribution-failure-publication.md).

**RU compact transport continuation — NO_GO_PREFLIGHT / sourceea19c1d7, PR36.**
The selected single direct-output format is measured and rejected BEFORE full
implementation:82896B histogram demand /32768B ring; controlled quota pause loses
1219 of1871 attempts, directly accounted by helper return + independent terminal
maps. Final source also rejects two unpaced transport microbursts; no favorable-phase
or paced replacement of admission. This microtest is not Gate A's original64 fsync
pairs. Gates A/B/C and full overhead remain NOT_RUN after the authorized preflight
rejection.90 scoped tests/6264 collection PASS, hosted results separately tracked.
[Decision](releases/2026-11-14-ru-compact-transport-qualification.md).
Single proposed next, NOT_STARTED: separately decide architecture only after a
verifiable worst-quota-pause byte bound within32768B (all headers/events included,
no hidden queues). Any future admission still requires original64+64+64, real
lifecycle controls, first-failure/drain and the ENTIRE frozen matrix. No automatic
architecture search, RU capture, host replacement, persistence or limit change.

**RU attribution v2 identity/readiness continuation — NO_GO, source417edbe2 / PR35.**
Selected continuation over PR34/41ada7cf now has verified attach/fences, generation
lifetimes and exact ledger accounting. Original burst still FAIL:64 successful
fsync,128 producer phases,17 enter/16 exit/16 pairs retained;1398 window events lost
upstream of parser. Same32KiB ring/10%quota; no admission pacing or limit increase.
Pipe drain/first-failure checks pass independently. Paced lifecycle diagnostic is
not INITIAL_GATE_PASS. Full frozen kernel matrix and matched overhead NOT_RUN after
the failed burst gate, not silently accepted.73 scoped checks/6247 collection PASS;
hosted CI remains separately reported. No RU access/production/persistence changes.
[Decision and receipts](releases/2026-11-14-ru-attribution-v2-qualification.md).
Its then-proposed compact transport was subsequently selected and negatively
qualified at the feasibility gate above, within unchanged limits.
Completion gate: original64 enter+64 exit+64 unique ledger pairs, real allocation/
reuse/partial controls, immutable first failure,≤8s drain, then ALL frozen kernel
scenarios and matched overhead. No third RU capture or automatic new architecture.

**RU-FIRST-FAILURE-ATTRIBUTION-QUALIFICATION-1 — completed negative admission / NO_GO (PR34).**
Exact-kernel/BTF KVM candidate fails the first clean gate: zero allocation generation
for162 request events and12/64 fsync coverage. First failure/pipe drain preserved,
complete=false; advanced real scenarios and complete overhead qualification NOT_RUN.
60 scoped checks PASS; no production deployment or third collection. See the
[qualification report](releases/2026-11-14-ru-first-failure-qualification.md).
Its proposed bounded producer identity and verified attach/terminal coverage redesign
was separately selected and completed as v2 above on the same disposable fixture.
Gate before full matrix:64/64 fsync, lifetime identity under reuse/partial completion,
no unexplained loss, first-failure/8s drain and unchanged resource ceilings. No
automatic second architecture, RU capture, timeout change or server replacement.

**RU-PERSISTENCE-PRESSURE-1 / final offline analysis COMPLETE, CAUSE_OPEN (PR33).**
Provenance, deduplication, retained-vs-aggregate statistics, serial-sample bounds and
refined CPU202.841517ms cost stop verified;38 analysis/observer checks PASS. First
349.878s/refined1171.448s include no new deadline failure. Refined counters cover
only14:54–15:00UTC; historical8s failure attribution is absent, not reconstructed
from healthy samples. No product fix/deployment/third capture is justified or made.
[Completed evidence and decision](releases/2026-11-14-ru-persistence-pressure.md#final-analysis--complete-cause-remains-open).

**Retained selected-task contract: RU-FIRST-FAILURE-ATTRIBUTION-QUALIFICATION-1.**
Outcome NO_GO above. Scope was isolated qualification of a bounded event-driven recorder that
distinguishes watcher off-CPU/reclaim, vda queue/completion wait and writer-cgroup
activity at a real first failure, without full procfs polling. Gate: controlled
isolated wait-class cases, exact first-failure/terminal-tail retention, no secrets,
measured cost within original200ms CPU/10s wall and10% CPU/256MiB/no-swap/time/file
limits. Failure to fit is a completed NO_GO, not a limit increase. No production
capture is authorized by qualification; no provider-blame or replacement decision.
CI PR32 stays closed; appimagetool/readiness follow-ups remain separate.

**CI-RUNNER-COMPLETION-1 — COMPLETE / CI_ONLY, integration PR32.**
Sourcefd1d8794 qualified:31 local checks/6203 collection; phase0/tests132506529152
full step507s and subsequent cargo PASS; Linux control132506529441 full step519s
and subsequent GTK/render/recovery/package/extracted checks PASS; final actual
failover/auth/offline/revocation132506528873 PASS. Exact test-merge tree matches
qualified source. Diagnostic60b3ff87 proves all inner processes/pipeline exited0;
hosted processing of megabyte collect-only console lines continued until timeout.
Bound only console representation, retaining full artifact, real exit status and
all tests/pins/locks/contexts/25min timeout. No production deployment.
[Evidence, receipts and integration](releases/2026-11-14-ci-runner-completion.md).
Not whole-CI green: Client builds/linux132506592194 HTTP403 fetching appimagetool;
earlier push failover build132506280739 failed unchanged readiness attempt-count
assertion within150ms. These separate failures remain visible; no blanket rerun,
assertion relaxation or silent repair. Follow-up needs explicit selection.
The former RU analysis checkpoint is complete above; CAUSE_OPEN remains. No automatic task start,
observer restart/extension, payment-provider, card-refresh or Android work.

**RU-PERSISTENCE-PRESSURE-1 — retained scope/gates and historical collection.**
Scope: authorized RU185.251.89.19 only; diagnose the observed persistence deadline
overruns using actual node125c796a, saved first failures and bounded process/cgroup/
host counters aligned to operation phases. No preventive restart, storage stress,
timeout/lease increase or fsync removal. Closed beta125/paid125/support/notifications
(including baseline/cursor/jobs/guard) stay closed and preserved.
Gate: establish a causal mechanism before a minimal fix, qualify exact artifact over
installed baseline and retain durability/access/crash/expiry/revoke guarantees plus
8/12/120s. Otherwise deploy and verify a finite, resource/file-bounded observation
for the specifically missing attribution, preserving first failure. Current health,
root cause, deployed correction and observation window must remain distinct.
No full-main/PR16/17 redeployment; recovery only after evidence of actual failure,
using the existing RU-only controlled procedure. Replacement is a separate decision.
Observer-only source43eb84eb qualified (27 tests/6191 collection;181.50s/75-cycle
smoke, cost and lease-crossing/actual engine readback PASS), reviewed and merged in
PR29/main59cd72ed. First RAM-only window enabled14Nov14:19:16UTC, stopped after
349.88s on sample CPU306ms>200ms, no gateway failure. Full result extracted.
Lower-cost kernel path qualified181.99s/75 cycles with unchanged limits,29 tests /
6193 collection PASS; PR30 mergededd10793/source38e9f403 enabled14:40:36UTC with
unchanged limits. No extension of the original overall window: normal deadline
15Nov14:18:47UTC, hard ceiling14:19:16UTC. It stopped early on sample_cost_limit;
entry/exit CI extractions retained identical final/start/error receipts. Final analysis
above is complete; the original15November deadline is not a waiting condition.
No specific product correction is warranted by these captures. First747.74ms fsync
capture is retained; it is not an8s failure or proof against a particular process.
No product persistence change is justified by current evidence. Preserve concurrent
legitimate live metadata/enrollment; audited identity keys/device sets are unchanged.
Revised window was running408s at14:47:24UTC, no RU failure; actual engine readback
and lease crossing PASS. Final elapsed1171.45s; no failure/lost events, tracer rc0.
No scheduled extraction/analysis exists. Old readback commands/deadlines remain
historical evidence only; the single next proposal is above. The separately dated
18:27:25UTC health check does not establish continuous historical VPN reachability.
[Task evidence](releases/2026-11-14-ru-persistence-pressure.md).

**CI-RUNNER-COMPLETION-1 — historical entry evidence; resolved separately above.**
Phase0/tests132438099847 completed with external timeout; all three pytest contexts
return0/coverage PASS, subsequent cargo skipped. Linux control132438784552 has the
analogous outer timeout; failover/auth/offline/revocation132438099607 PASS. These
old-source results are not replaced by newer-source qualification. Preserve mandatory
gates for any future RU code change; general CI is not declared universally green.

**SUBSCRIPTION-NOTIFICATIONS-1 — DEPLOYED_VERIFIED13:05UTC14 November.**
PR26 ordinary mergefe6a317c retains separate late-ACK0950bba0 and referenceac3479bf
commits. The owner executed the prepared installer; actual worker/collector/timer,
RU helpers and console delta are installed and enabled. Atomic production baseline
12:48:20UTC excludes4 observed historical events; cursor/highwater4, zero automatic
jobs/messages and one future boundary. Three cycles, controlled restart, independent
panel/source/hash readback and19 protected canonical groups PASS. Backup/isolated
restore and preserved history/identity/request mappings/runtime inode PASS.
Route acceptance is COMPLETE; new real-event delivery remains **NOT_OBSERVED**,
not a reason to manufacture a payment or repeat accepted tablet/support testing.
Collection6164; core422, panel48, reference/package25 and actual failover/auth/offline/
revocation PASS. General CI is not green: Linux control43591863123 enclosing step
timed out25 minutes despite all three pytest contexts returning0; standalone phase0
43591863104 subsequently also timed out externally. No failing test IDs were reported;
no assertion regression is established, and no timeout increase/test exclusion was
made. Client builds PASS, no Android release. Preserve this separate CI follow-up,
not an indefinite repair of the historical suite within this task.
Retain the baseline/cursor/jobs/request mappings and guarded worker on disable or
rollback; never restore an old database. No deployment action remains for the owner.
Payment-provider integration, automatic client-card refresh and RU cause stay
separate and are not started automatically after closure.
[Task evidence](releases/2026-11-14-subscription-notifications.md).

**SUBSCRIPTION-PAID-125-COMPAT — COMPLETE / DEPLOYED_VERIFIED14 November.**
PR23 merged137f85dc; separate PR24 mergedf626fb4a. Canonical108/119/123/125 is loaded
in all three actual serving executables.123 is explicitly newly admitted relative
to installed108/119, not assumed deployed from PR14 source.441 paid/77 panel/38 actual
overlay tests, scoped hosted paid/panel/readiness CI, nonempty backup/isolated restore,
six observations/608s, fresh all-node renewal/panel/support and19 protected groups
unchanged PASS. Current operator path resumed00:55:42UTC. No real payment or APK change.
[Final receipt and rollback](releases/2026-11-14-subscription-paid-125-compat.md).
Dependencies: finish PR23 public125 documentation/merge, then a separate branch
from current main; retain qualified immutable125/sourceb293f9ac and support/recovery
runtime. Explicitly resolve source123 versus installed108/119 before deployment.
Gate: exact canonical125 version/code/APK hash; isolated first payment/renewal/grace,
negative/replay/limit/revoke/access regressions; baseline-preserving executable
overlay and backup/restore rehearsal; merged source; actual loaded policy across
consumers, fresh panel/support health and unchanged protected business records.
No real payment, APK rebuild, user broadcast or transport redesign. Rollback code
and configuration only, never an old ledger over new events. After closure, queue
automatic addressed notifications of confirmed subscription events, not implementation
in this task. RU stop cause remains a separate task.

**SUBSCRIPTION-NOTIFICATIONS-1 — deployed above (former queued scope).**
Automatic addressed notifications of confirmed subscription events, using the
accepted private support channel and authoritative event/binding model. Dependencies:
paid125 delivery above and retained support acceptance. Completed route gate:
confirmed events only, exact recipient, replay/dedup, offline delivery and truthful
delivery/storage status; no speculative payment confirmation or unsolicited test send.
The owner's14 November request authorized this task and server automation; actual
new real-user storage is a separate NOT_OBSERVED observation, not implied by the gate.

**CI-COLLECTION-NAMESPACE — collection/local regression PASS14 November.**
Before correction, generic phase0/Linux inventory exited2 due to colliding root/
desktop `test_chat_service.py` names. Fixed separately without dropping tests:
initial6149 collected/24 scoped PASS; final notification head6164 collected PASS.
The three entry-main messenger-reference failures are now fixed by the explicit
accepted support delta, preserving original106 hashes (25 reference/package PASS).
Full hosted CI remains separately unaccepted as described above; scoped paid125
gates remain distinct.
RU recurring-stop cause/replacement remains separate, not resolved by policy delivery.

**TABLET109→125 — PASS — подтверждено пользователем14 November.**
Real tablet download/install through the in-app update button succeeded; former1–2%
interruption did not recur. No repeat required; no instrumental installed-SHA/full
data-equality or beta113 root-cause claim. Public/invitation/updater125/catalog8 and
owner installation are accepted. [Receipt](releases/2026-11-13-android125-publication.md).

**ANDROID125-PUBLIC-20261113 — owner-selected, COMPLETE.**
Qualified immutable125 is public13 November14:26:54UTC: exact hosted/source/artifact
and original signer, locally signed optional catalog8, preserved113 downloads and
prior metadata backup. All publication gates PASS:56 scoped tests, guarded static
publication, matching invitation/CSP/legacy/v2, full verified-HTTPS APK/source hashes,
unchanged protected records and backend/transport processes; one nginx HUP only.
Current public/invitation/updater125/catalog8; owner already installed125. No forced
install, all-users-installed claim or new VPN entitlement. Separate public-broadcast,
cold field and RU-cause/replacement gates remain open; no unrelated queued task starts.
[Current release receipt](releases/2026-11-13-android125-publication.md).

**AMSTERDAM1-HEALTH-20261113 — owner-requested read-only check COMPLETE.**
Gate: canonical NL1 target/pinned SSH, stable active transports, fresh applied
readback/exact persisted TCP users, actual admission renewal beyond initial expiry,
independent endpoint reachability and fresh panel evidence. Three samples/131.591s
PASS, renewal1794573284→1794573419; no current failure or observed storage-pressure
stall. No remote changes/repair indicated by this window; phone VPN traffic remains
NOT_RUN. This does not close RU's cause/replacement or begin any queued task.
[Amsterdam1 current receipt](releases/2026-11-13-amsterdam1-health.md).

**RU-INCIDENT-20261113 — owner-requested recovery complete; RECOVERED_CAUSE_OPEN.**
Dependencies: exact accepted node125c796a/gateway9023d2c3, policy108/119, retained
decisions/deny/expiry, support-only HTTP16d96eb7 and current authoritative registry.
Gate: preserve the first failure/current protected state; RU-only fence and handler
drain; validate retained state; sequential unchanged-runtime start; restore exact
command map; observe past the120s lease with actual renewal, exact engine/persisted
readback, stable PIDs/restarts and unchanged protected data. No rollback of live DB.
Gate PASS13 November: six samples/197.795s,64 records/20 allowed, renewal
1794571181→1794571389 across initial expiry, no new failure; panel RU snapshot `ok`.
This recurrence is a decision-state persistence deadline9.259661s/8s, accompanied
by host disk/swap/memory pressure. Exact resource-pressure source remains unproven;
watcher-only restarts still do not recover stopped AWG/TCP. USER_TRAFFIC NOT_RUN.
Do not weaken8/12/120s, remove fsync, redeploy failed PR16/17 or call a restart FIXED.
Next corrective boundary is storage/resource-pressure attribution or a separately
qualified persistence/recovery correction. RU replacement remains WAITING_FOR_HOST.
No queued support/broadcast/payment/desktop task is automatically started here.
[Current RU evidence and limits](releases/2026-11-13-ru-recurrence.md).

### Retained support acceptance

**SUPPORT-CHAT-1 — core physical exchange with user tunnel OFF CONFIRMED12 November.**
Owner confirmation plus actual panel IPC: one `verified` binding/thread, outgoing1
with signed `recipient_stored`, incoming1 durably `received`; worker active/restarts0.
Do not repeat installation, enrollment or the basic round trip merely to reproduce
accepted evidence. `recipient_stored` is storage, not read. No live send in this check.
Owner explicitly confirms «туннель был выключен» for the corroborated exchange.
The user-tunnel-OFF physical condition is closed on owner testimony plus the earlier
backend delivery/storage receipts; no new automated network/phone probe is claimed.
Do not repeat this accepted exchange or assume a particular Wi-Fi/mobile network.
The owner's short confirmation does not prove complete historical-data equality,
offline/restart/closed-browser conditions, expired-subscription behavior or cold
no-cache bootstrap. Preserve existing isolated PASS results at their actual scope.
Public Android broadcast delivery remains a separate NOT_RUN production gate.
[Owner confirmation and backend receipt](releases/2026-11-12-android125-owner-install.md).

### Completed owner update — retained evidence

**ANDROID125-OWNER-INSTALL — owner-requested update COMPLETE12 November13:06UTC.**
Qualified immutable signed125 replaces physical123 in place: package, signer,
installed bytes, unchanged UID/first-install/data directory and normal launch PASS.
No source rebuild, new signing, public/invitation/catalog change or live message.
MIUI UI restrictions were not bypassed. Physical history/settings/cryptographic
identity preservation remains an owner UI check; unchanged Android package identity
is not proof of chat-content equality. Subsequent owner/backend evidence confirms
support enrollment and the core round trip; user tunnel OFF is now owner-confirmed.
Do not reinstall125 or advance public-broadcast/cold-bootstrap/traffic gates from
the installation result. [Receipt](releases/2026-11-12-android125-owner-install.md).

### Previous RU incident — historical recovery, cause still open

**RU-INCIDENT-20261112 — availability RECOVERED_CAUSE_OPEN; recovery gate complete.**
Historical12 November result; superseded by the13 November recurrence above.
Dependencies: exact installed node125c796a/gateway9023d2c3, unchanged108/119 policy,
retained decisions/deny/expiry and currently installed support-only HTTP16d96eb7.
First-failure evidence now identifies slow synchronous persistence in this occurrence;
it does not resolve the older query-boundary incidents or establish the storage cause.
Recovery gate: preserve failure/configuration/protected DB fingerprints; fence only
RU with NL command entries and central timer unchanged; stop/PID0/no handlers;
validate retained state; sequentially start the same bytes; restore exact command
map; observe beyond120s admission renewal with fresh applied readback, exact persisted
TCP users, stable PIDs/restarts, no new failure and unchanged protected data.
Controlled restart and six-sample196.377s observation/comparison PASS, including
actual renewal1794480005→1794480176 across the initial lease,63 records/20 allowed,
exact persisted TCP users, stable services and unchanged protected data. Panel has
fresh `ok` RU data. No client traffic acceptance is inferred from this or HTTP200.
Do not deploy the previously rolled-back PR16/17 candidates or weaken8/12/120s
and durability to hide delay.
Next corrective boundary: isolate storage/fsync latency and qualify any persistence
change separately; replacement remains WAITING_FOR_HOST. No automatic new task.
[Current incident and limits](releases/2026-11-12-ru-recurrence.md).

### Retained implementation — support network/field boundaries

**SUPPORT-CHAT-1 — backend ENABLED; core owner-phone exchange confirmed above.**
Operator entry: device card → «Сообщения · личная поддержка»; replies `/messages/`.
Completed: chat-only service identity, authoritative binding collector, encrypted
worker/outbox, existing owner permissions, CI/review/ordinary PR20/21 merges,
backup with separate restore, runtime overlay and actual restart/stop-start IPC gate.
The systemd socket-directory defect is fixed with RuntimeDirectoryPreserve=yes;
scoped runtime CI43055427259 passes without rebuilding unchanged Android125.
Isolated exchange, offline/dedup/closed-browser replies and existing124 evidence are
preserved;125 API27/35 actual admission renewal and audience checks also pass.
Installed panel50de6f25/database0013; RU HTTP support-only16d96eb7, not full main.
Signed125 from qualifiedb293f9ac is public since13 November and installed over123 on
the owner phone; installed bytes/signer/package identity/launch PASS12 November.
Tablet109→125 update is user-confirmed14 November. The owner binding and addressed round trip are verified; remaining
physical scope is retained-history/settings confirmation; tunnel OFF is confirmed.
The panel still explicitly blocks unenrolled legacy recipients; no guessed binding.
Public Android announcement delivery remains a separate NOT_RUN production gate:
isolated audience checks do not authorize a broadcast. Cold no-cache/allowlisted
bootstrap remains separate from ordinary Wi-Fi and expired synthetic subscription.
Owner round trip is confirmed; host reboot/startup ordering remains NOT_RUN.
Root979MiB→2.5GiB after1.557GB old build-cache cleanup, final2.3GiB; preserve artifacts.
Next global tracks remain separate: confirmed subscription-change notifications;
payment partner selection/integration; cold no-cache restricted bootstrap/recovery
field gate; RU replacement WAITING_FOR_HOST and open stop cause; later Windows/Linux.
[Current record and remaining gates](releases/2026-11-11-support-chat-125.md).

### Previous completed activation — public announcements

**SYSTEM-MESSAGES-1 — owner-authorized activation complete11 November13:17 UTC.**
Owner requests sending system messages. Reuse the existing public service-events
API/feed and the owner's panel login, not a clone of the phone's private identity.
Scope: compose → immutable preview → explicit platform/audience confirmation → durable
queue → external scoped publisher → exact public-feed readback. The public feed cannot
target only the owner's phone or receive private replies; use SUPPORT-CHAT-1 for that.
Dependencies: existing notices authorization/idempotency/feed contract and preserved
panel users/history. No beta124 installation or separate chat sender is required for
this feature. Do not grant a phone role or publish a test announcement automatically.
Gate: view/send/CSRF/actor/content-bound preview, stable ID after ambiguous outcomes,
bounded TLS/no-redirect/no-token-in-web, actual browser and isolated HTTPS/store path,
panel regression/migration/packaging and scoped hosted CI/review/ordinary merge.
Activation requires disk headroom, fresh consistent backup with separate restore and
an external least-privilege publisher credential; actual broadcast separately requires
an explicitly approved public text. Enabling the idle publisher is not a test broadcast.
No RU policy/transport work, phone change, new client version or mass broadcast is
performed as part of source qualification. [Report](releases/2026-11-11-system-messages.md).
Local gate:295 panel tests (44 new),38 existing announcement/CI-contract checks,
migration drift and actual1440/390px browser → canonical HTTPS → encrypted Store
restart/same-ID lost-response acceptance PASS. Hosted panel run43020554360 PASS
on19b6ab37, including actual allowlisted image build/check; unrelated Android/support
jobs skipped. Final deployment source4c85cecb passes scoped hosted43023898059,
including the actual Compose boundary. PR18 ordinarily merged asb896b38a under owner
authorization/readiness review; no independent approval is claimed and no protections
were changed. Fresh separate restore matches36 tables/939954 rows. Installed image
50de6f25/database0013, existing-owner authenticated form HTTP200, three containers
healthy and publisher-to-public-feed HTTPS readback PASS. Source hashes237/237 match
the local image; no fixture reseeding, password reset, phone role or ordinary send grant.
Queue0/feed3 unchanged, no announcements sent. Monitoring restored; old image and
private backup/rollback retained. Root988MiB remains a capacity warning, not solved.
Remaining check is an owner-approved public announcement and real-client receipt;
not run automatically because no public text/audience was approved for a test.
Private support/Android124 commissioning remains separate and is not resumed by this
completion. RU transport is active; earlier incident-cause investigation remains open.

### Previous selected task — support production preflight

**11 November production follow-up selected by owner — PREFLIGHT, NOT_DEPLOYED.**
CI43007041835: panel PASS; contracts287 PASS/1 stale UI-pin FAIL. Retain the failure,
review/pin only the four support Java deltas and two additive string resources, then
qualify the corrected head with the same scoped workflow. Do not remove the guard.
The owner requests production and use of their account. Keep the existing panel
login; do not silently clone its Android chat identity into the worker: the protocol
rejects sender=recipient. A separate owner-controlled sender needs explicit resolution.
Current snapshot/isolated restore passes36 tables/929830 rows; initial disk-sort failure
is retained. Disk headroom, scoped hosted CI on the final source, independent review,
ordinary merge, signed124 and verified commissioning remain gates. The owner-only
PR review command `/qualify-support-candidate` requests the existing scoped jobs;
it neither approves the PR nor publishes anything. No broad VPN/G4 rerun is required
for this CI entrypoint. Refresh backup immediately before update, preserve prior image
and all volumes. RU operational recovery is selected separately, not a chat dependency.

**SUPPORT-CHAT-1 — selected, IN_PROGRESS; not installed or accepted.**
Reuse registered device↔chat binding, encrypted history/outbox, existing mailbox,
Android worker/notifications and signed recipient-stored ACK. The local panel outage
reported during development is resolved with the unchanged installed image and
persistent restart policy; this is not a support-chat rollout.
Gate: real panel→official support identity→Android→same card with two synthetic
clients, offline/restart/lost-response dedup, identity/permission/CSRF refusals,
verified official contact, actual notification/deep link and accurate statuses.
Then applicable CI/review/ordinary merge and verified backup/isolated restore before
any local application update. beta123 is immutable; any new client needs a separate
version/artifact and qualification. Production/phone/paid operations are excluded.
RU replacement WAITING_FOR_HOST, RU incidents, paid123 rollout and payment-provider
selection are not dependencies. [Panel availability receipt](releases/2026-11-10-panel-availability.md).

11 November continuation: the API now records explicit support-protocol enrollment
against the immutable official sender; legacy beta123 bindings remain send-blocked.
Source checkpoint includes candidate124, not a release. Actual HTTPS dual-proof
enrollment, ordinary Android worker/UI reply, closed systemd mailbox, notification,
two-client isolation, offline/restart/storage-ACK and same-ID lost-response retry
now pass without role injection. Foreign-sender mailbox rejection and actual browser
permission/CSRF refusals pass. The closed kit's nonroot systemd owner and separate
forced-SSH collector also pass. Minimum supported Friends API27 now passes on Wi-Fi,
including the real button retry after response loss without changing its signed ID.
Next: scoped hosted candidate CI/review/ordinary merge ([draft PR18](https://github.com/Joker20380/family_connect/pull/18)); fresh backup/isolated restore before a local
panel update. Production commissioning still requires an explicitly designated
support identity and separately scoped credentials. [Evidence and kit](releases/2026-11-11-support-chat-1.md).

### Previous selected task — source candidate, no new deployment

**Selected RU TCP-query boundary task.**
Dependencies: PR16 rolled-back deployment receipt6755872599 and exact Xrayd2758a0.
Gate: bounded saved/live evidence; exact-version systemd/native stage discrimination;
before/after wrapper regression, security/package tests and normal hosted review/merge
for a candidate only. Keep8/12/120s, actual set checks and durability. No production
deployment, paid123, phone or NL change. One missing historical boundary must remain
explicit rather than substituting a synthetic cause.
[Scope and evidence](releases/2026-11-10-ru-tcp-query.md).

### Previous selected task — accepted candidate, deployment rolled back

**Selected RU recovery / lifecycle and diagnostic-output fix.**
Dependencies: preexisting incident PR14/comment6751072916, installed PR15
node125c796a/sourcefa0ec71e, unchanged gateway9023d2c3 and policy108/119.
Availability recovery is authorized and verified separately from source work.
Gate: exact-package real-systemd watcher-loss reproduction with production unit
context, bounded unread-stderr regression, retained deny/expiry/security checks,
ordinary hosted review/merge and an immutable RU-only candidate. The candidate
chooses explicit manual RECOVERY_REQUIRED, not automatic VPN recovery. No new
production code, paid123 retry, phone, Android/G4 or paid operations. First trigger
remains open unless supported by original-invocation evidence, not synthetic similarity.
[Evidence and scope](releases/2026-11-09-ru-watch-lifecycle.md).

### Previous selected task — diagnostics delivered; prior traffic preserved

**Selected RU incident follow-up — user traffic and bounded budget attribution.**
Dependencies: accepted PR14 recovery receipt6740402014, exact RU sourceb811547f
and nodef747759c. Gate: separate owner beta123 RU AWG/TCP DNS/verified HTTPS/egress,
restore settings; deterministic pre/post-call deadline cases, immutable packaged
diagnostic candidate, existing systemd/native and applicable hosted checks, ordinary
review/merge. Diagnostics are not a historical root-cause proof or a production
deployment. Keep durable decisions/receipts,8s operation/12s watchdog/120s lease;
no service restart, paid123 retry, NL mutation or new policy. USB-support readiness
may block only physical traffic, not source work. Final identities/results stay in
the PR receipt without a cosmetic post-CI head.
[Scope and completion evidence](releases/2026-11-09-ru-operation-budget.md).

### Previous selected task — source/package accepted; rollout reverted

**Selected SUBSCRIPTION-PAID-123 — exact signed release, source/package only.**
Dependencies: PR13 merged, installed signed123 receipt and owner visual confirmation;
split recovery/routing and existing Android/JNI/G4 acceptance remain closed. Preserve
the two-system-launcher expanded-list limitation without reopening catalog work.
Gate: explicit108/119/123 descriptors, old replay unchanged, synthetic packaged
operator/authenticated HTTP/canonical projection agreement, rejection/limit/revoke
regressions, fresh serving inventories, minimal three-archive overlay, backup/readback/
code rollback plan, ordinary green hosted CI/review/merge. No deployed-policy or real
payment claim; no phone/APK/production mutation. After acceptance, policy delivery is
one separate addressed operation. Future direction: panel ↔ official support chat ↔
Android, not parallel implementation. [Evidence](releases/2026-11-09-subscription-paid-123.md).

### Previous selected task — delivered, physical checks accepted

**Selected ANDROID-APP-VPN-RECOVERY — beta123 candidate.**
Fix the launcher-based catalog and preclaim rejection/owned cleanup independently.
Gate: real AppVpnActivity Save → ordinary Connect → ConnectionService rejection →
valid selection → reconnect without process restart; distinct-UID traffic and pending
policy, profile launcher comparison, disabled/shared UID and late-owner regressions.
API31 plus applicable27/28/35, ordinary CI/review/merge and immutable ARM64 artifact.
No owner installation/signing, servers, paid policy, G4, cold or updater changes.
[Task receipt](releases/2026-11-08-android-app-vpn-recovery.md).

### Previous selected task — accepted candidate, separate owner defect

**Selected ANDROID-APP-VPN — per-application Android VPN.**
Owner explicitly removes physical cold/whitelist as a priority blocker without changing
measurements. Gate: one validated local policy, immutable active snapshot across all
engines/Auto/recovery/guard, pending until next explicit Connect; two distinct-UID apps
prove VPN/direct DNS/verified HTTPS and IPv6 contract on API27/35 plus targeted28.
Preserve data on restart/update; empty INCLUDE/package races fail closed. Add only the
Apps and VPN screen, keep UI60; ordinary CI/review/merge and immutable122 candidate.
Production, owner phone, paid policy and adjacent tasks remain outside this task.
[Implementation and runtime evidence](releases/2026-11-08-android-app-vpn.md).

### Previous selected task — completed local panel

**Selected CONTROL-PANEL-REFERENCE-1 — cohesive operator objects.**
Dependency: current main501c94bd, installed Django/PostgreSQL observation panel and
unchanged HMAC/source pins. Gate: one production device URL, bidirectional server
links, deduplicated canonical events, honest rate/reset/gap calculations, separate
source freshness/errors; locked focused/packaged tests, authenticated1440/390px
visual journeys, data-preserving local update, ordinary green CI/review/merge.
TCP/MESH missing per-user metrics stay explicit. No production transport changes,
Android/phone/G4/entry/renewal/updater work; stop after panel handoff.
Implementation/local installation and object journeys complete;248 packaged tests
PASS. Final hosted checks and ordinary merge are recorded in the PR receipt, not
followed by another product task or cosmetic CI-invalidating commit.
[Scope, sources and evidence](releases/2026-11-08-control-panel-reference.md).

### Earlier selected task — closed source/package checkpoint

**Selected ANDROID-CONSOLIDATED-CANDIDATE — beta121 source/package integration.**
Dependencies: main93102333/PR1–9, coldd3cf49c7 and frozen120 evidence. Gate: combine
subscription and cold without changing UI60/settings/trust; strict original-receipt
preflight and manifest launcher regression; isolated119/120 storage preservation,
mandatory Android/release CI, visual review, unsigned ARM64 inventory, ordinary PR
review/merge. No production, phone, signing/publication, entry or paid-policy change.
Final accepted bytes/results are pinned in the PR receipt, not a cosmetic post-CI
head. Stop after candidate delivery; physical COLD and owner installation remain
separately selected operations. [Contract](releases/2026-11-08-android-consolidated.md).

### Earlier task checkpoints — not active NEXTs

**Selected RU-TRANSPORT-RECOVERY-2 — bounded incident response.**
Preserve first-stop evidence before mutation; distinguish historical UNKNOWN cause
from reproduced diagnostic loss. Accepted RU stop/PID0/no jobs/start has restored
availability without changing NL, paid state or policy. Gate: safe pre-cleanup first
failure, real systemd/native failure/retained-deny/recovery test, applicable CI and
ordinary merge, exact RU-only overlay/per-node pin, lease/readback/panel verification,
then physical RU AWG HTTPS and separate RU TCP HTTPS; restore NL1/MESH/OFF.
Own subscription PASS is closed. No automatic restarter or watchdog/lease relaxation;
no payment, APK, G4, renewal, NL rollout or adjacent task. If both physical probes pass
but historical cause remains unknown, use RECOVERED_CAUSE_OPEN, not FIXED_AND_VERIFIED.
[Incident report](releases/2026-11-08-ru-transport-recovery-2.md); final operational
receipt records exact installed hashes and physical results after source acceptance.

**Historical SUBSCRIPTION-USER-SMOKE — three owner checks and docs only.**
Dependency: accepted PR7/main34e29d2c recovery; post-merge Client builds PASS.
Device access BLOCKED at entry: ADB lists no device. Obtain the available owner phone
without taking over parallel cold-provisioning, record actual package/version/provenance
and original node/mode/VPN state. Gate: fresh own subscription without any VPN, small
HTTPS over RU AWG, then separate RU TCP with actual route correlation; restore original
settings/connection. No install, paid writes, server restart/configuration or wider matrix.
Correct obsolete operator/current-status wording independently through docs-only CI/PR/merge.
BLOCKED/FAIL must remain explicit until actual client evidence; real payment and physical
paid/event scenario stay NOT_RUN. [Report](releases/2026-11-08-subscription-user-smoke.md).

**SUBSCRIPTION-RU-RECOVERY — CLOSED, RECOVERED.**
PR7 merged34e29d2c; RU≥360s then sequential NL and all-node lease/readback/panel checks
passed, compatible operator current restored, protected data preserved. This is not a
new recovery or Android qualification gate. Historical [report](releases/2026-11-07-subscription-ru-recovery.md)
and [final installed receipt](https://github.com/Joker20380/family_connect/pull/7#issuecomment-6713677516)
retain hashes, measurements and the distinct production user-traffic NOT_RUN boundary.

**Owner-selected7 November: correct NL1 background load, bounded operational task.**
Complete:54 scoped checks, read-only live parser preflight and exact systemd/native
gates pass; NL1 node-only archive and persistent mailbox cap applied20:25UTC.
MESH/mailbox PIDs stable,63 applied records/zero drift and60s load improvement verified.
First failed grouped restart/rollback remains recorded. No further implementation is
queued by this task: monitor long-term mailbox footprint separately, without declaring
a leak fixed. No RU/NL2 rollout, subscription mutation, client release or adjacent task advancement.
[Gate and rollback](releases/2026-11-07-nl1-load-fix.md).

**Historical SUBSCRIPTION-ENFORCEMENT-FIX — corrected PR4; superseded operational status.**
Core gate closed by PR5/3683fed3 with six green hosted runs and the real-systemd
receipt. Final panel-only correction removes the hardcoded schema1 label, preserves
historical observations and displays the actual imported schema when recorded.
Its built41-test/readback gate passes; finish ordinary follow-up CI/merge without
changing or requalifying the transport kit, and stop at the same delivery decision.
Base: actual remote main `1cbe8fbf0de1924e9326125e1932078b5b1f56ee`, separate worktree.
Gate: reproduced deadlock/deadline regressions; packaged watcher + exact preflight +
actual systemd/native transitions and real streams; safe first cohort preparation
with unavailable node/lost ACK/restart/replay; noncohort preserved on central outage.
Retain paid108/119/replay/terminal rules, local panel and MESH cert/CRL boundary.
Build a new inventory-bound kit, refresh private delivery/readback/fail-closed rollback,
run applicable hosted checks/review and normal merge. Old v1 archive is forbidden for
enablement; historical receipts remain. Production/ledger/phone/G4/renewal/cold work
are excluded. [Corrected evidence and scope](releases/2026-11-07-subscription-enforcement-fix.md).

**Historical SUBSCRIPTION-TRANSPORT-ENFORCEMENT — PR4 merged, kit superseded.**
Dependency: closed PR1–3/maina258e933, installed108/119 policy and local RO panel.
Gate: canonical decisions, protected AWG/TCP registration and persistent/live sets,
finite leases and explicit open-flow/mux interruption; isolated exact-engine tests,
fresh private mapping/impact/rollback kit, installed local authenticated desktop/390px
visual acceptance, applicable hosted checks and normal PR merge. Preserve existing
MESH certificate/CRL boundary, non-billing noncohort semantics and control HTTPS.
The earlier proposed noncohort expiry on central outage was not approved and is
replaced by explicit first-enrollment preparation in SUBSCRIPTION-ENFORCEMENT-FIX.
Only subsequent owner enablement remains after the gate. No production transport
activation, paid writes, phone/G4/renewal/cold-provisioning work in this task.
[Evidence, recommended profile and exact kit](releases/2026-11-07-subscription-transport-enforcement.md).

**Historical SUBSCRIPTION-PAID-119 — CLOSED, PR3 mergeda258e933 and installed.**
Dependencies: closed PR1 and PR2/main5197563, accepted unchanged ARM119 artifact.
Gate: explicit108/119 descriptors; matching authenticated latest pair/hash; exact
legacy replay; canary/demo108 preserved; isolated real packaged CLI/server tests;
green applicable hosted CI/review and ordinary merge. Then minimal serving paid-only
overlay, verified nonempty backup/code rollback, installed private operator policy/status,
collector source pin with unchanged HMAC and fresh authenticated panel readback;
paid/identity fingerprints must match across the deployment interval. No real payment,
cohort/period/identity changes, Android requalification, G4/renewal or decision B.
Final CI/merge/install receipts go in the task PR, not a cosmetic documentation-only head.
[Execution contract](releases/2026-11-07-subscription-paid-119.md).

**Historical SUBSCRIPTION-OPERATIONS — CLOSED, PR2 merged5197563.**
Dependency: closed PR1/main9d05c0f and existing local collector/importer panel.
Gate: actual read-only observations, separate production subscription display without
web SSH/DB secrets, preserved synthetic guards/local data, real-CLI isolated checks,
paid-aware backup rehearsal and [canonical RU guide](operators/subscriptions.ru.md).
Policy proposals119 eligibility and unified AWG/TCP/MESH enforcement remain proposals;
do not change baseline108/cohort/identity, installed APK, G4 or production transport.
Completion evidence: [7 November operator report](releases/2026-11-07-subscription-operations.md).
Local read-only view/automatic collection and real nonempty isolated backup rehearsal
are verified; coherent snapshot/archive-origin/attempt-clock and guide corrections proceed
through final-head hosted checks and the authorized ordinary PR2 merge. Final receipts
stay in PR2, not a documentation-only follow-up head. This is
not permission to activate a paid device, change either proposed policy or merge/redeploy
unrelated work. No additional Android qualification is opened.
Earlier integration paragraphs below retain checkpoint history only: PR1 is merged,
not an instruction to resume CI repair or repeat Android qualification.

**Historical SUBSCRIPTION-INTEGRATION-1 — CLOSED by merge9d05c0f.**
663377e passes all client/runtime gates and phase0; control stalls in dependency
setup, not tests. Apply the already verified voice mirror repair to that job, then
finish its real check and the complete final-head CI. No additional qualification.
Full-suite/context and Linux candidate gates passed on360cc26. Repair only the
repeated voice-runner APT mirror timeout, then require actual final-head checks;
do not restart closed source investigations or relabel infrastructure cancellation
as an assertion failure. Record final receipts/merge in PR1 without a docs-only head.
Finish the remaining concrete1d4 fixtures and invitation-dispatch synchronization,
including protected relocated Python and its real sanitized runtime probe,
then require final-head hosted PASS and normal merge. Exact retained snapshot and current
unbound renewal package must be supplied, not skipped. Do not repeat closed native or
messenger investigations, change historical hashes or claim emulator/phone acceptance
from a source-review adaptation. Keep receipts in PR1 after the cohesive source push.
Current authorized work includes the complete beta119 source-review guard adaptation
and CI fixture corrections. Finish the actual-head hosted checks and ordinary PR1 merge;
do not open a runtime qualification phase. All152 guarded files match beta119; seven
subscription and three inherited-renewal exceptions are exact reviewed hashes, not new
unguarded files. Historical native/reference hashes remain fixed. Ownership, interpreter,
historical source and process-global fixture isolation must be explicit and every collected
test must run in its declared context. Record final CI/merge receipts in PR1 without a
cosmetic docs-only head. A normal source/fixture failure remains work to fix, not a reason
to stop. Production, G4, paid baseline108 and installed beta119 are unchanged.

Earlier integration requirements and evidence:
Use a separate worktree from current main; preserve the independent bootstrap and
renewal work below. Validate the ordinary server package, complete repository CI and
merge through a PR. Do not redeploy, install, alter paid data or open another Android
matrix. Prepare one existing operator workflow read-only, including its eligibility
and expiry consequences. Installed ARM119 provenance and prior NOT_RUN gates remain.
PR1 base repairs explicitly authorized: update nine Session fixtures and the exact
phase22 fragment; rebuild the already accepted native closure, not current carrier.
The pinned `efc13f1c7f27` snapshot reproduces the existing313-file native digest;
historical accepted hashes stay unchanged. Messenger222 and docs gates pass locally.
Linux race/build/package smoke and Messenger PASS on `24de0b2`; no native baseline
qualification or hash replacement was needed. Remaining gates are now concrete:
Client builds/android source-review assertion for ChatActivity, phase0 fixture/root
execution failures, and unfinished control/voice runs. Review these separately from
the three repaired blockers; do not claim merge readiness or silently expand into
renewal/bootstrap policy changes. Normal merge still requires all applicable checks.
[Task evidence and completion gate](releases/2026-11-06-subscription-integration-1.md).

**Completed8 November: authorized owner Wi-Fi experiment; stop at this result.**
Owner chose Wi-Fi; one ordinary Connect on installed frozen120/API31 passed READY,
DNS and verified HTTPS/NL1 egress. Existing identity/chat list and NL1/MESH/P1 settings
preserved; VPN OFF and Wi-Fi ON restored. Cache was not cleared: WARM/direct-HTTPS,
not mobile or cold acceptance. Entry was inactive at Connect after an operator launch
error; that gate remains FAIL, despite successful normal Wi-Fi traffic. Both entries
cleaned up; no production service restart, paid-policy change or updater publication.
APK24a5338a…517ea retains source55525859, not the documentation/main SHA.120 lacks
subscription UI119. Final G4 readback is FULL_CORE_PATH_PASS/exit0, with no new run.
Do not automatically start integration with119, another field attempt or a common release.
[Final receipt and limitations](releases/2026-11-07-cold-field-delivery.md#owner-wifi-final-result-8-november).

### Superseded preparation notes (not active NEXTs)

**In progress: authorized owner API31/119→120 field operation, awaiting phone setup.**
The owner selected their connected API31 phone; this is not the original API28 case.
Exact kit, actual phone signer/root, current NL1/RU trust and device admission pass
preflight. Manifest-listed entry files are staged but inactive; vault check-only passes.
No locator, signature, transfer, install or Connect yet. Phone still reports Wi-Fi and
valid readiness: await manual mobile-only/NL1 setup, preserve cache and label WARM.
Then execute only the authorized bounded entry/locator/finalization/private USB handoff
and manual update/Connect, capturing the outcome and stopping only the new entry.
Do not repeat CI/F/JNI, clear data, change production VPN services or begin another task.
[Operation evidence](releases/2026-11-07-cold-field-delivery.md#owner-api31-operation-preflight).

**Completed: beta120 READY_FOR_CONTROLLED_FIELD_OPERATION.**
Exact Android release-CI42385799106/source55525859 and downloaded ARM64 prebuild
9eae8668…7348c are accepted. Corrected NL1 server3c0487eb/archive5ec255f5…d71cb is
reproducible and passes11 disposable package/finalizer checks. Finalizer pins select
that CI payload only; new locator and signature will have their own final APK digest.
Both CI failures and original local preparation/E/F/FAIL artifacts remain preserved.
Selected scope is Android release qualification plus bounded server package, not whole
repository CI green, G4 or a new Telemost/physical-phone PASS.

**Next only after ONE explicit field-operation authorization and recipient readiness:**
current NL1 profile/certificate/route/backend preflight → new bounded entry → fresh
production locator → minimal asset-only packaging/vault signing → byte/window checks →
agreed private handoff and one ordinary Connect over113 without data clearing.
No blocked-download-page assumption, expired locator, new discovery/import or phone
operation is authorized automatically. All preparation is finished before the finite
entry window starts; no CI/tool build consumes it. Production/public updater/paid119
and user phones are unchanged. No other queued task starts automatically.
[Exact release receipt](releases/2026-11-07-beta120-release-qualification.json) ·
[Operator procedure](../deploy/friends/restricted/COLD_FIELD_DELIVERY.md).

**Completed7 November: API28/emulated CELLULAR-only cold DROP follow-up.**
F/252c87e with unchanged application9bf0272 and JNI17119f00…60c59 passes real Android28
sole foreground/unrestricted CELLULAR, no WiFi/VPN/readiness, fresh synthetic inputs and
exact guest DROP. Direct HTTPS5.002s + RNS6.201s leave18.790s provisioning budget;
fetch validated with7.279s remaining. READY57.565s, DNS/verified HTTPS/egress PASS.
All per-traffic-boundary error/timeout/reason counters stay0, including after NXDOMAIN.
E counter timing is localized, but same-request/underlying-delay causality remains unknown
without E's missing per-request evidence; F is not a claimed fix. No product/native rebuild,
deadline/security change, soak or unchanged retry. Own resources stopped, old evidence kept.
Field gate remains ARM64 + real trust/signature + authorized provisioning entry + valid
pre-Connect locator delivery; x86 synthetic rooms/APKs are not a field release.
The emulator is not the original physical user's carrier; no G4/phone PASS or automatic
next task. Field delivery is a separate controlled gate, not authorized production changes.
[Follow-up evidence and remaining gate](releases/2026-11-07-cold-api28-cellular.json).

**Completed7 November: authorized cold-provisioning positive runtime goal.**
E/14c2b81: no-cache registered synthetic identity → real Telemost provisioning/TLS →
verified encrypted bundle → ordinary MESH READY43.982s → DNS/verified HTTPS/correct
gateway egress. Background-network EACCES is fixed with API27-compatible eligibility
filter/pinning; D/E and targeted regressions confirm the causal correction. Original
example.com NXDOMAIN is observed through both unchanged host resolver and MESH/TUN.
Keep2 observed DNS timeouts/2 Mux protocol-error counts as remaining quality evidence,
not a full stability PASS. No further runtime negatives, release, deployment, discovery,
activation or queued platform task is started here. All own resources stopped; old FAILs
retained. [Final result and exact artifacts](releases/2026-11-07-cold-connect-e.json).

### Historical checkpoints for this incident (not active NEXTs)

**Active7 November: finish traffic confirmation after real cold READY.**
9bf0272/D confirms corrected bind, Telemost provisioning, verified encrypted bundle and
normal MESH READY42.762s. DNS assertion used example.com, which also returns NXDOMAIN
from the gateway host's actual resolver. Keep product/servers/DNS unchanged; use prechecked
api.ipify.org for positive DNS/verified HTTPS/egress, retain Mux counters, then observe the
original target's DNS RCODE through TUN. This is a specific traffic-harness hypothesis,
not an unchanged retry. [D evidence](releases/2026-11-07-cold-connect-d.json).

**Active7 November: API27-compatible network selection confirmation.**
C exposed modern FOREGROUND19 versus API27 hidden18; correct that compatibility edge,
retain filtering/pinning/fail-closed, verify actual bit values on27/28/35. Rebuild managed
only and confirm cold runtime with retained JNI and32-byte raw egress expectation.
No permission expansion, routing override or deadline change. [C evidence](releases/2026-11-07-cold-connect-c.json).

**Active7 November: confirm foreground-network selection correction in cold runtime.**
B localizes Android NETWORK_BIND EACCES(13), not FD duplication: the first enumerated
CELLULAR is background and therefore permission-gated by API27. Filter unrestricted
foreground physical candidates and retain pinned-network fail-closed semantics. Targeted
before/after Java regression passes; real fix confirmation remains pending. Build managed
APK only with accepted JNI; fresh cold inputs and existing runner, CPU observe-only.
[B result and source correction](releases/2026-11-07-cold-connect-b.json).

**Active7 November: localize and repair proven Android socket bind failure.**
The owner removes the single-launch approval constraint; continue evidence-driven
diagnostic/fix/confirmation runs with CPU observe-only and unchanged security/budgets.
First real cold Connect: Go entered; SOCKET_PROTECT_BIND/SOCKET_DENIED before TLS,
selected CELLULAR available, Java IO. Add bounded bind operation/errno to distinguish
descriptor duplication from platform binding. Reuse accepted JNI, compile managed APK
only, then confirm a specific cause; no unchanged retry-until-green or scope expansion.
[Actual evidence](releases/2026-11-07-cold-connect-a.json).

**7 November CPU-override attempt finished; packager repair verified offline only.**
No thermal abort; no Connect: apksigner password-file EOF stops final packaging.
Remove the redundant key-password read;39 targeted tests plus actual offline signing
of both APKs pass. No product/native/readiness/TLS change. Runtime is cleaned up, two
own room objects have unverified deletion, old evidence remains. Additional AVD launch
requires owner approval; do not auto-repeat. Single Connect/READY/traffic gate remains
unexecuted. [Exact result](releases/2026-11-07-cold-cpu-observed-runtime.json).

**Selected7 November follow-up: owner cancels CPU-temperature stop for one new run.**
Use explicit per-run CPU observation-only flag on the same versioned runner. Preserve
raw CPU evidence; other guards/budgets and product source/JNI/Android PASS remain.
38 targeted harness tests pass. Proceed with one fresh cold attempt and existing
native snapshot/READY-traffic gate; no automatic series or old-evidence replacement.

**Selected7 November runtime authorization completed: STOPPED_BEFORE_CONNECT.**
One4854f96 guarded API27 run stops at FINAL_ASSET_PACKAGING on a persisted
CPU_TEMPERATURE_LIMIT frame (Core4/raw91000/max91°C; Package90°C; GPU56°C).
Android-ready/no-readiness/no-VPN, two own provider rooms and verified fresh locator
precede the stop; no final APK install or client Connect/native snapshot/READY/traffic.
Cleanup is verified; room-object deletion remains NOT_VERIFIED. Product6eb61a9,
JNI17119f00…60c59, Android JNI PASS and both historical FAILs remain unchanged.
No further local AVD/guard cycle, MESH patch or threshold increase is authorized.
Next execution requires a separate owner decision on the environment, not another
automatic attempt. [Exact evidence](releases/2026-11-07-cold-guarded-runtime.json).

**Previous selected source repair (runtime authorization subsequently supplied):**
**Selected7 November: bounded harness repair complete; NO runtime authorization.**
One-frame thermal decision/evidence and finite preparation/attempt/cleanup/overall
budgets are implemented in the existing test-helper lineage and versioned runner.
34 targeted tests use fixtures, mocked process boundaries and controlled time only.
Source6eb61a9, JNI17119f00…60c59 and accepted Android JNI PASS are unchanged. The helper
no longer labels lifetime expiry as temperature failure or rereads temperatures for
the stop evidence. The overall watchdog covers the full declared attempt window and
bounded cleanup, and can interrupt a hung sampler/test. No product/readiness/TLS/network
timeouts change. Cold stand remains STOPPED; no AVD/OAuth/room/APK/Connect, new hardware
investigation or automatic next task. Old94°C remains unverified, provisioning unfixed.
[Exact harness scope and limits](releases/2026-11-07-cold-harness-guards.md).

**Previous selected audit, completed atbd0fbe7:**
**Selected6 November: thermal-reader audit only; all cold runtime attempts STOPPED.**
Owner supersedes the runtime continuation with read-only verification of the exact
6096535 readers. Same-input comparison agrees on sensors/units/thresholds; independent
sample domains explain how a watcher maximum66 can coexist with a stage94, but missing
historical watch timestamps/raw inputs/fan data prevent confirmation of a real peak,
sustained heat or sensor error. One60s passive observation is complete, no stress/AVD.
The separate missing-sensor0°C fallback is reproduced and removed in the versioned
test helper with16 focused tests; original as-run files remain immutable. The fixed
helper has no new runtime qualification. A sensors JSON collection limitation leaves
only a later paired sensors/sysfs comparison, not the full minute comparison. Do not
rerun this observation or cold stand automatically to fill gaps. No Connect, rooms,
APK/native build, BIOS/fan/power changes, production/G4 or foreign-process operations.
Accepted Android JNI PASS and the unused single Connect remain unchanged. This result
does not authorize resumption or environment migration; next action is the owner's.

**Prior runtime authorization outcome; not an active launch instruction:**
**Selected continuation6 November21:47UTC: reduced-load thermal stop; migration decision next.**
Fromf7073e6, product6eb61a9/JNI17119f00…60c59 remain unchanged and reused. Accepted
provider-free Android JNI PASS is retained, no native rebuild or host/JVM/race/JNI rerun.
Exactly one initial preflight passes and one own API27 NVIDIA/KVM AVD boots. Cold package/
VPN checks and unmodified clock convergence complete. Before OAuth/rooms/workers, the
existing `ANDROID_READY_NO_VPN_BEFORE_ROOMS` gate measures Package id0/Core2 at94°C
against85°C,41.740s after preflight. The paired1.069s CPU sample is substantially lower
than the earlier attempt: QEMU2.81%, other processes58.01% (100%=one core); no own builds
or workers. The measured thermal limit still fails; individual heat-source causality is
not established. GPU53°C and16279992KiB available RAM pass. Own resources are stopped;
no OAuth, new rooms/inputs/APK, guest blocks or Connect. ONE Connect remains unused.
Do not repeat this host/AVD cycle. The next execution decision belongs to the owner:
environment migration, not threshold increases, foreign-process termination or an
automatic move to a phone/host. Server-worker co-load remains untested. Keep accepted
JNI and immutable artifacts; future finite inputs must be fresh, not previous readiness.
The unchanged gate remains AutomaticConnection200000ms candidate plus separate30000ms
readiness: concrete native reason on failure; DNS/verified HTTPS/egress on READY, no
negatives first. Both old FAILs/19 artifacts, accepted Android PASS andf7073e6 evidence
are preserved. No product, production/G4, admission, public APK, discovery/import or
activation work is authorized. See [measured stop](releases/2026-11-06-beta113-field16-bootstrap.md#reduced-load-runtime-stop).

**Prior request outcome, superseded by the current authorization: retry consumed.**
Original harness incorrectly gave the whole engine30s; corrected AutomaticConnection
receives the production200000ms candidate deadline. The new API27/Telemost run fails
BOOTSTRAP_UNAVAILABLE after1.792s, before challenge response, with198230ms remaining;
readiness30s has not expired either. JNI provisioning lease exists, but native Post
returns no reply; no server TLS/backend event, challenge, certificate, accepted bundle
or native MESH startup is observed. Underlying native error is not exposed: no invented
AUTH/network/slow-provider diagnosis and no claim to have fixed the original delivery
failure. Post-run IO-wrapper diagnostic correction passes37 JVM tests; no second run.
Both FAIL receipts remain separate and immutable. Owned runtime resources are closed;
two exact new provider room objects are privately accounted for, deletion NOT_VERIFIED.
Positive MESH, DNS/HTTPS/egress and runtime-negative gates remain unmet. No automatic
runtime continuation, rollout, discovery, locator import or adjacent queued task.

**Selected field bootstrap continuation — bounded provisioning candidate implemented.**
The isolated uncached dual-block path now reaches real authority issuance, unchanged
validation/encrypted vault, existing Android source owner and actual native MESH traffic.
This is a separate finite-locator source candidate, not an installed beta113 repair.
No production locator/credentials are supplied; missed rotation fails closed. Known
field-network uncertainty, G4 and other branches retain their independent state.
**One next:** localize the real issued-bundle→READY boundary after the first actual
Android/Telemost Connect fails with `Rejected` at30.119s. Protected local vault input
and token handoff succeeded; authentication is no longer the blocker. The corrected
isolated server publishes a finite signed locator; the synthetic authority records
one real restricted challenge/certificate issuance. Android API27 uses real NVIDIA/
KVM, framework/Keystore/JNI and guest-only direct-path rejection, but no NATIVE_READY
or proven delivery/cache completion. Retain the earlier loopback-ICE fixture failure.
Do not repeat an unchanged Connect or extend the real30s readiness budget. Test-only118/x86_64 APK
is built/AVD-installed, not distributed. DNS/HTTPS/egress and negative/ACK runtime
checks remain NOT_RUN. Own processes/sessions are stopped; G4 cleanup and acceptance
remain with the main session. No product code, live service, catalog or policy change.
[Actual runtime attempt](releases/2026-11-06-beta113-field16-bootstrap.md#actual-androidtelemost-attempt-6-november).
Existing source/core PASS remains separate, not runtime acceptance. Preserve the
KVM/NVIDIA requirement and the finite pre-Connect APK asset; missed-rotation recovery
remains unimplemented. Proposed signed-file locator import is a contract only, not
another authorized implementation task or automatic discovery. The owner explicitly
excludes locator import, new discovery and other features from this test.
[Authorized access follow-up](releases/2026-11-06-beta113-field16-bootstrap.md#authorized-vault-access-follow-up-6-november).
[Eligibility receipt and remaining boundary](releases/2026-11-06-beta113-field16-bootstrap.md#androidtelemost-runtime-eligibility-6-november1755utc).
[Implementation, limits and exact receipts](releases/2026-11-06-beta113-field16-bootstrap.md#bounded-provisioning-candidate).
The earlier selected/proposed entries below record completed incident investigation,
not permission for parallel live/G4/ANDROID-APP-VPN work in this branch.

**Selected6 November: separate beta113/API28 field bootstrap diagnosis, not G4.**
The148e212 source/JSON findings stand. A bounded exact113 test now confirms no cold
provisioning route when HTTPS8443 and RNS4242 both fail and readiness is missing.
Actual FriendsAccessAndroid and ChatCarrier entrypoints are exercised with synthetic I/O;
valid-cache selection is a separate model, backed by separate existing native crypto checks,
not evidence of uncached or first-activation success. No product implementation is changed.
**One proposed implementation next:** an activated-device service-only provisioning entry
over the existing carrier and trust, with authenticated rendezvous independent of readiness.
Require the same dual-block case to obtain and validate a real bundle before opening MESH;
do not substitute today's cache-dependent ChatCarrier. First activation is a separate scope.
[Bounded result, test commands and constraints](releases/2026-11-06-beta113-field16-bootstrap.md#dual-direct-path-failure).
Phone endpoint reachability versus Network selection remains unproved. Preserve separate
fetch/owner/cleanup causes; no timeout/AUTH relabelling or speculative diagnostic APK.
Do not start AVDs, touch frozen G4, change production or advance ANDROID-APP-VPN here.
The separately recorded live-renewal follow-up below remains outstanding, not executed
by this source investigation; the product queue is unchanged.

**Selected owner follow-up6 November: restore failed live MESH, not a new rollout.**
Recovery and post-repair traffic are verified: ordinary fleet COMMIT, fresh signed
materials/floor27274, both real Telemost/Family/mux paths, per-node DNS/verified HTTPS
and matching egress. The interlock is installed and the real scheduled service passes
NOOP; existing timers/intervals and ordinary AWG/TCP PIDs are unchanged. Temporary
publisher configurations and own probe forwards are retired; original failures remain.
**One operational next:** observe the next due automatic common renewal before the
current17:58:13UTC expiry, retaining exact decision/readback and both-NL traffic results.
Do not claim it passed from the earlier NOOP. [Repair receipt](releases/2026-11-06-vpn-health.md#verified-recovery-and-live-traffic).
The independently running frozen G4 is not restarted, merged into or accepted by this
live repair; ANDROID-APP-VPN still requires its separate accepted A checkpoint.
All earlier dated preparation/NEXT entries below are historical, not parallel tasks.

**6 November13:27UTC operational warning:** both live NL MESH bootstrap services
FAILED; ordinary AWG/TCP active. Diagnosis/recovery remains separate from isolated G4;
no production mutation or task advancement by this check. Root cause not established.
[Health snapshot](releases/2026-11-06-vpn-health.md).

**Owner-selected SUBSCRIPTION-ANDROID-3 — narrow ARM/ingress gate complete.**
Fixed119 installed in place over118 with explicit owner-phone consent; Redmi/API31
receives fresh own non-cohort state from normal trusted HTTPS without VPN. Real encrypted
restart/cache and subsequent response PASS; actual human Refresh requests confirmed.
Serving archive overlay preserves every unrelated member; targeted deployment/readback
and46 focused tests PASS. No paid row/event exists for this identity, so physical paid
snapshot/notification/dedupe remains NOT_RUN; do not manufacture a payment to close it.
No publication/merge or automatic successor. Whitelist/COLD_BOOTSTRAP_GAP, natural expiry,
UI identity switch and prior mixed-network gate remain separate; G4/renewal untouched.
[Installed candidate, evidence and rollback](releases/2026-11-06-subscription-android-3.md).

**Owner-selected SUBSCRIPTION-ANDROID-2 — narrow task complete, ARM119 candidate retained.**
Real UI/save/automatic delivery/notification/tap/dedupe passed on the isolated API35
stand. Source `b2a37fe98929` ordinary source-bound ARM64 Friends build, existing-key
signature,26 focused Gradle tests/lint and artifact inspection PASS; no publication,
merge or owner-phone action. Next separate gate: authorized dedicated ARM retained-data
installation plus trusted candidate ingress. Preserve previous runtime limitations;
no automatic continuation, G4 action or hidden background acquisition.
[Current task and gates](releases/2026-11-06-subscription-android-2.md).

**Owner-selected SUBSCRIPTION-ANDROID-1 — bounded runtime complete6 November.**
Independent feature worktree, not a G4 continuation. Source `934867678f99` pushed and
remote-verified, own backend/AVD stopped; evidence retained. API35 NVIDIA/KVM diagnostic
APK build/Chaquopy, real local HTTPS, Keystore/restart, canonical state/event display,
permission/dedupe and cold/warm navigation pass; checked-exception compilation fixed.
Mixed-underlay test-origin failure retained, stable Wi-Fi path qualified. Remaining
independent gates: production-equivalent test ingress, ARM/release, physical whitelist
and normal activated-service scheduling (notifications were exercised via the existing
worker, not proven as automatic new-event delivery). No deployment/merge/full acceptance,
G4 action or automatic next task. [Exact results and reproducible scope](releases/2026-11-06-subscription-android-1.md).

**Independent owner-requested parallel subtask6 November — SUBSCRIPTION-CLIENT-VIEW**
under `ANDROID-CONTROLLED-BETA`, not a replacement for the existing G4 critical path.
Isolated source/integration candidate from checkpoint `47ef0463bd39`: authenticated
schema1 personal HTTP read, canonical snapshot/event, explicit UI refresh and existing
encrypted projection/notification fences;84 focused Python +26 pure JVM checks PASS.
Dependencies reused: canonical paid_beta records, Friends identity, encrypted chat store,
ChatRuntime/ChatNotifications and the existing protected HTTPS underlay.
The owner-authorized minimal API closes the prior missing-contract dependency in source;
registration status and public notices remain unchanged and never imply paid entitlement.
Completion gate remains OPEN: separate review/merge and controlled backend ingress/runtime
qualification, then Android build/Keystore/restart, permissions, cold/warm notification
navigation and offline/time/expired-VPN checks when resources are free. No further API
redesign is required to start those checks. No automatic continuation, G4 action, native
rebuild, release or deployment is authorized by this entry.
[Contract, test commands and deferred gates](releases/2026-11-06-subscription-authenticated-api.md).

**5 November11:29UTC operational readback complete:** all ordinary VPN services
and both NL bootstrap active; seven recent AWG peers, no sampled TCP443/8446 sockets.
No implementation priority change or stability acceptance. RU disk gain retained;
brief CPU steal11% is observational. [Snapshot](releases/2026-11-05-vpn-health.md).

**4 November22:54UTC operational check complete:** no sampled overload, RU cleanup
gain retained; AWG/TCP and both NL bootstrap active. No unique-client or MESH stability
acceptance claim; selected task unchanged. [Snapshot](releases/2026-11-04-vpn-health.md#2254utc-refresh).

<!-- Android113 MESH incident 20261104 -->
**One active next6 November12:43UTC:** G1/G2/G3 isolated scope remains PASS; read the
final result of the existing c8eb8b9/bfff97d G4 run when its real-time bounds complete.
Read-only inspection finds RUNNING/WAITING_FOR_RENEWAL_1, fresh both-NL traffic,
zero renewals and no final exit/receipt; due13:13:02UTC remains a schedule, not a result.
No duplicate or unchanged-package rebuild. Legacy and late
API27/API35 receipts are saved and all own AVDs stopped. Preserve original failures
and the separate unresolved API35 VPN-control observation. A is not yet accepted;
only after G4 PASS save an independent accepted A checkpoint, then ANDROID-APP-VPN.
All dated NEXT entries below are historical; production/release remains unauthorized.

**One current next12:05UTC:** finish API35 late-owner runtime with the corrected
owned modem-loopback prerequisite; retain paired legacy and corrected API27 PASS.
Keep the same network-service/clock/NVIDIA gates and preserve all earlier FAILs.
Then reconcile existing G4; do not duplicate it or start B before accepted A.

**Current next:** qualify the corrected test-only HTTPS adapter with the remaining
late-owner API27/API35 cases, one NVIDIA/KVM AVD at a time. Preserve the new API27
EMFILE FAIL and deterministic EOF reproduction; do not rerun unchanged expectations
blindly. Retain paired legacy PASS and the independent frozen G4 still running.
A remains open and ANDROID-APP-VPN remains gated; earlier NEXTs are history.

**One active next6 November11:41UTC:** retain paired legacy Android PASS; finish
the corrected late-owner cases sequentially on NVIDIA/KVM, then reconcile the
already-running frozen G4. Preserve original API35 timeout FAIL, original full-run
FAIL and expiry PASS. No duplicated stand, new package, accepted A or B yet.
Earlier NEXT entries below remain historical.

**Execution refinement:** keep the original API35 data-path timeout open; decouple
late-case fixture coordination via the existing underlay helper, without changing
product delivery or assertions. Finish paired corrected late/legacy cases while
the existing G4 runs; no new package or B. Earlier NEXTs below remain historical.

**One active next11:13UTC: finish remaining A, not B.** Retain API27 late-owner PASS
and API35's real control-route timeout FAIL; localize the latter without changing
expectations. The explicit legacy fixture now passes native preflight, but paired
Android HTTP/cache/owner cases remain NOT_RUN. Reconcile c8eb8b9 G4 when it finishes;
do not duplicate or touch its running resources. All earlier NEXTs below are history.

**Current execution:** c8eb8b9 G4 runs independently on immutable bfff97d artifacts.
While it waits, run the existing Android late-closed-owner scenario on API27/API35
sequentially with NVIDIA/KVM; legacy remains missing. No B before accepted A.

**One active next6 November: complete remaining A, retaining finished-run results.**
Expiry52c91f5 PASS after two guarded real post-expiry resumes; do not rerun it.
Full37ffc2c FAIL only at the post-recovery assertion's stale profile path: retain
both successful renewals and real crypto/lease traffic crossing, fix canonical
lookup and qualify the unfinished full path on unchanged bfff97d artifacts.
G3 legacy/too-late still requires actual HTTP/cache/owner/native cases on API27/35,
one NVIDIA/KVM AVD at a time. No A acceptance or B before all required scenarios.
[Final receipts and exact unexecuted boundary](releases/2026-11-06-mesh-frozen-run-results.json).
All older NEXT entries below are history, not simultaneous instructions.

**One active next00:06UTC: finish A on the recorded frozen combination.** Preserve
the completed bfff97d root/package/native/snapshot evidence, await and reconcile its
real G2 expiry repeat and G4 renewals, then close the remaining actual G3 legacy/late
delivery cases. Do not replace those results with unit PASS or start B early. Current
test-source IDs are37ffc2c(G4) and52c91f5(expiry); runtime stays bfff97d. No new release,
owner-phone, production or paid operation; all older NEXT entries below are history.

**Current G1–G4 next: finish the two real-time qualifications, without B.** The
bfff97d/37ffc2c full path is running. Actual d968ddd successor expiry reached a safe
preflight block, but the original assertion prevented its required second resume.
Retain that FAIL; qualify the allowed stable-block outcome on the current frozen
package with unchanged canonical profiles/processes/journal and actual expired
bounds, not by accepting arbitrary FAIL_CLOSED. G3 legacy/late still remains.

**One current next: complete the fixed frozen G4 harness on bfff97d artifacts.**
Early two-NL traffic and artifact-enabled affected native race now pass. Retain the
interrupted pre-renewal attempt; the harness must wait for both sampled generations
before evaluating their next-delivery deadlines. Root/package regressions and real G2
expiry are running; G3 legacy/late remains missing. No accepted A checkpoint or B yet.
All older dated NEXTs below are superseded, not independent tasks.

**Current next23:36UTC: freeze and qualify the bounded repeated-seed candidate.**
Source uses the existing SeedManager loop and publisher, with explicit opt-in and
unchanged release defaults. Artifact-enabled bootstrap race checks pass. Build its
own immutable package/driver, run both-NL traffic preflight, then the corrected8h
G4 path with actual delivery-window assertions. Reconcile G2 expiry and missing G3
legacy/late cases before A acceptance; B remains gated. Earlier deltas are historical.

**One current next23:28UTC: repair the proven G4 seed/delivery budget boundary.**
Preserve the first fd7562c renewal and the stopped-run receipt. Existing SeedManager
has only two generations; the8h/1h stand cannot outlive its5h seed horizon, and its
observed next eligibility exceeds the client deadline by61s. Implement a genuine
long-lived lifecycle through the existing runtime/publication boundaries, without
another signer/writer/timer authority or changed security TTLs. Then freeze and
requalify G4; reconcile the independent G2 expiry and remaining G3 legacy/late cases.
A remains unaccepted and B gated. All dated instructions below are historical deltas.

**Current next after23:00UTC: finish the same G1–G4 qualification.** API27/API35 now
pass positive successor delivery, delayed application completion across owner replacement,
and explicit new Connect during partial publication. Next missing G3 runtime cases are
legacy peer without exchange and too-late delivery; reconcile the running real-expiry G2
and full-core G4 results before an independent accepted A checkpoint. Only then start B.
The dated continuation updates below are historical deltas, not additional active NEXTs.

**API27/API35 owner-race subscenario is now complete.** Preserve038b66a and its exact
receipt, including API27's old wrapper exit1. Finish the current partial-publication
new-Connect case with real clock preflight and credential-field comparison, then the
legacy/too-late G3 cases and G2/G4 results. No independent accepted A checkpoint yet.

**Owner-race qualification continues on the same frozen runtime.** API27 exercises
actual HTTP → delayed cache import → closed owner → new explicit owner/native traffic.
Finish the sequential GPU API35 case, retain the runner postcondition failure separately,
then qualify partial-publication new Connect, legacy peer and too-late delivery. G2/G4
wall-clock jobs remain authoritative; B still waits for an independently accepted A.

**Both API27/API35 positive partial-publication deliveries now pass on GPU.** Preserve
their exact artifact/bounds receipt. Next within G3: actual delayed HTTP completion
after Disconnect/owner replacement, then remaining new-connect/legacy/late-delivery
cases; retain the running independent expiry/full-core checks. No A acceptance or B yet.

**API27 positive HTTP/cache/owner/native successor now passes.** Retain the650s receipt
and normal publisher evidence. Finish the sequential API35 GPU run and remaining actual
HTTP/owner/late/legacy scenarios while the independent G2 expiry and full G4 stands run.
This remains the same G1–G4 task, not A acceptance or permission to start B.

**Thermal/GPU correction supersedes the Android waiting instruction below.** Previous
Android sessions ended without successor acceptance. Resume G3 only on one hardware-GPU
AVD at a time, retaining no-egress/trust boundaries; fix the synthetic activation refusal
before another long run. API27 guest NVIDIA rendering is verified; API35's isolated GPU
runtime is not yet verified. Keep remaining G2/G4 evidence and the accepted-A prerequisite
for B unchanged. Do not silently return to SwiftShader or parallel emulators.

**Actual service preflight now passes API27/API35.** Preserve their real sessions through
successor delivery; complete the remaining G3 scenarios and running G2/G4 wall-clock
qualification before accepting A. API35 qualification requires a no-egress namespace,
not an assumed emulator-proxy boundary. No B or release action yet.

**Routed preflight completed:** frozenfd7562c proves normal public-IP HTTPS on both NL.
Run the bounded full-core/lease/emergency harness on these artifacts while completing
actual Android service HTTP/cache delivery; retain older d968ddd evidence separately.
No accepted A checkpoint or B implementation yet.

**Immediate G3 boundary:** qualify normal ConnectionService readiness through the active
VPN, not just direct engine/underlay. Fix the test driver's accidental ServicesOnly scope
and supply an isolated remote origin without disabling local-destination policy. Freeze
and test this combination; retain, but do not relabel, the ongoing d968ddd runs.

**G2 expiry continuation:** retain the bounded wall-clock successor-expiry run alongside
G3/G4; verify two recovery attempts preserve the original COMMIT without expired rollback.

**Android runtime in progress:** retain the running API27/API35 HTTP/cache/native-owner
sessions until the genuine successor window; first owner-connected evidence is not G3.
Complete their delivery/negative scenarios and the running d968ddd long path, then
reconcile remaining G2/G4 scope before an independent accepted A checkpoint. B stays gated.

**Running evidence, not a new task:** monitor `fc-mesh-soak-d968ddd` and its retained
progress receipt through the real due/expiry times; do not replace them with a model.
Finish actual API27/API35 HTTP/cache/owner and remaining G2/full-G4 boundaries before A.

**Frozen5043d72 delta:** G1 and the exercised G2 process/RPC cases pass on the immutable
candidate. Keep actual successor expiry and the full Android HTTP/cache/owner path open.
Run the bounded current-source long harness across two renewals and old crypto bounds;
its outcome must remain separate from earlier999s evidence and emergency qualification.

**G3 preparation delta:** the shared whole-device transport seam and explicitly labelled,
release-rejected Android qualification build are ready for the isolated HTTP/cache/owner
path. This is not G3 PASS; run the actual API27/API35 path and current-package long G4,
alongside the remaining G2 boundaries, before accepting A or starting B.

**G2 current delta:** qualify the fresh pre-delivery reader confirmation fixing acceptance
of a valid receipt from an already-dead gateway. Preserve eight bounded RPC rounds via
parallel cleanup and1395s+lateness. Continue remaining G2 expiry/G3 Android/G4 long-runtime
gates within the same incident; no B or release transition yet.

**G1 revoke delta:** the two-NL isolated runtime scenario now passes revoke after COMMIT,
late revoke invalidating approval, real recovered TLS denial, survivor HTTP/TCP/DNS/HTTPS,
and lost-start/idempotent recovery. Frozen9369e65 selected138 PASS/0 SKIP; G1 isolated
scope PASS. Finish remaining G2/G3/G4; no B until independent accepted A. No new global stage.

**Online runtime package continuation — A IN PROGRESS, B gated.** Shared-runtime packet
driver now proves real SeedManager→Family TLS/mux→TCP/DNS/verified HTTPS on both NL,
past15s, with actual supervisor process/socket cleanup. Packaged approval-gated recovery
after gateway replacement exposed and fixes a lost-start-response reconciliation defect.
The earlier frozen8c876e3 SSH/process evidence is retained, not renamed as this run.
Local packet transport is not Telemost signaling/media, exact production gateway or
systemd acceptance. One active step: finish revoke/late-revoke G1, remaining process/race G2,
actual Android HTTP/cache/native G3 and two-successive-renewal wall-clock G4. After A,
save its independent accepted source/package checkpoint before ANDROID-APP-VPN below.
Implementation checkpoint8eeb9f0 is pushed and frozen: selected263 PASS/0 SKIP,
not full CI or accepted A. Actual traffic/restart evidence and artifact identities:
[report](releases/2026-11-05-mesh-online-renewal.md#frozen8eeb9f0-checkpoint-incomplete-a).
[Current package contract](../deploy/friends/restricted/maintenance/ONLINE_RUNTIME.md).

**ANDROID-APP-VPN (bounded Android task, selected8 November, IN PROGRESS).** Dependency:
owner-accepted current launch; historical measurements unchanged. One local ALL/INCLUDE/EXCLUDE policy and immutable per-Connect
snapshot across AWG/TCP/MESH/Auto/guard; active edits remain pending until explicit next
Connect. Gate: API27/API35 distinct-UID VPN/direct DNS/verified-HTTPS/IPv6 routing evidence,
recovery/guard/empty-INCLUDE/package-removal/update tests and renewal-delivery regression.
Cold/whitelist no longer blocks this owner-selected task. No production, owner-phone installation,
publication, release/catalog/timer/admission/cohort/paid change in either task.

Earlier emergency-only checkpointb1d17d3 (package blocker superseded above):
**Product milestone: Android MESH operational reliability.** The selected incident
remains within the original stage5, not a new product/PLAN ID. Partial stage6/7 delivery and
implemented subscription accounting do not close gateway recovery or paid launch.
G1 now has a linked, approval-gated quiesced continuation implementation; scoped192 PASS/
1 optional SKIP and root/package292 PASS on5ef0193; follow-up25 targeted tests PASS (overlap).
Mandatory artifact bootstrap PASS, not a current blocker. G1 runtime acceptance and G2 independent-process
faults, G3 actual Android HTTP/cache delivery and G4 qualified package are still pending.
Final sourceb1d17d3 targeted root/package118 PASS; packaged `--mode online` rejects (exit2).
The required entrypoint/current API capability contract is not implemented in the source
capsule; it must not be replaced by disabling the constructor guard. G1–G3 full-path tests
are NOT_RUN and the requested G1–G4 stage is explicitly NOT complete.
**One active next step: finish G1–G4 source/integration qualification in this incident.**
Then, without executing the next stage automatically: (A) exact client/both-gateway/publisher
release artifacts and controlled-delivery preparation; (B) separately approved delivery,
real renewal on both NL, paired-DNS/WebSocket and weak-link/loss/screen-off/mobile-allowlist
acceptance; (C) ANDROID-CONTROLLED-BETA on the newly qualified baseline, applicable access/
revocation checks, explicit roster/opt-in/subscription terms, monitoring and stop owner;
(D) expansion only from connection/drop/recovery/support/cost evidence. Preserve existing
paid/cohort limits and completed internal canary; no new payment or enrollment now.
Desktop parity/iOS/Home Gateway/new providers/servers/acquiring are not dependencies here.

Previous qualification checkpoint (not an independent NEXT):
**Selected continuation — coordinated online renewal qualification, IN PROGRESS.**
Reuse the same incident and single writer; no new PLAN ID or production authorization.
Compatible prepare/commit/publication/readiness and recoverable loss-of-response paths
are implemented behind a source qualification guard. Immutablea8e1db9 two-node native
stand999.12s PASS;55 focused negatives, root/package219 and artifact-enabled bootstrap
race/count3 gates PASS. Next within the SAME incident: finish post-commit emergency
handoff without manual profile/DB/marker edits, complete distributed receipt/cache/crash
acceptance and explicitly qualify current online API packaging. These remain source gates,
not permission to activate. Do not infer whole-stage acceptance from the positive stand
or remove maintenance stop guards. No new production online mode is enabled.
APK118/updater113, paired-DNS/WebSocket and physical/live release gates remain unchanged.
[Current checkpoint and remaining gate](releases/2026-11-05-mesh-online-renewal.md).

Previous completed integration stage:
**Selected bounded stage COMPLETE — runtime integration candidate; STOP before publication.**
Sourcef7d0920/6dcd727/b46bff4 followsd4de324, not the beta113-era queue. Dependency/capture
map, selected-node delivery/native ownership, gateway lease and broker generation integration,
real-time TLS/mux/TCP/DNS/verified-HTTPS continuity and negative/cleanup gates are exercised.
Scoped JVM66 and API27/API35 five checks each PASS; ARM64 local build/packet gate PASS.
Affected native race packages PASS; the mandatory bootstrap gate retains six baseline
diagnostic assertion failures, so this is NOT full-CI or release acceptance. Fix/requalify
that gate before a later release decision; field paired-DNS/WebSocket remain independent.
No new global PLAN ID, deployment, maintenance-stop removal, cohort/paid/boot change or
automatic successor. Online single-writer/durable/crash-reconciled two-node publication
is only the described next stage, NOT executed. Production activation stays outside this task.
[Current integration map and acceptance](releases/2026-11-05-mesh-renewal-integration.md).

Previous selected continuation (superseded by the bounded stage above):
**Selected continuation — field delivery118 and authenticated renewal continuity.**
New owner request authorizes an opt-in version for users on real mobile allowlists;
owner-local reproduction is not a dependency. Existing qualified/signed118 is published
as a separate manual download with matching source; default invitation/updater113/catalog7,
admission and both70e6c0fc gateways remain unchanged. At09:07UTC full HTTPS118/source/113
and unchanged catalog readback PASS. Field installation and restricted
network acceptance are PENDING, not inferred from CI or ordinary-network success.
[Delivery, private diagnostic procedure and rollback](releases/2026-11-05-android118-field.md).
Next within this incident: integrate authenticated successor renewal with client delivery,
gateway lease/authorization monitoring and coordinated publication without stopping both gateways.
Do not remove quiescence guards, extend expiry or pause maintenance as a shortcut.
Paired-DNS/signaling root causes and both-node physical slow/lossy/sustained gates remain
open; no unrelated queued successor is authorized by this continuation.

**10:10UTC native successor-exchange subgate complete, opt-in only; runtime gate OPEN.**
Same TLS/mux/TCP session survives its original leaf/CRL bound using mutual session-bound
Ed25519 proofs and monotonic authenticated credentials; three isolated race repetitions
per bound include DNS. Replay/corruption/late/cancellation negatives and20 repeated
two-generation renewals pass. Five native regression packages pass; inherited bootstrap
assertion failure is reproduced onbea0421. No production handler or Android supplier enabled.
Selected dependencies now: generation-consistent refreshed authorization in the gateway
lease handler and broker monitor; trusted fresh Android/native supplier and bounded trigger;
coordinated eligible online publication with crash/rollback proof. Keep unsupported peers
on the old hard bound and retain quiesced machinery for ineligible changes. Completion
still requires exact platform CI, identical running NL hashes and real scheduled-renewal
traffic on both nodes, plus physical weak-link/screen-off and field allowlist acceptance.
Do not deploy this opt-in primitive alone or replace immutable118 binaries.
[Protocol, actual tests and remaining gates](releases/2026-11-05-mesh-credential-exchange.md).

Earlier09:16UTC native boundary subgate, superseded for implementation scope only: signed
leaf/CRL atomic rotation with one persistent TCP stream, unchanged old security deadline,
authenticated successor handshake, held-request revocation and unsafe-successor denial.
120 repeated race leaf cases PASS;288 native regression leaf cases PASS,20 root/3 optional
harness skips. Production/timers unchanged. Next implement the authenticated in-session
successor exchange, then coordinated eligible online publication and cross-deadline/fleet
acceptance; never substitute a local deadline extension or remove quiescence checks.
[Source-only checkpoint and exact remaining gates](releases/2026-11-05-mesh-renewal-continuity.md).

Previous completed overnight scope (publication prohibition superseded by the new request):
**Selected overnight scope — diagnose paired-DNS/transport failures and execute stability gates.**
Owner authorizes unattended checks; no unrelated queued successor or public rollout.
One118 interruption is now attributed to the existing approved leaf/CRL maintenance:
RU COMMITTED rotation stops both gateways, exact NL2 parent cancellation precedes phone
reliable exhaustion, then normal recovery succeeds. Keep this separate from117's
WebSocket failure and118's paired-DNS timeout; never use NRestarts0 as uninterrupted
process proof. Native binary equality remains70e6c0fc. Completed30-minute observation
is diagnostic evidence, not an uninterrupted PASS after session replacement.
Run focused DNS/media/protection/weak-link regressions, correlate paired DNS before any
correction, and keep actual handset/consent limitations visible. Owner118/public113/catalog7
unchanged; no ad-hoc deadline/expiry relaxation or indefinite renewal pause.
[Overnight evidence and exact gates](releases/2026-11-05-mesh-overnight-checks.md).

Completed00:34UTC: isolated DNS packet stress, production/media race, explicit paced
link matrix,40ms offline matrix and397 root renewal/publication cases; new paired-DNS
authenticated-loss/bulk regression passes20 times under race. This is coverage, not
the missing handset root-cause/fix. Final00:55UTC:150ms matrix and two native compatibility
cases pass (399 Python cases executed; three exact historical fixtures skipped). NL2
post-recovery session is sampled healthy38m37.883s; total80 DNS/20 HTTPS/20 egress checks
pass, while the original maintenance-interrupted gate stays FAIL. Probe removed and both
server binaries verified equal. New sourceff9c602 is pushed, not deployed; CI Android
invitation assertion and phase0 fixture/stack failures remain visible, not full-CI PASS.
Next within this incident: authenticated renewal transition without dropping the tunnel;
then retained paired-DNS/WebSocket attribution and physical slow/lossy/sustained gates on
both NL nodes. No timeout/expiry weakening, unrelated successor or new public release.

Previous118 delivery/first-traffic checkpoint:
**Selected next gate — diagnose118 paired-DNS loss; qualification/delivery complete, traffic FAIL.**
First CI41931735646/sourcea03bdec stops at release contracts; stale117 version/diagnostic
pins are locally reproduced and strictly updated. New Go/Java class-parity and unchanged
recovery pins retain the security boundary. Contract-only edits now select Android CI.
Synthetic API27 Java-storage117→118, exact13e0b37 Client builds41933207129, downloaded
ARM64/source/native/ABI/16K,839 JVM cases, API27/API35 and8 UI samples pass. Separate
phase0/Linux-control failures remain visible. Existing-key118b7b0be92 is installed over117
with exact bytes, UID/first-install and consented Support ID retained. No old binary is
replaced. Repeat controlled field diagnosis with the current authorized app grant; do
not bypass a later expired grant. No public distribution or server mutation: owner118,
public113/catalog7/desktops unchanged, identical NL70e6c0fc. Completion of this diagnostic
candidate is not a stability fix: cause/reproduction/correction, both-node slow/lossy
checks and sustained30–60-minute acceptance still need evidence. Do not start another
queued task from this delivery checkpoint.
Controlled118/NL2 repeat stops26.081s into its20-minute gate:7/8 wire DNS and2/2 Android
HTTPS pass, one UDP_PAIRED case times out at8011ms. The same native session remains
CONNECTED; no new signaling/ICE failure or read-error class is observed. The probe is
removed; the failed run remains failed despite a local error-reporting KeyError correction.
Next requires exact client/gateway paired-DNS evidence and a deterministic reproduction,
not longer deadlines, retry-until-green or a new public release.117's WebSocket cause
and both-node weak-link/long-duration gates remain open separately.
[Current118 gates](releases/2026-11-05-android118-signaling-diagnostics.md).

Previous failed-observation/source checkpoint:
**Selected continuation — Android117 sustained observation FAIL; signaling diagnosis source checkpoint.**
The20-minute NL2 test ends after91.621s; one ordinary-UID DNS/HTTPS/egress round passes,
then exact-session first failure is client WEBSOCKET READ_ERROR/SIGNAL_READ. No preceding
ICE failure is recorded. Gateway reliable expiry/cleanup follows; normal automatic
recovery takes35.694s. No operator reconnect, network fault injection or server restart.
Nearby network transitions do not prove the failed socket's underlay or exact read error.
Finite additive read-error classes are implemented/tested through native evidence,
first-failure trace and Android projection, preserving all legacy recovery/security rules.
No new APK/version/server delivery/publication. Owner117/public113/catalog7 and equal
NL70e6c0fc remain unchanged. The recovered exact NL2 session is verified23:00UTC;
Support ID retained and probe removed. Ordinary both-node acceptance remains historical
PASS, but sustained stability is explicitly FAIL, not completed by automatic recovery.
Next within this incident: exact-source candidate/CI/API27/API35 and retained-data
qualification for the extra diagnosis before another consented controlled field run;
correct the observed transport cause only after reproduction. Slow/lossy and unrelated-
network-loss gates remain OPEN. Keep the optional diagnostic-tag baseline compile failure
and dirty-tree Friends provenance rejection visible; no timeout/auth/provenance bypass.
[Current failed-soak evidence and gates](releases/2026-11-04-mesh-protected-ice-route.md#failed-sustained-observation-and-additive-signaling-diagnosis).

Earlier22:43UTC ordinary-traffic checkpoint:
**Selected task — unified MESH stability; Android117 protected ICE-route candidate.**
Read-only physical116 Android history correlates cellular loss21:05:48.860UTC with ACK
loss while the Wi-Fi/VPN network survives. Local real-Pion reproduction confirms all-
interface candidate gathering despite protected sockets;117 narrows host/STUN candidates
to the protected UDP route without sending a probe payload. Negative protection gates
remain fail-closed; no retry/deadline/auth/wire change. Public113 and equal NL70e6c0fc
remain unchanged. Source5a0f6e0 pushed; disposable API27 Java-storage
116→117 retention passes. Exact Client builds41917441995 attempt1/API27/API35 and
downloaded ARM64/source/ABI/16K/licenses/UI gates pass; unsigned APK07d88bef qualified.
Separate phase0/Linux-control fixture failures remain. Existing-key signed117/a2f63787
installed over116 with exact bytes, UID/first-install/Support ID retained. Fresh consent
and two normal connections reach exact-readiness-verified NL1. Both sessions pass
64/64 UDP,8 DNS wire cases,2 Android HTTPS and2 exact-egress checks without a session
change. First session has5m56s sampled continuity; normal gateway cleanup1.024s and
one normal reconnect pass. NL2 now passes the same two-session64/64/DNS/HTTPS/egress
checks,10m14s sampled continuity and normal cleanup1.050s/reconnect. Both gateway PIDs
unchanged, probes removed; owner left CONNECTED on NL2. Use exact authenticated
session/egress for node attribution, not last global readiness_fetch: both nodes prewarm
and can replace that diagnostic field. Current owner/node READY receipts independently
verified; two local pre-probe attribution guard failures retained, no product-source change.
Next: authorized/restorable unrelated-network-loss, controlled slow/lossy-link and longer
stability checks. Both-node ordinary traffic/cleanup/reconnect is complete. Old exact
candidate/interface attribution is still limited.
No public rollout or unrelated successor. [Current gates](releases/2026-11-04-mesh-protected-ice-route.md).

Earlier unified116 delivery checkpoint:
Owner explicitly requires the same implementation on both gateways, superseding prior
preservation of distinct transport behavior. Preserve distinct credentials, canonical
paths and ordinary services. Current shared-source helper validates both predecessors
and promotes the secondary slow-link implementation plus2bc4258 idle cleanup.
Sourcea597d2a/qualification880fcb3 pushed; common70e6c0fc is now active on both nodes
after guarded20:28UTC NL2→NL1 delivery. Independent equal-hash/fresh-seed/profile/PID
checks pass; common writer NOOP/timers active, ordinary services untouched. Exact
compatibility/slow-link/negative/canonical gates pass with inherited assertions retained.
Gateway delivery complete; exact116 CI/API27/API35, downloaded source/artifacts and
UI qualification pass. Signed3ee68c62 installed115→116; synthetic API27 retention,
physical same-UID/first-install and exact installed bytes pass. Fresh app consent
confirmed, but first116/NL1 burst fails46/64 across a native-session change. Paired
pending-DATA timeouts follow client ICE disconnect; automatic cleanup/recovery succeeds
in26.292s. Owner116 normally disconnected21:07:51, probe removed. Next: isolate and
reproduce ICE/underlay ACK loss, then a narrow proven correction and repeat paired
traffic/cleanup gates. Detailed DNS/HTTPS and NL2 physical NOT_RUN; do not increase
timeouts/retries or claim public/sustained acceptance from equal binaries or recovery.
Initial media loss and exact physical busy-holder attribution remain open. No unrelated
successor or automatic public rollout. [Completion/rollback gates](releases/2026-11-04-unified-mesh-stability.md).

Earlier source checkpoint:
**Selected continuation — idle ACK ownership correction SOURCE PASS; runtime gate OPEN.**
Main and both canonical predecessor sources reproduce six dead-idle regressions:
no pending DATA meant no peer-loss expiry, retaining Family/broker ownership. New idle
liveness uses existing20s MaxAge, preserves periodic-ACK quiet peers and waits for full
old-owner cleanup. Main race/JVM/lint/contracts pass with retained optional skips and
the explicitly corrected head-loss fixture; no retry/wire/auth weakening. Initial115
media loss and the later physical device_busy holder are still unproven. No deployment,
new version or public artifact. Owner115 last observed OFF; public113/catalog7 unchanged.
Next only when selected: separately qualify the narrow canonical gateway projections
and exact new Android candidate, then consented paired quiet/loss/reconnect/DNS/HTTPS.
Do not infer full MESH stability, deploy main gateways, replace115 binaries, publish or
start an unrelated queued task from this source result.
[Evidence, exact test counts and remaining gates](releases/2026-11-04-mesh-idle-ack-cleanup.md).

Earlier physical checkpoint:
**Current result — Android115/gateway delivery DONE; physical traffic gate FAILED/OPEN.**
Bounded NL1 manual cleanup/reconnect passes with exact-session correlation and unchanged
gateway process. First-session DNS/HTTPS passes; subsequent64-flow probe receives47 and
crosses a native generation, so neither reconnect traffic nor sustained stability passes.
Gateway ACK/progress starvation and client frame timeout are localized, not fully explained;
later device_busy ownership remains unproven. Owner115 normally disconnected/capture closed.
Do not publish115 or weaken retry/admission deadlines. Next only when selected: deterministic
media-stall/ACK-starvation and recovery-ownership reproduction on the accepted client and
distinct gateway profiles, then a bounded correction with fresh qualification. No unrelated
successor. [Exact result and remaining gate](releases/2026-11-04-android115-mesh-cleanup.md#physical115-paired-acceptance--manual-cleanup-pass-traffic-fail).

Earlier installation checkpoint:
**Current selected gate — Android115 owner delivery DONE; paired physical checks IN PROGRESS.**
Exact-source candidate is signed with the existing product key and installed114→115;
installed bytes/UID/first-install readback pass. Renewed USB consent is verified19:22UTC.
Continue bounded MESH start, selected-node DNS/HTTPS and paired disconnect/cleanup/reconnect.
Do not infer traffic/stability from CONNECTED or start a general rollout. Public113/catalog7
unchanged. [Delivery receipt and gate](releases/2026-11-04-android115-mesh-cleanup.md#owner115-offline-signing-and-in-place-delivery--1921utc).

Earlier qualification checkpoint:
**Current selected gate — Android115 qualification DONE; signing/install/physical OPEN.**
Exact-source attempt2 and downloaded native/runtime/UI gates pass; disposable API27
114→115 storage recovery passes. Both qualified gateways remain active. Continue only
protected local existing-key signing, in-place owner install/readback and consented paired
cleanup/reconnect/DNS/HTTPS. Signing waits for local vault unlock; app USB support must
be renewed, never bypassed. Owner114/public113 remain until confirmed delivery. No public
rollout or unrelated successor. [Exact checks and remaining gates](releases/2026-11-04-android115-mesh-cleanup.md#android115-hosted-and-local-artifact-qualification).

Earlier runtime checkpoint:
**Current selected gate — gateway cleanup delivery DONE; Android115/physical checks OPEN.**
Both exact runtime candidates are active, new-seed/canonical checks pass, common writer
resumed, profiles and ordinary services preserved. Do not repeat the deployment.
Continue the same115 CI attempt2; signing requires terminal platform/runtime and exact
artifact acceptance. Then in-place owner installation and consented paired cleanup/
DNS/HTTPS checks. Public113/catalog7 remains; no unrelated successor or general rollout.
[Runtime receipt and remaining gates](releases/2026-11-04-android115-mesh-cleanup.md#gateway-delivery-and-independent-readback--1807utc).

Earlier selected source/build checkpoints:
**Selected next gate — Android115 + canonical gateway cleanup delivery IN PROGRESS.**
Dependencies: f66b533 source regression and accepted114 identity/DNS candidate. Qualify
exact Android/native artifacts and the narrow private gateway projection, then deliver
under existing fleet custody and verify paired cleanup/reconnect/DNS/HTTPS. Preserve
active ownership and all identity, timeout and renewal protections. Public113/catalog7
unchanged; no unrelated successor or automatic public rollout.
[Required completion/rollback gates](releases/2026-11-04-android115-mesh-cleanup.md).
Canonical projection source gate: independently pin NL1/NL2 predecessors and preserve
their different transport/performance policies;34 source checks pass. Exact candidate
reproduction and production-tag qualification precede the guarded runtime step.
Preserve each predecessor's test framing assumptions: corrected constructor-only test
overlay passes35 source checks; the first primary test compile failure is retained.
Exact gateway build/lifecycle gate is recorded; retain known baseline failures separately.
Next within this selected task: guarded runtime preflight/delivery and successful115
hosted/runtime artifacts before signing. The failed first Android attempt is not waived.

**Current selected continuation — FLEET-BOOTSTRAP-2 startup/cleanup source correction DONE.**
Dependencies: accepted114 DNS candidate, paired owner/gateway readback and preserved
single-owner admission. The controlled reconnect fails at SEED_ADMISSION; the exact
old session releases after reliable exhaustion, while a separate unidentified exchange
holds the seed. These observations are not a complete per-device bootstrap attribution.
Reproduced cancellation/RESET ordering and disconnected-waiter defects are corrected
locally; new tests require prompt exchange/seed reuse without preempting the old owner.
Bounded source gate: red/partial-fix/green receipts retained; new regressions pass10 race
repetitions. Full-suite acceptance is not PASS: two inherited auth/busy assertion failures
are reproduced on unchanged HEAD and explicitly separated from the focused checks. No timeout,
authorization, retry or fleet-policy weakening. Current owner114 is last DISCONNECTED
after the bounded failed physical check; old17:00 DNS acceptance stays session-scoped.
Delivery/stability gate remains OPEN: qualify exact native client and gateway source,
then separately select immutable client/gateway delivery and paired reconnect/cleanup,
DNS/HTTPS and low-speed checks. Do not start that successor automatically from this
source checkpoint. Public/invitation/updater113/catalog7 and installed114 unchanged.
[Current evidence, source gate and remaining delivery](releases/2026-11-04-mesh-startup-cleanup.md).

Retained previous gate — Android114 bounded owner DNS candidate DONE; incident OPEN.
Source3d3bf26/CI41860466848 attempt1, downloaded artifacts/UI, offline existing-key signing,
in-place install/readback and synthetic state recovery PASS. Renewed consent is verified.
At17:00UTC ordinary-UID64 distinct UDP flows/64 replies,8 A/AAAA/TCP/paired cases, Android
hostname HTTPS and verified NL1 egress PASS in one native session. Probe removed; owner
remains CONNECTED at17:00:53. The first probe's recycled-port negative is retained, not
counted as64-flow acceptance; only the corrected test-only probe satisfies that gate.
Two earlier HELLO_RECEIVE startup failures remain OPEN. Read-only gateway evidence is
time-correlated, not an exact ownership attribution; a service generation change overlaps
the retry, and the subsequent start works. Completion here is a verified owner DNS
candidate with negative results retained, not sustained/reconnect/low-speed acceptance.
Public/invitation/updater113/catalog7, owner114. No product patch, server mutation or public
distribution in this check. Next only when selected: pair the exact bootstrap exchange
with admission/old-session cleanup, then qualify stable reconnect; do not preempt ownership,
weaken timeouts or start an unrelated queued successor from these symptoms.
[114 version state, gates and rollback](releases/2026-11-04-android114-dns.md).

Retained diagnosis/source checkpoint:
**4 November owner incident — FLEET-BOOTSTRAP-2 MESH reconnect diagnosis, still OPEN.**
This report supersedes the completed picker task as the selected bounded priority.
Fresh113 readiness and Wi-Fi startup work, but DNS and sustained transport acceptance fail.
Explicit app USB consent renewed; paired A/AAAA/TCP tests show intermittent UDP DNS loss,
not universal A-answer suppression. Pinned packet regression reproduces idle-flow exhaustion:
query17 drops after16 completed queries. Android per-datagram bounded dispatch is implemented
and locally regression-tested; source cf9d576 is pushed, local ARM64/16K build passes.
Predecessor Client builds41857785568 cancelled by114, no public APK changed. Next: qualify exact source
in hosted Android/native CI, then a separately versioned delivery/physical DNS gate. Preserve
the distinct remaining startup/network-selection and correlated NL2 framing-loss diagnosis;
this DNS fix does not establish their cause or close sustained stability. Retain identity/P1.
Completion requires normal DNS/hostname HTTPS and stable reconnect, not only CONNECTED
or IP-literal success. Preserve admission, leak containment, signatures and immutable113;
no speculative timeout/policy change or unrelated successor. Public113/catalog7 unchanged.
[Incident evidence and qualification boundary](releases/2026-11-04-android113-mesh-reconnect.md).
<!-- /Android113 MESH incident 20261104 -->

<!-- Android113 unified picker 20261104 -->
**4 November — owner-selected FLEET-BOOTSTRAP-2 hybrid Android picker delivered.**
Dependencies: existing signed node registry, per-node readiness and telemetry. Unified
three-server list, selected-node persistence and green/orange85% load meters implemented;
Russia/MESH explicitly unavailable, no silent Netherlands fallback, no new fleet admission.
Completion: source d2882cd pushed; exact Android/native/API27/API35 CI41833086774 attempt2,
downloaded artifacts, offline existing-key signing, synthetic112→113 retained-state upgrade,
owner product-signed in-place installation/UI and full public HTTPS readback PASS.
Public/invitation/owner113, optional signed catalog7; old111 retained. Metadata54 Python PASS.
Owner VPN needs manual reconnect after update because Android denies input; no bypass.
Physical Auto target/failover and Huawei113 checks remain open, not inferred from UI acceptance.
Next only when selected: return to paired MESH low-speed/recovery and renewal-race diagnosis;
this UI release does not close those gates or authorize general MESH rollout. No automatic successor.
[Release, validation and rollback](releases/2026-11-04-android113-server-picker.md).
<!-- /Android113 unified picker 20261104 -->

**4 November12:21UTC — owner-selected RU disk cleanup DONE:** old archived host
journals vacuumed with14-day retention, ~2.10GiB recovered; runtime PIDs unchanged.
No implementation priority change; monitor growth, do not auto-prune Docker/state.
[Receipt](releases/2026-11-04-ru-disk-cleanup.md).

**4 November12:15UTC read-only load/client refresh:** no observed saturation;
seven recent AWG peers, AMS1 TCP sockets11 then9, no unique-user claim. No repair
or queue advancement. [Measurements](releases/2026-11-04-vpn-health.md#1215utc-refresh).

**4 November09:10UTC operational readback:** three VPN nodes active; RU TLS-renewal
timeout needs separately selected diagnosis, current TLS validates. Legacy worker/disk
follow-ups remain. No priority change or repair authorization.
[Read-only snapshot](releases/2026-11-04-vpn-health.md).

**Export26 journal check complete; root cause not fully closed.** Primary restart
precedes cached seed-admission timeout. Investigate stale bootstrap-room recovery,
not an established HyperOS defect; no implementation/deployment authorized by this check.
[Evidence and limits](releases/2026-11-03-krasnodar-diagnostics.md#export26-primary-journal).

<!-- MESH2 canonical installation 20261103 -->
**4 November11:49UTC — FLEET-BOOTSTRAP-2: owner112 MESH2 traffic proven; stability NOT PASSED.**
Continue the selected MESH2→Android delivery only; no unrelated successor. MESH2 gateway,
common-fleet writer and node-scoped HTTP/migration are installed. Runtime provider/
reconnect acceptance remains valid; MESH2 is still boot-disabled pending the product gate.
Android2b7d672 fixes selected-node foreground readiness refresh while preserving primary
Auto/chat.62 Python,414+409 JVM, lint, API27/API35 UI4/4 each and synthetic111→112 storage
preservation PASS. Public/invitation111/catalog6 unchanged; no catalog/tag change.
Exact CI41806139859 failed in the framing fixture before APK; older41802908693 cancelled.
Test-only idle-expiry correction is locally qualified (12 repeated framing matrices;
exact CI14 packages,686 PASS/48 existing optional skips/one package with no tests).
No production timeout/retry change and no failed run relabeled PASS. Correctionbe75101
is pushed/remote-verified; exact CI41808770801 succeeds on all four platform jobs.
Four artifact ZIPs match source/run/GitHub digests; unsigned ARM64beta112/code112,
minSDK27/target35, twelve native libraries/source/licenses and16K alignment PASS.
Exact JVM414+409 PASS/0 skips; API35 debug/Friends28/19 PASS (25/4 skips), API27
debug/Friends27/18 PASS (26/5 skips); required picker/language/legacy audio execute.
Downloaded screenshots reviewed on both APIs. Operator readback now
supports explicit node/device and reported-version112 filtering without requiring the
retired sole-owner policy;125 selected checks PASS/0 skips/one separate historical
pipeline deselected. Read-only10:24 inventory had zero secondary challenges/fetches/ACKs.
Exact accepted112 is now signed offline with the existing key and installed over111 on
the authorized Android12/API31 phone at10:50. UID/first-install/support identity match;
no uninstall, data clear or reenrollment. Controlled owner installation precedes its real
product gate; it does not authorize public distribution or substitute synthetic evidence.
The first user-selected MESH2 attempt fails before native readiness at CHALLENGE/HTTPS_UNDERLAY HTTP502;
independent HTTPS probes reproduce502. Phone cleanup: DISCONNECTED/VPN capture closed.
The observed control-plane failure is recovered at11:29:40. Subsequent known-device112
node2 ACK_RECEIVED/READY/usable and ordinary-UID DNS/normal-TLS HTTPS200/AMS2 egress PASS.
Disconnect closes VPN capture; reconnect in35.7s repeats the same egress PASS. The initial
probe's UnknownHostException remains recorded, not diagnosed or erased by the repeats.
Subsequent IO_CLOSED/read_error and paired gateway RELIABLE_FRAME_TIMEOUT defeat a
sustained-stability PASS. Auto recovery establishes Family TLS/CONNECTED again, but the
next HTTPS probe fails with IOException despite DNS success. No gateway process restart.
Next within this ID: diagnose the paired transport failure before further publication,
then remaining negative/server-cleanup/low-speed acceptance and the
normal renewal acquisition-race root fix;
qualified boot activation and increasing immutable public publication only after PASS.
No new backend archive, grant/policy change, boot enablement or public112 delivery.
Do not infer a recipient, reenroll the existing phone or generate operator ACKs.
Observed502 cause: common renewal stopped HTTP and entered RECOVERY_REQUIRED after
pre-preparation database drift. Explicit reconciliation passes193 focused checks/one
unchanged optional native skip, then17 corrected entrypoint/reconciliation checks.
Live guarded reconciliation and pinned recovery finish ABORTED with the DB unchanged;
subsequent common renewal COMMITTED, HTTP/both MESH nodes active, timers restored.
Both MESH nodes remain boot-disabled. The acquisition race still needs a root-cause
correction; this tool is not an automatic retry. The user selects MESH/Amsterdam2 through
the normal UI; no private-state write or MIUI input bypass. Temporary ordinary-UID probe
is removed; the final phone state is CONNECTED on112 but healthy traffic is not confirmed
after the latest probe failure. Full publication is not yet accepted.
[Current evidence and rollback](releases/2026-11-04-mesh2-android112.md).
<!-- /MESH2 canonical installation 20261103 -->

**Export24 read-only server correlation remains partial.** Registration/invitation
not revoked; online snapshot absent. Historical HTTP journal/request correlation is
unfinished due SSH timeouts; do not attribute failure to Android16 or a server restart.
[Readback and remaining check](releases/2026-11-03-krasnodar-diagnostics.md#export24-server-correlation).

**Earlier preparation checkpoint —3 November18:47UTC (superseded by live state above).**
The accepted canonical/P1 gateway now has a bounded slow-link source projection, retaining
four-member policy, chat and profile custody instead of replacing it with generic main.
Baseline binary reproduced; candidate deterministic.20 Python checks and production-tag
race677 PASS/49 optional skips; unrelated baseline slot-release/untagged diagnostic failures
are recorded separately. Fresh distinct AMS2 identity/delegation prepared offline; isolated
Python3.12.3 runtime/dependencies staged with no service starts or ordinary-service changes.
Finish exact committed-source readback, canonical secondary provisioning and one coordinated
writer, then real data-plane/rejection/cleanup acceptance and Android delivery. No activation,
catalog change or unrelated queue successor is implied. [Evidence](releases/2026-11-03-second-nl-mesh.md#production-gateway-projection-and-ams2-prerequisites).

19:02UTC: exacteb0b5e6 build/readback and dormant AMS2 artifact/CLI staging complete.
Public111↔candidate Family/VP8 compatibility and all six paced asymmetric cases PASS.
Explicit3.12 snapshot-launcher compatibility is qualified without changing default3.14
pins:123 selected Python checks and265 isolated-root Python3.12 cases PASS, plus5
package checks (2 repeated); actual AMS2 runtime/pin probe PASS. Next remains permanent
canonical profile/forced routes, common writer and real provider acceptance, then Android;
prepared artifacts/identity are not an active second MESH service.
Sourceae2737f pushed/remote-verified; exact snapshot package reproducibility and AMS2
CLI/rejection readback PASS. Bootstrap remains absent/inactive; no release was published.

**3 November supplied Krasnodar diagnostics reviewed.** Two beta111 MESH closures match
retry exhaustion despite fresh ACKs. Keep exact-source rollout and handset acceptance
gates; no fix/deployment performed by this analysis and no queue reordering.
[Evidence and uncertainties](releases/2026-11-03-krasnodar-diagnostics.md).

**MESH2 production → Android update — SELECTED / IN PROGRESS.**
Latest owner request («включай второй сервер и делаем обновление после этого») resumes
FLEET-BOOTSTRAP-2 MESH2 before client publication. Dependencies and completion gates are
the second-node task below; the already checked MESH-SLOW-LINK-1 and picker sources must
be included in the resulting Android delivery. No automatic unrelated fleet successor.
Completed new source slice: pinned two-node snapshot/directory inspection and independent
directory publication under the RU maintenance lock; final maintenance/package/snapshot
selection168 PASS,0 skips, including accepted-source native compatibility and certificate
revision-floor regression. Source checkpointc902e79 and correction0775711 pushed/remote-verified,
not installed. Exact142ee46 Android CI now PASS on API27/API35; downloaded unsigned
ARM64/source/native/16K checks PASS. It retains111 metadata and cannot replace public111.
Follow-up source adds the multi-node leaf/shared-CRL transaction with explicit membership,
three-node commit equality, separate directory reconciliation and fault/restart recovery.
Checkpoint7d3fac7 pushed/remote-verified; follow-up adds planned offline shared-authority
handoff and explicit registry-overlay recovery across both signed gateway identities.
Validation:358 selected user-space/native/package checks plus independent-sequence/
approval test PASS;326 root checks PASS, including90 repeated fleet cases;0 skips.
Sourcee96334d pushed/remote-verified; exact committed-source package reproducibility and
12 canonical root/profile construction checks PASS, not installed.
Whole-fleet expired-authority recovery is now implemented and its60-case selection PASS;
the other359 user-space/native/package cases PASS. Isolated-root387 PASS includes151
repeated fleet cases:655 distinct selected cases PASS,0 skips. One offline-signed schema4 request
binds the common checkpoint and all three node states; two independent identities and
one CRL are preserved. Explicit outage approval/roll-forward and strict expiry remain.
Sourcefcb3116 pushed/remote-verified; exact committed package is reproducible and12 canonical
root checks PASS. Separate dormant staging on RU/AMS1 validates the real canonical inputs;
RU read-only evaluation NOOP with0 operational writes/restarts. Active configs unchanged.
This is not activation. Next: coordinated writer cutover with the fresh secondary configuration,
then permanent distinct AMS2 identity/runtime;
real READY/TLS/DNS/HTTPS/egress and rejection/cleanup acceptance; only then selector
activation, exact new-version CI, offline signing and verified public update delivery.
All deployed versions stay unchanged until those gates pass.
[Current evidence](releases/2026-11-03-second-nl-mesh.md).

**3 November15:59UTC health refresh complete.** Read-only three-host measurements;
RU disk/legacy worker follow-ups remain open. No repair or successor started; current
engineering priority unchanged. [Snapshot](releases/2026-11-03-vpn-health.md#1559utc-refresh).

**MESH-SLOW-LINK-1 — source qualified, included in pending MESH2/client rollout.**
The earlier slow-link request paused MESH2; the latest owner-selected order above resumes
it before publication. Dependencies: existing ReliableStream/VP8/Pion transport,
Android recovery classifier and current Family authorization/fail-closed contracts.
Reproduce before changing policy; distinguish local modeling from actual handset cause.
Completed: transient ICE preservation with terminal failure/cancellation retained;
RTT-aware bounded retries and gradual sender admission without a wire/config-schema
change; narrow Android recovery classification.12/12 serialized slow-link cases fail
on baseline and pass after correction; real Pion VP8 transient-loss recovery/persistent
failure PASS. Native dependency-selected race669 test/subtest PASS/45 optional skips,
Android411+406 JVM, lint0 errors/56 warnings,66 Python PASS. Pinned55e872c ARM64/gateway
builds and16K alignment PASS, not installed. Corrected standalone JVM source includes
and gateway-bound ACK source guard;187 standalone JVM/119 wire Python PASS. First CI
Android attempt stopped at that compile omission; API27/API35 were NOT_REACHED.
Linux interaction and phase0 fixture/stack failures remain separate unresolved gates.
Follow-uped54f33 Readiness wire CI PASS; reviewed gateway/recovery handler pins corrected
after the Android source-reference gate stopped the next run.260 matching contract
tests PASS. Bidirectional256/64kbit/s wall-clock transfer exposed an eight-block startup
failure; four-block initial admission now passes six paced UDP/Family TLS cases, with
unchanged expiry/retry/security bounds. Public111-source/current compatibility passes
four Family TLS and four local Pion VP8 combinations. Final native race672 PASS/48
explicit optional skips; cold-start ordinary model reaches the full negotiated window.
Final142ee46 source and remote SHA verified; fresh pinned ARM64/gateway builds and16K
alignment PASS, not installed. Exact Client builds41672473840 Android job and downloaded
artifact checks now PASS; overall workflow fails on Linux GTK. phase0 still stops in
release-fixture/failover-stack setup before its tests.
Remaining gates: exact new-version Android release CI and artifact qualification,
actual deployed-peer acceptance,
real shaped-link Family TLS/DNS/HTTPS and fail-closed/cancel/revoke checks; reviewed
gateway rollback/promotion plus new immutable Android>111/catalog>6 and public readback.
Do not change grants, extend certificate lifetime, hide failed probes or claim the
installed111/gateway runtime was repaired by a source push. No public version change
yet. MESH2 is resumed in the selected order above; no automatic fleet successor.
[Evidence and completion boundary](releases/2026-11-03-mesh-slow-link.md).

**FLEET-BOOTSTRAP-2 second-node MESH — AUTHORIZED / RESUMED BEFORE ANDROID DELIVERY.**
Owner instruction («токен… всё настроили… доделаем»), reiterated by the latest request, selects production MESH2;
this supersedes the earlier question-only boundary and ordinary-only admission scope.
Do not ask for the already retained separate publisher credential. Dependencies:
accepted native/reboot rehearsal, existing two-node ordinary admission, primary Family
authority and current renewal/profile-control contracts. Retired rehearsal instances,
permits and leaf material cannot be reused as permanent production authorization.
Completed source slice: node-targeted readiness over existing HTTPS/relay paths,
independent signed gateway identity with the same Family authority, shared entitlements
and CRL, cross-node challenge/receipt rejection, legacy compatibility;265 PASS/2 optional
environment skips including packaged HTTP and native delivery verification.
Android source slice also implements separate encrypted caches, receipts, in-flight
refresh/denial state and target propagation to the native engine.410+405 JVM and88
packaged/contract Python checks PASS; API27/API35 persisted-storage restart gates PASS.
UI27 4/4; UI35 first3/4 (chat-open timeout), repeat4/4; first failure remains evidence,
not a diagnosed repair. No selector activation, native MESH2 runtime or new release yet.
Next within this selected task: coordinated renewal/CRL/revocation fencing and fresh
production runtime; client live acceptance and qualified selector activation;
real READY/Family TLS/DNS/HTTPS/AMS2 egress and negative/cleanup tests; new immutable
Android version with exact CI/signing/public readback, including the picker fix.
Do not clone AMS1 private identity, change grants/assignments, disable replay floors or
publish a selector before runtime acceptance. No automatic fleet-canary successor.
Completion is functional production operation plus client delivery, NOT this source
checkpoint. Telegram remains DEFERRED_BY_OWNER. All current public versions unchanged.
[Integration evidence and rollback boundary](releases/2026-11-03-second-nl-mesh.md).

**FLEET-BOOTSTRAP-2 Android picker parity — SOURCE COMPLETE, delivery pending.**
Owner defers Telegram, asks to resume the main plan, then selects the remaining Android
duplicate-server UI defect before the fleet successor. Dependencies: existing signed
gateway-selection contract and Linux's transport-specific picker behavior; no backend
assignment, profile, identity or MESH admission changes. Completed gate: exactly two
Amsterdam nodes plus Russia for AWG/TCP, country-only Auto/MESH, remembered manual node,
no connection on initialization/selection while off, recreation and RU/EN layout checks
on API27/API35.403+398 JVM,38 Python and4+4 runtime tests PASS; lint0 errors/56 warnings.
Source fix only: public111/catalog6 remains immutable. User-visible delivery still needs
a new version, exact release/platform/native gates, existing-key offline signing and
public catalog/APK readback. No publication or physical handset acceptance here.
Telegram follow-up is DEFERRED_BY_OWNER, not a prerequisite or a solved defect. After
the selected delivery scope, the fleet candidate is dedicated canary credential custody,
bounded registration/revocation and existing-user conservation, then real per-node probes;
no automatic failover or production mutation follows merely from this queue.
Owner's question about node2 MESH clarifies the existing ordinary-only admission scope;
it does not select a second MESH rollout. Runtime/admission/discovery/renewal and real
end-to-end acceptance are required before exposing that choice, not just a UI edit.
[Android source/runtime receipt](releases/2026-11-03-android-node-picker.md).

**3 November service inspection complete (read-only).** Three current hosts checked;
no implementation/fleet successor selected. RU disk78% and legacy unhealthy Docker
worker remain operational follow-ups, not repaired or newly authorized work.
[Measurements and limits](releases/2026-11-03-vpn-health.md). Existing incident priority unchanged.

**ANDROID-UPDATE-FIELD-1 clarification — isolated Telegram triage, no transport rewrite.**
Owner reports their Telegram and other users' Telegram work; the affected Huawei appears
to be the exception. Narrow the next step to the failing operation, foreground/background
behavior, Telegram proxy/version, active node/path and network comparison. A working
comparison must match the relevant conditions; current reports do not prove an OS defect.
Only pursue source changes after a demonstrated fault; the earlier generic UDP extension
discussion is not selected work. No reset/uninstall, Telegram bypass, server mutation or
new APK for an unverified hypothesis. Close this symptom only with affected-handset
recovery evidence. Beta111/catalog6 remain public; no runtime checks or deployment here.

**ANDROID-UPDATE-FIELD-1 field follow-up — Telegram triage selected, not a new release.**
Owner reports111 now works but Telegram fails with VPN. Installation/operation recovery
is reported, not an all-feature acceptance. First distinguish whole-app connectivity
from media/calls and establish selected node/transport, Telegram proxy and direct baseline.
No Telegram-only exclusion found; MESH's deliberate UDP/IPv6 limits are conditional,
not a diagnosed cause on this phone. Preserve full-tunnel/fail-closed policy and identities;
do not change routing, suppress tests or publish another APK on an unverified hypothesis.

**ANDROID-UPDATE-FIELD-1 — compatibility release delivered; field confirmation pending.**
Beta111/minSDK27/ARM64 is signed with the existing certificate and publicly distributed;
optional Android catalog6 and both invitation routes/CSP/full HTTPS bytes PASS. Platform
CI41618639307 attempt2 on40e6c6c, native/artifact/UI and API27 signed-archive parsing PASS.
No further release step is queued for111. Remaining incident completion gate: actual
Huawei OS/ABI/installed version, in-place111 installation, preserved identity/data and
ordinary transport/voice behavior. Emulator proofs do not close that field gate.
No uninstall/reset/downgrade, user-profile reuse, admission change or unrelated fleet work.
If another release is needed, use a new immutable version and increasing catalog;110
remains downloadable but cannot repair Android8.1. Earlier candidate steps below are history.
[Exact delivery and remaining checks](releases/2026-11-03-android-update-incident.md#beta111-publication-and-readback).

**ANDROID-UPDATE-FIELD-1 next gate — qualified111 offline signing and delivery.**
Source40e6c6c Client builds41618639307 attempt2 PASS, both API35/API27 complete runtime
matrices and final ARM64 artifact verified, visual review and protected-storage restart
PASS. Attempt1's automatic-TCP IPv6 timeout remains documented; no source/test weakening
or hidden retry. Release remains blocked until the existing signer, signed catalog
sequence greater than5, immutable publication and public byte/readback gates pass.
Public110/sequence5 unchanged. Physical Huawei/ARM64/MESH and real preserved-data
product upgrade remain pending; do not substitute emulator acceptance for those checks.

**ANDROID-UPDATE-FIELD-1 continuation — beta111 qualification authorized.** The owner
requests proceeding. New source version111/minimum27 is a candidate only; no replacing
published110, catalog downgrade, user reset or unrelated fleet successor. Platform CI
must run on the exact111 source, with both API35 and27 transport/control/Friends gates.
Verify downloaded ARM64 package/native provenance/SDK, preserve signer and protected
state across in-place upgrade; retain actual Huawei/ARM64 field checks as pending until
observed. Public delivery stays110/sequence5 until the applicable release gates pass.
Source99c155d pushed/remote-verified; exact111 Client builds41613303779 FAILED on two
API27 test assumptions; API35 passed, API27 Friends/final ARM64 package not reached.
Repair retains real kernel MTU and encrypted selection/manifest guards; both repaired
tests PASS on27 and35,88 focused Python PASS. The repaired source40e6c6c and its exact
ARM64 artifact now pass the complete platform gate above. No release/signing yet.
Local111 assemble/lint,395 JVM/88 Python, API27 UI17 PASS/5 explicit skips and synthetic
CI-signed110→111 preserved-data upgrade PASS; product-signed Huawei proof remains pending.
The previous code110 candidate evidence below is historical qualification, not a release.

**Selected incident ANDROID-UPDATE-FIELD-1 — OPEN,3 November.** The owner's
Android100%-then-verification-error report supersedes the fleet queue. Dependencies:
current immutable110 APK and signed catalog5; preserve signing, hash and downgrade
guards, user identities/data and all published versions. Initial read-only diagnosis
PASS for full public bytes/catalog/signer/server hash and Android15 archive parsing;
not a reproduction on the affected phones. Confirmed missing pre-download API31
compatibility gate is a hypothesis for this incident, not the established cause.
Owner subsequently authorizes compatibility work and points to earlier builds.
Retained signed65 is minimum26 with the same package/certificate; public107 raised
Friends to31. API27 package-parser reproduction accepts65 and rejects110. No fork
or downgrade is needed; actual handset OS/ABI/beta remain unverified. Completed
bounded source step: candidate minimum27, signed APK-derived SDK preflight, verified
download progress and existing Codec2 fallback below29 with peer confirmation.
Local395 JVM/60 Python PASS; lint0 errors/57 warnings; API27 UI/update/audio17 PASS/
5 skips, protected storage roundtrip and synthetic reinstall/recovery PASS; API35
19 PASS/4 skips. Additive API27 CI retains existing35/native/control gates.
Source446260e pushed/remote SHA verified; Client builds41610914956 superseded/cancelled.
Next gate for this incident: exact-source platform CI and ARM64 native/MESH/lifecycle
qualification, then a new immutable version and product-signed preserved-data upgrade;
the initial source/debug code110 candidate must never replace published110; current
source reserves111 as recorded above.
Standard Opus recording still requires29; no voice parity or handset recovery claim.
Distinguish SDK/archive/signer from transfer/storage failure. Completion
requires relevant regression/runtime acceptance and, for a new APK, exact platform
CI/artifact/offline-signing/publication gates plus actual delivery evidence. Do not
claim resolution from a local source change or weaken validation. No fleet successor
starts automatically while this incident is selected.
[Readback and remaining evidence](releases/2026-11-03-android-update-incident.md).

<!-- FLEET-BOOTSTRAP-2 current -->
**Selected step COMPLETE — isolated native data-plane canary qualification (3 November).**
Owner's «давай дальше» selects the next bounded substep. Dependencies: independent
probe/advisory step complete, accepted native AWG3.1/Xray hashes and isolated Docker
runtime. Previous admission test credentials were removed; never reuse retired or
owner/user material. Qualify the canary first with fresh synthetic identities and a
controlled DNS/TLS origin, not by enrolling users or granting production readiness.
Gate: actual AWG handshake/DNS/verified HTTPS/NAT and REALITY auth/remote DNS/HTTPS,
negative identity/server-key/direct-bypass controls, exact image/source/native hashes,
no host namespaces/private mounts/public ports, bounded commands and verified cleanup
on success/failure. No production changes, client update or automatic recovery.
Qualification PASS:37 deterministic guards plus real native positive/negative traffic
and verified cleanup. This is a controlled-origin laboratory proof, not public Internet
or Amsterdam availability. Next candidate: dedicated production test-identity custody,
bounded registration/revocation and conservation gates; no borrowing user profiles.
That separate production mutation task is not automatically started by this queue.
[Current qualification and remaining production boundary](releases/2026-11-03-fleet-data-plane-canary.md).

**Selected step COMPLETE — independent probes and bounded advisory recovery (3 November).**
Owner's «делай» authorizes this next substep of FLEET-BOOTSTRAP-2, not a new unrelated
task. Dependencies: completed exact three-source inventory/local rollout fromc95cc86,
approved fixed ordinary endpoints and existing read-only local operator roles.
Gate: credential-free probes independent of SSH; strict source/endpoint/vantage/time
binding; immutable history; three observations over≥90s with freshness/gap guards;
mixed results and missing evidence hold; no inferred UDP/VPN readiness, no automatic
repair/admission/reassignment; deterministic policy tests, PostgreSQL isolation/RBAC,
real bounded observations and local-only timer/readback. Source73/targeted69/full186
PASS; check/drift PASS. Local9870e12 rollout PASS:184 hashes, additive migration,
preserved local secrets/data, loopback health, three actual timed observations per
source and rendered advisories; both local timers active. Next candidate is an
isolated authenticated per-transport/data-plane canary, not automatic repair or
moving users. That separate task is not started or authorized merely by this queue.
The earlier “next candidate” paragraph below is now historical for this bounded step.
[Independent probes, limits and rollout](releases/2026-11-03-fleet-network-probes.md).

**3 November — continue autonomously; no interactive owner-test prerequisite.**
Owner requests automated development and later user field feedback. Keep .13 physical
acceptance DEFERRED_TO_FIELD, not PASS; do not expand a cohort or switch users' VPNs.
Selected bounded continuation of FLEET-BOOTSTRAP-2: multi-node operator observability
before recovery policy. Dependencies: admitted ordinary AMS1/AMS2 and strict inventory
import; do not repurpose the fenced rehearsal runtime or declare second-node MESH.
Completion gate: separate source-bound nodes, archive-only legacy NL, missing/stale/
future/unknown/failed states, no NL registry read, automated PostgreSQL/RBAC/isolation
tests and real read-only collection. Source gates PASS:30 + targeted45/full162;
check/migration drift PASS. Local loopback-console rollout and source/lock177-hash
audit PASS, three fresh imports and archive-only history verified, timer active;
secrets/volumes retained and private PG backup made. Observability step complete.
Next candidate: independent readiness evidence and bounded recovery-policy design;
systemd observations alone must not trigger client reassignment. No automatic
transition into that next task or remote transport/policy/catalog activation here.
[Evidence and rollout](releases/2026-11-03-fleet-observability.md).

**Owner follow-up: two Amsterdam entries and per-node load, provisional5Gbps each.**
Continue FLEET-BOOTSTRAP-2 only. Linux selector/strict node telemetry source ready;
1251 tests PASS/183 environment skips and real GTK RU/EN2 PASS. Independent monitoring
on both NL nodes and RU aggregation now LIVE/HTTPS PASS with5000Mbps explicitly
operator-assumed. Initial NL2 monitor-only DAC failure repaired and retained; no
VPN service restart. Exact new .13 full DEB/AppImage/system/integrity/pre-start gates
PASS; packaged GTK RU/EN scale1/2 four cases and inspected screenshots PASS.
.13 full owner installation now PASS: imports/READY, installed GTK and real HTTPS
parser readback; all3171 protected entries unchanged, no automatic connection.
The earlier owner-operated connection/Disconnect NEXT is superseded by the3 November
instruction above. Physical acceptance is deferred, not retrospectively granted.
No VPN/backend restart, assignment/paid-state
mutation, second-node MESH claim or public release is authorized by this follow-up.
[Task receipt](releases/2026-11-02-linux-node-load.md). .12 is the retained full-pair
rollback, not the current installed version. Public Linux remains0.2.11.

**Earlier delivery: visible Amsterdam1/2 on all clients; Linux NEXT superseded above.**
Continue the existing FLEET-BOOTSTRAP-2 ID; do not start unrelated desktop backlog.
Source contract/API/isolated replay floors and Android/Linux/Windows selection are
implemented and locally checked; no installed/public delivery claim. Completion:
Native Windows DPAPI/access CI, desktop1229 and native compatibility71 now PASS;
bounded stale-source-reference and test-wrapper repairs retain all release guards.
Linux full internal.12 exact package/isolated smoke/GTK PASS; hosted candidate
41438372471 PASS. Corrected Windows0.2.16 native/compatibility41439156032 PASS;
rejected89f4e8 installer retained privately, never replaces public0.2.15.
Backend + signed schema3 sequence1 + Nginx routes LIVE, protected-state readback
and public HTTPS PASS. Initial cold-listener rollback reconciled; all evidence retained.
Windows0.2.16 immutable publication41442681710 and public hash PASS; signed
independent Windows sequence12 and invitation/mirror16 fully HTTPS-verified.
Exact Android110 source05d8919/run41449895463 emulator/native/package acceptance PASS;
downloaded bytes/provenance/16K and both Amsterdam row captures verified.
Android110 signed with the existing certificate and published immutably with optional
catalog5/invitation; full public HTTPS bytes/CSP PASS. Windows16/Android110 delivery
complete, owner110 installation not claimed. Linux full-package owner installation
now PASS after workstation reboot and a fresh operation: exact .12 DEB/system pair,
candidate imports/READY and installed GTK startup PASS;3169 protected entries unchanged.
Earlier sticky-owner refusal/.9 rollback retained; no marker removal, L08 bypass or
automatic connection. Public Linux remains0.2.11. NEXT within this task: owner-visible
Amsterdam1/2 and explicitly initiated AWG/TCP/Disconnect acceptance on installed .12;
do not claim physical selection or full transport acceptance from a startup smoke.
NL combined load/per-node telemetry remains a separate unrepaired limitation. Preserve
legacy assignments and paid state; explicit nodes support AWG/TCP, not second MESH.
Do not remove the L08 full-package guard to force the installed internal Linux
candidate through its legacy updater. [Evidence](releases/2026-11-02-gateway-selection.md).
Distribution gate includes both actual CSP routes and signed Android/Windows full
download hashes. Read-only current110/Windows16 acceptance and49 regressions PASS;
no new enrollment, forced update, phone connection or paid mutation.

**2 November — SECOND_NL_ORDINARY_LIVE (AWG3.1/TCP REALITY).**
The owner-authorized second Amsterdam node185.10.158.196 is admitted for new device
assignments on Android109, Linux0.2.11 and Windows0.2.15 with unchanged schema2 clients.
All57 existing devices remain assigned to first NL185.10.158.212; no existing device moved.
MESH/readiness/renewal still use the first NL. Second-node MESH/renewal and a manual
client two-NL selector are not implemented or claimed. Existing FLEET-BOOTSTRAP-2 only.

Both new ordinary services are enabled/active, NRestarts0. Real external AWG handshake/
DNS/HTTPS/egress, REALITY auth/DNS/HTTPS/egress, pinned RU registration and probe cleanup PASS.
Original catalog4 is byte-identical; offline-signed per-device sequence5 is enabled for new
assignments, sequence6 is reserved for forward rollback. No public installer/update catalog
or client version changed. HTTP f33dee20… is serving; only dispatcher/routing module differ
from the actual paid108 predecessor. Protected registry/paid rows remain unchanged:
devices57, invites111, restricted grants2, ledger1/4; entitlement/cohort1/10/revenue0 retained.
RU backend/registration and new-node writes are authorized and nonzero for this admission;
first-NL services unchanged, invitations0, paid-event mutations0, phone actions0.

Owner accepted the existing TOFU SSH pin without another VNC comparison. Strict host checking
remains; no independent-provider verification claim or relaxation of rehearsal permits.
First preparation's directory-mode failure and the initial lower-priority HTTP override were
reconciled;3 controlled HTTP restarts include1 verified rollback, with no database restore.
A wildcard-listener check/order defect is recorded in the report, not erased: corrected
process-bound health and final registry readback PASS, with an in-process admission guard.
New source52 PASS; final focused regression339 PASS/25 existing environment skips; exact-native
Ubuntu24.04 config/unit/service-user-DAC simulation PASS. Retained Android JVM174 and native
Windows/visual/client-build checks PASS. Broader current full-CI PASS is not claimed.
[Live scope, failures and rollback](releases/2026-11-02-second-nl-ordinary-live.md) ·
[Sanitized receipt](releases/2026-11-02-second-nl-ordinary-live.receipt.json) ·
[Compatible routing source](releases/2026-11-02-fleet-multinode-source.md).

**Retained completed rehearsal evidence, not an active NEXT:** source readiness,
A→B→A, physical role reboot and retirement PASS; trials01–07 RETIRED. Frozen rehearsal
source d3416ea4abacfafc843411f765fb8037722b55d0 and its deterministic signed A/B artifacts
are unchanged. Retained fleet/console480 and paid170 PASS, Django check/migration drift PASS.
The disposable runtime/permit/remote/material/acceptance guards were not repurposed for
permanent use. No new production-layout reboot or second production MESH acceptance claim.
[Reboot evidence](releases/2026-11-02-fleet-bootstrap-2-reboot.md) ·
[Qualified rehearsal hashes](releases/2026-11-01-fleet-bootstrap-2-ready.receipt.json) ·
[Runbook](fleet-bootstrap.md). Older NEXTs below are historical, not concurrent active work.
<!-- /FLEET-BOOTSTRAP-2 current -->

<!-- FLEET-BOOTSTRAP-1 current -->
**FLEET_BOOTSTRAP_1_SOURCE_READY — SOURCE/SYNTHETIC FOUNDATION ONLY.**
Frozen artifact source: `a3fc3bf1c11a686ea444ad36d576c05ac5e24810` (remote-verified).
Strict physical-instance contracts, deterministic signed bundle, atomic sandbox installer,
one-use enrollment, role-health gates and Russian Django inventory/operator audit implemented.
Two identical builds and end-to-end CLI simulation PASS; fleet79, Django fleet10 and existing
focused paid/backend/canary/package170 PASS; Django check/migration drift PASS. The broader
console/fleet run is206 PASS/1 pre-existing synthetic-seeder UUID-prefix failure, retained.
Not live provisioning/data-plane acceptance: remote writes and catalog publication remain
closed; real-role binary provenance/adapters/physical health are live-rehearsal entry gates.
Production writes/user invitations/paid events/phone actions0. Public109/sequence4, catalog4,
paid baseline108, entitlement, ledger1/4/cohort1/10/revenue0 and NL fencing/routes preserved.
Owner109 result is closed; no server-TX investigation or external cohort expansion.
NEXT: **FLEET-BOOTSTRAP-2, separately authorized disposable VM/VPS rehearsal — NOT_STARTED.**
[Runbook](fleet-bootstrap.md) · [Checkpoint](releases/2026-11-01-fleet-bootstrap-1.md) ·
[Receipt](releases/2026-11-01-fleet-bootstrap-1.receipt.json).
Earlier Android/NL checkpoints below are retained evidence, not simultaneous active NEXTs.
<!-- /FLEET-BOOTSTRAP-1 current -->

**1 November — owner beta109 targeted Auto→AWG checks PASS; server TX retained.**
`DESKTOP_SMILEY_BASELINE_STALE_AFTER_REVIEWED_ANDROID107_CHANGE`: exactly one stale
Android106 pin, ChatThreadView.java; current file is byte-identical to accepted public108.
Reviewed voice-preview/recording visibility and message styling only; all49 faces, aliases,
GIFs, provenance, picker/insertion/foreground behavior and the other four source pins retained.
Catalog advances to Android108 with only that source digest changed. Full-file SHA fencing
remains; mismatch diagnostics name the safe relative path. Android production source unchanged.
Follow-up diagnostic validation uses host-independent Windows path parsing, rejecting POSIX
roots, Windows roots/drives and either traversal separator; no source pin or asset changes.
Existing CI41285992226/source4a7bf20 is terminal FAILURE: Android, Windows and compatibility
PASS; Linux failed only the stale baseline. Android includes JVM/control, carrier race,
readiness, native/audio, Gradle/tests/lint, APK verification, emulator AWG/TCP/Auto/system
consent, permission handover/revoke/cleanup, language/dashboard, ARM64 and unsigned packaging.
Its APK is not the final exact-source109 candidate. TCPFORWARD product fix remains accepted.
Local Ubuntu24.04/Python3.12 acceptance: smileys49 PASS, mandatory desktop1230 PASS/182 existing
skips/0 failures/0 errors, dependency60 PASS, JVM contour2 PASS; GTK, Disconnect poll50,
messenger27, smiley9, layout24, map/invitation/recovery/TCP and DEB/AppImage/package smokes PASS.
Minimal-container libXtst/TUN differences were corrected; initial logs retained, no test waiver.
**Full-matrix qualification and offline signing PASS.**
Retained CI-only marker `carrier/ci/beta109-full-matrix-qualification.txt` was pushed as
`600ae52bfac673ca0323bd7c96d6cdd369593624` and remote-verified. Sole candidate Client builds
run41289980872 completed SUCCESS; hosted scope android/windows/linux=true. Android, Linux,
Windows and Windows compatibility all PASS. General desktop release is correctly SKIPPED
(no v-tag/Release prefix); the Android job supplies the exact-source release artifact.
No rerun, second marker, new PLAN ID or production-source change was used to force scope.
Android gates PASS: JVM/control, carrier race, readiness/contracts, unified VPN/audio native,
debug/friends Gradle/tests/lint, APK checks, emulator AWG/TCP/Auto, interactive system VPN
consent with exact com.android.vpndialogs/enabled button/actual click, ownership transfer,
revoke/cleanup, language/dashboard and ARM64 packaging. Downloaded runtime XML has67 cases:
43 executed PASS,24 existing variant skips,0 failures/errors; no gate waiver was added.
Three downloaded UI captures were inspected: CPU display and country/transport selectors
remain visible in off/failure states. This is emulator evidence, not owner109 acceptance.
Linux mandatory pytest, smiley parity, dependency/GTK/Disconnect/messenger/layout/map/
invitation/recovery/TCP and AppImage/DEB/archive/launcher gates PASS. Windows build, Defender
step when available, install/driver/broker/TCP/upgrade/data/UI/invitation/layout/uninstall and
the separate identical-artifact compatibility job PASS. No desktop publication is claimed.
Downloaded ARM64 artifact13076449037 ZIP SHA256
`3c816fbf0b4ef603a712d0337af87b0220739ea15611351208c6685a43c96dcc` PASS.
Manifest: com.familyconnect.app.friends,0.1.18-beta109/code109,ARM64,min31,target35.
All12 native libraries and APK ZIP pass16K alignment. Exact source includes the TCP slot
release fix, system-consent harness and reviewed Android108 smiley baseline; catalog4 routing
and paid backend source are unchanged. Marker bytes/names are absent from every APK member.
Corresponding source/licenses and unsigned signing input verified. Offline signed APK:
SHA256 `2d602aa74e134fd0104fa0900ef28e6086a6eace8f0255f521e09ec48f9edca3`,56216936 bytes;
unsigned SHA256 `8b06f595f4b5eac733d528479768e8088b7f92ae60e2062b6f3606e4e5ec9991`.
Existing signer `67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a`
unchanged; APK signature, signed alignment and unchanged unsigned payload PASS.
**READY_FOR_BETA109_OWNER_UPDATE — immutable109 published and HTTPS-verified.**
Public and invitation versions are0.1.18-beta109/code109; Android update sequence4 is optional
(minimum supported code1, mandatory_after0). Signed APK matches the qualified source600ae52
and CI41289980872 byte-for-byte over verified HTTPS. Public108 remains immutable/downloadable.
Gateway catalog4/signature/routes, paid baseline108, entitlement through2026-12-01T07:09:19Z,
ledger1/4, cohort1/10, revenue0, registry identities/invites/grants and renewal/sync remain
unchanged. Read-only before/after fingerprints match; no backend restart or database write.
Only Android downloads, discovery catalogs and invitation were published; no forced update.
Canary remains COMPLETED_WITH_DEVIATIONS, final108 internet/84s READY PASS; never replay it.
**Owner109 installation confirmed.** Fresh owner
confirmation: «109 УСТАНОВЛЕНА». Read-only09:31UTC observation confirms exact0.1.18-beta109/
code109 from the latest authenticated readiness ACK, with no conflicting latest version.
Existing private owner binding matches the same non-revoked identity; entitlement remains
active through2026-12-01T07:09:19Z, ledger1/4 and cohort1/10. No database or canary write.
**Owner-reported data/UI PASS:** existing data remains present, server CPU is visible and
transport selection is available both before and after the requested single Force stop/reopen.
These data/CPU/selector/reopen checks are owner-reported; transport/cleanup evidence follows.
Read-only pre-Connect snapshot09:39UTC matches the existing owner binding/exact109 and ledger1/4;
the09:37:30UTC challenge/fetch/import ACK is READY with current material. It predates the
requested Connect and must not be presented as Connect latency or Internet/VPN-owner proof.
**Auto109 selected AWG — runtime PASS.** Owner reports one Auto Connect,
AWG selected,3 seconds to connected, Internet working and system VPN indicator present.
Read-only new-NL185.10.158.212 observation matches the existing bound peer: recent handshake,
bidirectional traffic over12s, service active/NRestarts0. No test session or server mutation.
New authenticated109 challenge/fetch/READY import ACK09:42:29UTC follows the pre-Connect
snapshot; provisioning/bootstrap are PRESENT_VALID. Server timestamps share one integer second,
not a measurement of tap-to-READY. The3s value is owner-reported tap-to-connected latency.
Auto's normal-profile priority before restricted fallback permits AWG; this is not MESH
data-path acceptance. No MESH109, whitelist109, independent HTTPS/egress or client OS-owner
inspection PASS is inferred. Earlier canary deviations are not erased by this AWG result.
**Owner109 targeted Disconnect cleanup — owner-confirmed PASS.** The fresh reply
«все нормально» answers the explicit Disconnect checklist: application off, VPN indicator gone,
notification gone and transport selector available. This is owner field evidence, not an
independent Android OS/ADB owner inspection. No extra Connect or forced MESH attempt requested.
Read-only cleanup: the initial12s sample has RX0/TX1400 bytes and no new handshake;
that residual server TX is retained, not labelled immediate complete silence. One fixed60s
follow-up ending09:55:03UTC has RX0/TX8865 and no new handshake. No client return
traffic is observed, but server-originated TX persists; full server quiescence/resource release
is NOT_PROVEN. No retry-until-zero or client reconnect. The registered AWG peer/old handshake
are expected persistent state, not proof of a retained client tunnel. No peer/certificate deletion.
Fresh authenticated exact109 observation, existing binding and active entitlement are preserved;
ledger1/4, cohort1/10, paid baseline108 and gateway catalog4 remain unchanged. Readiness ACKs
are control-plane material evidence and do not prove a live VPN while the application is off.
Result: **OWNER109_TARGETED_AUTO_AWG_OWNER_PASS_SERVER_TX_RETAINED**; install/data/CPU/selector/reopen,
one Auto→AWG Connect/Internet and one Disconnect/owner-reported cleanup are accepted in scope.
MESH109 field traffic and exact tap-to-READY remain unmeasured; earlier canary deviations retained.
No further phone action for this smoke. Paid-baseline109 promotion and controlled cohort
expansion are separate gates, NOT_RUN here; no READY_FOR_COHORT_3 claim or automatic enrollment.
No paid event, CRL operation or cohort expansion is authorized by this publication.

**Current beta109 qualification — TCPFORWARD_PRODUCT_SLOT_RELEASE_DEFECT (1 November).**
Accepted production state remains NL_REPLACEMENT_LIVE/catalog4, public108/Android sequence3,
paid baseline108, owner entitlement through2026-12-01T07:09:19Z, ledger1/4, cohort1/10,
customer revenue0. Canary COMPLETED_WITH_DEVIATIONS; final108 Connect/internet and84s READY
PASS. Earlier stage0/stage1 deadlines and selector defect remain recorded. No canary operation
is pending or replayed; no paid event, CRL, certificate deletion, backend restart or phone action.
Client CI41284629022/source9603e87 failed first at Restricted carrier race regression:
tcpforward TestBatchMixedPeerBulkAndSlotRelease/both, batch_test.go:163, TCP OPEN: stream_limit.
JVM/control and the other reported carrier race packages passed. Android instrumentation,
native build/release packaging did not run; the system-consent change is NOT_REACHED, neither
PASS nor FAIL. No qualified109 APK exists. Public108 remains authoritative.
Accepted108 source3b10199 and9603e87 have identical complete carrier trees, all34 tcpforward
source/test files, go.mod/go.sum and Client builds workflow. Both workflows pin Go1.26.1 and
the same dependency-selected go test -race invocation. Local reproduction uses Go1.26.1.
The exact failing command passed once; that alone is not accepted as proof. A deterministic
endpoint gate delivers the server CLOSE ACK but holds SendContext return: client Close succeeds,
then a valid next OPEN is rejected while the server still counts the completed stream. The
new test is RED on the unchanged implementation, proving a production lifetime/order defect,
not an Android-harness regression or a premature OPEN in the original test.
The correction waits only for already-terminal stream retirement or a removed stream's closing
worker before server admission; worker release now signals the same mutex-protected condition.
Live-stream quota exhaustion still returns stream_limit. No limit, wire protocol, retry policy,
sleep-only barrier, test skip or race removal. Source correction is not a deployed gateway change.
Focused acceptance PASS: exact failing subtest, all mixed-peer cases, full tcpforward -race,
reliablestream/familysession -race, and20 bounded repeated runs of the mixed-peer, forced ACK
ordering and closing-worker tests. Nine forced-order cases cover batching on either/both peers,
concurrent peer/bulk streams and shutdown; owned workers join, active/socket/pending counters and
retained bytes drain to0. Existing stream-limit/lease/FIFO tests pass with unchanged limits.
An initial supplemental worker stress fixture lacked the client Reset-completion boundary;
it was corrected with a condition-driven ActiveStreams=0 barrier, not a sleep or blind rerun.
**STOP_NEW_FULL_CI_FAILURE:** narrow correction4a7bf20b648e335fbdd9a8099916080f71741552
is pushed and remote-verified. Exactly one new Client builds run41285992226 was triggered;
41284629022 was not rerun. In the new run, scope/JVM control/carrier race/restricted readiness
PASS. Existing scope selection enables all platforms for shared carrier changes; no workflow
filter or mandatory gate was weakened. Linux job124787317664 completed FAILURE at Mandatory
desktop pytest: ValueError: Android smiley implementation changed, in desktop smiley/catalog
and packaging-entrypoint tests (4 failed,1208 passed,182 skipped,5 fixture errors).
Snapshot2026-11-01T07:48:31Z: overall workflow still in_progress, Android and Windows still
running; this is an observed failed mandatory job, not a claim that the workflow has completed.
Android native build was running; system consent, language/dashboard, emulator lifecycle and
ARM64 release packaging were NOT_REACHED at this snapshot, not PASS or FAIL. Diagnostics are
retained with exact run/source/job identity. No blind retry, additional CI trigger, unrelated
desktop repair, artifact acceptance, signing, publication or phone workflow after this stop.
Public108/Android sequence3, gateway catalog4, paid baseline108 and owner entitlement/ledger1/4/
cohort1/10 remain unchanged. Canary is not repeated. No qualified109 release or READY_FOR_COHORT_3.
No desktop release tag/publication is authorized; its publishing job is not Android qualification.

**1 November — beta109 UI repair authorized; source candidate, not distributed.**
Owner explicitly authorizes a new Android APK and update sequence4 after the current canary.
Candidate version is **0.1.18-beta109 / code109**; public, invitation and installed owner
version remain exact beta108, Android sequence3. Gateway catalog4 and paid baseline108 stay
unchanged. Do not install109 before final recovery and the owner's final108 Connect.
Additional source review reproduced a second UI cause: the terminal pane hid the entire
country/transport panel after failure, even with enabled controls. Stable failed/off states
now show route controls; cleanup-required shows disabled selectors and Disconnect. Active
connection/cleanup transitions retain the terminal. Error history remains available by tapping
the status label. Fail-closed ownership, authentication and cleanup-before-reconnect are retained.
Two JVM assertions reproduced the hidden-panel defect before the fix. Focused checks now PASS:
56 selected JVM tests and50 Python release/contract tests; one unrelated Windows check excluded.
Disposable-emulator acceptance now checks actual selector visibility/enabling, dial actions,
busy/cleanup states and a failed-state screenshot. Hosted build/lint/native/emulator acceptance,
offline signing, public readback and physical109 acceptance are PENDING, not PASS.
Rollout: accept exact CI artifact, verify source/manifest/native provenance, sign offline with
the existing signer, then publish immutable109 and optional Android sequence4 only after final108
canary recovery. Until publication, rollback is simply retaining public108; never overwrite an
APK or lower a signed sequence. Any later rollback retains device data and uses a higher sequence.
Final canary recovery and owner108 Connect/internet are verified below; earlier deviations remain.
Candidate109 remains unpublished; no backend restart, identity/invite/grant change, certificate
deletion or gateway publication.

### Authorized operational exception — NL-REPLACEMENT-20261030

**Beta109 CI follow-up:** candidatebe37c93 was pushed and remote-verified. Readiness
CI41280655230 failed an outdated source-location assertion: the accepted bootstrap helper,
not FriendsRestricted itself, now calls product.imported. Local reproduction found the same
single failure; the fixture now verifies delegation, synchronized product import, READY gating,
restart and authenticated ACK without weakening any production check.115 focused readiness/
HTTP tests PASS,4 optional cases skipped; no product/wire/auth change. Emulator coverage also
requires the visible status label to retain its history action. A new exact-source Android CI
candidate is required; the earlier pending run/artifact is not accepted for publication.

**Beta109 emulator qualification follow-up:** sourcee6817b5 is pushed/remote-verified;
readiness CI41281001187 PASS. Client CI41281001188 passed compilation/JVM/lint/native setup
and the new Friends dashboard visibility/history-action assertions, but overall acceptance
FAIL: the language recreation test expected Russian and observed the previous English text.
The downloaded diagnostics ZIP matches its GitHub digest. Test review finds that matching
English text could finish the first iteration before a new Activity resumed; the next language
change could overlap that pending recreation. The harness now requires a distinct, resumed,
non-finishing/non-destroyed Activity with the requested locale within15s. Production language,
VPN, authentication and release gates are unchanged; no retry-until-green or skipped assertion.
51 focused Python checks PASS; exact-source hosted emulator/native packaging is pending again.
No qualified release APK, signature, publication, installation or Android sequence4 yet.

**Beta109 system-consent harness checkpoint:** source1d9fb0c readiness CI41282459790 PASS;
client CI41282459786 FAIL at the debug Auto system-VPN consent test (no confirmation button
found), followed by retained-VPN/ownership failures. Friends language/dashboard and ARM64
release packaging did not run in this attempt. Both downloaded diagnostics and debug ZIPs
match GitHub SHA256. The available logcat capture contains boot output rather than the failure;
it does not establish why the dialog was absent. Do not label this a confirmed product fix.
The disposable test now wakes/unlocks the emulator and asserts that precondition before opening
the same system dialog; its test-only Activity keeps the display awake. Exact system package,
button, injected touch, revoke and cleanup assertions remain mandatory, with bounded monotonic
timeouts and screen/keyguard/window counters on failure. Logcat collection now tails main/system/
crash buffers rather than consuming the kernel boot prefix. No production permission, transport,
VPN lifecycle, paid baseline108 or gateway catalog4 change.52 focused Python tests PASS;
new exact-source hosted runtime/native/artifact acceptance is required, not waived or retried
blindly. Public/invitation remains108, sequence3;109 signing/publication/installation NOT_RUN.
Final108 owner recovery is verified; no canary operation is replayed for this CI checkpoint.

**1 November — current owner acceptance continuation (supersedes older pending-phone notes).**
`ANDROID107_WHITELIST_FIELD_ARCHANGELSK_PASS`: owner/tester reports real mobile-whitelist
operation on public107 in Arkhangelsk region. `ANDROID108_OWNER_INSTALL_RUNTIME_UI_PASS`:
owner reports an in-place108 installation, successful launch/runtime and visible server CPU
on the dashboard and country list. These are field reports, not notification-lifecycle or
separate108 AWG/TCP/Auto-MESH acceptance, universal installation or a physical108 whitelist test.
`ANDROID108_WHITELIST_TRANSPORT_EVIDENCE_INHERITED_FROM_107_UI_ONLY_DELTA`: reviewed
accepted107 source16c91fcc → public108 source3b10199; production changes are CPU presentation
and version metadata only; supporting changes are tests, CI diagnostics and publication/docs.
Carrier/Telemost/AWG/TCP/readiness/VPN lifecycle/JNI/trust/routing implementation is unchanged.
Verified-HTTPS APK manifest reads **0.1.18-beta108 / versionCode108**; exact SHA256, size,
signer and CI41243393838/source provenance PASS. Android update sequence3 retained.
Fresh03:44–03:47UTC read-only preflight PASS: RU API/SSH, catalog4 signature/new NL
185.10.158.212/unchanged RU entry, old NL FENCED, new AWG/TCP/Restricted active, current
profile/certificate/CRL/directory, CRL=floor27233, healthy renewal/read-only sync.
Existing OWNER_CANARY_1 binding retained; latest authenticated readiness ACK is exact108.
Paid subscriptions/events **0/0**, cohort **0/10**; canary **PAUSED / NOT_RUN**.
Current order under existing IDs: **ANDROID108 physical transport/cleanup acceptance →
NL_REPLACEMENT_LIVE → BETA0 baseline106→108 source/package/deployment → BETA-0-CANARY-1**.
**Owner timing correction / NL_REPLACEMENT_LIVE:** owner confirms all requested checks
were already completed successfully and explicitly asks to continue coding. Accept the
owner-reported beta108 NL AWG/TCP/Auto-MESH runtime and disconnect/cleanup smoke; do not
require another Connect to reproduce a session after the test has ended. Earlier passive
snapshots were later than the physical tests: absence of traffic is not a failed test.
No retrospective claim of an independently captured handshake, phone trace, per-stage
readiness trace or all notification lifecycle cases. Prior raw observations remain below.
New NL185.10.158.212/catalog4, old NL FENCED and FLEET_MESH_PROBE_1 retained; accepted
infrastructure is not rebuilt or replayed. Last readback paid0/0, cohort0/10, canary PAUSED.
**BETA-0-CANARY-1 live — explicit expiry and exact CRL COMMITTED on baseline108.**
Owner first reports failed connection/locked transport selector, then «подключился».
Record delayed connection recovery and a separate Android UX defect; internet verification is
not separately reported. Fresh authenticated108 import READY ACK at05:38:31UTC and two stage1
certificates expire exactly05:51:00UTC. First fresh ACK is151s after stage1 activation:
the90s server-proof gate is NOT_MET, not retrospectively marked PASS. No phone TLS trace claimed.
Explicit expire APPLIED at 2026-11-01T05:45:39+00:00: subscriptions/events1/3,
cohort1/10, version3, paid_allow=false; purpose internal_canary, amount0/revenue0.
Exact CRL27234 committed at 2026-11-01T05:48:36+00:00, floor27234, directory validation PASS.
One generation, one delivery; exact NL accepted payload matches the RU committed payload.
Three still-valid owner certificates are revoked, including the retained baseline certificate;
no certificate rows are manually deleted. No other device identity/invite/grant is edited.
Temporary forced-command credential removed on NL and private credential removed on RU;
maintenance configuration restored byte-exactly. Existing canonical locator/publisher retained.
Post-CRL180s backend observation PASS (202s): paid denied, latest exact108,
CRL=floor27234 and matching exact payload on RU/NL; registry57/111/2 retained. All three
revocations belong to this owner. Owner reports «не подключается» after the requested single
Disconnect/Connect: post-CRL reconnect denial confirmed as field evidence, not a phone trace.
Renewal/read-only-sync timers resumed at05:52UTC; active timers and successful worker status
confirmed. Temporary credentials removed; original maintenance configuration restored.
**Final30-day recovery APPLIED — owner beta108 Connect/internet and READY proof PASS.**
The existing time/certificate guard passed naturally; no certificate rows were deleted or
expiry values changed. Same OWNER_CANARY_1 binding, accepted baseline108 and sourceaccc4ff.
Activation at 2026-11-01T07:09:19+00:00; exact2592000s paid period ends 2026-12-01T07:09:19+00:00.
Subscriptions/events1/4, cohort1/10, version4, active/paid_allow=true; internal_canary,
amount0/revenue0. Exact private final capsule SHA256 `78ba99793d8779b83702e5478b38501ad17c61e6061fe274fb6e247caa5dc7e2`,
built twice byte-identically; unchanged HTTP candidate/trust/directory and latest108 prechecks PASS.
Only the final payment event was applied. No new CRL, gateway deployment, HTTP restart or
identity/invite/grant mutation. Earlier temporary credentials remain removed and normal schedules
were already resumed; the final activation does not pause them again.
**Final owner recovery verified:** owner reports «подключился работает» on beta108.
Fresh bound read-only evidence: challenge/fetch at07:10:42UTC, authenticated exact108 import
READY ACK at07:10:43UTC,84s after final activation (final90s gate PASS). Current material is
PRESENT_VALID, orchestrator usable, failure NONE, minimum CRL27235 after normal maintenance.
One new valid certificate expires09:52:11UTC, within the paid period ending1 December07:09:19UTC.
Readback at07:14:44UTC: active/paid_allow=true, ledger1/4, cohort1/10, registry57/111/2;
both normal timers active with successful workers, exact HTTP8e74997c… active/NRestarts0.
Temporary credential cleanup/configuration restoration remains the previously verified result;
no credential or schedule was reintroduced. No extra activation, CRL, restart or identity edit.
Canary sequence COMPLETED_WITH_DEVIATIONS, owner recovery PASS: earlier stage0/stage1
90s server-proof misses and the Android selector defect remain recorded, not a blanket PASS.
No additional phone TLS/DNS trace is claimed. The final108 prerequisite for authorized109
publication is met; exact-source CI/artifact/signing/public-readback gates still apply.
**Owner UI follow-up / unreleased source fix:** owner confirms transport selection returned
after Android Force stop/reopen, without clearing data/cache. This is workaround field evidence,
not a repaired installed108 or an AWG/TCP internet acceptance claim.
Refined source diagnosis: FAILED intentionally retains the fail-closed VPN guard until explicit
Disconnect; that retention is not itself a service bug. The UI incorrectly disabled route
selection and labelled the actual Disconnect action as Connect, with a pending animation.
Unreleased source now allows country/transport selection in FAILED through the existing
Disconnect → confirmed off → queued reconnect path. No replacement starts before service-owner
cleanup/release; busy/transitional/cleanup-required states still block route selection.
Primary and accessible dial actions now agree: failed/cleanup-required show Disconnect;
terminal failure stops the pending animation. Auth rejection and fail-closed policy are unchanged.
Regression evidence:2 contract tests reproduced the old defect;17 focused Python checks and55
fresh selected JVM tests PASS, including failed-cleanup/one-owner guards. JVM resource IDs come
from a test-only fixture generated from current XML; no APK, native build or device UI run.
Source-only push skips automatic build CI to honor the no-Android-rebuild instruction; release
CI and installed/UI acceptance remain NOT_RUN, not waived. Public/installed beta108, update3,
catalog4, paid ledger1/3/cohort1/10 and final-recovery time guard remain unchanged.

**Baseline108 production deployment PASS — READY_FOR_BETA0_CANARY_1.**
Latest readback 2026-11-01T04:59:14.654212+00:00; supersedes the two rolled-back attempts below.
Owner explicitly authorized one further candidate restart. Fresh separate private SQLite/
config/artifact backup and isolated restore/integrity/FK PASS; consumed reservations not reused.
Exact candidate HTTP8e74997c… from sourceaccc4ff is now serving; private bound canaryfa43f88d…
retained from the same source. Only paid_beta.py differs from pre-deploy44a6b50f…: current
route members, registration/chat-sync/publisher bytes and admission/config fingerprints preserved.
Effective/running ExecStart, candidate hash, service-user help and existing bound108 lookup PASS.
One controlled restart in this attempt; exact candidate process owns the listener, health PASS,
NRestarts0, rollback NOT_USED. Tested full process/listener/HTTP startup gate825f47b applied.
Real non-cohort verified-HTTPS challenge/fetch/native material validation PASS on baseline108;
CRL=floor27233, directory current, catalog4 signature and RU/new-NL endpoints PASS.
Registry/schema/identities/invites/grants preserved; no migration or non-cohort106/107 revocation.
Paid subscriptions/events0/0, cohort0/10; latest authenticated owner exact0.1.18-beta108/code108
and private bound read-only canary lookup PASS. Renewal/read-only sync active, last success.
No Android build/sign/release, update sequence3/catalog4 change, enrollment or MESH server probe.
Source483 + exact-package5 + startup111 focused tests retained PASS;21 optional cases skipped.
Exact pre-deploy rollback artifact retained; no database restore or paid schema deletion.
Prior two rollbacks remain historical evidence, not the current serving state. Total issued:
3 candidate restarts and2 rollback restarts across separately authorized attempts.
At deployment acceptance canary writes were NOT_RUN. Fresh owner ГОТОВ has now been
received; stage0 is APPLIED as recorded in the current live checkpoint above.

**Android108 public release evidence — 31 October (physical follow-up above).**
The dashboard and country list show explicitly labelled **Server CPU / CPU сервера**
when fresh CPU metrics exist but channel capacity is unknown. No link speed is invented;
CPU is not total/channel utilization. Known-capacity aggregate behavior stays unchanged,
and stale/missing measurements show No data rather than zero. RX/TX remain in the tooltip.
Hosted CI41243393838 at source3b10199 PASS, including actual emulator VPN/UI checks,
381 JVM tests/64 suites, lint and exact-source ARM64 packaging. Both synthetic CPU renders
were downloaded and visually checked.51 focused local tests PASS. Existing offline signer,
16K alignment and verified-HTTPS exact APK/source/catalog/invitation readbacks PASS.
Public updater and invitation now offer108; Android catalog sequence3, minimum1,
mandatory_after0. Updating needs Android consent: install in place without clearing data.
At publication physical108 runtime was NOT_RUN; the1 November owner report above supersedes it.
No phone debugging or reenrollment.
Gateway catalog4, server identities/admission and paid ledger are unchanged; canary PAUSED.

**NL-REPLACEMENT-20261030 / READY_FOR_OWNER_NL_SMOKE.**
Owner-executed Sprintbox console checks at11:52UTC confirm the RU host, synchronized clock,
database integrity, unchanged API/SSH processes and real local backend/proxy challenges PASS.
The diagnostic timeout is localized to journalctl, not the challenge endpoint. A bounded
kernel-ring follow-up at11:54UTC covers the last hour: no OOM, storage, conntrack-full or
lockup match. No service restart/reload, host reboot or product configuration change.
Three consecutive samples from each of operator and new NL at11:54–11:55UTC pass SSH,
verified TLS, real challenge and signed device-status; no504. Current control-plane gates
PASS. The earlier intermittent stall's root cause remains NOT_PROVEN, not declared repaired.
Catalog4/signature/new NL endpoint and unchanged RU entry are reconciled read-only at
11:55:13UTC. No republication or sequence5. Owner subsequently reports AWG/internet working;
owner now confirms the HTTPS egress address matches185.10.158.212 and reports Disconnect.
This is owner-reported AWG egress PASS; resource cleanup is not yet verified. TCP/Auto-MESH not run.
Earlier load diagnosis: fresh NL metrics were hidden by107 when channel capacity was
unknown. The108 publication now shows explicitly labelled CPU instead; channel capacity
remains unverified, with no invented speed or server-monitoring contract change.
Historical107 publication (superseded by108): Android107 was publicly distributed for Android12+/ARM64, following the owner's
explicit instruction to switch all users without phone debugging. Hosted CI41213595334
at source16c91fcc PASS:376 JVM tests/63 suites, lint, carrier race checks,43 executed
instrumentation cases (24 variant skips), real emulator VPN traffic/revoke/cleanup and
quiet foreground notification flags, plus final native/source-provenance packaging.
The downloaded CI APK was qualified, signed offline with the existing certificate,
and read back byte-for-byte over verified HTTPS. The earlier private unsigned107
candidate is not this release; public JNI was rebuilt by CI, not reused from that candidate.
At that publication the updater and invitation offered beta107; signed Android catalog sequence2,
minimum_supported_version1 and mandatory_after0. Installation still needs Android consent.
Exact Codec2 corresponding source/licenses are published alongside the APK.
Physical owner installation/runtime is NOT_RUN: owner explicitly authorized expedited
rollout after CI without ADB. No claim that every device has installed or that the phone's
repeated notification is resolved in the field. Update in place; do not clear data or reenroll.
Gateway catalog4, RU/NL identities, admission policy and paid ledger are not modified.
Canary stays PAUSED. Provider panel1000GB is a traffic quota, not Mbps; capacity remains unverified.

New NL **185.10.158.212** has accepted AWG/TCP and now real production-bound MESH
DNS/HTTPS/egress acceptance. Reused **FLEET_MESH_PROBE_1**; no second identity/invitation,
owner identity or paid event in that server probe. Probe retained non-revoked in encrypted custody.

Join cause: **PRE_CONNECT_OPERATOR_CONTROL_MISSING**. The relative operator-control
boundary was absent in the replacement service working directory. Restoring the exact
retained seven-file boundary fixed pre-Connect configuration rejection; gateway source,
binary, trust, signaling and service environment are unchanged. Direct Telemost join PASS,
then the sole full MESH retry PASS: registration, Family TLS, three DNS queries, four
verified HTTPS streams, new NL egress and bounded cleanup. Three stable samples, zero restarts.

Signed catalog **4** was published; initial authenticated NL readback returned the new endpoint,
RU entry and probe assignment remain unchanged. Actual Android catalog parser PASS without
APK update; Android106 owner AWG smoke is **IN_PROGRESS**, not completed by parser
acceptance. Owner-reported HTTPS egress now matches the new NL; cleanup is still unverified.
Prepared routing artifact and mailbox/monitoring target updates are deployed.
Fresh11:55:13UTC readback validates canonical profile/certificate/CRL, floor **27226**,
RU/NL directory equality and actual SSH snapshot. Renewal evaluates NOOP; no material refresh
is needed at that observation. Normal renewal/read-only sync timers are active/waiting,
last workers succeeded, controller COMMITTED and neither node has an active operation owner.
New NL remains active with integrated publisher rotation; no separate publisher timer.
Old NL remains **FENCED**. No rollback/catalog rewrite or RU reboot was attempted.
Paid ledger **0/0**, payments/revenue0, cohort0/10. **BETA-0-CANARY-1 PAUSED**;
paid-canary, subscription events and Android stage0 stay off. Complete the1 November108
AWG Connect/Disconnect and notification check, then TCP and Auto/MESH once each with cleanup.
A retained notification is a separate UX defect, not an automatic TCP/MESH smoke blocker.
No further gateway-catalog publication. Not NL_REPLACEMENT_LIVE until all owner gates PASS.

NEXT within this same operation: owner installs public108 in place without USB debugging,
checks visible server CPU and notification behavior, completes AWG cleanup, then tests TCP
and Auto/MESH with current readiness import/ACK. Public108 is not proof of installation.
No further Android or gateway-catalog publication is required for those checks.
Canary PAUSED; no new identity, PLAN ID, paid action or automatic queue advance.
Only complete server and owner gates permit NL_REPLACEMENT_LIVE.
[Current evidence and rollback](releases/2026-10-30-nl-gateway-replacement.md).
Earlier provider/network observations below are retained context, not the restoration path.

Read-only ops27.10 evening: NL IO stalls recur (IO-wait peak84%, PSI some
avg10=14.17); separate diagnosis pending, no automatic repair/restart. P1 group4
intact, NL6 recent AWG devices, registry54. Main engineering gate unchanged.

**ANDROID-CONTROLLED-BETA — единственный текущий critical path (owner decision27.10).**
**Historical canary pause/availability diagnosis — superseded by1 November gates above.**
At this earlier checkpoint the owner authorized availability restoration, not canary resumption.
Fresh09:11–09:16UTC comparison finds accepted snapshot/maintenance/gateway hashes,
renewal helper, launcher and base gateway unit unchanged. Paired header-only capture:
19 matching RU outbound SYNs, zero matching packets at NL; no capture drops. Reverse
NL→RU HTTPS connects, while new RU→NL SSH/HTTPS still time out. NL has no attached XDP
or tc ingress/egress filters in this readback. Blocking network hop remains unknown;
no evidence supports an application-code rollback. Recovery is blocked on RU→NL
connection establishment. No production changes/restarts; expired material retained,
not accepted or substituted. Provider network investigation is required; canary paused.
Post-provider boot readback30.10 08:55–09:04UTC: NL administrative SSH restored;
ordinary AWG/TCP, mailbox, Reticulum and monitoring units active. Memory29.19–31.12%,
load0.14–0.25, no swap; this short observation does not resolve the earlier memory rise.
Service recovery is PARTIAL: restricted gateway inactive/disabled, its listener absent;
canonical gateway certificate and CRL expired29.10 11:42:38UTC, directory expired13:04:25UTC.
Floor remains aligned27224; canonical boundary/configuration and accepted snapshot/gateway
artifact hashes retained. Actual RU-origin SSH snapshot times out; direct RU→NL TCP22/443
also time out while local→NL succeeds. Renewal timer waiting, last worker failed.
RU Friends HTTP dispatch responds as expected; paid ledger freshly0/0. No operator
restart, refresh, route/source change or canary action. No full VPN/client acceptance;
46 AWG peers loaded but no recent handshake/traffic in the bounded sample. Canary paused.
This fresh observation supersedes the earlier total-inaccessibility observations below.
Memory retrospective:1282 stored NL samples. Observed post-cutover28.10 median60.10%;
29.10 08:23–08:30UTC58.81–60.90%, rising to87.52% at08:42 and89.92% at09:03.
Metric uses MemAvailable, not merely free memory. Overnight and pre-failure gaps exist.
Per-process RSS/OOM evidence is absent; our application/background workload is not ruled
out. No process attribution or proven causal link to the separate boot panic yet.
Provider screenshot supplied29.10 now identifies a boot-time kernel panic:
VFS unable to mount root filesystem on unknown-block(0,0). This is provider evidence,
not a successful remote readback. Underlying cause and original pre-reboot stall remain
unknown; it does not prove lost data or implicate the application migration. No OS repair
performed. Need full boot log, attached-disk/initramfs/root-target checks and safe recovery.
Owner paused the canary29.10 and requested read-only NL diagnosis. No automatic resume.
NL IP responds, but SSH banner exchange times out from both local and RU vantage points.
Last successful monitor09:03:55UTC: RAM89.92%, disk50.42%; earlier load peak15.55.
Resource/IO stall is a hypothesis, not confirmed OOM or storage failure; console needed.
Owner subsequently requested availability recovery and reported pressing the provider
reboot control. Completion is unconfirmed:09:35–09:37UTC SSH still gives no banner;
ICMP3/3 and TCP22/443 were then reachable. Owner subsequently reported boot completion;
at09:40UTC TCP22/443 time out and ICMP0/3; RU also cannot reach SSH. OS/service startup
is unverified. Owner subsequently reported Running with an empty connected console,
and announced another reboot at10:06UTC. Seven bounded checks through10:09UTC show
no ICMP reply and TCP22/443 timeouts; RU independently confirms both port timeouts.
Reboot mode/completion and OS startup remain unverified. No further power action sent.
No canary resume or application/config change.
Prior live-entry preflight failure follows.
Owner decision29.10: former zero-certificate gate is
**SUPERSEDED_BY_PRODUCT_CONTRACT_REVIEW**. No wait for zero certificates before stage0.
Fresh09:14:18UTC binding/exact Android106/device-invite PASS, ledger0/0, cohort0/10;
baseline safe certificate token dc6b3aa3b462 retained unchanged as evidence.
Actual09:17:07UTC failure: existing forced-command SSH snapshot exits255 with banner
exchange timeout. Renewal timer active, worker not running, last result exit-code/1.
Direct administrative SSH also times out; cause not established. This is failure of
the already-required live route, not a new certificate/infrastructure/source gate.
Canonical migration acceptance retained; no redesign, reconciliation or restart.
Fresh backup/permit/activation NOT_RUN; no paid/readiness/Android/CRL writes.
Parameters fixed: natural600s, Connect90s, post-expiry120s, CRL phase900s,
post-CRL180s, final recovery2592000s; internal_canary/amount0/revenue0.
Future canary continuation requires owner resume first, then the listed minimal
preflight/backup and fresh ГОТОВ before stage0. No automatic repair or resume.
[Current canary evidence](releases/2026-10-27-android106-beta-0-canary-1.md).

**Accepted migration milestone at3996fa0 — READY_FOR_OWNER_LIVE / LIVE_CANARY_WRITES_NOT_RUN.**
PINNED_VENV_RUNTIME_PASS / SNAPSHOT_LAUNCHER_ACCOUNT_REHEARSAL_PASS /
CANONICAL_PROFILE_MIGRATED / RENEWAL_GATEWAY_SNAPSHOT_ALIGNED / CRL_FLOOR_ALIGNED.
Same checkpoint; previous rollback is historical and remains accepted.
Source fix5cc52f6bf967174bdfa34ba89436c4ad3b13ca60 pushed, remote SHA verified.
262 focused launcher/runtime/snapshot/canonical/package/authorization/parser/directory
checks PASS; retained coherent artifacts remain exact and unchanged fromc9c0a4d.
Real temporary-key SSH rehearsal PASS on a fresh secure non-authoritative copy;
cleanup PASS, original authorization bytes restored, removed key rejected.
Fresh private coordinated backups and a separate fresh canonical copy from current
live bytes verified. Only its floor changed27088→27219; CRL bytes/number unchanged.
Actual canonical snapshot PASS **before** the sole gateway restart, again afterward,
and after old-profile retirement. TLS/listener/publisher PASS; accepted renewal evaluate
NOOP with zero writes/promotions, including after retirement. Renewal timer active.
One authoritative canonical profile; all five profile routes and shared root-controlled
lock aligned. Publisher directory route/configuration unchanged, valid rotation accepted.
Old profile and rehearsal copy private/inactive; temporary credentials0.
New continuation budgets: rehearsal credential1/1, timer cycle1/1, offline floor1/1,
gateway cutover restart1/1, emergency rollback0/1. No automatic second cutover.
Final20:20:38UTC28.10: embedded CRL/floor27219, material headroom10170s;
ledger0/0, cohort0/10, owner certificates0, binding/exact Android106 unchanged.
No paid/readiness/Android/stage0 action, RU CRL/sequence mutation or Friends HTTP restart.
Historical NEXT at3996fa0 was owner ГОТОВ; that reply is now received.
The current live-entry certificate-horizon gate above supersedes that pending handoff.
[Canonical-profile receipt](releases/2026-10-28-android106-beta-0-canary-canonical-profile.json).

**Historical entry BETA-0-CANARY-1 — OWNER_CANARY_BOUND_READONLY /
BLOCKED_PROFILE_WRITER_CONFLICT / LIVE_WRITES_NOT_RUN.**
Read-only continuation from9205588 stopped at the required pre-source writer gate.
The active approved credential-renewal schedule reaches the existing root RPC;
its exact pinned NL node stages and atomically replaces the same live profile.
All13 deployed source-member hashes match controller/node pins. This is a legitimate
non-maintenance profile writer, not merely unused code. The running gateway also
references that profile. Moving only snapshot/maintenance would leave them detached
from the renewal-updated profile. Layout separability is not qualified; no source
redesign or package build. Shared publisher parent/group-write, directory, profile,
lock, snapshot route and services remain unchanged. No layout migration, backup,
permit, credential, maintenance operation, restart or canary action; budget0/1.
Fresh signed RU/NL CRL/sequence27216 already observed at entry; floor27088 remains.
No CRL generated by this checkpoint. Final material headroom13266s at readback;
ledger0/0, cohort0/10, owner certificates0, binding/exact106 retained. No-write PASS.
STOP. NEXT — separately authorize a coordinated profile-path/ownership design that
includes the existing renewal writer and gateway reader. Do not migrate only the
snapshot route, change renewal/publisher permissions or begin live canary automatically.
[Split-boundary receipt](releases/2026-10-28-android106-beta-0-canary-split-boundary.json).

**Historical read-only input — BETA-0-CANARY-1 / OWNER_CANARY_BOUND_READONLY /
BLOCKED_CRL_PROFILE_COMPATIBILITY / LIVE_WRITES_NOT_RUN.**
Dependency: CP2 accepted DONE / PAID-AWARE EMPTY-COHORT BACKEND SERVING, publisher
capability preserved, real payment/enrollment NOT_RUN. No CP2 redeployment/restart/
migration/source-package gates. Same ANDROID-CONTROLLED-BETA root, no CP3.
Scope: only OWNER_CANARY_1; planned permanent1/10 internal slot and9 customer slots.
No slot occupied/reserved in the backend yet. No substitute production identity.
Progress: purpose customer_payment/internal_canary in control-plane operational
metadata only; existing payments default customer, zero-value canary, immutable
purpose, separate counters and explicit UI/audit/admin receipt classification.
Local PG+synthetic-volume backup/disposable restore PASS; running console rebuilt,
migration0006 installed,50 bindings/3 old customer records/operations/prior audit and
credentials preserved.118 PostgreSQL console +76 affected backend tests PASS.
Source-only context permissions corrected for restrictive umask (2 tests).
Bounded HMAC-token-only canary wrapper and committed-source packaging implemented:
Normal four-stage path unchanged; emergency recover added only for versions1/2
after natural expiry with no valid certificate, exact30 days from permit.period_start
and execution window<=300s. Bounded dispatch permits server delay0..299s without
rebasing the payload; future/closed dispatch fails RECOVERY_DISPATCH_WINDOW_CLOSED.
Terminal reference_hash marker prohibits new operations
after recovery; identical backend-payload replay alone remains allowed.79 canary
tests PASS; existing backend remains sole authority. No new schema/CRL action or
generic Django production write. Source packaging is lookup_only; see report receipt.
Exact-payload CRL source gate complete: pure builder reused by publish_crl, immutable
private payload/request, one-generation journal, proven-NOT_SENT-only retry (max2
attempts), exact trusted gateway readback, post-acceptance commit/recovery A–E.
98 new tests PASS;206 existing restricted/sync/directory PASS with29 optional native
skips/4 native deselections.118 console/79 canary/76 backend/2 preparation PASS;
Django system/drift PASS. Unbound source package only, no transport/config/permit.
Those source gates performed no production lookup/registry access/mutation, Android
interaction, CRL or CP2 restart.
Read-only continuation from6dff337: exact lookup artifact verified; one owner lookup
and one bound status PASS. OWNER_CANARY_1=`dev_fa4f7e03ca04`, authenticated Android106
observation PASS; ledger0/0, cohort0/10. Private status-only artifact fromad086c0:
two byte-identical builds, permit=null,4 synthetic status/negative-guard checks PASS.
No valid owner certificates; CERTIFICATE_HORIZON_CLEAR. RU material validation PASS.
That initial parser observation is superseded by the read-only f499bdf provenance
review: NL_VALIDATOR_ONLY_DRIFT. Old auxiliary parser maximum3600s; actual forced
command maximum14400s, matching current directory/timestamp function hashes. Same
exact bytes/lifetime13401.739755428s PASS on actual gateway; no precision mismatch.
96 affected tests,48 synthetic parser and18 gateway/floor checks PASS; no correction
package built because runtime parser drift was not proven.
Separate live-entry blocker: the actual forced command is a read-only security snapshot
endpoint; incoming CRL payloads fail MAINTENANCE_TRANSACTION_REQUIRED. Embedded and RU
CRL27211 match, minimum_crl27088, guard=max(embedded,minimum). No next-payload/floor
update path is established on this command: CRL_FLOOR_UNRESOLVED, not accepted as
CRL_FLOOR_LAG_NONBLOCKING. This is a delivery-contract gap, not proven numeric corruption.
No lookup/status repeat or binding change. Owner certificates remain0, ledger0/0.
Local read-only monitoring active/fresh, NL registry UNAVAILABLE, production writes
disabled. Protected ledger/identity/policy, owner certificate/readiness scope and
service/material/profile state unchanged; concurrent unrelated certificate/readiness/
chat activity disclosed, no whole-DB equality claim. Materials exceed720s at readback.
Completion gate: exact authorized-device binding; live activation/paid certificate
boundary/MESH Connect; natural expiry and new challenge/fetch/reconnect denial;
active-session behavior; CRL generation/propagation; recovery/reconciliation and
reactivation on the same identity; Android state preservation. All live stages NOT_RUN.
Emergency recovery source gate complete; binding is read-only, paid/live acceptance
remains NOT_RUN. Historical review proposed bounded maintenance/delivery and
floor-contract reconciliation. Source is ready; production continuation is blocked by
the fresh preflight above. Preserve the snapshot. Do not
enable generic writes or substitute the old mutating archive. No repair, refresh,
phone opening/Connect or request for ГОТОВ while live entry is blocked. No bound
write permit, canary write credential or CRL transport is installed.
Final same-identity30-day active
recovery is a future live gate, not synthetic acceptance transferred to the phone.
[Bounded checkpoint](releases/2026-10-27-android106-beta-0-canary-1.md).

**Accepted input CONTROL-PLANE-2 — DONE / PAID-AWARE EMPTY-COHORT BACKEND SERVING.**
Dependency: accepted CONTROL-PLANE-1 at21dd8d72ad5505cd82631856083694729d292c8b.
Gate: exact paid-aware bundle; read-only preflight; consistent private backup/recovery;
existing paid schema PRESENT_EMPTY, no repeat migration; guarded Friends restart;
unchanged non-cohort access;
read-only local bridge/continuous collection; synthetic production-identical expiry/
revoke/CRL/recovery. No real subscriptions/events, client/gateway changes or public console.
Current continuation from90ad148: typed D-Bus observer53 +existing ExecStart8 tests
PASS,9 private runner-flow tests PASS. Live empty/nonempty jobs readback confirmed.
Fresh20:09 preflight/PRESENT_EMPTY backupff9d0c50…/isolated restore PASS. Own drop-in,
effective full argv guard and one actual rollout restart PASS at20:10:09UTC.
New PID486622/NRestarts0 serves exact HTTPdcd76998…; three post-start observations
plus independent listener/health/inventory/empty-cohort readback PASS. Critical
registry/admission/publisher fingerprints unchanged. Consumed1 rollout/0 emergency;
no second candidate restart. Pre-start harness stop spent no restart; historical
receipts preserved. No migration, rebuild, real paid/client/gateway mutation.
Historical NEXT was CP2 rollout review; the owner has accepted it. Live paid
CRL/session/recovery acceptance remains open under the canary gate, not a CP2 retry.
Previous attempt evidence: exact publisher-preserving bundle6ea4ef3a…/source8b4177d unchanged;
fresh baseline/empty-schema/NTP gate and backup643fe650…/isolated restore PASS.
New ordered drop-in selected exact candidate; effective ExecStart guard PASS.
Subsequent pre-start observation raised JSONDecodeError; no restart requested.
Only own drop-in removed; independent final readback confirms original unit/PID,
healthy old runtime21d64558…, paid rows/events0 and unchanged non-cohort/publisher
fingerprints. That attempt consumed0/0; the owner now permits the continuation above.
8 guard tests rerun PASS,192 prior acceptance retained. Historical evidence
preserved, no migration/rebuild/client/gateway/real paid mutation. Live CRL/session
acceptance remains open. Stale Linux active blocks removed, no desktop task resumed.
[Exact evidence and finite next gate](releases/2026-10-27-android106-control-plane-2.md).

**Принятый вход CONTROL-PLANE-1 — DONE / LOCAL SYNTHETIC + PRODUCTION-READONLY.**
Dependency: accepted CONTROL-PLANE-0 at `a948d2328b5bd419b7d88be04b719c1dc6e16646`.
Gate: русский Admin/UI; 50 synthetic identities без изменения paid cap10/authority;
раздельный production-readonly inventory/fleet snapshots; technical telemetry models,
charts/filters/drill-down с явными unknown/stale boundaries; no production writes.
Gate met:95 PostgreSQL console +76 existing backend tests PASS, Chromium desktop/mobile
PASS. RU54 устройств наблюдались; NL registry недоступен; server stats read-only.
Client production telemetry/continuous alerts не собираются; production deployment,
real payments/enrollment NOT_RUN. Android106/backend/catalog unchanged.
[Checkpoint](releases/2026-10-27-android106-control-plane-1.md),
[runbook](../control_plane/README.md). Не новый PLAN root и не paid launch acceptance.

**Принятый вход CONTROL-PLANE-0: DONE / LOCAL SYNTHETIC ONLY.** Dependency —
accepted PAID-ENTITLEMENT-MVP at `ac90a2ac2f9e053b367bc3f7dde1711e94fd24a6`.
Django/PostgreSQL console, not a new product/PLAN root. Source of truth remains
Friends registry/paid_beta; no subscription ORM/state-machine duplication.
Completion gate: local Compose/PostgreSQL + customized Admin/dashboard/charts,
device lookup/readbacks, immutable intent/preview/confirm/reconcile, payment/cohort/
incident/audit/release metadata; actual synthetic backend integration, permission/
CSRF/concurrency/uncertainty tests and visual QA. Gate met:57 console+76 backend
PASS, desktop/mobile browser5 synthetic operations PASS. Production registry,
deployment, real payment/enrollment NOT_RUN; Android106/client/catalog unchanged.
[Checkpoint](releases/2026-10-27-android106-control-plane-0.md),
[local runbook](../control_plane/README.md). This is local implementation acceptance,
not approval of live billing or production console security.

Preparation и **PAID-ENTITLEMENT-MVP source checkpoint DONE** (originally NOT_DEPLOYED;
now CP2 DEPLOYED_EMPTY_COHORT);
controlled paid launch **BLOCKED** только на фактических Beta-0 gates в
[MVP report](releases/2026-10-27-android106-paid-entitlement-mvp.md).
Dependencies: exact accepted signed106/reference, owner-accepted
**ANDROID106-MESH-FIELD-1 PASS**, read-only canonical activation/admission lookup.
Положительный field result: real external user/whitelist network/ordinary app/MESH;
не Windows/Linux PASS. Desktop parity не prerequisite Android beta.

Exact106 APK manifest/signature/source inventory verified; one accepted hash,
unsigned106 builds не кандидаты.49 locked backend +20 JVM tests PASS; synthetic
vault/identity reload×3 не заменяет full installed APK upgrade и три запуска.
Новый authenticated106 READY ACK отделён от stale support84; production device
не менялся. Никаких Android source changes/rebuild/signing/publication автоматически.

Owner Beta-0 scope: максимум10 existing activated Friends devices, new106 installs
или already106, exact accepted APK без rebuild; older-version users исключены.
Private verified handoff, manual payments/operator events; external acquiring API
и older-version upgrade не Beta-0 prerequisites (не PASS). Новый top-level ID нет.

Bounded PAID-ENTITLEMENT-MVP: отдельные мигрируемые subscription/event tables,
atomic paid opt-in/cap10/idempotency, server effective state и private operator CLI
DONE. Non-cohort admission unchanged; paid state rechecked challenge/fetch,
certificate/readiness capped by entitlement/material expiry.243 targeted PASS,
10 nginx skips/8 external-integration deselections; no general CI claim. No live
migration/deployment/payment/cohort mutation, no Android source/APK/wire changes.
[Runbook](paid-beta.md) separates private receipts/operator attestation from remote
signer proof and documents existing-cache/CRL revocation bounds.

Completion gate: applicable14 launch rows under Beta-0 scope need exact evidence.
Remaining: review CP2 deployed-empty-cohort evidence and live paid CRL/session/
recovery acceptance (retained synthetic tests are not live acceptance); approved
private handoff/opt-in roster/operator, legal/subscription text, monitoring/stop
ownership. Source tests do not prove live paid enforcement. No pre-paid backend
rollback with nonempty cohort; saved105 does not authorize downgrade/uninstall/
reset. Public updater60/catalog unchanged; no launch or payment collection yet.

**Linux L04.2 PAUSED / NON-BLOCKING DESKTOP ENGINEERING, не DONE.**
R3 SOURCE GATE DONE/review accepted; .11 CONSTRUCTION DONE/frozen internal candidate,
exact0.2.12~l03.2.11/candidate570a5515…/system34b27cb9… read-only. Source/native/
system/reference/46 tests/embedded equality PASS; inner exit0, outer exit1 только
root-owned `embedded.json` collision. Installed package/live P0/P1/Auto NOT_RUN;
product defect не установлен, overall CI PASS нет. Collision — existing D02/CI
debt, не Android launch blocker. Linux installed acceptance только отдельным
потоком после controlled beta; не повторять harness, не переименовывать receipt,
не чинить launcher, не rebuild/install/rollback, не использовать retained identity,
не запускать P0/P1/Auto/AppImage lifecycle/L05/L06 и не публиковать Linux artifacts.

**STOP. NEXT — закрыть только фактические Android controlled-beta launch blockers.**
Следующий конечный этап — production read-only owner lookup/binding в BETA-0-CANARY-1,
не автоматически. CRL helper source gate завершён, пакет только unbound.
Live procedure не начинать до owner ГОТОВ.
Только OWNER_CANARY_1; customer payments/
enrollment не разрешены. Ни одного live canary stage пока не выполнено. CP2 принят,
бюджет consumed1 rollout/0 emergency; его deployment/migration/restart/gates не повторять.
Terminal scripts не запускать, paid schema не удалять. Read-only monitoring продолжается.
Новый top-level PLAN ID и CONTROL-PLANE-3 не создаются.

### Предыдущие priority/ops records — исторические, не активные NEXT

Ни один сохранённый ниже Linux NEXT не переопределяет owner decision27.10.

Ops27.10:4-member P1/binary verified intact; NL8 recent AWG devices,54 registry
records. Follow up NL intermittent IO stalls and legacy RU Docker worker health
without automatic restarts. Target106/P1 use remains unobserved; no new deployment
needed based on this check. [Receipt](releases/2026-10-27-vpn-health.md).

P1 expansion26.10 DONE in requested server scope: max4, exact original3 plus
requested tester, one authorized restart, loaded binary/policy/TLS verified. No client
rebuild/identity/entitlement reset. Remaining external observation: target106/P1
negotiation; not a reason for another deployment. Earlier pending cap3 notes are
historical. [Receipt/rollback](releases/2026-10-26-p1-four-members.md).

Explicit P1 follow-up: preserve owner+2 existing testers, add requested third
tester only after tested gateway4-member support and coordinated shared restart.
Current hard cap3 prevents configuration-only addition; no production write yet.

requested tester narrow follow-up: no MESH grant mutation needed (already eligible).
Existing shared signed106 verified; private file handoff is distinct from new
release/publication and from proof of target in-place upgrade. No P1 group change.

requested tester26.10: BLOCKED before production by installed-signer and identity-
preservation evidence gates. Target-specific trusted package/signer/channel and
upgrade-state evidence required to resume; stale support version alone insufficient.
Do not re-enroll, grant extra rights, reset data or publish speculative migration.
[Read-only findings](releases/2026-10-26-negv-seamless-upgrade.md).

Ops snapshot25.10 supersedes24.10 counts:54 registered/50 non-revoked,
NL5 recent AWG clients, RU0; legacy Docker worker unhealthy remains unresolved.
No automatic restarts/deployment. MESH/legacy counts and authenticated end-to-end
acceptance not performed. [Read-only report](releases/2026-10-25-vpn-health.md).

Отдельный ops follow-up24.10: read-only VPN check завершён,53 registered/49
non-revoked; NL8 recent AWG clients, RU0. Разобрать legacy Docker worker unhealthy
и таймауты чтения journal без перезапуска; MESH/legacy pilot users отдельно не
подсчитаны. Это не смена engineering priority и не разрешение на deployment.
[Срез](releases/2026-10-24-vpn-health.md).

**Текущий bounded task — L04.2; R3 PARTIAL / PACKAGE_GATE_FAILED (environment harness finalization).**
R2 FINAL PARTIAL / READINESS_CAUSE_UNRESOLVED accepted; original typed fetch
cause was masked by expired cache. Live .10 Connect is prohibited. R3 adds no
new top-level ID. Required sequence: deterministic old-red → exact-error and
bounded-cooldown source correction → complete source gate → new matching system
and internal .11/package gates → one corrected P0; P1/Auto/lifecycle/AppImage only
after preceding PASS. First new affected/package/live failure stops progression.
Exact Go race/native15/combined3/MESH157/cleanup32/desktop1317+82skip PASS.
Source2d125137 review accepted in affected scope; runtime/tests/locks unchanged.
Gson and missing Go-cache failures reviewed as environment-only. Retained
Gradle171/classpath/JAR/javap PASS, no Gradle replay. Offline cache closure PASS;
one authorized Android/Python selection143 PASS. Bounded readiness workflow paths
committed e93bf7d; canonical run40491350035 SUCCESS. Raw full suite remains FAIL:55 FAIL/3373 PASS/105 SKIP/0 ERROR; no overall CI PASS.
Review normalization: common35 + local-only1 + fixture-absent19 = exact union55,
new/missing IDs relative to union0. ENVIRONMENT_FIXTURE_INPUT_ABSENT19 is existing
D02.1-R/CI debt, not a product regression. After separating it, exact accepted
local36 remains. Union55 is NOT a newly adopted permanent baseline. Full suite
will not be rerun; no historical capsules fabricated, tests suppressed or changed.
Source gate DONE/review accepted; continue new native/system, bounded reference
advancement and internal .11 package gates, then one corrected P0 only after PASS.
New native/system34b27cb9 construction/readback and reference gates PASS;
reference/candidate tests46 PASS. .11 candidate570a5515/system34b27cb9 built and sealed, source_dirty=false;
embedded candidate/system equality PASS/container exit0; launcher exit1 on
root-owned receipt overwrite (ENVIRONMENT_HARNESS_FINALIZATION). No product defect
established; no replay/harness patch. Remaining installed package/live gates
NOT_RUN. Containers removed; .10/.11/READY/protected seven byte-identical. R1/R2 primary/
cleanup/containment/drain semantics unchanged. Exact sealed .10 candidate remains
4264406722f6dd3efb83e9d9666e67180ce4f950333bb3e711bcbb4f5068b55a,
sourceb8e9196/system8ab7f298; Phase B/setup/GUI authorization retained.
No server/material/policy changes, manual fetch/cache deletion, owner-workstation
use, messages, voice acceptance, signing or publication. Relay probe correlation
gap is L06 observability debt, not a reason to expand RNS/public protocols here.
[Current R3 report](releases/2026-10-27-linux-readiness-cause-preservation-l04-2-r3.md).
L04 IN_PROGRESS; L05 NOT_RUN/delivery_unavailable backlog; L06/L07/L08 queued.
**STOP. NEXT — review L04.2-R3 package-harness finalization.**

**OWNER-CHAT-UX-2-INSTALL — PARTIAL / owner-use accepted.** По owner review exact
0.2.12~l03.2.9 установлен, candidate/package/system PASS, одно main window/embedded
chat, один ChatClient/D-Bus owner. Две unknown queue events исключены из acceptance
evidence, product defect не установлен. Не продолжать этот task; owner workstation
не использовался для L04.2, дополнительных messages/smiley/composer/visual checks нет.
Это не full L05 и не publication PASS.

[CHAT-UX-2](releases/2026-10-26-chat-ux-2.md) source/package DONE; .9/sourcecb81cd5/
candidate6f312d1e…/system43266d97… immutable. Прежние local3353 PASS/36 FAIL/101 SKIP/
1 FD teardown ERROR и CI full54/54/53 FAIL не скрыты; overall full-suite PASS нет.
CHAT-UX-1 product design superseded; historical evidence .7/.8 сохранено.

### Предыдущий compatibility checkpoint — не активный NEXT

**U2604-COMPAT — CHECKPOINT PASS в compatibility scope.**
LOCAL-OWNER-UPGRADE **BLOCKED на ABI**: Ubuntu26.04/Python3.14.4 не поддерживается
frozen .5/Python3.12. Workstation/launchers/private state unchanged.
Read-only source probe в disposable Ubuntu26.04.1/systemd259/Python3.14.4 **PASS**:
exact locks, RECORD630/strict imports17 distributions, platform libraries и129 tests.
Отдельный exact internal .7: candidate c79b4feb…/source3df82b4/system43266d97…;
packaging/runtime metadata/tests only. DEB/AppImage/imports/pkexec/READY, rollback,
tamper/locks/state, native/Auto/DIRECT и AWG/TCP prestart gates PASS.
Full desktop1199/83/0; full suite3257 PASS/55 FAIL/104 SKIP, без suppression;
отдельный technical debt, не общий CI PASS. Старые .5 hashes/IDs immutable.
[Report](releases/2026-10-26-linux-ubuntu2604-python314-compat.md).
L04.1 DONE сохраняется; L04 только L04.2. Publication/L04.2/L05/teardown/live VPN NOT_RUN.
Исторический STOP сохранён в U2604-COMPAT report; установленная .7 подтверждена выше.

### Frozen baseline — не текущая задача

**L04.1-LIVE-2 DONE / review accepted; L04.1 DONE в installed Linux AWG/TCP scope.**
Review принимает E/F1/F2; принятые P1/P2/A–D и клиентский F2 не повторять.
Exact **0.2.12~l03.2.5** frozen как **Linux AWG/TCP Beta candidate**, internal/unpublished;
candidate/source/system и artifact bytes неизменны. Signing/publication NOT_RUN.
Registry restart во время F2 — отдельное operational observation: первый readback
FAIL сохранён, uninterrupted continuity **NOT_PROVEN**, причина неизвестна,
assignment/configuration не изменились. Это не новый client defect или задача R3.
Parent **L04 IN_PROGRESS только из-за L04.2**. L04.2/L05/device teardown **NOT_RUN**.
Full-suite residual54/54/54 failures остаются отдельным техническим долгом; не общий CI PASS.
[Final installed report](releases/2026-10-25-linux-installed-awg-tcp-l04-1-final.md),
[единственный beta-freeze manifest](releases/2026-10-25-linux-awg-tcp-beta-freeze.json).
**STOP. NEXT — решение владельца о signing и ограниченной публикации Linux AWG/TCP Beta.**
Никакого автоматического L04.2/L05/teardown, F2 replay, R3, rebuild или публикации.

### Исторические checkpoints — не текущие статусы или NEXT

**L04.1-LIVE-2-R2 DONE / review accepted (source/package).**
Review exact .4: P1/P2/B1/B2/C1/C2/D PASS, E FAIL/review accepted, F1/F2 NOT_RUN.
Normal queued Connect/Close: deterministic overlay4 FAIL → targeted197 PASS.
Новый .5/source1c2beb6/candidate f0ee1760…: exact offline systemd255 DEB/AppImage
package/integrity PASS; system8d7d78ec… byte/contract verified unchanged, .4 immutable.
Full desktop1191/84; Linux/AWG/TCP/package CI PASS, isolated root→UID/Auto/DIRECT
и combined/lifetime PASS. Full CI54/54/54 failures: Docker readiness-receipt assertion
дополнительно к historical53, без исправления/повтора; общего CI PASS нет.
В самом R2 private identity/gateway/live E/F не использовались; последующий live
checkpoint указан выше. L04.1 IN_PROGRESS; L04.2/L05/teardown NOT_RUN.
[Source/package report](releases/2026-10-25-linux-queued-connect-close-l04-1-live-2-r2.md).

Цель — тот же Family Connect на Linux/Windows, что принятая Android beta106-recovery,
а не отдельные реализации продукта. [Текущий срез](STATUS.md) — источник текущего состояния.
Продуктовый checkpoint: phase22, source baseline `664342a6566792a4ea621274a369bcd6b6012143`.
D00 — организация документации; следующие строки являются очередью, не разрешением на автозапуск.
L03.1/L03.2 **DONE (review accepted)**; parent **L03 DONE** в scope полного
внутреннего Linux-кандидата. Исторически **L04.1-LIVE-2: PARTIAL / review accepted**, STOP на B1.
**L04.1-LIVE-2-RESUME PARTIAL / review accepted**, тот же ID; STOP на первом новом дефекте E.
P1/P2 continuity, B2, C1/C2 unavailable и D channel-loss/recovery PASS.
Queued Connect не отменяется при Close: busy/open, Future queued; helper/TUN0,
generation0/null. Только безопасный fixture cleanup; F1/F2 NOT_RUN.
Exact .4 A/B1 review accepted, не повторялись. Три stable pre-action reads,
структурный firewall/readback/state PASS; KVM/secret copies уничтожены.
Product/candidate и original FC-3YSQ-BE2D/nl сохранены. Review E принят;
R2 correction принят; текущий installed итог и единственный NEXT указаны выше.
L04.1 IN_PROGRESS, L04.2/L05/teardown NOT_RUN.
**L04.1-LIVE-2-R1 DONE / review accepted (source/system/package).**
Final internal0.2.12~l03.2.4/source053c4e5/candidate42ea0699…/system8d7d78ec…,
authorization2; .3 — immutable intermediate. Actual AWG/TCP up1/start0,
IDLE/generation2/pending null/poll PASS; unknown outcome fail-closed, первая
diagnostic category сохраняется через recovery. Exact system/package/rollback/
coherence/actual old-build refusal PASS; desktop1195/96. Linux/AWG/TCP/package CI
PASS; native/DIRECT initial FAIL, один unchanged rerun PASS (оба receipt сохранены).
Full CI54/54/53 failures, общего CI PASS нет. В самом R1 live B1/B2–F NOT_RUN;
private state/gateway не тронуты; последующий installed RESUME указан выше.
LIVE-1 PARTIAL принят review; final-2 retired для завершения L04.1, прежние PASS
сохраняются только за этим exact build. Red actual backend/GTK race подтверждён;
generation-fenced unlocked poll и queued Disconnect cancellation: адресные229 PASS.
Source57f8eff, internal0.2.12~l03.2.2/candidate d9c0d07f…; unchanged build-9.
Desktop1121 PASS/85 SKIP, integrity и оба systemd255/pkexec package gates PASS;
Client Linux/AWG/TCP/native/root→UID/Auto/DIRECT/package CI PASS;
control/phase0/Docker54/54/53 failures и voice FAILURE сохранены.
L04.1-LIVE-1-R **DONE / review accepted** в source/package scope.
[Correction report](releases/2026-10-25-linux-poll-disconnect-l04-1-live-1-r.md).
Новый exact candidate установлен в новой KVM Ubuntu24.04/systemd255:
DEB/setup/AWG/TCP/HTTPS/64KiB↓/↑/single Disconnect PASS. Original AppImage
close/reopen → один Disconnect PASS; поздние polls25s не возвращают CONNECTED.
Review принимает fresh nonce DNS на actual TUN с matching request/reply после flush:
валидный terminal positive/NXDOMAIN/NODATA contract, не только exit0.
RETEST **DONE / review accepted**, positive installed AWG/TCP gate завершён.
Network/DNS/IP cleanup и state preservation PASS; предыдущий guest уничтожен.
[RETEST evidence](releases/2026-10-25-linux-installed-awg-tcp-l04-1-retest.md).
AUTH/PROVISION **DONE, review accepted**; существующая FC-3YSQ-BE2D/nl, без новых
identity/invite/assignment. Parents **L04/L04.1 IN_PROGRESS**; LIVE-2 PARTIAL, L04.2 NOT_RUN.
Exact final-2 source `cf66532`, candidate `9d4b13cc…`, AppImage/DEB0.2.12~l03.2.1
не пересобраны: real KVM Ubuntu24.04/systemd255, DEB/pkexec/READY, AWG×3/TCP×1,
DNS/HTTPS/transfers, handoff/cleanup PASS. AppImage AWG/traffic/single-owner PASS;
после confirmed GUI close/reopen Disconnect отказал на connection-operation lock.
Это first-failure STOP, не полный LIVE-1 PASS. Cleanup-only после освобождения lock
восстановил baseline; guest уничтожен, исходный state/cache/floors/receipt сохранены.
[Отчёт LIVE-1](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-1.md).
LIVE-2: A actual installed tamper/reinstall PASS; B1 root lock не допускает transport,
но helper up1 и pending/APPLYING остаются после освобождения lock (generation0→1).
Network/state сохранены; pending не очищен вручную, guest уничтожен. B2–F NOT_RUN
по first-failure STOP. Никакого rebuild/source fix; [отчёт](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-2.md).
Исторический first-failure STOP; continuation exact .4 принимает P1/P2/B1/B2/C1/C2/D.
E FAIL/review accepted; F1/F2 и device teardown NOT_RUN. NEXT только review R2.
**L01/L01-R review принят в Linux source/native/root→UID/isolated-kernel scope. Review L02.2 принят: локальный критерий L02 authenticated OFF→ON→OFF через Manual и Auto/MESH выполнен. L02.1-R atomic RetainChat/terminal recovery и L02.1-R2 status classification приняты. D01.3/D01.3-R приняты в public completion/admission scope. L03.1/L03.2 и parent L03 приняты; correction L04.1-LIVE-1-R и RETEST приняты, NEXT только review LIVE-2-R2. Review D03/D04/D05, D02.1 collection/import isolation и D02.2 public-reference принят.
Review D02.1-R и fleet-документации `1725656` принят;
D02.1-R остаётся PARTIAL/NOT_RUN; D01 открыт. Дальнейшие L04.2/L05 и Windows задачи не начинаются.**

Порядок по умолчанию: D01.1 → D01.2 → D02.1 / принятый review D02.1-R → D02.2 / review → D03 → D04 → D05 → Linux → Windows → R01.
Зависимости в таблицах — необходимые результаты, а не требование заново выполнять завершённые фазы.
Каждый ID — отдельный ограниченный пользовательский результат, отдельные проверки и commit/push.
`DONE` = выполнен указанный критерий, `NEXT` = ещё не начат, `QUEUED` = не начат как отдельная задача.
Это не означает отсутствия всего кода в QUEUED: существующие части переиспользуются и проверяются.
Отсутствие физической ОС не закрывает её gate и не блокирует доступную другую ОС;
фиксировать точный NOT_RUN и короткую инструкцию, согласовывая следующий ограниченный шаг.

## Подготовка и известный дефект

| ID | Результат | Зависимость | Статус | Критерий завершения |
|---|---|---|---|---|
| ANDROID-CONTROLLED-BETA | Controlled paid Android beta readiness | exact signed109/source600ae52; full CI41289980872 PASS; existing bound owner | BETA109 TARGETED OWNER CHECKS PASS / SERVER TX RETAINED / COHORT HELD | [Current receipt](releases/2026-10-30-nl-gateway-replacement.md#android109-general-publication--1-november): install/data/CPU/selector/reopen, Auto→AWG Internet and owner Disconnect cleanup PASS; bounded RX0/no new handshake, server TX persists. Full server cleanup/MESH109/exact tap-to-READY not proven; paid canary remains COMPLETED_WITH_DEVIATIONS. Paid baseline108/cohort1/10 unchanged; baseline promotion and [launch gates](releases/2026-10-27-android106-controlled-beta-readiness.md#minimal-controlled-launch-gate), including legal/explicit opt-in/monitoring/stop ownership, remain separate; no automatic enrollment/deployment. |
| CHAT-UX-1 | Первый продуктовый desktop messenger UX checkpoint | explicit owner request; installed Ubuntu26.04 .7; штатный prepare-chat | IMPLEMENTED / REVIEW; validation PARTIAL | [Report](releases/2026-10-26-chat-ux-1.md). Одно GTK окно/ChatClient, adaptive dialogs/bubbles, fixed4096-byte composer/native emoji, bounded onboarding; backend unchanged. GTK27, desktop1226, exact package/AWG/TCP/integrity/12 screenshots PASS; mandatory full57 FAIL unsuppressed, no overall acceptance PASS. Built .8 sourceb094595/candidate0bf09cee…, system43266d97… unchanged; owner install/publication/L04.2/full L05 NOT_RUN. STOP for review. |
| U2604-COMPAT | Отдельный Ubuntu26.04/CPython3.14 source/system/package candidate | exact lock compatibility probe; explicit owner request; frozen .5 immutable | CHECKPOINT PASS (compatibility scope; review pending) | [Report](releases/2026-10-26-linux-ubuntu2604-python314-compat.md). Exact .7 candidate c79b4feb…/system43266d97…, manifests [3,14], imports/DEB/AppImage/pkexec/READY/rollback/tamper/barriers/state PASS. Full suites executed unsuppressed: local3257/55/104; general CI not PASS, residual debt retained. No workstation/private identity/gateway/live VPN. STOP for review. |
| LOCAL-OWNER-UPGRADE | Установка совместимого candidate на workstation владельца | отдельный review U2604-COMPAT и разрешение владельца | Исторический ABI blocker .5; установленная .7 теперь read-only verified | CHAT-UX-1 подтверждает только installed .7 manifest/dpkg и owner context prepare-chat, не воспроизводит acceptance/upgrade. Новая .8 владельцу NOT_RUN; сначала review CHAT-UX-1. Остальные installed checks не объявлены выполненными и не запускаются автоматически. |
| D00 | Компактное состояние и последовательный план | phase22 / baseline | DONE | Новый сеанс читает STATUS + выбранный ID; история сохранена побайтно, ссылки и diff проверены; commit/push с remote SHA отражён в итоговом ответе. |
| D01 | Зависимости Linux/desktop CI | D00 | IN_PROGRESS | Dependency gates D01.1/D01.2 отдельно от общей CI-приёмки; закрытие требует полного PASS обязательных suites после устранения остаточных blockers, без скрытия тестов. |
| D01.1 | Client builds/linux, AmneziaWG pilot, TCP pilot | D00 | PARTIAL | Dependency gates `26f71d6` приняты review; реальные Python3.12 imports/адресные CI PASS. Полный desktop FAIL: RNS capsule, AWG Auto lifecycle assertion; PARTIAL сохранён. |
| D01.2 | Linux control, phase0, Dockerfile.control test-stage | принята dependency-часть D01.1 | PARTIAL | На pushed `07b52e3` Python3.13 imports/адресные gates PASS ×3; Docker root 22 passed. Каждый full suite: 9 owner_handoff/prepare collection errors, exit 2 (D02); обязательные gates сохранены. |
| D01.3 | Public chat probe/prepare completion и следующий admission | L02.2/local L02 review принят; D03/D04/D05, L01/L01-R сохранены | DONE (review D01.3-R accepted; public completion/admission) | [Отчёт](releases/2026-10-24-desktop-chat-admission-d01-3.md): actual Host/ServiceHost/ChatBridge и Unix IPC, event-barrier red2/green; EOF после cleanup сериализован с admission, bounded client wait без open/HTTP retry. Public4/native caps и drain/accounting сохранены. 266 адресных + финальные24, прежние15/combined3/root→UID PASS. Production `23e3c5513ab9c37e919f228066c0e23f733a997e`: Client Linux и isolated gates PASS. Финальный test source `f258c17007102634fead9894bcfe9a82f6db44cf`: mandatory desktop pytest 40132223364/120986275264 PASS; общий D01 открыт. |
| D01.3-R | DIRECT close/active removal под admission lock | D01.3 accepted subset; без переработки native | DONE (review accepted; bounded scope) | [Отчёт](releases/2026-10-24-desktop-chat-direct-completion-d01-3-r.md): actual DirectHost/DirectBridge/Authority и Unix IPC, post-close/EOF barrier; red1/green30, зависимые326/root→UID13 PASS. Production `050f06baef8b94e81d1bd4becb7f4fc38d1a6744`; final barrier5 PASS/red1 на old-host overlay. Final source `b910edbd108fc5e146792b6db966d6f8daf53b1a`: mandatory Client Linux desktop pytest и весь linux job40134155274/120992056110 PASS; isolated-linux15/combined3/root→UID/Auto/DIRECT/race PASS. Full suites54 failures отдельно, не общий CI PASS. Review принят; разрешён только L03.1. |
| D02 | Сбор и импорты исследовательских fixtures | dependency-части D01.1/D01.2 приняты | IN_PROGRESS | Review D02.1 collection/import isolation и D02.2 принят; зависимости D03 готовы. D02.1-R PARTIAL/NOT_RUN. Не ждёт полного зелёного CI, который сам должен разблокировать; общая CI-приёмка D01 остаётся отдельным gate. |
| D02.1 | Девять collection errors, историческая overlay-suite, изоляция импортов | окружения D01.1/D01.2 готовы | DONE (collection/import isolation) | Review подтвердил границы; `6a0a982`: clean collection 2996/0 errors, helpers/import/runner 75 PASS; три CI full suites с 56 residual failures. Историческая воспроизводимость отдельно в D02.1-R. |
| D02.1-R | Комплектность исторического runner | review D02.1 | PARTIAL | Коррекция принята review. Vector/original API, явные retained inputs, preflight до pytest; 110 адресных PASS. Historical suite NOT_RUN: нет anchored pins delivery-check, Java runtime/classes и 3 JARs; полный replay не обеспечен и в D02.2 не выполняется. R3 review:19 historical capsule-input FileNotFoundError IDs classified ENVIRONMENT_FIXTURE_INPUT_ABSENT before product assertions; existing CI debt, not a new permanent union55 baseline. |
| D02.2 | RNS/reference checks без локальной capsule в обычном CI | review коррекции D02.1-R принят | DONE (review accepted) | [Evidence `da8670e`](releases/2026-10-24-rns-reference-d02-2.md): public mappings, прежние pins, APK/inventory linkage, строгий --capsule. Clean export: 49 passed/1 прежний skip, collection 3051/0 errors; real capsule 2073 PASS. CI control/phase0/Docker: 55/54/54 residual failures, 0 errors; полные команды сохранены. |
| D03 | Окончательные ошибки ChatHTTP | приняты D02.1 collection/import isolation и D02.2 | DONE (review accepted) | [Evidence `290d430`](releases/2026-10-24-chat-http-terminal-d03.md): до 15 failed/18 passed, после 33 passed; зависимые 63+24 passed. Terminal-причина сохранена при cleanup, полный 200/consumer error без повторов, transient fallback сохранён. CI control/phase0/Docker: 54/54/53 residual failures, 0 errors; общий D01 открыт. |
| D04 | Auto stop/start lifecycle | приняты D03, D02.1 collection/import isolation и D02.2 | DONE (review accepted) | [Evidence `b41e1ad`](releases/2026-10-24-auto-lifecycle-d04.md): прежний Controller 8 failed/1 passed; service 55 PASS, зависимые 180 PASS/6 прежних skips. Публикация завершения owner и admission согласованы, fatal не сбрасывается; callback/process close до передачи владения. Linux desktop/Auto bridge CI PASS; одинаковые 54 residual failures в control/phase0/Docker. Docs-only `3f9854a` phase0 FAILURE отдельно. |
| D05 | Минимальная внутренняя модель выбора/назначения/активной сессии и граница существующего provider | review D03/D04 принят | DONE (local Linux boundary; review accepted) | [Evidence `c53265d`](releases/2026-10-24-desktop-provider-d05.md): модель используется NormalOwner/Platform/GuardedHost; 162 provider/model/native + 213 ownership/service/chat PASS. [Критерии](desktop-architecture.md#desktop-fleet-acceptance): stable ID 2×NL+DE, refresh без apply, fencing, signed legacy rejection, безопасные metadata. Linux Auto CI PASS; общий CI остаётся красным. Не Windows-интеграция/production fleet/F-01. |

<a id="ci-evidence"></a>
### D01/D02: наблюдавшиеся ошибки после baseline push

**PACKAGE_HARNESS_EMBEDDED_RECEIPT_FILENAME_COLLISION — OPEN technical debt.**
R3 inner `embedded.json` root-owned receipt уже содержит PASS/container exit0;
outer summary пытается перезаписать тот же path и получает PermissionError/exit1.
Product defect не установлен. Future correction: разные filenames для inner и
outer либо outer summary в отдельном user-owned evidence directory. В этом
checkpoint нет rename/repair/replay; не launch blocker Android. L04.2 PAUSED.

Эти ссылки — исходные наблюдения, не CI-проверки D00 и не автоматическое заключение
о причине каждого job. Разделить dependency/collection и fixture-import failures по фактическим logs.
1218 PASS phase22 относятся только к описанному локальному набору, не ко всему CI.

- [Client builds / Linux](https://github.com/Joker20380/family_connect/actions/runs/40073089239/job/120810560761).
- [AWG](https://github.com/Joker20380/family_connect/actions/runs/40073089248/job/120810560564).
- [TCP](https://github.com/Joker20380/family_connect/actions/runs/40073089297/job/120810560697).
- [Linux control](https://github.com/Joker20380/family_connect/actions/runs/40073089380/job/120810561183).
- [phase0](https://github.com/Joker20380/family_connect/actions/runs/40073089270).

D01.1: [итог PARTIAL, точные failures и CI](releases/2026-10-24-desktop-ci-d01-1.md).
D01.2: [окружение и evidence](releases/2026-10-24-control-ci-d01-2.md).
D02.1: [границы collection/imports и evidence](releases/2026-10-24-fixture-boundaries-d02-1.md).
D02.1-R: [комплектность runner и незакрытые pins](releases/2026-10-24-historical-runner-d02-1-r.md).
D02.2: [public RNS/reference и полный capsule gate](releases/2026-10-24-rns-reference-d02-2.md).
D01 сначала читает соответствующие workflows/lockfiles и эти ошибки; не переносит
лабораторный каталог целиком и не отключает обязательные suites ради зелёного CI.
D02 явно отделяет поддерживаемые проверки от архивных опытов; их source push не делает их release core.

<a id="d03"></a>
### D03: точка воспроизведения и требуемое сохранение ошибки

[provisioning/chat_bridge.py](../provisioning/chat_bridge.py), `ChatHTTP.stream`;
[tests/test_chat_bridge_http.py](../tests/test_chat_bridge_http.py).
[Детерминированное воспроизведение и исправление](releases/2026-10-24-chat-http-terminal-d03.md):
фактические ChatHTTP/FriendsClient, независимо управляемые read/close и clock без sleeps.
До исправления 15 failures, включая HTTP400/401/403/409 → ошибочный fallback;
после — первая terminal-причина сохранена независимо от cause cleanup, close выполняется.
Полный 200 и исключение потребителя после единственного yield не повторяют запрос.
Transient ConnectError/ReadTimeout/503, partial-read fallback и BridgeError mapping сохранены.
Это synthetic transport, не installed/live/protected DIRECT/service-only acceptance.
Review D03 принят; открытый historical replay D02.1-R не выдаётся за завершённый.

### D04: детерминированное завершение владельца

`clients/linux/auto_service.py`: Events на настоящем Controller воспроизвели ранний
DISCONNECTED, отказ start после завершённого потока и гонку повторного stop.
Теперь reap завершённого owner, публикация состояния и start/status/stop согласованы
одним lock; живой owner не обнуляется, FAILED/fatal не разрешает start.
Revocation до cleanup, retry записи journal без повторного cleanup, shutdown retain intent,
старые generation и поздний CONNECTED покрыты адресно. Реальный Coordinator завершает
terminal callback и process close до Runtime.dispose/передачи владения; native process
в этом тесте синтетический. [До/после и ограничения](releases/2026-10-24-auto-lifecycle-d04.md).
Связь с конкретным прошлым CI assertion из D01.1 не доказана; review D04 принят.

<a id="d05"></a>
### D05: локальная подготовка к расширяемому парку, не fleet-приёмка

[Основной контракт](desktop-architecture.md#desktop-fleet-boundary) — **минимальная Linux-граница реализована;
review D05 принят**. После принятых D03/D04, без зависимости от production fleet,
новых VPS или F-01 live. D05 задаёт общую модель/provider boundary; W01/W02 используют
её при продуктовой Windows-интеграции, обратной зависимости D05 → W01/W02 нет.
Модельные/отрицательные проверки выполняются адресно в D05; миграция — L08/W12,
полная установленная приёмка — L04/W11/R01. UI/model fixture не доверенный assignment.
L01/L02/W04 не расширяются за пределы fixed chat DIRECT/service-only.
Адресные model/provider/native проверки D05 выполнены; F-01/installed/live NOT_RUN.
Это не закрывает D01/D02 и не разрешает автоматически начинать Linux/Windows-интеграцию.

## Linux: интеграция, полный кандидат, затем установленная приёмка

| ID | Результат | Зависимость | Статус | Критерий завершения |
|---|---|---|---|---|
| L01 | Защищённый DIRECT для чатов | D03, D04; D05 review принят | DONE (review L01-R accepted) | Linux source/native/root→UID/isolated-kernel, не installed/live. [Исходное evidence](releases/2026-10-24-linux-chat-direct-l01.md) и [коррекция](releases/2026-10-24-linux-chat-direct-l01-r.md) сохранены с точными SHA; runtime umask, provenance и real TLS fatal исправлены и приняты. |
| L01-R | Исправления review protected Linux chat DIRECT | L01 review; принятые D03/D04/D05 | DONE (review accepted) | [Before/after и точные CI jobs](releases/2026-10-24-linux-chat-direct-l01-r.md): unit umask0077 + настоящий UID, DIRECT→EXIT registration→ProtectedMailbox→DIRECT с expiry/metadata, real TCP/TLS fatal без fallback. 145 + 49 Python/native, 6 root/UID, Go/race и оба isolated kernel gates PASS. Source `4fab7b6`: Client Linux/Auto/root→UID/kernel/AWG/TCP/voice CI PASS, control/phase0/Docker FAIL. Ни установка, ни live, ни закрытие D01/D02.1-R. |
| L02 | MESH service-only и передача владения | L01 (принят) | DONE (local source/native, review accepted) | [Начальный checkpoint](releases/2026-10-24-linux-chat-mesh-l02.md), source `383ef3606aaa4dbd29f0c7c0f755e6faec6e309f`, был PARTIAL. [L02.2](releases/2026-10-24-linux-chat-mesh-l02-2.md), source `dac0f6b45be6ed8703d3de93ff5fdbc67462eabe`, выполнил исходный authenticated API/mailbox OFF→ON/publication→EXISTING_EXIT→OFF через реальные Manual/Auto owners, drain/expiry/cancel/late results. Не installed/live/F-01; full-suite D01 остаётся открыт. |
| L02.1 | Lifetime поколения и комбинированная native/process приёмка | L02 partial; L01/L01-R, D03/D04/D05 приняты | HISTORICAL PARTIAL (completed by R/R2/L02.2) | [Отчёт](releases/2026-10-24-linux-chat-mesh-l02-1.md): bounded generation lease и typed-nil IPC исправлены; red/green на actual native owner, authenticated service-only/API/duplex-byte-mailbox/cleanup. На том checkpoint полный VPN publication→EXISTING_EXIT→OFF был NOT_RUN: отсутствовали generic packet/DNS/TUN health и broker lease lifecycle. Этот оставшийся gate выполнен отдельно в L02.2, не приписывается старому evidence. |
| L02.1-R | Terminal native generation: fencing и recovery | L02.1; L01/L01-R, D03/D04/D05 сохранены | REVIEW ACCEPTED (bounded scope) | [Отчёт](releases/2026-10-24-linux-chat-mesh-l02-1-r.md): peer/Mux failure и async bootstrap failure red/green на actual native owner; atomic generation pin закрывает acquire/use race; late HTTP/acquire, held/sticky cleanup, concurrent demand/VPN reservation проверены. Review RetainChat и terminal fixes принят; status-result correction выделена в L02.1-R2. На том checkpoint combined gate ещё был открыт; его завершение — отдельное evidence L02.2. |
| L02.1-R2 | Классификация native status и сохранение typed errors | L02.1-R review принят | REVIEW ACCEPTED (bounded scope) | [Отчёт](releases/2026-10-24-linux-chat-mesh-l02-1-r2.md): actual CONTROL4 contention и malformed IPC red/green. BUSY не отменяет healthy generation; DENIED до ChatBridge/ChatHTTP без replay. Atomic pin/refcount/cleanup/caps сохранены; прежние15 authenticated остаются обязательными. |
| L02.2 | Комбинированная local authenticated MESH OFF→ON→OFF приёмка | L02 partial; L02.1-R2 принят | DONE (review accepted, local source/native) | [Отчёт](releases/2026-10-24-linux-chat-mesh-l02-2.md): manual Supervisor и Auto/MESH отдельно; реальные UID IPC/native owner, TUN/private DNS/readback/health/publication, EXISTING_EXIT и новый SERVICE_ONLY; API/duplex byte-mailbox на каждом участке. Broker bind/renewal, lease/open/resource accounting, held cleanup/late result/profile mismatch/expiry/revocation/DENIED-no-replay; release CONTROL4 и packet RX fence приняты. Bounded CI gate сохраняет прежние15 и обязательные suites. Не live/installed/LXMF/F-01; исходный локальный L02 выполнен. |
| L03 | Полный внутренний Linux-кандидат | L02, D05, D01.3; L03.1 + L03.2 | DONE (review accepted; internal candidate scope) | Согласованы GUI, пользовательские службы, root-helper, native/RNS, зависимости и установка; capabilities соответствуют точному составу реально интегрированного пакета. Exact final-2 AppImage/DEB L03.2 проверены, review принят. Это не installed live acceptance L04/L05 и не public release. |
| L03.1 | Согласованный system/runtime payload, безопасная установка и ограниченный chat setup | принятые L01/L01-R, local L02/L02.2, D03/D04/D05, D01.3/D01.3-R | DONE (review accepted; exact build-9) | [Отчёт](releases/2026-10-25-linux-system-runtime-l03-1.md): полный hash/member/import closure, native/RNS/anchor; install exclusion/rollback и точные capabilities; fixed UID setup без VPN. Build-9,758 files;94 финальных адресных (umask077), desktop1120/24; actual disposable systemd255 install/polkit/UID/rollback/capability smoke PASS, private network/D-Bus/resolver. Source f826dbd: Client Linux и isolated native/root→UID/Auto/DIRECT CI PASS; rollback re-mask/start refusal PASS. Control/phase0/Docker по54 failures/errors0; voice observation сохранён, не общий CI PASS. Собственный system-only gate не равен L04/L05 PASS; review принят, включение в полный кандидат завершено в L03.2. |
| L03.2 | Включение принятого состава в AppImage/DEB | review L03.1 принят | DONE (review accepted; exact final-2) | Sourcecf66532, candidate9d4b13cc…, внутренние0.2.12~l03.2.1 AppImage/DEB с exact build-9; inventory/import/реальные polkit/setup/background/removal и rollback/barrier PASS в disposable Ubuntu24.04/systemd255. Desktop1146/24, адресные62 PASS; Client Linux/isolated native и final package CI40184803906 PASS. CI rebuildf7f6e765… не заменяет final-2. Full suites по54 failures отдельно. [Evidence](releases/2026-10-25-linux-candidate-l03-2.md). Legacy six-file/updater сохранён; не L04/L05 PASS. |
| L04 | Установленный Linux VPN | L03; L04.1 + L04.2 | PAUSED / NON-BLOCKING DESKTOP ENGINEERING | L04.1 DONE; L04.2 paused by owner27.10, not DONE. R3 source gate accepted, .11 construction frozen; installed MESH/Auto gates remain open in a separate stream after controlled beta. Not an Android launch prerequisite; no automatic retry, install or publication. |
| L04.1 | Установленная приёмка exact Linux candidate: AWG/TCP | review L03/AUTH/PROVISION/LIVE-1-R/RETEST/R2 и final LIVE-2 принят | DONE (review accepted; installed Linux AWG/TCP) | [RETEST](releases/2026-10-25-linux-installed-awg-tcp-l04-1-retest.md) и [final E/F1/F2](releases/2026-10-25-linux-installed-awg-tcp-l04-1-final.md) accepted. Exact .5 frozen/internal/unpublished. Registry restart — отдельное ops observation, continuity NOT_PROVEN/cause unknown; assignment/configuration unchanged. F2 не повторять; R3 не создавать. |
| L04.1-AUTH | Одна отдельная test identity/activation | explicit owner authorization25.10; fbb1732 accepted; L04.1-AUTH-PROVISION | DONE (review accepted) | [Activation](releases/2026-10-25-linux-test-activation-l04-1-auth.md) и [provisioning](releases/2026-10-25-linux-test-provisioning-l04-1-auth.md): одна FC-3YSQ-BE2D; registry/replay/resume и verified nl AWG/TCP assignment PASS. Outside-checkout state UID1000/0700/0600, private teardown receipt. Issuance не повторять; последующий guest-only handoff проверен в LIVE-1, original state сохранён. |
| L04.1-AUTH-PROVISION | Один штатный per-device nl assignment | accepted AUTH identity/activation subset; explicit owner authorization25.10 | DONE (review accepted) | Один FriendsOwner.configuration("nl") из exact final-2 Python3.12/vendor, без driver/retry: один AWG row/live peer и один persisted/runtime Xray user; чужие bindings и global settings сохранены. Signature/device/cache/floor/readback PASS, apply в этом checkpoint NOT_RUN. [Evidence и ограничения](releases/2026-10-25-linux-test-provisioning-l04-1-auth.md). Не повторять provisioning отдельно от разрешённого product connect. |
| L04.1-LIVE-1 | Положительная installed AWG/TCP приёмка exact final-2 | accepted AUTH/PROVISION; isolated Ubuntu24.04/systemd255 | PARTIAL (review accepted; historical final-2) | [Evidence](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-1.md): DEB/setup/READY, AWG×3/TCP×1 и transfers/cleanup PASS. Original AppImage AWG/traffic, second launch/confirmed GUI close сохраняют single owner; после reopen Disconnect отказал «Connection settings are being updated». Cleanup-only GUI Disconnect после освобождения lock PASS. Final-2 не изменён, больше не кандидат для завершения L04.1; PASS не переносится на новый build. |
| L04.1-LIVE-1-R | Poll/Disconnect race correction и новый internal candidate | LIVE-1 PARTIAL accepted; source/package only | DONE (review accepted; source/package scope) | [Report](releases/2026-10-25-linux-poll-disconnect-l04-1-live-1-r.md): deterministic red/green, generation fencing, pending/foreign fail-closed, stale callback/queued close. Source57f8eff, internal0.2.12~l03.2.2/d9c0d07f…; build-9 unchanged, exact pair integrity/real package gates PASS. Linux/AWG/TCP/native/package CI PASS; full suites54/54/53 failures, voice FAILURE. Live приёмка не входит в принятие source/package correction. |
| L04.1-LIVE-1-RETEST | Короткая installed приёмка exact corrected candidate | accepted LIVE-1-R; существующая FC-3YSQ-BE2D/nl; новая KVM | DONE (review accepted) | [Report](releases/2026-10-25-linux-installed-awg-tcp-l04-1-retest.md): exact DEB/setup/READY, AWG/TCP/HTTPS/64KiB↓/↑, single Disconnect и AppImage close/reopen PASS. Review принимает matching fresh-DNS request/reply с valid terminal NODATA. Cleanup/state PASS; positive gate не повторять. |
| L04.1-LIVE-2 | Bounded negative installed AWG/TCP gates | accepted RETEST/R1/R2; final owner review | DONE (review accepted; installed Linux AWG/TCP) | [Final receipt](releases/2026-10-25-linux-installed-awg-tcp-l04-1-final.md): .4 P1/P2/A–D accepted, not repeated; exact .5 E/F1/F2 accepted. F2 original AppImage local PASS; first registry readback failure retained as separate operational observation, uninterrupted continuity NOT_PROVEN, cause unknown, assignment/configuration unchanged. No replay/R3/source change. STOP → owner signing/limited-publication decision. |
| L04.1-LIVE-2-R1 | Terminal pre-start refusal / unknown outcome; новый system/user candidate | review LIVE-2 PARTIAL accepted; source/package only | DONE (review accepted; source/system/package) | [Report](releases/2026-10-25-linux-prestart-journal-l04-1-live-2-r1.md): actual AWG/TCP red→green, same-owner terminalization/recovery, generation fencing; final .4/source053c4e5/candidate42ea0699…/system8d7d78ec…. Exact systemd/polkit/import/rollback, DEB/AppImage/coherence и actual old-build refusal PASS. Full CI не зелёный; live B1 retest/B2–F отдельно. |
| L04.1-LIVE-2-RESUME | Installed negative acceptance exact .4, continuation | A/B1 review PASS; existing test identity/nl; fresh KVM | PARTIAL (STOP E; review accepted) | [Continuation](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-2-continuation.md). P1/P2/B1/B2/C1/C2/D PASS on exact .4. E FAIL: queued Future/busy/open/CONNECTING; no late VPN start proven, helper/TUN0/generation0/null. Fixture cancels before worker release; F1/F2 NOT_RUN. Source/candidate unchanged; L04.2/L05/teardown NOT_RUN. |
| L04.1-LIVE-2-R2 | Normal queued Connect/Close ownership; new internal .5 | LIVE-2 PARTIAL/review accepted, E defect; source/package only | DONE (review accepted; source/package) | [Report](releases/2026-10-25-linux-queued-connect-close-l04-1-live-2-r2.md): source1c2beb6/candidate f0ee1760…, unchanged verified system8d7d78ec…. Red4/targeted197/full1191 PASS; normal mutation Future/revision fence, running/done-undelivered blocks Close. Exact .5 package/integrity and Linux/AWG/TCP/package CI PASS; local isolated gates PASS. Full CI54/54/54 failures retained, no overall PASS. R2 used no private state/gateway/live E/F; later LIVE-2 result above. |
| L04.1-AUTH-TEARDOWN | Обязательная очистка отдельного test device | после L04/L05 или завершения test campaign; отдельное разрешение/review | QUEUED / NOT_RUN | Device-scoped gateway cleanup → readback отсутствия только test peer/user при сохранении чужих ресурсов → registry revoke. Private receipt содержит exact binding hashes/row/address/read-only checks и дополнен L04.2 test chat/store/keyring, certificate issuance/expiry и registration. Revoke/teardown не выполнялись. Штатного unregister сейчас нет; не восстанавливать целиком старые DB/server.json и не начинать cleanup автоматически. |
| L04.2 | Installed Linux MESH/Auto | L04.1; accepted R3 source gate; separate future owner authorization | PAUSED / NON-BLOCKING DESKTOP ENGINEERING | SOURCE GATE DONE/review accepted; .11 CONSTRUCTION DONE/frozen internal candidate570a5515/system34b27cb9.46 tests/embedded equality PASS, inner exit0; outer exit1 only receipt collision, existing D02/CI debt. No established product defect; installed package/live P0/P1/Auto NOT_RUN, not L04.2 DONE or overall CI PASS. No harness/launcher/rebuild/install/rollback/identity/lifecycle/L05/L06/publication. [Owner decision](releases/2026-10-27-android106-controlled-beta-readiness.md), [historical R3 evidence](releases/2026-10-27-linux-readiness-cause-preservation-l04-2-r3.md). |
| L05 | Установленный Linux-мессенджер | L03, L04 | QUEUED / NOT_RUN | DIRECT/MESH-доставка без VPN и с VPN, контакты/текст/голос, история и фоновые события — completion gate на реальных компонентах. Backlog: L04.2 observation registration_error=delivery_unavailable; причина не локализована, client defect/gateway outage не заявлены. Исключён из L04.2 core prerequisites final review-решением; диагностика/repair здесь NOT_RUN. Вне Linux AWG/TCP Beta scope; автоматически не начинать. |
| L06 | Linux recovery | L04, L05 | QUEUED | Loss/return, sleep/resume, restart/cancel, bounded recovery and one reconnect owner. READINESS_RELAY_PROBE_CORRELATION_GAP: validated Post probe is not forwarded through relayProcess/RNS/Channel/provider; zero direct rows cannot count relay calls. No wire expansion in R3. R2 cooldown-only retry mechanism reproduced deterministically in R3; original live exact network counts remain unknown. Automatically do not start. |
| L07 | Linux visual parity | L03, L06 | QUEUED | Реальные окна: согласованные экраны/состояния, список вариантов и отдельные selected-next/active state по D05, RU/EN, DPI100/125/150/200%, resize/focus/Tab/Enter/Escape; сопоставление с точным Android-эталоном без изменения Android106. |
| L08 | Linux updater и сохранение данных | L03, L07 | QUEUED | Переход со старого поддерживаемого клиента на полный bundle и совместимая миграция настроек выбора D05; identity/WG keys, активация, Support ID, история, настройки, ссылки и signed floors/счётчики сохранены. |

Продолжение после обрыва25.10: неизменный L03.1/build-9 повторно прошёл hash/member/source
verification, actual disposable systemd255 smoke и94 адресных проверки (umask077).
Новый runtime/build не создавался; затем review L03.1 принят и отдельно разрешён L03.2.

Phase22 подключила Linux ChatOwner к EXISTING_EXIT. L01 добавляет protected DIRECT;
старый SYSTEM не переименован в DIRECT и не используется fallback этого нового пути.
Локальный host lifecycle принят по L02.2; DIRECT public admission завершается в D01.3-R. Одно активное владение
не означает вечный PID: текущий worker имеет собственный жизненный цикл.
Полный внутренний пакет L03 обязателен перед закрытием L04–L08; system-only component-r18 недостаточен.

L02.1 source `a2b105de49391928d4bb9c15c4d5ee2305085918` pushed/remote-verified:
600 адресных Python/native/process checks, Go/race и isolated kernel PASS.
Завершившийся CI: authenticated service-only и прежние Auto/root→UID/DIRECT,
Client Linux/AWG/TCP/voice PASS; control 3015 passed/54 failed/127 skipped,
phase0/tests 3014/55/127, Docker 3013/54/129, errors0. Дополнительный phase0 failure
`test_ui_unavailable_server_ack_is_authoritative` — причина не установлена.
Это не общее CI acceptance. Новые L02.1-R результаты и SHA отдельно в
[текущем отчёте](releases/2026-10-24-linux-chat-mesh-l02-1-r.md); mandatory suites
не отключены, посторонние failures не исправлялись.
L02.1-R source **`6556a902c723a3ef73486733f090cea6f388d099`** pushed/remote-verified:
606 distinct local checks, native/race/reference и isolated kernel PASS. Завершившийся
CI: control 3015 passed/54 failed/133 skipped; phase0/tests 3015/54/133;
Docker 3014/53/135, errors0; isolated-linux с13 authenticated, Client Linux,
AWG/TCP и voice PASS. Эти результаты не переносятся на R2.
L02.1-R2 source **`89e20a3437b2ba1b02f7d1649487579678158373`** pushed/remote-verified:
211 distinct local Python/native/process checks, native/race/reference PASS;
завершившийся CI: control **3030/54/135**, phase0/tests **3030/54/135**,
Docker **3028/54/137** (passed/failed/skipped), errors0; phase0/tests перепроверен
по собственному логу. Isolated-linux с15 authenticated, Client Linux, AWG/TCP/voice
PASS. Точные R2 jobs и новые L02.2 source/jobs разделены в
[отчёте L02.2](releases/2026-10-24-linux-chat-mesh-l02-2.md).
L02.2 source **`dac0f6b45be6ed8703d3de93ff5fdbc67462eabe`** pushed/remote-verified:
isolated-linux **40129362252/120977564710 PASS**, включая original15, combined3,
root→UID, оба kernel gates и race. Новый CI: control **3032/54/138**,
phase0/tests **3032/54/138**, Docker **3030/54/140**, errors0; AWG/TCP PASS.
Client Linux **1003/1/94** (bounded-mailbox BrokenPipeError) и voice pointer/holding
FAIL, причины не установлены; не общий CI PASS. Никаких unrelated fixes или bypass.
Mandatory full suites и Auto/DIRECT/root→UID gates сохранены; локальный L02 принят review.
Новый D01.3 source/CI учитывается отдельно в [отчёте](releases/2026-10-24-desktop-chat-admission-d01-3.md).
Linux updater пока принимает legacy six-file archive; не объявлять полный bundle обновляемым до L08.

## Windows: платформенная и продуктовая интеграция

| ID | Результат | Зависимость | Статус | Критерий завершения |
|---|---|---|---|---|
| W01 | Windows native ↔ broker | D03, D05 / общий core | QUEUED | Модель/provider boundary D05 и MESH/P0/P1 подключены через защищённый broker/FriendsOwner IPC; собственные Windows runtime/readback проверки, не перенос Linux evidence; GUI без постоянного admin. |
| W02 | Windows Auto и recovery | W01 | QUEUED | Общий Go Auto интегрирован с платформенными службами и моделью D05; проверены выбор транспорта, отмена, cleanup/generation fencing и восстановление. Эта интеграция ещё не завершена. |
| W03 | Windows контакты, текст и история | W01, W02 | QUEUED | Пользовательская служба и WinForms выполняют базовый чатовый цикл с существующей identity. |
| W04 | Windows DIRECT/service-only | W03, L01/L02 contract | QUEUED | Чаты при VPN OFF и переходы владения работают на Windows с необходимыми проверками доступа и underlying routing. |
| W05 | Windows голосовые сообщения | W04 | QUEUED | Реализованы принятые запись, отправка, воспроизведение и существующие voice/radio режимы. |
| W06 | Windows фон и уведомления | W05 | QUEUED | Закрытие GUI, уведомления и восстановление пользовательской службы сохраняют принятую семантику. |
| W07 | Windows диагностика и online support | W06 | QUEUED | Экспорт, opt-in согласие, срок действия, отзыв и фоновая отправка соответствуют принятой модели; без автоматического opt-in. |
| W08 | Windows объявления | W07 | QUEUED | Реализованы существующие операции и проверки ролей без изменения прав пользователей. |
| W09 | Windows UI и остальные пользовательские сценарии | W03–W08 | QUEUED | Реальные visual comparisons, список вариантов с отдельными selected-next/active state D05, настройки, активация, приглашения/QR/deep links и согласованные элементы интерфейса. |
| W10 | Полный внутренний Windows installer | W01–W09 | QUEUED | Согласованные GUI, broker/native/RNS и зависимости с достоверными capabilities; сохранены SCM/driver paths и privilege boundary. |
| W11 | Установленная Windows-приёмка | W10 | QUEUED | На установленном кандидате проверены VPN, чаты, фон, recovery, переходы сети и применённый target/profile с заявленными capabilities; cross-build/Wine/headless/model fixture не засчитываются. |
| W12 | Windows обновление | W10, W11 | QUEUED | Совместимая миграция настроек выбора D05 при обновлении; identity/WG keys, активация, Support ID, история, настройки, ссылки и signed floors/счётчики сохранены. |

Windows chat endpoint на проверенном SHA — NOT_INTEGRATED. W10 предшествует завершению
установленной приёмки, даже если отдельные W01–W09 уже проверены в dev environment.
Нет разрешённой Windows-машины/VM/runner — runtime NOT_RUN с точной инструкцией,
а не PASS по Linux cross-build; доступные исходники/пакеты доводятся отдельно.

<a id="release-gates-three-platforms"></a>
## Финальные артефакты и границы выпуска

| ID | Результат | Зависимость | Статус | Критерий завершения |
|---|---|---|---|---|
| R01 | Финальная проверка поставки | L04–L08, W11/W12 | QUEUED | Точные AppImage/DEB/Windows installer, обновления и заявленные возможности согласованы; проверки относятся к финальным артефактам; SHA256/manifests/RU/EN инструкции готовы. Dynamic fleet не заявляется по D05 без отдельной интеграции/приёмки. |

AppImage — основной Linux artifact, DEB дополнительный; legacy archive сохраняется для совместимости.
Windows сохраняет действующий installer/broker/service/driver workflow, не новый формат ради parity.
Обновления сохраняют signed catalogs, digest, anti-rollback, permitted upgrade paths и identity.
Подписи update manifest, installer/Authenticode и driver перечислять отдельно; отсутствующие не выдумывать.
Версии выбирать по desktop-линейке; Android106 соответствие фиксировать feature/core manifest, не номером.
Полный parity installer сейчас0/2, завершённая установленная приёмка0/2.
Source/local tests/CI/build/install/private-test readiness/publication — отдельные состояния.
R01 готовит release/catalog/landing изменения, но НЕ разрешает публичную публикацию.
Исторические [three-platform gates](PLAN.history-2026-10-24.md#release-gates-three-platforms)
сохранены как прошлые обязательства, не как альтернативный текущий NEXT.

## Общие обязательные ограничения и выбор проверок

- Читаем STATUS, выбранный ID и только релевантные исходники/доказательства через [docs map](README.md).
  Исторические NEXT/ACTIVE в архивах и release reports не запускают другую задачу.
- Проверки выбирать по изменённому риску и обязательному gate; сначала адресные проверки,
  шире — при общей зависимости/регрессии/перед приёмкой. Не гонять весь исторический набор после мелкой правки.
- Сохранять точную связь source/artifact/evidence; старые PASS и hashes не переписывать для нового исходника.
- Для D00 только documentary consistency, byte-exact history, новые ссылки и `git diff --check`;
  никаких сборок, pytest, эмулятора, capsule sweep или live-трафика.
- Не менять Android106, действующие пользовательские MESH-сессии, gateway или чужую policy.
  Desktop P1 identities проверять отдельно; точечное операторское решение не блокирует создание installer.
- Native общий, не отдельные Python/C# RS/crypto реализации. Сохранять AWG/TCP, identity/roles/
  certs/revocation/expiry/floors/signed directory, accepted cache semantics и fail-closed traffic policy.
- На целевой ОС проверять TUN/DNS/IPv6/underlying service routes, cleanup при error/cancel/crash,
  negotiated P0/P1, HTTPS, single4MiB + parallel2×2MiB, idle/recovery и export.
  Первичный live-бюджет до32MiB прикладных данных на ОС; не тратить его на ограниченном мобильном тарифе.
- GUI обычного пользователя, ограниченные helper/broker IPC; не ослаблять key storage или защиту ОС.
- Реальные screenshots, а не наличие CSS/строк, закрывают visual gate. Для emulator retain KVM/host GPU,
  2 cores, CPUQuota150%, max180s, stop85°C CPU/80°C GPU; никаких idle/SwiftShader fallback.
- Commit/push каждого завершённого шага по [AGENTS](../AGENTS.md), без force/reset/clean.
  Проверять remote SHA; push не равен CI success, установке или публикации. Секреты/state/capsules/binaries вне Git.

<a id="other-obligations"></a>
## Другие обязательства — HOLD, вне текущей desktop-очереди

Ниже сохранены незакрытые направления, не разрешение начать их или расширить parity106.
Перед возобновлением сверить релевантную дельту, а не принимать старый NEXT за действующий.

| Направление | Что остаётся / источник |
|---|---|
| Android field / P1 cohort | Физические updates106/P1 и cold-bootstrap; Volgograd96 не закрывает Краснодар FIELD-1. [Cohort](releases/2026-10-23-tester-p1-cohort.md). |
| Fleet/control5.2–5.6, gateway recovery6 | Native/Friends/device integration, долговременная AWG/TCP/Android приёмка, independent ingress/recovery. [Исходные обязательства](PLAN.history-2026-10-24.md#глобальные-этапы), [recovery design](reticulum-recovery-design.ru.md). |
| Secrets / disaster recovery | Consumer audit перед удалением originals, production signing acceptance, внешний носитель и восстановление чистого хоста; не считать закрытым по локальным backup. [Архив](PLAN.history-2026-10-24.md#глобальные-этапы). |
| Операции RU/NL | RU SSH timeout, legacy Docker peer-worker unhealthy, RU counters неизвестны. [Snapshot](releases/2026-10-23-vpn-health.md); без рестартов ради диагностики. |
| Local storage / thermal | Сохранить symlinks; live project/Codex migration и reboot automount отдельно. [Migration](releases/2026-10-07-local-storage-migration.md), [GPU/thermal limits](releases/2026-10-23-laptop-thermal-diagnostic.md). |
| Остальной продукт | Doze/OEM/boot/Android13+, iOS/macOS, лицензирование, private security reporting, Windows publisher signing, коммерческий запуск. [Deferred backlog](PLAN.history-2026-10-24.md#отложенные-задачи). Новые VPS/покупки не разрешены. |

<a id="mesh-roadmap"></a>
Home Gateway (phone↔home PC, LAN/NAS/RDP/residential egress) остаётся отдельным design/backlog;
[5A–5G/RNS gates](reticulum/HOME_GATEWAY_DESIGN.md) не закрыты desktop MESH exit.
<a id="multi-carrier-roadmap"></a>
Multi-carrier: после авторизованного Краснодар FIELD-1 и разбора Telemost path;
[Carrier API → WB → VK → failover](PLAN.history-2026-10-24.md#multi-carrier-roadmap).
Ни новые carriers, ни MESH2/MESH3 не входят в parity106.
<a id="django-admin"></a>
Django7.1 (servers/access/payments) зависит от backend/fencing и recovery; нет второй writable
копии leases, платежи идемпотентны, migration/provider/secret store — отдельные решения.
[Сохранённый контракт7.1](PLAN.history-2026-10-24.md#django-admin), [design](design/django-product-plane.ru.md).

## История и завершение шага

[Полный прежний PLAN](PLAN.history-2026-10-24.md), [STATUS](STATUS.history-2026-10-24.md),
[phase22](releases/2026-10-23-desktop-parity106.md#linux-user-chat-admission-and-existing-exit-handoff-2410-phase22),
[отчёт D00](releases/2026-10-24-desktop-parity106-d00.md).
**STOP после CHAT-UX-1. NEXT — review CHAT-UX-1 перед установкой нового UI-кандидата владельцу;
L04.2/full L05/TCP HTTPS diagnosis/teardown/signing/publication NOT_RUN.**

Этот прежний STOP сохранён как история. **Текущий STOP27.10: readiness checkpoint
завершён; NEXT — закрыть только фактические ANDROID-CONTROLLED-BETA launch blockers.
Linux L04.2 PAUSED / NON-BLOCKING DESKTOP ENGINEERING, не DONE.**
