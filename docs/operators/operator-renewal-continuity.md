# Operator renewal continuity — 14 December 2026

## Implemented operator path R1

14December: `IMPLEMENT-OPERATOR-ADMIN-RENEWAL-R1`, starting source `2d9b544a`.
This checkpoint implements the missing composition; it does not authorize applying it.

| Component | Concrete behavior | Boundary |
|---|---|---|
| `scripts/operator_admin_renewal.py` | Loads exact runtime14 and API/import origins on RU; keeps installed coordinator, issuer and participant state; borrows its existing coordinator lock | No host coordinator, authority export or native-source replacement |
| `Endpoint` / `Journal` | Fixed RPC/snapshot envelopes, node/role/source/operation binding, action order, fsynced intent before LocalNode/NL effects, terminal hashes and process identity | Any missing ACK/death/failure inhibits next modifying call; native automatic recovery is suppressed |
| `TimerHolds` / pinned serializer | Own exact timer prestate, no active writers, directory serializer sees own inactive hold, restore only after confirmed completion and independent ACK | UNKNOWN retains holds; no restart/repair/replay |
| `standalone_directory` | Unchanged validator/publisher with two independent security snapshots, crypto/identity/floors and RU byte readbacks after CLEANED | Not transaction-only public-directory; not continuous automatic directory service |
| `scripts/operator_admin_broker.py` | Fixed administrative endpoints, strict host pins, no forwarded agent, stdio only; host independently validates exports and archive hashes before release | No generic command API; credentials stay on operator host |
| `scripts/operator_admin_package.py` | Create-only private package with exact hashes, install/run/readback/guarded cleanup commands and a bounded natural-due window | Package/hash/CLI mode is integrity and intent, not a production authorization provider |

Admission rejects pending or foreign coordinator state, participant owners/unfinished files, earlier
operator latch, recovery requests, changed CRL prestate, changed runtime/config/API, non-due policy,
unavailable transport and active writers. Existing historical recovery requests require explicit review;
this implementation deliberately does not infer that a request is resolved from its age or filename.
Maintenance approval remains operation/current-state-bound,900s; leaf/CRL due and native RPC deadlines
are unchanged. The old OWNER admission and its expired/headroom route are never reused.

40 targeted checks PASS (39 runtime/path checks and1 package construction): real disposable files, actual native cryptographic
renewal and standalone directory logic, process death after intent/effect, lost ACK, wrong/foreign/stale
bindings, forbidden actions, missing independent boolean ACK, pending recovery and foreign holds.
Service/transport doubles in these tests are explicitly OFFLINE. Final-tree preboot separately used
real root SSH and an earlier wrapper (hash4845872b…47532), not the final physical-launch wrapper
(5edc5663…196f). Its receipt cannot establish equivalence after later import/API guards were added.
No production interpreter/environment was changed.

The new fixture contains an actual completed **offline** predecessor generated with disposable authority
at its fixture clock. Archive hashes and profile bytes survive isolated image/boot metadata rebinding.
This is not a second physical issuance or a production predecessor. The physical operator transaction,
if admitted, uses current guest UTC and unchanged due logic, with OLD forwarding never started.

### Sole physical attempt — failed before dispatch

Executed source87062776df43c8a8b9b5cf00144db27658c828a0; sandbox `preview-sandbox-a13f558e749d40a6`.
Launch capsule SHA256 `81b7e5f28612a8281d400c6a2fb0b7182c352c941a8a6e3ef94570f5aac3c129`.
Three fresh KVM guests booted; stopped-image readiness records bind distinct boots and systemd PID1.
At ADMIN_BINDINGS the host runner could not execute `/usr/bin/ssh` (FileNotFoundError).
No operator plan was installed, no operator operation was allocated, and native renewal/directory were
NOT_RUN. The stopped ledger's COMMITTED operation is the **offline fixture predecessor**, not success.
Inside/launcher exits1/1; independent new-material acceptance NOT_RUN. Flush ACK3/3 PASS; all3 ACPI waits
timed out, followed by bounded termination. Own VM/container processes are absent; retain3 stopped images
and disposable authority under the UNKNOWN retention rule. No second physical attempt was made.

After the attempt, the same runner fails the new read-only dependency preflight before any VM starts.
Package assembly also detected that the test dependency archive24713376 is not production API1f1d2c8e.
The host verifier now selects an existing retained1f1d2c8e archive; production pins are unchanged.
The isolated path explicitly pins24713376, while the production path refuses it. This is a separate
fixture binding, not permission to substitute test code in production. These source fixes and the
earlier final-tree receipt have **not** qualified the new sealed composition physically.

