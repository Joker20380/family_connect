# OWNER-NATIVE-TERMINAL-CONTINUATION-R2 — 15 December

[Current16December continuity/composition checkpoint and budget gate](2026-12-16-owner-native-timing-continuity.md).
The executed outcomes below are historical and immutable; no42 or natural acceptance supersedes them.

## 16 December: bounded41 timing closure — FAIL/UNKNOWN, no42

Exactly one authorized attempt executed on published53c59dced37fdef0e738b437b7b7cb4efd46d174;
its39-file capsule and original receipts are immutable. Host23:55:58–00:01:50UTC, native operation
recovery-20261215-235850-34c704ce. Original collect1797379131 (23:58:51), expiry1797379251 (00:00:51).
First inner refusal is `owner_week_transition_evidence.verify_journal`: `EFFECT_AFTER_ADMISSION`,
actual event_at1797379270 is not less than1797379251. This is not39's JSON defect or40's pre-login guard.
Last accepted stage STAGE_CONSUMERS+99s. Qualification producer completes+130.665976s; direct independent
readback completes+132.947612s. Command resolutions at+133/+139s are APPLIED; no stage terminal exists.
Their fact fingerprints change because a normal directory-sync service runs (InvocationID/ExecStart),
so the existing conservative effect-upper-bound calculation selects+139, not+133. Even the producer
completion is already late; replacing that upper bound cannot make this operation admissible.
Terminal acceptance returns/refuses+139.473228s monotonic. Original stage UNKNOWN is not reclassified.

### Measured path and accounting

Offsets from original collect; command columns are monotonic, stage terminals are integer UTC offsets.
Boundary intervals are inclusive of their own prior-command reads; do not add those nested reads again.

| Stage | Command start → producer → direct readback (s) | Boundary total (s) | Stage terminal |
| --- | --- | --- | --- |
| VALIDATE_PREDECESSOR | 10.949026 → 10.982813 → 11.111732 | 1.041883 | +12 APPLIED |
| LIVE_PREFLIGHT | 15.004552 → 15.005948 → 15.145828 | 1.446438 | +16 APPLIED |
| PREPARE_NEW_GENERATION NL1/NL2 | 19.838951 → 20.992223 → 21.404669; 24.608736 → 25.724809 → 26.214219 | 4.379349 | +29 APPLIED, independent effect upper bound+26 |
| STAGE_NEW_ROUTE prepare/forward | 34.608038 → 38.886773 → 39.305755; 45.452334 → 49.182806 → 49.809441 | 7.146533 | +51 APPLIED |
| VERIFY_NEW_ROUTE | 63.461092 → 68.153901 → 70.124830 | 10.232218 | +72 APPLIED |
| STAGE_CONSUMERS | 79.842301 → 92.843484 → 93.284085 | 6.376102 | +99 APPLIED |
| QUALIFY_CONSUMERS | 107.544146 → 130.665976 → 132.947612 | 7.012292 | UNKNOWN; terminal refused+139.473228 |
| PREPARE_LOGIN_LAUNCHER / SWITCH_CONSUMERS | NOT_RUN | NOT_RUN | NOT_RUN |

Disjoint wall partition through first refusal: collect/preparation8.648960337s (collection itself
6.184487244s, included), command-inclusive51.129556551s, direct readbacks6.909437456s, boundaries
37.634814201s, remaining stage work35.150459736s =139.473228281s. The latter is not an unexplained CPU
bucket: innermost main-thread intervals assign14.517132s to additional command-read batches,
5.744669s to parallel environment authorization waits,2.220507s to acceptance verification,
1.410912s to subprocess waits,1.398440s to JSON parsing,1.067052s to ledger inspect, .723292s to command
construction, .698923s to source manifests, .637300s to fsync; other named preparation and uninstrumented
process-transition time are itemized privately. Uninstrumented/process-transition1.586017s remains
unattributed, not guessed as CPU. Parent spans and worker durations are not summed into this partition.
The historical40 difference30.537384s remains UNKNOWN:41 measurements cannot reconstruct40.

Raw diagnostic counts across all threads (inclusive totals overlap and are NOT the wall partition):
authorize17, authorize_disposable/isolated_readiness/environment23 each; signature verification123;
ledger inspect440, ledger read6029, acceptance verify3079, JSON parse24967, fsync1044, command catalog168,
acceptance construction169, bound-plan loads466, source verification733. Per-stage/command/PID/thread
bindings, original monotonic spans and same-thread exclusive intervals are retained privately.
Prepared boundaries are used for six first commands; VERIFY_NEW_ROUTE rejects one at mono age1.300466s
under the unchanged dual wall/mono<2s rule and recollects. The diagnostic did not record its wall age;
that field remains UNKNOWN, not a basis to relax freshness. Later commands require fresh boundaries.

Parallel disposable authorization actually performs23 three-node sets:8.309876s aggregate wall versus
20.571144s summed worker elapsed,12.290889s of observed overlap. This demonstrates concurrency, not a
serial A/B speedup. All responses and original per-node guards remain required. Whole41 is slower than40;
there is no measured net critical-path saving claim. Host20 pure construction cycles cost.862292s without
diagnostics versus1.108763s with them; that diagnostic overhead is not a VM performance estimate.

Qualification23.121830s breaks down into native_plan/.560s (authorization included), first live-proof
preparation4.640s, source-before.330s, actual qualification RPC10.992s, source-after.376s, second live-proof
preparation5.822s, publication RPC.351s and small local residual. Each live-proof preparation retains
actual NL1/NL2 grant and RU prepare/verify reads; it also repeats pure catalog/ledger work. Both NLs,
OLD/NEW and four consumers are unchanged. Historical40's21.744s has no corresponding fine-grained trace.

### Correction after41 and remaining budget

Profile/source inspection found `verify_grants` resolving each same immutable grant proof twice:
once for producer consistency and again for the fresh response. A minimal regression reproduces two
unnecessary calls (2FAIL/1PASS). The post41 correction combines these into one fresh resolution per NL
and compares that result with the original producer. Each invocation still obtains its own independent
read; missing/foreign/late responses refuse. No cached authorization, receipt, ledger evaluation or
inventory, no changes to flock/intents/fsync/recovery/no-replay, and no new dispatcher.527 affected
checks PASS181.72s; mandatory separate post41 exact-source2639PASS/1 root-only skip/4 subtests375.74s,
isolated root3 tests/7 variants PASS0.469s. This source is NOT_PHYSICALLY_RUN;
the executed53c capsule was not rewritten. Removed call count is demonstrated, physical seconds saved
are UNKNOWN. Further ledger memoization is not justified: acceptance depends on current boot/elapsed
and changed chain; parsing costs do not authorize caching a live verification result.

Current composition requires139.473228s before login. Saving merely3.03s cannot close it: more than
19.473228s plus real login effect/readbacks/terminal, next boundary, HTTP drain and SWITCH are still
needed. These remaining actual costs are UNKNOWN; mock/component semantic gates are not performance
measurements. The required next composition work is reducing duplicate pure proof/catalog work outside
fresh boundaries and measuring the complete retained path, without reducing observations or shifting
effects before admission. Original120s/headroom/deadlines remain unchanged; no full natural waiting or
second physical attempt is authorized in this task.

### Outcomes and custody

Two declared process deaths and independent continuation evidence are retained; no historical effect
was replayed. Qualification command observations do not make its stage APPLIED. Login, SWITCH,
post-switch bindings, own-timer restoration, genuine NEW scheduled issuance and accepted-reader renewal
are NOT_RUN. Guests acknowledge flush3/3 and graceful poweroff3/3; process cleanup/container absence are
confirmed. Original execution_outcome remains process_evidence UNKNOWN, transaction_observation NOT_RUN,
transaction_cleanup UNCONFIRMED. Full natural-run NOT_RUN; R2 NOT_ACCEPTED.

Three stopped41 disks are preserved in existing CAS with complete decoded SHA256/length, custody and
metadata manifests, full independent decode verification, an actual restore check and repeated privileged
no-consumer checks before raw retirement. New chunks466,386,944B, retired raw2,529,288,192B, allocated
representation reduction2,062,901,248B; these figures are not df net free space. No CAS chunks removed,
root archive moves, authority/pin changes or production mutations. Three temporary historical audit
restores2,115,317,760B retired after full raw/CAS checks; own completed11 test directories558,174,208B
retired only after complete privileged reference checks. Final df/preservation checkpoint:

| Filesystem | Free bytes before23:33:58UTC | Free bytes after | Net delta, including background writes |
| --- | ---: | ---: | ---: |
| root | 10,899,369,984 | 10,862,792,704 | -36,577,280 |
| LinuxData | 20,873,469,952 | 20,194,500,608 | -678,969,344 |

Free inodes root8,578,992→8,578,131; Data18,539,308→18,537,727. New retained allocation677,785,600B:
CAS466,386,944B + case148,267,008B + analysis/source/evidence63,131,648B. This is necessary new evidence,
not a net cleanup gain; no Docker logical-size sum is used. Root remains above10GiB; Data is below20GiB.
Existing62 CAS manifests/registry bytes,43 pins,459 extracted original evidence files and both39-file
capsules remain verified; total CAS manifests65. Original three running containers remain healthy with
same PID/start time/mounts, OWNER invocation/config/expiry and SSH agents unchanged, observer alive.
Private evidence: `/mnt/data/family-connect-work/physical-successor-20261210/timing41-20261215/`.
Emergency15December OWNER and00:50UTC read-only observer remain separate from this failed qualification;
actual OWNER expiry16December13:14:59UTC, production strict22:05:47/CRL27594, NL2 trafficFAIL unchanged.

## Historical pre41 candidate after40 — not physical acceptance

