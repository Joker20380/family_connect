# 2 December — exact recovery retirement/baseline binding

## Current result: strict binding fixed; a new marker refusal retained

Runtime successor source: `d4d243853647728e2b878be8a52d750d278c2e4e`; proof-only source:
`46449b2549304cb08e68dded4dc01d512b212d02`. Neither is a production acceptance receipt.
The original7bc failure, proofs, source/package1e9537db, stores and reservations are untouched.

| Boundary | Implemented / actually executed | Result and precise scope |
| --- | --- | --- |
| Exact retirement/baseline proof | Shared constructor and whole canonical-document validator;15 original Resume,16 SSH variant/interruption cases,4 typed/downgrade cases,1 final-validator case,27 legacy context cases | PASS at46449b25; includes non-b7, accepted b7, inherited b7 with `baseline=None`, genuine192 history/effective b7; no fake accepted history |
| Root b7 lawful first recovery | New root/systemd/SSH operation, support997:980/mailbox996:982, genuine nonempty history/message/job/cursor; mandatory b7 gate and automatic20-second timers | At46449b25, CLEAN_UNIT_EXIT → exact proof → real reclosure/drain/rollover/Resume → authenticated support observation PASS; full semantic acceptance FAIL, not support-only acceptance |
| Live semantic refusal | `Recovery.observe` actually executes unchanged `notifications.verify(anchor,current,[])` | FAIL `LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED`; actual source publications exactly replay the changed binding; old job/cursor remain1; failed operation retained |
| Publication witnesses | Explicitly pinned journal/configuration, actual b7 imports and loaded system units;23 targeted replay/reconciliation cases and genuine root automatic producer invocations | At d4d24385, source/unit/credential/mapping checks and producers run; known-public/event/cursor2 coverage is unit-level only, not attributed to the blocked root operation |
| New journal-backed root operation | Broken before prepare, RECOVERY_REQUIRED/preflight, one SIGTERM, actual CLEAN_UNIT_EXIT | FAIL `RECOVERY_UNCERTAINTY_LOST`:13 observed markers become12, all4 accepted historical markers retained; refuses before stopped receipt and remote effects |
| Journal-backed live successor/repeat | Code implemented; current new successor is not created | NOT_RUN; no claim of automatic successor semantic acceptance, completed repeat or exactly-once root recovery for d4 |
| Support-only decision packet | Concrete source/closure and pre-stop sequence documented separately from execution | NOT_READY: one remaining retirement-marker ownership/settlement refusal; future delivery checks and production recovery NOT_RUN |
| Full application/cold/ordinary boot | Excluded from this iteration | NOT_RUN; small VM/systemd execution is not installed application or boot acceptance |

## Changed-source CI

Exact runtime d4d243853647728e2b878be8a52d750d278c2e4e:

- HA-native46771740926 SUCCESS:362 native +28 preparation +48 legacy/process/SSH cases, zero skips.
  This checks the changed common Resume path, not installed root/boot acceptance. Artifact15553724363
  SHA256 `acadab26520114e523c1d902377f1e27152dc375488f3920659a28082163898d` retained.
- Phase046771740796 SUCCESS, both jobs: full pytest10472 PASS/1036 skips/724 deselected/7 subtests;
  root258, snapshot31498, native314210/158 skips; coverage PASS and no failure/error IDs. New
  publication tests are present in the full log. Cargo and actual Docker build → provision → failover
  → auth → offline → revocation → cleanup all SUCCESS. Complete uploaded logs/artifacts retained:
  full15554895538 SHA256 `6423feaa6c3149bb4fcf6b6980972e8611d4ab973887e8de445a01f19dc105ae`;
  failover15552893326 SHA256 `4f9e03239a1b3499f0ed0cee12c4e739781f27d6d649c5ec41a53a821dfb344a`.
