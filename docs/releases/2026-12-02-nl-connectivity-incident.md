# NL connectivity incident — 2 December 2026

## 3 December11:12UTC — morning scheduled renewal and finite continuity

Fresh readback, not the06:53 report, establishes natural09:07 invocation
`8cf2f27219cc417a87c74df5b2fbdc49` → `scheduled-1796288826-cd0437383d77c31a` → COMMITTED09:08:15UTC /
CLEANED all3. Floor27498, current leaf/CRL13:07:34UTC; authority/identities preserved, no current owners.
Latest unchanged native tests pass both complete user paths (NL1 11:05:01, NL2 11:10:16UTC), with
fresh load11:12:38UTC. NL2 also has separately preserved3/4,0/4 and diagnostic3/4 HTTPS failures:
destination TLS verified, HTTP response `unexpected EOF`, DNS/egress not reached. Subsequent PASS
does not identify their cause or establish sustained stability. Historical network cause stays UNKNOWN.

Before the noon deadline, unchanged accepted adapters are qualified with new finite grants/configs
through16:45UTC and switched between operations. Renewal/directory/load pass their actual restrictions,
old forward and exact owned noon grants are retired, original timers restored and own holds removed.
New forward stops16:44:59UTC, Restart=no; it remains dependent on OWNER and has no implicit renewal.
Post-switch11:07 scheduled NOOP/exit0 confirms ordinary readback, not another due renewal. Next due
opens11:37:34UTC, expected poll about11:52UTC. No manual/scheduled replay, new authority, reverse retry,
provider message, support75 delivery or HA work. Permanent transition needs the explicit server/access/
trusted pin required by the existing relay contract. [Exact evidence and effects](2026-12-03-mesh-morning-renewal-continuity.md).

## 3 December06:53UTC — repeat expiry outage, manual recovery completed

The previous OWNER forward stopped03:59:59UTC at its finite deadline; route/grants expired04:00UTC.
An intervening overnight scheduled operation is COMMITTED/CLEANED, floor27496, but its successor
leaf/CRL expired05:17:18UTC. At fresh06:24 preflight both gateways were failed/stopped and profiles
expired, with no current owners. This establishes the current lease/expiry failure chain, not the
historical network actor or the cause of earlier pre-expiry traffic failures.

New ordinary manual operation `owner-mesh-20261203-expired-owner-channel-recovery` finishes
COMMITTED/CLEANED all3 after preserving its initial `NEW_DIRECTORY_NOT_READY` result and using the
checked current-commit forward branch. No old manual replay, new authority, expired reader or
weakened pin. Current floor27497 and leaf/CRL10:31:15UTC; signed directories agree. Both full native
user paths subsequently pass, including4HTTPS/3DNS/expected egress; NL1 unchanged-CLI repeat and
three fresh public load samples pass. Initial mux refusals remain separate UNKNOWN evidence.

New source-pinned OWNER packages/grants expire12:00UTC, forward stops11:59:59, Restart=no. All3
consumers retain actual UID/sandbox/deadlines; original timers restored and own holds removed.
This is **temporary manual restoration, not OWNER independence or new automatic-renewal acceptance**.
Natural due on the replacement lease opens09:01:15UTC. Direct restricted RPC still refuses; one NEXT
is the explicitly supplied always-on server and existing relay qualification contract. No provider
message, unverified relay, reverse-candidate replay, support75 delivery or HA/application work.
[Exact effects, failures, rollback boundary and receipt](2026-12-03-mesh-expired-owner-recovery.md).

## 23:03UTC update — reverse refusal localized, OWNER continuity retained

[Exact invocation-bound diagnostics](2026-12-03-mesh-reverse-boundary.md) distinguish corrected local
startup/auth/listener errors from subsequent TCP reconnect failures and NL2 established-stream loss.
No new network sweep, candidate replay, production mutation or provider message. Current valid
material/floor27495, signed directories, running gateways/HTTP and COMMITTED/CLEANED unowned state
are independently read back. The accepted full user paths and real renewal through OWNER stand;
autonomy does not. OWNER forwarding is active, Restart=no, stops03:59:59UTC; lease/grants04:00UTC.
One NEXT: explicit authorized always-on server/access/pin for the
[service relay contract](../operators/mesh-service-relay-contract.md), or proven repaired existing path.
Historical network attribution remains UNKNOWN; main/support75/HA scope is unchanged.

## Current22:49UTC — genuine scheduled renewal; OWNER dependency remains

The natural22:31 invocation `45d9f6805c634cf4a24e3f2f5db00de3` creates real operation
`scheduled-1796250690-b9d3213c2f27ce49`, COMMITTED22:32:56UTC without manual recovery. All three
archives independently validate CLEANED and owners are absent. New leaf/CRL expire3December02:32:13UTC,
floor27495; authority/identities preserved. Both later native probes pass HTTP200/import/authentication,
4HTTPS/3DNS/expected egress. This is automatic renewal through OWNER, NOT autonomous acceptance.