Base ddc86d8289d819a7eddc748cb23cb1228897ba8c, existing checkout/branch, no delegation/worktrees.
Historical40 accounting is86.373686s of stated components versus116.911070s to login-boundary start;
30.537384s is unmeasured, not assigned to a function or CPU. Old receipts remain immutable.
The three independent authenticated environment readbacks now run concurrently, each retaining its
timeout, actual elapsed, target/boot/authority/network validation; every response is required.
Existing guest execution has a bounded selected-call diagnostic trace with monotonic intervals,
thread/parent IDs, stage/command bindings, prepared-boundary decision/age, subprocess and fsync calls.
Inclusive parents and parallel workers must not be added as independent wall time. No generic
dispatcher/storage/profiling service, live cache, admission extension or production changes.
641 affected tests PASS; JSON facts roundtrip covers13 stages, including all previous11.
Real host preparation20 catalogs/acceptance constructions costs0.916377s without diagnostics versus
1.216458s with diagnostics. Neither this instrumentation cost nor synthetic concurrency tests prove
physical speedup. The previous host20 durable reopens.833662s does not justify a complex ledger cache;
ledger semantics and full changed-chain validation are untouched. Final39-file source gate2636 PASS/
1 root-only skip/4 subtests368.58s; real isolated root3 tests/7 credential variants PASS0.480s.
Before final freezing, a red diagnostic regression exposed missing direct-entrypoint/frozen-RPC spans;
filename-aware selection and process-global span IDs fix it,3 tests PASS. The initial gate was stopped
at2238 PASS to finish that correction; it is not mislabelled as the final exact-source gate.
Remaining path costs for actual login installation/readbacks, next boundary, HTTP drain and SWITCH
are UNKNOWN on this candidate. No claim that120s is reachable. One bounded41 will measure them if
the unchanged admission permits effects; first refusal stops effects and there is no automatic42.
Full natural-run NOT_RUN; R2 NOT_ACCEPTED. Production OWNER/00:50UTC observer and NL2 incident preserved.

## Historical bounded40 closes39 serialization, not the120s critical path

Single session, no delegation/new dispatcher/production mutation. Host22:59:25–23:05:14UTC;
native operation recovery-20261215-230230-47de92ea, executedabc85586, executable capsule identical
to gatede4304029. Original collect1797375751 (23:02:31)/expiry1797375871 (23:04:31), unchanged120s.
Collect6.467371s; preparation after collect2.595315s, total9.062686s. Host admission39.231240s is
outside this window; physical duration274.264454s. All original39 receipts and UNKNOWN are unchanged.

40 accepts QUALIFY_CONSUMERS: this independently confirms39's tuple/list durable-reopen correction.
Next first refusal is STALE_ADMISSION in StageExecutor.fresh_boundary → validate_admission, after
the PREPARE_LOGIN_LAUNCHER boundary finishes at+123.027738s. No login intent/effect exists; no SWITCH
or NEW issuance was attempted. Host FAIL/UNKNOWN, independent validator NO_GO /
NATIVE_PHYSICAL_FINALIZATION_UNCONFIRMED. Flush3/3, graceful poweroff3/3 and process cleanup confirmed;
transaction observation NOT_RUN/cleanup UNCONFIRMED remain. No replay and no41/full natural launch.

Times below are measured diagnostics, not authority. Effect and direct independent readback columns
are durations in seconds; terminal offsets are original wall-clock seconds from collect. Boundary
columns total all fresh calls, including recovery/expired-handoff recollection. Local boundary residual
is total minus parent read and command-read batch, not a claim that all residual time is CPU work.

| Stage | Effect duration | Direct readback | Boundary total / parent / batch / local residual | Calls / command reads | Terminal |
| --- | ---: | ---: | --- | --- | ---: |
| VALIDATE_PREDECESSOR | .022 | .078 | 1.000 / .980 / .000 / .021 | 1 / 0 | +13 |
| LIVE_PREFLIGHT | .001 | .081 | 1.319 / 1.052 / .000 / .267 | 1 / 0 | +18 |
| PREPARE_NEW_GENERATION | 1.475 + 1.397 | .494 + .581 | 4.095 / 2.294 / .455 / 1.346 | 2 / 1 | +32 |
| STAGE_NEW_ROUTE | 3.764 + 3.710 | .451 + .870 | 5.656 / 2.063 / 1.173 / 2.420 | 2 / 5 | +53 |
| VERIFY_NEW_ROUTE | 3.406 | 1.515 | 8.787 / 2.247 / 2.422 / 4.117 | 2 / 8 | +71 |
| STAGE_CONSUMERS | 4.749 | .418 | 4.502 / 1.073 / 1.036 / 2.394 | 1 / 4 | +84 |
| QUALIFY_CONSUMERS | 21.744 | .836 | 6.360 / 1.016 / 1.586 / 3.758 | 1 / 5 | +116 |
| PREPARE_LOGIN_LAUNCHER | NOT_RUN | NOT_RUN | 6.117 / .963 / 1.433 / 3.721 | 1 / 5 | none |
| SWITCH_CONSUMERS | NOT_RUN | NOT_RUN | NOT_RUN | 0 / 0 | none |

Qualification command finishes+113.852069s and direct readback+114.687986s monotonic. The login
boundary starts+116.911070s. Actual collect→SWITCH and remaining login/SWITCH effect costs are UNKNOWN;
neither a projection nor old16/16 component timing supplies that measurement. Reopening original
qualification evidence20 times took.833662s on host (diagnostic-only): eliminating all such reads
cannot simply be assumed to provide the missing physical budget. Further optimization must preserve
fresh independent observations and causal/UNKNOWN/no-replay checks; do not extend admission.

Remaining gate before full natural-run: finish active early-path timing work and a fresh bounded
entire login/SWITCH/bindings/own-timer path inside120s, with independent confirmations. Only then
recalculate first natural wait (~2h25m), transition, second wait (~2h30m), final5–15m, and retain the
unchanged14-stage/full-validator scope. No natural waiting is needed to diagnose this current blocker.
Full qualification, actual15December predecessor review and separate production approval remain open.

Private evidence: native39-forensics-20261215/native40/, timeline40.json, debugfs40.log,
dispatch40-profile.txt and the unchanged technical40 host receipts. All three stopped images are in
the existing verified CAS; temporary R3 audit restores and verified own pytest scratch are retired.
No root storage fallback or CAS chunk deletion. No41 is launched after this storage checkpoint.

Final storage23:13UTC: root10,918,174,720B/10.168GiB (22:13 cleanup checkpoint10,967,924,736B/10.215GiB);
LinuxData20,874,424,320B/19.441GiB (checkpoint21,513,482,240B/20.036GiB). These are df/statvfs observations,
including background writes, not sums of logical image sizes. From the resumed22:55 readback, available
root10,932,940,800→10,918,174,720B; LinuxData19,011,674,112→20,874,424,320B. The earlier cleanup's20GiB
reserve is not fully restored: new40 full-content CAS uses465,330,176B plus required case/source/evidence.
40 representation retirement:2,507,382,784B raw allocated→465,330,176B new CAS chunks, net2,042,052,608B.
Temporary R3 restores2,115,313,664B and own test scratch371,679,232B retired separately; cross-FS moves0.
Free inodes root8,579,693/LinuxData18,539,326. Same emergency OWNER PID/invocation, expiry16December
13:14:59UTC; three original healthy containers and SSH agents preserved. Existing read-only observer
PID257235 remains alive for00:50UTC; its future outcome is PENDING. CRL27594 and NL2 trafficFAIL unchanged.
Private storage-final.json, post40-cleanup.result.json and per-role full verification/custody manifests
record this checkpoint. The full qualification and production gates remain closed.

## Historical pre40 checkpoint — technical39 diagnosis and preparation

39/sourcecd7936c0, operation recovery-20261215-212309-b2938e03, ended FAIL/UNKNOWN naturally
after267.190013s. Original collect1797369790/expires1797369910;5.854754s collect and8.389385s
runner preparation. Accepted terminals13/17/30/52/71/84s; qualification producer117s and independent
command APPLIED118s. The first failing guard is RESOLUTION_SEMANTICS_CHANGED in
DurableDispatch.inspect_locked: computed qualification route tuples differ from JSON-persisted lists.
Canonical facts match, but Python equality fails. This is not38's clock defect. Original resolution,
pending stage06, UNKNOWN/no replay and host receipts remain untouched. No login/SWITCH/new issuance.
Two declared deaths resolved independently; original flush/graceful3/3/process cleanup confirmed.

Reproduced against the restored full RU disk's original evidence and in a new real durable-reopen
regression (RED). JSON-native facts fix it.301 affected tests PASS;152 backend/audit checks PASS and
9 CAS-audit cases PASS. Pure host profile20 catalogs+20 acceptance constructions2.036→1.119s,
not a physical timing. Exact source+complete plan+config memoize pure login AST/compile; per-call SSH
arguments are verified once per host, and each boundary constructs its command catalog once lazily.
Current source/plan/custody and independent live resource reads remain mandatory. No time, live
inventory, admission, issuance or ACK caching. Existing command results gain diagnostic-only
effect/readback monotonic timestamps. Original120s is unchanged; remaining login/SWITCH fit is unproven.

The first broad preparation pass is not the final gate: incomplete fixture environment caused76
skips, a long temp path broke3 UNIX-socket checks, and eager catalog construction broke5 empty-boundary
fixtures. The latter was fixed by lazy construction (152 targeted backend/audit PASS); the final48-file
gate uses the complete retained fixture environment and short LinuxData temp path. No VM was launched
to discover these conditions. Final source gate2617 PASS/2 skipped/4 subtests408.90s; retained schedule
separately1 PASS0.30s, root3tests/7credential variants PASS0.668s. JSON persistence roundtrip across11
stages PASS.39-file exact capsule matches checkout; e4304029 pushed and remote SHA verified.

