# Third finite OWNER successor and the AWG/TCP outage of both Dutch servers — 24 December 2026

Task `OWNER-SUCCESSOR-20261224`, approved by the owner («да, продлевай маршрут MESH после 14:50»). **INSTALLED;
configuration, AWG, TCP and MESH PASS on both NLs. AWG and TCP were down on both NLs for about four minutes during
the operation.** Again a finite laptop-dependent path of at most 24 hours, not permanent management.

**New deadline: OWNER 25 December 14:29:59 UTC (15:29:59 Brussels); transport and grants 14:30:00 UTC; HTTP stops
dispatch 14:29:30 UTC.** A further successor or a permanent custody decision is needed before it.

## What changed

Operation `recovery-20261224-143056-43e949c6`, plan SHA256
`aee52325cc04c0e433cebb45552da1a0b015fa1dd45ea970e2b22d6997dac805`, predecessor `recovery-20261223-201157-fc401d75`.
The procedure of the [second successor](2026-12-23-owner-successor-2.md) was reused: only the predecessor bindings and
the alternating loopback ports (57212/57196) changed. No key, identity, policy, enforcement or timeout change.

| UTC | Step |
| --- | --- |
| 14:30:36–14:31:04 | Prestate, strict current proof, plan, six refusal cases; configuration and TCP PASS |
| 14:31:16 | Admission PASS |
| 14:31:18–14:31:30 | New route, grants and OWNER installed next to the live predecessor |
| 14:31:30–14:32:23 | Four consumers staged and qualified |
| **14:32:21** | **Last progress of paid-watch on both NLs** |
| 14:32:27–14:33:10 | Consumers rebound, strict current proof, own timers restored |
| **14:32:33** | **Paid-watch watchdog (12s) on both NLs; AWG and TCP stop with it** |
| 14:33 | Final readback refused `NL_SERVICE_CHANGED`; nothing was replayed |
| 14:36:31–14:37:07 | Owner-approved coordinated restart of paid-watch, AWG and TCP on both NLs, 18 observations each |
| 14:37:15 | Final readback PASS with the process pins of the recovery receipt |

## The outage

Both watchers stopped making progress in the same second, six seconds before the rebind began and while the read-only
qualification was running. Their processes stayed after SIGKILL, and the I/O pressure of both servers was raised
(`full` avg60 8% on NL1 and 10% on NL2 two minutes later). That fits a storage stall shared by both machines; it is
**not proven**, and an influence of the qualification reads is not excluded. The same failure happened on
[22 December](2026-12-22-vpn-reliability.md).

The restarted watcher does not bring its dependants back: `BindsTo` stops AWG and TCP, and `Restart=on-failure` does
not start a unit that was stopped by its dependency. While they were down the server also refused configurations.
MESH bootstrap kept running. The recovery was the existing script of 22 December: files and units equal to the
accepted ones, 12s watchdog, paid dependency and denial checks unchanged.

**Follow-up, 15:10 UTC:** `deploy/friends/recovery` from source `207ffa4b` is installed on NL1 and NL2 with the owner's
approval. It starts the three units in the same order after such a stall; the paid check is not weakened. Rollback:
`systemctl disable --now family-connect-transport-recovery.timer`. Evidence:
`/mnt/data/family-connect-work/transport-self-recovery-20261224/`. **Open:** the cause, with the hosting provider.

## Checks after the recovery

| Check | NL1 | NL2 |
| --- | --- | --- |
| Configuration, signature and device binding | 200, 1.528s | 200, 1.809s |
| TCP: HTTPS and expected egress | 2/2 | 2/2 |
| AWG: fresh handshake, DNS, HTTPS, expected egress | 2/2, 2/2 | 2/2, 2/2 |
| MESH: auth, HTTPS, DNS, expected egress | 4/4, 3/3, PASS | 4/4, 3/3, PASS |

Peers 70/17 unchanged. OWNER PID 1379623, zero restarts. These are test-client checks from the laptop, not a phone
or Russian-network result. The first scheduled renewal through the new route,
`scheduled-1798124877-b53c642389e335a8`, passed at 15:09 UTC: strict current proof, CRL 27667, certificate until 19:08:37 UTC.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261224T1435Z/`. Phases are single-use; after an
uncertain result stop, read the status and reconcile, never replay. The OWNER unit is transient: a laptop reboot or the
end of the user session stops it.
