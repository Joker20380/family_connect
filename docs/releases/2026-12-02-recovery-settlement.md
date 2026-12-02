# 2 December — existing v1 retirement witness and publication consumption

## Successor75cbad43 — exact-profile root/CI PASS; decision packet READY

**Separate post-expiry operational readback16:47:13UTC:** both NL current leaf/CRL expired at
16:45:45UTC. Strict pinned direct SSH reads confirm unchanged profile hashes and expiry; no later
credential replacement observed. Earlier authenticated traffic is not post-expiry health evidence.
[New read-only receipt](2026-12-02-mesh-post-expiry.receipt.json). No recovery or service mutation.

Final bounded check at16:42UTC: exact-source Linux46917863013 SUCCESS (job completed16:34:18UTC),
including full-suite coverage, GTK rendering/interaction, build and extracted-runtime gates.
The selected engineering task is DONE; the concrete packet is READY for a separate production
decision, not authorized for execution.8 shell blocks pass syntax checking; independent service-account
commands explicitly include supplemental GID979 rather than assuming ordinary login membership.
Both protected backing hashes are independently unchanged after own-VM teardown. A sixth scheduled
MESH invocation3701ed7abefe415bb4ddca52027330ae fails at16:40:11.546756UTC with the explicit
REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED result; operation ID still unobserved, not substituted.
[Latest scheduled failure](2026-12-02-mesh-due-renewal-final.receipt.json) preserves the earlier
due-cycle and16:25 final-check receipts unchanged. Last checked leaf/CRL expiry remains16:45:45UTC /
17:45:45Brussels; this is an operational alert, not a due-renewal PASS. No production
stop/delivery/authority change or version change.

Source `75cbad43e46ddf2535b51c6db02f875b9540b5c8` on the existing feature is independently delivered
and qualified on a NEW bounded root/systemd/SSH overlay. Production remains unchanged. This source
adds exact root:9790750 output-directory and root:9790640 latest-output checks after the retained
4f2 fixture refusal. It does not relax validation or replay that operation. Original main da94566a,
cf9 root settlement/grouped replay,27fa DONE and arming PASS keep their accepted scopes; e825d35e UNKNOWN.

| Binding | Exact result |
|---|---|
| Explicit profile | `owner-production-collectors-20261202-v1`; old laboratory v1 unchanged |
| Installed source |4645 files independently compared with archive, root0644/directories0755 |
| Archive SHA256 |`ef78e52e16a3a34c37dadef7512727bf7c970336aa222d1b9d9adcd6625c5586` |
| New closure SHA256 |`995736f5454cff6465511fa4bd9eb73a61eb128ce5ddbedcb29327ecd284aae8` |
| New operation |`/root/production-profile-operation5/recovery` in the isolated VM |
| Operation plan SHA256 |`c865b2f6556bafbbeaa44a55a7d20e84b2579190e916acf2f539e690ff7577cf` |
| Complete receipt SHA256 |`21303940c28cf1e28878437917c0680cb026716803c1fd5cb353788c04f5bd78` |
| Mandatory baseline |genuine original192 predecessor, accepted Resume, effective b7; no environment opt-in |
| New root lifecycle |prepare/preflight → one clean retirement → reclosure/drain/rollover → Resume → independent authenticated/semantic observation |
| Successors |real30s automatic invocations after open, then nonempty source event; cursor1→2, jobs1→2 |
| Repeat |new controller before and after the event; no repeated signal, generation, authority/open, job or message |

The installed units retain both different30s semantics, exact HMAC drop-ins, source.env, root identity,
working directory,20s/25s start and90s stop timeouts, output mappings and original hardening.
Only ExecStart changes. Under actual ProtectSystem=strict/ProtectHome, registry/staging/witness
writes work in `/var/lib/fc-support-bindings/recovery-publications-20261202`, not `/root` and not a
broader writable tree. Support UID997/GID980 plus supplementary979 consumes root:9790640 files.
Mandatory collector gate is bound without an environment switch. Root outside a unit is not the proof.

