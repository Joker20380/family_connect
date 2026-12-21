# Android126 incident: address audit and narrow AWG observation

## Scope and provenance

Owner continuation from checkpoint eb5a9409 authorizes address-specific NL1/NL2 reads,
historical metadata comparison and one coordinated NL1/AWG attempt on the previous
Wi-Fi/beta126. No APK, service configuration, firewall, permission, registration, identity,
material, OWNER/agent/consumer binding, RU rollback baseline or MESH changes are authorized
or made. Production application RPCs are not replayed. Documentation follows the window,
not a pre-readiness checkpoint.

The address is read from the accepted private HTTPS receipt in
`state-client-build/ingress-report-observation-20261221b/`. Source observation is
18:48:11.598UTC, accepted receipt18:48:11UTC; report ID/digest/provenance are preserved
privately. It is the source of that HTTPS request, not a proven historical or current AWG
source. Shared NAT, changing egress and RU/NL routing differences remain relevant.

## Address-specific policy and route result

Fresh reads at19:09:43UTC on NL1 and19:09:45UTC on NL2 refresh the rules/sets needed for
the exact candidate, not the entire earlier hosting/cgroup inventory. Current RU
registration/support binding is unchanged; the selected signed catalog's actual AWG
endpoint agrees with NL1 fcopen31 UDP51823. TCP endpoint is443. NL2 likewise has fcopen31
UDP51823/TCP443. The separate NL1 fcawg31 UDP443 listener is not the selected path.

| Object and order | Applicability to the candidate source and outer VPN |
| --- | --- |
| NL1 inet f2b-table / f2b-chain input priority -1, handle4, addr-set-sshd handle2 | Set currently empty; candidate not a member. Rule is TCP22-only, not TCP443/UDP51823. |
| NL1 inet family_connect_ingress / input priority0 | Handle3 drops INVALID before handle4 established/related, handle8 TCP443 accept and handle10 UDP51823 accept. Normal new outer packets match port accepts; no source qualification. INVALID-state drop is not attributed without packet evidence. |
| NL1 inet family_connect_ams and family_connect_awg31 / input handle4 | Interface-qualified to fcams/fcawg31, not external eth0. Other base-chain traversal does not introduce an outer source deny. |
| NL1 ip filter / FORWARD handle55 to FCFRIENDS31 handles47–53, accept54 | Applies to inner fcopen31 forwarding and destination restrictions, not local delivery of outer UDP/TCP. |
| NL2 ip filter / FORWARD handle44 to FCFRIENDS31 handles36–42, accept43 | Same inner-versus-outer distinction; no outer INPUT/OUTPUT source-ban chain or set found. |
| OUTPUT and postrouting | No OUTPUT deny chain in either inspected ruleset. Source-qualified inner-network masquerades do not match the public outer server reply source. Legacy filter snapshots are empty. |

All literal/range/prefix address expressions and sets in the fresh nft snapshots are
compared to the candidate: no membership match, including containing subnets. No generic
counter delta is used as phone evidence. The earlier hosting-policy access limitation
remains; guest root does not prove provider ACL absence.

For both hosts, exact `ip -j -4 route get` uses the candidate destination and each actual,
locally bound external server source, separately with UDP sport51823 and TCP sport443.
Both succeed via eth0 with a gateway, without blackhole/unreachable/prohibit results.
Reverse lookups agree with eth0; policy rules remain local/main/default. AWG fwmark is
off. TCP/AWG processes share the inspected host network namespace; RPF remains loose.
This establishes a valid local return lookup, not remote delivery. Route/source details
and raw rules are private. No automatic unban or rule edit is performed.

## Historical candidate comparison

Seven saved AWG/TCP metadata files are scanned and duplicate text lines coalesced.
Original captures and previous UNKNOWN classifications are unchanged. Table aliases
replace full address-bearing tuples; the private table retains exact tuples/events.

| Time UTC | Server | Protocol | Directions / tuple | Exchange observed | Device attribution |
| --- | --- | --- | --- | --- | --- |
| Earlier AWG window17:00–17:10 | NL1 | UDP51823 | No candidate tuple | No match to the newly known address in saved metadata | No historical source proof |
| 17:34:28.544–17:37:51.784 | NL1 | TCP443 | Both; private aliases C1–C281, candidate source ports ↔ NL1:443 | 281 tuples have SYN/SYN-ACK/corresponding ACK, inbound data and server FIN; no outgoing payload observed | Current-IP candidates only; not authenticated phone sessions |
| No saved NL2 attempt capture in the selected evidence | NL2 | AWG/TCP | Unavailable | Not an absence-of-packets result | UNKNOWN |

TCP establishment or server FIN on these candidate tuples does not identify this phone,
prove VPN functionality or prove a device-specific failure boundary. Stock Xray auth
logs/StatsService remain disabled; no instrumentation change is made.

## Narrow observation and coordination

