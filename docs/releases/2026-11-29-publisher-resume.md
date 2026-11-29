# FC publisher continuation — 29 November 2026

Started from clean local/remote ede5b4295cf85325f64a4f799343ca1bd349eb82 on the existing feature
worktree. Main da94566a stays unchanged. Cleanup/successor177/3/174 is complete and is not reopened.
Production OWNER/FC/common Docker, vault, HA key and public B are not changed.

## Current result — source797fb8e9

126 focused checks pass in14.87s. Exact native46205797830 passes8 controlled windows with two binds,
physical parent/restart verification, both networks before first process, one start and late old
request fencing. Independent reader verifies source hashes and exact effect/identity receipts.
Artifact15287169040 is SHA256371f3707af59fb189f6846ea55069a3bd7f88ac217741642a4c5d3ed3088bad3.
Exact source797fb8e9 CI4/4 SUCCESS: phase046205797921 (tests and failover), Linux46205797953,
native46205797830 and readiness wire46205797855. Full pytest artifact15287879172 (SHA256
19e106970f5074902a5515c9a0511454c83b95124a8035f50c447c886aad1162) independently confirms pipeline
completion, required context coverage, source SHA and no failure/error IDs.
Unchanged Android/VM/B acceptance was not manually rerun.
The intermediate c21e7b4f failover build failed an existing full-stat assertion in
`test_current_custody_does_not_relax_gate_drain` when atime changed; artifact15288285220 is retained
(SHA2569d2d6695efdd7d245a8a25ae34b777f6a41edb3bba2ef9a3f569d40fa854563e). Its tests job passed;
this intermediate refusal is not hidden or used instead of final797fb8e9's successful gate. No
unrelated Gate.drain code/test was weakened or repaired.

Private immutable evidence index `publisher-vm-native-evidence-v1.private.json` binds37 artifacts,
readers and source capsule: SHA256174cd62dae0fe2a123724a8ef93e03409b9fcc40fdba1f6fc80615f16b430eff.

| New isolated VM observation | Result and limit |
| --- | --- |
| Operation / boot | 51144fd70547cb7496785e5bd9360322 / fc9ed2a2-05b6-46b3-8e9b-fd17f3958fa7; new source/home/coordinator root; predecessor sources untouched |
| Deterministic interruption | Durable publisher intent, `before-create` hook;4 complete receipts and empty accepted-effect ledger at107.942s; controller1404 killed, replacement6210 |
| Continuation effects | New fenced epoch; create/connect/start each admitted and completed once; exactly one publisher with correct bindings, two networks and0 restarts |
| Earlier effects | All4 receipts byte-identical; PG/console IDs/config/StartedAt and support authority unchanged; independent common SQL/IPC/login/pages/sealed-state readback passes |
| Concrete new blocker | Pinned `GET /containers/<id>/archive?path=/tmp/publisher-cycle` returns404 for actual tmpfs; PID/starttime-checked `/proc/<pid>/root/tmp/publisher-cycle` exists and advances without restart |
| Preserved refusal | PUBLISHER_READBACK_UNKNOWN; callback exit1 is known, but original child stderr was discarded by the lab wrapper. Do not retroactively invent its precise exception |
| Acceptance limit | Exact pinned publisher observe returns null; normal phase not entered; full application receipt absent; following ordinary boot not attempted |
| Data scope | Queue independently confirmed empty; no nonempty-business-publication deduplication claim |

The independent archived-operation reader verifies exactly3 accepted/response records, replacement
epoch, the4 original receipt bytes and preserved failure. The read-only process-root probe diagnoses
the observer incompatibility; it is **not** a qualified replacement observer or a manually supplied PASS.
165.35s is the new failure time, not recovery budget. The first diagnostic host reader used a wrong
console alias and its refusal is retained; the corrected reader selected actual deployment names.
The host SSH call waiting on a systemd oneshot also timed out after15s; it was not replayed. Remote
unit/journal and durable operation were reconciled instead. Neither host observation failure changes
the pinned guest source or reopens a failed operation.

### Durable storage actually used