Positive chain is actual pinned SSH to a source-hashed synthetic producer, existing HMAC-derived
pseudonym generation2 plus generation/channel/alias-digest envelope, existing unseal translating the
current alias to the stored handle, journal/publication, and real worker consumption. Binding data,
synthetic subscription event and retained store history are nonempty. Freshness/expiry checks remain.
No new cryptography or claim of a separately signed envelope; authenticated SSH is the source channel.
Synthetic public=None/unregistered recipients cannot receive messages. Original payload/expiry,
store identity/key pins, cursor floors and historical request/message state are verified unchanged.

Twelve real service negative invocations refuse without changing journal/output bytes: missing or
changed aliases; wrong generation; wrong channel; expired payload; extra or changed HMAC drop-in;
loaded/disk disagreement; source, interpreter or output mismatch; wrong reader group. Test failures
retain invocation/deadline witnesses. Timers resume normally before the NEW recovery operation.
This matrix is independent of202 local component PASS/0 skips with control/identity lock versions checked.

This retirement has9 prepared markers, including2 historical markers, with none missing; clean unit
exit and UID census are proven. No terminal/unlink marker transition is claimed in this run:
`settlement_proven=false`, terminal/unlink absent. The previously accepted cf9 missing-marker settlement
case remains the separate evidence for that path. Nothing is erased to manufacture acceptance.

Independent audit first retains a read-only INITIAL_CONTROLLER_BUSY collision, then a raw bytecode
comparison refusal. A separate auditor verifies all1432 runtime files: changed .pyc entries are
explicitly recorded and their code objects match compilation of the byte-identical trusted sources;
no changed executable/module source is ignored. The original runtime archive is not rewritten.
The production1083-file dependency map is separately pinned. Lab has the same Python executable and
RNS1.5.1/LXMF1.1.1/cryptography46.0.7/cffi2.1.1; pycparser3.12 versus production3.0 and production's
additional web packages are not represented as a complete production-venv acceptance. They stay
untouched and are an installed-byte pre-stop check, not a reason to install the laboratory runtime.

Fresh scoped capacity PASS:725708800B free,128MiB preallocated/RLIMIT-bounded overlay,16MiB ancillary,
24MiB evidence,512MiB disk headroom,1536MiB guest RAM,4GiB memory reserve; no competing QEMU at PASS.
The first successor capacity observation refused while the prior own QEMU was still exiting; preserved.
The new stand uses KVM, loopback-only pinned SSH and restricted networking. Old overlays/backings and
reservations stay intact. Both own VMs are now retired; no full PG/console/publisher boot target or
general disk audit was run. The source4f2 failed overlay is retained read-only beneath the new overlay.

### Applicable CI and separate decisions

- Exact75 HA-native46917862161, phase046917862533 and readiness46917862857: SUCCESS.
- Exact75 Linux46917863013/job143590770350: SUCCESS; full-suite coverage PASS, no failure/error IDs.
  Standard:10590 passed/1059 skipped/724 deselected; root:258 passed; snapshot314:98 passed;
  native314:210 passed/158 skipped. Context collections cover the declared inventory; these skip
  counts are not hidden by the separate202/0-skips component gate. GTK render/interaction, paired
  build and extracted-runtime checks all succeed. The earlier running/APT observation is retained,
  not rewritten as an earlier PASS. [Final CI receipt](2026-12-02-production-collector-profile.ci-final.json)
  and [earlier observation/reuse inputs](2026-12-02-production-collector-profile.ci.json).
  Three downloaded ZIP digests match GitHub metadata; the preview's35 manifest members verify and
  the legacy archive retains six files. These are CI artifacts, not new public installers or rollout.
- Initial46912256768 at4f2: SUCCESS;40 exact mode/type/blob inputs unchanged to75.
- Publisher46710236830 atdae5: accepted original component;25 exact inputs unchanged to75; NOT_RUN at75.
- All five4f2 gates succeeded, but4f2 CI is not a substitute for the changed75 root/profile gate.

