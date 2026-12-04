# 4 December: expired-channel recovery and legacy static metadata

## 13:00 UTC traffic and scoped CI follow-up

Reused the accepted native binaries (NL1 `47996b050529269c9007354adf05c28eb83368727f40006c2149d12b94308e5c`,
NL2 `e113e7e9266419ab4a845a19a5538b4d59a6eed599ad68d071afe65f251afe05`) and unchanged existing
identity. Fresh sequential probes at12:48/12:49 UTC pass authenticated family, HTTPS4/4,
DNS3/3, expected egress and mux; both native processes are reaped. HTTP readiness and
native import return200. No SSH user-traffic forwarding is used. Receipts stay private
in the current LinuxData task directory. This does not accept normal NL1 API, upgrade a
physical device or prove OWNER-free operation. Host import failures before execution
remain recorded; the reused dependency container supplied the missing imports.

Original native-support47244815440 artifact contains XML/log/receipt/collector-sandbox,
but no original terminal-failure reason. It records361 PASS/1 FAIL before SIGKILL at
`accepted()`: expected HANDOFF_OPEN_CAPTURE_DENIED, got MANUAL_RECONCILIATION_REQUIRED.
The diagnostic-only test assertion now includes the terminal-failure, participant drain
error and handoff recovery intent on that exact refusal. Two focused cases pass,
including an absent terminal document with the original drain error retained. Runtime
guards, timeout and production support-only75 are unchanged. This is diagnostic readiness,
not resolution of the original failure; a new isolated native result is still required.
The first local collection lacked LXMF; the successful2-test run used the existing image
with the hash-locked messenger dependency in an ephemeral directory. No shared Docker
network or service was changed when the default bridge was found absent.

Original Linux47244815414 reached the60-minute limit during Local HTTP contract proxy
dependency preparation and was CANCELLED before the suite/render/build/extracted checks.
The exact stalled download is not established by the available log excerpt. New scoped
candidatea959b31d Linux47337993188 passes that dependency step and reaches the full suite,
confirming this obstacle is absent on the new runner, not establishing the old root cause
or an overall PASS. Wire47337992997 is SUCCESS; phase047337993119 is pending. These are
source CI runs, not deployment. Accepted historical phase0/wire/runtime inputs retain only
their original scope; no independent workflow was manually rerun without changed inputs.

## Scope and fresh prestate

Selected work resumes checkpoint `7f2e733d` on the existing
`feature/device-technical-metadata-20261115` worktree. Its successor `26dbf5cf`
contains the separately authorized storage relocation; `main` is not changed.
No HA-03, full HA-02, support-only75, release signing or new client build is included.

Independent strict-SSH observations at 12:30:44 UTC / 13:30:44 Brussels find:

- Coordinator still `scheduled-1796349172-8eb005b411f46d2e`, COMMITTED. All three
  corresponding terminal archives verify CLEANED; all three owners are absent.
- Floor 27504; leaf/CRL expired at 05:53:33 UTC. NL1/NL2 bootstrap units are failed,
  PID0, exit1, last exit about05:56 UTC. Their directories are expired too.
- OWNER reconnect invocation `d1ddc194056b4d65af6ecb0470f7559b` ended at04:29:59 UTC,
  Result=timeout, Restart=no. Renewal/directory/load still bind the expired2232 route.
- Independent paid-watch services remain active. No old operation is replayed.

The user separately approved the new recovery/continuity window ending
**2026-12-04 18:00:00 UTC / 19:00:00 Europe/Brussels**. The old08:30 proposal is
not used as permission. New operation: `owner-mesh-20261204-expired-channel-recovery-1`.
The new forwarding uses `nl1-recovery-20261204-1800.sock` and
`nl2-recovery-20261204-1800.sock` under `/run/fc-mesh-owner-control-20261202`, mapped
to the existing NL1/NL2 SSH endpoints. OWNER stop is17:59:59 UTC, Restart=no;
restricted grant/adapter expiry is18:00 UTC, without automatic continuation.

The first grant attempt refused the changed OWNER source address before any grant
write. That refusal and unchanged grant hashes are retained privately. New grants
retain the same keys/forced commands and pin only the independently observed new
OWNER source, not a widened subnet. Old lines and unrelated grants are preserved.
Root maintenance sandbox qualification passes. The distinct load sandbox reports
NL1 success5.498s followed by NL2 exceeding its existing6s bound; that result is
preserved, not accepted or explained away. Root renewal/directory bindings alone
were switched initially; load remained on its old binding pending diagnosis.

