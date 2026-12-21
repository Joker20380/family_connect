# Android126 incident: source-address audit — 21 December 2026

Subsequent owner-selected work verifies an existing server-side metadata ingress path;
manual IPv4/router access is not a prerequisite for that separately bounded method.
See [passive technical-report observation](2026-12-21-android126-ingress-report.md).

## Scope and evidence prerequisite

Read-only continuation after the failed coordinated AWG and TCP attempts. No new VPN
attempt, APK, configuration/profile/identity/permission change, unban, restart, rollback
or active packet observer. Confirmed phone identity is retained without reconfirmation.

The saved support, user-report, device-binding and target JSON from both incident
attempt directories contains no observation of the phone's public IPv4 with VPN off.
The only public IPv4 fields found in that scope identify the server endpoint. Old AWG
endpoint, laptop administrative source and MESH egress are not substitutes. Captured
remote addresses are unassigned candidates, not an inventory of known phone addresses.

Consequently, phone-address/subnet membership, exact return-route lookup and candidate
comparison against saved captures remain **PENDING_SOURCE_IPV4**. No address is invented
or selected from packet timing. A new owner-supplied address must be stored privately
with source, VPN-off/network context, observation time (or explicitly unknown), receipt
time and a separate historical-applicability field. A current address does not establish
the address during the earlier attempt. Shared NAT makes an IP match insufficient to
identify a phone flow even when the historical address is known.

## Current effective host policy

Strictly pinned administrative reads of NL1/NL2 at approximately17:59UTC include full
nft rules/sets/handles, iptables-nft and legacy rules, fail2ban status/actions, policy
routes, listeners, reverse-path filtering, interface filters and namespaces. Additional
service/slice/cgroup readbacks through18:01UTC check source-specific restrictions.
These are current snapshots, not proof of policy at the earlier attempt time. Raw
addresses, prefixes, routes and rule dumps are private, not published in this report.

| Host / effective object | Applicability to TCP443 / UDP51823 |
| --- | --- |
| NL1 `inet family_connect_ingress`, `input`, handle8 | Accepts TCP443 without source-address qualification. |
| NL1 same chain, handle10 | Accepts UDP51823 without source-address qualification. |
| NL1 same chain, handle3 and default policy | Invalid conntrack state is dropped before port accepts; default is drop. No packet-specific evidence ties an invalid-state drop to the phone. |
| NL1 `inet f2b-table`, `f2b-chain`, handle4; set `addr-set-sshd` handle2 | Rejects source members only for TCP22. Neither TCP443 nor UDP51823 matches this rule. Two current banned addresses are not evidence of VPN blocking. |
| NL1 `ip filter`, `FORWARD` handle55 → `FCFRIENDS31` handles47–53 | Applies to traffic entering from `fcopen31`; drops selected destination networks, then handle54 accepts. Not an outer public-source ban on either listener. |
| NL1 `inet family_connect_ams` / `family_connect_awg31`, `input` handle4 and `forward` handles5–13 | Interface-scoped inner-traffic restrictions, including reserved destinations, IPv6 and SMTP; not source-address bans on external listener traffic. |
| NL2 nft / iptables filter | No IPv4 INPUT/OUTPUT drop chain or source-ban set in the captured ruleset; legacy table read is empty. |
| NL2 `ip filter`, `FORWARD` handle44 → `FCFRIENDS31` handles36–42 | Inner `fcopen31` destination restrictions, then handle43 accepts; not an outer source ban on TCP443/UDP51823. |

NL1 fail2ban has one jail, `sshd`, using the nftables action above. NL2 has neither
the fail2ban command nor an installed fail2ban package. Separate ipset command and
firewalld are absent on both; all nft sets are included in the snapshot. UFW is inactive.
Aggregate rule counters are preserved but are not evidence of this attempt being dropped.
Both requested listeners are present on both hosts. TCP and AWG service processes use
the host network namespace, so the inspected rules are relevant rather than another
namespace's rules. No blind unban or policy edit is warranted by these observations.

## Return path and additional source restrictions

