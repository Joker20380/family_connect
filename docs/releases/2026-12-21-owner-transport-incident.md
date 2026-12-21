# OWNER transport incident — 21 December 2026

## Scope and conclusion

Owner-selected production incident, observed16:20–16:36UTC. Further rollback,
Android development/distribution and relay/R2 work are paused. No subagents,
worktrees, production edits, blanket restarts, grants replacement or application
RPC replay. The already restored RU baseline remains installed.

**Current OWNER control transport is working. Its earlier interruption is real,
but an IP/network change as its cause is not established.** The current generation
had already recovered automatically before this inspection. No manual recovery
was necessary. Russian phone/data-plane acceptance is still PENDING.

## Laptop → RU and the first error

- Actual unit: `fc-mesh-owner-recovery-20261221-075435-d688ef5c.service`, transient
  fragment under `/run/user/1000/systemd/transient`, no drop-ins. ExecStart runs
  `/usr/bin/python3 -I` with the retained `continuity-mixed-20261221T0752Z/plan/owner-package/continuity_transport.py`
  and that package's `owner.json`; config SHA256
  `58b71427463970f664f8c2d73390f672affaa9d31b7a7089e0503df355e34e05`.
- Active parent708817, SSH child708818, invocation
  `82b8643f074c460292b61325cb4af098`, NRestarts1, current status0.
  Same process/invocation/config remained present at the final laptop readback.
- First error in the bounded incident journal:14:40:25.041UTC,
  `Timeout, server <RU> not responding.`, old process exit255. At14:40:30 systemd
  restarted the **same unit/generation** under its existing Restart=on-failure
  policy; `CONTINUITY_ATTACHED` appeared14:40:31.134UTC. This is roughly6s from
  detected timeout to reattachment, not a measurement of total outage duration.
- `/proc/<actual PID>/environ` gives agent socket `/run/user/1000/gcr/ssh`;
  SSH child has the same value. Socket connection and `ssh-add -l` under that
  exact environment pass; required configured identity is present. Both parent
  directories are0700. Configured key, pins and SSH binary hashes/uid/gid/modes
  match. An interactive-shell agent was not used as substitute evidence.
- Routes to RU/NL1/NL2 use `wlp0s20f3`. Tailscale is active, but its table52
  contains tailnet host routes, not an exit/default route for these servers.
  Current public source was read from the receiving RU guard's `SSH_CONNECTION`
  and independently from new NL administrative sessions; the observations agree.
  Private source addresses are retained locally, not published in this report.
- Bounded laptop journal14:35–14:42UTC contains the OWNER timeout, but no matching
  NetworkManager/logind suspend or link-change evidence. No historical public-IP
  transition is proven. A bounded historical RU auth-journal query exceeded15s;
  it was stopped, not replaced with an unbounded scan or a guessed old endpoint.

## RU forwarding and current consumers

Independent pinned root administration confirms both listeners:
`127.0.0.1:56212` and `127.0.0.1:56196`, owned by **sshd-session1202341**,
FD12/13, socket inodes1329171030/1329171031. Current guard1202342 and its attached
receipt bind these same inodes, PID/start time and unchanged expiry. The previous
session802891 has a14:40:25.924UTC `HEARTBEAT_EOF` stop-intent; current session
has no corresponding stop-intent in the observation.
The guard's source/destination tuple also matches established TCP inode1329170870,
owned by that same sshd session, not a stale endpoint copied from an old receipt.

Current generation socket/proxy pairs, not older leftover socket filenames:

| Target | Current socket inode | Proxy PID | Destination |
| --- | --- | --- | --- |
| NL1 | 53581908, device28 | 803830 | 127.0.0.1:56212 |
| NL2 | 53581909, device28 | 803836 | 127.0.0.1:56196 |

Both generation-specific sockets are0660 root:fc-load. The aliases `nl1.sock`
and `nl2.sock` inside consumers resolve to these exact device/inode pairs.

- HTTP candidate1156671 and server-load805570: inspected their **live mount
  namespaces**, with actual process uid/groups; both sockets are readable/writable.
- Renewal and restricted-directory-sync were idle oneshots, hence no live PID
  namespace existed at that instant. Short collected read-only diagnostic units
  reconstructed their **current effective BindReadOnlyPaths**, without starting
  either application. Both see/access the same current sockets and root adapter.
- One diagnostic initially rejected an empty supplementary-group argument for
  HTTP; only that filesystem probe was corrected to `--clear-groups` and passed.
  This was a diagnostic invocation error, not a consumer transport failure.
- Current wrapper/config pins match: root adapter `abed841cb855…`, load adapter
  `8b2e3a53156f…`, HTTP carrier `79a19988e1ea…`. Existing current binds were retained.

## End-to-end channels and source restrictions

Exactly one requested native read-only `inspect` per NL used the installed
baseline's command builder, current renewal consumer adapter and current binds,
not direct root SSH. Operation label: `owner-incident-readonly-20261221`.
Each request was bounded25s; no retry or state-changing action was sent.