Storage cleanup22:13:17 leaves root10.215GiB/LinuxData20.036GiB;59 complete disks are in existing CAS.
The forensic RU restore was fully hashed and retired after extraction/reference checks. Six historical
raw paths are now preserved by the existing host audit through exact CAS pointer/manifest bytes and
all referenced chunk metadata, retaining historical-metadata-only semantics, not decoded physical PASS.
Three R3 failure disks are temporary full-content-verified restores for the unchanged strict retained
audit; retire these after40. Restoring all nine would exceed the available scratch budget. No new store,
no CAS chunk removal, no root archive relocation. Current real host preservation precheck PASS.

Private evidence: physical-successor-20261210/native39-forensics-20261215/REPORT.md, diagnosis.json,
native/ original extracted ledgers, serialization-red.log, serialization-green.log, focused.log,
backend-audit.log, local-profile*.log, audit-precheck/, candidate-final-freeze.json and full-final.log.
At this pre40 checkpoint, one bounded40 was planned after final source gates; its actual outcome is
recorded in the latest section. No full natural-run in this task. Bounded completion
is NOT_QUALIFIED. Full14-stage acceptance/two natural renewal boundaries and actual15December review,
separate production approval/fresh admission remain. Production is unchanged: strict22:05:47,
CRL27594/COMMITTED/CLEANED3/3, expiry02:04:57; emergency OWNER expires16December13:14:59UTC.
NL2 trafficFAIL remains separate. Current matrix is in the operator runbook, not the old16/16 matrix.

## Historical boundary — technical38

Source0ef6d167bc912e91bbb175410dac00fbd6515fb7, frozen39/material-clock source.
Operation recovery-20261215-205156-d2f22611; duration226.9263362849597s. Original collection
1797367916/expires1797368036; collect5,484,414,542ns, runner preparation8,001,257,682ns.
Six APPLIED stage terminal offsets12/16/28/47/59/70s; grants effect+26, route+46, staging+70.
Two declared process deaths and independent resolutions occur. Qualification producer publishes
READ_ONLY_QUALIFIED at1797368012/+96s. Independent reader at8013/+97s refuses
QUALIFICATION_GATEWAY_CHANGED: NL1 source snapshot8013, NL2 snapshot8014. Both exact source
bindings match before/after/current; read-only/parse-before-effects/EOF guards are true. This is
clock ordering, not a changed gateway. Qualification command remains UNKNOWN/no stage terminal;
no login/SWITCH/NEW issuance. Flush/graceful3/3, cleanup and container absence confirmed; no replay.
Material-clock correction, activated-socket reader and single-use boundary handoff are physically
reached. Staging improves35's+100→38's+70; producer qualification+96 is not independent acceptance
and is not an inferred collect→switch measurement. No full receipt or accepted-generation matrix.

The pinned reader now observes published qualification first, then authenticated gateway source
proofs, binding both exact hashes to the actual local batch wall/monotonic interval. Raw gateway
times remain unchanged. The existing nested inventory observation path had the same assumption;
it now uses already recorded authenticated response intervals while retaining within-node ordering.
Other audited predicates cover local coordinator reads, actual RU timer/receipt sequencing or
already-causal material/grant/prepare observations in this exact disposable environment. No claim
that the separate actual production OWNER review or all remote-clock deployments are qualified.
Two offline regressions fail before the fix;23 targeted checks PASS/6.76s. Producer order/hash and
negative clock/hash/scope/late/expired guards included. One source-pin patch ordering error caused
22 setup errors; then one stale generalized-fixture assertion failed; both retained. Mandatory
changed-source48-file gate2602 PASS/1 root-only SKIP/4subtests in464.15s; separate root
3tests/7variants PASS/0.736s. Exact39 unchanged before/after; qualification-clock-frozen-source,
qualification-clock-source-freeze.json and qualification-clock logs retained. No PHYSICAL PASS.

38 prelaunch root1,170,345,984B/8,582,367inodes, LinuxData13,070,249,984B/18,551,717inodes.
Own completed pytest scratch168,869,888B retired with logs/frozen sources retained. Initial retirement
refused absent red/green scratch before deletion; actual focused/full roots were then checked.
Unbooted sparse reallocation freed201,568,256B with full SHA/size/inode/mode unchanged. Authority
and image seals retained.38 stopped lossless xz retention is complete:668,969,248B, decoded
6,442,450,944B/full SHA verified3/3. All38 archives are now under the local retained technical38-archives
directory; archive-relocation.result.json is its current map, original archive.result.json is history.
Original reports/source/authority remain unchanged.30's three original-root archives and29's RU
archive were repacked losslessly in place;189,801,476B and64,258,875B saved respectively. Their
image-repack.result.json files map the xz representations;29 NL gzip locations remain unchanged.
39/sourcecd7936c0 preparation is complete, not launched. Its own completed pytest scratch
167,575,552B was retired with logs/frozen sources retained; unbooted sparse reallocation freed
201,564,160B with full image/key bytes unchanged. After38 relocation, root772,153,344B/8,582,512
inodes and LinuxData12,922,265,600B/18,550,848inodes. The12GiB prelaunch gate is unchanged; heavy
background work is finished. These custody/capacity results are not qualification or admission.
Read-only21:02:08 actual15December OWNER remains active/running PID3671802/NRestarts0, unchanged
config/invocation; expiry16December13:14:59UTC. Production next due21:49:47,22:05 observer active,
NL2 traffic FAIL separate. No product versions/installers/deployment changed. Source rollback only
for a new operation, never replay38 or expired14December predecessor.
Next: fresh bounded39 on the unchanged tested executablecd7936c0, then only after complete
early success calculate and announce both natural waits/full acceptance and15December review.

## Earlier37 material-clock boundary

Source05edefc7b5f8ed6d7a5af5340e4e53348f02fa51, executable39 matching ec0's frozen source.
Operation recovery-20261215-202709-1f255c0e; duration136.44631829299033s. Admission refuses
MATERIAL_OBSERVATION after collect5,220,367,233ns, before StageExecutor construction/reservation.
Health starts1797366430/finishes1797366431; RU/NL1 report6431, NL2 reports6432. Independent guest
wall timestamps were incorrectly required inside the coordinator wall interval. No native stage
intent/terminal/effect or planned process death; only runner-preparation intent and fixture OLD
baseline/initial genuine issuance. Attempt0 remains UNKNOWN/runningfalse; no1/2. Flush and graceful
poweroff3/3, process cleanup and container absence confirmed. No replay or inferred NOT_APPLIED.
Stopped readback/stderr retained in private technical37-stopped-readback. No published native receipt.

Offline positive regression fails MATERIAL_OBSERVATION before correction. Existing EvidenceRoute
now supplies local wall/monotonic request intervals and exact response SHA for strict material;
final RU response is selected. Initial collect and later native scoped verification use it.
Remote timestamps are unchanged. Invalid/missing/hash-mismatched/wrong-node/late/over-duration
causal records are refused; historical no-causal records retain their original contract.
No production clock/TTL change, relaxed current cryptography, admission refresh or new dispatcher.
283 focused PASS/127.65s. Mandatory48-file gate2586 PASS/1 root-only SKIP/4subtests in352.76s;
separate root3tests/7variants PASS/0.486s. Exact39 unchanged before/after, retained as
material-clock-frozen-source and material-clock-source-freeze.json; logs share material-clock prefix.
Next bounded38 requires all early gates/custody/capacity/idle-host checks; no full natural launch.

37 prelaunch: root1,174,958,080B/8,582,166inodes; LinuxData13,840,048,128B/18,552,185inodes.
No sparse rewrite.18 gzip complete:888,080,523B;36 gzip complete:855,313,254B; each decoded
6,442,450,944B with full SHA/length verified3/3.18 forced-stop3/3 remains NO_GO, not graceful.
34/35 now original-directory xz with verified decoded bytes; saved190,754,137/191,653,120B.
Original retention maps remain history; image-repack.result.json records current34/35 locations.
37 lossless archive is complete:857,694,084B, decoded6,442,450,944B with SHA/length verified3/3;
after custody root1,162,067,968B/8,581,999inodes, LinuxData15,561,203,712B/18,547,611inodes.
Original source/keys/authority/
reports are byte-identical. Full retained mapping: technical37/archive.result.json.

Actual production OWNER read20:21:45UTC remains active/running PID3671802/NRestarts0, unchanged
invocation and config hash; expiry16December13:14:59UTC. Latest strict19:20:47: CRL27593,
COMMITTED/CLEANED3/3/no owners, expiry23:19:47, next due21:49:47;22:05 observer remains active.
NL2 traffic FAIL is separate. Product versions/install/public artifacts unchanged; no deployment.
Rollback is source selection for a new operation only, never replay37 or expired14December OWNER.
Full14-stage qualification, actual switch timing, both natural waits, independent receipt and fresh
15December predecessor review remain open; production approval/admission remains a separate gate.

## Earlier36 preboot failure and35 partial evidence

36/24fb6f596b930a9b25c16985d3a10dcdc41447e3 is retained as a preboot operator invocation error,
fixture preview-sandbox-c5d7baf11961491c. The second historical-list directory was mistyped20261313
instead of20261213; host admission fails FileNotFoundError in0.808867s, physical_attempts=0.
No scenario VM/runtime container/runner/native effect. Admission is consumed and will not be
replayed. Correct input paths and full hashes are now checked separately before invocation,
with historical19/retained3/disjointness; next is fresh bounded37, not reuse of36. This is not a
native source failure or physical qualification. Original36 source/keys/authority are retained.
36's own scratch retirement preserved image/key hashes; fresh unbooted sparse reallocation
released201,523,200B with bytes/size/inode/mode unchanged. Prelaunch root1,166,475,264B/8,582,204
inodes and LinuxData12,917,747,712B/18,552,503inodes. Completed own pytest scratch214,138,880B
retired, logs retained.34 images are now original-directory xz, decoded checks3/3, saving190,754,137B;
35 repack is unfinished and resumed after36 failed before boot. Stopped physical18 is independently
confirmed FAIL/NO_GO, forced-stop3/3/process_cleanup true, attempt0 runningfalse, runtime container
absent. Its lossless archive and unbooted36 archive are in progress; original reports/source/
authority remain unchanged. No full natural wait or production action has started.

