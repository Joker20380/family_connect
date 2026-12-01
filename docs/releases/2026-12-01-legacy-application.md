# Legacy application continuation after74c4ec76 — partial qualification

No production change or window approval request. Feature worktree continues74c4ec7612979ca9dbf580f12cf334c65cacbf6f;
main remainsda94566acb770dc758a1e057f02bfef784585a75. Installed27fa/manifest36caf274 lifecycle stays DONE;
its immutable contents receipt and separate installation acceptance are not rewritten/retested.

## Executable scope

`control/application_legacy.py` implements an explicit `fc-legacy-application-v1` backend selected by
`support_backend: legacy-resume` in the installed application contract. Existing/default Initial
selection, synthetic declaration, Initial history and local empty-spool restrictions stay unchanged.
Configuration and target/package/mapping bindings, required controller source pins, original history,
authority and markers are rechecked. The private configuration path/hash must be the preparation
target's configuration. A proposal grants no authority.

Live `preflight` remains separate. Apply instead requires the qualified current cold operation,
new kernel and `Resume.absence` proving BOOT_CHANGED with empty unit/service-account census. It does
not demand the retired process remain alive. An immutable ordered operation ledger selects the last
actually accepted predecessor; incomplete previous-boot history refuses. Resume roots/participant
directories are new, old history and business state are retained. Completed repeat uses the qualified
observer, never completed Resume.run. SSH unknown becomes reconciliation, not automatic reclosure.

`scripts/control_ha_legacy_mailbox.py` is a root, source-pinned remote endpoint wrapping existing
rollover prepare/activate. It validates retained ancestry, staging/manifest binding, invalidation,
drain and independent actual readback; existing advanced/open generations are observed rather than
reclosed. Partial preparation is explicitly UNKNOWN, not permission to recreate. New process/challenge
is never copied into an old ticket. `control_ha_mailbox_rollover.active_arguments` fixes the newly
reproduced restart boundary: a prior in-process rollout's old argv cannot stand in for the actual
guarded command after restart. The current command is independently validated against the prior
allowed argv/restart_argv before becoming the transition plan's argv. Guards are not relaxed.

Application support, bootstrap and independent reader explicitly select this backend. Legacy normal
acceptance uses source-witnessed notification replay, not synthetic job count or an unconditional >=.
`application_legacy_notifications` replays the real Notifications.ingest on a read-only in-memory
model, checks exact derived jobs, original identity/payload/expiry, cursor, thread/revocation state,
terminal/retry floors and actual message/request/job bindings. It never dispatches or opens a store
writer. Existing known-public/blocked/terminal jobs are not recast as undelivered synthetic jobs.

`application_legacy_collect` renders normal root oneshots with unchanged25s budget and20s timer cadence,
FIFO admission and the existing mandatory collector Gate/pins spanning publication. Alias references
are explicit; normal manual collector fail-fast is unchanged. An immutable authenticated-source
witness precedes atomic publication. Lost publication completion is accepted only from actual already
applied state; unapplied/expired/ambiguous pending remains a safe refusal, not replay permission.
Application progress waits within the existing deadline for source application, never accepts a job
count alone. These root timed cycles are **not yet run in the full legacy installed scenario**.

## Qualification matrix

Exact `ca77ac41c1d8bc04efad086d739b3c6dd5d4fcf4`:32 new-boundary PASS/0 skips109.77s,
including5 actual native/SSH cases (`legacy-ca77.xml/log`), after the FIFO retirement correction.
Subsequent source review caught the legacy renderer looking up Initial-only `source`/`python` fields:
`legacy-render-before.log` preserves the deterministic KeyError. Rendering now selects the pinned
controller source tree and one common configured interpreter, preserves aliases and unchanged timer
cadence, rejects a differing interpreter, and does not reread a different configuration mid-render.
New regression plus adjacent suites123 PASS/0 skips (`source-render-final.log`). Initial installation
continues to reject legacy; this does not implement a dedicated stage or authorize installation.
The renderer itself is included in legacy source pins. Exact successor CI is tracked separately.

