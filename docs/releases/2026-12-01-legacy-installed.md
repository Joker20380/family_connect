# Legacy installed boundary after05a85b39

Status: root delivery/support-only recovery qualified; whole application **PARTIAL / NOT READY**.
Final sourcee5 Linux/phase0/readiness SUCCESS, scoped HA/Initial/publisher reuse verified.
No production recovery or transition.
27fa installed lifecycle remains DONE. Historical FD44/45 remains UNKNOWN; accepted33ced2a3
Linux/Initial/phase0/readiness are not reopened retrospectively. Changed-source gates are separate.

## Executable changes

- `scripts/control_ha_support_recovery.py`: distinct read-only RECOVERY_REQUIRED preparation;
  live local accepted authority plus exact durable remote bindings, changed process/challenge and
  narrowly checked CLOSED/uninvalidated/unconsumed state. It does not create a normal proposal.
  `stop` writes intent before one pidfd SIGTERM; uncertain signal is not resent. A proven same-boot
  CLEAN_UNIT_EXIT is mandatory before Resume preparation, remote rollover or new authority.
  `apply` composes the existing endpoint/rollover/Resume, independent authenticated observation and
  semantic history check. Completed repeat observes rather than rerunning completed Resume.
  Partial preparation without a plan refuses; no snapshot rollback or inherited capture lease.
- `scripts/control_ha_support_observe.py`: local authority observation has a deliberately different
  result from joint normal acceptance. Joint observer retains remote ticket/consumed/fence checks
  and now independently brackets them with local observations.
- `scripts/fc_legacy_stage.py`: dedicated offline closure delivery to `/opt/fc-legacy-source` from
  complete verified `/opt/fc-legacy-payload`, preserving the existing pinned OS contract. Source,
  native dependencies and images use the existing complete package verifier, not just selected
  Python hashes. A separate declaration precedes normal preparation; staging validates that
  declaration, mappings, package, service UID access and exact units. Units remain under private
  staging evidence, never enabled/reloaded or copied into the live interlock by this command.
  Initial's `INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED` refusal remains unchanged.
- Separate package kind `fc-offline-legacy-stage-candidate-v1` / `assemble-legacy` binds the
  dedicated reader and destination. Cross-substituting Initial/legacy installer contracts refuses;
  original package schemas and receipts are unchanged. `installation_qualified=false` still means
  contents only, not installation acceptance. Package/installer subset tests36 PASS/1 explicit root skip.