[New sanitized closure](2026-12-02-production-collector-profile.manifest.json),
[new root receipt](2026-12-02-production-collector-profile.qualification.json), and
[concrete execution packet](../operators/support-only-recovery-packet.md) bind this successor.
Private evidence remains in `production-collector-profile-20261202`, including failed operations,
the qualification/supplement archives, source/runtime file maps, proposed production config, CI input
comparisons and actual loaded states. Original cf9 contents receipt cedf4ce7… is independently unchanged.

Selected engineering objective is complete. Single queued NEXT is full installed legacy application
successor qualification with fresh scoped capacity, not started or automatically authorized. Separate
future production delivery/installed-byte/UID/resource/management gates must precede any support stop.
Production support recovery, full installed application, cold/ordinary boot and wider HA-02 are NOT_RUN.
No release version/tag/catalog/installer changed. Source commits are not deployment receipts.

### Scheduled MESH result — due automatic cycles FAIL_CLOSED, not NOOP/PASS

Installed policy confirms leaf/CRL due at90-minute headroom:15:15:45UTC, before the retained
16:45:45UTC /17:45:45Brussels expiry. Last successful NOOP was15:10:40UTC, due=[], headroom5705s.
The15:24/15:39/15:54/16:09 scheduled invocations terminate FAIL_CLOSED with
REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED, automatic_retry=false. Exact invocation IDs and times
are retained in the separate incident follow-up. No new COMMITTED renewal is observed; the durable
transaction is still the earlier manual directory recovery. New scheduled operation IDs are not
emitted by these terminal logs or recovered from that transaction: UNKNOWN, not the manual ID.

Read-only15:59–16:02 checks find both NL leaf/CRL still expiring16:45:45. Native authenticated
readiness/import and fresh directories succeed; full MESH traffic FAILS: NL1 HTTPS2/4, NL2 HTTPS3/4,
DNS0/3 and no expected-egress acceptance. RU's штатные fc-load channels time out to both NL22/443;
independent direct management reads reach both NL with sufficient local memory/disk. This does not
prove the historical network outage's cause, and later PASS cannot rewrite these failures. RU's
older direct AWG/TCP/paid-watch issue remains separate. No forced renewal or replay of the completed
manual recovery, policy change, daemon-reload or working-service restart was performed.

## Historical production-profile reader-group refusal — retained

4f2a7d1e65be62c0472cdae7bc13668f7650977b passes exact loaded collector validation and genuine
automatic systemd/HMAC/SSH publication. Its new operation3 reaches clean retirement, reclosure,
rollover and accepted Resume, then refuses LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED; no complete
receipt is written. Independent readback finds null worker projections versus journal publications.
The fixture's mandatory-gate setup reset `/var/lib/fc-support-bindings` to root:root0755, causing
root:root0640 output inaccessible to UID997. Preserve this failed operation and all original receipts;
do not rerun it after changing its bindings. The earlier attempt2 refused RECOVERY_RESTART_REQUIRED
before creating an operation; it is retained separately.

Read-only production metadata independently verifies directory root:9790750, both outputs
root:9790640, and support SupplementaryGroups=fc-support-read (GID979). The successor adds exact
directory and latest-output reader-group validation; laboratory profile stays unchanged.202 scoped
components pass before the latest-output guard; final selected tests are recorded with the source
checkpoint. Next root fixture must preserve this directory and the actual supplemental reader group.
Private evidence: `production-collector-profile-20261202/output-access.private.json`,
`operation3-refusal-readback.txt`, `operation3-semantic-diagnostic.private.json`, `operation3-access.txt`.
No production changes, no cf9 receipt edits, no full application/boot acceptance.

## Historical production-profile successor — source checkpoint, not root acceptance

Continuation from9c2ce384f3ec5e8fc2cd57d0abb5632eb245625e on the existing feature; main da94566a
is retained. Profile `owner-production-collectors-20261202-v1` is explicit source code, not an
auto-enrolled snapshot or `allow_dropins` switch. The old v1 laboratory renderer remains20s/no
drop-ins. The new configuration schema is `fc-support-publications-production-v1`.

