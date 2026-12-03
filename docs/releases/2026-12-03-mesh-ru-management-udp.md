# Existing-RU maintenance path: fresh renewal and bounded UDP refusal

Checkpoint: `6aae8014c0c0ee88f3c869dd600558a01472c02d`, current feature; observations
3December2026,12:02–12:21UTC. **RU cannot yet maintain NL1/NL2 without OWNER.**
This iteration tests a new, narrow UDP hypothesis, not the already-closed TCP/reverse candidate.
Additional VPS is a fallback, not a selected requirement. No HA/application/support75 work starts.

Sanitized immutable evidence: [receipt](2026-12-03-mesh-ru-management-udp.receipt.json), SHA256
`6eb1bfcf6995d4549542be8f0e900009a8a2fe9874f180f751b17dc6c12c9d9f`.
Private source/readbacks/captures/profiles stay under the OWNER private evidence directory
`fc-mesh-ru-management-20261203-1158`; only hashes/selected non-secret observations are published.

## Actual natural due, not the previous morning operation

| Witness | Fresh result |
|---|---|
| Renewal systemd invocation | `432b608cdc074570aeb2790a10d530cb` |
| Start / terminal UTC |11:52:10.889541 /11:53:22.994956, success |
| Real operation | `scheduled-1796298731-99c7f354ed37cb1b` |
| Coordinator | COMMITTED, commit_decided=true, first_cause=null |
| Independent RU/NL1/NL2 archives | All CLEANED, manifests/member hashes verified |
| Current owner/plan/start-intent | None; live state contains only lock/completed ledger |
| Leaf/CRL/floor |27499, valid until **15:52:40UTC /16:52:40Brussels** |
| Authority | Unchanged, signature verified, valid through16January2027 22:36:48UTC |
| Route used by renewal | Existing finite OWNER route, **not autonomous** |

Journal COMMITTED message11:53:22.739887 binds invocation to this actual operation. Current-file
journal reads avoid the known unbounded multi-file journal scan. Independent node readbacks at12:02
and12:12 validate material, matching floor, signed directories and cleanup; archived start-intents
are historical evidence, not current intent. No manual operation or completed ID is replayed.

Directories match between RU and their NL publisher: NL1 issued11:53:12.309989069, expires
15:53:09.770100551; NL2 issued11:53:14.216980464, expires15:53:12.043477205. Current validation PASS.
HTTP distribution and both gateways run; diagnostics do not restart any gateway. Gateway invocation
NL1 `fde24b4c649c4e339271a5a99554d467`, NL2 `aa224f5df9ab43e98aa096ad9020d204`, both NRestarts0.
Their11:53 starts belong to the successful natural renewal, not to an attempt to obtain traffic PASS.

12:07 invocation `624313fe3967496bb2df2d201d8ad12d` is separately **NOOP**, with the same completed
transaction. Next eligibility opens14:22:40UTC; current15-minute schedule suggests the first due poll
about14:37UTC. Observed NextElapse at12:12 is12:22:11UTC; future due remains unobserved, not forced.

## Assigned paths and the new bounded UDP experiment

Fresh assigned addresses/routes show one public IPv4 on each NL. RU has an assigned public IPv6;
neither NL has a global public IPv6 address. NL1's existing ULA/private VPN addresses and NL2's private
VPN address are not demonstrated independent cross-server management paths. No address is invented,
no private user-VPN interface is repurposed, and no default route/profile is changed.

The selected **UDP51871** port was free on all3 hosts. Existing kernel WireGuard support was detected,
but no WireGuard package/interface/key/config was installed: the prerequisite bidirectional path fails.
Existing TCP22/reverseSSH/TCP8443 evidence remains untouched; no unchanged reverse retry or general
firewall/sshd audit was performed. Only the INPUT/OUTPUT and NL1 ingress rule relevant to the new
UDP endpoint were inspected.

Diagnostic source SHA256 `9ed13b84d4b117b79455031ad5e562a6f582be67b5298fa760f1cf6283647778`:
- Strict pinned management SSH distributes one random256-bit nonce and source-bound script privately.
- Bind each actual public address at51871; peers are exactly RU and the respective NL, not arbitrary hosts.
- Eight141-byte requests in each direction per pair: four one second apart,32-second quiet interval,
  then four more. Responses require exact source IP/port, nonce, origin/target and sequence.