Technical35/e2ba493a7d137665dfaace0a447bf17d5b1ac907 is terminal NO_GO after265.247317634s,
operation recovery-20261215-194931-ee680681. Original collect1797364173/expiry1797364293;
collect5.464074703s/preparation7.836924333s. Six terminal offsets12/17/31/54/71/100 seconds,
through STAGE_CONSUMERS, two planned deaths/resolutions. QUALIFY command starts+112s; probes return
PROBES_COMPLETE_SOURCE_RECHECK_PENDING at+127s. The subsequent route read refuses legitimate
active/running socket units with active/running proxies as ROUTE_SOCKET_BINDING. First refusal is
not admission expiry, but timing independently proves no SWITCH can fit after these costs.
No published qualification/terminal, login install, SWITCH or NEW issuance. Original UNKNOWN,
probe evidence and authority remain. Flush/graceful3/3, cleanup true, runtime container absent.
Private technical35-diagnosis.json and stopped-readback preserve the exact first boundary.

Correction allows socket running only when its exact bound proxy is active; all existing Listen,
unit-file, owner/PID/invocation and expiry checks remain. Offline regression2FAIL/3negative controls;
92 route checks PASS/32.99s and207 other affected checks PASS. The first broad invocation retained
130 source-pin errors; after pinning, two synthetic proxy fixtures lacked required PID/invocation
and correctly failed UNIT_OWNERSHIP. Corrected fixtures pass; neither failed run is a PASS gate.
Frozen39 socket-state-frozen-source verified unchanged. Final full-source gate remains required;
59587ddb's2560/root3/7 does not qualify this correction. Next is measured early-path latency work,
not another run for one guard fix. No production, version, installer or catalog changes.
Rollback is ordinary source revert for a new operation only, never replay35 or replace its authority.
Full fixed14-stage acceptance, original120s, both natural waits, final reader/logout/graceful stop
and independent receipt remain open; the pending probes are not qualification or16/16 substitution.
35 prelaunch root1,173,475,328B/8,582,265inodes and LinuxData13,580,779,520B/18,553,567inodes.
No sparse rewrite was needed. Original35 disks are now lossless gzip at their original directory,
860,810,220B compressed, full decoded6,442,450,944B/SHA verified3/3; source/reports/authority unchanged.
Read-only production observer for21:49:47 due remains alive, target22:05UTC; emergency15December
OWNER expiry16December13:14:59 and strict19:20:47/CRL27593 remain latest verified observations.
NL2 traffic stays FAIL independently. Production is NOT_APPLIED.

### Measured boundary handoff correction after35

The existing StageExecutor passes the directly collected snapshot across its own intent write to
its first dispatch callback, once, only while both original completion clocks are less than2s old
and no command intent exists. Source authorization, full stage contract and the actual original
admission are rechecked under the existing command execution lock. Missing/stale/future-clock,
external-provider, pending/recovery and later-command cases collect independently. No stored
observation cache, new dispatcher/ledger, timestamp rewriting or admission extension. The measured
35 duplicate reads cost approximately20s; elimination does not prove a future switch fits120s.
Regression2FAIL before;10 new handoff cases included in the mandatory48-file gate:2575 PASS,
1 root-only SKIP,4subtests in336.30s. Separate root3tests/7identity variants PASS/0.473s. Frozen39
boundary-handoff-frozen-source verified unchanged; a malformed shell file-list invocation collected
0 and is retained as a harness failure, not a gate. Socket correction581c243b is pushed/remote-verified.
Next fresh bounded36:~3min preparation/~5min execution, no natural wait; measured early-path
completion is still required before full qualification. No production changes. Read-only20:04:45
OWNER service remains active/running PID3671802, unchanged invocation/NRestarts0;22:05 observer alive.

## Historical34 boundary

Technical34/source59587ddb90e375d442ec58d2ca225afe69439adb is terminal NO_GO after213.025125219s,
operation recovery-20261215-193351-4a216eef. Original collect1797363233/expiry1797363353;
collect5.417075542s/preparation7.990288674s. Five terminal offsets: predecessor12, preflight18,
grants effect29/terminal32, route52/53, verify71. Two planned process deaths/resolutions. Stage05
intent exists, but there is no staging command intent/effect: its dispatch boundary refuses
RESOURCE_READBACK_TIME. Last boundary took4.355833477s (post-reads1.069158829s). The earlier
completion-clock patch preserved observed timestamps but incorrectly returned completion time as
the contract's comparison time; the contract correctly rejected that mismatch. This is not a new
timer failure or admission expiry. Original receipts, pending intent and UNKNOWN chains remain.
Flush/graceful3/3, process cleanup true, container absent. No qualification/login/SWITCH/NEW issuance.

Correction keeps contract observation time unchanged and uses completion time only for the existing
separate wall/monotonic delivery guard. Actual original admission/effect-window checks are retained.
The regression now calls the full collector→boundary contract, not just fresh_boundary:1FAIL/2PASS
before,455 affected tests PASS/158.75s after. A mistyped nonexistent test path collected0 and is not
a gate. New frozen39 is retained under completion-contract-frozen-source. Prior full2560/4subtests/
root3/7 belongs to59587ddb; it is not reported as the last source's full gate. Finish bounded early
qualification first, then final exact-source gates before a full natural attempt. Next fresh35;
never replay34 or replace authority. No production/version/public artifact changes. Ordinary source
revert is only for a new operation. Physical19's stopped images are now lossless archives at their
original case directory:887,868,369B compressed, full decoded6,442,450,944B/hash verification3/3.
Original reports, forced-stop NO_GO, frozen source and authority are unchanged; only the image
representation changes. archive.result.json maps every original image hash to its archive. No
replay or physical PASS is implied. All qualification gates remain fixed.
34 prelaunch: root1,176,788,992B/8,582,252inodes; LinuxData12,931,158,016B/18,554,438inodes.
Completed own test scratch185,479,168B retired with logs retained;33 archives860,191,140B relocated
to the root technical33-archives directory with full decoded verification.23's original RU archive
is now RU.img.xz at source (RU-image-repack.result.json), releasing63,551,889B; its NL archives
remain at their recorded root paths.34 sparse allocation releases201,527,296B without byte changes.

## Historical33 boundary

Technical33/sourceb4f95a6e07fe8d36d0429025414e0e9e539eac9c is terminal NO_GO after219.239588563s,
operation recovery-20261215-191056-23fde5e3. Collect5.356395476s/preparation7.708038932s; original
collection1797361857/expiry1797361977. Six stage terminals: predecessor+13, preflight+18, grants
effect+30/terminal+32, route+52/+53, verify+69, staging+84/+85. Two planned deaths resolved without
effect replay. Before QUALIFY intent, fresh boundary refuses NATIVE_BOUNDARY_COMPLETION_STALE;
its real collection cost10.092281638s includes2.058563826s after command reads. No QUALIFY intent,
login install, SWITCH, NEW issuance or accepted-generation receipt. Original UNKNOWN/resolution
chain retained. Flush/graceful3/3, process cleanup true, container absent. Earlier peer metadata,
ephemeral ports, coherent staging/readback and directory metadata fixes are reached in33.

Correction records actual assembly completion separately from observation/resource timestamps.
It does not rewrite observed_at, command evidence or admission. Actual wall time still checks the
original120s; delivery after collection must be below2s on both wall and monotonic clocks. Exact
collector regression reproduces1 failure with2 controls;321 affected checks PASS/57.61s. Separate
root3 tests/7 credential variants PASS/0.419s. Mandatory48-file gate:2560 PASS/1 root-only SKIP/
4subtests in297.47s, frozen39 verified unchanged before/after under boundary-completion-frozen-source.
This is the current exact-source gate, not the older2525 result. Physical confirmation is pending
on fresh bounded34 after custody/capacity checks. No new framework/dispatcher/
ledger, production mutation, version, installer or catalog change. Ordinary source revert is only
for a future operation; never modify/replay33. Full fixed qualification and both natural waits remain.

32 is retained separately as a preboot invocation mistake: the command supplied a historical list
instead of the R3 retained list; admission refused ISSUANCE_R3_RETENTION_COUNTS, physical_attempts=0,
no scenario VM/runtime container/runner/native effects.33 has fresh images/authority and verified historical19/
retained3 disjoint inputs; it is not replay of32. Original32 admission/source/authority stay intact.
31 archives856,530,321B and32 unbooted archives855,307,832B are losslessly retained in the root
technical31-archives/technical32-archives directories, with per-case maps and complete decoded SHA/
length verification.22 RU.xz216,755,864B also moves to technical22-archives; other22 roles remain
at source. Original physical19 is untouched. Completed own pytest scratch102,502,400B is retired,
logs retained. Fresh33 sparse allocation releases201,519,104B with byte/size/inode seals unchanged.
Prelaunch33 capacity: root1,964,511,232B/8,581,614inodes; LinuxData13,019,631,616B/18,555,422inodes.
Read-only19:04:54UTC confirms actual15December OWNER active/running PID3671802, same invocation,
NRestarts0 and owner.json expiry1797426899 (16December13:14:59UTC), confirmed again19:23.
Post-due observer initially sees NL_STAGED at19:20:01, then independent strict19:20:47 confirms
scheduled-1797362356-44af2ed75126ba65 COMMITTED/CLEANED3/3/no owners, CRL27593 and leaf/CRL expiry
23:19:47UTC/1797376787. Next natural due21:49:47/1797371387; existing read-only observer is scheduled
22:05/1797372300, PID4063012 at readback. NL2 traffic remains FAIL; strict/control success does not
repair client traffic. No manual renewal or production mutation. Evidence is retained under
production-due-190433-1797362400 and production-current-1923.json.
Additional accessible timing check: actual fixture timer definitions poll every30s with100ms
accuracy, not production's observed longer polling interval. The existing600s executor bound
therefore includes the300s lead plus a natural poll and issuance; no timer definition was changed.

