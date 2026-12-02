# 3 December Brussels /2 December UTC — exact reverse refusal and relay handoff

Source checkpoint: `96344c5181baa8ba8096c563fdbe7a1224ba72ae` on the existing feature.
**Operational result: OWNER is still required for maintenance. No production changes in this iteration.**
The accepted full native NL1/NL2 user tests and real scheduled renewal remain accepted in their
[22:49UTC scope](2026-12-02-mesh-autonomous-maintenance.md); they are not rerun or relabelled autonomous.
[New sanitized evidence receipt](2026-12-03-mesh-reverse-boundary.receipt.json).

## Fresh state and finite continuity

Strict-pinned reads at23:03:44–23:03:48UTC verify all3 nodes unowned, the actual operation
`scheduled-1796250690-b9d3213c2f27ce49` COMMITTED with independently verified CLEANED archives,
valid current directories and signatures, CRL/floor27495 and unchanged minimum revision1.
Leaf/CRL expire **3December02:32:13UTC**; authority remains valid through16January22:36:48UTC.
NL1/NL2 gateway invocations a238d219b9fa46f9bfdfd73c6f703d0a /ce736f8052d74e2e9b3ee6db7110948c
and RU HTTP a3e73d9620fa449db2b3a33a3e25d82b remain running with zero restarts. These are fresh state
checks, not a new complete native traffic acceptance. No manual or scheduled operation is replayed.

The23:01:30 scheduled check d1bd65ddf94845f2a06b6b9ed4d171d6 exits0 at23:01:40; transaction/material
remain unchanged, so this is not another due renewal. Next poll at this read is23:16:30UTC;
actual due threshold remains01:02:13UTC3December. Renewal/directory timers remain active with their
original policies and no daemon-reload need; a directory oneshot is in progress at the snapshot,
not assumed failed merely because its timer's immediate NextElapse is empty.

OWNER unit `fc-mesh-owner-control-continuity-20261202.service`, invocation
fd388a65264046428538246d999288f0 /PID629104, is still running. Its start22:05:16UTC plus
RuntimeMax5h54m43s ends **03:59:59UTC3December (04:59:59Brussels)**. Both route configs and the
three leased NL key grants expire **04:00UTC (05:00Brussels)**. NL2's original restricted grant is
unchanged and is not falsely described as expiring. Root and lightweight load route hashes still
match8764d416…/581c49cb…; load retains UID994/GID982, CPU5%, MemoryMax100663296.

`Restart=no` means that transport-process exit does **not** reestablish forwarding automatically.
Keeping the laptop powered on is necessary but not a continuity guarantee against disconnect;
ServerAlive15/2 detects loss, and finite route/grant checks still expire. No new extension, watchdog,
restart loop or background observer is installed. There is ample lease headroom at this read, so an
extra lease is not justified now. A disconnect requires fresh owner/transaction/listener readback
and an explicitly bounded replacement using **remaining** authorization time, not blindly restarting
the old relative RuntimeMax. Beyond04:00UTC requires a new documented, source-bound, independently
qualified temporary lease or an accepted server route. The accepted lease is not auto-extended.

At23:14:21UTC a fresh verified-HTTPS public load read returns HTTP200: NL1 13.3%/age25.66s,
NL2 7.1%/age18.66s, both reason=null. This confirms fresh load publication on the retained path,
not an autonomous or repeated full user-traffic test. At23:16:18UTC OWNER forwarding remains active
with the same PID/invocation, Restart=no and unchanged finite runtime.

## Evidence method and attribution limit

Saved `reverse-after-loss`, physical-loss intents, RU listener snapshots, exact scripts and dedicated
unit outputs are retained. The older `journalctl -o cat` extracts lacked timestamp/invocation fields.
To resolve only that gap, this iteration reads the historical21:00–22:05UTC dedicated journals in JSON:
NL1 613 records, NL2 488. No candidate restart or new network probe occurs. A bounded RU journal read
times out (exit124, zero bytes); that refusal is retained. A bounded read of the existing37,105,526-byte
RU auth log supplies99 matching dedicated-account/session records instead; unrelated log content is
not published. All raw evidence remains private, with hashes in the new receipt.

