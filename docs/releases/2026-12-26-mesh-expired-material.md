# MESH stopped after expired gateway material — 26 December 2026

Task `MESH-EXPIRED-MATERIAL-20261226`, selected by the owner: «mesh снова остановлен», then «начинай принудительное
продление». **RECOVERED at 05:40 UTC: both gateways run with new material; the scheduled renewal is COMMITTED.**
MESH was unavailable from 01:25 to 05:40 UTC. AWG and TCP were not interrupted. Not a phone or Russian-network
result: no client session was observed in the first three minutes (early morning).

## Cause

The laptop had no network from about 23:30 UTC on 25 December to 04:56:57 UTC; the OWNER unit
`fc-mesh-owner-recovery-20261225-131118-f7caa6e1` restarted about 3900 times and attached again by itself. The
renewal of 00:09 UTC did not happen. Leaf and CRL 27678 (issued 21:24) expired at 01:24:29 UTC. Both gateways ended
their four-hour run at 01:25:00, could not start with expired material (`bootstrap broker stopped`, five attempts),
and systemd reached its start limit. Their directories expired at 04:25 UTC.

After OWNER returned, the scheduled renewal on RU (every 15 minutes) ran but rolled back with `DIRECTORY_INVALID`:
it accepts an expired leaf as a predecessor, but not an expired directory, and only a running gateway writes a
directory. One manual start of the NL2 gateway at 05:00 UTC failed the same way and changed nothing.

## What was done

All remote steps went through the pinned route of the current OWNER plan (`BoundRoute`, both NL pins) and used the
programs of the retained renewal-recovery component unchanged, with an own tag `mesh-expired-20261226-0525`, audit
directory `/var/lib/fc-profile-control/incident-expired-20261226T0525Z` and the last committed operation
`scheduled-1798233842-faf64ec214adc5e2` as predecessor.

| UTC | Step |
| --- | --- |
| 05:15:12 | `INSPECT` NL2 and NL1: no owner, predecessor CLEANED, trust anchor verified, leaf and directory expired |
| 05:15:26–05:15:39 | NL2: `PUBLISHER_PREPARE`, `PUBLISHER_RUN` stage and promote; directory PASS until 09:15:37 |
| 05:15:44–05:15:51 | NL1: the same; directory PASS until 09:15:49 |
| 05:24:22 | Scheduled renewal `scheduled-1798262668-03831cc87be8117c` started by its own timer |
| 05:25:37 | Commit decided; new material promoted on both NLs |
| 05:27:01 | `RECOVERY_REQUIRED / NEW_DIRECTORY_NOT_READY`: the renewal restores the state before it, and the gateways were stopped |
| 05:39:57, 05:40:18 | Gateway started by hand on NL2, then NL1: `bootstrap_seed_ready`, `bootstrap_seed_rejoined`, new directory |
| 05:40:29 | The next scheduled run reconciled forward: COMMITTED; unit ended with success at 05:40:50 |
| 05:41 | `INSPECT` against the new operation: owner none, CLEANED, CRL 27679, leaf until 09:24:55, directories PASS, gateways active with zero restarts |
| 05:41 | `RETIRE_PUBLISHER` on both NLs: `OWN_PUBLISHER_CONFIG_RETIRED` |
| 05:42:53 | RU directory sync ended with success |

**Departures from the retained procedure, on purpose.** The RU gate of that procedure (both maintenance timers
held, transaction bound to a fresh plan) was not used: no fresh plan existed, and the scheduled renewal itself had
to issue. The retained `FORWARD_GATEWAY` program was not used either: it pins the gateway binary `70e6c0fc…` and a
disabled unit, and both NLs now run the gateway from `main` with an enabled unit. The gateways were started with
`systemctl reset-failed` and `systemctl start`. No timer was stopped, no key, grant, profile source, policy or
verification was changed, and nothing was issued outside the scheduled renewal.

Paid-watch, AWG and TCP keep their start times of 25 December 16:38–16:39 UTC on both NLs, zero restarts.

## Open

- **The cause can repeat any night.** Renewal depends on the laptop's network. After more than about four hours
  without it MESH stops and does not come back by itself. A permanent custody decision or a renewal that does not
  need the laptop removes this; the online renewal alone does not.
- A recovery for exactly this state (live OWNER, expired leaf and directory, gateways from `main`) is not packaged:
  the retained tools refuse it by their bindings. The steps above are the working order.
- **Found afterwards:** the settings service on RU stayed stopped from 05:10 to 05:49:55 UTC, left so by the aborted
  renewal; see the [successor record](2026-12-26-owner-successor-5.md#the-settings-service-on-ru).
- Closed afterwards: the strict three-node proof passed at 05:47 UTC, `family-connect-credential-health.service`
  ended with success at 05:43 UTC, the MESH test client passed on both NLs at 06:00 UTC, and the OWNER route was
  renewed until 27 December 05:39:59 UTC.

Private evidence: `/mnt/data/family-connect-work/mesh-expired-20261226T0510Z/`. Audit on both NLs under the
directory named above; publisher generations `/var/lib/fc-publisher-recovery/generation-mesh-expired-20261226-0525`.
