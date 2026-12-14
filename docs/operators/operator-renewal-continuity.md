# Operator renewal continuity — 14 December 2026

## Decision: NO_GO for application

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