Fresh read-only OWNER observation independently matches all four installed fragment bytes to the
repository templates. The equality is observed, not assumed from Git. Both HMAC fragments are
94 bytes, SHA256 `77cd897c000ad19c25d946b4a8b82dc04ed3f3365bc1d3df7d3bf042d9cc700c`,
root:root0644 under root:root0700 directories; the only directive is the exact existing aliases
environment assignment. Alias file ownership is997:980/0600 and generation2. Private manifest
digest/credentials are retained locally. Both source.env and pinned SSH files are root:root0600.

| Preserved binding | Explicit profile |
|---|---|
| bindings timer | OnBoot15s, OnUnitActive30s; Accuracy1s |
| notifications timer | OnBoot25s, OnUnitInactive30s; Accuracy1s |
| identity / interpreter | root/default root group, no DynamicUser; existing venv Python resolved/hash-bound to accepted plan |
| working directory / EnvironmentFile | `/opt/family-connect-support/app`; `/etc/family-connect-support-bindings/source.env` |
| timeouts | bindings20s, notifications25s, both stop90s; process-start deadline includes validation/queue/collection |
| outputs | `/var/lib/fc-support-bindings/current.json` and `subscriptions.json`; bindings null/null, notifications journal/inherit |
| sandbox | existing ProtectSystem=strict, ProtectHome, PrivateTmp/Devices, NoNewPrivileges, kernel/module/cgroup protections and address-family restriction retained |
| writes | only existing `/var/lib/fc-support-bindings`; registry/staging/witness under `recovery-publications-20261202` there |
| execution delta | replace only the service fragment's ExecStart with isolated Python journal wrapper; no new drop-in, timer edit or HMAC edit |

Planned immutable source is `/opt/family-connect-support/ha02-recovery-production-20261202`;
configuration is `/etc/family-connect-support-bindings/recovery-publications-20261202.json`.
These are not installed destinations yet. Extra exact-unit, type-wide, prefix or runtime drop-ins
refuse, including ones not yet loaded. Validator checks disk bytes/ownership/modes, loaded command,
all listed sandbox/output/time settings, ordered DropInPaths, source/interpreter/baseline pins,
SSH/output/alias contracts and NeedDaemonReload=no. Generation/channel/manifest binding is retained
in production journal records. Existing unseal/alias translation is reused; no new cryptography.

Actual systemd observation currently reports **NeedDaemonReload=yes on all four production units**.
No daemon-reload, delivery or producer restart is performed to obtain PASS. A future authorized
delivery must resolve and independently verify loaded/disk agreement before stop. The engineering
stand must demonstrate actual sandbox access and the complete HMAC chain; source tests do not do so.