- Readiness46771741037 SUCCESS. Initial46759254119 ataa32 remains accepted:40 exact own source,
  test and workflow inputs unchanged at d4. This is not whole imported dependency closure reuse;
  changed Resume is covered by the new native/full-suite runs. No new Initial/arming/27fa run.
  Publisher46710236830 atdae5 retains25 exact unchanged inputs; NOT_RUN at d4. Private scoped
  input receipts: `initial-d4-inputs.json`, `publisher-d4-reuse.json`.
- Linux46771741021 attempt1 CANCELLED by the unchanged1-hour job limit. Check annotation explicitly
  records the maximum execution time. Successful apt setup consumed43m43s; standard/root/snapshot
  contexts completed without failure/error IDs, native314 was interrupted. Full coverage is false;
  render/build/extracted-runtime/GTK were SKIPPED, not PASS. Original artifact15556991114 SHA256
  `6e3564563c90fcb6d149f3d64ec8ae22648fa96ce725bc093d2338e66d7066f8`, raw job/check/annotation
  metadata and complete uploaded pytest logs are retained under `linux-d4-attempt1*`.
  One bounded retry of only that CI job was requested at unchanged source and unchanged timeout,
  after retaining the original. Attempt2/job143119958658 SUCCESS: full pytest10472 PASS/1036 skips/
  724 deselected/7 subtests, root258, snapshot31498, native314210/158 skips, complete coverage and no
  failure/error IDs. Render/interaction, paired build, extracted runtime outside checkout and extracted
  GTK/digest steps17–20 actually SUCCESS, not skipped. No source, timeout or test change between
  attempts; no recovery operation was retried. Artifact15560505814 SHA256
  `79a15c61ba37125059f11da258dd875f1eeb3047f5bc994c049de18a474e8c35` retained. Preview15560645676
  SHA256 `5a2bb3c1b45fa327c6a8d338d645cef5699770d12825db7ab128b6d24d947403`, conformance15560550778
  SHA256 `de98ae0015ba2d58a40cad4309199e6c82bcc30e6bdd27aec1ca56149fe634a6` retained;35 preview
  manifest file hashes verified and legacy archive retains6 files. These are CI artifacts, not a
  release, production delivery or new public installer.

The earlier proof-only464 HA46768327833 and phase046768327794 succeeded; its Linux46768327869 was
superseded/cancelled by the substantive journal-source push, not claimed PASS. Full raw runner logs
are not claimed retained: the connector returns head/tail truncation; complete uploaded test logs
and exact job steps are retained. Historical FD44/45 remains UNKNOWN and was not investigated anew.
CI results cannot promote the refused root operation or the support-only packet to READY.
Final `ci-d4-terminal-summary.json` SHA256
`2d87a090d6805c4b5014f13f818069657acd5fb81855dc53746232c12a1aedcc` records all gates, separate
attempts and original scoped inputs. `qualification-summary.json` SHA256
`91b73754a357227431d6a01fe1f249d85585e3f4d27faa5d23901c6e2dd6e69f` records the root refusal.
`final-evidence-index.json` SHA256
`423748bed561448e171179b9c8e911a1241d9c51e000561c4bcaa307afff53c4` indexes205 user-readable
private evidence files; two root-owned launch/capacity originals are explicitly excluded from that
index and retained without permission changes. Their capacity values and stopped leaf allocation
were separately read with normal local root authentication in `stand-retained-readback.json`.

## Proof and root evidence

Negative proof cases cover every original absence field, boot/old binding, accepted/history/authority
hashes, reason/graceful-exit/empty-census flags, predecessor/root/participant/operation, unknown fields,
variant/downgrade and missing/extra/changed source pins. Exact canonical bytes distinguish Boolean
from integer substitutions. Effective selection comes from the accepted predecessor and verified
source map, never the candidate successor. Validation precedes reclosure/generation/open. Lost
successor-prepare replies and replacement controllers validate the same proof without another signal.

### New operation and exact final refusal