## Intermediate qualification ledger — retained, final matrix below

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/legacy-installed-after05a85b39`.
Each new test uses a new operation/root; no failed operation is replayed for PASS.

| Boundary | Executed result | Limits |
| --- | --- | --- |
| Broken before first proposal | First native test PASS,31.15s | Genuine user support/mailbox processes and restricted loopback SSH; fixture endpoint, not root rollover |
| Recovery faults/replacement controller |52 native context PASS,611.73s | Four new recovery cases: remote replies, lost SIGTERM reply, actual controller death after generation/after Resume; includes unchanged observer/preparation/Resume context |
| Dedicated delivery/repeat |21 unit tests PASS,1 explicit root skip | Includes existing installer tests; package verifier/dependency effects substituted in delivery unit tests |
| Root UID delivery / actual endpoint | Delivery attempt1 REFUSED, endpoint NOT_RUN | Root package retained tar uid1000; `LEGACY_DELIVERY_ROOT` before intent/effects, not a bypassed guard |
| Automatic collectors/full application reader | NOT_RUN | Support-open is not application acceptance |
| Legacy cold/ordinary boot | NOT_RUN | No weakening of Legacy.retired or BOOT_CHANGED |
| Successor package/changed-source CI | PENDING | Prior receipts are not successor acceptance |

Initial native setup attempt1 failed SSH authentication because the retired fixture authorization
directory was absent. Its log/XML are retained. Corrected lab authorization only; new attempt2
uses new operations. Context3 selected a nonexistent test path and ran no tests, retained as such.
Original OOM evidence and UNKNOWN memory growth/host pressure are unchanged. No memory/CPU
limit changes and no leak-fix claim. Isolated timings are not production downtime/RTO.

New packagea5b312d5 contents PASS, manifest9de5f163e5427df6cefe883d7dd17af0a94eb406a3fe701c81416723d867ef02;
`installation_qualified=false`. Separate root VM uses clean base read-only, own tmpfs5GiB disk cap,
4GiB guest RAM,4GiB memory reserve,1GiB ancillary budget; actual free/memory checks PASS before launch.
This boot creates the lab, not a legacy cold-transition acceptance. No protected target is used as
a mutable base. Delivery operator must use root ownership explicitly (`tar --no-same-owner`), not
relax the ownership guard. Source review also identified legacy runtime contract files omitted by
the Initial source subset; dedicated extraction includes both pinned support-capture JSON contracts.
New extraction/backend/package subset37 PASS/1 explicit root skip. Earlier source/package remains
immutable and is not promoted by a newer test result.

Root delivery86ee29bc manifestaa38ab32677cc01cebf2551efed75e4a5857f91e3be5cc6ae6dd33a37a1ece21
then refuses before intent because the new owner checker incorrectly applies regular-file write bits
to POSIX symlink mode0777. Corrected only symlink handling: root ownership and in-package resolved
target remain mandatory; writable directories/files and escaping links still refuse. This is a new
source correction, not a PASS for either refused package. Internal/escaping-link root regression added.

## Root result at e5e574e5 — supersedes pending rows, not refused operations

Source `e5e574e5e25d561b0fecddf82a036631b283202b`; complete dedicated candidate manifest
`801cb6b28c31ca1301dd67e1181b2faccf7e73c64879b07fb1f4b6bded9dc715`.
The verified persistent package is `package-e5e574e5` under the evidence directory above; the additional
663579934 logical bytes passed its own destination budget with1GiB reserve before copy. Its new
contents receipt still says `installation_qualified=false`. Source/dependencies are root-owned outside
the checkout; delivered source hashes, dependency closure and original capsule are retained.

| Boundary | Implemented / actually executed | Result and precise scope |
| --- | --- | --- |
| Dedicated closure delivery / repeat | `fc_legacy_stage.py deliver`, actual root guest, strict umask0077 | PASS at e5/801cb6b2; same immutable intent/completion and bytes; no arming |
| Modes / target UID | Real delivered interpreter/archive/source access under service UID999/GID986; internal/escaping-link checks | PASS; not a claim about production997/980 access |
| Application declaration / units staging | Separate `declare`, `preflight`, `stage` source paths exist | NOT_RUN with whole existing-input application; dedicated arming wiring still open; Initial refusal unchanged |
| Broken before first preparation | Genuine accepted Handoff→Resume history; actual mailbox restart before Recovery.prepare | Root PASS; original OBSERVER_REMOTE_BINDING retained as RECOVERY_REQUIRED, no authority/open from preparation |
| Real root endpoint | Delivered `control_ha_legacy_mailbox.py`, actual restricted SSH, root/system units and service UID | PASS; actual GenerationControl, rollover.prepare/activate, invalidation/drain/seal/readback; no fixture endpoint substitution |
| Live predecessor / foreign inputs | `apply` while accepted writer lives; actual SSH source/initial/lineage/manifest negatives | PASS refusals; no admission from CLOSED alone; native component also covers changed durable bindings/UNKNOWN |
| Effect reply loss / replacement | SSH wrapper exits75 after real rollover and after real Resume response; caller processes exit with RECOVERY_TRANSPORT_UNKNOWN | Two new controllers reconcile the actual effects; neither lost reply is presented as an initial successful response |
| Independent support reader / repeat | Normal authenticated observer, exact remote ticket/consumed, semantic snapshot and old/new receipt hashes | PASS, no new advance/open/authority/job identity or changed history on completed repeat |
| Automatic collectors / notification evolution | Existing source-witnessed backend is unchanged | Installed integration NOT_RUN; root data includes a real message, cursor and blocked job, not all production notification states |
| Full independent application reader | PG identity, console/auth/pages, publisher readiness, networks/loopback and timers required together | NOT_RUN; support-only success is explicitly insufficient |
| First cold transition / same-boot application repeat / ordinary boot | Strict Legacy.retired/BOOT_CHANGED unchanged | NOT_RUN; guest boots initialize the component lab only, mailbox restart is a process restart |
| Production support recovery | Concrete separate executable packet | NOT_RUN / NOT READY; effective b7 integration, exact installed input/resource/management receipts missing |

The real root sequence uses the accepted non-b7 laboratory baseline. It does not silently waive
production's mandatory `owner-collectors-b7f4cbd2` gate. Native/process acceptance remains separately
source-bound; its modelled cold selection is not relabelled as a kernel-boot proof.

### Preserved root attempts and forward reconciliation

1. Delivery a5 refuses retained tar uid1000 before intent. Delivery86 refuses symlink0777 incorrectly
   treated as regular-file write permission. Both exact packages/logs remain refused; e5 fixes the
   checker and uses a new package. Contract-file extraction is included in e5, not backfilled into a5.
2. Root endpoint setup1 pins every delivered file into control JSON, producing79865 bytes against the
   unchanged16384 reader limit: CONTROL_READ_CHANGED. The full package closure remains separate from
   the bounded control source table; no reader-size guard was raised.
3. Setup2's external60s harness returns WAITING_OLD_EXIT while the accepted protocol still has its
   original360s deadline. One replacement controller observes the later state within that deadline,
   but the manually started/unreferenced unit has lost the required systemd exit identity and ends
   MANUAL_RECONCILIATION_REQUIRED / CANDIDATE_NOT_LIVE. The operation stays refused. No RNS worker
   interval, cleanup deadline or retirement proof was relaxed.
4. Fresh setup3 uses an enabled system support unit and the actual accepted Handoff supervisor.
   WAITING_OLD_EXIT is followed by legitimate HANDOFF_OPEN_CAPTURE_DENIED before the existing deadline.
   A genuine accepted Resume then supplies nonempty history; its mailbox is restarted before the first
   recovery preparation. Root recovery passes the subsequent clean retirement and real remote sequence.
   These controlled setups do not explain historical production OOM or memory growth.

Private `root-case3-retained.tar.gz` SHA256
`77931c03662af47e2f956875a0dba65871699620e0e3def0768bf440c7914b89` contains actual plans, receipts,
bounded test programs, complete relevant service journal and final unit metadata. `root3-result.json`,
`root3-independent-repeat.log`, `root3-replacement1-lost-resume.log`,
`root3-replacement2-reconcile.log` and the original attempt logs distinguish each observation.
No secret or message body is copied into Git/CI. All three owned guests are normally stopped;
disks/failed operations remain retained. Only this iteration's loopback sshd/authorization is retired.

### Capacity, package and unresolved installed boundary

The selected new full installed scenario requires5GiB retained VM reservation +2GiB runtime/staging
growth +1GiB ancillary/evidence =8589934592 bytes. Fresh20:37:41UTC check: chosen/tmp3586527232 free,
short5003407360; LinuxData2730057728, short5859876864; root2482774016, short6107160576.
`full-installed-capacity-after-root3.json` records FAIL, not permission to shrink a reservation.
The smaller2GiB root/systemd/SSH component had its own preceding capacity PASS and ran successfully.
It did not load the complete Docker/PG/console/publisher application or simulate its storage needs.
Protected27fa/6f, backing chains, receipts, failed labs and reservations are untouched; no cleanup,
disk archival or retention GC is bundled with the next step. current+one-prior remains a proposal.

Available delivery commands for a separately declared laboratory target (not production commands).
Its bootstrap `/usr/bin/python3` must already satisfy the unchanged3.14.4 prerequisite; the delivered
`/opt/basic-python` does not have to exist before the first delivery:

```sh
/usr/bin/python3 -I -B /opt/fc-legacy-payload/reader/fc_legacy_stage.py verify-delivery \
  --expected-manifest 801cb6b28c31ca1301dd67e1181b2faccf7e73c64879b07fb1f4b6bded9dc715