197 selected local tests PASS/0 skips with control and identity lock versions verified. The exact
profile matrix, journal records, existing alias tests, collector admission and semantic replay are
covered. New root operation, real pinned-SSH HMAC successor cycles/repeat, complete successor
contents/installed-byte manifests and changed-source CI remain **NOT_YET_QUALIFIED**. cf9 receipts
are unchanged. This checkpoint is not a ready execution packet or a production recovery.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/production-collector-profile-20261202`.
Installed observation SHA256 `9d13a5bb2c32e769c7fc0a49f5e353823202e74c1b42562c34880dcfdec3853a`;
loaded observation `310edcf9e3b5c0e71d71e692f4512a34ea88bae6da2bc2a8ecca0dfbcddf428b`;
component XML `342f6fdc7a4af05b571eed7334fe8fbf38adf81c4f624e71c5f96d0c72599d66`.
The already-used OWNER Docker read channel was narrowed to three read-only mounts, no network,
read-only container root, no service-management socket and no service action; existing local image
e44c3423 was reused, not built/pulled. Host sudo noninteractive authentication was unavailable;
no sudoers/authentication policy was changed. Raw private inputs/secrets are not committed.

Single engineering NEXT: a fresh scoped-capacity PASS and isolated root/systemd/SSH qualification
of this exact profile through a new b7 recovery, automatic successors and immutable completed repeat,
then its concrete closure/packet. No full PG/console/publisher boot target or general disk audit.

### Separate scheduled MESH observation

Read-only14:53–14:56UTC inspection retains four post-repair invocations with
FAIL_CLOSED / REMOTE_OUTCOME_UNKNOWN_READBACK_REQUIRED (automatic_retry=false), followed by NOOP
invocations91d44d7e5a8b46dfb2dceb9d5ca84e1d and68169277f2c24e80bc0c09980b82bb9f.
Their due arrays are empty; no writes/restarts. Current durable operation remains the original
manual COMMITTED recovery, with original NEW_DIRECTORY_NOT_READY cause. Due renewal is PENDING
against16:45:45UTC expiry; no invocation of that completed operation or forced renewal occurred.
The normal aggregate journal read stalled and was terminated locally; a separate bounded direct
journal-file read succeeded. Original read results and all four failures are preserved. Neither
later NOOP nor restored SSH explains the earlier network loss. RU direct AWG/TCP/paid-watch remains
separate. Recheck once before ending; do not wait indefinitely or claim new traffic acceptance yet.

## Result — root support-only acceptance; production profile remains blocked

Runtime **cf9acc39069228beafdd92883d4ca11157e44da5**, immutable contents manifest
**cedf4ce70812c39fd3f7d170aed87ad33dea076b7abfbb5d1ff4eb49abe68b08**. The manifest's
`installed:false` remains contents-only; the separate root receipt records actual qualification.
Source archive SHA256 `f96f0e5765c9467bf97a9ec9a4cd3db1f8a7d6e7a0221b7f704c15c83b9ef97d`;
4,641 installed source files were independently byte/owner/mode verified. Runtime/dependency tar
47c289cc03f328ac38c8cb3154b8c7367016f953d8f632b094ca45bb7bcc7a18 and baseline tar
4afd32868a29eb8f2b309bfef9f02f8b3dbfd99563b9c08a5846c8de78db7a62 are separately retained,
not replaced by hashes of a few endpoint sources. The actual endpoint retained its unchanged c469
closure; the new local helper was delivered in a separate immutable cf9 capsule.

| Boundary | Executed result and limit |
|---|---|
| Existing v1 marker ownership/settlement | Actual unchanged621 archive/process tests PASS; exact generator/inode/source/terminal evidence, including genuine clean unlink and interruption windows. No attribution of historical e825d35e |
| Root service-owned staging | Installed c469 RED `INITIAL_PATH_OWNER`; separate corrected-helper root997:980 strict-umask/readability/repeat PASS. Initial guard unchanged; failed c469 Recovery never replayed |
| NEW cf9 root operation | Genuine historical192/effective-b7 predecessor,997:980/996:982, root systemd/SSH endpoint, mandatory `MANDATORY_BOUND_NO_ENVIRONMENT`; prepare/preflight → single clean retirement → reclosure/drain/rollover → Resume → authenticated observation PASS |
| Automatic successor cycles / completed repeat | Actual timer invocation receipts after admission, independent reader and new-controller completed repeat PASS; original authority bytes/mtime, history, stop intent and ticket/consumed stay unchanged |
| Journal/source evolution | Actual automatic source event advances cursor1→2 and jobs1→2, preserves old immutable job metadata/expiry and anchors. First read-only event observation refuses `INITIAL_CONTROLLER_BUSY`; a separate read after subsequent automatic invocations plus completed repeat PASS. Original refusal/controller exit78 remains FAIL, not relabelled |
| Uncertainty at root | All10 prepared markers retained, including2 historical markers. The root predecessor's main operation remained uncertain: no terminal/unlink receipt was manufactured. Clean-unlink coverage is the separate genuine-v1 process/SSH component, not falsely attributed to root |
| Production / full application / boots | NOT_RUN. No production delivery, stop, authority, generation, open, interlock or capture. No full reader, cold or ordinary-boot acceptance |

The completed root operation is `/root/settlement-cf9-b7-operation/recovery` in the isolated guest;
plan52ba40c58cbcaecd7677ebc3d6bca9352852e95a7b9992ec16e86c0f0c0a5ad6,
stopd86f267d131baf299b601eee729bcd4f19371640208c5b745ead81a63616e99c,
complete8dbc11b633359b5bd9cb1329273231074a8e9433a8f46ec71c55c75c74bbad98.
The c469 pre-signal failure is a distinct immutable operation, not a phase of this accepted one.
Neither the busy observer refusal nor post-stop IPC failures are hidden by later success.

Private evidence root: `/mnt/data/fc-lab-storage-20261129/results/recovery-marker-afterd4297fce`.
`root-qualified-summary.private.json` SHA7778526015c98fb193d9a60c465d90eb682c7f4559bb84c2afae12625918ac27;
`cf9-final-private.tar.gz` SHA7813db2f9a90b7d6f558dbb8bb6f87ce4ce4ea761b63ab555cb2a5e6479728b5;
remote retained records/spool supplement SHAd2822a83d0e06dbbb066e00e9cad697bc9be8e074c610e7fd1b42f643a48d3b0.
They contain synthetic private state/keys and must not enter Git or CI.
Final selected evidence index: `final-evidence-index.json`, SHA256
51e2d8fd0c19e9b76112532bfc2becd6cf92adffb2f745c306d70ba98cf393a9.

Fresh scoped capacity PASS: existing host ext4 `/`1,876,668,416B available for a new1GiB retained
overlay+128MiB ancillary+512MiB headroom;10,447,433,728B available RAM,1536MiB guest,4GiB reserve.
Separate `/mnt/data` evidence budget64MiB with1,190,256,640B available; capacities are not summed.
User quota query reports disabled ESRCH; swap is not budget. Follow-up cf9 staging used the same
reserved overlay, with128MiB incremental guest budget and a fresh capacity check. QEMU used the
existing user KVM ACL, not a host-root exception. After evidence retention the guest was stopped;
its `/home/joker/.cache/fc-settlement-root-20261202/candidate.qcow2` reservation and every older
protected target remain intact. This is not a boot test or production downtime/RTO measurement.

**One next engineering step:** qualify the journal adapter against the exact existing production
collector unit profile, preserving its30-second timers and HMAC drop-ins. A bounded read-only
systemd observation finds30s `OnUnitActive` bindings and30s `OnUnitInactive` notifications,
plus `hmac-generation.conf` on both services. Current Journal.validate requires the exact rendered
20s timers and no drop-ins: deterministic `RECOVERY_PUBLICATION_UNIT/LOADED_UNIT` mismatch.
Comparison receipt SHA c96441e3a923f881e199e8b4e57a7aedaf8fbda1a770800e0429f098b7f47a8f.
No cadence or production units were changed. The packet is therefore **NOT READY for execution
approval**, not blocked on imaginary future delivery receipts. See the current packet section.
Changed-source cf9 CI is closed in its applicable scope below.27fa DONE, arming PASS and all wider
HA-02 gates retain their previous scopes.

## Final applicable CI — exact cf9 source, attempt1

| Gate | Actual terminal result |
|---|---|
| HA-native46802776813 | SUCCESS:362 native+20 existing-v1 settlement+1 actual root997:980 staging+28 preparation+63 legacy/process/SSH cases; every selected XML zero failures/errors/skips |
| Full Linux46802776768 | SUCCESS:10485 passed/1059 skipped/724 deselected+7 subtests in standard context; root258, snapshot98, native210/158skip; coverage_pass=true. Actual render, build, extracted-outside-checkout and extracted GTK steps SUCCESS, not skipped |
| phase046802776916 | SUCCESS: full pytest and cargo; Docker build, provision, failover, auth, offline, revocation and cleanup all SUCCESS |
| Readiness46802776774 | SUCCESS |
| Initial | Original39a2 source/run46797736477 SUCCESS/all9 jobs. Exact40 selected inputs unchanged39a2→cf9; NOT_RUN atcf9. This scoped reuse is not a claim that every transitive legacy import is unchanged |
| Publisher | Originaldae5b2f2/run46710236830 retains its accepted component result; exact25 mode/type/blob inputs unchanged tocf9, NOT_RUN atcf9 |

All six cf9 uploaded artifacts are locally retained with API digest verification. Preview manifest's
35 file hashes verify; the legacy tar retains six files. No product release/installer/catalog was
published. Complete uploaded test logs and raw run/job-step metadata are retained; complete raw
GitHub runner logs are not claimed. Docker BuildKit's own output limit does not establish a full
test count from its clipped log. CI receipt `ci-cf9-terminal-summary.json` SHA256
55fc3e4ee80e1188757528bc117df611dae2fb0be03896519b4c5690abd14ff3.

The39a2 Linux run46797736441 andc469 Linux46800909020/HA46800909000 are retained as CANCELLED,
not PASS. Their substantive successors were not reruns of refused operations. Earlier39a2 HA/Initial/
phase0/readiness andc469 phase0/readiness terminal results remain separately recorded. Original d4
Linux attempt1 timeout and attempt2 SUCCESS remain distinct unchanged evidence; FD44/45 stays UNKNOWN.
Final documentation-only changes do not relabel the cf9 runtime, manifest or CI source bindings.

## Historical implementation checkpoints and retained failures

Continuation fromd4297fce. No production action, historical receipt rewrite or failed-operation
replay.27fa DONE and arming PASS retain their original scope. The d4 Linux attempt1 timeout and
attempt2 SUCCESS remain separate; this source needs its own applicable CI.

`scripts/control_ha_support_settlement.py` is a separate, operation-pinned companion, not a modified
accepted worker/archive or retroactive attribution. Recovery v2 preparation is read-only and records
every observed marker's inode/device/owner/mode/content/mtime/ctime as well as the accepted history.
Only `stop` stages and arms the companion, before its single SIGTERM intent. The existing CPython3.14
remote-execution boundary obtains the actual suspended v1 Gate generator and its CURRENT operation
in the accepted worker main frame. Compiled loaded code is checked against the exact accepted archive
or effective collector source closure. A same-body foreign marker cannot establish ownership.

The companion narrowly intercepts that generator's own unlink, not arbitrary unlink calls. It checks
the bound process/boot/cgroup, marker inode and gate descriptors, finished delivery/native workers,
no descendants, completed managed runtime persistence and closed store, then writes terminal evidence.
Unlink plus pending-directory fsync precedes a separate completion record. Recovery accepts only that
one missing, nonhistorical marker, with both records and independently proven CLEAN_UNIT_EXIT. Every
other observed marker remains protected. Caught child uncertainty stays in its own marker; own caught
uncertainty does not reach terminal unlink. Neither exit0 nor empty census alone settles anything.

Death before/after terminal evidence or after unlink without its completion record refuses. Controller
loss does not require the writer to await an acknowledgement: the companion completes inside the writer.
Replacement controllers verify the same pinned inputs and ready/terminal records; they do not issue
a new capture lease. Partial staging without complete exact inputs refuses before signal. An existing
v1 process can be witnessed prospectively; an already absent unclassified marker cannot be reconstructed.
**Historical e825d35e remains UNKNOWN.** The new controlled reproduction is not its historical cause.

## Publication versus application

The requested two-publication/one-ingestion counterexample reproduced `stale_subscription_feed` in
the former replay, with an actual Notifications.refresh applying the latest file once. Publications
sharing one advancing request are now checked as a bounded group, not blindly ingested twice. Their
entire payload must agree except publication/observation times. A single concrete document must explain
the actual immutable job IDs/payload/created_at/expiry and retained baseline. Ambiguous candidates or
unexplained state refuse; no selection is made merely because a cursor is higher. Identical documents
represent the same semantic effect, not proof that both invocations were consumed. The applied feed,
not the last arbitrary publication, supplies the subsequent semantic check. Final job set, projections,
cursor/highwater, pins, revocations and terminal-state constraints remain strict.

This is a journal-backed semantic explanation against authenticated persistent state, not a new
ingestion event log. Differing payloads within one request or ambiguous timing remain explicit refusals.
No TTL, deadline, cadence, Gate.drain or manual fail-fast change is made.

## Executed component checks

- Exact accepted621009b8 archive: existing v1 attachment, repeat, descendant drain, caught own/child
  failure, SIGKILL, same-body foreign marker, inode/gate/process substitution, terminal/unlink death
  windows, controller death and incomplete staging. Combined latest local context66 PASS/1 existing
  system-unit prerequisite skip; no root b7 acceptance is attributed to this user-owned process fixture.
- Genuine accepted history and actual loopback SSH:16 PASS across non-b7, explicit/inherited b7 and
  historical192/effective-b7, with lost replies and replacement controllers. Earlier focused1 PASS.
  These retain the user endpoint scope; neither is the root endpoint qualification.
- Publication grouping:34 PASS, including distinct publication times bound by actual job creation
  and expiry, identical publications, false cursor/highwater/payload/annotation and ambiguity refusals.
- Original reproductions and intermediate fixture/implementation failures are retained privately,
  including the initial test assertion that incorrectly demanded unchanged mutable delivery fields.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/recovery-marker-afterd4297fce`.
