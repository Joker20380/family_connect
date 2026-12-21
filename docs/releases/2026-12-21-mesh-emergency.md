# 21 December — emergency MESH service verification

## Current continuation — 22:20UTC, incident OPEN

The owner still reports MESH unavailable. Phone access, ADB, APK installation and Android
diagnostic collection are excluded. This continuation uses the same checkout/session and
existing test identity; no delegation, new worktree, VM, relay/R2 or product deployment.

**Public MESH establishes and transfers data, but the sustained latency gate does not pass
on either node. No causal service repair is claimed.** The20:54 short PASS below is historical,
not closure of the user incident. There is no justified additional restart of a gateway that
has just been replaced by normal maintenance and continues passing authenticated traffic.

### Current service and actual automatic renewal

At21:59UTC independent strict reads find CRL27644 still valid and the previous operation
CLEANED3/3, not expired or RECOVERY_REQUIRED. The actual OWNER agent environment and current
consumer paths work. A material-refresh recovery is therefore not substituted for MESH repair.

The normal renewal timer subsequently fires22:07:20UTC. Its installed serializer completes
22:08:53UTC with operation `scheduled-1797890840-602a28301109e12e`, CRL27645 and no first_cause.
This is not an operator launch: no start/restart/issuance command is issued in this block;
the observed timer trigger agrees with the service start. Independent strict read22:09:02
confirms COMMITTED/CLEANED3/3, no participant owners, trust/signatures/floors and published
directories matching the current material. RU and both node source closures remain e9fd3175.

| Current item | Fresh readback |
| --- | --- |
| Leaf/CRL issued / expire | 21December22:08:06 / 22December02:08:06UTC |
| Next90-minute policy threshold | 22December00:38:06UTC; not a promised exact timer execution |
| NL1 directory expiry | 22December02:08:40UTC |
| NL2 directory expiry | 22December02:08:43UTC |
| Actual gateway unit, both nodes | `family-connect-restricted-bootstrap.service` |
| NL1 / NL2 new process | PID3139992 at22:08:40 / PID103957 at22:08:43UTC; NRestarts0 |
| Executable | Accepted unified-a597d2a gateway, SHA25670e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6, unchanged |
| Actual bindings | `/proc/MainPID/cmdline` selects the canonical profile and directory paths; actual process namespaces read independently |
| Maintenance22:15 read | Native-lock evaluation NOOP, due=[], alerts=[]; current transaction COMMITTED |
| Automatic servicing | Renewal exits0; directory22:14:49–22:14:55 exits0; both timers enabled/active/waiting |

The gateway process changes belong to that normal issuance. Their effective arguments and
accepted executable remain unchanged; profiles/floors advance normally, never by snapshot
restore or expiry editing. The strict helper reports protected product row comparison
NOT_ASSESSED_NO_ISSUANCE_PERFORMED; it must not be presented as a fresh row-by-row DB audit.
No operator DB, registration, identity, authority, permission or firewall edit occurs.

### Public tests, including failures

All profile deliveries use fresh normal authenticated challenges and the existing own test
identity. Native import validates the public delivery. Delivered authority/family/gateway,
minimum revision/CRL and revocations match the running gateway's actual profile. The common
Family protocol and LEGACY64 Mux contract authenticate successfully; no field/contract mismatch
is found on this route. This does not inspect an unavailable user's cached client profile.
The probe disables ordinary broker fallback and traverses the public bootstrap/carrier, not
an administrative SSH tunnel. End-site TLS and expected node egress are checked separately.

| Test | Result |
| --- | --- |
| Original retained NL1 client22:03:10–22:04:17 | Family auth PASS; HTTPS3/4, one `HTTPS response invalid`; DNS/egress not reached; exit1 |
| Correlated NL1 diagnostic22:09:12–22:10:17 | Initial HTTPS4/4, DNS A/AAAA/NXDOMAIN3/3 and expected egress PASS; continuation new HTTPS reaches8s limit; exit1 |
| Original retained NL2 control22:12:01–22:12:53 | Profile/bootstrap/auth, HTTPS4/4, DNS3/3 and expected NL2 egress PASS; exit0; not a sustained acceptance |
| Complete NL1 same-session window22:14:12–22:16:10 | Initial public checks PASS; continuation DNS6/6, persistent HTTPS6/6, new HTTPS5/6; all18 outcomes retained; exit1 |
| Complete NL2 same-session window22:16:38–22:19:12 | Initial public checks PASS; continuation DNS6/6, persistent HTTPS6/6, new HTTPS5/6; all18 outcomes retained; exit1 |

