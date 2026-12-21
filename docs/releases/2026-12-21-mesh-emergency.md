# 21 December — emergency MESH service verification

## Operational result

The owner reports that MESH stopped working and authorizes applicable production recovery.
The Russian phone is no longer available. AWG/TCP investigation, Android and relay/R2 work
are paused. Work stays in the same session/checkout without delegation, VMs or broad suites.

**Fresh public NL1 MESH acceptance passes; no production repair mutation was required.**
The expired historical snapshot is not the installed current state. At inspection the
control plane and current materials are healthy. The first client check does reproduce
one DNS AAAA timeout, not a complete MESH outage; the focused repeat passes without a
server restart or configuration change. This proves current service availability from the
existing test environment, not a causal repair or recovery of the unavailable phone.

## Actual issuance and installed materials

Fresh independent RU/NL1/NL2 reads and the unchanged retained strict verifier establish:

| Item | Observed result |
| --- | --- |
| Current operation | `scheduled-1797880933-77ee366f9d4ffba0` |
| Actual material issuance | 21 December19:22:58UTC |
| Current CRL / floors | CRL27644; both gateway CRL floors27644, minimum revision1 |
| Leaf and CRL expiry | 21 December23:22:58UTC on both NLs and RU current material |
| Authority expiry | 16 January2027 22:36:48UTC, unchanged |
| Coordinator / participants | COMMITTED, first_cause null, CLEANED3/3 with verified archives |
| Current node ownership/effects | No owner or pending operation artifacts; roots contain archive/completed.json/operation.lock |
| Trust and signatures | Strict current validation PASS on all three nodes, matching CRL |
| Directory | Both validate and match RU published copies; observed expiry23:23:30/23:23:32UTC |
| Running source custody | All node constructs verify e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc |
| RU ExecStart | Existing serializer with retained mesh2-fcb3116414571654 baseline/controller config |

The old operation/CRL27643/20:37:49 expiry remains historical, not restored or edited.
Strict observation20:49:45UTC returns COMMITTED_CLEANED_CURRENT with9193s minimum headroom.
The19:22 issuance predates this emergency work; no operator issuance is performed here.
Its scheduled-* name alone is not proof of who initiated that historical run. A bounded
19:21–19:25 journal query times out after15s and is not expanded into an unbounded scan.

The cited20December narrow recovery report is read directly from checkpoint e6f38fa6,
without checking out or deploying that branch. Its RECOVERY_REQUIRED/STALE_NODE_STATE
predicates do not apply to the observed COMMITTED/CLEANED current operation; neither its
helper nor consumed recovery receipts are replayed. No new issuance is due at inspection.

## Current control and automatic servicing

OWNER remains `recovery-20261221-075435-d688ef5c`, valid through22December07:53:59UTC.
Actual parent708817/SSH child708818 and invocation remain live, NRestarts1. The actual
process command contains the retained owner config. Its agent socket is accessible,
required identity present, and child agent environment agrees with the parent. An
interactive terminal agent is not substituted as evidence.

Independent RU administration finds both forwarding listeners56212/56196 owned by the
same live SSH session, with current generation socket/proxy pairs active. Socket checks
pass for all four consumers: live namespaces for active consumers, reconstructed current
bindings for idle oneshots. One bounded read-only inspect through each actual configured
consumer adapter succeeds, including response/source binding checks for NL1 and NL2.
Administrative SSH success is separate from both these checks and the public client test.

Renewal's actual20:52:17–20:52:28UTC service run exits0; directory20:53:18–20:53:23 exits0.
Both timers are enabled/active/waiting. Installed-policy evaluation20:53:46UTC under the
native node lock returns NOOP, due=[], alerts=[], with current transaction unchanged.
The90-minute leaf/CRL threshold is **21:52:58UTC**. Renewal timer cadence is15minutes;
its observed next check is21:07:17UTC, not a promise of issuance at that time or exactly
at the due threshold. A later due issuance has not yet been observed in this block.

Two supplementary reads refuse OPERATION_BUSY while normal maintenance runs. Independent
unit readback identifies the renewal tick and an active directory writer. No lock is
bypassed; a bounded read-only wait for both inactive services precedes the successful
native-lock read. There is no application effect replay, fabricated terminal or hold.

## Public client path and first observed failure

The retained existing test identity, pinned importer and verified client binary are reused
with the retained dependency environment. Only evidence destinations change. Profiles are
freshly obtained by the normal challenge/proof/delivery path; no new identity, administrative
forward or ordinary-broker fallback carries the probe. Raw profile/proof material stays private.

| Boundary | First check20:47–20:48UTC | Focused repeat20:50:59–20:51:32UTC |
| --- | --- | --- |
| Challenge / profile / native import | 200 / 200 / exit0 | 200 / 200 / exit0 |
| Public bootstrap / carrier / Family auth | Connected, authenticated | Connected, authenticated |
| HTTPS | 4/4 PASS, end-site TLS verified | 4/4 PASS, end-site TLS verified |
| DNS | 2/3; AAAA times out at5000ms | 3/3 including AAAA and NXDOMAIN |
| Mux / client exit | FAIL / 1 | PASS / 0 |
| Expected NL1 egress | Not reached by the failed acceptance sequence | PASS |
| Existing identity | Unchanged | Unchanged |

Between checks, bounded TCP DNS queries to the actual same-namespace resolver for
example.com A/AAAA both return NOERROR with two answers and0ms query time. This does not
identify whether the earlier client deadline came from resolver delay, carrier scheduling
or delivery. The failed run is retained, not relabelled PASS; no unsupported root-cause
claim or DNS/server configuration change is made. The repeat is justified by that concrete
failure and stays on NL1 only, not a four-route matrix or another Russian-phone attempt.

NL1's actual service is `family-connect-restricted-bootstrap.service`; it is active with
gateway PID2954593, invocation7817fbe539d7494398bc205fe9173ba2, NRestarts0, unchanged at
closeout. The similarly named inactive friends-restricted-bootstrap unit is not the live
gateway and is not restarted as a supposed fault.

## Preservation, cleanup and evidence

No deployment/version/APK, production configuration, permissions, firewall, registrations,
identity, authority, floors, DB snapshot, existing OWNER bindings or RU baseline is changed.
No service restart, operator renewal, recovery closure or timer hold is performed. Normal
maintenance continues; public test uses only the existing test identity. No claim is made
that ordinary live database contents freeze during normal service operation.

At20:54UTC no own probe processes or own transient consumer-check units remain. Both timers
remain enabled/active; actual OWNER/SSH agent binding and NL1 gateway invocation still agree.
No automatic retry, queued investigation or future monitoring task is created. Finite OWNER
expiry remains an operational limit; laptop-off service autonomy is not newly established.
Russian-phone result is **UNVERIFIED — unavailable**, not inferred from own-client PASS.

Private evidence: `state-client-build/mesh-emergency-20261221/`.
Strict receipt SHA256: `cb7453f50746b231863f8fcca9b62bb71ae7d1f96481aa6524cf4b664c5bfb0c`.
Successful client receipt SHA256: `b69b83b1f1fec1d4c8dee156ca99a7d606e41e8644f3bf215269e6208bb06bb7`.
Final maintenance read SHA256: `922de02edf57135b57d0f34ced61eacb393f57eb1402e3c0072ca1c604d3ce82`.
Addresses, identities, profiles, raw journals/network evidence remain outside Git.
