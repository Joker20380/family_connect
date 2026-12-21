# 21December — Russian AWG incident, read-only localization

## Result and scope

The owner reports AWG failure on both NL nodes from Russian Wi-Fi and mobile networks.
Earlier European own-client MESH success is a different transport and does not close
this incident. No repair, restart, rollback, renewal, registration or staging effect was
performed. Same session/worktree; relay/R2 and prepared-only cleanup stay paused.

Bounded accepted NEW-adapter reads12:47–12:56UTC retain private evidence under
`/mnt/data/family-connect-work/russia-client-20261221T1247Z`. No keys, profiles, device
identifiers, public client addresses or raw database/diagnostic rows are committed.
The first RU discovery used an incorrect column name and failed read-only; the corrected
schema query succeeded. An initial generic `wg` query was not the configured AWG tool;
its empty output is explicitly NOT treated as missing peer evidence. Subsequent reads
use the actual pinned `friends-awg/awg` binary.

## Identity and observed boundary

The supplied support identifier resolves uniquely. Latest support metadata reports
Android0.1.18-beta126/version126; this is not loaded APK verification. Assignment is NL1.
At the bounded node snapshot its peer is installed and enforcement is registered,
applied and allowed, noncohort, without prepared state, with a current lease. NL2 has
the same decision identity but registered=false/applied.allowed=false, consistent with
this device's NL1 assignment. This does not characterize customers assigned to NL2.

Two NL1 AWG samples approximately175s apart preserve the same last-handshake and exact
RX/TX counters. No contemporaneous Russian attempt is yet bound to these samples. The
first missing proof is a fresh completed AWG handshake and bidirectional traffic for
the affected attempt; initiation arrival versus server rejection versus return-path
loss remains UNKNOWN. Another peer recently handshook on NL1, but its identity/location
is not inferred. No recent NL2 handshake was present in the aggregate window; inactivity
without an attempt binding is not proof of a server failure.

Recent identity-bound provisioning import ACKs validate CRL27641 and expiry15:08:20,
but provisioning readiness is not an AWG data-plane or DNS PASS. No device technical
route or diagnostic snapshot is stored for this support binding. Current source maps
manual VPN health to a VPN-bound DNS probe; the color alone does not establish that
probe's result or prove which current APK path ran. European owner node/build/transport
remain unconfirmed. No private customer profile was fetched or replayed.

## Loaded/current artifact comparison

| Component | Prior accepted artifact | Current independent observation | Application-time evidence / limit |
|---|---|---|---|
| AWG engine, both nodes | `e7f00e47d6df853ade5dcd2fe79240f01ff897d75088c768316a444c27c87e0f` | Actual child `/proc/PID/exe` hash matches; `-f fcopen31` | AWG supervisor starts7Nov21:55:20/21:55:37UTC, NRestarts0; not a new deployment today |
| AWG CLI, both nodes | `906d6795af1dd4adee7b11bf1e7fa133d4795c8a8d6e2099b34a026f810a3278` | Configured tool matches, not generic system `wg` | Historical install pins; filesystem mtime is not application time |
| Receiver/paid-watch source | `69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf` | Both process argv resolve to this source hash | Previously accepted November source; current Python process does not prove every imported byte |
| NL1 AWG config | `5ba473fceb421f0b45ec338b41016dbfd095f2fd1df11c73177433a3b828cefc` in retained accepted evidence | Same file hash; catalog parameters and live public-key fingerprint/listen-port agree | Not changed by today's staging; historical evidence used only for artifact comparison |
| NL2 AWG config | Prior whole-config hash not independently recovered in this block | `e1b03ef1c9c0b65f2f58517bc7797634eb69944e49e071c8ed49ccb58179329e`; node catalog agrees | Current bytes established, precise original application time UNKNOWN |
| RU renewal | Baseline `e9fd3175` → accepted candidate `e286fc42` |14 source files and2 configs exactly match activation manifest; effective argv retains serializer → candidate | Activation20Dec17:34:18–17:34:31UTC; no replacement in this block |
| RU HTTP | Accepted HA02 receiver pyz | Loaded argv names pyz SHA`58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627` | Current process start21Dec11:08:56UTC; process start is not a new source installation |
| OWNER consumer bindings | Accepted finite generation from21Dec07:54 | Current unit paths reference that generation; renewal remains candidate, directory baseline | This block does not repeat the complete four-binding verifier or infer current socket custody solely from paths |
| AWG rules | Earlier ruleset not fully reconstructed here | Forwarding enabled, FCFRIENDS31/FORWARD/NAT installed; UDP51823 allowed by NL1 nft ingress | Rule installation time UNKNOWN; no policy edits or new counters installed |

Published catalog NL1 `214cb6a3` (the device's assigned catalog) points to the current
NL1 UDP51823; NL2 `f543fb9c` points to NL2 UDP51823. Each catalog's J/S/H parameters
match its own server config, and each server's live public-key fingerprint matches
its catalog. Node-specific differing parameters are intentional, not cross-compared.
This verifies the server-side templates; the bytes actually imported on the Russian
device and its live selected endpoint still require client observation.

Both actual engine processes own IPv4/IPv6 UDP51823 listeners. Interfaces are UP,
MTU1280; routing/NAT definitions are present. NL1 has separate nft input policy, which
explicitly accepts this UDP port; looking only at iptables INPUT would have been
insufficient. NL2's enumerated nft rules contain forward/NAT chains only. These reads
do not establish upstream/provider filtering, packet arrival or successful application
traffic. Interface cumulative drops are historical totals, not this device's failure.

## Next discriminating observation

One affected device should make one NL1/AWG attempt and report its time/timezone,
remaining connected for the bounded matched-peer readback. Obtain the working European
app's actual node/transport/build before treating it as a comparator. Preserve the
Russian app's DNS result independently. No private profile or keys are needed.

If the attempt does not advance handshake, distinguish client initiation and packet
arrival/return using only scoped technical evidence; do not jump to intentional
filtering. If handshake advances but transfer/DNS fails, inspect the matched data-plane
boundary rather than performing renewal. No concrete artifact regression currently
justifies an old/new runtime experiment or production rollback.

## Preservation / checks

Private evidence inventory seals the current bounded results; historical MESH failures,
observer UNKNOWN, separate NL2 traffic incident and consumed staging residual remain.
No source or binary changed; documentation-only whitespace/privacy/diff checks apply,
not a repeated suite. Latest observed materials expire21Dec15:08:20UTC; full strict11:33
was not rerun or relabeled. OWNER remains22Dec07:53:59UTC. Incident is OPEN, not restored.
