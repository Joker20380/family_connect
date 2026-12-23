# MESH after NL reboot — 23 December 2026

Task `MESH-BOOT-RECOVERY-20261223`, selected by the owner: «mesh не работает. исправь»,
then «в админке увидел». At11:35UTC: **boot omission fixed on both NLs; NL2 data
acceptance remains failed**. This is an operational recovery checkpoint, not a release
or unconditional MESH stability PASS.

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
