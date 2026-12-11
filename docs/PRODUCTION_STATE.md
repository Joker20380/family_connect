# Production state — current verified facts

Last strict production observation: **11 December 2026,02:03:21UTC**.
Latest complete traffic samples: **04:32:49UTC NL1 /04:31:44UTC NL2**.
The same bounded sequence also has HTTPS failures on both NL (04:25–04:30UTC), despite
successful Family authentication. Later PASS does not erase those failures or establish
continuous availability. No production service restart/change was performed.
Bounded NL service readback: **11December04:37:22/23UTC**, both hosts, unchanged starts/restarts. TLS readback: **11December00:03:09UTC**.
Development observation: **11December04:45UTC**.
Historical evidence below retains its own timestamp; source changes are not deployments.

## Source, installation and applications

- Timer-provenance qualification now uses the typed local D-Bus clock instead of parsing
  systemctl's human-readable duration as an integer.42 root-owned input/resource checks
  pass; no production scheduler or timer is changed. Full physical acceptance is pending.
- Fresh physical ai completes closure and actual capture, but missing source_sha256 in
  the RPC envelope is correctly rejected before admission. Its UNKNOWN/captured state is
  retained, not replayed. The corrected host/client envelope passes67 targeted checks;
  a new complete composition remains required. No production deployment is made.
- Support CI at b0bcfc85 fails on a reproduced process-exit observation race. Source now
  waits through empty-cmdline/unchanged-identity exit state, retaining clean PID1 receipt
  and every fencing check.12 deterministic tests pass; final native CI remains pending.
  The new independent-host composition is running, not accepted; production is unchanged.

- Source `b0bcfc857b58ef454cf24de27fa4565c463f91b8` is remote-verified, not deployed.
  Physical ah passes actual PID1 probes then stops safely before CLOSE on the pending-input
  freshness gate. Its timed trace reveals duplicate full source-graph checks32.68seconds
  apart from the canonical preparation. One unchanged complete check remains mandatory,
  with exact receipt enforcement before effects.41 input/resource checks pass1.74s;
  the new source still needs full physical acceptance and exact-source CI. Production remains
  unchanged: all selected NL services run at04:11:24 with no new restarts; the04:20 observer
  sees the previous genuine renewal, not new issuance. Private readback: status-0411-NL1/NL2.