The existing peer observer is reused. Its filter requires either candidate source →
exact NL1 external address/UDP51823, or exact NL1 address/source UDP51823 → candidate.
Eight isolated offline filter cases pass locally and on NL1: both directions included;
other sources/destinations, wrong ports and TCP excluded. No packet payload is persisted:
tcpdump writes only terse timestamp/tuple/length metadata. Shared-NAT traffic can still
match this filter and is explicitly not authenticated device traffic.

Capture runs on eth0 in the verified host namespace. Target peer state is read from
fcopen31 only: handshake, endpoint, RX/TX, allowed IPs and the selected device admission
record. Full foreign peer output is discarded in memory. An independent systemd deadline
290s, stop timeout5s, KillMode=control-group, Restart=no, core limit0 and internal250s
window bound the own processes. Ready receipt requires the actual tcpdump listening
message, not merely a live PID. The exact requested invitation is sent after readiness.

Window **19:13:10.107–19:17:20.181UTC**, ready19:13:10.224UTC.85 samples cover before,
during and after; admission stays allowed/registered/applied and identity matches in all
samples. No peer read errors; handshake unchanged, RX delta0, TX delta0. Independent
post-window peer read agrees. No user start/result message is received in this window;
message times remain null. At window closure, phone attempt/site outcome were unconfirmed.
No automatic repeat is performed; the user is told the window has closed.

**Correction recorded19:31:06UTC:** the user explicitly confirms that nobody pressed
Connect during19:13–19:17UTC. Classification is **NOT_ATTEMPTED**, superseding the initial
PHONE_ATTEMPT_UNCONFIRMED label. Sites were not measured; unchanged peer counters are not
evidence of a failed attempt. Original receipts are preserved, with a separate private
`user-not-attempted.private.json` clarification. This does not invalidate the address audit
or erase the independently observed capture defect.

## Capture limitation and isolated shutdown check

Live capture exits0 with **0 packets captured,11 received by filter,0 kernel drops**.
The metadata file contains only a blank line. Thus there is no decoded tuple proving
incoming UDP or an outgoing response, but this is **not conclusive packet absence**.
The aggregate filter count provides neither direction nor device identity.

A short synthetic-only ephemeral-loopback test, after the operational window, checks
the discrepancy without contacting production endpoints or requesting another VPN attempt:

| Case | Synthetic datagrams sent | Decoded / filter counter / kernel drops |
| --- | --- | --- |
| Empty | 0 | 0 / 0 / 0 |
| Normal buffered capture,1.3s flush | 2 | 2 / 4 / 0 |
| Buffered capture stopped after0.05s | 2 | 0 / 4 / 0 |
| Immediate-mode capture stopped after0.05s | 2 | 2 / 4 / 0 |

This reproduces an unread buffered shutdown tail; it does not prove that the live11
counter entries were target datagrams or that this exact mechanism explains all of them.
Zero kernel drops alone is not a completeness guarantee. Initial test readiness polling
hit Python's buffered stderr/select mismatch; its child was closed in finally. The corrected
unbuffered test completes all four cases, each capture child exited0. No production service
is restarted. The executed observer source is retained byte-for-byte; only the local future
variant adds `--immediate-mode`, with the same eight filter cases rechecked. This variant
is not deployed and no second live window is started.

## Cleanup and conclusion

Independent cleanup at**19:17:21.780UTC** confirms observer2941450 and tcpdump2941455 absent,
unit collected/inactive/dead and cgroup absent. Selected seven production file hashes and
TCP/AWG/paid-watch unit PID/invocation/ExecStart/status/NRestarts match preflight. Existing
OWNER transport/agent, consumer bindings, RU baseline and MESH are not modified; this
block does not claim a new full MESH functionality qualification.

- Applicable normal outer source ban or local return-route error: **not found**.
- Incoming candidate UDP / same-tuple outgoing response: **not demonstrated; capture
  completeness limitation retained**, not definitive absence.
- New handshake for the confirmed peer: **no**. Peer data counters: **no change**.
- Sites on the phone: **not measured — NOT_ATTEMPTED**, confirmed by the user afterward.

First defective VPN boundary is not established; this window was not a VPN attempt.
No unsupported operator/RKN attribution, delivery claim or automatic retry.

Private evidence: `state-client-build/awg-source-window-20261221/`.
Final receipt SHA256 `45b5e4b2d475e0e6b3d2954d4204c255c18bd63f502361d9b717f9a96a79cc87`.
Isolated shutdown result SHA256 `40032d9f6ec1712b0910971268cc553477c2569aa7ac3a7aa685cd4f88ae1df0`.
Addresses, full tuples, report IDs/digests, identities and raw snapshots stay out of Git.

## Corrected observer preparation — not started

At19:32:59UTC the reused observer is **PREPARED_NOT_STARTED**, with `--immediate-mode`,
the same exact bidirectional source/UDP endpoint filter and target-only peer/admission
sampling. No SSH, remote command or live capture is executed during this preparation.
No APK/version/deployment/rollback change is made; prior operational evidence stays intact.

