# MESH stopped: the control route expired — 28 December 2026

Task `OWNER-SUCCESSOR-8-20261228`, reported by the owner («меш», «остановлен»). **RECOVERED at 12:31 UTC.** Not a release:
no application, catalogue, key, device or registration changed.

## What happened

The seventh control route (`recovery-20261227-095723-e2eeb0de`) ended at 09:29:59 UTC as planned. The eighth successor
had to be made before 09:00 UTC and was not: it is made by hand in a Claude session on the owner's laptop, the
session was idle and nothing started it. This is an operator miss, not a fault of a server or of the laptop network.

| UTC | Observed |
| --- | --- |
| 07:56 | Last scheduled renewal `scheduled-1798444574-a1efe5a6e92d710f`, leaf and revocation list 27698 valid for four hours |
| 09:29:59 | Route ended; the OWNER unit on the laptop exited. Renewal and directory sync on RU fail with exit 226 from here on |
| 11:56:45 | Leaf and revocation list expired |
| 11:59:49 | MESH gateway stopped on NL1 and NL2 (start limit, six attempts) |
| 12:27 | The settings service on RU answers the configuration request with 503 for both NLs (challenge 200). When this began was not measured; the service had no route to the NLs since 09:30 |

AWG and TCP on both NLs were not interrupted for connected devices (units active throughout, peers 74 and 18).
A device that needed fresh settings in this window could not get them. NL directories were still valid (until 14:57 UTC).

## What was done

| UTC | Step |
| --- | --- |
| 12:26 | Read-only snapshot of RU, NL1, NL2 and of the expired OWNER unit |
| 12:27:01 | Plan `recovery-20261228-122701-bc5c3704`, sha256 `0831cb4f701072586de9601d0de9b8a74fc67a41ad438996a507c628b1ff15f6`, ends 29 December 12:19:59 UTC; refusal cases PASS, 43 local pins unchanged |
| 12:27:31 | Admission in the expired-predecessor form: the old OWNER unit must be failed and past its end; the strict check must refuse with `LEAF_EXPIRED_OR_FUTURE` and is recorded as a refusal, not turned into a pass |
| 12:27:32–12:27:46 | New route, grants and OWNER installed and verified |
| 12:27:46–12:28:37 | Four consumers on RU staged and qualified |
| 12:28:54–12:29:28 | Consumers rebound (own hold of the two timers) |
| 12:30:24 | `family-connect-credential-renewal.service` started once by hand: the timers were held by the handover, and they are released only after a strict proof, which needs new material |
| 12:31:25 | Gateways started again by the renewal on both NLs |
| 12:31:52 | Renewal `scheduled-1798461024-58953719b9cfc881` `COMMITTED`, revocation list 27699 |
| 12:31:57 | Strict three-node check `COMMITTED_CLEANED_CURRENT` |
| 12:32:38 | Own timers restored after the strict proof |
| 12:32:49 | Final readback PASS: consumers bound to the new route, both timers active, peers 74/18, both gateways run binary `b5a54183…`, new OWNER active with zero restarts, public status 200 |

No publisher was needed, unlike [26 December](2026-12-26-mesh-expired-material.md): the directories had not expired, and
the renewal accepts an expired leaf as predecessor. The tools are those of the seventh successor with the ports
swapped back to 58212/58196; `operate.py` differs from the live form only in the predecessor and strict conditions
named above (the live form is kept beside it), and the final readback does not require the gateway unit to be the
one of the snapshot, because the gateways had to start again.

## Checks after

With the current test device: configuration 200 and verified for both NLs; TCP 2/2 and 2/2; AWG 2/2 DNS and 2/2
HTTPS with the expected egress on each NL. MESH in the test container: NL1 3/3 DNS, 4/4 HTTPS, expected egress.
NL2 at 12:34 UTC passed DNS 3/3 and HTTPS 4/4 but its egress probe failed once (`end-site TLS handshake failed`);
the whole check repeated at 12:35–12:37 UTC passed on both NLs. Not checked: a phone.

**First scheduled renewal through the new route, read 15:17:09 UTC:** `scheduled-1798470932-bb958aae12eafc46` is
`COMMITTED_CLEANED_CURRENT`, revocation list 27700, read through both NL gateways. The timers work by themselves again.

## Open

- **The cause stays.** The route lives at most 24 hours and is renewed by hand from the laptop. A reminder is set in
  the running session for 29 December 09:07 local; it exists only while that session is open. A permanent place for
  the route, or a renewal that does not need a person, is the owner's decision still not taken.
- Next: ninth successor before 29 December 12:19:59 UTC (13:19:59 Brussels).
- Rollback is not applicable: the predecessor has expired. If the new route fails, make another one the same way.

Private evidence: `/mnt/data/family-connect-work/owner-successor-20261228T1240Z/` and
`/mnt/data/family-connect-work/mesh-expired-20261228T1230Z/`.
