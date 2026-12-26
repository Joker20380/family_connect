# Tact VPN 0.2.12~l03.2.15 on the owner's laptop — 26 December 2026

Task `LINUX-TACT-OWNER-20261226`, selected by the owner: «сотрудник закончил, продолжай установку linux приложения».
**INSTALLED on one computer; not signed, not published.** The public Linux version stays 0.2.11, the update catalogue
is unchanged. **VPN connection was NOT tested**: AWG, TCP, Disconnect and the choice of Amsterdam 1 or 2 remain open.

## Package

Source `4d369d606bfd747934661bc3e2182c02378f0c6c` (`main`), Ubuntu 26.04, Python 3.14, amd64. The embedded system part
is the one of the `Linux candidate` CI run 51902596890, which passed on the same commit. The local DEB differs from the
CI DEB only in `DEBIAN/control` and `candidate.json` (the version). `verify_linux_candidate`: PASS, source clean.

| File | SHA-256 |
| --- | --- |
| `FamilyConnect_0.2.12~l03.2.15_amd64.deb` | `6f3a4550193601998bda44a4043fe5c9e14a61590e55a77a5cd9afd35c203927` |
| `FamilyConnect-0.2.12~l03.2.15-x86_64.AppImage` | `affc2c05d559b1dd59c5284953419a38fa12919e96848e5411a1e8f0cc8f659a` |
| `FamilyConnect-Linux-0.2.12~l03.2.15.tar.gz` | `a3e10712c7009825f2c8baab7fc42202e5ac57a31ee95f5b5a900c4f74926410` |
| Embedded system part | `9b5db0d160034f7b5c2fa05c85707d086551244a99a29e9c19c83586979c6bcd` |

Candidate `9c99dff9…`, system build `be289283…`. The version `.14` was a trial build of 25 December, never verified or
installed.

## Installation

- The laptop had the public 0.2.11: it was installed over `0.2.12~l03.2.13` through the software centre on 25 December
  at 03:21 Brussels time.
- The message service was stopped by its unit, then the message account, identity and configuration were copied.
- The move of messages to the second core was first run on a copy, without network: 1 contact, 15 messages including 2
  voice ones, 1 waiting message, 0 skipped; opening it again moved nothing twice; the old file did not change.
- DEB, then the system part, each after the owner's confirmation in the system dialog. `dpkg -V` clean,
  `--candidate-check` PASS, `--candidate-status` READY. System backup:
  `/var/backups/family-connect/mesh-bundle-a0zjmh6b`.
- On the real account the move gave the same counts; `history.sqlite` is byte for byte the same as before.
- The window and the message service run without errors. IPv4 routes did not change, the OWNER route of MESH stayed active.

## Correction of 26 December, 10:14 UTC: VPN could not be started at all

The owner reported that the program does not work. The window said «Статус недоступен», «Подключить» was disabled. The line above that
the window runs without errors was wrong: its text had not been read after the installation.

- Cause: `~/.local/state/family-connect-operations` had been a symbolic link since 4 December, when the project's data was
  moved to the second disk. `connection_operation` opens this folder with `O_NOFOLLOW` and refuses a link, on purpose. Not a
  fault of this build: every build with this check fails the same way on this computer.
- Repair: a real folder, mode 0700, with the same three files (`pending` was `null`, the lock was free). The old target is
  untouched, the old link is kept as `family-connect-operations.link-20261204`. Program, keys and profiles did not change.
- After a restart the window shows «VPN выключен», Amsterdam 1, AWG 3.1 and an active «Подключить».
- For the source: the window hides the reason of such a refusal, and `--candidate-status` says READY. It should name the folder.

## 0.2.12~l03.2.16, 26 December: the new window installed, first real connections, MESH does not connect

Installed over `l03.2.15` from `fd51b804` (`main`), system part of the `Linux internal candidate` CI run 51937347833. Status READY,
15 messages, 1 contact and 1 waiting message kept. System backup `/var/backups/family-connect/mesh-bundle-8jhxs275`.

| File | SHA-256 |
| --- | --- |
| DEB | `2dbe0e88826e53fba67978e250e08318a6b0c7e05f0c3b5f1d4fed2d0ce7d009` |
| AppImage | `2467690c3d0f20e02ec9272682e556c29389f07a68278626a3884a85726e90b1` |
| Update archive | `03a80cf56ba8194b8962c14f8341c8c19185bf187812054447c068efa3f93490` |

