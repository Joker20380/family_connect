# MESH after NL reboot — 23 December 2026

Task `MESH-BOOT-RECOVERY-20261223`, selected by the owner: «mesh не работает. исправь»,
then «в админке увидел». At12:09UTC: **both NLs recovered, boot enabled, qualified
canonical frame fix installed; both bounded data gates PASS**. Public Android129 is
unchanged. [Final installed state and remaining limits](#nl1-promotion-and-final-readback).
The earlier checkpoints below retain the original failed NL2 gate; this is not
unconditional MESH stability acceptance.

## Cause and change

NL1/NL2 booted10:37:54/10:37:58UTC. On both, the actual
`family-connect-restricted-bootstrap.service` was inactive, PID0, no invocation or
start timestamp, `UnitFileState=disabled`, no enable symlinks. Paid-watch and other
services had started at10:38. Fresh normal panel collection confirmed the stopped
services; this was not stale UI. The host reboot cause is not established.

The accepted units already declared `WantedBy=multi-user.target` and network-online
dependencies. After current material, sources, existing activation conditions and
stopped-state checks, each service was started under the node operation lock. Once
its new directory validated, the existing unit was enabled. Both owned symlinks now
point to the existing unit in `/etc/systemd/system`; no unit/drop-in rewrite,
gateway rebuild, key/profile/environment change or enforcement relaxation occurred.

| Node | Process start UTC | PID | Invocation | Enablement |
| --- | --- | --- | --- | --- |
| NL1 | 11:31:45 | 64151 | d6e482aabe3e4bff92994a1f442c6688 | enabled |
| NL2 | 11:31:57 | 37344 | ff99907b3e054f779fd6da2cdb7f1227 | enabled |

Independent11:33 readback: both invocations running, zero restarts; `/proc/PID/exe`
SHA256 `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6`.
NL1's existing activation marker and all historical drop-ins remain intact; NL2's
existing provider-file condition remains intact. No forced renewal or timer stop.

## Verification and retained failures

- Initial full verifier correctly refused `NL1:BOOTSTRAP_NOT_STABLY_ACTIVE`.
  A material-only preflight initially refused an overly narrow local0600-only
  permission predicate. The reader was corrected to admit existing0600/0640 files
  only with the accepted service ownership/group; no server permissions changed.
  Both failures remain in private evidence.
- Accepted material validation verified trust anchor, leaf, CRL, archive/floors and
  current COMMITTED/CLEANED state. Full independent11:32:18 verification then passed
  RU/NL1/NL2: operation `scheduled-1798015897-d91af26a0af5b402`, CRL27656,
  leaf/CRL expiry12:52:06UTC,4788s headroom. New directories were issued11:31:48
  and11:32:00UTC. Normal RU directory sync subsequently completed11:32:45UTC.
- Normal collector imported both NL observations11:32:01/11:32:03UTC. Actual panel
  DB/presentation readback shows both MESH services `active` and both NL cards
  `observed_active`. The separate MESH measurement field remains `not_collected`;
  it was not fabricated from the process status.
- Existing lab identity, no enrollment/reset: both public challenge/readiness
  responses200; native imports exit0 and identity hashes unchanged.
- NL1 real MESH probe11:32:28–11:33:27UTC passes authentication, DNS3/3,
  HTTPS4/4, mux, expected NL1 egress and exit0.
- NL2 probe11:33:27–11:34:32UTC authenticates but HTTPS3/4 fails. The failed
  `example.com` stream completed verified end-site TLS but did not complete HTTP;
  another stream to the same host and both Cloudflare streams passed. DNS and
  egress were **not reached**, not proved failed. Probe exit1/failed acceptance
  retained; no restart or repeat-until-PASS performed. Attribution is in progress.

Paid-watch keeps pre-existing NL1 PID899/NL2 PID745, zero restarts. RU serving HTTP
keeps PID3658173/invocation1b0be7db15f74529820859fa3e02b4df, archive SHA256
`a9bd36764def0393943d59c05f32977736ca6c4643fae7dc3232e29f4c12f85d` with public129
compatibility. OWNER remains its pre-incident invocation, with its previously
observed restart count1 and finite expiry23December20:09:59UTC; this change does not
extend management authorization. Existing RU AWG/TCP degradation remains open.

## Recovery and remaining gates

Private evidence: `/mnt/data/family-connect-work/mesh-incident-20261223T1123Z`.
Per-node durable operation journals: `/root/fc-mesh-boot-recovery-20261223`.
They retain exact prestate, bindings, intent, started invocation and completed result;
raw journals, profiles, credentials and identities stay outside Git.

On a failed owned start, the guarded operation stops only its own new invocation
and removes only its own enablement. After successful recovery, an intentional
rollback requires fresh ownership/state reconciliation before stopping that invocation
and disabling the newly created boot link. Preserve files, signed floors, DB and
normal renewal results. Do not undo public129 paid compatibility to roll back MESH.

[Runbook](../operators/mesh-boot-recovery.md) now makes boot enablement/readback an
explicit step after acceptance. No reboot was performed to test boot behavior;
enabled dependency links and current runtime were verified. Remaining selected work:
attribute/correct the retained NL2 data failure and verify the actual changed risk.
Historical NL2 intermittency/sustained latency remain open. No Android changes,
installation or renewed phone testing: built/public/invitation version remains
0.1.18-beta129/code129/catalog10; last observed owner install126, field checks deferred
under the [publication decision](2026-12-23-android129-publication.md).

## Canonical frame candidate

At11:53UTC, **prepared, not installed**. The parallel merged change6f443f07 adds
an empty VP8 frame after a burst, bounds deferred keepalives and responds to RTCP
keyframe requests. Its [model evidence and live limitations](2026-12-23-mesh-telemost-delivery.ru.md)
make it a candidate for the separate data-delay failure, not proof of its live cause.

The accepted gateway is a canonical source capsule, not plain Git main. Direct
application of6f443f07 refuses session/signaling hunks: the installed source retains
additional signaling diagnostics and `PacketPacing.ObserveCarrierQueue`. The
[narrow projection](../../deploy/friends/restricted/mesh-frame-delivery-gateway.patch)
preserves these, changes only `telemost/{session,signaling,vp8}.go`, and keeps all
identity/profile readers, authority validation, mux/reliable limits, timeouts and
provider credentials intact. No H2/H3, Android130 or server API rollout is included.

[Materializer](../../scripts/mesh_frame_gateway_source.py) verifies the complete
297-member predecessor inventory, exact patch hash and allowed change set, rejects
links/unexpected members/overwriting the source or output, and adds only three
regression files from the exact upstream commit. A300-member private materialization
matches the tested candidate byte-for-byte; source capsules remain outside Git.

| Binding | SHA256 |
| --- | --- |
| Accepted source manifest | c0007c082072e2968598f62ff88f4b395d7c0a7ccc9fb1d5fdaed261255f8545 |
| Canonical projection patch | e347a41e73cf737a4c194a59babd951b7775a5032012bd5746904a57dfa6a39d |
| Reproduced accepted gateway | 70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6 |
| Host-built candidate | 3730ca9915913804fb4b499eeb6ca5c4bcbc102cb1a9662dc4a378b7529354c2 |

Build uses retained Go1.26.1, CGO1, Ubuntu GCC15.2.0, `fc_perf_diagnostic`,
`-trimpath -buildvcs=false`. An initial Debian GCC12 container build produced a
different unchanged-baseline hash972eaa56; it is retained, not called reproduction.
The retained host toolchain subsequently reproduces the actual70e6c0fc exactly.
Tests below use the same Go version and exact candidate source in the pinned
Go container `sha256:ab3d6955bbc813a0f3fdf220c1d817dd89c0b3f283777db8ece4a32fe7858edd`.

- Projection boundary tests:11 PASS; actual capsule projection/member comparison PASS.
- Media race suite:157 PASS,10 explicit opt-in skips (live provider, mixed fixture,
  subprocess helper and benchmarks). Separate old/new Pion test supplies the mixed
  fixture: three directions × three repetitions,12 PASS including parent cases,
  zero skips. This is local media interoperability, not live Telemost acceptance.
- Adjacent Family/broker/trace run:174 PASS,12 skips,5 failures from missing fresh
  canonical fixtures and an inaccessible temporary test executable for the unprivileged
  reader. Correct isolated harness with fresh disposable profiles verifies all25
  canonical reader cases, zero skips; ProductStore valid/wrong-family/revoked gate PASS.
- That corrected broader broker run retains130 PASS/1 FAIL in
  `TestLeaseLostResponseReconciliation` (`TCP OPEN: stream_limit`). This fixture uses
  in-memory packet channels/fake gateway, not the modified Telemost sender. A separately
  declared ten-run control on each unchanged baseline and candidate gives10/10 and10/10.
  The first failure remains unresolved as a timing observation; neither a whole-suite
  PASS nor a transport repair is inferred from those controls.

Before a live change, prepare and verify the actual canonical locator, publisher
contract, node/snapshot config pins and service binding as one guarded transition.
Keep the old binary and exact own configuration preimages for rollback. Pause the
common writer only in a bounded window with automatic timer restoration, preserving
all actual paid129 consumers. NL2 is the first canary; retain all first data failures
and require current material, DNS/HTTPS/egress and same-session continuity. Until
then the accepted70e6c0fc remains running on both nodes and NL2 data acceptance is open.

## NL2 live canary

Source checkpoint8216779f4dd98cd47148deddd201ed5303b1352a was pushed and independently
read back from origin/main. The committed materializer emits the same300 tested
members, and a second host build is exactly3730ca99. Initial staging preserved one
loader failure: the operation's0077 umask made its newly created executable directory
0700. After readback proved the exact owned directory/member/hash, its intended0755
mode was restored; service-user `-help` then exited0. No production service had changed.

Prepared transition changes exactly four files: NL2 canonical locator publisher
contract, node config's locator digest, snapshot config's locator digest, and the
existing unit's executable path. The old binary remains untouched. New binary path:
`/usr/local/lib/fc-profile-tools/frame-8216779f/gateway`. Private preimages/metadata,
intent and installed receipt are at `/root/fc-mesh-frame-8216779f-20261223` on NL2.
Apply failure restores only owned file versions and starts the old binary; rollback
preserves the current profile, including any intervening normal renewal.

RU timers were held11:58:16UTC with an8-minute automatic resume watchdog; existing
oneshots drained and the current transaction/material revalidated. NL2 installation
completed11:58:29UTC. Timers resumed11:58:38UTC and the temporary watchdog stopped.
No forced issuance, owner/key/policy change or database rollback. Independent12:01
readback confirms PID56139/invocation4a18855a2a534cebb551025133607878, zero restarts,
boot enabled, actual executable3730ca99, unchanged ordinary services and exact new
bindings. Profile/provider bytes remained unchanged across activation.

NL2 expected node config changed from77fb7f68 to
`a6683b757385fa5c9fdbe2b417ea8ed566b512bf11e23aafd78f912f71a23642`; locator changed to
`400314e9b9ee5eed6d14bf9bd5079474bab0e6c58ce1e6ea6e3b78f8946c8e38`.
The immutable historical observer retains its old pin. Current verification uses the
same unchanged strict remote program and validation rules, supplying the exact new
config digest computed **before** mutation and independently matched to the installed
receipt. The private `frame_verify.py` records both receipt hashes and this explicit
transition; it does not accept an arbitrary observed digest or modify old observer files.
At11:59:24UTC full RU/NL1/NL2 proof passes: current scheduled operation
`scheduled-1798025803-a312dc71ad438d96`, CRL27657, headroom13078s. This genuine normal
issuance occurred before the candidate; no post-candidate issuance claim is made.

One declared old-client/new-gateway canary11:59:53–12:01:42UTC passes readiness200,
native import0, Family authentication, all4 public HTTPS streams,3 DNS cases, expected
NL2 egress, mux and exit0. It then passes18/18 checks in the same session: six DNS,
six new HTTPS and six existing HTTPS requests, unchanged8-second per-round deadline,
no connection replacement or identity mutation. Client transport code is unchanged;
the existing correlated observer binary is adf9708c. An initial summary reader looked
for `fleet_probe_egress`; this observer emits `mesh2_probe_egress`. Raw event confirms
TLS/HTTP200/expected-egress PASS; the first reader result is retained separately.

The pre-change3/4 failure is not erased, and a single accepted window does not close
historical sustained/phone stability. NL1 remains70e6c0fc until its separately guarded
promotion. Actual host reboot acceptance and physical Android checks remain deferred.

## NL1 promotion and final readback

After the accepted NL2 canary, the same exact3730ca99 binary was staged on NL1.
The owned directory is explicitly0755 despite the operation's0077 umask; service-user
loader check passes. Fresh prepared prestate verifies the old loaded executable,
current material, complete unit set and exactly four planned file changes. The
existing NL1 `zz-canonical-profile.conf` is changed in place; other drop-ins and the
activation marker remain intact. Durable private journal is again
`/root/fc-mesh-frame-8216779f-20261223`, on NL1. No unrelated main changes are installed.

RU timer window12:06:20–12:06:40UTC had the same8-minute automatic restoration guard.
NL1 installed receipt completed12:06:30UTC. Profile/provider bytes and ordinary NL
services remained unchanged; both regular timers resumed and the temporary watchdog
stopped. Independent12:06:55 readback and full strict12:07:02 RU/NL1/NL2 validation pass,
with current operation `scheduled-1798025803-a312dc71ad438d96`, CRL27657 and12620s
headroom. This is current-material validation, not a new post-candidate issuance.

| Node | Process start UTC | PID / invocation | Actual binary / boot state |
| --- | --- | --- | --- |
| NL1 | 12:06:27 | 106268 / cefb02369d00402d86e8d43db1ea620e | 3730ca99 / enabled |
| NL2 | 11:58:26 | 56139 / 4a18855a2a534cebb551025133607878 | 3730ca99 / enabled |

Both independent12:07 process reads show active/running and zero restarts. NL1 new
node-config SHA256 is `10431e1318bc9d5b667429a257046bcfaa3103ffe7c56ae664c2d0b888e98f74`;
locator SHA256 is `ea5d2c50d767713e7852c76cd6d97f7a91110a52c215847591cceb9a7e34ceb3`.
NL2 bindings remain those in the canary section. The explicit two-node verifier
transition matches prepared bytes and installed receipts, retaining the unchanged
strict program, source, authority, freshness and floor checks.

| Old-client live window UTC | Auth / initial HTTPS / DNS / expected egress | Same-session continuation | Largest continuation sample |
| --- | --- | --- | --- |
| NL2 11:59:53–12:01:42 | PASS / 4 of4 / 3 of3 / PASS | 18 of18 | 4.596s |
| NL1 12:07:15–12:09:02 | PASS / 4 of4 / 3 of3 / PASS | 18 of18 | 7.032s |

Each window uses one existing lab identity and the unchanged adf9708c observer;
readiness200, native import0, mux/exit0 and identity preservation pass. Continuation
contains six DNS, six existing-HTTPS and six new-HTTPS samples with the previous8s
deadline and no session replacement. Private combined receipt:
`frame-canary/both-node-acceptance.json` under the incident evidence root.

Normal panel imports12:07:19/12:07:22UTC show both NL cards `observed_active` and the
MESH service `active`. The separate measurement field remains `not_collected`;
process observations and actual traffic evidence are reported separately. RU's
pre-existing AWG failed/TCP inactive states remain unchanged and outside this repair.
NL paid-watch retains PID899/745 and original invocations. RU HTTP serves the same
paid129 archivea9bd3676, now PID3816097/invocationecde6cc19ca84f5aa01d1734035a581f,
started11:37:59UTC before either frame transition. The earlier PID3658173 observation
is historical, not a claim that HTTP never restarted. OWNER invocation is unchanged.
Restored normal renewal evaluation12:06:44–12:06:54 and directory sync12:06:54–12:06:58
both exit successfully; current operation/CRL did not advance in this final window.

Rollback remains per-node and receipt-bound: reconcile the journal/current process,
restore only the four owned configuration preimages and start retained70e6c0fc.
Preserve current profiles, DB, paid state, CRL/floors and boot enablement; revalidate
the fresh directory and old expected config pin. Restoring an old data snapshot or
an arbitrary historical unit is not rollback. Private `frame_transition.py NODE rollback`
contains these guards; stop on changed ownership or unknown outcome.

Selected admin availability recovery is complete. This bounded evidence does not
close historical sustained-latency, concurrent long-download or physical Android
acceptance. No actual host reboot was induced. The original NL2 data failure and
isolated lease-fixture failure remain retained. Public/invitation Android remains
0.1.18-beta129/code129/catalog10; separate unsigned130 is not published by this task.
Last observed owner phone126 and owner-deferred tests remain unchanged. No further
queued work is selected automatically.
