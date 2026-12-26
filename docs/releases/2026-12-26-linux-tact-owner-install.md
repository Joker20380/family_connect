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

## Not checked

- Any VPN connection from this build. It moves the laptop's whole traffic, including the OWNER route of MESH, so it
  needs a time agreed with the owner.
- The one message that was waiting before the installation was still waiting two minutes after it.
- How the window looks, and sending or receiving a message on the real server.
- MESH on Linux: the pinned worker does not know the meetings of МТС Линк.
- Other systems and the upgrade path from 0.2.11 for other people.

## Rollback

With VPN off and the application closed: install `0.2.12~l03.2.13` (SHA-256 `2e838110…`) with its system part, or the public 0.2.11. The
first core opens the untouched `history.sqlite`; messages after 26 December 05:52 UTC stay only in `history2.sqlite`.

Private evidence and copies: `/mnt/data/family-connect-work/linux-tact-20261226/`.