- Eight synthetic offline pcap filter cases pass, including both directions and unrelated
  source/endpoint/protocol exclusions; filter compilation also uses offline stdin, not an
  implicit live interface.
- Nine local tests pass: fresh-message gate, wrong/stale/future/invalid receipt rejection,
  identity/source mismatch, replay refusal, launcher rejection before any subprocess,
  original finalizer with fake graceful/timeout/already-exited children, and structural
  readiness/deadline/collector checks. No real capture is used for these tests.
- Startup requires a fresh user-chat receipt for **«Человек у телефона, готов подключаться»**
  (maximum120s old). The current instruction quoting this future phrase is not that receipt.
  Missing receipt stops before SSH; an exclusive launch claim prevents blind replay.
- Future startup rechecks selected production hashes, actual process namespaces, sourced
  route/interface and target identity/allowed/registered/applied state. Ready receipt must
  include actual listening acknowledgement, active observer PID and live owned tcpdump
  child. Only then immediately announce **«Нажимайте Подключить: NL1 → AWG»**.
- Internal250s and independent systemd290s plus5s stop timeout retain the five-minute
  bound. Collector targets the same new own unit/directory and checks process/cgroup cleanup.
  Message receipt times remain separate from unknown actual tap times; shared NAT remains
  a flow-attribution limit, with fresh target handshake evaluated independently.

Private preparation: `state-client-build/awg-source-window-20261221-prepared/`.
Preparation manifest SHA256 `3f4dce057fd5e9f68941600f6ccffc1e8dc5f863a73800ec68cba1fe041d5800`.
Activation receipt, launch claim and live ready/final receipts are absent. Next action is
waiting for the fresh human-ready message, not starting capture or another VPN attempt.

## Corrected live window after fresh human readiness

The preceding preparation state is historical. The owner subsequently sends explicit
human-ready intent, with a missing final letter in the requested phrase. Raw wording and
the typo normalization are both retained in the private activation receipt; local processing
time is not represented as a phone tap time. The gate is consumed once, with no replay.

Preflight selected hashes, process namespaces, sourced route/interface, target identity
and applied admission pass; eight offline filter checks pass on NL1. Actual tcpdump
listening, active own unit and owned live child are confirmed. The immediate notice is
«Нажимайте Подключить: NL1 → AWG», requesting one60s attempt/site check on the prior Wi-Fi.

Window **19:36:48.304–19:40:58.368UTC**, actual ready **19:36:48.422UTC**. The reused
observer runs with immediate mode and the qualified bidirectional candidate/exact UDP
endpoint filter on eth0.85 target samples cover before/during/after; all identity and
allowed/registered/applied checks pass, peer reads succeed, capture is alive in every
window sample. Target handshake stays unchanged, RX/TX deltas both0.

Capture exits0: **0 captured,0 received by filter,0 kernel drops**, no metadata lines.
Thus neither incoming candidate UDP nor a corresponding outgoing response is observed
in this window/filter. Unlike the first window, no filter-versus-decoded discrepancy is
observed. This does not prove phone emission, unchanged AWG source, packet absence outside
the filter, or an operator block. The source remains the accepted18:48UTC HTTPS candidate.

User messages «подключил» and «не было связи. все так же» are processed after closure,
preserved in order in a separate private receipt. Exact message-receipt timestamps are
not exposed; processing time is recorded, not substituted for receipt/tap time. Classification:
**USER_REPORTED_ATTEMPT_TIMING_UNCONFIRMED**, result **NO_CONNECTIVITY_UNCHANGED**. Actual
tap time/window overlap is unconfirmed; sites are not separately reported for this attempt.
Do not reclassify the earlier19:13–19:17UTC NOT_ATTEMPTED window.

Independent cleanup **19:41:00.103UTC** confirms both own PIDs absent, cgroup absent,
unit not-found/inactive/dead, MainPID0. Independent target peer read matches the final
sample; admission remains allowed/registered/applied with unchanged decision, differing
only in applied.observed_at. Seven selected production hashes remain unchanged. No
production service restart, configuration/firewall/permission/identity/registration change,
APK, rollback or further attempt is performed. Existing OWNER/consumer/RU/MESH bindings
are not modified; this is not a new full MESH functionality qualification.

- Applicable local source prohibition/return-route error: none found in the retained
  source-specific audit; startup sourced route/interface check also passes.
- Incoming candidate UDP / corresponding outgoing response: not observed under the filter.
- Fresh target handshake / peer RX or TX increase: none.
- Phone connectivity: user reports no connection; site result not separately confirmed.

First defective VPN boundary remains unproven. Exactly one missing observation is a
**device-bound, timestamped trace of actual AWG emission correlated with the server window**.
No automatic repeat is scheduled. Final private receipt SHA256:
`12648d5f2c45ea604a749c976fb75c84a2ab7fac00aca4610d5b7a642d938e87`.
Evidence remains in `state-client-build/awg-source-window-20261221-prepared/`, including
separate activation, ready notice, original final receipt, user result, analysis and
independent admission readback. Addresses, identities and raw network metadata stay private.