The earlier4GiB-overlay proposal refused6509559808 required versus6425726976 free. A separate explicit
3.75GiB capped attempt passed6241124352 required versus6412976128 available on `/`:4026531840 file
growth cap +2147483648 preparation reserve +67108864 ancillary/extent-metadata/capsule allowance.
`fallocate --keep-size` reserved actual blocks without extending QCOW2 EOF. A synthetic write/read and
overflow probe verified the growth cap, base preservation and readable QCOW2 after refusal. Its first
overly strict allocated<=file-cap assertion failed because extent metadata used4096 extra bytes;
that failure is retained and metadata is explicitly included, not hidden as virtual capacity.
QMP confirmed both base nodes read-only; original failed-base SHA remains
289b6313a84b51a91067c182a667c2f4b751e421fb13934434c78846653df375 after shutdown.

New failed overlay is fully retained with its backing dependency: file1073348608 bytes, allocated
4026642432 bytes, SHA256e2e6ba586d5edce6beb87bb3865dc4178b1846a98698392447f95eadb0ccb91e.
This is **not an independent disk**, backup or source-host-free restore. Only the disposable VM was
powered off after evidence capture. End measurements: `/`2684858368 free/8723518 free inodes;
`/mnt/data`1665159168 free/18989553 free inodes. Another same-bound attempt requires3556265984
additional bytes on `/` at that observation; filesystems are not summed. Protected accepted/original
failed/new failed disks remain out of cleanup.2GiB is a preparation reserve, not business storage.

**Single NEXT:** qualify the narrow publisher readiness readback for the real tmpfs shape, then
perform new-operation resume/normal cycles/following boot on suitable durable storage. No broad exec
allowance, readiness restart, old-operation source replacement or cleanup is authorized by this result.
Complete offline dependencies/export/packing, installation acceptance, impact/recovery packet and
fleet recovery remain open. Source797fb8e9 and this documentation checkpoint are not a release.

## Original refusal: exact limit

Private evidence is separate under `~/.local/share/fc-input-staging-20261128/publisher-resume-afterede5b429`.
The original operation ac2b8ace9c8433bc63252571eb35495e, failed.json, publisher intent, four complete
receipts, source pins and full failed disk remain unchanged. The retained admission archive contains
25 permit hashes and25 matching response hashes. Those records lack the request preimages, route,
role, operation and response status; there is no durable publisher-adapter launch record. They cannot
prove whether publisher apply started, create was sent/admitted, or old publisher dispatch settled.
All three historical claims remain UNKNOWN. Neither container absence nor cgroup death repairs them.

## Narrow candidate protocol

The optional boot blueprint pins publisher name/spec/two networks. Prepare binds it to a fresh
operation, boot and runtime, with mandatory labels. The existing AuthZ service hosts a finite publisher
ledger: durable admission precedes each exact create/connect/start; matching response plus independent
effect inspection records creation's full effective Config/HostConfig/mappings/identity. Subsequent mutation first
compares that immutable observation, network identities and never-started state. Foreign names,
changed bindings, previously started/stopped processes and unsupported mutations are refused.

Replacement fences the prior dispatch epoch while keeping any already accepted request PENDING.
Late, unaccepted old requests are denied; accepted old requests must produce their own matching
response before the next transition is permitted. Each effect can be admitted once only. Missing
objects after accepted create, missing observations, unreturned requests and non-success responses
remain UNKNOWN. A crashed/restarted plugin cannot reopen the existing admission directory as an
empty ledger. Generic pending=0 is not a publisher receipt and generic Transition.step is unchanged.

Only the explicitly pinned publisher phase has a continuation callback. It configures both networks
before first start, observes running-but-not-ready within the existing45s deadline, and never restarts
for readiness. Completed application receipts remain on their strict observe-only path. Source-only
checks exercise controlled before-dispatch, create/response loss, created/not-started, partial-network,
start/response loss, ready/not-complete, late-old-request and competing-controller windows.

## Diagnostic source checkpoints (historical)

99 focused checks pass in16.37s; real Engine29.1.3 controlled-window CI is pending this push. The new native fixture
uses only synthetic empty-queue behavior and exact pinned interpreter-image/Engine dependencies in
an isolated CI daemon. It does not claim business-publication deduplication for nonempty queues.
Full FC VM resume, independent publisher readback, normal collector/timer convergence and following
boot have not yet passed on this source. Original host-network and B acceptance remain unchanged.