Server-originated control passes individual RPCs but fails sustained/loss/reconnect qualification;
its units/grants are retired without switching consumers. Reverse existing HTTPS8443 also refuses
3/3 on each NL. A separately qualified bounded OWNER replacement now serves renewal/directory/load
until04:00UTC; old forward and old leased grants retired, original timer/resource policies preserved.
The laptop still cannot be switched off without losing maintenance. No support75/application/HA work.

Fresh intermediate HTTPS/DNS/HTTP refusals remain separate evidence. NL1's final egress-only refusal
is traced to an NL2-only guard in the diagnostic CLI and corrected there; this does not explain earlier
media failures or the historical outage. Final load is fresh on both NL; one intervening public HTTP
connect failure is retained. Historical network cause remains UNKNOWN. See the
[operational report](2026-12-02-mesh-autonomous-maintenance.md) and
[immutable receipt](2026-12-02-mesh-autonomous-maintenance.receipt.json).

## Earlier20:24UTC — both NL user paths restored; temporary maintenance dependency

New ordinary manual operation `owner-mesh-20261202-owner-control-recovery` is COMMITTED/CLEANED.
Independent strict readback verifies both valid successor profiles, shared CRL/floor27494 and
unchanged authority; leaf/CRL expire23:48:44UTC. All three terminal archives validate, owners absent.
Both native probes pass HTTP200 directory/import, Family authentication,4HTTPS/3DNS and correct NL
egress after expiry; no SSH tunnel carries user traffic. Both public loads pass three subsequent
cycles20:21–20:22UTC after the load-only low-overhead adapter, without raising CPU/memory/deadlines.

The direct RU→NL path was not repaired or accepted as autonomous. A qualified, leased control-only
OWNER route preserves end-to-end NL host pins, restricted keys/forced commands and RU authority/state.
It requires the OWNER computer online and expires01:15UTC3December. Timers retain original policies,
own holds are removed; natural20:01/20:16 invocations report successful NOOPs, not due renewals.
Real due opens22:18:44UTC, first later normal poll approximately22:31UTC. **Remaining operational
gate: OWNER-independent control and a natural due-renewal witness.** Do not switch to HA/application.
Support75 is READY and untouched/not delivered. Historical failures and UNKNOWN operation identities
are retained. The original outage/network actor remains UNKNOWN; post-expiry recovery does not
explain the earlier pre-expiry traffic failures or the separate RU direct AWG/TCP/paid-watch issue.

[Exact restoration, constraints and rollback](2026-12-02-mesh-owner-control-recovery.md),
[new immutable receipt](2026-12-02-mesh-owner-control-recovery.receipt.json).

## Historical18:26UTC — controlled transport boundary, not restored

Two additional natural due failures are preserved:51831e55a3c6479c89039a8ac869de99 at18:10:36UTC
and c48b2927a69848bda4153e2f050de737 at18:25:45UTC. Both FAIL_CLOSED, operation/phase UNKNOWN;
thirteen observed due failures in total. Fresh post-terminal three-node state is unowned and
unchanged; both NL gateway units failed/PID0 with expired material. Native probes still stop at503.
Controlled paired packet captures distinguish twelve exact test flows on22/443: three connect;
nine time out and their SYN sequences are absent from the destination capture. A diagnostic-only
IPQoS change fails all four calls; no production fix, forced renewal or old operation replay occurs.
See [bounded continuation, evidence and unsent network handoff](2026-12-02-mesh-transport-boundary.md).
The network actor and historical outage cause remain UNKNOWN. Hosting settings being unchanged
does not contradict these measured losses. Support-only75 is unchanged and not delivered.

## Current18:01UTC — unchanged expired material, next natural failure retained

