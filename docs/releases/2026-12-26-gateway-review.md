# Review before the next MESH gateway — 26 December 2026

Task `MESH-GATEWAY-20261226`, selected by the owner: «давай приступим к анализу того кода что прислал сотрудник и начнем
внедрять». **INSTALLED on NL2 on 26 December at 09:32 UTC and on NL1 on 27 December at 09:33 UTC** ([record of NL1](2026-12-27-owner-successor-7.md)).

## What was read

| Change | Result |
| --- | --- |
| PR 118 and 120, МТС Линк first and Telemost in reserve | No blocking error found. Nothing changes for people until the operator names a meeting |
| `MESH-UPLOAD-20261225`, search for the speed of `packets` | No blocking error found. The mode is off on the servers |
| PR 121, the first answer through Telemost | No blocking error found. The new gateway alone does not shorten the start; the applications need it too (table below) |
| PR 119, look of the Android application | Read for behaviour: colours, layout, the choice of the protocol in the simple mode. The logic of the VPN is not touched. Merged by the employee at 06:54 UTC, not released |
| PR 125, look of the Windows application | Read for behaviour: requests to the service, change of the server while connected, closing, import of a profile. No blocking error found. Merged by the employee at 07:40 UTC, CI of `main` green, not released |

Three small things for the employee, none stops the installation:

- `readPackets` counts a voice once for each incoming track. If the service gives the track of somebody who left to
  somebody new, the new one is not noticed, and the first answer waits as before. Only the mode `packets` is concerned.
- `TestEndOfTheConnection` of `carrier/mtslink` has a limit of 2 s and failed once in 20 runs on `main` under load.
- Windows, `Choose`: if the service refuses to disconnect, the window stays connected to the old server while the list
  already shows the new one. The choice should go back, or the window should say so.

The first two are [answered](2026-12-26-mesh-telemost-first-answer.ru.md#ответ-на-замечания-проверки), and so is the
[third](2026-12-26-windows-look.ru.md#служба-не-отключила-vpn).

## Build and tests

| What | Value |
| --- | --- |
| Source | `13bddab3da7163c80cb6014ce7314318d4a57f0a`; `carrier/` of `main` after the merge `32e97a09` is the same |
| Build | Go 1.26.1, CGO 1, `-trimpath -buildvcs=false`, no tags; two builds byte-equal |
| Program | `b5a54183ca971048b39709861f1cab539bd9dc74fed6a25068eef116b04d733f` |

CI of the pull request is green. The whole suite of `carrier/telemost` with the race detector passes in a clean container with
one network card. On the owner's laptop itself three of its tests fail, in the same way with the installed source: the machine has more
than twenty Docker bridges.

Before the installation: the strict check of all three nodes PASS at 06:18 UTC, and every option of the NL2 unit is known to the
new program. Tools: `/mnt/data/family-connect-work/mesh-rollout-20261226/ops`.

## Installation on NL2

| Time, UTC | What |
| --- | --- |
| 09:29:48 | First attempt. The tool read the program of the process milliseconds after the start and saw `systemd-executor`, which systemd runs before the gateway. It refused and put the four files and the earlier gateway back; the same early reading refused the confirmation of the return. Files, process and the strict check were confirmed by hand |
| 09:31 | The early reading reproduced with the settings of the real unit and `/bin/sleep`. The check now waits, for 10 s at most, only while the process is `systemd-executor`; any other program is still refused |
| 09:32:01 | Second attempt under names of its own: installed, loaded program `b5a54183…`, no restart by itself, AWG, TCP and paid-watch unchanged |
| 09:34 and 09:47 | Strict check of three nodes PASS |
| 10:55–10:58 | Scheduled renewal `scheduled-1798282472-6ba84b6dfd90a491`: the gateway started again with `b5a54183…`, no restart by itself, strict check of three nodes PASS |

MESH on NL2 was interrupted twice for several seconds. The records of the first attempt are kept on the server and in `ops/attempt1`.

## The real Telemost, the client of 21 December

Seconds; "first" is the answer to the first login, "ready" the time from the connection to Telemost to the first open stream.

| Check | NL1, earlier gateway: first / ready | NL2, new gateway: first / ready |
| --- | --- | --- |
| 1 | 3.4 / 29.4 | 4.6 / 25.9 |
| 2 | 6.2 / 28.9 | 4.3 / 26.2 |
| 3 | 5.2 / 34.6 | 4.1 / 35.4 |

One more check of NL2 at 09:34: 7.0 / 34.0. **No measurable gain**, as in the table of PR 121, where the new gateway with an
earlier program needs the same time. The gain is expected only with applications built from the new `main`, and is not
measured on the real Telemost. All seven checks logged in and passed 4 HTTPS and 3 DNS; in the second check of NL1 a later
HTTPS request was reset, so that check ended with an error. NL2 had none.

## Order of the installation

1. NL2, then the client check: login, HTTPS, DNS, exit, one session kept. DONE.
2. After the next scheduled renewal and a day without an exit by itself, NL1.
3. МТС Линк only after a separate account, a standing meeting and a measurement.

Rollback is the previous program and its four files, by `window.py NLx pause`, `transition_run.py NLx rollback`, `window.py NLx resume`.

## Route of MESH

The fifth successor `recovery-20261226-055043-7289f383` was installed at 05:51 to 05:53 UTC by another session on the owner's laptop, final readback
PASS. **The route ends on 27 December at 05:39:59 UTC, 06:39:59 in Brussels.** This replaces the end of 26 December 13:09:59 UTC in
the [record of the stop](2026-12-26-mesh-expired-material.md).
Private files: `/mnt/data/family-connect-work/owner-successor-20261226T0555Z/`.
