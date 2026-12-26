# Fifth finite OWNER successor — 26 December 2026

Task `OWNER-SUCCESSOR-20261226`, approved by the owner («продлевай маршрут»). **INSTALLED; configuration, AWG, TCP and
MESH PASS on both NLs. AWG and TCP were not interrupted.** Again a finite laptop-dependent path of at most 24 hours,
not permanent management. It followed the [MESH recovery of the same morning](2026-12-26-mesh-expired-material.md).

**New deadline: OWNER 27 December 05:39:59 UTC (06:39:59 Brussels); transport and grants 05:40:00 UTC; HTTP stops
dispatch 05:39:30 UTC.** A further successor or a permanent custody decision is needed before it; the tools refuse to
start with less than 30 minutes left on the predecessor. A successor may be made at any earlier time.

## What changed

Operation `recovery-20261226-055043-7289f383`, plan SHA256
`592982ccbc750f8ee2a9f3aafe421078ecbd5d8a993f2a1ecb3f73c1662fee94`, predecessor `recovery-20261225-131118-f7caa6e1`.
The procedure of the [fourth successor](2026-12-25-owner-successor-4.md) was reused with the predecessor bindings and
the alternating loopback ports (57212/57196). The final readback now expects the gateway from `main` (`ecd2654e…`)
on both NLs. No key, identity, policy, enforcement or timeout change.

| UTC | Step |
| --- | --- |
| 05:47:45–05:47:53 | Tools derived and built; prestate and strict current proof PASS (`COMMITTED_CLEANED_CURRENT`, CRL 27679) |
| 05:49:55 | The settings service on RU, found stopped, was started (see below); prestate and strict proof repeated |
| 05:50:43–05:50:52 | Plan between two directory syncs; six refusal cases, configuration and TCP PASS |
| 05:51:08 | Admission PASS |
| 05:51:10–05:51:22 | New route, grants and OWNER installed next to the live predecessor |
| 05:51:23–05:52:16 | Four consumers staged and qualified |
| 05:53:06–05:53:36 | Consumers rebound, own timers restored |
| 05:53:49 | Final readback PASS: strict current proof, peers 70/17, processes of paid-watch, AWG, TCP and MESH unchanged |

## The settings service on RU

The prestate showed `family-connect-friends-http-candidate.service` inactive since 05:10:03 UTC, ended with
success. The first renewal attempt of the morning (05:09 UTC) stopped it before it rolled back with
`DIRECTORY_INVALID`, and the renewal that later committed restored the state it had found, a stopped service, as it
did with the gateways. **The server gave no settings from 05:10 to 05:49:55 UTC.** It was started with
`systemctl start` after a check that it had ended cleanly and that no renewal or sync was running; the unit is
enabled and was active the day before. Whether an aborted renewal always leaves it stopped is not established.

## Checks after the change

| Check | NL1 | NL2 |
| --- | --- | --- |
| Configuration, signature and device binding | 200, 1.500s | 200, 1.281s |
| TCP: HTTPS and expected egress | 2/2 | 2/2 |
| AWG: fresh handshake, DNS, HTTPS, expected egress | 2/2, 2/2 | 2/2, 2/2 |
| MESH: auth, HTTPS, DNS, expected egress | 4/4, 3/3, PASS | 4/4, 3/3, PASS |

OWNER PID 287160, zero restarts; the predecessor unit unchanged during the operation (3902 restarts from the night
without network). These are test-client checks from the laptop, not a phone or Russian-network result. **Not yet
seen:** a scheduled issuance through the new route, expected about 08:10 UTC.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261226T0555Z/`. Phases are single-use; after an
uncertain result stop, read the status and reconcile, never replay. The OWNER unit is transient: a laptop reboot or
the end of the user session stops it, and a night without network stops MESH after about four hours.