The prior root leaves, journals, stores, reservations and evidence root remain untouched.

## Historical checkpoints before the accepted cf9 root operation

### First new root operation: preserved pre-signal refusal

Sourcec46962c56fdf3ed97a8a6fc33996c9c1ea41bf43, complete support manifest
0490d2bd2bc77010431989b079f524be8392480482ce8149d0c878fcaf67b3fb, ran in a separate
root/systemd/SSH VM with support997:980 and mailbox996:982. Genuine Handoff→Resume192 history was
created normally; effective b7 did not rewrite its192 plan. Actual journal-backed automatic producers
ran before preparation. Recovery prepared/preflighted, then `stop` refused `INITIAL_PATH_OWNER`
while writing its prospective witness request under the service-owned participant. No SIGTERM intent,
remote reclosure/advance, new authority, open or completed acceptance was issued by this operation.
It is not retried. Private refusal archive SHA256
5568511e0888229f89ceee250fa8b1ecde369c1a2b6e4aa245d9d0595d116cf0 retains the operation,
store backup, history, partial stage and journals. A prior harness-only missing-initial-bindings
KeyError occurred before any Recovery; its partial setup/log also remains retained.

The exact cause is the root-only Initial `save` helper rejecting a service-owned ancestor, not a
missing permission for the service. The narrow fix uses the settlement module's existing exclusive,
fsynced canonical writer for its own request. Initial ownership guards are unchanged. A real root
component regression is RED on the installed c469 source and PASS on the separately pinned fixed
helper: strict umask0077, participant997:980, four0600 files readable by actual997:980, exact-byte/inode
repeat, no injection/startup/terminal evidence. This component is not a repaired/replayed Recovery.

