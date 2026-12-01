# FC-only offline payload — capacity/preparation checkpoint

Continuation after7219aa53 selects a separate OWNER transition adapter/impact packet, not another
27fa installation run. On1December the separate installation-acceptance.json was independently
rehashed to1460ad7d0c2dba7b55ad24a5e218842d254d35b1990a7700e72f77146010fd62. The e595 archival
and selected installation are DONE; earlier allocation/archive blockers below are historical.
The immutable contents receipt remains installation_qualified=false. Pending fresh/expired branches
retain only their exact component acceptance; the real ordinary reboot took the already-applied branch.

## 1 December aftere8a1ad5b — full27fa5a68 installed lifecycle accepted

No source or package change and no accepted CI rerun. Tested/package source remains
`27fa5a682aa1cad3680a06cec1d4427907582521`, manifest
`36caf2746345499849f322cd2f2dd720a8da149c23ebde14b356534098ba084b` at
`/mnt/data/fc-lab-storage-20261129/results/collector-admission-after2024d72b/relocated-installed-27fa5a68`.
Fresh trusted verification outside checkout passes before allocation; delivered verification passes
inside the clean target. Prior phase046596436896/Linux46596437124/readiness46596436989/initial46596437013
and exact-equivalence HA qualification remain the accepted source gates, not newly run results.

Fresh LinuxData9022255104/8589934592 gate PASS (432320512 margin), root independently above2GiB.
ONE new `operations/installed-27fa5a68-20261201` uses the pinned readonly clean backing,24GiB virtual
leaf/5GiB keep-size reservation, KVM,4GiB RAM/2CPU, restricted egress and pinned loopback SSH. Guest
Ubuntu26.04.1 amd64/Python3.14.4, initial free21701238784. Clean prestate excludes FC software/runtime/
image cache. Existing package is streamed, not copied into another host staging directory; declared
synthetic PG17/store/key/mailbox/gates/aliases/credential inputs are prepared separately from installer.
Fixture contract uses notification_progress.jobs=1. Real service UID/GID read/traverse/import/archive
probe passes before arming. Installer creates no business identity/key/database or demo state.

| Stage | Result |
| --- | --- |
| Trusted/delivered verify; OS/input/service preflight | PASS |
| Apply | INSTALLER_STAGED_NOT_APPLICATION_ACCEPTED; next boot armed only |
| Preboot apply repeat | INSTALLER_ALREADY_STAGED; no activation/effect replay |
| Activation: images/postgres/support/console/publisher/normal | All six COMPLETE |
| Full independent activation reader | INSTALLED_APPLICATION_ACCEPTED |
| Same-boot installer repeat, including independent reader | INSTALLED_APPLICATION_ACCEPTED |
| Actual ordinary reboot and automatic recovery | PASS, new boot-bound operation/authority/generation |
| Full independent ordinary-boot reader | INSTALLED_APPLICATION_ACCEPTED |

The real reader validates runtime/AuthZ/cgroup, exactly three pinned containers/images, two bridges,
loopback panel mapping, PostgreSQL/native readbacks, support authority/ticket/authenticated IPC,
console authentication/pages/logout, publisher tmpfs/cycle progress, source-bound feed/job/cursor,
automatic collector invocation proofs, source/history/floors and capture_lease=None. No Docker/pages
fixture adapters, stopped timers, manual collectors, widened deadlines or acceptance retries.
Same-boot preservation independently compares container IDs/StartedAt/restarts, process/authority/
request/ticket, original persistent mappings/key/business/identity rows, eight COMPLETEs, initial
automatic proof and publisher accepted/response ledger. All unchanged. After reboot16 COMPLETEs retain
the original eight and both automatic proofs; publisher create/connect/start occurs once per boot.
Cursor1 and the same single durable job survive; original event identity/TTL retained, no duplicate
enqueue or recipient delivery. Current observation/floor records remain distinct from completions.

Actual continuation binds support operation9a9888eae046221e280215fd3402b4e1 to
284b1f6b8e26e250ea70c9e1e8a68fed across boots2033c100/af2f1fd2. The new predecessor proves old authority
unusable/writers absent. No reconciliation intent/complete exists: pinned `_reconcile` takes its
already-applied bindings/feed no-effect branch before new collection. Fresh/expired pending historical
effects, crash and rollover branches are NOT claimed as newly exercised by this installed run; their
accepted component qualification remains separate. Current protected floor guards are unchanged.

Captured boot-specific collector journals show40+16 completed automatic admission invocations,7+6
with contention; maximum observed admission waits2.207254/1.783700s. No terminal failure in those
journals; the exact reader-observed invocations are retained in independent receipts. Timers stay
enabled/active, with legitimate waiting/running transitions under the accepted pair observer. This is
not a multi-hour soak or a claim that a currently running invocation already completed. Direct/manual
mutation fail-fast is reused from exact unchanged qualified source, not a new installed fault injection.

Timing ends at actual independent reader process return, including its observation export:

| Measurement | Activation | Ordinary reboot |
| --- | ---: | ---: |
| Reboot request → full reader return, seconds | 410.113001 | 303.232893 |
| External reader command, seconds | 42.297959 | 28.933362 |
| Kernel uptime sampled just after acceptance, seconds | 402.28 | 278.94 |
| Delay of that uptime sample after acceptance, seconds | 0.575317 | 0.260053 |

Same-boot installer command75.366427s includes package reverification plus independent reader/export;
its internal reader39.132364s is not presented as full external process time. Coordinator completion
alone is not the acceptance endpoint.170/150/55 and45/15/10/55/60 budgets/TimeoutStart25/cadence unchanged.

Supplementary host checks exposed retained tooling errors, not application refusals: a summary parser
tried to parse verify's non-JSON confirmation; preservation helper looked for authority in registry
instead of backend.control(plan); journalctl rejected a hyphenated boot UUID. The already saved repeat
reader's exact authority/process/ticket/request hashes and retained preservation snapshots establish
same-boot invariance without repeating reader or mutation. Corrected read-only proof/export helpers
use the actual control path and canonical journal boot ID. Original diagnostic records and proof bytes
remain; neither an operation nor package/source was repaired or reopened.

