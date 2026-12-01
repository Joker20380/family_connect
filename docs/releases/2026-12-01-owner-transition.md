# HA-02 OWNER transition — preparation component, not production readiness

Continuation of7219aa53 on the existing feature branch; main da94566a is preserved.
Installation acceptance of source27fa5a682aa1cad3680a06cec1d4427907582521 /
manifest36caf2746345499849f322cd2f2dd720a8da149c23ebde14b356534098ba084b remains DONE.
Separate installation-acceptance.json rehash1460ad7d0c2dba7b55ad24a5e218842d254d35b1990a7700e72f77146010fd62.
The immutable contents receipt remains installation_qualified=false. No original installed tests,
VM reboot, package build, archive or cleanup was repeated. Pending branches keep component scope.

## Actual delivery

The new `scripts/control_ha_owner_transition.py` implements **read-only proposal preparation and
preflight**, using the qualified accepted-support observer. It binds existing entry/authority/history,
remote ticket/generation, source/package/configuration/target/mapping pins, identity/key anchors,
pending markers and durable continuity floors. No prepared plan grants authority. There is deliberately
no apply/stage/admit command. First production-shaped transition and subsequent boots remain
unimplemented: current application driver/reader/collector/notification paths still depend on Initial.
No scope string, synthetic declaration, local-spool substitution or quiescence bypass was added.

`docs/operators/owner-transition-packet.md` is a concrete **NOT READY** impact packet with exact live
baseline, private locators, preparation commands, required future sequence, management failure modes,
storage observations, timing limits and unimplemented contracts. It is not an executable installation
or recovery packet and is not submitted for production permission.

## Fresh read-only production findings

Installed argv/authority identify `/opt/family-connect-support/ha02-forward-20261127-panel01`, not a
directory-date guess. Archive621009b8, plan5eb719fb, UID997/GID980, current mandatory collectorb7f4cbd2
over recorded192343eb are retained. The qualified8b observer fails `OBSERVER_REMOTE_BINDING`.
Separate authenticated readback confirms unchanged NL1 generation/manifest/identity/plan bindings,
but changed process/challenge, consumed=null, CLOSED admission and drained work0. Cause is UNKNOWN.
No Resume.run/prepare, generation change, reclosure or service restart was invoked against production.
First unclassified and later classified observer refusals remain private evidence; none was rewritten.

Read-only store observation:22 records/12 messages/27 pins, sequence549486, cursor/highwater4,
one blocked notification job; original expiry and4 revoked bindings retained. Original plan33 markers
are distinct from the current724 pending-directory records. No historical uncertainty was settled.
177/3healthy/174inactive Docker identity/configuration/backing/StartedAt/restarts match prior evidence.
Two exact FC bridges and loopback8765 remain unchanged. Current OS does not meet the unchanged
Ubuntu26.04.1 installer contract; management SSH startup is not proven. Details are in the packet.

## Qualification and evidence

Private root: `/mnt/data/fc-lab-storage-20261129/results/owner-transition-after7219aa/`.
Native fixtures construct real predecessor/forward-resume history through existing controllers,
with signed synthetic message insertion through Store.add and normal notification/job creation.
They never write fabricated accepted receipts. They use separate owned user-systemd services and
an in-process native mailbox channel adapter, **not remote SSH/NL1 or a cold-boot qualification**.
Target files in these tests are explicitly unqualified proposals, not accepted package manifests.
The matrix covers exact bindings/refusals, unchanged receipts/authority, nonempty history/job/cursor,
lost preparation response, replacement reader, UNKNOWN and continuity rollback checks.

Initial local harness failures (missing pytest/LXMF and incompatible combined hashed/plain lock
installation) are retained; dependencies were installed from control/identity and messenger lockfiles
in separate pip invocations, with pip check PASS. Earlier native16 and expanded25-case runs PASS;
the final marker-preservation extension and exact CI results are recorded in the continuation below.
Initial completed native matrix: **26 PASS/0 skips**,134.00s, `native-final.xml`/`native-final.log` at the private
root.17 real accepted-history preparation/refusal cases plus9 pure continuity-floor regressions;
signed message, existing job/cursor and byte-identical old receipts/authorities are checked. The
HA-native workflow now explicitly executes this matrix and rejects skips; remote CI was pending
at that source checkpoint, not inferred from the earlier27fa acceptance.
Exact source for that component is75cb236a9c889b839bb76885812611ff1260a11e; adapter SHA256
82db34a6b6dd0586795ce24fcefb1e419e972bb0eaa8803d39ae35fb4f27e98e. Private evidence index
3536cad5805f625a7a06afbaf65cbb964b26c49338134fd6e72c29117066bbf7 binds originals and all test inputs.
The addressed follow-up also refuses changed/deleted retained non-evolving business records and
qualifies an actual same-content/different-inode mapping substitution. Its complete local matrix is
**28 PASS/0 skips**,266.14s (`native-retention.xml`/`native-retention.log`);19 real-history cases plus9
pure floors. Adapter SHA2566d6eb251e13ac8ae48af23e7b86281fe13eed83a429c788ac46079f87a7ae253,
tests0eee4dcaae4d9a3bc520f372ee0eb1f72e4fa8fd6dae937617d3737299f168cb. An ordinary legitimate
retained-record change invalidates the proposal; it never becomes silent authority to accept new data.
No old operation/receipt is retried or rewritten. Follow-up source is
`648ae16a776b35760dd8700be19305a938f1e977`; exact CI evidence follows.
All gates are limited to preparation; no live-predecessor retirement/new writer/remote-generation/
automatic collector integration/full authenticated application acceptance is claimed.

### Exact-source native CI and retained original failure

