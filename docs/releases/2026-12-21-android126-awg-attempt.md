# One coordinated Android126 NL1/AWG attempt — 21 December 2026

## Preparation checkpoint, not acceptance

The owner now has access to the Russian phone and enabled online diagnostics and
technical information. Exactly the newly requested Support ID is used; its live
device identity is proven distinct from the earlier incident peer. Customer IDs,
keys, TCP identity and raw observations remain private and are not published here.
No Android development/build/install, configuration/profile/permission change,
service restart, rollback or relay/R2 work is authorized or performed.

At16:58:43UTC a read-only snapshot of current RU access, technical-metadata and
diagnostics stores was saved **before any requested connection switch**. The
technical ingestion authenticates the device proof against the report digest;
support snapshots are identity-bound opt-in reports. The owner-supplied Support
ID resolves uniquely to the registered device and NL1 assignment. Confirmation
of the physical phone screen is explicitly requested before starting the attempt;
remote server lookup alone is not represented as a visual phone inspection.

## Freshness and binding

- Technical source sample16:57:53.791UTC, received16:57:54UTC: enabled, beta126,
  version_code126, Android14, Wi-Fi, DISCONNECTED, transport NONE, attempt NONE.
- Its diagnostic field retains CANCELLED at16:46:36.205UTC. That event is older
  than the current sample and is **not** a fresh AWG attempt or proof of AWG failure.
- Support source sample16:54:21.318UTC reports DISCONNECTED/CELLULAR, not a new
  AWG transmission. A later receipt timestamp cannot refresh old MESH metrics or
  convert them into AWG diagnostics.
- NL1 peer registry has exactly one row for the actual device's AWG public key.
  Its decision record independently matches both that key and its separate TCP
  identity. No peer or identity is borrowed from the previous incident.
- Initial decision/applied state: registered=true, allowed=true, result=applied,
  reason=noncohort, revision0, observed state age0.32s. Existing listener UDP51823
  and external interface eth0 were obtained from actual configuration/routes.

## Bounded observation and coordination

Observer `fc-awg-observation-20261221t1658z.service` is a new **diagnostic-only**
transient unit, not a replacement or restart of a production service. MainPID2774421,
tcpdump2774432, confirmed active/listening at17:00:35.276UTC.

- Nominal window ends17:10:34.734UTC (20:10:34 Vladikavkaz),600s from observer start.
- Internal deadline terminates capture and writes final state; independent
  RuntimeMaxSec610, TimeoutStopSec6, KillMode=control-group, Restart=no bound cleanup
  even if the SSH session disappears. No observer is intended to remain afterward.
- Before/window/after samples record only the selected peer's latest handshake,
  RX/TX, endpoint, allowed IPs and actual admission state, approximately every5s.
- Capture is limited to UDP51823 on NL1 eth0, tcpdump short numeric metadata,
  non-promiscuous mode, snaplen64, at most100000 packets. No pcap or payload dump.
  Metadata for other peers on that listener remains private and unattributed.
- Packet attribution requires confirmed attempt information and/or a freshly
  authenticated target-peer endpoint. Time coincidence alone, an old endpoint,
  or a MESH-egress address is not proof of the phone's source or packet ownership.
- “Наблюдение готово” was sent only after the observer's ready receipt and tcpdump
  listener confirmation. Owner asked to verify phone Support ID/beta126, retain
  the same network, select NL1/AWG once for90s, try websites, disconnect, and report
  exact start/end and website result. TCP must not be mixed into this window.

## Pending result and cleanup verification

This checkpoint does **not** yet claim a completed phone attempt, attributable
packets/reply, fresh handshake, counter change or a diagnosed failure boundary.
Required next readback: confirmed attempt timings/sites, corresponding preserved
server samples and bounded packet metadata, fresh source-event times from the
phone reports, final observer receipt and inactive/absent observer/capture processes.
If the phone has not demonstrably sent packets, their absence on NL1 is not proof
of a network block. Separate TCP testing is considered only after saving AWG results.

Private local evidence: ignored `state-client-build/awg-attempt-20261221T1658Z/`.
Remote observation evidence: `/root/fc-awg-observation-20261221T1658Z/` on NL1.
Raw snapshots are retained rather than overwritten by later observations.

| Saved pre-attempt receipt | SHA256 |
| --- | --- |
| support-before.private.json | 202660baf48704e343f7ab209ea069bc4ed012e31fcdffd87297ce54d5c08b08 |
| nl1-before.private.json | dbb4f59a9e383eb133ec5a2a7e4abe149c59c9643cff106c676d1970ee13f7f7 |
| start.private.json | 05a9df4e2dcc13f12940ed80adcfdb5afc390f100e133e93a645f6617f2452b3 |

Only sanitized documentation is committed. This is an observation-preparation
checkpoint, not a release, rollback, connectivity PASS or completed incident.