- Dedicated transient units have90s RuntimeMax, Restart=no, bounded packet capture and unconditional
  owned-rule cleanup (`finally` plus ExecStopPost). No renewal/RPC/business operation is submitted.
- RU required two exact UDP INPUT accepts (each NL source, RU destination, source/destination51871).
  NL1 required one exact RU-source accept in its existing ingress chain; NL2 required no rule.
  These were diagnostic-only, not persistent firewall changes. No firewall was globally disabled.

| Node | Diagnostic invocation | Setup UTC | Exit / cleanup |
|---|---|---|---|
| RU | `a268630eb173499d9f88cd6e1acf5998` |12:05:41.280974|0 /inactive, no listener |
| NL1 | `d14fb1982a9c48f281e7aae68783b807` |12:05:42.460126|0 /inactive, no listener |
| NL2 | `ce182222e61743299cffc108847a66d3` |12:05:43.065359|0 /inactive, no listener |

Exit0 means the diagnostic completed and removed its rules, **not connectivity PASS**.
Packet observations run12:06:05.288564–12:06:43.346336UTC:

| Pair | NL→RU before /after pause | RU originals /responses emitted | Observed inbound at NL |
|---|---:|---:|---:|
| RU↔NL1 |4/4 +4/4|8 +8|0 originals,0 responses |
| RU↔NL2 |4/4 +4/4|8 +8|0 originals,0 responses |

Private PCAPs are read back independently, hashed and parsed. Every NL-originated payload hash and
sequence matches the RU capture/application receive record; each RU reply is also visible at RU ens3.
NL eth0 captures contain only their8 outgoing requests, no matching RU inbound packet. RU captures48
packets total, each NL8; capture reports no kernel drops. The nonce digest is in the receipt.
Nonce matching establishes correlated delivery, **not cryptographic authentication of a future tunnel**.

The measured refusal is between **RU ens3 egress capture and each NL eth0 ingress capture** for these
specific UDP endpoints, including return packets after an NL-initiated request. The responsible hop,
provider or filtering mechanism is **UNKNOWN**. Do not infer universal UDP failure, explain historical
TCP failures from this result, or claim a root cause for the initial MESH outage. A one-way path cannot
qualify a secure bidirectional management tunnel; wrong-peer/loss/recovery/consumer migration gates
are **NOT_RUN**, not silently passed. No source/network change justifies retrying identical inputs.

After completion, RU INPUT rules exactly match prestate and NL1's ingress chain is restored. All3
probe units are inactive/successful, no diagnostic process or51871 listener remains. Private source,
config/results and PCAPs are retained under `/root/fc-mesh-udp-20261203-1205` on the respective nodes.

A supplementary read-only check at12:21:14–15 addresses the specific possibility of host TC/XDP
filtering outside the application observation: the selected interfaces have no listed ingress/egress
TC filters, no reported XDP attachment, and qdisc dropped0/backlog0. No new packets or rules are used.
This does not locate a provider-side failure or turn the guest-interface capture into a physical-wire
measurement. Private supplemental readback SHA256 bindings (not a rewrite of the earlier receipt):

| File | SHA256 |
|---|---|
| RU-udp-host-hooks.private.json | `43b384da38e7cd4f39a7e52d21796e6875860ef697da63163f061eb2d8366d2b` |
| NL1-udp-host-hooks.private.json | `f75f52c2c5e5f05352361cee41245142327be5f867b3549c2e9e7f762c42f85c` |
| NL2-udp-host-hooks.private.json | `70f6931377e6ff923cd01d949c70365179cd17fd2496d0d350ac8a7507c2fa5b` |

## User traffic remains a separate acceptance axis

| Probe | Directory/import/Family authentication | HTTPS /DNS /egress | Result UTC |
|---|---|---|---|
| NL1 unchanged accepted binary47996b05 | PASS |0/4; DNS/egress not reached |12:04:07 FAIL |
| NL2 unchanged accepted binarye113e7e9 | PASS |4/4;3/3;185.10.158.196 |12:05:32 PASS |
| NL1 existing observation-only diagnostica6ed9136 | PASS |4/4;3/3;185.10.158.212 |12:07:04 PASS |

NL1's failed streams1/3/5/7 have verified destination TLS1.3, then remote-half-closed HTTP transfers.
The unchanged binary does not record an exact HTTP parser exception; do not manufacture one or call
this a proved credential failure. The later already-qualified diagnostic changes error observation
only, not deadlines/policy/transport; its PASS does not erase the unchanged-probe failure or prove
sustained stability. Bounded gateway journal evidence is retained under the same gateway invocation;
cleanup FAMILY_TLS_ERROR/GATEWAY_CLOSE messages are not proof of the initiating failure.

