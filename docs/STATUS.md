# Текущее состояние / Current state

**27 December 11:03 UTC — PANEL-LOOK-20261227: the operator panel with the look of the website and the applications is INSTALLED on the owner's laptop** (image `9b536f68` over the running one, downtime 6.5 s, no migration, the capture gate of the running image kept). Ten pages open on the working database. Not checked: the owner's browser, a phone, a reply to the own chat. Rollback is the container `fc-control-plane-0-console-before-look-20261227`. [Record](releases/2026-12-27-panel-look.ru.md).

**30 December 15:06 UTC — MESH-ROOMS-20261230: the gateway with several rooms is INSTALLED on NL2; three rooms are ON there for the operator's test device only and MEASURED; apps not published.** Source `d0568e51` (PR 170). Gateway `258e55ac…4435` built twice byte for byte, installed 14:44:57 UTC in a pause of the own timers, independent readback PASS, strict check before and after `COMMITTED_CLEANED_CURRENT`; settings, TCP, AWG PASS on both NL, MESH (container) PASS on both at the second attempt (the first run through the unchanged NL1 answered no name queries). The NL2 gateway had no operator directory: `/etc/fc-mesh-operator` and a one-line unit drop-in were added, restart 14:58 UTC. Measured through NL2 with `cmd/mesh-device-speed` (the apps' session code, in a container): as everyone now 0.57 Mbit/s towards the device and 1.03 from it; `rooms: 3` 5.34 and 6.47 towards, 4.13 and 4.52 from; `rooms: 4` 8.26 / 5.57; first data after 13.8 s in each case; the service 51 → 62 MB and a third of a core per loaded session. NL1 keeps `b5a54183` and everyone else keeps one room. The route tools have a third pin layer for NL2. Open: apps with it; few runs; about six loading devices fill NL2's two cores. [Record](releases/2026-12-30-mesh-rooms.ru.md).

**2 January 2027 — ANDROID135-LINUX22-20270102: Android 0.1.18-beta135 is being built; it and the Linux build l03.2.22 are NOT PUBLISHED.** Owner's word of 2 January. Android version raised to code 135. Unfinished: CI, signing, paid policy, publication, catalogue 13, guides. [Record](releases/2027-01-02-android135-linux22.md).

**2 January 2027 10:53 UTC — the gateway with the tally by device is INSTALLED on NL2 (10:42:39 UTC) and NL1 (10:49:18 UTC).** Owner's word of 2 January. The same file `0c72dd6a…3f85` (source `93baac6e`, PR 187) under the slot `main-f29ce3a6`, tools `mesh-rollout-20270102b/ops` (sixth pin layer); `main-f4fda270` (`042aad6d`) kept, rollback `transition_run.py NLx rollback` from those tools. NL2 was checked just before (pass) and three times after (3 of 3 pass), then NL1 was installed and both passed twice more. So the two failed checks of the first attempt (below) were chance, not the gateway. The strict check says `CURRENT_DIRECTORY_MISMATCH` for about a minute after each gateway restart and then `COMMITTED_CLEANED_CURRENT`. The tally writes device marks on both (five marks on NL1 in the first minutes). Route tools from route 15 on take `transition_main.py` from `mesh-rollout-20270102b/ops`. **Not done:** reading a full day of the tally by device.

**2 January 2027 10:25 UTC (superseded above for the gateway) — Linux l03.2.22 is BUILT and INSTALLED on the owner's laptop only, not published; the gateway with the tally by device was installed on NL2 and ROLLED BACK.**
- **Linux:** `0.2.12~l03.2.22` from `c2cbb6c8` (PR 186) with the system part of Linux internal candidate 53279002958 (`5358c1cc…1a98`, build `a176a600…054f`); `verify_linux_candidate` in an Ubuntu 26.04 container PASS; against the CI package only the version files differ. `.deb` 56771362 bytes `a0d715e3…ec02`, AppImage 58767864 bytes `0e3edae2…0f43`, in `linux-tact-20270102-l22/check`. On the laptop: package installed over l03.2.18; the system part was refused (`BlockingIOError`) until the two running system chat services of the old version (`family-connect-chat-mesh@1000`, `family-connect-chat-direct@1000`) were stopped, then installed (`READY`); the user chat service runs again. The system chat services were not started again, so the laptop's chat has no MESH path at all; in seven minutes no `fc-mesh` started. The pacing itself is therefore proven by tests only.
- **Gateway:** source `93baac6e` (PR 187), `0c72dd6a…3f85`, built twice byte for byte, tools `mesh-rollout-20270102/ops` (sixth pin layer). Installed on NL2 10:08:52 UTC, runtime pass, the tally showed a device mark. The container check then failed twice on NL2 (10:11: HTTPS 3 of 4, DNS 0 of 3; 10:13: nothing passed; sessions became active and carried little) while NL1 passed. Rolled back 10:15:00 UTC (`ROLLED_BACK_TO_ACCEPTED`); the pause of the RU timers for the rollback was refused (its stage was already used), the timers were found active and the 10:16 sync and strict check passed. After the rollback NL2 passed three checks of three. The change is four lines that count an issued session, and the old source rebuilds to the installed `042aad6d` exactly, so the cause is NOT established: the moment after an installation, or chance. Both NLs run `042aad6d`. Next: a second installation on NL2 under a new slot name with three checks in a row.

**2 January 2027 — FEWER-MESH-SESSIONS-20270102: source only, in no build and on no server.** Owner: «делай все для меньшего количества подключений ненужных». Android: the chat enters MESH on its own at most each 30 min in the background (its session is let go after 90 s), waits 5 min on screen after a break, up to 6 h after entries that brought nothing, at once when the person sends; with a MESH VPN up it borrows that session and is not paced. Gateway: `directory.json.tally` also counts issued sessions by device under a salted 12-character mark, 7 days. Pace and tally tests and Go race tests pass; the whole Android build only in CI. **Not done:** an Android release; the gateway on NL1/NL2. [Record](releases/2027-01-02-fewer-mesh-sessions.ru.md).

**2 January 2027 08:44 UTC — CHAT-MESH-PACE-20270102: the owner's laptop was the main maker of Telemost rooms (NL1 counted 1333 rooms and 732 sessions on 1 January; 12 sessions in the hour before the stop, one in the 12 minutes after); its chat service is STOPPED, the fix is in source only, not in any build.** Owner: «делай. надо исправить». The built-in chat of Linux l03.2.18 on the laptop could not reach the server directly and entered MESH by the service-only path again and again, up to every two minutes. Stopped there: `systemctl --user stop family-connect-chat.service` (return with `start`); no helper started in the three minutes after. Source: the service-only path now makes one stay of 90 s, then waits 5 min on screen, 30 min in the background, up to 6 h after stays that brought nothing; what the person sends goes at once. Tests pass and fail without the change. **Not done:** a Linux release with it; why the direct chat path fails on the laptop; the Android path (`ChatCarrier.java`) is separate: it holds one session and reopens it 15–60 s after a break with no growing pause; Windows has no chat over MESH. [Record](releases/2027-01-02-chat-mesh-pace.ru.md).

**2 January 2027 08:19 UTC — the fourteenth MESH route is INSTALLED with the predecessor alive; it ends 3 January 08:09:59 UTC (09:09:59 Brussels). MESH is open.** Operation `recovery-20270102-081642-ce740017`, plan `94d167b2…bbf6`, folder `owner-successor-20270102T0810Z`, ports NL1 58212 / NL2 58196, made 08:16–08:19 UTC after the hourly sync; same gateway tools as route 13. Strict check `COMMITTED_CLEANED_CURRENT` (`scheduled-1798873016-339c1a19612a014e`), `OWN_TIMERS_RESTORED`, final readback ok (new OWNER active, public status 200). After it: settings 200, TCP 2/2, AWG and MESH in a container pass on both NLs (MESH: DNS 3, HTTPS 4). Route 13 is superseded. Next: the fifteenth route before that end, from this folder's `recipe/`.

**1 January 2027 10:19 UTC — the thirteenth MESH route is INSTALLED with the predecessor alive; it ends 2 January 10:09:59 UTC (11:09:59 Brussels). MESH is open.** Operation `recovery-20270101-101639-da9bd16b`, plan `977476ff…adb2`, folder `owner-successor-20270101T1010Z`, ports NL1 57212 / NL2 57196, made 10:16–10:19 UTC after the hourly sync. Tools expect gateway `042aad6d` on both NLs (`transition_main.py` from `mesh-rollout-20261231b/ops`). Strict check `COMMITTED_CLEANED_CURRENT` (`scheduled-1798796361-b496c60721dc2bc7`), `OWN_TIMERS_RESTORED`, final readback ok (new OWNER active, public status 200). After it: settings 200, TCP 2/2, AWG and MESH in a container pass on both NLs (MESH: DNS 3, HTTPS 4). Next: the fourteenth route before that end, from this folder's `recipe/`.

**31 December 13:38 UTC — MESH is SHUT on both servers by the owner's word; the gateways keep running. The twelfth route is INSTALLED.** Owner: «останови mesh на обоих серверах. с пояснением пользователям что он пока не работает», then «делай безопасный вариант».
- **Route 12:** operation `recovery-20261231-131627-4695eb65`, plan `b430859a…c2d3`, folder `owner-successor-20261231T1310Z`, ports NL1 58212 / NL2 58196, made 13:16–13:18 UTC with the predecessor alive, ends **1 January 13:09:59 UTC**. Strict check `COMMITTED_CLEANED_CURRENT`, final readback, settings, TCP, AWG and MESH on both NLs passed at 13:20 UTC.
- **Gateway:** source `f4fda270` (PR 179 and 180), `042aad6d…04d3`, built twice byte for byte, path `main-f4fda270`; installed on NL2 13:33:05 UTC and NL1 13:37:16 UTC with the tools in `mesh-rollout-20261231b/ops` (fifth pin layer). `main-6900a672` (`30a0a7ac`) kept. Strict check before and after on both: `COMMITTED_CLEANED_CURRENT`. With MESH still open the container check passed on both (NL2 on the new gateway).
- **Shut:** `ON` in `mesh-closed` on NL2 at 13:35:22 UTC and on NL1 at 13:37:43 UTC. A running session on NL2 ended within two seconds with the reason `mesh_closed`. The container check is now refused on both at the step `challenge`, four seconds after entering. Settings 200, TCP 2/2 and AWG pass on both.
- **Tally:** `directory.json.tally` is written on both servers.
- **After it (14:25 UTC):** the certificate renewal committed with MESH shut (`scheduled-1798726946-7368a30850d98c20`, headroom 14312 s); it restarted both gateways at 14:23 UTC, they are active and still shut. The owner published the announcement to users from the application. Refusals counted so far: 34 on NL1, 2 on NL2. The reuse of rooms stays switched off (no `mesh-room-reuse` file).
- **OPEN AGAIN since 31 December 17:04:44 UTC (owner's word «включи mesh обратно»):** `OFF` written into `mesh-closed` on NL2 at 17:04:34 UTC and on NL1 at 17:04:44 UTC, no restart, gateways active. Container check at 17:08 UTC: MESH passes on NL1 and NL2 (DNS 3, HTTPS 4); settings 200, TCP 2/2, AWG pass on both. The first try met one `429` at the NL2 readiness step and passed a minute later. While shut (3 h 27 min) the gateways counted 161 refusals on NL1 and 11 on NL2. The users have not been told yet that MESH is back: only an administrator can publish that from the application. The reuse of rooms stays switched off. To shut again: `ON` in the same file. Rollback of the gateway: `transition_run.py NLx rollback` from `mesh-rollout-20261231b/ops` in a timer pause.
- **Next:** a thirteenth route before 1 January 13:09:59 UTC; it takes `transition_main.py` from `mesh-rollout-20261231b/ops`, and its MESH check will be refused while MESH is shut.

**31 December 13:04 UTC — MESH-CLOSED-20261231: an operator file that shuts MESH while the gateway keeps running; SOURCE only.** Owner's word of 31 December («останови mesh на обоих серверах… с пояснением пользователям», then «делай безопасный вариант»). Stopping the gateway unit would let its directory expire in four hours and break the certificate renewal on the Russian server, as on 26 December. With `ON` in `mesh-closed` the gateway gives no device a session, ends those that run, and goes on with its seed room and directory. Tests pass, `-race` on five packages passes. Next: build, install on NL2 and NL1, write `ON` on both, check in the container that MESH is refused and that settings, TCP and AWG work. The reuse of rooms (entry below) stays switched off while MESH is shut. The announcement to users is the owner's, from the application.
[Record](releases/2026-12-31-mesh-closed.ru.md).

**31 December 12:26 UTC — MESH-ROOM-REUSE-20261231: a device finds the rooms of its last session again and the gateway counts by day what it asks of the service; SOURCE only, not installed, switched off.** Owner's word of 31 December, after the question how many users the service would notice on one account. Every MESH connection asked Telemost for new rooms (127 on NL1 in part of one day). Now the gateway keeps the rooms of an ended session in memory for the same device only, for sessions that seal what they say, at most 12 hours, and replaces within the same session what it cannot enter in 6 seconds; switched by the operator file `mesh-room-reuse` (`ON`, `OFF`, `only`), nothing without it. The file `directory.json.tally` counts per UTC day rooms created, refusals (429, 401/403), other failures, sessions and reuse. It does not make the connection noticeably faster: creation is 0.3 s, and the gateway cannot enter a room before the device has asked. New tests pass and fail without the change; `-race` on four packages passes. Not checked: the real service, real devices. Next, by the owner's word: gateway on one NL, the file for the test device only, repeated container connections.
[Record](releases/2026-12-31-mesh-room-reuse.ru.md).

**31 December 11:45 UTC — МТС Линк, first try on the real service: a guest is let in and then REFUSED; no speed measured; postponed by the owner.** The owner made an account and a meeting; its link is in the safe (entry `MTS Link meeting`), not in Git. `mesh-speed -mts` from `main` `477d3d1c` on NL1: all eight runs stop at `SERVER`, `CONFERENCE` or `TICKET` with 403. Repeated by hand from NL1, the Russian server and the owner's laptop with the same result, so it is not the country: `guestlogin` answers 200 with `isAccepted: true` and three cookies, then `configuration`, `join-token` and `conferences` answer `Access denied`. The meeting has no password, registration or moderation, but it is not permanent (`isEndless: false`, one day, ends 31 December 23:59 Moscow) and starts by hand (`startType: manual`); it had not been started. Not known which is the cause: a meeting that its organizer has not started, or a changed guest entry of the service. Next, when the owner returns to it: the same run with the meeting started by the organizer, then a really permanent meeting. Nothing on the gateways changed; the measuring files are removed from NL1. [What the steps mean](releases/2026-12-24-mesh-mts-link.ru.md#первая-попытка-на-настоящем-сервисе--31-декабря).

**31 December 08:09 UTC — the gateway with the late-request fix is INSTALLED on NL2 (07:37 UTC) and NL1 (07:54 UTC).** Owner's word of 31 December. Source `6900a672` (PR 176), gateway `30a0a7ac…fef3` built twice byte for byte, path `main-6900a672`; `main-d0568e51` (`258e55ac`) kept. Same tools in a pause of the own timers, independent readback PASS, strict check before and after `COMMITTED_CLEANED_CURRENT`; room files untouched. After: settings 200, TCP 2/2, AWG PASS on both. MESH container check (oldest client): HTTPS 4/4 in all 26 runs through a fixed gateway (10 on NL2 while NL1 was old, then 8 on each); two of the NL2 runs missed name queries at the client's own 5 s limit (another effect of the slow first stage, not a gateway fault). Not checked: whether a fresh connection was actually taken in these runs (the counter is not exposed), real phones and computers. Rollback: `transition_run.py NLx rollback` from `mesh-rollout-20261231/ops`. Route tools from the twelfth successor on must take `transition_main.py` from that folder. Record: `docs/releases/2026-12-30-mesh-rooms.ru.md`.

**31 December (superseded by the entry above for the installation) — the cause of the intermittent MESH container check failure is FOUND; the gateway fix is SOURCE only, not installed.** 28 of 112 saved runs since 15 December failed, on both servers and every gateway version. A packet capture on NL2 showed that the gateway connects to the site on OPEN, the client's first bytes arrive 10.6 s later and the site closes a connection that has carried no request for 15 s; passing runs finish in 12.4–13.6 s. Confirmed directly from NL1 without MESH (answer at 13–13.5 s, closed at 16 s and later). Fix: `carrier/tcpforward/mux.go` `freshTarget` — when the first client bytes come more than 3 s after the connection and the target has said nothing, the gateway connects to the same address once more and uses that; a target that speaks first keeps its connection, a failed second connection keeps the first. `go test ./tcpforward ./roombroker` and `-race ./tcpforward` pass; the new test fails without the fix. NEXT (owner's word needed): build and install the gateway on NL2, then NL1. Not analysed: why the first client message takes 8–10 s in the one-room mode. Record: `docs/releases/2026-12-30-mesh-rooms.ru.md`.

**30 December 22:25 UTC — MESH-ROOMS-20261230: three rooms are ON for every device on NL1 and NL2; NL1 runs the gateway `258e55ac` too.** Owner's word of 30 December. NL2: the file now holds `{"rooms": 3}` (22:13 UTC, no restart). NL1: gateway installed 22:19 UTC with the same tools, strict before and after `COMMITTED_CLEANED_CURRENT`; the file went into its existing operator folder `diag67` (22:21 UTC). Measured with `cmd/mesh-device-speed`: NL2 4.18 / 3.44, NL1 5.22 / 3.44 Mbit/s; the MESH code of beta133 still connects (one room). Settings, TCP, AWG and MESH from a container PASS on both; one MESH container run on NL2 failed and passed on repeat, as twice earlier that day before the change. Open: a third of a core per loaded session, so about six loading devices fill a two-core server; no phone checked. Rollback: `OFF` in the file. [Record](releases/2026-12-30-mesh-rooms.ru.md).

**30 December 22:04 UTC — ANDROID134-WINDOWS0220-20261230: Android 0.1.18-beta134, Windows 0.2.20 and the Linux build l03.2.21 are PUBLISHED.** Source `f532c01d`, all 13 workflow runs green. The invitation page and Android catalogue 12 are live and verified from outside; Windows catalogue 16 goes live with the merge; the Windows installer is the prerelease `windows-v0.2.20`. Paid policy with 134 installed on RU and read back. All six public files compared byte for byte. Not checked: any phone or computer with these versions. Remaining: the manual workflow «Publish website» after the merge. [Record](releases/2026-12-30-android134-windows0220.md).

**30 December 17:50 UTC (superseded by the entry above) — ANDROID134-WINDOWS0220-20261230: Android 0.1.18-beta134, Windows 0.2.20 and the Linux application with several rooms are being built; NOT PUBLISHED.** The owner asked to release the applications. Versions raised, the MESH engine of Windows and Linux pinned at `74df58a6` (`main` of 30 December). Rooms stay switched on for the operator's test device only. Unfinished: CI, signing, publication, catalogues, guides. [Record](releases/2026-12-30-android134-windows0220.md).

**30 December 17:19 UTC — the eleventh MESH route is installed with the predecessor alive; it ends 31 December 17:09:59 UTC (18:09:59 Brussels).** `recovery-20261230-171658-f4b2ba6c`, plan `ba9df46b…0378`, ports 57212/57196. Its tools expect a different gateway program on each NL node (NL1 `b5a54183`, NL2 `258e55ac`). The first scheduled renewal after the new NL2 gateway passed before it (`scheduled-1798650277-fc46ac074de51e9d`, revocation list 27718). Strict check before and after `COMMITTED_CLEANED_CURRENT`, final readback PASS (peers 74/19, new OWNER active, old unchanged, public status 200); settings, TCP and AWG PASS on both NL; MESH (container) PASS on NL1, on NL2 at the second run (one name query without an answer in the first). Nothing was interrupted. Open: a twelfth successor before 31 December 17:09:59 UTC — the reminder is set for 31 December 15:07 Brussels and lives only in the open session. [Record](releases/2026-12-30-mesh-route-11.md).

**29 December 20:19 UTC — the tenth MESH route is installed with the predecessor alive (superseded 30 December); it ends 30 December 20:09:59 UTC (21:09:59 Brussels).** `recovery-20261229-201629-43994ec0`, plan `87cf566f…b0c3`, ports 58212/58196. Strict check before and after `COMMITTED_CLEANED_CURRENT` (revocation list 27710), final readback PASS (peers 74/19, new OWNER active, old unchanged, public status 200); settings, TCP, AWG and MESH (container) PASS on both NL with the test device. Nothing was interrupted. Scheduled renewals through it pass (read 30 December 12:50 UTC, revocation list 27716). The first attempt of CI no longer fails on the recorder burst test (PR 167). Open: an eleventh successor before 30 December 20:09:59 UTC — the reminder is set for 30 December 18:07 Brussels and lives only in the open session. [Record](releases/2026-12-29-mesh-route-10.md).

**29 December 08:21 UTC — the ninth MESH route is installed with the predecessor alive; it ends 30 December 08:09:59 UTC (09:09:59 Brussels).** `recovery-20261229-081656-c85f6e46`, plan `ca476db5…b4c4`, ports back to 57212/57196. Prestate after the renewal of 08:16 UTC, strict check before and after `COMMITTED_CLEANED_CURRENT` (revocation list 27706), final readback PASS (peers 74/18, new OWNER active, old unchanged, public status 200); settings, TCP, AWG and MESH (container) PASS on both NL with the test device. Nothing was interrupted. The first scheduled renewal through it passed at 10:32 UTC (`scheduled-1798540288-e7cd6cb8ba5d2e12`, revocation list 27707). Superseded by the tenth route the same evening. [Record](releases/2026-12-29-mesh-route-9.md).

**29 December 04:25 UTC — the paid layer on RU asks the two serving nodes: INSTALLED; the RU watcher is stopped.** Source `5e2ad5d1` (PR 162; archives built from its branch commit `6606b7ee`). Only two members were replaced in the two running archives, `control/friends/transport_reconcile.py` and `transport_membership.py`; the other members are byte for byte the old ones. `/opt/apps/family_connect/private-paid-transport-v2/paid-reconcile.pyz` `12121ca2…aec4` → `87e0254ae0053ee6a9005a92aa5aa6b141883931538146126624d80a86961e6c`, `paid-operator.pyz` `3846f9f8…7f6f` → `0de2cea7e24361e2724494e4e72110ec33b4111fff0eccab4f500031ce3a7e1c`. Before the swap the staged copies were imported and one read-only reconciliation was run from them: `{nl-amsterdam-1: applied, nl-amsterdam-2: applied}`, exit 0. After it `family-connect-paid-reconcile.service` ends with `Result=success`, also by its timer. Then `family-connect-paid-watch.service` on RU (9,710 restarts) was stopped and disabled. Not touched: the live settings archive `private-paid133-20261226/http.pyz` (it holds the old two members, but the preparation before a first payment runs only in the operator's program), the host table, both command files, the stopped RU AWG and TCP units, NL1 and NL2. After: settings 200, TCP 2/2 and AWG PASS on both NL; the NL1 watcher `active`, 0 restarts; panel «VPN работает». **Rollback:** copy `/opt/apps/family_connect/private-paid-serving-20261229/before/*.pyz` back over the two files and `systemctl enable --now family-connect-paid-watch.service`. Not checked: a real first paid activation (nobody is in the cohort). Work folder: `/mnt/data/family-connect-work/paid-serving-20261229`.

**29 December 04:10 UTC — check of all services: connections PASS on both NL servers; two small faults repaired; the RU node leaves the nodes the paid layer asks — SOURCE only, not installed.** Read 23:33–23:48 UTC 28 December with the operator's test device: settings 200, TCP 2/2, AWG PASS and MESH (container) PASS on NL1 and NL2; site, installers and update catalogs 200; panel and support bot healthy. Repaired: (1) NL1 `logrotate.service` failed daily on a duplicate `/etc/logrotate.d/cloud-init` (left by the split into `cloud-init-base`; identical file) — moved to `/root/fc-fix-20261229/`, rotation passes, no failed units; (2) RU `family-connect-peer-worker.service` had restarted 309,366 times, once in five seconds: its `docker run --name` met a stale container entry of 14 November whose process is gone, so the worker has done nothing since then — the unit is stopped and disabled (`systemctl enable --now` returns it), the stale entry is left. **Found:** on RU `family-connect-paid-watch` restarts once in 35 seconds (about 9,600 times) and `family-connect-paid-reconcile` ends with 1 (`gateway-ru: unavailable`, both NL `applied`), because the RU node was still one of the three nodes asked while its AWG and TCP are stopped by the owner's decision; a first paid activation needs every asked node. Nobody is in the paid cohort. **Source, by the owner's decision of 29 December:** `transport_reconcile.SERVING` is NL1 and NL2; reconciliation and the preparation before a first payment ask only them and do not run a command still written for `gateway-ru`; `transport_policy.py` is unchanged (its hash is pinned by the node packages), so the host table and the command files on RU need no edit. Transport and paid tests: the same result as on main locally (664 passed; the 45 others fail on main too, they need the CI environment). NEXT: install the three archives on RU with a rollback, then stop the RU watcher. Operator's fault during the check: reads of the RU journal by unit (2.9 GB) raised the load to 30 for some minutes and the panel showed «правила доступа не подтверждены» for both NL; it cleared by itself.

**28 December 14:30 UTC — MESH-UPLOAD-20261225: `ON` was stopped by the key frames; they are out of the usual plan; three rooms in one connection gave 5.69 and 4.71 Mbit/s; SOURCE only, `mesh-packets` stays OFF.** Every run in which each packet was a key frame carried nothing on the real service (seven of seven); the same ways without it work. `roombroker.UsualPackets` no longer switches key frames on (`"key_frames": true` in the file brings them back), `mesh-speed` keeps its `keys` way. Measured on NL2 with that change: `in 3 rooms` 5.69 towards the device and 4.71 from it, `messages` 2.37 and 2.38, `+ refresh (ON)` 1.84 and 1.23. So `ON` is no gain and stays off; several rooms in one connection is the measured way to about twice the speed, and only `mesh-speed` can do it today. Go tests of `roombroker`, `cmd/mesh-speed`, `telemost`, `meeting`, `internal/qualification` pass locally. Not measured: another time of day, three rooms with `messages`, a phone. [Record](releases/2026-12-25-mesh-upload-speed.ru.md#что-останавливало-on-и-что-дают-три-комнаты).

**28 December 14:06 UTC — MESH-UPLOAD-20261225, the measurement on the real service: `ON` carries nothing, `packets` is not faster than `messages`; `mesh-packets` stays OFF.** `mesh-speed` from `main` `7d34c6d9` on NL2, both commands of the operator page. `messages` 2.43 Mbit/s towards the device and 2.52 from it; `packets` 1.42 and 2.86 with the upload first, 2.09 and 1.21 in the usual order (25 December: 3.91 and 0.39); `+ refresh (ON)` failed in four runs of four (nothing arrived, the sender stayed at 98 kbit/s with most packets lost, `recovery exhausted`). By the table of the operator page step 5 is skipped. Not measured: which of the three settings of `ON` breaks it, another time of day, `rooms`, МТС Линк. [Record](releases/2026-12-25-mesh-upload-speed.ru.md#измерение-28-декабря).

**28 December 12:37 UTC — MESH was down and is restored; the route now ends 29 December 12:19:59 UTC (13:19:59 Brussels).** The seventh route ended at 09:29:59 UTC and the eighth was not made in time (operator miss: it is made by hand in a session on the laptop). Leaf expired 11:56 UTC, both gateways stopped 11:59 UTC, the settings service answered 503 at 12:27 UTC. Recovered 12:27–12:32 UTC with `recovery-20261228-122701-bc5c3704`: new route, consumers rebound, one renewal started by hand (`scheduled-1798461024-58953719b9cfc881`, revocation list 27699), strict check and final readback PASS, configuration, TCP, AWG and MESH PASS on both NLs with the test device (one NL2 egress probe failed once, the repeat passed). AWG and TCP were not interrupted. The first scheduled renewal through the new route passed (read 15:17 UTC, revocation list 27700). Open: a ninth successor before 29 December 12:19:59 UTC; the cause (hand-made daily route on the laptop) stays. [Record](releases/2026-12-28-mesh-route-expired.md).

**27 December 10:03 UTC — MESH: the gateway `b5a54183` runs on NL1 too (09:33 UTC), and the route is extended to 28 December 09:29:59 UTC (10:29:59 Brussels) by the seventh successor `recovery-20261227-095723-e2eeb0de`.** Strict check, final readback, configuration, TCP, AWG and MESH PASS on both NLs with the current test device. The first scheduled renewal through the new route passed (read 12:44 UTC, `scheduled-1798375236-77377b9411d775b8`, `COMMITTED_CLEANED_CURRENT`, revocation list 27691). Still through the owner's laptop: an eighth successor is needed before 28 December 09:00 UTC. Both NLs started again at 04:14 UTC by themselves, reason not established. [Record](releases/2026-12-27-owner-successor-7.md).

**27 December 08:31 UTC — ANDROID133-WINDOWS0219-20261226: Android 0.1.18-beta133 and Windows 0.2.19 are PUBLISHED.** The invitation page offers both and the Linux application 0.2.12 (build l03.2.20) for Ubuntu 26.04; Android catalogue 11 is live, Windows catalogue 15 goes live with the merge. Paid policy with 133 installed on RU and read back. All public files compared with the CI builds. The server list (PR 149) is not in these versions by the owner's decision; it is the next version. Not checked on any phone or Windows computer (deferred by the owner). [Record](releases/2026-12-26-android133-windows0219.md).

**27 December 03:40 UTC — SERVER-LIST-20261226: the programs will learn the servers from a signed list; step A (the checks of schema 4 in Android, Windows and the Go engine by the shared vectors), step B (Android fetches, keeps and offers the list, asks the settings of a listed server by the new request), step C (the same on Windows), step D (the same on Linux, beside the pinned files) and step E (the settings server serves the servers of the list: the catalogue of schema 4 installed offline, the purpose `server:<id>`, the path `/friends/server-configuration/<id>`, the public list at `/status/servers.json`, the load and the identifiers by their form) are in the source; step F (the stand) runs in one process in a test, the real stand with a third server is not done; step G (iPhone and Mac) is decided by the owner on 27 December: those applications stay unchanged, because they have no AWG or TCP and a server of the list cannot be chosen there; CHECKPOINT, SOURCE only.**
Owner: «это важно чтобы клиент даже если не обновился мог видеть новые сервера». Without a list every program offers the two built-in servers as before; a failed
fetch or check changes nothing; a vanished choice moves to the first server with one notice; MESH on a listed server is shown unavailable. 756 Android unit
tests pass on Java; the Windows checks pass on Linux (DPAPI and the window checks are the Windows CI); the Linux tests and the GTK window pass under Xvfb; the Gradle build is the CI of PR 149. The engines are pinned at `2ca5cf37`, so «Авто» on a server of the list waits for a new pin. The two built-in servers keep their request and schema 3 on the server too; a new server is registered over the pinned SSH channel. Nothing in `main`
until the owner's word; the branch `claude/project-thread-vbym3j`, PR 149; the owner decided (27 December 00:49 Paris) that the whole result merges after steps D–G, when `main` is free of running checks. Next: the owner's word on iPhone and Mac; the real stand with a third server (the runbook is in the record); then the merge. [Record](releases/2026-12-26-server-list.md).

**26 December 22:15 UTC — «Россия» is out of the server lists of Android beta133, Windows 0.2.19 and the Linux application (owner: «убери россию»); NOT PUBLISHED yet.** A saved choice of it becomes Amsterdam and the window says so once; on Android an automatic restart goes the same way. Earlier profiles with `ru`, the services and the pinned engines are untouched. 1302 Linux tests pass, Windows builds; its checks and the Android tests are for CI. [Record](releases/2026-12-26-android133-windows0219.md).

**26 December 21:40 UTC — ANDROID133-WINDOWS0219-20261226: Android 0.1.18-beta133 and Windows 0.2.19 are being built for publication; NOT PUBLISHED yet.** The owner decided to
release and to check MESH in use. [Record](releases/2026-12-26-android133-windows0219.md).

**26 December 22:56 UTC — SITE-LOOK-20261226: the website looks like the applications and has the new mark; PUBLISHED at https://joker20380.github.io/family_connect/.**
The employee gave the drawing of a new mark and asked for it everywhere on the website, and for styles and colours after the
design of the applications, in a branch of its own. The page is built from their parts: flat panels in thin straight frames, a
title bar with three amber marks and dotted capitals, Roboto for the text, the fourteen colours of `TerminalUi.java`, the wheel
with the load of the server on its ring, the globe on its table, the dark flat map with a way for each protocol, rows with
hexagons, the switches. The clockwork, the honeycomb and the bright fields are gone, as in the applications. Nothing moves
before a press; the wheel makes three rounds and stands. The texts are the same, the words under the wheel are those of the
applications. The mark is the same drawing as in the applications, the panel and the invitation page (LOGO-HEXAGON-20261226).
Checked in Chromium from 320 to 1920 px with every control pressed, and by `tests/test_site.py`. **Not checked: Safari, Firefox,
a real phone.** By the word of the employee of 22:37 UTC it is in `main` (PR 142) and out (run 52019884382); all twelve live files
are byte for byte those of `site/`. [Record](releases/2026-12-26-site-look.ru.md).

**27 December 00:20 UTC — PANEL-LOOK-20261227: the operator panel looks like the website and the applications; SOURCE only, NOT installed on the owner's laptop.**
The employee asked for a drawing of the panel in the style of the new website, approved it and asked to carry it out in a branch
of its own. Flat panels in thin straight frames, title bars with three amber marks and dotted capitals, Roboto for the text. The menu
is on top and stays there, the service links are at the foot of every page, the way in is a page of the panel. The full circle of
the overview is now all devices, and the lit part those on line; it stands still until it is pressed, then it reads the numbers
again, makes three rounds and stops. Sections, addresses, rights and counts are the same; no migration, no new setting. Checked on
PostgreSQL (all 394 tests of the panel) and in Chromium: 22 pages at 29 widths from 320 to 1920 px, every control pressed, without
scripts, without data and with trouble on the servers. **Not checked: the working database, Safari, Firefox, a real phone.** The
owner installs it, as on 24 December. [Record, installation, rollback](releases/2026-12-27-panel-look.ru.md).

**26 December 17:45 UTC — WINDOWS-MESH-ENGINE-20261226: the next Windows version takes the same MESH engine as Linux; SOURCE only.** The published 0.2.18 is not
touched. It builds; **from Windows it has not connected to a gateway yet**, that is a check before the release. [Record](releases/2026-12-26-linux-mesh-engine.md).

**26 December 22:08 UTC — OWNER-SUCCESSOR-6-20261226, read back:** the first scheduled renewal through the new route (21:55 UTC) is `COMMITTED_CLEANED_CURRENT` with `Result=success`; the certificate of the old test device is in the revocation list. The route still ends 27 December 18:59:59 UTC; the seventh successor is due before that. [Record](releases/2026-12-26-owner-successor-6.md).

**26 December 19:31 UTC — OWNER-SUCCESSOR-6-20261226: the MESH route is extended to 27 December 18:59:59 UTC (19:59:59 Brussels); INSTALLED, AWG, TCP and MESH PASS on
both NLs.** The operator's test device was replaced and the old one revoked. The laptop must stay on and online.
**Read back after about 21:55 UTC: a renewal through the new route, and the old certificate in the revocation list.** [Record](releases/2026-12-26-owner-successor-6.md).

**26 December 20:20 UTC — ANDROID-DIAGNOSTIC-CI-20261226: a check of Android that had failed since 24 December is repaired; tests only.** The run "Android diagnostic acceptance"
builds the application without the MESH library, yet one test demanded it. The run now declares this and leaves the test out; "Client builds" has the
library and must still pass the test. No application changes.

**26 December 17:55 UTC — RETIRED-ADDRESS-20261226: the spare way of Android to the login data of MESH leads to the working Amsterdam server; SOURCE only.** It named
the retired server, so it could not work. Windows shows the load for a stored Amsterdam profile again. The address answers; **not checked on a phone.**
[Record](releases/2026-12-26-retired-address.md).

**26 December 17:40 UTC — LINUX-MESH-ENGINE-20261226: the application for Linux takes the MESH engine of `main` instead of that of 2 November; SOURCE only.**
From a container it connected to the working gateway 3 times of 3 and downloaded about 1.6 times faster than the earlier engine, but still only at about half a
megabit a second. It says why a connection failed instead of crashing. No build yet. **Not checked: the window, a real computer, a long session.**
[Record](releases/2026-12-26-linux-mesh-engine.md).

**26 December 17:00 UTC — LINUX-TACT-OWNER-20261226: `0.2.12~l03.2.18` is INSTALLED on the owner's laptop; AWG worked in l03.2.16, MESH does NOT connect in it; the whole cause is found and fixed in SOURCE.**
The guard of MESH also kept the kernel from answering the router's ARP questions, so the router stopped sending after some twelve seconds. With the fix the installed
engine connects from a container 3 times of 3, without it 0 of 6. The engine also crashed instead of giving its reason: fixed in SOURCE, needs a new engine pin.
**The owner does not want MESH connected on this laptop: it cuts the certificate renewal route and the panel's collection.** No build with the fix yet.
[Record](releases/2026-12-26-linux-tact-owner-install.md).

**26 December 17:01 UTC — LOGO-HEXAGON-20261226: a new mark of Tact VPN, a hexagon whose upper side is a yellow letter T; SOURCE only.**
By the word of the employee, who gave the drawing, everywhere the mark stands: the headers and «О приложении» of the five programs,
the icons of Android, Windows, Linux and Mac, the sign of Android notifications, the operator panel and the invitation page. The
website changes in a branch of its own. The drawing is kept as given in `clients/assets/tact-mark.svg`; a new test compares every
copy with it. Sizes and places of the mark, texts, versions and everything else in the programs are not touched. The installed
programs, the panel and the invitation page show it after their next update; the picture of the support bot is changed by the
owner. **Not checked: a real phone and a real computer, an update over an installed version.**
[Record](releases/2026-12-26-logo-hexagon.ru.md).

**26 December 16:01 UTC — MAP-WINDOWS-ANDROID-20261226: the dark map on the main screen of Windows and Android, as in the other three programs; SOURCE only, in `main` since 17:04 UTC (PR 139).**
The employee asked for a separate branch for it, `claude/map-windows-android`. The ground of the flat map is that of the window,
and the land is as bright as on the map of the earlier programs, however sharp the screen is. In Windows the whole world is seen
instead of a strip of it, so the window is 55 points higher, 380 × 715, as in Linux; where less than 700 points are free it stays
380 × 660 with the strip. In Android only the picture of the map differs. The globe of the route page, the VPN, access, saved
settings, versions and texts are not touched. Checked without a network: the window at ten heights of the screen and the whole
`/layout-test` on Windows, the map and the main screen on Android 8.1, 14 and 15. **Not checked: a real phone and a real computer.**
[Record](releases/2026-12-26-map-windows-android.ru.md).

**26 December 14:45 UTC — INVITE-LINK-20261226: the server gives out invitation links in the form that every program reads; INSTALLED on RU.**
Before, Windows, iPhone and Mac refused the short `/i/` link of the service. The programs take both forms in SOURCE only. A real link from a
released program is not checked yet. [Record](releases/2026-12-26-invitation-links.md).

**26 December 14:09 UTC — ANDROID-SMILEYS-20261226: the smileys of the Android chats rest after three rounds; SOURCE only, in `main` since 14:46 UTC (PR 136).**
The employee has asked that nothing in the applications moves for ever: three rounds, and a new cycle only after a press. The
smileys of the Android chats were the last thing that did not keep to it. A picture now makes its three rounds and stands on its
first frame until the message is touched, as in the window for Linux. The pictures, their list, the text of a message and what is
sent are not touched. Checked on emulators in CI. **Not checked: a real phone, TalkBack aloud.**
[Record](releases/2026-12-26-android-look.ru.md#движение).

**26 December 13:40 UTC — MAC-LOOK-20261226: the approved look in the application for Mac, in a small window of one size; SOURCE only, in `main` since 14:09 UTC (PR 135).**
The last of five steps: the look of Android is now in the sources of all five programs. The Mac draws the same pages as the
iPhone, from the same files, in a window of 380 × 725 points that cannot be stretched; on a lower screen it is 380 × 660 or lower
and the pages scroll. The window has no title bar: it is carried by its header, and the round buttons of the system stand in it
on the left. New for the Mac: the simple mode, the QR code of an invitation, another protocol without disconnecting first, the
strength of Wi-Fi in numbers, the approximate place after a press and only in the memory, diagnostics saved as a file where the
owner says, English beside Russian, and a question before the window closes while the VPN is on. Two rights of the sandbox are new
for that: to write the file the owner has named, and to ask for the place. The packet tunnel, protocols, keys, activation, the
keychain, saved choices, identifiers and the version (0.1.0, build 1) are not touched. Checked in CI without a network: the
build with the real library for both kinds of Mac, the isolated checks in both, sixteen checks of the real window with events of
a mouse and keys (it is also carried by its header with the real pointer), 57 pictures of the real pages compared with the
mock-up. **Not checked: a real Mac, a signed build inside the sandbox, the real VPN, two screens, VoiceOver aloud.**
[Record](releases/2026-12-26-mac-look.ru.md).

**26 December 13:14 UTC — LINUX-MAP-20261226: the dark map with the whole world is back in the window for Linux, and the window for Windows says so when the service does not disconnect; SOURCE only, in `main` since 13:40 UTC (PR 134).**
The employee looked at the pictures of the new windows and asked for the darker ground of the earlier map in the programs that
were still in work; Android and Windows keep theirs. In Linux the ground is that of the window, the land is as bright as it was,
and the window is 55 points higher, 380 × 715, so that the whole world is seen; on a screen lower than 760 points it stays
380 × 660. The third note of the gateway review is answered in the window for Windows: when the service refuses to disconnect,
the chosen server or protocol goes back to the one that is connected, and the window says why. Versions, the system parts, saved
settings and commands to the services are not touched. Checked without a network, on a virtual display and in Wine. **Not
checked: a real computer.** [Record of Linux](releases/2026-12-26-linux-map.ru.md), [of Windows](releases/2026-12-26-windows-look.ru.md#служба-не-отключила-vpn).

**26 December 12:45 UTC — IPHONE-LOOK-20261226: the approved look in the application for iPhone; SOURCE only, in `main` since 13:11 UTC (PR 131).**
Fourth of five steps, after Android, Windows and Linux; the Mac follows as a change of its own. The design is the one of Android,
as the employee asked: the four sections, the simple mode with one large button, the wheel with the load of the server on its
ring, the flat map, the globe on «Маршрут», the settings by sections, Russian and English, text up to 200 %, a phone that lies on
its side, the small iPhone SE and an iPad, where the application stands in the width of a large phone. The ground of the flat map
is dark, as in the earlier applications: the employee asked for it on 26 December for the programs that were still in work, so
Android and Windows keep theirs. New for the iPhone: the simple mode, the QR code of an invitation, another protocol without
disconnecting first, the approximate place of the phone after a press and only in the memory, the reason of the last failure and
the steps of a connection in words. The packet tunnel, protocols, keys, activation, the Keychain, saved choices, identifiers and
the version (0.2.0, build 4) are not touched. What the system or the application does not know is a dash or is left out: the
signal, the server of an activation file, the date until which the access lasts. The support is told a device number, as before.
Checked in CI without a network: both applications built with the real library, seventeen groups of isolated checks in the
simulator, 83 pictures of the real pages on three devices, compared with the mock-up. **Not checked: a real iPhone or iPad, the
real VPN, the load over the real address, the question of the system about the place, VoiceOver aloud, smoothness and battery.**
[Record](releases/2026-12-26-iphone-look.ru.md).

**26 December 11:00 UTC — LINUX-TACT-OWNER-20261226: VPN on the owner's laptop could not be started; the cause is REPAIRED, connection not yet tested.**
A state folder of the application had been a symbolic link since 4 December and the program refuses links there. It is a real
folder again, «Подключить» is active. The new MESH gateway on NL2 passed its first scheduled renewal at 10:55 UTC.
[Cause and repair](releases/2026-12-26-linux-tact-owner-install.md).

**26 December 10:20 UTC — LINUX-LOOK-20261226: the approved look in the application for Linux, in a small window of one size; SOURCE only, in `main` since 10:52 UTC (PR 126).**
Third of five steps, after Android and Windows; iPhone and Mac follow as changes of their own. The window is 380 × 660 at the
usual text size, grows as a whole with the text size of the system, cannot be stretched and has no title bar. It has the four
sections of Android, the simple mode, the wheel with the load on its ring, the flat map, the globe on «Маршрут», the settings
by sections, and all chats in the new look; every window of the program now opens inside it. New for Linux: the simple mode,
another server or protocol without disconnecting first, the language of the system, the approximate place of the computer
through GeoClue after a press and only in the memory of the window. The letters and the maps lie inside `app.py`, because the
update archive holds exactly six files. The system part, protocols, «Авто», keys, activation, updates, the chat service, saved
choices and the version (0.2.11) are not touched. «Россия» stays in the list until the owner decides. The support code is on
the page «Помощь» now; the greeting of the bot and the quick answer of the console name both the new and the earlier place and
change with the next update of the server. Checked without a network on a virtual display: 416 combinations of language, mode,
state, message, page and text size; 26 tests with a real pointer and keyboard; the earlier checks of the window and the chats;
35 deliberately broken copies are all found; the window opens from the DEB, the update archive and the control preview.
**Not checked: a real computer, Wayland, Orca aloud, touch, a real permission for the place, a real Wi-Fi signal and battery,
GTK 4.8, an update of a published version.** [Record](releases/2026-12-26-linux-look.ru.md).

**26 December 09:50 UTC — MESH-GATEWAY-20261226: the next MESH gateway is INSTALLED on NL2 since 09:32 UTC; NL1 still runs the earlier one.**
Source `13bddab3`, program `b5a54183…`. The first attempt at 09:29 UTC was refused by a check of the installation tool that read
the process too early, and the earlier gateway came back by itself; the gateway was not at fault. After the second: strict
check of three nodes PASS, four client checks of four PASS, AWG and TCP untouched. **No faster start with the present
applications: it needs their next builds too.** NL1 after a scheduled renewal and a quiet day on NL2. PR 119 and 125 (looks of
Android and Windows) are read, in `main`, not released. **The OWNER route ends on 27 December at 05:39:59 UTC.**
[Review, installation, measurements](releases/2026-12-26-gateway-review.md).

**26 December 06:55 UTC — WINDOWS-LOOK-20261226: the approved look in the application for Windows, in a small window of one size; SOURCE only, in `main` since 07:40 UTC (PR 125).**
Second of five steps, after Android; Linux, iPhone and Mac follow as changes of their own. The window is 380 × 660, cannot
be stretched and has no title bar: it is carried by its header, where «Свернуть» and «Закрыть» stand. It has the four
sections of Android: the main screen with the wheel, the load on its ring, the readings, server, protocol and the flat map;
«Чаты» with the same explanation as before; «Маршрут» with the globe; the settings by sections. New for Windows: the simple
mode, the QR code of an invitation, a question before the window closes over a running VPN, another server or protocol
without disconnecting first, the approximate place of the computer after a press and only in the memory of the window. The
window asks the service for the same things as before; the service, protocols, keys, activation, updates, saved choices and
the version (0.2.18) are not touched. «Россия» stays in the list and «Авто» stays out of it until the owner decides. Checked
in Wine without a network: the check of the window itself in both languages, every state and message; twelve deliberately
broken copies are all found; a real pointer and keyboard. CI installs, upgrades and draws it on Windows. **Not checked: a
real computer, Narrator aloud, touch, a real permission for the place, a real Wi-Fi signal, an update of a published
version.** [Record](releases/2026-12-26-windows-look.ru.md).

**26 December 05:35 UTC — MESH-TELEMOST-FIRST-ANSWER-20261226: the first answer through Telemost no longer waits for a key frame, GATEWAY AND DEVICE CORE SOURCE only.**
A finding of the stand of the two entries below. A service that passes video on shows a participant a track from its next
key frame, and ours went every two seconds, under load every ten. So the first request of a device and the first answer to
it were lost in every room of the way, and Telemost is the reserve of MESH and the first way of a device that knows no
meeting yet. A session now sends a key frame before its first message, and before the next message after it has heard
somebody new; what the neighbours still wait for is let through first, for half a second at most. The format, the receiving
side, encryption and timeouts are the same, and it helps with an earlier version at the other end. The real gateway and the
real program of Linux with a copy of Telemost connect in 1.9 to 2.1 seconds instead of 6.1 to 6.2. In the model of the
service a device that comes into a room where the gateway sends to a neighbour is answered after 0.6 seconds instead of 7.2,
11.2 at worst. **Not measured on the real Telemost, which may ask for such a frame itself; then less is gained.** The
gateway of NL2 has it since 26 December, the applications get it with their next builds. Two notes of the review of that
gateway on the code of MESH are answered in the record: tests and a comment only, nothing to install.
[What changed, results, how to see it on a phone](releases/2026-12-26-mesh-telemost-first-answer.ru.md).
**26 December 06:00 UTC — OWNER-SUCCESSOR-20261226: INSTALLED; new deadline 27 December 05:39:59 UTC.**
Finite successor `recovery-20261226-055043-7289f383`; configuration, AWG, TCP and MESH PASS on both NLs, AWG and TCP not
interrupted. The settings service on RU was found stopped since 05:10 UTC after the aborted renewal of the morning and
was started at 05:49:55 UTC. Laptop-dependent: another successor or a permanent custody decision is needed before the deadline.
[Timeline, checks, open work](releases/2026-12-26-owner-successor-5.md).

**26 December 05:42 UTC — MESH-EXPIRED-MATERIAL-20261226: RECOVERED; MESH was down 01:25–05:40 UTC, AWG and TCP not interrupted.**
The laptop had no network for about five hours at night, OWNER was detached, the renewal of 00:09 UTC did not happen and
the gateway material expired at 01:24 UTC. Directories were republished with the pinned publisher, the scheduled renewal
`scheduled-1798262668-03831cc87be8117c` committed (CRL 27679, leaf until 09:24:55 UTC), both gateways were started by
hand. The strict three-node proof passed at 05:47 UTC and the MESH test client passed on both NLs at 06:00 UTC; no phone
result. **The cause can repeat any night.**
[Timeline, departures from the retained procedure, open work](releases/2026-12-26-mesh-expired-material.md).
**26 December 05:55 UTC — LINUX-TACT-OWNER-20261226: Tact VPN 0.2.12~l03.2.15 is installed on the owner's laptop; not published.**
Built from `main` `4d369d60`; package check PASS, system part READY. The message account moved to the second core without
losses (15 messages, 1 contact), the old file is untouched. **AWG, TCP, Disconnect and Amsterdam 1/2 were not tested in
this build.** The public Linux version stays 0.2.11.
[Hashes, steps, open checks, rollback](releases/2026-12-26-linux-tact-owner-install.md).

**26 December 04:35 UTC — MESH-MTS-COMPUTERS-20261226: MESH begins in the meeting of МТС Линк on iPhone, Mac, Windows and Linux too, SOURCE only.**
The second half of the employee's word of the same day. On these systems a session has a process of its own, so what a
device knows of the two ways would be gone with it. The core now hands its application one small text, where the gateway
waits and how the last connections went; the application keeps it protected and gives it to the next session: a root-only
file on Linux, DPAPI on Windows, the Keychain on iPhone and Mac. It never reaches a window, diagnostics or a log, and a
damaged one stops nothing. The gateway and its file need no change. The real service and worker of Linux with real routes,
the real gateway and copies of both services: the first connection in 6 seconds through Telemost, every later one in 0.1
to 0.3 through МТС Линк with no question to Telemost; refusal, silence, a guest thrown out, a meeting that falls silent and
one that the operator takes away all end in a working VPN without the owner. The gateway installed now behaves the same.
Windows with the stand-in worker, and the build and self-tests of iPhone and Mac: CI of the pull request. **The worker of
Windows and Linux is built from pinned sources that do not know МТС Линк, so these two go on through Telemost until the
release owner moves the pins; the new services work with both pinned workers.** Nothing is installed, no version is
changed, no real device and no real МТС Линк has been used. Next: the release owner's measurement and the steps of
MESH-MTS-FIRST below.
[What changed, what is kept where, results](releases/2026-12-26-mesh-mts-computers.ru.md).

**26 December 03:45 UTC — MESH-MTS-FIRST-20261226: MESH begins in the meeting of МТС Линк and keeps Telemost in reserve, GATEWAY, DEVICE CORE AND ANDROID SOURCE only.**
By the word of the employee («переделать приоритет на МТС Линк, а Телемост сделать запасным вариантом»). A phone that
knows a meeting of its gateway goes there first and leaves Telemost alone. Telemost starts at once if no meeting leads to
the gateway, after five seconds if the service is silent, and together with the meeting for an hour after it has helped.
Sessions that fall silent in meetings make the phone begin with Telemost for half an hour. The gateway gives every phone a
meeting of its own while there are enough of them, names one that it does not get into itself last, and tells the phone to
begin with Telemost if that is all of them; the operator's file holds ten links instead of four, and `first` is on unless
the file says otherwise. «Авто» asks the service of МТС Линк as well before it goes to MESH. The diagnostics of a phone say
why a meeting did not help (`meeting_failure`), the journal of the gateway counts the sessions there (`meeting_session`).
On a computer, the connection code of the application with its real library, two whole gateways and copies of both services:
0.2 to 0.9 seconds through the meeting with no question to Telemost, 1.2 to 1.6 if МТС Линк refuses, 6.3 if it is silent
and 1.4 for the next hour. **Nothing is installed or switched on: no operator's file exists, no released application keeps
the links, and we have not measured the real МТС Линк.** Next in source: iPhone, Mac, Windows and Linux. With the release
owner: the account and the measurement, a gateway from `main`, the file for one phone, a build after 132.
[What changed, the operator's file, limits](releases/2026-12-26-mesh-mts-first.ru.md) ·
[order of the steps](operators/mesh-rollout.ru.md).

**26 December 04:15 UTC — ANDROID-LOOK-20261226: the approved look of the Android application, with the colours, the wheel and the flat map of the earlier one; SOURCE only.**
First of five steps: the employee asked for the [mock-up](https://claude.ai/artifact/Hj8f7eWFeJ6PTkKBgAzypA) approved on
25 December in the applications of every platform; Windows, Linux, iPhone and Mac follow as changes of their own. The
functions and the places of 25 December stay. One palette for all screens; one wheel of 64 sections in both modes, which
shows the load of the server by the share of sections that are lit; one row under the header in both modes, with the load
at the left and the switch «Простой режим» at the right; the flat map of the world on the main screen and the globe only
in «Маршрут»; a second list, «Протокол», in the simple mode; «Протокол» instead of «Способ» everywhere; «Опции» instead of
three dots in the chats. Nothing moves by itself: three rounds after a tap that connects, then the wheel stands. The logic
of the VPN, the order of the protocols in «Авто», keys, activation, subscriptions, updates, permissions, saved settings and
the version (0.1.18-beta132) are not touched; «Россия» stays in the lists until the owner agrees to remove it. Checked
without a network or an emulator on Robolectric with the classes of Android 15, 14 and 8.1, by unit tests, Python
contracts and lint. **Not checked: a real phone, TalkBack, battery, an update over an installed version.**
[Record](releases/2026-12-26-android-look.ru.md).

**25 December 19:58 UTC — LOGO-YELLOW-20261225: one beat of the Tact VPN mark is `#DBB674`, the yellow of the application, instead of `#FFAF43`; SOURCE only.**
By the word of the employee, everywhere the mark is drawn: Android, the icons and the headers of the computer applications,
the website, the panel, the invitation page. The drawing is the same. The website is published by its own workflow after the
merge; the installed panel, the invitation page on its server and the applications show it after their next update.
[Record](releases/2026-12-24-rename-tact-vpn.md).

**25 December 18:30 UTC — ANDROID-MESSENGER-IDLE-20261225: what the kept connection of the Android messenger sends at rest, measured on a local stand; no application code changed.**
Step 5 of the owner's task on a faster MESH: three corrections of the messenger report. The report itself is kept
outside the repository; its title in the text now names the core of the messenger, its section of checks carries the
numbers of tests and of GitHub checks of each of the seven pull requests (94, 96, 97, 102, 104, 107, 108), and a new
section answers the owner's question about the kept connection on Android. The measurement: the real Python of the
Android application (`messenger/tests/android_peer.py`) kept its link to a local node for ten minutes with no message,
through a relay with 40 ms each way; packets were counted on the loopback with their IP and TCP headers. With the node
as it is deployed: 532 packets and 34,367 bytes in ten minutes, that is 201 KB an hour and 4.7 MB a day, 198 mailbox
checks an hour. With the node that hints about new mail: 520 packets and 29,457 bytes, 173 KB an hour and 4.0 MB a day,
30 checks an hour. 61 % and 67 % of the bytes are TCP keepalive probes, which RNS 1.5.1 sets on every TCP socket of an
interface to go after five seconds of silence, from both ends; the longest silence between packets was 5.25 s, and the
hinting node saves only 14 % of the traffic. Read in the code and not measured, because both go to the real server: the
application also renews its registration every 80 seconds (two HTTPS requests; the lease of the node is 100 seconds) and
fetches the notices feed every 30 seconds; both are older than the new core. **Battery is not measured: there is no
phone here.** The report says why a mobile radio cannot rest with a packet every five seconds and gives the steps of a
measurement on a phone. The limit of MESH, read in the code: on an ordinary network the connection goes straight to the
node outside the VPN and takes no place; where the direct way is closed and the VPN works in MESH, it uses channels of
at most 30 seconds inside the session of the VPN (one of its 4 service places and one of its 64 streams, no further
place at the gateway); where the direct way is closed and the VPN does not work in MESH, the messenger opens a MESH
session of its own, which takes one of the device places of the gateway (32 by default, `-devices`) and is not given up
while background delivery runs, also after the direct way has opened again. New in the repository: the measurement tool
`messenger/tests/idle_traffic.py`, run by hand with the right to open a raw socket; no test calls it. Not run: the tests
of the repository, since no code of an application or of the core changed. Left to the owner: a measurement on a phone,
the interval of the TCP probes (a change in the application and in the node program), how often the registration is
renewed and the feed fetched in the background, whether a MESH session of the messenger that is not needed is given up.
[Report](releases/2026-12-25-android-messenger-idle.ru.md).

**25 December 17:50 UTC — MESH-UDP-20261225: UDP through MESH by a channel of datagrams; DESIGN only, no code.**
Step 4 of the owner's task on a faster MESH: a document, as the task requires. Today a MESH session carries TCP and DNS
only: `Allow` in `carrier/wholedevice/session.go` refuses every other UDP packet, the network stack of the device drops
it without an answer, and the gateway sends no UDP for a device. So calls go round through TCP or fail, programs that
know only UDP do not work, and every attempt of HTTP/3 is lost. The design adds an unreliable part to a packet of
`packetstream` after the model of QUIC datagrams: it is not repeated when lost, the search of the speed of its lane
counts it, it has no window, and a short one shares a packet with other parts. The device numbers its UDP flows and
tells the gateway each number in the packet that carries the first datagram; one port of an application is one port of
the gateway whatever the destination, and the gateway takes an answer only from an address the device has written to. A
packet of `packets` holds 1122 bytes of a datagram and the VPN interface lets an application send 1252, so a longer
datagram goes in two packets; HTTP/3 and the video of calls send such ones. The document gives the limits (16 ports for
a session, 16 flows for a port, 64 new destinations a minute, 30 seconds of silence, a queue of 100 ms that drops the
oldest, half of the speed while streams have data), what stands against abuse (the destination rules of `tcpforward`, no
port 53 past the resolver of the gateway, the limits, the key of the session on every packet and no datagram from a
packet whose number has come before), the counters on the device and the gateway (numbers only), how old applications
and gateways go on, and the checks in the simulation and on one machine. Said plainly in the document: the channel needs
the packet keys of step 3, because what travels outside TLS is protected today by the key of the room only; it does not
remove the delay of the service (a block of 8 KB took 496 ms one way in the owner's measurement of 25 December, the time
of one packet is not measured); beside a download at full speed 3 to 4% of the packets are lost, datagrams among them;
and in a network with losses HTTP/3 through datagrams would be slower than today's path: by the usual formula about 0.6
Mbit/s at 1% of loss, where the stream of `packetstream` gave 14.9 Mbit/s in the simulation of step 3. That figure is a
calculation, not a measurement. So the design proposes to open UDP for everything but HTTP/3 at first and to answer
HTTP/3 with a refusal at once; a refusal in place of silence can be made first and apart. Estimate: 14 to 18 working
days besides the packet keys, and five decisions for the owner. **Nothing is built, run on the real service or switched
on.**
[Design](design/mesh-udp-datagrams.ru.md).

**25 December 17:45 UTC — MESH-GATEWAY-MAIN-20261224: NL1 runs the MESH gateway built from `main` too; both NLs are equal now.**
Installed after a healthy day on NL2; login, HTTPS, DNS, exit and 18 of 18 requests in one session PASS through NL1. AWG and TCP
were not touched. Both had stopped for less than a minute at 16:38 UTC on both NLs and came back by themselves (cause open).
[Record](releases/2026-12-24-mesh-gateway-from-main.md#nl1-25-december).

**25 December 17:30 UTC — MESH-STREAMS-20261225: independent streams in `packetstream`; DESIGN only, no code.**
Step 3 of the owner's task on a faster MESH: a document, as the task requires; the code waits until the owner confirms
step 1 by a measurement. Today every connection of a MESH session travels in one ordered stream of bytes (`packetstream`
under Family TLS, the Mux of `tcpforward` inside TLS), so one lost packet delays all of them. The design keeps the order
inside one connection only: `packetstream` gets numbered streams after the model of QUIC, the losses are still found and
repeated by packets and each lane still finds its speed, so the throughput stays. TLS stays for the admission and gives
the keys (`ExportKeyingMaterial`, as the renewal of the admission already does); after the handshake every packet is
sealed with the key of the session in place of the key of the room, by the construction of `veil`, so a packet is no
longer than now. Old applications and gateways go on as they are: the application names a feature, the gateway puts a
field into the plan only for such an application and only where the operator allows it, and the TLS protocol name
confirms the choice. The numbers of the owner's model were reproduced on 25 December in the simulation of the repository
by a temporary test that is not part of the change: at 1% of loss a piece of the stream reaches its reader in 243 ms at
the middle and 403 ms at the 95th percentile, while the piece itself arrives in 77 and 78 ms; the owner's model says 243
and 401 against 77 and 79. Two things the table of the task does not show: a loaded stream loses about 3% of its packets
by looking for the limit of the path, so the wait is 237 ms without any random loss; and "without waiting for others" is
an upper bound, reached when every packet belongs to a connection of its own. With 4, 8, 16 and 64 equal connections in
the session the middle is 210, 163, 78 and 77 ms. The document names the checks in the simulation with their conditions,
the risks (a layer of encryption of our own needs a review by a person who works on security), an estimate of 18 to 23
working days, and four decisions for the owner: how the Mux is tied to the streams, the seal in place of the veil or
inside it, the limits, and the order with step 4. **Nothing is built, run on the real service or switched on.**
[Design](design/mesh-independent-streams.ru.md).

**25 December 17:25 UTC — AUTO-MODES-AT-ONCE-20261225: Auto on Android asks the next modes beside the one it opens; SOURCE only.**
Step 2 of the owner's task on a faster MESH; it shortens the start, not MESH itself. The first mode of the order is
opened as before. While it gives no sign of life, the modes after it are asked without a tunnel, each 500 ms later than
the one before: TCP by the empty connection to its server that exists since 24 December, MESH by an empty connection to
the conference service where every MESH session begins (`cloud-api.yandex.ru:443`, outside the VPN, nothing is sent);
AWG cannot be asked without a tunnel of its own. TCP that answers takes the next turn once the mode that is being opened
has been silent for half a second and the time of that answer. Where the service answers within half a second and a mode
has been silent for a second and a half, that mode is not waited for any longer, and if nobody who could be asked has
answered, MESH leads as in a remembered closed network (60 s, TCP asked beside it, `Heard`). A mode that has given a
sign of life is never left; where nobody answers the questions, the order and the times are those of 24 December. One
VPN interface and one engine exist at any moment: the wording of the task, "open the tunnel in the first that answers",
cannot be met literally on Android, and the report says why. In the JVM model (the real `ConnectivityOrchestrator` and
`NormalReadiness`, an imitated network): AWG silent and TCP passing, 7.8 s before and 1.45 s now (12.8 s before and 2.3
s now where the address of TCP cannot be asked); an unknown network where only MESH passes, MESH begins after 1.5 s
instead of 10.5 s; a mode that answers connects in the same time as before. The price: the first question to a healthy
AWG is cut at half a second and asked again, which costs up to a quarter of a second where its first answer would have
come between 0.5 and 1 s. A defect of the change of 24 December is fixed on the way: a mode whose handshake had come but
whose first answer had not arrived by the seventh second could never connect, because every later question lasted one
millisecond. MESH that leads after so short a silence does not teach the 12-hour memory of closed networks; that, and
the empty connection to the conference service at a slow start, are decisions left to the owner. Two accepted files
changed (`AutomaticConnection`, `ConnectivityOrchestrator`); their sums are a block of their own in
`tests/test_android_public_release.py`. In the development environment: 24 new unit tests and the 111 earlier ones of
the order and of the wait pass; 735 of the 736 unit tests of the application pass on the new code, compiled by `javac`
against the Android classes (the one that fails needs the real AWG library, which is a stand-in here); the Android
contracts pass (64). **Not run here: the Gradle build of the application, lint, an emulator or a phone.** The build and
lint are left to the CI of the pull request, a phone to the owner. Corrected at 18:10 UTC: the first CI run failed in
the jobs `android` and `golden` at one place. A new test of `NormalReadinessTest` named
`ConnectivityOrchestrator.Heard`, and the small Gradle project `clients/android/control-tests` compiles that test
without the orchestrator. The test now throws a plain `IOException`, no application code changed, and that project
passes here through Gradle as CI runs it (261 tests in 34 classes). Added at 19:15 UTC: the CI of the pull request
passed on the corrected commit `f831a30`, 25 checks passed and 12 skipped (the builds for Windows and Linux and the
release, which this change does not concern): the Gradle builds, the unit tests and lint in the job `android`, `golden`,
and the six emulator jobs on Android 8.1, 9, 12 and 15 with the scenarios that existed. No scenario was added for the
new rule; a phone remains with the owner.
[Report](releases/2026-12-25-auto-modes-at-once.ru.md).

**25 December 16:10 UTC — MESH-UPLOAD-20261225: the slow way from the device with `packets`: a cause found in simulation and fixed, a measuring program that tells both directions; SOURCE only, `packets` stays switched OFF.**
First step of the task to make MESH faster. On 25 December the owner measured on the real service 3.91 Mbit/s towards the
device and 0.39 from it with `packets` (`messages`: 1.58 and 2.43). Found in the code of that measurement: the columns of
losses and repeats came from the gateway end only, and the measured row had none of the three settings that `ON` switches
on (`estimate`, `key_frames`, `refresh`), so the way that `ON` gives was never measured. Reproduced in the simulation of
`packetstream` in the same order (40 s towards the device, then 15 s back, a single block takes 500 ms): a service that
passes on about twice what its sender gave it lately, which is the model of the service built from the captures of 27
September and 20 October, does not carry the first probe after silence, and the lane then ended its search and halved its
own speed: 4.56 and 2.28 Mbit/s. Now a probe that was not carried lowers the speed only if packets were lost, the search
goes on while each probe is carried one and a half times faster than the last, and on a long path a queue is what waits
longer than 250 ms: 4.91 and 3.52. Paths with a constant limit give the figures they gave; on the grid of 96 paths the
mean share of the path in use is 0.981 (was 0.970), the worst 0.804 (was 0.758), repeats 12.1% (were 11.2%). The
simulation explains a difference of two times and the measurement showed ten: with a service that remembers its sender for
10 s instead of 2 the old code gives 0.40 from the device and the new one 0.93, so the rest may belong to the service, and
only a new measurement tells. `mesh-speed` now prints every second of each direction as its sender knew it (the speed
found, the ceiling, what the lane does, the round trip, losses, repeats; numbers and names of states only), measures only
the named ways (`-ways`), each several times in turn (`-runs`; the table shows the middle run and how far the runs are
apart), in either order (`-order`), takes no more than ten minutes (`-limit`) and leaves its rooms on an interrupt, a stop
of its unit, a closed terminal and a closed output. The rooms themselves stay in the list of meetings, empty: the API of
the service cannot delete one. A new test of enabling, with the real operator file: an older application at a new gateway
and a new application at an older gateway stay on `messages` and exchange data, `only` gives `packets` to the named phone
with a new application and to nobody else, `OFF` takes it back. An application built from `main` after 132 and a gateway
from `main` need no further change for `packets`; the speed from a phone is found by the application, so the fix reaches
people with an application build. In the model of the service with the whole Pion (a test that runs on request) `packets`
is several times faster than `messages` half a second away and with one packet in a hundred lost, and 3% and 6% slower on
a near path without loss, where `messages` keeps a queue in the service. In the development environment: `go test ./...`
in `carrier` passes in 28 packages, and in `roombroker` two tests fail that fail the same way on unchanged `main` here
(they need one-time profiles and a second user); the changed packages pass under the race detector. **Not run: the real
service, a phone.** The owner's order: merge, build `mesh-speed`, the two commands of step 3 of the operators' page,
decide by its table. [Report](releases/2026-12-25-mesh-upload-speed.ru.md).

**25 December 13:45 UTC — ANDROID-MESSENGER-VOICE-20261225: Codec2 700C and 1200 in the Android application; SOURCE only.**
Third step of putting the Android application on `messenger/v2`: the two lightest modes of the walkie-talkie voice. The
application records, previews and plays Codec2 700C and 1200 (100 and 150 bytes for a second of speech; the lightest
earlier mode gave 200) with the same Codec2 library of the pinned version 1.2.0, which always had both modes; the native
wrapper only did not name them. The settings offer six modes (five on Android 8 and 9); the default is as before. At
every opening of the account the application makes and reads back one frame of each light mode and tells the
applications of the contacts which modes it plays; before, the Android application named only the three earlier radio
modes, so the Linux application sent it no light recording. A light mode is recorded only for a contact whose
application named it; for anyone else the recording is made at 1600 bit/s and leaves at once, and the status line of the
conversation says so. The question "This contact supports Codec2" is no longer asked about a contact whose application
told about itself. A list of modes that the application could not have meant is refused before a key is made, by the
owner of the store and by the store: a key left without a store would close the account for good. No file of
`messenger/v2` is changed. Five accepted files of the application changed (`ChatActivity`, `ChatLocalAndroid`,
`ChatRuntime`, `RadioCodec`, `RadioSettings`); their sums are a block of their own in
`tests/test_android_public_release.py`. Two places of the work on the new design changed and were told to it: three
lists of mode names in `res/values*/settings.xml` and one count in `SettingsRuntimeTest`. In the development
environment: the real codec code of the application (`RadioCodec.java` and `native/radio.c`), built for this machine
with `libcodec2` 1.2, makes frames of 4 and 6 bytes for 40 ms in the new modes and reads them back; 716 of 717 unit
tests pass (the one that fails needs the real VPN library, which is a stand-in here, and failed the same way before the
change), lint reports no error and the same 97 warnings as before; the messenger suite passes on Python 3.13 (437, 1
skipped) and the list of what the application packages on Python 3.10 (142), with 27 new tests of the bridge in both;
the Android contracts with the subscription tests and the messenger references pass (125). **Not run here: an emulator
or a phone.** In the first CI run of this change every check passed. On the Android 8.1 and Android 15 emulators the
device tests passed (55 tests of the screens on each, none failed; 5 and 4 skipped by their own conditions, as before
the change): the library built for Android encodes a second of a tone in the five radio modes into exactly 100, 150,
200, 300 and 400 bytes, reads it back and Android plays it; the application names all six modes; the settings offer six
modes (five on Android 8.1) and their page is readable on every screen size and font size in both languages. The
acceptance application, started by hand, passed all seven tests on the Android 15 emulator, the seventh of them the list
of modes through the real bridge of Java and Python. Not checked anywhere: a real microphone and speaker, how
intelligible 700C and 1200 are, an exchange of light recordings between installed Android and Linux applications. A
limit of the core, written down as a candidate step of its own: it does not tell the contacts again when the list of
modes of an application changes after an update; no released application runs the second core, so today it changes
nothing. A Meshtastic radio in the Android application: the employee who requested the work decided on 25 December not
to connect one for now; the radio stays in the core and in the Linux application, and Android comes back to it after the
radio is checked with a real device. [Report](releases/2026-12-25-android-messenger-voice.ru.md).

**25 December 13:15 UTC — OWNER-SUCCESSOR-20261225: INSTALLED; new deadline 26 December 13:09:59 UTC.**
Finite successor `recovery-20261225-131118-f7caa6e1`; configuration, AWG, TCP and MESH PASS on both NLs, AWG and TCP not
interrupted. Postponed by an hour because the NL1 gateway had ended by itself at 11:02 UTC and restarted (cause open).
Laptop-dependent: another successor or a permanent custody decision is needed before the deadline.
[Timeline, checks, open work](releases/2026-12-25-owner-successor-4.md).

**25 December 11:10 UTC — ANDROID-MESSENGER-SCREEN-20261225: the messenger screen of the Android application reads the second core without polling, shows small files and deletes messages; SOURCE only.**
Second step of putting the Android application on `messenger/v2`: the screen. The store now calls the application
after every change that a screen may show, and the screen reads what it shows in one request (`view`): the conversations
with their last message and unread count, and for an open conversation its card and a window of its messages. Before, the
screen asked every two seconds and after every attempt of an exchange read and drew everything again: the list of chats
took 43 requests for 20 contacts, now 2. A message that did not change keeps its bubble; a long conversation is a window
of at most four pages of fifty messages that moves back and forward and keeps the place of reading; what arrives while
the person reads far back stays unread and is notified. A paperclip sends a file of at most 120 000 bytes through the
system chooser, with the typed text as its caption; a received file is saved through the system chooser; no new
permission. A long press on a message offers to save the file, copy the text, edit one's own text or delete the message
on this device; the menu of a conversation clears it on this device. The application's own requests to check the mail
stop while the node tells about new mail itself (no such node is deployed yet). Found by reading the earlier screen and
closed here: a notification that was pressed while another conversation was open left the composer and the send button
with the earlier contact; the feed of notices was fetched on the worker of the messenger, so a server that did not
answer held the screen and the sending of a message for up to 16 seconds every half a minute, and it is now fetched
aside. Kept as it was and written down as a step of its own: the registration for delivery still runs on that worker
and can hold the screen for up to a minute on a slow network. The look of the screens is not changed; the new words are
in `res/values*/messenger.xml`. No file of `messenger/v2` is changed. Four accepted files of the application changed
(`ChatActivity`, `ChatLocalAndroid`, `ChatRuntime`, `ChatThreadView`); their sums are a block of their own in
`tests/test_android_public_release.py`, and the sum of `ChatThreadView` is also updated in the smiley catalog of the
Linux application, which remembers it to keep the smileys of both applications the same (the smiley code of the view
is line for line as before). In the development environment the application was built with Gradle for the
first time: the main code, the unit tests and the device tests compile, 712 of 713 unit tests pass (the one that fails
needs the real VPN library, which is a stand-in here, and failed the same way before the change), lint reports no error
and the same 97 warnings as before. The messenger suite with the support tests passes on Python 3.13 (425, 1 skipped),
the list of what the application packages on Python 3.10 (115), the Android contracts with the subscription tests (105).
Measured on the development machine, Python side only: the list of chats 2.4 ms before and 0.4 ms now, the check every two
seconds 0.31 ms and 0.02 ms; one refresh of an open conversation is not cheaper (0.64 ms and 0.94 ms), it is only no
longer made by the clock. **Not run anywhere: the screen as a whole with a real store.** The emulator jobs of CI do not
open the chat store. In the first CI run of this change the new device test of the conversation view (place of reading,
kept bubbles, file, menu) passed on the Android 8.1 and Android 15 emulators, and the acceptance application, started by
hand, passed all six tests on the Android 15 emulator, the sixth of them the new requests through the real bridge. Six
jobs of that run failed for one reason, which was in this change: they run the tests of the Linux application, and its
smiley catalog still held the earlier sum of `ChatThreadView`; with the sum updated the smiley and package tests (50) and
the whole Linux suite (1287, 187 skipped) pass in the development environment.
A person has to go through the screen on a test build before a release.
[Report](releases/2026-12-25-android-messenger-screen.ru.md).

**25 December 09:30 UTC — ANDROID-MESSENGER-CORE2-20261225: the chat store and the mailbox of the Android application run on the second messenger core; SOURCE only.**
First step of putting the Android application on `messenger/v2`: what a person does not see. `fc_chat_store.py` opens
the account with the second core, and an account of the first core is moved at its first opening with its contacts,
messages, voice, read marks, notices, support role, subscription view and queue; `history.sqlite` stays as it was. The
mailbox keeps its link to the node between exchanges, sends at once, gives the one session of the runtime to the control
channel the moment that channel asks, and follows the fixed life of the channels of the native carrier in closed
networks. The application packages the second core and no longer LXMF or the first core; `verify-apk.py` checks that.
**No Java and no resource of the application is changed**: its screens ask as before and get every field they read,
which a test compares with the first core (17 kinds of request, 20 refusals); the screen itself is the next step, after
the new design that another work is doing in the same files. Found and closed in the core, so also for Linux: an opening
that was stopped between creating the new store and its first commit left a store that every later opening refused,
although the account of the first core was whole; such a store is now recognised and the move starts again. The first
CI run of the pull request found three faults of an exchange in the mailbox of the core, closed here for both
applications. An answer of one packet that RNS drops because it arrives before the request is registered was waited for
until the end of the exchange; such a request is now asked once more over the same link. A large answer over a kept link
was taken for a dead link after three seconds and downloaded again; an answer that has begun may now take what is left
of the exchange. The time limit of an exchange was not checked between its steps, so a route was started with no time
left and an endpoint that accepted the connection and stayed silent held the exchange without any limit. Measured as
in the application (Python 3.10 without `cryptography`) on the development machine: sealing a message for a contact on
the second core takes 0.09 ms for a short text and 115 ms for the largest file, against 4.0 ms and 887 ms; an account of
the first core near its cap (660 messages, 60 of them voice) moves in 0.11 s. The CI list that had failed (all of
`messenger/tests` and four files of support tests) passes on Python 3.13 (418, 1 skipped), as do the 108 tests of what
the application packages on Python 3.10 (a CI job of their own now), 72 subscription tests, the `Linux voice and
encrypted messaging` list (185, real codec) and the tests of the Linux mailbox adapter (82). Under processor load the
test that had failed in CI passes 32 times of 32; before the fixes 6 runs of 32 failed. **Not run in the development
environment: any Gradle build, any emulator, a phone, a real account or node.** The build, `verify-apk.py` and the
application tests on emulators are CI of the pull request; the acceptance test of the move with the real Android key
store runs only by hand. The acceptance application had not compiled since before this change; it is repaired, and its
fourth run by hand passed as a whole in CI on an Android 15 emulator: the build with lint, five tests of the store with
the real Android key store, among them the move of an account of the earlier version, and the test of a process that is
stopped and started again. **That run is the first time the second core ran on a device.** A later CI run failed once
in the test of a node that goes away and comes back; under load three causes were found. Two of them are ways into one
fault of the mail node that is older than this change. RNS 1.5.1 notes a path request when it arrives and forgets the
note when it answers; it never answers a request that arrives after RNS began to listen and before the node program
registered its destination, nor one whose sender hangs up before RNS gets to it, and then drops every later request
for that destination, from anyone, as a repeat for 45 seconds: no client reaches the node for that long. The node
program now forgets such a note when it registers its destination and four times a second from then on
(`messenger/relay.py`; source only, it reaches the network when the owner deploys the node), and the core no longer
asks for the way when the time of an exchange is almost up. Two live tests, one that holds a node before the
registration and one whose node gets to a request late, fail without the repair. The third cause is in the core, so in
both applications: a node that is going away accepts a connection and drops it, the mailbox met a system error it did
not expect, and after an error that nobody foresaw delivery no longer looked by itself until the application asked,
which both do once a minute. Such a connection is now a route that failed, and after an unforeseen error delivery looks
again by itself with its growing pauses. Under load the test of a restarted node failed 3 times of 56 before the
repairs; with all of them the three node tests pass 50 times of 50, and the run with detailed tracing, which had shown the
last cause within seven runs, 110 times of 110.
The support acceptance test reads the count of refused messages as the second core reports it; compiled only.
[Report](releases/2026-12-25-android-messenger-core.ru.md).

**25 December 08:40 UTC — ANDROID-SETTINGS-20261225: the settings of the Android application are divided into sections; SOURCE only.**
Third and last step after the approved [mock-up](https://claude.ai/artifact/Hj8f7eWFeJ6PTkKBgAzypA). The one long list became six
sections, «Подписка», «Подключение», «Сообщения и голосовые», «Вид», «Помощь» and «О приложении», with the invitation in a
frame of its own above them and the technical things on the page «Для специалистов». Every row of the first page says what is
set now. The subscription shows its state, the date and what to do when the access has ended. The apps for the VPN have
switches, and nothing changes before «Сохранить». The two consents stay separate and off until the person presses «Включить»
in the window that says what is sent; the Russian words are the same, the English ones are now a full translation of them. A
phone with a large font is offered the simple view once. The Support ID moved to «Помощь»: the greeting of the bot and the
quick answer of the panel name the new place and the earlier one; on the server they change with the next update of the
panel. Nothing of the earlier settings is lost, the report has a table of old and new places. Untouched: the VPN, the
choice of the way to connect, keys, activation, the rules of the subscription, updates, saved settings (no new key), the
chats, the version (0.1.18-beta132); «Россия» stays in the list until the owner agrees. The full build and the emulators of
Android 15 and 8.1 run in CI of the pull request. **Not run: a real phone, TalkBack on a phone, an update over an installed
version.** Next: the answers of the owner to the six questions of the mock-up; then Windows, Linux and iPhone after the same
mock-up. [Report](releases/2026-12-25-android-settings.ru.md).

**25 December 06:55 UTC — ANDROID-HOME-20261225: the main screen of the Android application has two views, and «Маршрут» is rebuilt; SOURCE only.**
Second of three steps after the approved [mock-up](https://claude.ai/artifact/Hj8f7eWFeJ6PTkKBgAzypA). A switch at the top changes between
the extended view (wheel, state, load of the server, network, signal, traffic, server, method, map) and the simple one: one
round button, large words and the server at the bottom. The choice is remembered, the extended view opens first. The words
inside the button say what a press does; there are no other large buttons. The clockwork of the wheel moves only after a
press, three swings or at most three rounds while connecting, and then nothing is redrawn. The reason of a failure stands
beside the state and a window tells the rest; no internet is a state of its own with a link to the network settings of the
phone. The server and the method are chosen in windows of the application. «Маршрут» has the globe, the servers with their
load, one button and the details of the connection. The approximate place is asked for only while a map is on the screen.
The sections are called the same in the menu and on the screens. The dotted letters of the website stand only in the name,
the titles, the state and the button. Untouched: the VPN, the order of the ways to connect, keys, activation, subscriptions,
updates, saved settings (one new key, `simple_view`), the version (0.1.18-beta132); «Россия» stays in the list until the
owner agrees; the settings keep their content until the third step. The full build and the emulators of Android 15 and 8.1
run in CI of the pull request. **Not run: a real phone, the battery use, TalkBack on a phone, an update over an installed
version.** Next: the settings by sections. [Report](releases/2026-12-25-android-home.ru.md).

**25 December 05:15 UTC — ANDROID-GLOBE-20261225: the Android application draws a globe instead of the flat map; SOURCE only.**
First of three steps after the [mock-up](https://claude.ai/artifact/Hj8f7eWFeJ6PTkKBgAzypA) that was approved on 25 December. «Маршрут»
shows the whole globe: a finger turns it, a double tap returns to the server. The main screen shows a near part of the same
globe with the server and the phone in one view. The chosen server is named beside the point of its city, so Amsterdam 1 and
Amsterdam 2 differ; the list of servers uses the same names as the operator panel. A server without a confirmed city, the
Russian one, has no mark and no line. The line appears only with a connection and every state has its own sign, not only a
colour. The place of the phone needs the permission for the approximate location, stays in the memory of the screen and is
never saved, sent or logged. Nothing moves by itself: a turn, a wave and the dashes follow a press and stop, and at rest
nothing is redrawn. Drawn by Android itself, without a WebView, a library or a download; the land is Natural Earth 1:50m,
34 KB instead of 85. Untouched: the VPN, the choice of the way to connect, keys, activation, subscriptions, updates, saved
settings, the version (0.1.18-beta132); «Россия» stays in the list until the owner agrees. The full build and the emulators
of Android 15 and 8.1 run in CI of the pull request. **Not run: a real phone, above all a weak one with Android 8.1, the
battery use, TalkBack on a phone, an update over an installed version.** Next: the main screen in two views with «Маршрут»,
then the settings. [Report](releases/2026-12-25-android-globe.ru.md).

**25 December 04:30 UTC — LINUX-MESSENGER-RADIO-20261225: the Linux application connects a Meshtastic radio by USB or over the network; SOURCE only.**
Fourth and last step of putting the Linux application on `messenger/v2`. The message service of the user opens the serial
port or the network address that the person chose on the new screen «Рация Meshtastic», carries the bytes between the
device and the core, and connects again by itself after 2, 5, 15, 30 and then every 60 seconds. The choice is kept in the
encrypted store of the account. The screen lists the USB ports found, with the name that the device gives itself, and
says in plain words why a device cannot be used: no right to the port (with the group and the command), a port held by
another program, no device, no answer on the network, something that does not answer as Meshtastic. A conversation says
when the server is out of reach and short messages go by radio. Nothing needs more rights than the user has, and there is
no new dependency: the port is opened with the standard library. The core is not changed. The service generation is 4.
Untouched: the system component and its reference, the support worker, the first core, the accepted text table, the store
format, Android. Measured on two real services with simulated devices and no server, LongFast: «Привет» arrives in 1 s
(36 bytes), a text of 531 letters in 6 s (2 packets), 10 seconds of 700C voice in 26 s (6 packets), 22 seconds in 56 s
(12 packets), a file of 2000 bytes in 52 s (11 packets); a connected idle radio costs about 1 ms of CPU a second.
406 messenger tests pass on Python 3.13 and 3.14, the `Linux voice and encrypted messaging` list (175, with the real
codec), 93 tests with a real GTK window and the real-window checks at scales 1, 1.25, 1.5 and 2. **Not run: a real
Meshtastic device, cable or air; the rights to a port on a real system; an installed application; a real account, node or
network.** [Report](releases/2026-12-25-linux-messenger-radio.ru.md).

**25 December 02:40 UTC — LINUX-MESSENGER-VOICE-20261225: the Linux application records and plays Codec2 700C and 1200, and its window no longer loads the network libraries; SOURCE only.**
Third step of putting the Linux application on `messenger/v2`. Two lighter modes of the voice that sounds like a radio set:
a second of speech is 100 and 150 bytes, where the lightest mode before gave 200, so the twelve Meshtastic packets of the
radio path carry 22 seconds of speech instead of 11. The application tells its contacts only the Codec2 modes that the
library on the computer really has. A light mode is recorded only for a contact whose application named it; otherwise the
recording is made in Codec2 1600 and goes at once, and the screen says so before the recording. The question about a
contact's Codec2 is no longer asked for an application of the second core. The service generation is 3. The window takes
the error class, the text limit and the voice checks from modules without a network: loading the messenger modules in it
takes 11 ms and 1.3 MB instead of 75 ms and 15.3 MB on the development machine. Untouched: the system component and its
reference, the support worker, the first core, the accepted text table and voice reference, the store format, Android.
380 messenger tests pass on Python 3.13 and 3.14, the `Linux voice and encrypted messaging` list (158, with the real
codec), 90 tests with a real GTK window and the real-window checks at scales 1, 1.25, 1.5 and 2. **Not run: a real
microphone or speaker, an installed application, a real account, node or network, a real Meshtastic device.**
[Report](releases/2026-12-25-linux-messenger-voice.ru.md).

**25 December 02:15 UTC — UPDATE-CATALOG-RENEWAL-20261225: the shared update catalog (Linux, Windows 0.2.12 and older) is renewed.**
`updates/pilot.json` sequence 10, still 0.2.11 with the same files, valid until 25 March 2027 02:15:23 UTC. The earlier one
expired on 25 December at 14:33:17 UTC. No application changed. [Record](releases/2026-12-25-linux-update-catalog.ru.md).

**25 December 02:10 UTC — LINUX-MESSENGER-SCREEN-20261225: the messenger screen of the Linux application is updated by a signal of its service, sends files and deletes messages; SOURCE only.**
Second step of putting the Linux application on `messenger/v2`. After every change the user service sends its windows a
signal with one number; a window then asks for everything it shows in one request and redraws only the rows that differ.
A screen that drew the current number asks for nothing. On the development machine, over the real session bus and service
process, an account of 50 contacts with 100 messages each: one refresh is 1 request and 4 ms instead of 104 requests and
150 ms, and a change is in the window about 0.04 s later instead of at the next six-second round. Files up to 120 000 bytes
are sent and saved through the system file dialog and never opened or run; a message or a whole conversation is deleted on
this device after a confirmation. Marks of reading take no place in the replay fence. A window replaces a service that an
earlier build of the application left running. Untouched: the system component and its reference, the support worker, the
first core, the store format, Android. 369 messenger tests pass on Python 3.13 and 3.14, the `Linux voice and
encrypted messaging` list (127), 86 tests with a real GTK window and the real-window checks at scales 1, 1.25, 1.5 and 2.
**Not run: an installed application, a real account, a real node or network, the system file dialog itself, the
replacement of an older service under a real user systemd.**
[Report](releases/2026-12-25-linux-messenger-screen.ru.md).

**25 December 01:00 UTC — LINUX-MESSENGER-CORE2-20261225: the message service of the Linux application runs on the second messenger core; SOURCE only.**
First step of putting the applications on `messenger/v2`. The user service opens the account with the second core; an account
of the first core moves over at the first start and `history.sqlite` is only read. The application's mailbox classes are in
`provisioning/chat_mailbox.py`. Untouched: the root-side system component and its pinned reference, the support worker of the
server with `provisioning/chat_transport.py`, the pinned files of the first core, Android. The screen is the earlier one.
On a local stand, in a live conversation, an incoming message reaches the service in 1.5 s instead of 14 with the node as
deployed, and at once with the updated node, window open or closed. The system component gives a channel 30 seconds, so a
link lives 27 and is replaced. 356 messenger tests pass on Python 3.13 and 3.14, the `Linux voice and encrypted messaging`
list (122) and its real GTK checks at scales 1, 1.25 and 2. **Not run: an installed application, a real account, a real node
or network.** In `main` since 25 December 01:38 UTC (PR 96); its CI passed, with the kernel check of the protected route
and the packaged candidate. The screen has its own step since: LINUX-MESSENGER-SCREEN-20261225.
[Report](releases/2026-12-25-linux-messenger-core2.ru.md).

**24 December 23:30 UTC — MESSENGER-CORE2-20261224: a second messenger core beside the first one; SOURCE only, no application uses it.**
An employee of the project asked to rewrite the messenger: lighter, smaller messages, the radio sound of voice kept, faster,
steadier, small files, Meshtastic in the core. `messenger/v2` does it beside the first core, whose pinned files are untouched.
On one account of 1000 records the list of chats takes 0.03 ms instead of about 11, and a short text is 53 bytes on the node
instead of 208. An account of the first core moves over once with history, contacts and queue; the old file is only read.
Files up to 120 000 bytes, Codec2 700C and 1200 for contacts whose application plays them, Meshtastic as a second carrier.
`messenger/relay.py` answers a second request format and keeps the first. 353 messenger tests pass; `Messenger prototype`
PASS on `65c8be1`. **Not run: a phone, an application, a mobile network, a real Meshtastic device, a deployed node.** Three
decisions wait for the owner: the unsigned compact form between two new applications, the node, its limits for files.
[Report](releases/2026-12-24-messenger-core2.ru.md) · [Core](../messenger/v2/README.ru.md).

**24 December — RENAME-TACT-VPN-20261224: the product is called Tact VPN instead of Family Connect and EXIT; SOURCE only.**
Names that people see are changed on the website, in the panel and in every client. Identifiers, addresses, storage and
names of published files are kept, because installed versions check them. The mark is new too. The website has the new
name since 22:30 UTC (run 51678315429); the panel on the owner laptop shows it too. The bot,
the invitation page and the applications still have the earlier name. [Record](releases/2026-12-24-rename-tact-vpn.md).

**24 December 21:25 UTC — PANEL-REDESIGN-20261224: the operator panel is rebuilt after the approved mock-up, INSTALLED on the owner laptop.**
Six sections instead of nine: overview with a list of things to do, devices with a card beside the list, servers, one inbox for
the application and Telegram, analytics, one log. Every earlier address and every technical detail is kept; no migration, no new
collector, no change of access. Fixed on the way: an announcement with line breaks was refused by the form. Checked on
PostgreSQL, in Chromium from 320 to 1440 px and on the working database; not in Safari or on a real phone. AWG and TCP in
Russia are shown as not used, by the decision of the owner. The previous containers are kept stopped. At 22:47 UTC the panel
got the name Tact VPN and the dial that stops after three swings (image `57a59258…`); the support bot was not touched. [Record, installation, rollback](releases/2026-12-24-panel-redesign.md).

**24 December 20:12 UTC — TELEGRAM-SUPPORT-20261224: support bot @connectfamily_bot INSTALLED on the owner laptop.**
People write to the bot, the owner answers in the panel under `/messages/`; checked both ways on the real Telegram. The panel
was replaced for it, 5 seconds away; the previous container is kept stopped. The laptop must be on: Telegram keeps new
messages for a day. Text only; a chat chosen in the panel gets alerts of new requests. The published website links
to it. Paused HA-02 has to take in the new
panel image and the bot. [Record and rollback](releases/2026-12-24-telegram-support.md).

**24 December 19:45 UTC — PUBLIC-SITE-20261224: a one-page public website in `site/`, published by hand to GitHub Pages.**
An employee of the project approved the mock-up and asked for the page itself. Plain files without a build, libraries or
requests to other hosts; it offers the same four files as the invitation page, and `tests/test_site.py` holds the two
together. Chromium at 1440, 1100, 760, 390 and 360 px matches the mock-up; every control pressed. Not checked: Safari,
Firefox, a real phone, the download addresses themselves (closed from the development network). **Published 20:30 UTC** at
https://joker20380.github.io/family_connect/ (GitHub Pages, run 51661881820). At 21:28 UTC all twelve published files were
byte for byte those of `site/`; Chromium opened the address at 1440 and 390 px without an error, the sound plays. Later that
day, at the request of the employee and without tests: «скоростной VPN» instead of «семейный VPN», and the movement of the
dial stops after three swings instead of running all the time. On 25 December, by the word of the employee: the invented
countries of the globe are Истерленд in Europe, Кальвадорра in South America and the isle Люмория in the Pacific, and the
squares behind the page became a quiet mesh of large regular hexagons, slightly tilted. Each change goes out only by hand
with `Publish website`; its last run shows what visitors see. Support: `@connectfamily_bot`.
[Page and guide](../site/README.md).

**24 December 17:28UTC — MESH-GATEWAY-MAIN-20261224: NL2 runs the MESH gateway built from `main`; NL1 since 25 December.**
Program `ecd2654e`, source `ac7eab6d`. Earlier client through it: HTTPS, DNS, exit and 18 of 18 requests in one session pass;
AWG, TCP and paid-watch untouched. NL1 follows after a day. **The next route successor needs new pins for NL2.** Not
checked: a phone, chat inside the tunnel. [Record, rollback, pins](releases/2026-12-24-mesh-gateway-from-main.md).

**24 December 16:25 UTC — MACOS-APP-20261224: application for Mac 0.1.0 (1) with invitation activation, MESH, HTTP/2 and HTTP/3, SOURCE_CHECKPOINT; unsigned build for both kinds of Mac and isolated checks in the built binary PASS on macOS, Mac NOT_RUN.**
An employee of the project asked for the version for macOS, which did not exist. It is the iPhone application on a
Mac: the same packet tunnel, Go library, activation, storage and reasons of a failure from `clients/ios`, a window
with the same two screens written for a computer, one Xcode project generator for both systems. The connection is the
system's VPN (Network Extension, the tunnel as an application extension), chosen on the recommendation over a service
with administrator rights of our own; the price is a paid Apple Developer account for any installation. A Mac differs
in five places of the shared Swift sources and in start mode 6 of the library: the cable counts as a network, the
keys live in the data protection keychain, the system ends the VPN when the computer sleeps, a session has 256 HTTP
streams instead of 64 and neither the guard of the memory nor the soft memory limit of the phone, and the access
service is told `0.1.0-macos`. Both bundles are sandboxed; one binary serves Apple silicon and Intel from macOS 13.0.
The iPhone project is generated byte for byte as before. Linux: the Go tests of what a Mac changes, the whole iPhone suite including the real Xray server, 28 project tests PASS;
the module list of the library is the 41 modules of the iPhone one for both architectures. macOS, `macOS app unsigned
boundary`, Xcode 16.4, SDK 15.5, PASS on `ab1abb6f` (run 51613646755): both targets through the Swift compiler for
both architectures, the Go tests with the socket binding that only a Mac can try, the unsigned build without a Swift
warning, both binaries for both architectures, the twelve self-test groups inside the built application natively and,
through Rosetta, in the Intel half, three screens drawn. `iOS MESH unsigned boundary` PASS on the same commit (run
51613646409). The first macOS run stopped in a shared build step this change had broken, fixed with a test. NOT run anywhere: a signed build, a Mac, the
system VPN, sleep and a change of network, the sandbox and the Keychain group, the signing helper
`clients/macos/development.py`, a gateway of the family, the Friends service. The build cannot be handed out as a
download: Apple allows this packaging for the Mac App Store and development signing only, and a Developer ID download
needs the tunnel as a system extension, a separate task. Gateways, the Friends service, other clients, signing and
published versions are unchanged.
[Report](releases/2026-12-24-macos-app.ru.md) · [Guide](../clients/macos/README.md) · [Licenses](legal/DEPENDENCY_LICENSE_AUDIT.md).

**24 December — REL-WINDOWS0218-20261224: Windows 0.2.18 PUBLIC, signed catalog 14; replaces 0.2.17.**
A tester found MESH slow on Windows: the worker of 0.2.17 was built from the sources of 2 November and had none of the
December delivery, speed and loss fixes. 0.2.18 takes the carrier of Android 132 through its own source pin
`packaging/windows/native-reference.json`; Linux and the gateways are unchanged, the profile stays P0. Windows CI, engine
tests on Windows and the pilots pass; public bytes equal CI bytes. Not measured: MESH speed from Windows on a production
gateway, a real computer. [Cause, checks and rollback](releases/2026-12-24-windows0218-mesh-engine.ru.md).

**24 December — TRANSPORT-SELF-RECOVERY-20261224: AWG/TCP return by themselves after a paid-watch stall, INSTALLED on NL1 and NL2 15:10UTC.**
Source `207ffa4b`, checked `healthy` first, runs every ten seconds without a restart so far; AWG, TCP and paid-watch kept
their processes; configuration, AWG and TCP pass on both NLs afterwards. **It has not met a real failure yet** and was not
provoked on the servers. Alerts to a phone are not configured. Never install it on RU.
The recovery written on 23 December (`deploy/friends/recovery`) was not installed until now; today it would have ended the outage
in well under a minute. Added: it refuses to run on the Russian node (owner decision), its stop limit is 30s instead of 20s
because a stalled unit took 21s today, and a replay of the outage. 32 unit tests pass.
`python -m scripts.check_transport_recovery_systemd` passes on systemd 255 (as NL2) and 259 (as NL1) with stand-in
programs: AWG and TCP come back 7 to 14s after the cause is gone and only after the access watcher is ready. A process
surviving SIGKILL is covered by the unit tests only. A stall longer than about two minutes can use up the three attempts;
the next one follows within ten minutes. Every
planned stop of AWG/TCP needs the hold file. [Guide](operators/vpn-recovery-and-monitoring.ru.md).

**24 December 14:39UTC — OWNER-SUCCESSOR-20261224: SUPERSEDED on 25 December by the successor above; deadline was 25 December 14:29:59UTC.**
Configuration, AWG, TCP and MESH pass on both NLs. **AWG and TCP were down on both NLs 14:32:33–14:36:31UTC:** both
paid-watch processes stalled in the same second, as on 22 December, and AWG/TCP do not return by themselves. Restarted
with the owner's approval; cause not proven, a repeat is possible. First scheduled renewal through the new route
PASS 15:09UTC. [Timeline, checks, open work](releases/2026-12-24-owner-successor-3.md).

**24 December — OWNER DECISIONS for the RU server.**
The stopped RU services stay stopped (`family-connect-friends-awg`, `family-connect-friends-tcp`): these modes are blocked
in Russia. Their failed state is expected, not an incident to repair, and paid reconciliation keeps reporting
`gateway-ru` as unavailable. The sites on that server (`/opt/apps/zololenta`, `/opt/apps/family_connect-site` and their
stopped containers, image and database volume) are needed: never remove them in a cleanup.

**24 December 11:45UTC — ANDROID-STANDING-MEETING-20261224: Android keeps where its MESH servers wait in МТС Линк and goes there when Telemost is closed, SOURCE only.**
After every MESH connection the phone asks the gateway where it waits, keeps the links encrypted for each of the two
servers and hands them to the native library at the next start, which tries Telemost alone for five seconds and then both.
A server that the phone has not met yet is looked for where the other one waits. With Telemost closed and a dead server,
the phone goes on to the other server after about 22 seconds instead of 45. The diagnostics that a person sends tell with
one field whether a meeting was known, tried or used, and hold no links. Screens, versions, servers and the reports to the
server are unchanged; without a meeting named on the gateway nothing changes at all. The connection code of the
application with its real library against two whole gateways and imitated services, on a computer: Telemost closed 5.7
seconds the first time and 0.4 afterwards, a server gone 18, a guest cut off 9 in the same session. Not checked: a phone
and the real service. [What it does, what is needed, limits](releases/2026-12-24-android-standing-meeting.ru.md).

**24 December — RU-CLEANUP-20261224: old downloads, build leftovers and MicroTrader removed from the RU server.**
Disk 84% to 59%. Public links of Android before126 and Windows before0.2.14 and 0.2.15 now answer 404; a checked copy is
on the owner laptop. Running services, databases, keys and recovery records untouched. Keep the APK of every version in
use from beta132 on: the application checks its connection with it. [Record](releases/2026-12-24-ru-server-cleanup.md).

**24 December 10:50UTC — MESH-STANDING-MEETING-20261224: a MESH gateway also waits for its devices in a meeting of МТС Линк, GATEWAY AND DEVICE CORE SOURCE only, switched off.**
The gateway sits as a guest in up to four permanent meetings that its operator names in the file `mesh-meetings`, and tells
the links, inside the protected exchange, to devices that keep them. Such a device begins with Telemost and looks for the
gateway in a meeting as well after five seconds, or at once if Telemost refuses; the way on which the gateway answers first
gets the session, the other one remains for a failure, and both start together for an hour after a meeting has helped. The
session stays in the meeting and outlives its end: both sides come back by themselves. Several devices share a meeting, so
every session is sealed with a key of its own. On local copies: Telemost closed 5 to 7 seconds the first time and 1 to 2
afterwards instead of no connection, back 0.4 to 1.5 seconds after everybody was thrown out and 9 to 11 after the server of
the meeting was gone without a word, 11 to 12 Mbit/s both ways at once on a line of 16. Without the file nothing changes,
and old and new versions work in every pair. No application keeps the links yet, Android is next. The real service is
neither touched nor measured.
[How it works, the operator's file, limits](releases/2026-12-24-mesh-standing-meeting.ru.md).

**24 December 10:25UTC — REL-WINDOWS0217-20261224: Windows 0.2.17 PUBLIC, signed catalog 13.**
Release `windows-v0.2.17`, source `49452178`, public bytes equal CI bytes. Installed clients 0.2.13+ are offered it by
Check for updates. Not checked: a production gateway from Windows, a real computer, the update from an installed 0.2.16.
The invitation page on the RU server offers 0.2.17 since 10:50UTC; public page, CSP and installer verified, 0.2.16 kept.
[Record and rollback](releases/2026-12-23-windows-http-mesh.ru.md#публикация-24-декабря).

**24 December 09:45UTC — MESH-MTS-LINK-20261224: a second conference service for MESH, МТС Линк, LIBRARY + MEASURING PROGRAM only.**
All of MESH rests on Telemost. `carrier/mtslink` enters a permanent meeting of МТС Линк as a guest, without an account, and
carries single sealed packets as the video that guests show each other, over UDP or through one TCP connection past the VPN;
others measured 7 to 14 Mbit/s over TCP in a Russian mobile network that lets only allowed sites through. VK, the other
choice, has closed calls to guests on 2 December. On a local copy of the service with 16 Mbit/s: 14 Mbit/s each way, 13.6
with 1% loss, 11.6 to 13.0 with 5%. `mesh-speed -mts` compares four variants on the real service in four minutes. No
application and no gateway uses any of it yet; versions, servers and the behaviour of MESH are unchanged. The real service
is not touched: the measurement needs a separate free account with a permanent meeting and is up to the owner.
[Why this one, figures, account and measurement](releases/2026-12-24-mesh-mts-link.ru.md).

**24 December 09:20UTC — AUTO-CLOSED-NETWORKS-20261224: Auto on Android finds the working mode sooner and leaves MESH by itself, ANDROID SOURCE only.**
Where only MESH gets through, Auto gave AWG and TCP twelve seconds each at every start and after every loss, and one
short disturbance left a phone in MESH, the slowest mode, until the session ended. Now an empty connection to the address
of TCP tells within seconds whether a silent mode is worth waiting for: AWG has seven seconds without a sign of life, TCP
after a silent knock two and a half, and slow networks keep the full twelve. The phone remembers for twelve hours the
networks where only MESH got through, as hashes made with a number of its own, and begins with MESH there. While MESH
starts there and while any MESH session of Auto works, the real TCP engine asks one DNS question through the server beside
it, at 20 seconds, then after 2, 5 and every 10 minutes; when it is answered, the connection goes back to TCP in a quiet
moment, and a return in vain waits half an hour and longer. Real connection code on a computer with an imitated network:
such a network 37 to 20 seconds the first time and 36 to 6 afterwards, a loss there 39 to 9, only UDP blocked 15 to 9, an
open network as before, and back on TCP 3 to 17 seconds after the network opens instead of not at all. Modes chosen by
hand, screens, reports, servers and versions are unchanged. This makes one exception from the rule of 30 September that a
healthy path is not probed and does not migrate. Not checked on a phone.
[Causes, figures and the changed rule](releases/2026-12-24-auto-closed-networks.ru.md).

**24 December 07:55UTC — MESH-SAME-ROOM-20261224: a restarted MESH gateway goes back to its earlier shared rooms, GATEWAY SOURCE + LOCAL STAND only.**
A phone in a network that lets only allowed sites through cannot ask the settings server where the gateway is and goes
to the shared room it remembers. After every restart, at least one in four hours, nobody was there; the end of kept
settings was clipped to the end of the gateway process as well, so after a scheduled restart such a phone did not even
begin. Now the gateway remembers its last eight shared rooms in `directory.json.rooms` and goes back to each until its
time is over, beside the new room that it opens and publishes as before. A published room lasts for its whole lifetime of
at most four hours, and a service that is away while the gateway starts no longer ends a gateway that has such a room. On
a local copy of Telemost a phone that knows only the earlier room connects in 7.6 seconds after a stop, a kill, three
restarts in a row and a scheduled end; with the code before it does after none of them. Phones of earlier versions gain as
well. Certificates, revocation, access checks, clients, versions and units are unchanged. This lifts two limits of the
records of 11 October. The real service and the servers are not touched; nobody knows yet how long Telemost keeps an empty
room. [Causes, figures, server steps and rollback](releases/2026-12-24-mesh-same-room.ru.md).

**24 December 06:59UTC — MESH-LIMITED-NETWORKS-20261224: MESH on Android no longer depends on the settings server, ANDROID SOURCE only.**
A network that lets only allowed sites through has Telemost but no settings server. There a start waited almost a
minute, a lost session never came back by itself although the phone kept valid settings, and a cut TLS handshake or a
refusal of outdated settings ended the start for good. Now a start with valid kept settings waits three seconds at most
and none while they are fresh; the request goes on meanwhile and its answer has the last word: a refusal ends the start
or the running session, another room moves the start there, newer certificates reach the session. A lost session goes on
through the other Dutch server first, a new one begins with the clearly less busy server unless one was picked by hand,
and any mode that works through a Dutch server renews the MESH settings of both every 20 minutes. Real connection code
on a computer with imitated rooms: a start 51 to 10 seconds, a loss from "not back in six minutes" to 10 seconds, an
ordinary start 8 seconds as before. Signatures, lifetimes, revocation, servers and versions are unchanged. This changes
the rule of 22 October against restoring with kept settings. Not checked on a phone.
[Causes, figures and the changed rules](releases/2026-12-24-mesh-limited-networks.ru.md).

**24 December 06:00UTC — MESH-MANY-PHONES-20261224: the MESH gateway takes many phones at once and no longer loses them with the shared room, GATEWAY SOURCE + LOCAL STAND only.**
The gateway introduced one phone at a time and heard four in the shared room: of twelve that came together four gave
up. A lost connection of that room ended the process with every working session, as on NL1 on 27 November, and after
five failed starts systemd stopped trying. Now eight are introduced at once and the others take the next free place;
the gateway goes back to the lost room or publishes a new one while the phones work on; a phone that changed its network
takes the place of its old session at once instead of waiting for it; and a gateway that stops says so, which a phone
hears in half a second instead of twenty. `-devices` allows more than 32 phones: 64 quiet ones take 251MB. Rooms are
asked for two at a time and again when Yandex is too busy. On a local copy of Telemost twelve phones connect in nine
seconds, and none of the working ones is lost with the shared room. Phones of earlier versions gain as well. Access
checks, lifetimes, clients, versions and units are unchanged. The real service and the servers are not touched; both
gateways still stop together for a scheduled renewal unless its online form is switched on.
[Causes, figures, server steps and rollback](releases/2026-12-24-mesh-many-phones.ru.md).

**24 December 05:36 UTC — IOS-APP-20261224, second step: iPhone application 0.2.0 (4) adds HTTP/2 and HTTP/3, SOURCE_CHECKPOINT; Linux checks including the real pinned Xray server PASS, macOS build and simulator PASS, device NOT_RUN.**
The two HTTP modes of the Windows client are now in the iPhone application beside MESH: VLESS over XHTTP on TLS and
on QUIC, delivered by the same signed per-device activation file, with the mode picker, the device code and the file
import on the main screen. Xray's XHTTP client is linked as a library; the proxy layer above it is new code in
`clients/ios/bridge`. A start is ready only after a DNS answer through the tunnel; HTTP/3 goes on over HTTP/2 when
that file is loaded too. Five transport settings differ from the other clients on purpose, for the 50 MiB of a packet
tunnel, and a guard ends connections that hold data when the heap stays high; its thresholds are estimates. Every
connection of the device has a TLS or QUIC connection of its own, and its end reaches the gateway at once in both
transports: over HTTP/3 the QUIC connection is closed before its socket, because the unmodified server otherwise kept
the connection to the target for 30 seconds (measured). Xray is changed by patch files only; the build refuses sing,
REALITY and juju/ratelimit in the iPhone library, whose module list grows from 31 to 41. Merged into `main` at 05:56
UTC as `13729038` (pull request 64), on top of `9e5b0056`: a MESH start that was cut off is named as a loss of the
network on the iPhone too, and a refusal stays a refusal. Linux on `c63ddd8d`, race detector, `-mod=readonly`: 37
bridge tests three times and 21 HTTP tests PASS; one of them, `TestHTTPThroughTheRealXray`, runs the client against
the unmodified Xray 26.3.27 server built from the pinned sources with the inbound of
`scripts/xhttp_gateway_config.py`, both transports and both modes, and by hand the same scenario passes against Xray
26.6.27 and 26.12.22 servers. macOS, `iOS MESH unsigned boundary`, Xcode 16.4, PASS on the last head of the pull
request, `3ab83359` (run 51519124916): the same Go tests, both unsigned builds without a Swift warning and the twelve
self-test groups in the iPhone 16 simulator; every other check of that head passed too, and the tree of `13729038` is
the tree of that head. On `main` the same check passed on `13729038` (run 51522071254), with the other checks of that
commit. NOT run anywhere: a gateway of the family, a signed build, an iPhone, the system VPN, an operator-issued
activation file, memory of the extension. Gateways, the Friends service, other clients, signing and published
versions are unchanged. One check was red on the head before, `c63ddd8d`: `android`, on a test of
`carrier/familysession` from pull request 65 that fails at random (6 of 900 runs on the code of `main`) and that this
change does not touch; the cause is described in a comment in pull request 64, and the fix is a commit of pull
request 66.
[Report](releases/2026-12-24-ios-http.ru.md) · [Guide](../clients/ios/README.md#http2-and-http3) · [Licenses](legal/DEPENDENCY_LICENSE_AUDIT.md).

**24 December 05:00UTC — MESH-INTERRUPTIONS-20261224: a cut connection is no longer told as a refused access, and MESH connects again by itself, ANDROID + CARRIER SOURCE only.**
A start that lost its connection while the two ends proved who they are ended as "access denied", without the second
server and without another try; at most other steps it was final as well. A working session stayed down when the service
ended the call or when its certificates ran out while the settings server was away. The carrier now tells a cut from a
refusal and keeps its cause; the application repeats a cut start at once through the other server, then after 30 and 60
seconds and five minutes, and restores a session that carried traffic whatever ended it. On a local copy of Telemost 39
starts were cut at 13 moments in three ways: 39 instead of 8 are repeated and none instead of 14 is told as refused. A
refusal stays final: a foreign, revoked or expired certificate, another server, a protocol fault. Every attempt still
asks the settings server for access first, and nothing passes beside the VPN while it waits. The iPhone application
gets the same causes; Windows, Linux, servers, limits and versions are unchanged. Not checked on a phone.
[Record](releases/2026-12-24-mesh-interruptions.ru.md).

**24 December 04:00UTC — MESH-SECOND-SERVER-20261224: a phone goes on to the second Dutch MESH server by itself, ANDROID SOURCE only.**
MESH knew only the chosen server: a silent one was asked three times and then again after five minutes, a full one
(32 phones including the connected ones) refused, and the other server was never tried. Now a server that says nothing
for 15 seconds in the shared room is left, a refusing one at once, and the same start goes on through the other server.
The replaced server is asked second for 30 minutes, a choice by hand forgets that. A refused access, a stop and faults of
the phone still end the attempt. The change of the server is shown on the screen, in the attempt journal and in reports,
which replaces the rule of 2 November that Auto and MESH refuse an explicit server. AWG and TCP keep the chosen
server; Windows, Linux, iPhone, gateways, access checks, deadlines and versions are unchanged. Not checked on a phone.
[Record](releases/2026-12-24-mesh-second-server.ru.md).

**24 December 02:30UTC — MESH-PACKETS-20261224: MESH repeats only the lost packet and finds the speed of the network, SOURCE + LOCAL STAND only, OFF.**
Until now one lost packet repeated a block of fifteen, blocks left in bursts that the service drops, the amount on its
way was fixed, and one download waited for credit every 64 or 128KB. Now each packet is a frame of its own, leaves
evenly paced and is repeated alone, and windows grow up to 1MB within 8MB for the whole phone. On a local copy of
Telemost that lets through 16Mbit/s with a round trip of 150ms, one download makes 6.4 instead of 1.1Mbit/s at 1% loss
and 5.5 at 10%, where the old way breaks off; an outage of eight seconds is survived. The gateway decides: without the
file `mesh-packets` nothing changes, old and new versions work in every pair, and a phone whose first minute fails
returns to the old way for ten minutes. A phone no longer waits up to ten seconds for a silent name server between the
two rooms. The real service is not measured; `mesh-speed` compares six variants in six minutes on a gateway host, one of
them with three rooms at once, which make 30–36 instead of 14Mbit/s on the copy. No version, server or build changed.
[Causes, figures, switch and rollback](releases/2026-12-24-mesh-packets.ru.md).

**24 December 01:50UTC — CI-SHORT-NAMES-20261224: the failover check no longer needs half an hour to print one line, CI only.**
One test was named after its data, a million letters. `docker build` printed that line for up to thirty minutes, while
the tests themselves need twelve, and hid everything after it. The data of a test is now named by size and digest when
it is longer than 200 characters. The same tests run. Application, servers, versions and signing are unchanged.
[Record](releases/2026-12-23-parallel-android-check.ru.md).

**24 December 01:45 UTC — IOS-APP-20261224: iPhone application 0.1.0 (3) with invitation activation and MESH, SOURCE_CHECKPOINT; unsigned Xcode build and simulator checks PASS, device NOT_RUN.**
Employee request: a version of the application for iOS; continue the existing code or rewrite it. Decision: continue.
The tunnel core of the laboratory candidate 0.0.1 (2) is kept (packet bridge, packet tunnel provider, interface
scoping, unsigned CI); its shell is replaced by an application an owner can use: activation by invitation code or
link through the Friends service, a device key created once in the Keychain, a MESH session that fetches and
stores its own access data and dials with `carrier/desktopmesh` (the path of the Linux and Windows worker), stages
and refusal reasons in Russian. iOS ends a tunnel whose start takes over 60 seconds while a MESH start may take 150,
so after 20 seconds the tunnel is configured and reported started with nothing passing until the session is ready.
The laboratory start from hand-made material is removed. HTTP/2 and HTTP/3 are not in this build and are not
offered. Source `7e6217c0`, branch `claude/project-thread-pmlp0y`. Linux: 29 bridge tests three times with the race
detector, the iOS module closure without sing, both Swift targets type-checked against stand-in Apple modules and
the twelve isolated self-test groups against the real Go library PASS. macOS CI PASS on `aed5e93f` (run
51480487512, image macos-15-arm64 20261215.0602.1, Xcode 16.4): 96 Go tests with the race detector including the
Darwin-only socket binding test, unsigned iPhone and simulator builds, linked closure without sing, and all
twelve self-test groups in the iOS 18.5 simulator with no session left open. The first attempt (run 51476743005)
never started: GitHub had no macOS runner. NOT run anywhere: a signed build, an iPhone, the system VPN, the
Friends service, a gateway, Telemost, extension memory. No server, catalog, public file or other client changed.
[Report, checks, limits and what an installation needs](releases/2026-12-24-ios-app.ru.md) · [Build, signing and acceptance](../clients/ios/README.md).

**23 December 23:50UTC — MESH-PRIVACY-20261223: the conference service can no longer read whose call it is, SOURCE + LOCAL STAND only.**
The content of MESH was always inside TLS, but participants were called "Family …", tracks began with
`fc-` and every packet opened with `FCB1` or `FRS1`. Now each participant is «Гость», the names of tracks
are random and everything we send is sealed once more with a key of the room (AES-128-GCM, secrets that
only the two ends know). Shared rooms take both formats, so old and new versions still meet: all four pairs
and three phones at once connect on a local copy of Telemost, and between new versions the copy read nothing
about Family Connect. A new application with an old gateway needs about three seconds more. Still visible:
addresses, time, number of participants, volume and that the video is no picture. Access checks, TLS,
certificates, deadlines, speed and versions are unchanged. Servers first, then the application. Not checked
with the real Telemost or a phone.
[What is visible, compatibility and rollout](releases/2026-12-23-mesh-privacy.ru.md).

**23 December 23:05 UTC — WIN-HTTP-MESH-20261223: Windows 0.2.17 with HTTP/2, HTTP/3 and MESH is PUBLIC since 24 December, signed catalog 13.**
Owner accepted PR 56 (head `18f25d28`) and approved publication to all Windows users on 24 December. Code review found
eight reliability faults in the new modes: six fixed in source, two kept open on purpose (replacing an unreadable
HTTP profile or MESH access cache would drop rollback protection); none is a security fault or changes AWG, TCP or Auto. The
owner paused publication while the employee worked and lifted the pause on 24 December. Release `windows-v0.2.17`: source
`49452178`, Client builds 51529226786, installer SHA256 `c8739751384ab7dc6725be188e760cab5e8fc5155548bd0f6e6e05391e847756`,
public bytes equal CI bytes. The invitation page offers 0.2.17 too.
Follow-up 24 December, source `85227118`: the fix of finding 1 did not retry with the accepted worker, which answers
`UNKNOWN` when a session ends while its routes are being set; that window now retries as `ROUTING_INTERRUPTED`. Fixes 4, 5
and 8 got the tests they lacked: two HTTP/3 steps in the session pilot (return to HTTP/3 after one attempt without
traffic, HTTP/2 after two, country after the fallback) and the MESH cleanup script with replaced cmdlets. Windows CI
PASS: MESH pilot 12/12 (51471970580), TCP pilot with six HTTP steps (51471970375), Client builds (51471970274). Not run
for it: a real gateway, the real worker's own session, a real computer.
Employee request: rework the Windows client, HTTP protocols and MESH first. Exact source `ffd5cb06`, branch
`claude/project-thread-03k9f6`, PR 56. Signed activation version 3 with one protected slot
per user for HTTP/2 and one for HTTP/3, and a fallback from HTTP/3 to HTTP/2. The LocalSystem service runs the
accepted `fc-mesh.exe` (same native sources as Linux) and owns the Windows address, routes, DNS, recovery and
cleanup. The window lists a mode when its profile or the worker is present. Windows CI: XHTTP data through
Wintun for h2 and h3 in both modes and HTTP profile sessions through the service PASS (51452447991); MESH
session pilot through the service 11/11 PASS with a stand-in worker (51452448111); the real worker is built
from the accepted sources, checked against the client's pipes and packaged, and the 0.2.17 installer installs,
reinstalls and uninstalls (51452447969). NOT run: any production gateway from Windows, the real worker's own
tunnel, a person at a real Windows computer, sleep and network change. At that checkpoint 0.2.17 existed as source and as a CI
artifact only: unsigned, installed nowhere, not public. Public Windows stays 0.2.16; `updates/windows.json`
and the invitation page are unchanged. Two findings are recorded and not fixed here: the accepted MESH worker
exits instead of reporting a refused dial, and a process's own .NET interface list keeps a removed adapter.
[Report, checks, limits and rollback](releases/2026-12-23-windows-http-mesh.ru.md) · [MESH on Windows](windows-mesh.ru.md).

**24 December 00:05UTC — PARALLEL-ANDROID-CHECK-20261223: the Android check runs on six emulators at the same time, CI only.**
One job used to build and then start Android 15, 8.1, 9 and 12 one after another, 50 to 55 minutes in all.
Now `android` builds once, six emulators test that build side by side, and `android-release` hands out
`FamilyConnect-Android-restricted-arm64` only when all six have passed. No check is removed or weaker, and
signing takes the same artifact by the same name. The storage fixture now waits until its emulator is really
offline, and the panel test knows the paid release129, which had kept `Control panel` red on main.
Application, servers, versions and signing are unchanged.
[Jobs, first run and rollback](releases/2026-12-23-parallel-android-check.ru.md).

**23 December 22:45UTC — AUTO-WAITING-DNS-20261223: no more 5 to 10 seconds without DNS after Auto or MESH connects, SOURCE + EMULATOR only.**
Android sends a DNS question to the server that the VPN names at that moment and repeats a lost one
only after five seconds. The blocking interface of Auto and MESH had no DNS behind it, and the AWG
engine and Xray dropped the packets that they read while still starting. Now the first blocking
interface names no DNS server, questions asked during a wait stay in memory for up to ten seconds
until the first checked tunnel answers them (before Android 12 only those for an IPv4 address), MESH works
in the blocking interface itself, and both libraries read the phone only when they can send. Emulators
of Android 8.1 to 15, 80 starts each before and after: applications still waited over a second after the tunnel worked in 77 and in 4 starts of Auto
with AWG, in 79 and 5 with TCP, in 80 and 2 of the MESH interface (another tunnel behind it, no Telemost).
Auto also took a working TCP tunnel on Android 15 for unfinished for three seconds in 9 of 20 starts,
because the first question of its own check was lost; the check now repeats it (none over 0.8 seconds).
In TCP a UDP packet in the moment its flow ends can no longer end the application ("send on closed
channel"). A replaced interface stays open until the next replacement: Android 10 took a third one for the
first by its name and sent all traffic past the VPN (found by the emulator tests, never in a build).
Traffic is blocked from the same moment as before; names of the first fraction of a second
use the ordinary DNS, except on Android 9. Access checks, encryption, servers and versions are
unchanged. All versions up to 132 behave the old way. Not checked on a phone.
[Causes, figures and phone check](releases/2026-12-23-auto-waiting-dns.ru.md).

**23 December21:55UTC — PANEL-ANALYTICS-20261223: INSTALLED on the owner laptop only.**
The local panel gained live connections, regional/network analytics and the look of the Android application; a new read-only
90-second timer counts TCP/MESH and city totals. Source e07569e1, console image1cf6da9f; only the console
container was replaced, the previous one is kept stopped. Addresses are not stored; city totals are kept
180 days without a device link (owner decision). Full suite331 pass,3 failures identical on the old image.
No city rows yet: nobody used AWG or TCP during the check. Paused HA-02 pins the old console image and
needs rebinding before it resumes.
[Record and rollback](releases/2026-12-23-panel-analytics.md).

**23 December23:33UTC — OWNER-SUPPORT-RESUME-20261223: COMPLETE; laptop support is running.**
Down since the8 December reboot. The fixed tool (50d9c391, branch `fix/support-resume-empty-markers`) started it as
`ha02-forward-20261224-boot02`; the independent observer accepts it and notifications finish successfully. All2506
earlier markers, including85 empty ones, are unchanged. NL1 mailbox was not restarted this time. **Each laptop reboot
still needs a new linked resume.** Message delivery not tested; the mailbox TasksMax=64 refusals and marker growth stay open.
[Attempts, fix and result](releases/2026-12-23-owner-support-boot-resume.md).

**23 December20:37UTC — REL-ANDROID132-20261223: TEST_LINK_PUBLIC20:41UTC; not advertised.**
Version0.1.18-beta132/code132, exact source35a77230: main52b135de (PR50,51,53) plus PR54 head c7fe06a0,
which the employee merged into main as716c388d. Client builds51409371511 PASS, as are the other
workflows. Downloaded ARM64 APK matches its CI receipt; signed locally by the existing67a90d1b signer,
payload unchanged. APK SHA205950630e1a9dd0cbee6ea5b17d4f597a0d925dd516dacd67cfa80122c53716,50568707bytes.
Owner approved installation and a link for outside testers. Installed over129 on the owner Redmi Note9 Pro
(Android12): installed bytes match, first-install date kept; no connection test yet. Direct download works;
invitations and catalog10 still offer129; no paid descriptor. RU nginx has three added download routes.
[Candidate, review and next steps](releases/2026-12-23-android132-candidate.md).

**23 December 18:45UTC — AWG-START-SLEEP-20261223: three AWG faults of the Android application fixed, SOURCE + EMULATOR only.**
The first handshake left before `VpnService.protect` and was lost in the application's own tunnel
(37 of240 starts, five seconds each); now the native start protects its sockets before the first
packet (1 of1464 lost). Connections of the ordinary address were dropped in silence by the AWG
server, so Android's DNS over TLS hung for10 to over150 seconds (7 of652 manual starts); now they
are refused at once (0 of492). The Go clock stood still while the phone slept, so AWG trusted an
expired key and nothing loaded for15 seconds; AWG and TCP now use CLOCK_BOOTTIME (0.04 seconds
in a virtual machine that really sleeps). This explains the red `independentUidsUseRealBuildersAndTraffic`
on Android12. Access checks, encryption, key lifetime, servers and versions are unchanged. All
versions up to131 have the faults. Not checked on a phone. DNS asked in the first moment of Auto
is AUTO-WAITING-DNS-20261223. [Causes, figures and phone check](releases/2026-12-23-awg-start-and-sleep.ru.md).

**23 December20:18UTC — OWNER-SUCCESSOR-20261223-2: INSTALLED; new deadline24December20:09:59UTC.**
Finite successor `recovery-20261223-201157-fc401d75` replaces the route expiring24December13:49:59UTC;
four consumers rebound and own timers restored20:14UTC. Configuration, AWG and TCP pass on both NLs,
MESH passes on NL1. **MESH NL2 first check failed: HTTPS0/4, acknowledgements up to16.7s.** One
declared window then passed18/18, slowest4.482s; NL2 intermittency stays OPEN. The first scheduled
renewal through the new route passed at22:38UTC. Still laptop-dependent, at most24hours: another
successor or a permanent custody decision is needed. No phone or Russian-network result.
[Timeline, checks and recovery](releases/2026-12-23-owner-successor-2.md).

**23 December14:23UTC — OWNER-SUCCESSOR-20261223: SUPERSEDED at20:14UTC by the successor above; deadline was24December13:49:59UTC.**
Finite successor `recovery-20261223-135827-d7e9c1eb` replaces the route expiring today20:09:59UTC;
four consumers rebound, own timers restored, ordinary scheduled renewal through it succeeded
14:21:50–14:22:59 (CRL27658, leaf expiry18:22:19UTC). Configuration, AWG and TCP pass on both NLs,
MESH passes on NL1. **MESH NL2 first check failed: DNS2/3, one query over5s.** One separately declared
window then passed18/18, slowest7.331s of the8s limit; NL2 intermittency stays OPEN.
Still laptop-dependent and at most24hours: another successor or a permanent custody decision is needed
before the new deadline. No phone or Russian-network result.
[Timeline, checks and recovery](releases/2026-12-23-owner-successor.md).

**23 December14:07UTC — REL-ANDROID131-20261223: SOURCE_CANDIDATE; not built, signed or public.**
Version0.1.18-beta131/code131 on merged PR52 (main5f7f40ab, its CI passed): the AWG/TCP settings
request that never left the phone in129/130 is fixed; all130 changes are included. The review found
no path back to the old lock wait and no weakened TLS/device/signature/denial check.48 contract tests
pass; the exact-source Android CI is required next. Candidate130 is superseded and should not be
signed. Public/invitation129 and catalog10 unchanged; no phone result.
[Candidate, review and next steps](releases/2026-12-23-android131-candidate.md).

**23 December 12:40UTC — MESH-SEED-DIAGNOSTICS-20261223: the phone records who was in the MESH bootstrap room, SOURCE only.**
A phone with130 joined the seed room of nl-amsterdam-1 four times on23 December,09:51-10:10UTC,
and got no answer. Its export held only `SEED_ADMISSION`/`DEADLINE`, which looks the same for an
absent, a busy and a silent gateway. `restricted_startup.seed_room` now counts requests, other
devices, gateway messages for them and video tracks of other participants, and names the case:
ABSENT, BUSY, SILENT, ANSWERED or UNKNOWN. No room address, key or device identifier is recorded.
Admission, timeouts, retries and the exchange with the gateway are unchanged. Go tests of the
changed packages and the Android start-record tests pass. Not run on live Telemost or a phone;
the cause of the four failures remains unproven. Needs an application build; no server, catalog
or version change. [Fields, meaning and limits](releases/2026-12-23-mesh-seed-diagnostics.ru.md).

**23 December12:09UTC — MESH-BOOT-RECOVERY-20261223: RECOVERED / BOTH_NL_BOUNDED_DATA_PASS.**
Both MESH units were disabled at boot; accepted units are now enabled and active.
Qualified canonical frame build3730ca99/source8216779f is installed on NL2 and NL1,
with independent actual-executable/config/current-material checks and zero restarts.
Each old-client/new-gateway canary passes auth,HTTPS4/4,DNS3/3,expected egress and
18/18 same-session continuation at unchanged8s deadlines (NL1 max7.032s,NL2 max4.596s).
Fresh12:07 panel imports show both MESH services active. RU timers restored; ordinary
renewal/directory-sync cycles succeed; paid129 HTTP archive and NL paid-watch preserved.
Selected availability recovery is complete. First failures remain recorded; sustained
latency, concurrent long-download, actual reboot and owner-deferred phone gates remain
unaccepted. Public Android129/catalog10 unchanged; no queued task starts automatically.
[Installed bindings, evidence and rollback](releases/2026-12-23-mesh-boot-recovery.md#nl1-promotion-and-final-readback).

**23 December12:02UTC — MESH-BOOT-RECOVERY-20261223: NL2_FRAME_CANARY_PASS; NL1 promotion pending.**
Source8216779f pushed/remote verified; committed300-member materialization and second
host build reproduce candidate3730ca99. Guarded NL2 transition completed11:58:29UTC,
PID56139/invocation4a18855a2a534cebb551025133607878, enabled/zero restarts; profile,
provider and ordinary services preserved. Own RU timer pause restored11:58:38UTC.
Independent runtime and full strict current verification pass with the explicit new
node-config pin. Old-client canary11:59:53–12:01:42 passes auth,HTTPS4/4,DNS3/3,NL2
egress and18/18 same-session continuation at unchanged8s deadlines. First pre-change
failure retained; this is bounded live acceptance, not long-term/phone stability.
Next selected step: same guarded NL1 delivery and both-node final readback.
[Live canary and rollback](releases/2026-12-23-mesh-boot-recovery.md#nl2-live-canary).

**23 December11:53UTC — MESH-BOOT-RECOVERY-20261223: canonical frame candidate prepared, NOT_DEPLOYED.**
Accepted297-member gateway capsule verified; exact70e6c0fc reproduced with retained
Go1.26.1/host compiler. Only three media sender files receive the merged6f443f07 fix,
preserving canonical queue observation and all other gateway sources. Candidate3730ca99;
157 media race checks,12 mixed old/new Pion checks,25 canonical reader checks and fresh
ProductStore admission pass;11 projection safety checks pass. An isolated broker lease
fixture failed once with stream_limit; both fixed10-run controls pass, so failure retained,
not relabeled a whole-suite PASS. No live candidate/latency result. Next: qualified
canonical binding transition and NL2 canary with owned rollback, then actual data gate.
Both production gateways still run70e6c0fc with boot enablement restored; NL2 data remains open.
[Candidate provenance and retained failures](releases/2026-12-23-mesh-boot-recovery.md#canonical-frame-candidate).

**23 December 11:50 UTC — REL-ANDROID130-20261223: SIGNED_NOT_PUBLIC; phone acceptance FAILED, do not publish.**
Signed 08:01 UTC from the exact CI payload 3d892af9 (source 3ab77fc8, Client builds 51210915134) with the
existing vault key 67a90d1b; the password was entered only in the local dialog, the key stayed on that
computer. Signed APK 50523647 bytes, SHA 25370a358ee6f4af27c4ee8d16fdeb487dac66013363d97474b5859c9a76c4cd;
one signer, schemes v2/v3, separate apksigner verification PASS.
Installed over the previous version on one API 33 phone, history kept. Four MESH attempts to NL1 at
09:51–10:10 UTC got no server reply; cause open. They precede the 10:37 UTC reboots below, so that outage
does not explain them. Two AWG attempts on cached settings got no reply either; cause open. Separate app
bug in both 129 and 130: the AWG/TCP settings request waits for a lock held by the connection attempt
itself and never leaves the phone; correction in PR52.
HTTP/2 and HTTP/3 are in main but not in 130. Superseded by 131 above; 130 was already signed when that entry
was written. Public/invitation 129 and catalog 10 unchanged.
[Candidate, signature and phone result](releases/2026-12-23-android130-candidate.md).

**23 December11:35UTC — MESH-BOOT-RECOVERY-20261223: BOOT_FIXED / NL2_DATA_GATE_FAILED.**
Owner reported MESH down in the admin panel. Both NL hosts rebooted10:37:54/58UTC;
their accepted MESH units were disabled and had never started in this boot.
Current material/source/activation conditions verified; unchanged services started
11:31:45/11:31:57UTC and boot enablement independently read back. Fresh directories,
strict three-node current verification and normal panel imports pass. Both public
readiness deliveries200; NL1 authenticated DNS3/3, HTTPS4/4 and expected egress pass.
NL2 authenticates but HTTPS3/4 fails; DNS/egress are not reached. This first failure
is retained and being attributed; active panel status does not close the data gate.
Public Android129/catalog10 unchanged, phone tests still deferred. No reboot test,
RU transport repair or sustained MESH stability acceptance.
[Recovery, evidence and remaining work](releases/2026-12-23-mesh-boot-recovery.md).

**23 December 11:35UTC — SETTINGS-THROUGH-VPN-20261223: AWG/TCP settings request that never left the phone (129,130), SOURCE + SIMULATED_ANDROID only.**
Since `d0473e20` the settings are requested on their own thread, which needs
`ControlJournal.OWNER` for its first step, while the connection attempt holds that lock and waits
for the answer. Both wait until the3s limit and nothing is sent. In published129 and candidate130
AWG and TCP therefore cannot start on a node without a saved copy in any network, and a saved
copy is renewed only after a successful connection. The journal of one phone with129 and130
shows10 of10 requests ending at 3000-3001ms without an HTTP status, while the same server
answered MESH directly on the same network36s after such a start; a test reproduces it. The saved
settings now have their own lock, the first settings may take10s instead of3s, and a failed
refresh no longer hides the real reason of a start from the saved copy. The same change renews
the settings of the selected node inside a running VPN when they are absent, unusable or older
than24 hours, for networks where the settings server is out of reach. TLS, device proof,
signature, node, sequence and denial rules are unchanged. 75 adapter/JVM, 547 Android unit and48
contract tests pass; the real service passes14 scenarios on simulated Android15. No phone or real
settings server result; no server, catalog, APK, version or publication change. It does not help
where the AWG or TCP traffic itself is blocked.
[Behaviour, checks, limits and field check](releases/2026-12-23-settings-through-vpn.ru.md).

**23 December 07:55UTC — MESH-SPEED-20261223: MESH sender throughput and receive under packet loss, SOURCE + SFU_MODEL_BENCH only.**
Employee request: maximum MESH acceleration. Three sender changes and one receive change; wire
format, windows, timeouts and P0/P1 profiles are unchanged and an updated end interoperates with an
old one.
`tcpforward` sends whole DATA frames instead of cutting them to leftover credit, reads one frame at
a time, and lets DATA frames of at most half a frame leave ahead of bulk within one frame per bulk
frame. `reliablestream` bounds payload bytes in flight by the measured delivery rate over the
shortest recent round trip plus `Config.FlightSlack` (250ms, zero disables), never below the
initial4 blocks and only once a loaded path has been measured. Telemost model, main → change, two
alternating runs each: one4MiB download P0 1.64–1.67 → 1.99–2.08Mbit/s, P1 3.04–3.10 → 3.15–3.23;
4MiB upload P0 1.50–1.66 → 1.94–1.95; four downloads at once on the slow path: new HTTPS request
3.9–5.4s → 2.5–2.6s, discarded packets 52–650 → 0–67; unloaded requests and the8s continuity
check unchanged. Receive (`carrier/telemost`): a frame whose packets have all arrived is handed
over at once even when earlier packets are missing; the missing packet is still awaited for750ms
and completes its own message, and ReliableStream restores block order. Loaded sessions with0.3%
packet loss, median new request: main 2.4–2.6s, sender changes alone 2.2s, receive change alone
1.1–1.2s, both 1.0–1.1s. With0.3% of packets0.45s late main closes26 of96 sessions in45s
(`RECEIVE_QUEUE_FULL`) and none close with either change. Under loss the full gain needs both ends
updated. No live Telemost, phone, gateway, APK, catalog or publication change. Downloads are sent
by the gateway and need a gateway build under the owner's process.
[Sender: cause, bench, checks and live acceptance](releases/2026-12-23-mesh-speed.ru.md).
[Receive under packet loss](releases/2026-12-23-mesh-packet-loss.ru.md).

**23 December 01:33UTC — REL-ANDROID130-20261223: BUILT_UNSIGNED; not signed, not public.**
Version0.1.18-beta130/code130 selected on top of merged PR46 (main1d6d662c): MESH frame delivery,
frozen-transfer detection and network-change recovery. The employee invited below accepted write
access and requested a signed APK. Public/invitation129 and catalog10 unchanged; the server part
of PR46 is source only, NOT_DEPLOYED. XHTTP loopback on1d6d662c failed on an older test race,
corrected here without weakening its reset check. Exact source3ab77fc8, Client builds51210915134
Android PASS; unsigned50503248bytes, SHA3d892af9da4ace1552ac72a683a93f277621845926b380310d345cea236f3ccc.
Linux control and phase0 failed there on one server test that still expected403 instead of the new
400 stale-proof; the expectation is corrected after the build commit. Remaining: local vault signing,
phone acceptance; paid descriptor and publication are separate.
[Candidate, limits and next steps](releases/2026-12-23-android130-candidate.md).

**23 December00:40UTC — HTTP2-HTTP3-20261223: HTTP/2 stream and HTTP/3 QUIC tunnel profiles, SOURCE + LOCAL_LOOPBACK_PASS.**
Employee request: HTTP/2 over TLS and HTTP/3 over QUIC for the VPN. New strict profile types
`vless-xhttp-h2-v1` and `vless-xhttp-h3-v1` (modes stream-one/packet-up) in Linux Python and
Android Java/Go, a core-terminated TLS1.3 edge renderer for TCP h2 + UDP h3, and a session-owned
protected UDP socket restricted to the profile endpoint and replaced on network change. Existing
`vless-xhttp-tls-v1`/REALITY contracts are unchanged; Windows activation refuses the new types.
Pinned-Xray loopback acceptance passes for all5 variants ×5 cases plus network-change recovery
through the real Android bridge host driver;100 Python,11 Java profile and12 Go race tests pass.
Not in public129: no server, catalog, APK, publication or device change; no phone or real-network
result. The Linux system reference is advanced only for the changed desktop profile parser; the
accepted native closure is unchanged. [Contract, evidence and remaining work](xhttp-implementation.ru.md).

**23 December00:04UTC — GITHUB-WRITE-HANDOVER-20261223: INVITED_AWAITING_ACCEPTANCE.**
Owner-selected employee invited to the main repository with write; pending invitation
independently read back. Direct push without mandatory PR/review replaces the earlier
fork recommendation. Acceptance/effective write and Windows onboarding remain pending.
[Access result and Windows instructions](releases/2026-12-23-github-write-access.md).

**23 December 00:02UTC — REL-ANDROID129-20261223: PUBLIC129 / optional catalog10.**
Exact source2e802782c1d28f8eaf93d89799933a3eca491af1, Client builds51193785055 Android PASS; downloaded ARM64/API27+
artifact verified and signed by the existing67a90d1b signer. APK SHA44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2,
50515459bytes. Immutable APK/full-source/audio publicly verified; both invitation paths,
legacy descriptor and signed optional sequence10 agree. Exact paid129 compatibility loaded
in HTTP/operator/reconciler/separate collector, old descriptors retained, both local pins
updated and normal monitor resumed. Public126 artifacts remain immutable. Owner phone
remains126; no129 install, physical preservation, Russian-field or speed acceptance.
Those checks are DEFERRED_BY_OWNER. RU degradation and NL2 MESH intermittency remain open.
No automatic continuation into VR-2/server tuning or phone actions.
[Release, recovery boundaries and remaining checks](releases/2026-12-23-android129-publication.md).

**22 December 23:56UTC — REL-ANDROID129-20261223: SIGNED_NOT_PUBLIC; exact paid descriptor prepared.**
Source2e802782/Android CI51193785055 passed; downloaded unsigned ARM64 payload/provenance,
package/API27+/16KiB alignment verified. Signed129 uses the existing67a90d1b signer;
APK SHA44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2,50515459bytes. Exact descriptor added with all old releases retained;
focused compatibility evidence recorded in the publication report. Runtime paid loading,
public HTTPS assets/catalog10/invitations still pending. Phone remains126 and all further
physical/field/performance tests remain DEFERRED_BY_OWNER.
[Delivery record](releases/2026-12-23-android129-publication.md).

**22 December23:15UTC / 23 December local — owner selected publication129 before further phone tests.**
Owner: «хватит проверок. публикуй новую версию. потом протестируем все это». Physical UI,
underlay and performance checks stopped; their unfinished results remain DEFERRED, not PASS.
Current task is REL-ANDROID129-20261223: prepare signed immutable129 APK/source/audio,
exact paid compatibility, optional increasing Android catalog and invitation delivery.
Source2e802782c1d28f8eaf93d89799933a3eca491af1 pushed/remote verified; fresh Client builds
51193785055 is building native payload. No accepted129 APK or signature yet. Public126/
catalog9 and installed126 remain unchanged. No further phone actions are required now.
[Publication preparation and deferred acceptance](releases/2026-12-23-android129-publication.md).

**22 December23:06UTC — VR-1 journal write-failure correction; fresh runtime gate required.**
An initial diagnostic write failure could return an empty attempt ID and detach subsequent
events. The ID now survives in memory; failed legacy-ring persistence does not prevent the
attempt-journal write. Android filesystem regression covers AWG/TCP/Auto/MESH, first cause,
later events and persistence after storage recovers.86 Python/523 Android unit checks pass;
app/instrumentation compile and lint pass, new device runtime case not yet run. Earlier129
CI51187722995 passed API35 and entered API27; it cannot qualify this additional source fix.
Read-only paid-layer inventory matches current source in actual HTTP/operator/reconciler.
Recent normal cycles apply both NLs but report gateway-ru unavailable; no forced cycle or
policy change. Phone canonical prestate saved; fresh phone authorization/full UI comparison,
129 artifact/signing/install, physical baseline and MESH intermittency remain OPEN.
[Correction, exact evidence and remaining work](releases/2026-12-22-vpn-reliability.md).

**22 December22:54UTC — physical Android connected; exact published126 verified;129 runtime gate pending.**
One authorized physical USB Android12/API31 is available. Installed126 APK SHA4f288cbb and
accepted signer67a90d1b match the published artifact; no installation/reset/key export.
Fresh read-only public UI captures cover home/settings/contact-list/subscription, not full
history/database or complete identity-preservation acceptance. A single verified navigation
tap is denied by MIUI INJECT_EVENTS; further input attempts stopped, owner decision pending.
Temporary in-app USB support is disabled; consent/settings unchanged. Current129 source
91a8af34 CI Python tests and readiness wire pass; full Android runtime/failover still run.
Independent22:41 strict/consumer/pin and recovered NL process checks pass. Bounded prior
watchdog evidence shows simultaneous30.66–31.78s progress gaps without real/monotonic jump;
cause remains unproven, no recovery-policy change. MESH intermittency and baseline stay OPEN.
[Phone prestate, timing evidence and remaining gates](releases/2026-12-22-vpn-reliability.md).

**22 December22:39UTC — VR-1: physical baseline tooling prepared; phone owner agreed, measurements NOT_RUN.**
Android129 checkpoint91a8af34 pushed/remote verified; fresh Client builds51187722995 is
running. Owner will connect a physical Android by USB; last ADB inventory contained0 devices.
The new offline helper prepares70 rotated trials/14 conditions and reports all outcomes,
sample counts, medians/p05/p95 without converting missing values to zero or hiding failures.
17 parser/statistics/private-output tests pass. Generated blank matrix reports INCOMPLETE;
no fabricated baseline, speed gain, phone installation or Russian-network acceptance.
[Bilingual measurement procedure](vpn-baseline-2026-12-22.md).

**22 December22:34UTC — VPN-RELIABILITY-20261222: Android129 SOURCE_CANDIDATE; full runtime gate remains OPEN.**
Version0.1.18-beta129/code129 now selected in Gradle; public/installed/invitation126 unchanged.
No129 APK, checksum, signing or distribution yet. Server new/legacy diagnostics acceptance
is installed. Previous c9f7f7d2 native/build/unit checks pass, but API35 runtime fails the
new dialog test: AlertDialog posts its click listener, while the assertion ran synchronously.
The test now waits for the main queue and retains explicit-click/first-cause/RU/EN checks;
instrumentation compile and26 release-contract tests pass. Fresh complete CI remains required.
One distinct correlated NL2 MESH diagnostic session22:28:50–22:30:54 passes initial traffic
and18/18 continuation checks; exact-tag server records show no DNS/open/admission errors.
The earlier2/4 failure has no retained session tag and remains unresolved; no repair or
unconditional stability PASS is inferred. Checkpoint2dd59429 pushed/remote verified.
[Candidate provenance, failed gate and remaining work](releases/2026-12-22-vpn-reliability.md).

**22 December22:26UTC — VPN-RELIABILITY-20261222: AWG/TCP restored; compatible diagnostic receiver installed; MESH NL2 gate FAILED.**
Checked coordinated recovery completed22:14:35 NL1/22:15:43 NL2 with existing enforcement,
unit sources, timeouts, keys and databases preserved. Both signed configuration APIs200,
both AWG fresh-handshake/DNS/HTTPS/egress and both TCP HTTPS/egress checks pass. MESH NL1
passes; NL2 authenticates but only2/4 HTTPS streams pass. Its DNS/egress stages were not
reached, so no DNS failure is inferred. No retry-until-PASS or MESH restart performed.
Diagnostic candidatecc04e4d5 returned22:21:05 with exact old archive retained; independent
readback, new129/legacy126 report200/replay403, both configuration APIs200 and ordinary
monitor imports pass. One premature legacy canary hit the existing rate limit; retained,
then distinct canary after the required interval passed. Strict22:25 current27652 material,
actual consumer bindings, both recovered NL invocations/68+16 peers and43 local pins pass.
Corrected c9f7f7d2 readiness wire CI passes; full Android runtime CI remains in progress.
Android129 still not built/signed/installed/distributed; public126 unchanged. Next: attribute
the retained NL2 MESH failure and complete Android/native/physical gates.
[Current evidence and recovery paths](releases/2026-12-22-vpn-reliability.md).

**22 December22:13UTC — VPN-RELIABILITY-20261222: new HTTP validator ROLLED_BACK; separate NL watchdog outage confirmed, recovery underway.**
Post-install configuration503 on both NLs stopped traffic checks. HTTP rolled back22:09:49
to exact58c5fde9; PID3035949/zero restarts, owned drop-in removed, historical markers retained.
Old126 diagnostics200/replay403 passes; both configuration APIs still503 after rollback.
Fresh NL evidence shows AWG/TCP stopped21:01UTC, before HTTP work; both watchdog12s failures
are recorded and watchers are in restart loops. Cause of simultaneous watchdog stall remains
unproven; rollback did not fix that dependency outage. Preflight checks exact accepted node/
gateway bytes, unit/dependency sources, DB quick-check and68/16 peers. Distinct coordinated
recovery of existing watcher/AWG/TCP is underway, with deny checks and all policies intact.
No transport traffic PASS, full Android CI or129 release claimed. c9f7f7d2 pushed/verified.
[Failures, rollback and recovery](releases/2026-12-22-vpn-reliability.md).

**22 December22:08UTC — VPN-RELIABILITY-20261222: compatible diagnostic validator INSTALLED; live new-report/replay check passes.**
HTTP-only transition22:07:17 uses separate archivecc04e4d5, exact prior58c5fde9 preserved;
normal drain completed cleanly and old uncertainty markers remain. Independent22:08:05
loaded-argv/archive readback matches; public existing-lab-identity report129 accepted200,
replay403, no phone identity/version change. Initial historical-marker and active-writer
admissions refused before effects and remain recorded. Post-transition all-six short
traffic checks and ordinary monitor readback in progress.802bf262 hosted Android/control
wire failed because DataTransferProbe was absent from the control-tests source list;
fixed source list plus mandatory data tests now pass225 control-project tests/goldenClasspath.
Linux/Windows/Windows compatibility and paid release compatibility passed. Full corrected
Android CI remains required; Android129 not built/signed/installed/distributed.
[Installed boundary and pending checks](releases/2026-12-22-vpn-reliability.md).

**22 December22:04UTC — diagnostics install admission refused before effects; prior HTTP remains active.**
Historical pending markers retained; bounded read confirms old PID/archive and no install/
drain. Exact runtime60 tests plus real HTTP prove graceful thread drain preserves these
markers while full capture remains refused. Distinct bounded HTTP transition remains;
no deletion/replay or production policy change.845e064a pushed/remote verified.

**22 December21:59UTC — VPN-RELIABILITY-20261222: genuine scheduled renewal observed; diagnostic server candidate qualified, NOT_DEPLOYED.**
Strict21:56:20 verifies new operation scheduled-1797976275-8ee6fd1426a0c67b,
CRL27652/leaf expiry23December01:51:43UTC through the successor route. No forced issuance;
post-renewal traffic remains to check. Exact serving HTTP archive58c5fde9 inspected;
candidatecc04e4d5 changes only diagnostics validator and preserves installed capture-gated
retention/drain behavior absent from main.65 source/overlay checks,60 exact-runtime tests,
real loopback HTTP old/new report acceptance, replay403/capture503 and retention join pass.
Both monitor sources pin a separate unchanged legacy archive; do not blindly repoint them.
Data checkpoint802bf262 pushed/remote verified. Next: bounded HTTP installation/readback
with checked rollback, both-node post-renewal traffic, full Android CI and physical gates.
Android129 still not built, signed, installed or distributed.
[Candidate provenance and boundaries](releases/2026-12-22-vpn-reliability.md).

**22 December21:51UTC — VPN-RELIABILITY-20261222: bounded DATA measurement implemented; source-only.**
After readiness, one session-owned64KiB HTTPS measurement uses only the exact VPN Network;
15s deadline/cancellation closes its socket, no default-route retry or status/mode change.
Fixed outcome/byte fields and RU/EN rendering distinguish unavailable resource/route from
partial transfer; excluded own UID is explicitly skipped pending native support.53 adapter/
JVM,523 Android unit and143 Python checks pass; debug app/instrumentation compile/lint pass.
Initial Cloudflare resource403 retained; selected httpbin resource200/exact65536bytes on
local network, not VPN/device acceptance. Server contract still NOT_DEPLOYED. Full native/
runtime CI, two-origin stall policy, excluded-UID measurement and physical gates remain.
b3d610b9 pushed/remote verified; hosted wire/paid compatibility and Linux/Windows build
jobs passed, Android native job in progress. Strict21:48:12 still prior current generation;
genuine scheduled issuance pending. Android129 not built/distributed.
[Evidence and limits](releases/2026-12-22-vpn-reliability.md).

**22 December21:40UTC — VPN-RELIABILITY-20261222: termination origin implemented; source-only.**
Journal distinguishes USER/SYSTEM/SERVICE/ACCESS/UNKNOWN without overwriting first cause;
manual/Auto cancellation, OS teardown and denial keep the owning attempt. Optional strict
server field and RU/EN rendering implemented.44 adapter/JVM,514 Android unit and128 Python
checks pass, debug app/instrumentation compile/lint pass.18aad534 pushed/remote verified;
its hosted readiness wire contract passed, full Android native CI was in progress.
Read-only21:37 strict material still COMMITTED_CLEANED_CURRENT, expiry23:06:41UTC;
new scheduled operation not yet observed. DATA probe/server compatible installation and
physical/full-CI gates remain. Android129 not built, current distribution unchanged.
[Progress and desktop cache review](releases/2026-12-22-vpn-reliability.md).

**22 December21:35UTC — VPN-RELIABILITY-20261222: selected MESH stages and measured normal readiness journal checkpoint.**
Selected MESH fetch trace is copied with its result, never read from a later shared fetch;
source/HTTP, verification/save timing, native start/handshake and DNS transitions enter the
same attempt. Cache observer failure cannot alter import acceptance. Normal handshake and
DNS durations are independently observed, TCP acceptance still requires fresh DNS, and
cancellation/deadline are rechecked after diagnostic callbacks. A challenge200 no longer
masks missing configuration HTTP response.43 adapter/readiness/journal,513 Android JVM and
120 Python tests pass; debug app/instrumentation compile/lint pass. Native TCP86ac48e2 pushed
and remote verified. DATA64KiB probe, termination actor detail, compatible server install,
full platform/runtime CI, physical baseline and field gates remain;129 not built/distributed.
Genuine scheduled OWNER renewal remains pending. [Record](releases/2026-12-22-vpn-reliability.md).

**22 December21:26UTC — VPN-RELIABILITY-20261222: session-bound TCP causes implemented; native Android gate OPEN.**
Native bridge retains fixed timeout/reset/refused/TLS codes from its own socket and exposes
only the exact current handle. Pinned Xray patch reports existing handshake failures without
changing verification/retries/returned errors; late closed-session errors are ignored. Java,
RU/EN and strict server schema map the codes. Mandatory builder now runs host race checks;
patch hash and packaged MPL patch are checked.8 host Go race tests pass (real timeout/reset/
refused socket and untrusted TLS refusal),40 adapter/JVM,510 Android unit and89 Python pass;
Java/instrumentation compile/lint pass. Full JNI/ABI/runtime CI and affected phone remain.
Journal2505762d pushed/remote verified; CI51172747431 control/cache passed, full run pending.
Server contract remains NOT_DEPLOYED; Android129 not built or distributed. Next: exact stage
timing/MESH journal completeness and compatible diagnostic server installation/readback.
[Evidence and remaining gates](releases/2026-12-22-vpn-reliability.md).

**22 December21:19UTC — VPN-RELIABILITY-20261222: bounded attempt journal and RU/EN diagnostics source checkpoint.**
All service connection attempts now receive an ID before configuration; local history keeps
20 attempts/7 days with fixed technical fields, first cause, source/HTTP/stages and safe AWG
handshake/byte counters. Last-attempt view, consented export and explicit alternative-mode
action implemented. Manual attempts reset stale MESH presentation. Online attempt projection
is gated to129; server acceptance remains NOT_DEPLOYED. Tests39 adapter/journal/readiness,
509 Android JVM and76 Python pass; debug app/instrumentation Java compile and lint pass
(93 warnings, no errors). RU/EN runtime test added to API27/API35 CI, not yet executed.
Full native/platform/phone acceptance, exact TCP native causes and MESH stage detail remain
open. No version bump/APK/install/publication. Genuine OWNER renewal pending, earliest
threshold21:36:41UTC. Server source5f15baaf pushed/remote verified.
[Evidence, deployment boundary and remaining gates](releases/2026-12-22-vpn-reliability.md).

**22 December21:02UTC — VPN-RELIABILITY-20261222: optional attempt report server contract implemented; NOT_DEPLOYED.**
Existing diagnostics schema1 accepts one optional strict attempt: bounded8 events, fixed
stage/result/source/error/mode/gateway/network enums, numeric timing/HTTP/AWG counters;
unknown/private fields remain rejected,4096-byte bound/consent/identity binding/7-day
retention unchanged. Locked control+identity environment:33 tests pass. Old reports remain
compatible. Server rollout/readback is required before Android129 sends the new field;
no server/app deployment or version change here. Readiness checkpoint8b8f9a79 pushed and
remote verified. Next: Android bounded20-attempt journal and RU/EN presentation.
[Progress and rollout boundary](releases/2026-12-22-vpn-reliability.md).

**22 December20:59UTC — VPN-RELIABILITY-20261222: verified-readiness source checkpoint; native/field acceptance pending.**
Manual VPN stays connecting until fresh tunnel-bound DNS; AWG additionally checks the native
handshake belongs to the current engine start. Manual deadline15s, Auto12s; cancellation or
late reply cannot produce VPN_READY. No automatic mode change in manual mode. Tests33
configuration/refresh/readiness pass; debug Java compilation passes after restoring the
exact existing generated ownedHandle accessor from the pinned builder. Local native binaries
were not rebuilt/accepted; no APK built. UI-specific failure messages/action and full Н3/Д
acceptance remain open. Checkpoint d0473e20 pushed and remote verified. Android129 remains
reserved, public126 unchanged; next genuine OWNER renewal still pending.
[Validation and remaining work](releases/2026-12-22-vpn-reliability.md).

**22 December20:55UTC — VPN-RELIABILITY-20261222: background configuration source checkpoint; Н1/У2 platform gate OPEN.**
Session-owned bounded worker returns validated cache after at most3s foreground waiting;
locally verified cache younger than24h returns immediately. Fresh results persist for the
next session; late401/403 reaches the owning Auto/manual session and cancellation prevents
old-session callbacks. Durable encrypted request intents block cache after an interrupted
exchange or failed denial write/restart; fresh verified response restores eligibility while
retaining shared floors. Network I/O no longer holds the control-journal monitor. Manual
Friends AWG/TCP starts its terminal attempt before fetching configuration in ConnectionService.
Tests28 adapter/refresh and44 Python pass. Full local Gradle compile initially blocked by
missing offline AGP8.9.2; online resolution succeeded, then source-cleanliness gate stopped the dirty tree. First checkpoint c548e696 pushed and
remote verified; Android CI51165819237 passed control/cache/race/contracts, native/build/
runtime still pending. No APK129 bump/install/publication. Н3/diagnostics and physical gates
remain open; genuine renewal still pending. [Record](releases/2026-12-22-vpn-reliability.md).

**22 December20:46UTC — VPN-RELIABILITY-20261222: Android configuration/Auto source checkpoint; VR-1 OPEN.**
Actual Android configuration adapter regressions first reproduced5 failures; fixed tests16/16
pass, related JVM104/104 plus physical-underlay selection fixtures pass, Python44 pass.
Explicit NL1/NL2 AWG/TCP may use verified encrypted cache after network/5xx failures;
exchange I/O budget3s, retained shared sequence floor/device/node/signature validation,
HTTP400 service failure and401/403 refusal. Denial tombstones preserve signed entries and
floors; a failed tombstone write also denies in the current process. Auto logs unavailable
configuration and skipped normals, proceeds to MESH, retains terminal auth/cancel/invalid
configuration behavior and uses12s normal-attempt deadlines. New adapter fixture is mandatory
in Android CI, including fixture-only changes. No129 bump/build/install/release yet.
Remaining before Н1/Н2 acceptance: hard wall-clock/background refresh and late-denial lifecycle,
24h fast path, durable refusal under storage-failure/restart, detailed diagnostics, native/
platform and physical gates. Latest strict20:37 still current; genuine scheduled renewal via
new OWNER pending, earliest threshold21:36:41UTC. [Checks and limits](releases/2026-12-22-vpn-reliability.md).

**22 December20:30UTC — VPN-RELIABILITY-20261222: finite OWNER successor installed; SIX_SHORT_TRAFFIC_CHECKS_PASS.**
[Original specification](vpn-reliability-spec-2026-12-22.ru.md) is selected. New finite OWNER
expires23December20:09:59UTC/transport20:10UTC, PID2694518/zero restarts; predecessor remains
unchanged. Four actual consumers qualified/rebound, strict current material passes and own
timer holds are returned. Both configuration APIs200 with verified profiles; both NL AWG
fresh handshake/DNS/HTTPS/egress, TCP HTTPS/egress and MESH auth/DNS3/3/HTTPS4/4/egress pass.
No device/long-session/performance acceptance. Material remains scheduled19:06 generation,
CRL27651/expiry23:06:41UTC; next genuine issuance through the new route remains to observe.
Native sources, paid enforcement, NL transport processes,68/16 peers and43 local pins remain.
Initial local preparation refusals and NL2 summary-field mismatch are retained; original
NL2 egress was independently reconciled without repeating traffic. All test probes stopped.
Owner assigns Android129 and approves verified cache without an age limit; no APK/version/
public release change yet. Android source work is next; permanent custody and field gates remain.
Pre-existing untracked SSH-admission work is preserved separately.
[Execution record, versions and remaining checks](releases/2026-12-22-vpn-reliability.md).

**22 December20:00UTC — AWG-TCP-RU-20261222: current configuration path PASS; NL2 SSH throttling observed, affected Android unavailable.**
Owner authorized checks and identifies Android/configuration-server-list failure, but
cannot access that device now. Fresh existing-test-identity challenge/configuration200
on both NLs; signed catalogs/profiles and expected endpoints verify, configuration1.478s/
1.569s. Public status200/JSON, current HTTP wrapper/socket bindings through OWNER, both
NL transports/enforcement and68/16 peer rows verify. OWNER unchanged/zero restarts.
Separate direct NL2 admin SSH reset at19:57:29 matches a same-source server MaxStartups
drop; a seven-record bounded window confirms local throttling without truncation.
Effective10:30:100 limits new unauthenticated SSH sessions; this may affect registration
through the same SSH ingress, but the affected phone's failure remains uncorrelated.
Subsequent independent NL2 read confirms unchanged services; initial failed read retained.
No phone/network acceptance, persistent-block or DPI diagnosis, repair, policy/restart/
version change. OWNER still finite until23December13:00UTC. Field check and SSH-pressure
cause/correction remain OPEN; employee assignment/implementation have not started.
[Evidence, exact boundaries and remaining checks](releases/2026-12-22-ru-provisioning-check.md).

**22 December19:21UTC — VPN-VAULT-HANDOVER-20261222: separate VPN KDBX PREPARED_NOT_SENT.**
Owner selected all VPN-related vault contents and manual delivery. Local scope review
accepted the project database; a separate copy with a new owner-entered password contains
10 entries and preserved history/attachments. Native open/new-password and old-password
refusal pass; independent source inode/hash unchanged, package hash and0700/0600 modes pass.
Initial comparison refusal retained; incomplete copy deleted, internal save metadata
handling qualified before successful continuation. No passwords/entries/KDBX in Git or chat;
no service credentials rotated, account grants, deployment or device/version changes.
Recipient opening and manual delivery remain unconfirmed. Recorded public Android126,
Linux0.2.11/owner0.2.12~l03.2.13 and Windows0.2.16 unchanged; VPN incident/HA gates remain.
[Scope, verification and delivery/rollback](releases/2026-12-22-vpn-vault-handover.md).

**22 December — AWG-TCP-RU-20261222: owner clarifies affected modes; laptop-block hypothesis UNPROVEN.**
Owner reports only AWG/TCP fail in the affected Russian network and asks whether the
laptop management path is blocked. This does not independently establish MESH success.
Documentation/source review distinguishes direct client-to-NL VPN traffic from RU
configuration registration through OWNER and MESH material renewal. A management failure
can affect configuration delivery; a cached working profile elsewhere would not exclude it.
Owner then identifies the symptom as inability to obtain configuration/server list.
Exact endpoint/HTTP outcome and API reachability versus backend failure remain unknown;
neither laptop blocking nor protocol filtering is established. No fresh runtime/device/network
probe or production change; H4 remains NOT_STARTED pending its existing field gates.
[Clarification, evidence limits and unchanged versions](releases/2026-12-22-employee-handover.md#laptop-management-hypothesis--owner-clarification).

**22 December 18:28 UTC — MESH-PHONE-20261222: phone connection restored with Wi-Fi-only workaround; OWNER_CONFIRMED.**
Owner reports MESH does not connect on phone, enables online diagnostics and supplies the
current Support ID privately. Exact registration binding matches; latest accepted snapshot
at18:23:53 shows beta126/WIFI/DISCONNECTED/NOT_READY, no session tag. Its last readiness
was07:21:17, expired10:38:05; current admission/trust/directory pass. Server control remains
healthy, strict COMMITTED_CLEANED_CURRENT; both bounded test clients pass auth, DNS3/3,
HTTPS4/4 and expected egress. After requested mobile-data-off/Wi-Fi/NL1 attempt, phone
fetch18:26:38 and READY/usable ACK18:26:39 arrive; new recipient certificate passes all12
native admission/binding checks, valid until20:06:32. Owner confirms “Подключилось”.
No newer online snapshot/session attribution obtained; connection recovery is owner-reported,
not a measured phone traffic matrix. No server restart/deployment, registration reset or
APK/version change. Android underlay candidate remains source-only; dual-network behavior
and sustained MESH acceptance stay OPEN. Online reader stopped; owner can disable diagnostics.
[Evidence, workaround and remaining delivery gate](releases/2026-12-22-phone-mesh-readiness.md).

**22 December — VPN-REVIEW-20261222: повторное инженерное ревью; DOCUMENTED, implementation not started.**
[Аудит VPN](vpn-system-review-2026-12-22.ru.md) фиксирует15 точек улучшения с evidence,
приоритетом, зависимостями и gates: конечный OWNER, watcher recovery/storage latency,
health по уровням, MESH continuity, Android underlay delivery/CI/IPv6, AWG/TCP field,
catalog expiry, runtime inventory, HA recovery, UI, документация и capacity.
Локально подтверждены границы controller-health, пропуск platform jobs для network
fixture-only changes и срок tracked Linux catalog:25December14:33:17UTC. Последний
записанный OWNER deadline23December12:59:59UTC/transport13:00UTC требует отдельного
продолжения по свежему prestate. Это анализ кода и отчётов, не fresh runtime health.
Последняя эксплуатационная база — cleanup18:13 ниже; installed Linux0.2.12~l03.2.13,
public Android126/catalog9, Linux0.2.11/catalog9 и Windows0.2.16/catalog12 не менялись.
Runtime, releases, keys, DB и телефон не затрагивались; существующие incident/device/
HA gates открыты. [Проверки, ограничения и rollback](releases/2026-12-22-vpn-system-review.md).

**22 December18:13UTC — LAPTOP-CLEANUP-20261222: resumed at owner request; inventoried cleanup COMPLETE, 236.32GiB net freed.**
After owner-confirmed service recovery, removed another71 old build artifacts (34 APK,
37 ZIP), five privileged archive remnants (66,512 files), eight old installers and15
explicitly disabled Snap revisions. Local sudo authentication supplied by owner; initial
Snap locale check stopped safely, corrected continuation completed. All23 active Snap
revisions unchanged. Free space: root63.08GiB; work192.87GiB, an additional14.24GiB
since17:50. Three healthy running containers, two stopped rollback containers,24 volumes,
OWNER PID2175096/zero restarts and43 protected local pins preserved. Both authenticated
configuration APIs200, public server-list200 and both TCP HTTPS/expected-egress checks
pass. NL accepted service invocations, eight protected files per node and68/16 peer rows
unchanged. No restart, deployment, code/policy/version change during resumed cleanup;
installed Linux0.2.12~l03.2.13 and recorded public Android126 unchanged. Prior MESH
latency/field acceptance and watchdog cause remain open; no engineering queue resumed.
[Final measurements, checks and irreversible evidence retirement](releases/2026-12-22-laptop-storage-cleanup.md#resumed-cleanup--1813utc).

**22 December18:03UTC — CLEANUP-SERVICE-20261222: configuration API and NL transports restored; OWNER_CONFIRMED.**
Authenticated configuration failed503 on both NLs. Journals place the original paid-watch
watchdog/engine shutdown at15:01UTC, before this cleanup. NL1 existing AWG/TCP start and
NL2 coordinated watcher/engine restart restore200 delivery. Initial NL2 start lost a race
with the old watcher startup deadline; failed attempt retained. Both public TCP HTTPS/
expected-egress checks pass; owner confirms “работает все”. Final active units/invocations,
68/16 peer rows, eight protected files per node,43 local pins and strict MESH proof pass.
Scheduled CRL27650/leaf expiry20:06:32UTC; no issuance, code/config/paid-policy, OWNER,
registration, installed Linux0.2.12~l03.2.13 or public Android126 change. Watchdog stall
cause remains open. Fresh MESH check: NL1 DNS3/3+HTTPS4/4+egress pass; NL2 auth
passes but HTTPS2/4 fails the gate, DNS/egress not reached. Prior MESH degradation
remains OPEN, without retries or gateway changes. Cleanup is paused.
[Verified recovery, initial failure and remaining limits](releases/2026-12-22-service-restoration.md).

**22 December17:51UTC — CLEANUP-SERVICE-20261222: owner reports service interruption; INVESTIGATING.**
Owner requested immediate verification and recovery after laptop cleanup. Deletion is
stopped. The previous healthy-container/OWNER check proves process continuity only,
not service availability. Cause and relation to deletion are unproven. Fresh pinned
RU/NL1/NL2 service/material/renewal checks are in progress; no repair or restoration
claimed. Current OWNER package, three running containers and product volumes remain.

**22 December17:50UTC — LAPTOP-CLEANUP-20261222: 222.08GiB freed; ROOT_CLEANUP_PENDING.**
Owner explicitly included old test archives. Removed213 stopped test/build containers,
102 old image tags,463 old APK copies and retired VM/AVD/test archives. Free space:
root6.48→60.91GiB, work13.16→180.80GiB. Three running containers remain healthy with
unchanged IDs/config/mounts/PIDs/restarts; two stopped rollback containers and all24
volumes retained. OWNER PID2175096 remains active without restart. Installed Linux
0.2.12~l03.2.13, public Android126 and other releases/catalogs unchanged; no remote action.
Root-owned archive/APK/installer remnants and15 disabled Snap revisions require local
administrator authentication. Raw test evidence has been intentionally retired; historical
reports do not imply those local files remain available. No MESH acceptance or queue resume.
[Scope, exact measurements, preservation and remaining work](releases/2026-12-22-laptop-storage-cleanup.md).

**22 December13:43UTC — MESH control/material recovered; data-plane acceptance still OPEN.**
Finite recovery `recovery-20261222-131628-6b4a648e` restores OWNER/control paths and four
consumer namespaces. Normal authenticated renewal is COMMITTED/CLEANED on all three nodes;
strict current proof passes, CRL27649/leaf expiry22December17:29:08UTC, protected product
rows unchanged. Both gateways active, executable/source unchanged; own temporary publishers
retired and timer holds restored. Scheduled renewal/directory subsequently exit0, not proof
of a second issuance. Initial worker import collision was proven pre-controller and safely
continued with Python`-P`; the committed transaction retains its directory-readiness cause.
Fresh public NL1 auth/DNS3/3/HTTPS4/4/expected egress pass. NL2 authenticates but its first
traffic attempt fails HTTPS0/4 (DNS/egress not reached). Full-window initial checks then
pass on both nodes, but sustained windows fail: NL1 9/18, NL2 15/18. On NL1 the first
persistent-HTTPS timeout closes that test connection; later errors are cascading.
Direct same-host HTTPS returns200 in25–113ms; no blanket claim of tunnel filtering or
server egress blocking. Full MESH repair and physical-phone acceptance remain unachieved.
**OWNER deadline23December12:59:59UTC; transport13:00UTC.** Laptop/agent dependency and
unfinished relay/R2 remain; this is not a permanent management fix. AWG/TCP invocations,
paid enforcement, registration, public Android126 and installed Linux remain unchanged.
Final13:43:13–15 strict/unit readback confirms this control state; own live probes absent.
[Recovery receipts, limits and failure handling](releases/2026-12-22-mesh-outage.md#bounded-production-recovery--13191337utc).

**22 December13:15UTC — MESH recovery storage blocker cleared; availability still unaccepted.**
Owner authorized deleting old app versions/containers. Removed54 old generated local APK/
Linux installers (3,019,968,732 bytes) and four stopped stateless MESH test-origin containers.
Current installers, frozen source/evidence, keys, volumes and three running containers remain.
Six root-owned installers were skipped after a permission refusal; no privilege workaround.
Work-volume free space is now13.16GiB; retained finite bundle build passes its storage gate.
No production recovery effect yet. Fresh read-only planning and expired-material recovery
qualification continue; historical STORAGE_BLOCKED below is superseded, not MESH acceptance.
[Cleanup receipt and continuation](releases/2026-12-22-mesh-outage.md#authorized-storage-cleanup).

**22 December13:08UTC — MESH-RECOVERY-20261222: current outage confirmed; NOT RESTORED.**
Owner selected repair here, superseding handover execution. Fresh pinned reads show the
OWNER lease ended07:53:59UTC (exit78), both associated RU sockets absent, renewal and
directory-sync failing226/NAMESPACE, and both NL MESH gateways failed since10:41UTC.
Current leaf certificates and CRL27648 expired10:38:05UTC; both directories expired
10:38UTC. Current scheduled transaction is COMMITTED/CLEANED on all three nodes, no
node owner; this does not make expired material usable. Unchanged strict verifier refuses
LEAF_EXPIRED_OR_FUTURE. Local finite recovery bundle construction stopped at
STORAGE_ADMISSION before creating a plan or applying any remote change: about10.35GiB
available on the work volume versus the retained12GiB minimum. No gate bypass, expired
lease extension, restart, issuance, deletion or credential change. Next: provide at least
2GiB additional work-volume space without deleting protected state, then recheck current
prestate and qualify expired-material recovery; transport recovery alone is insufficient.
[Diagnosis, evidence and continuation gates](releases/2026-12-22-mesh-outage.md).

**22 December — AWG-TCP-RU-20261222: employee task specified, not started.**
Owner reports AWG/TCP unavailable in the affected Russian network but working in the
owner's own network, and confirms server blocking excluded. This is the new owner-supplied
baseline, not a fresh network measurement by this session; selective protocol/tunnel
filtering is a hypothesis alongside client/profile/route/MTU causes. [H4 task](handover/TASKS.md#h4--восстановить-awg-и-tcp-в-затронутой-российской-сети)
requires attributed two-sided evidence, minimal correction and both protocols' real field
acceptance, not only diagnostics or MESH fallback. Recipient/testing windows remain pending.
No production/OWNER/device/version/config/access changes. Older AWG/TCP observations retain
their attribution limits. [Handover follow-up](releases/2026-12-22-employee-handover.md#awg-tcp-follow-up--owner-requested-task).

**22 December — HANDOVER-20261222: documentation package prepared; assignment pending.**
[Employee handover](handover/README.md) provides state/source distinctions, proposed
H1/H2 Android qualification and H3 offline MESH correlation tasks, environment,
access/secrets rules and offboarding. Initial main57214f06 and remote matched;
public artifact HEAD checks10:45UTC pass, not full hash/signature/live rollout checks.
No implementation task started, production/OWNER/phone action, invitation, key/token
issuance, version/catalog/signing change or secret transfer. Recipient/task/CI scope
remain owner decisions; employee-machine onboarding NOT_RUN. Underlay device gate,
MESH incident and relay/R2 uncertainty below remain open, not accepted by handover.
[Scope, validation and rollback](releases/2026-12-22-employee-handover.md).

**22 December00:13UTC — Android underlay source fix; owner reports Wi-Fi-only recovery.**
The owner reports everything working after the proposed mobile-data-off workaround. This
supersedes the pending probe below, but is not an independently correlated MESH acceptance
or evidence that Wi-Fi+cellular now works on installed126. Source fixes first-enumerated
network selection and pins MESH DNS/protected sockets to the same pre-TUN network. Old
HTTPS selection fails the new regression; candidate passes101 JVM tests,51 Python contract
checks, network fixtures for API27/28/35 and Android35 SDK compilation of the network/JNI
declarations. Legacy pipeline compilation remains blocked by pre-existing platform stubs;
no full app build or physical qualification claimed. No APK/version/public catalog or
production/OWNER/material change. Next gate is a separately qualified new Android artifact
and physical dual-network acceptance, not another server repair or registration reset.
[Scope, evidence and remaining gates](releases/2026-12-22-android-underlay-selection.md).

**21 December23:59UTC — owner export localizes historical failure before Family authentication.**
Voluntarily supplied beta126 export preserves23:10:13–23:10:29UTC startup: valid cached
material/directory, SEED_CONNECT/DEADLINE after15518ms, context LIVE, then CLEANUP. No session
tag; Support ID fields are null, so this is user-supplied evidence, not an authenticated
device/session binding. Its directory fingerprint matches the actual current NL1 export.
Readiness HTTPS explicitly selected CELLULAR and failed SOCKET before any HTTP response,
while the app's active-network observation was WIFI; RNS fallback was unavailable.
Published126 source confirms first-eligible network selection without Wi-Fi preference and
an independently selected resolver. That suggests an underlay-selection issue, not yet a
proven cause of the carrier timeout. No server repair predicate or restart. Next one bounded
user probe: leave Wi-Fi on, disable mobile data temporarily, refresh Support ID once; no
MESH attempt yet. Current-device support readback baseline23:59 still has no last_seen.

**21 December23:53UTC — one authorized owner online report accepted; no session tag.**
Owner explicitly enabled online diagnostics for this bounded exception. The single saved
authenticated report belongs to the newly bound device/Support ID, beta126: DISCONNECTED,
WIFI, vpn_capture_open=false; readiness/terminal are UNKNOWN and no session_tag is present.
This is not a new VPN attempt or evidence of denied admission. Reader exited successfully;
owner asked to disable online diagnostics, actual phone-side disable not yet confirmed.
Online projection uses the current in-memory ring, not the persisted incident file. The
reviewed native export can include that saved incident if present. Proposed next step is
one voluntarily shared saved diagnostic file, not a new connection, APK or ADB session.
No repair or production change; exact-device gateway authentication remains unconfirmed.

**21 December23:48UTC — current owner identity bound; MESH admission verified, session attribution OPEN.**
Owner's freshly copied personal referral link resolves to a different device from the
retained historical owner binding. Incoming claim22:04:13, successful readiness challenge
22:37:36, delivery22:37:37 and beta126 READY ACK22:37:38; exact activation timestamp is not
stored. Device/invite are active, all_activated permits the absent grant, no paid-cohort
restriction. Actual installed HTTP code/venv read-only checks pass native admission,
trust/directory and certificate signature/recipient/public-key/family/revision/revocation.
Current certificate/CRL expiry22December02:08:06UTC; both live NL gateway profiles agree
on authority/CRL/family and permit revision1/CRL27645. No registration repair predicate.
Gateway authentication of this exact device remains UNKNOWN: no retained device-bound
session tag; journal successes/failures are not attributable by time. Bounded NL1 journal
read is truncated at6000 records; NL2 returns273. Neither absence of matches nor another
identity's auth is a verdict for this phone. OWNER/agent/SSH child preserved; no service,
identity, permission, VPN or Android action. Link is not fetched/redeemed or published.
[Current registration verification](releases/2026-12-21-mesh-emergency.md).

**Owner registration continuation — Invite a friend label confirmed.**
The current app reports its local activated flag as true; exact production identity and
MESH admission remain unbound. Read-only inspection of the running HTTP archive confirms
the installed referral contract matches reviewed source: a freshly obtained personal link
is bound to the authenticated sponsor device. Opening that screen issues/retrieves an
invitation capability, not a read-only request. Proposed next step: owner copies the current
installation's personal link privately; inspect its server binding without opening or
redeeming it. No link obtained yet, no registration repair, no service/OWNER changes.

**21 December23:35UTC — owner confirms all app data cleared before re-registration.**
Do not treat the historical owner's registration, cached material or READY as the current
phone. Normal enrollment creates a new local identity when the vault is absent; whether
that new enrollment completed is still unproven. Installed Access challenge/complete/
binding/status logic matches the reviewed functions; no server repair predicate yet.
Next non-network observation: Settings action label, Get access versus Invite a friend,
to distinguish the app's local activation flag without another activation/VPN attempt.
No old identity revocation, key recovery, permissions change or Android diagnostics.

**21 December23:31UTC — historical owner binding recovered; replacement still UNDETERMINED.**
Owner reports a browser response at the exact public API URL; actual response code is not
independently captured. Two retained physical-owner receipts agree on the historical alias.
Fresh query-only read: that device/invite are not revoked; actual all_activated policy does
not require its absent grant, and it has no paid-cohort row. Latest retained READY ACK is
21December16:42:30UTC; latest metadata receipt21:38:07, support request18December13:04:10.
These are not current re-registration evidence. Applicable installed admission functions
match reviewed logic; the entire restricted source is not claimed equal to checkout.
No repair or new phone/VPN test. Need establish whether re-registration retained app data
and then authenticate the current binding; never infer replacement ownership from recency.

**21 December23:27UTC — owner Support ID investigation remains OPEN.**
Owner confirms ordinary Internet works with VPN off. One public HTTPS POST containing
only an empty object reaches the support handler and returns403/access-rejected in0.33s,
as required by the installed schema guard before identity/proof processing. No identity,
challenge, nonce or admission is exercised. This narrows the generic endpoint check, not
the owner's registration. Next distinguish phone access to the exact HTTPS API from a
registration/proof failure; do not request another registration or VPN connection.

**21 December23:24UTC — owner re-registration investigation OPEN / CURRENT_DEVICE_UNBOUND.**
Owner reports that Support ID refresh also fails after re-registration. No current owner
Support ID or authenticated replacement-identity binding is available; Russian devices and
the test identity are not substitutes. Fresh RU installed HTTP archive exposes the support
route; all83 registry devices have assigned Support IDs. This does not prove that the phone's
current identity is registered. Public unauthenticated GET returns405 with valid TLS;
loopback GET501 proves only listener response, not successful authenticated issuance.
Ordinary handler access logging is disabled; bounded journal reads time out. No historical
request attribution or exact rejection reason is claimed. Gate lock snapshot has no held
locks, but35446 existing pending markers remain untouched, not reclassified as clean.
Local support worker is failed/exit78, so support-chat delivery is not offered as verified.
Mesh OWNER remains active with unchanged PID/restart count; no production writes/restarts,
registration changes, Android/ADB work or new VPN attempt. Next: establish an authenticated
current owner-device binding and the failed refresh boundary, without guessing by IP/time.
[Read-only registration checkpoint](releases/2026-12-21-mesh-emergency.md).

**21 December22:55UTC — MESH-EMERGENCY-20261221 OPEN: reverse MESH delivery delay localized, no service repair claimed.**
Fresh strict read confirms CRL27645/COMMITTED/CLEANED current, e9fd baseline and valid
materials through22December02:08:06UTC; due00:38:06. OWNER/service agent, four consumer
namespaces and both adapters pass. Actual NL gateway binaries/PIDs remain unchanged.
One further NL1 session adds existing per-stream diagnostics, not a random PASS retry:
profile/bootstrap/Family auth, DNS3/3, HTTPS4/4 and expected egress pass; bounded continuation
passes DNS6/6, persistent HTTPS6/6, new HTTPS4/6, aggregate16/18 FAIL. Large journal fields
had been omitted by default JSON output; bounded `journalctl --all` restores the own-tag
terminal report and52 performance samples. Target upstream bytes reach gateway Mux, but
reverse delivery misses the client deadline; another gateway-written block remains
unacknowledged before cancellation. Written is not proof of client receipt. Neither whole
gateway hang nor shared carrier loss is established; no restart/issuance/config rollout.
Existing NL1 diagnostic counters temporarily ON, then exact OFF bytes restored; profile,
PID and LEGACY64 policy unchanged, observer units absent. Maintenance22:54 NOOP/due=[],
renewal/directory success0, timers enabled/active. Neither node has unconditional stable
acceptance. Next missing observation: client RTP reception/reassembly for that same
gateway-written block before deadline. Phone/ADB/APK, AWG/TCP and relay/R2 remain paused.
[Fresh stream evidence and diagnostic correction](releases/2026-12-21-mesh-emergency.md).

**21 December22:20UTC — MESH-EMERGENCY-20261221 remains OPEN: public data works; sustained latency gate fails on both NLs.**
No phone/ADB/APK work. Fresh own-identity public NL1 check22:03–22:04 authenticates but
one of four HTTPS streams returns `HTTPS response invalid`; this failure is retained.
Normal timer-triggered renewal22:07:20–22:08:53 completes operation
scheduled-1797890840-602a28301109e12e, CRL27645, COMMITTED/CLEANED3/3; trust/floors/directories
validate. Leaf/CRL expiry is22December02:08:06UTC, policy due00:38:06UTC. It also normally
restarts the actual restricted-bootstrap gateways22:08:40/22:08:43 with unchanged accepted
binary/configuration paths. No operator restart, fleet issuance or recovery replay is performed.
Both fresh public paths pass profile/bootstrap/Family auth, DNS A/AAAA/NXDOMAIN, HTTPS4/4
and expected node egress. Separate bounded same-session windows then retain all18 samples:
each node passes DNS6/6 and persistent HTTPS6/6 without connection replacement, but new
HTTPS5/6; one request hits the observer's8s deadline. Both windows exit1, not steady PASS.
Descriptor-derived session tags match the live gateway journals. Their first carrier terminal
errors occur after client shutdown, not before the failed request; no stuck gateway or
server-originated reset is established. Direct server HTTPS controls pass, not substitutes
for MESH. No second blind restart of the already fresh gateways is justified by these data.
OWNER/actual agent, both consumer-adapter paths and four namespaces remain valid; baseline
e9fd3175 unchanged. Renewal/directory timers enabled/active, native evaluation NOOP/due=[].
Own observers/build containers/transient checks are cleaned up; no holds created. Neither
node receives an unconditional stable-service acceptance; user incident is not closed.
Missing causal observation: the failing Mux stream's gateway-side upstream read/write
progress before the client deadline, bound to that same session and stream.
[Fresh results, diagnostic limits and automatic issuance](releases/2026-12-21-mesh-emergency.md).

**Historical21 December20:54UTC — MESH-EMERGENCY-20261221: short public NL1 MESH PASS, not incident closure.**
Owner reports MESH unavailable; Russian phone is no longer accessible. AWG/TCP investigation,
Android and relay/R2 remain paused. Historical20:37:49 expiry is superseded by actual issuance
19:22:58UTC, operation scheduled-1797880933-77ee366f9d4ffba0, CRL27644, leaf/CRL expiry23:22:58.
Independent strict current verification: COMMITTED/CLEANED3/3, first_cause null, owners absent,
trust/signatures/floors/directories valid; installed RU/NL source remains e9fd3175 baseline.
Current OWNER/actual agent identity, two same-session RU listeners/socket pairs, four consumer
namespaces and both bounded consumer-adapter reads pass. No transport replacement or restart.
First public own-identity NL1 client authenticates and passes HTTPS4/4 but times out on one
AAAA query (DNS2/3). Same-namespace resolver A/AAAA reads succeed; focused fresh NL1 repeat
20:50:59–20:51:32UTC passes profile/bootstrap/authentication, DNS3/3, HTTPS4/4, mux, expected
egress and unchanged identity, exit0. First timeout is retained, cause unresolved; not a
claim of a proven repair or Russian-phone recovery. No administration tunnel substitutes.
Renewal20:52:17–20:52:28 and directory20:53:18–20:53:23 exit0; both timers enabled/active.
Installed-policy read20:53:46 returns NOOP/due=[], next leaf/CRL threshold21:52:58UTC.
No operator issuance, holds, production edits or remaining own workers; NL1 gateway invocation
unchanged. OWNER remains finite through22December07:53:59UTC; laptop-off autonomy not proved.
[Emergency checks, first DNS timeout and fresh public acceptance](releases/2026-12-21-mesh-emergency.md).

**21 December19:41UTC — ANDROID126-AWG-SOURCE-20261221: corrected window closed; user reports no connectivity, VPN boundary UNPROVEN.**
Fresh human-ready message accepted with its terminal typo preserved privately. Corrected
observer starts19:36:48UTC only after that message; actual listening/owned-child readiness
confirmed before the immediate Connect notice. Window ends19:40:58UTC.85 target samples
show unchanged handshake, RX/TX delta0, matching identity and allowed/registered/applied
state. Immediate-mode exact candidate-source/UDP endpoint capture reports0 captured,
0 received-by-filter,0 kernel drops; child remains live throughout sampled window, exits0.
No matching incoming UDP or outgoing response observed under this filter; accepted HTTPS
source is not proof of the phone's current AWG source. User says connected/no connectivity;
messages processed after closure, exact receipt/tap times unavailable, window overlap
unconfirmed. Site outcome not separately reported. Earlier19:13 window stays NOT_ATTEMPTED.
Cleanup19:41:00UTC independently confirms both PIDs/cgroup gone, unit inactive; peer readback
agrees, admission differs only by observed_at; seven production hashes unchanged.
No production changes or automatic retry. Exactly one missing observation: device-bound,
timestamped AWG emission trace correlated with the server window; no operator-block claim.
[Corrected window, result and limits](releases/2026-12-21-android126-awg-source-window.md).

**21 December19:32UTC — ANDROID126-AWG-SOURCE-20261221: NOT_ATTEMPTED; corrected observer PREPARED_NOT_STARTED.**
Accepted18:48UTC HTTPS source is used privately as a current candidate, not a historical
AWG/TCP identity. NL1/NL2 fresh source/set/prefix checks find no normal outer VPN source
deny; exact return lookups from each locally bound endpoint succeed via eth0, in the
service network namespace. NL1 SSH-only fail2ban set is now empty; invalid-conntrack
drop is conditional, not attributed. No policy changes or provider-access claim.
Seven saved metadata files yield no matching historical UDP and281 candidate NL1/TCP
tuples with establishment/inbound data/server FIN, but no device authentication. Historical
UNKNOWN attribution is preserved; exact addresses/tuples remain private.
Reused observer with an eight-case-qualified bidirectional source/exact-endpoint filter
runs19:13:10–19:17:20UTC;85 target-peer samples retain allowed/registered/applied state,
unchanged handshake and zero RX/TX delta. User clarification recorded19:31UTC confirms
no Connect tap in this window: NOT_ATTEMPTED, not a failed VPN attempt; sites not measured.
Address audit remains separate from the capture defect. Capture reports0 decoded,
11 received-by-filter,0 kernel drops: absence of packets is NOT established. Isolated
shutdown test reproduces an unread buffered tail; immediate-mode variant is qualified
locally for a future authorized window, not deployed or automatically run.
Cleanup19:17:21UTC confirms both own PIDs/cgroup gone; NL1 production hashes/units unchanged.
No APK, restart, rollback, firewall, identity, permission or OWNER/consumer binding change.
Corrected immediate-mode observer prepared locally19:32UTC:8 offline filter cases and9
activation/finalizer tests pass; no SSH or live capture in this preparation. A fresh message
«Человек у телефона, готов подключаться» is required before startup; no activation receipt
or launch claim exists. After actual listening/child ownership readiness, immediately say
«Нажимайте Подключить: NL1 → AWG». Internal250s and independent290s+5s bounds retained.
VPN boundary remains unproven; no operator-block conclusion or automatic retry.
[Address audit, historical candidates and bounded AWG result](releases/2026-12-21-android126-awg-source-window.md).

**21 December18:48UTC — ANDROID126-INGRESS-REPORT-20261221: fresh accepted report correlated; HTTPS request source obtained privately.**
On the owner's renewed request, live nginx overwrite/upstream/namespace, worker lineage,
installed handler and confirmed device mapping are reread unchanged.21 isolated checks,
including actual ephemeral-loopback capture of synthetic HTTP, pass before readiness.
New bounded window18:47:06–18:48:12UTC ends early on one complete target exchange:
sample18:48:11.440UTC, request/response on the same TCP generation, HTTP200, matching
report ID/digest and independent query-only accepted record received18:48:11UTC.
Report says DISCONNECTED/NONE; source is labelled only source of this HTTPS request.
User-supplied phone IP recorded18:48:30UTC separately matches this source; its observation
time and VPN state are not explicitly supplied. Neither address is attributed to earlier
AWG/TCP windows. NAT, other routing and RU/NL-path differences remain limitations.
Cleanup18:48:13UTC confirms both observer PIDs/cgroup gone; nginx/HTTP runtime and hashes
unchanged. No raw HTTP/proofs/other-user records saved, VPN attempt, replay or production
change. Metadata observation gate complete; VPN incident and historical flow attribution
remain unresolved. Earlier empty window is retained in the report, not rerun implicitly.
[Live path, privacy gates, trigger and completed window](releases/2026-12-21-android126-ingress-report.md).

**21 December18:01UTC — ANDROID126-SOURCE-IP-AUDIT-20261221: host-policy readback complete; source IPv4 missing.**
Saved phone/support/user evidence has no VPN-off public IPv4; endpoint/MESH/laptop IPs
are not substituted. Current NL1 ingress accepts TCP443/UDP51823 without source filters;
fail2ban set addr-set-sshd affects TCP22 only. NL2 has no fail2ban or listener source-ban
rules. Inner-interface destination restrictions are not outer-phone source bans. Both
hosts have default eth0 routes, standard policy rules, loose RPF and no applicable
systemd/cgroup address filters. Hosting-side policy remains unverified without panel/API
access. Current rules do not prove historical delivery. Exact IP/subnet/return-route and
capture comparison await a provenance-labelled VPN-off IPv4; shared NAT remains ambiguous.
Future attribution requires verified phone-side LAN observation plus server correlation;
router access is not established, so no test invitation. No new VPN attempt or changes.
[Host rules, evidence gap and gated attribution method](releases/2026-12-21-android126-source-ip-audit.md).

**21 December — ANDROID126-TCP-ATTEMPT-20261221: one TCP attempt; user reports VPN/sites unavailable, boundary UNPROVEN.**
Owner selects one NL1/TCP attempt on the same beta126/physical network after the confirmed
AWG failure; phone identity/screen clarification is complete and is not requested again.
One fresh RU readback preserves the confirmed device/TCP identity and resolves the current
schema3 issued NL1 endpoint185.10.158.212:443. Actual Xray config, live user registry,
paid-watch admission and PID886663 listener agree; this proves readiness, not session auth.
Xray loglevel none, stdout/stderr null, no StatsService/per-user counters: neither target
authorization nor flow ownership can be established from stock server telemetry alone.
This limit is disclosed before the attempt; old AWG endpoint/MESH egress are not reused.
Diagnostic-only observer ready17:33:30UTC; start notification observed17:35:17UTC,
not an exact phone-tap time. Owner reports tunnel on, spinner/no VPN connection and
nothing opening. This establishes user-visible failure, not an isolated DNS failure.
Listener traffic/establishment is observed but cannot be attributed to this phone;
registered/applied/allowed is not session authentication. Latest during-attempt technical
event17:34:02UTC predates the start notification and is not fresh TCP send evidence.
Initial broad capture was narrowed17:36:52UTC to the exact local endpoint, unrelated
metadata discarded with transformation receipts; only own observers signalled17:39:42UTC.
Final76 samples end17:39:43UTC with admission intact;17:43:49UTC independent readback
confirms both observers gone, production PIDs/invocations/statuses and selected hashes
unchanged. Later17:38:20UTC technical snapshot is beta126/Wi-Fi/TCP/DISCONNECTED,
not an attempt-time send trace; its retained CANCELLED event is old16:46:36UTC.
No operator block, specific failure boundary or working VPN is inferred.
Fresh material reads17:31–17:32UTC establish post-rollback issuance16:37:49UTC and current
NL1/NL2 leaf/CRL expiry20:37:49UTC, replacing stale17:53:14UTC. Latest durable operation is
COMMITTED with all three CLEANED; renewal/directory exit0, timers waiting. No forced issuance,
production edits, AWG retry, APK work, restart, rollback or relay/R2 work.
[TCP observation, user outcome, attribution limits and fresh issuance](releases/2026-12-21-android126-tcp-attempt.md).

**21 December17:10UTC — ANDROID126-AWG-ATTEMPT-20261221: observation complete; owner reports no connectivity, boundary UNPROVEN.**
Correct requested device independently bound to its NL1 AWG peer and separate TCP identity;
initial authenticated observations retained. Start notification observed17:06:19UTC is not
an exact phone-tap timestamp. Owner subsequently reports no connectivity. Across122 samples
17:00:34–17:10:34UTC the peer remains registered/applied/allowed, with unchanged endpoint,
last handshake20 December14:19:12UTC and RX/TX deltas0/0. Listener capture records7098 packets,
zero kernel drops, but no confirmed attribution to this phone or its replies. Fresh phone
samples17:07:53/17:09:59UTC show Wi-Fi, preference AWG, DISCONNECTED/attempt NONE; retained
CANCELLED event16:46:36UTC and support sample16:54:21UTC are not fresh AWG send evidence.
No proof of phone transmission, network blocking or a specific failure boundary is claimed.
Observer exits normally17:10:34UTC; independent readback confirms inactive/collected unit
and both PIDs absent. Five production file hashes and canonical AWG/TCP/paid-watch unit
invocations/PIDs/statuses are unchanged. No production edits/restarts/rollback or TCP attempt.
Owner follow-up: screen says tunnel on, AWG no VPN response. Exact beta126 source separates
local engine-on from DNS-over-VPN health; this is not authenticated server-handshake evidence.
Owner confirms the requested phone Support ID and that the on/no-response screen was
during the attempt, not the current screen. Later17:17:21UTC DISCONNECTED metadata is
not a simultaneous contradiction or evidence of a telemetry bug. Exact tap/stop times
and specific sites remain unspecified; packet emission/attribution and failure boundary
remain unproven. No further attempt is started to fill these evidence gaps.
Android development/relay paused.
[Saved observation, user outcome and evidence limits](releases/2026-12-21-android126-awg-attempt.md).

**21 December16:20–16:36UTC — OWNER-INCIDENT-20261221: current transport verified; interruption cause unproven.**
Current21 December OWNER generation remains active, PID708817/SSH708818, NRestarts1;
its actual process environment has the required agent identity and intact pinned bindings.
First observed error14:40:25UTC was an SSH server-response timeout, followed by automatic
same-generation reattachment14:40:31UTC, not a new OWNER deployment. Independent RU
readback ties both loopback forwarding listeners to sshd-session1202341/current guard.
One bounded native read-only inspect per NL through the current renewal consumer adapter
passes; all four consumers see the current socket pair (live namespaces for HTTP/load,
reconstructed configured namespaces for idle renewal/directory). Direct root access is
checked separately. One fresh RU admin SSH stalled after authentication, then default
and IPQoS=none readbacks both passed; neither IP change nor QoS is an established cause.
Fresh receiver observations agree on the current source; applicable grants do not require
that laptop source IP. Current routes use Wi-Fi, not a Tailscale exit route. Historical
network/suspend evidence is insufficient to identify the original interruption trigger.
Retained e9fd31754bdf baseline, COMMITTED transaction/three CLEANED states, current
materials/floors and enabled waiting timers remain intact; renewal/directory exit0.
Same NL1 AWG peer is registered/applied/allowed with fresh paid-watch state; Russian
old-Android attempt/sites remain PENDING, not FAIL. No manual service recovery, grants
replacement, RPC replay, further rollback, Android work or relay/R2 work performed.
[Incident boundaries, exact readbacks and remaining checks](releases/2026-12-21-owner-transport-incident.md).

**21 December15:21–15:25UTC — SERVER-ROLLBACK-20261221: server rollback verified; Russian Android PENDING.**
Owner-authorized single RU renewal ExecStart reversal e286fc429f14→retained e9fd31754bdf,
not a Git reset or state restore. Original baseline configs/API/14 import origins verified;
current21 December OWNER/transport/consumer bindings retained. Current operation
scheduled-1797861167-faff97f4c88ccc6e remains COMMITTED, all three CLEANED archives
verify9/8/8 files, no renewal owners/effects. Immediate five-table DB equality and current
materials/floors preserved; later live certificate count advances9→10, not restored.
Own renewal/directory timers restored enabled/active/waiting. Actual baseline scheduled
child observed, NOOP/exit0; directory-sync0, authenticated panel three pages/logout200.
Existing-identity NL1 MESH passes authentication,4HTTPS/3DNS/expected egress, no SSH traffic
fallback. Same affected NL1 AWG peer retained; no new Russian-phone attempt available:
handshake/sites PENDING, not FAIL. No beta128 installation/distribution or public release.
Pre-existing RU AWG timeout failure and unrelated unactivated relay NL1 prepare residue
remain; neither is hidden or repaired by this rollback. Next due issuance not forced.
[Exact transition, preservation, receipts and return path](releases/2026-12-21-server-runtime-rollback.md).

**5 December — EVEN-CODEX-1, personal workstation integration checkpoint.**
Independent Even Custom Agent adapter1.0.1 is installed as a user service for this
Family Connect checkout, using Codex0.174.0/ChatGPT/gpt-6-astra over private stdio.
Existing scoped on-request/workspace-write permissions and global login/config
are preserved; the separate Even Terminal0.10.5 process/sessions remain unchanged.
Both authenticated JSON routes, real model/context across restart, busy status,
real numbered question/approval and confirmed interruption pass on the laptop.
LAN-IP self-test passes, but the actual Android→laptop TCP test times out; root
firewall access is unavailable and Wi-Fi client isolation is not excluded.
Owner-authorized USB forwarding passes both HTTP routes from physical Android.
After manual Even entry, the owner reports it works with USB but stops unplugged;
this confirms the USB dependency, not remote or independently observed G2 acceptance.
MIUI account-gated UI injection is not bypassed; continue with manual phone input.
Owner completed Tailscale1.106.4 enrollment on both devices: laptop Running,
Android peer online, private TCP Serve18790→loopback active, public Funnel absent.
Physical Android→laptop tailnet HTTP passes both authenticated JSON routes and
both wrong-token401 checks. With phone Wi-Fi temporarily disabled, mobile-data
GET models and POST status also pass200; original Wi-Fi state is restored.
USB carries only diagnostic shell control for these checks, not HTTP forwarding.
Remote network qualification passes. After the exact tailnet URL and cable-free
G2 test instructions, the owner confirms “все работает”: user-reported end-to-end
acceptance, distinct from the independently executed mobile-data HTTP checks.
The integration is accepted for personal use; automatic notifications remain
unsupported and direct LAN reachability remains an optional unresolved path.
Follow-up for repeated busy replies: the reported job actually completed after
304.78s; later prompts during it were rejected, not queued. The global custom
model picker omitted the selected model, producing a fallback-metadata warning.
Scoped cached metadata removes that warning without changing model, reasoning,
login or permissions. Live safe probe finishes in4.62s; local identity in0.01s.
32 focused tests pass. Added elapsed-time/stop guidance and exact natural control
aliases; no rejected owner task is replayed. Prior speed cause is not proven by
one before/after sample. Same persistent thread and Tailscale route are retained.
No product version, public artifact/catalog, fleet service or deployment changed.
[Exact tests, blockers, setup and rollback](releases/2026-12-05-even-codex.md).

**27 November05:05UTC — bounded MESH forward recovery and panel normal baseline PASS.**
Current committed renewal scheduled-1795749826-f5ee70e0e85b504d had remained RECOVERY_REQUIRED after
SERVICE_ACTION_FAILED. Under coordinator/node locks, one explicit current-profile start per NL preserved
old intents and authority/grants; normal controller recovery completed COMMITTED. Independent RU/NL1/NL2
archive/ledger checks verify terminal CLEANED, absent owners and unchanged archived start intents.
NL1 PID2215748/invocation3fdd38bd and NL2 PID2871488/invocation28f5a4f2 remain active with NRestarts0.
Fresh authorized MESH traffic passes4HTTPS/3DNS/expected egress on each; real panel five pages/logout PASS.
Normal renewal/directory-sync/monitor/probe/notifications0; only own holds removed, affected timers
enabled/active/waiting. Observer8b preserves support PID/archive/authority/NL1 generation/cursor/history.
NL1's03:16 failure is WebSocket IO_TIMEOUT with active context, not its separate later SIGTERM records.
Root119+41+11, inventory3+12+6+8+2, probe14 and support33 remain separate, unchanged originals, not settled.
Source d7d8b9a9 adds the explicit OWNER custody successor:188 local tests and native isolated image PASS;
independent CI artifact15172353434 verifies101 tests/0 skips. Full all-writer capture remains NOT_PASS:
historical external/downstream fencing and held common-cycle integration remain; no common kit exists.
The root collector and12-file images were not reinstalled. [Recovery and exact limits](releases/2026-11-27-mesh-forward-reconciliation.md).

**Historical27 November04:40UTC — new MESH outage overrides capture work.** Fresh process readback finds NL1 inactive
and NL2 failed; the02:31 traffic PASS is historical, not current availability. Panel login/five existing
pages/logout passes again04:25; monitor/probe latest invocations0, timers enabled/active/waiting.
New exact failed-invocation/fatal/systemd/renewal readback and bounded recovery are in progress; no cause
is inferred from SIGNAL_READ or from a prior startup credential expiry. No common capture is attempted.
Independent source preparation adds explicit owner-all-writer-runtime-20261127-v1 custody policy:
188 focused tests/0 skips and actual installed-image isolated synthetic native restore/readback PASS.
Legacy images/capsules retain their original meaning. This is source/offline qualification, not a
fleet barrier, external settlement or deployment. [Scope and evidence](releases/2026-11-27-owner-runtime-current.md).

**27 November04:14UTC — mandatory host/manual component INSTALLED; bounded normal checks PASS.**
owner-user-collectors-mandatory-v1/sourceb49c76c0 covers the canonical manual checkout and both actual
service roots. Three root-owned bindings pin17/17/8 source files and the existing distinct role gates.
All4 CI PASS; independently verified artifact15169793932 has154 tests/0 skips and64 namespace cases.
Sixteen source files installed with exact predecessor rollback; normal business collector protocols kept.
Actual8 direct+8 CLI fresh no-environment closed refusals,64 installed-byte namespace cases and4 normal
no-env admissions PASS. Normal and automatic monitor/probe invocations0; only own holds removed,
timers enabled/active/waiting. Live Docker event subscription proves seven automatic import terminals0.
Authenticated five-page panel/logout PASS; observer8b preserves accepted support PID/archive/authority/
NL1 generation/cursor/history. Root collector and12-file images were not reinstalled.
Intervening RU degradation is retained: inventory3+12+6 plus8 later markers; root119 plus41 later markers;
probe14/support33 remain separate. Originals unchanged; no additional user markers during host install.
RU I/O pressure was observed; its cause and sustained stability are not proven. One bounded normal
monitor recheck restored missing subscription-card links before installation; no RU policy/tuning/restart.
Full all-writer/common capture NOT_PASS: external historical dispatch fencing and new-image OWNER
capture compatibility remain. Strict drain refuses UNSETTLED_OPERATION; no common capture attempted.
[Installed pins, incident, tests, rollback and precise NEXT](releases/2026-11-27-owner-user-collectors.md).

**27 November03:10UTC — exact12-file console/publisher component INSTALLED and checked.**
Baseline owner-console-publisher-7a91d127: console3af9fbf9 and publisher35158514 are running their
exact12 pinned files, effective installed configuration and separate mounted gates. Original containers
are retained stopped for code-only rollback; PostgreSQL PID/volume and support are unchanged.
HTTP503 while closed/200 after reopening, both fresh no-environment ORM/management refusal paths,
normal admitted ORM reads, applied migration plan and later publisher cycles PASS. Real login/five
existing pages/logout PASS.22 business/fleet/authorization/migration table counts+row digests unchanged;
ordinary observation tables and normal authentication/session updates are not claimed frozen.
Seven normal Docker imports have matched create/start/exec_die0 evidence, not just client completion.
Only own user timer holds removed; successful initial and later automatic cycles, enabled/active/waiting.
Observer8b9355db preserves supportPID240065/archive/authority/NL1 generation/cursor/history; notifications0.
Root119, inventory3+12+6 and probe14 are byte/metadata-identical; support33 remains separately preserved.
Strict local drain passes for the new empty console/publisher gates only. Full all-writer/capture remains
NOT_PASS at03:10: host collector manual/no-environment and direct technical-metadata entry then needed closure;
older external dispatch history is not settled by these recent receipts. No common capture was attempted.
Console still requires the support runtime directory before startup; automatic reboot startup is unqualified.
[Installed bindings, preserved refusals, rollback and remaining gate](releases/2026-11-27-owner-installed-console-publisher.md).

**Historical27 November02:31UTC — fresh panel/MESH checks before replacement.**
Real panel login/five existing pages/logout PASS; compatible read-only observer8b9355db preserves
supportPID240065/authorityb0c470dc/NL1 generationb75ef2a2. NL1 traffic4HTTPS/3DNS/expected exit PASS.
Its exact failed invocation81d9b8d records WebSocket CONNECTION_RESET with active context, exit1;
not SIGTERM, and the initiator of the reset is not proven. NL2 initially fails two bounded MESH
traffic checks while identical direct HTTPS succeeds. One guarded unchanged-runtime restart yields
PID2786473/new validated directory, normal RU sync and4HTTPS/3DNS/expected NL2 exit PASS.
Earlier failures remain retained; bounded recovery is not sustained-stability proof.
Exact12-file candidates and effective activation proposal independently rechecked, not yet activated
at this checkpoint. [Evidence, pins and continuing installation gate](releases/2026-11-27-owner-all-writer-next.md).

**27 November01:53UTC — mandatory collector installed and maintenance compatibility qualified.**
New baseline `owner-collectors-b7f4cbd2`; original192343eb meaning/pins and panel01 records unchanged.
Exact companion tooling8b9355db: all4 CI PASS; independently downloaded artifact15165334024 verifies
360 tests/0 skips plus5 root sandbox cases. New375-file capsules independently checked on OWNER/NL1.
Fresh panel01 collector operation installs the pinned mandatory binding and exact wrapper only.
Both real services and direct collect refuse closed admission;12 fresh no-environment installed-path
namespace negatives refuse missing/replaced/invalid gate/binding before IPC/SSH/projection writes.
Closed projections unchanged; normal and later automatic collector invocations success0; own two timer
holds removed, enabled/active/waiting. Compatible read-only observer preserves supportPID240065/archive/
authorityb0c470dc and NL1 generationb75ef2a2; authenticated panel five pages/logout PASS.
119 previously unreported root-collector markers remain byte/mtime/inode-identical: strict drain still
refuses UNSETTLED_OPERATION. Source-only exclusive maintenance is NOT drain/capture/dispatch settlement.
Original inventory3+12 and probe14 retained;6 additional inventory markers dated00:43–01:10UTC are separately
retained (before this install), not folded into the original UNKNOWN3. Support33 remains separate.
This mandatory-component handoff preceded the now installed12-file console/publisher component.
NEXT remains host manual/external-dispatch closure, then common capture/independent verify/normal resume.
No full all-writer/common-capture PASS yet.
[Installed result, exact pins, tests and limits](releases/2026-11-27-mandatory-collector-transition.md).

**Historical01:19UTC — both Amsterdam MESH services recovered on unchanged installed bytes.**
The owner-reported stopped rows were real: both bootstrap services exhausted their restart limits.
NL1 retained first SIGNAL_READ, subsequent seed_join_failed/provider_timeout receipts; NL2's initiating
application cause remains unproven. This is separate from accepted panel01/support recovery.
Fresh installed renewal evaluate NOOP, current credentials valid, no active renewal owner. One bounded
normal start per node produced new validated READY directories on unchanged70e6c0fc/a597d2a.
NL1 PID1990396 and NL2 PID2732173 remain active/NRestarts0; RU directory sync succeeded and exact hashes
match both gateways. Only our brief RU timer holds removed; enabled/active/waiting restored.
Real panel login/read/logout confirms both Amsterdam MESH rows “Процесс работает”; this is not phone E2E.
Follow-up01:51UTC: both active; NL1 restarted automatically once after SIGNAL_READ/SEED_READ at01:32:57,
nowPID2011396/NRestarts1, NL2 unchanged/NRestarts0. Sustained stability/root cause remain unproven.
[Incident, recovery and follow-up](releases/2026-11-27-mesh-recovery.md).

**27 November01:39CET /00:39UTC — panel and dependencies NORMAL BASELINE PASS.**
Normal sudo dialog obtained root; post-boot refusals/authority/history/incomplete install phases preserved.
Actual support refusal START_AUTHORITY_CHANGED and later source-preflight SOURCE_CLOSURE were diagnosed separately.
Runtime directory is systemd-owned fc-support:fc-support-ipc0750, Preserve=yes; Docker's earlier missing-mount
failure preceded its creation. The running console sees the same directory inode and reads support IPC as UID10001.
Existing console5ce82415 only was started; exact ID/config/image retained, no seed_demo or pending migration.
PostgreSQL and publisher50de6f25 were not recreated/restarted. Fresh real login, overview/subscriptions/payments,
two existing cards and normal logout PASS; no test messages or manual business mutations.
Exact39caf062 recovery source: all4 CI PASS; native attempt2 artifact independently verifies351 tests/0 skips
and5 sandbox cases. Attempt1's349/2 prerequisite refusals remain evidence, not erased or counted as PASS.
373-file capsules independently verified on OWNER/NL1. New operation ha02-forward-20261127-panel01 opens only
the fresh generation/authority; support archive621009b8 is unchanged. Independent IPC/NL1/history readback and
completed-operation repeat PASS without restart. All21 records retained, cursor4, queue0; no data rollback.
Notifications and both user collectors have completed successful normal and automatic invocations; only our
holds removed, all three timers enabled/active/waiting. Separate3+12 inventory,14 probe and33 support markers
remain unchanged, NOT settled. Gate.drain remains strict; no common HA capture or new overlay was installed.
That restoration handoff is complete: mandatory owner-collectors-b7f4cbd2 and compatible8b9355db tooling
are installed and accepted. The console/publisher step is also installed; NEXT is remaining host manual/external writers.
Do not edit the accepted panel01 operation or reuse the pre-boot plan. Console verification must check
the support runtime-directory mount before startup; restoration did NOT fix or prove automatic reboot startup.
Custody remains separate and nonblocking.
[Recovery evidence](releases/2026-11-27-control-ha-owner-resume.md).

**Historical27 November00:05CET /26 November23:05UTC — continuation after laptop power loss.**
Reboot invalidates the earlier live-process observations: support is failed/78 (cause not
yet independently read), notifications failed; console5ce82415 is stopped/127 with a Docker
mount error for missing `/run/family-connect-support`. Publisher50de6f25 and PostgreSQL are healthy.
Root access is unavailable: `sudo -n` requires interactive authentication; no privileged
recovery, collector replacement or console/publisher activation was attempted this turn.
Installed collector source remains192343eb; mandatory binding file is absent, not commissioned.
Exactb7f4cbd2: all5 CI PASS; downloaded native artifact15158386237 independently verifies
342 tests/0 skips and5 disposable sandbox cases;34 narrow local checks PASS.
Both12-file candidates3af9fbf9/35158514 independently match7a91d127; installed census remains2/12.
Two user timers (readonly-monitor/network-probe) are deliberately held, still enabled,
to stop accumulating failures during the outage; their services exited without signals.
Inventory retains the original3 UNKNOWN byte/mtime-identical plus12 additional markers;
probe retains14. Both strict drains refuse UNSETTLED_OPERATION, no markers changed.
This is NOT external-dispatch settlement, normal resume or common capture. Root authentication
and linked boot recovery are prerequisites within the same OWNER/all-writer NEXT.
[Exact state, evidence and resume order](releases/2026-11-27-control-ha-owner-resume.md).

**HA-02 component/candidate history (current runtime above):** stopped-support принят владельцем в заявленном scope.
Ближайший результат — установленный OWNER/all-writer barrier, затем свежий общий
capture → independent verify → normal resume; e4eace1a — только история.
Custody: Joker, NL2 и KeePassXC известны; история проекта называет Family-Connect.kdbx.
Уточняются только фактическая off-laptop copy и laptop-loss recovery;
custody не ограничена USB и не блокирует engineering.
[Исторический checkpoint](releases/2026-11-26-control-ha-owner-all-writer.md).
На26 November Direct-ORM guard был подготовлен, ещё не установлен. Full94fe9760 CI выявил20 связанных standalone/package
отказов; тогда установка не выполнялась. Исправлены Django-free cleanup, общий scope двух import paths
и reviewed helper pins:383 panel/101 standalone + native image activation/revert PASS;
329 OWNER/gate checks ранее PASS. Все4 workflow точного7a91d127 PASS;
full-pytest artifact15153881426 независимо сверён, failure/error IDs пусты.
Тогдашние support bindings и cursor/queue были повторно проверены; рабочие контейнеры тогда не изменялись.
**21:42–21:43UTC: root collector barrier установлен и независимо проверен.**
4 exact files192343eb; gate внутри /var/lib/fc-support-bindings, без изменения unit permissions.
Оба oneshot и direct API отказали75 при закрытии; exact projection bytes совпали.
Затем оба oneshot success/0, timers enabled/active/waiting; повтор operation без redispatch.
Native CI192343eb:342/0 skips +3 sandbox PASS, артефакт отдельно сверён;
Все5 workflow точного192343eb PASS, включая phase0 и Linux internal/preview.
Первый отказ EROFS и проверенный откат сохранены как история, не замаскированы.
Support/IPC21:43 PASS: прежняя authority/generation,21 records/12 messages, cursor4/jobs0.
Collector CLI теперь различает закрытый gate(75), invalid gate(78) и source/IPC failure(1);
69 focused и6 root checks повторены. Код сам по себе не заменяет source/runtime readback.
Host inventory/probe CLI: fresh admission-only75; markers3/0 unchanged, timer holds не вводились.
Inventory drain остаётся UNSETTLED_OPERATION; это НЕ общий OWNER/all-writer или coherent capture.
Сейф не открывался; внешний backup/recovery не подтверждён.
The former192343eb missing-gate/source-only checkpoint is [history](releases/2026-11-26-control-ha-owner-all-writer.md#mandatory-installed-binding-correction--source-qualification).
It is superseded by the accepted b7f4cbd2/8b9355db installation at the top of this status.

**26 November18:52UTC — real stopped-support snapshot verified; linked resume complete.**
Joker назначен HA signer/хранителем independent pins/floors; NL2 parent
`/opt/apps/family_connect/ha-recovery/` выбран для ciphertext. Это не одобрение checkpoint.
Read-only preflight: root0700,37.5GB free, historical kit сохранён. Внешнего носителя
не обнаружено; только внутренний Micron2300 NVMe. Ключи не создавались, transfer не выполнен.
Получен private component e4eace1a…:86 entries/494713 bytes,16 pre-stop/current markers,
UNKNOWN сохранён; closed/drained lock interval18:46:52.496839–18:46:53.730133UTC.
Отдельный reader точных bytes/полноты/связей PASS; это НЕ full/encrypted fleet kit.
Source2f4f83dd:4 exact-SHA CI PASS, native342/0 skips, artifact bytes отдельно сверены.
Штатный stop после remote reclosure сохранён; первый post-exit UNSAFE_CONTROL_FILE отказ
retained/reconciled без повторного signal. Ordinary Gate.drain неизменён.
Support PID1051719 active/running, новая authority04fb7553…/generation0b21197a…;
повтор resume не изменил PID. NL1 PID3705/100%/768MiB сохранён, IPC/readback PASS.
21 records/12 сообщений, cursor4/jobs0, прежние markers/authority и60 original records сохранены.
Notifications18:50:15–16UTC success/0; timer enabled/active/waiting. Собственные EX locks сняты.
OWNER common gate всё ещё не установлен: свежий GET-only readback2/10 matches; manual/direct ORM open.
[Контракт, ограничения и retained failures](releases/2026-11-26-control-ha-stopped-support.md).
**Один NEXT:** реальный coherent encrypted RU/NL1/NL2/OWNER capture, independent reader и normal resume;
его prerequisites — установленный OWNER/all-writer gate и общий интервал с проверенным stopped support.
External key medium нужен для custody, но не блокирует engineering. Full isolated restore NOT_RUN.

## Accepted working resume — retained baseline

**26 November17:38UTC — OWNER support/notifications возобновлены, повторный readback успешен.**
Штатный локальный password dialog и root-readback выполнены в одной PTY; sudoers/polkit неизменны.
Сохранены60 root-plan files, units/journals и startup records. Read-only probe под fc-support:
START_AUTHORITY_CHANGED — authority предыдущего boot/PID3790078; файл доступен, archive621009b8 совпал.
Причина notifications — отсутствующий IPC socket (ENOENT) до SSH collection; после resume штатный
oneshot завершён success/0, timer enabled/active/waiting. Support PID757814 active/running/NRestarts0,
новая process authority и linked generation98aaff11…; повтор recovery без рестарта подтверждён.
Archive621009b8 неизменён. Source14d4dfad: все9 exact-SHA CI PASS; native323 PASS/0 skips,
artifact bytes проверены отдельно. Actual-root synthetic OWNER/NL1 qualification PASS.
NL1 PID3705 не перезапускался; лимиты100%/768MiB сохранены, remote admission OPEN_LOCAL_ONLY.
21 records/12 сообщений, cursor4/jobs0 и исторические markers сохранены; обновился только support-bindings.
Все60 прежних root records неизменны. Startup refusal receipt установлен. Два controller refusal
сохранены и reconciled. Corrected source0e4e85b5:7 exact-SHA CI PASS/native331 PASS/0 skips;
370 source files сверены на OWNER/NL1, только для следующей новой операции; working pins14d4dfad сохранены.
Повторный independent readback17:35UTC подтверждает те же PID/authority/generation и IPC.
Notifications: позднейший timer-driven run17:38:19–17:38:20UTC success/0; timer active/waiting.
Отдельно проверены28 recovery evidence files и preparation44 references; это НЕ coherent backup/HA trust.
[Причины, retained failures и gate](releases/2026-11-26-control-ha-owner-boot-resume.md).
Предпосылки coherent capture: OWNER/manual writer coverage и independent trust/custody.
Historical handoff принят, WORKERS_REMAIN UNPROVEN; полный machine-loss restore ещё NOT_RUN.

## Earlier census checkpoint — retained preparation, not current liveness

**26 November14:49UTC — HA-02 продолжен; новый OWNER restart отказ, coherent capture не принят.**
Прежний census10:45–10:47 сохранён, свежие RU/NL1/NL2/OWNER observations14:38–14:47 получены.
OWNER reboot12:04:08UTC: support failed/exit78, notifications failed; PID3790078 больше не жив.
Archive621009b8 совпадает; три panel containers healthy. NL1 PID3705,100%CPU/768MiB,
readback OPEN_LOCAL_ONLY/work0/capture=false. RU4 schemas совпадают с v1+handoff-v2;
OWNER common gate не установлен, match2/10 source/container. Root plan недоступен:
`sudo -n` требует интерактивную аутентификацию. Разрешение есть, технического root-доступа нет.
Feature diagnostic конкретного отказа+bounded evidence:55 PASS/0 skips,26 lockfile pins совпадают.
Checkpoint `d35db9d97a5088b15183c26ce4e0459053f71cb8` pushed/remote-SHA verified; main docs only.
Private preparation24 files проверена отдельным reader, НЕ coherent encrypted kit/independent trust.
[Отчёт, точные препятствия, custody proposal и rollback](releases/2026-11-26-control-ha-coherent-resume.md).
Тогдашний следующий результат: актуальный coherent encrypted RU/NL1/NL2/OWNER capture с независимым reader
и штатным resume; ближайшая предпосылка — root-readback и guarded OWNER recovery в новой
допустимой generation, без обхода reservation/UNKNOWN. Full isolated restore ещё NOT_RUN.
Принятый handoff сохраняется; WORKERS_REMAIN UNPROVEN. Три HA-02 критерия partial; onboarding OPEN.

## Accepted support checkpoint — historical observation, not current liveness

**26 November01:29UTC — рабочий OWNER ↔ NL1 support handoff принят независимым readback.**
Исполняемый source/CI SHA `57c19b1ccc5f97b650ed1e2382c40286bec7c950`: все четыре применимых
workflow PASS, включая CPython3.14/GIL native275 PASS/0 skips. Старый OWNER2022541 штатно
завершился с exit0, workers0; три полных non-atomic census содержат только main, без расхождений.
Установлен отдельный v2 archive621009b8, candidate PID3790078; NL1 PID3705 не перезапускался.
Reservation/witness аутентифицированно потреблён, admission=OPEN_LOCAL_ONLY, capture=false.
Сохранены21 records,7 исторических UNKNOWN, notification cursor4; рабочая очередь была и остаётся пустой.
[Приёмка, CI, rollback и пределы доказательств](releases/2026-11-26-control-ha-joint-support.md).
Историческая причина WORKERS_REMAIN не доказана; controlled native-tail/join-start исправления
не выдаются за её восстановление. Необратимый отказ фиксируется как terminal78, не вечный waiting75.
Перед handoff два отказа NL1 deadline сохранены; ограниченные ресурсы mailbox увеличены с25% CPU/512MiB
до100% CPU/768MiB при проверенном запасе RAM, без рестарта и увеличения5s deadline. Старые планы сохранены.
Совместные interruption/reclosure/recovery и pause с непустой очередью квалифицированы на изолированных
actual-root OWNER/NL1 identities; рабочий rollback не выполнялся, текущие данные не откатывались.
Выбранная миграция support завершена; три прежних критерия HA-02 остаются partial, isolated replication PASS.
Единственный следующий результат: доказанная готовность актуальных inputs/all writers к coherent capture
в существующем HA-02, без обхода UNKNOWN/authorization gates. Он в этой сессии не начат.
FLEET-PRODUCTION-ONBOARDING-1 остаётся OPEN; HA-03/public release/catalog/signing не выполнялись.

Feature docs checkpoint `ede03b9f4f27a38747fad42ef412515850b22575` pushed/remote-SHA verified; tested/installed source remains57c19b1c. Main is documentation-only.

## Previous working queue — history, not an active NEXT

**26 November00:22UTC — root OWNER ↔ NL1 joint qualification PASS; working namespace/wakeup qualified.**
Exact9a1a5509 native CI45726816731 PASS; other applicable checks still pending, not accepted as PASS.
Working NL1 read-only probe proves main-loop scheduling delay54.483s. A PID/start-bound, caught-handler
wakeup now services the existing SSH/remote_exec channel without increasing its5s deadline; controlled
blocked-Event tests2 PASS, actual-root OWNER/NL1 complete procedure1 PASS78.50s. Root requests remain
separate from service-owned responses within the existing writable namespace. Working services unchanged.
New exact-SHA CI and guarded working installation/readback remain mandatory; no capture permission.

Feature `351f5e34277bb2e2929b36c282f036f0d86874c6` pushed/remote-SHA verified; main is documentation-only.

## Previous checkpoint — history, not a second NEXT

**25 November23:38UTC — joint v2 native qualification PASS; working acceptance remains open.**
[Coupled procedure, controlled causes, exact CI and installed state](releases/2026-11-26-control-ha-joint-support.md).
42 joint/native runtime tests PASS/0 skips on v2; actual-root/fc-support5 PASS with working OWNER unchanged.
Earlier full native248 PASS applies before the v2 delta. Candidate621009b8 has a separate immutable v2
contract; original v1 and19-file baseline remain unchanged. Neither candidate is installed.
Original WORKERS_REMAIN task identity remains unproven. Separate CI thread-start/join and systemd
unit-collection accounting failures have controlled reproductions; no assertion or native task is ignored.
Terminal78 retains cause/evidence and forbids witness/open/capture/candidate and old-writer restart.
Exacteb86e856 native/readiness/phase0-host PASS; Linux control and Docker FAIL. Diagnostic UID/package
corrections pass51 checks/1 explicit skip; new exact-SHA CI and actual cross-host qualification remain.
OWNER PID2022541/0 restarts; NL1 PID3705/0 restarts and original unit hashes. NL1 NeedDaemonReload=yes,
but all normalized Service directives match loaded values; no reload performed.
One next result: complete qualified coupled OWNER↔NL1 installation/readback, not another helper PASS.
Three HA-02 gates remain partial; isolated replication PASS; FLEET-PRODUCTION-ONBOARDING-1 remains open.

Feature checkpoint `c4cc510f83e3ae3d3dc667c307dabebed150b5f1` pushed; remote SHA verified.

## Исторические checkpoint — не текущие NEXT

**25 November21:59UTC — HA-02 стабилизация shutdown/terminal и CI; общий handoff НЕ завершён.**
Feature `f6c6171e022fbf2b671e7c950671a556a7fdeb79` опубликован, remote SHA проверен.
[Причина/пределы доказательств, CI и точный остаток](releases/2026-11-25-control-ha-support-stabilization.md).
Старые WORKERS_REMAIN receipts/JUnit сохранены; историческая причина не доказана.
Управляемый native-tail сценарий исправлен ожиданием завершения принадлежащих процессу workers,
а irreversible error фиксируется как MANUAL_RECONCILIATION_REQUIRED/exit78 без restart-loop.
Исправлены контексты Python/UID/БД/runtime и исторические overlay inputs; исходные contract pins сохранены.
На текущем SHA phase0/control и отдельный314/GIL zero-skip native job выполняются, не PASS.
Read-only OWNER/NL1: PID2022541/3705,0 рестартов,19/4 source pins неизменны. Кандидат9d7bf840
НЕ установлен, mailbox не открыт, reservation/7UNKNOWN не сняты. Main остаётся navigation-only.
Один следующий результат — совместный resumable handoff/reclosure/recovery, применимый CI,
затем разрешённая рабочая установка/readback. Три прежних критерия HA-02 остаются открыты частично;
изолированная репликация PASS, FLEET-PRODUCTION-ONBOARDING-1 не закрыт.

## Сохранённые checkpoint — история, не параллельные NEXT

**25 November — обязательный итог модернизации принят владельцем.**
[FLEET-PRODUCTION-ONBOARDING-1](releases/2026-11-25-fleet-onboarding-requirement.md):
VPS → IP, защищённый доступ и роли → штатный ввод → проверенный активный узел.
[Полный контракт и 12 критериев](https://github.com/Joker20380/family_connect/blob/1a9d84c9af8f38e4d51c991bc34c7ec67962ff71/docs/fleet-production-onboarding.md).
REQUIREMENT_ACCEPTED / IMPLEMENTATION_PENDING: требуется рабочая регистрация, реальный
трафик и публикация без правки кода/новой сборки совместимого клиента, безопасный повтор
и замена. Feature checkpoint `1a9d84c9` опубликован и проверен.
Текущий HA-02 и четыре его результата сохраняются; сквозной ввод обязателен для итоговой
приёмки всей модернизации.

**25 November20:39UTC — OWNER witness/rollback reservation checkpoint; native exit refusal retained.**
Feature595acebe pushed/remote-SHA verified.57 distinct local cases and3 actual-root/fc-support cases
pass across scoped runs/0 skips; one failed root attempt remains retained, not hidden by its retry.
[Exact evidence, failure and next selected work](releases/2026-11-24-control-ha-installed-recovery.md#owner-replacement-witness-and-retained-exit-refusal--25-november).
Independent quiescent/commit/persistence/manager exit/live-candidate checks bind to the mailbox ticket,
plan and support identity. Durable shared-lock reservation blocks legacy rollback after issuance,
including controller death; neither an OWNER sample nor a restarted mailbox opens admission.
Root recheck passes but the earlier irreversible WORKERS_REMAIN before final persistence is unexplained.
Next: diagnose that retained native thread/task refusal, then pair live NL1 hold/startup/current-PID
adoption with authenticated witness consumption and combined opening/reclosure/failure recovery.
Working OWNER PID2022541/19 sources/unit/process/interpreter prestate unchanged; NL1 observed PID3705,
both0 restarts. No working injection/stop/product write; candidate9d7bf840 NOT installed, seven unknowns
retained. GUI authentication worked/sudo invalidated; no further owner action now. No RU/NL2/container,
HA-03/version or onboarding implementation. Remaining activation/readback/writers/coherent capture/
independent trust/custody/approval/recovery keep the same three HA-02 gates partial, replication PASS
in isolation. Main remains navigation-only; do not remove reservation markers to bypass recovery.

At the preceding startup/restart checkpoint:

**25 November20:12UTC — mailbox startup/restart defaults closed, qualified in isolation.**
Featurea39c74b9 pushed/remote-SHA verified.104 tests PASS/0 skips and actual NL1 fc-mailbox UID996/
GID982/systemd/native-RNS qualification. Guard installation precedes destination publication; one
deliberate lab SIGKILL/automatic restart keeps support closed and refuses the previous opening ticket.
Another sender continues; a fresh local ticket works and three retained rows reopen.
[Exact evidence and non-activation boundary](releases/2026-11-24-control-ha-installed-recovery.md#mailbox-startup-and-restart-fence--25-november).
The working unit is NOT changed: NL1 PID3705/0 restarts/native/RNS source/unit/process pins unchanged;
OWNER observed active PID2022541/0 restarts. Lab exited0/removed. Next within the same settlement gate:
paired NL1 startup-unit/manifest installation and existing-PID hold adoption, independent OWNER
quiescence/exit/replacement-commit proof bound to the live mailbox ticket, combined failure/recovery.
Expected OWNER/plan hashes are not exit evidence; LOCAL_QUALIFICATION_ONLY is not production approval.
Candidate9d7bf840 unchanged/NOT installed; seven unknowns retained. No working injection/stop/policy/
product write, RU/NL2/container operation, HA-03/version change or extra owner action now. Then authorized
activation/readback, remaining writers, coherent capture and independent trusted recovery. Same three
HA-02 gates partial, isolated replication PASS; main remains navigation-only.

At the preceding outcome-census checkpoint:

**25 November18:39UTC — read-only OWNER/NL1 support outcome census: OBSERVED_UNFENCED.**
Feature5e898ad8 ordinarily pushed/remote-SHA verified.12 local messages/2 request links;
7 retained outgoing envelopes absent from NL1,0 extra sender rows,0 retained incoming raw ACKs.
Local recipient-stored/relayed statuses do not turn these absences into independent settlement.
[Paired evidence,26 tests and native late-commit counterexample](releases/2026-11-24-control-ha-installed-recovery.md#independent-support-outcome-census--25-november).
26 tests PASS/0 skips; native relay can commit after sender disconnect and an empty observation,
while recipient purge/retention produce indistinguishable absence. Activation/capture gates remain unmet.
OWNER PID2022541 and NL1 mailbox PID3705 retain0 restarts/source/unit bindings. No injection,
stop, replay or product write; candidate9d7bf840 NOT installed. GUI access works, password not
captured; terminal closed/sudo invalidated. No additional owner input requested now.
Next: independent support-scoped NL1 admission/drain for delayed PUT/purge callbacks, bound to
OWNER quiescent generation and replacement commit; preserve historical unknowns. This is the
existing settlement gate, not a new stage. Then authorized activation/readback, remaining writers,
coherent capture and independent trusted recovery. Three HA-02 gates partial; replication PASS
in isolation. No RU/NL2/container operation, HA-03 or public-version change.

At the preceding replacement-supervisor checkpoint:

**25 November18:24UTC — independent support replacement/rollback supervisor qualified in isolation.**
Feature76b32e35 is ordinarily pushed/remote-SHA verified; main remains navigation-only.
16 user-systemd plus2 actual-root/fc-support tests PASS/0 skips: six crash boundaries, independent
supervisor restart, old exit0 with RemainAfterExit=no, paired archive/kill policy, native persistence
beyond41s and code/config rollback retaining newly committed encrypted data and legacy uncertainty.
[Evidence, retained failures and remaining gate](releases/2026-11-24-control-ha-installed-recovery.md#independent-support-replacement-supervisor--25-november).
Working PID2022541/19 sources/3 units/15 fields/interpreter digest/0 restarts unchanged;
candidate9d7bf840 unchanged, NOT installed. No working injection, signal, stop or upgrade.
GUI sudo succeeds without password capture/permanent privilege; terminal closed/timestamp invalidated.
Next: independent old-support external-outcome reconciliation and fresh prestate, then authorized
OWNER activation and installed UID/source/gate/sandbox readback. Preserved uncertainty is not
settlement or capture permission. Remaining manual/OWNER writers, coherent capture and independent
trust/custody/approval/full recovery remain. Three HA-02 gates partial, isolated replication PASS.
No RU/NL/container operation, HA-03 or version change. No additional owner input requested now.

At the preceding isolated-final-exit checkpoint:

**25 November17:52UTC — isolated old-support final persistence/exit qualification PASS.**
Implementation547f51ee and mergec92b735d are pushed; feature head remote-SHA verified. Parallel fleet
onboarding requirements are preserved through ordinary merge, without force/rebase or scope expansion.
82 tests PASS/0 skips plus actual fc-support/installed-interpreter/systemd fixture: final native write
held beyond41s, exit0/0 restarts/empty cgroup and fresh decrypted-store/native-state readback PASS.
[Mechanism, retained failed attempts and next boundary](releases/2026-11-24-control-ha-installed-recovery.md#isolated-support-final-exit--25-november).
Before exact controller commit, expiry restores admission; afterward failures park it closed rather
than retry persistence, resume old IPC or kill writers. Working PID2022541/19 sources/3 units/15 fields/
interpreter digest/0 restarts remain unchanged. Candidate9d7bf840 NOT installed; no live callback/stop.
GUI authentication works; password not captured, terminal closed/sudo invalidated, no permanent access.
Next: qualify resumable independent replacement and paired source/unit installation plus code/config-only
rollback on current data, retaining old gate uncertainty and external settlement. Then installed
UID/source/gate/sandbox, remaining manual/OWNER writers, coherent capture and independent trust/custody/
approval/full recovery. Three HA-02 gates partial; isolated replication PASS. No owner input needed now,
RU/NL/container operations, HA-03 or public version changes in this checkpoint.

At the preceding working reversible-pause checkpoint:

**25 November17:32UTC — working old-support application/RNS idle pause and restoration PASS.**
Feature1f339eb3 is pushed/remote-SHA verified.120 tests PASS/0 skips plus actual fc-support systemd
fixture: native writer retained beyond41s and fresh saved-ratchet readback. Working probe takes
51.464s, parks3 producer/1 inbound loops after delivery/queued/descendant work, then restores all
hooks/admission. No interruption of the old periodic sleep or delivery cancellation.
[Actual result, failures and rollback](releases/2026-11-24-control-ha-installed-recovery.md#working-support-rns-quiescence--25-november).
PID2022541/0 restarts,19 sources/3 unit files/15 fields/interpreter digest remain unchanged;
malformed IPC works before/after. GUI authentication succeeds without password capture or permanent
privilege. Candidate rebuilt, NOT installed; no final exit flush/stop or capture permission.
Next: independently supervised irreversible commit through final persistence/fsync/store close,
old-process exit/replacement and code/config-only rollback, preserving data and unresolved outcomes.
Then installed UID/source/gate/sandbox and remaining manual/OWNER coverage, coherent capture and
independent current trust/custody/approval/full recovery. Same three HA-02 gates partial; isolated
replication PASS. No RU/NL contact, container requalification, HA-03, public version change or new ETA.

At the preceding installed-shape candidate checkpoint:

**25 November — OWNER access restored; pinned support candidate qualified, not installed.**
Owner authenticated through a local GUI password dialog; privileged readback and a separate system
fixture now succeed. No password captured, permanent privilege or sudoers/polkit change; normal
sudo expiry/session scope applies. Featurea2807348 is pushed/remote-SHA verified. The exact installed
support shape preserves16 modules, changes3/adds3;36 tests PASS/0 skips plus installed-UID/interpreter
systemd stop beyond41s and fresh encrypted-store readback PASS.
[Candidate, evidence, failures and rollback limits](releases/2026-11-24-control-ha-installed-recovery.md#authenticated-owner-support-candidate--25-november).
At16:00UTC working support retains PID2022541/all19 sources/original argv/3 unit files,0 restarts;
the three OWNER containers remain healthy with unchanged PIDs/images. No working support deployment,
RU/NL contact or public version change. Next: qualified legacy-support admission/drain with independent
rollback supervision and Reticulum background persistence closure, not a force-stop or another
authorization request. Installed manual/OWNER coverage, coherent capture and independent trust/custody/
recovery remain; isolated replication PASS and the same three HA-02 gates partial. No HA-03/new ETA.

At the preceding operator-CLI checkpoint:

**25 November — three manual operator CLI admission boundaries qualified; not installed.**
Feature171014ad is pushed/remote-SHA verified; all17 restricted/support/notices CLI actions gain
admission before private/store access, retained through commits/publication/close, with uncertainty
after interrupted or partly successful work.211 focused tests PASS/0 skips,89 new; isolated native
archives refuse/recover outside checkout. [Scope, evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#manual-operator-admission--25-november).
This is source-only: commands without `--capture-gate` remain ungated; installed CLI/forced-command
binding and remaining manual writers are still open. At15:39UTC support PID2022541/all19 sources/
unit fields and all three healthy OWNER container PIDs/images remain unchanged,0 restarts.
`sudo -n` again requires interactive authentication, blocking already authorized support activation.
No RU/NL contact or deployment/version/public artifact change in this continuation. Next: privileged
guarded support transition/runtime closure, installed/manual coverage and OWNER integration, then
coherent fleet capture and independent trust/custody/full recovery. Same three HA-02 gates partial;
replication PASS in isolation. No HA-03 or new ETA.

At the preceding support-lifecycle checkpoint:

**25 November — support graceful-stop source qualified, not installed.**
Feature54d91ee3 is pushed/remote-SHA verified.106 focused checks PASS/0 skips on final source;
actual systemd stop preserves delivery/child beyond the old31s/40s deadlines, then closes safely.
The support-only reader now finishes inside admission; repeated termination and gate-busy store
close do not bypass draining. [Qualification, technical blocker and rollback](releases/2026-11-24-control-ha-installed-recovery.md#support-managed-worker-stop--25-november).
Working support PID2022541 remains active without a gate; three OWNER containers are healthy,
0 restarts. Installation is not done: `sudo -n` requires interactive authentication. Already
granted owner authorization does not supply that missing technical access. RU receiver remains
active PID476518/0 restarts at15:25UTC; no NL/public-version changes. Next: privileged guarded
support transition/runtime closure, manual writers and OWNER integration, then coherent fleet
capture and independent trust/custody/recovery. Three HA-02 gates partial; isolated replication
PASS. No automatic failover or newly supported ETA.

At the preceding installed-receiver checkpoint:

**25 November15:09UTC — RU receiver replacement installed; independent readback PASS.**
Feature0394542a is pushed/remote-SHA verified; source qualification is05edd4be. At15:08:03UTC
old PID43082 has exited naturally after local drain and new PID476518 serves the exact
58c5fde9 maintenance overlay with its gate and paired graceful stop settings. Independent
15:09:39UTC verification:400/503/400 admission probes,30s stable active/running,0 restarts,
original archive/15 unit files retained, one unresolved legacy marker. No data rewind.
[Actual installation,88 checks plus24-case final rerun, guard and rollback](releases/2026-11-24-control-ha-installed-recovery.md#paired-ru-receiver-installed--25-november).
Native automatic rollback/controller-death tests pass; production rollback was not needed.
This receiver task is COMPLETE, not all HA-02. Next: support/manual/OWNER integration and
old remote-effect reconciliation; full fleet capture, independent custody/trust/approval and
final recovery remain. Replication PASS in isolation, three gates partial. No NL/public version
change, client E2E acceptance, automatic failover or newly validated completion date.

At the preceding legacy-bridge checkpoint:

**25 November14:29UTC — legacy drain bridge qualified; reversible RU admission probe PASS.**
Featureae1b9e5c is pushed/remote-SHA verified. CPython3.14 main-thread execution pauses the old
accept loop and joins existing handlers; native stop tests also join retention before loop exit.
64 focused tests PASS/0 skips,19 new. Child/partial-export completion, incomplete headers,
deadline rollback, replay and launcher failures covered without forced process termination.
[Actual RU result, limitations and rollback](releases/2026-11-24-control-ha-installed-recovery.md#legacy-http-main-thread-bridge--25-november).
Live probe at14:29:12UTC returns to the same PID43082/archive/unit,0 restarts; loopback HTTP
responds as before. Only private bridge/evidence files staged: no service stop or replacement,
unit policy/version change or NL contact. Old external uncertainty remains explicitly unresolved.
Next: rollback-guarded paired receiver replacement/activation, then remaining support/manual/
OWNER coverage, fleet coherent capture and independent custody/trust/approval/full recovery.
HA-02 still has replication PASS in isolation and three partial gates. No measured ETA or
automatic failover; the former1–2-day estimate is not a validated completion schedule.

At the preceding installed-shape checkpoint:

**25 November13:56UTC — installed-shape receiver candidate qualified, not installed.**
Featuref9520616 is pushed/remote-SHA verified. The pinned maintenance overlay changes only6
installed members and adds2 helpers, removes none and preserves the other38 entries byte-for-byte.
Legacy access/payment/routing implementations and SQLite schemas are not replaced by current
canonical adapters.171 focused tests PASS/0 skips, including two archive-bound runners with
the same129 legacy cases passing on both installed baseline and candidate. Native exports,
child-command/ACK uncertainty and actual user-systemd graceful stop also pass.
[Exact scope, evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#installed-shape-receiver-candidate--25-november).
RU readback: same PID43082/archive, active/0 restarts, old ungated control-group TERM/90s policy;
no install/restart. OWNER healthy/0 restarts and both collector timers active; no NL contact.
Next: close legacy receiver admission and independently settle old handlers/children before
activating the paired archive/unit. Support/manual coverage, guarded OWNER integration, fleet,
coherent capture, independent custody/trust/approval and final recovery remain. Stage2 is not
complete: replication PASS in isolation, three gates partial; no automatic failover/version change.

At the preceding HTTP-lifecycle checkpoint:

**25 November13:34UTC — receiving HTTP graceful stop qualified, not installed.**
Featuread39881b is pushed/remote-SHA verified. Actual RU readback binds the old archive/unit:
active, no capture gate, default SIGTERM/control-group stop with90s timeout. A restart could
interrupt admitted requests and child commands; a thread-count sample is not settlement.
New lifecycle closes the listener and joins admitted requests and both retention workers;
paired candidate systemd settings preserve children and disable forced timeout termination.
269 focused tests PASS/0 skips,12 new; actual user-systemd stop, child completion, native exports,
failure/death/lost ACK, retention and closed-package lifecycle tested.
[Actual installed boundary, evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#receiving-http-drain--25-november).
No RU restart/deployment: full candidate differs in21 existing Python members, adds3/removes1.
Follow-up RU PID/archive unchanged, active/0 restarts; OWNER healthy/0 restarts, timers active.
Next: installed-shape delta qualification and legacy admission/old-work settlement before
activation; support/manual coverage and guarded OWNER integration remain. Replication PASS
in isolation, three HA-02 gates partial. No HA-03, automatic failover or version change.

At the preceding receiving-export checkpoint:

**25 November13:14UTC — receiving notice-export uncertainty repaired and qualified.**
Featureabdce540 is pushed/remote-SHA verified. Reproduced the old bug: a caught second-file
export failure left v1 present/v2 absent but removed pending and incorrectly allowed drain.
Both outputs now share one SQLite transaction/time, with file and directory fsync; any export/
commit failure retains uncertainty.146 focused tests PASS/0 skips,18 new, including actual HTTP,
TCP reset, receiver process death and isolated closed-package export. Candidate built, not installed.
[Reproduction, evidence, rollout and rollback](releases/2026-11-24-control-ha-installed-recovery.md#receiving-notice-export--25-november).
Working OWNER images remain healthy with0 restarts, both collector timers active. No remote
hosts contacted, live notice files changed or main implementation merged. This fixes a receiving
source gap, not settlement of old ungated work or complete capture. Next: receiver adoption with
independent old-work settlement, remaining support/manual coverage and guarded OWNER integration.
Fleet participation, coherent capture, custody/trust/approval and final recovery remain in HA-02:
replication PASS in isolation, three gates partial. No HA-03, automatic failover or version bump.

At the preceding publication-database checkpoint:

**25 November12:31UTC — working publication database boundary verified with both admission guards.**
Featureb7930ba4 is pushed/remote-SHA verified.226 focused tests PASS/0 skips,49 new. A dedicated
PostgreSQL17 transaction refuses unfinished publication COMMIT, including after sender death;
server-side expiry releases its locks on controller stall/death. The composed working publisher
hold + console TCP lease + PG fence succeeds; explicit ROLLBACK, all three original OWNER
runtimes healthy with0 restarts, six helpers removed, both collector timers active.
[Evidence, reconciled first abort and rollback](releases/2026-11-24-control-ha-installed-recovery.md#publication-database-boundary--25-november).
No product row updates, permanent install, main implementation merge, remote operation or version
change. The short database boundary is complete, not remote publication/support/manual settlement
or capture permission. Next: that external settlement gap, then real gate/runtime attestation and
guarded startup/abort. Remaining fleet participation, coherent capture, independent custody/trust/
approval and final current recovery remain. Replication PASS; same three partial HA-02 gates.
No HA-03 cutover or automatic RU-independent failover.

At the preceding console-ingress checkpoint:

**25 November11:58UTC — working console TCP admission/restore verified.**
Feature720a1a94 is pushed/remote-SHA verified.175 focused tests PASS/0 skips,63 new; four native
cases cover in-flight completion, controller SIGKILL, table collision and lost helper response.
A scoped kernel-expiring rule briefly rejects new console connections, without stopping workers.
Working health200 before/after; both OWNER containers healthy, unchanged runtime/configuration,
0 restarts, both collector timers active. Temporary table/helpers removed. No persistent image/
config install, container stop/start, remote service or client version change; main sources untouched.
[Working receipt, rollback and failure boundary](releases/2026-11-24-control-ha-installed-recovery.md#console-tcp-admission--25-november).
Console TCP admission, publisher dispatch inhibition and stopped replacement are complete
components, not complete OWNER drain. Next: independent publication/support/manual settlement,
then real gate/runtime attestation and guarded startup/abort. Remaining fleet participation,
coherent capture, independent custody/approval and final recovery remain open. Replication PASS;
same three partial HA-02 gates, no HA-03 cutover or automatic RU-independent failover.

At the preceding publisher-dispatcher checkpoint:

**25 November07:49UTC — working publisher dispatcher hold/resume verified.**
Feature4597e672 is pushed/remote-SHA verified.159 focused tests PASS/0 skips,47 new;4 native
Docker cases preserve an in-flight child commit and recover from guardian death/stall or
rescue death. Real-process controller SIGKILL and timeout/rollback cases also pass.
The working publisher scheduler pauses for one second and resumes; its children are not
stopped. Both OWNER containers remain healthy with unchanged configuration/runtime and0
restarts; both collector timers active. No image/config install, container stop/start or
version change. Main implementation remains untouched.
[Working receipt, limitations and rollback](releases/2026-11-24-control-ha-installed-recovery.md#publisher-dispatcher-hold--25-november).
Publisher dispatch inhibition and stopped replacement/revert are complete components, not
complete OWNER drain. Next: close console ingress and independently settle publication/support/
manual effects, then gate/runtime/startup/abort integration. Remaining fleet participation,
coherent capture, independent custody/approval and final recovery stay open. Replication PASS;
same three partial HA-02 gates, no HA-03 cutover or automatic RU-independent failover.

At the preceding working-collector checkpoint:
**25 November01:00UTC — two working workstation collectors installed and verified.**
Featurea1452aa1 is pushed/remote-SHA verified; source93f4ce3c adds probe runtime-base selection.
Inventory updates5 files in its existing runtime; probe runs a9-file capsule with unchanged
main runtime/config/state base. Main implementation sources remain untouched. Both actual user
services succeed01:00:50–01:01:00 with0 pending markers; both timers active again. Follow-up
RU/NL1/NL2 inventory and technical metadata imports succeed.68 source/package checks plus6
filesystem fault/revert cases and5 isolated rollback cases PASS. At01:12:34–01:12:45UTC actual
running collector identities/runtime/gates match; two sealed guardians confirm a120.511ms joint
interval, both installed CLIs refuse75, guardians reaped, pending0, original timers restored.
No data copied; this qualifies only the two host collectors, not arbitrary container imports.
A first real attempt rolls back completely on dynamic systemd ExecStart metadata;
source/drop-in/timer restoration verified before retry.
[Installed versions, failures, receipts and exact rollback](releases/2026-11-24-control-ha-installed-recovery.md#working-collector-installation--25-november).
Owner's latest continuation authorizes HA-02 installation/bounded operational changes; older
NL read-only restrictions below are historical. Existing console namespaces read successfully
inside the unprivileged container, no host escalation. No container restart/image change or
remote service/client version change. Next: remaining OWNER/RU/NL/manual/transport participants,
coherent capture, independent custody/approval and final recovery. Replication PASS;3 gates partial.

At the preceding signing checkpoint:
**25 November UTC — offline checkpoint owner-signing workflow implemented.**
Feature67d39095 is pushed/remote-SHA verified. Review/sign/verify CLI checks independent request/
public-key pins, explicit offline scope, external sequence floor, freshness and private files.
Wire protocol/full verifier unchanged; native CLI and full material-verifier interoperability
PASS.231 tests PASS/0 skips,73 new cases;26 control/identity pins match.
[Workflow, failure handling and remaining trust boundary](releases/2026-11-24-control-ha-installed-recovery.md#offline-owner-signing--25-november-workflow).
No real key created/read/enrolled, actual checkpoint signed, working OWNER/RU/NL service/config,
image or version change. Signature validity does not establish independent approval, coherent
capture or full material validation. No automatic authority enrolment or replay-floor update.
The signing-tool code gap is closed; real signer/pin/floor custody and owner approval of a fresh
coherent checkpoint remain unperformed. Installed participant bindings/work settlement, approved
capture and final independent recovery remain. Console namespace access remains unqualified;
no privilege bypass. Working-NL changes remain outside scope. Replication PASS; same three
gates partial. Preserve prior publication/overlay/cross-mount evidence, not repeat stands/new ETA.

At the preceding collector-admission checkpoint:
**24 November — standalone OWNER collector admission implemented; activation matrix recorded.**
HA sourceb5dce8de is pushed/remote-SHA verified. Inventory/probe cycles and manual inventory
writes now use opt-in admission; caught Docker failures, killed collectors and late external
commits retain uncertainty through fallback/retry.117 tests PASS/0 skips,29 new cases. Synthetic
SQLite/process fixtures are not installed OWNER PostgreSQL acceptance. No server connection,
deployment, image build, unit/configuration or version change.
Next: exact workstation/OWNER/RU/NL gate/runtime bindings and manual/transport participation
decision, then approved joint capture and independent custody/recovery. Docker exec does not
inherit the host gate automatically; working-NL changes remain outside current authorization.
Replication PASS; same three HA-02 gates partial. Do not repeat this collector implementation
or completed NL2 diagnosis as new gates. [Source, proposal and rollback](releases/2026-11-24-control-ha-installed-recovery.md#standalone-collector-admission--source-only).

At the preceding lifecycle checkpoint:
**24 November — NL2 manager-wide reload cause established; no reload.**
HA source58a82d47 is pushed/remote-SHA verified. Reviewed Ubuntu255.4-1ubuntu8.18 logic and the
fileless -.slice witness identify the manager-wide unit_file_state_outdated flag at22:23:59UTC.
36 candidates are absent in the same manager mount/root view. This corrects the earlier unproven
inference that specific AWG/TCP files differ; full unit/runtime equivalence is still unapproved.
The past triggering operation is unknown, not a new acceptance gate. Four scoped NL2 services
active/running with unchanged identities/no jobs around the observation.44 diagnosis tests PASS/
0 skips. No RU/NL1 access, reload, working-service/deployment/version change or veto relaxation.
Next: actual writer/lifecycle/collector/manual bindings and explicit joint activation proposal,
including approved disposition of the host-wide flag, then coherent interval and independent
custody/recovery. Diagnosis complete; no repeat census as a new gate. Replication PASS; three
HA-02 gates partial. [Cause, limits and safe next scope](releases/2026-11-24-control-ha-installed-recovery.md#nl2-manager-wide-reload-cause--no-mutation).

**24 November — selected NL service environments match; diagnostic hook tested in isolation.**
HA sourced76df5cf is pushed/remote-SHA verified. Read-only21:35:59–21:36:00UTC checks match three
selected process variables on NL1 and one on NL2;11 other names per process remain unqualified.
Both scoped restricted-bootstrap services are active/running; this is not a whole-fleet health
claim. Exact NL1 stop-post passes seven synthetic cases, but invalid input/storage may return
zero without a report. Its success is not capture/transaction-completion proof.162 tests PASS/
0 skips,70 new cases. NL2 NeedDaemonReload=yes remains unexplained; no reload/helper dispatch,
working-service/deployment/version change. Next: remaining runtime/helper/AWG settlement and
collector/manual coverage, concrete joint activation/capture proposal, coherent interval and
independent approval/custody/final recovery. Replication PASS; three fixed HA-02 gates partial.
[Findings, remaining limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#selected-environment-and-diagnostic-stop-post--no-activation).

**24 November — mailbox reader cleanup now fails closed; no deployment.**
HA source0eccb9e3 is pushed/remote-SHA verified. A timed join no longer counts as completed
cleanup when its reader is alive; all teardown stages are attempted after errors. Terminal
failure cannot be hidden by route fallback and preserves the guarded support-operation marker.
Real local TCP/RNS relay/recipient ACK and native Unix cleanup pass.153 focused tests PASS/0 skips,
16 new cases;19 provenance checks PASS, one pre-existing announcement-pin failure documented.
Linux package import PASS with system GI/pinned dependencies, not GUI/device acceptance.
No RU/NL connection, installed service, deployment or version change. Next: remaining native
helper/environment/stop-post, AWG/runtime/collector/manual bindings and concrete joint activation/
capture proposal; then coherent interval and independent approval/custody/final recovery.
Replication PASS; three fixed HA-02 gates partial, no new stage or ETA.
[Exact source, test limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#mailbox-reader-cleanup--native-local-proof).

**24 November — asynchronous support-worker admission implemented in source; not deployed.**
HA sourcea6e8a019 is pushed/remote-SHA verified. Panel IPC success no longer serves as the only
source-level boundary: opt-in worker gate covers initialization, requests/bindings/enqueue,
notification/outbox mutations, periodic scheduling and background exchange through close.
Caught failures/process death retain pending; retry cannot erase it. Closed source kit includes
the helper/shared gate.123 tests PASS/0 skips,20 new cases;17 locked package versions match.
No RU/NL access, working-service, key, deployment or version change. Native tests use synthetic
state/transport, not installed-runtime acceptance. Next: native helper/environment/stop-post and
AWG/mailbox/support completion/bindings, collector/manual coverage and the approved joint
activation/capture proposal; then coherent interval and independent approval/custody/recovery.
Replication PASS; three existing HA-02 gates partial. Fixed completion map documents the remainder;
unsupported1–2/2–4 day estimates are withdrawn, not a new rolling deadline.
[Implementation, limits, completion map and rollback](releases/2026-11-24-control-ha-installed-recovery.md#support-worker-admission--source-only).

**24 November — NL1 cache experiment and NL2 selected-setting comparison complete; no activation.**
HA source63f5abad is pushed/remote-SHA verified. Four retained NL1 caches match source without
execution; actual Python3.14.4 UID979/root stand20:32:29UTC proves source fallback versus cache
reads. Temporary fixture removed, interpreter pins unchanged, no live cache chmod. NL2's14
selected loaded/disk settings match; no applicable disk drop-ins found. NeedDaemonReload=yes
persists, exact cause unknown. The old strict NL1 inventory refusal is unchanged; neither finding
is full runtime acceptance.190 tests PASS/0 skips plus native stand PASS. No working-service,
deployment or version change. Next: full helper/runtime/environment/stop-post and remaining
AWG/mailbox/support settlement, bounded manual-write coordination, approved activation/real
coherent interval and independent approval/custody/final recovery. Replication PASS; three HA-02
gates partial. Earlier entries are checkpoint history, not simultaneous active NEXTs.
[Evidence, limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#cache-and-selected-unit-qualification--supplementary-proof).

**24 November — actual NL profile runtime/sudo/unit bindings observed; services unchanged.**
HA source413d48b9 is pushed/remote-SHA verified. At20:13:20–20:13:23UTC both configured
restricted-bootstrap units are loaded/active/running. Actual Python3.14.4/UID979 on NL1,
3.12.3/UID993 on NL2; sudo allows only each pinned zero-argument helper as root. NL2's534-file
site inventory/five dependency RECORDs and17 external script pins verify without package imports.
NL1 strict inventory refuses root-only0700 cryptography bytecode cache; not proof of service failure.
NL1 has13 unit drop-ins/ExecStopPost. NL2 NeedDaemonReload=yes is retained, not a proof of changed
command bytes or permission to reload. No chmod/helper dispatch/service/deployment/version change.
135 tests PASS/0 skips. Next: exact runtime/unit qualification limits and remaining external
completion, then approved gates/real coherent interval and independent approval/custody/recovery.
Do not repeat this census. Replication PASS; three HA-02 gates partial.
[Observed limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#profile-runtime-bindings--observed-limits).

**24 November — open renewal transactions now block source-level capture admission.**
HA source1f494b5f is pushed/remote-SHA verified. Read-only NL1/NL2 profile source/config/helper
closure binds14 renewal modules each and their API. A successful RPC can leave an ACQUIRED
journal; opt-in guardian schema2 now pins config/state/native lock, refuses that state and holds
the native lock through final ACK/deadline.264 tests PASS/0 skips. Exact installed lock/acquire
code passes the isolated root+UID993 stand19:36:58UTC, on synthetic state/config, not live helpers.
Both journals appear idle19:38:13UTC; no live lock acquired, no coherent-capture permit inferred.
No deployment/service/SSH/key/version change; guardian2c37bdb7 is local/unapproved/uninstalled.
Next: actual runtime/sudo/unit bindings, remaining AWG/mailbox/support external completion and
bounded manual-write coordination, then approved activation/latency/capture and final recovery.
Do not repeat this source-chain/lock stand. Replication PASS; three HA-02 gates partial.
[Implementation and exact limits](releases/2026-11-24-control-ha-installed-recovery.md#native-renewal-settlement--successful-rpc-is-not-completion).

**24 November — restricted-profile wrapper admission implemented; isolated stand PASS.**
HA source9830aab8 is pushed/remote-SHA verified. Actual NL1/NL2 wrapper/archive pins are
observed read-only. New opt-in `profile-launcher` preserves wrapper guards, Python path,
flags, cwd and cleaned environment while executing a sealed snapshot archive. Admission
lasts through final exit; death/broken replies retain uncertainty.186 tests PASS/0 skips.
Exact wrapper bytes under UID979/993 pass18:50:08–18:50:12UTC in an isolated container,
with synthetic archives/Python3.13.15, not installed dependencies or product data.
No deployment, SSH/key/service/config/version change. Capsule4e9ab90f is local only.
Next: actual dependency/config/helper closure and independent external completion for
resolved routes, bounded manual-write coordination, then real latency/coherent capture.
Do not repeat the SSH census or wrapper stand. Replication PASS; three HA-02 gates partial.
[Implementation, limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#profile-wrapper-admission--isolated-binding).

**24 November — SSH binding gap narrowed; manual product writes still require coordination.**
HA sourcee59b2d6a is pushed/remote-SHA verified.18:18:48–18:18:51UTC read-only checks on
RU/NL1/NL2 cover14 known accounts and four named connection contexts, with equal repeats.
The tested on-disk policy has no ForceCommand; root has2/1/1 configured keys without
per-key commands. Both restricted-account commands are included.112 focused tests PASS/0 skips.
This is not loaded-daemon attestation, login testing or a capture permit. No keys, SSH settings,
services, databases, images or versions changed; recovery SSH and paid-watch remain untouched.
Next: bind installed receiver sources, coordinate a bounded manual-write/deployment pause
without removing root access, settle external operations and qualify real capture latency.
Do not repeat this observer or deploy source candidates silently. Independent image/live-config
approval, coherent capture and current trust/custody/final recovery remain; replication PASS,
three HA-02 blocks partial. [Evidence and decision](releases/2026-11-24-control-ha-installed-recovery.md#ssh-dispatch-bindings--read-only-observation).

**24 November — OWNER image upgrade and data-preserving revert pass in isolation.**
HA source26cbde01 is pushed and remote-SHA verified. Two locally built candidates preserve
the installed base image config/dependencies; exact installed startup commands and identities
pass old → candidate → old on disposable state. Final native PASS18:02:31–18:04:00UTC;
161 focused tests PASS/0 skips. Post-upgrade PostgreSQL/SQLite writes, migration set and
unsettled-operation evidence survive rollback. Separate gates retain0700/0600 and existing UIDs.
Working OWNER images/configurations remain unchanged; no RU/NL access or production deployment.
Next: remaining fleet/manual writer bindings and external settlement/real latency, then coherent
capture, independent current approval/custody and final combined recovery. Candidate image/live
gate-config approval is still required before working-container replacement. The empty-queue
stand does not qualify live publisher shutdown. Replication PASS; three HA-02 blocks partial.
[Evidence and rollback boundary](releases/2026-11-24-control-ha-installed-recovery.md#owner-image-upgrade--isolated-revert).

**24 November — installed OWNER sources bound; configuration-only admission enablement refused.**
HA sourcef7859b1e is pushed and remote-SHA verified.17:38:42UTC GET-only inspection confirms
both installed images lack the two admission modules; six of eight present scoped files
differ from candidate, only two shims match. All ten paths resolve to declared read-only
rootfs; neither service configures a gate. Source/config observations agree;108 tests PASS.
No sampled retained Docker exec, but future manual dispatch remains open. No source import,
exec, lock, service/image/policy/version change, RU/NL access or deployment occurred.
Next: qualify exact OWNER image/gate activation and revert against these bindings, then
remaining fleet/manual coverage, external settlement/latency, coherent capture and final
independently approved recovery. Do not merely set the gate environment variable or repeat
this observation as readiness. Replication PASS; three HA-02 blocks remain partial.
[Decision, evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#installed-owner-sources--read-only-binding).

**24 November — pinned guardian launch qualified in isolation; no deployment.**
HA source7a6d77cf is pushed and remote-SHA verified. Separate-UID guardians now launch
from sealed approved bytes with fixed argv/environment, exact identity/namespace/map/
runtime/gate checks and owned-child cleanup. A stdlib bootstrap verifies before importing;
root launch refuses ordinary checkout imports.179 tests PASS/0 skips; real UID10001/1000
root-bootstrap stand PASS17:29:37–17:29:42UTC. No production service/config/mount/policy/
version change or RU/NL access. Actual installed workloads still have no configured gate.
Next: approve actual workload bindings/manual coverage, settle external work and qualify
real latency, then coherent fleet capture/independent trust/custody/final recovery.
Do not rebuild joint drain or its pinned launch. Replication PASS; three HA-02 blocks partial.
[Evidence, limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#pinned-guardian-launch--isolated-qualification).

**24 November — separate-UID joint drain qualified in isolation; no deployment.**
HA source4758969f is pushed and remote-SHA verified. Separate guardians jointly hold
per-UID gates without widening0700/0600 or changing service identities. Kernel credentials,
exact gate inodes, common clock/overlap and final completion ACKs prevent false acceptance.
120 tests PASS/0 skips; real UID10001/1000 + two SQLite stores PASS. Coordinator death/
stop releases in observed0.288s/1.873s on the isolated stand, not a production latency claim.
No working service/image/config/mount/policy/version change or RU/NL access occurred.
Next: approved actual bindings and guardian launch/manual coverage, independent external
settlement and real latency, then coherent capture/approval/custody/final recovery.
The per-UID joint interval is now qualified locally; replication PASS, three HA-02 gates partial.
[Checks, limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#joint-owner-drain--isolated-qualification).

**24 November — installed OWNER admission bindings checked; no live changes.**
HA source552f0ed8 is pushed and remote-SHA verified. Actual console/publisher host
identities are10001/1000; neither container configures the admission gate. Installed
images remain5ce82415/50de6f25. A GET-only preflight records redacted configuration,
identity and mount bindings without Docker exec, server access or service changes.
104 focused tests PASS/0 skips; matching observations never permit capture.
Next: qualify identity-preserving joint drain of separate OWNER gates in isolation,
then finish actual/manual bindings, external settlement/latency and the existing coherent
capture/approval/custody/final recovery gates. Do not weaken permissions or change service
identities as a shortcut. Replication PASS; the same three HA-02 blocks remain partial.
[Actual result and rollback](releases/2026-11-24-control-ha-installed-recovery.md#installed-owner-admission-bindings--read-only).

**24 November — pinned SSH/receiver admission implemented; no live changes.**
HA source4dcfdb72 is pushed and remote-SHA verified. An explicit sealed-source launcher
holds admission across AWG/mailbox/snapshot/fleet-agent native child lifetime; early ACK
or parent death does not falsely settle the operation. Direct renewal dispatch supports
the gate and retains caught failures. Existing native artifacts/SSH routes stay unchanged.
Final regression300 PASS/1 accepted-native skip/1 reproduced pre-existing failure
deselected;22 separate root-only snapshot cases remain unqualified. Unchanged native
AWG/mailbox probes PASS in an isolated container with simulated engine commands,
including partial file write/DB rollback. No hosts, services, policies or versions changed.
Next: effective installed participation/bypasses, approved source/config/UID/mount binding,
external completion/latency and coherent capture/independent approval/final recovery.
Replication PASS; the same three HA-02 gates remain partial.
[Exact checks, limitations and rollback](releases/2026-11-24-control-ha-installed-recovery.md#receiver-admission--source-only).

**24 November — OWNER admission implemented; no live changes.**
HA sourcee225db60 is pushed and remote-SHA verified. Opt-in OWNER admission now encloses
dynamic Django requests/session saves, management commands, synthetic registry writes,
system-message publication/PG queue commit and support IPC. Caught failures/process death
retain uncertainty; closed admission refuses before work. Default remains off.
Full panel suite350 PASS/0 skips on disposable real PostgreSQL; core gate31 PASS;
local Python3.13 Docker build/runtime probes PASS, including wrong-UID refusal.
No host, installed image, Compose/mount, service, policy or version changes. Remaining at that checkpoint:
forced-SSH/receiver/direct dispatch, effective bindings/UIDs, external completion/latency,
overlapping capture and independent approval/custody/final recovery. Replication PASS;
the same three HA-02 gates remain partial. Do not repeat completed OWNER source/NL2 checks.
[Exact scope, limits and rollback](releases/2026-11-24-control-ha-installed-recovery.md#owner-admission--source-only).

**24 November — pinned renewal admission implemented; no live changes.**
HA sourced8aabdcf is pushed and remote-SHA verified. An explicit isolated-Python capsule
launcher gates offline/online renewal, node CLI and scheduled credential/directory work;
it verifies exact sources/API before native execution. Caught SSH failures remain uncertain
after successful retry. Legacy invocation stays ungated; existing SSH routes are unchanged.
319 tests PASS/1 optional native skip/22 root-SSH cases deselected; retained-adapter set
305 PASS/8 optional PG skips (overlap, not summed). No hosts, services, policies or versions
changed. Remaining at that checkpoint: forced-SSH/direct receivers and OWNER writers, effective bindings,
remote completion/latency, coherent capture and independent approval/custody/final recovery.
Replication PASS; three HA-02 gates remain partial.
[Exact scope and rollback](releases/2026-11-24-control-ha-installed-recovery.md#pinned-renewal-admission--source-only).

**24 November — scheduler/payment admission implemented; no live changes.**
HA sourcefd378475 is pushed and remote-SHA verified. Chat-sync holds admission through
support publication; paid-reconcile through the node cycle; paid CLI through DB commit.
Lost/malformed prepare ACKs retain uncertainty even after canonical rollback or successful
retry. Closed deterministic scheduler archives and paid-operator inclusion are tested under
isolated Python.200 focused tests PASS,0 skips; final package/budget set39 PASS. Additional
historical packaging22 PASS/4 failures, all reproduced on unchanged1015ac5e; pins preserved.
No hosts, services/watchdogs, live payments, versions or catalogs changed. Next: remaining
credential/restricted renewal, operator/SSH/receiver and OWNER writers; effective bindings,
external completion and load qualification before coherent capture. Replication PASS;
three HA-02 gates remain partial. [Exact scope and rollback](releases/2026-11-24-control-ha-installed-recovery.md#scheduler-and-payment-admission--source-only).

**24 November — admission/drain source implemented; no live deployment.**
HA feature commit1015ac5e is pushed and remote-SHA verified. Opt-in local gate covers
HTTP/routing admin, two retention threads and product admin/legacy-worker child. It closes
new admission, drains admitted work and preserves uncertainty after writer death or failed
external completion. A separate guardian releases on EOF/death/deadline;5s drain/2s hold/
7s total under normal kernel scheduling.170 focused tests PASS,0 skips; broader307 PASS/
93 optional-PG skips/3 old fixture failures, reproduced unchanged on0e282c34.
No server access, service change, capture or version bump. Extra synchronous I/O still
needs RU load/latency qualification. Next: remaining schedulers/SSH/OWNER writers and
effective bindings/external completion, then overlapping capture. Replication PASS;
three HA-02 gates remain partial. [Implementation and rollback](releases/2026-11-24-control-ha-installed-recovery.md#local-admission-and-drain--source-only).

**24 November14:38–14:44UTC — scoped writer preflight completed; coherent capture still open.**
Source/tests/report0e282c34 is pushed and remote-SHA verified on the HA feature branch.
32/9/5 RU/NL1/NL2 units, explicit account/cron/SSH dispatchers and scoped cgroup/lock
observations are checked without changing services. NL1/NL2 remain active and unchanged;
RU chat-sync completes during observation. RU AWG failed/TCP inactive/paid-reconcile failed
states match the morning census, not a new observation-induced outage; no restart attempted.
Five scoped RU/OWNER containers run;24 retained Docker ExecIDs are all non-running, not
24 pending commands. Empty samples do not fence future dispatch.62 focused tests PASS.
Next: qualify coordinated admission close/drain/overlapping capture/automatic release,
without stopping watchdog/deny enforcement. Same three HA-02 partial gates; no cutover.
[Exact boundary and rollback](releases/2026-11-24-control-ha-installed-recovery.md#writer-boundary-observation--14381444utc).

**24 November14:12UTC — actual isolated NL2 recovery PASS; final checks14:20UTC.**
Source/report e353ff85 is pushed and remote-SHA verified. Publishedd85cccb2 runner restores
the accepted toolkit and canonical/three-node/worker/mailbox state on NL2 with no Docker,
package installation, RU connection, live volume or recovery-process network. All native
results exactly match retained readback; wrong-key input refuses in a fresh isolated unit.
Five production-service states/PIDs/invocations/restart counters and21 original custody
inputs are unchanged; zero recovery units remain. Seven encrypted capsules, pinned runtime/
toolkit and runner source are retained on NL2; no persistent custody keys.50 focused tests PASS.
Practical host/tool availability is no longer pending. Independent off-laptop key/access
custody, coherent capture/approval and final complete recovery remain; no HA-03/cutover.
[Actual evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-nl2-recovery--1412utc).

**24 November13:53UTC — owner confirms NL scope; live prerequisite probes complete.**
Owner “да” authorizes current NL1/NL2 HA-02 checks and isolated recovery without changes
to working services. AGENTS is corrected; the host question below is resolved. Strict-pinned
SSH works on both. NL2 has1.54GB available RAM/38.12GB free disk and zero10s full memory/I/O
pressure; NL1 has0.84GB available RAM/nonzero pressure and is not selected for recovery.
Existing namespaces/cgroup-v2 work; no Docker/bubblewrap/umoci. A bounded native systemd
runner is prepared on the feature branch (50 tests PASS); actual recovery remains pending.
No package installation or production-service change. [Evidence](releases/2026-11-24-control-ha-installed-recovery.md#owner-confirmation-and-current-preflight).

**24 November13:50UTC — HA-02 next live action needs host-scope confirmation.**
Current owner instructions name the retired NL186.246.45.246; collector and retained
fleet evidence name NL1 185.10.158.212 / NL2 185.10.158.196 instead. Confirm these two
targets for scoped HA-02 preflight/isolated recovery before substituting hosts. No new
SSH, capacity result, transfer, service change or completed recovery gate. Do not contact
the retired/excluded addresses or infer that current NL resources are unavailable.
Replication remains PASS; the same three HA-02 blocks remain partial.
[Evidence and continuation](releases/2026-11-24-control-ha-installed-recovery.md#next-live-action--host-scope-reconciliation).

**24 November12:31:38UTC — actual cold recovery source/dependency readback PASS.**
Authoritative source/reportbcb005a1 is pushed and remote-SHA verified on the metadata branch;
execution source8acc6bd2 retains419 source files and28 hash-locked wheels. A fresh image venv
validates610 canonical rows,207 RU/NL receiver decisions/82 allocations,3 worker jobs and
mailbox authority without network, Docker, working checkout or developer venv. Changed kit/
custody pins refuse in fresh namespaces; originals unchanged.242 tests PASS,0 skips.
This closes the explicit tooling/Python-dependency gap, not recovery-host OS/off-site custody,
independent approval, coherent all-writer capture or final joint recovery. No service/version
change, deployment or HA-03. Replication PASS; three HA-02 acceptance blocks remain partial.
[Evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-cold-recovery-source-and-dependencies).

**24 November12:06UTC — source publication reconciliation COMPLETE.**
Merge9aac6e16e2a4b786baf2d4e7cff5ad7ae613dd4b is pushed to main and remote-SHA verified;
the previous74-local/300-remote divergence is resolved without rewriting either history.
Ten pending files are privately preserved and safely checkpointed; new historical reports
omit tester/device identifiers.47 focused tests and44-document/741-link checks PASS.
HA-02 source2ea128af remains separately pushed/verified on its feature branch. No deployment,
new version/release/catalog publication or HA-03 activation. Current HA-02 gates below remain.
[Scope, verification and rollback](releases/2026-11-24-source-reconciliation.md).

**24 November11:43UTC — OWNER image-loss cold bootstrap PASS.**
Source2ea128afc147be1fc6725223f22ba2c4ddd5a0a8 is pushed and remote-SHA verified.
Three exact images recover from encrypted custody without Docker/registry/working source;
native console/publisher dependencies and PG17.11 synthetic restart/restore pass. Independent
native authenticated readback passes11:45UTC.71 tests,0 skips. Original containers unchanged;
owned processes stopped, no version/service change. This closes retained OWNER image
availability, not bare-metal/off-site/full-state recovery. The same three HA-02 acceptance
blocks remain partial: current trust, coherent capture and complete recovery; replication PASS.
[Evidence, prerequisites and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-owner-image-cold-bootstrap).

**24 November11:10UTC — actual canonical/OWNER/legacy joint qualification PASS.**
Source7b2fd1e1a42ac17b12f7b8709fca430a217dcf4a is pushed and remote-SHA verified.
The native panel accepts69 devices/4 paid events;39-table post-ACK restore, duplicate
handling, conflict/generation refusal and pre-ACK stale-copy refusal pass.50 synthetic
and4 legacy identities stay separate; no external dispatch.103 real-PG tests,0 skips.
Original OWNER containers/capsules unchanged; owned lab resources removed, no live/version
change. Stage2 still has three partial acceptance blocks: independent current trust,
coherent all-writer capture and complete machine-loss/final recovery; replication is PASS.
[Exact evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-canonicalownerlegacy-integration).

**24 November09:57UTC — actual canonical/three-node integration PASS.**
Source0ea7dbd54f16e5cecf12b81d0ea32a35afc9d2a7 is pushed and remote-SHA verified.
207 original-timestamp PostgreSQL decisions match all RU/NL1/NL2 caches and82 allocator
bindings. Fresh restore repeats parity; one LABORATORY revocation survives receiver
reconstruction and post-ACK PG restore. Old allow/stale dump/old import are refused.
109 focused real-PG tests PASS,0 skips. Original capsules/OWNER containers unchanged;
no SSH, live write, service/version/deployment change. HA-02 remains IN_PROGRESS for
worker/OWNER joint recovery, coherent all-writer/dispatcher capture, machine-loss source/
image custody and independent forward trust. [Evidence/rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-canonicalthree-node-integration).

**24 November09:37UTC — actual canonical PostgreSQL recovery PASS.**
Source475e260bf6d1fde7ef2a9f14e9d960a53e7cecad is pushed/remote-SHA verified. The retained
610-row snapshot imports into49 PG tables; crash/fresh restore and recovery after a new
laboratory enrollment ACK pass. Stale dump, old import and consumed-proof replay are refused.
Native alias/admission/PEM/referral/sender/routing integration preserves66 mapped/3 new device
identities without changing old adapter strictness or handoff history.249 real-PG tests PASS,
0 skips. No production writes, version/deployment change or service restart; lab resources removed.
HA-02 remains IN_PROGRESS for joint component integration, coherent all-writer/dispatcher
capture, complete source/image custody and independent trust. [Evidence/rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-native-canonical-pg-recovery).

**24 November09:17UTC — OWNER runtime/synthetic recovery PASS.**
Authoritative source699ac9b179754995687cb4dbd68b816a09785520 is pushed/remote-SHA verified.
The24.374ms bounded barrier retains20 exact runtime files and9 tables/223 rows. Fresh-process
encrypted readback and pinned native console-image checks pass: all row digests/paid projection,
140 alias resolutions and3 paid expiry denials. No network/PG/publisher call, original volume
mount or existing-container restart.76 focused tests PASS; no release/version/deployment.
HA-02 remains IN_PROGRESS: native composite integration, coherent PG/synthetic/canonical/
all-writer/dispatcher capture and independent trust. OWNER custody is not pending again.
[Actual evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-owner-runtime-recovery).

**24 November08:43UTC — legacy-worker recovery PASS; OWNER runtime census recorded.**
Authoritative source37230214f7d54a511dbb84b3449cc9de7d309de8 is pushed/remote-SHA verified.
Encrypted fresh-process recovery restores19 files,13 tables/58 rows and one persisted peer
intent after a41.191ms barrier. Native retry/restart/expiry checks preserve all12 non-outbox
tables on a separate copy; no Docker gateway commands, worker restart or version change.
206 regression tests PASS;612 source documentation links/0 errors. RU AWG/TCP remain
failed/inactive; paid-watch restart churn was observed before capture, not repaired here.
OWNER follow-up locates its effective configuration/HMAC/aliases/token and a separate
9-table/223-row synthetic SQLite store; this is census, not another recovery PASS.
HA-02 remains IN_PROGRESS: OWNER runtime/synthetic custody, native composite integration,
coherent all-writer/dispatcher capture and independent trust. Completed local worker/node/
mailbox/PG slices are not repeated as pending. [Evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-worker-and-owner-runtime-census).

**24 November08:10/08:18UTC — node and mailbox authority recovery PASS.**
Authoritative source1d014f71342b6d7b904f45052955a1d22cd6a16c is pushed/remote-SHA verified.
Actual RU/NL1/NL2 encrypted readback restores24 files,82 peer allocations and207 receiver
decisions; native duplicate/terminal-denial/lease-clock checks pass. NL2 sequence floor8
is retained despite7 peers; the next offline allocation is9. Barriers40.119/36.184/5.020ms.
NL1 mailbox restores9 authority files, sequence456216 and56 dynamic/3 static members after
an8.170ms lock; node key/bootstrap/marker, replay-floor and expiry checks pass. No service
stop/start, production restore, spool replay, version/cutover or public release.146 focused
tests PASS. Observed states/PIDs/counters are unchanged: NL AWG/TCP stay active; RU AWG
failed/TCP inactive already before this operation. That failure is not presented as fixed.
HA-02 remains IN_PROGRESS: legacy-worker/panel-runtime, native composite integration,
coherent writer/dispatcher capture and independent forward trust remain. Worker census
finds13 tables/58 rows, not a restored worker. Do not repeat completed node/mailbox slices.
[Current source/evidence/rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-node-and-mailbox-authority).

**24 November07:22/07:38UTC — actual external files and OWNER database restored.**
Authoritative source246e160bbae3eb861be68858a901faf089c98780 is pushed and remote-SHA
verified on the implementation branch. Three encrypted capsules restore8,731 exact files
(62,193,541 bytes);9,660 unchanged observations bracket the52.099ms RU SQLite point:
34 tables/610 rows restored. Source/API, issuer/profile keys, CRL, routing and current
archive bindings pass.108 focused tests PASS; native aliases retain66 known plus3 new
device identities without regeneration; old all-mapped adapter integration remains open.
Separately OWNER PG restores39 tables/25 sequences,37 retained-data tables/1,907,455 rows
and3 consent floors; every table row hash matches. Metadata observations/GeoIP are excluded.
The networkless lab container/volume are removed; original service/container states remain
unchanged. No deployment/version/cutover. HA-02 remains IN_PROGRESS: receiver/allocator,
legacy worker, panel-runtime custody, complete writer/queue fencing and independent forward
trust are still open. [Current evidence/rollback](releases/2026-11-24-control-ha-installed-recovery.md#actual-external-files-and-owner-database).

**24 November04:58UTC — authorized live capture and privacy-safe off-RU restore PASS.**
Owner confirmation removes the earlier live-capture permission blocker; no PG cutover
is authorized. Authoritative sourcee90f8f1565d42d07484f7687c1019cfd9761835c is pushed and
remote-SHA verified on the metadata branch. Actual four-store barrier61.694ms; encrypted
off-RU restore34 tables/609 rows, closed handoff1/2/1/1/1 and consent/replay floors only.
Metadata observations/free-page payloads are excluded; earlier raw observation-bearing
temporary copies and keys were removed after qualification.79 focused tests PASS /0 skips.
RU/NL1/NL2 observed service states/PIDs/invocations/restarts unchanged; no stop or cutover.
HA-02 remains IN_PROGRESS: full external authority/history/receiver/mailbox/legacy-worker
and OWNER-panel coherent recovery is still unqualified. No version or release change.
[Current source, actual evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#authorized-live-capture-and-privacy-safe-restoration).
This supersedes the permission-pending statements in the historical checkpoints below.

**24 November — encrypted49-table recovery source pushed.**
Authoritative sourceafe4812e7c12dfd83b22cc50659c35152208d700 is pushed/remote-SHA verified
on the existing metadata branch.555 focused tests /0 failures/errors/skips PASS, including
fresh-process import from the signed encrypted archive after removing its synthetic source.
Issuer/referral recovery, crash/current restore and stale-copy refusal pass; actual full
off-node DR and live capture remain unqualified. No production changes. HA-02 stays
IN_PROGRESS; the owner decision on the limited live-capture/checkpoint path is still
pending. [Source evidence and rollback](releases/2026-11-24-control-ha-installed-recovery.md#encrypted-recovery-follow-up).
Previous main navigation77d5076b remains local after non-fast-forward rejection; the
implementation branch is published and original root work is preserved.

**Earlier24 November — source and live-scope decision boundary.**
Documentation sourceb4ffddf22bcb45583648efadcdd8a89023e7d18b pushed/remote-SHA verified;
runtime candidate remains64ba58ee, not deployed. Additional read-only account/system-cron
and OWNER queue evidence is recorded in the authoritative report: selected account cron
absent, no literal Family Connect references in8/9/11 sampled system-cron files; OWNER
schema39 tables,7 APPLIED operator requests,0 fleet operations,1 published message.
These are bounded observations, not a fence. Explicit owner decision is needed before
crossing the earlier no-service-stop/no-server-change boundary for a qualified live
capture/new current checkpoint. All HA-02 remains selected and IN_PROGRESS; barrier
and full real off-node recovery are still technical gates. No signer or live permit
was invented, and no server mutation occurred. Main navigation commit9c6520b6 was
rejected non-fast-forward; source branch is pushed, original root work preserved.

**24 November — CONTROL-HA: installed schemas and49-table recovery qualified in isolation.**
Authoritative source advanced to64ba58ee110b1c2ebb7fb3f2661f6badcea10d60, pushed and
remote-SHA verified on `feature/device-technical-metadata-20261115` in the metadata worktree.
Read-only fleet census identified five additional handoff authority/history/floor tables;
source7c8a5747 pins their exact22 definitions. Source63ecb859 preserves them in the same
PG import transaction, refuses unsettled/broken/regressing state and makes retention
read-only.199 import/census tests plus28 guards PASS /0 skips; native49-table crash,
independent PG restore, stale-copy refusal and extended strict Patroni fault run PASS.
Source64ba58ee extends observational coverage: all32/9/5 fleet units observed; eight
old pressure units are transient/no main or control PID at sample, not masked units.
Root key literal candidates1/3/2 and absent root crontabs observed. OWNER-local console,
postgres and system_publisher are running/healthy; no queue or credential payload export.
39 census guards PASS /0 skips. These are observations, not all-writer/traffic acceptance.
HA-02 remains IN_PROGRESS: actual-current approval/custody, complete writer/coherent
capture and full real off-node recovery remain open. A synthetic key is not owner consent;
the earlier forward-only approval excluded service stops/server changes. No live barrier,
service/container mutation, deployment, release/version change or PostgreSQL cutover.
Current schemas are34 application tables; the laboratory PG target has49 tables including
markers/receipts. RU dependence persists. Original dirty root work remains preserved;
this divergent main is navigation-only, not the implementation branch.
[Source commits, evidence, remaining work and rollback](releases/2026-11-24-control-ha-installed-recovery.md).

**24 November — CONTROL-HA репликационный стенд принят; выбрано завершение всего HA-02.**
Source9034163db7370803e1d008ed9678e3107d27cec0 pushed/remote-SHA verified on the
metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Owner: «дальше. работай до завершения 2 этапа». All four existing HA-02 criteria now
selected; earlier journal-only selection is superseded, not production cutover.
Two full PostgreSQL17.11/Patroni4.1.5/etcd3.7.4 fault runs PASS: primary loss/return,
DCS minority/majority and return, no-sync COMMIT blocking and canceled-wait protection.
Native test found a false success after PostgreSQL WARNING01000 on canceled synchronous
commit. Canonical PG connection now closes/reports uncertainty, never a durable ACK;
original operation is reconciled after recovery, consumed proof/stale import refuse.
905 SQLite/PostgreSQL contracts +28 guards PASS /0 skips;44tables/91acknowledged rows
exact across copies. Seven source docs/1010links and whitespace PASS.
Stage2 remains IN_PROGRESS. Three criteria remain: actual-current authorization/history
custody; installed schemas/all writers and coherent capture; independent full recovery.
Next is installed-state/writer census without service stops. Live barrier still requires
scoped abort/recovery paths. No SSH/deployment/writer stop/version change in this checkpoint.
Console5ce82415, RU HTTP4e2df679, NL GeoIP22 November, Android126/catalog9 unchanged.
RU dependence persists; HA-03 fencing, HA-04 failover and HA-05 cutover follow HA-02.
Old main remains navigation only; original work preserved, prior push non-fast-forward.
[Current source, tests, remaining gates and rollback](releases/2026-11-24-control-ha-replication.md).

**24 November — CONTROL-HA forward-checkpoint contract implemented offline.**
Owner explicitly approved development without service stops or server changes.
Source38a3ac27c524a37631be81b88d3dff00749b72e4 pushed/remote-SHA verified on the
metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Separate domain-signed current-state contract binds encrypted recovery/full opaque
history, source/config/issuer/publications, checkpoint/expiry and an offline-only action.
Independent request pin and sequence/CRL floors required. Old approval remains unknown,
old equality checks unchanged; no retroactive consent, production signer or resume API.
Native post-renewal issuance survives source removal: isolated registry rejects consumed
proof and accepts a fresh one.251 tests PASS /3 optional PostgreSQL skips;75 new tests
have zero skips.5 source docs/963 local links and whitespace PASS.
Selected task IN_PROGRESS, no longer waiting for the development decision. Actual-current
source/publication bindings, coherent capture and full recovery still unqualified.
Same four stage2 blocks; production still depends on RU. No queued block selected.
No SSH/deployment/service/policy/version changes or fresh fleet-health claim.
Console5ce82415, RU HTTP4e2df679, NL GeoIP22 November, Android126/catalog9 unchanged.
Old main is navigation only; original work preserved, prior main push non-fast-forward.
[Contract, tests and rollback handoff](releases/2026-11-24-control-ha-forward-checkpoint.md).

**24 November — CONTROL-HA certificate-content delta checked; recovery remains BLOCKED.**
Sourcecc4be524c6ece6e9852409fa79800978a8a44e55 pushed and independently remote-SHA
verified on the metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Read-only fleet observation00:34:17–00:34:20UTC: RU API/both NL bootstrap active,
current configs/material/publications match. Three removed baseline certificates are
expired; one added certificate passes cryptographic/device/revision/time/CRL checks.
Native all_activated policy, bound to recorded/current policy/config, permits an
activated device without a persisted grant. No missing-row fallback or equality bypass.
175 tests /0 skips and six source docs/966 links PASS. Consumed challenge, historical
paid entitlement, original schedule approval and coherent current recovery are not
established. Same selected journal task remains IN_PROGRESS, four stage2 blocks unchanged.
No deployment/service/policy/DB/version change. Console5ce82415, RU HTTP4e2df679,
NL GeoIP22 November, Android126/catalog9 and8/12/120s/all-three-node ACK unchanged.
Old main remains navigation only; original work preserved.
[Evidence, next gate and rollback](releases/2026-11-24-control-ha-certificate-delta.md).

**24 November — CONTROL-HA actual current evidence; post-renewal DB binding still open.**
Source1ecfda710e6f1142204a8a8a926a81ed8b0dd71d pushed/remote-SHA verified on the
metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Read-only RU/NL1/NL2 checks00:13:07–00:13:10UTC bind current node configs/unit order
to the shared operation; issuer/gateway material/both publications match. RU API and
both NL bootstrap services active; successful one-shots are not crash evidence.
Four DB projections match; three expired baseline certificates are absent and one
later-issued certificate is present. This is consistent with normal issuance/pruning,
not independent authorization. Do not restore old rows or bypass audit checks.
Original schedule provenance/coherent current capture remain open; same selected task
continues with post-renewal current-state binding.112 tests PASS /0 skips; six source
docs/962 links PASS. Stage2 remains partial across four fixed gates; no deployment,
service/configuration/policy/version change. Console5ce82415, NL GeoIP22 November,
Android126/catalog9 and8/12/120s unchanged. Old main remains navigation only.
[Evidence, safe next step and rollback](releases/2026-11-24-control-ha-installed-current.md).

**24 November — CONTROL-HA scheduled current-content audit PARTIAL; same selected gate remains open.**
Source174f525a632ebbb7aa0cc6798090030a69d93420 pushed and independently remote-SHA
verified on the metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Read-only audit checks native scheduled records, service snapshots/start intents,
signed material, both publications and five DB tables without rewriting unequal history.
56 new tests /0 skips +111 stopped regressions /15 explicit PostgreSQL skips +45 custody
regressions /0 skips:212 PASS. No PostgreSQL qualification; six source docs/1007 links PASS.
Result remains recovery BLOCKED: original approval/configuration custody, installed
unit-order provenance and actual coherent current capture are not established. Start
intent is not proof of service liveness. No import/replay/host resume or acceptance flag.
Continue this same selected provenance/installed-current task, not a new variant.
Stage2 ends only when all four gates pass: journals; installed schemas/writer barrier;
full off-host/current recovery; strict quorum/RPO0. First is partial, other three open;
no defensible calendar ETA. HA-03..05 and RU dependency remain. No gateway SSH/deployment,
service/policy/version change. Console5ce82415, NL GeoIP22 November, Android126/catalog9,
8/12/120s/all-three-node ACK unchanged. Old main is navigation only; original work preserved.
[Audit, stage2 endpoint and rollback](releases/2026-11-24-control-ha-current-audit.md).

**24 November — CONTROL-HA legacy journal custody contract COMPLETE IN ISOLATION.**
Source0ec3e5c91b8fe3b38e673f08e150cd8874be1e18 ordinarily pushed and remote-SHA
verified on the metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
Separate encrypted custody preserves all selected opaque bytes, empty files/directories,
basic metadata and unequal historical cohorts without inventing history or approval.
Sanitized actual filename shapes with generated payloads:366/366/172 entries,904 archives,
8546 files/917 directories; exact readback after deleting sources PASS.45 custody +26
inventory +12 selected envelope/parser tests /0 skips PASS; six source docs/993 links
and whitespace PASS. This is not a production backup, SQL import or executable recovery.
NEXT: semantic validation of the actual completed scheduled/service-bearing current
operation and its native gate/three-node receipts/current issuer/publication/DB binding.
Next gate not started. Stage2 of5; journal block and other three HA-02 blocks remain
open, RU dependency unchanged. No gateway SSH, deployment, service/policy/version
change or fresh health claim. Console5ce82415, NL GeoIP22 November, Android126/catalog9,
8/12/120s and all-three-node ACK unchanged. This old main remains navigation only.
[Custody contract, qualification and rollback](releases/2026-11-24-control-ha-legacy-custody.md).

**24 November — CONTROL-HA installed journal inventory COMPLETE, not recovery acceptance.**
Actual read-only RU/NL1/NL2 census:366/366/172 entries and matching archive directories,
all service-bearing;15/6/5 shapes, including3/3/2 fenced rollbacks.172 shared operations
agree on result; current scheduled COMMITTED operation is shared. No owner marker
observed.194 RU/NL1 operations are outside NL2's ledger; do not equalize cohorts.
Canonical coordinator history is absent;365 RU entries lack a current/history-name
counterpart. Five adjunct JSON files are not validated history; approval custody is
unestablished. Installed14-file manifests match e9fd3175; online_history.py is absent.
26 focused tests /0 skips; six source docs/1014 local links and whitespace PASS.
Sourcebea5ab07a5a5305d02e5b23d569a2e941cc06c0c ordinarily pushed and remote-SHA verified
on the metadata branch in `/home/joker/.codex/worktrees/dad9/family_connect`.
This old main remains navigation only. No server writes, journal execution or deployment;
serial metadata observations are not a snapshot barrier or general health acceptance.
NEXT: lossless legacy-prefix custody contract for actual mixed/service-bearing histories
and adjunct/fenced evidence, without fabricated approvals/history, pruning or host resume.
Stage2 of5, other HA-02 blocks and RU dependency remain. Console5ce82415,
NL GeoIP22 November, Android126/catalog9 and8/12/120s/all-three-node ACK unchanged.
[Evidence, limitations and rollback](releases/2026-11-24-control-ha-installed-inventory.md).

**23 November — CONTROL-HA HA-02V completed stopped variants VERIFIED in isolation.**
Source1322c714df9dee82eb56d6f846e9fa0986c97bde ordinarily pushed and independently
remote-SHA verified on the metadata branch. Implementation remains in
`/home/joker/.codex/worktrees/dad9/family_connect`; this old main is navigation only.
Three completed native variants now bind to the canonical capsule: operator-approved
stopped renewal, planned offline authority handoff and online-emergency rollforward.
Both NL publications and all three native archives are preserved; missing original
approval/envelope bytes are not recreated or replayed.45 private artifacts per capsule.
333 PostgreSQL17.11 contracts /0 skips +191 focused checks /0 skips PASS. All three
source-removed crash/current restores PASS:44 tables,81→86 stopped/offline rows,
88→93 emergency rows. Stale restore and old import after new writes refuse; owned
cleanup PASS. Eight source docs/1078 links checked. No host resume/full DR claim.
NEXT: read-only installed-shape inventory and host reconciliation, including legacy
gaps, service files, mixed histories and missing approval custody; no speculative
variant expansion or automatic state reset. Other HA-02 blocks remain: live writer
barrier, full-system recovery/off-host custody and strict replication/RPO0.
Stage2 of5; RU dependence remains. No SSH/deployment/service/policy/version/catalog
changes or fresh health claim. Console5ce82415, NL GeoIP22 November, Android126/catalog9,
8/12/120s and all-three-node ACK unchanged. Original local work preserved.
[Evidence/rollback](releases/2026-11-23-control-ha.md#ha-02v--completed-stopped-variants).

**23 November — CONTROL-HA HA-02V retained online-history extension VERIFIED in isolation.**
Sourcecd995994e4429f0672524e76ea35a7a8ae54a898 ordinarily pushed and independently
remote-SHA verified on the metadata branch. Implementation remains in
`/home/joker/.codex/worktrees/dad9/family_connect`; this old main is navigation only.
Coordinator predecessors are now saved durably before replacement. The explicit
history gate checks all three node ledgers/archives, successor links and current
issuer/five-table DB state, preserving original evidence without executing it.
207 PostgreSQL17.11 contracts /0 skips +281 native/package/evidence/runner regressions
/0 skips PASS. Three consecutive native operations survive source deletion and
encrypted restore; exact44-table/81→86-row crash/current recovery PASS, stale restore
and old import after new writes refuse. Eight source docs/1066 links checked.
NEXT inside the partial journal block: installed offline/emergency variants, then
actual host reconciliation, including legacy histories missing coordinator records.
The live schema/writer barrier, full-system recovery/off-host custody and strict
replication/RPO0 remain. Stage2 of5; RU dependency persists. No SSH/deployment,
service/policy/version/catalog changes or fresh health claim. Console5ce82415,
NL GeoIP22 November, Android126/catalog9 and8/12/120s unchanged; all-three-node ACK
gate retained. Original four dirty files/six untracked paths preserved.
[Evidence/rollback](releases/2026-11-23-control-ha.md#ha-02v--retained-online-history).

**23 November — CONTROL-HA HA-02V combined renewal capsule VERIFIED in isolation.**
Sourcebce4df725fc57b7de4aea2a77a671783159222d4 ordinarily pushed and independently
remote-SHA verified on the authoritative metadata branch. This old main remains
navigation only; implementation is in `/home/joker/.codex/worktrees/dad9/family_connect`.
Four application stores, issuer/referral material, external/receiver state, three
bounded journals and one completed online renewal now share one encrypted capsule:
44 artifacts. Native devices/invitations/grants/certificates/CRL after-state must match
the canonical DB exactly; authority, CRL and directory bind to the same publication.
Pending/mixed/missing/unknown state refuses, never becomes empty or automatically resumed.
162 PostgreSQL17.11 contracts /0 skips +186 renewal/runner checks /0 skips PASS.
Source removed before recovery;44 tables/81 imported rows survive crash/restore;
86 current rows survive after new writes. Stale restore and old import refuse.
Eight source docs/1059 local links and staged whitespace/private-payload audit PASS.
NEXT: retained history and installed offline/emergency variants, then actual host
reconciliation. Bounded and renewal paths are separate synthetic fixture consumers,
not an installed-host inventory or live capture barrier. Journal block remains partial.
Other HA-02 blocks: live schema/writer barrier, full current-state DR/key-checkpoint
custody, strict replication/RPO0. Stage2 of5; RU dependency remains.
No SSH, deployment, service/policy/version/catalog change or fresh host-health claim.
Console5ce82415, NL GeoIP22 November, Android126/catalog9,8/12/120s and all-three-node
first-cohort ACK gate unchanged. Original four dirty files/six untracked paths preserved;
no reset/force/rebase/merge. Old-main navigation publication is recorded separately.
[Evidence/rollback](releases/2026-11-23-control-ha.md#ha-02v--combined-online-renewal-capsule).

**23 November — CONTROL-HA HA-02U online-renewal evidence checkpoint VERIFIED in isolation.**
Source9a9724a1 ordinarily pushed and independently remote-SHA verified on the
authoritative metadata branch. This old main remains navigation only.
Separate inspector checks coordinator and all three node owners, plans, immutable
decisions/fences, completed ledgers and partial archives. Signed gateway material,
grant/CRL continuity, private-key/profile correspondence and exact receipts are
verified against independent checkpoint/anchor inputs. No host is activated.
162 final adapter/fault checks and97 native renewal regressions PASS /0 skips.
Eight source docs/1041 links checked; external URLs not fetched. Tests cover lost
replies, partial cleanup, precommit abort, postcommit same-host resume, emergency
fencing after revocation and exact700/600 pending evidence after source removal.
Changed bytes/path/owner/inode refuse the same-evidence comparison. Even unchanged
evidence is not authorization to resume. RPC/readers/barriers are fixture adapters;
declared metadata is not live attestation or root runtime acceptance.
Scope is one retained online operation. T still refuses nonempty renewal ledgers:
U is not yet integrated with the canonical capsule/issuer/DB checkpoint.
NEXT: that integration, retained history/installed offline-emergency variants and
actual host reconciliation. Journal block remains partial; the other three HA-02
blocks remain live schema/writer barrier, full recovery/custody, strict replication/RPO0.
Stage2/5; RU dependency persists. Console5ce82415, NL GeoIP22 November, Android126/
catalog9,8/12/120s and all-three-node ACK gate unchanged. No SSH, live read, deployment,
service change or fresh health claim. Rollback is local-test cleanup, not old DB restore.
Original four dirty files/six untracked paths preserved; no force/reset/history rewrite.
[Source, evidence, limits and rollback](releases/2026-11-23-control-ha.md#ha-02u--online-renewal-evidence).

**23 November — CONTROL-HA HA-02T bounded maintenance preflight VERIFIED in isolation.**
Source8b04ef6c ordinarily pushed and independently remote-SHA verified on the
authoritative metadata branch. This old main remains navigation only.
HMAC journals, exact permit/request/before/target/config/metadata/receipt bindings,
native floor/exact-CRL checks and profile credential correspondence now fail closed.
Three canonical node journals replace the last opaque probe in the pinned fixture;
38 artifacts. Missing/unknown/unfinished operations are never reset or inferred done.
Authenticated pending evidence is retained but blocks import; unsupported renewal
ledgers and legacy/multiple/history variants refuse. No host resume is qualified.
187 mandatory real-PG contracts,28 root maintenance/profile and60 runner/transport
checks PASS /0 skips. PostgreSQL17.11:44 tables/82→87 rows, source removal,
SIGKILL/current exact/stale refused and cleanup PASS. Native root checks reject
wrong owner/mode, symlink, lost journal and changed lock/operations inode.
Root fixture mounts only selected source/manifests, not checkout state or keys.
Journal block remains PARTIAL: one canonical bounded operation per node is covered;
NEXT is separate renewal coordinator/online-node ledgers and controlled host
reconciliation. Other three HA-02 blocks: live schemas/writer barrier, full
current-state recovery/custody, strict replication/RPO0. Stage2/5; RU dependency persists.
No server/client/health change: console5ce82415, NL GeoIP22 November, Android126/
catalog9,8/12/120s and all-three-node ACK gate unchanged. Rollback is owned-lab
cleanup; future acknowledged writes require fenced current-state recovery.
Seven source docs/984 links checked; external URLs not fetched. Original dirty
work preserved; main divergence is not resolved or force-pushed.
[Source, evidence, limits and rollback](releases/2026-11-23-control-ha.md#ha-02t--bounded-maintenance-journal-preflight).

**23 November — CONTROL-HA HA-02S receiver safety VERIFIED in isolation.**
Source05efe2db ordinarily pushed and independently remote-SHA verified on the
authoritative metadata branch. Receiver probe replaced with13 actual-format
artifacts: three node configs/caches and mailbox identity/config/membership/floor,
plus explicit synthetic capture clocks.35 artifacts total; maintenance_state is
the only remaining opaque role. Canonical decision/receipt/allocator bindings,
mailbox sequence/members/key/settings and adapter-bound import checks fail closed.
170 mandatory DB contracts and53 native transport/runner checks PASS /0 skips.
Owned PostgreSQL17.11 crash/current/stale recovery PASS:44 tables/82→87 rows.
At imported checkpoint after source removal, partial two-node preparation,
terminal denies and mailbox anti-replay floor survive. Duplicate accepts/reboots
never renew paid leases; expired membership grants no keys but retains its floor.
Current87-row DB recovery is not a fresh external capture after business writes.
Engine/clock/root-SSH entry are simulated, not live host/volume qualification.
Broader routes run64 PASS /1 old chat-sync fixture failure, reproduced alone on
unchanged files (missing registry.access); no broad release PASS.
NEXT: maintenance/profile authenticated journals, pending operations and path/owner
bindings. Full DR/key custody/live barrier/strict replication/HA-03..05 still open.
Stage2 of5; RU dependency persists. No server/client/health change: console5ce82415,
NL GeoIP22 November, Android126/catalog9,8/12/120s and all-three-node ACK unchanged.
Rollback now is owned-lab cleanup; future writes require fenced current-state
recovery, not old SQLite/files. Dirty work preserved; old main is navigation only.
[Source, evidence and rollback](releases/2026-11-23-control-ha.md#ha-02s--receiver-safety-adapter).

**23 November — CONTROL-HA HA-02R five external-role adapters VERIFIED in isolation.**
Source20698f66 ordinarily pushed and independently remote-SHA verified on the
authoritative metadata branch. Five real formats now have semantic checks before
PG writes: aliases/current HMAC, FIELD admission, schema2 sender, signed routing
and three separate native peers.db/settings ledgers.23 artifacts/eight roles;
adapter version is bound to the import receipt. Generic byte-only Q acceptance
cannot masquerade as strict R.161 contracts,154 parent bundle regression contracts
and90 consumers/runner checks PASS, all /0 skips; both recovery rehearsals PASS.
After source removal/SIGKILL/current restore, aliases retain history and all three
allocators retain IPs/IDs and deleted-highest-ID floor. No gateway commands run.
Still partial: maintenance/profile journals and receiver safety remain two opaque
probes, now the sole NEXT bounded scope. No live writer barrier, node attestation,
off-host key/checkpoint custody, full DR/replication or activation is qualified.
Stage2 of5; RU dependency persists. No server/client/live-health change:
console5ce82415, NL GeoIP22 November, Android126/catalog9,8/12/120s and all-three-node
ACK gate unchanged. Rollback now only cleans the owned lab; after future canonical
writes require fenced current-state recovery, never stale SQLite/files.
Original dirty work preserved; this divergent main is navigation, not runtime.
[Source, evidence and rollback](releases/2026-11-23-control-ha.md#ha-02r--external-role-adapters).

**23 November — CONTROL-HA HA-02Q encrypted recovery bundle VERIFIED in isolation.**
Sourced9ec4983 ordinarily pushed and remote-SHA independently verified on the
authoritative metadata branch. Versioned AES-256-GCM capsule binds four SQLite
images/eight roles/19 private artifacts to an independent checkpoint/public root.
All artifact hashes enter the import fingerprint; wrong/stale/incomplete inputs
and issuer/referral mismatches refuse before writable DB access. Original
synthetic source directory is removed before restore; fresh issuer/referral
objects and routing/sender files are reconstructed from the capsule.
154 bundle/import/enrollment contracts,165 parent import regression contracts and
31 runner/file guards PASS, all /0 skips. PostgreSQL17.11 SIGKILL/current/stale
recovery PASS:44 tables/82 rows imported,87 after new acknowledged operations.
PARTIAL external scope: admission/maintenance/allocator/receiver still use four
explicit opaque probes; non-issuer roles need full semantic bindings. Wrapping
key/checkpoint/root remain in memory, not off-host recovered. NEXT: real versioned
external-role adapters and semantic checks, not replication/deployment.
Stage2 of5; RU dependency persists. No server/client/live-health change:
console5ce82415, NL GeoIP22 November, Android126/catalog9,8/12/120s and all-three-node
ACK gate unchanged. Rollback now is owned-lab cleanup only; later canonical writes
require fenced current-state recovery, never old SQLite/files. Dirty work preserved;
this divergent main remains navigation, not deployable runtime.
[Source, evidence and rollback](releases/2026-11-23-control-ha.md#ha-02q--encrypted-recovery-bundle).

**23 November — CONTROL-HA HA-02P application SQLite import VERIFIED in isolation.**
Source867c6854 ordinarily pushed and remote-SHA independently verified on the
authoritative metadata branch. Four application-produced SQLite stores/29 tables
import with exact schema/provenance/binding preflight; no credential sentinels in
the joint fixture.165 import/enrollment contracts,128 CRL contracts and98 focused
regressions PASS, all /0 skips. PostgreSQL17.11 SIGKILL/import restore preserves44
tables/82 rows; business operations after restore and current recovery preserve87
rows. Stale copies and replay of the old import refuse, without overwriting data.
Verified immutable CRL import anchor retains legacy floor without inventing
publication history; exact predecessor required, public export still blocked.
Only a pinned current-code schema variant is accepted; installed schemas/live
writers are not surveyed. External authority is retained, not disaster-recovered.
NEXT: versioned external recovery bundle and dry-run consistency preflight.
Stage2 of5; RU dependency, actual live barrier/full recovery/strict replication
and HA-03..05 remain. No server/client/health change: console5ce82415, NL GeoIP22
November, Android126/catalog9,8/12/120s and all-three-node first-cohort ACKs unchanged.
Rollback now only cleans the owned lab. Original dirty/untracked work preserved;
this divergent main is navigation, not deployable runtime.
[Source, qualification and rollback](releases/2026-11-23-control-ha.md#ha-02p--application-sqlite-import).

**23 November — CONTROL-HA HA-02O synthetic all-store shape import VERIFIED.**
Source `5bb61ccb` ordinarily pushed and independently remote-SHA verified on the
authoritative metadata branch.111 contracts PASS /0 skips (71 import +40 enrollment),
97 focused regressions PASS /0 skips. Four lab SQLite images/30 data tables import
atomically into native PostgreSQL17.11; exact43-table/47-row SIGKILL/current restore,
lost-reply readback, proof once and next audit ID42 pass. Changed target/guards/
sequence refuse replay; failed pre-commit import leaves no schema.
Scope is laboratory storage-shape preservation, NOT deployed SQLite migration:
some families use sentinels, eight external manifests only declare references.
Activation forbidden; no live barrier, replication, real key/file recovery or
production importer. Stage2 of5; RU still a dependency. NEXT: deployed-schema
adapters and semantically valid joint synthetic fixture, not production cutover.
No server/live-health/client change; console5ce82415, NL GeoIP22 November,
Android126/catalog9,8/12/120s and all-three-node ACKs unchanged. Safe abort affects
only owned lab containers; never restore old SQLite over new accepted writes.
This divergent old main is navigation only; preserve existing dirty/untracked work.
[Source, exact scope and rollback](releases/2026-11-23-control-ha.md#ha-02o--synthetic-all-store-shape-import).

**23 November — CONTROL-HA HA-02N source file/writer inventory VERIFIED.**
Checkpoint `7b8d8efa` ordinarily pushed and remote-SHA verified in the authoritative
metadata branch.123 focused tests PASS /0 skips, including five new alias/allocator
recovery-boundary cases. Profiles/journals, aliases, node allocation and receiver
safety state are separated from derived leases/files and offline-signed catalogs.
No runtime changes, live reads, import, service switch or new backend installation.
Stage2 of5 continues: next is versioned all-store synthetic import/preflight with
table/external-reference coverage; live writer census, full recovery/strict
replication, fencing and API/client failover remain pending. RU still a dependency.
Console5ce82415, NL GeoIP22 November, Android126/catalog9 and8/12/120s/all-three-node
ACKs unchanged. Rollback of this checkpoint is source/tests/docs only.
Old divergent main is navigation only; original dirty/untracked work preserved.
[Authoritative file map, evidence and next gate](releases/2026-11-23-control-ha.md#ha-02n--file-authority-inventory).

**23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02M VERIFIED.**
Notice authority checkpoint `864dca64` ordinarily pushed and remote-SHA verified
in the authoritative metadata branch.119 real DB contracts PASS /0 skips
(79 notices +40 enrollment),118 focused regressions PASS /16 optional skips and
8 isolated legacy CLI commands PASS. Roles/token digests/revoke, device proofs,
immutable v1 notices, v2 revisions and edit journals share canonical SQLite/PG
transactions. SIGKILL/current restore preserves16 lab tables/26 rows; stale
pre-edit/revoke backup refused. Canonical file export stays blocked until fencing;
`stored` does not mean public delivery. Legacy HTTP/CLI/files remain unchanged.
**Stage2 of5, not production HA:** HA-01 laboratory foundation complete; HA-02 still
needs remaining writer/CLI/file inventory, all-store import/full recovery and
strict replication/RPO0. HA-03 fencing, HA-04 API/client failover and HA-05 production
shadow/cutover remain pending. RU dependency remains; no live-health check or server
change. Console5ce82415, NL GeoIP22 November, Android126/catalog9,8/12/120s and all-three-
node first-cohort ACKs unchanged. No completion percentage implied. Prior packaging
gates remain open. This old main is navigation only; original dirty/untracked work
preserved. Next bounded step is remaining writer/file inventory, not live cutover.
[Authoritative evidence, implementation stage and rollback](releases/2026-11-23-control-ha.md#ha-02m--notice-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02L VERIFIED.**
Diagnostics checkpoint `6cd46c93` ordinarily pushed and remote-SHA verified in the
authoritative metadata branch.113 real DB contracts PASS /0 skips (73 diagnostics
+40 enrollment),217 focused regressions PASS /16 explicit optional skips. Proof,
Support ID binding and latest snapshot share one canonical SQLite/PG transaction.
Actual PostgreSQL17.11 SIGKILL/current restore preserves12 lab tables/19 rows,
including used/pending proofs, revoke, paid state and acknowledged expiry deletion;
stale pre-prune/revoke backup refused. No full product import/backup, physical erasure,
replication/RPO0 or fencing claim. Live separate SQLite HTTP/CLI/retention unchanged.
Diagnostics consent is per-report, not metadata epochs: duplicates of the retained
report do not refresh TTL, but fresh signed resubmission after expiry stays allowed.
No server/client/consent change or live-health check: console5ce82415, Android126/catalog9,
NL GeoIP22 November,8/12/120s and all-three-node first-cohort ACKs unchanged.
RU remains a dependency. Next: notices and remaining writers, all-table import,
full recovery/replication and HA-03..05. Prior packaging gates remain open.
This old divergent main is navigation only; original dirty/untracked work preserved.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02l--diagnostics-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02K VERIFIED.**
Metadata/consent checkpoint `a72941d0` ordinarily pushed and remote-SHA verified
in the metadata branch.120 real DB contracts PASS /0 skips (80 metadata +40 enrollment);
152 focused regressions PASS /16 optional skips /2 historical-overlay fixture failures
also reproduced on unchanged36c23756. No full packaging/release PASS. Signed proof
and latest metadata/tombstone now share a canonical SQLite/PG transaction. Actual
SIGKILL and exact12-table/26-row restore pass; pre-revoke stale backup refused.
Consent floors survive restart/prune/restore, old report replay cannot renew expired
observations; opt-in again needs a newer epoch. Legacy two-file SQLite remains live,
not an atomic shared transaction. No cross-store import, physical PG/WAL/backup
erasure, key recovery, replication/RPO0 or fencing claim. Production unchanged:
console5ce82415, Android126/catalog9,8/12/120s and all-three-node first-cohort ACKs.
RU remains a dependency; no fresh live-health check. Next: diagnostics/notices and
remaining writers/CLI/files, cross-store import/collector wiring/full recovery and
replication. Distributed CRL still needs HA-03 fencing. This divergent main is
navigation only; existing dirty/untracked work is preserved.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02k--metadata-and-consent-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02J VERIFIED.**
Durable CRL checkpoint `019aa578` is ordinarily pushed and remote-SHA verified in
the metadata branch.128 real DB contracts PASS /0 skips (88 CRL +40 enrollment),
285 focused regressions PASS /20 explicit optional skips. Signed CRL candidate and
sequence now share one SQLite/PG transaction; retries preserve exact bytes. Actual
SIGKILL and exact19-table/22-row restore pass; stale backup refused. File replacement
without DB receipt recovers without re-signing/rewinding; expired or superseded
candidates cannot receive a local ACK. Local receipt is NOT a remote gateway ACK
or fencing. Ephemeral issuer keys retained, NOT restored; no full backup/RPO0/HA claim.
Legacy SQLite publisher stays separate; synthetic-outbox/PG legacy calls fail closed.
Production unchanged: console5ce82415, Android126/catalog9,8/12/120s and all-three-node
first-cohort ACKs. RU remains a dependency. Next: metadata/consent tombstones and
remaining writers/CLI/files, full import/recovery/replicas. Distributed CRL publication
requires HA-03 fencing. Prior packaging gates remain open. This divergent main is
navigation only, not deployment source; its existing dirty work is preserved.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02j--durable-crl-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02I VERIFIED.**
Gateway routing checkpoint `b5cb676b` is ordinarily pushed and remote-SHA verified
in the metadata branch.111 real DB contracts PASS /0 skips (71 routing +40 enrollment),
327 focused regressions PASS /26 explicit optional skips. Assignments, policy
generation, explicit selection and operation journals now share SQLite/PostgreSQL
transactions. Concurrent/repeated requests, lost ACK, revoke and append-only events
pass. SIGKILL/exact15-table/28-row current restore PASS; stale backup refused.
Rollback to the earlier host uses a newer signed catalog, not old DB state. Files/
identity keys retained, NOT restored; no full recovery/RPO0/replication/fencing claim.
HTTP proof, paid policy and remote registration remain separate boundaries.
Production unchanged: console5ce82415, Android126/catalog9,8/12/120s and all-three-node
first-cohort ACKs. RU remains a dependency. Next: CRL/file publication, remaining
writers/metadata/tombstones, full import/recovery/replicas and fencing. Prior package
gates remain open. This divergent main is navigation only, not deployment source.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02i--gateway-routing-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02H VERIFIED.**
Chat/support sender checkpoint `9a1f7f44` is ordinarily pushed and remote-SHA verified
in the metadata branch.114 real DB contracts PASS /0 skips (74 chat/support +40
enrollment),238 focused regressions /23 explicit skips,18 final runner guards PASS.
Chat proof/identity, service revoke, sequence and support binding now share SQLite/
PostgreSQL transactions. Sender validation/enrollment is atomic; lost ACK and stale
proof/lease handling pass. SIGKILL/exact15-table/29-row restore preserves current
state; stale backup refused. Keys/local policy retained, NOT restored; no full
recovery/RPO0/replication/fencing claim. PG mailbox/support-file publication refuses
before I/O. Production unchanged: console5ce82415, Android126/catalog9,8/12/120s;
RU remains a dependency. Next: gateway assignment/remaining DB writers, CRL/files,
full import/recovery/replicas and fencing. Prior packaging gates remain open.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02h--chat-and-support-sender-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02G VERIFIED.**
Issuance/readiness checkpoint `e8240e81` is ordinarily pushed and remote-SHA verified
in the metadata branch.163 real DB contracts PASS /0 skips (123 restricted +40
enrollment);521 focused regressions /36 optional skips and121 isolated-root
maintenance /3 snapshot skips PASS. Challenge/certificate/auto-enroll/ACK/readback
now use a shared SQLite/PostgreSQL DB boundary. Real SIGKILL and exact16-table/
36-row restore pass; stale pre-issuance backup refused. Issuer keys retained only
in memory, NOT restored: no secret recovery, replication/RPO0 or fenced authority.
Production unchanged: console5ce82415, Android126/catalog9 and8/12/120s preserved;
RU remains a dependency. Artifact-dependent readiness packaging and prior overlay
gates stay open. Next: support sender, remaining writers/CLI, CRL/files/import/full
recovery/replication/fencing. This divergent main remains navigation only.
[Authoritative evidence and rollback](releases/2026-11-23-control-ha.md#ha-02g--restricted-issuance-and-readiness-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02F VERIFIED.**
Grant/revoke/audit DB checkpoint `20129a67` is ordinarily pushed and remote-SHA
verified in the metadata branch.176 real DB contracts PASS /0 skips (70 admin,
40 enrollment,66 support);264 focused regressions PASS /4 optional locked-Go skips.
Actual PostgreSQL17.11 crash and exact12-table/20-row restore preserve grant/device
revokes, revisions, pending audit/proofs, aliases and paid state. Stale backup refused.
SQLite FIELD compensation survives lost APPLIED commit ACK. PG FIELD/CRL file
publication still refuses before file I/O; restricted certificates/readiness and
support sender remain pending. No server/backend/client/consent changes: console
5ce82415, Android126/catalog9 and8/12/120s unchanged. RU dependency and four prior
package failures remain open. Next: remaining restricted writers, sender, complete
import/recovery/replication and fencing. This old divergent main is not runtime.
[Authoritative source, evidence and rollback](releases/2026-11-23-control-ha.md#ha-02f--restricted-grants-and-audit-recovery).

**Earlier23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02E VERIFIED.**
Support ID checkpoint `ed6a664f` is ordinarily pushed and remote-SHA verified in the
metadata branch.155 real DB contracts PASS /0 skips (66 support +40 enrollment
and49 paid);443 consumer/runner checks PASS /21 optional skips, expanded isolated
operator.pyz smoke PASS. Proof/observation and batch backfill are atomic; real PG
crash/current12-table/19-row restore preserves aliases/versions/proofs/revoke/paid.
Restricted grants/readiness are read-side fixtures, not migrated FIELD writers.
PG FIELD mutation refuses before file I/O. No production, OS/GeoIP, consent or
client change; console5ce82415 and Android126/catalog9 unchanged. Next: restricted/
admin DB writers, support sender and remaining writers/import/recovery/replication.
Prior four packaging failures and RU dependency remain open.
[Authoritative source, exact results and rollback](releases/2026-11-23-control-ha.md).

**23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02D VERIFIED.**
Referral checkpoint22caaf6c is ordinarily pushed and remote-SHA verified in the
metadata branch.181 SQLite/PostgreSQL contracts PASS /0 skips (50 referral +131
existing);379 consumer/runner checks PASS /21 optional skips. Atomic proof/link and
invitation/claim, pool500/daily20, sponsor-bound replay, revocation and rollback pass.
Real PostgreSQL crash/current nine-table/18-row restore pass; stale pre-claim backup
refused. Not a full product backup or replication. Production RU/NL, console5ce82415
and Android126/catalog9 unchanged. Next: support/admin and other writers/CLI,
metadata/tombstones/files, full import/recovery and replication. Prior four packaging
failures remain an open deployment gate. RU dependency is not removed.
[Authoritative source, results and rollback](releases/2026-11-23-control-ha.md).

**23 November — CONTROL-HA migration IN_PROGRESS; isolated HA-02C VERIFIED.**
Node-preparation checkpoint0ed728f0 is ordinarily pushed and remote-SHA verified
in the metadata branch.131 real SQLite/PostgreSQL contracts PASS /0 skips:
partial ACK loss, backend failure, timeout and retry preserve durable target denies
without partial payment. Restored membership-required schema cannot skip preparation.
Broader checks:389 PASS /16 optional skips /4 old-overlay failures; the same four
failures reproduce on unchanged baselineeeb11ba7. Exact packaging guards remain;
this is not full release acceptance. Production RU/NL, console5ce82415 and Android126/
catalog9 unchanged. Next: remaining writers/CLI, full import/recovery and replication.
RU is still required by the current serving-node set; no production HA is installed.
[Source, evidence, package blocker and rollback](releases/2026-11-23-control-ha.md).

**Earlier23 November — isolated HA-02B VERIFIED.**
Paid/subscription checkpointa62b5b2e is ordinarily pushed and remote-SHA verified
in the existing metadata branch, not this divergent main.89 SQLite/PostgreSQL
contracts PASS /0 skips;366 regression/runner checks PASS /20 optional skips.
Actual crash recovery and exact nine-table synthetic restore pass; an old
pre-payment backup is explicitly refused to avoid losing payments/revocation.
Production is unchanged: no DB switch, service restart, client/catalog change or
claim of fresh RU/NL health. Full canonical migration, replication, fencing and
API/client failover remain pending; RU remains a shared dependency. Production
reverse migration is not implemented and remains a cutover gate.
[Source, tests, remaining gates and rollback](releases/2026-11-23-control-ha.md).

**Earlier23 November — isolated HA-02A VERIFIED.**
Enrollment checkpoint9d1219d8 is committed/pushed in the existing metadata branch,
not this dirty divergent main. Shared SQLite/PostgreSQL transaction contracts40/0
skips PASS;353 consumer tests PASS /20 optional gates skipped;6 runner safety tests
PASS. Actual PostgreSQL17.11 crash recovery and separate five-table backup/restore
pass, including consumed-proof refusal and monotonic revocation. HA-01 remains
qualified separately; neither stage is production HA. Full canonical import,
paid/metadata/other writers, synchronous replication, fenced authority, alternate
API/client fallback and cutover remain pending. RU remains a shared dependency;
console5ce82415 and Android126/catalog9 unchanged. No production writes/restarts.
[Source location, evidence, remaining gates and rollback](releases/2026-11-23-control-ha.md).

**22 November20:57UTC — NL/AWG GeoIP and missing-data labels INSTALLED / VERIFIED.**
Owner-approved follow-up is implemented in the existing metadata worktree, not this
older/divergent main tree. Source2d880be1 is pushed to the metadata branch; panel
5ce82415 and two external collectors are installed.69 focused +92 isolated tests,
fresh encrypted backup/39-table restore,36 protected preimages,6 configuration pins,
three normal imports and real1440/390px owner cards pass. NL2 now has an independently
aged approximate city/ASN. Two enabled and one revoked row remain; consent is not
changed and revoked payloads stay empty. NL1 has controlled test coverage, not a new
physical-client sample. Only console is recreated; gateways, PostgreSQL, publisher
and support are not restarted. Public Android126/catalog9 and RU outage are unchanged.
[Current source handoff, installed hashes and rollback](releases/2026-11-22-nl-geoip-rollout.md).

**22 November19:17UTC — device OS/GeoIP coverage audit COMPLETE; no rollout.**
Live panel and canonical metadata store both contain two enabled profiles and one
revoked tombstone; OS is Android15/API35 and13/API33. Of69 inventory records,
66 have no metadata row. Fresh collector status is `ok`, not a broken import.
Android126 introduces a separate default-OFF consent; support/readiness alone does
not send OS, and this profile contract is Android-only. GeoIP enriches only fresh
connected RU/AWG peers: the two current sessions are NL2/AWG and disconnected,
so both report `no_suitable_direct_observation`. DB-IP2026-11 files are present;
NL/TCP/MESH enrichment is not implemented. No consent, client/server or policy
change; wider collection remains unimplemented. RU outage remains separate/open.
[Audit evidence and follow-up boundaries](releases/2026-11-22-device-metadata-audit.md).

**22 November13:48UTC — RU DOWN again; NL1 traffic observed, NL2 service checks PASS.**
Read-only follow-up confirms RU AWG failed/TCP inactive, watcher955 retries and
failed reconcile. New first failure04:20:49 is `tcp-query` `COMMAND_FAILED`, exit1
after3.584s, NOT an8s timeout or the previous lock receipt. Shared HTTP is active:
RU configuration503, both NL signed configurations200. Both NL AWG/TCP/MESH are
active with fresh applied state. NL1 has four recent AWG handshakes and increasing
RX/TX; NL2 has no recent AWG handshake or counter change in the5s sample, so its
real data-plane acceptance is NOT_RUN, not failed. No restart or recovery in this
check; RU remains unavailable. [Fresh evidence and limits](releases/2026-11-22-ru-outage-nl-check.md).

**22 November — evening RU recurrence RECOVERED; lock deadline, prevention OPEN.**
New first failure21 November21:55:08UTC is `TRANSPORT_OPERATION_DEADLINE` in the
first lock stage,8.000318s/8s, with no recorded native calls; it is not the earlier
TCP-query or fsync receipt. Guarded RU-only recovery at22:34:32–33 preserves runtime,
fresh backup,20/20 exact sets,68 revisions and protected state. Strict30-minute
audit PASS;22 November01:06 readback retains the recovered RU invocations and zero
restarts, no new latch. A90-second bounded lock sample does not reproduce the
failure; the historical owner/long wait remains unknown. Both NL ordinary transports
remain unchanged. Existing scheduled leaf/CRL renewal commits at23:33:18, restarting
HTTP and both NL MESH separately; do not claim their overnight process continuity
or zero downtime. Fresh public signed configurations and panel all-node readback
PASS. RU shared control remains a fleet dependency. No runtime/version change,
deadline relaxation, new auto-recovery schedule or PR45 deployment. Permanent
prevention and owner-device tunneled traffic remain OPEN.
[Evidence, rotation distinction and stop path](releases/2026-11-22-ru-lock-recovery.md).

**21 November — RU recurrence RECOVERED; new trigger is TCP query timeout.**
At14:53:23UTC the previously restored watcher records `COMMAND_TIMEOUT` during
`tcp-query`, total8.353s against8s budget; this is not another demonstrated fsync
failure. RU AWG/TCP are restored at17:18:53–54 with unchanged runtime, fresh backup
and RU-only guards. Exact20/20 sets,68 revisions, eight protected tables and strict
process continuity PASS; all three public signed configurations and panel readback
PASS. HTTP and both NL remain untouched. Strong I/O stalls are sampled during the
follow-up, but their causal role in the14:53 event is unproved; bounded journal read
times out. Permanent prevention and physical-client traffic remain OPEN. No timeout
relaxation, automatic restart policy, PR45 deployment or version change.
[Fresh evidence and limits](releases/2026-11-21-ru-recovery.md).

**20 November — RU recurrence RECOVERED; server checks PASS, device retry OPEN.**
At01:50:47UTC decision-state fsync8.629s exceeded the8s operation budget; RU AWG/TCP
stopped and the watcher retried2095 times by22:36. The retained bounded observer
captured this same event in ext4 writeback/journal waits; underlying storage latency
is not fixed. Guarded RU-only recovery at22:38:51 preserves runtime/unit bytes,
first-failure evidence and live databases. Exact20 AWG/20 TCP sets,68 revisions,
eight protected tables and fresh applied readback pass. Shared HTTP and both NL
AWG/TCP/MESH were active at entry and are not restarted by this recovery. All three
public TLS configuration/signature checks pass; fresh panel imports agree and
scheduled reconciliation succeeds. Shared RU control remains a fleet dependency,
not evidence of NL independence. No timeout relaxation, observations rollout,
client release or permanent recurrence fix. [Evidence, limits and rollback](releases/2026-11-20-ru-recovery.md).

**19 November — N185 outline revision OWNER-REJECTED / UNDONE.** The owner requested
“верни все назад. получилось плохо”. The active `4runner_n185.blend` is restored
byte-for-byte from the checkpoint before the last outline refinement and reopened
in Blender. The outline revision marker is absent; rejected geometry is retained
only as a separate local archive. No further modelling is selected and no Family
Connect product/deployment state changes.
[Rollback verification](releases/2026-11-19-blender-outline-rollback.md).

**18 November — recovery OWNER-CONFIRMED; public paths verified.**
The expired/unprepared MESH operation is safely finalized without DB rollback;
normal fresh leaf/CRL renewal is COMMITTED and ownership cleaned. Both NL MESH
start at13:05, shared RU HTTP at13:10. Real signed configuration requests for RU
and both Amsterdam choices pass over public TLS, directly addressing the owner's
“не удалось получить список серверов”. Original schedules are restored; scheduled
renewal/sync succeed. RU AWG/TCP retain their12:18 recovery invocations and exact
sets. Both Amsterdam public MESH auth/4HTTPS/3DNS/expected-egress tests pass
independently. The owner confirms “все работает да”, closing the affected-device
recovery gate, not a full device/transport matrix. Underlying recurrence causes
and the next future due credential rotation remain open. Runtime/unit bytes are
unchanged; no server changes in this follow-up; observations-v1 remains NOT_DEPLOYED.
[Recovery timeline, guards and remaining checks](releases/2026-11-18-guarded-recovery.md)
· [Sanitized verification](releases/2026-11-18-guarded-recovery.receipt.json).

**18 November12:00–12:18UTC — OPS-MESH-RU-20261118, DIAGNOSED / NOT_RECOVERED.**
Fresh panel/direct readback confirms both NL MESH inactive and RU AWG/TCP/HTTP down.
17 November20:41: common renewal STALE_NODE_STATE after all three acquisitions;
quiesce/fence stops HTTP and both MESH readers BEFORE leaf/CRL expiry21:55:59.
18 November01:49:35: separate RU decision-state fsync8.548s exceeds8s operation
budget; protective AWG/TCP stop, watcher exit1/retry loop (1052 restarts at12:14).
No initiating watchdog, reboot or MESH restart-limit diagnosis is substituted.
RU bootstrap is not-found and not required by its control role. Panel is fresh.
PR44 merged atbc8f7b5b, but installed125c796a transport is legacy; observations-v1
NOT_DEPLOYED. Zero recovery/deployment changes. RU guarded recovery is specified;
MESH requires a qualified expired/unprepared ownership reconciliation first:
the installed helper's validity guard currently blocks it. Do not bypass it.
[Causes, exact recovery prerequisites, limits](releases/2026-11-18-mesh-ru-incident.md)
· [Sanitized live receipt](releases/2026-11-18-mesh-ru-incident.receipt.json).

**18 November — N185 nose/tail curvature and panel-fit revision.** Both ends now
sweep back toward the sides in plan, with body, lights, trim and bumpers transformed
together. Front wing/side shoulders and lamp aprons are rebuilt; rear corner joins
are revised. Paired surfaces are symmetric; wheelbase2675mm and centre bumper
envelope4655mm remain. Editable local files and a pre-rounding rollback are saved;
owner likeness acceptance remains OPEN. No product/deployment change.
[Reference limits, checks and local artifacts](releases/2026-11-18-blender-end-rounding.md).

**18 November — rejected N185 headlights rebuilt.** The prior photo-covered lamps
are replaced by separate clear glass, faceted H4 reflectors and curved amber/clear
corner assemblies. Lamp spacing, grille fit and adjacent panel returns are revised;
gold, OEM-pattern wheels and two crossbars remain. A separate gold pre-headlamp
rollback is preserved. Local visual checkpoint, not owner likeness acceptance or
Family Connect rollout. [References and checks](releases/2026-11-18-blender-headlamps.md).

**18 November — local N185 2001 facelift detail revision.** Headlights, grille,
both bumpers, scoop hood and stamped liftgate are revised against late-generation
Toyota photographs and the 2001 US brochure. Latest owner choices replace silver,
black aftermarket rims and basket with champagne gold, OEM 16x7 five-spoke wheels
and two factory-style crossbars. Chrome/custom stance is retained; this is not a
factory Sport trim claim or owner likeness PASS.
Pre-facelift rollback is preserved; Family Connect remains unchanged.
[Scope, references, local files and checks](releases/2026-11-18-blender-2001-facelift.md).

**18 November — local Blender N185 surfacing revision.** The owner rejected the
angular reference checkpoint. Lower body, hood/wing transitions, roof corners,
integrated window apertures, bumper sweeps and mirrors were rebuilt; old geometry
is preserved in a separate rollback blend. This is a local visual revision, not
owner likeness acceptance or Toyota CAD. Family Connect remains unchanged.
[Revised surfaces, checks, local files and limits](releases/2026-11-18-blender-surfacing.md).

**17 November — local 4Runner N185 reference rebuild.** The first generic vehicle
draft was rejected for likeness and preserved. A separate editable N185 scene uses
Toyota factory side/top catalogue drawings, official dimensions and photographs;
wheelbase2675mm and bumper length4655mm checked. This is a visual reconstruction,
not OEM CAD or an owner-accepted exact replica. Assets remain outside this repository;
Family Connect versions, services and engineering gates are unchanged.
[Sources, local files, validation and limitations](releases/2026-11-17-blender-n185.md).

**17 November — local Blender/Codex setup verified.** Existing Blender5.3.0 retained;
isolated MCP for Blender2.3.0 installed with a loopback-only listener, telemetry off
and the upstream code guard enabled. Live scene creation/save, NVIDIA/Vulkan viewport,
EEVEE render and MCP screenshot readback pass. No Family Connect source, client/server
version or deployment change; no queued engineering task was resumed.
[Local setup, verification and rollback](releases/2026-11-17-local-blender-setup.md).

**15 November — local system-disk cleanup complete.** Final selected scope is the
owner laptop's `/`, not further `/mnt/data` cleanup. Root now has approximately19GiB
available/89% used, versus1.1GiB at session entry. Current applications, all18 running
containers, source/private state and VM images are retained. No gateway/client
deployment or version change. [Actions, scope changes and rollback](releases/2026-11-15-local-disk-maintenance.md).

**9 November00:03 Brussels / 8 November23:03UTC — RU server recovery verified.**
Owner-authorized RU-only fence, stopped/PID0/no-jobs gate and normal start restore
AWG/TCP/watcher on unchanged accepted bytes. Original three-node commands restored;
NL reconciliation continues. Thirteen readbacks over180.103s pass: stable PIDs,
NRestarts0, exact20 AWG/20 TCP sets,63 applied revisions and refreshed120s lease.
Paid tables/device bindings and the first-failure record are unchanged. Server
recovery is not a root-cause fix or a physical-client HTTPS PASS; that check remains
NOT_RUN. [Recovery receipt and remaining limits](releases/2026-11-09-ru-recovery.md).

**8 November22:49–22:55UTC — RU incident diagnosed, NOT_RECOVERED.** RU is reachable;
ordinary AWG/TCP have been down since21:02:26UTC. The installed first-failure recorder
identifies TRANSPORT_OPERATION_DEADLINE in plan:9.368s against8s, before the12s
watchdog termination and protective engine shutdown. Watcher retries do not restart
the engines; NRestarts188 at final readback is not availability. Disk/paging stalls
are observed, but the exact cause of the initiating plan delay remains unproven.
No service/configuration/policy/client changes. Latest upstream recovery evidence
was consulted without merging the divergent checkout or overwriting local work.
[Timeline, evidence and recovery boundary](releases/2026-11-08-ru-incident-diagnosis.md).

**7 November20:07–20:08UTC — NL1 load attributed:** ten-second cgroup sample:
paid-watch35.8%, mailbox22.1%, MESH17.6% of ONE core (two-vCPU host).
Mailbox hits its192MiB cap with250.6MiB swap despite~1GiB host available memory;
306 new memory.max events/10s. Watcher repeats per-record subprocess readback with
2s sleeps. No tuning/restart. [Evidence](releases/2026-11-07-vpn-health.md#nl1-load-attribution).

**7 November20:04UTC — MESH concurrency follow-up:** current-invocation journals
show1 established/authenticated nonterminal session on NL1,0 on NL2, unchanged
across two snapshots. NL1 receives fresh heartbeat (19.3s old at final snapshot).
Counts exclude bootstrap rooms and are not unique-user counts. No runtime changes.
[Method and limits](releases/2026-11-07-vpn-health.md#mesh-session-follow-up).

**7 November19:57UTC — read-only VPN check:** NL1/NL2 AWG/TCP and MESH active;
RU AWG failed/masked and TCP inactive/masked, both exited19:04UTC. No restart or
attribution of that change. Recent AWG peers2/1 on NL; registry63 devices,59 not
revoked, not concurrent users. NL1 CPU bursts82% and swap activity warrant follow-up.
[Snapshot and limits](releases/2026-11-07-vpn-health.md). No rollout or gate advancement.

**6 November20:05UTC — read-only refresh:** AWG/TCP active on all nodes and BOTH NL
MESH bootstrap active/NRestarts0. Recent AWG peers0/6/0; TCP443 sockets0/50/5,
not unique clients. RU disk71%/8.4GiB free. No runtime changes or automatic-renewal
acceptance claim. [Snapshot](releases/2026-11-06-vpn-health.md#2005utc-read-only-refresh).
## Retained remote checkpoint history — integrated 24 November

The following remote-session records are preserved verbatim as historical evidence. They do
not override the current HA-02 status above or authorize deployment. PR45 is already merged
in the fetched remote main; retained earlier review/merge restrictions describe that checkpoint.

**18 November — PR45 P1 pre-lock failure repair selected; NOT_DEPLOYED.**
Independent review of `3f5698e4` found that a later application-lock owner can
remove the shared intent after an earlier participant fails before acquiring it.
Exact3f5698e4 source and installed-systemd deadline/open-error reproductions both
show unsafe applied ACK, three queries, removed intent and collector ok with real
engine stop Jobs pending. Those FAIL receipts supersede review-readiness, not the
historical measurements for the old bytes. PR45 is draft again.
Repair separates active intent from sticky `application-failed`; an outcome flock
orders failure publication, final success and explicit stopped-unit recovery.
The final post-deadline emergency check is the success linearization point; normal
operations never clear the emergency latch.213 source tests cover the repair. New package,
systemd/rollback and exact-head CI gates must finish before repeat review; terminal
results belong in PR45 without a cosmetic follow-up commit. No production operation.
The first repair package run has a retained native AWG recovery FAIL (cause unknown);
diagnostic full-matrix PASS does not explain it. Final unwrapped-AWG qualification
adds NRestarts=0; the panel fixture is updated for the new outcome-lock (320 tests).
[P1 contract, reproductions and remaining gates](releases/2026-11-18-pr45-prelock-fence.md).
Android subscription-card auto-refresh stays queued; PR44 remains complete.

### Previous PR45 delivery qualification / historical bytes

**18 November — PR44 merged; RU-PERSISTENCE-READBACK-1 delivery qualification selected.**
PR44 accepted head `ea6619962a7197d95d578d089971b8d859db206f`, merge
`bc8f7b5b42800269aeb43bcf54059205e7a7cbf7`, identical tree
`037783c0db372a6290917420319a0b6de56d399d`. Ten applicable head workflows and
eight merge push workflows SUCCESS (merge attempt1); no repeat acceptance/merge.
[Accepted receipt](https://github.com/Joker20380/family_connect/pull/44#issuecomment-6970610003).
Latest recovery is retained from local `ef55433c`: RU transport12:18UTC,
both NL MESH13:05, shared HTTP13:10, public paths verified and owner-confirmed.
Runtime remains legacy; initiating storage/renewal causes UNKNOWN, not FIXED.
Current source reproduces and fences the watch/unlock/asynchronous-stop ACK window.
Installed package/systemd/rollback PASS on source6aba3211 (nodef454af6a): real
watchdog, expiry/revoke flows, generation/collector negatives, retained-authority
legacy rollback and return;18 queries both, repeated sync12→0.197 transport/package
tests cover the final source gates. Final PR45 head CI and strengthened closure/
fixture receipts are recorded on PR45 before ready-for-review, not inferred from
earlier PASS. Production **NOT_DEPLOYED**. Android subscription-card auto-refresh
is the next small product task, not started. iOS deferred; desktop L04.2 paused.
[Recovery and this stage](releases/2026-11-18-readback-delivery.md).

### Superseded PR44 source checkpoints (historical, not active gates)

**17 November — PR44 registration budget + panel clock repair selected.**
Exact `cff3e466` loses nine seconds spent opening application.lock: all three
entrypoint paths query engines and ACK; exact `c086d131` rejects them without
queries/ACK. Start the same operation before open, while an outer resource scope
retains the handle through final deadline validation and guarded fail-closed.
101 focused and182 transport/source-guard tests pass, including the prior
real-flock/watch/collector barrier. The separate panel test now uses fixed aware
UTC and explicit presentation times: exact3600→3601 ages, clock-skew label retained.
36 targeted and320 full panel tests pass on a task-owned disposable PostgreSQL;
browser2 and deployment-boundary1 pass locally. Final exact-head CI, including
actual panel build and native artifact verification, remains required;
the [cff3 receipt](https://github.com/Joker20380/family_connect/pull/44#issuecomment-6962872364)
is historical, including its panel failure/skipped downstream steps.
The pre-existing external watch fail-closed/concurrent registration window remains
a separate delivery gate, not a new regression or a universal no-ACK proof.
[Budget/clock evidence and scope](releases/2026-11-17-pr44-budget-clock.md).
**PR44 DRAFT, NOT_DEPLOYED; main `380da279`; no merge; RU NOT_FIXED.**

### Previous P1 checkpoint

**17 November — PR44 P1 fail-closed serialization repair / review gate reopened.**
Owner selects source-only repair, not merge/deployment. On exact `c086d131`, all
nine controlled fsync/deadline/context-exit scenarios reproduce premature lock
release: competing real watch/notify reaches WATCHDOG, three engine queries and
collector `ok` during blocked failure-receipt fsync. The prior
[13-workflow receipt](https://github.com/Joker20380/family_connect/pull/44#issuecomment-6960939690)
remains valid only for that old head; it did not cover this P1.
Candidate registration now retains application serialization through operation-exit
validation and fail-closed; invalidation and stop request precede blocking diagnostic
persistence, and ACK follows context exit.24 focused cases and179 transport/source
guard tests pass; new exact-head CI/re-review is required. Legacy/timing/security contracts and
unchanged-cycle savings remain gates. PR43 is merged, remote main `380da279`.
[Repair evidence and residual delivery gate](releases/2026-11-17-pr44-failure-serialization.md).
**NOT_DEPLOYED; RU NOT_FIXED; physical iOS deferred. Stop at repeat review PR44.**

### Previous source checkpoint / historical evidence

**17 November — PR42 COMPLETE; isolated RU persistence/readback selected.**
The opt-in source candidate now separates disposable completed readback from
unchanged durable authority. Local real AWG/Xray six-cycle comparison:18 queries
in both modes; durable/file-sync/directory-sync counts12→0 after warm-up, collector
6/6 in both. Legacy contract remains default. Candidate crash/ACK/expiry/revoke/
generation tests and panel ingestion are isolated; exact-head CI/review pending.
First CI exposed a missing historical commit in Docker's closed fixture export;
the complete pinned tree is now included, with host-independent worktree regression.
**NOT_DEPLOYED, not RU FIXED.**
[Candidate and reproduction](releases/2026-11-17-ru-readback-candidate.md).

PR42 accepted source `af1b37b6`, ordinary merge `b3fefac1`;
[final CI/integration receipt](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6950900474).
Apple enrollment/TestFlight and physical iOS installation, provisioned Keychain,
routing and MESH are owner-deferred / NOT_RUN. RU recovery is established only
in the historical 07:42–07:50UTC window; long-term stability is NOT_FIXED.
Selected work: an opt-in isolated persistence/readback source candidate, preserving
durable security ACK and 8/12/120s contracts, real enforcement and honest freshness.
PR43 integrates incident evidence only, not runtime repair. No production access,
deployment/restarts, new hosting or iOS work. Stop at the new candidate's review.

### Retained historical checkpoints

**17 November — restart reservation corrected; final CI still required.**
815251a8 passes actual iOS44116635234 attempt1, Desktop Auto44116635479, Linux
control/packaging and full API35 acceptance including repaired per-app DNS fixture.
Push44116620114/job134156503788 fails before API27 instrumentation: reservation
51900 EADDRINUSE. No false-ready or application PASS is emitted. Its log lacks
socket states, so the exact conflict owner/state remains UNKNOWN. A deterministic
closed-peer regression proves the reservation also rejects TIME_WAIT with no live
listener. Match Go's SO_REUSEADDR, then listen exclusively (no SO_REUSEPORT); keep
PID/inode readiness and foreign-listener denial.58 focused tests pass, including
old failure/new restart, simultaneous reusable listener rejection and cleanup.
Add bounded endpoint-state diagnostics; no wait/retry/kill workaround or product
change. Await mandatory CI for this repaired candidate; keep PR42 draft.

**17 November — final CI continuation: per-app DNS fixture correction.**
b8b3dc05 actually passes iOS44109501083 attempt1 (artifact14340853001,208 hashes,
both arm64 platforms/nine groups verified), Desktop Auto PR and Linux gates.
Its Android push44109482163 passes the real WG/AWG/TCP/Auto suite and all three
actual system-consent handovers, but later per-app API35 DNS times out in8 seconds.
No claim that the earlier consent failure is explained. Peer ownership and
HTTP30/DNS86 are proven. Xray logs prove TCP853 wrongly enters the HTTPS fixture;
the same route also incorrectly handles TCP53. Correct only that synthetic routing:
UDP/TCP53 DNS responder, explicit unsupported853 rejection, bounded DNS receipt.
No Android/desktop transport, Private DNS setting, assertion or deadline changes.
Actual pinned-Xray before/after regression and negative codec/cleanup tests pass;
new final-head full Android and all mandatory gates remain required before merge.
The live receipt below records terminal results; hosting/phone work remains excluded.

**17 November — PR42 native/TCP repairs validated; Android consent gate BLOCKED.**
Exactc568e5b7 passes Desktop Auto push/PR (all retained gates), Linux control
push/PR, Linux Client packaging and actual iOS device/simulator acceptance:
artifact14338920484,208 hashes verified, nine isolated groups PASS/handles0.
Client PR44103613326/job134110824377 fails at system VPN confirmation (no observed
system roots), then cleanup-required/remaining VPN causes ten further failures.
TCP peer ownership is proven before/after instrumentation, HTTP12/DNS44, all
fixture resources join/reap. This is not the old bind failure. Bounded consent
launch/activity/accessibility diagnostics are added to obtain missing boundary
evidence; no timing/assertion change, no claim of repaired consent, no blind rerun.
Full legacy Android/payload gates were skipped, not passed; keep PR draft.
Entry remote head2b32b69e and mainbda954fb verified; other worktrees preserved. Owner
selects accepted-native staging for Desktop Auto, Android TCP fixture ownership/
readiness repair and actual final-head iOS qualification. FD/AppImage fixes remain
accepted; historical FD owner/403 cause UNKNOWN. Desktop workflow now stages the
full efc13f1c closure, builds its own verified builder outside that tree and keeps
all current-head compatibility/protocol/overlay gates. Android fixture now requires
own PID/socket-inode LISTEN plus IPv4 readiness;10 isolated regressions PASS.
Historical debug confirms bind failure while instrumentation ran (http0/dns0).
Intermediate Desktop Auto builds accepted native and passes compatibility/root
gates. The exposed lifetime overlay bypass is repaired at the common provisioned/
cached boundary: old DEADLINE reproduced, then15 real-native lifecycle and3
isolated system tests PASS with unchanged assertions and host routes/resolver.
The [live final acceptance receipt](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6950900474)
records exact candidate SHA, real Android, executed iOS, all final push/PR gates,
artifact verification and merge/main readback. Source/local PASS alone never
authorizes merge; draft is retained until that complete gate.
No hosting, release or phone changes. [Report](releases/2026-11-17-pr42-final-ci.md).

**17 November12:44UTC — PR42 CI fixes implemented / broader integration gate BLOCKED.**
Owner authorizes desktop fixture/confirmed cleanup and pinned AppImage downloader
repair, superseding the earlier docs-only boundary. Remote base is stillbda954fb;
entry head690c9e57. A deterministic independent predecessor-socket finalizer
reproduces the invalid process-wide FD-count invariant (7 vs8) while all current
participants clean up. Identity-scoped socket/thread audit passes that scenario
and82 focused/context tests, including negative leak/early-close/FD-reuse cases.
This does not identify the descriptor in historical13-vs14 failures. Pinned API/CDN
downloader now verifies both actual ELF files (15133176/944632 bytes, original
digests), atomic publication/cache revalidation;52 downloader/CI/scope tests pass.
Final candidate mandatory CI remains pending. Newly applicable Desktop Auto native
bridge44084203290 fails source verification:49 Android106 manifest mismatches,
48 already reproducible on mainbda954fb plus PR42's documented deadline test change.
No manifest rehash, transport requalification or skipped gate: PR42 remains draft.
No iOS feature, hosting or device signing changes. [Repair report](releases/2026-11-17-pr42-ci-repair.md).

**17 November11:15UTC — owner resumes iOS; hosting work deferred.**
Remote main remains PR41 mergebda954fb; the existing iOS worktree is preserved.
Exact47e89416 macOS44038770792 passes both unsigned targets and nine isolated
groups, handles0; all208 downloaded artifact hashes match. Client builds44038770794
now passes Android (including API27/28/31), Linux and Windows without retries or
Android changes. This does not explain or erase the earlier DNS failure.
The current mandatory blocker is Linux control44038770715: unchanged desktop
teardown sees13 process descriptors instead of14 in prepare-CONFLICT. No assertion
is relaxed, no unrelated desktop repair or unchanged CI rerun is selected.
PR42 stays draft pending exact-head gates; the subsequent documentation checkpoint
reconciles this evidence, not a new runtime qualification. Follow the
[final PR42 receipt](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6940824604)
for its final checks and integration decision. No hosting/server access this turn;
the separate [RU recovery receipt](https://github.com/Joker20380/family_connect/pull/43#issuecomment-6942592489)
supersedes the05:20 outage observation, not proof of current health or a durable fix.
Signed iPhone/Keychain sharing/routes/Telemost/whitelist remain NOT_RUN.
[Resumed-stage evidence](releases/2026-11-17-ios-development-handoff.md#owner-resumption--17-november1115utc).

**Historical17 November07:23UTC — iOS candidate verified; PR42 integration BLOCKED/DRAFT.**
Exact168f90c6 passes unsigned device/simulator and nine isolated groups (handles0,
208 hashes verified), both phase0 runs, Linux control, readiness and scoped push
Client builds. PR Client builds44033617391/job133871424629 fails unchanged Android
API27 per-app routing: four DIRECT probes time out on DNS after8000–8009ms despite
successful direct IPv4/TLS. API28/31 are skipped, not PASS. No Android runtime or
DNS assertion is changed, no unchanged rerun or merge; remote main remainsbda954fb.
This evidence-only documentation checkpoint does not requalify or replace168f90c6.
The failed mandatory gate needs a separately scoped diagnosis, not relaxed checks.
[Exact results and blocker](releases/2026-11-17-ios-development-handoff.md#final-source-gates--integration-blocked).

**Historical17 November05:20UTC — RU down; iOS development handoff selected.**
Owner-requested bounded readback finds AWG/TCP inactive since01:03:56UTC and watcher
auto-restarting (432 restarts at05:20). First failure proves decision_state file_fsync
9.538854s against8s operation budget; elapsed9.593907s, TRANSPORT_OPERATION_DEADLINE.
This is an exit-code fail-closed event, not a new12s watchdog event. Underlying
storage-latency cause remains open. No recovery, observer or production mutation.
IOS-DEVELOPMENT-HANDOFF-1 now selected from PR41 mainbda954fb; reproduce startup race,
then provider ownership, manager, Keychain handoff and development build preparation.
[Readback and selected scope](releases/2026-11-17-ios-development-handoff.md).

iOS0.0.1/build2 source candidate implements native startup commit, provider
generation ownership, VPN preferences/session UI, immutable shared-Keychain handoff
and manual development build parameters. Baseline2ea1f6f2 macOS44023861642 reproduced
false startup success deterministically. Sourcefb13d23b macOS PR44032183193 and
push44032176415 PASS both unsigned targets and nine isolated groups, zero handles;
all208 downloaded artifact hashes verified. Local Go race and10 project tests PASS.
Earlier common-gate failures and two explicit test-fixture adjustments are retained
in the report; no transport runtime change, desktop assertion change or blind retry.
[Final exact-head CI/artifact/integration receipt for PR42](https://github.com/Joker20380/family_connect/pull/42#issuecomment-6940824604)
tracks broader gates, later documentation heads and merge; pending is not PASS.
Signed physical VPN/Keychain sharing/routing/Telemost remain NOT_RUN. The next owner
inputs are a specific iPhone/iOS + compatible Mac/Xcode, Team/capability grants,
development profiles and agreed test identity; no phone trial is automatically run.
PR41 [finald02fce99 acceptance](https://github.com/Joker20380/family_connect/pull/41#issuecomment-6935466490)
supersedes its earlier source receipts without deleting them.

**17 November07:50UTC — RU availability restored; durable stability NOT_ACCEPTED.**
The owner's RU request interrupts iOS work. The original01:03:56 failure now pins
the trigger to decision-state file fsync9.538854s against an8s operation budget,
not a slow AWG/TCP query. Both engines remained stopped while watcher retried668
times. A finite same-filesystem synthetic probe observes ext4/jbd2 commit waits;
it does not reproduce the original9.54s stall or attribute it to the VPS provider.
Fresh backup/isolated restore and guarded RU-only recovery preserve all current
data/policy and restore20 AWG/20 TCP bindings. Thirteen strict observations over
474.358s cross/renew leases without process changes or restarts; final07:50:53
identity/membership/terms/prepared-state, unit and protected-data checks pass.
No runtime, timeout, persistence, NL, catalog or iOS change; the durable-fix goal
remains unfulfilled, not hidden behind another restart.
[Evidence, recovery and concrete remaining decision](releases/2026-11-17-ru-storage-stall.md).

**17 November — IOS-MESH-BRIDGE-1 unsigned technical gate PASS.**
Sourcefc08a50e macOS CI43991766964 builds unsigned iphoneos/arm64 app + Packet
Tunnel extension and separate iOS Simulator/arm64 targets, verifies linked MESH,
and executes Swift/C/Go isolated packet/lifecycle checks (zero remaining handles).
All208 downloaded artifact checksums match. Darwin interface bind/readback passes;
installed-provider routing, physical VPN/Telemost/whitelist remain NOT_RUN.
PR41 carries source integration and exact final-head CI/self-review receipts, not
a product release. PR40 exact3539ebe4 was normally merged as remote-verified3468f828;
RECOVERED_CAUSE_OPEN is not reopened. Original dirty worktree, production RU/NL,
public126/catalog9, profiles and signing secrets remain untouched. Next signed-device
stage requires separate authorization. [Receipt](releases/2026-11-17-ios-mesh-bridge.md).

**17 November00:02UTC — RU recovered on unchanged accepted bytes; CAUSE_OPEN.**
The owner-authorized recovery restores watcher/AWG/TCP after the22:07 outage.
Fresh canonical backup and isolated27-table/paid-projection restore pass. RU-only
fence/drain/stop and retained-state preflight pass; the original command map returns.
Six strict observations over203.900s cross a lease deadline with66 applied records,
exact20 AWG/20 TCP bindings, stable processes and zero restarts. Final00:02:29 readback
passes identity/membership/terms/prepared-state and protected canonical fingerprints.
HMAC2, exact paid-v2, support IPC/original baseline/cursor and metadata revocation
remain intact. Current RU/NL, inventory/subscription/metadata imports pass. HTTP/peer,
support/panel, NL and reconciler timer are not restarted. Public126/catalog9 is unchanged.
This restores availability, not the unproven initiating watchdog-stall cause; no
observer, timeout relaxation, source deployment or old-data/key restore is performed.
[Fresh recovery and limits](releases/2026-11-17-ru-recovery.md).

**Historical16 November22:47UTC — public126 integrated; new RU outage remained OPEN.**
PR38 is ordinarily merged as `7123b95e83e1d5dc592492ba6104d04ebcf8178d`; remote
main matches and its tree equals qualified source588e793a. All ten PR workflows and
four push workflows pass; Android133637121094/133637065919 included. Artifact source
ba3e9370, immutable signed4f288cbb and catalog9 remain unchanged. Self-review is not
independent approval; subsequent merge-head checks are separate from source checks.

Fresh22:31 readback discovers a **new22:07:37UTC RU watchdog cascade**: AWG failed,
TCP inactive, watcher-only restart loop. Accepted runtime/effective unit hashes are
unchanged. HTTP/peer, HMAC2, revoked metadata and original support baseline/cursor
remain intact. No recovery/restart/observer is performed. I/O/reclaim pressure recurs
without a journal scan from this task near the failure; initiating cause remains
unproven. Public delivery and source integration are not a claim of healthy RU.
[Release/source receipt](releases/2026-11-16-android126-publication.md#qualified-source-and-ordinary-merge)
and [new bounded incident evidence](releases/2026-11-16-ru-recurrence.md#new-recurrence--16-november2207utc).

**Historical16 November21:45UTC — public126 unchanged; PR38 integration CI-blocked.**
Head a1d5f632 fails two separate Android jobs: push133603441862 at API35, with
99-case main summary clean but no retained per-app receipt; PR133603450734 passes
per-app API35/27/28 and fails one API31 DNS assertion after TCP service resume.
The missing/empty DNS result follows successful IPv4/TLS in that probe; its UID,
resolver error and cause are not retained. This is not a proven infrastructure fault.
Preserve both failures. A test-only diagnostics change adds assertion observations,
the omitted service receipt and explicit harness/fixture logs; no condition, IPv6
check or timeout changes. Published APK4f288cbb/sourceba3e9370 and production remain
unchanged. Do not merge or claim final-head PASS before the applicable checks finish.
[Failure evidence and scope](releases/2026-11-16-android126-publication.md#final-head-ci-failure-and-evidence-repair).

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

**Historical16 November evening — separately authorized RU investigation/recovery: RECOVERED_CAUSE_OPEN.**
The17:38:50 outage is a paid-watch watchdog cascade, not independent AWG/TCP crashes:
systemd aborts the watcher, closes both dependent engines and later kills AWG after
its stop timeout. Watcher-only automatic restarts cannot restore stopped engines.
The17:39 register/query failure is secondary. The failure interval has severe I/O
and memory-reclaim pressure; broad operator journal reads are a possible contributor,
not a proven sole cause. No initiating stack survives: stderr is null and no matching
core is found. Avoid unrestricted journal scans; do not claim a durable runtime fix.

Fresh backup/isolated27-table and paid-projection restore, RU-only fence/drain/stop,
encrypted off-host backup and unchanged start pass. A retained lease expires after
startup and before first renewal, explaining two TCP membership restarts; the first
failed continuity assertion is retained. A separately qualified convergence anchor
then passes six strict samples over223.969s, crossing the initial lease deadline:
66 records, exact20 AWG/20 TCP, all revisions and stable processes. HMAC2/aliases,
accepted archives, identities/terms/prepared state and protected data remain; HTTP,
peer, support/panel and NL are not restarted. Normal imports and original notification
baseline/cursor pass. No new real notification delivery or physical traffic PASS.
[Investigation, limits and recovery receipt](releases/2026-11-16-ru-recurrence.md#watchdog-cascade-and-guarded-recovery--16-november-evening).

Metadata delivery is still unpublished, not redone here. Entry head2ec88d36 has all
ten applicable workflows PASS, including Android133491153349; that is distinct from
the immutable artifact sourceba3e9370 and from this documentation change's checks.
Keep signed4f288cbb, exact paid-v2 and the completed phone OFF/revoke acceptance.
No build/signing/vault, server overlay, HMAC rotation, invitation/catalog change or
new recorder deployment. The initiating-stall cause remains open; this recovery
receipt must not be presented as a recurrence fix.

**Historical16 November17:41UTC — device restoration and CI PASS; publication BLOCKED by a new RU outage.**
Owner restoration is observed: consent OFF, original NL1, VPN disconnected, Wi-Fi/mobile
ON and airplane mode OFF. Automatic revoke epoch6/sequence116 leaves zero canonical
and panel groups and no geographic projection. Revoked-card checks pass24 assertions
at1440/390px. Later ADB is absent; no new phone operation or probe removal is claimed.
Do not ask for another USB grant to repeat completed device acceptance.

All ten applicable workflows on `f781c77ebbfc9fc159ff7e4f865de6fc07816073` finish
successfully, including Android133448566529 and Windows/Linux in Client builds.
This complete-head result is separate from artifact sourceba3e9370 and the test-only
9c421a9d source whose separate Linux job failed. Signed4f288cbb remains unchanged.
The original125 updater protocol and guarded two-phase publication preparation pass;
actual public126 download/Range/catalog checks still require publication.

The first fresh guard detects a new HTTP PID. Bounded readback identifies successful
scheduled credential renewal (COMMITTED), whose configured barrier manages HTTP;
its accepted archive is unchanged. No HTTP restart is issued here. A subsequent
pre-publication guard catches a **new** RU failure at17:40:42UTC: AWG failed/timeout,
TCP inactive, watcher active with NRestarts3 instead of the accepted process.
No publication journal or staging exists; all four live ingress files, public125,
catalog8 and both invitations/CSP remain unchanged. No reload, recovery or rotation.
At17:41UTC HMAC2, revoked metadata and support IPC/original notification baseline,
cursor and excluded history remain intact. No new notification delivery is observed.
Next: accept a separately completed RU recovery receipt, short fresh guards, publish
the same accepted assets/discovery/invitations, then review/integrate. No APK rebuild,
new signing, paid-policy change or repeat phone acceptance is needed without a defect.
[Current receipt](releases/2026-11-15-device-technical-metadata.md#restoration-ci-and-pre-publication-stop--16-november1741utc).

**Historical16 November16:35UTC — metadata delivery resumed; Android correction qualified.**
Source9c421a9d Android133378630911 finishes successfully: native race, JVM/lint,
API35/27/28/31, separate per-app harness and exact release payload. Downloaded runtime
and routing receipts match GitHub artifact digests. The99-case instrumentation reports
include explicit conditional skips; these are not99 executed physical-device cases.
The source push workflow is not wholly green: its Linux job failed at installing
appimagetool. On documentation head68867b58 Linux/Windows pass; Android133432181071
and other applicable checks still run. No additional rerun or complete-head PASS.

The original125 updater/parser/signature verifier are byte-identical to the corrected
candidate's. A bounded JVM protocol check using those original sources accepts the
prepared signed catalog9, optional125→126, matching legacy descriptor and all exact
50,478,496 signed APK bytes; rollback, conflicting sequence and signature alteration
are rejected. This is not Android instrumentation or an observed updater installation.
Fresh verified HTTPS still serves125/catalog8 and both original invitations/CSP.
All three immutable126 assets and the actual ingress/configuration guards pass; no
publication, reload, build, signing or server deployment occurs.

Short16:26UTC readback preserves current RU process identities, paid-v2 archive pins
and HMAC2. Support IPC and the original baseline/cursor remain. Redmi is authorized
over ADB but normal input still fails INJECT_EVENTS. At16:34UTC Wi-Fi/mobile are ON,
airplane mode OFF and technical-information consent ON; canonical/panel epoch5 agree.
Owner-assisted restoration of consent OFF and original NL1 remains, followed by fresh
cleanup readback, applicable CI, publication and integration. Do not claim the earlier
OFF/tombstone receipt is the current setting. [Resumed release receipt](releases/2026-11-15-device-technical-metadata.md#delivery-resumption-and-updater125-protocol--16-november1635utc).

**16 November16:08UTC — separately authorized RU recovery: RECOVERED_CAUSE_OPEN.**
Fresh accepted-byte/owner/unit/HMAC2 guards pass against the current paid-v2 foundation,
not the earlier pre-paid archives. A new consistent backup restores all27 canonical
tables and all three exact-runtime paid projections in isolation. RU-only fencing,
drain, grouped stop/PID0/no jobs/no handlers and retained-state preflight pass. The
encrypted off-host backup decrypts correctly. Unchanged watcher/AWG/TCP start at
16:00:48UTC; the original three-node command map is restored. HTTP/peer, panel/support
and paid reconcile timer are not restarted; NL renewal is not fenced.

Six strict samples16:01:12–16:04:57UTC span224.856s and cross the initial observed
lease deadline: exact20 AWG/20 TCP,66 applied records, stable PIDs/invocations and
zero restarts. Final16:07 and16:12 readbacks also pass, including all protected canonical
fingerprints, transport identities/membership/terms/prepared state and effective units.
HMAC generation2 and exact paid108/119/123/125/126-v2 remain unchanged. Normal RU/NL
transport, inventory, subscriptions and metadata imports are current. Support IPC
works; original baseline/cursor position4, excluded history and baseline time remain.
No test payment, term change, message or physical client traffic is performed.
See the [recovery receipt](releases/2026-11-16-ru-recurrence.md#authorized-recovery--16-november1608utc).
This restores service, **not the unresolved cause of recurring watchdog failures**.

Public126/catalog9 remain unpublished; the metadata release is not resumed by this
recovery. One fresh read also finds a newer enabled metadata epoch5/sequence104,
received15:56:54UTC, before the recovery pause. Therefore earlier OFF/tombstone
acceptance is historical, not a claim of the phone's current setting. This recovery
does not touch the phone or infer who changed consent; recheck its intended final
state when metadata acceptance resumes.

**Historical16 November15:48UTC — new RU outage confirmed; publication held.**
The owner reports stopped services again. Read-only systemd evidence at15:43:45UTC:
AWG failed/timeout/PID0, TCP inactive/PID0, watcher restarting (NRestarts16), paid
reconcile failed/exit1 while its timer remains active. HTTP and verified public125
HTTPS remain available. Normal inventory/metadata IMPORTED does not establish VPN
health. No recovery, reset-failed, fence, service restart or observer change is issued.

Bounded current-journal evidence places reconcile timeout at15:34:36.622UTC, watcher
watchdog timeout at15:34:36.968UTC, then dependent transport stops and AWG stop timeout.
The preserved failure record is later,15:35:08UTC, register/engine_query/COMMAND_FAILED;
it does not identify the initiating delay. Gateway and effective watcher unit hashes
still match. See the [new incident receipt](releases/2026-11-16-ru-recurrence.md#new-outage--16-november1534utc).
The earlier recovery is historical, not current health. RU restoration remains a
separately coordinated operation under the existing guarded runbook; metadata delivery
does not silently repeat it. Public126/catalog9 are still unpublished. The installed
metadata/revoke acceptance, exact paid-v2 and immutable artifacts remain recorded.

**16 November15:38UTC — online revoke and original-card cleanup accepted.**
After connectivity returns with consent OFF, the device automatically delivers the
revoke: canonical epoch4/sequence83, received15:18:21UTC, has no observations. By
15:20:44UTC the same generation2 panel row is revoked, with no groups or GeoIP.
At15:24UTC a new app process retains OFF without pending text; at15:26UTC the exact
canonical/panel tombstones remain unchanged. Real-card/list checks pass24 assertions
at1440/390px, including cleared sources, absent model/city filter matches and retained
original card. The first helper incorrectly required that card on the first unfiltered
page; its two failed pagination assertions are retained. The corrected check selects
the exact existing handle, without changing the application or panel.

Wi-Fi/mobile data are back ON; VPN remains disconnected. Original country NL1 still
needs restoration from the displayed home screen; MIUI injected input remains denied.
Consent stays OFF. Do not disable USB until the remaining phone work is finished and
the owner agrees. No private identity, message, IP or location is published.

The identical APK4f288cbb and source/audio archives are staged for publication, with
fresh signer/package/code/ABI/alignment verification. Optional catalog9 is signed and
verified locally, NOT_PUBLISHED. Live125/catalog8/both invitations remain unchanged.
Prepared nginx changes retain every other byte of the actual privacy-aware config.
Actual-container syntax validation and four-file isolated configuration roundtrip pass;
temporary config removed, no nginx reload. Locked signing/invitation regressions:34 PASS.
At15:33UTC all three exact paid-v2 archives, alias-aware panel and read-only manifest
mount still match. Watcher/AWG/TCP retain their PIDs with zero restarts. HTTP is healthy
on the accepted hash but has a14:25:14UTC start, not continuous with the earlier paid
receipt; this task does not claim its restart cause or repeat RU recovery. Normal
inventory/metadata imports continue. Android9c421a9d passes API35/API27/API28; remaining
matrix/current-head checks and publication/integration are still gates.

**Historical16 November15:12UTC — offline revoke persists; online cleanup next.**
After the owner disables Wi-Fi, the app-owned VPN capabilities independently show
CELLULAR, not WIFI; the actual session remains CONNECTED/AWG/gateway-ru. At14:58:51UTC,
epoch3/sequence71, all five canonical groups and received_at exactly match the original
generation2 panel row. A fresh identity-bound RU peer lookup agrees with the panel;
real cellular card/list checks pass32 assertions at1440/390px. The first transition
read still had Wi-Fi/previous IP geography in the panel; its two stale filter failures
remain recorded rather than being called PASS. Normal import catches up without a
manual collector run, replacement profile or gateway restart.

At15:00UTC, a controlled app force-stop/start verifies a genuinely new process without
data clearing. Consent stays ON. At15:02UTC the same identity/epoch reaches canonical
and panel sequence75: DISCONNECTED/NONE and CELLULAR/default_network, rather than
the previous established underlay. The retained qualified GeoIP keeps its older
sampled_at; the disconnected report does not refresh it. At15:10UTC, Wi-Fi/mobile
data are OFF, Android has no default network and the technical-info switch is OFF
with visible revocation-pending text. A second controlled process restart at15:11UTC
retains OFF/pending without data clearing. Canonical and panel remain at the original
epoch3/sequence75; the complete canonical row is unchanged, with no new observations
received. Remote deletion is not claimed while the revoke is offline. Owner is asked
to restore Wi-Fi/mobile data, leaving consent OFF, for automatic online cleanup and
final restoration. No injected-input bypass.

Source9c421a9d is pushed/remote-verified. Android133378630911 has passed the previously
failing native race step and diagnostic contracts; the full matrix is still running,
not a current-head PASS. Frozen signed4f288cbb, exact paid-v2, HMAC2, production server
components and public125/catalog8 are unchanged. Public delivery remains gated.

**16 November14:49UTC — corrected installed126 and real RU peer geography accepted.**
The owner explicitly enabled technical-information consent. Epoch3/sequence36 has
one used content-bound proof; canonical observations and received_at exactly match
the generation2 panel import on the original durable handle, with one existing card
and retained inventory history. Manufacturer/model/Android/API match Android system
properties, app is126, and Wi-Fi/default-network matches independent OS evidence.
SIM and registered operator names are available for the default data subscription;
radio is honestly UNKNOWN/permission_not_granted on API31. No new permission.
Authenticated real-card/list checks pass30 assertions at1440/390px, including filters,
source expansion, freshness, unavailable geography and existing navigation; temporary
browser session removed. No synthetic device data or public identifiers were used.

The owner then connected: actual AWG/NL1 over Wi-Fi is observed independently of
preference/attempt; the owned VPN's OS capabilities confirm Wi-Fi underlay. During
the attempt, CONNECTING/AWG/NONE remained distinct from CONNECTED/NONE/AWG. The next
normal imports may lag a newer device sample; their original timestamps are retained.
NL1/AWG has no qualified direct GeoIP source, so city is unavailable rather than a
gateway location. The owner subsequently selected Russia/AWG. At14:42 and14:46UTC,
the canonical device's exact AWG public key identifies one live peer with a fresh
handshake; local DB-IP Lite2026-11 enrichment and the real panel agree on country,
region, city, ASN and organization. Both database hashes are present; no retail ISP,
raw IP or coordinates are projected. This proves database attribution, not physical
location. Real geographic display/city filter and sources pass32 browser assertions
at1440/390px, with no page errors and the temporary session removed. Restore original
NL1 and consent after acceptance. Normal
input still receives INJECT_EVENTS/exit255; no bypass or repeated USB grant.

Current-head Android133352606266 failed the native batch cancellation test, before
instrumentation (zero runtime cases, not the earlier TCP/IPv6 failure). The retained
artifact identifies a harness ordering error: Done closes before transport Close.
The test now waits for observed Close completion, retaining every existing assertion
and timeout and adding a closure assertion. No executable Android/native source or
APK bytes change. Local Go1.26.1 race checks pass100 repetitions and the complete
CI dependency scope812 cases/55 explicit skips. The first local network-none run
failed two ICE tests and exposed a test-error logging race; it is not a full PASS.
The subsequent run uses a normal isolated container network rather than network-none;
no production transport change. Hosted acceptance of this correction is pending.
Paid-v2/HMAC2/server image remain as accepted below; public125/catalog8 stay unchanged.
Corrected-byte revoke/network acceptance and public release remain open.

**Historical16 November14:07UTC — local pin verified; exact paid126 LOADED, not published.**
The owner opened the support fingerprint dialog. Its locally compared digest matches
the preserved canonical support key; no fingerprint/private key was exported. This
closes the observed contact-pin gate alongside retained identity, settings and the
four-row history comparison. The frozen installed APK remains signed4f288cbb.

After fresh delta checks and the already completed27-table canonical/37-table panel
restore rehearsals, the three single-member paid overlays are loaded: HTTP4e2df679,
operator19efd0b4, reconcilerff4601aa. Policy is exact
`android-paid-108-119-123-125-126-v2`, retaining108/119/123/125 and admitting only the
accepted signed4f288cbb descriptor for126. Both collector pins now match HTTP4e2df679.
Only the independent HTTP API restarted; watcher/AWG/TCP PIDs and all unit files
remain unchanged, and the reconciler completes new normal timer cycles. The operator
current symlink, its target owner/mode and the unchanged archive members are retained.
Normal chat challenge/sequence progress is explained; protected canonical rows remain.
All37 panel tables' pre-existing rows/digests match, accounting for normal append-only
imports/audit records. Labels/users/passwords/events remain, panel5ae92f8c and read-only
generation2 manifest8602e652 are unchanged. Support IPC and the original notification
cursor/anchor pass; no new real notification delivery is claimed. Three fresh
subscription imports are ok/66 on the new HTTP hash; metadata source is ok. Three
complete automatic monitor cycles at14:03:39/14:04:59/14:06:19UTC import all three
inventory sources and metadata successfully, with no canonical production writes.

The settings screen is open and technical-information consent is still OFF. Canonical
epoch2/sequence30 remains an empty tombstone. Next owner action: enable “Технические
сведения для поддержки” and confirm its explanation; MIUI still denies injected
input. Then qualify the corrected installed bytes through API/collector/real card,
session/network/GeoIP and revoke/cleanup. Public125 and both invitations remain on125
over verified HTTPS. No APK rebuild/signing, server-image deployment, RU/HMAC work,
payment, term change, user message or publication. Android sourceba3e9370 remains
qualified; documentation head2da57fff has8 workflows PASS with Android133337546192
and phase0 still running, not full current-head acceptance. PR38 remains draft.

**Historical16 November13:38UTC — saved per-app policy preserved; fresh paid preparation PASS.**
The owner opened the selected-only display filter. Both saved applications match
the original125 and prior126 baselines; INCLUDE mode and saved count match, with
no draft/invalid/shared-UID ambiguity. No selection was changed or saved. Together
with the four-row history comparison this closes the observed settings/history
scope, not a full private-database export. The local contact-key dialog is still
NOT_OBSERVED; the chat list is open for the owner to display “Verify fingerprint”.
No fingerprint transcription or repeated USB-grant request is needed.

Fresh live HTTP/operator/reconciler hashes match accepted70a924db/a7c801db/40e1d721;
watcher/AWG/TCP/HTTP are active with0 restarts, reconcile timer active/last cycle
successful. Panel5ae92f8c is healthy; read-only aliases8602e652 remain generation2.
Consistent canonical backup verifies all27 tables and paid projections; encrypted
off-host decrypt/restore passes. Same-snapshot panel backup/isolated network-none
restore verifies37 protected tables, excluding both dynamic metadata tables. Its
temporary container is removed. Both collector configurations are privately backed
up with the accepted HTTP pin. Three paid-v2 candidates are staged and origin/policy/
single-member-delta verified on the server, NOT_LOADED. Active policy is still exact
108/119/123/125. No production DB write, service restart, APK/catalog change or key
access. Revalidate live delta before loading; do not restore these backups over live
events. Source5fe22abc has8 successful workflows; phase0/client builds remain running.

**Historical16 November13:14UTC — replacement history comparison PASS within observed scope.**
The owner opened the existing conversation. All four previously recorded message/
date/status pairs match exactly, once each, under the same row parent and in the
same order. This is the saved visible page, not a full message-database export.
No message was sent. Corrected installed4f288cbb, existing identity proofs and the
OFF/empty-tombstone consent result remain as recorded below. A fresh normal tap on
the visible app-VPN settings button still fails with INJECT_EVENTS/exit255; there
is no alternate injection or new USB-grant request. Options are open. Next: inspect
the existing saved per-app selection using the selected-only display filter, without
saving/changing policy. Local pinned-key UI/session/new-byte metadata/revoke/GeoIP
and publication gates remain. Exact paid v2 stays staged/not loaded; public125 stays.
Current documentation headfbd7444f has7 successful workflows; Android133318003937 is
still running (native race PASS, runtime matrix pending at readback), not a full
current-head CI PASS. Qualified Android sourceba3e9370 remains separately accepted.

**Historical16 November12:58UTC — corrected126 installed in place; bounded preservation PASS.**
After the owner enabled temporary USB support, the exact old installed SHA97513e3f
and replacement SHA4f288cbb both verify with the accepted signer. Normal install -r
loads the frozen50,478,496byte replacement without uninstall, clear-data or downgrade.
Pulled installed bytes match4f288cbb; UID, first-install time and five network settings
remain. Cold relaunch, three controls/two picker values, displayed Support ID and all
13 visible contact-list texts match. Fresh successful device/chat proofs issued after
installation confirm retained signing identities; canonical device/invite/chat pin,
subscription and event rows match. This is not full local-history/per-app acceptance.
Metadata is already OFF before replacement: server epoch2/sequence30 is a received
revoke with empty payload. Replacement/restart preserve OFF and the same tombstone;
this session did not toggle consent or perform that preceding revoke.
Existing exported tab/subscription intents permit bounded navigation without injected
taps or new endpoints. The chat list is open; selecting the existing support thread
still needs owner input. Do not request private-data transcription or another USB grant
merely to read UI. Paid126 remains staged/not loaded; no public release or new server
deployment. Source408 hosted paid passes; documentation59e37cb7 has8 workflows PASS,
with phase0/client builds still running. Original125→old126 evidence stays separate.

**Historical16 November — corrected126 signed; exact paid v2 qualified locally, not loaded.**
After the owner cancelled then explicitly repeated the local vault dialog, the
distinct ba3e9370/CI-merge0a2863b3 candidate is signed with the accepted certificate.
Immutable APK:50,478,496bytes, SHA4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134.
Package/code126/ARM64, signer,16KiB alignment and unchanged unsigned payload pass.
Old signed SHA97513e3f is not overwritten, re-signed or declared corrected.
Policy `android-paid-108-119-123-125-126-v2` admits this exact signed hash and retains
108/119/123/125. Both unsigned126 candidates and retired signed126 are negative cases.
Locked full paid gate501 PASS;153 focused and7 actual overlay-package tests PASS.
Policy source408fb282 also passes hosted paid run43868845382/job133304328602,
panel, readiness-wire, notification-route and messenger contexts. Other workflows
are still running at this checkpoint; this is not a full new-head CI PASS.
Three staged overlays change only paid_beta.py over current metadata/HMAC runtimes;
none is loaded. Source/audio assets are staged and verified, not published.
Redmi still has the old test126. A fresh known-target options tap is denied with
INJECT_EVENTS; the existing one-hour in-app USB grant has expired. The separate
read-only UI probe works without touch injection; current home says VPN off.
Do not reinstall/reset125 or bypass MIUI. Before replacement installation, obtain
the remaining fresh visible settings/diagnostics baseline through owner navigation.
No repeated one-button permission loop or private-data transcription. Remaining
replacement/session/revoke/GeoIP/publication gates are not PASS.

**Historical16 November12:23UTC — metadata delivery resumed; subscription projection repaired.**
Only the private subscriptions-source archive pin changes from617c7d75 to accepted
HTTP70a924db, after provenance/live SHA and negative-pin checks. Configuration backup
roundtrip, owner/mode and unchanged other fields pass. Local monitor timer alone is
paused, its cycle drained under the normal lock, then resumed; no server restart,
archive/image replacement or data rollback. Three ordinary imports at12:20:47,
12:22:01 and12:23:12 report ok/66 devices. Existing66 device handles and latest event
handles match the prior successful snapshot; four unique event rows remain. HMAC2,
metadata source and original notification baseline/cursor remain intact. RU processes
still match the accepted recovery; recovery and key rotation are not repeated.

Corrected native sourceba3e9370 now has all10 applicable hosted workflows PASS.
Android133023081315/run43782627662 passes carrier race, API35/27/28/31, separate
per-app routing and exact release payload. Its downloaded ARM64 artifact14190548672
is verified: CI merge source0a2863b3 has the identical tree to sourceba3e9370.
Distinct unsigned candidate126 is50,458,549bytes/SHA2dd0729b; package/code/ARM64 and
16KiB alignment pass. This does not qualify or alter frozen installed SHA97513e3f.
Replacement signing, exact signed descriptor and affected device/release gates
remain. Redmi is connected by ADB; this alone is not replacement acceptance.
[Current resumed-delivery receipt](releases/2026-11-15-device-technical-metadata.md#resumed-delivery--16-november).

**16 November12:06UTC — authorized RU recovery complete, RECOVERED_CAUSE_OPEN.**
Fresh consistent backup and isolated27-table restore pass. RU-only fence, drain,
grouped stop/PID0/no-jobs/zero handlers and retained-state validation precede the
sequential start of unchanged watcher/AWG/TCP; the original three-node command map
is restored. Six strict post-convergence observations span210.483s:66 applied records,
exact20 AWG/20 TCP sets, stable processes and admission renewal across the first
observed deadline. The first continuity check failed on a TCP restart during the
ordinary first reconciliation after the paused lease expired; both the failure and
separate post-convergence anchor are retained, not treated as an unbroken start.
Eight protected canonical-table fingerprints, transport identities/terms/prepared
state, six effective units and HMAC generation2 remain unchanged. Support stays up;
notification baseline/cursor remain4 with the original baseline time and matching
anchor. HTTP/peer services were not restarted by recovery. Fresh panel transport,
inventory and metadata imports continue. This restores service, not the unknown
cause of recurring watchdog/I/O delay or physical-client VPN acceptance.

Separate pre-existing metadata delivery gap: the panel subscriptions collector still
pins HTTP617c7d75, while accepted HTTP is70a924db; latest subscription projections
are unavailable (last successful15November13:47UTC). Canonical subscriptions and
enforcement are preserved. No pin was changed by this narrow recovery. Correct and
verify this exact producer pin when metadata work resumes; the earlier claim of
successful fresh subscription imports is not supported by this readback.
Public125, paid108/119/123/125 and frozen test126 are unchanged; no release resumes
automatically. [Recovery receipt and limits](releases/2026-11-16-ru-recurrence.md).

**Historical16 November11:42UTC — RU recurrence confirmed, NOT_RECOVERED / CAUSE_OPEN.**
Read-only diagnosis of the owner's new report finds a watchdog timeout at08:12:36UTC,
followed by protective AWG/TCP stops. The retained8s lock-deadline failure at08:13:10
belongs to a subsequent watcher start, not the initiating failure. AWG is failed/PID0,
TCP inactive/PID0; watcher retries rise335→349 and reconciliation fails. Incident-window
disk/pressure counters show substantial I/O delay, without attributing its cause.
Accepted node/gateway/watcher and HTTP/operator/reconciler hashes still match.
HTTP separately stops/starts at11:39:28–11:40:07 during this read-only diagnosis;
the initiating actor is unknown. Panel remains running and metadata imports continue.
No restart, recovery, backup restore, policy/key change or deployment was performed.
Metadata physical/release work is interrupted, not rolled back or declared complete.
[Current incident and recovery boundary](releases/2026-11-16-ru-recurrence.md).

**16 November00:38UTC — installed metadata reaches the real production card.**
The owner explicitly enabled the separate technical-information consent on the
authorized Redmi. Installed frozen126 sent authenticated observations; canonical
storage and the normal generation2 collector/importer agree on the existing device
handle. Model/Android12/API31/app126 and default Wi-Fi match the phone. Both available
operator fields are present; radio is UNKNOWN with permission_not_granted, without
adding permissions. AWG is a preference, not a session: DISCONNECTED/NONE is honest.
City/ASN remain unavailable/no_suitable_direct_observation; actual RU/AWG geography
and tunnel-underlay acceptance remain open. Multiple normal monitor cycles import
metadata and ordinary inventory/subscriptions. The authenticated real list/card and
filters pass at1440/390px; the temporary browser session was removed. Consent stays
ON after an ordinary process restart, as explicitly chosen by the owner. Canonical
identity/activation/chat pin/subscription/event count remain unchanged. No server
deployment, HMAC rotation, payment, public update or paid126 loading occurred.
The authorized short Wi-Fi→cellular test also reaches canonical storage and the
same real panel card at sequence13. Standard public ADB Wi-Fi control, not input
injection, performs the transition; Wi-Fi/mobile-data/airplane-mode settings are
restored exactly. This is default-network coverage while VPN is disconnected.

New release blocker: Android job133013037055 on documentation head7b86f3 fails the
mandatory carrier race gate before instrumentation. Downloaded evidence identifies
a real unsynchronized batch expiry read against credential-renewal commit, not an
infrastructure assertion or the earlier IPv6 probe. The same code is in frozen
source61b00409. A deterministic regression fails before the minimal shared-security-
IO correction; corrected batch tests pass five race-enabled repetitions and the
original leaf/CRL renewal cases pass. The complete Android carrier dependency
selection passes locally with packages serialized:13 packages,812 test/subtest
passes,55 skips, one package without tests, no failures; hosted CI is still required.
The initial local32-stream reset and missing-vector mount failure remain recorded.
Frozen signed bytes remain
unchanged, but cannot inherit this native fix: a separately qualified new candidate,
signature, exact descriptor and relevant installed checks are required before release.
Linux133013037148 separately fails downloading pinned appimagetool with HTTP403.
Earlier0610 full CI PASS remains historical, not a PASS for this newer run.
[Current real-chain receipt](releases/2026-11-15-device-technical-metadata.md#installed-metadata-chain--16-november).

**16 November00:10UTC — frozen126 installed; observed data preserved; release gate open.**
Original signed125 was updated in place at23:43:23UTC on the authorized Redmi
Note9Pro/Android12/API31/ARM64. Pulled installed126 matches the frozen signed APK:
50,478,496bytes, SHA97513e3f, accepted certificate; UID and first-install time remain.
Fresh post-install device/chat proof, canonical activation/binding/support pin and
subscription are preserved. Four visible settings, the exact two selected per-app
entries/mode, five Android network settings and four observed support-history rows
match125. This is not an export or comparison of the entire local message database.
Normal relaunch passes; new metadata consent remains OFF. The app again displays a
fresh non-paid-cohort subscription response, not a claim that VPN access is absent.
The owner re-enabled app USB support; status/snapshot work. A normal menu tap still
fails with SecurityException/INJECT_EVENTS. No bypass, repeated permission prompts
or further one-button navigation requests: the owner has declined that workflow.
Post-upgrade displayed contact fingerprint, actual VPN/session, opt-in/revoke and
installed API→collector→panel/GeoIP acceptance remain open. USB support does not
grant arbitrary taps or technical-metadata consent control. VPN is OFF; no network
setting changed; temporary USB debugging remains available for unfinished acceptance.
Android job132995666033/run43773890962 on0610be56 completes PASS, including API35,
27,28,31 and release-payload checks. Earlier failures/cancellation stay recorded;
this CI APK does not replace frozen source61b00409's signed bytes.
Three paid-only overlays are prepared from the actual installed HTTP/operator/
reconciler archives; only paid_beta changes, all other members remain exact.
Their archive-origin policies agree on108/119/123/125/126;7 actual-package isolated
tests PASS in addition to prior168/499 checks. These overlays are NOT_LOADED.
Fresh readback preserves HTTP70a924db, panel5ae92f8c and read-only generation2
manifest8602e652. No server restart/deployment, RU recovery, HMAC rotation, payment,
expiry mutation or public release. Public125/catalog8/paid108/119/123/125 remain.
[Installed-device receipt and remaining gate](releases/2026-11-15-device-technical-metadata.md#redmi-installed126--16-november).

**Historical15 November23:05UTC — Redmi authorized; private baseline partial, no upgrade.**
The same original125 Redmi is connected and authorized. A fresh authenticated
support request proves its existing device identity/activation; read-only canonical
chat binding and pinned support sender are retained privately. The app confirms a
current non-paid-cohort subscription status (not evidence of missing access/payment).
Bounded read-only UI observations cover home, visible settings and the contact list;
full local chat profile/fingerprint/history and per-app choices remain unobserved.
No IDs, messages or keys belong in chat/Git; no further owner data-entry forms.
One normal device reboot completed. KEYCODE_WAKEUP succeeds after it, but an actual
tap still fails with SecurityException/INJECT_EVENTS. Wake-up is NOT permission to
automate taps. Do not bypass MIUI, disable optimization or treat this as empty ADB.
Only owner-performed navigation is needed to expose the remaining screens; the
assistant reads/compares them locally without asking the owner to transcribe data.
The app remains125 with unchanged UID/first-install time. Frozen126 SHA97513e3f and
50,478,496bytes remain unchanged; no rebuild, re-sign, install or publication.
Fresh readback retains HTTP70a924db, panel5ae92f8c and read-only generation2 manifest
8602e652; the accepted paid watcher remains active/PID733875/restarts0. No server
write, RU recovery or HMAC rotation. Exact paid126 remains source-qualified/not loaded.
Android job132971537546 on0ecf2fe8 ends CANCELLED23:08UTC during the API27 stage,
after the configured75-minute job window. API35 runtime/per-app/conformance PASS;
99 main cases enumerate54 executed/45 conditional skips,0 failures, and the separate
per-app runner passes10 tests (TCP IPv6 routing15/15). API27/28/31 are not qualified
by this attempt. Bounded artifacts are retained; cancellation cause is not inferred.
[Current device evidence and remaining gate](releases/2026-11-15-device-technical-metadata.md#redmi-continuation2305utc).

**Historical15 November21:51UTC — signed126 frozen; USB session absent then.**
At21:30UTC one Redmi Note9Pro (Android12/API31) was authorized in ADB. Its pulled installed APK
matches the accepted public125 SHA/size and certificate exactly. No installation,
uninstall, data clearing, downgrade or network-setting change has occurred. MIUI
rejects UI input with SecurityException/INJECT_EVENTS; hierarchy capture also cannot
reach idle. The next owner action is enable Developer options → USB debugging
(Security settings), keep the screen unlocked, then finish private pre-upgrade
identity/settings/support/subscription evidence before installing frozen126.
At21:47/21:50/21:51UTC the ADB list is empty: reconnect that phone after enabling
the MIUI security-debugging option and approve this host. Do not infer attachment.
Paid499 local tests and corrected-sourcee977119d hosted paid/panel checks PASS.
Its first Android CI attempt has a TCP Connection reset, not a metadata-test failure;
three actual API35 metadata instrumentation cases PASS. The failed job's bounded
evidence is retained. Retry132963251910 passes the main debug/Friends instrumentation
but fails the separate per-app TCP IPv6 probe with SocketTimeoutException. Legacy
API stages are skipped; this is not a full Android CI PASS. Phase0 push/PR now PASS.
No Android/native/workflow change exists between selected source61 and e977; retain
both failed attempts, unchanged assertions and the previously qualified frozen APK.

**15 November20:46UTC — selected beta126 SIGNED, not installed/published.**
The existing operator vault was located by bounded filename-only discovery and
selected locally; after the owner explicitly retried an accidental cancellation,
the local password workflow signed the unchanged source61 candidate. Final APK:
50,478,496bytes, SHA25697513e3f62fe107a36e6e1453e07dfdf7fab33588ed637a676fb2cfb0d2de5b8,
accepted signer67a90d1b, package/code126/ARM64,16KiB alignment and unchanged unsigned
payload verified. The final bytes are read-only; no rebuild or re-sign is needed.
Exact paid126 source is prepared: policy `android-paid-108-119-123-125-126-v1`,
previous four descriptors unchanged,168 focused and499 full paid gate tests PASS.
This policy is NOT_LOADED. Sourcee7bd86c7 panel CI exposed its test's old four-release
list; the exact five-release assertion and demo non-insertion guard now include126.
No guard/pin is removed; corrected-head CI remains pending at this checkpoint.
ADB is empty at20:52UTC. Next: original125→126 and installed opt-in/revoke/GeoIP
acceptance on an authorized ARM64 device, before policy loading/publication.
No paid loading, publication, server deployment, RU recovery or HMAC rotation here.
Public125/catalog8 and production paid108/119/123/125 remain unchanged.
[Signed artifact receipt](releases/2026-11-15-device-technical-metadata.md#signed-candidate2048utc).

**Historical15 November20:22–20:26UTC — local owner input boundary.**
The selected source61 unsigned126 file/hash, CI ZIP provenance, package/code/ARM64
and16KiB alignment are reverified unchanged. Fresh readback retains HTTP70a924db,
panel5ae92f8c, matching generation2 keys/manifest and normal imports. Original RU
transport/watch PIDs remain active/restarts0; HTTP has a newer process with the same
accepted archive. No server restart, rebuild, recovery or rotation is performed.
The KDBX chooser was opened, but returned1 without a selected file or stderr; no
vault unlock/signature occurred. ADB is still empty at20:26UTC. The next concrete
input is selection of the existing release KDBX (or its path, never its password).
Compatible ARM64 USB acceptance remains necessary afterwards. Public125/paid policy
and all user data remain untouched;126 publication and merge are still gated.

**Historical15 November — metadata server path DEPLOYED; user release still BLOCKED.**
Minimal HTTP70a924db, generation2-aware panel5ae92f8c, collector and centralized
DB-IP Lite2026-11 are installed. No transport/watcher/paid reconciler restart or
whole-PR deployment. Three normal cycles14:10:15/14:11:35/14:12:54UTC import all
three sources plus metadata; source is `ok`,66 stable device handles,0 metadata
records (no signed installed126 consent yet). Real125 cards/filters/navigation pass
authenticated1440/390px checks; loaded logs exclude the test city query.
Qualified delivery sourcef42efdabb41d08adc6efb21a0deb3c9e5dea7657 has all13 applicable
push/PR workflows PASS, including full Android matrix; self-review5911281932 is not
independent approval. Real synthetic-vault signing tests5 PASS without production
secrets. Final documentation is separate from that source and from unmerged main.
The Compose reconstruction initially omitted the existing HMAC override. The strict
post-recreation check caught it while imports stayed paused; explicit override/mount
restoration and loaded-environment validation pass before resumption. A new preflight
guard prevents this omission. Generation2 manifest/key and existing importers remain.
Original public125 APK/signer and candidate audio sources are verified unchanged.
126 remains unsigned: local KeePassXC selection was not completed. No compatible
ADB device is connected. Exact paid126,125→126, installed APK chain and publication
are NOT accepted; public125/catalog8/paid108/119/123/125 stay unchanged.
[Delivery receipt](releases/2026-11-15-device-technical-metadata.md) ·
[Narrow deployment/recovery runbook](operators/technical-metadata-release.md).

**Historical15 November — metadata delivery resumed on the accepted RU/HMAC2 base.**
DEVICE-TECHNICAL-METADATA-1 remains selected. Fresh readback confirms the accepted
HTTP617c7d75/reconciler40e1d721/node125c796a and active unchanged RU transport PIDs;
panel remains alias-aware e44c3423, support active, generation2 manifest unchanged.
Qualified CI ARM64 beta126 is downloaded and verified unsigned; signing,125→126
on compatible ARM64 and installed production chain remain mandatory. No ADB device
is connected. The new fourteen-file panel overlay preserves all232 other application
files, including inventory/subscription importers and pseudonyms;13 packager checks
pass. This is independent preparation, not a metadata deployment/public release.
[Current delivery receipt](releases/2026-11-15-device-technical-metadata.md).

**15 November13:03–13:07UTC — RU RECOVERED_CAUSE_OPEN.**
Owner separately authorized controlled restoration after diagnosis. Fresh27-table
registry backup/isolated restore and all three paid projections pass; encrypted
offline backup decrypts correctly. RU-only fence, stopped/PID0/no-jobs/zero-handler
gate and retained-state validation pass. Same accepted watcher/AWG/TCP start;
original three-node command map is restored at13:03:16UTC. Six observations over
201.054s pass: stable PIDs/restarts0, actual20 AWG/20 TCP,66 applied revisions,
renewed cohort lease1794747946→1794748148 across the initial deadline.
Eight protected canonical tables, retained bindings/decisions/prepared state,
effective units and generation2 keys/aliases are unchanged. HTTP/peer worker did
not restart; support owner stays active. RU and both NL panel imports are fresh/ok.
No DB rollback, paid-term change, new binary or guard relaxation. Client VPN traffic
NOT_RUN and underlying latency CAUSE_OPEN; recovery is not a permanent fix.
[Recovery, preservation and remaining limits](releases/2026-11-15-ru-recurrence.md).

**Historical15 November12:46–12:49UTC — RU recurrence confirmed before recovery.**
Owner-reported outage is real: AWG failed/timeout and TCP inactive since12:06:49UTC;
watcher has67 restarts at12:46 and central reconcile fails. The preserved first
failure is COMMAND_TIMEOUT in tcp-query/engine_query at12:06:48.857UTC, not another
observed fsync failure:9.284s total against8s, query3.610s with2.326s remaining.
Systemd records a watchdog timeout next. Exact accepted node/gateway/reconciler
and watcher-unit pins are unchanged. HTTP/peer worker remain active. Host disk
pressure is corroborating evidence, not attribution to HMAC work or a provider.
No service/config/data changes or recovery are performed by this read-only check.
Prior permission was HMAC-only and explicitly excluded transport/paid restarts;
the owner subsequently confirmed the separate controlled RU recovery above.
[Diagnosis and exact recovery boundary](releases/2026-11-15-ru-recurrence.md).

**Historical15 November — DEVICE-TECHNICAL-METADATA-1 / IN_PROGRESS, NOT_DEPLOYED.**
HMAC prerequisite: **SWITCHED to generation2** using the owner's narrow approval
for source61b00409/documentationca076b7e. Both active keys and all consumers agree;
three automatic inventory/support cycles PASS, old key inactive, original identity,
history, requests, baseline/cursor preserved. No metadata API/schema/UI/APK rollout.
The strict worker drain passed: exit0, released lock, normal socket disappearance.
**Separate RU degradation observed during the window:** AWG failed on stop timeout,
TCP inactive since12:06UTC; paid-watch restarts and reconcile failures observed.
No transport/HTTP/paid service restart was issued by this cutover. HTTP process and
HTTP/reconciler archive pins remain unchanged. Causality is not established here;
RU CAUSE_OPEN remains, and this is not a healthy-VPN acceptance claim.
[Current cutover receipt](releases/2026-11-15-hmac-generation2-cutover.md).
Protected real-copy coverage:66 canonical devices/4 canonical events, all checked
stored references mapped,0 missing/conflicts. Restored support replay/pins and panel
event/card continuity pass without historical rewrites or an old runtime HMAC key.
70 focused source/support +48 panel +167 compatibility checks PASS. Six encrypted
backup round trips and the exact minimal support/panel overlays PASS in isolation.
Generation source61b00409's minimal HMAC overlay is installed; the rest of PR38 is not;
[rehearsal and bounds](releases/2026-11-15-hmac-migration-rehearsal.md).
Android job132651608837 failed on non-public NetworkCapabilities test mutators;
replaced with exhaustive pure classification and real public Android observations.
20 JVM tests PASS; source419279c8 Android full matrix PASS on rerun132666741992.
Source61b00409 Android full matrix also PASS on exact-head rerun132675960943,
including API35/27/28/31. Earlier per-app DNS failures remain recorded, not hidden.
Source61b00409 full Python/Cargo CI passes:6337-test context inventory covered,
6061 PASS/276 explicit SKIP. Separate failover, panel, paid, readiness, notifications,
Linux contexts and explicit support-runtime/closed-kit CI43672504816 also PASS.
Public125 activated on the isolated x86_64 bench, but its original ARM64 native
library faults in CPU detection under translation;125→126 is NOT_OBSERVED.
Owner-selected product task: explicit new consent, latest technical device/network
observations, production panel and compatible public Android successor to125.
Prepared product source includes body-bound versioned API, consent/revocation
epochs, latest-only seven-day storage, Android observation/events, collector and
panel projections/filters. None of these new runtime components is deployed.
Draft PR38 tracks preparation only; do not merge it as completed product delivery.
Android source now reserves0.1.18-beta126/code126 for the new separate consent path;
CI builds test artifacts, but no immutable release-signed126 is qualified,
installed or published. Public125 remains unchanged.
GeoIP candidate: local official DB-IP Lite2026-11 City/ASN pair, bounded
atomic updater and identity→AWG public-key→recent peer binding; raw IP never exported.
Controlled IPv4/IPv6 lookup succeeds; real installed-device city is NOT_OBSERVED.
Only RU/AWG provenance is prepared. NL/TCP and MESH lack a qualified direct peer
observation; report unavailable or a separately aged previous observation.
Earlier checkpoint tests/repairs are in the dated delivery report, not active
simultaneous failures. The metadata TLS/panel overlays and1440/390px rendering have
isolated checks, not production acceptance. Old support body/paid access remain.
Unused own emulator5590, Django18769, synthetic PostgreSQL55439 and the isolated
real-copy HMAC PostgreSQL are stopped. Private evidence/AVD data/backups retained.
HMAC cutover approval and final delta are complete. Remaining metadata gates:
qualify release signature, compatible ARM64 in-place upgrade,
exact paid descriptor and installed APK→API→collector→production panel delivery.
Remote main verified53a780d9ccfcdb2c3ec6141a197917190f9be7a5 (PR37 merged).
Dirty/diverged primary checkout preserved; isolated feature worktree starts at that
main. Public125/catalog8 and paid108/119/123/125 remain unchanged; no new APK or
metadata deployment is claimed. Phone deferred; RU CAUSE_OPEN and PR36
NO_GO_PREFLIGHT unchanged. [Scope, checks and remaining gates](releases/2026-11-15-device-technical-metadata.md).

**14 November — attribution failure-publication fixture repair / QUALIFIED, PR37.**
Sourcea5067ae24599023e6d3f2d14e6e8b95d30b5b810 corrects positive pipe/v2 readiness
producers; reader stays strict. Linux control source132604440606 and main132605128651
reported invalid_failure; documentation PASS132605100860 does not erase the race.
Interprocess handshakes prove empty/partial final-path rejection and pending+replace
acceptance (historical read bytes were not captured).100 scoped tests/6269 collection
PASS. Hosted tests132612972198 completed full pytest AND cargo; Linux control132612972299
completed full pytest, GTK/render/package/extracted recovery. Both artifacts prove
standard/root/snapshot314=0/0/0, coverage6269 and completed pipeline0/0/0. Own review,
not independent approval; ordinary integration tracked in PR37. Other CI is recorded
separately: source failover132612972043 (actual failover/auth/offline/revocation) and
readiness132612971919 also completed successfully. Documentation/merge-head runs
are not inferred successful from source results.
Production O_EXCL writer has a separate incomplete-publication contract limitation;
not changed or qualified here. PR36 NO_GO_PREFLIGHT / RU CAUSE_OPEN preserved.
[Evidence and checks](releases/2026-11-14-attribution-failure-publication.md).

**14 November — RU compact transport / NO_GO_PREFLIGHT, sourceea19c1d7 / PR36.**
Selected continuation after PR35/0d689d32 is complete at the authorized feasibility
gate, BEFORE a full probe rewrite. Actual compiled old records occupy64–96B;
direct libbpf v3 occupies24–56B. Same1871-event histogram:150232→82896B, still larger
than the shared32768B ring. Final exact-kernel KVM quota-pause control:1871 hits /
attempts,652 submitted/received/decoded/retained,1219 explicit output failures;
terminal maps obtained after join/detach independently of the ring. Two of three
normal microbursts also lose81/352 events. This is NOT the original fsync Gate A:
64 real pairs, lifecycle Gate B, matrix Gate C, matched overhead and new first-failure
integration are NOT_RUN after preflight rejection, not silently accepted.90 scoped
tests/6264 collection PASS; hosted CI remains separate. Limits unchanged, old v1/v2
sources and closed acceptances retained. No RU access/production/persistence changes;
CAUSE_OPEN. Single next boundary: separate architecture decision with a proven
worst-pause capacity bound under existing limits; no alternative started.
[Compact decision and receipts](releases/2026-11-14-ru-compact-transport-qualification.md).
Source PR phase043646233529/control43646233437 were IN_PROGRESS at22:07UTC,
not CI PASS. Subsequent receipt changes are documentation-only. No required branch
contexts/rulesets at review; ordinary integration, no disabled/bypassed checks.

**14 November — RU attribution v2 continuation / NO_GO, source417edbe2, PR35.**
PR34 baseline41ada7cf retained; original695ff6c3 remains NO_GO. Verified attach/CPU
fences, bounded allocation/reset generations and independent syscall ledger now
separate pipe drain, stream completeness and request lifecycle. Original16-cycle
burst:64 successful fsync, producer64 enter+64 exit, consumer17 enter/16 exit/16
unique pairs. All1871 producer attempts versus473 parsed window records:1398 lost
before parser/retention; EOF/END/exit0 does not make this complete. Shared32KiB
bpftrace ring overflow under unchanged10% quota rejects admission. Paced controls
are not the original burst gate. Advanced kernel matrix/valid overhead NOT_RUN after
rejection; no initial burst PASS was declared.73 scoped tests/collection6247 PASS.
Paced exact-source control:64 enter/64 exit/64 pairs,1914/1914 window records,
288 generations/32 ordinary address reuses; real partial control still NOT_RUN.
Hosted source phase043643172522/control43643172588 were IN_PROGRESS at21:31UTC,
not whole-CI PASS. Documentation head does not change the qualified executable files.
No production access, deployment, third RU collection or persistence change. RU
CAUSE_OPEN; closed stages below retained. That proposed compact-transport continuation
was separately selected and ended at the negative feasibility gate above; no
original burst or full-matrix PASS followed.
[V2 evidence and limitations](releases/2026-11-14-ru-attribution-v2-qualification.md).

**14 November — RU-FIRST-FAILURE-ATTRIBUTION-QUALIFICATION-1 / NO_GO, PR34.**
Candidate/reducer and disposable KVM fixture implemented; exact RU kernel7.0.0-30
and BTF match verified. Real clean16-cycle gate FAIL:162 request records have zero
allocation generation;12/64 expected fsync enter/exit pairs retained. Python pipe
drain/EOF/END succeeds but complete=false; no full-stream or attribution acceptance.
Remaining CPU/reclaim/queue/service/two-writer/mixed kernel scenarios NOT_RUN after
rejection, not PASS. Source695ff6c3:60 scoped tests/collection6234 PASS; limits unchanged.
Hosted phase0/control were still running at the integration checkpoint, not claimed
green. Its then-proposed producer identity/readiness/drain redesign was separately
selected and completed as v2 above, not a third RU capture. No production changes; CAUSE_OPEN and all closed stages
retained. [Qualification decision](releases/2026-11-14-ru-first-failure-qualification.md).

**14 November — RU-PERSISTENCE-PRESSURE-1 / FINAL_ANALYSIS_COMPLETE, CAUSE_OPEN (PR33).**
Both finite windows and original failures analyzed; source/trace/extraction hashes
verified, duplicate exports/overlapping rings counted once. First349.878s, refined
1171.448s; refined final has4096 of4842 processed phases and only the last60 counters
(14:54–15:00UTC), not a complete detailed run. Stop was CPU202.841517ms>200ms;
wall1.999824s<10s, not the first window's306ms. Shutdown does not drain trailing
tracer stdout; no false end-to-end completeness claim from zero lost indications.
747.740ms successful fsync is counter-bracketed but journald concurrence does not
attribute the old8.65/9.26s failures. No product fix is justified by this dataset.
38 offline analysis/observer tests and collection6212 PASS; exact coverage, bounds, statistics and
reproduction are in the [final analysis](releases/2026-11-14-ru-persistence-pressure.md#final-analysis--complete-cause-remains-open).
One fresh read-only check18:27:25UTC: RU watcher/AWG/TCP same PIDs/invocations,
restarts0;64 applied/20 allowed, zero engine mismatches/prepared, state age2.469s,
no failure. HTTP PID changed separately; cause unassigned. No deployment/restart.
Single proposed next: isolated qualification of an event-driven first-failure
attribution recorder under unchanged limits; not a third RU run or automatic task.
Tomorrow's original ceiling is no longer a waiting condition. Closed client/paid/
support/notifications/CI results and original dirty checkout retained.

**14 November — CI-RUNNER-COMPLETION-1 COMPLETE / CI_ONLY, integration PR32.**
Qualified executable sourcefd1d87941888f33773cab9e015a57358f0e67d39; later report
changes are documentation-only. Raw diagnostic60b3ff87 proves cleanup/wrapper/tee
all exited0 after667.87s while the hosted step continued until its external timeout.
Unbounded collect-only parameter lines (up to1,048,685 bytes) stalled hosted console
processing, not Python cleanup or an open child pipe. Console lines are now bounded
to2048 bytes; tee retains the full byte-exact artifact and every pipeline exit code.
Collection6203, local31 regressions PASS. Final phase0 job132506529152 completed
the full step in507s and then cargo PASS; Linux control132506529441 in519s, then
GTK/render/recovery/package/extracted checks PASS. Actual final PR failover/auth/
offline/revocation132506528873 PASS, not just Docker build. All original inventory
entries, assertions, pins, lockfiles, UID/Python3.13/3.14 contexts and25min limit retained.
Whole CI is NOT universally green: separate Client builds/linux132506592194 failed
appimagetool download HTTP403 (exit22); an earlier same-source push failover build
failed existing150ms readiness-attempt assertion. Both are retained, not hidden or
relaxed; final applicable PR gates passed. No production deployment or public release.
Historical CI handoff, now analyzed above: RU remains CAUSE_OPEN;
entry and exit extractions ci-entry-20261114-1506 / ci-exit-20261114-1713 have identical
start/final/empty-error SHA256. Unit active/exited/MainPID0/Resultsuccess, safely stopped
after1171.45s on sample_cost_limit, no gateway failure. No restart/window extension.
Final-window analysis is completed separately above; no automatic collection or
analysis is scheduled, and no waiting for another incident is required by this stage.
[CI evidence](releases/2026-11-14-ci-runner-completion.md).

**14 November — historical RU collection/qualification observations (final analysis above).**
Read-only entry confirms actual node125c796a/gateway9023d2c3 (not main), active
watcher/AWG/TCP with unchanged PIDs3952264/3952267/3952276, restart counters0,
fresh applied state and no current first-failure file. Paid125 and all closed
Android/support/notification results retained; no preventive restart or access change.
Historical8.651672s/9.259661s failures prove persistence deadline overruns, not the
competing writer/memory-pressure source/provider cause. Exact installed source has
TICK_SECONDS=2 and two durable readback writes per cycle. Attribution is still OPEN.
Finite phase/process/cgroup collector qualified for181.50s:75 cycles/300 fsync,
no lost events/failure; lease renewed across its initial deadline and independent
AWG/TCP readback PASS. Unit CPU3.63% of one core/peak74MB. Local observer27 /
collection6191 PASS. PR29 merged59cd72ed; first observer window43eb84eb ran in RAM
from14Nov14:19:16 for349.88s, then stopped safely on its200ms sample-CPU limit. Exact
unit/output/extraction command is in the report/runbook. First747.74ms fsync trigger
saved/extracted, not an8s failure or attribution proof. No persistence fix installed.
Paid archives/configs/units and all runtime PIDs retained;17 protected groups are
byte-identical. Two remaining differences were audited against the matching prior
backup: one observation_source and one support_sender NULL→existing official sender;
device/public/support-ID mappings unchanged. No rollback of concurrent live changes.
Notification baseline/cursor4, zero jobs,2 conversations/5 messages retained at IPC
readback. Full first-window result extracted; lower-cost kernel-thread path qualified
for181.99s/75 cycles, sample CPU mean/max122/152ms with unchanged limits.29 tests /
6193 collection PASS. PR30 mergededd10793; source38e9f403 reactivated14:40:36UTC
with the same limits and original overall time budget: normal deadline15Nov14:18:47UTC,
hard ceiling14:19:16UTC. No automatic diagnostic restart loop. Current exact unit,
paths and prepared extraction command are in the report/runbook.
At14:47:24UTC the revised collector is still running after408s (unit CPU10.785s,
peak87.47MB, disk read/write0), beyond the first window's349.88s stop. At14:47:26
actual RU engine/readback check:64 applied/20 allowed, no mismatches/prepared/failure,
same PIDs/invocations; lease renewed past the14:42:12 initial boundary. Full24h
stability is not claimed. Further protected table changes: none at final readback.
Do not start payment-provider/card-refresh; CI repair is completed separately above.
[Current scope and bounded evidence](releases/2026-11-14-ru-persistence-pressure.md).
Historical CI entry: phase0/tests132438099847 and Linux132438784552 failed externally
after inner coverage PASS; downstream checks skipped. The separate CI completion fix
and exact-source qualification are recorded above, not attributed to RU observation.

**14 November13:05UTC — SUBSCRIPTION-NOTIFICATIONS-1 DEPLOYED_VERIFIED.**
After the owner's prepared sudo action, the pinned ac3479bf worker/collector,
systemd timer/drop-in and five-file console image61e4df54 are installed and enabled
on joker-XPS; both RU read-only helpers are installed. PR26 mergedfe6a317c; PR27
documentation merged023dcd92. Public beta125/catalog8 and paid125 archives retained.
Atomic baseline12:48:20UTC excludes the actual4 historical events, not delivered;
cursor/highwater4, zero automatic jobs/messages, one future boundary tracked.
Three cycles plus controlled worker restart PASS; independent actual panel IPC,
rendered notification section, installed hashes and source freshness PASS. Existing
2 conversations/5 messages, identity/request mappings,19 protected canonical groups,
users/settings/volumes, RuntimeDirectoryPreserve=yes and inode333786 retained.
Consistent canonical, panel and stopped encrypted-history backups/isolated checks PASS.
Late terminal ACK and reversible accepted106 reference fixes qualified. Collection6164,
422 core/48 panel/25 reference-package checks and actual failover/auth/offline/revocation
PASS. Overall CI **not PASS**: Linux control43591863123 timed out its25-minute enclosing
step despite all pytest contexts returning0; phase043591863104 tests subsequently
also ended by external timeout (separate CI-RUNNER-COMPLETION-1).
Client builds now PASS; no APK was published. No new real event or automatic stored
receipt: **NOT_OBSERVED**, separate from deployed-route acceptance. No deployment
blocker remains. Payment provider, client-card auto-refresh and RU cause are separate.
[Production receipt, exact CI limits and safe disable](releases/2026-11-14-subscription-notifications.md).

## Earlier status checkpoints (historical, not current next actions)

**14 November12:37UTC — PR26 merged; RU reader installed; local activation awaits owner.**
Mergefe6a317c2ee115b2bc3c3f5e9d65fb119d43fa07 verified on remote main; executable/
reference sourceac3479bf unchanged. On RU box-932982 only support-bindings-read.py
and subscription_events.py are installed, root0644. Both read routes, resumed cursor
and rejected arbitrary command PASS; canonical backup/isolated restore PASS.
All19 protected groups, all paid125 archive bytes/configuration/units and transport/
HTTP PIDs unchanged. Current64 devices/118 invites/1 subscription/4 events; new events
not observed. Existing local support PID1285950/NRestarts0, binding timer and actual
console IPC/history (2 threads/5 messages) remain healthy; console image50de6f25.
New worker/timer/panel image are **prepared, not installed/enabled**. No production
baseline or retrospective send; new mechanism cycles/restart and real ACK remain
NOT_OBSERVED. Root execution on joker-XPS still requires interactive authentication.
The exact prepared helper/hash/command and result receipt are in the
[operator runbook](operators/subscription-notifications.md#prepared-administrative-action--14-november).
Applicable route/reference/package and actual failover gates PASS; independent
hosted phase0/Linux control/Android still IN_PROGRESS, **not general CI PASS**.

**14 November12:34UTC — notification source gates complete; general hosted CI separate.**
Onac3479bf the notification/reference/package/panel/paid/messenger gates and completed
Docker full-suite command plus actual failover/auth/offline/revocation pass. These
are the applicable server-route gates; no required check is removed or bypassed.
Standalone hosted phase0 tests132438099847 and Linux control remain IN_PROGRESS,
not PASS (phase0 full step started11:57:41UTC; no completed log/receipt yet). Android
CI also remains separate; no new Android build/publication is used for this task.
Proceed with ordinary source merge and helper-only RU preparation, not a claim that
all CI or production acceptance completed. Local privileged installation still needs
the exact prepared OS-prompt action; baseline/cycles/real receipt remain unobserved.

**14 November — notification continuation: scoped CI/real failover PASS; install prepared.**
Code/referenceac3479bf:422 core,48 panel,25 reference/package and6164 collection PASS.
Hosted route/messenger/panel/paid/readiness/Linux voice/candidate PASS. Phase0 actual
failover/auth/offline/revocation PASS; standalone full suite still pending, not yet
full-CI PASS or merge. Fixed-host checksum-pinned helper for joker-XPS is ready;
RU has a separate authorized admin path. Canonical/panel isolated restore PASS.
Support is still running its accepted baseline; no production notification baseline
or automatic send. Final gate/merge and the prepared interactive sudo action remain.
[Exact helper, checksums and action](operators/subscription-notifications.md).

**14 November — accepted support reference delta repaired, final CI pending.**
Original106 hashes/inventory and subscription119 patch unchanged. Explicit support1
patch from10d353d8 plus support.py dependency pins reversibly connect all accepted
modules; reverse support, subscription119 and platform deltas restores106 exactly.
Reference/package25 PASS; full collection6164 PASS. No deployment/baseline yet.

**14 November — notification late-ACK correction qualified, NOT DEPLOYED.**
Terminal job state and message delivery fact are separate. Real mailbox/valid ACK
regressions cover superseded/expired jobs and immediate panel observation without
reviving sends;50 scoped support and48 panel tests PASS. Terminal natural-boundary
aliases for late explicit expire are pinned. Reference-contract repair, final CI,
merge and prepared administrative install remain pending. No production baseline.

**14 November — SUBSCRIPTION-NOTIFICATIONS-1 source checkpoint, NOT DEPLOYED.**
Final code6cd2771f: hosted route43587126587, panel43587126690, messenger43587126573,
paid43587126669 and readiness43587126622 PASS; author-side review recorded in PR26
(ready for review, not merged; no independent approval claimed). Fresh separate
lockfile environments:193 core/identity checks,46 panel checks and6150 collection PASS.
Prerequisite full Docker suite43585268077 reaches all contexts: standard has only
the3 reproduced baseline reference failures; root258 and Python3.14 snapshot98 pass.
No full-CI PASS or deployment claim. Administrative execution is still required.
Hosted notification route43586664982, panel43586665041, paid compatibility43586664957
and readiness43586664978 PASS on sourcea63e4d29. Linux voice fails three unchanged
messenger-reference checks, independently reproduced on entry main1b186e15; no
historical manifest was weakened. Review adds monotone observed-highwater protection
and an explicit request-conflict regression. Deployment remains blocked/pending.
Committed-event/deadline producer, durable jobs and official support outbox route
implemented; isolated real mailbox/storage ACK/panel chain passes.317 support
regressions,46 panel and165 notification/paid/subscription checks PASS (overlapping
selections, not a combined total). Collection6150 PASS; hosted full CI still pending.
Read-only production preflight retains paid125 policy,64 devices/118 invites/
1 subscription/4 events and accepted support unit/RuntimeDirectory. No real event,
message, APK or production source changed. Installation needs host administrative
execution: `sudo -n` currently requires authentication. Backups/restore rehearsal,
review/merge and deployment acceptance remain OPEN. Production notification baseline
is NOT initialized; no retrospective send or real automatic receipt occurred.
[Evidence and remaining gates](releases/2026-11-14-subscription-notifications.md).

**14 November — CI-COLLECTION-NAMESPACE fixed; SUBSCRIPTION-NOTIFICATIONS-1 selected.**
Reproduced the root/desktop `test_chat_service` import mismatch. Server tests now
use `test_chat_service_sender.py`; the full-suite inventory keeps stdout/stderr.
Collection PASS:6149 tests, unchanged testpaths. Focused regressions24 PASS.
Local GI must be appended after locked dependencies, not prepended over them.
Full hosted CI is not yet a PASS. Notification implementation/deployment remains
pending; public beta125/catalog8 and accepted paid/support runtime are unchanged.
[Current task receipt](releases/2026-11-14-subscription-notifications.md).

**14 November00:55UTC — SUBSCRIPTION-PAID-125-COMPAT DEPLOYED_VERIFIED.**
PR23 merged137f85dc; separate PR24 mergedf626fb4a after scoped paid/panel/readiness CI.
Actual HTTP/operator/reconciler load `android-paid-108-119-123-125-v1`, including exact
public125.123 admission is explicitly new relative to the previously installed108/119;
its prior source/package acceptance was not mistaken for deployment. Only paid_beta
changes in three baseline-derived archives; support/recovery bytes preserved.
441 paid regressions,77 panel tests,38 actual-overlay tests PASS; nonempty backup and
isolated restore PASS. Six observations/608s and final readback confirm fresh panel,
all-node lease renewal, stable RU transports and unchanged19 protected groups:
64 devices/118 invites/1 subscription/4 events/52 chat bindings/1 service sender.
Support worker/history/bindings unchanged; current operator path resumed00:55:42UTC.
Collector's preexisting stale HTTP pin corrected; no real payment, APK rebuild,
transport restart or DB migration/restore. Full generic CI still fails at collection;
that separate issue is NOT a full-suite PASS. No remaining paid125 delivery blocker.
Next product task: addressed confirmed-subscription-event notifications, queued only.
[Exact outcome, CI limits and rollback](releases/2026-11-14-subscription-paid-125-compat.md).

**14 November — tablet109→125 in-app update PASS — подтверждено пользователем.**
Owner confirms successful download and installation on the real tablet via the
application update button; the previous1–2% interruption did not recur. No repeat
tablet test is required. This is user acceptance, not instrumental installed-SHA,
complete-data preservation verification or proof of the old beta113 download cause.
Public/owner-installed Android remains0.1.18-beta125/code125, signed catalog8.
Paid eligibility is separately verified by SUBSCRIPTION-PAID-125-COMPAT above,
not implied by APK publication. [Receipt](releases/2026-11-13-android125-publication.md).

**13 November14:26:54UTC — Android125 PUBLIC; invitation/updater125, catalog8.**
Exact qualified signed125 and matching audio source are published; original113
downloads are retained. Independent verified-HTTPS full APK/source readback, signed
v2/legacy discovery, both invitation paths/CSP and unchanged Windows delivery PASS.
CI43048235831/sourceb293f9ac, original signer, payload equality and alignment recheck
PASS; metadata/signature/invitation regressions56 PASS. One nginx HUP only: protected
records, support configuration and backend/transport processes unchanged. Owner
already has125; no phone reinstall, APK rebuild or all-users-installed claim.
Optional update, no new VPN entitlement. Public announcement delivery, cold restricted
bootstrap and RU cause/replacement remain open, separate from this publication.
[Publication identity, gates and recovery](releases/2026-11-13-android125-publication.md).

**13 November — Amsterdam1 read-only health PASS12:33–12:35UTC.**
Canonical NL1 `185.10.158.212`: watcher/AWG/TCP active, stable PIDs/restarts0;
three samples/131.591s confirm fresh applied readback,64 records/52 allowed, exact
persisted TCP users and actual renewal1794573284→1794573419 across initial expiry.
No current transport failure. Monitoring/restricted-bootstrap/Reticulum/mailbox
active; TCP443 reachable3/3, panel snapshot fresh/`ok`, disk37GiB free and no sampled
memory/I/O full pressure. No restart, remote write, rollout or phone operation.
USER_TRAFFIC NOT_RUN: this is not authenticated phone VPN/DNS/HTTPS/egress acceptance.
RU recovery/cause and replacement remain separate/open as below.
[Read-only receipt and actual runtime hashes](releases/2026-11-13-amsterdam1-health.md).

**13 November — RU recurrence recovered; disk/resource-pressure cause still OPEN.**
First failure01:36:28.115UTC: `TRANSPORT_OPERATION_DEADLINE`, decision-state
`persist_directory/after`,9.259661s against8s. Persistence consumes6.511998s;
queries2.194040s. The containing sysstat interval also records high disk wait,
swap and memory/I/O pressure; no exact competing writer/provider fault is proven.
AWG/TCP stopped; watcher-only restarts reached1046 without restoring them.
RU-only fence and retained-state validation precede an unchanged-runtime restart
at11:58:12UTC; exact command map restored11:58:13UTC. Six samples/197.795s PASS:
stable PIDs/restarts0, fresh applied readback,64 records/20 allowed, exact persisted
TCP clients and actual renewal1794571181→1794571389 across initial expiry.
Protected64/118 device/invite records, paid1/4 and chat52/1 tables, code/units/policy,
support configuration and keys remain unchanged. HTTP is not restarted. Fresh RU
panel snapshot12:01:42UTC is `ok`; panel HTTP200, but USER_TRAFFIC NOT_RUN.
Result **RECOVERED_CAUSE_OPEN**, not a permanent fix. RU replacement remains
WAITING_FOR_HOST. No NL, neighbouring-service, phone, subscription or release change.
Installed owner Android125 and confirmed support exchange with tunnel OFF retain
their accepted scope; public Android broadcast production delivery remains NOT_RUN.
Local root/data free space1.9/2.6GiB before/after; no cleanup/build or data removal.
[Evidence, recovery gate and remaining limits](releases/2026-11-13-ru-recurrence.md).

Earlier entries retain their observation-time state, not current RU health.

**12 November — SUPPORT-CHAT-1 owner round trip confirmed with tunnel OFF.**
Owner reports «сообщения приходят и уходят» after the125 in-place update. Readback
through the installed panel IPC finds one authoritative `verified` support thread:
one outgoing message `recipient_stored` and one incoming reply `received`, latest
message timestamp13:10:30UTC. This corroborates real addressed delivery/storage in
both directions, not only installation or an ordinary-chat assumption. The ACK means
stored, never read. Worker is active/running, NRestarts0. No message sent by this check.
Core physical panel↔owner Android125 exchange is confirmed. The owner subsequently
clarifies «туннель был выключен»: user-tunnel-OFF is owner-confirmed, not inferred
from ACKs or a new automated phone probe. That physical condition is closed; do not
repeat installation/exchange for it. Network type, offline/restart/closed-browser
conditions were not observed; retain isolated checks separately. Public-broadcast
delivery, cold restricted bootstrap and full history/settings retention remain
unclaimed. No new runtime action or live send accompanies this clarification.
[Physical receipt and remaining boundaries](releases/2026-11-12-android125-owner-install.md).

Earlier12 November entries retain their observation-time state.

**12 November13:06 UTC — owner phone updated123→125 in place.**
Physical Redmi Note9 Pro /Android12 now runs signed0.1.18-beta125, versionCode125.
Exact installed APK SHA256f1c5bf57 matches the qualified private artifact; both old
and new APKs verify against the original67a90d1b signer. UID, first-install timestamp
and data directory are unchanged. No uninstall, data clear, reenrollment, key export
or public release. Normal launch and30.561s stable-process/bounded crash check PASS.
MIUI prevents automated UI inspection/control; history/settings and cryptographic
identity retention are not independently verified on the physical phone. Existing
isolated preservation evidence remains separate. Next physical action: owner opens
Chat and checks existing history/settings, then verifies authoritative enrollment
before any separately approved addressed send/reply. No live message/broadcast sent.
Public/invitation/catalog versions remain unchanged;125 is installed on this owner
phone only, not a public rollout. RU remains RECOVERED_CAUSE_OPEN as recorded below;
no gateway operation is part of this update.
[Installation, checks and limits](releases/2026-11-12-android125-owner-install.md).

**12 November — RU recovered; persistence-timeout trigger identified, cause OPEN.**
Owner reports stopped services. Preserved first failure11Nov21:12:13.800732UTC:
`TRANSPORT_OPERATION_DEADLINE`, `persist_directory/after`,8.651672s against8s.
This occurrence is dominated by synchronous state/attempt persistence, not TCP:
three engine queries total0.034137s; four fsync calls total7.425943s. Watcher-only
restarts leave AWG/TCP stopped;1354 restarts were observed before recovery.
RU-only fence, retained-state validation and sequential unchanged-runtime restart
completed12Nov10:37:44UTC; original command map restored10:37:46UTC. No NL changes,
timeout relaxation, new binary, subscription change or database rollback.
Six samples over196.377s PASS: stable PIDs/restarts0, fresh applied readback,63 records,
20 allowed, exact persisted TCP users and actual renewal across the120s lease.
Protected device/invite/subscription/event/chat tables, units/code/policy/support
configuration remain identical. Fresh RU panel snapshot10:42:35UTC is `ok`; panel
HTTP200. Phone DNS/HTTPS/egress were NOT_RUN, so no end-to-end VPN traffic claim.
The underlying storage delay and earlier incidents remain open; RU replacement is
still WAITING_FOR_HOST. Support-only HTTP16d96eb7 is preserved, not replaced by main.
SUPPORT-CHAT-1 physical acceptance and public announcement delivery remain open;
no phone, chat message, public broadcast or client version changed in this incident.
[Incident evidence and recovery scope](releases/2026-11-12-ru-recurrence.md).

The11 November entries below are historical checkpoints, not current RU health.

**11 November — SUPPORT-CHAT-1 backend ENABLED; physical acceptance remains open.**
Existing owner account can open card → «Сообщения · личная поддержка» and `/messages/`;
actual authenticated HTTP200 and explicit legacy-client blocking PASS. Panel image
50de6f25/database0013/users/passwords/volumes are unchanged; only a read-only socket
was attached after independent backup restore37 tables/949640 rows. Chat-only sender,
encrypted durable state and forced-read collector are installed; no phone keys copied.
PR20 merged710338b0, CI43048235831 PASS; PR21 merged340c905b, runtime CI43055427259
PASS. RuntimeDirectory preservation fixes the actual Docker stale-bind defect:
container IPC and owner HTTP survive restart and separate stop/start. Fresh authority
lease renews1794413022→1794413144; recipient_stored remains storage ACK, never read.
Isolated round trip/offline/retry/closed-browser receive/restarts PASS;125 in-place
preservation, API27/35 no-VPN/no-cache actual100s renewal and audience checks PASS.
Signed ARM64 beta125 is private and NOT installed/distributed. No physical ADB phone;
123 is only the last verified install. Remaining physical action is one agreed owner
phone session: in-place125, authoritative enrollment, approved addressed send/reply.
No production message/broadcast sent here; production Android public-feed delivery
and cold no-cache restricted bootstrap remain NOT_RUN. RU watch/AWG/TCP PIDs and
restart counters unchanged; historical stop cause/replacement remain open.
Root979MiB→2.5GiB after bounded build-cache cleanup; final2.3GiB, still low capacity.
[Receipt/rollback](releases/2026-11-11-support-chat-125.md) ·
[RU guide](operators/support-chat.ru.md) · [EN guide](operators/support-chat.en.md).

The source-candidate entry below is a historical checkpoint.

**11 November — SUPPORT-CHAT-1 resumed; beta125 source candidate, NOT deployed.**
Source baseline is merged PR19 /93d0b9f1, installed panel remains50de6f25/database0013
with the separate public publisher healthy. The selected change adds an explicit,
proof-bearing chat-only support identity: no synthetic Android activation, invite or
paid/VPN entitlement. Android125 accepts the independently validated optional
publisher_configuration alongside support_configuration; neither grants the other's
role. Prior124 isolated round-trip evidence remains scoped to that source, not125.
Root free space increased from979MiB to2.5GiB by pruning only unused Docker build
cache older than7 days (1.557GB); images/volumes/keys/data/rollback are preserved.
ADB currently lists no physical phone; last verified owner install is123, not a fresh
observation. RU remains active, but stop cause and replacement stay open.
Commissioning, current hosted CI,125 artifact and physical acceptance remain open;
no addressed production message or public announcement was sent.
HTTP deployment must use a support-only overlay of observed a59956c4: installed
paid/restricted/recovery fixes differ from main and must remain byte-identical.
[Current implementation/acceptance record](releases/2026-11-11-support-chat-125.md).

Earlier entries below are historical checkpoints, not simultaneous selected tasks.

**11 November13:17 UTC — SYSTEM-MESSAGES-1 ENABLED; no public announcement sent.**
Installed panel and separate permanent publisher now use immutable image50de6f25
(qualified source4c85cecb; PR18 ordinary mergeb896b38a). Final hosted panel
CI43023898059 PASS, including deployment-boundary checks. Database0013 is installed;
console/publisher/PostgreSQL healthy, panel HTTP200. The existing owner's unchanged
account sees the list and compose form; no new ordinary-operator permissions were
granted. Publisher alone receives the dedicated0600 announcements-only token;
its verified HTTPS feed read succeeds. Queue0, public feed still the same3 events,
no POST/publication/client-delivery test. This is public broadcast, not a private
message to the owner's phone or the addressed support worker.

Fresh backup independently restored36 tables/939954 rows, all fingerprints equal.
After migration23 protected tables were identical; all original rows in10 active
tables remain. Only user `last_login` changed; password/identity/permission assignments
are unchanged. Extra rows are observations/audit/live sessions after monitoring resumed.
Monitoring timers resumed and both services completed successfully. Previous image,
volumes, users, private backup and rollback helper remain; no live DB restore occurred.
One stopped beta109 test container was archived/verified then removed with approval;
no images/volumes/neighbouring services were pruned. Root still has only988MiB free.
RU HTTP/watch/AWG/TCP are active; transport PIDs/restart counters and notice source are
unchanged. HTTP PID changed externally during the window (no restart command here);
the feed and publisher HTTPS readback work. Do not claim the earlier RU disk-latency
incident's cause is fixed. No Android build/version/catalog/phone change occurred.
PR18 had no independent approval: owner-authorized activation/readiness review is
recorded separately from CI, not misrepresented as an independent reviewer approval.
Exact image, backup hash, rollback and limits: [report](releases/2026-11-11-system-messages.md#activation-receipt).

Earlier entries below are historical checkpoints, not the installed state.

**11 November — SYSTEM-MESSAGES-1 selected by owner; implementation, not rollout.**
The panel now has a separate public-system-announcement workflow under the existing
operator login: immutable preview, explicit audience confirmation, durable same-ID
queue and an external HTTPS publisher. View/send permissions and CSRF are separate;
the web process has no publisher token or phone identity. Unknown network outcomes
require explicit same-ID retry. Only exact live public-feed readback marks published;
delivery, read receipts and replies are not claimed. This is the existing service
feed, not SUPPORT-CHAT-1 and not addressed subscription events. No Android change,
release/version increment, production announcement or installed-panel update.
Final local panel regression295 PASS (44 new checks), existing announcement/CI
contracts38 PASS; actual Chromium → durable queue → canonical HTTPS API → feed →
encrypted client store/restart PASS. Lost-response retry uses two POSTs but one event;
desktop1440/mobile390 rendering passes. Physical Android/production delivery NOT_RUN.
Scoped hosted panel CI43020554360 PASS on19b6ab37: migrations/regression, existing
browser retry checks and actual allowlisted image build/check. Android/support jobs
are intentionally skipped for this panel-only change. Final readback: installed
panel still imagec179d1ae, healthy/HTTP200; temporary test DB removed. Root has204MiB
free. Review/merge, disk headroom and fresh backup/publisher commissioning remain.
This follow-up changes documentation only; qualified runtime source is19b6ab37. See the
[system-message report](releases/2026-11-11-system-messages.md).
Previous support CI43008983724 actually passed all three jobs on26727eb7; downloaded
unsigned124 remains that exact artifact, not a build of these subsequent panel changes.
PR18 remains unmerged; production disk headroom, fresh backup/isolated restore and
review/commissioning gates remain. RU is not operated in this selected task; its
last recovery and open disk-latency cause are on68afd2e6, not requalified here.

Earlier entries below describe previous checkpoints, not additional active tasks.

**11 November — owner requests production; preflight, not rollout.**
Scoped hosted CI43007041835 is actually running on3d2f8d1c: panel PASS;
contracts287 PASS/1 stale Android UI-pin failure, retained. Four support-only Java
deltas and two additive RU/EN resource deltas are reviewed and explicitly pinned;
no file is excluded from the provenance guard. This source-only test correction
needs a fresh scoped run; the earlier Android job is not a final-head qualification.
The existing panel remains imagec179d1ae/database0011, healthy/HTTP200. A consistent
PostgreSQL exported snapshot was restored into a separate networkless RAM-backed
PostgreSQL: all36 tables/929830 row fingerprints match; the live database was not
restored or migrated. The first verification failed on temporary-sort disk space;
the corrected streaming-hash verification passed without sorting on the live disk.
Root has only222MiB free and /mnt/data3.3GiB at preflight; no cleanup is authorized
or performed. Refresh the backup again immediately before any eventual update.
An owner-only `/qualify-support-candidate` PR review command now requests the same
scoped hosted jobs, pinned to the event's exact head SHA, without privileged triggers
or deployment. This command is not a review approval or CI PASS. Production identity
still needs resolution: the owner's panel login can operate support, but the Android
recipient cannot also be the support sender; self-binding is intentionally refused.
No release124/signing/catalog/phone/panel application deployment has occurred.
RU incident/recovery work is recorded on its separate existing branch.
[Preflight and remaining gates](releases/2026-11-11-support-chat-1.md#production-preflight--11-november).

**11 November — SUPPORT-CHAT-1 resumed; source checkpoint, not acceptance.**
Addressed panel history/send/inbox, separate view/send permissions, CSRF and actor-bound
idempotency use a Unix worker and the existing encrypted store/outbox/mailbox/ACK.
Canonical device↔registered chat binding and authenticated support-role opt-in are
required; a legacy registered beta123 chat is not enough to enable support sending.
Candidate124 adds that contract to the existing Android runtime, without replacing123.
38 scoped identity/worker/security checks,2 closed-kit checks and34 panel checks
pass; debug Android build/instrumentation compilation and lint pass. The new actual
HTTPS-enrolled browser↔mailbox↔Android exchange passes: two clients, offline queue,
ordinary-worker UI reply, notification/deep link, stable history after restart,
signed storage ACK and same-ID retry after a deliberately lost browser response.
Actual foreign mailbox sender rejection and browser authorization/CSRF refusals pass.
The extracted kit's nonroot systemd worker and separate forced-SSH collector pass
restart/permissions checks. API27 now also passes the two-client HTTPS/UI round trip
and foreign-sender rejection over available Wi-Fi. The browser preserves its form,
text and signed ID after a lost response; an actual second button click delivers
only once. Two focused JavaScript regressions pass. Hosted candidate CI, review,
ordinary merge and backup/restore-before-panel-update remain open ([draft PR18](https://github.com/Joker20380/family_connect/pull/18)). No production
application/server/phone rollout; installed panel stays unchanged.
The intervening RU recovery is recorded separately in commitf7877217; no RU work
is resumed here. Replacement remains WAITING_FOR_HOST and is not a chat dependency.
[Implementation, evidence and remaining gates](releases/2026-11-11-support-chat-1.md).

**10 November22:52UTC — local panel availability restored without an application update.**
Docker stopped22:22UTC/restarted22:27UTC; both panel containers exited0 and had
restart policy `no`. The same console imagec179d1ae and the same PostgreSQL/synthetic
volumes are running/healthy again, now `unless-stopped`; installed Compose is aligned.
Private consistent pg_dump retained before console start; no database restore,
container recreation, image rebuild, new migration or user/secret replacement.
HTTP health/login200 and protected inventory302, Django check and existing user pass.
Both read-only monitoring jobs subsequently return success;4 scoped source tests and
all750 links in the5 affected documents pass. Docker reboot test deliberately NOT_RUN.
SUPPORT-CHAT-1 remains in development, NOT installed or accepted; beta123 unchanged.
RU replacement stays WAITING_FOR_HOST; no VPN/policy/owner-phone action.
[Diagnosis, exact runtime and rollback](releases/2026-11-10-panel-availability.md).

Earlier selected-task entries below are history, not concurrent active NEXTs.

**10 November — RU TCP query localization and bounded-child candidate.**
PR16 deployment was rolled back; fresh read-only RU state is healthy on node125c796a,
policy108/119. No new recovery or rollout. Exact Xray26.3.27/d2758a0 is pinned;
historical command-level timeout does not locate dial/RPC/output. A separate real-child
regression reproduces reuse of pre-spawn timeout; the candidate accounts for spawn
and bounds failure cleanup.87 local transport/package/security checks and exact-Xray
systemd/native stage discrimination pass, including actual positive/denied traffic.
The historical RPC-response-completion boundary remains unknown. Hosted review/merge
and exact candidate identities are recorded in the task receipt; no deployment.
[Evidence and distinction from historical cause](releases/2026-11-10-ru-tcp-query.md).

**9 November — RU availability recovered; lifecycle/output candidate, not deployed.**
The preexisting19:14 incident is recovered with unchanged PR15 node125c796a and
policy108/119. Six readback samples over183s, five normal three-node cycles, renewed
leases, protected fingerprints and authenticated fresh panel pass; current108/119
is restored. No phone or paid operation. The initial trigger remains UNKNOWN.
Exact-package systemd reproduction confirms watcher-only restarts leave both engines
stopped; unread pipe/socket reproduction confirms synchronous diagnostics can block
a completed operation. Candidate uses explicit manual RECOVERY_REQUIRED and bounded
optional diagnostics, preserving8/12/120s and durable receipts. New code remains
uninstalled; package/CI identities and final results belong in the task receipt.
[Recovery, evidence limits and candidate](releases/2026-11-09-ru-watch-lifecycle.md).

**9 November — RU incident follow-up: budget diagnostics, not deployment.**
Accepted recovery remains RECOVERED_CAUSE_OPEN; installed RU source is exactly
b811547f, central policy108/119. Five isolated deadline cases distinguish pre-call,
query-exhausted budget, file fsync, replace and directory fsync without changing8/12/120s
bounds. The candidate records bounded, redacted per-call timing/file roles and keeps
both durable readback writes. Packaged real-systemd/native diagnostic failure/recovery
and positive/terminal-denied flows pass. No RU/NL/HTTP rollout or paid operation.
Owner RU AWG/TCP traffic is a separate gate: Redmi is present but temporary app USB
support is closed at entry; physical results and final CI/merge belong in the task PR.
[Analysis and evidence limits](releases/2026-11-09-ru-operation-budget.md).
Earlier selected-task entries are retained history, not permission for paid123 retry.

**9 November — SUBSCRIPTION-PAID-123: source/package preparation, not deployed.**
Owner beta123 is installed: recovery, ALL/INCLUDE/EXCLUDE, pending and live MESH
physical checks are accepted; owner confirms «выглядит норм». Two system launcher
apps remain available only in the expanded list: main-catalog completeness is not
claimed. [Closed owner receipt](https://github.com/Joker20380/family_connect/pull/13#issuecomment-6737682320).
Exact signed123 is added alongside unchanged108/119; unsigned123 and120/121/122
are not eligible. Synthetic packaged CLI/HTTP/projection and replay tests pass.
Fresh read-only serving inventory supports a paid_beta-only overlay of HTTP,
operator and reconciler, preserving the preparation hook and all transport bytes.
Installed policy remains108/119 until a separately authorized rollout; no real
payment/cohort change. CI/review/merge and final kit identities are recorded in the
[paid123 report](releases/2026-11-09-subscription-paid-123.md) and final PR receipt.
Next product direction, not started: panel ↔ official support chat ↔ Android.
Earlier selected-task entries below are historical checkpoints.

**8 November — ANDROID-APP-VPN-RECOVERY: catalog and rejected-policy lifecycle.**
Separate branch from main967f38f4;123 reserved after all30 remote Android refs
and local candidate names were checked (maximum122). Default catalog follows
current-profile launcher packages, not FLAG_SYSTEM; components and retained
unavailable selections remain inspectable. Before-claim failures and owned cleanup
are isolated so stale callbacks cannot reset a newer session. UI/service/traffic
regressions and API31 join the existing27/28/35 gate. Candidate not delivered;
signed owner122 bytes and its field BLOCKED result remain immutable.
[Evidence and remaining gates](releases/2026-11-08-android-app-vpn-recovery.md).

**8 November — ANDROID-APP-VPN: selected implementation, not routing acceptance.**
Owner accepts the current launch as the product prerequisite; this does not change
historical cold/whitelist PASS/FAIL/NOT_RUN. Work starts from main09f1aae5 in an isolated
branch. Local ALL/INCLUDE/EXCLUDE policy, explicit-Connect snapshot and pending edits
are being connected to AWG/TCP/MESH/Auto/guard.122 is reserved after remote branch and
local artifact inspection (highest existing121); accepted121 remains immutable.
Completion requires actual distinct-UID Android traffic, API27/28/35 checks and ordinary
green CI/review/merge. No phone, production, paid policy, G4, entry, renewal or updater work.
Actual separate-UID routing and guard/pending tests pass on isolated API35/API27/API28;
RU large-font UI is corrected and visually inspected. Malformed pending storage is
rejected without crashing the active session. Hosted package and upgrade-format gates
are tracked in PR12, not inferred
from these local checks. [Current evidence and limits](releases/2026-11-08-android-app-vpn.md).

**8 November — CONTROL-PANEL-REFERENCE-1: object-oriented local panel.**
Production overview, stable full-HMAC device cards and RU/Amsterdam server cards
join registry, subscription, node application and bounded histories. Linux interface
RX/TX and CPU interval counters, plus reliably mapped AWG counters, are read by the
external collector; TCP/MESH per-user counters remain unavailable, not zero.
Local-only migration and authenticated1440/390px object journeys pass;248 packaged
tests pass. The panel is installed at127.0.0.1:8765 with preserved users/history/pins.
Exact installed provenance and final CI/merge are recorded in the
[panel report](releases/2026-11-08-control-panel-reference.md) and final PR receipt.
No production policy/runtime or phone changes. Owner beta121
technical upgrade checks are reported complete; actual Android visual confirmation
remains separate and is not inferred from this panel work.
Earlier task entries below are historical checkpoints, not active NEXTs.

**8 November — ANDROID-CONSOLIDATED-CANDIDATE: beta121, source/package only.**
Current main subscription/storage/UI and the accepted cold client are integrated
without server rollout or owner installation.119/120 historical hashes stay intact;
121 is not added to paid108/119 eligibility. Original CI receipt preflight and
manifest/PackageManager launcher resolution precede any future entry; same-invocation
liveness is a separate Connect gate. Mandatory CI, isolated storage-format upgrades
and visual artifacts are recorded in the final PR receipt. Owner remains on frozen120;
physical COLD/whitelist are not inherited from WARM WiFi or G4.
[Candidate, provenance and operator procedure](releases/2026-11-08-android-consolidated.md).
Earlier selected-task entries below are retained historical evidence, not new NEXTs.

**8 November — RU-TRANSPORT-RECOVERY-2: availability restored; cause remains open.**
Before mutation, preserved the first02:34:18UTC failure and subsequent protective
stops/restart loop. Last useful pass02:34:07.936; failed readback pass8.362s, native
queries0.030s, but the predecessor did not retain the exception or exact persistence
phase. No historical watchdog/OOM/lock diagnosis is asserted. Exact accepted RU bytes
and retained state validated; isolated RU apply fence, stop/all PID0/no jobs/start
restored services05:14:46UTC. NL leases continued;135s observation confirms stable
processes, actual/persisted sets and lease renewal. Safe first-failure diagnostics
and real-systemd recovery regression are qualified; new RU-only delivery requires
ordinary green CI/merge. Final delivery and the two physical RU HTTPS results belong
in this incident's final receipt, not the closed PR8 documentation gate.
[Scope, measurements and acceptance boundary](releases/2026-11-08-ru-transport-recovery-2.md).

**8 November — USER-SMOKE device follow-up.**
Actual119 own subscription without VPN PASS; RU AWG/TCP configuration attempts FAIL
before traffic because RU engines were down. Original NL1/MESH/OFF restored; protected
records unchanged. [Final smoke receipt](https://github.com/Joker20380/family_connect/pull/8#issuecomment-6717509534).
The earlier unavailable-device entry below remains historical evidence, not current status.

**8 November — SUBSCRIPTION-USER-SMOKE: device access BLOCKED; documentation correction.**
No Android device is visible over ADB at the entry check. Actual installed build,
selected node/mode and VPN state cannot yet be read; no device action was performed.
Own subscription without VPN, RU AWG HTTPS and RU TCP HTTPS remain BLOCKED, not FAIL
or inherited PASS. Do not take over a device used by the parallel cold-provisioning
operation. [Exact scope, evidence and next action](releases/2026-11-08-subscription-user-smoke.md).

**7 November — SUBSCRIPTION-RU-RECOVERY: RECOVERED, PR7 merged.**
Merge `34e29d2cf1bdf1b3c54ecf971c7d39775bc2e0d0`; final-head CI and subsequent
[main Client builds](https://github.com/Joker20380/family_connect/actions/runs/42417545102) PASS.
RU restored and observed364.975s, then Amsterdam1/2 updated sequentially to the same
bounded node implementation; final joint window159.579s confirms lease renewal and
actual/persisted sets. Compatible paid-operator current path restored; protected
paid/cohort/identity/period data preserved. Local panel has authenticated per-node
observations. [Installed receipt and exact hashes](https://github.com/Joker20380/family_connect/pull/7#issuecomment-6713677516).
The exact historical watchdog phase remains unknown; no user traffic PASS follows
from set readback. Recovery/Android matrices are closed, not reopened by USER-SMOKE.

**7 November20:25–20:27UTC — NL1 load correction applied and read back.**
Exact source780f0898/node archive40ae1fa8 installed after54 scoped tests and real
systemd/native gates. First grouped-restart attempt rolled back; bounded stop/start
retry passes, preserving that original failure. Watcher CPU falls~17.9→1.5–1.9%
of the two-vCPU host; mailbox~11.1→0.6–2.0%, zero new cap events/swap-out in60s.
Mailbox512MiB is persistent; mailbox/MESH original PIDs unchanged. All63 records
applied,48 AWG/TCP users, zero readback mismatches; two live MESH sessions observed.
No RU/NL2/client/catalog/paid-policy rollout. Long-term mailbox footprint still needs
observation; no throughput/end-to-end acceptance claim.
[Scope, hashes and rollback](releases/2026-11-07-nl1-load-fix.md).

**Historical7 November — SUBSCRIPTION-ENFORCEMENT-FIX: prepared, subsequently deployed.**
Core fix merged by PR5 `3683fed3506e32b5795fd93601a78fdfe5e73199` after all six
applicable hosted runs passed on299b4845; remote main/tree verified. Final readback
found a hardcoded transport schema label: the narrow panel-only follow-up now records
actual schema in append-only attempt metadata, never rewrites old observations, and
shows unknown for historical metadata. Built panel41 tests and fresh17:14:39UTC
authenticated schema2 readback pass; final follow-up CI/merge receipts stay in its PR.
The tested transport kit/hash and all native measurements are unchanged.
PR4 is merged at `1cbe8fbf0de1924e9326125e1932078b5b1f56ee`, but its v1 archive
`d6e5dd679dec671dd9ec992f23057cd869580aa71ec34f8ad3c19f5f1eb89f3c` must **not** be
enabled. Independent review reproduced restart/preflight lock inversion and deadline
crossing; both have deterministic regressions. v2 separates application serialization
from preflight locking and converges time transitions without hiding engine failures.
Noncohort no longer expires with central paid-controller outages; first enrollment
requires durable preparation/ACK of every serving node before canonical commit.
Node corruption/watchdog/engine failures still have explicit local collateral effects.
The existing local panel/layout, paid108/119, APK119 and MESH boundary are preserved.
Final packaged real-systemd/native checks, local readback and ordinary CI/merge receipts
are recorded in the [fix report](releases/2026-11-07-subscription-enforcement-fix.md)
and its PR. No production enablement, real ledger/cohort/identity/period mutation,
G4/renewal or cold-provisioning work. Stop at the corrected delivery decision.

**Historical7 November — SUBSCRIPTION-TRANSPORT-ENFORCEMENT: PR4, kit superseded.**
PR1–3 are closed; PR3/main `a258e93347ba34fb876cc21f6bcae628e9b6c7b8` installed
`android-paid-108-119-v1`. This task does not reopen Android or alter that policy.
The disabled-by-default AWG/TCP kit consumes canonical paid_beta, persists finite
decisions and verifies real engine application. Native isolated expiry/open-flow/mux,
restart, stale registration, terminal revoke and partial-restart failure checks pass.
Local `/subscriptions/` is updated, authenticated and visually checked at1440/390px;
fresh15:18:29UTC observation:63 devices/1 cohort, all three enforcement nodes **not installed**.
Production transport restrictions are **not enabled**. Recommended offline/collateral
policy requires the owner's one enablement decision after ordinary CI/review/merge;
final receipts belong in the task PR. [Kit, measurements and boundaries](releases/2026-11-07-subscription-transport-enforcement.md).
No paid/identity/period/APK/G4/renewal/cold-provisioning mutation; no adjacent task starts.

**Historical7 November — SUBSCRIPTION-PAID-119, completed by PR3.**
PR1/PR2 are closed (main9d05c0f/5197563). Explicit paid descriptors108/119,
observation agreement and exact-version APK attestation are implemented; old108
replay payloads/receipts, canary108 and synthetic108 metadata remain unchanged.
Retained signed ARM119 hash/package/certificate/source are rechecked without rebuild
or phone use. Fresh read-only runtime12:41:56UTC still has108 policy,1 cohort/4 events;
these are dated observations, not a new paid operation. The pinned rollout replaces
only paid_beta in the actual serving archive; CLI and collector pin must agree.
Final-head CI, normal merge, private nonempty backup, independent HTTP restart,
installed operator status and fresh panel readback are the completion gate; their
receipts stay in the task PR, without a post-CI cosmetic head.
[Scope, hashes, tests and rollback](releases/2026-11-07-subscription-paid-119.md).
No paid data/identity/period/phone/G4/renewal change; decision B remains unimplemented.

**Historical7 November — PR2 review corrections, now merged5197563.**
Collection pins the SQLite read snapshot before its projection clock; canonical module
execution must originate in the verified archive. Local attempt audit and last successful
server observation time are separate, including import errors/clock skew. Copyable RU
operations use distinct non-clobber receipts and explicit one-action selection. Baseline108
and decisions A/B remain unchanged. Final tests/local readback are recorded in the
[operator report](releases/2026-11-07-subscription-operations.md); final-head hosted CI and
ordinary merge receipts belong in [PR2](https://github.com/Joker20380/family_connect/pull/2),
without a cosmetic post-CI source head. No adjacent qualification is opened.

**7 November — SUBSCRIPTION-OPERATIONS: operator handoff.**
PR1 completed by normal merge `9d05c0f936b076b0536f7c7d23833436677e0191`;
the CI/open-gate paragraphs below are earlier checkpoints, not active instructions.
The owner-selected work is the local read-only subscription view and
[Russian operations guide](operators/subscriptions.ru.md), not another Android gate.
Fresh RU observation7 November10:51:28UTC:63 devices,1 cohort member, effective active;
these are device/observation counts, not customers or bank receipts. Canonical runtime
paid_beta matches current main and baseline108. Legacy standalone106 operator is not
an approved108 command path; a matching source-only operator is prepared privately.
Production payments/cohort/identity/admission, installed119, G4 and renewal unchanged.
The local view is installed and serves authenticated fresh63/1 observations; both timers
remain active. Built-panel203 tests, final subscription17, scoped operator/collector83
and global public-docs gate PASS. Actual nonempty-registry isolated backup/projection
restore PASS; service recovery/offline backup storage remain separate NOT_RUN gates.
[Task receipt, panel update and remaining policy choices](releases/2026-11-07-subscription-operations.md).

**6 November — PR1 full-suite fixtures PASS; voice runner mirror repair.**
On663377e all client builds/runtime gates, phase0, voice, native candidate, messenger,
readiness and Windows control pass. Linux control remains in APT preparation before
tests after roughly30 minutes; apply the same official HTTPS mirror only to that
disposable job. This is not an assertion failure or permission to waive the gate.
Head360cc26 completes phase0 (including Docker failover/auth/offline/revocation),
Linux control and full Linux candidate. Both hosted pytest receipts audit all5804
collected cases across unprivileged3.13, declared UID0 and protected3.14 contexts:
5531 passed,273 existing conditional skips; no missing context or failed test.
Voice has twice exhausted its10-minute job during Azure APT downloads before tests.
Only that disposable runner now uses the official Ubuntu HTTPS archive; package
signatures, dependencies, tests and timeout remain intact. Final-head CI and merge
receipts stay in PR1. No product, installed APK, production or G4 change.

**6 November — PR1 remaining fixture repair, final CI pending.**
The relocated hosted3.14 fixture now uses a private relative ELF RUNPATH rather than
loading its shared library from the writable original toolcache; preparation logs are
retained. The exact downloaded3.14.10 runtime runs with a sanitized environment locally.
This does not claim the hosted ownership gate passed; PR receipts remain authoritative.
Head1d4 passes the Android source/diagnostic guards and full Linux candidate, but exposes
missing exact snapshot/renewal fixtures, protected Python paths, explicit unsafe modes,
CLI interpreter selection and an asynchronous invitation-test observation race. The next
cohesive source fix preserves every assertion and original hash; the retained18-member
snapshot is reproduced byte-for-byte as `0120dad0…`. Root fixtures use private `/run`,
not shared `/tmp`; only their declared tests run privileged. No product Android change.
Old5f709 phase0 is now finished FAIL, separately recorded; it is not the new-head result.
Final hosted receipts and normal merge SHA will be recorded in PR1, not a docs-only head.

**6 November — SUBSCRIPTION-INTEGRATION-1: reviewed guards and isolated CI fixtures.**
The owner-authorized follow-up reviews all152 guarded Android inputs against original
beta119 source: identical bytes; explicit seven subscription and three inherited-renewal
adaptations retain old hashes and the existing exemption set. Release23 and diagnostic64
tests PASS locally. Current5f709 failover confirms110 failures/214 errors, not an inference
from older runs. The cohesive fixture repair routes ownership tests to isolated UID0,
launcher tests to root-owned Python3.14/unprivileged execution, all others to unprivileged
Python3.13, with complete collection coverage and unchanged assertions. It supplies exact
historical Git trees, pinned public Android fixtures, zstd/JDK and restores per-test umask.
Native direct verification now selects the same accepted closure as the actual package.
No Android production input or historical native baseline changes. Final-head hosted CI
and normal merge receipts belong to [PR1](https://github.com/Joker20380/family_connect/pull/1);
this source checkpoint does not claim they passed before running. No cosmetic receipt-only
head is required. See the dated report for failure classification and preserved boundaries.

**Earlier CI checkpoint — three initial blockers:**
Owner-authorized base repairs now cover explicit Android Session test context,
the phase22 documentation fragment and complete pinned native-source staging.
Targeted bridge/carrier22 and messenger222 tests PASS; full public docs PASS.
Accepted native313-file inventory reproduced from `efc13f1c7f27` with unchanged
`f0e48d7c…` digest;13 staging/orchestration regressions PASS. On source `24de0b2`,
hosted Linux full race/build/package smoke and Messenger gates PASS. Merge remains
blocked by Client builds/android's concrete ChatActivity source-review assertion;
phase0/control are not green, voice mirror timeout retried once. See the dated report
for exact run IDs and separate source/binary provenance; no green-CI claim or merge.
No Android production input, paid baseline/data, installed APK, production or G4 change.

**Earlier PR checkpoint:**
Integrating the reviewed subscription source onto current main without replacing its
bootstrap/renewal work. Installed ARM119 retains source `b2a37fe98929` and its original
hash/acceptance scope. No new installation, production restart or paid/admission write.
Gate: canonical package HTTP/authentication checks, repository CI and ordinary PR merge.
PR1/source `a71de948dd47` pushed and remote-verified;71 scoped +6 committed-package
checks PASS. CI exposes unchanged-main shared106 carrier reference drift (44 files);
do not bypass it or rewrite the accepted baseline. Subscription-specific messenger
adaptation metadata corrected separately;38 focused checks PASS. No main merge yet.
Pinned historical HTTP fixture builder corrected (old hash preserved);8 targeted
checks PASS/1 nginx skip. Existing main bridge tests also omit required platform/version;
full hosted CI is not green. Leave PR1 open for normal gate resolution, not auto-merge.
[Integration evidence and next paid/event prerequisites](releases/2026-11-06-subscription-integration-1.md).

**8 November — owner experiment complete: WARM/Wi-Fi PASS; cold entry NOT accepted.**
Owner explicitly selected Wi-Fi instead of the mobile check. Existing Redmi/API31 was
updated119→120 without wiping or a new identity: installed APK24a5338a…517ea,
source55525859, existing signer, locator-only finalization of accepted CI bytes.
One ordinary MESH Connect reached READY, DNS and verified HTTPS with NL1 egress.
Readiness used ordinary HTTPS REFRESH with a valid cache; no mobile/whitelist/COLD PASS.
Two preparation errors remain recorded: derived CI receipt rejected before signing;
wrong Activity launch component after install caused entry cleanup. The correct launcher
then worked, but entry was inactive at Connect: that cold-entry gate explicitly FAILS.
Both new entries are stopped; protected paid/identity/grant data and existing service
PIDs/restart counts are unchanged. Phone restored to NL1/MESH/VPN OFF/Wi-Fi ON/P1;
public identity and chat list preserved, temporary USB support disabled.
Frozen120 lacks subscription UI119 and is not a general update; no updater publication.
Existing G4c8eb8b9/bfff97d final FULL_CORE_PATH_PASS/exit0 was read, not rerun.
Stop here. Integration with119 and a future common release require a separate task.
[Final owner result](releases/2026-11-07-cold-field-delivery.md#owner-wifi-final-result-8-november).

**Historical7 November preflight — superseded by the8 November result above.**
Owner explicitly selected the connected Redmi Note9 Pro/API31 instead of the original
API28/113 target. USB support is enabled; exact phone Support ID maps to one registered,
eligible device. Current NL1/RU family/gateway, issuer/CRL/floors and verified backend HTTPS
agree. Installed119 signer/root match the accepted120 requirements; CI/server hashes and
protected vault check-only pass. Only manifest-listed new files are staged; new entry is
inactive/static, no locator/signature/handoff/install/Connect. Existing service PIDs unchanged.
Phone reports DISCONNECTED, app TUN closed, WIFI and a valid readiness bundle until
22:28:35UTC. Do not clear it: an attempt using it is WARM, not cold/API28 acceptance.
Await owner Wi-Fi OFF/mobile Internet/NL1 readiness before starting the short window.
[Current operation evidence and remaining manual step](releases/2026-11-07-cold-field-delivery.md#owner-api31-operation-preflight).

**7 November — beta120 READY_FOR_CONTROLLED_FIELD_OPERATION.**
NL1 is185.10.158.212, not retired186.246.45.246: canonical inventory, verified signed
catalogs4/6 and retained deployment identity evidence agree. Fresh live canonical
profile/certificate/user-route verification is still mandatory before an authorized start.

Exact Client builds42385799106/Android128442818128/source55525859 passes Android
contracts/race/native/unit/lint/API35/API27/ARM64 release payload. Downloaded CI APK
9eae8668…7348c (50385121bytes), JNI9f5798fd…0d11f and rootd0ae60e6…d281 are pinned.
CI exposed missing JNI build order and then Android Q+ shared Go TLS on the Java caller;
both are fixed and confirmed by the existing runtime gate, with both failures retained.
Application behavior remains9bf plus prior lint annotation; restricted JNI glue now has
isolated callback threads. F's old6eb/17119 JNI PASS is not reassigned to the new bytes.

Corrected server package source3c0487eb, archive5ec255f5…d71cb, builds twice identically.
Eleven disposable package/finalizer checks PASS, including canonical unprivileged custody,
existing authority handlers, bounded RPC/lifecycle, no forwarding, real zipalign and
locator-only payload preservation. Real CI prebuild/root acceptance and synthetic vault
signing checks pass; no production secret or final field signature was used.
Public/default113/catalog7 and public118 remain unchanged.120 is not publicly present;
main/paid119 is untouched. Separate phase0/Linux-control failures are NOT full-CI PASS.

Next is ONE separately authorized coordinated operation: live NL1/RU preflight, only the
new bounded entry, fresh signed locator, locator-only packaging, existing-key signature,
byte/window verification and agreed private handoff. Confirm recipient/channel before
start. Best-case prepare cutoffT0+160s, Connect cutoffT0+220s; earlier trust expiry shortens
both. No production locator, deployment, signing, delivery or phone installation occurred.
Own tests/containers ended; no local AVD/room/Connect was started. E/F and all prior FAILs
remain unchanged; E's2/2 counters remain unexplained. NOT SIGNED/DELIVERED/FIELD_PASS/G4.
[Exact qualification receipt](releases/2026-11-07-beta120-release-qualification.json) ·
[Build/failure history and operation boundary](releases/2026-11-07-cold-field-delivery.md).

Earlier local269a9219 prebuild /6eb ARM64 /server7398858 artifacts are retained as historical
pre-CI preparation, not the selected field input. Their exact original receipt remains in
[the local preparation record](releases/2026-11-07-cold-field-delivery.json).

**7 November — API28/emulated CELLULAR-only cold DROP PASS (F).**
Unchanged application9bf0272/native6eb61a9/JNI17119f00…60c59 with harness252c87e:
real API28/x86_64 Android, sole foreground/unrestricted CELLULAR, no WiFi/VPN/readiness,
fresh verified locator407s, registered synthetic identity. Exact guest DROP records4/3
packets on former HTTPS/RNS destinations. HTTPS consumes5.002s, RNS6.201s including
initialization; provisioning starts with18.790s readiness budget and validates fetch with
7.279s remaining. Native27 protected/0 denied; both request IDs correlate server200.
Ordinary MESH READY57.565s; DNS, default verified HTTPS and gateway egress pass. Every
traffic-boundary snapshot retains zero DNS timeouts/errors and zero Mux protocol reasons.
Original example.com still returns NXDOMAIN without counter errors. No product/native
change or timeout increase; all A–E artifacts/original FAILs verified unchanged. Own
AVD/workers/authority stopped, lock free, monitor joined; room deletion NOT_VERIFIED.
This is emulator cellular, not the original user's physical operator, G4 or field rollout.
Field gate: compatible signed ARM64 candidate, real trust/authorized provisioning entry,
and a valid pre-Connect locator; assets-only expiration remains an operational constraint.
[F runtime, budgets, exact artifacts and field gate](releases/2026-11-07-cold-api28-cellular.json).

**E counter analysis — timing localized, exact per-request cause still unknown.**
E remains accepted in its exact API27/x86_64 synthetic scope. Its saved counters place
timeouts in(45.894,51.100]s and(51.100,56.252]s after Connect; protocol errors rise
in(56.252,57.268]s, after READY43.982s but before DNS_OK58.018s, HTTPS60.616s and
cleanup62.267s. The later example.com NXDOMAIN cannot explain these earlier increments.
No per-request IDs or protocol-reason breakdown were saved, so late unmatched DNS frames
are a code-supported hypothesis, not an established E cause. Existing JNI exposes reason
counters: the targeted test now retains them and per-traffic-stage snapshots. Existing
runner adds API28, actual sole eligible CELLULAR checks and exact guest DROP; no product,
JNI, budgets or security changes. Seven selected harness checks and the network-only
27/28/35 probe pass. F's zero counters do not retrospectively identify or fix E's cause;
E lacks per-DNS IDs, reason breakdown and gateway resolver exchange timing. No unchanged
repeat is justified. No public/production/G4 action.
[Bounded follow-up evidence](releases/2026-11-07-cold-api28-cellular.json).

**7 November — real cold positive path PASS; bounded incident goal achieved.**
E/14c2b81 (application9bf0272, native6eb61a9/JNI17119f00…60c59 unchanged) reaches
ordinary MESH READY43.982s from a registered synthetic identity with no readiness/VPN,
fresh verified locator and both exact former direct paths rejected. Real Telemost/TLS,
challenge/fetch, authorized verified encrypted bundle, DNS, default verified HTTPS and
matching gateway egress pass. Native28 protected/0 denied; request IDs correlate server
issuance. D also reached READY, so the bind fix is not inferred from one lucky success:
B's background-network EACCES, targeted before/after regression and D/E bind success agree.
E confirms original example.com NXDOMAIN through TUN, matching the host resolver; no DNS
settings changed. Observed2 DNS timeouts/2 Mux protocol errors remain unclassified: this
is positive-path acceptance, not zero-loss or sustained-stability acceptance. Old FAILs/
all19 original artifacts and A–D remain. Own processes/authority/AVD stopped, lock free,
monitor joined; provider room deletion NOT_VERIFIED. Only disposable beta118 qualification
APKs installed; public/production/G4/phones unchanged. No further task starts automatically.
[Final runtime, provenance, limitations and cleanup](releases/2026-11-07-cold-connect-e.json).

**7 November — cold provisioning and ordinary MESH READY confirmed; traffic gate next.**
D on9bf0272 confirms the bind repair:29 protected/0 denied, real Telemost/TLS, challenge
and fetch responses validated, registered identity authorized, encrypted bundle accepted,
ordinary MESH READY in42.762s. Server request IDs correlate both operations. The subsequent
example.com DNS check fails; the unchanged gateway host resolver independently returns
NXDOMAIN for A/AAAA and host HTTPS fails too. api.ipify.org DNS/verified HTTPS pass on
the host, not yet Android. Keep all DNS/routes/security/native unchanged; qualify that
working public traffic target and capture original-target RCODE plus numeric Mux counters.
Own D resources stopped, all failures retained. No public rollout; room deletion unverified.
[D READY and traffic evidence](releases/2026-11-07-cold-connect-d.json).

**7 November — C exposes API27 compatibility error in the selection correction.**
Modern FOREGROUND=19 does not match API27's then-hidden bit18. C fails before JNI,
not a confirmation of the bind fix. Use bit18 only on supported SDK27 and public19
on28+; actual-bit regression fails before, passes after on27/28/35. Also reject hex-text
egress fixtures before packaging (the traffic verifier expects32 raw bytes);4 packager
tests pass. Neither issue changes JNI, trust, deadlines or CPU observation-only. Own C
resources stopped, no READY/traffic, room deletion unverified; corrected runtime pending.
[C evidence and correction](releases/2026-11-07-cold-connect-c.json).

**7 November — bind cause localized; minimal selection repair, confirmation pending.**
Diagnostic Connect B preserves NETWORK_BIND/SOCKET/EACCES(13), after successful FD_DUP,
before TLS. Selected CELLULAR lacks FOREGROUND; WIFI has it. API27 netd denies this
background network to the ordinary app. Provisioning now filters unrestricted foreground
physical networks before pinning, and fails closed on demotion. No added permission,
forced WiFi, resolver override or security/budget change. The targeted replay fails on
old Java and passes on the correction, including eligible cellular and no fallback.
Managed APK confirmation next; accepted JNI/Android JNI PASS unchanged. B resources
are stopped; room deletion unverified. No bundle/READY/traffic yet; no public rollout.
[Cause and exact B artifacts](releases/2026-11-07-cold-connect-b.json).

**7 November — real cold Connect now reaches Go; socket bind cause under investigation.**
Owner permits evidence-driven corrective runs without new consent; CPU observe-only
continues. Fixed packaging passes in the stand. The cold AutomaticConnection fails in
2.206s: native last success TELEMOST_CREATE, first failure SOCKET_PROTECT_BIND /
SOCKET_DENIED,0 protected/4 denied,4ms elapsed/27993ms native remaining. CELLULAR was
available at bind; Java reports IO. TLS/challenge bytes were not reached; server challenge
and certificate counts are0. Both exact guest blocks register2 rejected packets each.
No route-race or trust diagnosis is inferred. Add only Java FD_DUP/NETWORK_BIND and safe
nested errno/type fields to distinguish this failure. Network-probe regression and39
harness tests pass. Next diagnostic APK reuses unchanged JNI; runtime is still pending.
[First concrete cold result and immutable artifacts](releases/2026-11-07-cold-connect-a.json).

**7 November11:14UTC — CPU stop overridden; packaging defect found and fixed offline.**
One19877fd API27 NVIDIA/KVM run retains CPU readings without CPU termination; no guard
stop occurs. It reaches fresh registered identity/two own rooms/verified locator but
stops before Connect: apksigner exits2 because one one-line password file is supplied
twice (`--ks-pass` and `--key-pass`), exhausting the stream. Exact offline replay proves
the cause. The versioned asset packager now omits redundant key-pass and is called by
the existing runner.39 targeted harness tests pass; real signing/verification/alignment
of both APKs succeeds offline with unchanged manifest/dex/JNI. Those offline inputs are
expired, not installed and not a new runtime. Own processes/container/AVD are stopped,
lock released, room deletion NOT_VERIFIED. Source6eb61a9/JNI/Android PASS unchanged.
Connect/native snapshot/READY/DNS/HTTPS/egress remain unexecuted. No automatic extra AVD;
an additional preparation launch needs owner approval under the one-launch constraint.
[Cause, regression and offline artifact identities](releases/2026-11-07-cold-cpu-observed-runtime.json).

**7 November — owner supersedes CPU thermal stop for one new attempt; runtime pending.**
Explicit `--observe-cpu-temperature-only` retains CPU raw frames/85°C observations but
does not abort on that CPU reading for the selected run. Default CPU stopping remains;
GPU80°C, sensor/monitor errors, memory/lock and all finite budgets still enforce stops.
38 targeted harness tests pass; no product/JNI change or old suite repetition. No claim
of sensor correctness, thermal safety or provisioning repair. One fresh cold runtime
is authorized by the owner, not an automatic retry series; prior receipts stay immutable.

**7 November11:06UTC — authorized single guarded run STOPPED_BEFORE_CONNECT.**
Versioned4854f96 runner/guard actually imported; source6eb61a9/JNI17119f00…60c59
and accepted Android JNI PASS unchanged, no rebuild or suite repeat. One preflight and
one API27 NVIDIA/KVM AVD reach Android-ready/no-VPN/no-readiness. Protected local OAuth
access starts the isolated authority/workers, creates two test rooms and a fresh verified
locator (415s remaining). During assets-only packaging, the exact saved WATCH frame
reports Core4 raw91000/max91°C, Package90°C, GPU56°C: CPU_TEMPERATURE_LIMIT at58.199s,
with121.801s preparation remaining. Secondary ASSET_PACKAGING_FAILED is not the primary
cause. No final signed APK/install, guest blocks, Connect, Android native snapshot or
READY/DNS/HTTPS/egress. Own processes/groups/container are gone; monitor joined and lock
released. Room deletion NOT_VERIFIED. Both prior FAILs/all19 artifact hashes preserved.
This local attempt is finished: no automatic repeat; a separate owner decision on the
test environment is required. No heat-source attribution, physical94°C conclusion,
provisioning fix, product/public/production/G4 change or rollout/rollback is claimed.
[Exact stop, load, provenance and artifact hashes](releases/2026-11-07-cold-guarded-runtime.json).

**7 November — source-only harness repair; runtime remains stopped.**
Watcher and stage audit now decide from the exact saved temperature frame, including
raw inputs/labels, per-read times, capture interval and computed maxima. Typed stop
evidence separates CPU/GPU limits, unavailable sensors, monitor failures and lifetime
expiry. Missing/unreadable sensors remain fail-closed;85°C/80°C are unchanged. The
captured as-run scripts remain immutable; their runner is versioned with the corrected
helper under tests. Preparation180s, instrumentation attempt390s (including the unchanged
200s product candidate), cleanup120s and overall705s replace the conflicting global180s
cap. A separate clock watchdog remains responsive to a blocked sampler; forced teardown
has at most5s authority-stop allowance. Monitor join is bounded6s and preserves the last
completed frame, without another read.34 targeted mocked/controlled-clock tests pass;
no sensor observation, AVD/OAuth/rooms/APK/native build/Connect or old suites run.
Product6eb61a9/JNI17119f00…60c59 and Android JNI PASS are hash-verified unchanged.
This fixes runner contradictions, neither disproves old94°C nor repairs provisioning.
[Harness change, budgets and scope](releases/2026-11-07-cold-harness-guards.md).

**6 November22:01UTC — thermal-reader audit; cold runtime explicitly stopped.**
The exact6096535 as-run reader hashes are verified. Both paths select coretemp/k10temp
`temp*_input` and divide the raw integer by1000; no max/crit/highest source explains94.
The watcher stores only its own earlier samples, sleeps3s after work, and stage audits
independently reread without updating that peak. Identical-input replays agree;66 then94
is reproducible with separate samples, not proof of the historical timing or physical peak.
Old raw integers/per-sensor times/watch history/fan RPM are missing. Neither overheating
nor a faulty sensor is established; the physical94°C event remains INSUFFICIENT_DATA.
One passive60s observation on verified Dell XPS15 9500/i7-10750H records coretemp53–76°C
package, Dell CPU55–61°C and reported fans2763–2774/3076–3088RPM. These newer readings
do not refute old94 or establish old fan behavior. A subsequent paired sensors/sysfs
check matches all7 coretemp inputs; the minute's sensors JSON parse fails, so a full
per-second sensors comparison is unavailable. Raw sysfs readings/timestamps are saved.
A separate reproduced bug is fixed in a versioned test helper: missing CPU sensors
must stop, not fabricate0°C. It does not explain the populated94°C frames.16 targeted
mocked tests plus exact/fixed input replays pass; no emulator/provider/build or cold gate
runs. Original artifacts/native/Android PASS remain untouched;85°C is unchanged.
[Reader sources, limitations and bounded observations](releases/2026-11-06-beta113-field16-bootstrap.md#thermal-reader-audit).

**6 November21:47UTC — reduced-load attempt stopped after Android ready, before rooms.**
Fromf7073e6, unchanged source6eb61a9/JNI17119f00…60c59 and existing binaries/APK bases
are verified and reused; accepted Android JNI PASS is retained, no gate/suite/rebuild.
One initial preflight passes at CPU58°C/GPU52°C; one own API27 NVIDIA/KVM AVD boots
with the existing data-filesystem userdata. Own test packages/readiness and VPN are
absent; the guest clock converges without adjustment. At the next existing resource
gate, `ANDROID_READY_NO_VPN_BEFORE_ROOMS`, coretemp Package id0/Core2 reach94°C
against85°C,41.740s after the initial preflight. GPU53°C and available16279992KiB RAM
pass. The paired1.069s CPU sample shows QEMU PID3079674 at2.81%, other processes58.01%
(100%=one core), chiefly firefox-bin PID19485 at21.51% and ptyxis PID16284 at12.16%.
No own compiler/authority/Telemost-worker is running. This is a measured sensor-limit
violation despite reduced sampled load, not proof of a particular process causing heat.
The background watch's66°C maximum misses this stage-audit94°C sample and is not the
whole-run peak. OAuth, rooms, fresh inputs, APK packaging/install, guest blocks and
Connect are NOT_RUN; zero authorized Connects consumed, live native cause still unknown.
Own runner/QEMU are gone, lock free, authority absent; zero new rooms. Both FAILs/19
artifacts, accepted Android PASS andf7073e6 evidence remain unchanged. No restart:
the owner's next decision is environment migration, not another identical local cycle.
No production/G4/public APK/catalog/version or system/foreign-process change.
[Measured reduced-load stop and cleanup](releases/2026-11-06-beta113-field16-bootstrap.md#reduced-load-runtime-stop).

**6 November — ordered single-AVD attempt: measured thermal conflict before workers.**
The accepted Android JNI PASS is retained, not repeated. Product6eb61a9 and JNI
17119f00…60c59 are unchanged; no native build or host/JVM/race suites. Immutable
components are prepared first; one own API27/NVIDIA/KVM AVD reuses data-filesystem
userdata. No reboot between stages. After Android boots and own test packages are
reset/no VPN observed, the existing guard stops it at34.035s during pre-worker clock
observation: coretemp Package id0/Core5 reach87°C against85°C. Over the paired3.072s
CPU sample, own QEMU PID3031862 uses82.35% and other processes total226.62% (100%=one
core), led by Isolated Web Co PID2937122 at79.09% and firefox-bin PID19485 at68.35%.
No own compiler, authority, Telemost-worker or secret-input process is running.
GPU60°C and available memory13860068KiB do not trip their guards. This identifies the
observed AVD-plus-desktop thermal conflict, not an exclusive thermal cause per process;
the previous pre-AVD86°C event still lacks retrospective PID attribution.
No OAuth, new rooms/identity/locator, final APK packaging or Connect is started. The
one authorized Connect remains unused; live provisioning cause/READY/traffic remain
unknown. Own runner/QEMU are gone, lock free, no authority present; no foreign processes
or cooling/power settings changed. No restart or automatic host/phone move. Both old
FAIL_RUNTIMEs/19 artifacts and accepted Android evidence remain hash-identical.
[Measured stages and process evidence](releases/2026-11-06-beta113-field16-bootstrap.md#ordered-runtime-resource-attribution).

**6 November21:12UTC — actual Android JNI PASS; single Connect NOT_RUN, thermal preflight.**
Continuation from6eb61a9 has no product-source delta. That exact source, including the
final underlay/cancellation fixes, is rebuilt as real Telemost x86_64/API27 JNI
17119f00…60c59; seven defined exports, manifest and packaged bytes are verified.
The short provider-free test passes on actual API27/NVIDIA/KVM: pre-Go arguments,
Go locator rejection/security and closed-handle diagnostic retained across Close.
This is Android JNI evidence, not carrier/TLS/provisioning readiness. Existing host-JNI,
100 JVM and targeted race results are retained, not rerun without a source change.
After that PASS, protected local input accesses the same authorized OAuth entry; a new
synthetic identity/authority and two test rooms produce a freshly verified signed
locator. Final disposable118 APK79c4ea7b…2cbbfc contains real inputs and the latest JNI,
not placeholders or previous readiness. Native/APK builds and emulation are sequential.
Before the fresh cold AVD starts, CPU samples68/80/86°C fail the unchanged85°C guard;
GPU56/56/57°C, memory and data-filesystem space pass. No second guest boot, Connect,
client provisioning Network/bind, TLS or challenge occurs. No restart is attempted.
Own first AVD, authority, workers and secret-input processes are stopped; lock is free.
Authority challenge/certificate counts are0/0. Two provider room objects were created;
their deletion is NOT_VERIFIED. Both previous FAIL_RUNTIME receipts and19 artifacts
remain hash-identical. The single authorized Connect remains unused; the live root
cause and bundle/READY/DNS/verified HTTPS/egress remain unknown. A future continuation
needs a stable resource window with the stand running and a new verified locator/APK;
do not reuse this expiring locator or infer live success from the offline PASS.
No product timeout/retry/admission, production/G4, public APK/catalog/version change.
[Current evidence](releases/2026-11-06-beta113-field16-bootstrap.md#actual-android-jni-pass-live-preflight-stopped).

**6 November19:40UTC — single corrected diagnostic attempt FAIL_RUNTIME; no more retries.**
The actual AutomaticConnection MESH candidate receives absolute guest deadline339645ms
(200000ms budget), not the old harness30s. It fails after1.792s with preserved enum
BOOTSTRAP_UNAVAILABLE,198230ms candidate budget remaining. HTTPS and RNS fail as
deliberately blocked; provisioning creates a JNI lease but returns no challenge reply
with about28.27s of the real readiness budget remaining. No deadline expired in this
attempt. Fresh authority challenge/certificate counts both remain0. No received bundle,
validator/vault acceptance or NativeRestricted.beginReady/READY/DNS/HTTPS/egress PASS.
The original issued-bundle attempt remains FAIL with its unknown delivery boundary.
The native provisioning null-reply boundary is localized, but its underlying transport/
TLS/lease error was collapsed by JNI and is still unknown. Do not label it AUTH, slow
Telemost or a protocol rejection. Post-run source diagnostics now preserve original IO
before challenge wrapping (37 JVM tests PASS); that diagnostic change was not rerun live.
Owned connection/AVD/authority/workers and credential processes exited; shared emulator
lock is free. Two owned room objects are recorded privately; deletion remains NOT_VERIFIED.
No token file, deployment, public APK, production/G4 or other-branch change.
[Exact follow-up sequence and remaining limits](releases/2026-11-06-beta113-field16-bootstrap.md#single-corrected-diagnostic-attempt-6-november).

**Earlier source checkpoint — harness deadline defect established; follow-up was pending.**
Hash-verified original instrumentation `952790bb…fc590` directly constructed the engine
with `elapsedRealtime()+30000`; it did not use ConnectionService/AutomaticConnection.
This is not the product MESH budget (200000ms candidate/300000ms Connect).
The separate real readiness fetch remains 30000ms. Original FAIL and all artifacts
remain intact; issued certificate does not establish delivery or acceptance.
The corrected harness uses the existing AutomaticConnection MESH path, snapshots
typed failure/trace/native state before cleanup, and never polls restoration/retries.
36 focused JVM tests and coldprovision Go tests pass; disposable APK prebuild passes.
Exactly one new API27/Telemost diagnostic run is authorized, not yet performed.
No timeout, trust, TTL, admission, production or public artifact change.

**6 November — actual Android/Telemost cold provisioning attempt FAIL, not auth-blocked.**
Protected local input now reads only the authorized vault entry and pipes its value
to the disposable test process; no credential is printed, persisted or sent to the
client. After G4 resource release, sequential API27 NVIDIA/KVM AVDs pass renderer
checks. The first server fixture incorrectly pins ICE to a loopback resolver and
fails before locator publication; its evidence is retained. The corrected fixture
uses the existing server Telemost connector and publishes a signed finite locator.
Real Android/framework/Keystore/JNI Connect then fails with `Rejected` at30.119s,
without NATIVE_READY. Its isolated authority records one restricted challenge and
one newly issued certificate, but delivery/validation/cache completion is unproved.
No budget extension or unchanged retry. DNS/verified HTTPS/egress and runtime
negatives/ACK checks remain NOT_RUN. Both own AVDs, authority and carrier workers
are stopped; no temporary secret file was made. Test-only118/x86_64 APK is built,
installed only in the disposable AVD, never distributed; product source unchanged.
**Superseded next (see corrected deadline finding above):** localize the issued-bundle→READY boundary with better stage evidence,
not a rollout, locator import, new discovery or another identical Connect attempt.
[Actual attempt, failures and cleanup limits](releases/2026-11-06-beta113-field16-bootstrap.md#actual-androidtelemost-attempt-6-november).

**6 November18:23UTC onward — cold provisioning: G4 resources released, vault access pending.**
One authorized read-only snapshot finds the existing G4 main container exited0 at
18:14:35UTC/Pid0 and both route helpers stopped (gateway1, origin0). Its waiter exit
file contains0; the terminal receipt is absent at the inspected local path, so this
branch does not declare G4 PASS or take over its cleanup. No second poll is performed.
The owner now authorizes one specific local OAuth vault entry for this isolated test
and newly created test rooms only. However, KeePassXC is not running and has no DBus
owner; no unlocked KeePassXC session is available. The documented CLI route requires
normal owner authentication in the protected local dialog, not credentials in chat.
No vault entry/password/token was read, and no alternative secret source was queried.
Android/Telemost remains **NOT_RUN**: no AVD, build, room, locator or temporary secret
copy was created. Source remains cf419a1; no release/deployment or product change.
**Next:** normal local vault authentication, then the already authorized bounded test;
no repeated entry-use authorization, locator import or discovery implementation.
[Access boundary and retained readback](releases/2026-11-06-beta113-field16-bootstrap.md#authorized-vault-access-follow-up-6-november).

**6 November17:55UTC — Android/Telemost cold provisioning runtime NOT_RUN.**
Read-only preflight of unchanged cf419a1 finds the three existing G4 containers still
running and using resources. Under the explicit no-competing-AVD/build constraint,
no emulator, qualification APK or Telemost room is started. KVM/NVIDIA are available,
but that does not override the resource gate; no physical phone is authorized here.
The current environment has no Telemost OAuth token; no separately authorized test
credential source was supplied, and production/private credentials were not read.
Connect latency, node, real DNS/HTTPS/egress, Android negatives and ACK runtime results
are NOT_RUN, not inherited from core PASS. The finite APK-asset locator (at most4h)
still has no independent refresh after missed rotation. **Next:** after G4 releases
its resources and an authorized test OAuth source is identified, execute the single
Android/real-Telemost vertical with a fresh independently prepositioned locator.
[Resource receipt, exact scope and proposed locator import](releases/2026-11-06-beta113-field16-bootstrap.md#androidtelemost-runtime-eligibility-6-november1755utc).

**6 November — bounded cold provisioning source candidate, not delivered.**
Separate `feature/android-cold-provisioning-20261106`, based on41b4e6e: a registered
uncached client uses a prepositioned root-delegated, issuer-signed finite locator,
existing packet carrier and device proof, then unchanged readiness validation,
encrypted vault, AutomaticVpnOwner/RestrictedTunnelEngine and native MESH.
The isolated dual-block full path passes TCP/DNS/verified HTTPS and closed-owner
late-response checks; real authority denies revoked/unactivated/expired-subscription
fixtures. Android OS/JNI boundaries are fixtures, not Android/Telemost field acceptance.
Locator expiry is at most4h and may be shorter; missing a locator rotation requires
independent delivery, not a fetch from the blocked API. No locator ships by default.
Trigger/cleanup diagnostic causes are separate; terminal policy remains unchanged.
Final scoped checks:95 JVM,97 Python (4 native-artifact cases skipped), four native
packages under race;38.52s integration includes real20s of modeled direct-path stalls,
late identity replacement and in-flight link loss. These are not additive/full-CI totals.
The unchanged30s Connect budget now excludes a synchronous unavailable-path ACK:
the existing receipt store retains ACK_PENDING, never a fabricated ACK_RECEIVED.
Arm64 JNI candidate builds from6840193; no APK/install. **Next:** qualify this
candidate on real Android with actual Telemost provisioning before controlled delivery;
the phone's whitelist/provider reachability remains unknown. No AVD, production, APK,
main-worktree or G4 changes. [Contract/evidence](releases/2026-11-06-beta113-field16-bootstrap.md#bounded-provisioning-candidate).

**6 November — beta113 cold bootstrap gap reproduced; not a field-network diagnosis.**
With HTTPS8443 and direct RNS4242 both unavailable, an activated device without usable
readiness or an already healthy VPN has no cold path to verified pre-Telemost materials.
Service-only chat also requires that cache; it is not an independent provisioning route.
A valid cache can feed a fresh Connect, not first activation or unavailable-refresh recovery.
Seven short exact113 JVM entrypoint cases PASS with blocked synthetic I/O; three existing
native crypto/binding cases PASS separately. This is not Android/Telemost traffic acceptance.
The first fixture failure is retained. No product code, APK, AVD, production or G4 change.
Export16/source conclusions at148e212 stand: fetch failure, owner interruption and cleanup
are distinct; neither operator blocking nor the exact owner callback is established.
**Next proposed implementation:** bounded service-only provisioning for an activated,
uncached device over the existing carrier/trust, without the current cache dependency.
It is not implemented or assumed reachable on this phone. Activation remains separate.
[Missing transition, reproduction and diagnostic metadata proposal](releases/2026-11-06-beta113-field16-bootstrap.md#dual-direct-path-failure).
The live-renewal watch and frozen G4 below retain their separate scope/status.

**6 November14:22UTC: authorized live MESH repair verified on both NL.**
Common ordinary renewal COMMITTED; fresh leaf/CRL expire17:58:13UTC, CRL floor27274.
Both original recovery-start PIDs remain active/NRestarts0. Existing service identity
FLEET_MESH_PROBE_1 fetched node-bound HTTPS readiness, passed native validation and
real Telemost bootstrap/Family TLS/mux, four verified HTTPS and three DNS checks per
NL, including each correct egress. NL2's first probe FAIL is preserved: that old probe
hardcodes NL1's egress; the retained NL2-specific binary passes separately, not a
relabelled result. Temporary publisher configurations and own SSH forwards are retired.
Scheduled-service interlock ea1bfc9 is installed;14:06/14:21 jobs return NOOP with
both existing timers restored and their definitions unchanged. AWG/TCP PIDs on all
three nodes are unchanged. Next operational check: the next due automatic common
renewal, before17:58:13UTC; a NOOP does not prove that renewal has already happened.
[Final evidence and rollback](releases/2026-11-06-vpn-health.md#verified-recovery-and-live-traffic).
This is a narrow live repair, not online-package/G4 acceptance, Android rollout or B.
Earlier preparation/checkpoint entries below retain their original historical state.

**6 November14:00UTC: live fleet renewal COMMITTED; both NL MESH and HTTP active.**
The first repair renewal safely aborted on expired seed directories (DIRECTORY_INVALID,
readers stopped). Existing bounded publisher recovery staged real Telemost rooms and
published fresh directories on both nodes; the next ordinary pinned-controller operation
committed, after strict signatures/three-node readback and authorized normal starts.
No online runtime package was installed. Final stability/readiness checks remain pending.
A thin scheduled-service interlock is qualified: pause only the existing directory timer,
wait for its active writer to finish, invoke the unchanged controller, restore prior timer
state even on failure. This prevents its demonstrated shared-lock race; no new writer/timer,
schedule interval or authorization policy. Installation/readback of the interlock is next.

**6 November: authorized live MESH recovery, source guard qualified; not restored yet.**
Both NL leaf/CRL expired5 November11:44:40UTC. RU's first acquisition failed with
OPERATION_BUSY at10:15:12UTC; its durable RECOVERY_REQUIRED record has no acquired/
quiesced roles or COMMIT. All three node owners/staging are absent; canonical material
matches the recorded predecessor, but the live RU database digest has since changed.
Explicit unacquired-abort protection passes128 scoped tests, including expiry then
ordinary fleet renewal, lost-response/owner refusal and metadata crash replay. It does
not restore DB/profiles, start readers or deploy online renewal. Next: guarded dry-run,
abort of only this empty operation and existing fleet-controller renewal/readback.
[Diagnosis/recovery](releases/2026-11-06-vpn-health.md). Frozen G4 remains untouched.

**6 November13:27UTC — live health warning:** AWG/TCP active on all nodes, but BOTH
NL MESH bootstrap services FAILED (exit1/NRestarts6; last exits5 November11:47UTC).
Cause unknown; no repair/restart. RU CPU initially70–72%, follow-up4–31%; disk71%/8.4GiB.
AWG recent peers0/4/0; TCP443 sockets0/91/5, not unique clients.
[Read-only evidence](releases/2026-11-06-vpn-health.md). Isolated G4 untouched.

**6 November — SUBSCRIPTION-ANDROID-3: narrow physical ARM/normal HTTPS path PASS.**
Fixed signed ARM119 `52a9847b7418…`, source `b2a37fe98929`, installed118→119 on
Redmi Note9 Pro/API31 after explicit owner-phone permission. Installed bytes/signature,
UID/first-install/identity/activation retained. Normal trusted HTTPS without VPN returns
fresh own **non-cohort** state; real process restart shows retained encrypted cache then
fresh response. Human Refresh produces new consumed own proofs; no false payment notice.
Minimal serving HTTP overlay `0fa13b0a9240…` deployed on RU/18086; exact ingress added,
one HTTP restart and nginx graceful reload only. Other33 archive members and protected
paid/device/invite/grant rows unchanged. Three overlay +43 exact-runtime tests PASS.
No legitimate paid row/event for this identity: physical paid-state/event/notification
dedupe NOT_RUN. No general APK publication, merge, G4/main/bootstrap/renewal change.
[Evidence, rollback and explicit remaining gates](releases/2026-11-06-subscription-android-3.md).

**6 November — SUBSCRIPTION-ANDROID-2 natural delivery PASS; signed ARM119 candidate built.**
Isolated feature branch: actual UI Refresh/Home produces a canonical-event notification,
real tap opens the right identity's subscription, repeat refresh does not repost.
Fixed hidden-dialog read acknowledgement and connected durable save/resume to a bounded
drain on existing WORKER; no background subscription fetch or new scheduler. Actual UI
recovery starts the ordinary delivery service. Six Python guards +13 JVM checks PASS.
Source `b2a37fe98929` pushed/remote-verified; ordinary Friends ARM64 beta119/119 built,
26 scoped Gradle tests/lint/native provenance/signature PASS. Signed APK SHA256
`52a9847b74181c48808c86a0c5bf5925b53ef498eec628aef2d78d26f1c92d2d`.
No ARM install/publication/production ingress claim; public113/catalog7 and field118
unchanged. Own AVD/backend stopped; prior limitations retained, no G4/main changes.
[Scope, behavior and preserved limits](releases/2026-11-06-subscription-android-2.md).

**6 November — SUBSCRIPTION-ANDROID-1: bounded API35 runtime PASS, not production acceptance.**
Isolated `feature/subscription-status-20261106`, starting remote `34529b622594`:
source checkpoint `934867678f99` pushed/remote-verified; same-hash APK reinstalled,
own backend/AVD stopped and evidence retained. Closing receipt is documentation-only.
Fixed an actual checked-exception Android compile defect; built/installed diagnostic
debug x86_64 `com.familyconnect.app.subscriptiontest`, Android118 (separate package).
Real local HTTPS Handler → Friends proof → Chaquopy → Keystore/encrypted store → UI
passes active/no-event/expired/grace/revoke, outside pilot, unsupported/unavailable,
offline/process restart, permissions/durable dedupe and actual cold/warm notification taps.
Existing notification delivery was invoked explicitly; new event fetching remains
screen-open/manual only, not background push. One mixed-underlay test-origin failure
is retained; final Wi-Fi recovery passes. Physical whitelist, production ingress,
ARM/release and normal activated-service scheduling remain NOT_RUN. No G4/production
or main-checkout changes. [Candidate, evidence boundaries and remaining gates](releases/2026-11-06-subscription-android-1.md).

**6 November — isolated subscription HTTP/source integration candidate (not installed/qualified).**
Owner-requested parallel `ANDROID-CONTROLLED-BETA / SUBSCRIPTION-CLIENT-VIEW`, branch
`feature/subscription-status-20261106`, continuing checkpoint `47ef0463bd39`:
new schema1 `POST /friends/device/subscription` uses existing Friends one-use proof,
dedicated purpose and one transactional canonical paid snapshot/APPLIED event read.
The screen now refreshes on open/explicit action over the existing HTTPS underlay,
validates before encrypted projection, and preserves cache with separate failure states.
84 focused Python checks (including real local HTTP→decoder→encrypted store) and26
pure JVM tests PASS. `/friends/device/status` response/semantics are unchanged.
**Contract gap closed in source, not deployed:** Android build/Keystore/transport,
notifications/navigation and runtime qualification remain OPEN; merge is separate.
Source remains Android118; no APK/build/install/publication/version or enforcement change.
G4 is independent and untouched; its next step and acceptance are not changed here.
[Exact contract, evidence boundaries and deferred gates](releases/2026-11-06-subscription-authenticated-api.md).

**5 November11:29UTC — read-only VPN check:** all AWG/TCP and both NL bootstrap
active; CPU RU9–25%, AMS1 19–21%, AMS2 16–18%. RU disk70%/8.5GiB free.
Recent AWG peers1/5/1, TCP443/8446 sockets0; not unique users. RU steal briefly11%.
[Measurements and limits](releases/2026-11-05-vpn-health.md). No runtime changes.

**4 November22:54UTC — read-only VPN snapshot:** all AWG/TCP and both NL bootstrap
services active. CPU RU13–23%, AMS1 8–34%, AMS2 8–17%; RU disk70%/8.5GiB free.
Recent AWG peers0/2/0, AMS1 TCP443 sockets145, not unique clients. No runtime changes.
[Measurements and limits](releases/2026-11-04-vpn-health.md#2254utc-refresh).

<!-- Android113 MESH incident 20261104 -->
**6 November12:43UTC: existing corrected G4 still RUNNING; G1/G2/G3 PASS retained.**
Read-only inspection confirms the same container started10:42:51UTC, frozen c8eb8b9,
archive5721a5c1 and serving driver0fead52a/PIDs67/74. Both original sockets are open
with fresh TCP/DNS/verified-HTTPS samples, generation0; renewal1 is still due13:13:02UTC.
The exit file is empty and there is no final receipt or final exit code. The unchanged
progress is a waiting phase, not acceptance. Local readback/logs are preserved separately;
no runtime resources, frozen source or artifacts changed. No AVD or competing test started.

**Retained6 November12:16UTC: G3 remaining cases PASS on API27/API35.**
Legacy HTTP/cache/owner/native and late completion after closed owner are now proven
on both APIs, with separate new Connect, real clocks and NVIDIA/KVM. Late final:
API27/af39bc7 333.565s; API35/212b811 350.367s. Original failures remain unchanged;
the older API35 VPN-control timeout is not declared fixed. All own Android AVDs and
stands are stopped. G1/G2 scoped PASS retained; frozen c8eb8b9 G4 is still before
renewal1, due13:13:02UTC, on unchanged bfff97d archive5721a5c1/driver0fead52a.
**A NOT_ACCEPTED, B NOT_STARTED.** One next: collect the existing full G4 final
receipt/exit, without duplicate/rebuild. [Gate matrix](releases/2026-11-05-mesh-online-renewal.md).
No production, phone, release/catalog/timer or paid changes. Older deltas are history.

**6 November12:05UTC: corrected late API27 PASS333.565s; API35 runtime NOT_RUN.**
The repaired HTTPS adapters stay at≤6 sampled descriptors. API35 instead fails
before APK installation: system phone service unavailable within the unchanged60s
preflight. Its QEMU log and deterministic namespace check expose unavailable IPv6
modem-loopback resolution; this warning also existed in older successful boots.
An owned-endpoint link-local-only correction and fail-closed preflight pass33 scoped
guards; actual API35 still pending. No new package, changed G4, accepted A or B.

**Late-fixture root cause localized:** corrected-underlay API27 fails at300.139s
before delivery because both synthetic HTTPS adapters exhaust1024 file descriptors.
The frozen adapter reproduces two retained sockets/thread after origin EOF without
client FIN. A test-only cleanup repair passes both EOF and half-close guards; paired
Android qualification on it is still pending. API35 was not started on this adapter;
both prepared stands are stopped. Original API35 VPN timeout remains separately open.
G4's copied adapter/source/processes remain unchanged. A open; B not started.

**6 November11:41UTC: legacy Android API27/API35 PASS, A still open.** Both actual
HTTP/cache/owner/native cases retain the old bound, refuse an unauthenticated
successor commit, close normally and allow only a separate explicit new Connect.
The synthetic negative peer has its own overlay/digest, not the production gateway.
Both legacy NVIDIA/KVM AVDs and owned stands are stopped. Corrected late API27 is
running alone on GPU; API35 follows. Original API35 VPN-control timeout remains FAIL.
G4 c8eb8b9 is still waiting within its real-time budget; no restart, A or B acceptance.
[Exact receipts](releases/2026-11-06-mesh-android-remaining-evidence.json).
Older dated entries below are historical, not additional active next steps.

**Late-test coordination correction:** only its fixture-state HTTPS moves to the
existing underlay helper; actual readiness and owner/native checks stay unchanged.
The original API35 data-path timeout stays FAIL/unexplained, not silently retried
or declared fixed. Corrected paired late receipts are pending; legacy runtime is
running sequentially on NVIDIA/KVM. G4's frozen c8eb8b9 run remains independent.

**6 November11:13UTC: G3 late API27 PASS, API35 FAIL; A remains open.** API27 proves
HTTP/cache completion after owner close cannot resurrect the native lease; explicit
new Connect succeeds separately. API35 stops before late delivery on a10s HTTPS
fixture-control connect timeout, with still-valid materials; product/harness cause
not yet localized. Both GPU AVDs/Android stands are stopped, failure retained.
Legacy compatibility peer preflight passes on both NL with unchanged old native
bounds and no commit; actual Android legacy NOT_RUN. [Exact evidence](releases/2026-11-06-mesh-android-remaining-evidence.json).
G1/G2 scoped PASS; c8eb8b9 G4 still RUNNING on unchanged bfff97d package. No B.

**6 November10:43UTC: corrected G4 RUNNING, not accepted.** Frozen c8eb8b9 uses the
unchanged bfff97d package/driver; first renewal due13:13:02UTC. Expiry PASS is retained,
not repeated. Existing Android runner gains a closed-owner late-completion scenario;
its API27 APK compiles, actual paired runtime still pending. No legacy PASS, A or B.

**6 November: finished-run readback, not A acceptance.** Frozen expiry52c91f5
finished03:51:34UTC, exit0: two actual post-expiry resumes return precisely
`FAIL_CLOSED/ONLINE_RUNTIME_RECEIPT/automatic_retry=false`, unchanged COMMIT,
canonical profiles and processes. Original first-run FAIL remains unchanged.
Full path37ffc2c finished07:13:57UTC, exit1 after27092.71s: both NL completed two
renewals and23395 checked samples each across real leaf/CRL/lease bounds on the
original sessions/sockets. Emergency recovery completed, but the next CRL assertion
read the stale fixture instead of the canonical profile. Read-only postmortem finds
the revoked serial in both canonical CRLs, floor6>4; final fresh traffic/replay was
not reached. [Exact results](releases/2026-11-06-mesh-frozen-run-results.json).
Repair only the test's profile lookup, validate it, then qualify the unfinished
combined path on unchanged bfff97d package5721a5c1. G3 legacy/late still NOT_RUN;
A not accepted, B not started. Both old runs/helpers stopped; no AVD running.
Older NEXT entries below are historical; one active next is to complete remaining A.

**6 November00:06UTC checkpoint: current isolated G1 regression PASS; A open.**
The bfff97d root/package/process selection finishes68 PASS/5 SKIP; the five omitted
snapshot cases then pass separately5/0 using its reproducible frozen capsule. The
missing-RNS/missing-artifact setup failure remains in the log, not an accepted run.
No overlapping-suite sum or full-CI claim. [Current artifacts/results](releases/2026-11-05-mesh-seed-continuous-evidence.json).
G4 bfff97d/37ffc2c is waiting for its first renewal02:12:33UTC; the guarded current
G2 expiry repeat bfff97d/52c91f5 waits until03:51:29UTC. Neither is PASS yet. G3
legacy/too-late remains; no accepted A checkpoint or B. All AVDs are off, heavy
foreground regressions finished; only isolated low-load wall-clock stands remain.

**23:46UTC real successor-expiry test FAIL, safely blocked; G2 not closed.** After
four real hours and controller death after COMMIT, the frozen d968ddd package returns
`FAIL_CLOSED/ONLINE_RUNTIME_RECEIPT` before resuming the journal. Expired loaded
credentials cause the serving reader to close without a valid receipt. The saved
COMMIT/plan/fence1 remain unchanged, with no publication. The old assertion stopped
before the second attempt; cleanup completed. [Exact evidence](releases/2026-11-05-mesh-expiry-evidence.json).
The harness now permits only this precisely guarded stable-block outcome and verifies
unchanged canonical profiles/processes/journal plus actual expiry on both attempts.
Its fresh four-hour run is still required, not PASS. Corrected G4 continues separately
on bfff97d/37ffc2c; G3 legacy/late and A acceptance remain open, B not started.

**bfff97d candidate preflight and affected native race PASS; A still open.** Its
separate frozen archive/driver proves both NL Family TLS/mux/TCP/DNS/verified HTTPS
and actual-reader cleanup; production rejects qualification flags. Bootstrap,
wholedevice, qualification and release-command `-race -count=3` pass with0 SKIP,
including the source-pinned Python publication artifact. [Exact candidate receipt](releases/2026-11-05-mesh-seed-continuous-evidence.json).
The8h harness also waits for sampled native generation, not only its earlier COMMIT
callback;9 guards pass. The short initial long-run attempt is stopped before renewal
to freeze this observation fix; its log is retained. Resume the same runtime package
with the fixed frozen harness. No G4/A acceptance or B; no emulator is running.

**23:36UTC seed-lifecycle source candidate; not G4 acceptance.** The existing overlap
loop now supports explicit bounded repeated rotation, default off. The separate driver
opts in to4h seeds/2h cadence; production command/defaults/TTL remain unchanged and no
test provider is added to the release. Bootstrap `-race -count=3` with disposable
ProductStore profiles and the isolated Python publication artifact passes without
skips; eight budget guards pass. A new frozen package/preflight/full wall-clock path
is still required. The previous failed stand receipt is preserved; A/B remain gated.

**23:28UTC G4 stand budget FAIL; no accepted A checkpoint.** The frozen fd7562c
full-core run completes its first normal renewal on both NL with original TLS/mux/TCP
and checked traffic, but its next eligibility is61s after the actual client security
deadline. SeedManager currently rotates only once:4h lifetime +1h rotation supports5h,
not the requested8h. Both invalid long stands were interrupted normally; processes
were waited and reader sockets removed. No actual second renewal or expiry is claimed.
[Exact reproduction](releases/2026-11-05-mesh-seed-budget-evidence.json). Seven targeted
budget guards pass; these prevent another invalid run, not fix the lifetime contract.
The independent5h successor-expiry G2 run remains active; all Android emulators are off.
G3 legacy/too-late cases remain; B is not started. Next: genuine long-lived seed and
normal directory publication lifecycle, then requalify the complete G4 combination.

**23:00UTC partial-publication new Connect PASS on API27/API35; A remains open.**
The explicit new owners connect using unchanged predecessor security material while NL2
publication is missing; native mux/verified HTTPS work, then the same COMMIT resumes.
[Exact receipt](releases/2026-11-05-mesh-android-partial-connect-evidence.json):61s/71s,
wrapper exit0, unchanged native bytes, real aligned clocks and normal cleanup. The
earlier clock/test-comparison failures are retained, not relabelled. All Android AVDs
and stands are stopped. Final targeted runner/receipt selection29 PASS/0 SKIP; no full-CI
claim. Remaining G3: legacy peer and too-late delivery. G2 expiry/G4 real-time stands
continue; there is still no accepted A checkpoint and no split-tunneling implementation.

**22:43UTC owner-race runtime PASS on both APIs.** API35 also completes363s through
the actual HTTP/cache/closed-owner/new-explicit-owner/native path; its fixed runner
exits0 and cleanup completes. [Exact paired receipt](releases/2026-11-05-mesh-android-owner-evidence.json).
Source038b66a is pushed/remote-verified. New-Connect-during-partial qualification is
in progress: one API27 AVD was7s behind host UTC and correctly rejected a not-yet-valid
certificate; API35 connected but the test incorrectly compared fresh challenge bytes.
Both failures remain evidence, not PASS. No clock changes or validation bypass; A/B
remain unaccepted/not started, and the independent G2/G4 real-time jobs continue.

**22:25UTC API27 real late-completion/owner race exercised; A remains open.** The normal
owner fetch reaches the real encrypted-cache import monitor after verified HTTP. While
that import is delayed, explicit Disconnect completes and a new explicit Connect takes
a different owner; the validated successor then reaches that new native session and
verified mux traffic succeeds. This is delayed application completion, not an HTTP
socket surviving Disconnect. Instrumentation PASS339s; the runner exited1 only because
its final assertion omitted the new narrow PASS enum. That assertion is fixed with
targeted21 PASS; the original exit/log remain unmodified. API35 runs sequentially on
NVIDIA/KVM. No A acceptance, split tunneling, production or publication change.

**21:59UTC API27 and API35 positive delivery PASS, full A still open.** Sequential
NVIDIA/KVM runs650s and669s now both prove HTTP/cache → normal service owner → renewed
native credentials after real partial publication/cooldown, without reconnect. Both
AVDs and their server stands are stopped with normal cleanup. Exact identities/bounds:
[sanitized receipt](releases/2026-11-05-mesh-android-gpu-evidence.json). Scenario checkpoint
2e3d180 is pushed/remote-verified, not accepted A. Remaining G3 late/closed-owner/legacy/
new-connect cases and genuine G2 expiry/full G4 stay open; B NOT_STARTED. Follow-up
snapshot-route guard5 PASS and GPU/receipt unit selection16 PASS are separate scopes,
not full CI or additive totals with older suites. No production/phone/publication.

**21:40UTC new API27 positive delivery evidence, not full G3/A acceptance.** A single
NVIDIA/KVM AVD completed650s of actual HTTP readiness, encrypted cache, ConnectionService,
partial NL2 publication, duplicate refresh, real310s cooldown, normal same-COMMIT resume
and successor commit in the original native/VPN owner, then normal cleanup. The earlier
activation failure was correct rejection of an already-consumed invitation on a fresh AVD.
New stands use fresh synthetic invitations and the existing scheduled directory publisher
over SSH/read-only snapshots, rather than the stale RU fixture directory. Two targeted
root/package tests PASS/zero skips, including this publisher and pre-publication RPC loss.
API35 now runs the same path sequentially on GPU. Old-peer/late-delivery/stale-owner and
remaining G2/G4 gates are still open; B NOT_STARTED. No production/phone/release changes.

**21:14UTC thermal interruption and GPU correction — G3 remains open.** Four remaining
software-rendered AVDs were explicitly stopped after the owner's overheating report;
the two partial-scenario AVDs had already failed and exited, not passed or been interrupted.
Their earlier service preflights do not prove successor delivery. The runner now requires
one API per invocation, a shared exclusive emulator lock, `-gpu host`, NVIDIA PRIME and
`-accel on`; actual guest GLES must identify NVIDIA or qualification stops. A fresh API27
boot verified GTX1650Ti rendering and exact APK/native bytes, then failed synthetic
activation (`FriendsAccessAndroid.Denied`) and cleaned up. No emulator remains running.
Targeted guard tests:11 PASS; this is neither G3 nor A acceptance. Existing non-Android
long-runtime evidence remains separate; B is not started. Production/phone unchanged.

**21:00UTC actual Android service preflight on both APIs, still not G3 PASS.** API27
and API35 complete HTTP/cache, normal ConnectionService, borrowed native session and
verified HTTPS through VPN. API35 now runs inside a no-egress network namespace with
an actual synthetic public-IP origin; emulator Wi-Fi must not rely on an HTTP proxy.
Test-only domain CA resources cannot enter release tasks. Both await the real22:55:56UTC
successor. Frozenfd7562c full-core run uses test checkpoint e144e81, first due23:11:57UTC.
Affected native race count3 and artifact-enabled bootstrap PASS/zero skips; full A/B
gates remain open. No production or owner-phone changes.

**20:43UTC routed preflight PASS, not A acceptance.** Frozenfd7562c package846818ad…
and separate driver180f386f… pass real public-IP TCP/verified HTTPS, DNS and original
mux traffic on both NL (21 samples each), with serving-process reader custody intact.
The new eight-hour harness additionally retains actual lease receipts, two renewals,
crypto-bound crossing and linked emergency on the same sessions. Its full run is pending.
API27/API35 service qualification remains incomplete; exact native/load and underlay
failures are retained separately. Older d968ddd long/expiry jobs continue. B stays gated.

**20:24UTC actual G3 service-path blocker reproduced, A not accepted.** API35 reaches
ConnectionService/MESH, but HTTPS through its active VPN fails; a fresh API27 reproduces
the reset with exact installed native bytes. The local driver unintentionally enabled
ServicesOnly when adding test chat origins. A same-namespace API alias is also correctly
forbidden as a local destination. The qualification-only fix retains normal internet
forwarding policy and adds an external-to-gateway origin on an internal, no-egress test
network. It does not weaken destination/trust checks or change the production entrypoint.
The d968ddd long/expiry runs remain evidence of that older driver, not acceptance of this
pending full path. B remains NOT_STARTED; no production/phone/publication changes.

**G2 successor-expiry run active:** packaged d968ddd controller was killed after the
durable COMMIT. `expiry-d968ddd-long/successor-expiry/progress.json` records the unchanged
decision/plan and real successor bounds; expiry is due23:46:04UTC. No result yet.

**19:39UTC Android runtime checkpoint, not G3 PASS:** both fresh disposable API27/API35
AVDs have completed verified HTTP readiness, actual encrypted-cache writes and native
VPN owner connection/borrowed mux echo. They are waiting for the server's real due time
(21:57:20UTC), not using a changed clock. The d968ddd long core run remains active.
Frozen d968ddd package/core/process/release-payload selection:67 PASS/0 SKIP,969.70s.
No accepted A checkpoint or split tunneling implementation yet; production unchanged.

**Long core run started, not accepted:** frozen d968ddd/archive849232db… and separate
drivercaeccf70… run in the network-none disposable stand. At19:06UTC both original
TLS/mux streams had431 successful TCP/DNS/verified-HTTPS samples; no restart or renewal
had occurred yet. First due21:28:53UTC, expected crypto-bound crossing on6 November.
Mandatory artifact-enabled bootstrap plus wholedevice/qualification/command `-race`
count3 PASS, zero skips. G3 HTTP/cache/owner remains unexecuted; B remains gated.

**Frozen G2 fix5043d72 qualified for the exercised process/RPC scope.** Selected
root/package/core/API regression347 PASS/1 optional skip,1059.78s; the omitted native
compatibility gate was separately1 PASS on the same frozen source. No full-CI claim.
G1 actual revoke/recovery repeats PASS; the dead-receipt defect now reaches approved
recovery instead of false COMMITTED. Additional wall-clock predecessor expiry refuses
journal/owner writes (61.15s). Successor-expiry/full G2, G3 and complete G4 remain open.
The bounded long harness will retain two new renewals and cross actual old leaf/CRL
bounds without clock changes; its short preflight is not long-runtime acceptance.

**G3 transport preparation, not Android acceptance.** The existing whole-device runtime
now accepts explicit packet connectors while retaining bootstrap admission, Family TLS,
mux, owner cleanup and credential maintenance. Normal Android builds still select Telemost;
only a separately labelled `fc_local_core` x86_64 qualification build uses the loopback
relay through the existing protected underlay. Real shared-runtime traffic and denied
protection checks pass; release payload checks reject this provider/tag/artifact.
Actual Android HTTP/encrypted-cache/owner delivery and G4 are still NOT_RUN; B not started.

**G2 stale-process receipt defect found and fixed in source; qualification continuing.**
Frozen9369e65 incorrectly completed online renewal when a gateway was killed/replaced
after publication but its old valid RPC receipt was returned. New pre-delivery confirmation
reads the actual serving process again; replacement now requires emergency approval.
Parallel cleanup keeps eight RPC rounds/SSH120/1395s+lateness; budget is rechecked before
journal writes. Real handoff controller deaths, unavailable NL, publisher contention and
paused stale RPC requester checks pass on the earlier artifact. Full matrix/expiry,
Android G3 and long G4 remain open. B stays NOT_STARTED; no accepted A checkpoint.

**G1 revoke continuation (isolated core; A still incomplete).** Both NL now pass actual
Family admission before revoke and deny the same unexpired credentials after packaged
approval-gated recovery. Revoke after COMMIT and another after approval preserve the
original decision, invalidate stale approval, require fresh approval, retain revocations/
floors and reconcile lost start response without another start. The surviving identity
obtains normal HTTP readiness and new TLS/TCP/DNS/verified HTTPS. Local operator revoke
uses the existing Access DB transaction, not test SQL or a second authorization service.
Frozen9369e65 G1 PASS (isolated core); selected138 PASS/0 SKIP,494.24s, not full CI.
Archive7065f8bf…/separate driverdc104ed6…; source pushed and remote verified.
G2 remainder/G3/G4 remain open,
and B is NOT_STARTED. No production or handset change. [Evidence and limits](releases/2026-11-05-mesh-online-renewal.md#g1-revoke-continuation).

**Isolated core runtime continuation (same incident; A not accepted).**
The positive packet-provider stand now creates real seeds and carries Family TLS/mux
traffic on both NL beyond the old15s boundary: original/new TCP, DNS and verified HTTPS.
It uses frozen packaged controller/node/API/HTTP plus a separately identified driver
sharing the production runtime; no Telemost/live-production or systemd acceptance claim.
Real gateway replacement after COMMIT reaches approval-gated emergency recovery and
new sessions. This exposed a lost-start-response bug: emergency fencing stopped the
already-started reader despite its durable intent. The fix preserves uncertain-start
reconciliation; an inactive attempted start still blocks, with no second start.
Full revoke G1, remaining process/race G2, Android HTTP/cache/native G3 and two-renewal
wall-clock G4 are still incomplete. Phase B remains NOT_STARTED; this is not accepted A.
Next: finish those remaining packaged G1–G4 scenarios, then independently checkpoint A.
Frozen source8eeb9f0/package90b020034527…: selected root/renewal/package/core263 PASS,
zero skips,486.54s; separate packet drivera49c4412efec… is not the production gateway.
Source pushed/remote SHA verified. No Android artifact or accepted A/B checkpoint yet.
[Scope, commands and provenance](releases/2026-11-05-mesh-online-renewal.md#isolated-core-runtime-continuation-froma30966c).

**Earlier online package/process checkpoint (retained evidence; A not accepted).**
Separate default-off controller/node/current API/HTTP/native package is implemented;
accepted maintenance archive unchanged. Real packaged CLI→SSH→three handlers now exercises
COMMIT/replay, six controller SIGKILL boundaries and six lost/corrupt response cases.
Frozen source/package8c876e3 scoped selection114 PASS/0 SKIP; root regression373 PASS/1 optional SKIP, with that
native compatibility check separately1 PASS. These selections overlap; do not sum them.
Artifact-enabled bootstrap/command race/count3 PASS, zero skips; Family/broker race PASS
with7 optional skip events. No full-CI claim. Reader errors and later retry causes are explicit.
The real gateway observer exits at the unchanged15s provider timeout on this isolated proxy;
this fixture has no READY/traffic acceptance. Full G1/G2/G3/G4 remain NOT_RUN/incomplete.
At that checkpoint the next step was the isolated native path and packaged G1–G4. Only after a
separate accepted A checkpoint, execute bounded ANDROID-APP-VPN. Phase B is not started.
Archive SHA256a27502d752eefe05306a189dce6a8630107d5980eca1477ffa9401a9283ffaea;
this is an incomplete-A implementation checkpoint, not the required accepted A checkpoint.
No production/phone/publication changes; APK118/updater113 remain unchanged.
[Contract](../deploy/friends/restricted/maintenance/ONLINE_RUNTIME.md) ·
[Same incident evidence](releases/2026-11-05-mesh-online-renewal.md#online-runtime-package-continuation).

Earlier emergency-only source checkpoint (superseded by package continuation above):
**5 November — G1 emergency implementation checkpoint; G1–G4 qualification IN PROGRESS.**
Product milestone: operational reliability of Android MESH for a small opted-in group,
without routine developer reconnection. Existing roadmap stage5 remains open; subscription
accounting exists, but controlled paid beta/commercial acceptance is not implied.
The same controller can now preserve an online COMMIT, durably archive its staged state,
fence the old owner and request explicit outage approval before a linked quiesced recovery.
Current revoke state wins; the emergency CRL advances beyond the committed floor, never
restores the old DB, and ordinary rollback is forbidden for this continuation.
Scoped Python192 PASS/1 optional SKIP on5ef0193; root/package292 PASS on that exact capsule.
Follow-up handoff/window/start-intent selection25 PASS (overlaps, not an additional total).
Sourceb1d17d3 final targeted root/package118 PASS, zero skips. G1 full runtime, G2 independent
processes and G3 Android HTTP/cache are NOT_RUN. G4 online entrypoint FAIL: the separate
source capsule still has no `--mode online`, and the constructor's qualification guard is
intact. This is an unfinished implementation/qualification gate, not an external approval
blocker or a completed stage. No release preparation/activation is started.
Fresh artifact-enabled bootstrap/command race/count3 PASS with zero skips; Family/native
broker race PASS with27 optional/root/DNS/long-stand skip events. No full-CI claim.
This is not yet independent-process, Android HTTP/cache or final-package runtime acceptance.
Next: finish the SAME incident's G1–G4 qualification. Production constructors remain closed;
no deployment/access, APK118/updater113, timers, cohort, admission or paid baseline changes.
After G1–G4: exact immutable release qualification/delivery preparation, separately authorized
delivery/live/field acceptance, then ANDROID-CONTROLLED-BETA. Paired-DNS/WebSocket remain OPEN.

Previous isolated positive checkpoint (preserved evidence, not a current NEXT):
**5 November12:55UTC — online positive stand PASS; whole requested stage NOT accepted.**
Checkpointa8e1db9 survives999.12s on isolated logical RU/NL/NL2 roles: real Family TLS/mux,
existing gateway/broker handlers and authenticated readiness → DeliveryMaterial → existing
SessionMaintenance. Both original TCP streams transfer883 verified messages through two
leaf/CRL boundaries and lease deadlines; generations0→1→2, no gateway stop/start. Fresh
TCP, isolated DNS and verified HTTPS PASS. This is not three production hosts or mobile RF.
Delta2cbd304 adds strict malformed-marker checks and accurate preserved-error assertions.
Scoped Python229 PASS/5 optional skips; online negatives55 PASS; isolated root/package219
PASS. Mandatory artifact-enabled bootstrap+command race/count3 PASS with zero skips;
all six inherited assertions and the additional receive-cause regression are covered.
The stage remains INCOMPLETE: post-commit revoke safely fences, but machine handoff to
quiesced emergency recovery, full distributed fault/receipt/cache matrix and online API
packaging are still gates. The production constructor rejects the qualification RPC.
No deployment, APK/catalog/timer/admission change;118/default113 unchanged. Paired-DNS
and WebSocket remain independent OPEN incidents. No full-CI or release PASS.
[Current contract, evidence and explicit gaps](releases/2026-11-05-mesh-online-renewal.md).

Previous completed integration stage:
**5 November — bounded renewal integration stage finished; candidate NOT released.**
Fromd4de324, sourcef7d0920 +6dcd727 +b46bff4 connects selected-node Android delivery to the
existing native owner, consistent gateway lease authorization and active broker monitoring.
Real TLS/mux/persistent TCP survives two authenticated generations across old leaf/CRL and
real lease bounds; new TCP, isolated DNS and verified HTTPS PASS. Revoke/cancel/Disconnect/
expiry/partial-commit/dedup/legacy/control-drain and joined-cleanup race checks PASS.
Scoped JVM66 PASS; fresh API27/API35 five JNI/ownership/Keystore checks each PASS; official
local ARM64 build/packet gate PASS. Five affected native packages pass the broad race run;
bootstrap still FAILS the same six baseline diagnostic assertions. No full-CI/release PASS.
No server/phone installation or public artifact/catalog/maintenance/admission change.
118/default113/catalog7 unchanged; paired-DNS/WebSocket and physical gates OPEN.
STOP here. Online single-writer/durable/crash-reconciled two-node publication is described
but NOT executed or automatically authorized. Concurrent documentationd976e51 preserved.
[Dependency map, exact bounds/evidence, failure and next-stage boundary](releases/2026-11-05-mesh-renewal-integration.md).

Previous native primitive checkpoint:
**5 November10:10UTC — authenticated native credential exchange implemented/locally qualified; NOT activated.**
Opt-in Family TLS-bound successor proof preserves one TCP socket across the old leaf/CRL
deadline, including concurrent traffic; isolated DNS checks pass across both boundaries
three times each. Invalid/replayed/late/cancelled exchanges fail closed. Two successive
generations pass20 race repetitions. Five native packages pass under race; six bootstrap
assertions fail identically on baselinebea0421, not a green whole-suite claim.
No gateway/client integration, online publication or deployment yet: current lease and
broker monitors still use their original authorization/bounds. Next connect trusted fresh
credential delivery and generation-consistent authorization/lease monitoring, then qualify
coordinated online publication and identical both-node delivery. Maintenance guards remain.
Owner/opt-in118, default113/catalog7, desktops and last-verified NL70e6c0fc are unchanged;
no live readback this checkpoint. Restricted-network and physical stability acceptance OPEN.
[Protocol, checks, limitations and rollback](releases/2026-11-05-mesh-credential-exchange.md).

Previous field-delivery checkpoint:
**5 November09:07UTC — Android118 opt-in field download HTTPS-verified; default113/catalog7 retained.**
Owner requests testing by users actually on mobile allowlists, not another owner-local
substitute. Existing qualified13e0b37/CI41933207129 APK is published unchanged with its
matching audio source; no rebuild/resign, forced update or stability-fix claim.
Normal-trust HTTPS full bytes of118/source/retained113 and both catalog routes PASS.
Guarded exact-route publication retains invitation, catalogs, prior downloads and protected
product rows; nginx HUP only, no backend/MESH restart. Field installation/allowlist acceptance
remain PENDING. Both gateways retain70e6c0fc. Next engineering gate is authenticated
credential renewal without the measured coordinated outage; preserve hard security deadlines.
[Download, user procedure, hashes and rollback](releases/2026-11-05-android118-field.md).

Earlier09:16UTC renewal boundary checkpoint: real signed leaf/CRL replacement preserves the old
TCP stream but cannot extend its original Family security deadline. A new handshake uses
the authenticated successor; held-request revocation/foreign authority/Family/CRL-floor
negatives preserve lease bounds.120 repeated leaf cases pass under race, no skips;
288 broader native leaf cases pass,20 root and3 optional harness cases skipped explicitly.
Only test scaffolding/tests/docs change, not production or deployment. Next implementation
is authenticated in-session successor transition, then coordinated online publication and
both-node acceptance. No timer/expiry workaround; field acceptance remains open.
[Exact checks and remaining completion gate](releases/2026-11-05-mesh-renewal-continuity.md).

Previous overnight checkpoint:
**5 November00:55UTC — bounded overnight checks complete; maintenance outage confirmed, full acceptance OPEN.**
New30-minute observation initially passes8 DNS/2 HTTPS/2 NL2-egress checks, then phone
reliable exhaustion follows exact-session gateway parent cancellation. Independent
systemd records show RU credential renewal stopping both MESH nodes00:12:56/58UTC,
restarting00:13:25/27 and COMMITTED00:13:37; common70e6c0fc unchanged. New PIDs
1436865/1252999 have NRestarts0: this counter does not exclude intentional stop/start.
Phone automatically reconnects00:14:40 with capture retained, no operator reconnect.
This is not uninterrupted stability and does not explain the earlier117 WebSocket or
118 paired-DNS failure. No policy/expiry bypass, timer pause, APK/public/server change.
Original30-minute gate remains FAIL after session replacement. Subsequent sampled
post-recovery continuity lasts38m37.883s on NL2; across10 rounds80 DNS/20 HTTPS/20 exact-egress
checks pass. Final118/native2/NONE, retained Support ID/capture and probe cleanup verified.
Both active gateways retain the same70e6c0fc binary; no physical NL1/weak-link acceptance.
[Current overnight checks and remaining gates](releases/2026-11-05-mesh-overnight-checks.md).

00:34UTC isolated checkpoint: packet DNS stress, native/media race, explicit paced
256/512/1000kbit loss/retransmission matrix and40ms offline matrix PASS. New paired-DNS
authenticated-loss/concurrent-bulk regression passes20 race repetitions, without changing
production behavior or claiming the handset timeout fixed. Correctly isolated root renewal/
publication suite397 PASS/5 optional skips; earlier harness prerequisite failures retained.
The150ms model and two accepted118 native credential cases also pass:399 executed Python
cases, three historical exact-snapshot skips retained. Final protocol counters include66
unknown_stream, zero dns_unmatched/DNS errors; earlier paired-DNS/WebSocket causes OPEN.
Source/test ff9c602 is pushed/remote-verified. CI Client builds41942402171 fails one Android
invitation UI assertion; Linux/Windows/Windows compatibility pass. phase0 41942402154 fails
fixture/stack setup. No full-CI green or release claim. Public113/catalog7 signature and full
APK hash independently verified; owner118/public/desktops unchanged. Next: authenticated
renewal without this outage, retained DNS/WebSocket diagnosis and both-node physical gates.

Previous118 delivery checkpoint:
**5 November00:06UTC — Android118 owner delivery PASS; traffic gate FAIL, DNS7/8 pass.**
This checkpoint packages234af08's finite signaling-read classes as a new immutable
version118, without changing retries, timeouts, authorization, media wire or server code.
First sourcea03bdec/run41931735646 fails at release contracts, before an ARM64 APK.
Local reproduction identifies stale117/version and diagnostic-file hash expectations;
strict118 pins and Android-only CI selection for that contract are corrected, not bypassed.
Source13e0b37 is pushed/remote-verified. Client builds41933207129 attempt1 and readiness
wire contract pass; phase0/Linux-control fail separately, so no whole-CI green claim.
Downloaded ARM64/source/native/ABI/16K,839 JVM cases, API27/API35 and8 UI samples pass;
the fixed-height CPU-row capture retains its identical117 crop, not a new UI regression.
Synthetic API27 Java-storage117→118 retention passes with disposable keys. Production
Android/carrier/messenger/vector sources are identical between fixturea03bdec and13e0b37.
Existing-key signed118 SHA256b7b0be92 is installed in place with exact byte readback,
same UID/first-install and consented Support ID verification; no uninstall/data reset.
Current USB support is authorized; one normal Connect reaches NL2/native2. Exact-session
server attribution and current118 readiness pass. The20-minute gate stops after26.081s:
7/8 wire DNS pass, one UDP_PAIRED case times out at8011ms; both Android HTTPS cases pass.
No egress round or long-duration PASS. The local harness reports KeyError on that error
record's absent result field, not an app exception; failure is retained, not retried away.
00:06:49 readback retains the same connected session, Support ID and no probe; no
signaling/ICE failure is observed.13 protocol errors remain visible (unknown_stream9,
dns_unmatched4), not attributed as root cause. Public113/catalog7/desktops are unchanged.
Both NL gateways retain common70e6c0fc; no server mutation.117's failed sustained
observation is not retroactively fixed, and118 remains diagnosis rather than a proven fix.
[118 qualification, delivery and remaining gates](releases/2026-11-05-android118-signaling-diagnostics.md).

Previous source-only diagnostic checkpoint:
**4 November23:00UTC — Android117 sustained observation FAIL; typed signaling diagnostics SOURCE ONLY.**
The selected20-minute NL2 observation stops after91.621s, with one successful ordinary-
UID DNS/HTTPS/egress round. First phone failure22:50:46.330UTC is WEBSOCKET READ_ERROR /
SIGNAL_READ, not a preceding ICE failure; gateway reliable expiry and cleanup follow.
Automatic recovery reaches CONNECTED after35.694s without an operator reconnect.
No packet loss, radio change or server mutation was injected. Nearby system network
transitions are correlation only;117 cannot distinguish reset, JSON type/read-limit or
other read errors, and does not identify the failed WebSocket's underlay. Root cause OPEN.
Additive finite error classes now pass native/default-production race and Android JVM
projection/recovery checks; legacy reasons, retry/auth/deadlines and fail-closed behavior
are unchanged. This is diagnostic source, not a stability fix or a new installed build.
Optional owner-diagnostic-tag compilation still fails on pre-existing missing FirstClose;
baseline reproduces it. Friends provenance guard rejects the dirty tree as designed;
no release gate is bypassed. Full qualification/publication remains OPEN.
Read-only23:00UTC checks confirm recovered117/native2/NONE on NL2, retained Support ID,
probe absent, both existing gateway PIDs/NRestarts0 and identical70e6c0fc unchanged.
Owner117/public113/catalog7/desktops unchanged. Next is exact-source qualification of
the additional diagnosis and a controlled repeat, not public rollout or another PLAN task.
[Failed soak, source checks and remaining gates](releases/2026-11-04-mesh-protected-ice-route.md#failed-sustained-observation-and-additive-signaling-diagnosis).

Earlier ordinary-traffic checkpoint (not sustained acceptance):
**4 November22:43UTC — Android117 both-NL traffic/cleanup/reconnect PASS, sustained stability OPEN.**
Read-only Android system history places cellular NETWORK_DISCONNECTED at21:05:48.860UTC,
coincident with116's ACK loss; VPN/Wi-Fi remains present. The old selected candidate's
interface was not recorded, so this is correlated evidence, not complete attribution.
Reproduced code defect: Pion gathers all IPv4 interfaces, including non-default paths,
although socket protection does not select one interface. New protected UDP route lookup
sends no data and restricts host/STUN candidates to that source address; denied/closed/
cancelled protection fails closed. No timeout, retries, auth, wire or server change.
Source5a0f6e0 pushed/remote-verified; exact Client builds41917441995 attempt1 passes.
Downloaded ARM64/source/ABI/16K/licenses, API27/API35,833 JVM cases and8 UI images pass.
Unsigned117 APK07d88bef is50,262,297 bytes. Separate phase0/Linux-control fixture jobs
fail; no whole-CI PASS. Both live nodes still have equal70e6c0fc/NRestarts0 at readback;
current PIDs1293513/1184264 differ from the earlier delivery, not an uptime proof.
Disposable API27 Java-storage116→117 retention passes without product key/phone mutation
by that fixture.
Existing-key signed117 APK a2f63787 is installed over116 with exact byte readback,
same UID/first-install and Support ID, no uninstall/data clear/reenrollment. Renewed
app consent works. Exact117 readiness binds each of two sessions to NL1. Both pass
ordinary-UID64/64 UDP,8 wire DNS cases,2 Android hostname HTTPS and2 exact-egress checks
without session changes. First session retains sampled continuity for5m56s; normal
Disconnect yields gateway cleanup in1.024s, followed by one successful normal reconnect.
NL1 PID1293513/NRestarts0 unchanged; its temporary probes removed.
Nonzero retry/expected late-stream counters are retained, not hidden as zero errors.
Owner-selected NL2 now also passes two ordinary-UID64/64 UDP/DNS/HTTPS/exact-egress
runs,10m14s sampled first-session continuity and normal cleanup1.050s/reconnect.
Exact authenticated session appears on NL2 only; PID1184264/NRestarts0 unchanged.
Last-global-readiness attribution was a local test-helper error: NL2 prewarms both nodes.
Two pre-probe guard failures retained; corrected validation uses exact session/egress
and separately verified current owner/node READY receipts, not the last global fetch.
No application/source/policy change for this harness correction. Probes removed;
owner left CONNECTED on NL2 with the same reconnected session, Support ID retained.
Owner117, public113/catalog7, identical NL70e6c0fc; desktop versions unchanged.
Next stays within this incident: authorized/restorable unrelated-network-loss,
controlled slow/lossy-link and longer stability checks. Both-node ordinary physical
traffic/cleanup/reconnect is complete; no consent/input or network-control bypass.
No public117 rollout or blanket low-speed/long-duration stability PASS.
[Evidence, tests and remaining gates](releases/2026-11-04-mesh-protected-ice-route.md).

Earlier delivery checkpoint:
**4 November21:07UTC — identical MESH/owner116 delivered; physical traffic FAIL.**
Guarded NL2→NL1 delivery completes with the same70e6c0fc executable, independently
verified through running processes: NL1 PID1219052, NL2 PID1150135, zero restarts.
Fresh seeds/canonical contracts pass; node identity/profile bytes and ordinary AWG/TCP/RU
HTTP processes unchanged. Common writer evaluates NOOP and both timers resume; boot
state remains disabled. Node-specific rollback binaries/custody retained.
Sourcea597d2a and qualification880fcb3 pushed/verified. Reproducible builds, production-tag
race,113/115/116 mixed native peers, six paced links and isolated root gates pass;
inherited fixture failures retained. Android116 CI41905046530 attempt1/API27/API35,
downloaded artifact digests, source/ABI/16K/licenses,833 JVM cases and8 reviewed UI
images pass. Existing-key signed APK3ee68c62 is installed115→116 with exact byte
readback, same UID/first-install and no data clear/reenrollment; separate synthetic
API27 storage upgrade passes. Fresh app consent works. First116/NL1 connection is
observed21:05UTC, but64-flow burst returns46 replies and crosses a native session.
Both ends hit pending-DATA RELIABLE_FRAME_TIMEOUT after~20s without ACK progress;
client ICE/peer disconnection precedes it. Normal automatic recovery succeeds in26.292s
after cleanup, same outer connection/gateway PID; this does not make traffic PASS.
Normal disconnect confirmed21:07:51UTC, capture closed, temporary probe absent.
HTTPS readback confirms public113/catalog7 unchanged; desktops unchanged.
Next within this task: isolate/reproduce the ICE/underlay ACK loss before changing
transport behavior, then paired traffic/cleanup/egress on both nodes. Detailed DNS/HTTPS
and NL2 physical checks NOT_RUN. Original media loss remains open; new-session three
unknown_stream counters are retained, not attributed as its cause. No public rollout
or full stability PASS, no retry/deadline/auth weakening.
[Exact delivery, checks and rollback](releases/2026-11-04-unified-mesh-stability.md).

Earlier source checkpoint:
**4 November — idle ACK cleanup source PASS; physical MESH stability still OPEN.**
Local blackhole tests reproduce a dead-idle session retaining Family/broker ownership
on main and both qualified gateway predecessors. Source now expires missing ACKs in an
empty send window using existing20s MaxAge; live quiet ACKs preserve the session.
Replacement waits for real cleanup; no owner eviction, retry increase or wire change.
Six red regressions each become green on main; full five-package race272 PASS/22 optional
skips, repeated targeted180/39/63 PASS, Python45 and JVM419+414/lint PASS. Original
physical media loss and later device_busy attribution are not solved by this result.
No phone/server/signing/version/publication changes. Last owner115 state is OFF at19:39;
public113/catalog7 unchanged. Next only when selected: distinct gateway/exact Android
qualification, then consented paired quiet/loss/reconnect/traffic evidence. No unrelated task.
[Source correction, retained failures and delivery gates](releases/2026-11-04-mesh-idle-ack-cleanup.md).

Earlier physical checkpoint:
**4 November19:39UTC — owner115 manual cleanup PASS; post-reconnect traffic FAIL.**
First NL1 session passes64 distinct UDP flows, DNS/HTTPS and verified egress. Manual
disconnect releases the exact server session in about0.99s before reconnect, with the
same gateway process; new authenticated connection is observed after29.43s. Subsequent
burst returns47/64 across a native-session change, so traffic/stability acceptance fails.
Paired first failures: gateway RELIABLE_RETRY_EXHAUSTED after9.514s ACK/progress stall;
client RELIABLE_FRAME_TIMEOUT after~20s, preceded by subscriber disconnection. Further
automatic recovery ends HELLO_RECEIVE/CLOSED_PIPE; a device_busy bootstrap is retained
without complete ownership attribution. Normal disconnect confirms capture closed;
temporary probe removed. Owner115 is DISCONNECTED. Public113/catalog7 unchanged.
No retry/deadline weakening, new APK or server mutation in this check. Next, only when
selected: reproduce the media/ACK stall and recovery ownership before another correction.
[Paired evidence and exact acceptance boundary](releases/2026-11-04-android115-mesh-cleanup.md#physical115-paired-acceptance--manual-cleanup-pass-traffic-fail).

Earlier installation checkpoint:
**4 November19:21UTC — Android115 signed and installed in place; physical checks OPEN.**
Existing product signer and unchanged payload verified; installed APK bytes match
`ee97f88e5d4d98c00cbee9283b334dbecb8ac1efc1431b795868596114ade061`.
114→115 preserves UID/first-install without uninstall, data clear or reenrollment.
App USB consent renewed and verified19:22UTC; initial state DISCONNECTED/capture closed.
Paired MESH cleanup/reconnect/DNS/HTTPS is now in progress, not accepted. Public113/catalog7
and desktop releases unchanged. [Signed delivery and remaining gates](releases/2026-11-04-android115-mesh-cleanup.md#owner115-offline-signing-and-in-place-delivery--1921utc).

Earlier qualification checkpoint:
**4 November — Android115 qualified; existing-key signing awaits local vault unlock.**
Exact-source CI41880315713 attempt2/API27/API35, downloaded artifact hashes, provenance,
ABI/16K/licenses,831 JVM cases and reviewed RU/EN picker screens pass. Separate disposable
API27 Java-storage114→115 recovery passes; it is not product-signed ARM64 traffic acceptance.
Both gateway runtimes remain unchanged/active at18:37UTC; common writer timers active.
Owner still114, public/invitation/updater113/catalog7 unchanged. No115 APK is signed or
installed at this checkpoint. App USB support is disabled; do not bypass it. Remaining:
local protected signing, in-place install/readback, renewed consent and paired reconnect/
DNS/HTTPS. [Exact qualification and caveats](releases/2026-11-04-android115-mesh-cleanup.md#android115-hosted-and-local-artifact-qualification).

Earlier runtime checkpoint:
**4 November18:07UTC — both gateway cleanup runtimes delivered; Android115 pending CI.**
NL1/NL2 run their independently qualified8769eadf/5bcb32ea binaries with new seeds,
NRestarts0 and unchanged boot-disabled state. Profile bytes, ordinary AWG/TCP PIDs,
RU HTTP and RU config are unchanged. Common writer evaluation NOOP; both timers resumed.
Rollback not used. Normal-TLS public113/catalog7 readback is byte-identical. Owner114
remains installed;115 is not qualified/signed/installed. Next selected gate: successful
Android115 attempt2/artifact/signing/install, then consented physical cleanup/reconnect.
[Exact runtime receipts and rollback](releases/2026-11-04-android115-mesh-cleanup.md#gateway-delivery-and-independent-readback--1807utc).

Earlier source/qualification checkpoints:
**4 November — owner selects Android115 + gateway cleanup qualification/delivery.**
Candidate115 source includes f66b533; exact CI/artifact/signing, canonical gateway
projection/runtime and physical gates are pending, not PASS. Owner114 and public/
invitation/updater113/catalog7 unchanged; no server or phone mutation at this checkpoint.
[Current delivery and rollback gates](releases/2026-11-04-android115-mesh-cleanup.md).
Read-only fleet inventory preserves distinct primary/secondary binary baselines;
the narrow three-file canonical projection passes34 source checks. Builds, runtime
delivery and physical acceptance remain pending; no generic-main gateway replacement.
Test-fixture compatibility correction passes35 checks; retain the earlier compile
failure and qualify fresh committed outputs before delivery.
Both gateway baselines reproduce exactly; each cleanup candidate reproduces twice and
passes5 lifecycle/auth race repetitions. An unchanged secondary broker timing failure
is reproduced on its predecessor and retained. Android115 CI attempt1 fails before
instrumentation; one same-source retry is pending. Nothing installed/signed yet.

**4 November — selected MESH startup/cleanup source correction DONE; delivery OPEN.**
One controlled114 reconnect fails at SEED_ADMISSION/DEADLINE. Exact old-session NL1
readback shows cleanup about10.1s after Disconnect, after reliable exhaustion rather
than prompt RESET; a separate unidentified bootstrap holds challenge until120s.
No service restart or policy mutation is issued. Last phone readback after the failed
bounded check is DISCONNECTED/capture closed, superseding the17:00 connected state.
Local regressions reproduce three lifecycle defects: parent cancellation kills the
client carrier before bounded RESET; a disconnected authenticated waiter retains its
exchange; bootstrap reader teardown independently closes the RESET route too early.
Source fixes preserve active ownership, wire format, admission/security deadlines and
retry limits. The physical logs do not prove every earlier failure has these causes.
New regressions pass10 race repetitions; relevant race results, retained red cases and
two baseline test failures are in the receipt. Full suite is not PASS. No new version,
APK installation, gateway deployment or public publication:
owner114, public/invitation/updater113/catalog7, desktops unchanged. Next delivery gate,
only when selected: exact-source native/gateway qualification, immutable client update
and guarded server delivery, then paired cleanup/reconnect and DNS/HTTPS acceptance.
[Current source correction, checks and rollback](releases/2026-11-04-mesh-startup-cleanup.md).

Earlier bounded acceptance (not current phone state):
**4 November17:00UTC — Android114 owner DNS/HTTPS acceptance PASS; MESH stability OPEN.**
Renewed app USB consent works. Ordinary-UID64 distinct UDP flows return64 valid replies;
all8 A/AAAA/TCP/paired cases and both Android hostname HTTPS checks pass. Hostname and
IPv4-literal HTTPS200 confirm the exact readiness-verified Netherlands/NL1 egress, not NL2.
One native session throughout;17:00:53 CONNECTED/native2/NONE, temporary probe removed.
First burst test is retained as invalid for the64-flow gate: Android reused one closed
port, so only63 queries were sent; corrected test-only socket retention passes64/64.
Two earlier starts fail at HELLO_RECEIVE (~120s). Time-correlated NL1 challenge failures
and a service stop/start are evidence, not a proven per-device root cause. A third start
after the observed generation change succeeds; no server mutation is issued by this check.
Next only when selected: paired bootstrap ownership/cleanup and stable reconnect diagnosis;
do not equate this DNS gate with sustained or low-speed stability. Exact source3d3bf26/CI,
offline signing, installed APK readback and retained-state gates remain accepted. Owner114,
public/invitation/updater113/catalog7 unchanged; no public publication or full phase0 PASS.
[Exact114 gates and rollback](releases/2026-11-04-android114-dns.md).

Retained source-only checkpoint, superseded by114 delivery above:
**4 November — Android113 MESH DNS source fix; live incident still OPEN.** Renewed app
consent works; unchanged113 is CONNECTED on Wi-Fi. Ordinary-UID wire tests isolate intermittent
UDP DNS loss: A times out while AAAA/TCP A work; Android hostname results remain inconsistent.
The pinned packet engine deterministically drops query17 after16 completed requests because
idle UDP flows retain all16 slots for10s. New Android datagram dispatch releases capacity
per completed query, keeping16 in-flight operations, DNS wire semantics and IPv6 containment.
Source cf9d576 pushed/remote-verified. Pinned packet/race regression including64 sequential
flows and paired requests, focused carrier/44 Python checks and local ARM64/16K build PASS.
Predecessor Client builds41857785568 was cancelled by114; not release acceptance.
This is source-only, not a phone fix or stability PASS: NL2 frame exhaustion and earlier
mixed-network startup failure are separate open problems. Public/invitation/owner113/catalog7
unchanged; no APK signing/install, server restart or policy change. Temporary probe removed.
15:28UTC phone remains CONNECTED on the same native session as the wire probe; no post-fix
phone acceptance is possible from this still-old binary.
[Evidence, limitations and next gate](releases/2026-11-04-android113-mesh-reconnect.md).
<!-- /Android113 MESH incident 20261104 -->

<!-- Android113 unified picker 20261104 -->
**4 November — Android113 hybrid picker published; owner112→113 installed in place.**
One Russia/Netherlands/Netherlands2 list in Auto/AWG/TCP/MESH; correct per-node load,
green squares below85%, orange from85%, selected-row tint/checkmark and responsive layout.
Russia/MESH remains visible but explicitly unavailable; no hidden country fallback.
Exact source d2882cd/CI41833086774 attempt2 PASS; attempt1 failed before instrumentation
and remains evidence. JVM418+413, local Python22 and release metadata54 PASS/0 skips;
API27/API35 required runtime cases execute; existing optional skips are recorded separately.
Downloaded native/source/licenses/16K checks and offline existing-key signing PASS.
Public APK/invitation113/catalog7 (optional/minimum1), ARM64/minSDK27; owner signed112→113
retains UID/first-install/selected node and mode, dashboard/live load visible. Installed APK
matches50,273,696 bytes/SHA2566078d061…4edc094. Synthetic upgrade retains identity/journal/outbox;
physical key readback NOT_RUN. Full HTTPS APK/source/catalog/CSP readback PASS; old111 retained.
One nginx reload, no backend restart; protected rows, gateway catalog and desktop releases
unchanged. Owner VPN is OFF after update: manual reconnect required, Android input denied;
no permission bypass. Sustained MESH stability, renewal race and Huawei113 checks remain open.
[Exact hashes, evidence and rollback](releases/2026-11-04-android113-server-picker.md).
<!-- /Android113 unified picker 20261104 -->

**4 November12:21UTC — requested RU disk cleanup complete:** archived host journals
older than14 days removed; ~2.10GiB freed, disk77%→70%, available6.5→8.6GiB.
AWG/TCP/HTTP/host worker active with unchanged PIDs; no restart or version change.
[Scope and irreversible deletion receipt](releases/2026-11-04-ru-disk-cleanup.md).

**4 November12:15UTC — VPN load refresh:** AWG/TCP active on all three nodes;
CPU RU12–31%, AMS1 10–16%, AMS2 7–11% in short samples. Recent AWG peers1/5/1;
AMS1 xray TCP sockets11 then9, not unique users. No changes or end-to-end acceptance.
[Read-only measurements](releases/2026-11-04-vpn-health.md#1215utc-refresh).

**4 November09:10UTC — read-only VPN check:** all three AWG/TCP nodes active;
eight recent peer handshakes, not unique users. RU TLS renewal timed out, but external
TLS currently validates; legacy Docker worker unhealthy, host worker active.
No repair/deployment or end-to-end acceptance. [Snapshot](releases/2026-11-04-vpn-health.md).

**Export26 primary journal correlation — stale bootstrap cache hypothesis strengthened.**
AMS1 stopped20:00:41UTC, started20:01:30, seed ready20:01:32. Client20:07 uses a
pre-restart valid cache and times out at SEED_ADMISSION; no Family-open/auth record
in that window. Packet receipt/old-room identity not proven. No changes by this check.
[Evidence](releases/2026-11-03-krasnodar-diagnostics.md#export26-primary-journal).

<!-- MESH2 canonical installation 20261103 -->
**4 November11:49UTC — owner112 MESH2 traffic proven; sustained stability gate NOT PASSED.**
MESH2 node-scoped HTTPe2ed4ca6/additive migration remain installed; existing accounts,
keys/grants/assignments are preserved. Historical service readback08:56 verifies both MESH
nodes active/boot-disabled, accepted AMS2 binary566cbc96, common writer COMMITTED with
active timers. Later guarded recovery is recorded below; no admission-policy change.
Android source2b7d672 is pushed/remote-verified: selected MESH2 now refreshes its own
readiness scope while retaining primary Auto/chat prewarm.62 Python and414+409 JVM
PASS/0 skips; lint0 errors/56 existing warnings; exact API27/API35 UI4/4 each PASS.
Exact synthetic API27 CI-signed111→112 upgrade retains UID/identity/journal/outbox;
per-node storage/restart/refusal checks PASS. Not handset/ARM64/product READY evidence.
CI41806139859 failed before APK construction in the framing healed-gap test; older
41802908693 is cancelled/superseded. Local5/12 reproduction identifies the test endpoint's
missing idle RTP expiry (production already has it). Test-only correction keeps all
loss/negative checks and retry/time bounds:12 full framing repetitions PASS, exact
14-package race selection686 PASS/48 existing optional skips, one package without tests.
Correctionbe75101 is pushed/remote-verified. Exact CI41808770801 succeeds on Android,
Linux, Windows and Windows compatibility; failed/cancelled runs remain evidence.
Four downloaded artifact ZIPs match GitHub SHA256 and source/run. Unsigned ARM64
beta112/code112 (minSDK27/target35), all12 native libraries/source manifests/licenses,
ELF/ZIP16K alignment and no diagnostic provisioning entrypoint PASS. APK50,251,561bytes,
SHA2562fe1fd25…1bd95e; not a signed/public installer. Exact JVM414+409 PASS/0 skips;
API35 debug/Friends28/19 PASS (25/4 skips), API27 debug/Friends27/18 PASS (26/5 skips).
Picker/language/legacy audio execute; existing opt-in/variant/API skips are retained,
not counted as acceptance. CI screenshots reviewed for both APIs; synthetic CPU data
and distinct Amsterdam rows render, Android8.1 offers Codec2 rather than unsupported Opus.
Operator ACK reader now accepts an explicit node, private device-reference file and
exact reported version code under the existing all-activated policy. Legacy sole-owner
behavior and revocation/expiry/node-binding checks remain; no identity inference or
ACK generation.125 selected Python PASS/0 skips/one separate historical pipeline
deselected, including isolated packaged entrypoint and byte-unchanged DB checks.
At10:24 read-only inventory confirms all-activated: primary14 challenges/fetches/ACKs,
6 READY/8 native rejection; versions111×5/60×8/109×1 are separate aggregates, not a
failure attribution. Secondary had0 requests/ACKs at that historical readback.
At10:45 the exact accepted ARM64 artifact is signed offline with the existing production
key:50,273,640bytes, SHA2564791d811…74776; signature/payload/16K checks PASS. At10:50
ADB installs112 over111 on the authorized Android12/API31 ARM64 phone without uninstall
or data clear. UID, first-install time and subsequently observed support identity match.
This is a controlled owner installation, not public rollout or full stored-data acceptance.
After the user re-enables app USB consent and selects MESH2, normal connection fails at
readiness CHALLENGE/HTTPS_UNDERLAY with HTTP502, before native readiness/Family traffic.
Independent normal-TLS HTTPS probes reproduced502. This failed attempt is not product
PASS. That failed attempt's cleanup readback is DISCONNECTED/VPN capture closed.
Temporary read-only UI helper is removed; MIUI's denied ADB taps were not bypassed.
RU inspection identifies a failed pre-preparation renewal: STALE_NODE_STATE, all three
roles acquired, no commit or candidate artifacts; only the database observation changed.
HTTP is stopped by that transaction, not an APK/native MESH failure. A bounded explicit
unprepared-reconciliation tool passes193 focused checks (one unchanged optional native
toolchain check skipped), then17 reconciliation/entrypoint checks PASS/0 skips.
Corrected exact tool passes live dry run. Guarded metadata reconciliation and the pinned
controller recover the failed operation to ABORTED with the product DB unchanged;
ordinary RU AWG/TCP state/PIDs unchanged. Normal three-node renewal reaches COMMITTED
at11:29:40, no first cause; both timers active. Fresh readback: HTTP active, both MESH
nodes active/boot-disabled. Public catalog111/6 hash and TLS rechecked unchanged11:34.
The first wrapper's import error and recovery CLI's expected75/ABORTED are retained;
neither reconciliation nor recovery was blindly repeated. No database/profile rollback.
Normal scheduled acquisition/quiesce race still needs a root fix, not repeated manual
rebasing. The user's subsequent normal MESH/Amsterdam2 connection succeeds. Read-only
known-device receipts independently confirm node2 ACK_RECEIVED/READY/usable/version112;
primary prewarm also has its own READY and must not be mistaken for the selected exit.
An ordinary-UID probe confirms active VPN, DNS, normal-TLS HTTPS200 and Amsterdam2 egress.
The first probe's UnknownHostException remains a failed sample; its cause is not established.
Controlled disconnect closes VPN capture; reconnect reaches CONNECTED/READY in35.7s and
repeats the full DNS/HTTPS/egress PASS. Temporary probe removed. A subsequent snapshot is
RESTORING/IO_CLOSED/read_error; the same-session gateway trace has RELIABLE_FRAME_TIMEOUT
and cleanup, without a process restart. Automatic recovery establishes Family TLS again
and returns CONNECTED/READY, but a follow-up DNS succeeds while HTTPS fails with IOException.
Final UI state is CONNECTED, not proof of healthy traffic. Root cause is not yet established.
Paired diagnosis, full negative/server-cleanup/low-speed acceptance, acquisition-race correction and qualified
boot activation remain OPEN; this is not a blanket stability or public-rollout PASS.
Public111/catalog6, invitation and Windows/Linux
distribution are unchanged by this task; no112 public APK/catalog/tag publication.
[Evidence, exact CI/artifact acceptance and rollback](releases/2026-11-04-mesh2-android112.md).
<!-- /MESH2 canonical installation 20261103 -->

**3 November export24 server correlation — PARTIAL, cause still OPEN.** Second API36
device matched privately on RU; device/invitation not revoked, no stored online snapshot.
Client18:29–18:34UTC fails before MESH; HTTP unit current activation18:35:46UTC is
later, not proof of outage overlap. SSH follow-up timeouts block historical journal/
request correlation. No production changes. [Readback](releases/2026-11-03-krasnodar-diagnostics.md#export24-server-correlation).

**Earlier preparation checkpoint —3 November18:47UTC (superseded by live state above).**
The live gateway is the accepted canonical/P1 four-member source capsule, not generic main.
The narrow slow-link projection preserves its admission, chat, identity and canonical-profile
code, and retains performance instrumentation with the actual adaptive send window.
Baseline rebuild matches the installed binary; two candidate builds match.20 Python checks
and production-tag native race677 test/subtest PASS/49 optional skips. Broader runs exposed
pre-existing slot-release timing failures and untagged diagnostic-test assumptions, reproduced
on the unchanged baseline; these are not silently waived or reported as all-green.
A fresh, distinct AMS2 identity/delegation is retained privately and signed offline using the
existing control root. AMS2 Python3.12.3/pinned dependencies are staged separately, not active;
AWG/TCP PIDs/restart counts unchanged,0 units created/started. No gateway binary/service,
controller, selector, Android version or catalog switched. Next: exact committed projection
readback, permanent canonical AMS2 provisioning and coordinated writer/live acceptance;
then the immutable Android update. [Evidence](releases/2026-11-03-second-nl-mesh.md#production-gateway-projection-and-ams2-prerequisites).

**19:02UTC follow-up:** exacteb0b5e6 source pushed/remote-verified and reproduced twice;
gateway/renewal artifacts staged on AMS2 with successful native/Python CLI checks, not active.
All four Family TLS pairings with public111 and all four real Pion VP8 pairings PASS;
six paced/asymmetric256/64,512/128,1000/250kbit cases PASS under race detection.
The pinned snapshot launcher now supports explicit Python3.12 for AMS2; default3.14 and
its existing pins remain unchanged.123 selected Python checks PASS;265 isolated-root
Python3.12 profile/snapshot/fleet-recovery cases PASS, plus5 package checks (2 repeated).
Actual AMS2 non-root runtime/pin probes PASS; implicit downgrade rejected. Canonical
profile/forced-route installation, writer cutover and live provider acceptance remain;
no MESH2 service, selector or Android release activated.
Sourceae2737f pushed/remote-verified. Its two exact snapshot packages are identical;
AMS2 verifies their hash, CLI and argument-override rejection. The bootstrap unit is
still absent/inactive; ordinary AWG/TCP remain active with0 restarts.

**3 November Krasnodar supplied trace — two beta111 retry-exhaustion closures confirmed.**
Current Wi-Fi history shows successful MESH sessions followed by RELIABLE_RETRY_EXHAUSTED
at17:16:44/17:19:34UTC, eight retries around9.4s with fresh ACKs; TLS failures follow.
Recovery then hits readiness/bootstrap failures. This supports the selected slow-link
retry defect, not provider attribution or a deployed fix. [Analysis](releases/2026-11-03-krasnodar-diagnostics.md).

**3 November MESH2 production → Android update — current owner-selected order.**
Owner now explicitly requests enabling the second server, then delivering the update.
This supersedes the slow-link-first pause below; include the already checked slow-link
and Android picker changes in that delivery. Read-only RU/AMS2 audit confirms the
canonical renewal writer still targets only AMS1 and AMS2 has no permanent MESH runtime.
The earlier source slice added two pinned, independently validated gateway snapshots and node-scoped
directory synchronization under the existing RU maintenance lock. A failed secondary
cannot overwrite or stop primary directory distribution. Shared CA/CRL, distinct signed
identities, certificate identity/role/revocation, directory freshness/conflict and
source/package boundaries are checked; that earlier slice was read-only/directory-only.
Final maintenance/package/snapshot selection168 PASS,0 skips, including the accepted-source
native compatibility check and gateway certificate revision-floor regressions.
Source checkpointc902e79 and revision-floor correction0775711 pushed/remote-verified;
no deployment. Exact142ee46 Android job126044369850 in CI41672473840 is now PASS,
including API35/API27 and unsigned ARM64 packaging. Downloaded candidate APK/native
source/tree/hash, minSDK27/target35, production tags and all12 library16K alignments PASS.
This is an unsigned111-metadata candidate, not a new release or permission to replace111.
Overall workflow fails on the separate Linux GTK job; release job skipped.
That CI/read-only checkpoint made no production writes/restarts, token transmission,
version/catalog or invitation changes.
Follow-up source now implements one coordinated RU–AMS1–AMS2 leaf/shared-CRL transaction:
explicit pinned membership, separate gateway leaves/keys, three matching commit receipts,
per-node fresh directories before RU resume, rollback/roll-forward and durable fencing.
Pair-only controllers reject opted-in fleet nodes; the old pair mode remains supported.
Checkpoint7d3fac7 pushed/remote-verified. Follow-up also implements offline planned
authority renewal for both signed gateway delegations in that same transaction, with
unchanged issuer/gateway keys, independent sequences, explicit outage approval and shared
CA readback. Explicit append-only registry-overlay recovery now checks both gateways.
Current validation:358 user-space/native/package checks plus one independent-sequence/
approval test PASS;326 isolated root checks PASS, including90 repeated fleet cases.
Sourcee96334d pushed/remote-verified; two exact committed-source renewal packages are
byte-identical and12 canonical root/profile-source checks PASS against that package.
Follow-up implements whole-fleet recovery after authority expiry: one offline-signed
schema4 request binds both historical snapshots, three current node states, shared
checkpoint and distinct gateway successors. Explicit outage approval and explicit
roll-forward remain mandatory; expired approval cannot resume a partial publication.
Final recovery selection60 PASS; the other359 user-space/native/package checks PASS.
Isolated root selection387 PASS, including151 repeated fleet cases:655 distinct cases,
0 skips across the final selections; no production keys/data enter the root container.
Revoked clients/CRL entries, independent delegation sequences, keys and admissions remain
unchanged. Runtime CLI/offline FD signer, nineteen interruption points, secondary RPC
failure/reconnection and malformed/stale approval rejection are covered.
Sourcefcb3116 pushed/remote-verified. Exact-source archives are byte-identical;12 canonical
root/package checks PASS. The package is staged separately on RU/AMS1, not active;
new source validates both canonical installations. RU read-only evaluation returns NOOP
with0 operational writes/restarts; active node/controller configs unchanged, timers/API active.
Remaining: coordinated writer activation with fresh secondary configuration,
permanent AMS2 runtime and live acceptance, then selector and immutable Android>111/catalog>6.
[Current integration and rollout boundary](releases/2026-11-03-second-nl-mesh.md).

**3 November15:59UTC — refreshed read-only health.** Registry60/56 non-revoked/4 revoked;
recent180s AWG peers RU0/AMS1 6/AMS2 1. RU sampled CPU37–71%, follow-up13–54%,
disk78%; legacy Docker worker still unhealthy, host worker active. No deployment,
repair or client acceptance. [Updated snapshot](releases/2026-11-03-vpn-health.md#1559utc-refresh).

**3 November MESH-SLOW-LINK-1 — SOURCE CHECKED, pending combined MESH2 rollout.**
Owner reported repeated MESH disconnects at low speed and initially selected connection
quality before MESH2; the latest order above supersedes that pause. Reproduced premature closure on transient ICE and fixed1s retries
exhausting at9s. Candidate preserves established media through recoverable ICE loss,
uses bounded RTT/backoff and gradual send-window admission; Android recovers correlated
DATA-age/terminal peer failures. Auth/revocation, protocol rejection,20s DATA-age and
fail-closed routing remain enforced. Same serialized256/512/1000kbit/s,600ms RTT model:
baseline fails12/12; candidate completes12/12 byte-exactly, including loss and8/32 windows.
Real local Pion VP8 survives two temporary packet outages and terminates persistent loss
(accelerated ICE timers); not a Telemost/handset claim. Dependency-selected native race
gate669 test/subtest PASS,45 explicit optional skips; Android411+406 JVM PASS,
lint0 errors/56 warnings;66 focused Python PASS. Pinned ARM64 and Linux gateway builds
from55e872c PASS, including16K Android alignment; neither is installed. CI exposed
the prior node-scope integration's omitted standalone JVM sources and stale ACK source
assertion; corrected without removing checks. Standalone JVM187 and wire Python119 PASS.
Exact55e872c Android CI stopped at JVM compilation (API27/API35 NOT_REACHED); unrelated
Linux interaction and phase0 fixture/stack failures remain recorded, not waived.
Follow-uped54f33 is pushed/remote-verified; Readiness wire41668105208 PASS. Android
CI41668105524 then reached the source-reference guard, which still pinned pre-change
gateway/readiness/recovery handlers. Reviewed exact new handler hashes are now pinned;
260 diagnostic/readiness/release contract tests PASS (2 unrelated Windows deselections).
Wall-clock bidirectional qualification exposed a remaining256/64kbit/s failure with
the first eight-block startup allowance. Reducing initial admission to four blocks
passes all six256/512/1000kbit/s cases with quarter-rate return path,600ms RTT and
initial DATA loss, retaining20s age/eight-retry limits.256KiB in each direction is
byte-exact. Beta111-source/current combinations pass both Family TLS and actual local
Pion VP8; these are local separate-layer checks, not handset/provider acceptance.
Final dependency-selected native race672 test/subtest PASS/48 explicit optional skips.
Final source142ee46 is pushed/remote-verified. Fresh ARM64 and Linux gateway builds
PASS; manifest source/tree/hash and16K Android alignment verified. They are not installed.
Exact Client builds41672473840 Android job is now PASS with downloaded artifact checks
recorded above; live gateway qualification remains pending. phase0 still fails before tests in
release-fixture provisioning/failover-stack construction; no gate is waived.
No server/APK deployment or version change. Remaining: exact new-version release CI,
deployed-peer/live shaped-link
acceptance, coordinated client/gateway rollout and immutable Android delivery.
Android111/catalog6, Windows0.2.16/catalog12, Linux public0.2.11/owner0.2.12~l03.2.13
remain unchanged. [Tests, limits and rollout](releases/2026-11-03-mesh-slow-link.md).

**3 November FLEET-BOOTSTRAP-2 — second-node MESH RESUMED; production gates remain open.**
Owner confirms the separately supplied token and asks to finish the integration.
Correction: AMS2 already passed real MESH/reboot rehearsal; its temporary runtime was
retired, not rejected as incapable. Separate publisher input remains in private custody.
Read-only AMS2 check: ordinary AWG/TCP active,0 restarts; permanent MESH service absent.
First integration slice now passes265 backend/HTTP/relay/native checks,2 optional
environment skips: bounded node-targeted readiness, signed distinct gateway binding,
shared identity/entitlement/CRL and node-bound challenge/import acknowledgements. Legacy
requests and primary storage remain compatible. This is SOURCE ONLY, not a working
production second MESH. Fresh permanent runtime, coordinated renewal/revocation/fencing,
and exact new Android delivery remain mandatory gates. Android source now isolates
encrypted readiness/receipt stores, in-flight refresh, denial and replay state per node;
the selected target reaches readiness and native connection setup without changing
the primary wire/storage contract.410 debug+405 Friends JVM and88 packaged/contract
Python tests PASS, lint0 errors/56 warnings; API27/API35 storage prepare/recover PASS.
UI27 passes4/4; UI35 first3/4 (chat-open timeout), then4/4 after force-stop; cause not
established and first failure retained. Only disposable CI APKs installed. The MESH
picker remains country-only until live acceptance; this is not production qualification.
No production writes/restarts, token transmission, new invitations or public artifacts.
Android111/catalog6, Windows0.2.16/catalog12 and Linux public0.2.11 are unchanged;
owner Linux stays0.2.12~l03.2.13. Do not expose an unqualified MESH2 choice.
[Current scope, tests and remaining gates](releases/2026-11-03-second-nl-mesh.md).

**3 November Android node picker — source/runtime checks PASS, NOT DISTRIBUTED.**
Owner defers the isolated Telegram symptom, then reports Android still shows the legacy
assigned-NL choice alongside Amsterdam1/2. The Linux-only correction had not reached
Android. Friends now shows Amsterdam1/Russia/Amsterdam2 for AWG/TCP and Netherlands/
Russia for Auto/MESH; the remembered manual node survives mode changes and recreation.
Initialization does not persist route changes or connect, and active-session routing is
retained.403 debug/398 Friends JVM tests,38 focused Python tests and API27/API35 UI4+4
PASS; lint0 errors/56 warnings. Only disposable CI-signed emulator APKs installed.
Public beta111/catalog6, other platform versions and server policy remain unchanged;
the installed111 is not repaired by this source push. New immutable Android delivery
and physical confirmation remain pending. Per-node telemetry is not changed here.
Telegram is DEFERRED_BY_OWNER, not fixed. Fleet production-canary preparation remains
the main queue's next candidate, not started during this UI correction.
Node2 MESH is an unfinished production integration, not a diagnosed hardware inability:
only AWG/TCP was admitted there; MESH readiness/directory/renewal still use first NL.
[Scope, tests and delivery boundary](releases/2026-11-03-android-node-picker.md).

**3 November13:15UTC — read-only service snapshot.** Registry60 devices/56 non-revoked/4
revoked; recent AWG handshakes3min RU0/AMS1 5/AMS2 1 (peers, not unique people).
AMS1 sampled TX16.008Mbps; no sampled CPU saturation. RU disk78%, legacy Docker
peer-worker unhealthy while host worker active. No changes/restarts/publication;
Android111/catalog6 and desktop versions unchanged. [Snapshot](releases/2026-11-03-vpn-health.md).

**3 November Telegram follow-up — apparently isolated handset issue, cause OPEN.**
Owner reports Telegram works for them and other users in the MESH discussion; only the
affected Huawei is reported failing. This weakens a general MESH incompatibility
hypothesis, but does not establish matched versions/nodes/networks or a device root cause.
Do not start a UDP extension or transport rewrite for this report. First establish the
failed operation and foreground/background behavior, then compare Telegram proxy/version,
active VPN path and Wi-Fi/mobile conditions. Huawei battery restrictions are only a
hypothesis for background-related failure, not a confirmed diagnosis. Preserve app data
and full-tunnel/fail-closed policy. Documentation-only clarification; no handset test,
runtime or server change. Public beta111/catalog6 and rollback paths remain unchanged.

**3 November field follow-up — update/operation reported recovered; Telegram issue OPEN.**
Owner reports «все заработало» after111, but relays that Telegram does not work with
the VPN. This is user-reported recovery, not independently verified handset/version,
identity/voice/MESH acceptance. Whether chats, media or calls fail, selected node/transport,
Telegram proxy and direct-without-VPN behavior are unknown. Read-only source review:
no Telegram-specific application exclusion; ordinary VPN captures both default routes.
MESH explicitly denies non-DNS UDP and IPv6, which is a conditional explanation only;
the reported transport is not established.111 did not alter normal VPN/native transport
source versus110. Next: identify failure scope and mode before any transport/server fix.
No new build, publication, production mutation or diagnostic user-data collection.

**3 November — Android111 PUBLISHED; affected Huawei recovery still OPEN.**
Exact source40e6c6c / Client builds41618639307 attempt2, API27/API35 runtime and
downloaded ARM64/native/UI gates PASS. Existing product signer retained. Signed111
APK50,265,448 bytes, SHA256 `32d5f4f1d050be83dc192ae632cc0603cb4150b3c00df3b594bc22cef9105607`;
minimum Android8.1/API27. The actual signed archive is accepted by the API27 package
parser. Public APK, optional signed Android catalog6 (`min_sdk:27`), both invitation
routes/CSP and corresponding audio source verified over HTTPS. Previous110 bytes
remain unchanged; Windows0.2.16/catalog12, Linux public0.2.11/owner internal.13 unchanged.
One nginx reload, zero backend restarts, invitations/paid mutations/phone actions0;
protected product rows and gateway catalog4 unchanged. Source/API compatibility and
delivery are complete, not real Huawei/ARM64/MESH or product-signed handset-upgrade
acceptance. Next evidence: install111 over the existing app without clearing data,
confirm retained identity and ordinary VPN/voice on the affected Huawei. No automatic
fleet successor or admission expansion. Earlier candidate checkpoints below are history.
[Release/readback/rollback](releases/2026-11-03-android-update-incident.md#beta111-publication-and-readback).

**3 November — beta111 platform/artifact qualification PASS; NOT RELEASED.**
Source40e6c6c is pushed and remote-verified. Client builds41618639307 attempt2 passed
both API35 and27 transport/control/Friends gates and final ARM64 packaging. Downloaded
artifact13225731676 SHA256/provenance/package111/minimum27/target35/ARM64,12 native
libraries,16K alignment and corresponding source/licenses PASS. Runtime matrix:
API35 46 PASS/27 explicit skips; API27 44 PASS/29 skips; zero failures. JVM400 debug/
395 Friends PASS; protected-storage process restart and visual review PASS on both.
Attempt1's API35 automatic-TCP IPv6 timeout is retained, not erased or bypassed;
unchanged-source attempt2 passes the complete gate. Root cause of that intermittent
failure is not established. This is emulator acceptance, not physical Huawei/MESH
or a product-signed old-to-new handset upgrade. Next: existing-key offline APK signing,
increasing signed Android catalog and immutable delivery/public readback. Public110/
sequence5 and desktop versions remain unchanged; no production mutation yet.
[Qualified candidate evidence](releases/2026-11-03-android-update-incident.md#beta111-exact-source-platform-and-artifact-acceptance).

**3 November continuation — beta111 source selected, NOT RELEASED.** Owner authorizes
continuing ANDROID-UPDATE-FIELD-1 through qualification. Reserve new immutable code111/
`0.1.18-beta111`, minimum27/ARM64; public/invitation110 and signed sequence5 stay unchanged.
The earlier code110 compatibility candidate is never publishable. Its Client builds
41610914956 passed API35 runtime/control and reached API27, then was superseded/cancelled
by the111 source push; it is not a complete PASS. Source99c155d is pushed/remote-verified;
exact111 Client builds41613303779 FAILED at two API27 debug test assumptions (unknown
LinkProperties MTU and unavailable InputStream.readAllBytes); API35 passed, API27
Friends/final ARM64 packaging were not reached. The bounded test repair checks the
actual kernel tunnel MTU and streams the unchanged manifest-pinned asset. Both repaired
tests PASS on API27 and35 (four runtime executions);88 focused Python checks PASS.
The repaired exact-source platform run now passes as recorded above; no failure is waived. Local disposable111 build/lint and
395 JVM/88 focused Python checks PASS. API27 UI/update/audio17 PASS/5 explicit skips.
Synthetic CI-signed110→111 in-place upgrade preserves UID/protected identity/journal/
outbox and recovers the interrupted write in a new process; fixture cleanup PASS.
This is not a product-signed ARM64/Huawei upgrade proof.
Read-only strong-import audit of all12 retained110 ARM64 libraries against API27 NDK
exports finds no unresolved symbols; this is reference static evidence, not candidate
runtime acceptance. Broader existing CI failures remain explicit: historical HTTP
fixture packaging expects a newer ingress file;22 Messenger tests omit the runtime
platform/version introduced in107. No unrelated production changes or test bypasses.
Next: exact111 platform CI, candidate artifact/SDK/signer and release gates.
Actual Huawei/ARM64 field recovery stays OPEN.
[Continuation evidence](releases/2026-11-03-android-update-incident.md#beta111-release-continuation).

**3 November — Android update incident OPEN; compatibility source candidate.**
Owner authorizes restoring support for the reported Huawei nova3/likely Android8.1;
actual handset OS/ABI/installed beta remain unverified. Repository history and retained
signed beta65 confirm minimum26, same package and product certificate. Public107
introduced the Friends minimum31. On an actual API27 emulator, the package parser
accepts65 and rejects110: browser installation cannot solve that SDK mismatch.
Existing client restored to a candidate minimum27, not a separate app or downgrade.
Updater checks signed APK-derived `min_sdk` before download, preserves all signature/
hash/version guards and separates verified transfer from APK checking. Android8–9
voice uses existing Codec2 with peer confirmation; Opus recording remains10+.
Local395 JVM/60 Python PASS; lint0 errors,57 warnings. API27 final UI/update/audio
selection17 PASS/5 explicit skips, storage roundtrip and separate-process synthetic
in-place reinstall/recovery PASS. Same candidate API35 selection19 PASS/4 skips.
API27 native transport lifecycle is added to CI alongside35. Source446260e is pushed
and remote SHA verified; Client builds41610914956 was superseded/cancelled, not acceptance.
ARM64/MESH acceptance and a real product-signed old-to-new upgrade are still pending.
Only disposable x86_64 CI-signed candidate APKs built/installed; that initial source
used code110 and was NOT publishable. Current candidate is111 as recorded above.
No production/signing/catalog writes.
Public110/catalog5 signatures, full HTTPS bytes and server hash match; regional
network health and affected-phone recovery are not proven. Android110/sequence5,
Windows0.2.16/sequence12, public Linux0.2.11 and owner Linux0.2.12~l03.2.13 unchanged.
[Incident evidence, safe workaround and remaining checks](releases/2026-11-03-android-update-incident.md).

<!-- FLEET-BOOTSTRAP-2 current -->
**3 November — isolated native data-plane canary qualification PASS.**
The next authorized substep exercises real AWG3.1/REALITY packets in disposable
client/gateway/origin containers with new synthetic keys. Existing production users,
profiles, credentials, assignments and services remain untouched. This is qualification
of a canary harness, not Amsterdam1/2 live acceptance.37 unit guards PASS; genuine
AWG fresh handshake/DNS/TLS HTTPS/NAT and REALITY auth/remote DNS/HTTPS PASS twice
with fresh keys on the same exact source/image.
Wrong identity/server key and direct-bypass controls reject; controlled origin sees
exactly2 application requests,2 DNS queries. Client and all run resources cleaned up.
Initial capability spelling, Xray config-extension and fixture nft syntax failures
are retained, cleanup PASS; no production parser or guard weakened. No user keys,
production mutations, client release, MESH or failover. Qualified image and repeat gates in
[the current report](releases/2026-11-03-fleet-data-plane-canary.md).

**3 November — independent network evidence and advisory recovery, LOCAL ROLLOUT PASS.**
Owner authorizes the next bounded step. Credential-free TCP observations now bind RU8443,
AMS1/AMS2:443 independently of SSH/inventory failures; legacy NL is never probed.
Append-only local records and a conservative three-sample/90-second advisory policy
distinguish missing/stale/conflicting data, path failure, service failure and stabilization.
No state grants VPN readiness or calls fleet admission, repair, restart or reassignment.
Direct read-only TCP reachability observed on all three endpoints; no authenticated
AWG/REALITY/MESH or end-to-end traffic acceptance. Source tests73 PASS, PostgreSQL
targeted69/full186 PASS, check/drift PASS. Source9870e12 is pushed and installed in
the local loopback console;184 packaged hashes match. Additive migration0007,
private PG backup, unchanged secrets and payment/operation hashes/counts verified.
Separate network timer active; three real timed observations per source at07:21–07:23UTC
all reachable, advisory=observe with fresh services; prior insufficient samples correctly
stabilizing. Permission-guarded view rendering and both local timers PASS. This bounded
step is complete; VPN data-plane canary remains a separately scoped next candidate,
not started. No automatic action or client version changes.
[Current evidence and rollback](releases/2026-11-03-fleet-network-probes.md).

**3 November — autonomous fleet observability continuation.** Owner removes the
interactive owner-test gate and requests continued automated development; .13 physical
AWG/TCP/Disconnect acceptance is DEFERRED_TO_FIELD, not PASS. No forced user testing,
assignment migration, invitations or automatic VPN switching follows from this decision.
Current bounded step: distinguish RU/Amsterdam1/Amsterdam2 in operator inventory;
old gateway-nl remains archive-only. Source/locked PostgreSQL tests PASS:30 operator/
packaging tests,45 targeted Django tests and162 full console tests; check/drift PASS.
Both NL nodes return real read-only service/host observations; no registry or HMAC key
is collected/sent to NL. Stale/missing/future/unknown/failed observations never imply
VPN readiness. Local console rollout now PASS fromc95cc86:177 packaged source/lock
hashes match, loopback-only health PASS, all three fresh sources imported with exact
bindings, legacy NL archive-only. Local secrets/volumes retained, PG backup private;
local payment/operation/device counts unchanged across import. Timer active with
reused approved SSH pins and380s budget. Initial stopped-console import errors and
verification-wrapper/mount-context failures retained, not acceptance PASS.
This bounded observability step is complete. Recovery policy/independent probes are
the next candidate, not implemented or activated here. No production VPN/backend
restart, public release, second-node MESH or automatic failover is claimed.
[Current report](releases/2026-11-03-fleet-observability.md).

**2 November — owner-requested two-node load follow-up, LIVE_METRICS / .13 INSTALLED.**
Owner requests exactly two Amsterdam choices and provisional5000Mbps capacity on
each node. Linux AWG/TCP picker removes the duplicate assigned-NL choice; Auto/MESH
retain country routing and do not imply second-node MESH. Independent fresh,
gateway-bound metrics never substitute country/other-node data. Source tests1251
PASS/183 environment skips; real-display GTK RU/EN2 PASS. Initial full test attempts
retained: missing GI in the venv, then8 fixture-mode failures under inherited umask002;
locked venv plus system GI and umask022 pass without weakening guards. Both NL nodes
now publish independent bound samples with operator-assumed5000Mbps duplex capacity;
RU aggregation and verified HTTPS PASS. Only monitor services changed; non-monitor
service PIDs/restart states unchanged. NL2's initial dedicated monitor directory was
0700 under private umask; failed readiness/automatic monitor retries retained.
Stopped that monitor, corrected only its directory to0755, kept private state0700,
and resumed only pending RU activation. Installer regression2 plus monitor11 PASS.
Exact .13 full DEB/AppImage/system/integrity/pre-start AWG/TCP gates PASS; packaged
GTK RU/EN scale1/2 four cases PASS and screenshots inspected. Initial frame-readiness
and too-small scale2 display attempts retained; bounded capture wait and correctly
sized virtual display repair the harness only. Fresh guarded full-package upgrade
from .12 to0.2.12~l03.2.13 PASS: candidate0d23476c/system1428321b, imports/READY,
installed GTK startup and installed-parser HTTPS samples PASS. All3171 protected
entries unchanged through install and smoke; no automatic connection. At final
readback AMS1/AMS2 load16.3%/4.7%, both5000Mbps operator-assumed, not a speed test.
Retain exact .12 full pair for guarded rollback. Public Linux0.2.11 and all signed
catalogs/downloads unchanged. Physical AWG/TCP/Disconnect checks are deferred to
field feedback by the3 November owner decision above, not a development stop or PASS.
[Load follow-up and gates](releases/2026-11-02-linux-node-load.md).

**Earlier2 November — explicit two-Amsterdam delivery; Linux superseded by .13 above.** Owner requests
visible choices on Android/Linux/Windows, not only new-device backend assignment.
Source schema3/target-bound proof, isolated durable floors, operator import and all
three selectors implemented; existing assignments remain unchanged. Local Python361
PASS/25 existing environment skips; GTK52 PASS, JVM/C# protocol PASS. Native Windows
control/DPAPI and ordinary-access CI PASS. Package-gate repairs: full desktop1229
PASS/185 environment skips, native configuration/Auto71 PASS, release contracts53
PASS. Backend fce23400 + signed schema3 selection sequence1 and exact Nginx routes
are LIVE/HTTPS-verified; legacy catalog4/policy2/all57 assignments remain unchanged.
Cold-listener readiness race caused1 rollback; journal reconciled, bounded helper
and2 regressions accepted, final switch PASS.3 manual restarts,1 Nginx reload,
0 DB restores. Production writes authorized/nonzero; protected rows unchanged,
invitations0/paid mutations0/phone actions0; native gateway services untouched.
Full Linux internal.12 from efc13f1: exact DEB/AppImage/system/pre-start smoke PASS,
packaged RU/EN GTK4 PASS; hosted candidate41438372471 PASS. Corrected Windows0.2.16
installer/hash/native compatibility41439156032 PASS; immutable Windows0.2.16
publication41442681710 and public HTTPS/hash PASS, signed Windows catalog12.
Android110 exact-source05d8919 CI41449895463 PASS: transport lifecycle, Friends
language/rows, native ARM64 packaging,43 executed instrumentation cases/24 variant
skips/0 failures. Exact downloaded APK/source/licenses/12 native libraries/16K
alignment and both Amsterdam row captures PASS. Existing-certificate offline signing
and immutable Android110/optional catalog5/invitation publication PASS; complete
public HTTPS APK/hash and both CSP routes PASS. Owner110 installation not claimed.
Android109 remains immutable.1 Nginx reload/0 backend restarts, protected rows unchanged.
Retained failed attempts are not erased.
Linux.12 owner full-package installation now PASS after the14:48CET workstation
reboot and a fresh authorized operation. Exact efc13f1 DEB and paired system
d5fc9df5 installed; candidate a4959628 imports PASS, system READY. All3169 protected
user/config entries unchanged, including symlink targets; root/user owners stopped
normally, no active FC interfaces, no automatic reconnect or server changes.
Installed GTK startup PASS on the owner display with isolated D-Bus and no renderer
overrides; first Xvfb attempt NOT_STARTED because xvfb-run is absent, retained.
Earlier sticky-owner refusal and exact .9 rollback/2562 unchanged entries remain
historical evidence, not the current installation. No marker deletion or L08 bypass.
Public Linux stays0.2.11; owner physical Amsterdam1/2 AWG/TCP/cleanup checks remain
pending. NL CPU is available, but unknown capacity suppresses legacy combined load;
per-node telemetry is not supplied or repaired by this installation.
Windows invitation/mirror16 and both actual CSP routes verified over HTTPS;6 browser
scenarios and12 signing/publication regressions PASS. Publication needed3 Nginx
reloads/0 backend restarts; protected rows unchanged. Real Nginx/HTTP55 PASS/1 skip.
Read-only public verifier now also binds Android signed/legacy discovery and full
APK bytes: current110/sequence5 and Windows16/sequence12 HTTPS PASS;49 focused
publication/signing/source tests PASS. No automatic phone installation/connection.
[Selection source and delivery gates](releases/2026-11-02-gateway-selection.md).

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

## NL availability restoration — 31 October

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

[Same-operation report and remaining gates](releases/2026-10-30-nl-gateway-replacement.md).

Ops27.10 evening17:36UTC:54 registered/50 non-revoked/4 revoked. Friends AWG
NL6 recent3min/7 recent15min/19 recent24h, RU0; NL5s TX7.711/RX0.257Mbps.
P1 binary/group4 unchanged, target present; target last report still84/17.10.
Main services active, HTTPS200; legacy RU Docker worker unhealthy. NL IO-wait
again44/84/28%, PSI some avg10=14.17/full10.20: recurrent storage stalls, cause
unverified. No operational changes; CONTROL-PLANE-2 gate unchanged.
[Evening readback](releases/2026-10-27-vpn-health.md#evening-readback-1736utc).

## Current critical path — ANDROID-CONTROLLED-BETA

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

**Historical read-only input for BETA-0-CANARY-1 — OWNER_CANARY_BOUND_READONLY /
BLOCKED_CRL_PROFILE_COMPATIBILITY / LIVE_WRITES_NOT_RUN.**
Read-only provenance review fromf499bdf: **NL_VALIDATOR_ONLY_DRIFT** proven. The old
auxiliary validator allows3600s; actual SSH forced-command parser allows14400s and
its directory/timestamp function hashes match current accepted source. Exact directory
lifetime13401.739755428s passes the actual parser; no timestamp precision mismatch.
No parser correction/package/deployment is required by this finding.
Separate blocker: actual forced command accepts READ_ONLY_SECURITY_SNAPSHOT only;
CRL payloads fail MAINTENANCE_TRANSACTION_REQUIRED. Embedded/observed/RU CRL27211
match, minimum_crl27088; max(embedded,minimum) is enforced, but this route cannot
accept the next payload or update the floor. CRL_FLOOR_UNRESOLVED for that required
forward-update guarantee; do not claim CRL_FLOOR_LAG_NONBLOCKING or numeric corruption.
OWNER_CANARY_1=`dev_fa4f7e03ca04`; prior exact106/binding/status artifacts unchanged.
No lookup/status repeat. Ledger0/0, cohort0/10, owner certificates0/horizon CLEAR.
96 affected tests +48 synthetic parser +18 synthetic gateway/floor checks PASS.
Materials remain valid beyond720s at readback; monitor read-only/fresh, NL registry
UNAVAILABLE, not0; console synthetic-only. Protected identity/policy/ledger, owner
certificate/readiness scope, services and material/profile hashes unchanged. One
unrelated certificate was added by concurrent traffic; no global table equality claim.
Historical review proposed bounded maintenance/delivery and floor-contract
reconciliation. Its source gate is complete; production continuation is blocked by
the fresh preflight above. Preserve the read-only snapshot, no generic writes.
No refresh, activation, phone instruction or request for ГОТОВ while blocked.
[Provenance review](releases/2026-10-27-android106-beta-0-canary-1.md#nl-parser-provenance-and-read-only-material-review--28-october-local).

Historical exact-payload CRL source gate:
Exact-payload CRL source gate from11b99a6: pure paid-aware builder, no live sequence/
file mutation during preparation; one persisted payload/request per operation.
Private journal, one proven-NOT_SENT retry only, trusted exact remote readback,
post-acceptance local commit and crash reconciliation A–E implemented. Existing
publisher behavior and accepted recovery/lookup semantics preserved.98 new CRL/
packaging +79 canary +76 paid-backend +2 preparation tests PASS;206 restricted/sync/
directory tests PASS (29 existing optional native skips,4 native deselections).
118 PostgreSQL console tests and Django system/drift checks PASS. Unbound packaging
only; no production configuration/credential/permit/transport installed.
Its historical NEXT was read-only owner lookup/binding, now performed above.
That source gate performed no production registry, CRL, subscription/event, phone,
restart or deployment action.

Historical bounded-dispatch source gate:
Bounded dispatch correction from3a5e91d over accepted emergency source49bdd794:
recover only from versions1/2 after natural expiry, no valid bound certificate,
exact2592000s permit period and at most300s execution window. First apply allows
period_start<=server_now with dispatch delay0..299s, never rebases the period;
future/closed dispatch fails RECOVERY_DISPATCH_WINDOW_CLOSED. Existing authority
unchanged. Terminal reference_hash marker blocks all further normal/new recovery
events; only the identical backend-payload replay remains allowed. No new schema,
CRL mutation, identity/invite change or Django production adapter.
79 canary +118 PostgreSQL console +76 affected backend +2 preparation tests PASS;
Django system/drift checks PASS. Normal four-stage path retained. Packaging must
remain lookup_only, from exact committed source; artifact receipt is in the report.
Production lookup/registry access/binding/enrollment/CRL/Android/live operations
NOT_RUN. No Friends restart/deployment, CP2 change or desktop work.
Its historical NEXT was the CRL helper contract/source gate, now completed above.
Read-only owner lookup/binding are now recorded above; live phone operations remain blocked.

Historical local preparation at28657bf/68b99ac:
Continuation from55c6a24: private PG+synthetic-volume backups and disposable restore
checks PASS. Running loopback console rebuilt; migration0006 installed, system/drift
checks PASS. Existing50 synthetic bindings,3 customer-payment records, operations,
559 prior audit records and private configuration preserved; concurrent read-only
inventory imports append audit normally.118 console +76 paid-backend tests PASS.
Source-only preparation now handles restrictive umask without changing original
source/private-file permissions (2 regression tests). Bounded single-HMAC-token
canary operator/committed-source packager:30 synthetic tests PASS; no second
entitlement state machine, Django production adapter or real owner projection.
Only fixed activate/expire permits; no revoke/grace/migration/delete/CRL/restart API.
Production lookup/binding/package execution/enrollment/CRL/Android actions NOT_RUN.
The continuation ends at the suggested component paths. Short expiry/observation
windows, reviewed CRL delivery procedure and physical-phone coordination remain
unspecified; the final30-day recovery target is accepted, not executed.
Historical NEXT was to obtain the live procedure and coordinate OWNER_CANARY_1;
the current emergency source gate and next authorized boundary are recorded above.

Historical source checkpoint55c6a24 (before the local console upgrade):
Dependency: owner accepted CP2 as DONE / PAID-AWARE EMPTY-COHORT BACKEND SERVING /
PUBLISHER CAPABILITY PRESERVED / REAL PAYMENT AND ENROLLMENT NOT_RUN.
Only OWNER_CANARY_1 may become the permanent internal production canary; planned
allocation1 owner +9 customer devices, not an enrollment or an occupied slot yet.
Control-plane-only PaymentRecord purpose: customer_payment (default, existing rows
preserved) /internal_canary (zero amount, not customer payment/revenue). Purpose
immutable from creation; separate analytics/UI/audit/admin receipt metadata.
118 console PostgreSQL tests PASS, including23 new purpose/migration/workflow tests.
No entitlement-authority/client changes, CP2 source/package gates, migration or
restart repeated. Test migrations use a separate disposable local PG test database;
running console/schema not upgraded, production never connected by the new workflow.
Owner administrative lookup/HMAC binding, activation, live Connect/expiry/CRL/session/
recovery/reactivation and Android state readback NOT_RUN. No private selector copied
into code, docs, operator files, audit, events or receipts.
The original request ended at purpose choices; its historical NEXT was to obtain
the continuation. Current progress and the remaining live gate are recorded above.
[Canary source checkpoint and remaining gates](releases/2026-10-27-android106-beta-0-canary-1.md).

**Accepted input CONTROL-PLANE-2 — DONE / PAID-AWARE EMPTY-COHORT BACKEND SERVING.**
Owner-authorized continuation from90ad148 completed. Exact source8b4177d/bundle6ea4ef3a…/
HTTPdcd76998… preserved, not rebuilt. Committed typed D-Bus observer a2bf728 handles
empty/nonempty jobs, strict signatures, full argv and PID/config stability;
53 observer +8 existing guard tests PASS,9 private mocked operator-flow tests PASS.
Fresh20:09:45UTC preflight PASS, paid schema PRESENT_EMPTY/8 objects; consistent
backupff9d0c50…/446464 bytes, isolated restore/integrity/FK PASS, six original unit
files and old archive retained privately. No repeat migration or live DB restore.
Only own highest-priority ExecStart drop-in installed; typed + existing argv guards
PASS. One rollout restart at20:10:09UTC: PID120606→486622, NRestarts0. Three post-start
observations and independent20:11:13UTC readback PASS, sole HTTP listener belongs to
new MainPID. Paid subscriptions0/events0; device/invite/grant/revocation/admission/
publisher fingerprints unchanged. HTTP404 proves liveness, not paid-user acceptance.
Restart budget consumed1 rollout/0 emergency; no second rollout allowed. Earlier
pre-start pending-job stop consumed0/0 and was independently cleaned up; bounded
read-only quiescence wait then passed. All terminal runners/receipts remain historical.
Monitor active/waiting, post-start cycle SUCCESS; NL registry unavailable, not0.
No real payment/enrollment, CRL/gateway/client/desktop change; Android106 unchanged.
CP2 review accepted by the owner. Historical NEXT was CP2 rollout review, then
actual Android Beta-0 blockers. No further CP2 restart/deployment/migration/gates;
the new limited canary authorization does not authorize customer payments/enrollment.

Previous guarded attempt (historical, not a second active NEXT):
Stale active-looking Linux blocks removed by242f428; only Android CP2 is active.
Exact source8b4177d/bundle6ea4ef3a…/HTTPdcd76998… unchanged, baseline/publisher
preservation gate PASS. Fresh19:28 preflight: old healthy PID120606, paid schema
PRESENT_EMPTY/8 objects,54 devices/108 invites/2 grants; NTP/integrity/FK PASS.
Fresh consistent backup643fe650…/446464 bytes + isolated restore PASS; six exact
unit/drop-in files and old archive saved privately. No migration repeated.
New highest-priority drop-in selected candidate; committed effective ExecStart
guard PASS **before any restart**. The following private observation helper raised
JSONDecodeError; no restart was requested. Own drop-in removed, old effective
ExecStart guard PASS. Initial cleanup observation also failed parsing; independent
19:37 readback confirms original unit hash/argv/PID restored, old21d64558… healthy,
paid rows/events0, device/invite/grant/revocation/admission/publisher fingerprints
unchanged. Rollout restarts0/emergency restarts0; no second rollout attempt.
8 guard tests rerun PASS; prior192 focused acceptance retained, not rerun/full CI.
Historical artifacts/backups and Android106 unchanged; no real payments/enrollment,
CRL/gateway changes or Linux/Windows work. Local read-only timer active/success;
NL registry remains unavailable, not0. Live paid CRL/session acceptance still open.
[Current and immutable historical evidence](releases/2026-10-27-android106-control-plane-2.md).
The previous pre-start stop is superseded by the explicit continuation above.
No real enrollment, paid events or client/gateway changes are authorized.

**Принятый вход CONTROL-PLANE-1 — DONE / LOCAL SYNTHETIC + PRODUCTION-READONLY SNAPSHOTS.**
Русский Django Admin/UI, 50 demo identities (paid cap10 неизменён), отдельные
read-only inventory/server observations и synthetic technical samples, фильтры/
charts/drill-down, timestamp/freshness, emergency stop новых demo dispatch.
Friends paid_beta остаётся единственной authority; production snapshots не могут
попасть в payment workflow. Read-only SSH collection двух разрешённых шлюзов:
RU54 devices, NL registry UNAVAILABLE (не пустой); server metrics наблюдались.
95 PostgreSQL console +76 unchanged-backend tests PASS; Chromium desktop/mobile,
русский payment→preview→confirm и stop/resume PASS. Реальная client telemetry/
continuous monitoring/alerts не подключены: отсутствующие показатели = null,
не0/100%. Production writes/deployment/payment/enrollment0; Android106/backend/
public catalog неизменны. [Отчёт и границы](releases/2026-10-27-android106-control-plane-1.md),
[runbook](../control_plane/README.md). STOP; NEXT — review и только фактические
Android controlled-beta launch blockers, не автоматический rollout.

**Принятый вход CONTROL-PLANE-0 — DONE / LOCAL SYNTHETIC ONLY.** Django/PostgreSQL
management console over accepted PAID-ENTITLEMENT-MVP; no second subscription state
machine. Friends registry/paid_beta remain authority; PG stores workflow, payment/
cohort/incident/audit/release metadata and timestamped read-only projections.
Custom Admin/dashboard/charts, POST lookup, pure real-backend preview, signed
confirmation and uncertain-result reconciliation implemented.57 PostgreSQL tests
+76 focused unchanged-backend checks PASS; Chromium desktop/mobile PASS,5 synthetic
events/2 synthetic payment records, no JS errors. Local loopback UI healthy;
production deployment/registry lookup/real payments/enrollment NOT_RUN.
Android106/APK/source/catalog unchanged. [Report and limits](releases/2026-10-27-android106-control-plane-0.md),
[local console runbook](../control_plane/README.md). No new top-level project/PLAN ID.

**Owner decision27.10: Linux L04.2 PAUSED / NON-BLOCKING DESKTOP ENGINEERING.**
L04.2-R3 SOURCE GATE **DONE / review accepted**; .11 CONSTRUCTION **DONE /
frozen internal candidate**. L04.2 не DONE. Exact0.2.12~l03.2.11,
candidate570a5515…/system34b27cb9…: четыре размера/SHA256 сверены, artifacts
read-only/internal. Source/native/system/reference и46 tests PASS; embedded
DEB/AppImage equality PASS/inner exit0; outer exit1 только на root-owned
`embedded.json` overwrite. Product defect не установлен. Installed package и
live P0/P1/Auto NOT_RUN; Linux MESH installed acceptance и overall CI PASS нет.
`PACKAGE_HARNESS_EMBEDDED_RECEIPT_FILENAME_COLLISION` перенесён в существующий
D02/CI debt; не Android blocker. Никакого Linux retry/checkpoint/harness repair,
rebuild/install/rollback, retained test identity, AppImage lifecycle, L05/L06 или
публикации. Дальнейшая installed acceptance — отдельный поток после controlled beta.

**ANDROID106-MESH-FIELD-1 = PASS / owner accepted:** реальный внешний пользователь,
реальная whitelist-сеть, обычное приложение, MESH подтверждён. Desktop parity не
блокирует Android beta; field PASS не переносится на Linux/Windows.
Exact signed106: `0.1.18-beta106-recovery`/106, `com.familyconnect.app.friends`,
56093664 bytes, SHA256`242855c43e889e708234ce2f687fa02d37bccb1eee408904f09216b6abd8f020`.
Manifest/signature/reference/2073 source files проверены; другие code106 inputs
разделены на byte-identical installed copy и unsigned builds. No source change.
Read-only administrative lookup: одна canonical identity/invite, activation active,
revoked=false, MESH eligible; более новый authenticated ACK26.10 21:00:50UTC
сообщает106/READY (старый support snapshot84 не текущий). APK bytes/signer на
устройстве и точное время field use не аттестованы; новых invite/записей0.

**ANDROID-CONTROLLED-BETA / PAID-ENTITLEMENT-MVP — source checkpoint DONE,
originally NOT_DEPLOYED; CP2 now DEPLOYED_EMPTY_COHORT, paid launch BLOCKED.**
The following source-acceptance record is historical, not the current deployment state.
Owner Beta-0: максимум10 existing
activated Friends identities, только exact106 (new106 install/already106), private
verified handoff, manual confirmed payment/operator event. Older-version upgrade и
external acquiring исключены из Beta-0, не новые PASS/launch blockers. APK неизменён.
Отдельные paid subscription/event tables, atomic opt-in/cap10/idempotent audit,
trial/active/grace/expired/revoked effective state и private CLI реализованы.
Без paid row прежняя admission/all_activated семантика сохранена; paid challenge и
fetch повторно проверяют entitlement, certificate/response ограничены paid/crypto
expiry. No automatic trial/grace, identity/invite/activation/client changes.
243 targeted PASS,10 nginx skips,8 external-integration deselections; не overall CI.
Ранее49 backend/20 JVM остаются историческими, не full installed upgrade PASS.
Production DB/deployment/payment/cohort mutations0; live paid enforcement NOT_RUN.
Старый certificate/session не отзывается мгновенно: действуют signed expiry/CRL
propagation; paid-aware deployment/empty-cohort + synthetic106 expiry/revoke/recovery
rehearsal остаются gate. Нельзя rollback на pre-paid backend при nonempty cohort.
Saved signed105 verified, downgrade не safe rollback. Public updater60/sequence1
не менялся. Delivery/opt-in roster, legal text, monitoring/stop ownership открыты.
[Readiness/artifacts](releases/2026-10-27-android106-controlled-beta-readiness.md),
[MVP result and finite blockers](releases/2026-10-27-android106-paid-entitlement-mvp.md),
[private operator runbook](paid-beta.md).
**Historical source-checkpoint NEXT — закрыть только фактические Android controlled-beta launch blockers.**
Следующий bounded этап — review CONTROL-PLANE-0 и только фактические Beta-0 gates;
paid-aware server/synthetic acceptance/recovery требует отдельного разрешения.
Local console не разрешает production connection/deploy/enrollment/сбор оплаты.

## Предыдущие записи — evidence, не активные NEXT

Записи ниже сохранены, включая прежние Linux NEXT и ops observations; текущие
priority/status определены owner decision выше. Они не разрешают продолжение Linux.

VPN read-only27.10,08:34UTC:54 registered/50 non-revoked/4 revoked; Friends AWG
NL46 configured/8 recent3min/9 recent15min/20 recent24h, RU12/0/0/1.
NL5s TX0.025/RX0.019Mbps. Main services active, HTTPS status200. Loaded gateway
96754942…fe367 and four-member P1 policydd3718ef…a9e81f preserved; target present.
requested tester last support observation still84/17.10, not evidence of current106.
NL IO-wait spikes26–87%, follow-up seven samples0%; IO PSI avg60 some6.55/full5.31.
Legacy RU Docker worker unhealthy remains. No mutations/restarts/version changes.
[Snapshot and limits](releases/2026-10-27-vpn-health.md).

P1 four-member expansion26.10 **DEPLOYED / server policy verified**: owner+two
existing testers preserved, requested tester added by canonical signing-key hash.
NL gateway96754942…fe367 replaces exacta515539a…3c85; one approved restart
17:43:11UTC, active/PID1244097/NRestarts0. Four-member policydd3718ef…a9e81f;
P2/pacing/diagnostic scope unchanged. Five-package race PASS; post-restart TLS,
materials and RU/NL directory publication PASS. Receipt-formatting failure after
successful start reconciled from durable records; no second deploy/restart.
Android106 unchanged; target's actual106/P1 connection not observed. Earlier
cap3/pending statements below are superseded, full seamless-upgrade gate separate.
[Deployment, tests and rollback](releases/2026-10-26-p1-four-members.md).

requested tester P1 request: user means3 testers plus owner,4 total. Current NL
a515 gateway caps speed-targets at3 total; existing3-member P1 policy intact.
No fourth-member write attempted (would fail closed). Gateway update/restart and
bounded group expansion remain pending. Earlier relative-path absence was a
diagnostic lookup error, corrected against process cwd; no policy loss observed.

requested tester follow-up26.10: requested MESH access already effective under
v2 all_activated, fresh unique/non-revoked readback; server writes0. Shared private
106 APK hash/signature/package verified locally; ready file identified in target
report. Not sent/installed/published; target84→106 preservation remains unverified.

requested tester seamless upgrade26.10: **BLOCKED**, production untouched. RU
authoritative lookup uniquely binds Android device (identifier retained privately); last signed
support observation17.10 12:42:49UTC reports0.1.18-research84-ui60-4-batch1/code84.
Device/invite not revoked, runtime admission v2 all_activated, chat binding present.
No target diagnostic snapshot; installed package/signer/channel/store preservation
not attested. Shared code84 artifact evidence is not this device's APK attestation.
User stop rule applies: unknown installed signer / unproved identity preservation.
No client patch, backend correction, build, signing or publication; root cause not
established. [Target report](releases/2026-10-26-negv-seamless-upgrade.md).

VPN read-only25.10,17:15–17:17UTC:54 registered/50 non-revoked/4 revoked;
Friends AWG NL46 configured/5 recent3min/6 recent15min, RU11/0/0.
NL5s TX0.056/RX0.029Mbps. Both Friends AWG/TCP and NL bootstrap active,
HTTPS status200. Legacy Docker worker remains unhealthy, host worker active.
NL initial41% IO-wait spike did not recur in5 follow-up samples; RU CPU burst
62–63% fell to6–7% in final samples. No service/version changes by this check.
[Current ops snapshot](releases/2026-10-25-vpn-health.md); engineering gates unchanged.

Операционный read-only срез VPN24.10,21:26UTC и последующие короткие замеры:
Friends registry53 устройства/49 non-revoked/4 revoked. AWG RU11 configured/0
recent handshakes; NL45 configured/8 under3min/9 under15min. NL5s RX0.873,
TX34.606Mbps. Friends AWG/TCP обоих серверов и NL bootstrap active; HTTPS status200.
Legacy Docker peer-worker остаётся unhealthy (refused/timeout probes), host worker
active. Journal error checks ограничены таймаутами: отсутствие ошибок не доказано.
Версии/конфигурации/службы не менялись; текущий engineering review gate сохранён.
[Отчёт и ограничения](releases/2026-10-24-vpn-health.md).

**L04.2 — R3 PARTIAL / PACKAGE_GATE_FAILED (environment harness finalization).**
R2 FINAL PARTIAL / READINESS_CAUSE_UNRESOLVED accepted: diagnostic collapse
hid the original fetch cause. No further live Connect on .10. R3 is a bounded
subtask of L04.2, not a new top-level PLAN ID. Input70b919b; R1/R2 runtime169aa68
cleanup/containment/drain semantics preserved. Deterministic old-red reproduces
availability→expired/missing cache masking; source now retains typed fetch error,
keeps FETCH_FAILED as import result, preserves validated-cache fallback and makes
cooldown-only MISSING/EXPIRED terminal. Existing FETCH_INCOMPATIBLE_RESPONSE is
added to strict desktop diagnostics. Exact Go race, native15, combined3, MESH157,
cleanup32 and desktop1317/82skip PASS retained. Source2d125137 is review accepted
in affected scope; runtime/tests/locks/pins unchanged. Reviewed Gson and missing
Go-cache blockers are environment-only. Retained Gradle171/classpath/JAR integrity
and read-only javap PASS, no Gradle replay. Offline Go module verify/dependency
list/validator compile close the cache prerequisite; one authorized Android/Python
selection now143 PASS/0 FAIL/0 ERROR/0 SKIP. Bounded readiness workflow path
coverage commite93bf7d; canonical GitHub run40491350035 SUCCESS. Raw full suite remains FAIL:55 FAIL/3373 PASS/105 SKIP/0 ERROR; no overall CI PASS.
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
NOT_RUN. Containers removed; .10/.11/READY/protected seven byte-identical. Sealed internal/unpublished .10 remains
4264406722f6dd3efb83e9d9666e67180ce4f950333bb3e711bcbb4f5068b55a;
incorrect historical task suffix is not an artifact identity. Phase B/setup/GUI
authorization evidence retained, not replayed. No server/material/policy changes.
READINESS_RELAY_PROBE_CORRELATION_GAP belongs to L06; direct correlation rows
cannot count relay requests. No RNS/wire expansion. Owner workstation NOT_USED.
L04 IN_PROGRESS; L04.1 DONE; L05/messages/voice/signing/publication NOT_RUN.
[Current R3 report](releases/2026-10-27-linux-readiness-cause-preservation-l04-2-r3.md).
**STOP. NEXT — review L04.2-R3 package-harness finalization.**

**OWNER-CHAT-UX-2-INSTALL — PARTIAL / owner-use accepted (owner review).**
Exact **0.2.12~l03.2.9** установлен; candidate/package/system checks PASS,
одно main window/embedded chat, один ChatClient и один D-Bus owner подтверждены
владельцем. Две queue-операции неизвестного происхождения исключены из acceptance
evidence; product defect не установлен. Установка принята для дальнейшего owner-use,
не как full L05 или публикация. OWNER-CHAT-UX-2-INSTALL не продолжался;
дополнительных сообщений, smiley/composer/visual проверок владельцу не выполнялось.

### CHAT-UX-2 — source/package DONE; прежние ограничения сохранены

Owner decisions: мессенджер внутри единственного главного окна; exact Android106
ICQ-classic49 GIF вместо системного picker. CHAT-UX-1 technically completed в
reviewed source/UI/package scope, но product design superseded; исходное evidence
и residual failures сохранены, не превращены в PASS нового дизайна.
По текущему owner review установлен internal **0.2.12~l03.2.9**, candidate
`6f312d1e7c783ea42a39ca164d93d74b0ec4faf5bac53e24c12551cedd052a5b`;
system `43266d97c6a9f8d4e7026727cbb4b5cb6aeea49db799f93bd798b67a8135198c` READY.
Исторический OWNER-CHAT-UX-INSTALL относился к .8; текущий review .9 указан выше.
CHAT-UX-2 source: embedded Stack, прежние RPC/drafts/bubbles/voice,49-face manifest,
Android aliases/boundaries, literal copy, один visibility-bound GIF clock.
Full desktop1272 PASS/84 SKIP; messenger222 PASS; parser/picker/UX72 PASS;
exact DEB/AppImage/integrity/AWG/TCP gates и14 synthetic GTK captures PASS.
Full local3353 PASS/36 прежних FAIL/101 SKIP/1 отдельная новая FD teardown ERROR
(22 vs24 descriptors, повторилась на final source); общий full-suite PASS не заявлен.
CI full suites54/54/53 FAIL без suppression. Failure IDs/ограничения сохранены в отчёте.
Собран exact Ubuntu26.04/Python3.14 **0.2.12~l03.2.9**, source `cb81cd5`,
candidate `6f312d1e7c783ea42a39ca164d93d74b0ec4faf5bac53e24c12551cedd052a5b`;
прежний system build byte-identical, .7/.8 immutable.
[CHAT-UX-2 report, hashes/screenshots/gates](releases/2026-10-26-chat-ux-2.md).
Full L05 / TCP HTTPS diagnosis / signing / publication **NOT_RUN**.
Текущий NEXT — только review L04.2; исторический report CHAT-UX-2 не активный NEXT.

### Предыдущий compatibility checkpoint — историческая граница

**U2604-COMPAT — CHECKPOINT PASS, только Ubuntu26.04/CPython3.14 compatibility.**
LOCAL-OWNER-UPGRADE **BLOCKED на ABI**: workstation Ubuntu26.04/system Python3.14.4,
frozen .5 требует3.12. До установки/backup/launcher migration не дошли; workstation unchanged.
Новая disposable Ubuntu26.04.1/systemd259/Python3.14.4: exact provisioning/messenger
locks,630 RECORD/hash-verified runtime members, strict imports всех17 distributions,
GTK/Adw/cairo/Secret Service/GStreamer/codec2 и129 адресных tests **PASS** без source edits.
Начальная test-runner ошибка3 imports из-за отсутствия explicit public source path
сохранена; исправлен только invocation, все129 PASS. Pins/hashes не менялись.
Собран отдельный **0.2.12~l03.2.7 / Ubuntu26.04 / Python3.14**, internal/unpublished:
candidate `c79b4feb…` / source `3df82b4` / system `43266d97…`.
Exact DEB/AppImage, strict user/system imports, real pkexec/READY, rollback,
tamper/mixed-build/locks, synthetic state и URI/user-service gates **PASS**.
Full desktop1199 PASS/83 SKIP; native144, Auto18 checks, DIRECT, lifetime15,
combined3 и AWG/TCP prestart PASS. Full suite3257 PASS/**55 FAIL**/104 SKIP без suppression;
extra root lock/umask observation воспроизводится на3.12 и3.14, isolated runtime6 PASS.
Общего CI/release PASS нет; residual failures — отдельный technical debt.
Frozen .5/3.12 hashes/IDs повторно сверены, immutable; L04.1 не переоткрывается.
Production VPN/GUI/helper/protocol/identity/cache logic не меняется. Private identity,
activation/cache/gateway не использованы. Publication/L04.2/L05/teardown/live VPN **NOT_RUN**.
[U2604-COMPAT report](releases/2026-10-26-linux-ubuntu2604-python314-compat.md).
Прежний STOP U2604-COMPAT сохранён в отчёте; установленная .7 подтверждена выше.

### Frozen Linux AWG/TCP Beta baseline — сохранён, не активный NEXT

**L04.1-LIVE-2 DONE / review accepted; L04.1 DONE — installed Linux AWG/TCP,25.10.**
Владелец принял E, F1 и F2. P1/P2 и A–D на .4 не повторялись; E/F1/F2 на .5
приняты без нового live-run. **Linux AWG/TCP Beta candidate frozen:
exact 0.2.12~l03.2.5**, candidate f0ee1760…/source1c2beb6/system8d7d78ec….
AppImage/DEB bytes неизменны; hashes/размеры повторно сверены локально, без запуска.
Candidate **internal/unpublished**, ранее установлен только в disposable guest;
не установлен на workstation, public/invitation versions и каталоги не менялись.
Поддерживаемый beta scope: activation, AWG/TCP, Connect/Disconnect, DNS/HTTPS,
state preservation и diagnostics. MESH/Auto и messenger в него не входят.
Registry restart F2 остаётся отдельным **operational observation**: первый readback
FAIL сохранён, **uninterrupted continuity NOT_PROVEN**, причина неизвестна;
assignment/configuration не изменились, registry service identity изменился.
Клиентский F2 не повторять; R3 не создавать. Это не блокер принятого client scope.
Parent **L04 IN_PROGRESS только из-за L04.2**; L04.2/L05/test-device teardown **NOT_RUN**.
Full-suite residual54/54/54 failures (historical Docker53) — отдельный technical debt,
общего CI PASS нет. Original protected state/teardown receipt сохранены.
Signing/upload/catalog update/publication **NOT_RUN**; никаких новых live/source/server
операций. [Итоговый отчёт](releases/2026-10-25-linux-installed-awg-tcp-l04-1-final.md),
[единый beta-freeze manifest](releases/2026-10-25-linux-awg-tcp-beta-freeze.json).
**STOP. NEXT — решение владельца о signing и ограниченной публикации Linux AWG/TCP Beta.**

### Исторические checkpoints — не текущие статусы или NEXT

**L04.1-LIVE-2-R2 DONE / review accepted — source/package scope.**
На exact .4 review принимает P1/P2, B1/B2/C1/C2/D PASS; E FAIL/review accepted,
F1/F2 NOT_RUN. E доказывает queued Future/busy/open/CONNECTING, не late VPN start:
helper/TUN0, generation0/pending null; fixture отменил Future до освобождения worker.
R2 явно отслеживает только normal Connect/Disconnect; успешный cancel снимает busy
и fencing запрещает старый callback. Running/done-undelivered mutation блокирует Close.
Deterministic prior-source overlay4 FAIL → targeted197 PASS, full desktop1191/84.
Новый internal .5/source1c2beb6/candidate f0ee1760…: exact integrity и оба offline
systemd255/pkexec package gate PASS. System8d7d78ec… byte/contract verified unchanged;
.4 immutable. Linux/AWG/TCP/package CI PASS; isolated root→UID/native179,
Auto18/DIRECT/lifetime15/combined3 PASS. Full CI54/54/54 failures (Docker раньше53;
дополнительный readiness-receipt assertion, причина не установлена), без fixes/retries.
Общего CI PASS нет. В самом R2 private identity/gateway/live E/F не использовались.
Source/package checkpoint принят; последующий live checkpoint указан выше.
L04.1 IN_PROGRESS; L04.2/L05/test-device teardown NOT_RUN.
[R2 report](releases/2026-10-25-linux-queued-connect-close-l04-1-live-2-r2.md).

Исторические этапы25.10.2026 (текущий итог и NEXT выше):
**L04.1-LIVE-1-RETEST DONE / review accepted**.
Review принимает fresh DNS matching request/reply на actual AWG/TCP TUN после flush,
включая валидный terminal **NODATA**; positive installed gate завершён без повтора.
Exact **0.2.12~l03.2.2**, source `57f8eff`, candidate `d9c0d07f…`, system build-9
не меняются. [Исторический RETEST и решение review](releases/2026-10-25-linux-installed-awg-tcp-l04-1-retest.md).
**L04.1-LIVE-2 PARTIAL / review accepted**: actual installed tamper/reinstall A PASS;
B1 первый отказ — root lock блокирует transport, но AWG helper up1 и pending/APPLYING
сохраняется после освобождения lock (generation0→1). Сеть/identity/cache/floors
сохранены, guest уничтожен; journal не объявлен восстановленным. B2–F NOT_RUN.
Product source/artifact bytes immutable; никаких повторов/исправлений.
FC-3YSQ-BE2D/nl сохраняются, новый issuance/provisioning/manual fetch запрещён.
L04/L04.1 IN_PROGRESS до LIVE-2 review; L04.2/L05/teardown NOT_RUN.
[LIVE-2 checkpoint](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-2.md).
D01/full suites54/54/53 failures и voice/Windows observations сохраняются.
**L04.1-LIVE-2-RESUME PARTIAL / review accepted, STOP на E** (тот же ID). Exact .4 A/B1 review
accepted; без повтора. P1/P2 continuity, B2, C1/C2 и D recovery PASS.
E: один queued Connect + Close — GUI остаётся busy/open, Future не отменён;
helper/TUN0, generation0/pending null. Только fixture cleanup, без повторного action.
F1/F2 NOT_RUN. Сеть/state/server readback сохранены; KVM/secret copies уничтожены,
original FC-3YSQ-BE2D/nl сохранён. Source/candidate immutable. L04.1 IN_PROGRESS;
L04.2/L05/teardown NOT_RUN. Review E принят; correction только R2 выше.
[Продолжение того же checkpoint](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-2-continuation.md).
**L04.1-LIVE-2-R1 DONE / review accepted (source/system/package).**
Final internal **0.2.12~l03.2.4**, source053c4e5, candidate42ea0699…,
новый system8d7d78ec…/authorization2 (не build-9). .3 — intermediate immutable.
Actual AWG/TCP red→green: up1/start0, IDLE/generation2/pending null, poll PASS;
unknown outcome сохраняет pending до same-owner recovery и первую причину ошибки.
Exact integrity/systemd255/pkexec/rollback/DEB/AppImage/coherence/old-build refusal
PASS; desktop1195 PASS/96 SKIP. Linux/AWG/TCP/package CI PASS; native/DIRECT
первый отказ сохранён, один unchanged rerun PASS. Full CI54/54/53 failures;
общего CI PASS нет.
В самом R1 live B1/B2–F NOT_RUN; private state/gateway не использовались.
Последующий installed результат — RESUME выше, не перенос evidence между scopes.
[R1](releases/2026-10-25-linux-prestart-journal-l04-1-live-2-r1.md).
**Граница завершения — STOP; NEXT review PARTIAL L04.1-LIVE-2 (E).**

Предыдущий **L04.1-LIVE-1 PARTIAL принят review**; final-2 больше не candidate
для завершения L04.1. Его положительное live evidence ниже сохраняется исторически.
L03.1/L03.2 **DONE (review accepted)**; parent L03 **DONE** в scope внутреннего
Linux-кандидата. AUTH/PROVISION **DONE, review accepted**. L04/L04.1 **IN_PROGRESS**;
LIVE-2 теперь PARTIAL (см. текущий checkpoint); L04.2 **QUEUED / NOT_RUN**.
Exact final-2 не изменён.
Реальная KVM Ubuntu24.04/systemd255: DEB/GUI/pkexec/READY PASS; AWG×3 и TCP×1,
DNS/HTTPS/64KiB download+upload, reconnect/handoff и network cleanup PASS.
Original AppImage AWG/traffic и single-owner/confirmed GUI close PASS; после reopen
Disconnect отказал: «Connection settings are being updated», actual tunnel остался.
STOP: без новых connect/исправлений. Cleanup-only GUI Disconnect после освобождения
lock восстановил baseline; guest/временные secret copies уничтожены. FC-3YSQ-BE2D,
nl bindings, исходный protected state/cache/floors и teardown receipt сохранены.
Device-scoped gateway cleanup → readback → registry revoke остаётся NOT_RUN.
D01 открыт:54 residual failures; D02.1-R PARTIAL/NOT_RUN; Windows/voice сохранены.
[Отчёт LIVE-1 и точная граница отказа](releases/2026-10-25-linux-installed-awg-tcp-l04-1-live-1.md).
LIVE-1 — исторический checkpoint, не активный NEXT. L04.1-LIVE-2/L04.2/L05/teardown NOT_RUN.

### Принятый checkpoint L03.1

Срез **L03.1**, 25.10.2026: внутренний system/runtime build-9; review accepted.
D01.3/D01.3-R приняты в public completion/admission scope; L01/L01-R,
локальные L02/L02.2, D03/D04/D05 и native границы сохранены. D01 открыт,
D02.1-R PARTIAL/NOT_RUN. [Отчёт L03.1](releases/2026-10-25-linux-system-runtime-l03-1.md).
758 payload files: manual/Auto/chat, native/RNS/Python3.12, anchor, AWG3.1/TCP.
94 финальных адресных PASS (umask077); desktop1120 PASS/24 SKIP. Systemd255 PASS:
imports, реальный polkit/UID IPC, idle units, install exclusion, rollback/capabilities.
Rollback повторно маскирует службы до восстановления old source; actual start refusal PASS.
Source `f826dbd`: Client Linux и isolated native/root→UID/Auto/DIRECT CI PASS.
После обрыва25.10: неизменный build-9 повторно проверен в disposable systemd255;
package/system smoke и94 адресных PASS; исходники/публичная поставка не менялись.
Control/phase0/Docker: по54 failures, errors0; voice observation сохранён. Не общий CI PASS.
Review L03.2 теперь принят; родительский L03 DONE только в scope внутреннего кандидата.
Ни public versions/catalogs, ни установка на рабочую машину не разрешены.
Review L03.1 принят; это предыдущий, не активный NEXT.

### Предыдущий checkpoint D01.3-R (review принят 25.10)

Срез **D01.3-R**, 24.10.2026: DIRECT completion/admission contract исправлен;
**source gate PASS, review pending**.
Review D01.3 принял ChatBridge и Host/ServiceHost; D01.3 **PARTIAL по review**
из-за оставшегося close→active.pop окна DirectHost. Только эта коррекция;
**NEXT — review D01.3-R**, без автоматического L03.
Вход: чистая актуальная `main` = remote `68e4029f58d54384471576c623b08e89752f2c94`.
[Отчёт D01.3-R](releases/2026-10-24-desktop-chat-direct-completion-d01-3-r.md):
actual DirectHost/DirectBridge/Authority, Unix IPC и барьер после фактического close/EOF.
До: **1 failed**, active4/native opens3/API sends2, dependent open ConnectionResetError.
После: close и active.pop под одним admission lock после прежнего cleanup;
четвёртый mailbox проходит, пятый отклонён, закрытие возвращает capacity.
**30 PASS**: пять новых DIRECT + прежние24 completion + исходный bounded-mailbox.
Cancel/deadline/shutdown bounded; descriptors/handlers/DIRECT monitors учтены;
synthetic socketpair backing не заменяет native/installed acceptance.
Зависимые DIRECT/public IPC/error/lifecycle **326 PASS**, root→UID/process **13 PASS**.
Production source `050f06baef8b94e81d1bd4becb7f4fc38d1a6744`; final test source
`b910edbd108fc5e146792b6db966d6f8daf53b1a` pushed/remote-verified. Follow-up только
согласует post-close Event с EOF observer: **5 PASS**, old-host overlay red1 без rollback.
На финальном source Client Linux **40134155274/120992056110 PASS**, включая
mandatory desktop pytest. Isolated-linux **40134155291/120991993095 PASS**:
прежние15 authenticated, combined3, root→UID/process, Auto/DIRECT kernel и race.
Full suites отдельно: control **3061/54/138**, phase0/tests **3061/54/138**,
Docker **3059/54/140**, errors0 (passed/failed/skipped). Voice/AWG/TCP PASS;
Windows protocol job того же Auto workflow FAIL, вне scope/без разбора и перезапуска.
Это не общий CI PASS. Точные SHA/jobs в отчёте; прежние54 failures/voice не исправлялись.
Принятые L01/L01-R, локальные L02/L02.2, D03/D04/D05/native semantics сохранены.
D01 открыт, D02.1-R PARTIAL/NOT_RUN. Версии/identity/keys/history/settings/floors/
reference pins неизменны. L03/install/live/publication/Windows/fleet/iOS NOT_RUN.
**STOP. NEXT — review D01.3-R.**

### Предыдущий checkpoint D01.3 (evidence до DIRECT review correction)

Срез **D01.3**, 24.10.2026: public chat IPC completion/admission race исправлена;
**source gate PASS, review pending. NEXT — review D01.3.**
Вход: чистая актуальная `main` = remote `d448e99b55e594522c02234ac2a87575603a6bbb`.
Review L02.2 принят в local source/native scope; исходный локальный критерий
L02 (authenticated OFF→ON/publication→EXISTING_EXIT→OFF через Manual и Auto) выполнен.
Это не installed/live/F-01 и не общий CI PASS. D01 открыт, D02.1-R PARTIAL/NOT_RUN.
[Отчёт D01.3](releases/2026-10-24-desktop-chat-admission-d01-3.md): actual Host/
ServiceHost/ChatBridge, Unix IPC и event barriers; synthetic native lane только
для адресного public admission evidence. До: probe и prepare допускают следующий
open до cleanup, **2 failed**, ConnectionResetError. Это та же выявленная гонка,
но точная причинность исторического CI BrokenPipeError не установлена.
После: EOF управляющего обмена ждёт завершения cleanup в пределах исходного
deadline, максимум4s; EOF/removal сериализованы с admission. Caps4/native caps,
handler/monitor accounting, typed errors/cancellation и no-replay сохранены.
Локально **266 passed** (24 новых + зависимые Python/IPC/error/lifecycle).
Source `23e3c5513ab9c37e919f228066c0e23f733a997e` pushed/remote-verified:
Client Linux (включая mandatory desktop pytest) и isolated-linux PASS; локально
прежние15 authenticated, combined3 и13 root→UID/process PASS. Follow-up
`f258c17007102634fead9894bcfe9a82f6db44cf` публикует тестовый handler до ответа
(24 PASS); mandatory desktop pytest **40132223364/120986275264 PASS** на этом SHA.
Весь Client Linux job PASS. Завершившиеся full suites на `f258c17`: control
**3056/54/138**, phase0/tests **3056/54/138**, Docker **3054/54/140**, errors0
(passed/failed/skipped); точные jobs в отчёте, не общий CI PASS. Voice PASS без
изменений voice-кода; прежний holding-state failure сохранён отдельным результатом.
Production-код после `23e3c55` не менялся. Общий D01 остаётся открыт;
54 residual failures и voice failure не исправлялись в этом scope. Прежние15 authenticated,
combined3, root→UID/process, Auto/DIRECT и full suites не отключены.
Identity/history/settings/keys/floors/reference pins и установленный baseline
не менялись. L03/установка/live/publication/Windows/fleet/iOS NOT_RUN.
**STOP. NEXT — review D01.3.**

### Предыдущий checkpoint L02.2 (evidence до принятия review)

Срез **L02.2**, 24.10.2026: локальная authenticated цепочка
**SERVICE_ONLY → VPN CONNECTED/publication → EXISTING_EXIT → новый SERVICE_ONLY**
прошла отдельно через настоящий manual Supervisor и Auto/MESH.
**Review pending; родительский L02 PARTIAL. NEXT — review L02.2.**
Вход: чистая актуальная `main` = remote `9d472e96b6854f26053ca8d797d2c73aad18b0ef`.
Review L02.1-R2 принят. [Текущий отчёт](releases/2026-10-24-linux-chat-mesh-l02-2.md):
UID1000 IPC, настоящие native owners/FamilyTLS/Mux, TUN, private D-Bus/resolved,
kernel route/DNS readback, native health/publication, broker bind/renewal и cleanup.
На каждом участке challenge/register/duplex fixed-mailbox; три последовательных
transport opens, generation/operation lease accounting, held cleanup/late acquire,
profile mismatch, active-mailbox cancellation, signed expiry/revocation, DENIED/no replay.
Исправлены потеря release при CONTROL4 и выявленная race-инициализация packet RX;
caps/reference pins и порядок drain→worker exit→admission сохранены.
Локально 242 адресных Python, 13 root→UID/process, прежние15 authenticated,
combined gate, native/race, оба Auto/DIRECT kernel gates и 175 pins PASS.
Source **`dac0f6b45be6ed8703d3de93ff5fdbc67462eabe`** pushed/remote-verified.
CI20:29UTC: isolated-linux **40129362252/120977564710 PASS**, включая прежние15,
новый combined **3 passed / 79.04s**, оба kernel gates и native race. AWG/TCP PASS.
Control **3032/54/138**, phase0/tests **3032/54/138**, Docker **3030/54/140**,
errors0. Client Linux **1003/1/94**: bounded-mailbox BrokenPipeError;
voice: pointer/holding-state failure. Причины этих двух failures не установлены,
тесты не отключались/не исправлялись; не общий CI PASS. Точные jobs в отчёте.
Завершившийся R2 source `89e20a3437b2ba1b02f7d1649487579678158373`:
control **3030/54/135**, phase0/tests **3030/54/135**, Docker **3028/54/137**
(passed/failed/skipped), errors0; phase0/tests перепроверен по собственному логу.
Isolated-linux с15 authenticated, Client Linux, AWG/TCP/voice PASS; не общий CI PASS.
Внешние rendezvous/media и room provider заменены fixture; mailbox — byte relay,
не LXMF/node (L05), не live Telemost/installed/F-01. Сеть/DNS рабочего хоста не менялись.
D01 открыт; D02.1-R PARTIAL/NOT_RUN; L01/L01-R/D03/D04/D05 сохранены.
Identity/history/settings/keys/floors, версии и установленный baseline не менялись.
L03/установка/live/publication/Windows/fleet/iOS NOT_RUN. **STOP перед review L02.2.**

### Предыдущий checkpoint L02.1-R2 (историческое evidence)

Срез **L02.1-R2**, 24.10.2026: native status classification исправлена;
**review pending; родительский L02 PARTIAL. NEXT — review L02.1-R2.**
Вход: чистая актуальная `main` = remote
`323d49b09af57a809ba467f27e9c4650a97d7844`; checkout не откатывался.
[Текущий отчёт](releases/2026-10-24-linux-chat-mesh-l02-1-r2.md): настоящий
CONTROL4 limiter воспроизвёл отмену исправного поколения; malformed native route
терял DENIED до ChatBridge/ChatHTTP. Теперь BUSY — ограниченный отказ/перенос
проверки watcher, не healthy и не terminal; после освобождения очереди тот же
authenticated transport/lease. DENIED сохраняется до `access_rejected`, без HTTP
send/replay; terminal/protocol failure закрывает допуск и запускает прежний cleanup.
Review L02.1-R atomic RetainChat и обоих terminal-generation исправлений принят;
generation pin/refcount/drain→worker exit→flock ordering и IPC caps не менялись.
Локально 117 адресных Python/IPC, 66 dependent error/lifecycle, 13 root→UID/process
и 15 authenticated (включая прежние 13) PASS; native Go/race и 175 reference pins
PASS. R2 source **`89e20a3437b2ba1b02f7d1649487579678158373`** committed/pushed,
remote SHA проверен равным. CI19:17UTC: Auto/isolated-linux, Client Linux,
control/phase0/Docker, AWG/TCP/voice IN_PROGRESS, не общий PASS;
точные новые jobs — отдельно в текущем отчёте.
Завершившийся CI **предыдущего** source `6556a902c723a3ef73486733f090cea6f388d099`:
control **3015 passed / 54 failed / 133 skipped**, phase0/tests **3015 / 54 / 133**,
Docker **3014 / 53 / 135**, errors0; isolated-linux с13 authenticated,
Client Linux, AWG/TCP и voice PASS. Это не общее CI acceptance.
Mandatory suites и Auto/DIRECT kernel gates сохранены; full suites/неизменённые
kernel scripts локально NOT_RERUN. Посторонние failures не исправлялись.
Combined VPN publication→EXISTING_EXIT→OFF **NOT_RUN**, отдельный этап, не расширен.
D01 открыт; D02.1-R PARTIAL/NOT_RUN; L01/L01-R/D03/D04/D05 сохранены.
Identity/history/settings/keys/floors/reference pins и версии не менялись;
установка/live/publication/L03/Windows/fleet/iOS NOT_RUN. **STOP перед review L02.1-R2.**

### Предыдущий checkpoint L02.1-R (историческое evidence)

Срез **L02.1-R**, 24.10.2026: terminal native generation fencing/recovery исправлен;
**review pending; родительский L02 PARTIAL. NEXT — review L02.1-R.**
Вход: чистая актуальная `main` = remote
`878d2918ce4ba014bd7fe73a1f223753ce18748b`; checkout не откатывался.
[Текущий отчёт](releases/2026-10-24-linux-chat-mesh-l02-1-r.md): оба actual-native
отказа воспроизведены до исправления; после peer/Mux failure и asynchronous
bootstrap failure новый demand восстанавливает authenticated challenge/register/
duplex fixed-mailbox на одном новом транспорте, без idle45s/readiness expiry.
Проверяется native route; operation acquire атомарно удерживает только указанное
поколение через `RetainChat`, а не создаёт новое владение за старой lease.
Accepted Coordinator/refcount и все 175 Android106/reference pins не изменены.
Локально 580 Python/native/owner/mailbox, 13 root→UID/process и 13 authenticated
проверок PASS; Go/race и Auto/DIRECT isolated-kernel PASS. Точные source SHA,
повторные проверки и CI receipt фиксируются в текущем отчёте отдельно от L02.1.
Source **`6556a902c723a3ef73486733f090cea6f388d099`** committed/pushed,
remote SHA проверен равным. CI **18:42 UTC**: Client Linux, Auto protocol matrix,
TCP и readiness golden PASS; isolated-linux/authenticated gate, control,
phase0/tests/Docker, AWG и voice ещё IN_PROGRESS, не общее CI acceptance.
Законченный CI L02.1 `a2b105de49391928d4bb9c15c4d5ee2305085918`: control
**3015 passed / 54 failed / 127 skipped**, phase0/tests **3014 / 55 / 127**,
Docker **3013 / 54 / 129**, errors0. Дополнительный phase0 failure:
`test_ui_unavailable_server_ack_is_authoritative`, причина не установлена.
Mandatory suites сохранены; эти failures не исправлялись в L02.1-R.
Combined VPN publication→EXISTING_EXIT→OFF **NOT_RUN**, отдельный следующий этап,
не начат. D01 открыт; D02.1-R PARTIAL/NOT_RUN. L01/L01-R, D03/D04/D05 сохранены.
Identity/history/settings/keys/floors и версии не менялись; installation/live/
publication/L03/Windows/fleet/iOS не выполнялись. **STOP перед review L02.1-R.**

### Предыдущий checkpoint L02.1 (историческое evidence)

Срез **L02.1**, 24.10.2026: lifetime исправлен; **комбинированная приёмка PARTIAL**.
Вход: чистая актуальная `main`, remote проверен
`9b7418e2675d1e30787f491f8c924467835e7b05`; checkout не откатывался.
**Родительский L02 остаётся PARTIAL. NEXT — review L02.1.**
[Отчёт L02.1](releases/2026-10-24-linux-chat-mesh-l02-1.md): отдельная native lease
поколения плюс operation leases; idle45s/expiry/preemption/cancel/shutdown сохраняют
drain→worker exit→flock release. Исправлена typed-nil ошибка native IPC при отказе
Acquire. Старый host: authenticated challenge200 → leases0 → удержанный cleanup →
register UNAVAILABLE; новый: challenge/register/duplex fixed-mailbox, один transport.
Локально 556 Python/native + 24 owner/mailbox, 13 root→UID/process; native/race и 7
authenticated fixture checks; точные результаты и ограничения — в отчёте.
Fixture изолирован Go overlay: реальные native owner/IPC/FamilyTLS/Mux и Linux
lifecycle, но внешние rendezvous/carrier/broker и readiness-fetch заменены;
mailbox peer — байтовый relay, не установленный LXMF/node.
Полный VPN ON/publication/EXISTING_EXIT/OFF gate **NOT_RUN**: peer ещё не обслуживает
generic packet/DNS/owned-TUN health и broker lease lifecycle. Это не требование
live/private capsule. D01 открыт; D02.1-R PARTIAL/NOT_RUN; L01/L01-R/D03/D04/D05
сохранены. Версии/установка/публикация не менялись; L03 не начат.
Source `a2b105de49391928d4bb9c15c4d5ee2305085918` committed/pushed, remote SHA
проверен равным. CI срез **18:07 UTC**: новый authenticated gate, Auto/protocol,
root→UID/оба kernel gates, Client Linux, AWG/TCP, voice PASS. Mandatory control,
phase0/tests и phase0/Docker ещё **IN_PROGRESS**, не PASS; прежние failures не
объявляются исправленными. Точные source jobs — в отчёте L02.1.

### Предыдущий checkpoint L02 (историческое evidence)

Срез L02, 24.10.2026. Вход: чистая актуальная `main`, HEAD = проверенный `origin/main`
`b3301d07cb6e06f3c032b31a99f39e9535d3b21d`; checkout не откатывался.
**Review L01/L01-R принят пользователем в Linux source/native/root→UID/isolated-kernel scope.**
**L02 PARTIAL; NEXT — review L02.** [Отчёт](releases/2026-10-24-linux-chat-mesh-l02.md):
demand SERVICE_ONLY host, межпроцессный flock admission, manual/Auto drain→cleanup
и происхождение регистрации подключены в source. Полный authenticated native
API/mailbox OFF→ON→OFF через реальные Linux services ещё не доказан: положительные
host fixtures используют synthetic lane; отдельный process gate — реальные idle workers.
Это не L02 DONE, не установленная функция и не разрешение начать L03.
Source `383ef3606aaa4dbd29f0c7c0f755e6faec6e309f` pushed/remote-verified.
Локально 354 + 82 адресных Python/native и 13 root/process/UID PASS; Go/race и
DIRECT/Auto isolated kernel PASS. CI Auto/new gates/Client Linux/AWG/TCP/voice PASS;
полные control и phase0/tests FAIL (каждый 3015 passed / 54 failed / 120 skipped),
Docker FAIL (3013 passed / 54 failed / 122 skipped). Точные CI jobs/статусы —
в [L02](releases/2026-10-24-linux-chat-mesh-l02.md), не перенос с прежнего SHA.

Принятое evidence L01-R (точные SHA не заменяются новым checkpoint):
[L01-R](releases/2026-10-24-linux-chat-direct-l01-r.md): runtime0711 при unit umask0077,
проверенный registration route без импорта EXIT response в root authority, настоящий
TCP/TLS fatal alert остаётся DENIED до ChatHTTP, без fallback. Before/after записаны.
Локально: 145 Python/native + 49 mailbox/owner, 6 root→UID checks, шесть Go/race
packages и isolated DIRECT kernel PASS. Root→UID не является installed acceptance.
Source `4fab7b66d27d8a0a5306a6a923c120f023389218` pushed/remote-verified:
Client Linux, Auto/protocol/root→UID/оба kernel gates, AWG/TCP PASS. Текущий voice job
PASS, но прежние GTK failures не исследовались и не объявлены исправленными/flaky.
Control/phase0 full pytest FAIL; Docker: 2980 passed / 53 failed / 115 skipped, exit1.
Обязательные suites/negative gates сохранены; точные jobs и SHA — в отчёте L01-R.
D01 открыт, D02.1-R PARTIAL; full-suite/GTK voice failures вне scope.

Историческое положительное evidence L01 ниже сохранено только для своих SHA:
[L01](releases/2026-10-24-linux-chat-direct-l01.md): ChatOwner/daemon используют отдельный
root DIRECT endpoint, fixed chat API и mailbox только из root-проверенной регистрации.
Native underlay bind/mark до connect; SYSTEM fallback отсутствует в этом пути.
UID/device/chat-key/sequence/expiry и AF_UNIX relay ограничены; VPN owner не создаётся.
Локально: 141 chat/admission/D03/package + 49 mailbox/owner PASS; Go/race и isolated
kernel с synthetic TLS peer PASS. Installed/live, L02 и полные установщики NOT_RUN.
`bff34eb` CI: Client Linux/Auto protocol/AWG/TCP PASS; full control/phase0/Docker и voice FAIL.
Первый новый kernel gate FAIL; harness-only `edc79c2` переносит test-worker из writable
`/opt` под trusted `/root`, не ослабляя admission: Auto bridge/isolated DIRECT kernel CI **PASS**.
На `edc79c2` phase0/tests FAIL; Docker: 2976 passed / 53 failed / 109 skipped,
exit1; другие filtered jobs NOT_RUN.
Evidence и разные SHA — в отчёте; старые counts не переносятся.
[D03](releases/2026-10-24-chat-http-terminal-d03.md) и [D04](releases/2026-10-24-auto-lifecycle-d04.md) review accepted; D02.1 collection/import
isolation и D02.2 public-reference приняты. Dependency-части D01.1/D01.2 приняты;
их PARTIAL и общая CI-приёмка D01 не закрыты.
[D05 review accepted](releases/2026-10-24-desktop-provider-d05.md): target/selected-next, проверенное
assignment и applied metadata используются Linux NormalOwner/Platform/GuardedHost.
Legacy gateway_id неизвестен; assignment только после fresh fetch/floor/readback/inspect,
applied только после guard.ready. Refresh не вызывает configure/apply/close; IPC не расширен.
Clean export: provider/model/platform/native/catalog 162 PASS, ownership/service/chat 213 PASS,
0 failures/errors/skips. Native normal-stdio проверен с синтетическими материалами;
installed/live/F-01 и dynamic fleet не приняты. Code `c53265d` pushed/remote-verified:
Auto bridge Linux/AWG/TCP PASS, Client Linux job завершён PASS (перепроверен в L01).
Control/phase0: каждый 2930 passed / 54 failed / 0 errors / 107 skipped, exit1;
Docker: 2929 passed / 53 failed / 0 errors / 109 skipped. Voice GTK Return gate FAIL, причина неизвестна; не исправлялся и не объявляется flaky.
D04 evidence уточнён: на `b41e1ad` одинаковый набор 54 failures в control/phase0/Docker;
docs-only phase0 `3f9854a` завершился FAILURE отдельно от code SHA. D01 остаётся открыт.
Review коррекции D02.1-R и [fleet-документации `1725656`](releases/2026-10-24-desktop-fleet-boundary.md)
завершён. [Граница desktop/fleet](desktop-architecture.md#desktop-fleet-boundary) сохраняется:
D05 реализует только внутреннюю Linux-границу; W01/W02, UI/миграция и fleet gates остаются отдельными.
[D02.2 DONE, review принят](releases/2026-10-24-rns-reference-d02-2.md): public mappings
с прежними accepted pins; clean export 49 passed / 1 прежний skip, collection 3051/0 errors;
public verifier и настоящий `--capsule` (2073 files + APK/native hashes) PASS.
Исторические CI counts `da8670e` сохранены в отчёте, не переносятся на D05.
[D02.1-R PARTIAL, коррекция принята review](releases/2026-10-24-historical-runner-d02-1-r.md): bootstrap vector и original API
добавлены; retained inputs явно перечислены, preflight/snapshot fail-closed. Чистая collection
3031/0 errors, адресные 110 passed. Полный исторический запуск **NOT_RUN**: у delivery-check,
Java runtime/classes и трёх JARs нет подтверждённых artifact pins; существование файлов не PASS.
Collection/import isolation D02.1 подтверждено review. Комплектность исторического replay ещё
не закрыта. Полные suites локально не запускались; старые CI counts ниже — только `6a0a982`.
Code `85b29da` pushed/remote-verified; по отчёту D02.1-R control/phase0/tests/Docker build
были IN_PROGRESS без full pytest counts; в документационном checkpoint CI не перепроверялся.
[D02.1 DONE](releases/2026-10-24-fixture-boundaries-d02-1.md), code `6a0a982`: чистый export —
collection 2977 + 9 errors → 2996 / 0 errors; helpers/import/runner — 75 passed.
В трёх CI окружениях collection errors = 0; полный pytest остаётся FAIL (56 failures):
control/phase0 2834 passed, 106 skipped; Docker 2832 passed, 108 skipped. Остались capsule/
reference, nginx contract, expiry, privacy и socket failures; не исправлялись.
Шесть исторических overlay-файлов сохранены и отделены; исторический runner в D02.2 не менялся.
[D01.2 PARTIAL](releases/2026-10-24-control-ci-d01-2.md): на pushed `07b52e3` Python3.13
strict imports и адресные gates PASS в control/phase0/tests/Docker tests-stage;
Docker root 22 passed, адресные 59 passed. Каждый полный suite прерван: 9 collection
errors owner_handoff/prepare, exit 2 (D02). Общий CI FAIL; последующие GUI/package/cargo/
failover проверки не выполнены. Runtime/fixtures/collection policy не менялись.
[D01.1](releases/2026-10-24-desktop-ci-d01-1.md): локальные реальные импорты PASS,
адресные 59 passed; локальный desktop 877 passed / 64 skips / 0 failures/errors.
На pushed `26f71d6` imports/адресные CI PASS; полный suite FAIL: отсутствующая RNS capsule,
в AWG также Auto lifecycle assertion. Подробности и точные counts — в отчёте; продукт/fixtures не исправлялись.

## Цель и порядок работы

Довести существующие Linux GTK4/libadwaita и Windows WinForms до функционального
и визуального соответствия принятой Android beta106-recovery, включая мессенджер,
голос, уведомления, объявления, настройки, приглашения, диагностику и обновление.
Сохранить полезные desktop-функции, модель привилегий и пользовательские данные.
Общий PARITY PASS не достигнут; процент по объёму исходников не является приёмкой.
Работа идёт отдельными ограниченными задачами из [PLAN](PLAN.md), без автоперехода.

## Android reference / exact pins

- APK: `FamilyConnect-0.1.18-beta106-recovery.apk`, принятый native105.
- APK SHA256: `242855c43e889e708234ce2f687fa02d37bccb1eee408904f09216b6abd8f020`.
- Signer SHA256: `67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a`.
- native105 SHA256: `37ba4fac656811dd979688a274f45aed85a3aa567f1fafb3987a81c020fa91f1`.
- Точные APK/source/native inventories и 175 общих pins: [reference manifest](../clients/shared/android106-reference.json).
- Source capsule: `state-client-build/owner-diagnostic106-20261022/android-source`;
  delivery: `state-client-build/owner-diagnostic106-20261022/delivery/`.
  Inventory 2073 файлов: `8574228fc809fdbd67b3d92680e09c979fe930599a47e4ed1b47fd30f872ed0c`.
- [Chat pins](../clients/shared/android106-chat.json), [UI contract](../clients/shared/android106-ui.json),
  [feature matrix и исходные наблюдения](releases/2026-10-23-desktop-parity106.md#desktop_feature_parity).
  Android-код в корне и лабораторные fixtures не заменяют принятую source capsule.
- Принятая база: P1 effective RS32/32 + согласованный CREDIT128, P0/LEGACY64,
  health102, cancel/timeout103, reorder104, pressure105, bounded JSON-export106.
  RS согласуется до Family TLS, Mux ALPN не подменяет RS; профиль зависит от обоих концов.

## Состояния поставки — не смешивать

| Уровень | Подтверждённое состояние |
|---|---|
| SOURCE | Frozen Linux candidate source `1c2beb6`, system source `053c4e5`; R2 принят. Freeze не меняет product source. |
| LOCAL TESTS | R2 targeted197 PASS, desktop1191 PASS/84 SKIP; isolated root→UID/native179, Auto18/DIRECT/lifetime15/combined3 PASS. Это прежние receipts, не новый запуск. |
| CI | R2 Linux/AWG/TCP/package PASS; control/phase0/Docker54/54/54 failures — отдельный долг, не общий CI PASS. [Точные jobs](releases/2026-10-25-linux-queued-connect-close-l04-1-live-2-r2.md). |
| BUILT | Exact internal Linux `0.2.12~l03.2.5` AppImage/DEB frozen без rebuild/repack; IDs/hashes в [manifest](releases/2026-10-25-linux-awg-tcp-beta-freeze.json). Не полный parity release. |
| INSTALLED | L04.1 DONE/review accepted в installed Linux AWG/TCP scope; disposable guest удалён, workstation rollout NOT_RUN. L04 IN_PROGRESS только из-за L04.2; MESH/Auto/messenger NOT_RUN. Windows runtime не принят. |
| PUBLISHED | Candidate internal/unpublished; signing/publication NOT_RUN. Последние документированные public Linux0.2.11 / Windows0.2.15 и invitation/download/catalog links не менялись; в freeze не перепроверялись по сети. |

## Продуктовый baseline: phase22

[Phase22, 24.10 08:53 CEST и остановка 08:55](releases/2026-10-23-desktop-parity106.md#linux-user-chat-admission-and-existing-exit-handoff-2410-phase22).
Linux ChatOwner подключён к **EXISTING_EXIT** через отдельный UID/device-bound root
chat endpoint; fixed API/mailbox используют существующего MESH owner, не второй VPN worker.
**SYSTEM — обычная маршрутизация ОС, НЕ protected-underlying DIRECT.**
Общий Go service-only adapter существует; **Linux host lifecycle ещё NOT_INTEGRATED**.
Требуется **одно активное владение транспортом**, не вечный PID: worker имеет свой lifecycle.
**Windows public/native chat endpoint на baseline — NOT_INTEGRATED.**

Границы доказательств phase22:
- Реальные Unix framing/SO_PEERCRED/SCM_RIGHTS, 64KiB duplex/half-close, cancel,
  deadlines, capacity и FD cleanup проверены в изолированном same-user fixture.
  Ожидаемый root UID заменён UID fixture; установленная root/user граница NOT_RUN.
- Native lane/session в host fixture синтетические: это не media/TUN/gateway egress PASS.
- Реальные ChatOwner/encrypted store, disposable identity proofs и локальные ChatAccess
  handlers: register/revoke/reopen. Pending node не выдавался за доставку сообщений.
- 175 общих / 2073 capsule checks и шесть chat pins — исторический PASS phase22;
  в D00 они не запускались. Наборы PASS перекрываются, их числа не суммируются.
- Phase22 не снимала новые UI screenshots. Имеющиеся Android GPU/GTK captures —
  частичные доказательства, не полный visual parity и не Windows runtime acceptance.
- [Source checkpoint](releases/2026-10-24-source-checkpoint.md) отдельно описывает
  последующую EOF/whitespace подготовку; старые hashes не выданы за тест нового исходника.

## Артефакты и ограничения обновления

Текущий Linux AWG/TCP Beta — exact .5 в [freeze manifest](releases/2026-10-25-linux-awg-tcp-beta-freeze.json).
Ни установки, ни rollback в freeze нет; matching full pair/root reinstall допустим
только отдельным решением при idle/confirmed cleanup, с сохранением state/floors.
L08 upgrade не принят; legacy updater не объявляется full-bundle updater.

Исторический phase22 component-r18 (не текущий beta candidate): все три файла в
`state-client-build/desktop-parity106-20261024/`:
`bridge-linux-r18/fc-mesh`, `bridge-windows-r14/fc-mesh.exe`,
`mesh-system-r18/FamilyConnect-MESH-system-amd64.tar.gz`.
[Точные SHA256, inventory и требования](releases/2026-10-23-desktop-parity106.md#internal-artifacts-and-upgrade-boundary).
Component-r18: 98 members, 22 root / 4 common modules; Linux x86_64 systemd254+,
resolved/iproute2/polkit/TUN/Python3 и согласованный GUI. Это НЕ полный AppImage/DEB.
Новых update-manifest/Authenticode/driver signatures нет; подписи не взаимозаменяемы.
Linux updater принимает **legacy six-file archive**; переход на полный bundle ещё
требует реализации (L08). Полный внутренний пакет (L03/W10) предшествует установленной приёмке.
Identity/history/settings сохранены в локальных fixtures, но installed upgrade ещё не принят.
D00 ничего не устанавливает: runtime rollback не нужен; прежние установки/state сохраняются.

## Блокеры / оставшаяся реализация

- D01.1/D01.2 PARTIAL, dependency gates приняты; review D02.1 collection/import isolation и D02.2 public-reference принят. D02.1-R historical replay PARTIAL/NOT_RUN. Остальные CI failures требуют отдельной оценки, не расширяют L01 автоматически. Общий D01/CI acceptance открыт до полного PASS.
- D03/D04/D05, L01/L01-R, local L02/L02.2 и L03 review accepted. W01/W02, L07/W09, L08/W12 не закрыты; очередь не запускается автоматически.
- D03: [исправление и детерминированные регрессии](releases/2026-10-24-chat-http-terminal-d03.md)
  сохраняют HTTP/TLS/invalid_response/timeout/cancellation при ошибке teardown.
  Это локальная логика с synthetic transport, НЕ installed/live delivery PASS;
  review D03/D04 принят; D05 не расширяет fixed chat DIRECT/service-only scope.
- L04.1 DONE только в installed AWG/TCP scope. Parent L04 и L04.2 PAUSED /
  NON-BLOCKING DESKTOP ENGINEERING по owner decision27.10; L04.2 не DONE.
  Installed MESH/Auto, L05 messenger и test-device teardown остаются незакрытыми,
  но не блокируют ANDROID-CONTROLLED-BETA и не запускаются автоматически.
- W01–W12: Windows native↔broker, Auto/recovery и продуктовые функции, затем полный installer,
  installed runtime и upgrade. Cross-build/Wine/headless не заменяют Windows TUN/driver acceptance.
- R01: конечные точные пакеты и проверки их установки/обновления; публикация отдельно.

## Неизменные ограничения

- Не пересобирать/публиковать Android106, не трогать активные MESH-сессии и общий gateway ради desktop.
- P1 разрешён только трём согласованным Android-устройствам; desktop identities не считаются
  разрешёнными автоматически. Точечная политика требует отдельного операторского решения, не global/FIELD grants.
- Не копировать Android identity/Support ID на ПК; сохранять старые ключи, историю, настройки,
  активацию и `familyconnect://`. Не ослаблять TLS/Family/roles/revocation/expiry/floors/directory.
- Не включать Q1/TLS packing/FEC/QUIC/FIXED4M или исследовательские SACK/timebase patches.
  Не выпускать неподдерживаемый пользовательский трафик напрямую ради smoke.
- Live-бюджет при отдельной приёмке: до32MiB прикладных данных на ОС, нормальный Wi-Fi/Ethernet;
  media overhead/фон учитывать отдельно. Android field check не блокирует локальную desktop-разработку.
- Будущие emulator checks: KVM + подтверждённый host NVIDIA GPU, 2 cores, CPUQuota150%,
  максимум180s, stop85°C CPU/80°C GPU; без SwiftShader fallback/idle emulator.
  [Тепловой инцидент и ограниченный GPU capture](releases/2026-10-23-laptop-thermal-diagnostic.md).
- Проверки выбирать по изменённому риску и обязательному gate; не повторять весь исторический набор
  без причины. Source push ≠ CI PASS ≠ installation ≠ publication. [Правила](../AGENTS.md).
- Capsules, приватные доказательства, бинарники, ключи и state остаются локально, вне Git.

## Другие незакрытые обязательства — не текущие задания

- Закрытая Android-группа: физические tester updates106/P1 и cold-bootstrap ещё не подтверждены;
  Volgograd96 положителен, но не равен106/P1/Краснодар. [Cohort report](releases/2026-10-23-tester-p1-cohort.md).
- RU SSH banner timeout / legacy Docker peer-worker unhealthy и неизвестные RU live counters:
  [операционный follow-up](releases/2026-10-23-vpn-health.md), без диагностических рестартов.
- Local storage: сохранить symlinks; оставшаяся миграция live project/Codex и reboot automount —
  отдельное maintenance после остановки writers. [Receipt](releases/2026-10-07-local-storage-migration.md).
- Fleet/control5.2–5.6, длинная AWG/TCP/Android приёмка, vault signing/consumer audit/external backup/full DR,
  gateway recovery6, Home Gateway, multi-carrier после FIELD-1, Django7.1/payments,
  licensing/private reporting/Windows publisher signing/iOS/macOS — [отложенные обязательства](PLAN.md#other-obligations).
  Они не закрыты D00 и не добавлены в desktop scope.

## История и один следующий шаг

[STATUS до D00](STATUS.history-2026-10-24.md) и [PLAN до D00](PLAN.history-2026-10-24.md)
сохранены целиком; старые NEXT/ACTIVE/checkpoints — история, не параллельные задания.
[Отчёт D00](releases/2026-10-24-desktop-parity106-d00.md) фиксирует сохранность и границы.
**STOP после CHAT-UX-1. NEXT — review CHAT-UX-1 перед установкой нового UI-кандидата владельцу.
L04.2/full L05/TCP HTTPS diagnosis/teardown/signing/publication не начинать.**

Этот прежний STOP сохранён как история. **Текущий STOP27.10: readiness checkpoint
завершён. NEXT — только фактические ANDROID-CONTROLLED-BETA launch blockers;
Linux L04.2 PAUSED / NON-BLOCKING DESKTOP ENGINEERING.**