VM is normally powered off and QCOW/backing checked. Leaf SHA
`9c55551d5e6b58bfbdeb50198ecfd0b8b3cce274224e54593df75d34291b4eb9`,
EOF2547122176, allocated5368733696;5GiB reservation retained.75 nominal15s samples observe host minimum
3651436544, guest minimum19295641600 and allocation maximum5368733696; not continuous peak coverage.
Final single-filesystem guest `du -sx` generations746397696/746409984 bytes excludes mounted overlay
views (the raw monitor's plain du reports those views too). Indexed later host free: LinuxData3649953792,
root2611437568; another8589934592 gate is short4939980800. No further cleanup or allocation.

Separate private acceptance:
`results/collector-admission-after2024d72b/installation-acceptance.json`, SHA
`1460ad7d0c2dba7b55ad24a5e218842d254d35b1990a7700e72f77146010fd62`.
`installed-final-supplement.json` links collector evidence, exact exercised reconciliation scope and
retained host diagnostics. Immutable contents receipt remains installation_qualified=false.
Fresh production before/after177/3healthy/174inactive, IDs/config/mappings/StartedAt/restarts unchanged;
authorized authenticated IPC and login GET200 pass (not a new full production application qualification).
Full6f leaf/reservation and58 records rehash unchanged. Main da94566a stays clean. All older failures/
UNKNOWN remain historical. This accepts the isolated FC-only installed lifecycle, not HA-02 as a whole,
production transfer, fleet kit, independent custody, source-host-free restore or VPS onboarding.

## 1 December aftere8a1ad5b — privileged prerequisite and archival complete

Actual local sudo execution completes the prepared read-only census:416 processes initially,418
immediately before unlink; no consumer/mapping/launch references or errors. Production177/3healthy/
174inactive matches prior IDs/configuration/StartedAt/restarts; authenticated IPC and login GET200 pass.
Exact e595 archive is fsynced and independently fully decompressed: original1777074176-byte SHA b84b890e,
uid/gid/mode/mtime/metadata, backing7b90593f and historical receipts all match.148 known QCOW headers
show no dependent child. Fresh final census and source-drift check precede unlink of only that leaf.
Archive763280878 bytes/763305984 actual allocated; SHA
`f7b43fc7e8ec9dfdda584d02fe6dd3873d5a8ea9d9b942f4c0e2b2572daf9ec3`.
Private location: `/home/joker/.local/share/fc-historical-leaves-20261201/installed-e595a965-after2024d72b9/`.
Separate locator, metadata and RESTORE.txt bind original→member→backing→5GiB keep-size reservation.
Fresh capacity and separately authorized diagnosis are required for restore/launch; physical inode
is not preserved. This is cold history on the same NVMe, not independent custody.
Sampled LinuxData gain5368717312; after unlink LinuxData9023078400/root2615980032 free. Parent evidence,
full6f target and every other protected object remain. Package27fa5a68/manifest36caf274 and accepted CI
are unchanged; contents installation_qualified=false. Next is one fresh installed scenario after current
verification/capacity. No installed acceptance or historical-operation repair is claimed at this step.

## 1 December after2024d72b — qualified admission successor; capacity/access blocker

Final source: `27fa5a682aa1cad3680a06cec1d4427907582521`. Runtime is unchanged from4698cc59;
subsequent commits partition the native matrix and correct its terminal observation handshake.
Automatic units explicitly use `--automatic`. A live-FD FIFO ticket is acquired before registry/source;
observer tickets cover only individual source critical sections. Queued collectors precede later
observers. Dead tickets can be removed only after exclusive kernel acquisition. Source/path identities
and selected/boot/process/authority/request/source bindings are checked after admission. Direct/manual
controllers still use nonblocking serialized; no blanket BUSY retry or fabricated publication success.
Waiting and actual work share the original process-start25s budget. Observer deadlines,170/150/55 and
45/15/10/55/60 bounds, source EX locks, rollback-before-refresh and legitimate observation/floor writes
are preserved. Observer IPC and application I/O remain outside admission/source critical sections.

### Qualification and retained failures

Exact-source initial workflow46596437013 SUCCESS/attempt1:269 distinct tests,0 skips,9 successful jobs:
core133, timer-kernel37, timer-application4, reconciliation49, live-observer23, admission guards17 and
three joint route jobs2 each. All9 artifacts were downloaded, SHA256 checked and JUnit/receipts independently
matched to the source with no duplicate case IDs. New qualification contains15 addressed kernel/process
cases and8 actual root/systemd cases. Local root-only skips are not counted as native successes.

| Actual reader section | Automatic collector | Hold after explicit queue handshake | Same invocation result |
| --- | --- | ---: | --- |
| support-initial.before | bindings | 2.203s | success, actual publication |
| support-initial.after | bindings | 2.304s | success, actual publication |
| application.feed.after | bindings | 2.368s | success, actual publication |
| application.feed yield-body | feed | 2.069s | success, actual feed publication |
| normal.support.after | bindings | 2.283s | success, actual publication |
| support-final.after | bindings | 2.284s | success, actual publication |

These are real installed live checks, source/history/floors, worker, automatic systemd collectors,
UID/hardening, TimerObservation and Driver.observe_collectors. Invocation waits2.233–3.223s and completes
in3.370–4.503s; journal hashes, exact IDs, acquisition/release timestamps and vectors are retained privately.
No later invocation substitutes for the encountered one. Unrelated Docker/pages adapters limit these
results to component qualification, not an installed application acceptance or recovery interval.
COMPLETE/original automatic proof, identity/key/business/thread anchors and one job/cursor remain stable.
FIFO/death, competing manual writer, source/operation/boot/authority changes and deadlines have addressed
process tests; existing strict floor/expiry/rollover/live and collector-first checks also pass.

The original2024 collector entrypoint deterministically refuses INITIAL_CONTROLLER_BUSY with the reader
holding source; its actual terminal vector/journal is retained. The corrected budget fixture records
invocation07d9863b8e374714861594875f0f4985 exiting1 after25.004113s while still waiting, with no publication.
Its test-only ExecStopPost socket barrier binds the terminal observation before a subsequent timer start;
it neither extends runtime deadlines/cadence nor stops timers to make a positive case pass.
First f84 joint job was cancelled at15min after six partial case proofs;3e guards had16 PASS/1 FAIL because
polling crossed an invocation boundary. The exact old terminal result was not retained and stays unknown.
Their artifacts and first local queue/fixture failures remain unchanged; new PASS does not rewrite them.

Whole phase046596436896 SUCCESS/attempt1 includes host tests, networkless Docker tests and subsequent
provision/failover/auth/offline/revocation/cleanup. Linux46596437124 and readiness46596436989 also succeed.
HA-native46592921837 succeeds with362 PASS/0 skips on4698cc59; runtime, HA tests and HA workflow are byte
equivalent to27fa. Artifact15459829392 SHA0977d378c7b923d1b53dc0d56f560688bdc039170a80a59ebeed332e8bafed47
is independently checked. No unchanged workflow was manually rerun to green; documentation checkpoint
does not redefine the tested/package source. Recorder3846/5001 historical cause remains UNKNOWN.

### One immutable package

`/mnt/data/fc-lab-storage-20261129/results/collector-admission-after2024d72b/relocated-installed-27fa5a68`

- Manifest SHA256: `36caf2746345499849f322cd2f2dd720a8da149c23ebde14b356534098ba084b`.
- Source27fa5a68;601877987 file bytes;609472512 allocated bytes, independently matching `du`.
- Original pinned three images, Python3.14.4/runtime/support and dependency addendum are reused.
- New admission, automatic entrypoint, observer and source helpers match exact Git bytes in initial.tar.
- Trusted pinned reader and delivered reader both verify outside checkout, including contents, source,
  dependencies, modes and links. Real service environment is qualified natively; clean-target Ubuntu26.04.1
  service/runtime/application acceptance remains unperformed for this package.
- `installation_qualified=false` remains immutable. No second full staging copy or old-package rewrite.
- The post-build shell wrapper encountered zsh's readonly `status` variable after the Python assembler
  had completed both verifications and sealed its final receipt. Readback confirmed all outputs; no rebuild.

Target and existing-input commands are in INSTALL.txt: Ubuntu26.04.1 amd64, Python3.14.4, systemd/cgroup2,
declared OS executables; existing private PG17/store/key/public/mailbox/gates/aliases/credential/mapping
contracts. Fixtures remain external. Verify with the separately pinned manifest, then use delivered
`fc_existing_installer.py preflight` and `apply` with the same package/configuration/inputs. Apply stages
and arms, not activates or creates business data. This checkpoint makes no distribution/production claim.

### Storage and installation boundary

Exact authorized e595 leaf and backing match original shutdown pins.148 known QCOW headers show no
dependent child. Disposable archive fixture confirms byte restoration and keep-size allocation beyond EOF.
Measured deterministic lossless stream763280878 bytes/SHAf7b43fc7e8ec9dfdda584d02fe6dd3873d5a8ea9d9b942f4c0e2b2572daf9ec3
would occupy763281408 rounded bytes on root; the measured root3342094336 preserves2GiB+64MiB allowance.
Destination is verified private, same root ext4, not a LinuxData symlink. However a privileged current
consumer census was not obtained: local sudo authentication remained unavailable. No large archive
was written and no leaf unlinked. Full e595 bytes/reservation remain authoritative, not a cold locator.

Assembly gate4268027904/3036676096 PASS, root3338592256 independently retains2GiB. Indexed post-package
LinuxData3656658944/root3338321920 free; VM8589934592 gate FAIL by4933275648. No new VM, guest generations,
activation, same-boot repeat, ordinary reboot or independent application timings exist for27fa.
Space observations are samples, not a continuous peak. Complete the authorized archival census/write/
streamed verification/fresh census before unlink, then remeasure; do not assume future VM capacity PASS.

Fresh read-only unprivileged production before/after:177 objects/3 healthy/174 inactive; IDs/configuration/
mappings/StartedAt/restarts unchanged, login GET200. Authenticated IPC errno13 means this reader lacked
access, not support failure. No permissions, services, production holds, keys or Docker objects changed.
Protected6f leaf and all retained records rehash unchanged; eight COMPLETEs and the original terminal
collector failure are not repaired. Main da94566a stays clean. Full installed qualification, HA-02,
production transfer, fleet encrypted kit/custody/source-host-free restore and onboarding remain open.

## 1 December after2024d72b — implementation history before qualification

Source3e2b497e partitions the matrix; six real joint routes and the original-code systemd baseline pass.
Guards artifact15460887398, SHA143462e67512e4b6408267a9ab732b60814aba7af772adb106334ce40f288da1,
retains16 PASS/1 FAIL: the budget test expected invocation240541a597b1473b9a283d3cf6fb34b3 but observed
the following b72157e41b33462891320f5253c786c6. No failure-time terminal vector for the first invocation
was retained; teardown's vector belongs to the next start. Correct the fixture using a bounded
ExecStopPost socket handshake, with actual SERVICE_RESULT and INVOCATION_ID, before the next start.
This does not change collector runtime,25s timeout,20s cadence, admission, timer observer or deadlines.
The store baseline is sampled inside the source lock, not before waiting. Local15 PASS/8 explicit
root-only skips; the corrected native case still needs execution. The initial result remains FAIL.

Original-code controlled reader-first reproduction uses a real child mutation process, registry→source
locks and a parent exclusive projection observer. The child refuses INITIAL_CONTROLLER_BUSY before
collection; the bounded receipt is retained privately in results/collector-admission-after2024d72b.
This establishes the class, not an unrecorded historical kernel-holder census.

Lock order: automatic admission→registry→source; observer admission→source. Direct/manual callers
remain registry→source with unchanged nonblocking serialized. Each admission ticket owns a kernel
flock until exit; a short queue mutex serializes insertion/reaping only. FIFO live tickets prevent
later observer sections from overtaking an already queued collector. A dead participant's ticket is
reaped only by obtaining its kernel lock. Maximum64 live tickets and the caller's original absolute
deadline bound resource use; no daemon, shared source lock or BUSY-to-success conversion exists.
Observer source FDs/parent identities are pinned before admission and rechecked afterwards; source is
released before admission. IPC refresh and application I/O remain outside both locks. Observation and
feed floors remain legitimate service writes, not business writes. Automatic units explicitly opt in;
their deadline starts at process creation, not acquisition. Collection subprocess waits reserve one
second of the same25s budget for owned-process cleanup; manual callers keep their previous limits.

Local addressed98 PASS/3 root skips. The first focused failures exposed test interception of an own
ticket probe and a test process-start ordering race; both were corrected with explicit ownership/order,
and the first logs are retained. The new joint systemd matrix uses real TimerObservation and
Driver.observe_collectors, actual restricted-source collectors, worker and service environment. It is
still pending native execution, not a qualification claim. No archive, package or VM allocated yet.
Initial small preflight: LinuxData4272848896/root3350249472 available; private diagnostic allowance64MiB,
with2GiB retained on each filesystem. No broad audit or cleanup. Historical6f package/target unchanged.

Follow-up after candidate f84c6447: a pipe-controlled predecessor exit between ticket enumeration and
open reproduced FileNotFoundError. Only disappearance of another participant's ticket is treated as
completed departure; changed identities/types/permissions still refuse. A caller's own source-lock
identity is pinned before waiting and rechecked after admission and inside mutation. Process age is
converted from Linux CLOCK_BOOTTIME ticks to the current monotonic clock, preserving elapsed startup
time even after host suspend. Addressed15 PASS; new native budget case includes admission within the
original25s service deadline. This changes source and needs its own mandatory gates, not an unchanged
rerun of f84c6447. First local failure logs and the original6f evidence remain intact.

Native46591576912/job142450457239 is CANCELLED at its15min workflow limit, not a workflow PASS.
Artifact15460262690 (3493 bytes, SHA d7ddaff821e2c56d140f8d3dcbc1a83c0a629b1d9407dfe76f10835030712988)
contains18 completed pytest dots (12 unit +6 joint cases), six same-invocation observation receipts,
and a FAIL aggregate receipt with no final JUnit. Each isolated fixture costs about130s including setup/
teardown; this accumulated beyond the job budget. The six records prove activating/start invocations
waited on admission, then actually published and completed successfully, preserving original receipts.
They do not qualify the uncompleted original-entrypoint baseline case or the whole new matrix.
Four disjoint jobs now cover guards/baseline/budget, support-initial, feed, and normal/support-final.
The feed body barrier is restricted to the actual independent-reader yield body, not its preceding
strict validation. Runtime25/55/150/170 budgets and timer cadence remain unchanged. No archive/VM yet.

## 1 December afterd7d96862 — recorder gate closed; one installed attempt refused

Source `6f40771d6ff2d06a41cedd8346be3fbe0a917c86` is qualified. Local recorder/context64 PASS and
contract10 PASS; the addressed40-case matrix overlaps those counts. The actual Docker tests stage runs
Python3.13.15/slim-bookworm, standard UID1000, networkless, through ci_full_pytest. Its addressed40 PASS
receipt and bounded producer/recorder vectors survive directly in build.log before the separate full RUN.
Full-burst producer acknowledges152811 bytes/SHAe3fd20fb, recorder sees5001/905/4096 with both EOFs,
exit0, no partial tail/forced stop, stderr10 bytes/SHA4274b189 and honest complete=false. Controlled128-event
prefix stops are incomplete; the acknowledged100-event tail-in-pipe case drains fully. Duration, CPU,
forced cleanup, partial tail and exception/export cases pass. No recorder drain-loss mechanism was proved;
the corrected fixture removes unacknowledged incremental production. It does not explain the old3846 count.

### Exact-source CI and immutable package

All attempt1, no unchanged reruns:

| Gate | Run | Result |
|---|---|---|
| phase0, entire workflow | 46581280060 | SUCCESS |
| Linux control preview | 46581279935 | SUCCESS |
| readiness | 46581280126 | SUCCESS |
| HA-native support | 46581279932 | SUCCESS;362 PASS/0 skips |

Phase0 jobs142416177744/tests and142416177225/failover both pass. Docker full RUN exits0, creates the
required tests-passed sentinel and builds runtime; provision/failover/auth/offline/revocation/cleanup then
all pass. Its full RUN log is clipped by BuildKit at2MiB during collection: do not infer detailed Docker
suite counts from this artifact. The separate addressed RUN is not clipped and preserves the40-case vector.
The host receipt separately verifies four-context coverage and no failure/error IDs.
Artifact15456915653 SHA219c826e98c050a465cf206b5eea1951b84c4ae64264108ddc7b884ca568d28f;
host15456275929 SHA5b7d5b060bc9c2b3df2c85c72ed32de4222516fe7f6ee08e2fe81c04949de4a5;
native15455613679 SHA62a80fbc9ea9d40d63942faacf1d8680eb81fa4b7221024f5bd1149f1135e8da.
Initial support246 PASS/0 skips from af5f62bb/run46568780958 is reused: all observer/runtime/native-test/
workflow paths are byte-identical. Only recorder, addressed runner/Docker step, related tests and docs change.
Earlier HA failures and the original phase0 failure remain separate historical results, not retroactive PASS.

One package: `/mnt/data/fc-lab-storage-20261129/results/recorder-afterd7d96862/relocated-installed-6f40771d`.
Manifest SHA256 `40b2ae62882507d64272be72d8e1dbbb0b19de963b4954407bc5142c8cda427d`;
601806307 bytes,609366016 allocated. Reused pinned three FC images, Python3.14.4/native/support/addendum
materials; new exact-source initial capsule includes recorder/helpers/tests. Two outside-checkout readers,
plus the preallocation trusted read, verify contents/source/dependencies/modes and delivered helpers.
The old af5 candidate is unchanged; new contents installation_qualified=false is immutable.
Actual guest installer command uses delivered rootfs/opt/basic-python/bin/python with
reader/fc_existing_installer.py apply, --package /opt/fc-installed-payload, the exact --manifest-sha256,
--configuration /etc/fc-installed/application.json and --inputs /etc/fc-installed/inputs.json.
Synthetic existing inputs are prepared separately; installer does not create their business identity/PG state.

### One clean-target attempt and first refusal

New target: `/mnt/data/fc-lab-storage-20261129/operations/installed-6f40771d-20261201`.
Fresh capacity9645039616 >=8589934592; root reserve separate. Clean pinned readonly backing SHA7b90593f,
Ubuntu26.04.1 amd64, restricted egress, new5GiB reserved overlay. No old target or production identity reused.

| Stage | Result |
|---|---|
| Delivered verify / existing-input OS/service UID/GID preflight | PASS |
| Apply / preboot repeat | STAGED / ALREADY_STAGED, no activation claimed |
| Activation coordinator images/PG/support/console/publisher/normal | Completed; eight COMPLETE records |
| Full independent activation reader | REFUSED: APPLICATION_COLLECTOR_TERMINAL_FAILURE |
| Same-boot repeat / ordinary reboot / second reader | NOT RUN |

The reader reaches application.timers after PG/native-data, support initial, actual feed/cursor/jobs,
console authentication/pages and publisher checks; these partial checks are not a full acceptance receipt.
The captured failed vector is invocation `1db185d229bf437bb1dd3a4012d20fb3` of fc-installed-bindings.service:
ActiveState/SubState failed, Result exit-code, ExecMainCode1/Status1, start264845210us/exit265199054us.
Observation270.690765→270.709901 has37.262634s remaining in the unchanged55s reader deadline.
Same-invocation journal at265.173196 records INITIAL_CONTROLLER_BUSY through System.refresh →
ApplicationSource.locked → serialized (projection acquisition after registry acquisition).
Reader PID18194's own receipt records source lock[64769,523596] acquired264.883341, released266.391302
at application.support-initial.after. This supplies fresh overlap evidence; no separate /proc/locks holder
sample was taken and no old failure's exact state/holder is reconstructed. Later automatic successes are
diagnostic continuation, not a replacement for the observed terminal failure or a rerun of acceptance.

Independent reader external duration19.716190s includes its observer export before process return.
Attempt elapsed276.599124s includes subsequent diagnostic export; neither is a successful recovery budget.
No timer pause, cadence/deadline increase, manual collector trigger, second reader or second VM.
No retroactive failed.json is added: coordinator completion remains historical, while separate
installed-attempt-refusal.json binds the failed application acceptance to this manifest/source/operation.
Eight COMPLETE hashes, original automatic proof and bounded raw vectors/journal/observer records remain.
Business data remain on the stopped disk; final support/binding checks and full post-attempt application
preservation acceptance were not completed. Do not claim a new full application/data PASS from partial checks.

Normal shutdown verifies QCOW chain/check and unchanged readonly base. Leaf SHA
45b7c85a07601f32e3f1399aab40effbc270765773afbe9483d12999b1e46351, EOF1775370240,
allocated5368782848; reservation retained.34 nominal15s samples: host minimum4275036160, guest minimum
20052967424, allocated maximum5368782848; one runtime generation1545392128 bytes. These are sampled,
not continuous peaks. Post-diagnostic indexed free LinuxData4273537024/root3348746240; future VM deficit
4316397568. No cleanup/archive was performed. Protected e595 hash/EOF/allocation and af5 manifest/original
failure artifact are independently unchanged. Fresh before/after production177/3healthy/174inactive,
IDs/config/mappings/StartedAt/restarts, authenticated IPC and panel GET200 pass; no holds or mutations.
Main da94566a clean. All private evidence is in results/recorder-afterd7d96862 and the new operation root.

Next minimal correction: qualify observer→automatic collector reverse contention with the actual installed
critical-section cost. Preserve mutation fail-fast and strict terminal-failure checks; do not fabricate
success for BUSY, drop floors or pause timers. A new fully qualified scenario is still required for installed
repeat/ordinary boot. HA-02, production transfer, fleet kit/custody/source-host-free restore and onboarding
remain separate. Historical first diagnostic/source checkpoint follows for provenance.

### Initial bounded recorder qualification checkpoint

Original phase046568781013/failover142374363330 artifact15449823572, ZIP SHA256
92b13a87d824ed5dcf76fcfb3643b5083cdb32cb364711254b6947683518b060, remains preserved.
Its3846/5001 assertion is not retroactively explained: producer completion, first stop trigger and
drain state were not exported. The accepted live observer is unchanged.

The narrow recorder addition exports a bounded vector: immutable first trigger/monotonic time, separate
final reason and authoritative first_failure evidence, signal attempts/outcomes, child status, individual
pipe EOF, end marker/tail, counts/bytes/stderr digest and guards/forced/drain/budget. Diagnostic callback
failure cannot replace the original exception. No raw ring, payload, environment or stderr text is exported.
Synthetic producer receipts are printed in finally paths; assertion output therefore survives failed RUN.

The old burst assumed5001 individually unbuffered writes completed before recorder stop, without a
completion witness. The new bounded prepared burst handles partial writes and independently acknowledges
actual bytes/hash. Controlled prefix interruption proves incomplete production is distinguishable from
planned volume; acknowledged tail-in-pipe drainage retains all100 events. Full burst retains5001/905/4096,
both EOFs, exit0, original stderr digest and complete=false for stderr/eviction. Duration/CPU/forced cleanup,
partial tail and callback/export failures are covered. Stop/drain/ring/resource limits are unchanged.
First local run37 PASS/1 FAIL exposed an overstrict new assertion about existing duplicate cleanup SIGKILL;
the corrected assertion checks both bounded stages. Recorder behavior was not changed to fit the test.
Local recorder plus runner/context regressions64 PASS. This is not Python3.13.15 Docker qualification.

Dockerfile.control adds an addressed networkless UID1000 matrix through ci_full_pytest before its full
RUN. The explicit narrow mode reports addressed scope, never full-suite coverage. Subsequent mandatory
host/Docker/failover/auth/offline/revocation gates remain required. CI, successor packaging and installed
acceptance are pending at this source checkpoint. No new VM, cleanup or archival; previous history remains.
Private bounded evidence: results/recorder-afterd7d96862. The original source/package remains af5f62bb /
manifest0b0feb289d29b0e9730b77b07329935674da60604ced0ed12d560eef7eace123.

## 1 December afterc6ca4aaf — live observer/package verified; installed CI gate blocked

Final source: **af5f62bb53289adc14b3eab6ef84de06166b25eb**. Exactly one assembly after fresh
10872201216/3036676096-byte capacity PASS, then same-filesystem relocation (no second complete copy):
`/mnt/data/fc-lab-storage-20261129/results/live-observer-afterc6ca4aaf/relocated-installed-af5f62bb`.
Manifest SHA256 **0b0feb289d29b0e9730b77b07329935674da60604ced0ed12d560eef7eace123**;
601775587 file bytes,609341440 allocated. Source-pinned reader and delivered reader both run from/tmp,
outside checkout, and verify exact contents, images, imports/native closure, source and modes. Changed
delivered helpers are additionally compared to committed archive bytes. Applicationdd50f537/support
621009b8 pins remain. Ubuntu26.04.1 amd64/Python3.14.4 and mandatory external existing PG17/store/key/
mailbox/config/aliases/gates/credentials remain the narrow contract; no production inputs enter payload.
INSTALL.txt supplies verify/preflight/apply/repeat commands. installation_qualified=false stays immutable.
Assembly uses the established022 delivery umask, private evidence077; prior target permission safeguards
and actual service UID/hardening native cases remain. No fresh installed service probe is claimed.

Mandatory CI is **not all green**: Linux46568781030/readiness46568781079 SUCCESS, native SUCCESS below,
phase046568781013 **FAILURE**, attempt1. Its tests job142374363731 (full four-context pytest, coverage and
Rust) succeeds; failover job142374363330 fails while building Dockerfile.control's test stage.
`test_real_burst_eviction_and_tracer_error_visible` sees3846 events instead of5001. Standard context:
10349 PASS/1 FAIL/991 skipped/724 deselected. Downstream failover/auth/offline/revocation steps are skipped.
Artifact15449823572, SHA92b13a87d824ed5dcf76fcfb3643b5083cdb32cb364711254b6947683518b060, preserves the
original build log; artifact15449578111/SHAe0ef947d42c1638516cb400c533707669b3e958e0329843d27bdb50c7cf2def1
preserves the successful tests job. The failing test/recorder/Dockerfile/full-suite runner bytes are
unchanged from c6ca4aaf. The assertion exports no stop reason, producer completion or drain vector;
an underlying resource/timing cause is not established. No flaky claim, unrelated code repair or rerun
to green. The required phase0 gate is retained, not replaced by the successful standalone tests job.
The software assembly is allowed as a component-qualified candidate, but private CI/installation
records explicitly block VM allocation. A package manifest is not installation acceptance.

| New af5f62bb installed stage | Result |
| --- | --- |
| Trusted directory contents/source/dependencies/modes | PASS |
| Full mandatory CI gate | BLOCKED: phase0 failover build assertion |
| Capacity8589934592 | PASS at10260955136; margin1671020544 |
| New clean-target/apply/preboot repeat | NOT RUN; no VM allocated |
| Activation/full independent reader | NOT RUN |
| Same-boot repeat/acceptance | NOT RUN |
| Ordinary reboot/second independent reader | NOT RUN |

No new recovery interval or installed qualification receipt exists. Private installed-not-attempted.json
binds this result to source/manifest and CI failure. Current e595 target remains stopped with exact
leaf SHAb84b890e/EOF1777074176/allocation5368725504 and old manifest845e1295 unchanged. Historical
activation PASS/repeat refusal is not repaired or relabelled. Separate d5 archival retains exact bytes
and all parent evidence; storage report has restoration details. Fresh production before/after read-only
177/3healthy/174inactive comparison, IDs/config/mappings/StartedAt/restarts, authenticated IPC and panel
GET200 pass. No production holds/restarts or new deployment. Main da94566a unchanged.
Next minimal work: capture bounded recorder producer/stop/drain evidence in its failing Docker context,
qualify a concrete correction if needed and satisfy phase0, then fresh capacity and the one installed
activation/repeat/ordinary-boot scenario. HA-02, transfer, custody and onboarding remain separate.

### Component qualification and preserved first failures

Native qualification is now complete on af5f62bb53289adc14b3eab6ef84de06166b25eb:
46568780958 SUCCESS/attempt1,246 PASS/0 skips. Independent artifact ZIP hashes, XML counts and source
receipts verify core133 (15448578818), timer-kernel37 (15448429976), timer-application4 (15450405822),
reconciliation49 (15450540363), live-observer23 (15449566728). All five jobs and the whole workflow pass.
Actual live normal/independent/feed cases preserve anchors/COMPLETE and prove exact pending P2 followed
by real worker application, with automatic collectors and original deadline. Docker/PG/web fixture
adapters remain a limitation: this is not installed acceptance.
The corrected timer timeout is invocation-bound:322ca2652d33443f8cc44101c7bba82a starts181.189084,
exits206.429633 and is observed Result=timeout/stop-post with29.748757s remaining of the original55s.
Waiting for that invocation began160.371353; the observation deadline236.211037 starts only after its
barrier. This explains the new deterministic test, not the unrecorded original failure-time vector.
Earlier test-only qualification failures remain:4b17141c21/2 (missing feed) and d6f3247820/3 (70s fixture
prep insufficient for actual60s baseline/event cadence). The successor uses existing150s prep without
changing runtime cadence or deadlines. Runtime/control/scripts/provisioning/workflow bytes are identical
from4b17141c to af5f62bb; only live test and documentation corrections differ.
Exact-source readiness46568781079/Linux46568781030 SUCCESS; phase046568781013 outcome is split above.
The new source's separate HA-native46567708513 also passed; older legacy HA failures remain unexplained,
open historical results and are not converted to PASS by the new run.

The original implementation fails four barrier-controlled fork/flock regressions with
INITIAL_PROJECTION_UNWITNESSED_CHANGE: support-initial, support-final, normal.support and application.feed.
Each asserts that the real SupportOwner applied P1, IPC finished, a separate publishing process wrote
witnessed P2, and the final lock sees exactly accepted_before, not applied P2. These are new controlled
reproductions; historical e595 rejected rows and the exact historical holder remain unavailable.
Private evidence: results/live-observer-afterc6ca4aaf/original-race.log.

The opt-in application observer now uses a shared live protocol. Under the exclusive source lock it
checks selected plan/request, boot/process/authority/ticket, original inputs, history/audit and durable
floors before authenticated IPC. It releases that lock during IPC, then reacquires and validates a
fresh snapshot. Only an exact legal pending state with a strictly newer witnessed publication permits
another observation; no exception-name retry occurs. IPC success with the same unapplied witness
refuses. Expiry is checked at real current time. Feed ingestion/progress remain separate strict checks.
Historical publications/checkpoint prefixes cannot change across IPC; process and selected bindings
are checked after the final locked work. Stable support/normal results are unchanged. Existing
projection/feed observation receipts and floors remain permitted service effects; no direct observer
business writer, dispatch, historical reconciliation or lifecycle effect is added.

The original deadline spans every iteration and IPC (individual cap10s), with no source lock across
IPC or the whole reader. Diagnostic storage retains the last16 events/states plus total acquisition
count; lawful repeated progress is bounded by time, not an arbitrary number of lock acquisitions.
Records include stage, monotonic/deadline, history/publication/floor digests and applied/pending/unknown,
not decrypted records. Existing fail-fast mutation serialization is unchanged.

Timer-kernel artifact15442379868 remains FAILURE (36 PASS/1 FAIL): it has no failure-time timeout
invocation vector, only post-teardown data. Therefore the historic held InvocationID and precise
transition cannot be reconstructed. The fixture started its55s budget before awaiting the next
automatic invocation; OnUnitActiveSec20 is also shorter than TimeoutStartSec25, so a failed invocation
can be replaced before polling. The revised fixture starts its terminal observation only once the
specific next invocation has reached its barrier, and holds its real timeout in ExecStopPost until
the same InvocationID/Result=timeout is observed. Cadence/TimeoutStartSec/runtime deadlines unchanged;
separate original-deadline exhaustion tests remain. Failure-path vectors are exported in finally.

Legacy HA artifact15443613238 retains360 PASS/2 FAIL. The first is Replacement.run's OLD_RUNTIME_CHANGED
before install-intent crash injection, using old_binding/predecessor worker checks. The second fails
the handoff preparation before resume reclosure assertions (MANUAL_RECONCILIATION_REQUIRED, not its
expected HANDOFF_OPEN_CAPTURE_DENIED). Initial boot uses Initial.admit_boot/ApplicationSystem rather
than Replacement.run/Resume/handoff, and the live observer does not call either failing branch.
Shared low-level process/mailbox/capture primitives remain exercised by the required native initial
matrix; neither legacy failure is explained or cleared by this dependency classification. HA-02 OPEN.

Early local qualification retained one fixture failure: a deadline interrupted in-process RNS parsing,
whose library catch converted it to TypeError. The deadline fixture now performs three legal advances
then blocks on a pipe, avoiding signal injection inside its simulated worker. This is not a runtime
deadline increase or a retry-to-green of unchanged code. Final local focused selection:135 PASS/13
explicit root-only skips; final live selection (including added rollover):20 PASS/3 root-only skips.
Native/CI/package/installed results pending. The new native matrix job covers exact normal/support-final/
feed routes with an actual timer-triggered collector, stopped-at-barrier real worker, asserted pending
store before final validation, then real IPC application. Unrelated Docker/PG/web remain fixture
adapters; this is not full installation acceptance.

First exact-source run46567708503/live-observer on4b17141c:21 PASS/2 FAIL, no skips. The normal
real-worker/automatic-publication case passes; both independent-reader cases refuse
APPLICATION_READER_FEED_MISSING before their selected race window because the new fixture omitted
automatic feed preparation. Artifact15448952662, SHAe5b91266109f9ebf9d3fcc080fbd1b3923d03310168adc2c053ef9c91d59e2ba,
is retained. Test-only successor enables the real feed timer and waits for cursor1/one undelivered job
before starting the observer; it keeps the timer running, cadence unchanged. Runtime bytes unchanged.
Fixture review also identifies the worker's actual60s notification period: baseline then event require
two periods, not the initially added70s preparation wait. Both genuine timers now run throughout the
existing150s preparation bound. The selected post-IPC final-lock hook waits for the next automatic
bindings barrier inside the observer's original deadline (not inside a newly extended IPC timeout),
and pauses the fixture worker only after the collector holds the lock, until the next real IPC.
No production timer cadence or application/IPC deadline changes.

Run46568095177/live-observer on test successor d6f32478 retains20 PASS/3 FAIL:
FIXTURE_AUTOMATIC_FEED_NOT_PREPARED at the70s prerequisite wait (before the race). Artifact15448948316,
SHA17f1206f375da2281b258f405b5a198b661122a7ace0d137c78b3f17d83a99b8, is retained. The af5f62bb
test successor addresses the concrete worker60s/baseline→event cadence; no unchanged job is rerun
manually. Runtime source remains4b17141c-equivalent. Final native qualification remains pending.

The separately authorized d5 leaf retention transition is complete, not an installed acceptance.
Only operations/installed-d5c3e4cc-20261201/candidate.qcow2 was unlinked after full verification;
its shutdown-preservation pins match2534146048 EOF/5368791040 allocation/SHA7750521f.
Known-inventory148 QCOW headers show no child dependency; fresh privileged409-process census has
no consumers/mount/launch/production references. Backing SHA7b90593f remains unchanged.
Deterministic stream measurement before writing:1121618375 bytes; single-filesystem capacity includes
rounded archive allocation,64MiB ancillary allowance and2GiB reserve (root reserve checked separately).
Small fixture proves byte restoration plus keep-size allocation beyond EOF. Independent streaming
decompression of the complete archive reproduces2534146048 bytes/SHA7750521f, metadata and chain.
Archive at archive/installed-d5-leaf-20261201/leaf-a.tar.zst, SHA888043e5dd6d1371e577ad0daaba18811702198f7a0c8ac5b40650cac8fca08d,
allocated1121624064. Fsync and fresh source/hash/metadata/census checks precede unlink. Measured unlink
free gain5368766464, not the net gain of moving historical data into compressed retention.
Post-unlink LinuxData10874249216/root3374063616 available; no space is summed across partitions.
Original parent receipts/UNKNOWN/backing and current e595 reservation remain unchanged. New private
locator/RESTORE require fresh capacity, exact bytes, pinned absolute backing,5GiB keep-size reservation
and QCOW check before a separately authorized diagnostic run. Same-NVMe cold storage is not custody.

## 1 December aftere0112c88 — completed historical-effect floor correction

Original regression executed against fd97dbac code: both same-operation and new modelled boot/plan
start_admission paths accepted exact restored P1 ciphertext rows after P2 reconciliation COMPLETE.
Only support-bindings/support-threads were rolled back; inode, business/identity records, fresh P2
file, witnesses and historical receipts were preserved. Private rollback-original.log retains both
failed assertions. This is runtime reproduction with boundary adapters, not native-systemd evidence.

The successor adds immutable historical projection floors under the shared target projection history.
The floor is fsynced before COMPLETE, binds plan/operation/boot/intent/source and publication prefix,
and records accepted semantic projections with unchanged expiry, no authority/dispatch/capture.
All ordinary floor callers inherit rollback refusal; rollover hashes the floor into its archived
epoch and carries the accepted projection into the next checkpoint. Exact after-state retries do not
rewrite ciphertext; lawful forward/witnessed pending and notification progress are not frozen.
A completed receipt missing its required floor refuses rather than synthesizing lost evidence.
Focused cases cover effect-before-floor, floor-before-COMPLETE and lost reply after COMPLETE:
exact committed after-state resumes without another mutation; old ciphertext rollback refuses in
same/new operation, and forward pending plus epoch rollover/audit preserve the accepted floor.
Existing fresh/expired binding/feed, sticky identity, CAS, no-duplicate-job, UNKNOWN/capture and safe
INITIAL diagnostic regressions remain included; no arbitrary hot-journal repair is introduced.
Source **e595a9654d662bc9f01889b632023a1b9a0ba82a**: final local70 PASS/9 explicit root-only skips,
separate156 regression PASS. Native46555344772 independently checked artifacts:
reconciliation49 PASS/0 skip (15443142932, SHA361a62a87c3753264345a7c2e590c2d37e91bc874167ef7e7ee69e9141b40f21),
core133 PASS (15443881205, SHAaa0448ecb6eaf0875dde9fd346bf0460f655f17ad0e68dbaad65928675d1e38d),
timer/application4 PASS (15442274842, SHA6c779df4bd43138a3c65095cde71fbab94aba86dbd1790ed8800babf7919fe29).
Two real UID/systemd cases restore exact old projection ciphertext after the UID historical effect;
same-operation start_admission and new-boot/new-operation prepare refuse INITIAL_ACCEPTED_PROJECTION_ROLLBACK,
before collection/new writer/start, preserving original COMPLETE and business rows. Boot is modelled.

Whole initial workflow is **FAIL**, not186/222 all-suite PASS: unchanged timer-kernel timeout case has
36 PASS/1 FAIL, actual APPLICATION_TIMER_OBSERVATION_DEADLINE rather than asserted terminal failure.
Artifact15442379868/SHA497355b62657e7629fa5506af85e0fca3bb0d00f88cb334fc71097e6dfb31a40 retained.
Its teardown sees only9.42s elapsed for the current held invocation versus TimeoutStartSec25, after the
shared55s observation budget has already expired. This is not a late PASS or proof of a historical
timer holder/state. Exact timer runtime/fixture/workflow bytes equal qualified fd97dbac; the failed
pure-kernel case does not call either changed helper. Reuse that unchanged component's prior qualified
binding, retain this assertion failure, do not alter cadence/deadlines or rerun to green.
Separate HA46555344824 retains360 PASS/2 legacy replacement/resume FAIL: OLD_RUNTIME_CHANGED at
install-intent and MANUAL_RECONCILIATION_REQUIRED at predecessor reclosure. Artifact15443613238/
SHAcd0eb9f33a4ae99befea89c9ada4e69777ff4c94e7a77de3a3e5f834ffd40ab2. Those unchanged paths do not call
initial reconciliation. No full HA-02 PASS is claimed. All broad exact-source CI outcomes are listed below.

After changed-boundary qualification only the two authorized historical leaves were archived, full
member SHA/length independently streamed and checked before unlink. See the storage report. Package
assembly/installed attempt were conditional on applicable CI and fresh gates.

All three applicable broad CI now SUCCESS attempt1 on e595a965: phase046555344760,
Linux46555344893, readiness46555344750. The explicitly retained initial-matrix/HA failures above
remain failures, not overwritten by these successes. Exactly one assembly produces relocated package
`/mnt/data/fc-lab-storage-20261129/results/reconcile-floor-aftere0112c88/relocated-installed-e595a965`:
manifest **845e129575b94c8c73b7b91b0d86e7b722a6c47d72425225d8320c5d25ca23df**,
601714147 regular-file bytes/609296384 allocated. Independent source-pinned and relocated readers from
/tmp verify contents/source/dependencies/modes and actual delivered helper bytes. Original packages
remain unchanged; contents installation_qualified=false. No extra full staging copy.

Fresh capacity12003905536 available exceeds8589934592 (5GiB overlay+2GiB reserve+1GiB allowance),
root reserve retained; clean Ubuntu26.04.1 amd64 guest21701251072 available. One new target
`operations/installed-e595a965-20261201`, pinned read-only clean backing, full keep-size reservation,
RLIMIT_FSIZE/CORE and egress-disabled QEMU contract. Trusted verify, external synthetic inputs,
service-UID/preflight, apply and preboot repeat PASS; apply only arms next boot. No old target was repaired.

### Installed result: activation accepted, repeat refused

| Stage on the one new target | Result |
| --- | --- |
| Trusted contents / existing-input preflight | PASS |
| Apply / preboot repeat | STAGED / ALREADY_STAGED, no activation yet |
| Activation boot / six coordinator phases | PASS |
| Full independent installed application reader | PASS;264.185538s request→full return |
| Same-boot installer repeat | REFUSED: INITIAL_PROJECTION_UNWITNESSED_CHANGE |
| Ordinary reboot / second independent acceptance | NOT EXECUTED after repeat refusal |

External first-reader duration13.883627s includes the reader's final observation export; internal reader
duration is not substituted. Sampled kernel uptime260.28s at0.369729s after full return, not an exact
kernel-to-acceptance stopwatch. The later harness diagnostic/receipt exports took an additional1.584s.
Budgets170/150/55 and45/15/10/55/60 unchanged. Activation checks actual Docker/PG/support/IPC/web login,
pages/logout, publisher progression, mandatory cgroups, three exact containers/two bridges/loopback,
and both real automatic collectors. No production peers or recipient delivery; synthetic cursor1 and
exactly one durable undelivered event/job. Source/initial mappings were independently preserved.

Repeat exits1 after38.674170s; this is failure duration, not a successful recovery budget. Its actual
trace identifies System.observe's final active validate at application.support-final.after. Safe primary
category INITIAL_PROJECTION_UNWITNESSED_CHANGE; original stderr1619 bytes, SHA
262cfe08bf2ae6c1158a9eaa9d2b851f84f30054693952ba26f353f29e9a52af. All five observer acquisitions used
one387.944849260 monotonic deadline. Final acquisition contended from345.907846467 until348.345678024,
then refused at349.051458629, not deadline exhaustion. Journal independently records the automatic
bindings collector publication at348.332037. Timer vectors, bounded journal, observer records and
receipt exports are retained privately. The observer did not record the exact rejected store rows.

Source diagnosis: ready/IPC refresh precedes final projection lock acquisition; a new witnessed
publication can arrive in that gap. Active semantic verification requires its applied after-state,
whereas passive verification allows the exact last pending before-state. An offline diagnostic using
the actual witnessed publication1796091420114 reproduces that category for its exact before-state;
this is not proof that those were the historically rejected rows. Later read-only diagnostic state
had caught up, and is not substituted for the refusal or retried acceptance. No timer changes,
blanket exception retry, floor weakening or second VM. Next work is a barrier-controlled reproduction
and bounded coherent IPC-readiness/publication/final-validation contract, preserving the shared budget.

Separate independent host verification of activation exports and the later refusal export confirms:
all eight COMPLETE hashes unchanged, original automatic-cycles proof and publisher create/connect/start
admission ledger unchanged, same bound support process at diagnostic time, key/public/business rows/
thread pins unchanged, cursor1 and the same single undelivered job (including original TTL/identity),
no duplicate enqueue. No retroactive application failed.json: the coordinator had completed and the
observer refusal is recorded separately in private installation-attempt.json, bound to manifest845e1295.
This is not installation-acceptance.json or full installed qualification; the immutable contents receipt
remains installation_qualified=false. No ordinary-boot reconciliation branch ran in this attempt;
fresh/expired/rollback/rollover boot-path claims remain the component qualification described above.

Own VM normally powered off. Leaf SHA b84b890e2c352845128a5d29810406fe6b3c425403b1e0a0febff74d36130fb1,
EOF1777074176, allocation5368725504; QCOW check and pinned two-node backing chain PASS.43 nominal15s
samples (not a continuous peak): minimum host6633103360, guest20052852736; maximum sampled allocation
5368725504. One runtime generation1545379840 allocated bytes; second generation absent. Indexed final
LinuxData6631604224/root3381649408 free,2GiB reserves retained; next VM gate deficit1958330368.
Fresh production before/after177 objects/3healthy/174inactive, IDs/config/mappings/StartedAt/restarts
unchanged; authenticated read-only IPC ok and panel GET200/login form. No production mutations.
Historical fd97/d5 packages, old d5 target and all non-selected archives/backings/VM/AVD remain protected.
Targeted final rehash of the old d5 leaf matches7750521fb791e438b0dd4852af58abf5441c9ce4c92b49f15f31aabf31bb520f,
EOF2534146048/allocation5368791040; both historical package manifests still match their original pins.
Full installed repeat/ordinary-boot acceptance, HA-02, transfer, fleet kit/custody/source-host-free restore
and onboarding remain OPEN; first activation of this successor is a distinct accepted partial result.

## 1 December after3a694d76 — qualified historical reconciliation and one successor

Component source **fd97dbac12a109a09dd786d108ed68d4235136a3**. The pre-stage linked boot path now
classifies applied/pending bindings and feed separately, reconciles the exact witnessed historical
effects before fresh collection/fully-applied rollover checks, and retains original sequence/expiry,
identity/thread restrictions, event/job identity, cursor/anchor/highwater and terminal-expired floors.
Fresh/expired pending both recover automatically within this historical contract; expired topology is
never promoted to live authority. A fresh live collection remains necessary before active acceptance.
No duplicate enqueue, dispatch, store/key creation, database replacement or general require_applied=False.

The new writer changes only support-bindings/support-threads and witnessed undelivered subscription
baseline/cursor/new jobs. All other encrypted-record hashes are compared unchanged in one SQLite CAS.
Intent precedes effect; current selection/boot/source/gates and exact witness/files are rechecked.
An after-state readback reconciles a committed effect without replay. UNKNOWN markers are an exact
intent-bound retained set, not cleared by the historical-only exclusive gate fence. Capture drain and
mutation-controller fail-fast behavior are unchanged. Reconciliation receipts explicitly deny capture,
live authority and dispatch. Existing hot-journal/corrupt-database recovery refusal remains a boundary;
the qualification covers controller death before effect and after committed effect, not arbitrary
database-journal repair. Old COMPLETE/publications/accepted_before remain immutable.

### Final qualification and bindings

| Check on fd97dbac | Result / exact run |
| --- | --- |
| Final local reconciliation/diagnostic selection | 63 PASS; seven explicit root-only skips |
| Local gate/installed/notification/projection/observer regressions | 203 PASS |
| Initial support native workflow | 46548572324, attempt1,214 PASS/0 skip |
| New reconciliation suite | 40 PASS:33 focused + six root/systemd linked cases + one UID probe |
| phase0 | 46548572303 SUCCESS, attempt1 |
| Linux control preview | 46548572392 SUCCESS, attempt1 |
| Readiness wire contract | 46548572333 SUCCESS, attempt1 |

Native cases use the pinned actual worker, target UID999, actual systemd hardening, restricted SSH
publication and independent authenticated readback. Six linked cases cover fresh/expired bindings,
simultaneous pending feed, and synchronized controller SIGKILL before effect/after durable effect.
New pin/revoke restrictions, the existing nonempty business record, old COMPLETE and six observed
unsettled markers per case survive; repeat creates no new writer or job. The seventh UID case proves
a no-effect child invocation. Boot selection and volatile snapshot/feed loss are explicitly fixture-
modelled on one kernel, **not an installed ordinary reboot**. Focused cases additionally exercise
identity_changed, exact store/witness/source/operation refusals, marker drift/kernel contention,
expiry during effect, transaction rollback, original TTL and history-limit rollover. Existing rollback
floor/active-verification tests remain green. INITIAL subprocess diagnostics retain safe categories,
an independently parsed exact primary reason when available, outer status and raw stderr length/hash;
secrets/arguments/traceback are not exported. Cleanup/diagnostic failures do not replace the first error.

Independently downloaded native artifacts, exact source + JUnit/no-skip readback:

| Suite / artifact | SHA256 |
| --- | --- |
| core /15439772763 | 1612dccb1179b9f44d57f62a74dbd9b8e658f85ac508694008c0a23a27a8942e |
| timer-kernel /15440237190 | 330d14cd5d187c7f3415c9bbc41ac78d503c2e519ad0d55deca542a6a663070c |
| timer-application /15439788663 | 1e23d8c896530fd8c51355eaaa250a366a55e85c89b074be4c6883c3fe0ba743 |
| reconciliation /15441235530 | d887e6211a88a7848c785fcdd0f85a9765b080bfed9cffed7e27a4a631031a86 |

The automatically triggered HA-native run46548572246 also reports SUCCESS on this source; it does not
erase prior failures or close the full HA-02 acceptance. The earlier unchanged publisher assertion
failure below is preserved separately and was not rerun to obtain green.

### One immutable successor package

Private path:
`/mnt/data/fc-lab-storage-20261129/results/boot-reconcile-after3a694d76/relocated-installed-fd97dbac`

Manifest SHA256 **b0c26d6792e2bff231607c1af75331e3c56c373771df5f9fe839be6fa80e8de2**.
601693667 file bytes;609288192 allocated. Exactly one assembly, then same-filesystem rename; no second
full staging copy. Two fresh reader processes outside checkout (`cwd=/tmp`), one independently pinned
from git, verify contents/source/dependencies/modes. Delivered initial.tar helper bytes match fd97dbac,
including reconciliation, application adapter, projection source, INITIAL diagnostic and child entrypoint.
The accepted dd50f537 application archive, support archive621009b8 and exact image/runtime dependency
bindings are retained rather than rebuilt. Delivery/control permission safeguards remain; target OS
contract remains Ubuntu26.04.1 amd64/Python3.14.4, not generalized by Ubuntu24.04 native CI.
Both contents receipts retain **installation_qualified=false**; INSTALL.txt remains the actual existing-
input entrypoint instruction. No installer, clean-target VM or actual reboot was run in this iteration.

Fresh assembly gate4015992832/3036676096 PASS on the pinned LinuxData UUID/ext4;2GiB reserve counted once.
Indexed end: LinuxData3406262272 available/19031066 inodes, root3392176128 separately. Twelve2-second
samples observe minima3406262272/LinuxData and3392442368/root; sampling began after launch, not a
continuous peak guarantee. Final package allocation is609288192. Next8589934592 installation gate
**FAIL: deficit5183672320**. No cleanup/archive or reservation reduction occurred.

Private evidence: `results/boot-reconcile-after3a694d76/{native-independent.json,ci-qualified.json,
package-independent-final.json,final-index.json}` and the retained first-failure artifacts.
Protected installed-d5c3e4cc target independently rehashes to7750521fb791e438b0dd4852af58abf5441c9ce4c92b49f15f31aabf31bb520f,
EOF2534146048/allocated5368791040; its prior attempt receipt remains97b2157f4bd8a0d27b336e0b7a1892e01bb22586e7328598ea8f16f3948ebf4b.
The old package manifest76533d54 is unchanged. Initial installed activation/same-boot repeat stay PASS;
the old ordinary-boot child reason is still UNKNOWN, not reconstructed from these component failures.
Fresh read-only production:177 objects/3healthy/174inactive; identities/config/mappings/StartedAt/restarts
unchanged (raw Mounts array order normalized/verified, not treated as a configuration change); panel
GET200/login form. Current authenticated IPC readback is unavailable to this user (errno13), so no fresh
IPC PASS is claimed. No production service or Docker mutation occurred. Main is unchanged.

**Next:** separately satisfy capacity, then one new installed successor activation/repeat/ordinary-boot
scenario. Full ordinary-boot acceptance, production transfer, fleet/custody/source-host-free restore,
HA-02 and onboarding remain separate OPEN gates.

### Qualification development history — retained first refusals

The following intermediate checkpoints were not native/package acceptance; final qualification above
does not rewrite their failures or their original evidence.
First source5cf9cefc native run46543563280/reconciliation retains26 PASS/6 FAIL: the fixture incorrectly
assumed notification_cursor IPC also ingested feed. The pinned worker ingests on its60-second periodic
loop. Corrected fixture waits bounded75s for actual cursor0 before creating the pending publication;
no worker interval, admission deadline or application code is changed for this correction. Original
artifact15436913873/SHA256bbd797c17f4dbde8eea7593e7b84613196fb4f45da74e18c4b4271ccc6307a14 is retained.
Retry review also requires the intent's actual document to equal the selected history witness, not
merely its history digest, and rejects an existing mismatched volatile file before any store write.
Four tamper tests cover witness/operation/target/file;30 reconciliation tests pass locally. Retry and
diagnostic selection59 PASS (the separately passed history-limit test is deselected); delivery27 PASS.
New pre-stage errors retain a sanitized UNKNOWN in the new operation; diagnostic failure does not
replace the exception. The UID child propagates only a validated structured primary code.

Auto-triggered unchanged publisher run46543563180 is **not PASS**: retained artifact15438340879
(SHA25600a17a7c39ec4aa9ac96d8a8c15e49444b5d52bd4b127b101dff00c044b5efde) has both16/19-second
positive cadence cases, but stalled readers refuse PUBLISHER_CYCLE_IO_DEADLINE near45.002s instead of
the fixture's asserted PUBLISHER_CYCLE_NOT_ADVANCING_DEADLINE. No late PASS occurs. Publisher runtime,
application_readback, native publisher fixtures and workflow have an empty diff from d5c3e4cc; no new
reconciliation path is called by that cadence test. Retain the refusal separately, without retrying
to green or claiming all workflows passed. It is not a new installed acceptance or an explanation of
any earlier historical failure.
The immutable d5c3e4cc package and installed-d5c3e4cc-20261201 target are not modified/replayed.
Original ordinary-boot child reason remains UNKNOWN; subsequent code cannot reconstruct filtered stderr.

### Transition and writer inventory

Native d5eb3441 (run46544157107/artifact15438955981, SHA256
7d2d441be10365fc2381e721bf185dc91f398df4f91879eb98a800bb9b112463) reaches the new UID writer but
refuses before effect. faf00f3d run46545432395/artifact15438229650 (SHA256
f3d1ed4de32631d7984b1c81008d7021d5705d4bba05b0ff6996fffdd1556712) retains the same generic refusal:
30 unit PASS/6 native FAIL, not a component PASS. Exact child cause was not retained in those artifacts.
Bounded child status/hash and a synthetic no-effect UID probe now localize the failure; no exception
arguments or store/feed content are exported. Local faf00f3d focused142 PASS/6 explicit root skips.

`control_ha_initial_reconcile` is a new, explicit writer in the installed initial controller inventory.
It is **not** an observer, collector, replacement worker, authority issuer or dispatcher. Before staging
a selected linked operation it audits witnessed projection/feed history, epoch and accepted floors,
classifies their applied/pending states separately, and binds an immutable intent to plan, boot,
target/source/software/epoch/history and the complete current store readback. No global weakening of
require_applied is made. Collector and controller locks retain registry→projection ordering/fail-fast.

The bounded root controller invokes a target UID/GID child, with an authenticated root-parent process
binding, current boot and source hashes. It holds the OWNER collector drain; the child takes exclusive
target admission/operations locks and the existing Store owner flock. The historical-only fence retains
the exact intent-bound pending-marker names, nodes, modes, sizes and hashes before/after the transaction.
It neither removes nor settles UNKNOWN; ordinary capture Gate.drain still refuses UNSETTLED_OPERATION.
No concurrent UID writer is admitted. A single
FULL-synchronous SQLite transaction compares **all** sealed-record hashes and applies only changed
support-bindings/support-threads plus the exact witnessed undelivered subscription baseline/cursor/jobs.
Every other sealed record, identity/key, mapping and existing terminal floor is unchanged. No key/store
creation, database replacement, network operation or delivery occurs. The exact after-state and untouched
anchors reconcile a lost reply; receipts state HISTORICAL_EFFECTS_RECONCILED/live_authority=false.

Run46547346049/artifact15439358210 (SHA256
b71376451c16f42192af873b08d723502cbc5b227b53136ca45578935ec8cecd) preserves31 PASS/1 FAIL at the
first linked case. The separate no-effect UID probe passed. Sanitized child frame171 in capture_gate.py
establishes its UNSETTLED_OPERATION refusal after stopping the actual guarded fixture worker. This is
new observed evidence, not reconstruction of the installed target's UNKNOWN child stderr. The earlier
use of capture drain was wrong for this non-capture historical writer. Its replacement is a distinct
exclusive fence, with exact pending inventory checked before effects/commit and root readback; existing
capture semantics are unchanged. Added real-process contention, marker-drift and capture-still-denied tests.

Fresh and expired witnesses use the same historical before→after semantics, retaining original sequence,
expiry, event/request identity and TTL. This does not falsely attribute application to the old worker.
Fresh pending bindings may restore the exact witnessed document only while still live; expired ones
are never exposed as a live snapshot. Expiry during reconciliation does not extend credentials. Only
after applied-history readback may collection/rollover proceed. Existing jobs keep their actual terminal
status; new undelivered jobs retain original timestamps and are subject to normal expiry, never dispatch.
An already applied missing feed is not enqueued again. No observation API gains a store-writing branch.

Immutable intents and receipts are per history digest in the **new** operation. Old publications,
accepted_before, COMPLETE, epoch archives and failures remain unchanged. A missing volatile file during
pre-stage linked-plan retry is checked against audited history only after current selection and writer
absence; this is not active acceptance and is not enabled for observers or an already staged writer.
Unexpected SQLite recovery journals still refuse under the existing database-recovery guard; the new
contract does not authorize arbitrary recovery of corrupt/unknown databases.

### Diagnostics and qualification boundary

Safe stderr categories now include INITIAL. A separate bounded single child-reason record distinguishes
an exact child ValueError code from traceback tokens; unknown/malformed/oversized records are not primary
reasons. Raw stderr length/hash, outer status and phase/source/operation bindings remain; secret strings
and raw traceback do not enter public diagnostics. Timer diagnostic export failure cannot replace the
outer failure. Original deadlines and process-group timeout cleanup remain unchanged.

Local focused tests and root/systemd CI are tracked separately in private
`results/boot-reconcile-after3a694d76`. The native fixture uses real workers/UID/hardening and an explicitly
modelled boot-selection/volatile-loss boundary, not a real kernel reboot or full application acceptance.
One successor assembly requires a fresh3036676096-byte gate (including2GiB reserve). No full VM is
selected; its8589934592-byte gate remains separate. No fresh production PASS is claimed in this checkpoint.

## 1 December after29ca263a — installed activation/repeat PASS, ordinary support refusal

### Immutable candidate and executed scope

Package remains `results/timer-observer-after556053d2/relocated-installed-d5c3e4cc` under
`/mnt/data/fc-lab-storage-20261129`, source **d5c3e4cc16db261e00caf81964f39a1a11f83b99**, manifest
**76533d54eb6eaf51c698d476da50b35b64fb61df096c55922e0021b9690ee875**. No rebuild or contents-receipt
rewrite. Reused native36d2816e/run46468434856 (174 PASS/0 skip), exact-source phase046472501280,
Linux46472501457/readiness46472501195 and previously verified equivalence/artifacts; no CI reruns.
The trusted reader outside checkout checks the actual unchanged package again before delivery.

One new target `operations/installed-d5c3e4cc-20261201` uses clean Ubuntu26.04.1 amd64/Python3.14.4,
restricted-egress QEMU, immutable read-only backing and5GiB reserved overlay. Clean prestate has no
installed FC source/runtime/Python payload, common Docker/containerd stores or host filesystem shares.
Only package, declared base OS and separately prepared synthetic existing inputs are delivered.
Input contract uses notification_progress.jobs=1. Installer does not create business keys or data.
Service UID/GID import/read/control probes and ordinary systemd hardening are exercised by real apply.

| Stage | Actual outcome |
| --- | --- |
| Trusted host/guest verify and existing-input preflight | PASS |
| Apply / preboot apply repeat | STAGED / ALREADY_STAGED, no activation by apply |
| Activation coordinator | images/postgres/support/console/publisher/normal COMPLETE |
| Full independent installed reader | PASS, no fixture adapters |
| Postboot installer repeat | PASS, actual independent reader; no repeated effects |
| Next ordinary reboot | New boot/runtime; images/postgres COMPLETE, support apply exits1 |
| Second independent application reader | NOT RUN: predecessor stage refused |

Activation boot `c81b690b-64ad-48ca-b492-58c4fa06ff69`, support operation
`bfebcafff61ae741560880bbd4418e51`. Request→full independent-reader return including its final
observation export: **255.294862s**; external reader **11.566771s**. Guest uptime sampled immediately
after return251.36s, with0.265239s host delay: boot→acceptance approximately251.1–251.4s, not an exact
cross-clock timestamp. Postboot repeat **30.822628s** includes installer contents verification and its
embedded reader; do not label it bare reader duration. Original170/150/55 and45/15/10/55/60 unchanged.

The accepted activation independently verifies exact three containers/images, two bridges/loopback
mapping, PostgreSQL/native readbacks, support authority/mailbox/IPC, login/pages/logout, publisher
tmpfs progression, source-bound nonempty feed and real automatic collector completions/timers.
Eight original COMPLETE records, installed-automatic-cycles proof and six publisher admission ledger
records (one create/connect/start plus responses) remain byte-identical through same-boot repeat.
Container IDs/StartedAt/restarts0 and support process/authority/ticket/request hashes are unchanged.
Cursor1 and the same one durable job survive; no recipient delivery is qualified.

### Ordinary-boot refusal and read-only diagnosis

Ordinary boot `319573d3-20c3-4b44-8acf-01c8fe47291d` creates a new linked support plan
`cfdd31b056d093b34cb8d88e8df5c78c`. Support **apply** exits1; outer reason APPLICATION_CALLBACK_EXIT_1.
The callback receipt retains stderr_bytes2706 and SHA256
`ee1b5cbf547d5cef4a3ba231e749ae77903e710cd72724685e71c0e72e9d48cf`, but safe_diagnostic only retains
PUBLISHER/APPLICATION/LAB tokens, leaving stderr empty. The exact original child exception is **not
recovered**.70.601224s to refusal/export is not a successful recovery interval.

Bounded read-only inspection (no collect/refresh/start/run) demonstrates:
- original inputs, target mappings and software pass `_validate_inputs`; inherited inputs equal prior;
-22 publication records remain; store sequence1796080633807 equals the latest publication's exact
  accepted_before, while last published sequence is1796080655005;
-volatile snapshot/feed are absent after boot; linked plan exists, but no support stage/start intent;
-semantic require_applied=False passes the existing witnessed-pending contract; require_applied=True
  reproduces INITIAL_PROJECTION_UNWITNESSED_CHANGE; registry JSON hashes remain unchanged.

This establishes an actionable pending-publication boot boundary, not retrospective recovery of the
filtered stderr. `start_admission` collects when the volatile snapshot is absent, while `_publish`
requires the previous publication already applied. Do not fabricate its application or extend expiry.
**Next fix:** explicit bounded reconciliation of the inherited witnessed pending publication before
fresh collection, preserving expiry/history/floors/pins and no duplicate writer/job; qualify both fresh
and expired evidence. Retain safe INITIAL diagnostic categories as a related observability correction.
Do not repair/reopen this operation or create a second VM automatically.

Read-only final preservation verifies all eight activation COMPLETE hashes within ten cumulative
records (only new images/PG), original key/public identity/three encrypted business anchors, thread
pins, cursor1 and the same undelivered job. Existing PostgreSQL readback still passes. No new support
authority/admission or full next-boot application acceptance is claimed. No retroactive failed.json.

### Auxiliary audit limitations and retained failures

Old private preservation helper initially raises TypeError for a missing bounded() reason before its
lock context. A separately saved corrected helper then directly requires active projection application
without the real ready()/IPC refresh sequence and refuses INITIAL_PROJECTION_UNWITNESSED_CHANGE.
That exact historical pair was not captured; its refusal remains evidence, not converted to PASS.
Preservation audit is explicitly narrowed to the existing witnessed/pending/history/floor contract,
not used as active acceptance. All formal active checks still run the unchanged package reader.
Another old offline comparison looks for authority.json in the registry rather than the control path;
it is corrected using already saved actual reader authority/process/ticket/request bindings, without
rerunning an application reader. Original helper versions/outputs and correction records remain private.
No package guard is weakened, no failed application reader is retried and no operation is reopened.

### Preservation and result binding

Own VM is normally powered off; leaf7750521f, EOF2534146048, allocation5368791040, qemu check0 errors,
clean backing unchanged.69 storage samples observe minimum host4022308864/guest19305771008;
sampling is not continuous peak. See [storage accounting](2026-11-29-build-storage.md#single-new-target-allocation-preservation-and-final-indexed-space).
Fresh production before/after177/3healthy/174inactive, IDs/config/mappings/StartedAt/restarts,
authenticated support IPC and read-only panel login-form availability all match. This is not a new
full production login/application qualification. Main remains da94566a and untouched.

Separate private record: `results/installed-after29ca263a/installation-attempt-readback.json`, SHA256
**97b2157f4bd8a0d27b336e0b7a1892e01bb22586e7328598ea8f16f3948ebf4b**.
Result **ACTIVATION_REPEAT_PASS_ORDINARY_SUPPORT_REFUSED**, full_installation_qualified=false.
No full installation acceptance record is issued; historical contents installation_qualified=false
remains unchanged. Final indexed root3412529152/LinuxData4020842496 free; next8589934592 gate
deficit4569092096. Full installed ordinary boot, HA-02, production transfer, fleet kit/custody,
source-host-free business restore and onboarding remain separate/open.

### Storage prerequisite (completed before the attempt)

The three exact owner-selected historical packages move to private root storage with unchanged
manifests, independent contents/dependency verification and complete metadata/byte comparison.
See the [storage record](2026-11-29-build-storage.md#1-december-after29ca263a--three-explicit-software-relocations).
The current d5c3e4cc package/manifest76533d54 remains at its original LinuxData path and is not rebuilt.
Relocation readback9394106368 available passes8589934592 by804171776; fresh pre-allocation9393266688
passes by803332096. Existing source/native/CI acceptance is reused, not rerun; historical contents
receipts stay immutable. Installed results and the ordinary-boot boundary are recorded above.
Fresh limited production baseline passes177/3healthy/174inactive with unchanged IDs/config/mappings/
StartedAt/restarts, authenticated support IPC and read-only login-form availability.

## 30 November after556053d2 — coherent timer/service component and successor contents PASS

### Final source, native and CI bindings

Component runtime source **3b1d17070a6afa866c1bf8a4216d1380e79fbe66** is unchanged in native-qualified
test successor **36d2816e87149c2e306fe34381e120778ce49c76** and package/test successor
**d5c3e4cc16db261e00caf81964f39a1a11f83b99**. The latter only scopes a virtual-clock test fixture;
git comparison of control/scripts, all initial-support tests and their workflow is empty against36d2816e.
No already-successful unchanged native workflow was rerun.205 focused tests PASS locally with10
explicit root/systemd-only skips; delivery/control permission regressions include umask0077.

| Qualification | Source | Run / attempt | Result |
| --- | --- | --- | --- |
|Initial support + timer kernel + exact application routes|36d2816e|46468434856 /1|174 PASS,0 skip;35 root/systemd|
|phase0, including required fixture contexts and failover|d5c3e4cc|46472501280 /1|SUCCESS|
|Linux control preview|d5c3e4cc|46472501457 /1|SUCCESS|
|Readiness contract|d5c3e4cc|46472501195 /1|SUCCESS|

Native artifacts are independently downloaded, hashed and parsed, including XML with unique testcase
identities and exact source/suite receipts: core15401778772 (133 PASS), timer-kernel15402476433 (37 PASS),
timer-application15401459207 (4 PASS). Corresponding archive SHA256 values:
`59a1939eb8d54dc58e789e4ab2963df00114af9082ef1e1edaa96abae629a4fc`,
`e53e8b12e45f02dd3f72b98acca2d643c470e4876c7176593271fa3ca44e366a`,
`32d232a47d663bd6d319221ba7c745da7ee754e61f7b9f6f7f4751434a5f74c7`.
Linux full-suite artifact15405745715, SHA256fa3ca0b3d8be858bfdb96539d489046657a3e025c2a47c82244f5b4da07d620b,
independently reports exact source, coverage_pass=true and no failed/error IDs. Private evidence root:
`/mnt/data/fc-lab-storage-20261129/results/timer-observer-after556053d2`.

### Managed observation results and scope

Both real Driver.normal and application_installed_readback.observe paths PASS after an actual
timer-triggered collector blocks at an explicit socket barrier, then finishes. Their later support
readback also encounters a different actual automatic publication holding projection flock. All
observed deadlines match the original caller; neither timers nor callbacks are restarted to get PASS.
Service UID/GID, strict filesystem hardening, NoNewPrivileges and25s oneshot timeout are checked.
Normal Transition.step COMPLETE, support COMPLETE, installed-automatic-cycles.json, existing business
proof and worker identity/restart count remain unchanged on repeat; cursor1/job1 remains unique.
Projection/feed observations and rollback floors are still permitted service-side acceptance effects.

| Controlled case | Observed result |
| --- | --- |
|Running collector with old success fields|Pending until actual completion, not early PASS|
|New invocation between reads|Torn bracket rejected; coherent new invocation read independently|
|Two overlapping automatic collectors|Successes latched independently; no simultaneous idle requirement|
|Unending/torn/no-new-run observation|Original deadline refusal, no late PASS or renewed budget|
|Nonzero exit, signal, actual25s timeout after success|Specific terminal/exit refusal retained|
|Disabled/masked/missing/bad source/link/boot/missing property|Concrete refusal, no retry masking|
|Normal repeat and combined timer/projection contention|Stable COMPLETE, same process, cursor1/job1|
|Diagnostic export after exhaustion|Bounded safe vector note preserves primary error|

Native qualification uses isolated Ubuntu24.04 systemd runners, not the laptop's production services.
Docker/PG/web in the exact-route fixture are declared adapters; this is not Ubuntu26.04 clean-target
installation acceptance. The previous f5720e5b target, failed.json, six COMPLETEs, anchors, disk and
5368721408-byte allocation are untouched. Its original timer/service vector was not recorded; no
controlled reproduction identifies that historical vector or holder.

### One successor directory package

Path: `/mnt/data/fc-lab-storage-20261129/results/timer-observer-after556053d2/relocated-installed-d5c3e4cc`.
Manifest SHA256: **76533d54eb6eaf51c698d476da50b35b64fb61df096c55922e0021b9690ee875**.
2795 regular files,601611747 regular bytes including manifest;609189888 allocated bytes including
directories. One assembly only, followed by a same-filesystem rename; no second full staging tree.
Both relocated reader and independently git-pinned reader run from `/tmp` outside checkout and verify
contents, identities, source, native/Python/OCI dependencies, links and modes. Both retain
**installation_qualified=false**. Assembly explicitly uses delivery umask0022; unchanged installer
delivery/control tests also qualify restrictive umask0077. No permissions of historical targets change.

Only components/initial.tar differs from the previous package's member table. A separate streamed git
archive of d5c3e4cc matches its bytes, SHA256
6649e88cb17ec6382819de91580e71e0aa56ddfc18b02b4b727e4d18ec312b33. Existing three exact FC image closures,
Python3.14.4/runtime dependencies, accepted dd50f537 application archive and support archive621009b8
remain pinned. INSTALL.txt supplies verify/preflight/apply commands and the explicit existing-input,
Ubuntu26.04.1 amd64 contract; apply arms a later authorized boot, not installation acceptance here.
The old f5720e5b package/manifest and historical contents/acceptance records remain unchanged.

Small assembly gate:8183873536 available >=3036676096 required (805306368 package ceiling,
2147483648 reserve,83886080 ancillary). Existing materials read in place.189 samples at nominal0.25s
observe root minimum5134401536 /LinuxData7574241280 during46.852s assembly+verification. This is sampling,
not continuous peak measurement. Indexed afterward: root5138300928 /LinuxData7574208512, inode
availability8710056 /19025067. Next8589934592 installation gate has **1015726080-byte deficit**;
root capacity is not added to LinuxData, and its2GiB reserve remains. No new allocation/VM/cleanup follows.

Cold archives are permanently located at `/home/joker/.local/share/fc-historical-leaves-20261130`
by same-root-filesystem rename. Original sealed records/hashes survive with a new durable locator;
see build-storage report. This is not independent custody. Production/main/public B were not changed;
no fresh177/3healthy/174 production certification is claimed. Installed activation, postboot repeat,
ordinary reboot, full HA-02 and onboarding remain open. NEXT is the exact capacity gap then a separately
selected fresh installed scenario, not another run of this failed operation.

### Retained first results and corrections

36d2816e native run46468434856 is SUCCESS/attempt1:174 PASS,0 skip,35 root/systemd cases.
All three artifacts are independently read and bound to source; both exact routes preserve COMPLETE,
automatic proof, cursor1/job1 and one deadline through timer observation plus actual projection wait.
Linux46468434821 instead preserves one refusal in test_stalled_or_after_application_deadline[None]:
virtual clock47673 rather than55. Its fixture patched the singleton time module for the whole process.
A controlled unrelated thread reproduces advancement55→47673; this proves the interference class,
not the identity of the historical thread. The test-only fix supplies module-local clock objects and
explicitly verifies unrelated-thread isolation.61 focused tests pass with10 root-only skips; runtime
is unchanged. No retry-to-green or runtime deadline increase is used. The final applicable CI and
single-package results above supersede the pending state, not the original failure outcome.

The installed normal callback and independent reader share `application_timers.TimerObservation`.
It brackets service/timer/service/timer reads and accepts a completed invocation only with unchanged
vectors, pinned loaded unit files/no drop-ins/no pending reload, expected enabled timer/service link,
oneshot identity, nonempty invocation, start/exit timestamps, zero live/control PID, successful exit
and a trigger newer than the original progress floor. A running/activating pair or a torn bracket is
pending, never early success based on a previous Result field. A new invocation after a proved success
does not erase that success; each pair is latched separately. Every subsequent sampled terminal failure
still refuses. This is bounded bracket consistency, not atomic D-Bus or continuous monitoring; it cannot
prove that an unsampled intermediate failure never occurred. The installed source permits enable/start
of timers only during apply, not manual collector starts from observe.

Actual host systemd readback shows formatted LastTriggerUSecMonotonic (for example days/minutes/seconds),
and InactiveExitTimestampMonotonic can follow ExecMainStartTimestampMonotonic. Both are handled explicitly;
the two timestamps are not incorrectly required to have the reverse order. CI native systemd validation
now passes for this component. No target OS installation is asserted from a host/CI component test.

Normal retains170s and its automatic-progress loop is capped by min(callback deadline,now+150s).
The parent sends its original absolute callback deadline to the child; systemctl has at most10s and
remaining time. Independent observation retains55s with existing45/15/10/55/60 publisher/SSH bounds.
Normal uses explicit ProjectionObservation for downstream support, after other dependencies. Mutation
controllers/collector serialization stay fail-fast. Floors and observation receipts remain allowed
service writes; no observer business mutation, publication, start/create/restart or duplicate job.
Dynamic timer vectors/proofs are in bounded separate observation records, not the stable normal result
or immutable installed-automatic-cycles.json. Exhaustion export can only use remaining time; a bounded
exception note retains vectors if export cannot finish. Primary refusal is never replaced by cleanup.

Focused first refusal was fixture permissions under local group-write umask, not an observer bypass:
test pinned files now explicitly use0644. Existing callback tests expecting exactly1s were adapted to
assert the smaller original remaining budget while retaining the same TimeoutExpired instance. Original
logs are preserved privately. Real automatic collector and exact normal/independent route qualification,
applicable CI and one successor package are now complete. No complete installation is claimed.

Qualification also includes an isolated kernel/systemd timer fixture with the real service UID,
oneshot25s timeout and unchanged1/6/20/1 cadence. Socket barriers force invocation changes between
reads, overlapping collectors, nonzero/signal/timeout after a successful invocation and disabled timer
refusal. The installed route fixtures use actual restricted-SSH collectors/support worker, while only
unrelated Docker/PG/web boundaries are substituted. Both routes combine timer transition and a second
automatic projection-lock contention in the original deadline. Exhaustion through both exact routes
is checked separately. Callback diagnostics retain a whitelisted bounded vector note if an exhausted
child cannot export a record; private paths/unknown fields are removed. These additions received new
source-bound CI, not a rerun of the old f5720e5b workflows.

First native run46462793084 on da516c0d is **163 PASS/0 skip**, artifact15400243361
SHA2569008d6fac0c0619ece69425984f7e68f3b8403994726f2a903b3983324cf284e. Both actual installed
observation routes pass a real automatic collector transition followed by another automatic projection
contention, with one unchanged deadline. Native nonzero-after-success and0.3s exhaustion refuse as
intended. This job finished near its15min ceiling (per-case fixture setup/teardown is substantial),
so the expanded matrix is partitioned into core, timer-kernel and timer-application jobs. Each retains
the existing15min limit; no collector or application timeout is raised. Expanded b2d28f36 run46464148596
was CANCELLED with the explicit annotation "The job has exceeded the maximum execution time of15m0s";
it is not PASS. Partitioned source36d2816e qualifies as above. The normal fixture uses Transition.step for completion
and repeated observe, substituting only unrelated cold-runtime guard inputs. Observation records pin
their operation and immutable original automatic-proof hash; historical completion bytes stay stable.

3b1d1707 kernel artifact15401611054, SHA256e511dc2e49bc534c42b11eea26177b5c5afa7855de12cf39dfbd3ee150cca17f,
preserves36 PASS/1 FAIL. The failing overlap fixture expected the next barrier arrival to be the second
timer, but observed the first unit instead after enabling the second timer. That observation does not
establish the internal systemd scheduling cause. The test-only correction enables both timers once,
collects both explicit unit identities without assuming arrival order, then coordinates completion and
overlap by those channels. No observer guard, timer cadence or application deadline is changed. Exit,
signal, actual25s service timeout, disabled timer and invocation-between-reads kernel cases already pass
in the original artifact; they are not relabelled as failed or as full installed acceptance.


## 30 November aftere06a9282 — archival complete, one installed normal-observation refusal

Two owner-selected historical leaves are now byte-recoverable cold archives on root, not discarded
failure evidence. Original receipts/backings remain; see build-storage report for exact bindings and
restore conditions. LinuxData13565841408/root5192245248 available after archival. Unchanged f5720e5b
package/manifestffdaa4c983506f3ea1e5a73a904a646eac0ba6973f16191dda9f7003613f4a00 passes fresh trusted
contents verification. Four qualified successful CI runs are reused, not rerun; no rebuild/copy.
One fresh clean-target scenario was executed after actual capacity PASS. The previous
INITIAL_CONTROLLER_BUSY attempt, eight COMPLETEs and deployed reservation remain unchanged; disk
307777251ec3c88be46fd9167332cb27f556af5481d3673ea8db5e729a814040 and allocation5368786944 reverify.
There is no successful installation acceptance receipt and no edit to the immutable package.

### New target and actual result

Target `/mnt/data/fc-lab-storage-20261129/operations/installed-f5720e5b-20261130` uses the existing
clean Ubuntu26.04.1 amd64/Python3.14.4 backing, hash7b90593f, with both base QMP nodes read-only,
restrict=on egress isolation,5GiB keep-size reservation, RLIMIT_FSIZE5GiB and RLIMIT_CORE0. The package
is streamed, not duplicated on host or rebuilt. Separate trusted pinned reader verifies its target
contents; no checkout, origin capsule, cached FC image store or network download supplies installation
dependencies. Synthetic inputs are prepared separately, notification_progress.jobs=1, not job_count.
Installed UID/GID1000 read/import/traverse probe passes before arming. Source/Python/control directories
are0755 and support archive0644. No historical target permissions are modified.

| Stage | Actual outcome |
| --- | --- |
|Trusted contents, existing-input preflight|PASS|
|Apply|INSTALLER_STAGED_NOT_APPLICATION_ACCEPTED|
|Preboot repeat|INSTALLER_ALREADY_STAGED; unit remains enabled/inactive|
|Activation phases|images/postgres/support/console/publisher COMPLETE|
|Automatic normal effects|New successful bindings/subscriptions invocations, cursor1/durable job1|
|Normal post-effect observe|REFUSED APPLICATION_TIMER_NOT_NORMAL; no normal/coordinator COMPLETE|
|Full independent application reader|NOT STARTED; existing45/15/10/55/60 bounds unchanged|
|Postboot repeat / ordinary reboot / second reader|NOT RUN after primary refusal|

Boot1759d13d-696a-498a-b8e6-97510b712175, application operation9532fcd3622c1086e8058f7920470700,
support operation24076299bfaca77bdc367d8ccd0ba549. Six COMPLETE records (five phases +initial support)
match byte-for-byte between primary export and independent diagnostic readback. Original encrypted
meta/identity/existing-proof anchors, support public identity and key hashes match preactivation.
Three FC containers are running with restart0. Publisher admission ledger independently shows one
accepted/DONE pair for each create/connect/start with matching request/epoch; publisher READY cycle
evidence exists. This is not independent full application acceptance or repeat/reboot deduplication.
There is one undelivered synthetic job and cursor1; recipient delivery is explicitly untested.

### Primary failure and bounded diagnosis

The retained callback diagnostic identifies **action=observe, phase=normal, exit_status=1**, with
bounded stderr APPLICATION_TIMER_NOT_NORMAL; stderr SHA256
ae4501db2b29288165dbd935a7be077782dafdd2ca46e0114dff46493bde730d. The coordinator creates its actual
failed.json with APPLICATION_CALLBACK_EXIT_1. This is not the old projection-lock refusal, no failed
record is added retrospectively, and no failed operation is resumed/repaired.

normal apply already wrote installed-automatic-cycles.json. Its independently checked automatic
invocations are bindings c93f475afdbc45638403960565c648dc and subscriptions
f31c90be3e4141d295af3afc5a2d8357, both successful and newer than prior0. During the next normal observe,
the journal records subscription activation305.857196s →completion309.456576s after boot, overlapping
the callback refusal306.472450s. The source guard compares each timer to exactly enabled/active/waiting.
**The raw timer state-vector at that original check was not recorded.** A separate bounded25s passive
read-only observation of the unchanged automatic service captures enabled/active/running timer and
activating/start service, invocationdc99c18acf494e98a113ce559f3e8fac. It observes this after16.872222s;
no reader/callback replay, manual collector start, stopped timer or cadence change is used.

The observed class is a timer/service phase boundary: running is a normal state during its automatic
oneshot invocation, while current normal observation requires a momentary waiting state. Minimal NEXT
is a finite coherent timer/service observer across normal callback and independent reader, preserving
existing outer deadlines, source/identity/failed-unit checks, actual automatic-success evidence and
strict mutation/UNKNOWN semantics. Neither blanket retry nor accepting disabled/failed timers is
justified. Source/package are deliberately unchanged in this attempt; component qualification is not
expanded or rerun. No second VM is created.

### Timing, storage and preservation

Fresh LinuxData13565206528 bytes /19028436 inodes passes8589934592 by4975271936. Existing package/base
are counted in used space, not charged twice.5GiB overlay +2GiB reserve +1GiB outside allowance remain
unchanged. Clean guest21701234688 available; staged preactivation20801175552. Planned two runtime
generations3GiB +software/inputs2GiB +guest reserve2GiB fit; only one generation is actually measured.

Refusal detected318.353544s after first activation reboot request;319.483659s includes diagnostic
export. **Neither is a successful recovery interval.** No full independent reader ran, so no reader
duration or post-export successful acceptance interval is fabricated. For future success, use the
external process duration including its observation export, not the embedded pre-export elapsed field.

49 nominal15s samples observe minimum LinuxData8195010560, guest20053123072, maximum allocated
5368721408 and sampled EOF1779892224. Generation1545379840 allocated bytes. Sampling is not continuous
peak measurement and does not prove two-boot growth. No storage stop/ENOSPC/EFBIG; both reserves remain.
After normal poweroff final EOF1780023296, allocation5368721408; read-only QCOW/chain check and base
rehash pass. New disk SHA256 **958f8353939b3f79d110726fc1416dfb87d32010b68291d8768502318c30e52a**.
Shutdown-indexed root5178200064 bytes /8709926 free inodes; LinuxData8195002368 /19028370. The next
same8589934592-byte gate is394932224 short; no extra cleanup/archive/reservation reduction is performed.

Private evidence root: `/mnt/data/fc-lab-storage-20261129/results/cold-archive-install-aftere06a9282`.
Separate installation-attempt-readback.json SHA256
**686ba80943b716fca066081535a8e61c12e1696b957962a5f9260d49e94e454d** reconciles package/source/CI,
primary failure, six completions, anchors, publisher ledger, automatic cycles, cold archives and stopped
disk. Raw synthetic configuration/evidence stays private, not Git. Archived original receipts and the
two complete compressed leaf streams remain; the cold archive is not an autonomous chain/backup.

Before/after bounded production observations retain177 exact objects /3healthy FC /174inactive,
IDs/config/mappings/StartedAt/restarts unchanged. Native IPC succeeds; read-only panel login GET200
returns its form. No production login submission/message, service restart, Docker mutation, safe/key/
public-B/main change. Four prior f5720e5b SUCCESS/attempt1 CI bindings remain the qualified basis;
documentation-only changes do not trigger unchanged application suites. Installed activation acceptance,
postboot repeat, ordinary reboot, HA-02 and onboarding remain open in their distinct scopes.

## 30 November explicit projection observer correction — component and package qualified

After45995e76, the installed independent reader explicitly passes one ProjectionObservation with its
original monotonic55s deadline through Driver.support_observe, both System.observe validations, the
feed-check and final support readback. Five lock sites opt in; ordinary controllers/collectors and
serialized retain immediate INITIAL_CONTROLLER_BUSY. Waiting retries only kernel EAGAIN/EWOULDBLOCK;
owner/type/symlink/I/O/changed-lock failures keep their own causes. FD/path/parent identity is checked
through acquisition and release. Nested bounded contexts preserve the earlier SIGALRM. Late success
is refused. Separate bounded diagnostic records include stage, original deadline/remaining time,
lock dev/inode, contention and outcome; no guessed historical holder or secret contents.
Diagnostic export is also bounded by the same deadline; on primary failure its bounded event notes
survive an export refusal without exposing the export exception's private contents or masking the
primary exception. A successful observation cannot return PASS after a slow export consumes its budget.

After acquiring the exclusive lock, epoch/checkpoint, projection/feed files and SQLite state are read
again. Final support readback rechecks selection, boot/process/authority/mailbox, plan/request, and
the application reader finally rechecks source/mapping/coordinator selection. No projection→registry
lock acquisition is introduced. Permitted projection observations, feed-observations and feed-floor
writes remain; no business mutation, publication, job creation or lifecycle effect is added.

Local managed fork/flock tests exercise five real acquisitions through the actual installed reader,
Driver, System.observe, ApplicationSystem.validate and ApplicationSource.locked; unrelated Docker,
OS/IPC probes are fixture substitutes. Semantic projection/feed validation uses real encrypted store
and accepted worker classes. This is explicitly not installed application acceptance. A separate
root/systemd test uses a timer-triggered actual restricted-SSH collector and socket barrier before
publication, real guarded support UID and service hardening. Exact test-successor qualification is
complete below; neither the route substitutes nor the small native fixture are full installed acceptance.

First source1fa7cab0 native run46432246230 retains130 PASS/1 fixture failure, artifact15386070853
SHA2560389902bf56cf01badab7aee8e369fb934939706bd3163c334e70273a5e46ff3. The new case incorrectly
assumed two immediate notification_cursor IPC calls would ingest the periodic subscription feed;
subscription-cursor was absent before the barrier began. The accepted worker ingests feed on its
periodic path. The corrected native case joins the existing proven automatic cursor1/job1 stage,
then synchronizes the next actual bindings collector via a socket barrier; it does not stop/change
timers, alter the worker, or choose a favorable observer phase. The finite35s barrier setup allows
the existing20s timer cadence; it is not an extension of the observer deadline. Exact successor
qualification follows below. Local setup/import refusals and the native artifact remain private.

Sourcee080b4a191ca3dd4032c123cd9a89b18d11e4cd0 has162 local PASS and native run46434030894:
132 PASS/0 skip, including25 root/systemd cases. Independent artifact15386237785, SHA256
1ec51cf4cb88c8e7cf9e660c9846d4dced6edab4195ed8ae10563aaf73c5c397, proves actual automatic collector
contention, fresh publication, stable process/COMPLETE, one durable job and fail-fast mutation.
The first wait lasts0.267249s including validation, with15s shared native observation budget;
the installed application contract remains55s, not changed to15s.

Broad Linux run46434030822 nevertheless fails one new fixture assertion: forked observer exits0 on
SIGTERM rather than -15. Artifact15387731277 SHA256
a7678542fe085af53738c6d9530eba5f4b024ad14fafe903a48b3de9a0bbd05b preserves10254 PASS/1 FAIL in the
standard context; root/snapshot/native contexts return0. The same failure is reproduced explicitly
by installing an exit0 SIGTERM parent handler before this test. This establishes the test's inherited
signal-disposition defect, not which earlier full-suite call installed that historical handler.
The synthetic observer child now explicitly installs SIG_DFL before its ready handshake, with both
default and exit0 parent variants. Parent disposition is restored; production code is unchanged.
Exact test-successor CI below passes after this concrete fixture correction, not an unchanged rerun.
Phase0 run46434030802 retains the same single new-test failure; artifact15389475124 SHA256
4fb7dc1aefcbd0c0ce403a95e53020683c7088a583264dc1ca90b072194dce56. No failure is relabelled PASS.

### Exact source, managed cases and CI

Component **e080b4a191ca3dd4032c123cd9a89b18d11e4cd0**; test-only successor/package source
**f5720e5b2a0b08a83d69773c493ce6f13b27aa15**. Six touched runtime modules are byte-identical between
them. Global serialized, application_boot, publisher_resume, publisher_cycle and publisher_deadline
remain byte-identical to45995e76. The29 observer cases are included in the180 local focused passes
(159 main selection +21 installed arm/readback), not an additional disjoint count.

| Controlled boundary | Result and proof boundary |
| --- | --- |
| Finite real process/flock hold |Explicit pipe handshake after actual contention; fresh coherent publication accepted|
| Exhausted original deadline |Busy lock, fifth acquisition, body and export overrun refuse; no late PASS or reset; FD released|
| Entire installed route |Two initial support validates, feed-check, two final support validates share one deadline; unrelated Docker/IPC probes mocked only in this route fixture|
| Changes while waiting |Fresh projection/feed/epoch accepted; selected operation, boot/process/authority/source/request/lock identity changes refuse specifically|
| Holder/observer termination |Partial holder write refuses despite kernel unlock; terminated observer releases lock for both default and exit0 inherited handlers|
| Mutation protection |Actual competing prepare and serialized remain immediate INITIAL_CONTROLLER_BUSY, without effects|
| History and business state |COMPLETE/inputs/non-projection anchors remain; one durable job, no restart, permitted observations/feed-floor checked separately|

Native run46438589119: **133 PASS/0 skip,25 root/systemd cases**,251.583s. Artifact15388742469
SHA256 **0c0ade2aacb2fc28778b029c58d6aec4df2d190518a05833d3759cb7c0ab73a7** independently checked.
The automatic collector invocation0aec5e3a09b544a6b701aabb454524db succeeds with ProtectSystem=strict,
NoNewPrivileges=yes and timer still active. The explicit socket barrier confirms it holds registry →
projection before the observer contends. The first acquisition plus validation takes0.258236s; both
observations use one15s native fixture budget. This is not an application recovery budget and does not
replace the installed reader's55s contract. Support runs under the real isolated fc-initial-test UID
with guarded systemd bindings; no timer is stopped or schedule changed to manufacture PASS.

All on exact **f5720e5b**, **SUCCESS/attempt1** (new source after the demonstrated test defect):

| Workflow | Run |
| --- | --- |
| phase0 |46438589425|
| Linux control preview |46438589032|
| readiness wire contract |46438589144|
| Initial support admission |46438589119|

### One relocated successor package

`/mnt/data/fc-lab-storage-20261129/results/observer-lock-after45995e76/relocated-installed-f5720e5b`

Manifest SHA256 **ffdaa4c983506f3ea1e5a73a904a646eac0ba6973f16191dda9f7003613f4a00**.
The2794 manifest-listed regular members total600936781 bytes; manifest582806 bytes brings actual
regular-file bytes to**601519587** (2795 files), allocated**609128448** including directories.
initial.tar SHA256 **ac82b4d7c2af51d4723da257215889ac412778a30a1b61db74c302bc17c3d9d0**.
Only this payload member differs from the prior fc00e612 package; its manifest88125510 remains
unchanged. Applicationdd50f537, support621009b8, all three image closures and prior dependency bytes
remain pinned. New observer and all six route/deadline modules are read back directly from the tar
against exact Git bytes.87 native objects, locked distributions, relative links, modes and image
root/manifest/config/diff-ID closure are verified by the existing independent reader.

The directory is renamed on the same filesystem, not copied again. Separate trusted reader files
are pinned to f5720e5b and executed with -I -B from /tmp, outside checkout. Its final receipt is
`final-trusted-contents.json`; source/mode verification is `package-independent.json`. The actual
source_tree → stage_source path is checked in disposable scratch under umask0077: delivered files
0644 and directories0755. Git tar headers0664 and temporary extraction directory modes are not
mistaken for installed modes. An auxiliary manual probe initially generated five .pyc files by
omitting -B; those exact new probe files were recorded and removed, then exact membership and trusted
verification passed again. No manifest-listed bytes, old package or historical state were changed.
Package retains **installation_qualified=false**. INSTALL.txt commands remain the existing supported
entrypoints; they were not used to apply/boot a target in this task.

### Measured storage and remaining boundary

LinuxData ext4/UUID555f6113-dfe5-4df8-9ce4-7ea92be8c1b3 is checked before allocation.

| Stage | Available bytes / bound |
| --- | --- |
| Small-fixture start |3532791808 available;64MiB working allowance +2147483648 reserve PASS|
| Before single assembly |3440406528 available /3036676096 required =805306368 package ceiling +2147483648 reserve +83886080 ancillary|
| End assembly/independent verification |2830843904 available;120 samples at0.25s, minimum2830835712|
| Additional delivered-source mode probe |10424320 temporary allocated bytes; sampled available2820280320, inside ancillary allowance|
| Final indexed LinuxData |2830680064 available;19028492 free inodes|
| Final indexed root filesystem |6593429504 available;8709758 free inodes; not added to LinuxData|
| Separate next full-installation gate |8589934592 required;5759254528 deficit on LinuxData|

The preparation reserve remains intact. Assembly plus relocated independent checks takes29.54s;
sampling is not a continuous or exclusive peak measurement. Package/root usage includes concurrent
host activity; whole-filesystem differences are not attributed solely to this task. One package is
built; total new private evidence tree is612913152 allocated bytes at the final indexed readback.
There is no new guest, guest peak, installed acceptance or successful application recovery interval.
No production API/IPC/panel requalification or mutation was performed in this source/native task;
177/3healthy/174inactive remains the last prior verified baseline, not a newly sampled claim.
Production/common Docker/services/keys/main and the old refused target remain untouched.

**Single next gate:** fresh capacity PASS followed by a new-target installed activation, independent
application acceptance, safe repeat and actual ordinary reboot/second acceptance. Old failed targets
must not be replayed. No cleanup or new VM is selected by this checkpoint. HA-02, onboarding,
production ownership transfer, fleet kit/custody and source-host-free restore remain separate.

Small-fixture storage check: LinuxData UUID/ext4 confirmed,3532791808 free bytes;64MiB working allowance
+2147483648 preparation reserve passes. No VM allocation, host sudo mutation, cleanup, old package
change or old refused operation repair. The original failure/eight COMPLETE records/reservation/
backing remain history. The separately measured package capacity gate passes as recorded above;
full installation does not fit and is outside this task. Evidence root:
`/mnt/data/fc-lab-storage-20261129/results/observer-lock-after45995e76`.

## 30 November clean fc00e612 installation: independent observation refusal

Continuation after65fb852a uses exactly one new clean target; no cleanup, package rebuild, source
change, repeated CI, or second VM attempt. **Installed activation acceptance: REFUSED,
INITIAL_CONTROLLER_BUSY.** Preparation and coordinator completion are separately successful;
postboot repeat and ordinary reboot are NOT RUN after this independent acceptance refusal.

### Exact software and completed CI

Package remains
`/mnt/data/fc-lab-storage-20261129/results/installed-afterda9d4f54/relocated-installed-fc00e612-public`.
Manifest SHA256 **88125510540925de397b564061d1a6839f07518b9d3800b64e431f7cde798f2a**;
component source **fc00e612054254d69bfa57a17f07b53bf76135e1**;
test-only successor **b4da7888c3628c67448bdbe3642a6bbe1821c397**.
601427427 regular bytes /609021952 allocated bytes; no additional full host package copy.
The already established557-member component equivalence is reused, not reopened. Retained native
artifact15373447801 is rehashed as4d977b82e68c58b2536828b914d29dfcb20376a02744df7a17a7aefa2994ca37.

Fresh GitHub readback confirms all on b4da7888, **SUCCESS, attempt1**:

| Workflow | Run |
| --- | --- |
| phase0 |46407997928|
| Linux control preview |46407997994|
| readiness |46407997975|
| Initial support admission |46407997996|

Both historical HA-native refusals remain separate open HA-02 results in their already established
non-applicable legacy handoff scope. Neither is relabelled PASS or retried. Source and all package bytes
are unchanged, so this reporting checkpoint does not trigger application CI. The immutable contents
receipt retains installation_qualified=false; no installation acceptance receipt is fabricated.

### New target, inputs and installed effects

Private attempt root:
`/mnt/data/fc-lab-storage-20261129/operations/installed-fc00e612-20261130`.
Clean Ubuntu26.04.1 amd64/Python3.14.4/cgroup2 prestate has no old installed FC payload, source,
`/opt/basic-python`, Docker socket or FC image store. QEMU network uses restrict=on with only the
declared loopback SSH forward; checkout/origin capsules are not guest installation dependencies.
Package is streamed to the guest; trusted reader bytes are checked before execution. Host and guest
contents verification pass. Synthetic data preparation is separate from installer; isolated existing
PG17/store/key/public/mailbox/gates/aliases/credentials use notification_progress.jobs=1.
No production identity or real recipient is used.

TargetUID/GID1000 service_read_probe passes interpreter/import/source/support/control access through
parents. The new fixture's own control directory is0755; delivered source/Python directories0755 and
archive0644 are checked. No historic or foreign directory permissions are changed.

| Stage | Observed result |
| --- | --- |
| Trusted verify and existing-input preflight |PASS|
| Apply |INSTALLER_STAGED_NOT_APPLICATION_ACCEPTED|
| Preboot apply repeat |INSTALLER_ALREADY_STAGED; no activation claimed|
| Pre-activation unit |Enabled, inactive|
| Activation coordinator |All six phases complete: images/postgres/support/console/publisher/normal|
| Automatic cycles |New successful bindings/subscription invocations; normal-cycle receipt independently reconciled|
| Independent application reader |REFUSED: INITIAL_CONTROLLER_BUSY|
| Postboot repeat / next ordinary reboot |NOT RUN; no reader-to-green retry|

Activation boot5daa085b-48ee-4ae9-b07b-8c124f6196d3, application operation
a9a1b48773e6185e750dc7471b3e8e43, initial support operation6ea929ec25ff20405b0c4e431f7bacc1.
Normal receipt records automatic bindings invocationf383ffa4d1d44edcb5444763ff43dc4d and
subscriptions43ff6a51195347b09c7f11d6769b0d19; these differ from prior sampled invocations and complete
successfully. Three FC components are running with restart count0. Separate authenticated read-only
store observation finds cursor position1 and one durable job. Original identity/key and encrypted
meta/identity/existing-proof record hashes remain intact. Eight COMPLETE records (six phases,
coordinator, support) match byte-for-byte between the initial failure export and later diagnosis.
This does not establish repeat/reboot deduplication, recipient delivery, full page/logout checks or
complete independent application acceptance; those later gates were not reached.

### Primary refusal and precise diagnostic limit

The only independent reader exits1 after **6.563779247982893s**, with
`ValueError: INITIAL_CONTROLLER_BUSY`. The captured call chain is
`application_installed_readback.observe → Driver.support_observe → System.observe →
ApplicationSystem.validate → ApplicationSource.locked → serialized`.
The last function requests exclusive nonblocking `flock(LOCK_EX|LOCK_NB)` on the shared projection
controller.lock; contention becomes an immediate refusal instead of a bounded read-only observation.
Publisher progression and preceding container/PG/native checks had completed in this invocation;
the support boundary prevents the remaining independent application checks from completing.

Journal timing places this reader across a real automatic subscription invocation. Later read-only
`/proc/locks` observation finds the same projection/registry locks held during subscription activity.
**The exact lock holder at the original failing syscall was not sampled.** This is evidence of the
contention class, not proof of that historical PID, a deadlock, or a flaky test. No sleep/timing retry,
timeout increase, lock bypass, second controller or retroactive failed.json is introduced. Coordinator
success remains its original result; separate host refusal receipts record application non-acceptance.

Minimal next correction: explicit bounded read-only lock acquisition/reconciliation using the
remaining absolute55s application deadline, preserving coherent fresh snapshots and process/identity
checks. Keep global mutation/controller serialization strict; do not change Transition.step/UNKNOWN
or45/15/10/55/60 bounds. Qualify real collector contention and deadline exhaustion deterministically
before another new-target installed attempt. This correction is not implemented in this attempt.

### Capacity, shutdown and preservation

Fresh mount guard confirms ext4 LinuxData UUID555f6113-dfe5-4df8-9ce4-7ea92be8c1b3. Available
**8905170944** bytes /19032121 free inodes versus **8589934592** required passes by315236352 bytes.
The gate includes5GiB overlay,2GiB preparation reserve and1GiB outside allowance exactly once;
existing package/backing are not charged again. No competing large build or VM is observed.
Fresh guest free21701234688 bytes passes the planned3GiB two-generation growth +2GiB delivered
software/inputs +2GiB guest reserve calculation. Actual second-generation growth is not measured.

One24GiB-virtual dependent overlay gets full5GiB keep-size reservation, RLIMIT_FSIZE5GiB,
RLIMIT_CORE=0 and storage error stop. Both clean backing QMP nodes are read-only. After primary refusal
and evidence export the guest powers off normally; process absence is verified. Read-only qcow2 check
reports zero errors; absolute backing chain resolves unchanged. No old failed/accepted VM is modified.

| Metric | Observed value / limit |
| --- | --- |
| Independent reader duration to refusal |6.563779247982893s; not successful recovery|
| Attempt through failure/evidence export |334.7572985130246s; not application recovery budget|
| Successful activation / ordinary-boot intervals |Not established / not run|
| Storage samples |49, nominal15s spacing; SSH latency adds time; not continuous peak|
| Maximum sampled / final overlay allocation |5368786944 bytes|
| Final overlay apparent EOF |1776549888 bytes; reservation beyond EOF is retained|
| Minimum sampled host / guest available |3534954496 /20053250048 bytes|
| Only observed runtime generation |1545388032 allocated bytes|
| Shutdown-final host available / free inodes |3534938112 bytes /19032056|
| Deficit for another unchanged8GiB gate |5054996480 bytes; fresh preflight required|

Both2GiB reserves survive observed samples; no storage stop/ENOSPC/EFBIG. These numbers are not a
two-boot peak acceptance. New disk SHA256
**307777251ec3c88be46fd9167332cb27f556af5481d3673ea8db5e729a814040**;
clean backing `/home/joker/.cache/fc-cold-vm-20261128/base.img` rehashes to
**7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9**.
No successful new accepted reference exists, so the conditional retirement plan is not activated;
all protected VM/AVD/failure states remain. No additional cleanup is selected.

### Private evidence and unchanged production

Private evidence root:
`/mnt/data/fc-lab-storage-20261129/results/installed-after65fb852a`.
`attempt-final.json` SHA256c06c63306cdccb1e249a303f5ead94172373624729445fb621211b08898b7cdd;
independent `evidence-index.json` SHA256
**7a3037b06f2fa1c17e54ca51469d821f06d6038685c4852a960ea307190610de**.
Separate readback reconciles87 indexed files, completed CI/source/package bindings, primary stderr,
eight immutable completions, automatic cycles, preservation records and before/after production.
Secrets/raw configuration stay private; repository changes are sanitized documentation only.

Normal local sudo performs only bounded read-only production observations, then exits. Before/after
both show177 objects /3healthy FC /174inactive, unchanged exact IDs/images/commands/config/mappings/
StartedAt/restart counts. Authenticated native IPC succeeds; read-only panel login GET returns200
with expected form. No login submission/test messages, production restart, common Docker changes,
keys/safe/HA/public B modifications. Main remains unchanged.

Installed full acceptance, safe postboot repeat and ordinary boot remain open. Production ownership
transfer, fleet encrypted kit/custody, source-host-free business restore, full HA-02 and VPS onboarding
retain their separate gates. Final user outcome remains: «Подготовил VPS → указал IP, доступ и роли →
запустил ввод → получил проверенный активный узел».

## 30 November storage-only successor — package unchanged

The owner's expanded laptop audit/cleanup supersedes the prior small-batch/no-further-cleanup scope,
not protected data or installation gates. Six finite batches remove18604 proven disposable files;
actual combined root/LinuxData gain7389036544 bytes. No new VM, install, build or qualification runs.
The selectedfc00e612 manifest below is independently rehashed unchanged; its contents receipt retains
installation_qualified=false. All accepted/failed disks, chains, reservations and historical failures
remain;149 large image identities/EOF/allocation and all71 AVD disk states pass preservation readback.
Latest indexed LinuxData available8907546624 bytes versus8589934592 required leaves317612032 bytes.
Existing package/backing are already stored;5GiB overlay +2GiB reserve +1GiB outside allowance are
counted once. This is an instantaneous storage PASS, not installed acceptance or a measured new guest
peak. Fresh capacity and exact-source CI readback remain prerequisites of the next separate installed
activation/repeat/ordinary-boot task. No unchanged CI rerun was requested merely for this checkpoint.
See [full accounting, cleanup and remaining constraints](2026-11-29-build-storage.md#30-november-full-laptop-audit-and-addressed-cleanup).

## 30 November successor package and stopped-attempt readback

Selected successor software directory:
`/mnt/data/fc-lab-storage-20261129/results/installed-afterda9d4f54/relocated-installed-fc00e612-public`.
Manifest SHA256 **88125510540925de397b564061d1a6839f07518b9d3800b64e431f7cde798f2a**;
component sourcefc00e612054254d69bfa57a17f07b53bf76135e1,2795 regular files,601427427 regular bytes,
609021952 allocated bytes. Relocated and separately source-pinned readers verify contents/dependencies/
image closures outside checkout. Against70e4b8d1, only initial.tar changes; all delivery modes and
runtime/Python/images/support/installer/readers remain identical. Qualification test sourceb4da7888
corrects only the new synthetic test; all557 installed source members independently match the capsule.
Initial native run46407997996 onb4da7888 passes104 cases including25 root/systemd cases, with zero
skips/failures/errors. Independent artifact15373447801 (SHA256
4d977b82e68c58b2536828b914d29dfcb20376a02744df7a17a7aefa2994ca37) confirms restrictive-umask guarded
admission, stable COMPLETE/process/no restarts, and both inaccessible-parent/control preflight refusals.
Readiness46407997975 passes; phase0/Linux remain pending. Contents retain installation_qualified=false.

Earlier local assembly under umask077 is retained as a delivery-mode refusal: declared bytes verify,
but comparison detects328 changed modes and does not select it for installation. The selected second
assembly uses the prior022 build policy inside the0700 private parent; all modes match the previous
candidate. Both manifests/receipts and both609021952-byte allocated directories remain. No second VM.

INSTALL.txt commands apply only to a **new clean isolated target**, never this failed target:

```sh
P=/opt/fc-installed-payload
H=88125510540925de397b564061d1a6839f07518b9d3800b64e431f7cde798f2a
/usr/bin/python3.14 -I -B "$P/reader/fc_software_directory.py" verify --root "$P" --expected-manifest "$H" --out /private/new-contents.json
"$P/rootfs/opt/basic-python/bin/python" -I -B "$P/reader/fc_existing_installer.py" preflight --package "$P" --manifest-sha256 "$H" --configuration /etc/fc-installed/application.json --inputs /etc/fc-installed/inputs.json
"$P/rootfs/opt/basic-python/bin/python" -I -B "$P/reader/fc_existing_installer.py" apply --package "$P" --manifest-sha256 "$H" --configuration /etc/fc-installed/application.json --inputs /etc/fc-installed/inputs.json
```

Existing root-owned control directory must be non-writable by the service and readable/traversable by
its UID/GID through every parent. Installer refuses inadequate supplied permissions, never widens them.
New unexecuted synthetic fixture creates its own control directory0755; old failed fixture stays exact.
Existing PG17/store/key/public/mailbox/gates/aliases/credentials and target bindings remain mandatory.
Scope stays Ubuntu26.04.1 amd64/Python3.14.4, isolated synthetic custody and undelivered events.

Normal poweroff completes; failed disk passes read-only qcow2 check. SHA256
cf86a71112dfb6af58e0ff386979aab7908bc1e9efb9cd901ab601ccd298cea6, EOF1773207552,
allocated5368795136 bytes. Reservation/absolute clean backing retained; base SHA256
7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9 remains exact.
38 samples at15s spacing: max allocated5368795136, minimum host free3864731648, guest free20045852672;
last single generation1051529216 bytes. These are sampled observations of a failed partial run, NOT a
continuous peak or completed two-generation budget. Both2GiB reserves remain; no storage stop/EFBIG/ENOSPC.
Support database hash matches preactivation; both images/PG COMPLETE bytes match the first export.
No support authority, independent application acceptance, postboot repeat or ordinary reboot PASS.

LinuxData free:5146124288 before cleanup →9236783104 after cleanup →3864117248 after failed shutdown →
2643550208 at final readback after two new package/evidence directories. Only cleanup's4090658816 is reclaimed capacity;
reservation and payloads consume new space. Next fresh VM requires8589934592 (existing payload/backing
not counted twice), deficit5946384384 bytes;19013819 free inodes. No next allocation or further cleanup.
Production post-attempt readback stays177/3healthy/174inactive with unchanged IDs/config/mappings/
StartedAt/restart counts. Next: corrected-package clean-target activation/repeat/ordinary boot after
capacity PASS; not repair/reuse of this target. Production ownership transfer/HA-02/fleet kit remain open.

Automatic HA run46406855444 onfc00e612 separately preserves361 PASS/1 FAIL, artifact15372668007,
SHA2569747c9a1e99fbc591354f88fb242cc4b85b15af3d8e9b0229fe884d5ef16b4ce. This failure is
`test_controller_death_resumes_same_bound_handoff[handoff-ticket-True]`: first resume after injected
controller death returns MANUAL_RECONCILIATION_REQUIRED, expected HANDOFF_OPEN_CAPTURE_DENIED.
It is distinct from the older46327357883 pre-recovery-injection refusal. Handoff/replacement/resume/
entry sources and that test are unchanged from70e4b8d1; installed initial admission does not execute
that handoff path. Cause remains undetermined, not flaky; neither HA result is converted to PASS or
rerun to green. New initial admission's independently verified104-case result is scoped separately.
The read-only public API polling helper reached HTTP403 rate limit; this is not a CI test failure.
Authenticated connector readback confirms phase046407997928 and Linux46407997994 still in progress.
No workflow was rerun or deadline enlarged. Final documentation-only checkpoint must not supersede
those running source checks with another unchanged workflow execution.

## 30 November installed70e4b8d1 — guarded control access refusal

Correction sourcefc00e612 has110 local focused PASS. Its native run46406855498 retains103 PASS/1 FAIL,
artifact15372651864 (SHA256cb2a26cab1e207e1a4393efc1f785139afa144fc95c55d56d67720db39a0073a).
The new restrictive-umask test incorrectly called the restricted-SSH collector with a declared synthetic
source, correctly refused INITIAL_COLLECTOR_SOURCE_REQUIRED before admission. The test now uses the
existing bounded synthetic publication helper with nonempty projection inputs. No collector guard,
installed component or old failure is changed; exact-source verification of the corrected test is pending.

New private target: `/mnt/data/fc-lab-storage-20261129/operations/installed-70e4b8d1-20261130`.
Exact unchanged manifest16c02fbd020b926723bc91306d9511ed43f79760ac569292d64a16d794189f00 is verified
on the clean target with no FC prestate and blocked external egress. Separate synthetic existing inputs
use `notification_progress.jobs=1`. Preflight, apply and same-staging preboot repeat pass. Apply does
not seed data; support store hash remains identical before activation. Allocation gate9234677760
available versus8589934592 required passes; initial guest available21701251072 bytes.

Activation boot53b76a13-234e-4073-ad40-d219201163a1 completes images and PostgreSQL, then refuses support.
Systemd runs guarded entry, which exits78 with START_AUTHORITY_REFUSED/STARTUP_INPUT_ERROR at authority;
initial9ed72dd272383effd3b73363da7704a1 records INITIAL_START_UNKNOWN. Read-only execution under target
UID/GID independently reproduces EACCES on control paths. External `/var/lib/fc-initial-control` and
new operation directory are0700; mailbox.json is0600. Fixture creation and controller staging were
both masked by umask077. Authority was never published. The earlier executable/archive mode correction
worked; it did not cover these control inputs/outputs. No timeout is increased and no old authority or
unprotected worker is substituted.

Primary evidence: activation-acceptance.json, activation-receipts.private.tar.gz, support-journal.private.log,
failure-readback.private.json and sampled storage-samples.jsonl in that target. Failure observed93.664344s
after reboot request (includes diagnostic export); this is NOT a successful recovery budget. Full reader,
postboot repeat, automatic normal cycles and next ordinary reboot have not run. VM is powered off;
failed operation/UNKNOWN, two completed receipts, package and reservation are immutable history.

Narrow successor correction: actual target-UID control-directory read/traverse preflight, explicit755
new operation directory and644 public mailbox/authority records irrespective of controller umask,
600 private journal records. Existing restricted control directories/records are refused, never widened.
Atomic publication, current process/archive binding, initial admission and strict UNKNOWN semantics
remain unchanged.110 focused checks pass; native restrictive-umask admission/repeat and exact-source CI
are pending. New installation requires a new package/source and fresh target, not repinning this attempt.

## 30 November local authentication completed — installation capacity available

The pinned finite helper now completes normally:300 exact intermediate duplicates removed,366
retained originals/output files independently hash-verified,189 processes checked. Production177/3/174
and native IPC unchanged. Actual LinuxData free gain4090658816 bytes, before5146124288 →after9236783104.
Independent subsequent read9235275776 exceeds the full8589934592 install gate by645341184. The old
authentication failure/preparation record is preserved; no retry of an already executed effect occurred.
Result SHA2569a68b7514d7dccf9a2021b5637b8bd16f08381027fb28da37a17d434cf87f54c and separate
cleanup-independent.json are in the existing private result directory. Stop cleanup and proceed to the
new exact70e4b8d1 installation scenario after immediate allocation preflight; no package rebuild or
unchanged source CI is required. This cleanup checkpoint does not claim installed application acceptance.

## 30 November afterda9d4f54 — finite cleanup and installation preparation

Feature/main start atda9d4f54/da94566a with clean working copies and matching remote refs; main is preserved.
Private evidence and single-use helpers:
`/mnt/data/fc-lab-storage-20261129/results/installed-afterda9d4f54`.
The exact70e4b8d1 directory/manifest below passes fresh source-reader verification from this separate
directory (`package-current-contents.json`). No package bytes/source changes, rebuild, repeated CI,
production modification or new VM allocation occur. Contents verification still explicitly reports
installation_qualified=false.

### Finite duplicate batch and authentication boundary

All300 selected regular `.so` files are exact duplicates of retained final APK members or merged-JNI
inputs. Allocation4090736640 bytes, one link per removed candidate, same LinuxData filesystem;366
original/output files are separately hash-bound. Only merged_native_libs/stripped_native_libs files are
selected, not source trees, APKs, merged-JNI recovery locators, logs or entire build directories. Four
reviewed groups: bootstrap-cause-owner, targeted-retry-owner-resume1, field65 owner-packaging freeze and
the main Android generated intermediates. Exact private paths and original-member mappings are in
`cleanup-manifest.private.json`, SHA256
6c78c9d2c80c6855782747c1609404d59a0c7325ee3af9daebf5b09bbdbeac5c.
Prior cleanup manifests contain no selected recovery locator;10049 bounded related metadata records
contain no exact selected-file reference. The reference scan records one ENOENT and three EACCES unit
drop-in directories rather than treating them as absent. Effective systemd configuration of those three
units is read separately with no selected reference; raw private configuration is not published.

The pinned helper independently rechecks every candidate/original, all process descriptors/maps,
container configurations/mount consumers and production/native IPC before deletion. Those privileged
checks have **not run**: normal interactive sudo was opened in local Ptyxis, then exited without
starting the helper. No password entered agent stdin/chat/source. No cleanup-intent or cleanup-result
exists, all300 candidate identities remain, and no pending deletion process is left running.
This is preparation, **not a completed cleanup** or claimed4090736640-byte free-space gain.

One exact local command (password only in that terminal):

```sh
bash /mnt/data/fc-lab-storage-20261129/results/installed-afterda9d4f54/cleanup-local.sh
```

It verifies helper SHA2569ada8c1cd46995b0a1dedfcb260057148e6bccacbb7aefb19febdabb7efcc82c and
the manifest pin, invokes that bounded helper through sudo in the same terminal and writes private
intent/result/consumer/readback receipts beside it. A refusal is not an invitation to replay blindly.
There is no queued or scheduled removal and no VM launch in that command.

Final read-only measurement: LinuxData ext4 UUID555f6113-dfe5-4df8-9ce4-7ea92be8c1b3 has
5146722304 available bytes/19019968 inodes. Gate8589934592 is still FAIL by3443212288 bytes.
The selected allocation sum would provide a modest margin if actual deletion/free readback confirms
it; it is not a capacity PASS in advance. `/` has6692536320 available bytes and is not a cleanup target.
New evidence/ordinary host activity explain small changes since the5149655040-byte initial reading;
no cleanup gain is claimed. Guest capacity/peak remain unmeasured because no new guest is started.

### Preserved HA failure and prepared installed sequence

Artifact15337675441/run46327357883 is independently hash/XML-read:362 tests,1 failure, no rerun.
`test_controller_death_during_recovery_cannot_reopen_or_rewind[handoff-recovery-intent-True]`
fails at its initial `handoff.run()` assertion (test line346), **before** installing the injected recovery
crashpoint. That path invokes Replacement plus OWNER_HANDOFF ticket/witness/reclosure. The installed
adapter instead invokes Initial/ApplicationSystem with SUPPORT_INITIAL_ADMISSION and
INITIAL_SUPPORT_SAMPLED; it does not call Handoff.run/recover or Replacement.run. Shared guards are
not bypassed. The exact underlying candidate/manual-reconciliation cause remains undetermined from
this artifact. HA-02 stays open; this separate path does not block the independent installed scenario.

New single-use private harness targets `installed-70e4b8d1-20261130`/loopback SSH22238, a fresh
synthetic identity and the unchanged read-only clean base. No directory/disk is allocated yet.
Fixture contract uses `notification_progress.jobs=1`, not job_count. Existing synthetic data archive
and exact package are referenced in place; no additional full source/data copy on host is required.
The sequence remains verify → fixture inputs → preflight → apply → preboot repeat → activation → full
independent acceptance → postboot repeat → ordinary reboot → full independent acceptance.
Ordinary boot is guarded by first acceptance;55/60 reader bounds and5GiB/2GiB/1GiB capacity remain.
The harness records independent-acceptance time before diagnostic exports and preserves the primary
failure separately from diagnostic/export failures. These are prepared checks, not installed PASS.

Before/after production readbacks retain177 exact objects/3 healthy FC/174 inactive, unchanged IDs,
configuration/mappings, StartedAt and restarts. No host/common-Docker/service restart, safe/key/B
change or MicroTrader action. Source/component CI remains the accepted70e4b8d1 evidence below.
**Next:** complete normal local authentication for this finite batch, verify actual free bytes, then
execute the already-authorized new installation scenario without rebuilding unchanged software.

## 30 November successor package70e4b8d1 and remaining installation gate

Preparation source: `70e4b8d1e02b793f5661180df1e66e22340d39ee`.
Private directory:
`/mnt/data/fc-lab-storage-20261129/results/installed-adapter-afterf678ee2c/relocated-installed-70e4b8d1`.
Manifest SHA256 `16c02fbd020b926723bc91306d9511ed43f79760ac569292d64a16d794189f00`.
The directory has2794 payload regular files/600813901 bytes plus582806-byte manifest:
2795 regular files/601396707 bytes altogether,608989184 allocated bytes. It includes three
selected amd64 image closures (root/manifest/config mapping checked separately), Engine29.1.3 and
runtime helpers, Python3.14.4/venv/stdlib/native dependencies, unchanged support archive, accepteddd50
runtime capsule, current installed driver/initial source, installer/verifier/readback and unit renderers.
The independent relocated reader and separately source-pinned reader produce identical receipt hash
f7ba5e0809d16d9e69a7c61c896c8e820e2ea152dd1ba013665bed284bb83816:87 native objects and seven
distributions: cffi2.1.1, cryptography46.0.7, lxmf1.1.1, pip25.1.1, pycparser3.12, pyserial3.5, rns1.5.1.
No download/pull fallback or origin-checkout dependency is introduced. Contents PASS is not offline
application PASS; the explicit receipt still says installation_qualified=false.

Supported target remains Ubuntu26.04.1 amd64 with systemd/cgroup2, declared system executables/network
capabilities and existing UID/GID. The installer verifies exact delivered native-file conflicts and
Python ABI. External inputs remain existing compatible PG17 data/ownership, support store/key/public/
mailbox/gates, aliases/restricted collector source pins, credentials and declared persistent mappings.
Only isolated-synthetic custody is currently admitted; production ownership transfer is not implemented.
No synthetic seed, key generation, database initialization, fixture login or SSH-key creation is in apply.

After separately trusted contents verification and complete delivery at /opt/fc-installed-payload, the
real entrypoint is (root; CONFIG/INPUTS are private, checked target contracts, not historical fixtures):

```sh
P=/opt/fc-installed-payload
HASH=16c02fbd020b926723bc91306d9511ed43f79760ac569292d64a16d794189f00
"$P/rootfs/opt/basic-python/bin/python" -I -B "$P/reader/fc_existing_installer.py" preflight \
  --package "$P" --manifest-sha256 "$HASH" --configuration CONFIG --inputs INPUTS
```

Use action `apply` with the same arguments only after preflight. It stages and arms the next guarded
cold boot; it neither seeds inputs nor reboots. Preboot repeat checks staging pins; postboot repeat uses
independent application readback. This is an executable candidate instruction, NOT approval for OWNER.
Normal progress contract is source-witnessed undelivered events only; one durable synthetic job and
linked-controller dedup are native-qualified, but the installed attempt never reaches those phases.

Source correction:70 focused PASS; target scratch UID/systemd probe confirms service-readable delivery,
including actual imports, under restrictive umask/hardening without altering the refused installed paths.
Exact source70e4b8d1 CI: phase0/run46330615234, Linux46330615166 and readiness46330615137 all SUCCESS.
Full pytest artifact15338422305 SHA2560f1ca67e08edf2fe8945355a151daa0dd2dd6d6a38166540982d6c0920c18bd3
independently binds this SHA, completed=true, coverage_pass=true, no failure/error IDs and all four
context returncodes0 (standard/root/snapshot314/native314). Collection counts are not summed as distinct
passed tests. Failover artifact15338269356 SHA256018e953cee5fbfd6c7c72c788a0738c548bee0d6821c6d3a7079ec674390f0c7
is retained separately. No unchanged full Android/B run was manually requested.
The initial/native98 component files remain byte-identical to20d3037e; exact equivalence is recorded.
The separate HA-02 workflow46327357883 on20d3037e has361 PASS/1 FAIL in unchanged handoff recovery test
`handoff-recovery-intent-True`: expected HANDOFF_OPEN_CAPTURE_DENIED, observed MANUAL_RECONCILIATION_REQUIRED.
Its artifact15337675441 SHA256687319382220698d62bef0c46503c491ce91e539e7728cc793ce418e673718a3 is
retained; no causal explanation, retry-to-green or unrelated guard change is claimed. HA-02 remains open.

Latest own target is powered off. Independent comparison of initial/final receipts confirms28 shared
JSON records (two complete phases) unchanged, original UNKNOWN preserved, no support COMPLETE. The
PG declared read-only query passes; synthetic support-store bytes are unchanged. No following ordinary
reboot or full installed application budget exists. Preserved disk SHA256
6083d91bc77178557c6425e9fa139b004ce3e130b86d9e0a2fed267c86cc01cb;1820983296 EOF bytes,
5368832000 allocated bytes with5GiB reservation intact; qemu-img check reports0 errors/corruption.
Clean backing SHA2567b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9 is unchanged.

Storage observations: latest target53 samples at15s intervals plus bounded SSH. Sampled minimum host
free5763555328, minimum guest free20001693696; one new runtime generation1051533312 allocated bytes.
These are sampled bounds, not proof of continuous peak or two-generation capacity. New software has
608989184 allocated bytes. Assembly's itemized84MiB scratch allowance sums to3040870400 (not the
3036676096 headline inherited in its first receipt); both fit5762711552 available before assembly.
The original arithmetic receipt is retained with a separate reconciliation; no reserve was reduced.

After final production readback LinuxData has5150228480 free bytes/19020000 available inodes. A fresh5GiB
reserved overlay +2GiB preparation reserve +1GiB outside allowance requires8589934592 bytes:
deficit3439706112 (3.203GiB).
The final package and existing backing are already present and not charged twice. No third VM is
allocated, no accepted/failed evidence is compacted/deleted and no cleanup is performed. Source/contents
work is complete for this correction; one next gate is a fresh clean-target install/normal/ordinary-boot
acceptance after that capacity is available. Both initial failed targets remain historical, not repaired.
Final bounded production readback retains177 exact objects/3 healthy FC/174 inactive with unchanged
IDs/images/config/mappings/StartedAt/restarts; host services, Docker, safe/keys and publicB are untouched.

## 30 November installed service-UID delivery refusal

Source a80003ad492654cfc2a44abf5353e10e7dc8057c runs on a second clean Ubuntu26.04.1 target with
5GiB reserved dependent overlay, read-only clean backing and disabled external egress. Existing-input
preflight, apply and repeated preboot apply pass. Activation boot9d4fc213-4577-4da3-aa70-f9b5fc00cfd4
completes images and PostgreSQL; support initial19932c9fefc01cb709690c4422536ea8 refuses before exec.
The primary systemd journal records203/EXEC/Permission denied. This is not a mailbox/projection refusal:
installer umask077 produced0700 new Python/source directories and the delivered support archive was0600.
No support COMPLETE, console/publisher, normal phase or full independent application acceptance occurs.
68.580266s is elapsed to refusal, not a recovery budget. No following ordinary reboot was attempted.

The correction uses explicit modes for newly created delivery directories, preserves existing restricted
paths, delivers the unchanged support archive as0644 and performs a bounded target-UID interpreter/import/
archive read before arming. An actual UID1000 and hardened systemd probe on this exact OS/Python passes
using separate scratch software paths; it starts no support writer and changes none of the refused
installed paths/configuration. Helper SHA256 d501cbb64b08f4fe37a30581201293a908d1d2b9067cef007793db88c029dfc3.
An independent partial readback confirms PG's declared existing-data query, unchanged synthetic support
store, images/PG completion receipts, one running PG/no restarts and retained initial UNKNOWN. This is
partial preservation evidence, not complete application acceptance. Own VM is shut down and retained.

The private fixture also used job_count where the explicit normal/readback contract requires jobs.
This unexercised downstream error is now rejected by configuration validation before staging; no pinned
old input is edited. A successor synthetic fixture must use jobs. It is not evidence of prior normal PASS.

Component source20d3037e native46327357899 passes98 cases (artifact15336464050 SHA256
5feca5c7da3c9b30e7665a6b00a023d4f22f89f3b7ee37027ffde8e31049b621), including actual nonempty
cursor/job and linked controller. Those initial component files are unchanged through a80003ad.
Package contents/entrypoint delivery remains separate from installation qualification. Final successor
contents and CI will be bound to the delivery correction, not substituted by this earlier native result.

Two retained candidate reservations plus separate immutable package versions reduce LinuxData free to
about5.76GB before final packaging. A fresh5GiB target +2GiB reserve +1GiB outside allowance requires
8589934592 bytes; available source/contents checks continue without allocating another VM. Exact final
free/deficit and the preserved disk/peak readbacks are recorded separately; no protected disk is reused,
punched, compacted or deleted. Production is not involved.

## 30 November installed activation: PG endpoint observation

Sourcefc1be83a2114604f8b9a0a122291942f85e8ca7d candidate manifest
`e4623dce61651648befe979f42b28179ab17a2e15d79609df2b01dd335ce02bc` verifies2794 files/600791752 bytes.
Actual clean-target preflight/apply and repeated preboot apply pass without seeding business inputs.
First real activation boot ea0bd6b0-5391-4f8f-a0eb-08d8e509fed6 automatically restores the volatile
directory against staged anchors and starts exact29.1.3/AuthZ. Images and both bridges complete.
Postgres apply refuses `PUBLISHER_CREATE_CONFIG_SPEC`: expected create NetworkingConfig aliases are
in inspect NetworkSettings, not Config. Container3168a1b0… is created, StartedAt=zero, RestartCount=0.
The first corrected read-only probe additionally identifies empty NetworkID on that never-started
endpoint. Installed-only validation now checks endpoint aliases separately and allows that empty ID
only in created/never-started/no-restart state; running/wrong-ID and alias drift still refuse before
mutation. The old publisher validator and Transition stay unchanged. Focused45 PASS and exact Engine
read-only proof preserve the same container and perform no new create/connect/start.
Original callback diagnostic, incomplete PG intent and image completion remain unchanged; no failed.json
is manufactured. This is a refused installation attempt, not application acceptance. No support writer,
normal service cycles, following ordinary boot or successful recovery budget is claimed.2276 exported
PG/native files plus the new synthetic support history.sqlite remain byte-identical after refusal.
Private evidence is under operations/installed-56c27613 (historical attempt name; actual installed source
isfc1be83a), with package/source history explicitly recorded. The candidate disk/reservation is preserved.

## 30 November clean-target first preflight

Installed scope source20d3037e focused79 PASS; its candidate is retained separately, manifest
`1e864db43fcf376e87363eff9e7fce30293411279f34089cabda394054b98297`, independently verified twice.
Further preflight refusals correctly identify absent fixture UID1000 and transported software owned by
host UID1000. Fixture preparation now creates its declared account and root-owns software before apply;
no store/key regeneration occurs. Installer gains an early software-owner refusal. First activation has
an explicit staged-input bootstrap: exact permanent input comparison before recreating /run, immutable
intent/witness, and existing linked-history restoration on subsequent boots. An unaccounted directory
after interrupted first creation remains refusal, not guessed ownership. The callback retains the venv
path (and pins its binary/config), rather than invoking its resolved base interpreter without distributions.
Focused36 checks pass. Old8a8685fb phase0 failure is retained: two arming repeat tests hit unit modes under
the suite's restrictive umask; the explicit fchmod correction already exists in65acbce1 and later sources.

Relocated56c27613 candidate:2794 files/600781387 bytes, manifest
`7822ca6db1208ff605286bc5cac2f15d3a28b062dd15d29fa871f98f303ca4a3`; its own standalone reader and
separately pinned source reader both verify contents. This is not application acceptance.
New clean Ubuntu26.04.1 target uses the pinned read-only clean OS backing,24GiB virtual guest,
5GiB keep-size reservation,2GiB host reserve and1GiB outside allowance. Existing packages are
already included in filesystem usage. Guest initially has21718294528 free bytes; no FC prestate.
Separate synthetic PG/native export and newly created isolated support inputs precede installer.
Fixture receipt initially hit IsADirectoryError (store is a directory); the error is preserved and a
successor receipt hashes its existing history.sqlite without regenerating any identity or data.
Installer preflight then refuses INITIAL_ISOLATION_REQUIRED before changes. Its inherited base guard
requires a historical lab marker. The correction leaves that guard strict and adds an explicit installed
target declaration binding canonical registry, UID/GID, public identity, persistent/volatile paths and
synthetic custody. Root ownership/private mode and subsequent identity/hash checks are mandatory.
This does not supply a production ownership-transfer proof. A separate runtime-blueprint missing import
is corrected with a direct rejection test. Installation/ordinary-boot acceptance remains pending.

## 30 November pending feed correction

Source5230c357/native46322879906 verifies first bindings, guarded support/mailbox, one durable job,
unchanged COMPLETE/process and successful automatic bindings invocations. The overall case still FAILS:
the latest feed invocation has `APPLICATION_PREVIOUS_FEED_NOT_APPLIED`. Artifact15334877458 SHA256
`4121e97a0d6747a8fecc8ca3ebb3af6ad85ede9c2fd56327f6ddcdc23a0b37d4` preserves that exact traceback.
The correction reconciles a still-valid pending feed before attempting another collection/publication.
It verifies its source witness and bytes, returns explicit pending status, does not extend expiry or
invent progress, and resumes publication only after independently observed ingest. Expired pending
state remains refusal. This accommodates normal worker cadence without changing its command or timers.
Local changed-boundary checks27 PASS; no clean-target VM or new installation acceptance yet.

Exact95f9fe0f9c7f1316b9b195ea8d3fd28b17487a8c native46323578218 PASS85; artifact15335306808 SHA256
`4bb5a70bdffcdd666f40c24488feb35da5895fd4034f4d4427b189cdcd81544f` independently records PASS and
full_installation_accepted=false. The installed-source case has one durable synthetic payment job,
cursor1, unchanged first COMPLETE/process, successful automatic bindings/feed service invocations;
recipient delivery is not qualified. No worker, reader deadline or image change was used.

Added explicit application arming and independent readback. Arming validates existing mappings/PG
version/control owner/support inputs, requires a source-pinned already staged cold-runtime blueprint,
and writes immutable intent/units/manifest with byte-checked recovery after partial staging. It does
not initialize business data. Timers are enabled under a dedicated inactive normal target, not started
by timers.target before support admission; the normal phase starts them, avoiding an After=application
ordering cycle. The coordinator keeps the original cold-kernel guard: activation is next guarded boot.
This is not yet the software installer that stages the complete package/runtime on clean OS.
Focused69 checks plus4 independent-reader stale-binding checks PASS; actual target installation open.

Native8a8685fb4cde26648884d2e462241b6c7db5def9/run46324335537 PASS91. Artifact15335178842 SHA256
`25121303e676f9ff1716c3dfc9f0b8b19124090ea8002dd6975a1ee2673ad0c9` preserves actual linked-controller
continuation after process stop with one prior durable job, cursor, original anchors and historical receipts.
This same-boot check is not ordinary reboot. The model volatile witness checks reject wrong boot,
runtime identity, permanent mapping/resource drift and same-boot runtime loss.

The next source adds an executable existing-input software stager and explicit cold-runtime units.
It selects Ubuntu26.04.1/amd64/Python3.14.4, verifies the directory payload and existing inputs,
requires a runtime-free target, preserves existing identical OS files, stages immutable source and
creates the existing coordinator blueprint. Activation still requires a new kernel boot; no fabricated
old boot or lab replacement receipt is used. Initial data, key generation and fixture account creation
remain outside apply. Repeat of a staged installation dispatches independent readback, not new effects.
The separate directory schema carries an installer entry and pending-clean-target qualification; the
old noninstallable software schema and its evidence are not changed. Focused package/staging34 PASS.
The git archive's ordinary group-write source modes are explicitly reduced to non-writable delivery
modes, while world-writable, set-id, link/escape and wrong-source entries refuse before extraction.
No claim of installed behavior or real boot has been made for this newly added stager.

First executable directory candidate assembled on65acbce1:2793 files/600777612 bytes,
manifest `a6dd4dce1e996524c7770078960c5df87a327f15be0f7bf271113c23144e9007`.
Relocated own-reader contents verification passes outside checkout. Read-only clean-base comparison
checks2783 delivered rootfs regular files with no conflicting existing file; accepted base/VM unchanged.
The candidate is retained as an intermediate, not installed acceptance. A follow-up source adds explicit
preboot-repeat source/mapping readback and included installation instructions before target activation.

## Installed adapter work afterf678ee2c

An explicit `ApplicationSystem` extends typed initial admission without inventing replacement history.
First source-bound bindings are collected outside `Initial._run`'s registry lock; the feed collector
uses the authenticated live support process and actual notification-cursor IPC. The support argv now
includes the declared feed. The original `System` contract and generic `Transition.step` remain strict.

The selected normal-data contract is deliberately limited to canonical subscription events for peers
whose feed public identity is absent: durable job and cursor progression, no recipient delivery. Feed
provenance is recorded before file publication, and read-only reconciliation derives expected jobs
from the witnessed source, cursor/anchor, ordering, expiry and deterministic request identity. Other
business ciphertext remains exact. Eligible delivery, pre-existing unwitnessed notification history
and arbitrary subscription/message mutations are refused, not generically excluded.

Projection/feed rollover seals accepted state and original anchors with a hash inventory of the closed
epoch; all evidence remains available to a separate archive audit. New epochs keep the existing local
limits, rather than deleting history or relying on reboot. Volatile directory recreation has a separate
current-boot witness; persistent pins and prior COMPLETE stay unchanged. These paths are in qualification.
The new root/systemd fixture uses isolated restricted SSH, a nonempty synthetic event, real worker
periodic execution and automatic collector timers. No new clean-target VM or install acceptance yet.
First source1131b1b9 native46320656217 passes82 checks and refuses the new integration case at the
first restricted collector (`INITIAL_COLLECTOR_REFUSED_1`), before support start. Artifact15333762716
SHA256 `3f9ea823150f2d9720c9039b6469e418aa288672fe34d93a594b1dabcf41a68a` is retained separately.
The generic collector exit does not establish the SSH/remote cause. Fixture-only bounded SSH journal
diagnostics are added for the next attempt; local exporter/seal/unseal independently succeeds.
Diagnostic native6d337e67/run46321088368 reproduces the refusal and records the actual fixture fault:
the runner already listens on port22, so the additional sshd cannot bind127.0.0.2. Artifact15333594206
SHA256 `c4b30e1f18d50fd59f5b5a5b8a0b34a3d419fdeb279ba8963616d39a28804f24` is retained. The fixture
now uses the runner's existing SSH service with one temporary restricted forced-command synthetic
key and its actual pinned host key; no service restart or product admission relaxation is needed.
Native9bb435de/run46321634299 then passes first restricted bindings, guarded support and mailbox,
but refuses automatic notification progress at its155s deadline (83 other checks pass). Artifact
15334915192 SHA256 `b6766e272c2ade2f50127517a09cea384f26ffa78440b877cc32cb8673c59ced` is preserved.
This attempt lacked collector stderr; no exact underlying exception is inferred. The shared unit
renderer now declares both gate directories writable under ProtectSystem=strict, and bounded collector
journals are captured before fixture teardown. The unchanged155s criterion is retained.

The installed phase driver implements the existing coordinator callback shape with an explicit
target/acceptance contract, typed initial support history, exact image/network checks, validation
before container start, preserved publisher continuation, and automatic collector evidence. PostgreSQL
readback uses a declared read-only transaction and console login uses an external credential reference;
neither lab sentinel names nor fixture account creation are built into apply. Seven focused container
checks reject wrong identity/spec/bindings and stopped-after-start before mutation. This driver is not
yet an installed acceptance and does not make the old software candidate installable. No new VM.

Private work root: `/mnt/data/fc-lab-storage-20261129/results/installed-adapter-afterf678ee2c`.
Entry read-only census verifies177 exact objects/3 healthy/174 inactive and unchanged configurations,
mappings, StartedAt and restart counts. Available LinuxData19614720000 bytes passes the prior capacity
screen, not a new software/install preflight. No cleanup or protected disk modification occurs.

## Current result after81beeebb

The selected overall installation task is **unfinished**. The projection defect is corrected and native
qualified; a real portable software candidate is built/independently verified, not an installer/package
acceptance. No clean-target install or ordinary reboot was executed in this iteration.

- Projection/native source: `82162ffca3509da4b871c5c45385d5578fc995ac`; run46312813276 PASS64 cases,
  43 model/real-worker and21 root/systemd. Artifact15330304741 SHA256
  `66a7a8475ca5018b6e2673f7d1a5ec59a3fa28e31d27bc66c1c2fb6def557714` independently checks source,
  all testcase outcomes and the explicit full_installation_accepted=false receipt.
- Preparation source: `1a126857e4d5449a7a771c921fb8b8bb6b90927c`; the initial runtime/native files
  are byte-identical to82162ffc. Focused107 PASS covers the changed preparation, initial admission,
  semantic projections, guarded entry and application callback regressions.
  Additional image/successor-contract regressions46 PASS. Exact source phase0/46314173652,
  Linux/46314173671 and readiness/46314173744 are SUCCESS. Native HA regression46312813242 on
  unchanged component source82162ffc also succeeds.
- Private candidate: `/mnt/data/fc-lab-storage-20261129/results/initial-projections-after81beeebb/relocated-software`.
  2792 regular members total600598417 bytes, excluding manifest; allocated608763904 bytes including
  directories/manifest. Manifest SHA256 `e9f954a766a8859a676e1ff2ef6354a9b0985e951d11e2a14cd913569ba7c741`.
- The independent command ran from `/tmp` with an empty environment, Python `-I -B`, and only the
  candidate's own four reader files; the directory was renamed before verification. It verifies exact
  composition/hashes/modes, relative link containment,87 ELF objects/7 distributions, Python3.14.4,
  three selected FC image closures/root-to-config mappings and pinned source/support archives.
  Current177/3/174 production image roots independently match this selection. No source-host data
  identity or process authority is copied into a target binding.
  A second independent run uses a separately exported, Git-pinned trusted reader rather than trusting
  the candidate's executable reader. It also runs outside checkout and produces the identical receipt.
- Safe verification command (not installation): `python3 -I -B "$P/reader/fc_software_directory.py" verify
  --root "$P" --expected-manifest e9f954a766a8859a676e1ff2ef6354a9b0985e951d11e2a14cd913569ba7c741
  --out /private/new-contents-receipt.json`, where P is the relocated candidate path and output is new.
  There is no honest full install command yet. The manifest says installable=false.

The delivered material contains Engine/CLI/containerd/runc/shim, accepted venv/stdlib/native libraries,
the three-image archive, unchanged support.pyz, exact dd50 application and new-control source capsules,
and standalone content readers. It does not silently install historical lab units or dpkg status.
The discovered libpython/sitecustomize addendum comes from a hash-checked, read-only accepted guest
export; the original materials and VM chain remain unchanged. The optional Ubuntu apport hook in
sitecustomize is not represented as a new required Python distribution. Full service-environment import
and OS-prerequisite closure still belongs to the not-yet-implemented installed path.

**Concrete remaining row:** initial-history → installed application/collector adapter. The current
`System.arguments()` does not pass subscription-feed; the old lab application arm reads accepted-root
and replacement plan.new_argv. Neither is a complete existing-input install/apply/boot path. An installer
must bind existing PG/store/key/mailbox/gates/aliases/credentials and source collectors, stage units,
publish first source-bound observations, use honest initial admission and preserve those anchors on
ordinary boot. Calling lab seed_demo or manufacturing replacement history is not a valid workaround.
This is unfinished software integration, not an observed failure of a clean-target VM that never ran.

Before assembly LinuxData had21129007104 bytes available against3036676096 required; final limited
production readback has19617603584 bytes. Both planned capacity screens pass, but the full
software/install preflight does not. Retained first/second assembly directories allocate281149440 and
608169984 bytes respectively; successful candidate608763904, plus the8.25MB addendum and small evidence.
These are measured stage-boundary allocations, not a continuous peak or a VM/install growth measurement.
No new VM allocation, cleanup or reserve reduction occurred. Production remains177/3 healthy/174 with
unchanged IDs/config/mappings/StartedAt/RestartCount; prior26-member sealed refusal evidence rechecks.
No successful new end-to-end application interval exists; accepted dd50 times remain separately valid.

Earlier phase0/46312813421 source82162ffc retains a separate failure in
`tests/test_support_runtime.py::test_stop_waits_for_admitted_and_descendant_writes[async]`:
REFUSED instead of PASS. Artifact15331491231 SHA256
`6a79660ffb22eecf1f19a2ed7d242d654484bcdbb94224bb9b8c8fe02a334334` is preserved. The console assertion
does not establish the underlying child refusal reason. One bounded local diagnostic passes; no runtime
change or blind CI retry is used to erase the refusal. Later exact1a126857 full pytest has coverage_pass
and no failure/error IDs (artifact15330959591 SHA256
`66630e29e690a69e565e1e14c4a646a3d0dade9bb1c3babb1309d015da4beb3a`). This does not explain the earlier
cause. The accepted runtime remains unchanged and this historical refusal is not silently relabelled.

Private evidence root: `/mnt/data/fc-lab-storage-20261129/results/initial-projections-after81beeebb`.
Index SHA256 `c422856ebee4a93ae7194c62f47b5af9a8cbe944406d6a801d63b65ad65ef763`; separate readback
checks4600 regular evidence members/68 link records, native artifact, both matching independent
software receipts, historical evidence and final production snapshot. Derived __pycache__ entries are
excluded from the evidence index; the software manifest/contents reader separately verifies all2792
delivered regular members, including delivered Python caches. No evidence is published in Git.

Single next engineering step: finish this existing-input application/collector installation adapter,
then deliver/verify the complete package and execute the already authorized offline/ordinary-boot
acceptance. Production installation, HA-02, encrypted fleet kit, custody and source-host-free business
restore remain separate gates. Required endpoint remains: «Подготовил VPS → указал IP, доступ и роли →
запустил ввод → получил проверенный активный узел».

## Projection history correction after81beeebb

The initial store reader now decrypts with record-ID authenticated data and reads records/projections
inside one SQLite transaction. Only support-bindings/threads may change semantically; all other record
IDs and ciphertext, key/public identity and mappings remain exact. Snapshot/schema/sender/node/expiry,
sequence monotonicity and same-sequence equality are checked. The independent transition function is
tested against the unchanged worker. Pins survive absent devices; verified does not clear a block;
identity_changed/revoked reasons may change according to the worker's actual rules.

A private target-bound publication journal retains the source binding and accepted prior state for each
snapshot. A later publication cannot bypass an unobserved earlier transition. It retains intermediate
pins/revokes even when the latest snapshot no longer lists them. Restricted-SSH collection uses the
existing pinned collector; synthetic publication is explicitly fixture-only. History is bounded at256
publications and refuses exhaustion; no automatic retention or new signing authority is introduced.
Root-owned source history is evidence, not a claim that a large sequence proves provenance.

Final observation validates after ready/notification IPC, with before/after snapshot identity checks
under the publication lock. COMPLETE stays stable; projection observations are separate. Linked
preparation validates the predecessor before publishing a plan and inherits its original input anchors.
Historical expired data can be retained, but active published state must have its real unextended expiry.

40 local model/real-worker checks pass;19 actual root/systemd cases require the isolated native job.
They are not counted as local PASS. Native/package/ordinary-boot acceptance remains pending. The old
88e76bc1 expected-refusal artifact remains in the sealed prior evidence index, untouched.

First changed-source native run46309756255 (ab800455) refuses INITIAL_CONFIGURATION_PATH before
admission: the newly typed projection_source object was accidentally included in the generic path loop.
Artifact15329432093 SHA256 f09c172c4050ac8547626aa8007b9325cc773bd24cceca0c33f6f2391e04fcd3
is preserved. The correction enumerates actual path fields and tests typed metadata separately; no
path guard is weakened. Collector refresh also holds the canonical operation lock while publishing.

Native8aad46eb/run46310012421 verifies the nonempty projection/linked positive case and six stopped-
predecessor tampering cases. It separately refuses six preexisting tests: Chat.__init__ calls Store.inbox,
which adds the missing empty inbox to the fixture's message-free input. Artifact15330020314 SHA256
61bef424807b24e89f2376647aadb06dffb3647649b4a14c513a652d3aec53b1 is retained, not relabelled PASS.
The narrow addition rule admits only inbox={} when originally absent and no message:* rows exist;
existing inbox/business rows remain exact. Its first observed ciphertext is retained outside COMPLETE
and inherited via the target journal; deletion/substitution afterward refuses. Arbitrary additions and
nonempty-history inbox migration still refuse. Boot intent now inherits validated original anchors,
rather than comparing a freshly refreshed projection with the inherited plan.43 focused checks pass.

Native2aa48ffd/run46310441033/job141495383331 passes62 checks (43 model/real-worker,19 root/systemd).
Artifact15328939837 SHA256 16dd585dc89a322bd89e9d96e13880e9e7ed1022b8fdc5dcb122d7c6157a0d30.
Actual nonempty projection refresh, complete repeat, linked continuation and drift refusals pass;
ordinary reboot is not inferred from a modeled boot intent. The next wrapper explicitly supplies pinned
aliases and an OWNER collector gate to the unchanged collector child, bounds its lifetime and checks
credential/reference drift after return. A new actual-root test holds Gate.drain and requires refusal
before publication/start, retaining the capture boundary when software is installed at a new path.

The pinned clean Ubuntu base is independently re-read via a read-only NBD export: Python3.14.4,
systemctl/busctl, SSH client/server, ip/iptables/nft, mount/umount/bash/mkdir are present; no FC units or
prestate are present. The base hash and allocation/mtime are unchanged. This closes the observed
executable-presence row, not unit closure, software install or target application acceptance.

Native1a77c276/run46311787364 passes, including the actual closed capture-gate collector test.
Accepted projection observations additionally impose a monotonic state floor: a rollback to a formerly
valid pending state cannot be laundered by linked preparation after COMPLETE. The read-only journal
reader validates each observation against its exact publication prefix before applying this floor.
43 focused checks pass; the native matrix also tests rollback after both predecessor processes stop.

The separate `scripts/fc_software_directory.py` builds a bounded directory software candidate with a
pinned-manifest reader, selected image verifier, interpreter/native closure, exact component archives,
and internal relative links. Historical guest units and dpkg state are excluded rather than installed.
The manifest explicitly says installable=false: this does not provide the missing installed apply/boot
or subscription-feed integration.64 focused preparation/projection checks pass, including external
links, hardlinks/special files, writable members, corrupted manifest and exclusive-copy preservation.
Actual assembly/relocated readback follow a fresh capacity check; no full application result is inferred.

Actual source82c261ba assembly refuses `PAYLOAD_LINK_TARGET_MISSING`; the partial directory and primary
log are retained. Full link resolution additionally exposes two missing material targets, not just a
manifest issue: libpython3.14.so.1.0 and /etc/python3.14/sitecustomize.py. The unchanged accepted guest
chain is hashed and exported read-only (no guest launch); these exact files total8247355 bytes and are
acquired in a separate addendum, without changing the prior materials. Assembly now preserves empty
runtime directories and resolves every delivered link against the complete virtual root before making
it relative. Host files cannot satisfy missing virtual dependencies.66 focused checks pass.
The next assembly retains a separate `PAYLOAD_WRITABLE_MEMBER` refusal: source checkout readers are
mode0664, unsuitable for delivered executable code. Only their delivered copies are tightened to0644;
source bytes/modes remain unchanged, native file modes remain pinned.67 focused checks pass.

## Initial admission result and reproduced package blocker

Continuation ofb3e37c1b; current implementation/test source
`928ff4786ad1deec6dccadd7d87f7af5ab48eb97`. The accepted application/native runtime remains
`dd50f5377727172b6da5cd1bffef43b808ffceb4`; the new control plane has its own source identity.
**This is a qualified component checkpoint with a reproduced integration refusal, not a finished package.**
No new guest VM or target installation was started. No old failed operation or receipt was rewritten.

### Implemented and actually exercised

The separate `fc-support-initial-v1` journal checks existing encrypted store/key/public/mailbox inputs,
canonical target resources and a dedicated UID. Its root registry serializes controllers across different
operations; durable intents precede staging, start, authority and mailbox effects. The worker starts
directly through unchanged guarded entry. Authority is atomically published for observed boot/PID/start/
argv/cgroup/archive, not a guessed PID or temporary legacy worker. Effective unit/sandbox properties and
typed D-Bus empty Exec hooks are checked. Independent process/IPC/gate/store/mailbox observation gates
COMPLETE. Initial mailbox admission has its own ticket/witness and does not assert OWNER exit.

Initial native run46302566894/job141470570032 on exact928ff478: **34 tests pass** (22 journal/model,
12 root/systemd cases). Four real first-admission/lost-response cases reach accepted readback; subsequent
completed-operation repeats preserve support/mailbox processes and completion hashes. Lost responses
are injected exceptions after actual backend effects, not controller SIGKILL/host reboot. Model tests
also assert effect counts. Do not infer a full installed controller-death matrix from those cases.
Wrong/missing input/ownership cases refuse without creating
business replacements. Explicit same-boot continuation after both prior processes exit obtains a new
authority/generation and preserves prior history. Actual same-boot `boot` entrypoint repeat is readback
only. New-boot selection is model-tested; **real ordinary reboot from initial history remains unrun**.
Cross-operation locking has process-level journal tests; do not infer every installed concurrency window
or every possible business workload from this bounded matrix.

These root/systemd cases use externally prepared, nonempty synthetic identity/data and no production
peers. CI is Ubuntu24.04 with Python3.14.10; target materials are Ubuntu26.04.1 amd64/Python3.14.4.
CI component success does not prove the target ABI/systemd/offline installation environment. The new
component entrypoint is **not an installer command**. No install command or complete package identity
is issued while the software gate below fails. Production identity transfer additionally requires
custody/fencing proof; local census alone is insufficient, so current admission rejects non-synthetic scope.

### Exact blocking observation

`test_native_existing_projection_update_reproduces_readback_boundary` prepares existing sequence1
support-bindings and support-threads outside admission, then provides a valid sequence2 snapshot.
The pinned accepted worker performs its normal refresh. Its transaction rewrites two encrypted rows:
`support-bindings` and `support-threads`. Even unchanged thread plaintext is re-encrypted. The new
`System.validate()` compares all original row ciphertext hashes and refuses `INITIAL_EXISTING_DATA_CHANGED`.
Operation `88e76bc1e94d445992df80481e1ccd60` has UNKNOWN and no COMPLETE. Identity and the nonempty
existing-business proof remain unchanged. A prior mailbox effect may already have occurred when the
final independent observer refuses; no rollback or absence of that effect is inferred from this refusal.

This **expected-refusal regression passes**, but initial application acceptance does not. Native test
receipts explicitly set `full_installation_accepted=false`. Original failure artifacts are retained.
Do not solve the mismatch by ignoring both keys: support-threads also preserves device/public identity
pins and revocation/identity-change blocks. The minimal next correction is a narrow, validated projection
transition distinct from immutable identity/key/mapping/business bindings, with original thread pins,
current snapshot provenance/sequence and repeat/linked-history checks. Arbitrary store drift, new keys,
empty replacement state or retrospective receipt edits remain forbidden.

### Evidence and remaining gates

Exact928ff478 Linux CI46302566926/job141470648869 fails the standard context solely at
`test_callback_deadline_kills_process_group_and_keeps_first_timeout`: `read()` of an already opened
`/proc/PID/stat` returns ProcessLookupError/ESRCH. Original artifact15326978198 is retained, SHA256
`2bdc6a54a8e58eb3d0a269214d8e07d039bc0c492e0b8eac7751ccaf02c0dad4`.
This is distinct from ENOENT before open. A deterministic local kernel reproduction holds the stat FD,
terminates/reaps its synthetic process, then observes errno3 on read. The subsequent test-only fix
catches just FileNotFoundError/ProcessLookupError; running states, EACCES/EIO and malformed stat still
fail, and original TimeoutExpired identity remains mandatory. Runtime/callback/admission code is
unchanged. Exact correction source`f1ae09cbf0794ecedfacc4a348e930696d424c6c` passes67 focused checks and:

| Check | Exact run | Result |
| --- | --- | --- |
| phase0 tests + failover | 46304419585 | SUCCESS |
| Linux full-suite + GTK/packaging/extracted artifacts | 46304419674 | SUCCESS |
| readiness wire contract | 46304419646 | SUCCESS |

Both full-pytest artifacts independently verify exact source, all four context return codes, coverage,
no failure/error IDs and execution of the real ESRCH regression. Linux artifact15327927719 SHA256
`72f0690d25d9347b46e16d02ab9b6af8f59be7406953ce50ef349ef40a4bf58c`; phase0 artifact15328441116 SHA256
`72af3211296bcff1f11d8eef59c64d04d3121e50c79748a4865caa9c98378a94`.
The initial admission/runtime/native-fixture files are byte-identical to928ff478; that qualified
component evidence is reused, not relabeled as a new native run. This fix does not resolve the projection
blocker. Final documentation checkpoint skips redundant CI; the tested source is explicitlyf1ae09cb.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/initial-support-afterb3e37c1b`.
Native artifact15326631177 (`928ff478-native.zip`,5673 bytes) SHA256:
`c5ac10cba7093afa7540b4d1897f62a9edfd3f143f8d264f0198e71023ca8c81`.
`read_native.py` independently checks archive/member identities, exact source,34 XML cases with zero
skips/errors/failures, seven bounded observations, stable completions, distinct process identities and
the refusal's canonical UNKNOWN hash with no COMPLETE. `native-independent.private.json` is separate
from the CI receipt. It verifies exported evidence consistency, not a second live read of a finished CI
runner. Raw business keys/data are absent; journal hashes are evidence, not a recoverable database backup.

Existing replacement/support native run46302066467 on01a0ce2a passes362 tests with zero skips.
Artifact15327490398 SHA256 `f831e9569d9b16622cfabc6dff353b9bc4bafef79d480f22c22c61113f2da5a3` verifies
independently. Runtime scripts/control/messenger/provisioning are byte-unchanged from01a0ce2a to928ff478;
the latter adds the projection regression and its observations. Old replacement/resume source is also
unchanged from the starting checkpoint.43 relevant local journal/entry/rollover checks pass; the earlier
wider local selection could not collect without host RNS and is not counted as passed.

Dependency materials independently reverify against prior receipts:2826 regular files,143 links,86 ELF
objects and the selected three-image archive186859520 bytes/SHA256
`fb5d1135f0db3156fe21ce1f43da9e20b85e20a8a54182fac89e12021149b7d9`.
They remain at `offline-package-after4bed/verified-materials`, **not a finished directory payload**.
Complete service/import closure, real installer integration, package verifier, offline application and
ordinary-boot acceptance remain open. Subscription-feed/collector integration is not provided by the
isolated initial backend's snapshot-only configuration. Its new target prerequisites also include systemd
`systemctl`/`busctl`, unified cgroup/proc process observations, peer-credential Unix IPC and Linux atomic
no-replace rename; the native CI exercises them, but no complete target-OS prerequisite manifest or
offline verification is claimed. No successful new full-application interval exists;
the old dd50 VM's113.473881/169.631979 seconds retain only their original scope.

Final read-only production comparison:177 exact objects/3 healthy/174 inactive, IDs/config/mappings/
StartedAt/RestartCount unchanged. Accepted overlay/backing identity, size, allocation and mtime unchanged;
no own QEMU/export process remains. Main unchanged. No cleanup, services restart or production deployment.
LinuxData ext4 UUID555f6113-dfe5-4df8-9ce4-7ea92be8c1b3:21140844544 bytes available at this iteration's
before readback,21136535552 at final evidence readback;19049013 free inodes. Private evidence allocated
3162112 bytes at that measurement. Concurrent filesystem drift is not attributed entirely to this task.
No target VM/storage peak is claimed. The3036676096-byte assembly and8388608000-byte install/boot capacity
screens pass, with respective headroom18099859456/12747927552 bytes; software/contents gates fail first.
Do not allocate another VM or label those capacity screens full installation preflight.

Sealed handoff readback at20:29:34UTC verifies26 evidence members/4591437 file bytes,4669440 allocated
bytes at measurement. Index SHA256 `79c29982d29cb52f57952fa0c874709a3b8c0a36ed67a8bf9acbb0e49fb3248c`.
The separate reader repeats production177/3 healthy/174 and exact unchanged identities/config/mappings/
StartedAt/RestartCount. LinuxData then has21134462976 bytes and19048995 inodes available. Both capacity
screens still pass; this is retained evidence footprint, not a measured target installation peak.

**One engineering NEXT:** qualify the mutable support-projection boundary described above, then continue
the already authorized existing-input installer/package and clean-target offline install/ordinary boot.
Production installation, encrypted fleet kit/custody, source-host-free business restore,HA-02 and
onboarding remain separate. Required final outcome is unchanged: «Подготовил VPS → указал IP, доступ
и роли → запустил ввод → получил проверенный активный узел».

### Earlier implementation checkpoints (historical, not active NEXTs)

## Initial admission afterb3e37c1b

First exact-source dc404d3c native run46300303695, job141463447361:12 model checks pass, all five native
cases refuse `INITIAL_PATH_OWNER` in registry validation, before plan creation/start. Artifact15325349335
is retained privately as `initial-support-afterb3e37c1b/dc404d3c-failure.zip`, SHA256
`a10f5cb221e6a6996bd97b1cca8171a7230f010288b58333f86ab822264a1f88`.
Fixture correction uses `/run` rather than the runner's `/opt` hierarchy; no ownership guard is weakened.
The separate synthetic fixture also explicitly commits its sentinel transaction, rather than relying on
SQLite close. Neither change mutates delivered worker/business code or the historical failed run.

Second native source3a93a3c4 run46300617222/job141464410473:13 pass,4 refuse. Two refuse
`INITIAL_PROCESS_BINDING` during asynchronous startup; two reach the IPC-ready boundary and refuse
`INITIAL_MAILBOX_START_UNKNOWN`. Retained artifact15325383046 SHA256
`2e3f77e6ac4458c4ee7fe36eca8466142a1c542437aa601e9d2849954fce547a`.
The Unix endpoint exceeded Linux's108-byte address limit in this fixture; the correction bounds it and
still verifies full operation/process identity independently of its name. Type=exec keeps pre-exec
startup distinct from an admitted live process; no mismatched process receives authority. Control JSON
retains its1MiB bound; executable hashing has an explicit separate64MiB bound. Further native evidence
must establish these corrections; no success is retroactively assigned to either refused source.

Exact11a9fe0f native run46300904759 succeeds with17 checks (12 journal/model,5 root/systemd cases).
The existing nonempty store is admitted through the unchanged guarded candidate, with independent
process/IPC/mailbox readback. Lost responses after start, authority and mailbox effect reconcile without
a second support or mailbox process; complete bytes remain stable. This is an intermediate component
acceptance on the CI Ubuntu24.04/Python3.14 fixture, **not** the target Ubuntu26.04/Python3.14.4 package
or ordinary-boot acceptance. Expanded next-source checks bind effective sandbox/stop/unit properties,
forbid pre/post commands, census the dedicated UID before first admission, and exercise input refusals
and linked continuation after both prior processes exit. A stopped same-boot continuation is not a reboot.

Expanded source622648ff run46301108980/job141466015679:17 pass,5 refuse `INITIAL_UNIT_BINDING` before
start. Actual properties prove the mismatch is absent empty ExecStartPre/Post/ExecStop/Post fields:
`systemctl show` without `--all` omits these empty values. The correction explicitly requests `--all`;
it does not assume missing properties are empty. Artifact15326480000 SHA256
`2f04122d92d962b220fb50fc9c8eed4359f1c1593dafee43b6fd8b718d26a0b2` is retained privately.

Source03677eea run46301438934/job141467024099 retains the same pre-effect refusal: `--all` does not
serialize empty complex Exec arrays either. Artifact15325518948 SHA256
`331519d7f2edf869b091416bb7524a0323180c5502bb0580e1377299d98c22a6`. The revised reader uses the actual
typed D-Bus property response `a(sasbttttuii) 0` for each forbidden hook, refusing other signatures,
nonempty arrays and observation failures. No absent-key default is introduced.

Review also identifies an initial-authority publication race: hardlink-then-unlink temporarily exposes
nlink2, while the unchanged guarded entry requires nlink1. New initial journals use Linux no-replace
rename with fsync; existing replacement code is not changed.42 local checks include publication without
hardlinks and stale operation/generation/challenge/source/PID/owner/capture witness refusals. This does
not retrospectively attribute any old failed run to that race. Expanded native acceptance remains pending.

Exact40440fa7 run46301744272 succeeds:31 tests, including ten actual root/systemd cases. Lost response
reconciliation, input incompatibility/missing-state refusals, current-data preservation and linked
same-boot continuation pass; prior completion/history remains immutable. Artifact15326008519 SHA256
`7880f2dc3b8cac01b291ed7f12293edbfc6f92e92777ffd7b0a5710b428be95b`.
The subsequent `boot` entrypoint records one immutable intent per actual kernel boot/configuration,
links only typed prior initial history, and refuses silently replacing a dead same-boot writer with a
fresh operation. Explicit fenced continuation is still required in that case. New-boot model checks and
43 focused checks pass. A real boot-entrypoint repeat and target ordinary reboot are distinct remaining
checks; neither is inferred from the prior manual same-boot continuation.

Source01a0ce2a native run46302066474 passes33 tests, including the actual boot-entrypoint repeated in the
same boot. New review identifies a concrete integration risk: `validate()` compares every original
encrypted store row byte-for-byte, but the accepted worker legitimately rewrites support-bindings and
support-threads when refreshing a newer projection. The next native case seeds these existing records
outside admission and provides a valid newer synthetic snapshot; the expected refusal must be observed
before it can be called reproduced. It separately checks unchanged identity/nonempty business proof.
CI now retains bounded operation/process/history observations and lists reproduced blockers separately
from test-suite success. Package/application/ordinary-boot acceptance remains false.

Implementation in progress, not package or installation acceptance. `control_ha_initial` uses a separate
typed history with durable stage/start/authority/mailbox intents and immutable completions. A canonical
root registry locks across different operation IDs and selects the current resources. No generic
Transition retry or fallback from damaged replacement history is introduced. Existing UNKNOWN remains.
The concrete backend validates existing encrypted store/public/key, empty synthetic mailbox spool,
capture gate, account, executable/source pins and exact operation-specific systemd units. It starts the
unchanged guarded candidate directly; no temporary legacy owner. Its authority names actual current
boot/PID/start/argv/cgroup/archive. Initial mailbox tickets/witnesses do not claim owner exit or old binding.

Scope is explicitly isolated-synthetic. Future working-identity transfer requires an additional fencing/
custody proof; these controls must not be represented as production migration authorization. The
synthetic preparation belongs only to tests, never to backend apply. Missing inputs fail read-only.
Linked continuation has its own type; old replacement/resume schemas remain strict.

Local33 journal/entry/rollover checks pass. An attempted wider local selection fails collection because
host Python lacks RNS; no runtime pass is inferred. A dedicated exact-source CI fixture exercises real
root/systemd, an unprivileged support UID, existing nonempty store, guarded entry, independent IPC and
closed-first mailbox, including lost responses after start, authority and mailbox effect. Its execution
is pending at this source checkpoint. Source-model tests alone do not establish those boundaries.

No new VM/package/application/reboot is claimed. LinuxData ext4 UUID remains
555f6113-dfe5-4df8-9ce4-7ea92be8c1b3;21144264704 bytes and19049128 free inodes at implementation precheck.
The prepared dependency materials and accepted dd50 VM/history remain unchanged. Next: finish component
qualification, then actual existing-input installer and offline contents/install/boot acceptance.

## After4bed: dependency materials and first-target boundary

Continuation of4bed80c01007c3102ac250dbf7238194a790620b. Accepted application/native source remains
dd50f5377727172b6da5cd1bffef43b808ffceb4. **Not an installation/package acceptance.** No working service,
Docker object, business mapping, historical receipt, accepted/failed VM or reservation was modified.
No cleanup helper was rerun. No new guest VM, installer/apply, application acceptance or reboot ran.

### Actual bytes, not host substitution

Private material/evidence root:
`/mnt/data/fc-lab-storage-20261129/results/offline-package-after4bed`.
`verified-materials/runtime` holds a read-only acquisition from the accepted guest;
`verified-materials/images.tar` holds the selected FC-only image closure. This directory deliberately
has **no claim to be the finished installation payload**; live unit observations are acquisition
evidence, not portable templates/authority. Source/component provenance is retained separately.

The stopped accepted overlay is exported read-only, with its existing backing opened read-only.
Ext4 is read without mounting/replay or running guest code. The clean base is inspected the same way.
The initial FUSE mount refusal did not alter the disks; the subsequent NBD reader uses only read
requests and checks the export's read-only flag. Inspection-tool dependencies are isolated acquisition
tools, not implicit delivered/runtime dependencies. No apt/pip/download operation ran in a guest.

- Interpreter is the guest's Python3.14.4, SHA256
  `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`.
  `pyvenv.cfg`, absolute/relative links and venv script shebangs resolve in the **virtual guest root**,
  never against the owner's `/usr`. Stdlib/extension bytes are included in the acquisition.
- Actual distributions: cffi2.1.1, cryptography46.0.7, lxmf1.1.1, pip25.1.1, pycparser3.12,
  pyserial3.5 and rns1.5.1. All768 hashed RECORD members verify. The new snapshot version check is
  explicit; it does not rewrite the broader repository provisioning lock or claim it matched before.
-86 ELF objects have closed `PT_INTERP`/`DT_NEEDED` edges in the acquired root. Unsupported search
  paths, wrong architecture, link escapes/loops and missing libraries refuse rather than using host
  loader resolution. Acquired native shared-library bytes also match the clean base's bytes.
- The observed guest is Ubuntu26.04.1 amd64. Its installed package inventory records
  Python/stdlib3.14.4-1ubuntu0.2, libc6=2.43-2ubuntu2.4, systemd/libsystemd0=259.9-0ubuntu0.1,
  libseccomp2=2.6.0-2ubuntu5, iproute2=6.19.0-1ubuntu1.1, iptables=1.8.11-2ubuntu3,
  nftables=1.1.6-1 and util-linux=2.41.3-3ubuntu2.2. These are observed dependency/version inputs,
  not a completed executable target-prerequisite gate or an assertion of compatibility with other OSes.
- The root contains2826 regular files/274356610 bytes and143 links, including private unit/OS
  inventory. These figures are acquisition totals, **not** final package size or runtime footprint.
- Selected FC-only OCI export:186859520 bytes, SHA256
  `fb5d1135f0db3156fe21ce1f43da9e20b85e20a8a54182fac89e12021149b7d9`.
  The existing image verifier checks the unchanged three roots, selected manifests/config IDs,
  layer digests and diff IDs. Root/config identities remain distinct. Non-amd64 closures are not
  delivered/qualified; Engine import of this new reduced export has not yet been exercised.
- `package_system_python.py` retains its locked-distribution collector; its RECORD byte check is
  reused by the new non-executing snapshot reader. RECORD verification is kept separate from
  interpreter, link, ELF/native and eventual installed-unit closure.

21 focused checks cover shared RECORD behavior, version/missing-distribution refusals, virtual-root
link resolution, metadata/site symlink escape, bounded regular-file reads, malformed ELF edges and
the existing selected-OCI corrupt/missing/ambiguous-blob checks. The metadata-parent link case prompted
a narrow reader hardening after the first source checkpoint; it is not a change to accepted application
code. Stdlib presence is checked against already hashed regular members, venv configuration uses the
same bounded/no-follow reader, and duplicate RECORD rows refuse. No full runtime, native publisher,
Android/B qualification or new large VM was manually repeated.

### Concrete installation boundary

`support-first-authority-refusal.private.json` binds a controlled negative probe to the real pinned
baseline archive and candidate. The clean base is separately observed to have no FC `/opt` entries
or FC systemd units. The probe models an inactive target service; **it is not claimed as a native
systemd/VM execution result**. `control_ha_support_replace.prepare` refuses `LEGACY_UNIT_STATE` before
creating its controller/participant/artifact; the existing synthetic sentinel is byte-preserved.

The guarded replacement entry requires a running target worker and then binds its PID/start/source,
legacy IPC and unit state. `control_ha_support_resume.prepare` instead starts from admitted predecessor
history. Neither entry alone is an initial admission API accepting only a closed store/key and target
configuration. `application_arm.py` only arms an already-populated lab. The fixture's
`application_support.bootstrap` can initialize store/key/demo records and fixture mailbox state;
shipping it as the missing installer would violate the existing-input contract.

Consequently **no real installer has been delivered in this checkpoint**. The unresolved engineering
row is first-target support admission: create target-bound authority/generation using existing data,
with a durable interrupted/repeated bootstrap contract and independent mailbox acceptance, without
copying old authority or weakening accepted replacement/resume guards. This is not missing disk space
or a request for another global permission. Subsequent unit/config dependency closure must use that
real bootstrap entrypoint; today's live drop-ins contain generated predecessor-specific paths and
must not be copied as portable installation units.

### Gates and next action

Mount/UUID/ext4 and current capacity are checked before acquisition; no large VM disk is allocated.
The previous3036676096/8388608000-byte screens remain capacity screens, including2GiB reserve once;
they do not override the open software/installer gate. Final measurements and exact-source CI are
recorded below. All prior dd50 runtime/native/VM receipts remain accepted
in their original scope; no historical failure is explained or rewritten by this work.

### Final material readback and resource accounting

Dependency-reader source: `df1930bfb002d76d15ef0bb8249be17a3a60ac96`; accepted runtime remains dd50f537.
The hardened reader is copied to a separate private directory and invoked with isolated Python from
`/tmp`, against the relocated runtime. Its result is equal to the earlier independent original-guest
readback. Final re-reading verifies2826 regular files,143 links and the selected image archive again.
This proves acquisition/relocation, not self-contained executable installation.

Private `final-readback.private.json` SHA256:
`3fae98a7068fe8fed66b6782ed73477468fd4975df361fb892001a86430d2534`.
Relocated dependency receipt SHA256:
`faa129d3af8fc22241a57087779e564c5381d9ffa955a83db6906913c87f5e43`.
Controlled first-authority refusal receipt SHA256:
`e6b8ffe0bc5eda1b3153d7387f5f28f1aa122fc8bd986e3d3e327c9e57224927`.
The refusal is a missing first-enrollment implementation boundary, not a defect in the accepted
replacement protocol or a failed new VM installation. No new installation was attempted.

| Measurement | Bytes / result |
| --- | ---: |
| LinuxData available before acquisition |21629607936|
| LinuxData available at final material readback |21147222016|
| Retained private staging, allocated including tools/evidence |480616448|
| Runtime regular bytes + selected archive |461216130|
| Assembly/contents screen headroom |18110545920|
| Offline install/boot screen headroom |12758614016|
| LinuxData free inodes |19049145|
| System `/` available at final readback |6782566400|

No cleanup was performed. The staging allocation is not a measured installation/import/VM peak.
The observed filesystem delta includes metadata and other concurrent filesystem activity; it is not
identified with the sum of file bytes. No guest growth, new reservation or full software/guest preflight
is claimed. Both private read-only NBD exports are stopped. Protected overlay/backing identity,
size/allocation and mtime match their pre-read values; whole-file hashes were independently acquired.
Production before/final compare preserves all177 objects, three healthy FC/174 inactive, exact
IDs/images/commands/configuration/normalized mappings and network attachments, StartedAt/restart counts.
This nonprivileged final compare does not claim a new root filesystem identity audit or new IPC test.

Local exact-source checks:21 PASS/13 deselected; public-source guard4565 entries/zero blocked;
whitespace check PASS. All automatic CI on **df1930bfb002d76d15ef0bb8249be17a3a60ac96** completed SUCCESS:

| Workflow | Run |
| --- | --- |
| phase0 |46294877209|
| Linux control preview |46294877201|
| Android Friends readiness wire contract |46294877198|

No manual unchanged Android/B/VM qualification was dispatched. Earlier source checkpoints161ab646 and
48f361ef retain their own receipts: phase0/readiness succeeded, their Linux runs were cancelled when a
newer source superseded them under workflow concurrency. They do not substitute for the current PASS.

The finite private evidence index contains3168 file/link entries and is checked from `/tmp` by a
separate reader. Index SHA256:
`ed9a703430b408daf84b3c14f160df41eb1ee4ce97dc778dd56e0d1fad6af8fa`.
It covers acquisition tools/results, exact reader copies, the selected archive and source/CI receipts.
The index and its readback/delivery receipts are explicitly excluded from their own file set.
It is an evidence index, **not an installation manifest**. No verify/install command for a complete
payload is advertised because no complete installer or installation payload was delivered here.

**NEXT:** implement and qualify the first-target support admission boundary above, then finish the
existing-input installer and the one authorized clean-base offline install/ordinary-boot scenario.
Directory payload completeness, independent full-package contents verification, actual offline use,
production impact/installation, fleet kit/custody/state restore, HA-02 and onboarding remain open.

**Capacity successor afterb09cb7d2:** the separately authorized cleanup is complete. LinuxData now has
21630189568 bytes available: both3036676096-byte assembly/contents and8388608000-byte offline install/boot
screens pass, leaving18593513472/13241581568 bytes. See the
[executed storage report](2026-11-29-build-storage.md#completed-expanded-cleanup-afterb09cb7d2).
The old refusal and preparation receipts below remain historical evidence, not current capacity blockers.
No package was assembled or installed in the cleanup iteration; dependency/installer/content/offline-use
gates remain open. Recheck capacity immediately before allocation. Do not rerun the old cleanup command:
its original refusal and the separate completed successor batches are preserved.

Continuation of `0299a55a2677002617e180b9863c4af1070d2f29`; application/native source remains
`dd50f5377727172b6da5cd1bffef43b808ffceb4`. **No installation package or offline execution PASS.**
The accepted VM, its reservation/backing and evidence were not opened for installation.
Its113.473881s/169.631979s continuation/ordinary-boot acceptances remain valid and separate.

## Verified existing inputs

The existing strict cleanup-successor reader verifies177 objects/3 selected FC/174 inactive;
historical207-object verification and UNKNOWN fields are not rewritten or reactivated. A fresh read-only
Docker snapshot matches all177 IDs, commands, configuration, normalized mounts/network attachments and
storage descriptors. Three FC remain healthy with unchanged StartedAt. No new privileged backing/IPC
observation is claimed, and no Docker mutation, host-service restart or VM launch occurred.

The existing OCI verifier re-reads the614546432-byte original export and verifies the three selected
linux/amd64 closures: roots/platform, manifest/config identities, blob hashes, layer diff IDs and shared
layers. Unique selected blobs occupy**186807552 bytes**. The519382528-byte uncompressed layer-stream sum
is **not** runtime footprint. A separate preparation reader re-hashes the selected blobs/source/base
inputs; this does not verify a newly assembled package.

| Role | Selected manifest SHA256 | Imported config SHA256 |
| --- | --- | --- |
| Publisher | `35158514371e2a321643dbfe4b64b9a87a9b85b32228a5184d2c95e3b8ac19e8` | `113bfda41d74bbda7b3cb173e4ad4eeda721a7e172b2b95980c8723e3e249c32` |
| Console | `3af9fbf95b36b33f1c0414ac41b84687f502391e311ff0bc35658cbf50da5cb1` | `c9033067845347fc8e5dbe7c3fe83f5402c3de6b6c04e4a9a6d1eca05dad10b5` |
| PostgreSQL | `7456ef82e5f5bc43d997f4781bbd7c0d6389bff397564649a356e206ba473aee` | `1bea307dfb3ee30541a7acf7de14b58bcd6948da98e5d31a04c627c4d35ec64b` |

PostgreSQL's selected manifest is beneath root
`18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73`.
Other roots equal their selected manifests, **not** their config IDs. A new importer must preserve this
mapping rather than require manifest/config equality across stores.

## A/B/C contract draft

This is a requirements/dependency projection, not a deployable manifest. Capsule hashes and native ELF
candidates are recorded privately. A host candidate is not substituted for an accepted guest component.

- **A — delivered software:** three image closures; dd50 application/lifecycle/ledger/deadline and
  cold-boot/AuthZ/cgroup helpers; accepted support worker/handoff/replacement/mailbox/collectors;
  Engine29.1.3/CLI/containerd/shim/runc/proxy/init; Python interpreter/stdlib/extensions/locked imports;
  units/timers/templates; verifier, install-existing-inputs/bootstrap/recovery/readback and instructions.
  Host dockerd matches the accepted binary hash. Other executable/Python environment bindings still
  need comparison with the accepted guest inventory before delivery; no accepted component was rebuilt.
- **B — proposed base OS:** narrow Ubuntu26.04 amd64/glibc ABI, systemd PID1/delegated cgroupv2, procfs,
  overlayfs/tmpfs, namespaces/bridge/veth/netfilter; systemctl, shell/coreutils/date, mount/util-linux,
  iproute2 and required iptables/nft path. Observed ELF edges include loader/glibc, libsystemd,
  libseccomp, libnftables+mnl+nftnl+xtables/jansson/gmp; Python libm/zlib/expat and extension dependencies.
  Exact versions/ABI checks remain pending. No apt/pip/pull/download fallback or implicit OS dependency.
- **C — external inputs:** existing PostgreSQL cluster/ABI/ownership; console native state, capture
  gates, aliases, publisher token reference and all accepted binds; support persistent store/key and
  collector credential/config references; explicit target mappings, UID/GID/access and quiescent prestate.
  Missing inputs must refuse before mutation. Working credentials/HA key/old authority/boot/PID bindings/
  capture lease are not software payload. `application_prepare.py`, `seed_demo` and `vm-reader` remain
  lab-only; no demo substitution or automatic enrollment of inactive objects.

Concrete remaining rows: accepted **`/opt/basic-python` interpreter/venv/native closure**, installed
units' complete ExecStart/ExecStartPre/WorkingDirectory/environment references, and a fresh existing-input
installer. The lab arming script reads an existing `/opt/fc-application`; it is **not** that installer.
These gaps are recorded rather than masked by reuse of the populated accepted VM.

## Separate export/packing/verification capacity

LinuxData `/mnt/data`: ext4, UUID`555f6113-dfe5-4df8-9ce4-7ea92be8c1b3` verified. Initial free2684837888
bytes; independent preparation readback2676584448 bytes. No cross-filesystem sum or old VM preflight reuse.

One bounded proposed sequence uses a directory package, relocated on the same filesystem for the separate
reader, without a second extracted tree/archive. A new overlay would use the existing **clean Ubuntu OS
base**, SHA256`7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9`, not any accepted/failed
FC disk. Only the finished package would be shared read-only, with external egress disabled and no
checkout/capsule/prior image store/origin share. No disk exists for this plan. The clean base's prerequisites
and absence of FC state still require verification before launch.

| Stage | Concurrent additions, bytes | Total with reserve |
| --- | --- | ---: |
| Direct assembly | package805306368 + scratch16777216 + ancillary67108864 |3036676096|
| Relocated contents/dependency reader | same directory and bounded streaming scratch |3036676096|
| Isolated install/application acceptance + ordinary boot | package805306368 + overlay5368709120 + ancillary67108864 |8388608000|

Each total includes preparation reserve2147483648 **once**. Peak is the maximum, not the sum of stages.
Existing archives/capsules/OS base are read in place. Image import and installed software are inside
the guest overlay, not additional host allocations. These are enforced planning ceilings, **not measured
finished-payload size or installation peak**. A dependency closure exceeding a ceiling refuses before
allocation and requires a new calculation.

Guest allocation caps: two generations at1792MiB each, installed native/Python/support512MiB,
OS writes256MiB, synthetic data128MiB, evidence64MiB, QCOW metadata128MiB. Total4898947072 bytes,
plus469762048 cap headroom within5GiB. Separately require512MiB guest free/24GiB virtual capacity.
Prior measured generations1734606848/1734553600 motivate the ceiling, not a fresh-install guarantee.
Keep-size reservation, RO backing/QMP, RLIMIT_FSIZE and CORE=0 are mandatory. This is not a portable backup.

**Capacity FAIL:**8388608000 required versus2676584448 available: **5712023552 bytes missing**.
No package/export/import/stand started; actual new installation peak remains unmeasured.

## Finite authorized cleanup: prepared, not applied

Reviewed exact cohort under `state-client-build/linux-candidate-l032-20261025`:
`build-1`, `build-2`, `build-3`, `build-4`, `build-final-1`, `build-final-2`.
Only54 generated staging files at least1MiB qualify, each byte-identical to a named member of its retained
final `.deb`. Allocated total**1201872896 bytes**. All final DEB/AppImage/tar hashes match delivery receipts;
12792 retained files/symlinks (including sources, JSON, logs/receipts) independently verify. No whole build
tree, JNI locator, AVD, LocalHistory, dependency environment, Docker object or VM payload is selected.

A pinned helper was offered through a separate local Ptyxis/sudo terminal. Local sudo exited without
running the helper: no deletion intent/result. The idle wrapper was closed; **no delayed deletion remains**.
No password was collected. Root-wide current process/reference checks therefore remain unpassed;
all54 candidates remain. Actual cleanup/free-space gain: **zero**, not the potential1.20GB.

Owner-local retry of this exact batch (refuses current consumers/drift):

```sh
bash /mnt/data/fc-lab-storage-20261129/results/offline-payload-20261129/cleanup-local.sh
```

Even full nominal reclamation leaves at least**4510150656 bytes missing**, before new evidence/background
writes. One concrete continuation is the same bounded plan with this authenticated batch **plus5GiB
additional free LinuxData capacity**, checked afresh. That is a capacity requirement, not permission to
reclaim protected data. No broader audit/cleanup, repartitioning or reservation reduction is attempted.

## Evidence and next gate

Private root:`/mnt/data/fc-lab-storage-20261129/results/offline-payload-20261129`.
`input-sizing.private.json`, `images-readback.private.json`, `successor-readback.private.json`,
`payload-contract-draft.private.json`, `capacity-plan.private.json`, the exact cleanup manifest,
`local-authentication.private.json` and `preparation-independent.private.json` distinguish the claims.
The independent reader verifies **existing inputs and arithmetic**, not a new package.
The finite preparation snapshot contains20 files/8225310 bytes; its separate index reader passes,
index SHA256`a5e7e8672da4ca853cdd373a18961b3f2f48f2fd28fe8c001ca0fec74c21a581`.
Bounded allocated-size reconnaissance retains EACCES records as unknown, not deletion candidates.

No repository application/assembler/installer code changed; no unchanged runtime/Android/B CI repeated.
Private Python preparation helpers compile; docs receive whitespace/link checks. Source pins,
accepted VM results and historical failed operations remain unchanged.

**Single NEXT:** satisfy the8388608000-byte LinuxData gate (including the pending authenticated finite
batch), then close the enumerated dependency rows and implement/verify the real payload. Package contents
verification, offline install/use and its application acceptance remain **not run**. Production impact/
installation, encrypted fleet kit/custody/linked resume/source-host-free business restore, HA-02 and
onboarding retain separate acceptance gates.

Final result: «Подготовил VPS → указал IP, доступ и роли → запустил ввод → получил проверенный активный узел».