NL2's historical **`unexpected EOF` remains open** despite this current full PASS. No claim is made
that a management transport change fixed it; no such change was installed. No gateway restart or
timeout increase was used. Existing authorized probe identity only; no new recipient/invitation/data.
Public load HTTPS200 advances over3 samples12:09:17,12:09:53,12:10:28UTC; both nodes fresh (<25s age).

## Continuity, consumers and the precise next action

OWNER unit `fc-mesh-owner-control-continuity-20261203-1045.service` remains running, invocation
`0cdcc70a1afc4f4db98c94aabc41b959`, PID1402791. Its planned stop is **16:44:59UTC**; unchanged route
configs and operation-owned grants expire **16:45UTC /17:45Brussels**. Existing original key grants
remain untouched. The authorization was **not extended** in this iteration; more than4h remained at
readback. `Restart=no` remains in effect. Connection loss therefore interrupts renewal/directory/load
until explicit checked transport repair; a running laptop alone is not protection, and valid current
material does not protect against a later expiry. No RPC retry or hidden indefinite process is added.
Final local readback12:21:55UTC still shows the same active/running invocation/PID, Restart=no and
unchanged RuntimeMax5h55m29s; this is not a new authorization window.

All3 consumers still use the previously accepted source-bound packages. Fresh hashes/dependencies,
UID/resource/effective units and actual load socket-mount inodes are checked: renewal600s, directory60s,
load UID994/GID982/CPU5%/96MiB with unchanged lightweight adapter/native6s calls. No environment,
writable mapping, key or pin changes. NeedDaemonReload=no. Automatic DIRECTORIES_SYNCED and advancing
load show current service execution, not just root SSH reachability. Original renewal
OnBoot120/OnUnitActive900/Accuracy10 and directory OnBoot30/OnUnitInactive30/Accuracy1 remain active.
No own timer holds were created; there is no consumer transition to undo.

**One NEXT:** repair the measured bidirectional management delivery on the existing RU/NL route,
then qualify a standard isolated secure tunnel (WireGuard is a candidate, not an installed result).
The concrete external action is to investigate/restore **RU185.251.89.19:51871/UDP →
NL1 185.10.158.212:51871 and NL2 185.10.158.196:51871**, including replies to NL-originated packets,
using the exact paired-capture window above. An actually assigned alternative management address/route
is another acceptable input. Do not open the whole firewall or alter user VPN routing. The updated
[network handoff](2026-12-02-mesh-transport-boundary.md#existing-ru-udp-addendum--3december1206utc) is
**unsent**. No message is sent to a provider. The [service-relay contract](../operators/mesh-service-relay-contract.md)
is preserved only as an explicitly supplied/access-pinned fallback, not a mandatory new purchase.

Once delivery is changed and demonstrated, qualification must retain RU as the sole signing writer,
separate management credentials, real NL host pins/restricted forced commands/operation bindings,
loss/reconnect without RPC replay, explicit key lifecycle/revocation, all3 real service sandboxes,
guarded between-operation switch and original timers. Only after these gates may OWNER forwarding
stop. Autonomous acceptance still requires natural due COMMITTED/CLEANED all3 and both full native
paths with OWNER off. Until then maintain explicit bounded OWNER continuity **before16:45**, not by
silently extending permissions or waiting for the current channel to expire.

## Validation and preserved scope

Independent GitHub readback verifies **phase0 47094742227 /6aae8014 SUCCESS**, completed11:43:22UTC.
Runtime/test/CI inputs are unchanged; accepted focused transport checks are reused only in that scope.
The older13dbe8e3 HTTP-transition failure is retained, cause not established by this later green run.
This task adds bounded diagnostic evidence and documentation, not a new installed candidate or release.
Checks cover exact source/PCAP hashes, nonce/sequence/payload correlation, before/after rule equality,
process/listener cleanup, transaction/archive/material agreement, unchanged installed packages/grants,
JSON, links, whitespace and staged secret/output review. Raw profiles/keys/captures remain private.
Main, original receipts/failures/UNKNOWN, support75 READY/not-delivered and accepted cf9/27fa/arming/
HA/application scopes are unchanged. No large VM, cleanup or unrelated service modification occurs.