The candidate source is ee8c2baa47796f7b90ef196db42ad2ebc45649f1, adapter552fbdfeb5ef… and
helperb9b8ed5d97f6…. The following distinguishes **earlier corrected installation errors** from
**later established-stream loss and TCP reconnection refusal**. A TCP timeout proves the failing
stage in these attempts, not the responsible provider, filter or original outage cause.

## Earlier refusals — not the post-loss cause

| Node/stage | Exact invocation | First relevant UTC /exit | Original safe diagnostic and disposition |
|---|---|---|---|
| NL1 local startup |668364ad42474bafa3fb937d4dfc270b|21:07:52.457556 /2|Python cannot open candidate source: `[Errno 13] Permission denied`; new package parents had0700 under umask |
| NL2 local startup |ada1025ffd1f4faeb9d731eb6f05ec84|21:07:54.587299 /2|Same permission refusal, before SSH |
| NL1 SSH authentication |eeb59e54e6ab41b6b4e2c8044594a5ba|21:10:47.230325 /255|`Permission denied (publickey)` |
| NL2 SSH authentication |c910d2314f544dedba7dc24ccba3e229|21:09:53.326652 /255|`Permission denied (publickey)` |
| NL1 pre-auth banner |91f40fc46d3046b09e167700770647bb|21:11:42.036910 /255|`Connection timed out during banner exchange` |
| NL2 pre-auth banner |997b501d678d49c3a5610d665e3f173b|21:12:23.289870 /255|Same banner-exchange timeout |
| NL1 forwarding/listener |0a913d9c2d0f44f39dfc1085791d0b43|21:20:22.729102 /255|`Error: remote port forwarding failed for listen port 40212` |

Prior guarded corrections changed only newly created directory modes and removed the invalid
authorized-key `permitopen="none"` option, preserving server `PermitOpen none`. Later successful
authentication and complete RPC/load acceptance prove those early gates were passed, not that all
network behavior was fixed. The40212 collision had an already occupied dedicated listener
PID1565778, observed21:17–21:18; its checked session alone was retired21:25:10. Per-account RU
ClientAlive15/2 was installed21:25:08, before the later loss test. Do not describe that earlier stale
listener as the cause of the later connection-timeout attempts. Original failures are not rewritten.

## Exact establishment, injected loss and reconnect

**NL1:** invocation44c0c06efc994de4975b465b8184d77b starts21:30:58.068759UTC; RU authenticates its
transport key at21:30:58.680296, peer source port55514, parent sshd PID1610318/session1610392.
The authenticated root RPC sequence and six constrained load reads subsequently pass on both nodes.
The qualification deliberately SIGSTOPs **only NL1 PID3868482**, intent21:37:35.909919, then restores
the same checked PID with SIGCONT at21:38:26.717098. This tests transport loss/server cleanup and
automatic transport reconnect, **not** renewal effects or a new operation.

RU reports `Timeout, client not responding from user fc-mesh-nl1` at21:38:22.982440 and closes the
session21:38:22.986448. The saved RU snapshot at21:38:26.096455 has **no40212 listener**. On resume,
NL1 emits `Connection to 185.251.89.19 closed by remote host.` at21:38:26.720019 and exits255
at21:38:26.734593. This close is consistent with the deliberate pause and server liveness; it is
**not evidence of an unsolicited network outage**. Exact socket-deletion instant was not captured.

**NL2:** invocation53c261d71e284b44a29f28db31f40733 starts21:25:48.898767UTC; RU accepts the key
21:25:49.642686, peer source port54046, parent1594973/listener1595087. No NL2 SIGSTOP was injected.
At21:38:31.895801 it emits **`Timeout, server 185.251.89.19 not responding.`**, then exits255
at21:38:31.899256; RU closes the matching session21:38:31.897600. This is failure of a previously
authenticated established connection, not a validator/startup or key denial. Why its keepalives were
not answered remains UNKNOWN; these logs alone do not identify a router, provider or root cause.