## Historical pre33 source preparation

Full-run lead correction: the prior due−60s entry cannot contain observed staging85s, let alone
remaining qualification/login/SWITCH. Existing launcher now starts precollection at actual due−300s,
recording that target in its report:90s quiet bound, measured setup plus original120s transition and
remaining margin. Natural due/issuance, TTLs and admission are not changed. The offline composition
regression retains the same due and reproduces the late entry (1FAIL/2 controls PASS); an earlier
incomplete test clock lacked monotonic_ns and is only a harness error, not defect evidence.
169 affected tests PASS/12.29s on frozen39. Only synthetic tests use a test clock; actual guest and
production clocks are untouched. Full exact-source/root gates and physical qualification remain.
Expected full phases after those gates: active preparation/gates measured separately; first natural
wait about2h25m, native switch within original120s then real due inside existing600s executor bound,
second natural wait about2h30m, final readers/logout/flush/poweroff/validator about5–15m. No full
attempt is started or promised before the bounded early path completes.

Before32, source inspection identifies a separate early timer race: unused-file staging deliberately
allows an ordinary writer, but persists its temporarily inactive directory timer as the original
prestate; later HOLD_TIMERS requires equality with that prestate. An executable exact-rendered
snapshot regression reproduces5 failures/1 control PASS. The narrow native adaptation now samples
writer states before/after actual timers and retries busy successful writers for at most10s before
any stage intent/effect. Failed writers, timeout or stopped timers are refused; no timer start/stop,
clock manipulation or admission extension. Actual timestamps and all existing guards remain.
207 affected source tests PASS/33.48s; the earlier misspelled test filename collected0 and is not a
gate. The native source pin and frozen39 capsule are updated; physical confirmation and final full
gate remain. Source rollback is ordinary revert before another operation, never replay31.

Technical31/source4a088b15ad2b8c5f00c49ae481b68159c622ebd5 is terminal NO_GO after63.610604259s.
PAM_AND_INITIAL_OWNER refuses a missing /opt/fc-test/old.json on a peer: the new guard incorrectly
assumed RU's complete inputs existed on all guests. No recovery operation, runner attempt or native
stage intent; fixture bootstrap/PAM/OLD services are effects, not native acceptance. Flush and
graceful poweroff3/3, process cleanup true, container absent. Original source/images/authority remain.
Correction: existing native-executor.json carries only four public route ports to each guest; RU
checks consistency with its original full inputs, peers validate the public projection without
opening RU-only files. No private fields copied. Actual role-layout regression:10FAIL/5PASS before,
then245 affected tests PASS in29.08s including all three export layouts and ephemeral-range cases.
Frozen39 source is retained under fixture-peer-ports-frozen-source; no full-source/physical PASS.
Source rollback is ordinary revert before another operation, not mutation/replay of31. No product
version, deployment, installer/catalog or production change. Next bounded32 only after custody and
capacity checks; both full natural waits remain. Also resolve the existing full-run due−60s lead
against observed staging85s before another long wait, without changing due/TTL/admission.
31 prelaunch storage: root3,759,693,824B/8,579,659inodes; LinuxData12,991,979,520B/18,554,987inodes.
Own reproducible scratch retired201,523,200B with hashes retained.30 archives858,268,640B and21's
RU archive216,611,252B moved to the documented root retention tree, compressed and decoded hashes
verified; original evidence/authority remains in its case. No physical19 image is changed.

## Historical30 boundary

Technical30/sourcec8a71244fcfc4699e32d69f0fefb2355b3e7ef26 is terminal NO_GO after151.429990681s.
Operation recovery-20261215-183057-56e4eb5a; collect5.309035727s/preparation7.560959765s;
original collection1797359457/expiry1797359577. VALIDATE_PREDECESSOR+12s and LIVE_PREFLIGHT+18s
have read-only terminals. First grant's pre-command resource boundary rejects RU port52212 as
FOREIGN_OR_UNKNOWN at+22s, after earlier observations found it absent. No grants/route/carriers,
qualification/login/SWITCH/NEW issuance and no planned process deaths. Flush/graceful3/3 and cleanup
pass. Original port UNKNOWN, consumed stage intent, source/authority and disks remain; never replay.

Retained RU-nl1.pcap proves outgoing test SSH SYN at1797359477.923379 from RU:52212 to NL1:22.
This is the isolated guest network using fixture aliases, not production traffic. The fixed candidate
52212 collides with automatic client-port allocation. Do not ignore non-listening sockets or weaken
resource-conflict acceptance. Future disposable OLD ports31212/31196 and NEW32212/32196 lie below
the default range; the existing guest fixture guard now checks the actual kernel range before use
and refuses overlap, including both endpoints. No sysctl or production configuration changes.
Three red regressions reproduce acceptance of overlapping fixture inputs; two lower-port controls
already pass.144 affected entrypoint/image/launch/native-issuance/consumer checks PASS in27.59s on
frozen39.29's coherent consumer reader is source-tested but not reached in30. Final full exact-source
gate remains pending after these corrections;2525/4subtests/root3/7 belongs to a96a5513.

Before30,29's gzip3/3 archives move byte-identically to
/home/joker/family-connect-native-r2-retained/technical29-archives with per-case relocation map;
860,259,006B preserved after compressed and complete decoded verification. Fresh30 sparse allocation
releases201,527,296B without byte/size/inode changes. Completed own pytest scratch26,763,264B is
retired with logs retained. Prelaunch snapshot: root4,764,098,560B/8,579,164inodes;
LinuxData12,899,270,656B/18,555,285inodes before that scratch retirement;12GiB gate unchanged.
30 stopped-image gzip retention completes3/3 with full decoded original hash/length checks;
original reports, physical19 and every source/authority stay unchanged.

Next short31 uses new low-port inputs only after image/custody/capacity verification; about1–2m
preparation and3–5m execution. No natural waits. The full collect-to-switch120s path remains unproved;
no full launch until accessible early checks complete. Production due19:04:33/read-only19:20 observer
remains active, actual OWNER expiry16December13:14:59UTC, NL2 traffic FAIL separate.

### Technical29 retained first boundary

Technical29/sourcea96a5513f174048ae39a2d359cf164547b0b3824 is terminal NO_GO after219.924353483s.
Operation recovery-20261215-181440-fb87fa2c. Collect5.413079117s/preparation7.793826461s;
original collection1797358481/expiry1797358601. Six native terminals: predecessor+12s, preflight+17s,
grants effect+29s, route effect+52s, route verification+69s, staging effect+85s/terminal+86s.
Root/HTTP0700 and load/view0755 now pass real independent staging. At+91s the next pre-QUALIFY
fresh consumer read is UNKNOWN/CONSUMER_TIMER_STATE: renewal activating/start/PID7100, directory
inactive/dead/PID0 and its timer inactive/dead. The ordinary serialized renewal owns that temporary
hold; prior two reads found both timers active. No QUALIFY intent, login install, SWITCH or NEW
issuance. Two declared deaths resolve; original grant errors and new consumer UNKNOWN remain.
Flush/graceful3/3 and cleanup pass.29 is never replayed; its stopped disks are lossless gzip3/3 with
verified full decoded hashes/lengths and unchanged original results/source/authority.

Correction is confined to the existing readback producer: observe writers on both sides of timer
reads and, before switch only, wait read-only for actual idle/success (nominal10s maximum). No timer
mutation, receipt fabrication, clock change, cached observation or admission refresh. Permanently
stopped timer stays inactive and is rejected by the unchanged independent timer-state check; busy
timeout/failed writers fail closed. Post-switch owned holds keep the existing semantics. Executable
producer regressions cover activity before/during sampling, bounded busy failure, failed idle result,
no fabricated timer state and post-switch holds. Five initial red cases find the missing coherent
producer, not five physical failures.61 consumer checks pass, then194 affected checks including two
additional writer-failure cases pass in37.92s on unchanged frozen39. One mistyped filename invocation
collected0 and is not a gate. Full2525/4subtests/root3/7 belongs to priora96a5513; the final full gate
must run on the eventual accepted source before a full natural qualification.

29 preparation initially passed source/image/preboot but launch capacity correctly refused at
12,000,956,416B, below unchanged12GiB.28's gzip3/3 and20's RU.xz are relocated byte-identically to
/home/joker/family-connect-native-r2-retained/technical28-archives and technical20-archives; each
case's archive-relocation.result.json maps current paths. Compressed AND full decoded hashes pass;
859,945,179B and216,623,704B are retained, not deleted. Original receipts/source/authority untouched.
After relocation: root5,479,026,688B/8,579,007inodes; LinuxData13,077,524,480B/18,557,742inodes.
Own completed pytest scratch168,001,536B retired with logs retained; fresh29 sparse allocation saved
201,527,296B without changing image bytes/size/inode. Physical19 remains untouched.

Next short30 estimates: preparation1–2m plus active execution3–5m; natural waits are excluded.
The original120s budget remains unproven for the remaining qualification/login/SWITCH path.
Production remains unchanged; due19:04:33/read-only19:20 observer stays active, NL2 traffic FAIL.

### Technical28 retained first boundary

Technical28/source5ed72826326495795048a78830877d63c7efae5c is terminal NO_GO after218.184627009s.
Operation recovery-20261215-175150-0f691f47; collect5.419969912s/preparation7.835684539s.
Original collection1797357111/expiry1797357231. Five independent terminals: predecessor+13s,
preflight+18s, grants+30s, route effect+54s/terminal+55s, route verification+71s. Two declared
process deaths resolve without replay. Original grant sshd-test errors remain with independent
APPLIED resolutions. STAGE_CONSUMERS now performs real staging and writes its records/files.
At+87s the independent reader returns UNKNOWN/CONSUMER_DIRECTORY_OWNERSHIP: predecessor and new
root/HTTP directories are root:root0700, load/view/nested root:root0755. Reader and resource catalog
incorrectly assumed0755 for all. No qualification/login/SWITCH/NEW issuance. Flush/graceful3/3 and
cleanup pass. Original28 result, source, authority and consumer UNKNOWN are preserved; never replay.