| Boundary | Implemented | Actually run / result / scope |
| --- | --- | --- |
| Preparation/live preflight | Existing separate API | Historical648ae28 native PASS; not remote writer/application acceptance; not rerun merely for reporting |
| Cold retirement guard | Yes | Four targeted rejection cases; live native predecessor also refuses through real absence; cold selection in positive native tests explicitly substituted |
| First legacy transition | Yes | Native support + separate mailbox process + pinned OpenSSH loopback, genuine Handoff then Resume history; PASS |
| SSH response loss | Yes | Remote forced-command exits after actual generation/open effect without returning JSON; replacement local controller observes/reconciles; PASS |
| Controller death | Yes | Actual forked controller exits before remote call, after generation effect and after Resume effect; fresh controller completes, PASS |
| Same operation | Yes | Stable authority/generation/job identities and original history; completed repeat sends no Resume; PASS |
| Subsequent selection | Yes | Modelled next boot with actual clean native process exit; selects latest accepted legacy root, new process/generation; PASS, **not actual reboot** |
| Observed restart form | Yes | Same manifest/generation, new native mailbox process/challenge, consumed=null/CLOSED, OWNER still live; stale opening and new writer refused; legal absence/reclosure/advance recovers fixture; PASS |
| Notifications | Yes | Real known-public enqueue/request/message binding, blocked/expired state, replay and corruption refusals; PASS component scope |
| Remote production endpoint | Yes | Protocol tests + existing rollover unit tests; native transport tests use a constrained loopback fixture endpoint with the same GenerationControl/active-command guard, **not root production endpoint acceptance** |
| Automatic collectors | Source hooks/rendering exist | Root mandatory gate/system+user host integration and actual automatic cycles **NOT_RUN** |
| Independent application reader | Legacy branch exists | Independent authenticated support observer + private semantic readback run; full PG/console/publisher/timer reader **NOT_RUN** |
| Production installation/transition | No qualified package | Old Initial staging explicitly refuses `INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED`; dedicated legacy staging still required, **NOT_RUN** |