**AWG works.** Two connections and disconnections by the owner, at 11:54 and 12:06 UTC. From the press to «VPN включён» 35 and 39
seconds, with the password typed in between. In the first: 8 s of checks before the password dialog, 8 s of typing, 4 s until the interface
was up, 5 s for the check of the internet. The program hashed its whole runtime up to three times. Fix: PR 129.

**MESH did not connect.** Two separate causes:

1. *Tailscale.* MESH refuses to start beside a foreign tunnel and foreign routing rules: `NETWORK_SETUP_FAILED` after 0.1 s, in every
   recorded failure from 12:08 to 12:28 UTC. `tailscale down` leaves its interface and rules; stopping `tailscaled` removes them. The window
   said only «VPN не включился». Clear words: PR 130. The refusal itself is unchanged.
2. *Login data.* After that, at 12:31 UTC, `RNS_UNAVAILABLE` after 50 s. The registration server did not deliver the data in time; why is
   not proven. The spare way over Reticulum led to the retired server `186.246.45.246`. Fix for computers: PR 132, address
   `185.10.158.212`, same key and port, tested with an empty request. **Android has the same retired address** and needs a version of its own.

**MESH on this laptop breaks the renewal of the gateway certificates.** The OWNER route runs through the laptop. While MESH is on, or
starting, its rules cut that route: from 12:31 UTC both OWNER services failed until 12:32:45, then attached again by themselves. A short test is
harmless away from a renewal. MESH left on for hours would stop MESH for everybody when the certificates end.

**The registration server was overloaded** around 12:39 UTC: load 18, the disk busy with waiting 99 % of the time at a small amount of data, 60 % of the
space used. A read of the whole journal, left running on it by the operator of this check, added to it and was stopped; whether it was the
main cause is not known. At 12:43 the load was 6, the strict check of three nodes passed again and the login address answered in 0.15 s. Found
on the way, not changed: `family-connect-peer-worker.service` starts in vain every few seconds (266 856 times), because its container already
runs since 14 November. **Do not stop the unit without thought: its stop command also stops that working container.**

## l03.2.17 and the cause of the MESH failure (26 December, 14:12-14:20 UTC)

Built from `64520930` (PR 129, 130, 132 and the employee's map, PR 134), candidate CI run 51955804976, isolated verification PASS. Installed with its
system part, status READY, routes unchanged, 15 messages kept. System backup `/var/backups/family-connect/mesh-bundle-ix3s2ucw`.

| File | SHA-256 |
|---|---|
| DEB | `9906449e0bd6604d5a046b002c2b27d7979b97c78cd113a65fe0852ec24e08ba` |
| AppImage | `464a110e8efe3172488104b4a1e799ad2d9f2a77567f916d948be08b645422ce` |
| tar.gz | `7e2233ebef27a91871bc8b84e4e310e3b478fa4a81df9ff0532d8c238ddec1a0` |

Reading the profiles before the password request takes 0.8 s. The open window uses 3 % of a core.

**MESH failed again** at 14:14:00-14:14:51 UTC with `RNS_UNAVAILABLE`, although Tailscale was stopped, the server was well and the spare way led to the
working server. Until the tunnel exists, the guard sends all traffic without the service mark to an unreachable route. Ubuntu sets
`rp_filter=2`, so the kernel looks up the way back of every incoming answer; that search has no mark, ends in the unreachable route, and the
answer is dropped. Reproduced in isolated containers: the same connection works before the guard and times out with it, and the counter
`IPReversePathFilter` grows. This probably explains the failure of 12:31 UTC too. The fix is PR 137. On the laptop itself it is confirmed only
when a build with it connects.

## Not checked

- TCP on both servers, a full MESH connection, a message each way on the real server.
- The one message that was waiting before the installation was still waiting two minutes after it.
- How the window looks, and sending or receiving a message on the real server.
- MESH on Linux: the pinned worker does not know the meetings of МТС Линк.
- Other systems and the upgrade path from 0.2.11 for other people.

## Rollback

With VPN off and the application closed: install `0.2.12~l03.2.16` (SHA-256 `2dbe0e88…`), or `0.2.12~l03.2.13` (SHA-256 `2e838110…`) with its system part, or the public 0.2.11. The
first core opens the untouched `history.sqlite`; messages after 26 December 05:52 UTC stay only in `history2.sqlite`.

Private evidence and copies: `/mnt/data/family-connect-work/linux-tact-20261226/`.