Correction aligns both reader and resource catalog with actual role-specific modes. It retains
exact inherited metadata equality, root custody, exact children/files, inode/type and content checks.
Regressions use actual0700/0755 and reject widened private roots or nontraversable load/view, even
when the claimed original has the same wrong mode. Initial positive test reproduces the reader
failure; five first negative tests had a test exception-name error, not five reproduced defects.
After pin refresh,254 checks pass; one assertion referenced old rather than new roots and is fixed.
The original48-file mandatory exact-source gate passes2525/1root-onlySKIP/4subtests in293.69s on
unchanged frozen39. Separate root3 tests/7 credential variants PASS. Prior full2489 belonged to
dd9e9be3, not later sources. No full natural run until the complete early path passes.

Current STATUS/PLAN and the implementation matrix now have one latest boundary; older attempts
remain dated evidence, not simultaneous NEXTs. No product version, install, public artifacts,
production TTL/admission or service changes. Production read-only19:20 observer remains active for
natural due19:04:33, with actual15December predecessor and separate NL2 traffic FAIL.

Before28: root6,562,455,552B/8,579,116inodes; LinuxData13,009,821,696B/18,558,625inodes.
Fresh28 sparse allocation released201,527,296B with unchanged complete bytes/size/inode.
Completed own prior pytest scratch37,683,200B was retired with logs retained.27's three gzip archives
were byte-identically relocated to /home/joker/family-connect-native-r2-retained/technical27-archives;
its relocation map records859,744,634B released, verified compressed and fully decoded hashes.
28 lossless gzip retention completes3/3 with full decoded original SHA/length matches; original
source/authority/results stay unchanged in place. At18:04, root6,557,204,480B/8,579,045inodes;
LinuxData14,401,122,304B/18,548,144inodes. Physical19 is untouched. No relocation of28 archives.
Next short29: preparation about1–2m, active execution about3–5m, no first/second natural waits;
bounded completion cannot produce a full qualification receipt. Both natural waits remain about
2h30m each, followed by final acceptance, only after the remaining early path succeeds.

### Technical27 retained first boundary

Technical27/source4c50effd8daf3a43c8fd3d0117842c130c5bd7c9 is terminal NO_GO after217.452426895s.
Operation recovery-20261215-173509-9ea1d546: collect5.435549014s/preparation7.737484932s.
First five independent terminals APPLIED: VALIDATE_PREDECESSOR+13s, LIVE_PREFLIGHT+18s,
PREPARE_NEW_GENERATION+32s, STAGE_NEW_ROUTE+54s, VERIFY_NEW_ROUTE+71s. Original collection
1797356110/expiry1797356230 unchanged. Two declared deaths resolve without replay. Both grant
commands retain original sshd-test exit1/UNKNOWNs; independent grant observations resolve them
APPLIED without rerunning effects. The route and fresh semantic dependency checks pass.

First blocking boundary: STAGE_CONSUMERS intent+76s, action stderr KeyError:plan_binding. The frozen
STAGE guard expects P['plan']['carriers']['plan_binding'], absent from this native plan. Its correct
binding is already captured as predecessor.consumer_manifest_binding, and PREDECESSOR_GUARD checks
it. Failure precedes carrier/audit writes; secondary readback correctly finds no consumers/manifest.json.
No consumer staging, qualification, login installation, SWITCH or NEW scheduled issuance. Original
stage UNKNOWN remains; no replay. Flush/graceful shutdown3/3 and cleanup pass.

Correction adapts that one frozen guard to the existing native predecessor field, retaining complete
binding equality and the same rejection reason. Stage source/provenance and carrier-manifest digests
are refreshed, and generated-source compilation applies to both scoped/disposable profiles. Six red
tests reproduce the missing field.73 native-plan tests pass after updating the source pin (the first
pin-stale invocation had34PASS/39 setup errors and is not a gate). Tests execute the guard, reject
wrong hash/path/mode/uid, and audit static plan references across all seven consumer programs.
Further consumer/continuation/qualification/contract/backend/native-issuance gate413PASS in152.38s
on frozen39, distinct from the73 native-plan cases. Next bounded28; final full exact-source gate
and both natural waits remain before full qualification. No production/install/public artifact change.

Storage:26's three stopped gzip archives are byte-identically relocated to
`/home/joker/family-connect-native-r2-retained/technical26-archives`; its relocation receipt records
858,740,771bytes released and unchanged original reports.24's remaining RU archive is now beside
its NL archives, with supplementary immutable RU-archive-relocation.result.json (280,614,706bytes).
44,380,160bytes of completed own pytest scratch retired, logs retained. Fresh27 sparse allocation
releases201,523,200bytes without changing image bytes/sizes/inodes. Before27 launch: root
7,391,997,952bytes/8,579,144inodes; LinuxData13,157,982,208bytes/18,559,510inodes.12GiB gate unchanged.
27's failed images and all source/authority/results remain retained; physical19 untouched.

### Technical26 retained first boundary

Technical26/source22b084eb1671db40709b561735ddc5c1095ffe67 is terminal NO_GO after173.694135343s.
Operation recovery-20261215-171829-9a6e0ea0: collect5.607286453s/preparation7.981628085s;
first three stages resolve and one planned death is handled without replay. STAGE_NEW_ROUTE's
prepare action fails COMMAND_READBACK_TIME_OR_SCOPE during fresh installed-grant verification,
before its RU effects. Secondary readback returns RecoveryError because preparation is absent;
the empty envelope's COMMAND_EVIDENCE_BINDING is secondary, not the first defect. No forward/SWITCH.
Actual NL2 stdout has1797355153; its original RU inode ctime/mtime is1797355152.824000000
(debugfs6b217690:c474f800). Scope/identity fields match. Comparing different hosts' rounded wall
seconds rejects a causally completed read. Original collect1797355110/expiry1797355230 unchanged.
Flush/graceful shutdown3/3 and cleanup pass. All original results/effects/UNKNOWNs remain retained.

Correction reuses existing preflight EvidenceRoute for native grants/prepare reads, retaining raw
remote timestamps unchanged. Envelope adds measured local interval, local boot and response hash;
acceptance checks node/hash/boot/monotonic order, request after intent and freshness before now.
Route dependency freshness uses the same validated request interval. No TTL/admission extension,
manufactured observation, new framework/dispatcher/ledger or production action. Existing missing-
interval evidence keeps its prior strict check. Regression negatives include wrong target/hash/boot,
future/reversed/stale intervals and boolean timestamps. Red12FAIL; first semantic gate151PASS;
final affected route/command/native-plan/contract/backend/recovery gate550PASS in162.39s on frozen39
files, including the actual producer instrumentation test. Next bounded technical27. Full-source
gate remains pending until the final code is selected; these are not PHYSICAL or full qualification.

Storage:25's three lossless archives relocated to
`/home/joker/family-connect-native-r2-retained/technical25-archives` after full compressed and decoded
hash/length verification; mapping `technical25/archive-relocation.result.json` preserves old report
paths without rewriting them.858,995,182bytes released on LinuxData. Completed own pytest scratch
64,995,328bytes retired with logs retained/no open references. Fresh26 zero-block allocation changes
no bytes, sizes or inodes and releases201,527,296bytes. Before26 launch: root8,515,489,792bytes /
8,579,185inodes; LinuxData13,009,174,528bytes /18,560,182inodes, above unchanged12GiB gate.
Named retained growth is failed26 images.19 and historical authority remain untouched.

### Technical25 retained first boundary

Technical25/source9cf1140a, fixture preview-sandbox-bbc0cbc55fce4478, is terminal NO_GO.
Operation recovery-20261215-165942-0f0745a5: runtime179.358321926s, collect5.268817619s,
preparation7.560073302s. First three stages APPLIED by+31s. Route prepare independently APPLIED;
forward executes and is OBSERVED but its resolution is UNKNOWN/FORWARD_RU_SESSION_IDENTITY.
Authentic attachment1797354033.7251751 exceeds rounded verifier now1797354033. This is about+50s
after original collect1797353983, not its unchanged expiry1797354103. All other session identity
predicates match. No stage3 terminal, VERIFY_NEW_ROUTE or SWITCH. Two planned deaths resolved;
flush/graceful poweroff3/3 and process cleanup pass. Original resolutions/authority remain unchanged.

Correction: authenticated RU reader captures actual time_ns once, derives the integer second from
it and returns both. Independent acceptance requires their exact consistency and attachment time
not after that same-clock precise read. Existing integer freshness and original120s remain unchanged;
no +1s grace, sleep, fabricated time or rewritten old evidence. Missing precise evidence is refused.
Six red regressions reproduce the same-second defect and missing/type/inconsistent/future cases.
The first route gate has84PASS/3FAIL because its synthetic clock updater omitted the new field;
that offline fixture now advances both fields consistently. Frozen39-file affected route/command/
native-plan/contract/backend/recovery gate537PASS in162.23s. An earlier misspelled test filename
collected nothing and is not counted. The final full gate/both natural waits
remain mandatory. Technical success would still be NOT_QUALIFIED, never a full receipt.

Technical25 confirms rendered-module reuse reduces real boundary durations to0.958–2.730s,
with boundary completions9.533/11.427/14.394/16.474/19.780/22.216/27.388/34.660/37.976/46.924s.
It does not establish final collect→switch time.25's stopped image bytes are preserved losslessly
using the existing archival helper; original reports/source/authority remain in the private case.
Physical19 and all earlier UNKNOWNs are untouched. No product version/install/publication change.
Rollback remains ordinary source revert before a new operation, never live source replacement or
replay. Production remains unchanged; due19:04:33/observer19:20UTC and NL2 traffic FAIL persist.