Local new-boundary matrix29 PASS/0 skips, including5 native/SSH scenarios (95.09s total suite time,
not downtime/RTO). Earlier native matrix5 PASS95.40s. Targeted source/Initial/regression89 PASS.
An attempted test selection referenced a nonexistent diagnostics filename: NOT_RUN, retained; corrected
selection above ran89. No historical failed operation is rerun to relabel it PASS.
Native development failures are retained: missing genuine Resume predecessor file, generation source
layout, startup argument shape, fixture filename collision, wakeup-before-ready and the real validated
running-argv/restart boundary. Every attempt uses new isolated roots; no old accepted proof repair.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/legacy-backend-after74c4ec76/`.
`legacy-final.xml/log`, `native-seventh.xml/log`, `source-third.log`, all earlier native failures,
private OWNER/NL1 diagnostics and the retained native roots identify scope and source bytes. No keys,
actual messages or private exports are committed/uploaded to CI.

## Bounded OWNER/NL1 facts

One targeted observer/system collection plus one journal interval around the discovered start. Boot
`4eed71cc-19ed-4351-8042-33e4d3931b9f`; MainPID1966477/start273889580; InvocationID
`1d340b9396614089be6a8ad714fb3103`; NRestarts1. Journal11:58:34UTC records kernel OOM kill,
MainProcess SIGKILL and result oom-kill; restart-on-failure and start11:58:40UTC follow. Unit reports
768MiB memory peak/540MiB swap peak. **Why memory grew, whether host-wide pressure contributed and
the historical initiating cause remain UNKNOWN**; no broad search or repair followed.

Effective source/unit/interpreter pins match. Current ticket retains accepted generation/manifest/
support identity/OWNER-plan bindings but not process/challenge. No current-manifest reclosure seal;
consumed=null, CLOSED/HELD, invalidated=false, drained=true, target work0, denied61. Qualified normal
observer refuses OBSERVER_REMOTE_BINDING. Thus selected support new-link admission is closed;
healthy containers/local IPC do not establish joint acceptance. Whole-VPN failure is not established.
Query-only remote spool count0, UID996/GID982 on retained backing; counts do not prove historical
delivery/settlement. Local accepted operation/history/authority are retained, not newly accepted.
Existing recovery contract needs proved predecessor absence plus invalidation/drain/new generation,
new process authority and independent readback. None of those production effects were performed.

## Linux and other mandatory gates

Runtime source `76bcb284fccc64a8e666d46a333e4c802acf5b82`: HA-native46712493501 PASS362+28+32,
zero skips, artifact15524201931 SHA256
`8f5f6e54868a5b35ea4fdb4b147f7faa9f62be95ee08c9b3d33ab1cddefd1004` downloaded/verified.
Full root-installed application acceptance remains NOT_RUN despite that component result.

The same source's Initial46712493452 fails8/9 jobs (reconciliation passes); phase046712493765 fails
both full pytest and failover build. The concrete regression is `AttributeError: Driver.legacy` in
Initial fixtures that intentionally bypass __init__. No runtime behavior is repaired with an implicit
fallback: the five fixture constructors now explicitly select the unchanged Initial backend. Local
addressed119 PASS/21 explicit root/native skips (`initial-fixture-backend-final.log`); root cases remain
mandatory CI. Full phase0 standard37FAILED/10386PASS/1019skip; failover37FAILED/10382PASS/1023skip;
all37 failure IDs use this missing fixture attribute. Downstream failover checks were skipped, not PASS.
Original artifacts retained under `linux-fd-after74c4ec76/phase0-full-76bcb284/` and
`phase0-failover-76bcb284/`; failed operations are not rerun or rewritten.
Linux46712493473 also failed with the same37 IDs; render/build/extracted stages were skipped. Its
artifact15526241960 SHA256 `445c0ab3f6285bf882b14d24b2de9614cf2f53603cd64130850901c44197c5d5`
was retained before pushing the fixture correction. Earlierdae5/ca77 Linux runs were cancelled by
substantive source updates, not accepted; their terminal summaries remain retained separately.

Latest addressed source/regression pass:105 tests/0 skips (`source-fifth.log`), including collector
startup-cycle prevention, rechecking notification history on completed normal observation and explicit
read-only SQLite connection closure. Earlier89 and native29 results remain scoped to their snapshots.
The additional native30 pass retained in `legacy-source-final.xml` overlapped subsequent local source
edits; it is supplementary development evidence, not an exact-final-source qualification receipt.
Exact final source must pass the newly expanded HA-native matrix and mandatory Linux workflow.

Source71711698 strict FD identity guard committed/pushed; original648ae44/45 artifact unchanged,
historical identity UNKNOWN. New full Linux46701664811 reveals delayed disposal of four prior-test
SQLite descriptors: registry.sqlite from pseudonym test and access.db/legacy.db from readiness tests.
43 descriptors unchanged; these are not chat sockets. Transaction contexts do not close SQLite
connections. The two owning test modules now explicitly close connections while retaining transaction
commit/rollback. Immediate retained-reference regression assertions fail19/19 before correction;
afterward exact context109 PASS/0 skips and wider context526 PASS/52 pre-existing system/root skips.
All28 public-guard baseline/final FD identity pairs match;84 snapshots contain no prior-owner DB FDs.
Worker/finalizer traces retain completed work before the guard. No tolerance/GC/sleep. Evidence
`linux-fd-after74c4ec76/sqlite-lifetime-fix.json` SHA256
`ba915ecb69ddebe7944e7dc93e5ca0b8b0c5ecf7d9512d23cbfb9b336b25ae40`.
Candidate46701664718 PASS is **not** the full render/build/extracted-runtime gate. A new complete
Linux workflow is required after this substantive fix; a later PASS cannot explain original44/45.
Separate phase046701664529 failed FIFO ordering with INITIAL_CONTROL_FILE,10388PASS/1FAIL/1018skips;
cause not attributed to the FD fix and guards/deadlines unchanged. These original failures remain.

### Bounded FIFO retirement correction afterdae5b2f2

Source inspection identified terminal ticket unlink outside the scanner's queue mutex. A new real
two-process regression holds that mutex, opens the holder's ticket, requests normal completion and
observes the same inode's nlink change1→0 underneath the scanner. Original source fails deterministically
(`fifo-retirement-before.log`). This proves an unsynchronized retirement boundary; the original CI
artifact has no failure-time inode trace, so it does not retrospectively identify its exact syscall race.

Cleanup now attempts the same mutex **nonblocking** before unlink. If a scanner holds it or the original
deadline has elapsed, completion closes the ticket lease and leaves its unchanged file for normal locked
stale-ticket reaping. No waiting/deadline extension, pid-only absence inference, link-count tolerance,
guard suppression, admission reordering or manual-mutation change. Primary exceptions are retained if
cleanup also fails. The controlled regression and a hard-link-refusal regression plus all addressed
admission cases pass17/0 skips (`fifo-retirement-after.log`). This source is not installed27fa and
receives separate CI; that immutable installed result remains DONE. New full CI is not a rerun of an
old failed operation.

## Final-source CI ledger

Qualification source `33ced2a350ca21668d835e629a49b0262db7a317` changes only five Initial fixture
backend assignments and documentation relative to runtime76bcb284. Source76 runtime, HA workflow,
native tests and their imported fixture inputs are byte-identical; HA46712493501 is reused only for
that explicit unchanged component scope. Likewise publisher46710236830 atdae5b2f2 passes and its
watched runtime/workflow/fixture inputs remain unchanged. No manual dispatch of unchanged components.

- Initial46719877506: SUCCESS, all9 jobs,271 tests/0 skips. Core133, reconciliation49, timer kernel37,
  live23, timer application4, collector19, admission feed/initial/final2 each. Nine downloaded artifact
  ZIPs and every XML/receipt verified; all receipts bind33. This is Initial regression acceptance,
  **not** legacy automatic collector or installed27fa reacceptance.
- Initial receipt `linux-fd-after74c4ec76/initial-33ced2a3-all-nine-receipt.json`, SHA256
  `386fce26dc3a89c2dfd848e7642786c79d9714329ec9fb2f9e40439d9b7abd40`.
- Readiness46719877083: SUCCESS.
- Full Linux46719877336: SUCCESS, real full pytest, GTK render, build, extracted runtime outside
  checkout and extracted GTK stages all SUCCESS, not skipped. Standard10423 PASS/1019 skips;
  root258 PASS; snapshot98 PASS; native210 PASS/158 skips; full context coverage true. These full-suite
  context skips are distinct from the separate zero-skip HA/Initial qualification matrices. Three
  artifacts downloaded/verified;35 preview-manifest hashes and six-file desktop archive checked.
  Receipt `linux-fd-after74c4ec76/linux-33ced2a3-terminal-receipt.json`, SHA256
  `104951b61935214eb20450249926b8567b3e12bc6d697f42e5cdee9516b0c017`.
  Complete uploaded pytest logs and exact raw job steps retained; complete raw Actions job log was
  unavailable through local authentication. Successful render/extracted steps are evidenced by the
  job receipt, not a claim that the missing complete raw job log was recovered. No release/install.
- Phase046719877460: SUCCESS both jobs; full pytest and Cargo, Docker build, provision, failover,
  auth, offline, revocation and cleanup actually executed successfully. Full pytest context counts
  match Linux. Docker BuildKit clipped its internal build log at2MiB, so no complete Docker-internal
  pytest count is claimed; the build/downstream step receipts prove their execution and success.
  Failover artifact15527703746 SHA256
  `65f979b8357988df734128d1a9ee8dbdae82d55b3d8f7657621145b18dddf417`; full artifact15527349953
  SHA256 `1822a8c10057cab1cdcf48e18fd31862b4032ee47a781c5a71e6bc9567d10e6b` downloaded/verified.

Consolidated receipt:
`/mnt/data/fc-lab-storage-20261129/results/linux-fd-after74c4ec76/ci-33ced2a3-terminal-summary.json`,
SHA256 `03c99f887781dbf6f397ae2aa842c44670a20a6c2bb2aad9198eee4d81d78808`.
Reuse input ledger `ci-33ced2a3-component-reuse-inputs.json` SHA256
`8ec952c261de6437dd8ab060c8b3cb7151d6224da39d5c8561bee00c09c3aecb` verifies335 scoped HA inputs
and25 publisher inputs unchanged. Publisher artifact15521476087 SHA256
`992b9e3a5337d675d092ab1cf50b5f739636dc7b174824ae65b293e3aec06e2a` retains122 unit PASS/0 skips
and8 native cases atdae5. Neither unchanged component is mislabeled as newly run at33.

Native evidence index `legacy-backend-after74c4ec76/evidence-native-final-index.json` SHA256
`ab5179b591a4892f08cf5160c0a1e4bec3008666ceed89531bc8098fb01ef95a` retains failures, private
diagnostics and source-qualified stand results. Only the newly created loopback sshd was stopped;
its temporary authorization was removed and private fixture archives retained. No production service
was stopped. Final documentation changes do not alter the tested runtime/fixture sources above.

## Remaining production gates

Dedicated root legacy staging and real root remote endpoint/application integration; actual timed
system/user collectors and independent full application reader; reviewed successor
package/configuration/target hashes; Ubuntu26.04 vs pinned26.04.1 profile contract (not claimed ABI
incompatibility); independent management recovery; per-filesystem new runtime/staging/retained-old/
growth budget and retention contract. No GC is implemented by saying current+one-prior.
Current production normal preflight still refuses the unbound OWNER/NL1 link. The native restart test
had a proposal accepted before its controlled restart; it does not manufacture a new normal proposal
for today's already-refused production state. Its sanctioned recovery preparation/retirement contract
also remains open. Passing current CI is not production successor-package or installation readiness.

Native stand budget was separate from VM capacity: sampled /tmp free14603141120 bytes, budget512MiB
disk/1GiB memory; extracted sshd tools3440114 bytes, standalone loopback user daemon, no installed
sshd service or production system changes. Small stand does not consume protected27fa/6f or reserved
VM backing. It is not a measured runtime storage peak or a new VM/reboot qualification.

177/3/174 remains the last confirmed production inventory; only3 FC may be newly enrolled,174 inactive
objects untouched. MicroTrader excluded. No production reboot/restart, Docker/containerd/FC mutation,
AuthZ/interlock arm, generation/authority change, capture, safe or HA-key change. Recovery never
restores an old business snapshot or simply starts an old writer after a future cold/generation effect.
Installed27fa DONE; HA-02/kit/custody/source-host-free restore/onboarding remain open.

**One next step:** finish and qualify the root-installed legacy application boundary (dedicated stage,
normal automatic collectors, independent full application reader) on a separate target, not production.