First native CI46203193068 on e46bb848 refuses at the initial bridge readback before publisher dispatch:
`DOCKER_BRIDGE_CONFIGURATION_CHANGED`. Artifact15285909378 (6882 bytes, SHA256
68092db50d0635623ffe9df5a15311babc512ec477ba97e8b6e7bdc591466ecb) is retained privately.
The fixture now records requested/actual network prestate and pins Engine-expanded empty IPAM fields,
while requiring original subnet/gateway values and refusing nonempty unexpected additions. The
production bridge policy is not loosened; this is a synthetic-fixture correction, pending new CI.
Successor native46203368418/eb32792a confirms the extra empty frontend IPRange field and passes that
binding, then retains a connect response-hook KeyError / PUBLISHER_DISPATCH_RESPONSE_UNKNOWN.
Artifact15286956501 is preserved (SHA256 ea4cffa78f84f540949f4be5fe9fd19986f2f38ced6b9cf3de92cf872b89b8bf).
The isolated fixture adds exact synthetic response-shape diagnostics before changing protocol checks;
no response is marked DONE from a guessed field or a generic pending count.
Diagnostic native46203571390/a48aeaa2 preserves artifact15287040520 (SHA256
8695b3126dc2363c1ce4e4fff9d5456c083518fcac77b320be7d8b32d93576cf). For network connect, Engine AuthZRes supplies
request identity and ResponseHeaders, but neither ResponseStatusCode nor ResponseBody. Create/start
do supply status in the successor observation. The successor
keeps missing status unknown rather than manufacturing HTTP success: a matching response boundary
must also independently read back the exact created specification, connected endpoint or first start.
A missing/mismatched effect remains UNKNOWN.100 focused checks pass in8.185s, including this real
response shape and a matched response with no effect; native qualification of the change is pending.
Native46204097305/e43fed34 confirms create/connect receipts but refuses the start response's full
identity/spec comparison. Artifact15286083882 (SHA256
5aa88efc94c208e893edbacb28365e566a5349842cd7ff28e8e0278c3bb4ec7f) is retained. The ledger now retains
the observed immutable projection for exact before/after diagnosis; no drift exception is guessed.
Diagnostic native46204243494/ef8235e8 retains artifact15286594633 (SHA256
b60274393e9512af781185dce6bc9fe76f9939e541a24c2a1de30732addf1cad). The only projection difference is
Engine's first-start OomKillDisable false→null: both mean OOM killing is not disabled. The semantic
projection normalizes only that null to false, retaining the raw field in response evidence. True,
other HostConfig fields, IDs, configuration and mappings still compare strictly. Native recheck pending.
Exact native46204565675/bce804c7 now passes all8 controlled windows, physical parent/restart, both
networks before first process, one start and same-boot observation without repeated effects. Artifact
15286729814 is SHA256 a8044a6ee343acbe1db24a569b4983f5370c559ac4fa24a9d936a4c2e0ec3177.
The new VM fixture uses separate source/application/coordinator paths, never rewrites predecessor
pins, and pauses deterministically after publisher intent before first dispatch. A separate reader
checks the three effect receipts, binding, advancing publisher cycle and empty synthetic queue.
VM execution/storage qualification is still pending; this fixture is not an installation package.
Exact c21e7b4f native46204975331 also passes8 windows; artifact15286658854 is independently verified
(SHA2567536ff0f93a84efe37a3c7cd380f3fc068337678d6d4d645b8327b5bc806f16c). Fresh read-only production
inspection then identifies nondeterministic Mounts array order: both FC publisher/console retain the
exact mapping multiset. The candidate now sorts only that array, retaining every mapping field and
duplicate; its native fixture uses two distinct read/write and read-only binds. Exact-source recheck
is required for this correction, not an unchanged VM/B rerun.

## Initial capacity observation (historical)

Fresh `/` free6686908416 bytes,8721232 inodes; `/mnt/data` free1669591040 bytes,18989657 inodes.
Protected accepted and failed disks are not cleanup candidates. A full independent24GiB copy plus
reserve does not fit. Any bounded alternative needs an explicit growth cap, independently read-only
base-chain identity and durable evidence before use; no silent thin/RAM/reflink substitution.
Full offline dependencies/export/packing peak, coherent capture, production impact/recovery packet,
encrypted kit, independent custody, linked fleet resume and source-host-free restore remain open.
The final project outcome remains: «Подготовил VPS → указал IP, доступ и роли → запустил ввод →
получил проверенный активный узел».