| Node /automatic reconnect invocation | Start UTC | SSH original diagnostic UTC | Terminal UTC/status |
|---|---|---|---|
| NL1 228cf0643d1d4b12b26af4f3f9126eef |21:38:36.749156|21:38:44.959224 `ssh: connect to host 185.251.89.19 port 22: Connection timed out`|21:38:44.965927 /255 |
| NL1 850c264f13e944df8dd314ab60923849 |21:39:13.570406|21:39:21.794625 same TCP connect timeout|21:39:21.800102 /255 |
| NL2 3bd5f7906b0242e19e1fb199f1795c12 |21:38:42.049272|21:38:50.268848 same TCP connect timeout|21:38:50.274086 /255 |
| NL2 84d3a7c83d13490b851d75cc6ff4acdd |21:39:18.546567|21:39:26.755602 same TCP connect timeout|21:39:26.758304 /255 |

These are real systemd `Restart=on-failure`/10s transport restarts, with ConnectTimeout8 and one SSH
connection attempt, **before authentication/forwarding**. There is no post-loss local validation78
or key-denial diagnostic in these selected invocations. NL2's snapshot at21:39:26.077 showing
`active`/PID192356 was taken during the unsuccessful connect; it is not evidence of recovered SSH.

At21:39:22.309210–21:39:23.423636, `reverse-after-loss` root sandbox readback fails NL1 public/inspect
and NL2 inspect/public with inner SSH255, empty stdout and loopback **Connection refused**. Helper
traceback and parser MALFORMED_INPUT are consequences of absent loopback transport, not proof of a
bad credential or remote RPC execution. Both ports were no longer accepting at that observation;
NL2's exact listener deletion timestamp is unknown, but an occupied port did not block these retries.
The outer diagnostic process exit0 only means it recorded the refusals, **not RPC PASS**.

Reconnection was intermittent, not universally impossible: NL2 invocation5987fc1550c14cfebfc5c641ccbb5ade
starts21:39:36.792581, RU authenticates21:39:37.606808 (port41366), but another established-stream
timeout follows21:40:22.895901, exit255 at21:40:22.898745. It does not meet sustained recovery.
The later dedicated IPQoS trial starts21:42:46/47 and also fails qualification; it must not be mixed
with the above baseline attempts. All candidate units/grants were subsequently retired. Fresh
preflight confirms no candidate unit loaded/running; no production consumer was switched to it.

## Decision, handoff and remaining gate

There is **no demonstrated remaining local candidate defect that explains these TCP-connect
timeouts**. The previously corrected local defects do not justify another unchanged candidate run.
The current reverse route fails established/reconnect acceptance. No blanket provider attribution is
made, and no new network audit, mutation RPC or test retry occurs in this iteration.

The [unsent network handoff](2026-12-02-mesh-transport-boundary.md#reverse-establishment-and-reconnect-addendum)
now carries these exact cases. A concrete [service relay contract](../operators/mesh-service-relay-contract.md)
defines SVC→RU/NL endpoints, scoped accounts, end-to-end pins, independent key lifecycle, recovery and
all-three-consumer migration/acceptance. **The missing input is the explicitly authorized always-on
server address and existing access/pin.** It is not safe to substitute a retired node or random VPS.
Until supplied and qualified, OWNER must stay online; the approved finite continuity remains temporary.

One operational NEXT: supply/verify that server route (or demonstrated repair of the existing path),
then accept renewal/directory/load with OWNER forwarding off, a natural due cycle and both full
native user paths. HA/application and support-only75 remain queued. Main, original receipts,
historical UNKNOWN, cf9/27fa/arming and production-profile75 READY remain unchanged.

Checks in this iteration are read-only operational evidence reconciliation plus documentation/JSON/
link/whitespace checks. No runtime source changed, so the accepted159 focused checks are not rerun.
The existing checkpoint's phase0 run46989433556 completes **success**: tests at23:15:04UTC and
failover at23:15:50UTC, head96344c51; the final workflow receipt independently confirms completion.
Earlier in-progress observations remain private evidence. No unrelated code is changed to obtain green.