- Both hosts have only the standard local/main/default IPv4 policy-rule lookups;
  default route uses `eth0`. No source-specific policy rule or blackhole/prohibit route
  is observed. An exact route to the phone, including connected-prefix selection,
  still requires the missing address; a default route alone does not prove delivery.
- Reverse-path filtering on all/default/eth0 is loose mode2 on both hosts, with
  `src_valid_mark=0`. There is no strict-RPF finding to attribute to the incident.
- `eth0` ingress/egress tc filter reads are empty and link details show no XDP program.
- TCP/AWG units, `system.slice` and root slice have empty IPAddressAllow/Deny and
  ingress/egress filter paths. Effective cgroup BPF shows no inet ingress/egress filter
  on these services/ancestors. NL1's inherited sysctl monitor is not a packet ban.
  An initial root-slice query rejected the leading dash; the corrected `-- -.slice`
  read succeeded on both hosts, with the original error retained privately.
- Actual Xray configurations contain API routing plus destination-address blackhole
  rules, not source-address/user-specific routing bans. Both still have loglevel none
  and only HandlerService, not StatsService. No settings were changed for diagnostics.
- No authenticated hosting-panel/API access is available in this incident session.
  Provider ACL/DDoS restrictions are **NOT_VERIFIED**; guest root SSH does not establish
  their absence. No credential discovery, guessed provider API or external probing.

Finding: no current host public-source ban applicable to these two VPN listener ports
was identified. This does not prove that the historical attempt reached either host,
exclude provider/transit filtering, or complete the missing address-specific checks.

## Concrete future attribution method — not a test invitation

A source-IP match or a lone TCP establishment is not an adequate next-test gate.
With current Xray logging/counters disabled, the no-server-change method is a
phone-side network observation, not another server-only timed capture:

1. Establish authorized read-only access to the existing Wi-Fi router/AP's LAN
   observation point. Privately verify the phone's current Wi-Fi MAC/DHCP lease and
   LAN address, including randomized MAC handling. Do not equate public NAT with
   device identity. Router access is not currently established.
2. Before inviting a VPN attempt, verify capture capability, clock/time provenance,
   exact device-and-NL1/TCP443 filter, bounded duration and cleanup on both observation
   points. No Android VPNService capture app, new APK or network change is required.
3. During a separately authorized future attempt, correlate device-bound LAN TCP
   SYN/sequence/options with router NAT original/reply tuples and server observations.
   If upstream CGNAT obscures the tuple, retain only a digest of the actual same-flow
   TLS ClientHello (not a generic JA3 fingerprint), sequence/reassembly metadata and
   direction at both ends. This is public-handshake correlation, not decryption or
   collection of VPN payload/credentials. Matching requires complete corresponding
   records; a proxy/partial capture mismatch remains inconclusive.
4. This can establish phone emission, server arrival and replies despite shared NAT;
   it does **not** by itself prove VLESS account authorization or functioning VPN DNS.
   Those remain separately reported unless an identity-bearing application record or
   independently observed successful phone application exchange becomes available.
5. If router/device-side observation cannot be obtained, this method is **NOT_READY**.
   Do not invite another attempt on timing/IP alone. A server authorization-log route
   would require a separately authorized instrumentation change; none is proposed as
   already possible without changing the present Xray configuration/restart constraints.

No captures or listeners for this proposed method were started. The concrete blocker
is missing device-side observation access, in addition to the missing VPN-off IPv4 for
the requested address-specific audit. Existing metadata-only captures do not contain
the handshake bytes needed to apply this future method retrospectively.

## Evidence and completion state

Private evidence: `state-client-build/source-ip-audit-20261221/` with address-field
scan, per-host rules/routes and effective service/cgroup snapshots. Previous captures
remain intact. Public documentation contains no phone IP or raw network records.

Completed: available host-policy inventory and applicability analysis, additional
source-restriction checks, explicit hosting-access limitation and a gated attribution
method. Pending: VPN-off IPv4 with provenance, address/subnet-specific checks and
candidate-only historical capture comparison. Incident remains unresolved; no new
connection or automatic retry is authorized by this report.