Each complete continuation is one bounded session, without replacement of its persistent
HTTPS connection. Its six rounds retain successes and failures rather than reconnecting
until a PASS. Both failed new-HTTPS samples reach exactly the observer's8s per-round deadline,
with `context deadline exceeded` and `HTTPS response invalid: TCP forwarding reset`.
That reset can be produced by the observer's cancellation; it is **not proof of a server-
originated reset or that the browser could never complete with a longer deadline**.
No deadline is enlarged to manufacture success. Both full-window verdicts remain FAIL.

The first correlated diagnostic stopped collecting the round on the first failure, retaining
only two outcomes. It is not called a complete window. The observer was corrected to collect
all three outcomes in every round and retain a failed aggregate verdict. One complete window
per node follows, with the same8s budget. No further live retries are performed.

### Correlation and the unrepaired boundary

The diagnostic harness emits the existing descriptor-derived session tag, not a time-only
guess. Exact tags match64,80 and89 live gateway records for the correlated diagnostic and
the two full windows. Tags and raw records remain private. For the full windows, server
carrier terminal events occur22:16:31 and22:19:31UTC, after client shutdown22:16:10 and22:19:12.
They cannot be used to claim that a gateway carrier failure caused the earlier client deadline.
The existing session and DNS continue working during other rounds; a hung whole gateway,
lost ongoing carrier or expired admission is not established.

Direct same-host HTTPS controls to the same four targets all return200: NL1 68–94ms,
NL2 147–216ms. These isolate basic server Internet reachability; they do not replace MESH
checks. NL1 has77 descriptors,29MB RSS and8 threads at the sampled instant; no saturation
predicate for a service restart is found in that short observation.

The original20:48 AAAA error is retained unchanged: `context deadline exceeded` at5000.69ms,
while A and NXDOMAIN passed. That old client output has no descriptor/session tag; the exact
historical server session cannot be reconstructed from timing alone. New receipt timestamps
do not make its attribution stronger.

**First observed failing application boundary:** after successful Family authentication/Mux,
an HTTPS response fails or exceeds the diagnostic deadline. **Missing causal observation:**
gateway-side upstream read/write progress for that exact failing session and Mux stream,
before the client deadline. Existing live records do not separate that progress from carrier
delivery delay. A further blind restart/configuration change is not a qualified repair for
this evidence. Neither node is labelled unconditionally ready for stable ordinary use.

### Custody and cleanup

The original pinned clients are retained. The bounded continuation reuses the existing
renewal-traffic observer and the283-member pinned native source closure, adding only harness
correlation, complete result collection and error reporting. No production transport source
or binary is replaced. Local focused harness checks pass; no broad suite or VM is launched.
Private source/build attempts, including failed preparation/build guards, are retained and
not confused with live VPN attempts. The intermediate collector variant with a deferred
diagnostic-map write is never run live; the actual window emits it before channel transfer.

Final OWNER process/invocation/restart count and real agent identity remain unchanged;
expiry22December07:53:59UTC. Both actual consumer-adapter inspections pass, and socket access
works in all four consumer namespaces. RU listener/session/socket custody remains intact.
At22:20UTC own clients/build containers and transient checks are gone, no timer holds created.
No phone action, new APK, manual gateway restart, operator fleet issuance or recovery replay.

Private evidence: `state-client-build/mesh-service-20261221b/`. Raw profiles, identities,
session tags, addresses and network/journal details are not committed. The incident remains
OPEN; automatic maintenance is verified, but a causal MESH repair and steady acceptance are
not achieved. AWG/TCP, Android, relay/R2 and unrelated queued tasks remain paused.

## Historical operational result — 20:54UTC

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