The new recovery first returned runtime75 / wrapper1, RECOVERY_REQUIRED,
commit_decided=true, `NEW_DIRECTORY_NOT_READY`; protected product rows were unchanged.
This refusal is retained. The accepted forward procedure verifies the current
coordinator/node readbacks under locks and starts each already-committed current
gateway exactly once. The same operation then completes COMMITTED, retaining
`first_cause=NEW_DIRECTORY_NOT_READY`. Independent three-node checks verify CLEANED,
no owners, floor27505, leaf/CRL through **16:38:29 UTC**, valid directories and unchanged
authority. Temporary publisher configs are retired and original timer policies restored.
This is RU recovery through OWNER, **not NL1 transfer or autonomous renewal**.

## Explicit legacy static transition

Fresh read-only RU bytes confirm all six static source pins. In particular:

- `private-paid-transport-v2/paid-reconcile.pyz`: `ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa`,
  UID/GID1000:1000,0664; its immediate parent is root:root0700.
- `friends-access/chat-sync.py`: `74234eb8ef84e6d0a140a1da4f20f968c50f863ac815680b874e3799b65ad294`.
- `/opt/apps/family_connect` itself is1000:1000,0775: protecting only the final
  file would still allow directory-entry replacement by the ancestor owner/group.

`mesh_static_close` v2 separates `before` and `after` metadata. The only writable
legacy input exception is the exact paid archive/path/hash/1000:1000:0664 tuple.
It uses a bounded no-follow descriptor read, checks inode/size/mtime/ctime/link count
and hashes the bytes; shared HTTP `read()` is **unchanged**. The CLOSED archive is
root:root0600 and continues to require the strict reader. Other file metadata may
not be changed by this exception.

The v2 plan inventories every parent inode/device and metadata. Its only parent
transition is the exact application root1000:1000:0775 → root:1000:0755, with a durable
intent before nonrecursive fchown/fchmod. Original metadata remains in the pinned
plan, originals remain in the private operation directory, and controller recovery
recognizes the intermediate ownership change before chmod. Final/repeat observations
require protected parents and CLOSED files; they never recreate a lost fence.
All existing traversal bits remain; confirmed root service readers retain access.
Paid-watch is outside the static cohort and is not modified or stopped.

This parent transition is **not deployed**. It is an explicit part of the future
closure plan, not an unrecorded preparatory chown/chmod. Restoring legacy dispatch
after successor admission is prohibited; original bytes/metadata provide custody
and readback, not unconditional rollback authorization.

## Qualification and preserved failures

- 118 root tests pass: static/HTTP/whole-state contracts, exact1000:1000:0664 input,
  parent replacement/write refusal, permanent metadata guards, actual SIGKILL after
  parent chown and archive replacement, replacement controller and completed repeat.
  Log SHA256 `5db4187253fda30c6342358b81413dc1125e2ecd7c8634b0b21406d2d4916a2f`.
- Isolated NL1 PID1/mount-namespace fixture1247 uses all six **actual installed bytes
  and production metadata**, mounting a private complete application root rather than
  changing the live parent. It kills the controller after parent ownership change and
  after paid archive replacement, then resumes with a new controller. HTTP retirement,
  all six denied manual dispatches, readonly completed repeat and seven unchanged
  historical pending markers pass. Actual gateway/mailbox/paid-watch invocations are
  unchanged; temporary units/drop-ins are removed. Private result SHA256
  `19540598fb46fae5e0cbe4bbf8c84c72daa818f17b43976621770bae4c1875c3`.
- Original unit-test FD-shadowing failure is retained, fixed by keeping the controller
  lock descriptor distinct from the temporary-file descriptor. Fixture1245 incorrectly
  overwrote its service-baseline variable with file metadata; its failed cleanup assertion
  is retained (`7c8fd63bf5eb1980f9f1efb4cf7eab4330ef80b9fcd9976027b8b5ed89acc50c`).
  Corrected1246/1247 compare the real preserved service baselines.

The result remains `STATIC_ADMISSION_CLOSED`, **not CLOSED**. No production entrypoint
has been closed. The full actual sender invocation/alternate-path and downstream
composition is unfinished; capture27 tables, independent delivered verify and separate
NL1 admission have **not** run. RU remains the writer/signer. Normal NL1 API acceptance,
126/desktop transition, sustained load, OWNER-excluded due renewal and control reconnect
remain open. `adb devices -l` reports no device; signed127 is not an installed rollout.
Next due opens15:08:29 UTC, within the newly authorized OWNER window; a poll/NOOP is
not renewal acceptance. OWNER cannot yet be powered off.

Production rollback/recovery: retain the new current operation/material and use its
ordinary reconciliation on response loss; do not replay the old scheduled/manual IDs
or restore expired profiles/grants. Stop/remove only this window's forwarding and
exact new grant/drop-in bindings, preserving unrelated services, keys and evidence.
No production writer rollback is authorized after the first accepted NL1 write.
Raw state, originals and failure evidence stay private on LinuxData; no signing key,
profile, database, backup or source capsule is committed.