- Remote-verified source `66efbdb632159e99388d28181411ef00a08707f3`, not deployed.
  Physical ag actually passes PID1 namespace/load and inactive runtime preflight, then
  fails old-writer retirement because its pending chat input expired37seconds before
  delivery. No successor activation/admission. Failed partial state is preserved without
  replay. Stage heavy gateway inputs earlier and reject stale pending input before CLOSE;
  34 input and3 resource checks pass. Full physical acceptance/new-source CI remain pending.
  See the [fresh-input report](releases/2026-12-10-mesh-migration.md#physical-pending-input-freshness-11december0410utc).
- Source `4c961fa511b76e915c6c2a12609f37d53365197f` is pushed/remote-verified, not deployed.
  All four workflows are now triggered, still pending at03:55UTC. A subsequent correction
  removes manual coordinator start during activation and requires actual completed timer
  trigger provenance.92 checks pass10.42s,2 installed-native checks await the physical run.
  Source-only; no new production renewal or autonomy acceptance. See the
  [timer provenance report](releases/2026-12-10-mesh-migration.md#natural-timer-provenance-11december0359utc).
- Latest remote-verified source is `fc79e9c6f068a28d7802cc71209fd630e09e8d10`, not deployed.
  Physical af stops before CLOSE on the actual load UID's interpreter-parent EACCES.
  Minimal group traversal/config-read correction passes20 input checks0.78s; private data
  remains inaccessible. Physical/PID1 acceptance and exact-new-candidate CI are pending.
  Native CI path coverage is corrected and39 routing checks pass. At03:45UTC all four bc4
  workflows succeed; fc79 Android succeeds, Linux/phase0 run, native was not triggered by
  its old path filter. This does not accept a later executable. No production changes.
  See the [load UID report](releases/2026-12-10-mesh-migration.md#physical-load-uid-traversal-11december0356utc).
- Remote-verified source `2d04b6018e3ef4adc6a09309b151f12c53c44f79`, not installed:
  phase048706374775/Linux48706374751/Android48706374755/native48706374693 are running
  at03:32UTC. Previous bc4 source Linux/native/Android pass; phase0 still runs at that read.
  Fresh physical ae proves actual maintenance RPC and refusal of unadmitted mutations on
  both NLs, then stops before CLOSE at the paid archive's legacy metadata. A verified separate
  root-owned copy fixes staging without altering the old writer.19 checks pass; complete
  physical admission/API/renewal remains unaccepted. Actual PID1 load/namespace qualification
  is explicitly required before CLOSE, not inferred from staging. No production changes.
  Existing credential observer04:20–05:20 remains; separate bounded sequential traffic
  observer04:25–05:05 is armed, not acceptance. It cannot prove existing-connection continuity
  or a simultaneous-unavailability upper bound. See the [preflight report](releases/2026-12-10-mesh-migration.md#physical-publisher-and-pid1-preflight-11december0340utc).
- Latest verified remote `bc4f421e0b812d3bc8cc30f0c9f5f09f2e1fa6ea`; Android48703497816
  succeeds. At03:23UTC phase048703497778, Linux48703497748 and native48703497923 are
  still running. This physical-composition checkpoint requires its own CI and full runtime
  qualification.283 focused checks and17 acceptance/input checks pass. The ad attempt
  stops before CLOSE at missing profile_store; offline construction proves the wrong archive
  selection, corrected without rebuilding accepted assets. It is not a production change.
  Both NL MESH/AWG/TCP/paid-watch/load are running03:28:24, restart counts unchanged.
  Writer/signer remain RU; OWNER, laptop/login/network/agent remain required.
  NEXT: complete the corrected independent-host admission/API/scheduled-renewal composition.
  See the [composition checkpoint](releases/2026-12-10-mesh-migration.md#physical-composition-checkpoint-11december0330utc).
- The following source observations are historical, not newer production or acceptance claims.
- Source9301bb837b131f66a432eb8391fb952af1434260 is remote-verified, NOT deployed or CI-accepted.
  Android48697250009 succeeds; Linux48697249857, phase048697249856 and native48697250003
  fail. Linux/phase0 identify the misrouted ownership test; native identifies an unproven
  clean predecessor exit, not a flake. Corrections preserve assertions/admission checks;
  new-SHA CI remains mandatory. Physical integration is uncommitted and unfinished.
  At02:51UTC the exact MESH/AWG/TCP/paid-watch/load units are active/running on both NL;
  NL2 load retains11 prior restarts. No new traffic/continuity or autonomous-control claim.
  See [CI diagnosis](releases/2026-12-10-mesh-migration.md#ci-context-and-clean-exit-gates-11december0307utc).
- Latest committed source before this maintenance change is
  `2aa535e9613aecab3a84a5ce4dc694a149c446fd`, remote-verified. At02:20UTC phase048693477946,
  Linux48693477949, native-support48693477999 and Android48693477956 all SUCCESS.
  Signed physical maintenance and its runner integration pass268 focused checks45.01s;
  actual full physical admission/API/scheduler/renewal remains unaccepted. No production
  deployment or app-version change. Separate successor fixture integration is unfinished.
  See the [maintenance report](releases/2026-12-10-mesh-migration.md#signed-physical-maintenance-11december0220utc).
- Historical01:50 checkpoint: source `16a51bcee7a4a527041740cf1efd470c56147d22`, remote-verified;
  Linux48689083710 and Android48689083498 succeed, phase048689083645 remains pending
  at01:49UTC. Subsequent capture-RPC source is locally qualified, not deployed or CI-accepted.
  Fresh physical operationb2c2e93d24c31665 passes234.459seconds;1015 source hashes match.
  Actual source capture is invoked by NL1 over authenticated restricted RU RPC, with
  pre-CLOSE qualification, independent delivery/apply and old-writer fences after three
  reboots.142 checks include process-death and lost-response reconciliation without replay.
  Exclusive admission, normal API/scheduler and natural isolated issuance remain NOT_RUN
  in this composition. The single01:35–02:35 observer still reports the genuine23:14
  production operation; there is no newer verified renewal or fresh user-traffic result.
  See the [capture-RPC report](releases/2026-12-10-mesh-migration.md#physical-source-capture-rpc-11december0150utc).
- Source branch remains `feature/device-technical-metadata-20261115`; delivery implementation
  `3e1fd1995d8619ee3c6e902514ced3c74491505d` is pushed and remote-verified, not deployed.
  Its Android wire CI succeeds; phase0/Linux/native-support were still running at01:15UTC.
  Physical operation02249f87913f36eb now verifies closure/capture/RPC delivery/inactive apply
  and three reboot fences in268.971seconds, preserving an actual isolated activated identity.
  Admission, normal runtime and credential issuance remain NOT_RUN in that composition.
  See the [physical capture report](releases/2026-12-10-mesh-migration.md#physical-capture-delivery-and-inactive-apply-11december0119utc).
- Bounded capture delivery is implemented, not installed: authenticated RU-only export to
  pinned NL1, independent verification, resumable byte-copy and no admission/activation.
  39 delivery tests plus1 root-CI routing check pass. Physical full composition is in progress;
  preparation failures remain retained. No production service or state is changed.
- bb02b3eeb1824068468ddf3b9642b3ba8e0da38d CI: phase048681964180,
  Linux48681964183, Android48681964102 and native-support48681964176 all SUCCESS.
  This does not accept the subsequent unqualified physical composition or newer source.
- Fresh `isolated-physical-closure-2f4736c634c7e5e1` / `closure-kernel-u` passes178.629seconds:
  all six actual closure proofs,36 steps, independent RU proof reads, response-loss readback
  and three real reboots. HTTP/static/cohort/native/chat old entry fences stay closed and
  original UNKNOWN remains untouched.259 focused checks plus4 CI-routing checks pass.
  The serializer finally path is real but issues no credentials; sender accepted count is0.
  Full distributed capture/admission/normal API/scheduler remain NOT_RUN in this composition.
  Failed q/r/s/t operations remain preserved without replay. No production changes.
- At00:55:25/26UTC the exact five selected NL services are active/running/result-success.
  NL2 load retains11 prior restarts; other selected counters0. This is not fresh traffic.
- CI deadline fix `2286ddc64463d3c10a7d482779085ad4f4d7d9db` is pushed and remote-verified.
  Android48677443975 and phase048677443973 succeed; Linux48677444035 is cancelled, not accepted.
  For52e56d9e, Android48678896358 succeeds; phase048678896374/Linux48678896312 are pending.
  Three-host12adc25d40568ef6 completes36 closure steps but fails recursive proof delivery;
  its result remains FAIL, no replay. The processing/freshness separation passes197 checks;
  the next physical composition and exact-source CI remain outstanding. No production deploy.
- TLS timer executes00:02:41–42UTC successfully without changing the Dec10 certificate or
  its17December03:03:41UTC expiry/IP SAN. Next timer11December12:11:57UTC. This is not a new
  renewal, served-certificate acceptance or API reload proof. Private readback:tls-0004.private.json.

- LinuxData worktree `dad9`; branch `feature/device-technical-metadata-20261115`.
  Latest remote-verified executable before this checkpoint:
  `bb02b3eeb1824068468ddf3b9642b3ba8e0da38d` (six-domain physical closure qualification).
  Fresh physical operation `isolated-physical-closure-424f07d4ff8dfb46` passes137.097s with
  five actual proof domains, independent RU-owned proof reads, business denial, loss recovery
  and three reboots. The mailbox volume/member bytes and old entry fences survive unchanged.
  205 closure checks plus81 RPC/resource checks pass. The previous missing-import and QEMU
  failures remain retained, never replayed. Full cohort/capture/admission/API/scheduler is
  still unaccepted; production installation is unchanged.
- e731 phase048671536609 SUCCESS. Linux48671536503 failed the25-minute workflow-step
  deadline, despite four successful contexts, complete coverage and zero pipeline statuses.
  The35-minute bounded step correction does not change assertions or runtime limits;
  exact-candidate CI is pending. Actual physical cohort closure is still under qualification.
- `isolated-physical-closure-d6fc4bc7cf14be65` passes123.703s with actual HTTP retirement,
  RU/NL1/NL2 closure,23 preflights and four original proofs over restricted RPC. The historical
  UNKNOWN marker is preserved; response-loss readback executes no second business action.
  Three real reboots preserve old-unit/entry fences, including HTTP's persistent condition.
  This earlier four-domain result is superseded by the five-domain composition above;
  cohort, full capture/admission and normal API/scheduler remain outstanding.
- Source-only receiver gate: three independent kernels, actual native registration/paid
  enforcement/revocation, automatic clean-boot qualification, old-writer refusal and explicit
  SIGKILL/reboot recovery through restricted signed SSH pass. Kernel-n takes136.738s;
  actual RPC history crosses four boundaries with24 active records.192 regressions plus
  19 final outbound checks pass. This is NOT canonical authority transfer acceptance.
- New remote closure retains actual typed validators, five witness preparations and six final
  proofs; unknown steps never replay.122 targeted and150 RPC/successor/CI checks pass;
  final combined214 checks and9 routing checks pass.
  Its full canonical execution on separate kernels remains NOT_RUN.
- Actual three-kernel preflight/fence RPC exposed92ms of clock offset. Bounded waiting and
  nonce-bound freshness now preserve original signed receipts and original deadlines;
  209 regression checks pass. New operation `isolated-physical-closure-5bd7829bcdc28f2b`
  passes100.106s:15 preflights/15 typed business steps, real local/PAM native completion,
  response-loss readback with no repeat, and all three reboots with old writers fenced.
  Registry and receipts persist; old-boot paid leases remain denied until a qualified new
  owner publishes fresh decisions. Six-proof canonical transfer remains NOT_RUN.
- Source-only host proof delivery: fixed local roles, exact durable intent/result and sealed
  proof plus live domain readback;222 regressions pass45.32seconds. Its physical domain-
  proof qualification now passes119.675s on three independent kernels: operation
  `isolated-physical-closure-485c2dd2d8785eaf`,21 preflights, actual PID1 witnesses/paid-watch,
  native retirement, three fresh signed proof deliveries, lost-response readback and reboots.
  Complete six-proof transfer remains NOT_RUN. New HTTP proof sealing/read-only RPC preserves
  exact terminal/UNKNOWN history and passes187 regressions; physical HTTP composition is pending.
- The first physical proof attempt refuses NL2's invalid digit-bearing observation name
  before closure. Fixed explicit nl-one/nl-two names preserve the RPC allowlist grammar.
  Root CI interpreter EACCES is reproduced with noexec /run; the new private /var/lib base
  checks ownership and mount execution policy.177 regressions pass with /run still noexec.
  Full exact-candidate CI and physical proof delivery remain pending, not deployment claims.
- Installed renewal source on all participants remains
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
  Full installed application-version inventory is still pending. No production changes here.
- Public artifacts checked13:09UTC: Android126/sequence9, Linux0.2.11/sequence9,
  Windows0.2.16/sequence12. Catalog expiry:14February2027 /25December2026 /31January2027.
- Prepared, NOT published: signed Android127 APK SHA256
  `9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`;
  Linux0.2.12/package0.2.12~ci.preview.1 (six files); Windows unsigned0.2.17.
  Saved artifacts/b6e63b2c platform CI are verified; no re-sign, catalog change or identity reset.
- CI observed21:08UTC for62ef: Android48642803754/native support48642803639 SUCCESS;
  phase048642803638/Linux48642803762 FAILURE. Root TMPDIR restoration and the installed-context
  unit fixture are corrected:60 targeted/34 context checks pass; full root/new-SHA CI pending.
- Local root selection subsequently completes359.98seconds:923 pass,3 skip,13 fail solely
  for missing required snapshot/renewal fixture environment. After exact pinned provision,
  all13 pass7.97seconds; two Git-dependent checks pass0.31seconds in the real checkout.
  This is split local evidence, not an exact-candidate CI PASS.
- e7cca286 CI observed21:26UTC: Android48650904770 SUCCESS; native support48650904784,
  Linux48650904768 and phase048650904904 in progress. This is not the final candidate gate.
- 50cf1c3a CI observed21:40UTC: Android48651937178 SUCCESS; Linux48651937189 and
  phase048651937191 in progress. e7cca286 Linux was superseded/cancelled, not accepted.
- At21:46UTC50cf Linux48651937189 is superseded/cancelled, not accepted; phase0 still runs.
  Final-candidate required CI remains outstanding.
- At22:30UTC8f99: Android48659817024 SUCCESS; phase048659817017 and Linux48659816991
  still in progress. This is not acceptance of subsequent source changes.

## Actual roles and continuity

| Role | Actual responsibility | Remaining dependency |
| --- | --- | --- |
| RU | Sole current authority/writer/signer and old-client API | NL still uses its control state |
| OWNER | Existing SSH forwarding/login launcher | Laptop, login, SSH-agent and home network |
| NL1 | MESH gateway, AWG/TCP; inactive migration material | Not admitted as production authority |
| NL2 | MESH gateway, AWG/TCP | RU/OWNER maintenance |

OWNER route `recovery-20261207-120248-7f4c1fd3` expires **14December12:02:48UTC**.
No automatic extension exists. The permanent login launcher does not make the laptop optional.
By **13December12:00UTC**, without accepted production admission, prepare a NEW bounded
continuity operation, verify it independently and define cleanup. Never edit old expiry/grants.

The owner excludes investigation/recovery of RU client AWG/TCP stops; their proposed cause
is unverified. Only bounded authority/renewal supervision remains necessary for NL continuity.
No broad journal scans, production experiments or working-consumer restarts during development.

## Latest genuine scheduled renewal

- Operation `scheduled-1796954388-3c144a30089ab66f`, natural timer01:59:47–02:01:19UTC.
- Strict02:03:21 readback: **COMMITTED / CLEANED on RU, NL1, NL2 / no operation owners**.
- CRL/floor **27552**, matching SHA256
  `6e722e2ede205cd9ec56fefc738a3c2051b49e8c68fd6240d982f55489251ea6`.
- Leaf/CRL expiry **11December06:00:32UTC**; due approximately**11December04:30:32UTC**.
  Directories valid until06:01:05/08UTC; authority until16January2027 22:36:48UTC.
- Both bootstrap consumers are active/running at strict readback; renewal and directory-sync
  complete successfully. Real renewal still requires RU/OWNER; it is not autonomy acceptance.
- The01:35–02:35 observer terminates after strict verification. Private receipt
  `mesh-migration-20261210/renewal-watch-0135-verified.private.json`. Earlier23:14 operation
  and its03:15 expiry are historical. Never repeat the committed operation.
- The next single read-only observer is live (PID647061 checked02:17UTC), armed
  **11December04:20–05:20UTC**,120-second cadence, under the same exclusive lock
  (`renewal-watch-0420.log`). Its deadline leaves40minutes
  before current expiry. Reconcile/recover if no renewal is proved; do not infer a future PASS.
- The23:12–23:28 traffic-only observer terminates after eight sequential existing-identity
  samples: six complete passes and two barrier failures, no route changes or renewal dispatch
  (`traffic-watch-2312.log`). Both traffic observers are finished; do not duplicate them.

## Actual traffic and downtime

- Fresh post-renewal NL1/NL2 samples02:11:38/02:12:18 pass Family authentication,4HTTPS,
  3DNS and the existing full probe contract. Both use fallback cached bootstrap because
  normal control is unavailable. This is not normal API or during-renewal continuity proof.
  Private evidence: `post-renewal-0203-NL1.log`, `post-renewal-0203-NL2.log`; probes terminated.
- The01:59 renewal has no accepted during-operation traffic/downtime measurement yet.
- Latest natural cycle: pre-renewal matrices pass, then NL2 sample2315 and NL1 sample2316
  fail during the offline barrier. Post-renewal NL2 passes23:16:52 and NL1 passes23:17:59UTC
  (authentication,4HTTPS,3DNS,expected egress,multiplexing); NL2 repeats the full pass23:19:10.
  This is recovery, not continuity.
- Bounded PID1-only event readback: NL1 stopping23:15:10.997887 to started23:15:43.992795
  (32.995s); NL2 stopping23:15:13.367989 to started23:15:46.651447 (33.283s).
  Simultaneous unit-stop overlap is **30.624806s**, not a maximum user/API outage estimate.
- Fresh NL1 sample22:58:02UTC passes Family authentication,4HTTPS,3DNS, expected egress and
  multiplexing. This is a pre-renewal sample, not proof of continuity through the next renewal.
- Eight22:57–23:06 serialized samples contain six complete passes and two failures after
  successful Family authentication (NL1 sample2301, NL2 sample2304:0HTTPS/0DNS/no egress).
  No new renewal transaction occurred during this window. Cause is not established, and
  these failures must not be attributed to renewal or treated as continuity acceptance.
- Earlier13:12/13:13 and15:05 native identity/auth/4HTTPS/3DNS/expected-egress passes are
  historical, not evidence against later failures.
- Eight serialized17:38–17:45 samples: NL1 passes auth but2/4 HTTPS before renewal; NL2
  passes full matrices before renewal. Both fresh attempts fail during the offline barrier.
  Probe CPU quota differed from earlier checks; root cause is not inferred.
- Original probe without CPU quota: NL1 full PASS17:48:29UTC; NL2 auth then protocol
  rejection17:48:52UTC. One bounded NL2 follow-up passes the full matrix18:09:09UTC with
  unchanged accepted binary/identity and no restart. Failed samples remain retained.
- Eight serialized20:27–20:36 samples without the earlier probe CPU quota: both NL pass
  before renewal; NL1 then authenticates but losesHTTPS/DNS, NL2 bootstrap receivesHTTP502;
  two subsequent full matrices pass on each NL. All failures remain retained.
- PID1-only bounded readback: NL1 stopped20:30:09.554792–20:30:47.363101(37.808s),
  NL2 stopped20:30:13.109884–20:30:49.922550(36.813s); simultaneous stopped overlap**34.253s**.
  This is unit downtime, not an upper bound on user/API recovery. Renewal continuity remains
  **PARTIAL**; post-renewal PASS does not prove zero downtime or preserved connections.
- No physical Android acceptance. Existing identity/key bytes are preserved. Fresh panel,
  subscriptions/support and full old-client backward compatibility remain to be qualified.

## Public HTTPS

Actual NL1 certificate renewal12:02:08–12:02:15UTC changed the disk certificate, IP SAN
185.10.158.212, expiry**17December03:03:41UTC**, fingerprint
`2bf86f5b893afb5cd0a4f2a842b71f0bb898011780d449f99f79ef3db77a0836`.
Next observed timer window11December00:02:40UTC. Normal API8443 is not installed/accepted;
disk renewal does not prove its served certificate/reload. Numeric-IP TLS verification remains on.

## Gates and one next step

**NEXT: full canonical physical closure/capture/admission composition and normal scheduler/API
integration.** Receiver boundary evidence uses a bounded fixture issuer, not a canonical
capture/permit. Required gates include actual HTTP/receiver/PAM/PID1/cohort closure, complete
delivered state, exclusive authority claim, normal API/chat/scheduler, fresh backup/restore,
client compatibility and final CI. Do not execute production CLOSE before those gates.

Preserve accepted isolated1259 (082cbbd0) including real scheduled renewal and restart;
isolated1832 remains UNKNOWN, never replayed or reopened. Synthetic100,801-request soaks and
10,081-cycle history checks are accelerated equivalents, **not seven production days**.
New explicit reconciliation proves already completed host-v2 activation only; it cannot
erase unproven effects or reinterpret the historical v1 operation. After a first successor
write, RU must remain fenced and recovery must be forward from current NL1 state.

**Production autonomy is NOT achieved. Do not switch the laptop off for a week.**
Nearest credential event: due04:30:32UTC11December, verified expiry06:00:32UTC11December.
LinuxData qualified above12GiB before the latest kernel run; stopped test disks are being
compressed and checksum/metadata verified. Recheck capacity before another large operation.
Additional regenerable base OS exports are retired only after checking retained complete
host disks/templates and recording checksums. Original failed operations, private state and
source evidence remain. Completed test work is verified/archived.
Remote free-space observations (~5.2GiB RU/~34GiB NL1/~35GiB NL2) are historical.

Details: [10December evidence](releases/2026-12-10-mesh-migration.md),
[operator procedure](operators/mesh-control-nl-migration.md),
[client handoff](releases/2026-12-04-mesh-client-handoff.md),
[retained operations](releases/2026-12-05-mesh-full-composition.md).