At d4, `/root/witness-b7-operation/recovery` selects the genuinely accepted b7 successor from the
preceding464 operation, not a fictional Initial history. The preceding Recovery completion failed,
but its Resume authority/opening had completed and its independent authenticated support observation
passed. This distinction is checked; the old failed Recovery is never retried. Its quiescent store,
online database copy, source publications, authority/history and journals remain retained privately.

The new operation stops at `Recovery.retirement → validate`, before `stopped.json` and before
`/opt/family-connect-support/witness-b7-recovered` is created. Independent read-only `resume.absence`
confirms CLEAN_UNIT_EXIT/graceful exit. All4 accepted historical required markers remain, but one of
the13 markers observed during preparation is absent. Its identity digest is
`e825d35e73361ebf6499cd32e1f37812303a183fa9f24fd973affb0ad5ffd9ff`.
**Ownership, effect and settlement of that marker are UNKNOWN**: retained evidence does not establish
process-owned provenance. A clean process exit alone does not permit discarding it. No marker,
plan or proof is edited; the guard remains intact. Remote is CLOSED, invalidated=false, consumed=null,
with unchanged generation. No new authority/open/business effect occurs in this operation.

Automatic producer invocations before preparation are observed by the actual timer observer. The
journal wrapper runs from a separate immutable installed source capsule with exact b7 module pins,
real restricted SSH and actual system units, not the user fixture endpoint. Post-stop notification
IPC failures remain failures; later bindings success does not erase them. Root source-driven job2
evolution and completed repeat are NOT_RUN. The targeted unit verifier does exercise known-public
state, a genuine ingested event/cursor2, old payload/expiry retention, exact witness substitution and
lost publication replies, without weakening floors, Gate.drain, deadlines or cadence.
The retained effective-b7 and before-preparation local observations both report
`MANDATORY_BOUND_NO_ENVIRONMENT`; the mandatory binding is not replaced by an environment override.

### Retained closure and resource evidence

Private root: `/mnt/data/fc-lab-storage-20261129/results/recovery-proof-after7bcf839f`.
Full d4 source archive `source-d4d24385.tar.gz` SHA256
`20b40ae8292f991f8e2a49397e6c186372aedf11c29e1582a208f2d79e6d0362`;
exact dependency archive `support-runtime.tar` SHA256
`47c289cc03f328ac38c8cb3154b8c7367016f953d8f632b094ca45bb7bcc7a18`.
`successor-manifest-d4d24385.json` SHA256
`0e1ff0089e0e4ce92e1cd579eed1f0d99e841e137b4867e6b88ec030353a8321`
binds complete archives and immutable OS base; result is CONTENTS_BOUND_ROOT_RECOVERY_REFUSED,
not delivery/application acceptance. No prior receipt/package is renamed as a d4 result.

`failed-operations.private.tar.gz` SHA256
`31d90f14bd986565bfe535ff0849baadf5628006f1901042abaaffa37f549422`
retains new failed operations, stores/history, keys, source publications, units and journals; it must
not enter Git or CI. `retained-root-index.json` SHA256
`dcb8abff3da1babfca99f64f9f6dd83bd0ff551baea98e5180d5bb04ccf208f5`
indexes exact private archive contents/modes/ownership. `final-root-readback.log` retains the exact
refusal and unchanged remote bindings; `automatic-before.json` is inside the private archive.

