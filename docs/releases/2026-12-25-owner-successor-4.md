# Fourth finite OWNER successor — 25 December 2026

Task `OWNER-SUCCESSOR-20261225`, approved by the owner on 24 December («отлично. давай»). **INSTALLED; configuration,
AWG, TCP and MESH PASS on both NLs. AWG and TCP were not interrupted.** Again a finite laptop-dependent path of at most
24 hours, not permanent management.

**New deadline: OWNER 26 December 13:09:59 UTC (14:09:59 Brussels); transport and grants 13:10:00 UTC; HTTP stops
dispatch 13:09:30 UTC.** A further successor or a permanent custody decision is needed before it. The tools refuse to
start with less than 30 minutes left on the predecessor.

## What changed

Operation `recovery-20261225-131118-f7caa6e1`, plan SHA256
`b6c1fa5842588ffdfda59d767f15de5892d5eb41cb2a4716869063522a384137`, predecessor `recovery-20261224-143056-43e949c6`.
The procedure of the [third successor](2026-12-24-owner-successor-3.md) was reused with the predecessor bindings, the
alternating loopback ports (58212/58196) and the pins of the [new gateway on NL2](2026-12-24-mesh-gateway-from-main.md):
`transition_main.py` binds both installation receipts, the final readback expects `ecd2654e…` on NL2 and `3730ca99…`
on NL1. No key, identity, policy, enforcement or timeout change.

| UTC | Step |
| --- | --- |
| 12:09 | First strict proof refused `NL1:BOOTSTRAP_NOT_STABLY_ACTIVE`; nothing was changed, work postponed |
| 13:10:27 | The scheduled renewal had restarted MESH on NL1, restart counter 0 |
| 13:10:36 | Fresh prestate and strict current proof PASS, both NL pins used |
| 13:10:37 | Read-only planning refused `CURRENT_ONESHOT_ACTIVE` (the minute directory sync was running) |
| 13:11:18–13:11:25 | Planning repeated between two syncs; six refusal cases, configuration and TCP PASS |
| 13:11:40–13:11:54 | Admission PASS; new route, grants and OWNER installed next to the live predecessor |
| 13:11:54–13:12:44 | Four consumers staged and qualified |
| 13:12:50–13:13:22 | Consumers rebound, strict current proof, own timers restored |
| 13:13:35 | Final readback PASS: processes of paid-watch, AWG, TCP and MESH unchanged on both NLs |

## The refusal at 12:09

The strict proof requires zero automatic restarts of MESH. On NL1 the gateway (`3730ca99…`) had ended with exit status 1
at 11:02:53 UTC after 38 minutes of work and systemd started it again at 11:03:24; the counter was 1. Sessions of that
gateway were cut for about half a minute. The counter was not reset by hand: the scheduled renewal stops and starts MESH
anyway. **The cause of the exit is not established**; its last own line is `bootstrap broker stopped`. The new gateway
on NL2 has had no such exit since 24 December 17:28 UTC.

## Checks after the change

| Check | NL1 | NL2 |
| --- | --- | --- |
| Configuration, signature and device binding | 200, 1.367s | 200, 1.295s |
| TCP: HTTPS and expected egress | 2/2 | 2/2 |
| AWG: fresh handshake, DNS, HTTPS, expected egress | 2/2, 2/2 | 2/2, 2/2 |
| MESH: auth, HTTPS, DNS, expected egress | 4/4, 3/3, PASS | 4/4, 3/3, PASS |

Peers 70/17 unchanged. OWNER PID 3189100, zero restarts. Current operation `scheduled-1798204124-14e4096574bcca06`, CRL
27675. These are test-client checks from the laptop, not a phone or Russian-network result. **Not yet seen:** a scheduled
renewal through the new route, expected about 15:54 UTC.

The predecessor OWNER lost its connection to RU once, at 24 December 22:44:59 UTC, and attached again after five seconds.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261225T1310Z/` (the refused first attempt:
`owner-successor-20261225T1215Z/`). Phases are single-use; after an uncertain result stop, read the status and
reconcile, never replay. The OWNER unit is transient: a laptop reboot or the end of the user session stops it.
