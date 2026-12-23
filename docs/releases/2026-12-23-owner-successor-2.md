# Second finite OWNER successor — 23 December 2026

Task `OWNER-SUCCESSOR-20261223-2`, approved by the owner («да») on23 December. **INSTALLED / AWG, TCP and
configuration PASS on both NLs / MESH NL1 PASS, MESH NL2 first check FAILED (HTTPS0/4), one declared
window PASS / first scheduled renewal through the new route PASS (22:38UTC).** This is again a finite
laptop-dependent path of at most24hours, not permanent management.

**New deadline: OWNER24December20:09:59UTC (21:09:59 Brussels); transport and grants20:10:00UTC;
HTTP stops dispatch20:09:30UTC.** A further successor or a permanent custody decision is needed before it.

## What changed

Operation `recovery-20261223-201157-fc401d75`, plan SHA256
`84e04bbbdd2751f1b49324c288a05b029f29c7ace07ea1a031bbb1b6661fd883`, predecessor
`recovery-20261223-135827-d7e9c1eb`. The procedure of the
[first successor](2026-12-23-owner-successor.md) was reused: only predecessor bindings and the
alternating loopback ports (58212/58196) changed. Those ports belonged to `recovery-20261222-202003-6d0d28a6`,
so the start waited for its own deadline at20:09:59UTC. Service, verifier and observer files are
byte-identical. No key, identity, database, policy, enforcement or timeout change.

| UTC | Step |
| --- | --- |
| 20:11–20:12 | Read-only prestate, strict current proof, plan and six refusal cases; API and TCP PASS |
| 20:12:26 | Admission PASS |
| 20:12:27–20:12:39 | New route, grants and OWNER installed next to the live predecessor and verified |
| 20:12:42–20:13:34 | Four consumers staged and qualified |
| 20:13:39–20:14:11 | Consumers rebound, strict current proof, own timers restored |
| 20:14:24 | Final readback PASS |

The rebind restarts the RU HTTP and server-load services once; NL services were not restarted.
OWNER PID68800, zero restarts. The predecessor process is unchanged and ends at its own deadline.

## Checks

| Check | NL1 | NL2 |
| --- | --- | --- |
| Configuration, signature and device binding | 200, 1.443s | 200, 1.393s |
| TCP: HTTPS and expected egress | 2/2 | 2/2 |
| AWG: fresh handshake, DNS, HTTPS, expected egress | 2/2, 2/2 | 2/2, 2/2 |
| MESH: auth, HTTPS, DNS, expected egress | 4/4, 3/3, PASS | **auth only, 0/4 FAILED** |

- MESH NL2, 20:15:25–20:16:13: authentication and end-site TLS succeeded and data flowed, but the oldest
  packets were lost and confirmed only after up to16.7s, so the check ended first. The failure is retained.
- One separately declared window, 20:16:36–20:18:14, passed HTTPS4/4, DNS3/3, egress and18/18 same-session
  continuation at the unchanged8s limit, slowest4.482s. A passing window does not close NL2 MESH
  intermittency. MESH user traffic does not pass through OWNER; the cause is still open.
- Peers68/16, NL processes, enforcement bindings and43 local pins unchanged.
- These are server-side test-client checks from the laptop, not a phone or Russian-network result.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261223T2010Z/`. Phases are single-use;
after an uncertain result stop, read the status and reconcile, never replay. The predecessor is not a
rollback target after the rebind. A failure needs a new scoped successor from fresh prestate.
The OWNER unit is transient: a laptop reboot or the end of the user session stops it.

## First scheduled renewal through the new route

`scheduled-1798065437-0f78398ff90023ad` ran by its own timer at22:37:13–22:38:25UTC and finished `success`.
The strict read-only proof at22:38:56UTC returns `COMMITTED_CLEANED_CURRENT`: CRL27661, certificate valid until
24December02:37:43UTC, both NL configuration pins match. No client traffic was repeated after this renewal.
The route deadline is unchanged:24December20:09:59UTC.
