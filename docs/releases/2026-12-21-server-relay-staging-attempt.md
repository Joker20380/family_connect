# Authorized transport-only staging — 21 December 2026

## Outcome

**STOPPED_RU_PREPARE_PARENT_CUSTODY; activation NOT_RUN; prepared-only NL1 cleanup blocked.**
Same session/worktree; one authorized attempt, no delegation, new VM, R2, reboot or consumer cutover.
The sealed executable package and its timestamps were not modified. No step was replayed.
Times in the table are entrypoint subprocess intervals; own input/admission delivery precedes
them inside the authorized window and is included in the effects inventory below.

| Boundary | Actual outcome |
| --- | --- |
| Source/admission | Manifest,19 payload hashes, source closure, qualification receipts and rendered commands match. Fresh host/boot/pins, file bindings, resource absence, storage, definitions and production strict collected before effects. Full RU ancestor custody subsequently refuses the per-step admission. |
| Bootstrap | NL1 11:30:05.005–05.172, RU 11:30:06.684–07.049; exit0. Versioned review sources and retained input/admission/evidence files only. |
| NL1 prepare | 11:30:23.819–24.402, exit0; real server-generated key, own account/group, config/source/pins/nft definition and unit. Independent public-key/custody/receipt readback before RU delivery. |
| RU policy/grant | 11:30:34.120–34.256, exit1 PARENT_CUSTODY before execution lock/native intent. No account/grant/drop-in/reload. Independent read confirms absence. |
| Service UID transport/listeners | Activation NOT_RUN; no processes/listeners/nft table. No banner or application-authentication claim. |
| Production/admin preservation | Fresh strict after refusal, exact effective argv/UID/mount and definition checks, unchanged HTTP/load sockets/processes, OWNER, timers and root/unrelated sshd policies. Direct administrative reads still work. |
| Own cleanup | NOT_RUN: sealed NL1 cleanup requires missing activation receipt. Exact inactive residual inventory retained; no fabricated receipt, activation or unqualified deletion. |

## Exact package and first cause

Manifest `125e6e299abccd287150f29c2ee11753e88193076780f37b0eb1a298d26b5d96`;
plan `8cf35528972e951d818d2e8bdb2f52ca0272ef7e3f070fd28487bbe0f4970ec5`;
source `ceb3008e5735ae2f60266837152b7f26ae2cf7d0`;
closure `795f7d636f8244d58d244c8def569a050529016db07e24ca65eaf1e4893e7448`.
Operation `server-relay-staging-20261221-r1`, original window11:30–12:00UTC.

`server_relay_staging_step_v1.fresh` calls `server_relay_service.checked_file` for the protected
RU `/opt/apps/family_connect/friends-awg/known_hosts`. File bytes/custody match the captured
binding, but ancestor `/opt/apps/family_connect` is UID1000/GID1000/mode0775. The root-owned,
non-group-writable parent predicate refuses it. This is the first actual refusal, not an SSH
authentication failure or a production credential incident. No retry or chmod workaround occurred.

The local preflight checked exact file bindings, not the complete parent chain; the isolated
staging fixture used root-custodied protected files. That gap allowed NL1 preparation before the
RU guard refused. Historical fixture PASS retains its original limited scope; it is not production
acceptance. A future revision needs exact-role custody admission **before any effects**, not a
weakened generic checked_file or omitted known_hosts protection. This attempt stays consumed.

## Effects and residual custody

Actually performed: root-owned versioned review bootstrap and own uploaded inputs/admissions on
RU/NL1; NL1 group/account61020, own directory, transport-only key and public key, source, pinned
known_hosts, config, egress definition file and disabled unit. No nft rule was installed; no service
was started/enabled; no sshd reload was executed. Administrative/RPC/signing credentials and
laptop agent were not copied. The private transport key remains only on NL1.

Independent public fingerprint:
`SHA256:FropTn5ufmDp99sgJ60Byv/dV4PapblaxT4/STL1Vcw` (ED25519).
Its actual prepare receipt, public-file readback and custody hashes are retained privately.

