# Finite OWNER successor — 23 December 2026

Task `OWNER-SUCCESSOR-20261223`, selected by the owner («давай по порядку») before the previous
deadline23December20:09:59UTC. **INSTALLED / scheduled renewal through the new route PASS /
AWG, TCP and configuration PASS on both NLs / MESH NL1 PASS, MESH NL2 first check FAILED (DNS2/3).**
This is again a finite laptop- and agent-dependent path of at most24hours, not permanent management.

**New deadline: OWNER24December13:49:59UTC (14:49:59 Brussels); transport and grants13:50:00UTC;
HTTP stops dispatch13:49:30UTC.** A further successor or a permanent custody decision is needed before it.

## What changed

Operation `recovery-20261223-135827-d7e9c1eb`, plan SHA256
`dd31111ccd9b80ede42c474b260a4fea2f4dfe4db1e8faa420c55440f96e2113`, predecessor
`recovery-20261222-202003-6d0d28a6`. The retained finite procedure was reused: only predecessor bindings
and loopback ports (57212/57196) changed in the builder; service, verifier and observer files are
byte-identical. No key, identity, database, policy, enforcement or timeout change.

| UTC | Step |
| --- | --- |
| 13:56–13:58 | Read-only prestate and strict current proof; bundle, plan and six refusal cases |
| 13:58:59 | First admission refused `WRITER_ACTIVE`: ordinary directory sync was running; no effects |
| 13:59:16 | Admission PASS after that sync ended |
| 13:59:41–13:59:52 | New route, grants and OWNER installed next to the live predecessor and verified |
| 13:59:55–14:00:53 | Four consumers staged and qualified |
| 14:01:03–14:01:29 | Own timer hold, consumers rebound |
| 14:01:45 | Strict current proof, own timers restored |
| 14:21:50–14:22:59 | Ordinary scheduled renewal through the new route succeeded |

The rebind restarts the RU HTTP and server-load services once; NL services were not restarted.
OWNER PID3849981, zero restarts. The predecessor process was unchanged at the14:01:58 readback and ends
at its own deadline with its own cleanup.

## Verifier pins after the MESH frame change

The strict verifier still carries the node-config pins from before the
[frame build](2026-12-23-mesh-boot-recovery.md). The private `transition.py` applies the same rule as that
operation: for the exact unchanged strict program and the exact old pin it supplies the new pin taken from
the prepared and installed receipts. An observed hash is never accepted. The predecessor had one restart
at01:08UTC; its process check compares with the captured state instead of requiring zero.

## Checks

| Check | NL1 | NL2 |
| --- | --- | --- |
| Configuration, signature and device binding | 200, 1.682s | 200, 1.827s |
| TCP: HTTPS and expected egress | 2/2 | 2/2 |
| AWG: fresh handshake, DNS, HTTPS, expected egress | 2/2, 2/2 | 2/2, 2/2 |
| MESH: auth, HTTPS, DNS, expected egress | 4/4, 3/3, PASS | 4/4, **2/3 FAILED**, egress not reached |

- MESH NL2, 14:04:04: one AAAA query exceeded5s, the other two took2.1s. The failure is retained.
  One separately declared window then passed the initial checks and18/18 same-session continuation at the
  unchanged8s limit, but the slowest samples were7.331s and6.676s. That is almost no margin: a passing
  window does not close NL2 MESH intermittency. MESH user traffic does not pass through OWNER, so this
  result is not attributed to the switch; its cause is still open.
- The first AWG attempt never started: the copied worker file was0600 and unreadable in the container.
  After correcting that local mode both nodes pass; the first result is retained.
- After the scheduled renewal: strict `COMMITTED_CLEANED_CURRENT`, operation
  `scheduled-1798035710-71a88e2696eb32cd`, CRL27658, leaf expiry18:22:19UTC. MESH traffic was not
  repeated after it.
- Peers68/16, NL processes, enforcement bindings, gateway sources and43 local pins unchanged.
- These are server-side test-client checks from the laptop, not a phone or Russian-network result.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261223T1356Z/`. Phases are single-use;
after an uncertain result stop, read the status and reconcile, never replay. The predecessor is not a
rollback target after the rebind. A failure needs a new scoped successor from fresh prestate.
