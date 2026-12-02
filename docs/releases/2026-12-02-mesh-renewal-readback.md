# MESH renewal restoration — service-context readback,2 December2026

## Follow-up18:01UTC — unchanged hosting is not a causal diagnosis

Owner reports no hosting configuration change since yesterday and that MESH worked today.
The latter is independently confirmed: both original native probes passed full authentication,
HTTPS/DNS/egress at12:54–12:56UTC. This does not imply continued health after expiry. Due renewals
subsequently failed; current leaf/CRL expired16:45:45UTC. A time-dependent failure does not require
a new deployment or panel configuration change. The original outage/network actor remains UNKNOWN;
the earlier network handoff is an investigation option, not proof of a provider fault.

Fresh three-node readbacks18:01:14–18:01:15UTC retain failed/PID0 gateways, expired material,
unchanged node state files and completed ledgers, absent current ownership and the old cleaned
COMMITTED coordinator. Runtime aggregate remains the same e9fd source as the accepted midday
recovery; interpreter/config/SSH bindings match the previous observation. RU's database digest
does change, so this is deliberately not a claim that the live product database is frozen or
that every background effect is absent. Its cause is not assigned to a scheduled invocation.

The new natural invocation`4fb59400e7414a1b8951faef8a5bf540` reports FAIL_CLOSED /
REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED at17:55:48.291583UTC. Service exit1 follows separately
at17:57:16.190087UTC. Operation ID and exact phase are not emitted and remain UNKNOWN. This is
the eleventh observed due failure, not the preceding invocation or old manual recovery.
No new manual recovery, forced renewal, settings change or user traffic acceptance occurs.
[Separate immutable receipt](2026-12-02-mesh-renewal-followup-1801.receipt.json).

## Detailed17:47UTC checkpoint — retained

Status at **17:47:45UTC /18:47:45Europe/Brussels: NOT RECOVERED**. Both NL MESH gateways are
failed/PID0; complete post-expiry connection and real due automatic renewal have NOT passed.
This is an operational incident, not a planned engineering outage. Work starts at feature
`aaeb67fed38e9609334149cff792bf00e855b5f0`; main`da94566acb770dc758a1e057f02bfef784585a75` is untouched.
The owner prioritizes restoration over the queued full installed application successor.
[Sanitized immutable observation](2026-12-02-mesh-renewal-readback.receipt.json).

## Actual current lifecycle state

- Independent pinned management readbacks17:47:33UTC cover RU/NL1/NL2, not cached16:47 data.
  The two profiles retain their earlier hashes; leaf and common CRL expired16:45:45UTC.
  CRL sequence/floor27493 and minimum revision1 agree. No expired credential is admitted.
- Both authority signatures validate independently; issuer expiry is **16January2027,22:36:48UTC**.
  Ordinary leaf/CRL renewal remains the applicable material type. There is no evidence requiring
  a new offline authority, vault opening or expired-authority workflow.
- NL1 directory expires16:50:28.512911479UTC, NL2 at16:50:33.114179468UTC. RU copies match the
  respective node bytes. Actual current directory validation refuses expiry. Cryptographic
  predecessor/profile binding checks do not constitute permission to run expired readers.
- Each renewal state contains only`operation.lock`,`completed.json` and archives: no current
  owner, plan, reconciliation or active native start-intent. Full ledgers remain byte-identical
  over the observations: RU443,NL1443,NL2249 entries. Current completed archive manifests and
  members verify: RU8/NL1 seven/NL2 seven files. This is not a full historical archive audit.
- Coordinator still has the old`owner-live-mesh-20261202-directory-recovery`, COMMITTED,
  commit_decided=true, with retained first cause NEW_DIRECTORY_NOT_READY. All three terminal
  node records are CLEANED. The historical explicit start audit remains historical, not a new
  start instruction. No actual current commit-decided/unresolved operation was found to forward.
- Absence of a new coordinator receipt alone is not used to infer no remote effects. Current
  ownership, complete ledgers, archived terminal records, current material and state-file hashes
  are checked together. Historical scheduled operation IDs remain UNKNOWN where not recorded.

## Separate new scheduled failures

The original six failures and all their receipts are unchanged. Four additional natural invocations
return FAIL_CLOSED / REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED, status1, automatic_retry=false,
remote_alert_delivery=UNAVAILABLE. Their operation IDs are **UNKNOWN**; no old/manual/read-only
correlation ID is substituted. NOOP is not due-renewal acceptance.