NL1 residual: `fc-relay-stage-src`61020:61020, shell nologin, no home/mail/spool/linger/run-user
resources observed; `/var/lib/fc-server-relay/server-relay-staging-20261221-r1/NL1/` contains
exactly six receipt-bound files: transport-key, transport-key.pub, relay.py, known_hosts,
config.json, egress.nft. Seventh file is
`/etc/systemd/system/fc-server-relay-staging-20261221-r1.service`: disabled, inactive/dead,
MainPID0, empty InvocationID/ControlGroup/DropInPaths. No UID61020 processes or own nft table.
RU has no UID61021 account/processes, grant/drop-in or ports46212/46196 listeners; no RU native
prepare intent or receipt. Bootstrap/review/input evidence remains intentionally retained on both.

The qualified cleanup's NL1 branch unconditionally reads `NL1-activate.receipt.json` and requires
the activated nft shape. Neither exists. Calling it would not be a qualified prepare-only cleanup;
activation merely to create its prerequisites is prohibited. Thus cleanup is **not confirmed**, not
silently treated as successful. The prepared state is known; unperformed cleanup is NOT_RUN.

Private evidence root:
`/mnt/data/family-connect-work/server-relay-integration-20261221T0930Z/production-staging-20261221T1112Z`.
`staging-outcome.private.json` identifies the first cause and full receipt-bound residual inventory.
`prepare-only-recovery-plan.private.json`, SHA256
`4a5730bdd9da613a6f891b5623c243c7c96d8afa0ca5e80d681173150e60c673`, specifies the exact next
scope; it is **SPECIFIED_NOT_EXECUTABLE_NOT_AUTHORIZED**, not a replacement executable package.

Required narrow recovery: source-qualified prepared-only helper; original plan/intent/receipt hashes;
new <=30s admission and independent no-activation/no-process/no-grant/no-listener facts on both hosts;
all seven file/custody bindings and no extra resources; own durable cleanup intent, exact NL1
file/account/group removal and daemon-reload/readback. Preserve review sources and evidence.
Qualify crash/lost-ACK/foreign-file/process/nft/receipt negatives before production use. No RPC,
activation, key export, RU grant mutation or old timestamp/receipt rewrite is part of this proposal.

## Production and acceptance separation

Fresh strict11:13:15 and post-refusal11:33:08 confirm natural
`scheduled-1797851261-fe13eb49f9f366ac`, CRL27641, COMMITTED/CLEANED3/3/no owners,
native signature/trust/floor/directory checks; leaf/CRL expiry21December15:08:20UTC.
Actual candidate service invocation11:07:40–11:09:01UTC exits0. No manual renewal or observer replay.

Current consumer definitions, effective argv/UID/mounts, HTTP/load processes/sockets, OWNER and
timer definitions/enablement are unchanged. Directory naturally receives a new InvocationID during
the work; raw ExecStart hashes include dynamic execution metadata. Independent final argv and
definition comparisons confirm preservation rather than demanding frozen scheduled PIDs.
Root/nobody effective sshd policies remain equal. All staging connections use existing direct
administrative transport, not a new working relay. No new NL1 client result is asserted.

Supplemental bounded journal read for additional schedule details timed out after8s; it was not
retried, is retained separately and does not replace the first staging refusal or successful strict.
Next policy due is not independently asserted by this report. OWNER22December07:53:59,
HTTP07:53:30, grants07:54:00/cutoff05:53:59 remain unchanged.

Application RPC through staging: **0**. Consumer cutover: **NOT_RUN**. Laptop-off autonomy:
**NOT_ACCEPTED**. NL2 traffic FAIL, original observer UNKNOWN and all historical R2 outcomes remain.
Only documentation is published; no private key, configuration, state DB or raw evidence enters Git.
The private attempt protection index retains186 files/2646825B, SHA256
`c0896fe3fe5d2c798c31ec459b04bdd45f8aa5ad35efe608d76aae52992322ed`; it records no deletions
or historical verdict changes. The NL1 transport private key is deliberately not in that local archive.
