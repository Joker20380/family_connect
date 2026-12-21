# One coordinated Android126 NL1/AWG attempt — 21 December 2026

## Observation complete, connectivity not accepted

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

## Observed attempt and result

The owner's start notification was observed locally at17:06:19UTC. This records
notification receipt, **not** an independently measured phone-tap time. One90s
attempt was requested, with no automatic retry. At17:07:58UTC the owner was asked
to disconnect and report websites. The subsequent owner report is **no connectivity**;
exact start/stop and specific sites remain unspecified. Subsequent owner confirmation
binds the physical phone Support ID and the on/no-response screen to this same attempt.

- All122 samples from17:00:34.734 to17:10:34.734UTC match the selected AWG/TCP
  identities and registered/applied/allowed admission; all peer reads succeed.
- Last target handshake remains20 December14:19:12UTC throughout. No fresh
  handshake or endpoint change. RX remains6679987304 bytes, TX33593907652 bytes:
  deltas **0/0**, including the before/window/after samples.
- Whole-listener metadata contains7098 packets:775 incoming,6323 outgoing,
  one remote tuple, zero kernel drops. It does not match even the target's stale
  endpoint. These are **not attributed to the phone**: no fresh authenticated
  target endpoint or confirmed phone transmission/tuple establishes ownership.
  Target packets and a corresponding server response therefore remain unproven,
  rather than reported as either confirmed absent or an identified blocked flow.
- Authenticated source samples17:07:53.959UTC and17:09:59.476UTC, received
  17:07:54/17:09:59UTC, show beta126 on Wi-Fi, preference AWG, DISCONNECTED,
  transport NONE, attempt NONE, gateway UNKNOWN. These are state snapshots,
  not a continuous phone event trace and not proof that no attempt occurred.
- CANCELLED remains the old16:46:36.205UTC event. Support source sample remains
  16:54:21.318UTC. Neither old support/MESH data nor newly received technical
  snapshots demonstrate AWG packet emission during this attempt.

**Boundary:** connectivity failure is user-reported, but the available evidence
does not distinguish phone initiation/emission, intervening network, or delivery
before authenticated peer acceptance on NL1. No source-IP, operator filtering,
OWNER failure or server admission denial is established by this observation.
Separate TCP testing was **not performed**. Phone-screen clarification is recorded
below; it does not authorize silently repeating the attempt or changing configuration.

### Phone-screen clarification and fresh readback

Owner subsequently reports **tunnel on**, with **AWG / no VPN response** below it.
This is retained as a user-observed screen state, not replaced by the server's
DISCONNECTED report. The owner then confirms that these indicators were visible
**during the attempt**, not currently, and explicitly confirms the requested phone
Support ID. Device/screen clarification is complete; exact tap/stop times are still
unspecified. This is owner confirmation, not an independently inspected screenshot.

Read-only inspection of the published beta126 source
ba3e93703d407c945350c1187e3738d25a3c9eab distinguishes these indicators:
ConnectionService.start marks the explicit transport on after engine.up;
ConnectionService.probe keeps status on while mapping VpnHealth.check failure to
health unavailable. VpnHealth checks DNS through the VPN or engine probe path;
failure also includes unavailable network/probe errors, not only a received timeout.
Therefore this UI does not establish a fresh server handshake or phone UDP emission.
This inspection does not resume Android development or change installed software.

A separately retained authenticated source sample17:17:21.993UTC still reports
AWG preference, Wi-Fi, DISCONNECTED/attempt NONE. Source metadata maps on to CONNECTED,
so this is not merely the normal representation of on-but-unhealthy. However, the
owner's timing clarification means the later sample and earlier screen must not be
treated as simultaneous contradictory observations. Neither a telemetry/client bug
nor use of a different phone is established. The old CANCELLED
and support source-event times remain unchanged. No new capture, connection attempt,
TCP test, configuration change or restart is performed for this follow-up.

## Cleanup and preservation readback

Observer final receipt17:10:34.796UTC: normal deadline exit, no stop signal,
tcpdump exit0. Independent readback confirms the collected transient unit
LoadState=not-found, ActiveState=inactive, MainPID=0 and both original PIDs absent.
Capture stayed below its packet cap and reports zero kernel drops.

SHA256 values of server.conf, settings.json, awg, amneziawg-go and
transport-enforcement.json match the prestate. Canonical production units
family-connect-friends-awg, family-connect-friends-tcp and family-connect-paid-watch
retain their original invocation IDs/PIDs, active state, NRestarts0 and exit status0.
An initial cleanup receipt also queried two nonexistent shortened service names;
those results are not production status evidence. Separate exact canonical-unit
readbacks, including cleanup-canonical.private.txt, establish preservation.
No production configuration, profile, identity, permission or service was changed.

Private local evidence: ignored `state-client-build/awg-attempt-20261221T1658Z/`.
Remote observation evidence: `/root/fc-awg-observation-20261221T1658Z/` on NL1.
Raw snapshots are retained rather than overwritten by later observations.

| Saved pre-attempt receipt | SHA256 |
| --- | --- |
| support-before.private.json | 202660baf48704e343f7ab209ea069bc4ed012e31fcdffd87297ce54d5c08b08 |
| nl1-before.private.json | dbb4f59a9e383eb133ec5a2a7e4abe149c59c9643cff106c676d1970ee13f7f7 |
| start.private.json | 05a9df4e2dcc13f12940ed80adcfdb5afc390f100e133e93a645f6617f2452b3 |
| final.private.tar | 26e10c9a07f2f5a4b38c06b6a7122bb88779624078edc0af724fcba5fa21fa98 |
| support-after.private.json | 89c5eaad9184eed0c9d5b1b52f4e81a59e14666a109853cf73e65554949ae2a1 |
| cleanup-canonical.private.txt | 7056f541da67d2b4771a71b0db277ae057f5a7638ec55407a4b3c28fb64375c4 |
| user-outcome.private.json | 226a329e00290232414bd0bb0b89f3c4ae74f513e830020ca4521456bacc8552 |

Only sanitized documentation is committed. This is a completed bounded observation
with user-reported connectivity failure, not a release, rollback, proven network block,
connectivity PASS or resolved incident. Existing beta126 and the previously restored
RU baseline remain in use; no version/public artifact changes or new rollback path.