### Rendered-module source gate used by25

The source correction retains one constructed set of rendered modules per PinnedPrimitives
instance, protected against concurrent construction. Every access still verifies source/tool/login
bytes, reloads the bound plan and parent, verifies all frozen bundle bytes and compares the cached
plan with the fresh read. Remote data, signatures, receipts, ACKs, command resolutions and admission
are never cached. No general framework/dispatcher/ledger or clock/window change is introduced.
Red regression3FAIL/3PASS; native-plan67PASS; affected native/contract/backend/recovery/semantic/
operator/issuance gate471PASS in143.77s. Root identity3 tests/7 credential variants PASS separately.
The subsequent technical25 outcome is above; the full2489-source gate belongs to dd9e9be3 and is not reused as a full
gate for this changed capsule. Run the final full gate before any full natural-renewal qualification.

### Technical24 retained first boundary

Technical24/source`dd9e9be32ae437584697abf7ab167ffe36274bbc`, fixture `preview-sandbox-75b4d32a94714402`,
is terminal NO_GO. Operation `recovery-20261215-164030-519b6f80`: collect5.408238648s, preparation
8.649519731s, runtime264.307243602s. VALIDATE_PREDECESSOR/LIVE_PREFLIGHT/PREPARE_NEW_GENERATION/
STAGE_NEW_ROUTE have independent APPLIED terminals. Route effect upper bound+107s/terminal+109s.
VERIFY_NEW_ROUTE intent at+118s remains unresolved: its fresh pre-command boundary ends+131.395s
and correctly rejects STALE_ADMISSION. Original collect1797352831/expiry1797352951; no extension,
SWITCH or replay. Two declared deaths resolve; original UNKNOWNs remain. Flush/graceful shutdown3/3,
cleanup and historical preservation pass. Stopped raw images/source/authority are retained.

Twelve real boundary diagnostics show parent reads0.894–1.060s, repeated local construction up to
3.109s and semantic reads up to4.970s. Parallelization alone is insufficient. Next is eliminating
redundant construction without caching fresh observations or relaxing provenance/plan/resource
checks, before another bounded technical attempt. Full14-stage acceptance/both natural waits remain.

Production16:35:25UTC: genuine scheduled1797352445-4a7e623be58e0b9f, COMMITTED/CLEANED3/3, no
lease owners, CRL27592, leaf/CRL expiry20:34:33UTC, next due19:04:33UTC. Actual OWNER config expiry
16December13:14:59 and service PID3671802/Invocationaabf97c0e723426e842b3a45d6f43bda/NRestarts0
are independently reread. Next observer19:20UTC. NL2 traffic remains a separate unretested FAIL.
No production changes. Private `production-current-1638.json` and due161926 original readbacks retained.

Storage: own completed pytest scratch181,907,456bytes retired after open-reference checks.24's
unbooted zero-block sparsification preserves all image bytes, sizes and inodes;201,527,296bytes freed.
23's stopped images are lossless gzip; its two NL archives moved with compressed and full decoded
hash verification to `/home/joker/family-connect-native-r2-retained/technical23-archives` and recorded
in `technical23/archive-relocation.result.json`; original reports/sources/authority stay unchanged.
20/21/22 lossless repacking uses the existing checked helper. It is paused during24 measurement and
resumed only after confirmed process cleanup. Before launch root free9,906,290,688bytes/8,579,323inodes,
LinuxData13,321,826,304bytes/18,561,684inodes, above the unchanged12GiB admission reserve. Named new
retention is23 archives plus24's failed image set, not permission to discard uncertain authority.

### Read-batch source gate used by24

The next source correction bounds independent reads to three workers in existing parent-boundary,
resource, route-dependency and final stage readers. Per-host parent→inventory order remains serial;
OWNER is checked before/after the completed batch. No native effects or ledger writes are concurrent.
Readers all join before a failed batch returns; command-chain equality is rechecked before final
resolutions. No guard is bypassed, no clock/TTL/admission changed, and no new dispatcher or ledger.
Existing boundary evidence directories additionally carry monotonic phase timings labelled
DIAGNOSTIC_NOT_ADMISSION, not receipts or extra acceptance requirements.

Reproduction:4 serial-host barrier failures and2 absent-batch failures; corrected bounded/order/error
checks9PASS. The first affected run428PASS/16FAIL identified positional-call compatibility in test
readers; this is fixed without altering those acceptance expectations, targeted20PASS. Frozen39-file
source then passes the full original48-file mandatory set:2489PASS/1root-onlySKIP/4subtests in299.54s.
The isolated exact-source root gate passes3 tests/7 credential variants. No source bytes change
between freeze and gate completion. Next fresh bounded technical24; no full qualification claim.
Private logs: `parallel-full-exact.log`, `parallel-root-identity.log`, `parallel-source-freeze.json`
in the continuation evidence root. Source rollback is ordinary revert before a new operation;
never replace source or replay an existing consumed operation. Production rollback is unnecessary:
this block changes no production service, artifact, catalog, policy or version.

Technical23/sourcee2c99d65, fixture `preview-sandbox-8372413ef2244443`, is terminal NO_GO.
Operation `recovery-20261215-160851-1966cd60`: collect5.487010510s, authorization/reservation ready
8.475952567s after original collect, runtime254.812842636s. No process remains. Three guests flush
and gracefully power off; cleanup and42 historical preservation pins pass. Source remains frozen.
The first three stages have independently accepted terminals: VALIDATE_PREDECESSOR/LIVE_PREFLIGHT
read-only, PREPARE_NEW_GENERATION both grants. Planned process deaths after the second grant and
RU route preparation resolve without replay. STAGE_NEW_ROUTE prepare/forward commands each have
APPLIED independent resolutions, but its stage terminal is absent: EFFECT_AFTER_ADMISSION.
Original collect starts1797350932, expiry1797351052; first forward observation1797351053 and final
read1797351056 cannot prove a timely stage effect. SWITCH never runs; collect→switch is unmeasured.
Original UNKNOWN grant command results, independent resolutions, unresolved route stage intent,
images, signed authority and sources are retained unchanged. These are isolated effects only.

Private stopped-RU readback and original runner stderr are under
`/mnt/data/family-connect-work/native-r2-continuation-20261215T1430Z/technical23-stopped-readback`
and `technical23-runner.stderr`. Read-only debugfs extraction could not reproduce guest UID993 on
host-owned copies; original disk ownership is unchanged and remains authoritative. No mount/reboot.
Next is profiling existing readers/boundaries and a bounded correction, not extending120s or a
multi-hour retry. Full14-stage acceptance and both natural waits remain open. No production change.

### Earlier technical22 checkpoint

Technical22/source3c98b005, fixture `preview-sandbox-16e43adebcc645ed`, is terminal NO_GO.
Consumed operation `recovery-20261215-155423-4aa1521d`: collect5.407032283s, authorization/reservation
ready8.503921265s after original collect start, total runtime160.768168946s. All three guests flush
and gracefully power off. VALIDATE_PREDECESSOR has APPLIED/READ_ONLY_OBSERVATION terminal
`a62d1bc43737ac16865375e74cef784fd9c4fe89cb8f2cfabc57eb154aad10d4`.
LIVE_PREFLIGHT has an unresolved stage intent and an empty command dispatcher; its first command
boundary rejects STATE_DRIFT. No modifying native command, planned interruption or switch occurred.

Exact stopped-RU comparison identifies only renewal/directory ExecStart runtime fields: start/stop
timestamps, pid, exit code/status changed when ordinary test timers ran. Executable/argv/ignore-errors,
binds/environment and carrier bytes remain equal. The stable-predecessor comparison now reuses the
existing strict executable parser instead of treating these result fields as configuration drift.
Red regression1FAIL/8PASS; corrected actual retained comparison and386 affected tests pass in125.82s.
This changes one source module; the prior2474 full gate belongs to3c98b005. Another unchanged broad
suite is deferred until the early path is complete, before any full exact-source qualification.
The subsequent technical23 outcome is above. No replay22; actual collect→switch is still unmeasured.

### Earlier technical21 checkpoint

Technical21/sourceb628c50c (`preview-sandbox-18248cf1f0474ac7`) is terminal NO_GO, not running.
Operation `recovery-20261215-153524-b2b16c00` is consumed/UNKNOWN, no replay. Its first refusal is
OBSERVATION_TIME before reservation: original NL2 observed_at1797348931, collector start1797348924,
finish1797348930. Independent VM wall clocks differ by one second; comparing them as one clock
rejects a freshly authenticated response. Original private readback/stderr are retained outside Git.
Collect5.749733140s; runtime149.339550438s; flush/graceful systemd poweroff3/3. No switch/native-stage
effects or interruptions.20's unrecorded identity subpredicate is not retroactively called proven.

Current correction records actual request/response wall and elapsed-monotonic intervals plus the
unaltered response hash inside the existing authenticated collector. Only a source-bound, digest-
and role-matching causal read can establish freshness across independent clocks; without that proof
the prior timestamp guard still rejects. No clock is set and no remote timestamp is rewritten.
Remote disposable environment reads use measured local round-trip below30s, with all identity,
network and custody checks retained. The original monotonic120s switch gate remains unchanged.
An accessible later-path defect was also reproduced before another wait: the independently resolved
accepted-generation grant lacked observed_at. Its local read now records actual completion time.
Clock reproduction:6FAIL/6PASS before correction;14 targeted clock/source-window checks pass after
correction. The later grant regression fails before its correction and passes afterwards.
The corrected39-file freeze passes317 affected checks in106.93s, then the original mandatory full
file-set passes2474 checks/4subtests in281.95s with one root-only skip. The same pinned isolated image
separately passes3 root tests/7 real credential variants. All39 sources remain byte-identical after
these gates. No physical native qualification or collect→switch result is inferred from them.
Next is bounded technical22 with this freeze, before another full natural-renewal attempt.

