# MESH restoration continuation — controlled transport boundary,2 December2026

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

## User path, recovery gate and preserved scope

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