| Path | Exit | Native result | Response binding | Duration | stderr |
| --- | --- | --- | --- | --- | --- |
| RU adapter → OWNER → NL1 | 0 | PASS | valid | 2.95s | empty |
| RU adapter → OWNER → NL2 | 0 | PASS | valid | 2.58s | empty |

Separate direct pinned root checks on RU/NL1/NL2 also succeeded. Relevant
authorized-key fingerprints were matched to the actual OWNER, registration,
load and sync identities, rather than treating an arbitrary key entry as relevant.
RU OWNER key has no source-IP restriction. Current NL1 sync/load and NL2 load/
registration continuity grants have no `from=` restriction and expire
22 December07:54UTC. NL1 registration and NL2 sync matching entries also have
no source-IP restriction. Older expired/source-restricted entries were neither
selected as current evidence nor restored or deleted. Effective sshd policy and
firewall readbacks were retained; current source is not fail2ban-banned on RU/NL1;
NL2 has no fail2ban installation. Pins and forced commands were not weakened.

**Additional transient, not concealed:** around16:32UTC a fresh independent RU
administrative SSH authenticated successfully but stalled before session-command
output and exited255 with server-response timeout. A per-command IPQoS=none
readback succeeded; subsequent controlled default and IPQoS=none reads both
succeeded at16:33:42/16:33:44UTC. Therefore QoS is **not** an established cause or
a deployed fix. Exact stderr is retained privately. OWNER PID/invocation/restart
count did not change; this is not evidence that the two verified consumer paths
failed. No SSH/OWNER configuration change was made.

## Renewal, directory and affected peer

- Native installed source/import closure on RU/NL1/NL2 remains
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
  RU effective renewal ExecStart still selects the retained baseline/configs,
  not the paused candidate or a newly reconstructed build.
- Current transaction `scheduled-1797861167-faff97f4c88ccc6e`: COMMITTED,
  commit_decided=true, first_cause=null. All three native state directories
  contain only operation.lock/archive/completed.json; current receipts CLEANED,
  archive manifests verify9/8/8 files. No active node effects/owners found.
- Current material and policy hashes equal the completed rollback readback.
  Both gateway leaf certificates and CRL expire21 December17:53:14UTC;
  authority expires16 January2027 22:36:48UTC. Both gateway floors remain
  minimum_crl27642/minimum_revision1. Pending revocations0.
- Renewal16:22:06–16:22:16UTC exit0, invocation
  `c61d67df6fb14a11a296d83eb0484f9c`. Directory16:33:50–16:34:02UTC exit0,
  invocation `9dff72c3165c4311892a89078b630130`.
  Both timers enabled/active/waiting; no timer hold was introduced. A new
  credential rotation was not forced or claimed as observed in this check.
- Same affected device remains registered/unrevoked and assigned NL1. Its AWG
  peer is in the NL1 registry and live allowed-IPs set. Paid-watch observation
  age1.89s: registered=true, allowed=true, result=applied, reason=noncohort,
  matching revision0; AWG and paid-watch active/NRestarts0.
- No current target MESH grant/certificate row was present in that RU query;
  this is distinct from AWG eligibility. Nothing was reissued or restored to
  manufacture such a row. Current system-wide authority/grants were preserved.
- Same peer's latest handshake remains21 December07:13:04UTC. No fresh Russian
  phone attempt was available: same old-Android/network attempt and websites
  **PENDING**, not FAIL. No beta128 installation/distribution.
- Pre-existing RU AWG timeout failure remains explicitly separate and unchanged;
  this check does not claim that unrelated service was repaired.

## Evidence and remaining work

Private evidence is under ignored `state-client-build/owner-incident-20261221/`:
actual process/agent observations, bounded logs, receiver sessions, namespace
probes, raw inspect responses/stderr, native state and matched grant observations.
No product DB, keys, profiles, client identifiers or raw evidence are committed.

| Private receipt | SHA256 |
| --- | --- |
| laptop-before.private.json | dc047eac5d91be764ed5d779ca6cb445900249e3ab9a73e3132880ef687d15f2 |
| ru-transport.private.json | 4f8b1365455b611c62be1a61df8e66b235476fb143b87d2c7f4e26340e64575e |
| consumers.private.json | cc831a2660dd11335fe77b05e734db9b4a0238f86c3ad402e53eefaddfa2c678 |
| http-namespace.private.json | f84cd9c992ee5474bac8d56b4fd99b8bd176bb3fc66af9b6beee049785073d01 |
| bindings-final.private.json | 5057b6a4fe7ee042d1cf013dee47b2124a6416a0c9d6e4b33c32e1033cb6c87e |
| NL1-affected.private.json | 3dfa42d6c3e2a276d9e88af8070b609de41b82ba33ea12ce8c47d73869c6f311 |

Remaining limitations: original interruption trigger and later isolated admin
timeout cause are unproven; Russian client acceptance is unavailable. Existing
OWNER expires22 December07:53:59UTC; transport grants expire07:54UTC. Those limits
are unchanged, not silently extended. No new generation, rollout or queued task
is authorized by this verification. Documentation-only repository change; no
full VM suites or historical four-route matrix repeated.
