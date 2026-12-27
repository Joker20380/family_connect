# Sixth finite OWNER successor and a new test device, 26 December 2026

Task `OWNER-SUCCESSOR-6-20261226`, approved by the owner. **INSTALLED. Configuration, AWG, TCP and MESH PASS on both NLs.** Still a path of at most 24 hours
through the owner's laptop, not permanent management.

**New deadline: OWNER 27 December 18:59:59 UTC (19:59:59 Brussels); transport and grants 19:00:00 UTC; HTTP stops dispatch 18:59:30 UTC.** The tools refuse to start
with less than 30 minutes left on the predecessor.

## The route

Operation `recovery-20261226-191336-b8be9788`, plan SHA256 `e33bd0e4364d73deed32de8cf90131107ca895319e810f2bef0c1f13e7c802e3`, predecessor
`recovery-20261226-055043-7289f383`. The procedure of the [fifth successor](2026-12-26-owner-successor-5.md), loopback ports 58212/58196. The tools know the
gateway installed on NL2 the same morning (`b5a54183`); NL1 still has `ecd2654e`.

| UTC | Step |
| --- | --- |
| 17:39 | Tools derived. The strict check refused with `NODE_CONFIG_CHANGED`: it loaded the predecessor's description of the nodes. Corrected, PASS |
| 19:09:50-19:11:11 | A scheduled certificate renewal through the old route, success, CRL 27684 |
| 19:13:36-19:13:43 | Plan between two directory syncs; six refusal cases, configuration and TCP PASS; a fresh snapshot of the state after the renewal |
| 19:14:21 | Admission PASS |
| 19:14:22-19:14:33 | New route, grants and OWNER installed next to the live predecessor |
| 19:14:33-19:15:27 | Four consumers staged and qualified |
| 19:15:57-19:16:28 | Consumers rebound, own timers restored |
| 19:16:41 | Final readback PASS: strict current proof, peers 70/17, the old OWNER unchanged |

After the change: configuration 1.5 and 1.3 s, TCP 2/2 and 2/2, AWG 2/2 DNS and 2/2 HTTPS on each NL. **The first MESH check failed on NL2:** connected, 3 requests of
4; `example.com` closed its stream without an answer. Repeated five times on both: 9 of 10 complete, the tenth had the same failure of the same site on NL1, which has
another gateway. So it belongs neither to the route nor to the new gateway; its cause is not established. **Not yet seen:** a scheduled
renewal through the new route, expected about 21:55 UTC.

## The test device

The private key of the operator's test device `fleet-mesh-probe-1` had been printed in a local log. The owner approved its replacement. It was an internal device, no client.

1. A new device (`05ec15cb`): keys made on the laptop and kept there, one single-use invitation.
2. Configuration, TCP, AWG and MESH (4/4 HTTPS, 3/3 DNS, expected egress) PASS on both NLs.
3. The old device revoked at 19:29 UTC. Exactly one row changed: 86 devices, revoked 4, then 5.
4. The registry refuses the old device. A minute later both AWG gateways had the new peer and not the old one.

**The last MESH certificate of the old device is valid until about 23:10 UTC** and enters the revocation list with the next renewal, about 21:55 UTC. It gets no new one. To be read
back after that renewal. A revocation cannot be taken back.

**Read back 26 December 22:08 UTC, reading only.** The scheduled renewal of 21:55:00-21:56:11 UTC went through the new route: operation
`scheduled-1798322100-cd957127616871f7`, `COMMITTED_CLEANED_CURRENT`, the unit `Result=success`, status 0; revocation list 27685, the leaf until
22:55:30 UTC, headroom 5503 s; `family-connect-friends-http-candidate` active. The certificate of the old test device is in the revocation list
of RU (`True`), and neither NL has its AWG peer; the new device is a peer on both. Private evidence: `strict-post-renewal-*.private.json`.

## Recovery

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261226T1745Z/`, `/mnt/data/family-connect-work/test-device-20261226/`. Phases are single-use; after an uncertain result
stop, read the state and reconcile, never replay. The OWNER unit is transient: a reboot of the laptop, the end of the user session or a night without network stops MESH.