### Earlier technical20 checkpoint

Technical20/sourcebbaaba27, fixture `preview-sandbox-a91089d9ef9f4edf`, is terminal NO_GO.
Operation `recovery-20261215-152306-1f89fa7a` has its original UNKNOWN attempt0 with no interruptions,
no reservation/native journal effects and no measured switch. Authenticated collect takes5.683179588s;
total runtime156.032350582s. Complete runner binding succeeds. All three guests acknowledge flush
and actually exit via systemd graceful poweroff. These specific physical checks pass, not R2.
The next refusal is DISPOSABLE_TARGET_IDENTITY during the authenticated remote boundary check.
The original error lacks the failed predicate; a narrower cause is not yet established. Its sources,
three stopped disks and authority are retained without replay. Diagnostic refinement now identifies
role/guard and observed/verification timestamps without relaxing identity, clock or admission gates.
Fresh technical21 is bounded/no natural wait, not acceptance. Full qualification remains blocked.
Diagnostic source/pin and affected identity, signature, contract, publication and launch tests pass327
in131.24s in the configured environment. The initial local pin-mismatch check was corrected before
this gate; its log is retained. The complete full-qualification suite has not been rerun for this
diagnostic-only change; the2455-case results below belong to sourcebbaaba27, not a new physical PASS.

Single session, existing dad9 branch; no delegation, new framework/dispatcher/ledger or production
apply. Entry checkout main4055470d is not the selected worktree. Actual running checkout was clean
012818735b40ac47c61416ecfa6d3cd775857771; executablebe7fb88d03df8bd27733059209fb13dbff1ac846.
All39 checkout/frozen/running files matched before intervention.19 ran unchanged to its own terminal.

Physical19 fixture `preview-sandbox-4c53bc6425fc44f0` is **NO_GO**. Its original producer FAIL,
attempt0 UNKNOWN/no result, independent refusal, disks and test authority remain immutable.
Operation `recovery-20261215-145938-d9e4990c` is consumed, not a retry candidate.
First concrete refusal: `verify_disposable_environment` calls `read_bound(config['runner'])`,
but the producer supplied path/hash only, omitting uid/gid/mode. Actual stopped RU stderr raises
`KeyError: uid` at `executor.authorize`, before `reserve` and native-stage execution. Guest runner
metadata is993:993/0644. The retained native-plan journal is empty; interruption count0.

## Effects, timings and unknowns

- Initial fixture preparation, PAM login/OLD OWNER, both routes/consumers and genuine initial
  scheduled1797337810/strict distributed current material completed. This is OLD, not NEW acceptance.
- Natural due was15:00:38UTC. Quiet observation and runner preparation started14:59:38UTC.
  Authenticated collect's saved wall timestamps are14:59:38–14:59:44; do not call6s a precise
  monotonic duration. Local native plan and test approval were written; native effects did not begin.
- Actual collect→switch is **NOT_MEASURED**, not0s/PASS. NEW issuance,14-stage terminal chain,
  process-death/concurrency recovery, logout/relogin and next-renewal accepted reader are unqualified.
- Runtime duration9104.494s. Flush3/3 and process cleanup pass. All three guests required bounded
  forced stop; this fails the existing graceful-poweroff gate. Missing guest udev/input rules and
  absent Power Button registration were observed before termination, without modifying live images.
- The external native validator correctly returned NO_GO. Missing result remains UNKNOWN; no
  receipt, ACK, issuance timestamp or failure history was rewritten.42-pin preservation remains required.

Private continuation evidence: `/mnt/data/family-connect-work/native-r2-continuation-20261215T1430Z/`.
`physical19-diagnosis.json` binds seven original reports and four stopped-disk diagnostic reads.
The original attempt remains under `owner-native-terminal-r2-20261214T1730Z/native-image-preboot-19/`.

## Corrections and verification

The guest boundary now exports the actual complete runner binding; host configuration checks its
shape, source/path and non-root0644 custody, and runner preparation compares it with the real file.
The existing strict `read_bound` permission/hash check is not weakened. A red regression reproduces
the omitted metadata; positive and missing/foreign/writable/changed-source cases pass after correction.

Finalization requests systemd poweroff through the existing guarded guest channel, after boundary,
sync and response publication. Host acceptance requires both request acknowledgement and QEMU exit0;
a missing ACK, timeout or nonzero exit is not graceful. This does not depend on ACPI input/udev.
Offline order/exit regressions pass; actual short-guest confirmation is still required.

The same native dispatcher has a signed-disposable-only technical bound after RESTORE_OWN_TIMERS.
The existing launcher can omit natural waits only in that explicitly marked technical fixture.
It retains original120s admission, real source/key/permission checks, all pre-switch actions,
four declared interruption points and concurrency checks. It cannot reach scheduled-issuance or
accepted-generation stages, produce a full qualification, or enable production. Preparation and
collection timing artifacts are diagnostic only, never additional receipts or refreshed admission.
This is the next short check, not another hours-long acceptance attempt.

342 focused checks pass in14.33s in the existing locked environment with retained fixtures and
pinned isolated image. An earlier unconfigured run had287PASS/53SKIP and is not the exact gate.
The39-file frozen source is unchanged across the mandatory full retained test-file set:
2452PASS/3FAIL/1root-onlySKIP/4subtests in338.67s. All three failures are test socket paths exceeding
AF_UNIX length under the long LinuxData basetemp (one direct bind, two observer-ready absences).
The exact three cases pass in0.46s with short `/mnt/data/fc-r2-gate`, with no source/test change or
weakened assertion; do not describe the original full invocation as zero-failure. Root isolation
separately passes3 tests and all7 real credential variants in the same pinned image. Thus2455
non-root cases have passing exact-source results; the original setup failures remain retained.
No unchanged large suite is rerun for that environment-only path correction. Physical technical
confirmation of the complete early native path is still pending; technical20 confirms binding and
graceful poweroff only. SOURCE/OFFLINE is not PHYSICAL acceptance.

## Fixed completion scope and duration

The authoritative scope is the existing14-stage table and `validate_native_file`: native command
receipts/resolutions; OLD/NEW and four consumers on both NLs; HTTP drain; original monotonic
collect→completed-switch<120s; four specified process-death points, concurrent-lock refusal and
no replay; genuine NEW scheduled issuance/current material; logout/relogin; independent accepted
reader after the next natural renewal; flush3/3, graceful poweroff3/3 and confirmed cleanup.
No obligation is added and the historical component16/16 is not substituted.

Before another full attempt: finish active corrections/short checks, then report actual setup cost,
first natural wait (~2h29m after initial issuance), native transition (switch<120s, runner bound600s),
second natural wait (~2h30m after NEW issuance), and final readers/logout/cleanup (~5–15m estimate).
19's conditional17:35–17:45UTC finish estimate was invalidated by its first refusal; it is not pending.

## Historical entry-time production observation and review

Authoritative emergency report is
`/mnt/data/family-connect-work/emergency-owner-20261215T1330Z/REPORT.md`.
Current predecessor `recovery-20261215-133058-8770398f`, plan
`62e8dc910cbfae487a8800d3903468f74a63879372635fd643f496af654a2a7e`.
14:25:23UTC and15:53:02UTC independent strict reads: scheduled1797342538/COMMITTED/CLEANED3/3/no owners,
CRL27591, expiry17:49:26UTC, due16:19:26UTC. Actual owner.json expiry16December13:14:59UTC,
HTTP stop13:14:30, grants/carriers13:15:00, forward headroom12:44:59. OWNER is active with
PID3671802/Invocationaabf97c0e723426e842b3a45d6f43bda/NRestarts0. A bounded read-only observation
is scheduled16:35UTC using the new plan, not the retired14December plan.

New predecessor read-only preparation succeeds. Separate actual authenticated collection at14:35
validates in15.516980s with no effects/switch/authority; its inventory is now historical, not reusable
admission. It is not a guest timing proof. Preliminary candidate resources are not installed.
NL1's emergency client-path PASS is retained at its original time; NL2 traffic FAIL is a separate open
incident. Successful strict/control reads do not repair that failure. No restart, TTL/policy change,
manual renewal, key change, production deployment, product version or public artifact/catalog change.

Remaining production gate: complete exact-source physical qualification, new immutable review bound
to the actual15December predecessor/current material, separate operator effect-bound approval and
fresh original-window admission in an explicitly authorized production block. The expired predecessor
is not rollback. Current emergency OWNER and all consumed receipts are preserved; rollback is not
automatic, and development success does not extend its lifetime.

## Storage and retention

At entry, free root11,135,221,760B/8,582,819inodes; LinuxData18,947,239,936B/18,564,024inodes.
At14:28:13UTC, root11,126,321,152B/8,582,778 and LinuxData18,940,960,768B/18,564,000.
Retain19's exact original failure/authority and prior UNKNOWN chains. New scratch stays on LinuxData;
shared dependencies/base images are reused. End-of-task storage, own scratch retirement and any
>1GiB retained growth must be appended after gates/short checks, not inferred from source push.
Technical20/21 stopped disks were retained as lossless gzip streams: all six decompressions match
their original complete byte lengths/SHA256, original reports/sources/authority remain unchanged.
Only the verified raw representation is retired, never UNKNOWN or keys. Physical19 stays untouched.
182,333,440 allocated bytes of completed reproducible pytest scratch were retired after reference
checks; logs remain. Before22 launch: root10,843,688,960B/8,580,163inodes;
LinuxData14,189,699,072B/18,562,836inodes. Retained growth is the named failed-operation evidence and
the new22 image set; retire only after checked terminal/custody and lossless preservation, not by age.
