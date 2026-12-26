# LINUX-MESH-ENGINE-20261226: the MESH engine of `main` in the application for Linux

**State: SOURCE only, 26 December 2026. No application is built with it yet, nothing is installed or published.**

The worker of the application for Linux (`fc-mesh`) was built from sources of 2 November (`efc13f1c`). So it had none of the later corrections of the delivery
and the speed, did not know the meetings of МТС Линк, and crashed after a failed connection without saying why.

It is now built from `2ca5cf3752b6797fe9ea1b792379efbd0bff47be` on the branch `native/linux-20261226`: the carrier and `clients/mesh` of `main` with PR 140,
and the renewed sums in `clients/shared/android106-reference.json`. **Do not delete that branch, the engine is built from it.** Windows takes the same
commit by a change of its own, see below.

## Measured

A container on the owner's laptop (Wi-Fi, no loss of it during the runs), the installed service of l03.2.18 with the guard of PR 140, the operator's test
device, the working gateway, 26 December 17:17-17:38 UTC. Download: one file of Hetzner for 40 seconds.

| Engine | Connected | Seconds until connected | Download, KB/s |
|---|---|---|---|
| 2 November | 6 of 6 | 20-25 | 34, 36, 39 |
| `main` with the correction of the crash | 6 of 6 | 13-22 | 48, 67, 69 |
| The pinned build of this change | 3 of 3 | 15-22 | 56, 57, 66 |

About 1.6 times faster, **and still slow: about half a megabit a second.** Few runs, one place, one evening. The upload was not measured properly: the test
address refused it. The gateway chosen for this device was Amsterdam 1, which still has the earlier gateway.

## Checked

- The official build script with its tests under the race detector: PASS; the source digest agrees with the pin. Built locally with Go 1.26.1.
- 153 tests of the service, the login data, Auto and the chats with this very worker: PASS, 7 skipped.
- One session held from a container for 62 minutes, 18:08-19:10 UTC: 122 checks of the internet of 122. It ended when the scheduled certificate renewal restarted the gateway.
  The test does not reconnect; the service of the application has a restoration of its own, not checked here. A renewal comes about every 2 h 45 min.

## Windows

`packaging/windows/native-reference.json` names the same commit instead of `530ee0e5` of 24 December. The published 0.2.18 is not touched: it stays with its
engine until a next version is built. Built for Windows on Linux: PASS. The tests of the engine on Windows and the installation are checks of the pull request.
**This engine has not connected to a gateway from Windows.** The pin of 24 December took only what Android 132 had released; this one takes also what is
checked only on stands and from a container on Linux. Keep the branch `native/windows-0218`: 0.2.18 is built from it.

## Not checked

- The window of the application, a real computer, a session across a renewal, a change of network, sleep.
- МТС Линк: the gateways offer no meeting yet. МТС Линк needs the account and the measurement first.
- Chats over MESH on a real server with this engine.

## Next

The next Linux candidate takes it. Before a public release: MESH from the window on a real computer that is not the owner's laptop.

Rollback: one revert returns the pin of 2 November; the service starts both engines, and notes kept about meetings do no harm.