| Invocation | Scheduled start UTC | Terminal receipt UTC |
| --- | --- | --- |
| `34bdb92cea324366a5366255534976a4` |16:54:41.086525|16:56:04.756786|
| `b4494692479c4c5e91d7b35b410614d8` |17:09:41.583066|17:10:17.328713|
| `677f79527f0042a09ddfe94feb6d6bdf` |17:24:41.834836|17:25:26.437363|
| `389453f8e0ff4a8fa316fef9ccf62883` |17:39:42.085859|17:40:47.130942|

Ten due failures are known in this observation window. No new transaction is identified for these
four failures. Current terminal state is independently checked rather than declaring every past
invocation effect-free. No forced renewal or completed manual replay occurs.

## Exact service-context diagnosis

Installed source aggregate remains`e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
Controller configuration hash is`a3fae10e013b770bf4edf1e18ceec3046c4670feee784f3f567ea0a256c30801`.
RU runtime is`/var/lib/fc-profile-control/mesh2-fcb3116414571654/renewal`; interpreter is
`/opt/apps/family_connect/friends-access/venv/bin/python`, resolving to Python3.14. NL2 retains its
separate installed Python3.12/runtime path; it is not assumed to share RU's executable path.

The installed renewal entry remains the pinned serialized-directory controller. All fragment and
drop-in bytes, loaded ExecStart, UID/GID, SSH bind mounts and file metadata are captured privately.
NeedDaemonReload=no. Root UID/GID0, ProtectSystem=strict, ProtectHome, PrivateTmp, NoNewPrivileges,
AF_UNIX/INET/INET6 restrictions, LimitCORE0 and the two existing narrow writable paths are preserved.
Effective start timeout is10minutes, stop timeout90seconds, KillMode=control-group.

The read-only diagnostic uses the actual interpreter, trusted`construct`, existing controller
configuration and native SshNode/LocalNode calls inside a separate transient systemd unit with
those sandbox bindings. It changes only the diagnostic entry, not production units. It calls
public-authority/public-gateway/inspect and the existing read/reconciliation logic, **never**
acquire, prepare, stage, promote, resume, cleanup or controller.run. Diagnostic source and response
length/hash/exit/timeout/category evidence are pinned in the receipt; private material stays private.

Forced routes remain`family-restricted@185.10.158.212` and`family-restricted@185.10.158.196`, command
`restricted-sync`, canonical CREDENTIAL_RENEWAL_RPC. They retain the existing sync key, each exact
known_hosts file, StrictHostKeyChecking=yes, IdentitiesOnly=yes, -F/dev/null, BatchMode=yes,
ConnectTimeout8 and the already-installed ConnectionAttempts3 wrapper. No new retry policy.

| Phase | Actual result |
| --- | --- |
| RU public-authority and inspect | PASS with source/material binding |
| NL1 public-gateway and inspect | Some valid replies; subsequent calls SSH255/connection timeout |
| NL2 inspect | Some valid replies; subsequent calls SSH255/connection timeout |
| NL2 public-gateway |17:07/17:12 refusal;17:17 valid reply;17:37 refusal|
| Complete membership/authority/CRL/profile read | No complete native acceptance in this window |

Failed calls take approximately26seconds, return stdout length0 and stderr length67, categorized
as Connection timed out. The parser sees empty input (MALFORMED_INPUT); that is not evidence of
malformed remote JSON or a broken key/source/schema. Correct signed/bound replies also occur.
The demonstrated current refusal is **intermittent connection establishment before forced RPC**.
Normal laptop root SSH is management access only, not a replacement acceptance path.

At17:40 and17:44 a bounded read-only experiment adds temporary private SSH ControlMaster sessions
to the diagnostic only, without proxies/relays, new keys or mutation actions. Initial connection
failure remains; both complete read cycles in the second experiment refuse. This is **not a
qualified mitigation**, and no transport/renewal configuration is installed. No broader logging
or transport framework is introduced. Diagnostic helpers/failed attempts remain private evidence.

## Network boundary, not provider attribution

Simultaneous immediate-mode, line-buffered header-only captures cover17:16:50–17:18:31UTC on
RUens3 and bothNLeth0. Captured/received counts are221/221,8/8,2/2; kernel capture drops0 each.
For the interior window17:16:53–17:18:27, match source/destination/ports/SYN sequence:

- RU→NL1:28 outgoing unique SYN flows,3 matching ingress,25 without a matching NL ingress.
- RU→NL2:13 outgoing flows,1 matching ingress,12 without matching ingress.
- Example RU:39130→NL1:22 sequence753111693 leaves17:17:31.236617, repeats through17:17:38.400966,
  and is absent at NL1 ingress. RU:35194→NL2:22 sequence4108191414 also lacks matching ingress.

These counts include concurrent native collectors and do not assign every tuple to one diagnostic
RPC. Successful matching flows exist; this is not a total partition. The earlier buffered capture
is retained but not substituted for the complete immediate-mode capture.

Normal routes remain in place. The bounded host inspection shows no corresponding local rule or
XDP/tc ingress filter establishing the drop. At17:37 physical TX errors/drops are0 and qdisc
backlogs0; conntrack is not full. These observations do not expose upstream filtering or prove
which provider/router drops traffic. No firewall, routing, Docker or resource policy is changed.
The original pre-expiry traffic failures remain independently UNKNOWN, not explained by later expiry.

## Post-expiry user path and cleanup

The existing authorized FLEET_MESH_PROBE_1 identity is used with the pinned native public probe
sources. Both NL attempts17:21 receive verified HTTPS/TLS1.3 challenge503/unavailable. They do not
reach directory delivery/import, Family authentication, mux,4 HTTPS,3 DNS or expected-egress tests.
Those downstream stages are NOT_RUN/BLOCKED, not PASS and not a newly diagnosed DNS failure.
No new identity/invitation, real recipient, user data or emergency carrier/SSH forwarding is used.
Normal verified public load HTTPS returns200 at17:28:37, but nodes={} — no fresh NL load acceptance.

17:47 readback: NL1 invocation`6fa2e3ee77f146638b5ecc4ecb8739c3`, NL2
`e144c0c884b747219bb76869e831c0a3`, both failed/PID0, unchanged. RU HTTP remains active with its
original PID178983/invocation. Both actual renewal/directory-sync timers are active/enabled,
NeedDaemonReload=no. Renewal retains OnBoot2min/OnUnitActive15min/Accuracy10s. No own holds exist.
All own transient diagnostic units have been collected; bounded tcpdump processes are gone.
Only private diagnostic/audit files and transient read-only units were created, not installed
service/configuration changes. No rollback is performed or required for runtime configuration.

## Concrete network handoff and recovery gate

**Next action requires visibility/repair of the unresolved RU↔NL network path.** For the hosting
network operator, provide only public endpoints185.251.89.19↔185.10.158.212/185.10.158.196, UTC
capture window and the matched SYN examples above. Request checks of filtering, return routing,
security/anti-abuse rules and packet delivery between the observed interfaces. Do not assert
provider fault, ask for a blanket firewall disable or disclose keys/profiles/raw private evidence.
The available hosting integration discovery did not expose a suitable provider control route;
no hosting-panel setting or external ticket was changed/sent on the owner's behalf.

After actual native service-context reads/reconciliation pass, refresh all three owners/current
profiles/archives and coordinator again. If unresolved ownership appears, reconcile that exact
operation; commit-decided uses its current forward contract. If none exists, expired directories
and stopped readers must be checked against the ordinary bounded recovery prerequisites before
any effects. Do not start an old profile or reuse the cleaned manual ID. A necessary new manual
recovery must be labelled manual; the next natural due renewal remains a separate acceptance gate.
Require valid successor material, signed directories, terminal cleanup, original timer policy,
both full native traffic probes and fresh load before declaring restoration.

## Engineering scope retained

Support-only runtime75/profile/root operation5/completed repeat/decision packet remain READY,
not rebuilt or delivered. cf9,27fa,arming and historicale825 UNKNOWN retain their proven scopes.
Full installed legacy application successor remains the single queued engineering step after the
operational blocker; production decision/delivery/stop, application/boot and HA-02 gates stay open.
No full VM, general disk audit/cleanup or release/version/catalog change. The repository delta is
documentation/receipt only: validate JSON, evidence hashes, local links and whitespace; do not
claim new runtime CI or reuse old CI as evidence that the network incident has recovered.
Receipt JSON, pinned private evidence, unchanged original receipts/package, all referenced local
links and whitespace checks PASS. The private evidence index also retains failed diagnostic
attempts separately; none are rewritten into a recovery success.