HA-native46688500710 attempt1 **SUCCESS** for648ae16a:362 existing native tests PASS/0 skips,
747.477s;28 new preparation tests PASS/0 skips,90.241s;5 existing collector sandbox cases PASS.
Artifact15512655156 was downloaded to `native-retention-ci.zip`; its SHA256
`deb311eb00086bfd46e0e1cec8683e34a8e0de346e6f04b66216c8fc70cc1baa`, source receipt and both XML
counts were independently checked. Neither timing is a production transition/downtime measurement.
Readiness wire46688500847 also SUCCESS. Final phase046688500857 SUCCESS/attempt1: full pytest's
four contexts return0, cargo, Docker build/provision, failover/auth/offline/revocation and cleanup PASS.
Downloaded artifacts15511847643 (`phase0-tests-648ae16a.zip`, SHA256
`a78863180fd8f286c0e91d9bcd14825a3a5f3b0da4dc7e9ea8972eb1f29aeb62`) and15512418190
(`phase0-failover-648ae16a.zip`, SHA256
`79e0d2a0921dd01663c45f8bd1d732c9217cff5556bd72e8be103e279e38cd48`) independently rehash.

Linux46688500467 **FAILURE**/attempt1 in the full-suite standard context:10389 PASS/1014 skipped,
724 deselected/1 teardown error; root/snapshot314/native314 contexts return0. Error is
`clients/desktop/tests/test_chat_public_completion.py::test_control_completion_interruptions_are_bounded[prepare-deadline]`:
`no_public_resource_leaks` at line23 observes44 descriptors against baseline45. Its cause is UNKNOWN;
that existing desktop source/test was not changed. Render/interaction/build/extracted-runtime steps
were skipped, not accepted. No retry, guard/deadline relaxation or unrelated fix. Artifact15513282889
SHA256 `2d9931b72177b81465f85316966f5f3f7fc10b3a1fc89b57de56373f01907b5b` is retained as
`linux-failure-648ae16a.zip` with its original receipt and `linux-failure-648ae16a.log`.
Therefore the mandatory all-CI gate remains **FAIL**, independently of the missing full transition.

Original source75cb native46686708546 **FAILURE**,361 PASS/1 FAIL/0 skips,838.50s:
`test_forward_resume_new_process_retains_nonempty_queue_and_old_authority[True-True-True]`
fails reading a notification snapshot with JSONDecodeError; teardown LIVE_COMMAND_MISMATCH remains
in its diagnostic. Cause is not established. The new preparation step was skipped, not accepted.
Artifact15509714346 SHA256
`42a2581edc3733d1bdd9345bb5ef364d7fdc44a6b670ebda96198b472b81ce3e` is retained as
`native-original-artifact.zip` with `native-original-ci.log`. No rerun was requested; the648ae run
was already launched for the retained-history source change. Original Linux cancellation is not PASS.

Postcheck `production-after-summary.private.json` confirms177/3healthy/174inactive, unchanged
Docker configuration/backings/StartedAt/restarts and the same native support PID. Supplemental
panel GET `/login` returned404; the actual `/admin/login/?next=/` route returned200. Both observations
remain in `panel-route-observation.private.json`; neither is authenticated application acceptance.
Final sampled free space: root2592956416 and LinuxData3630145536 bytes, not additive. No new VM,
staging/runtime allocation, protected-data deletion, reservation reduction or production mutation.
Separate `evidence-retention-index.private.json` SHA256
`f717e11d3728dcd9849f1de7c25c5a23e6d0ba3d91c71426969068e124f6d203` pins38 retained evidence files,
the exact648ae native artifact/XML and the CI observations. It explicitly records all_ci_pass=false;
the earlier75cb evidence index is preserved, not replaced. Read-only proposal source pins are not a
complete transitive successor package closure. Documentation links and whitespace checks PASS.
The subsequent immutable `ci-final-648ae16a.private.json`, SHA256
`6cc78b3d3e024f51197585f6c1a16bd56f00f4e9d60fdb0255f46a46d0eab00c`, records all four terminal
attempt1 outcomes, source-bound receipts and artifact hashes without replacing either earlier index.

No product version, public artifact, installed runtime, safe or HA key changes. Source revert before
any future activation requires no business rollback; retain private evidence and unused proposals.
Never restore a stale business snapshot or launch old authority after a future cold/generation effect.
HA-02, production transfer, common kit, independent custody, source-host-free restore and onboarding
remain open. The next engineering step is the production-shaped legacy application backend and
remote-generation reconciliation qualification, with the current live binding refusal retained.
# Continuation after74c4ec76: Linux resource identity diagnostic

Original run46688500467/source648ae16a/attempt1 artifact and log retained unchanged. They record only
44/45, not FD identities; historical cause **UNKNOWN**, no lifecycle fix claimed. The strict public
completion guard now compares FD number→target/device/inode/mode and the existing worker identities.
Four regressions reject same-count replacement, addition, loss and unfinished owned worker. No
tolerance, sleep/GC, assertion suppression or production change. Python3.14.4 local targeted context
90 PASS/0 skips; wider desktop prefix480 PASS/52 existing system/root skips. Addressed strace/profile
case1 PASS shows client/server/listener closure, operation completion, admission join and watcher join
before the guard. Full required Linux render/build/extracted-runtime still pending, not all-CI PASS.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/linux-fd-after74c4ec76/diagnosis.json`,
SHA256 `219bb1dea5e42c7216b89949737e63761fd9a0bec4cb2f63865794f35ba6e37a`.
This is the historical diagnostic checkpoint; the executable backend and subsequent SQLite lifecycle
correction are recorded in [the continuation](2026-12-01-legacy-application.md). Installed27fa stays DONE.
