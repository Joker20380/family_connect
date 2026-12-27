# Seventh finite OWNER successor and the gateway on NL1, 27 December 2026

Tasks `OWNER-SUCCESSOR-7-20261227` and `MESH-GATEWAY-20261226`. **Both INSTALLED. Configuration, AWG, TCP and MESH PASS on both NLs.** The route is still a path of
at most 24 hours through the owner's laptop, not permanent management.

**New deadline: OWNER 28 December 09:29:59 UTC (10:29:59 Brussels); transport and grants 09:30:00 UTC; HTTP stops dispatch 09:29:30 UTC.**

## The gateway on NL1

The gateway from `main` `13bddab3` (program `b5a54183ca971048b39709861f1cab539bd9dc74fed6a25068eef116b04d733f`) ran on NL2 since 26 December 09:32 UTC with no restart
by itself; the day asked by the [review](2026-12-26-gateway-review.md) had passed. The tools of 26 December were pointed at the plan of the sixth successor
(the earlier copies are kept in `ops/bound-0555Z`); nothing else in them changed.

| UTC | Step |
| --- | --- |
| 09:13 | Strict check of three nodes PASS; the program staged on NL1, not loaded |
| 09:32:39-09:32:46 | Strict check PASS, the expected state of the unit read again, the change of four files prepared |
| 09:33:04 | Own timers on RU paused between two directory syncs, with an automatic resume |
| 09:33:16 | `MAIN_GATEWAY_INSTALLED`: loaded program `b5a54183…`, profile, AWG, TCP and paid-watch unchanged |
| 09:33:19 | Independent readback PASS: active, no restart by itself. Timers restored at 09:33:20 |
| 09:33:50 | Strict check of three nodes PASS |
| 09:55 | Scheduled renewal `scheduled-1798365330-f4c558c4e4c120ee` through both new gateways, `COMMITTED_CLEANED_CURRENT` |

MESH on NL1 was interrupted once for several seconds. Rollback: the program `ecd2654e…` and four files, by `window.py NL1 pause`,
`transition_run.py NL1 rollback`, `window.py NL1 resume`; after a rollback the tools of the route must expect `ecd2654e` on NL1 again.

**Found while reading:** NL1 and NL2 both started again at 04:14 UTC on 27 December (the last line of the earlier NL1 journal is of 03:09 UTC). Not caused by this work; the
services returned by themselves, the reason and the length of the interruption are not established.

## The route

Operation `recovery-20261227-095723-e2eeb0de`, plan SHA256 `48609a248f2c42f634a170f8cf88645d0abb01862992331d76d6c327ff07e4c5`, predecessor
`recovery-20261226-191336-b8be9788`. The procedure of the [sixth successor](2026-12-26-owner-successor-6.md), loopback ports 57212/57196. The final readback now expects
`b5a54183` on both NLs. Folder `/mnt/data/family-connect-work/owner-successor-20261227T0940Z`.

| UTC | Step |
| --- | --- |
| 09:36 | Tools derived, bundle built |
| 09:56:57 | After the renewal: a fresh snapshot of the state, strict check PASS, CRL 27690 |
| 09:57:23 | Plan between two directory syncs, refusal cases PASS. The configuration check was refused with 403: the copied check still named the device revoked on 26 December. The checks of the current test device were taken instead; configuration and TCP PASS on both NLs |
| 09:58 | Admission PASS; the new route, grants and OWNER installed next to the live predecessor |
| 09:58:56-09:59:47 | Four consumers staged and qualified |
| 10:00-10:00:49 | Consumers rebound, own timers restored |
| 10:01:02 | Final readback PASS: strict current proof, peers 71/18, the old OWNER unchanged, public status 200 |

After the change, with the current test device: configuration PASS, TCP 2/2 and 2/2, AWG 2/2 DNS and 2/2 HTTPS on each NL, MESH in the test container 4/4 HTTPS and 3/3 DNS
with the expected egress on each NL. **First scheduled renewal through the new route, read 12:44:47 UTC:** `scheduled-1798375236-77377b9411d775b8` is
`COMMITTED_CLEANED_CURRENT`, revocation list 27691 (was 27690), about 3 h 56 min of certificate life left, read through both NL gateways.
One read at 12:41:34 UTC, during the renewal itself, was refused by RU (`REMOTE_REFUSED:RU:exit=1`); the next read three minutes later passed.

Next: an eighth successor before 28 December 09:00 UTC, or the owner's decision about a permanent place other than the laptop.
