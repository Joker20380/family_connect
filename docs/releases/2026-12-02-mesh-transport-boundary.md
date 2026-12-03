# MESH restoration continuation — controlled transport boundary,2 December2026

Current addendum: existing RU remains the primary maintenance host. The new
[paired UDP result](#existing-ru-udp-addendum--3december1206utc) and prior
[exact reverse establishment/reconnect diagnostics](#reverse-establishment-and-reconnect-addendum)
are ready for an operator; the [server relay contract](../operators/mesh-service-relay-contract.md)
is a fallback only. No request has been sent. Current material/user-path details are in the
[3December12:39 readback](2026-12-03-mesh-hosting-access.md). The18:26 record below is historical.

## Hosting access handoff — 3December12:44UTC

**Ready to send, NOT sent.** No new delivery experiment or provider mutation in this iteration.
The bounded check of supplied access found strict-pinned guest SSH and Family Connect application
credentials, **not an authenticated hosting panel/API account, session or network-control endpoint**.
This does not prove that the owner lacks such an account. The signed NL2 enrollment names
`trainhosting/amsterdam`; it does not establish current panel access or independently identify the
NL1/RU retail accounts. RIPE allocation labels do not identify a responsible operator or failing hop.
Do not pass local Family Connect console credentials to a provider or guess panel/API addresses.

**Текст обращения оператору сети хостинга:**

> Просим локализовать потерю UDP между принадлежащими нам VPS:
> RU185.251.89.19:51871 ↔ NL1 185.10.158.212:51871 и NL2 185.10.158.196:51871.
> Окно: 2026-12-03 12:06:05.288564–12:06:43.346336 UTC.
> От каждого NL все8 запросов получены RU. На RU guest egress записаны8 исходных
> пакетов и8 соответствующих ответов каждому NL; на обоих NL guest ingress —0 этих пакетов.
> Пакеты141 байт, сопоставлены по nonce/sequence и payload hashes; capture drops отсутствуют.
> Нужна проверка provider firewall/security groups/ACL и flow/drop events для точных peers,
> а также прохождения на RU vNIC/vSwitch egress и NL vNIC/vSwitch ingress/межоператорском пути.
> Просим указать конкретный drop point/rule либо согласовать окно с этими дополнительными
> точками наблюдения. При наличии действительно назначенного альтернативного адреса/маршрута
> просим сообщить его binding. Общую защиту/default routes/VPN-профили менять не требуется.
> Парные PCAP и filter prestate сохранены; готовы предоставить относящийся к окну материал
> по согласованному защищённому каналу. Причина и ответственный участок пока не установлены.

Required next actor: **hosting network/NOC for the actual RU and NL accounts**, with access beyond
guest root/console to the pertinent ACL and vNIC/vSwitch observation. NL2's supplied enrollment names
TrainHosting; owner must identify/authorize the actual account scopes for the other hosts rather than
infer them from IP allocation. Alternatively supply the already authorized **actual panel/API URL,
account/project/server IDs and secure access reference**; never post passwords/tokens in the ticket.
An ordinary guest SSH/VNC login alone is not the missing upstream access.

No identical probe until a concrete configuration/route change or an operator-coordinated window
adds observation. UDP51871 diagnostic listeners/rules are already removed; coordinate any new bounded
guest setup with prestate/cleanup rather than expecting a permanent listener. There is no basis yet
for a specific safe provider-rule edit, a WireGuard installation, or attribution of historical failure.
The original paired evidence immediately below remains unchanged. Current OWNER permission ends
16:45UTC; forwarding stops16:44:59UTC and has Restart=no. Preserve it until replacement acceptance;
provider escalation by itself does not extend that permission or install automatic recovery.

## Existing RU UDP addendum — 3December12:06UTC

**Unsent operator handoff.** Investigate/restore bidirectional delivery for the explicitly selected
management endpoints **RU185.251.89.19:51871/UDP ↔ NL1 185.10.158.212:51871/UDP and
NL2 185.10.158.196:51871/UDP**, including replies to NL-originated traffic. Do not blanket-open a
firewall, change default routes or reuse user VPN profiles. This is a new bounded UDP observation,
not an inference from previous TCP failures or proof that all UDP/alternative routes fail.

At12:06:05.288564–12:06:43.346336UTC each NL sends8 nonce/sequence-correlated141-byte requests:
4 at one-second intervals,32-second quiet interval, then4 more. All8 from each NL are captured at
RU ens3 and accepted by the exact-peer diagnostic. RU emits8 originals plus8 matched replies to each
NL; none appears in either NL eth0 ingress capture. Each NL capture contains only its8 outgoing packets.
RU captures48 packets; independent payload hashes/sequence comparison and no capture drops verified.
Correlation nonce SHA256 `5247db957bc3beb62df326747423255965f2fdc750c5167c888324c5dc457b49`.
This verifies packet correspondence, not cryptographic tunnel authentication.

Dedicated invocation IDs: RU `a268630eb173499d9f88cd6e1acf5998`, NL1
`d14fb1982a9c48f281e7aae68783b807`, NL2 `ce182222e61743299cffc108847a66d3`.
PCAP SHA256: RU `b6e1e11d2f4af6986472f69467d5e18d6b34115f4dc7ba6649e7a4822b7fc99e`,
NL1 `036a9f259d509b93544a8757f372973efe08fe5b97cf598b1072c81d8be1e140`,
NL2 `b9cd655034d720ecdcec67c3e1b1292ffdd054c308c9f364fe4adca2b2bf67f6`.
Captures/source/result remain private on the corresponding node under
`/root/fc-mesh-udp-20261203-1205`; sanitized [receipt](2026-12-03-mesh-ru-management-udp.receipt.json)
binds independent readbacks. All units exit0/inactive and listeners disappear. Exact temporary RU
two-source INPUT accepts and NL1 one-source ingress accept are removed; original rules match prestate.
NL2 needed no rule. No permanent tunnel/key, forwarding, consumer or MESH change was made.

**Known boundary:** RU guest-interface egress capture → NL guest-interface ingress capture.
**Unknown:** failing hop/device/policy/provider, and the original historical outage cause. Reverse
delivery is still absent after an NL-originated request and after the pause. A new secure tunnel
cannot pass bidirectional/loss-recovery acceptance on this evidence; do not reinstall the same failed
reverse candidate or probe identical inputs repeatedly without a concrete change.

Fresh assignment inventory provides no ready alternative: RU has public IPv6, NLs do not; their
private VPN addresses are not independent management routes. A genuinely assigned alternative address
and route is acceptable instead of repair. A separately supplied always-on/access-pinned relay is a
fallback, not required procurement. RU retains coordinator/authority/signing and RPC keys/state.

Current natural11:52 renewal is COMMITTED/CLEANED all3 via OWNER; floor27499, leaf/CRL15:52:40UTC.
OWNER remains active but Restart=no, stop16:44:59UTC, route/owned grants16:45UTC. Repair/qualification
must not consume that finite window into another predictable expiry. No provider message was sent.

## Original18:26 checkpoint — historical

**18:26UTC /19:26Brussels: NOT RECOVERED.** Both NL gateways remain failed/PID0; no real
automatic renewal or manual recovery has completed. Feature source is c1ada10d452fed6093c47685cf0dc521b6b34aa5.
This continues the [readback incident](2026-12-02-mesh-renewal-readback.md), not support75 delivery.
[Immutable receipt](2026-12-02-mesh-transport-boundary.receipt.json).

## Additional natural failures and fresh state

| Invocation | Start UTC | FAIL_CLOSED receipt UTC | Unit exit1 UTC |
|---|---|---|---|
|51831e55a3c6479c89039a8ac869de99 |18:09:42.334171 |18:10:36.609611 |18:10:36.802495 |
|c48b2927a69848bda4153e2f050de737 |18:24:42.584030 |18:25:45.023895 |18:25:45.185053 |

Both report REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED, automatic_retry=false and alert delivery
UNAVAILABLE. Their operation IDs and exact failing phases are not logged and remain UNKNOWN.
These are failures12/13; original receipts, including the initial six failures, are not rewritten.

Independent strict-pinned node reads18:26:09–18:26:10 verify absent ownership and only
operation.lock/completed.json in current node state. Profiles, directories, CRL, completed ledgers
and verified terminal archives match18:11 prestate on all three nodes. Coordinator remains the
historical COMMITTED/CLEANED owner-live-mesh-20261202-directory-recovery, never replayed.
Runtime inventory e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc, interpreter,
controller configuration and SSH bindings remain unchanged. Live RU database immutability is
not asserted. CRL/floor27493 and leaf expiry remain16:45:45UTC; authority signatures are valid
through2027-01-16 22:36:48UTC. No offline-authority workflow is warranted by these leaf/CRL expiries.

## Bounded read-only discriminants

Eight public-gateway calls use the actual RU renewal UID/GID0, hardening, writable allowlist,
existing pinned key/known_hosts, forced command and installed3-attempt SSH wrapper. Source-bound
diagnostic script88d69acae5502ab16093ac8031f073fbe10c42dc6db13db99a56de42f32bc332 changes only
IPQoS=none on four experimental calls, interleaved with four baseline calls. Baseline passes2/4;
experimental calls fail4/4. All six failures have exit255, empty stdout and connection-timeout
stderr. Successful replies pass existing RPC source/action/operation bindings. This rejects the
IPQoS mitigation in this sample; it does not prove a universal network cause. No diagnostic
option is installed in the renewal service. The transient unit is collected, with no own hold.

Twelve separate TCP-only probes18:19:52–18:20:06 use assigned source ports42061–42072, four-second
deadlines and targets NL1/NL2 ports22/443. These are transport controls, not authentication acceptance.
Paired header-only captures cover the entire probe window with margin. Three connections succeed;
nine time out. Every probe has its exact RU SYN sequence; only the three successful sequences
appear in destination captures, even when matching without an expected source address/port.
There are no matching sequences for the nine failed flows. This narrows the prior capture ambiguity
from concurrent collectors and does not rely on laptop SSH as native-controller acceptance.

RU captures117/117 packets, NL1 106/106, NL2 28/29; kernel drops0 each. The NL2 count difference
is retained, not hidden; controlled flows are inside the capture window, not at shutdown. These
are capture observations, not proof of the responsible provider/router/filter. Sender-side checksum
offload annotations do not by themselves establish corrupted packets. No routing/firewall/offload,
network architecture, resource limit, cadence, pin, TTL or deny policy is changed.

## Network handoff — prepared, not sent

Request investigation of packet delivery between185.251.89.19 and185.10.158.212/185.10.158.196,
UTC18:19:52–18:20:06 on2December2026, including host/hypervisor edges and intervening routing/filtering.
Do not assume which provider is responsible or disable a firewall. Safe exact examples:

- Failed RU:42062→NL2:22, SYN sequence3986950230, first probe18:19:52.783704UTC; repeated at RU,
  absent from NL2 capture.
- Failed RU:42063→NL1:443, SYN sequence2231490461, first probe18:19:52.783956UTC; repeated at RU,
  absent from NL1 capture.
- Success control RU:42061→NL1:22, sequence1986578214; both captures match, connect46ms.
- Success control RU:42068→NL2:443, sequence3507274763; both captures match, connect44ms.

No support ticket/email was sent and no hosting setting was changed. Raw captures stay private.
The current guest evidence does not establish a safe in-guest corrective change. Another blind
service restart cannot replace expired material or repair the unqualified native read path.

## Reverse establishment and reconnect addendum

Prepared for the network operator, **not sent**. Historical2December UTC times below come from
dedicated NL systemd invocation records and RU auth/listener evidence, not a new network sweep.
The [complete stage-separated report](2026-12-03-mesh-reverse-boundary.md) and its receipt retain
original raw hashes. Providers should correlate delivery/established traffic at both guest/hypervisor
edges; this does not assert which provider, route or filter caused the failure.

- NL1→RU:22 successfully authenticated at21:30:58.680296, NL source port55514, invocation
  `44c0c06efc994de4975b465b8184d77b`. Complete authenticated restricted RPC/load reads then passed.
  The deliberate NL1 process pause21:37:35.909919–21:38:26.717098 led to expected RU ClientAlive
  timeout21:38:22.982440 and a confirmed free40212 listener by21:38:26.096455. **Do not investigate
  that injected close as a spontaneous outage.** The relevant failure is subsequent reconnect:
  invocation `228cf0643d1d4b12b26af4f3f9126eef`, start21:38:36.749156, TCP connect timeout
  21:38:44.959224, exit255 at21:38:44.965927; again `850c264f13e944df8dd314ab60923849`,
  start21:39:13.570406, timeout21:39:21.794625, exit255 at21:39:21.800102.
- NL2→RU:22 authenticated21:25:49.642686, source port54046, invocation
  `53c261d71e284b44a29f28db31f40733`. No NL2 loss was injected. Client reports
  `Timeout, server 185.251.89.19 not responding.` at21:38:31.895801, exit255 at21:38:31.899256;
  RU matching session closes21:38:31.897600. Reconnect `3bd5f7906b0242e19e1fb199f1795c12`
  starts21:38:42.049272 and fails TCP connect21:38:50.268848, exit25521:38:50.274086.
  `84d3a7c83d13490b851d75cc6ff4acdd` starts21:39:18.546567, fails connect21:39:26.755602,
  exit25521:39:26.758304. RU loopback40196 was no longer accepting at21:39:22–23;
  exact deletion time was not sampled. This is not a still-occupied-listener explanation.
- NL2 briefly reauthenticates21:39:37.606808, source port41366, invocation
  `5987fc1550c14cfebfc5c641ccbb5ade`, then loses established-stream liveness again21:40:22.895901,
  exit25521:40:22.898745. Thus isolated establishment PASS is insufficient for restoration.
- Failed reconnect ephemeral source ports/paired packet captures were **not** recorded for these
  exact invocations; do not substitute ports from successful sessions. Earlier controlled paired
  RU-originated SYN cases remain valid in their separate18:19–18:20 window above. Subsequent HTTPS8443
  reverse probes also refused, but do not identify the original outage's responsible network element.

Needed result: stable authenticated server-only connectivity and demonstrable recovery after loss,
not a blanket firewall relaxation. No unchanged reverse candidate is being reinstalled. Alternatively,
provide the explicitly authorized always-on server and existing access for the bounded
[service-relay contract](../operators/mesh-service-relay-contract.md). Current user MESH traffic is
not routed through that control proposal. OWNER remains the temporary maintenance path until04:00UTC
3December, with Restart=no and no automatic authorization extension.

## User path, recovery gate and preserved scope — original18:26 evidence

The existing authorized probe identity receives verified TLS1.3 challenge503 for both NL at18:22.
Delivery/import, Family authentication,4 HTTPS,3 DNS and expected egress are therefore NOT_RUN,
not PASS. No new identity, invitation, recipient, emergency relay or expired-profile start is used.
The initial local probe launcher import failure is retained separately; the corrected launch uses
the existing project import path and unchanged pinned probe sources. Public load HTTPS200/TLS
verification succeeds at18:24 but nodes={} gives no fresh NL load acceptance.

Renewal and directory-sync timers retain active/enabled policy, renewal2min/15min, no own holds;
NeedDaemonReload=no. Own diagnostic processes are bounded and finished. Only private diagnostic
files and a transient read-only unit were created, not installed application/service configuration.

**One operational NEXT:** investigate/repair the measured packet-delivery boundary, then require
full native RU controller/forced-command readback and current three-node ownership reconciliation
before ordinary leaf/CRL and expired-directory recovery. A manual recovery, if required, must use
a new real operation and remain distinct from the next natural due renewal. No replay of the old
manual ID, forced renewal, retry-until-PASS, rollback to expired readers or speculative code fix.

Support75/profile/root operation5/completed repeat/packet READY, cf9/27fa/arming and historical
UNKNOWN remain unchanged. Full installed legacy application successor stays queued after this
operational blocker; production decision/delivery/stop, application/boot and HA-02 gates remain open.
Validation covers diagnostic syntax, exact evidence hashes, packet/probe consistency, source and
state comparisons, immutable prior receipts, JSON, local links and whitespace. No new runtime CI
or recovery acceptance is claimed for this documentation-only checkpoint.