### Phase-specific retirement follow-up

Source39a2f356's16 native SSH cases retained their main uncertainty marker. They did not exercise
post-admission validation of a genuinely settled/missing lifetime marker. A new valid snapshot fixture
allows the original worker to complete normally and writes actual terminal/unlink evidence. On39 it
reproduces `UNEXPECTED_DISK_DROPIN`: validation asks the retired unit to remain absent after legitimate
successor installation. The failure and interrupted diagnostic run are retained, not relabelled PASS.

The follow-up seals the already independently verified raw stop proof in a separate immutable
`retirement-boundary.json` before successor preparation. Before admission, the original absence check
still applies. Once a successor plan exists, validation requires this exact boundary, the complete
source-validated successor/predecessor proof, unchanged boot and absence of the original process
binding. It does not demand that the new admitted unit be empty. No old stopped proof is rewritten.
Missing/incomplete boundary fails before remote effects; replacement `stop` reconciles the
stopped-proof→boundary window by rechecking original retirement, not by manufacturing settlement.

The new quiet native SSH variant passes all4 interruption cases (118.94s), with actual marker unlink,
lawful Resume, authenticated observation and completed repeat. This is native/user SSH component
coverage, not root automatic-collector acceptance. Historical markers remain protected.

Historical NEXT (completed by the cf9 result above): qualify ONE NEW root b7 operation with this companion and semantic replay through
authenticated observation, real automatic successor cycles/source advancement and completed repeat.
Root operation, successor manifest and changed-source CI are pending at this source checkpoint.
The support-only decision packet is NOT READY yet; future authorized delivery/pre-stop receipts are
not demanded in advance. Full application reader, actual cold/ordinary boot, HA-02, kit/custody,
source-host-free restore and onboarding stay open independently.