Production applicability remains **NO_GO**. Before a separately authorized fresh qualification, supply
and seal a runner with its actual SSH binary/dependencies, rerun final-tree entrypoints with the exact
new source, then prove real RU renewal plus both standalone directories with OLD unavailable.
No safe execution before12:33:26UTC is established. The review package is not permission to install or run.
The implementation retains resource/security/deadline guards and never reuses the expired OLD admission.
Offline package construction additionally reproduced and fixed a missing `sys` import. The builder now
requires a clean source checkpoint, records its own hash, seals all generated files and includes the
existing host-agent environment in installation/readback commands without forwarding the agent.
No registration/load/login persistence, weekly transition, overall2B.1 or production acceptance follows.
R1.1 `authorize_production()` is unchanged and remains denying; explicit human review of this separate
one-shot root-admin procedure is mandatory before any installation, hold or renewal effect.

### Review packet, not an authorization

Private root: `/mnt/data/family-connect-work/operator-admin-renewal-r1-20261214T110229Z/`.
Use only `review-package-final-NO_GO/`; the earlier candidate is superseded and must not be executed.
Source `57f547b0dcc114948b2cacf748ee13a1001b855b`; proposed (unexecuted) operation
`operator-admin-84c603fe8641422b96f733367c6dbc86`; manifest SHA256
`3d90c73802866e8eeda8373cd780f533844f5612583f19a6217eed49966086ac`.
Plan SHA256 `eb7c3900fa2e4fe729164c9bd142f671fc472d449a249893dc9864ef8cd25c9b`.
All10 files are0400 under0500; enclosing private evidence remains0700/0600. The bounded plan window is
12:33:26–12:48:26UTC, conditional on fresh admission, the exact recorded predecessor and CRL27581.
This timestamp is not an approval or a promise of availability; **NO_GO remains in effect**.

| Review file | Effects if later explicitly authorized and admitted |
|---|---|
| `INSTALL.review.sh` | Creates only fresh operation-specific root-owned component files on RU/NL1/NL2 |
| `RUN.review.sh` | RU coordinator lock, own timer holds, original native renewal effects, standalone directory publication, independent acceptance, exact hold restoration |
| `READBACK.review.sh` | Bounded independent state/material reads; cannot authorize replay |
| `CLEANUP.review.sh` | All3 cleanup checks first, then removal of only own confirmed-terminal files/latches; never issuer, native archives or UNKNOWN |

`sh -n` on all4 scripts, manifest hashes, real pinned production API imports and fixed command generation
passed offline. No SSH command from this packet ran. Missing ACK/pending intent/partial outcome retains
UNKNOWN, own holds and access; no automatic retry/recovery/rollback. Fresh readback may establish effects
but is not permission to repeat them. Successful completion would leave authority on RU and admin
credentials on the operator host; original automatic consumers/routes are not repaired by this packet.
Therefore this is one attended operator cycle, not ongoing renewal/directory automation or a week transfer.

Preservation after:42 pins/17 accepted sources and retained chains unchanged (no reported mismatch).
At11:55:57UTC root free8899051520B/inodes8543603; LinuxData26620702720B/inodes18483892,
mounted ext4 `/dev/nvme0n1p7`, still above12GiB. Initial values were8890748928B/8544802 and
28980695040B/18484152 respectively. New retained allocation2356686848B, of which2309181440B
is the3 failed-run images/test authority. Removed own pytest scratch26918912B; historical material
was not cleaned. Stopped-image debugfs reads used no write mount or journal replay.

## Prior decision: NO_GO for application

`OPERATOR-RENEWAL-CONTINUITY-PACKAGE`, source baseline `6c79b7da`.
No ready production command or qualified OWNER-independent operator composition was produced.
This checkpoint is an applicability decision, not a new executor, production authorization or
an extension of the partial fourteen-stage backend. No production mutation, VM, issuance,
consumer switch, grant, authority transfer, restart, recovery or agent change occurred.

Private decision, exact installed argv/targets, full hashes and reproducible offline checks:
`/mnt/data/family-connect-work/operator-renewal-continuity-20261214T1041Z/report.ru.md`.
Evidence directories/files are0700/0600. No credentials, source capsule or raw evidence enter Git.

## Observed inputs, not inferred readiness