New invocation`4fb59400e7414a1b8951faef8a5bf540` reports FAIL_CLOSED17:55:48.291583UTC;
unit exit1 is separately observed17:57:16.190087UTC. Operation and exact phase remain UNKNOWN.
Fresh three-node readback still finds both gateways failed/PID0, expired leaf/CRL, no current owner
and unchanged completed ledgers. This follow-up performs no recovery or production mutation. Owner reports unchanged hosting
settings; today's earlier successful MESH is confirmed by the original native probe receipts.
Neither a hosting change nor provider fault is inferred. See the
[separate follow-up receipt](2026-12-02-mesh-renewal-followup-1801.receipt.json) and
[readback report](2026-12-02-mesh-renewal-readback.md#follow-up1801utc--unchanged-hosting-is-not-a-causal-diagnosis).

## Current17:47UTC — restoration blocked on native inter-site connectivity

Both NL gateways are still failed/PID0 with expired leaf/CRL and directories. No new successful
automatic renewal or manual recovery; ten due failures now observed. Latest scheduled invocation
`389453f8e0ff4a8fa316fef9ccf62883` fails17:40:47.130942UTC; operation ID UNKNOWN, not the old manual ID.
The service-context read path, safe error/response diagnostics, exact current three-node ownership,
archives, source/pins, bounded packet captures and post-expiry probes are recorded separately:
[restoration/readback report](2026-12-02-mesh-renewal-readback.md),
[receipt](2026-12-02-mesh-renewal-readback.receipt.json).

The concrete observed refusal is intermittent RU→NL TCP connection establishment failure before
the forced-command response; its network actor and the original interruption cause remain UNKNOWN.
No installed parsing/key/source defect is demonstrated. Connection reuse was tested read-only and
also refused, not deployed. Valid authority does not authorize expired readers. No current unresolved
node ownership was found; old COMMITTED/CLEANED recovery is not replayed. Native post-expiry probes
fail at challenge503, before directory delivery/authentication/traffic. Timers remain active/enabled;
no own holds or diagnostic processes remain. Production recovery is NOT performed. External
network-path visibility/repair is needed before the checked ordinary recovery prerequisites hold.
Support-only75 READY and the queued full application successor remain separate and untouched.

## Earlier16:47UTC observation — retained

**16:47:13UTC independent read-only confirmation: both NL current leaf AND CRL are expired.**
NL1/NL2 original profile hashes remain unchanged; expiry16:45:45UTC /17:45:45Brussels is now past.
No successful due renewal or replacement credentials is observed. Direct management SSH remains
reachable with existing strict pins; that is not MESH authentication/traffic acceptance.
[Post-expiry receipt](2026-12-02-mesh-post-expiry.receipt.json). No forced renewal, replay or mutation.

Latest16:42:20UTC read-only follow-up: the16:39:40 invocation
`3701ed7abefe415bb4ddca52027330ae` terminates16:40:11.546756UTC with
FAIL_CLOSED/REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED, automatic_retry=false and alert delivery
UNAVAILABLE. This is the sixth due failure, not NOOP or successful renewal. Its operation ID is
not exposed by the terminal receipt and remains UNKNOWN. Last checked leaf/CRL expiry is
16:45:45UTC /17:45:45Brussels; no later successful renewal is observed. No force, manual replay or
production service change. [New bounded receipt](2026-12-02-mesh-due-renewal-final.receipt.json).
Collector-profile CI/root acceptance does not resolve this operational failure or establish the
cause of the original network interruption. Earlier receipts and observations remain unchanged.

### Earlier bounded observations

Final16:25UTC read-only follow-up: the16:24 invocation5629fcc59a5b4be5896b780e34a2fdc1 terminates
FAIL_CLOSED/REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED at16:25:10.074942UTC. This is the fifth retained
failure in the due window, not NOOP or a committed renewal. Earlier receipts are unchanged;
[new final-check receipt](2026-12-02-production-profile-final-check.json). The last independently
checked NL credential/CRL expiry remains16:45:45UTC /17:45:45Brussels. No force/replay/service change.

## Due-renewal follow-up — observed through16:11UTC, FAIL_CLOSED

The earlier12:54–12:58 recovery acceptance remains in its measured scope, not sustained health.
Installed policy has90-minute leaf/CRL threshold: due15:15:45UTC; retained expiry16:45:45UTC /
17:45:45Europe/Brussels. The15:10:40 NOOP had5705s headroom and due=[]; it is not renewal acceptance.

| Scheduled start UTC | Invocation | Terminal UTC | Result |
|---|---|---|---|
|15:24 |`7467ab4408494a87b5b9799496bc6c3b` |15:25:17.748369 |FAIL_CLOSED |
|15:39 |`89d5ae5fca1d4f97a17c388fbf9b6f56` |15:40:37.775050 |FAIL_CLOSED |
|15:54 |`776bb17bdb2a4cc191362da64584fbd2` |15:55:06.459955 |FAIL_CLOSED |
|16:09 |`cf5c3d158e724729a91a2851a9765b49` |16:10:06.772964 |FAIL_CLOSED |

All report REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED, automatic_retry=false and alert delivery
UNAVAILABLE. The inspected durable coordinator transaction remains the original manual
owner-live-mesh-20261202-directory-recovery/COMMITTED; no new scheduled commit is observed.
Failed scheduled operation IDs are not emitted in terminal logs or recovered from that transaction;
they remain UNKNOWN. Do not assign the historical manual ID to these invocations or claim no effects
solely from missing new receipts. [Separate due-cycle receipt](2026-12-02-mesh-due-renewal.receipt.json).

Fresh15:58–16:02 native readiness/import and MESH authentication succeed on both NL; signed imported
directories are issued15:50 and expire16:50. Both installed leaf/CRL still expire16:45:45, unchanged.
Full bounded traffic FAILS: NL1 HTTPS2/4, NL2 HTTPS3/4, DNS0/3 on both, no expected-egress acceptance.
Both probes reap their own processes and preserve the existing identity; no relay/SSH forward.
RU's штатные fc-load SSH routes to both NL22 and TCP443 time out. Direct laptop pinned management
reaches both nodes; local load/memory/disk are observed without a resource-limit or service change.
Cross-node strict credential readback also refuses at NL public-gateway. NL2's older system
cryptography lacks UTC convenience attributes; a separate compatible read-only check succeeds.

These are new retained failures, not overwritten by earlier recovery PASS. They do not establish
the actor/cause of the previous outage. RU direct AWG/TCP/paid-watch remains separate. No forced
renewal, replay of the completed manual repair, production delivery/restart, policy or authority change.
Operational next decision: investigate this due-renewal/readback failure before credential expiry;
it is separate from the exact collector-profile engineering/CI NEXT and is not executed in this turn.

## Authorized normal recovery —12:34–12:58UTC

**RECOVERED in the measured NL MESH/public-load scope**, not all-user/device/transport
or sustained-stability acceptance. [Sanitized recovery receipt](2026-12-02-nl-recovery.receipt.json).
No product source/binary/unit definition, release version, routing, firewall, paid/deny
policy, TTL or CPU/memory limit changes. No emergency relay, expired-credential acceptance,
Docker/containerd restart, OWNER reboot, capture or support-mailbox authority transfer.

### Actual sequence and effects

1. Both exact fc-load UID/pinned SSH reads succeed at12:34. This precedes manual repair;
   no path repair or particular provider cause is claimed. RU→NL443 still times out in
   that sample. The earlier packet captures and failed automatic invocations remain.
2. The automatic12:26:38–12:27:56 operation
   `scheduled-1796214398-29d2a21ee606ee3a` reaches all three nodes, then ABORTED /
   DIRECTORY_INVALID / ROLLED_BACK_READERS_STOPPED, commit_decided=false. It restores
   its owned predecessor state and leaves expired readers stopped; it is not replayed.
   NL1's directory expired09:27:18; its credential/CRL expiry was09:26:51. NL2's later
   directory is also expired by the bounded recovery preparation.
3. Own RU renewal/directory-sync **timer** holds are durably recorded; existing oneshots
   finish rather than being killed. No enablement or cadence change. The accepted
   bounded publisher `f44ace11…` is already installed on both NL and independently
   verified. Root-owned short-lived configurations bind each actual profile, key/authority,
   locator, publisher source contract and directory inode/ownership. Only NL1's saved
   failed bootstrap latch is reset after proving PID0/empty cgroup; no live gateway stop.
4. First publisher stage fails on both nodes: the operator's plain runuser invocation
   omitted the existing service EnvironmentFile, yielding provider_credentials_unavailable.
   Both failed generation directories/attempt records remain. Exact evidence proves the
   attempt contains no room record or published directory. A **distinct** configuration
   generation uses transient systemd execution with the real family-restricted UID/GID
   and existing `provider.env`, never printing or copying its values. Both actual room
   stages and accepted atomic promotions pass. No READY flag or directory is fabricated.
5. Ordinary operator operation `owner-live-mesh-20261202-directory-recovery` uses unchanged
   source inventory `e9fd3175…`, the actual coordinator and both forced SSH endpoints.
   Equal three-node reconciliation and COMMIT_DECIDED succeed. Protected device/invite/
   restricted-certificate rows remain exact. The saved gateways were inactive, so the
   automatic resume contract does not start them; NEW_DIRECTORY_NOT_READY is retained
   with commit_decided=true and RECOVERY_REQUIRED. No old profile/DB is restored.
6. The accepted [current-commit forward procedure](2026-11-27-mesh-forward-reconciliation.md)
   is narrowed to this observed cause and **inactive/no-prior-start-intent** state.
   Under the actual coordinator lock and each node lock, require unchanged transaction,
   matching three-node readbacks, current signature/key/CRL/floors and >1800s headroom,
   exact installed gateway bytes, disabled boot policy and stopped state. A new audit
   intent authorizes one start per gateway. Both first invocations stay active/NRestarts0,
   publish genuinely new valid directories and preserve protected bytes. The still-locked
   controller's normal recover finishes COMMITTED with original first_cause unchanged.
   No second credential/generation issuance or old record edit.
7. Independent strict readback verifies both actual profiles, original family/gateway
   anchors, current CRL27493/revision1 and expiry **16:45:45UTC**. All three owner records
   are absent; completed ledgers and every current archive-manifest member verify
   (RU8/NL1 seven/NL2 seven files). All442/248 observed prior NL1/NL2 completed entries
   remain exact. RU protected product rows were verified separately; no unsupported
   claim of a full historical RU archive audit.
8. The first independent readiness probe retains HTTP502: the RU HTTP reader was also
   previously inactive. Only after strict COMMITTED/cleanup verification, under actual
   locks, its exact allowlisted unit gets one separately journalled start. The next
   probes use new evidence paths. Both obtain node-bound challenge/proof/delivery over
   normal verified HTTPS, import through the pinned native reader, and pass real
   Telemost/bootstrap + dedicated Family mux,4 HTTPS,3 DNS and expected node egress.
   The existing FLEET_MESH_PROBE_1 identity is unchanged; no real recipient, new invitation,
   SSH forward or emergency carrier fallback. No owner-phone/Android test is implied.
9. Both temporary publisher configurations are retired root-only with hashes retained;
   no old directory/profile is restored. Only own timer holds are removed, restoring
   original active/enabled policy. Actual automatic renewal invocation
   `36c9ca5bee584109b4c63e459e59fdf3` exits0/NOOP; four observed directory-sync invocations
   return DIRECTORIES_SYNCED. Both public NL load samples remain fresh at12:58:46UTC.

### Independent final observations

| Check | Result and measured boundary |
| --- | --- |
| NL1 gateway | PID3536005, invocationa3ca1b50e63c45b7abff28bca7279cf3, started12:50:28UTC; active/NRestarts0 at12:56:41 |
| NL2 gateway | PID4155152, invocatione70fb30dbb4c41b8aedebf41c3ae58a9, started12:50:32UTC; active/NRestarts0 at12:56:41 |
| RU HTTP | PID178983, invocation6f73b62ec1334d1da48d40aea0a6fb11, active/NRestarts0 |
| Native public MESH probes | NL1 PASS12:54:44UTC; NL2 PASS12:56:09UTC; each authentication +4 HTTPS +3 DNS + exact egress |
| Access enforcement | Both NL automatic reconciliation results applied; fresh decisions, zero expired cohort decisions; watcher/AWG/TCP original PIDs unchanged |
| Public user load | Both actual node samples fresh/non-null on normal HTTPS status endpoint12:58:46UTC |
| Scheduler | Timers active; actual NOOP and directory-sync PASS, **next due renewal NOT_YET_OBSERVED** |

RU paid-reconcile still reports `gateway-ru: unavailable` while both NL are `applied`.
Its direct AWG unit has been failed since22November, TCP is inactive since07:43UTC and
paid-watch continues restarting; the retained engine-query failure is older than this
repair. These are **not** healthy-service claims or proof that the owner's working RU
path is down. No blind RU engine restart or deny bypass is attempted. RU I/O pressure
fell substantially during observation, without a resource policy change; cause remains
unestablished. Likewise, restored SSH does not establish a durable inter-host path fix.

### Retention, recovery boundary and next check

Private evidence: `nl-incident-20261202T1041/recovery-1233/` under the original lab results
root; index SHA256 `42ec3b6728848a5e54b363bafeb405ec42b86f81bfc1143d450a1842a98efe79`.
Own root audit directories are `/root/fc-nl-recovery-20261202T1240` on RU/NL1/NL2; local
private tar copies and hashes are in the sanitized receipt. The explicit current-commit
adapter SHA256 is `d087c5623141824454909cc9dcccec64f7991ffd32fb97ab6bf20978053195e1`.
It reuses the accepted27November guard sequence, with the exact current operation/cause
and proven inactive/absent-start-intent branch, not an unrestricted recovery flag.

All original failures remain failures, including the publisher context error and the
first502 probe. In a lost-response case read the actual durable transaction/node/intent
state; do not reissue a start or rerun a completed operation. No rollback to expired
credentials, old database or directory. Temporary configuration retirement preserves
the original attempts. If the next operation fails, preserve its own first cause and
reconcile its actual decision/ownership, not this completed operation.

Single next operational gate: observe the next **due** normal renewal and both nodes'
traffic/load before16:45:45UTC. This repair does not close that gate, HA-02, support-only
production recovery, full application/boot, custody or onboarding.27fa DONE and arming
PASS remain untouched. No new runtime source/package/CI acceptance is claimed: only
safe documentation/receipt validation is applicable to this repository delta; production
readback and native traffic evidence qualify this bounded operational repair.

## Historical diagnosis — before authorized recovery

Status: **NOT RECOVERED**, observation10:40–11:57UTC. Owner reports both NL nodes
unusable, missing load and failed connections, then requests urgent restoration.
This interrupts the planned support-only collector-profile qualification.27fa DONE,
component arming PASS and prior isolated support recovery scopes remain unchanged.

## Current targets and hosting-record correction

The diagnosis uses the post-migration targets, not the retired NL server:

| Role | Current target | Binding |
| --- | --- | --- |
| RU control/public load | `185.251.89.19` | Installed RU load configuration and existing pinned SSH |
| NL1 | `185.10.158.212` | [October30 replacement](2026-10-30-nl-gateway-replacement.md), current collector catalog and pinned SSH |
| NL2 | `185.10.158.196` | [November3 permanent activation](2026-11-03-second-nl-mesh.md), current collector catalog and pinned SSH |

The owner-supplied NL2 registration explicitly names `trainhosting`/`amsterdam`:
[enrollment receipt](2026-11-01-fleet-bootstrap-2-host-enrollment.receipt.json) and
[registration report](2026-11-01-fleet-bootstrap-2.md). Its private registration
permit binds `.196` to the same approved SSH fingerprint. This historical provider
declaration is not a new inspection of its hosting panel, nor independent proof of
NL1's retail account. Earlier attribution based on RIPE allocation must not override
these records. Retired`186.246.45.246` and excluded`186.246.51.201` were not contacted.

## Initial observations — 10:40–11:09UTC

- Both current NL hosts respond to existing pinned SSH from OWNER. Independent
  TCP443 connects succeed in22/14ms. AWG/TCP/watch/load services run. This does not
  prove an authenticated user tunnel or every user's reachability.
- NL1 local load sample is12s old; NL2 sample5s old. RU HTTPS public load endpoint
  passes ordinary certificate validation and returns200, with only RU and an empty
  `nodes` map. Missing NL data is real, not a display-only explanation.
- RU→bothNL22/443 and bothNL→RU22/443/8443 time out. RU routes use the existing
  ens3 gateway. NL1 fail2ban has no banned addresses. Inspected host firewall rules
  do not establish a matching RU/NL drop; no firewall was disabled or modified.
- A simultaneous bounded header-only observation sees repeated RU TCP SYNs toward
  NL1:22 and no matching arrival at NL1. The precise upstream filtering/routing
  actor remains UNKNOWN. This does not establish a provider-wide or all-user block.
- A second line-buffered NL1 capture10:54:26–10:54:51UTC brackets a timed-out RU
  connection10:54:33–10:54:38UTC, again without matching SYN arrival. ICMP succeeds
  in both directions at≈45ms,2/2 packets each. TCP MTR retains its limited replies;
  nonresponsive intermediate routers are not themselves proof of the dropping hop.
  NL eth0 shows no attached XDP or ingress/egress tc filter; ordinary routes remain.
- Both installed gateway certificates and CRLs were issued05:26:51UTC and expired
  **09:26:51UTC**. Authority certificates remain valid until16January2027. NL1's
  bootstrap completes its four-hour process window, then fails immediate restarts;
  by09:30 it reaches start-rate limiting. The generic `bootstrap broker stopped`
  message does not independently prove its internal exception. NL2's process is
  still running; running does not make expired credentials acceptable.
- RU credential-renewal and paid-reconciliation services fail while their timers
  remain active. Node watcher receipts are fresh, but cached central decisions are
  approximately4.5hours old; the single observed cohort lease on each node expired.
  Other noncohort records remain present. No permissions, floors or expiry changed.
- RU also shows severe concurrent I/O pressure (full avg60≈75.59%) and memory
  pressure. This is retained as a separate availability risk, not proof of the
  inter-host packet loss cause. No disk cleanup, resource-limit change or reboot.
- At11:09:20–11:09:38UTC, a fresh bounded socket-connect matrix uses the same pinned
  SSH to run read-only probes on each host. OWNER→RU/NL1/NL2 TCP22/443 all connect;
  NL1↔NL2 TCP22/443 connect in≈1ms. All eight RU↔NL TCP22/443 probes time out at4s.
  This narrows the observed failure to the inter-site path, not both NL listeners
  or use of the retired address. It does not identify the upstream filtering actor
  or independently prove user VPN traffic.
- At11:08UTC, RU renewal still reports failed/1 for its automatic10:56:34–10:57:01UTC
  invocation. A separately bounded journal read times out; no missing journal
  message is inferred from that failure. No manual renewal or restart is issued.

## Requested December1 regression check — 11:37–11:50UTC

The owner suspects yesterday's changes broke a service and reports that Russia is
currently usable. That is a hypothesis to test, not permission for a blind rollback.
The December1 legacy application/arming/installed reports describe isolated work and
explicitly record production delivery/recovery NOT_RUN. Fresh installed-byte checks:

| Actual input | Current SHA256 | Installed timestamp / comparison |
| --- | --- | --- |
| Both NL gateway executables | `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6` | November4; matches accepted November27 runtime |
| Both NL paid watcher source | `69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf` | November7; processes still running since then |
| Both NL Xray executable | `4f7a4436f86798bbb5c875014e352021a1673710a45e170ccc507c5f59341940` | October30 / November2; no December1 binary replacement |
| RU/NL load monitor | `f9ec91fbcc680faf3b3b0e176b4cae38b6c6b09cbd3707dc5155ae4257253299` | November2; exact repository source match |
| RU renewal runtime controller | `59604820123def4c6b705fdddcc3075613b7360134f7cc1c4714e68f61f28fb6` | November3; exact repository source match |
| RU serialization wrapper | `9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353` | November6; exact accepted installation/source match |
| RU scoped SSH connection wrapper | `6aa6d6797cc7aa94a0376d67e22cfdd6a60e33dac5649df7d0ecdcbd37cf5d2b` | November27; exact accepted installation match |

Selected effective unit/drop-in metadata also predates December1. This is a bounded
comparison of the relevant installed components, not an audit of every file or proof
that no other action occurred. NL1 TCP's December1 21:26:37 process start is not a
binary deployment; its initiating cause is not established by the selected journal.
Do not roll back a working source merely because a different laboratory source was
committed later. The previously confirmed NL1 support-mailbox OOM remains a distinct
incident; it is not shown to explain both nodes' VPN/load failure.

The actual fleet coordinator retains operation
`scheduled-1796189185-3544292832b2370a`, COMMITTED with no first cause, all three nodes
acquired/quiesced and terminal receipt05:27:30UTC. A bounded read of the active journal
file establishes automatic renewal FAIL_CLOSED/REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED
at06:26:54,06:42:14,06:56:55 and11:42:13. Earlier rotated-journal coverage is not
established:06:26 is the earliest covered refusal, not an asserted incident origin.
No failed/completed operation is replayed. At11:40 the coordinator still retains the
05:27 COMMITTED record; no new ACQUIRING transaction is shown by that snapshot.

NL1's exact fatal receipts09:28:50/09:29:20/09:29:51 report PROFILE /
**CREDENTIALS_REJECTED**, expiry09:26:51, negative credential headroom and completed
cleanup. The runtime binary remains70e6c0fc. This identifies the immediate MESH start
refusal; it does not explain an earlier carrier failure or prove every AWG/TCP path
failed for the same reason. NL2 remains running with expired material.

At11:46, the actual installed load key/pins and **fc-load** UID fail direct SSH to
both nodes with `connect ... port 22: Connection timed out`, before SSH authentication.
These commands use ordinary `/usr/bin/ssh`, not the renewal unit's scoped wrapper;
rolling that wrapper back cannot explain away this separate observed failure.
Port443 socket probes also time out. Timers are still active; they are not silently
disabled. Directory sync explicitly reports GATEWAY_READ_UNAVAILABLE for both nodes,
zero writes/publications/restarts. Paid reconciliation records one NL1 `applied` at
11:44 amid `unavailable` results: reachability is intermittent, not a proven permanent
total block. A partial producer success is not fleet recovery.

RU active-journal targeting succeeds after broad journal queries time out. The original
260-second aggregate read timeout and22-second journal timeouts remain failures.
RU memory available≈1.21GiB of1.92GiB and swap used≈666MiB; IO full avg60≈84.10% and
memory full≈51.92% were observed. No resource policy or unrelated workload was changed;
this pressure is not established as the cause of the inter-host packet loss.

A bounded independent observer then watches the next **actual automatic** renewal,
invocation`33e7c2fd498f4af2bba812b11b8281de`, start11:56:36 and exit1 at11:57:03UTC.
Its own journal again reports FAIL_CLOSED/REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED.
The terminal receipt still identifies05:27 operation`scheduled-1796189185-3544292832b2370a`.
No manual start, copied operation, altered intent or replay was issued by the observer.
This establishes an enabled but unsuccessful scheduler, not restoration of either node.

## Synchronized path refinement — 11:28UTC

Actual header-only captures have readiness and positive OWNER→each-host controls;
final tcpdump status reports zero kernel drops. They refine, rather than overwrite,
the earlier11:09 all-timeout matrix:

- RU→NL1 and RU→NL2 ports22/443: outbound SYN observed on RU, matching arrival not
  observed at either NL capture, connections time out.
- NL1→RU ports22/443: SYN arrives at RU and RU emits SYN-ACK; the reply is not observed
  at NL1 and connection times out.
- NL2→RU ports22/443: actual handshake/connect succeeds, approximately44/48ms.

This bounds a directional loss between guest capture points. It does not locate the
hypervisor/router/ACL or establish which provider or actor is responsible. Host
firewall/legacy-table/tc/XDP checks do not identify a matching drop. Aggregate NIC
counters are not packet-specific evidence. Diagnostic controllers with failed capture
readiness and a later EADDRINUSE source-port control remain failed/partial attempts;
only the separate complete11:28 capture supports this matrix. No routes, services,
listeners or firewall rules were changed between these observations.

## Recovery boundary

No production recovery, deployment, restart, capture, support authority transfer or
new credentials have been performed. All observations use existing pinned SSH;
the initial NL2 default-known-hosts refusal is not bypassed: the established
inventory-known-hosts file supplies its already-approved pin.

The immediate technical prerequisite is restoration of the ordinary direct RU↔NL
TCP path. **Owner explicitly rejects emergency bypasses.** The suggested OWNER
relay was never installed and is not an authorized NEXT. No new listener, SSH
configuration, copied key, alternate route or firewall exception is introduced.

RIPE records identify RU allocation`RU-SPRINTHOST-RU-20180322` and NL allocation
`NL-INTERRACKS-20121120`; those are address-allocation records, not the hosting
account or proof of the responsible network. Use the documented TrainHosting
registration rather than inferring a retail vendor from RIPE. The bounded check of
the replacement/enrollment inputs establishes pinned host SSH, not an authenticated
provider-panel/API channel. No relevant TrainHosting management connector was found;
mail connector is not connected. No provider ticket was sent or provider-side policy
inspected. Host SSH access alone cannot change an upstream network policy.

After the hosting network restores the direct path, verify the existing restricted
load/management channels with the existing pins. Ordinary scheduled renewal must use its current
serialized controller and retained journals, not a copied old operator operation or
manual profile/CRL edits. Fail closed on an unresolved operation. After renewal,
independently check both installed leaf/CRL validity, bootstrap publications,
central decision renewal and fresh public NL samples. A working relay/load display
alone is not user VPN acceptance. Preserve all original failures. There is no
deployed change to roll back in this diagnostic checkpoint.

The existing renewal entry point is the installed
`family-connect-credential-renewal.service` invoking
`/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py`
with the retained mesh2 runtime/configuration. It has not been manually invoked.
No failed/completed HA support operation is reopened; support mailbox recovery is
not part of this incident's proposed normal-path recovery.

The normal source already distinguishes an expired **predecessor** from permission
to serve with expired credentials: all-activated renewal validates the signed old
leaf/CRL as input and requires a newly valid successor. The NL resume barrier includes
a previously failed bootstrap, but only after commit/reconciliation and a durable
single start intent. Thus neither an expiry bypass nor a new manual start loop is
needed. Use this existing path only after direct channel/prestate checks pass; stop
on an unresolved transaction or retained failed start, and use its specific recovery
contract rather than repeating an effect. No claim is made that these future checks
or authenticated traffic acceptance have already passed.

## Initial hosting escalation — historical wording, NOT SENT

Please investigate direct TCP filtering between RU VPS`185.251.89.19` and NL
VPSs`185.10.158.212`/`185.10.158.196` on2December2026,10:40–11:09UTC. RU→NL ports22
and443 time out; NL→RU22/443/8443 also time out. ICMP works both ways,≈45ms. These
hosts are independently reachable by pinned SSH from the operator network. RU
packet capture shows outbound SYNs; simultaneous NL1 capture sees no arrival.
NL1↔NL2 TCP22/443 connections work; the direct RU↔NL probes still fail at11:09UTC.
No matching host firewall/XDP/tc block was found. Please check upstream ACL,
anti-DDoS/security filtering and routing for these exact addresses and restore
normal direct TCP reachability without changing VPS addresses or credentials.
The interruption prevents monitoring and scheduled credential renewal. Retained
bounded MTR and header-only observations are available; no keys or user records
are needed for the network investigation.

The later private `control-1130/network-ticket.txt` and filtered
`provider-syn-headers.txt` supersede this all-direction wording for submission: they
include the successful NL2→RU direction and exact failed packet tuples. Neither is
sent. They omit operator/internal addresses, secrets and user records. Official
TrainHosting support form/contact discovery is not authenticated account access and
does not identify NL1's retail account independently.

## Evidence and source

Private bounded observations, scripts and raw journals:
`/mnt/data/fc-lab-storage-20261129/results/nl-incident-20261202T1041/`.
The original evidence index remains unchanged. Additional provider follow-up is
under its `provider-followup/` child: `path-matrix-110938Z.json` SHA256
`4adb36dce5d8a0c053186c9bf65f9468420182a0fbf6a3cce0760ec10ff23b85`;
the bounded read-only probe source SHA256 is
`48aabb6c50ad809d9a39173de0e98a6ac896772b196adbcb51c8a92a7ad92bd5`.
No message, private key, individual device record or profile is committed.
Inspection source is feature checkpoint`cee9bdbb`, runtime`cf9acc39`; production
runtime remains unchanged. This documentation change requires only link/scope and
whitespace validation, not a new historical application/arming/27fa test campaign.

Follow-up installed-source/journal evidence is in `service-chronology-1140/` under the
same private root; its diagnostic-status record distinguishes failed aggregate reads
from successful separate queries. Inspection checkpoint is `ff8bff0f`; no runtime
source change or deployment occurred. `control-1130/` retains the separate completed
network observation and its index. The earlier evidence index remains immutable.
The chronology index SHA256 is
`5f7abb05801639c7bee5ccb04dd50c1a4cb0a47c4add849cb1c183ad8bc269ea`;
morning renewal journal SHA256
`5fea7f28e1e2c09a25d489dc481d8c97d12cada6015bb170f6a9fda93ecf7541`;
actual fc-load channel receipt SHA256
`6e92feba116de749ef09132dd51a0a53b4712af888b415b5ecdc97bf47586c37`.
The separate `automatic-1156/observation.private.jsonl` SHA256 is
`d4fedfe3c120fd28958258727b53b144280dd302464aee2f4c9c039b940b0ed6`;
its index is`75f2bbb8e0d9b709fc19830ee5b714d0d1878b17be3a646b75314f41f4a8b213`.