/usr/bin/python3 -I -B /opt/fc-legacy-payload/reader/fc_legacy_stage.py deliver \
  --expected-manifest 801cb6b28c31ca1301dd67e1181b2faccf7e73c64879b07fb1f4b6bded9dc715
```

Use the delivered `/opt/fc-legacy-source/scripts/fc_legacy_stage.py` for `declare`, `preflight`, `stage`
with explicit `--contract`, `--inputs`, `--manifest`. These validate actual persisted mappings and
the declaration/preparation pins, never seed/recreate business data. They do not currently implement
the dedicated arming step; copying prepared files is not authority to start the application. This is
an explicit remaining source/integration gate as well as a capacity gate, not a claim that capacity
alone explains the missing full reader. Future activation must retain the actual cold interlock and
independent application acceptance; do not route legacy through Initial installer.

### Changed-source CI and scoped reuse

- HA-native46732452233 at0e05d13e: SUCCESS362 native +28 preparation +36 legacy,0 skips.
  ZIP SHA4873a3b0b16413eae270fd3d5e753d6f2e9fb7f441a740613bc577913cb23885;
 336 exact inputs unchanged0e→e5, mapSHA8c99dc3fcf15755b147eecec6d8f5727454e4a26a7f8ccd72ee877f59bee969b.
- Phase046734243622 at e5: both jobs SUCCESS. Standard10433 PASS/1024 skips/724 deselected,
  root258, snapshot98, native210 PASS/158 skips; coverage receipt PASS, no failures/errors.
  Actual Cargo, Docker build, provision, failover, auth, offline, revocation and cleanup all SUCCESS.
  Full artifact SHA891dab0d26ce93363ec530121ca031123dc76fe7cd214170a34a0d231f7567b8;
  failover artifact SHA1e092f35ceeb17f3840852077960efa94e53a70d027e82b5b0a4e838f43035cc.
- Readiness46734243721 e5 SUCCESS. Full Linux46734243613/job142953935639 e5 SUCCESS:
  standard10433 PASS/1024 skips/724 deselected; root258, snapshot98, native210 PASS/158 skips;
  coverage receipt PASS, no failures/errors. Actual render/interaction, paired build, extracted
  runtime outside checkout and extracted GTK all SUCCESS, not skipped. Preview manifest35 files
  independently verified; legacy archive remains six files. Full artifact SHA
  f4f33c658e3e31cf6a7533fc17ef255f1002143c9712cd4b794481466095e1f1;
  preview SHA d439fae3a747853a7ed41905bee03197385b06abc57614b6b49603cc704a3673;
  conformance SHA c37b08c860047b8240b8de14aef50e9a6b4936596a4bde7af6c631d2230dfd0b.
  Full uploaded test logs and exact completed step records are retained; no claim of complete raw
  runner job-log retention. The accepted historical FD44/45 UNKNOWN is not reinterpreted by this PASS.
- Initial33 run46719877506 remains PASS271/0 skips:193 selected unchanged inputs,
  mapSHA6ff4a0458ff8fb633bb96e447f9147199150954704175c16b2963dc02c635d2e.
  Publisherdae5 run46710236830 retains its original PASS:25 unchanged inputs,
  mapSHA98363e3af195c8869338402cba758e386680715bcf1e601f87c9f896949873df.
  These components were NOT_RUN at e5; exact input tables are in `component-reuse-e5.json`.
  Scope is their unchanged selected paths, not new legacy root/full application acceptance.

Final private `final-ci-summary-e5.json` SHA256
`7470429ff28b2067407abf638efed7965fa85c80f690694a2a7f47d181c3062f` combines exact runs, artifacts
and source maps. Root component index `evidence-root-component-index.json` SHA256
`7b329ae90c3cbe3f64bddeff62b151a65c4b55f7563249dda6a4842ee6f18f30` pins20 retained evidence files.
All preceding source0e/a5/86 phase0 runs ended SUCCESS; their superseded Linux runs were CANCELLED,
not used as the final gate. No workflow was rerun solely to replace a failed operation with PASS.
Postcheck27fa installation receipt remains
`1460ad7d0c2dba7b55ad24a5e218842d254d35b1990a7700e72f77146010fd62`.
The separate clean lab base remains
`7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9` before/after. Retained
own lab allocations remain5GiB/2GiB/2GiB; `retained-lab-chains.json` records their unchanged base links.

## Operational decision

The [support-only packet](../operators/support-only-recovery-packet.md) now has an executable,
root-qualified clean-exit recovery path separate from Docker cold transition. It remains NOT READY
for a working window until effective b7 interaction and actual production input/delivery/access/
resource receipts are complete. No production recovery, stop, generation change or Resume ran.
Last qualified observation remains local accepted authority/history preserved and remote support
admission CLOSED/consumed=null/uninvalidated following the proven OOM/restart. OOM evidence and
UNKNOWN memory growth/host pressure remain; limits unchanged, no leak fix or whole-VPN outage claim.
General host-profile26.04 versus pinned26.04.1 mismatch, independent management, production storage/
retention, full successor package and whole installed boot acceptance remain explicit gates.
No isolated duration is a production downtime/RTO.27fa installed lifecycle remains DONE; production
transition, HA-02, encrypted kit, custody, source-host-free restore and onboarding stay open.