- Direct administrative readbacks at10:41:39–41UTC succeeded as root on RU/NL1/NL2 without OWNER.
- All three installed runtime14 sets match the retained executable capsule, aggregate SHA256
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
- Serializer remains `9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353`;
  API archive remains `1f1d2c8e56119c58a44fd3edf7cedf167f6761b7c81a6023e8b600a6049720e4`.
- Current RU transaction still `scheduled-1797242576-08b40e0ab3ec2c7f`, COMMITTED,
  commit_decided=true, first_cause=null; owners absent3/3. No new issuance is claimed.
- Earlier material acceptance at10:22:07UTC: CLEANED3/3, CRL/floors27581, expiry14:03:26UTC,
  due12:33:26UTC. Full strict/material validation was not repeated by this task.
- Prior verified OWNER forwarding expiry12:02:47UTC and HTTP stop-dispatch12:02:18UTC remain
  unchanged. Administrative credentials are separate; future network availability is not guaranteed.

## Concrete missing composition

| Existing primitive | Applicability limit |
|---|---|
| RU `runtime_controller` / serializer | Retains RU authority/coordinator, but its forced NL transport and actual service mounts use the expiring OWNER carrier |
| Direct `renewal_cli` / `SshNode(route=...)` | Remote node command exists, but SSH child environment drops the required RU agent socket; fresh host state is not the authoritative RU coordinator ledger |
| Forced `SshNode` | Sends `CREDENTIAL_RENEWAL_RPC` to `restricted-sync`, not the direct `node.py` envelope; changing the username alone does not adapt it |
| `scheduled_evaluate --directory-only` | Requires the separate `READ_ONLY_SECURITY_SNAPSHOT` receiver contract; renewal RPC is insufficient |
| Accepted `Recovery.OPERATOR_START` | Requires live OWNER mounts/sockets, own timer holds and strictly more2400s route headroom; it cannot serve the post-expiry due operation |
| Existing controller recovery | A pending transaction can select recovery before the new operation is read; a fresh operation argument is not a no-replay/admission guard |

The legacy operator start must occur before11:22:47UTC for the current route, not at the
11:32:47 headroom1800 boundary. Maintenance approval does not turn NOOP into issuance.
Do not change timestamps, grant expiry, frozen predecessor/port/preimage guards or simulation flags.

A separately selected narrow implementation would need:

1. Operation-bound admin transport for both wire contracts, fixed node/role/source/action bindings,
   using existing operator credentials without handing keys/agent to automatic consumers.
2. RU-resident one-shot admission around the unchanged controller/serializer and RU durable ledger:
   terminal prestate, no foreign owners/intents, own timer holds, completed writers and intent before effects.
3. Durable UNKNOWN/no-replay inhibition covering RU LocalNode and NL dispatch, not only the SSH helper.
4. Standalone directory publication through the existing validator/publisher, with both independent NL
   snapshots and RU readbacks; transaction-only `public-directory` is not a post-CLEANED substitute.
5. Exact immutable command/resource/cleanup plan and isolated native qualification, then separate
   explicit permission for its effects. No generic retry, automatic rollback or recovery is authorized.

The proposed integration and these admission/cleanup paths are **not implemented** here. No new
production ports/sockets/units are allocated. Do not treat this list as executable commands.
R1.1 authorization remains denied; offline JSON, source hashes and SSH possession are not authorization.

## Verification and remaining gate

32 targeted retained-runtime checks PASS/0SKIP in the existing locked environment. They exercise
actual parser/transport guards, local durable files/locks, pending-operation selection, policy thresholds
and invalid-config rejection. SSH results and selected controller inputs are synthetic; no service-effect
acceptance follows. Four real entrypoints load with `--help`; no production entrypoint is invoked.
Initial three fixture-directory failures were corrected only in the private tests. One bounded read script
failed on an undefined digest alias; its error is retained separately from production service health.

Physical qualification: **NOT_RUN**, no VM admission/attempt consumed. Missing independent-readback,
crash/ACK-loss/partial-outcome/own-hold recovery gates remain mandatory for the new composition.
Existing historical sandbox `6140e78afb0449fc` remains NOT_ACCEPTED/UNKNOWN.

Safe execution before due12:33:26UTC is **not confirmed**; expiry14:03:26UTC is not a preparation
deadline. This does not prove a future narrow implementation cannot be completed in time.
Registration, load, login persistence and the weekly OWNER transition remain outside this package.
No next implementation or production action starts automatically.