Fresh root-only allocation budget PASS: tmpfs/tmp available1397579776 bytes, root-owned leaf
1073741824 bytes plus134217728 ancillary;1536MiB guest, available RAM11826114560 and4GiB reserve,
swap67088384 bytes. Both root and user quotas were measured separately (root allocation not charged
to the user's nearly full quota). LinuxData evidence free1392181248 bytes with64MiB initial budget;
subsequent closure/staging checks retain124016023 bytes, reserve128MiB staging plus64MiB additional
evidence against1265233920 free. Filesystems are not summed. No full12GiB application budget applied.
After evidence capture the isolated VM is powered off; readback finds no QEMU processes. Leaf
`/tmp/fc-recovery-proof-root/candidate.qcow2` remains allocated1073741824 bytes (logical443023360).
Protected targets/backing chains/reservations and prior failed leaves are untouched; no archive/unlink
of protected leaves, ext4 creation, production access change or GC. Isolated timings are not RTO.

## Earlier source checkpoint — live boundary reached

Source46449b25 root/systemd/SSH operation uses actual997:980 and996:982 and genuine historical192
Resume history with exact b7 effective selection, without editing that plan. Broken-before-prepare,
RECOVERY_REQUIRED, CLEAN_UNIT_EXIT, exact annotation, actual reclosure/drain/generation/Resume and
independent authenticated support observation execute. Recovery.apply then FAILS with
`LEGACY_NOTIFICATION_SOURCE_NOT_APPLIED`, no complete receipt. Only `support-bindings` differs.
Replay of actual private source publications explains it exactly, retaining1 job/cursor1. This
diagnostic is not itself a production witness contract. The failed operation is not retried.

The successor adds an explicitly pinned b7 collector journal, not an ignore-binding option. Actual
collector SSH output is recorded before atomic publication; recovery pins the configuration and
stopped-store publication prefix. Semantic readback replays only those witnesses through the unchanged
notification verifier. Source/unit/credential/mapping drift, incomplete records and expired unknown
effects refuse. Partial publication reconciles the recorded document without another source request.
No b7 pin, timer cadence, manual fail-fast, Gate.drain or notification invariant is relaxed.
23 publication/notification cases PASS, including a known-public job and subsequent witnessed event/
cursor, payload retention, substitutions and before/after-publication reconciliation. New root
qualification and final changed-source CI were pending at that source checkpoint. The new operation's
actual retirement-marker refusal is recorded above; this historical paragraph is not a second NEXT.

Proof checks:16 native SSH cases PASS for non-b7, explicit/inherited b7 and actual192/effective-b7;
typed/nested proof and downgrade extensions4 PASS; final pre-effect successor validation1 PASS.
15 original Resume cases and27 legacy cases PASS. Root setup import failures from implicit private
parent modes remain retained; corrected fixture delivery uses explicit modes and997/996 probes.
This is not a replay or weakening of the accepted dedicated arming component.

## Initial source checkpoint — historical

Source checkpoint after7bcf839f; not a production or root acceptance receipt.

`Resume.successor_proof` constructs the only permitted annotation from the accepted predecessor's
effective selection and verifies the actual installed source closure. `Recovery.successor` uses that
same constructor, exact whole predecessor-document equality and exact root/participant/baseline/
old-binding checks before reclosure. No old stopped proof, source capsule, plan or receipt is changed.
Inherited b7 is selected from the predecessor even when the preparation argument is null.

Prior Resume process context:15 PASS locally (Python3.14.4). Extended native SSH tests create accepted
non-b7, b7 and historical192 predecessors through Handoff/Resume, not forged acceptance records.
They cover missing/foreign annotation and pins, every absence field, target/baseline substitutions,
lost preparation reply and replacement controller. Their execution is in progress at this checkpoint.
The first local SSH attempt lacked its disposable authorized-keys file; its12 setup errors and
interrupt are retained, not counted as a proof-contract result. No production SSH settings changed.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/recovery-proof-after7bcf839f`.
The previous failed root and all reservations remain retained. A fresh1GiB allocated root-only leaf,
1536MiB guest, explicit tmpfs quota/RAM/evidence budget is separate from the excluded full application
scenario. Root endpoint, live b7 cycles, observation/repeat and packet decision readiness remain open
until actual results are recorded. No production delivery, stop, generation, authority or open.

Arming component PASS and27fa installed lifecycle DONE are unchanged. Full application reader,
actual cold/ordinary boot, HA-02, fleet kit/custody/source-host-free restore and onboarding stay open.
