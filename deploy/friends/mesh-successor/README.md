# Mapped successor: implementation, not production acceptance

This component stages NEW inactive units and immutable runtime inputs. It never
installs/enables units, edits old units, reopens captured gates, or authorizes its
own admission. Main installs and qualifies the assembled systemd chain separately.
Results retain `continuity_qualified=false` and `production_freeze_permitted=false`:
component tests and initial publications are not sustained-lease, recovery, or
OWNER-free autonomy acceptance.

## Interface and ordering

```
python3 scripts/mesh_normal_target.py --plan PATH --plan-sha256 PIN stage
python3 scripts/mesh_normal_target.py --plan PATH --plan-sha256 PIN bind
python3 scripts/mesh_normal_target.py --plan PATH --plan-sha256 PIN readiness
python3 scripts/mesh_normal_target.py --plan PATH --plan-sha256 PIN activate \
  --admission RECEIPT --admission-sha256 RECEIPT_PIN
python3 scripts/mesh_normal_target.py --plan PATH --plan-sha256 PIN status
```

The immutable `fc-mesh-transfer-operation-v1` plan supplies `operation`,
`manifest_sha256`, `source_sha256`, `expires_at`, and
`pinnedconfigs.normal_target={path,sha256}`. Pins hash actual bytes. Input paths
are absolute, root-owned, non-symlink and not group/world writable. The Python
interpreter may be a final symlink to support an existing venv.

1. Prepare immutable inputs and the complete expected mapping template. Only
   `plan_sha256` and `capture_sha256` may be null. Prepare A's NEW receiver cohort
   INACTIVE separately, before old key/capture pinning.
2. `stage` needs neither actual mapping nor applied receipt. It writes runtime,
   unit artifacts and `staged.json`, never starts anything, and records
   `capture_binding=PENDING_APPLIED_MAPPING`. Interrupted staging is retained,
   not repaired. Main installs/links these NEW units inactive before capture.
3. After real capture/apply, `bind` validates mapping/template and `applied.json`,
   seals `capture-binding.json`, and returns `BOUND_INACTIVE`. This mutation
   requires the ORIGINAL operation window. Package/artifact pins stay unchanged.
4. `readiness` and `status` are read-only, including expired-history calls. They
   NEVER seal bindings. Readiness checks inactive unit fragments/pins, actual UID
   traversal/read access, TLS credentials, free port8443, native node/key match,
   publisher inputs and INACTIVE receivers. B runtime.run uses `bind`;
   pre-activation runtime.status uses `readiness`.
5. `activate` verifies a separate valid permit, writes durable intent, invokes A,
   then independently verifies ALL receivers ACTIVE with identical endpoint,
   effect, permit and snapshot hashes. Only then may C's fresh gate and services
   start. Initial native paid/chat/directory results precede coordinator startup.
6. Completed identical activation retries return read-only status after expiry.
   Partial activation remains UNKNOWN and never auto-replays. API/signer restart
   validates original durable `admitted_at`; listener invocation records are
   distinct from immutable business request records.

Activation starts the coordinator timer, not a manual coordinator invocation. Its first
cycle follows the timer's normal60-second window after initial publications. Acceptance
requires an actual completed service invocation bound to the timer's monotonic trigger,
not merely `TriggeredBy`, an active timer, or a successful manual first cycle.

## Configuration producer

`scripts.mesh_normal_target.prepare_configuration(destination, **inputs)` writes
one immutable configuration and returns `{path,sha256}`. Required inputs:

| Input | Meaning |
|---|---|
| `root`, `target_root` | Disjoint private runtime and applied writable target projection, never captured source |
| `mapping_template` | Root-owned complete template with precisely two null slots |
| `archive` | Accepted normal HTTP archive, SHA `8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe` |
| `native_archive` | Actual maintenance API matching original node `api_sha256`; never substitute normal HTTP |
| `runtime_files` | Installed native module filename to source path, including `scheduled_evaluate.py` |
| `node_config`, `coordinator_config` | Actual native configuration input paths |
| `python`, `unit_prefix`, `restricted_dir` | Compatible interpreter, dedicated `fc-mesh-successor-...` prefix, relative mapped restricted state |
| `tls` | `root,certificate,private_key,bind,probe_host,server_name,port=8443`; optional `lifecycle={path,sha256}` |
| `read_checks` | `{path,identity:{name,uid,gid}}` entries for real target consumers |
| `publishers` | Original publisher and route pins below |
| `successor_receiver` | `{script:pin,plan:pin}` for A's prepared static receiver contract |
| `api_bindings` | `{registration_entry:pin,registration_key:pin,registration_hosts:pin}` |
| `load_publisher` | Optional derived load binding below |

`pin` means exactly `{path,sha256}`. Optional `machine_id` defaults to actual host;
`cycle_seconds` defaults600 (1..600); `max_cycles` defaults1440 (maximum10000).
Legacy `auxiliary_units` is stage-only and cannot pass current readiness.

`runtime.native_archive` and staged `application/native-api.pyz` preserve the
native archive pin. API uses normal HTTP imports; signer/coordinator/check/directory
use maintenance API in separate processes. The external gate is extracted unchanged
from pinned HTTP into a standalone module, without polluting native `control`
imports. No hybrid package or repository fallback is used.

Preserve native source manifest, logical RU role, authority and gateway identities.
Map `live,database,state,anchor` into target state; private state directories must
already exist. Native JSON is canonical WITHOUT newline. Installed dispatch is
exactly `dispatch(node, request)`, bracketed by the external mandatory gate.
Native controller retains schema2 and actual fields `node_config,coordinator_state,
nl_source_sha256,ssh,approved_leaf_crl_schedule,secondary`. SSH uses
`key,known_hosts,target`. Barrier units are exactly API service, chat timer, chat
service, directory timer, directory service, all with the new prefix. Coordinator
Requires signer, not API. API has no publisher Wants dependency. Native RU barrier
resume starts only indices0 and3: API and directory.timer. Directory.timer Wants
chat.timer; both timers require the initial-publications marker, as does paid.timer.
Activation seals that marker only after all three initial publications are verified.
The marker binds operation, plan, effect, admission and exact publication receipts;
status and runtime starts validate those bindings without creating new markers.

## Publishers and receivers

```
publishers = {
  "chat": {"script": pin, "imports": {"relative/module.py": pin},
           "bindings": {"chat-node.json": pin, "chat-sync-key": pin,
                        "chat-known-hosts": pin}},
  "paid": {"archive": pin, "commands": pin},
  "directory": {"routes": pin}
}
```

Chat SHA is `74234eb8ef84e6d0a140a1da4f20f968c50f863ac815680b874e3799b65ad294`;
paid SHA is `ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa`.
Imports are the separately pinned original app `.py` tree. Existing support
publication additionally requires `chat-support.json` and `support-inventory-hmac.key`.
Private namespaces retain the canonical venv and bind only pinned app imports and
new configuration files. No whole Access directory or SQLite/WAL file is bound.
Normal HTTP uses its original `--root` argument. The separate chat adapter verifies
the pinned installed `control.friends.chat_sync` module, sets its `ROOT` to mapped
Access, then executes unchanged74234. This is declared runtime input plumbing,
not a claim that the original script supports a root argument. DB/WAL and atomic
support-file replacement use the same real mapped directory. The captured CLOSED
gate is never used as target runtime.

`prepare_configuration(..., operational_files={absolute_source_path:sha256})`
accepts the exact256+101 runtime dependency manifest, plus resolved Python and
canonical `pyvenv.cfg` (idempotently added and checked). Configuration retains the
exact map and `runtime_namespace`; no module discovery substitutes for supplied
pins. Every load checks those bytes. Real service start records include actual
UID/GID, `sys.prefix`, executable, RNS/cryptography file origins, mount namespace,
cgroup and the dependency-map hash. File change detection excludes access time.

Before capture, install the staged units inactive, then explicitly run
`systemctl start <prefix>-namespace-probe.service` and retain its invocation-scoped
journal. Its structured `RUNTIME_NAMESPACE_OBSERVED` verifies canonical Python,
normal HTTP imports and a separate original-chat process under the private app
bind, without business writes or admission. The probe intentionally excludes
finite target configuration mounts until the mapped target exists after apply;
actual API/chat start records and publication receipts supply that later proof.
The probe is not an issuer, readiness or continuity acceptance. Refusals report a
bounded precondition code/type, never arbitrary exception text.

Directory routes are native `{schema:1,gateways:{nl-amsterdam-1:{gateway,ssh},
nl-amsterdam-2:{gateway,ssh}}}`, exactly matching node/controller identities.
Native `scheduled_evaluate --directory-only` uses real SSH snapshots, publishes
directories and verifies target file hashes.

A CLI is `--plan CONTRACT --plan-sha256 PIN prepare|observe|activate`; activation
adds `--runtime-plan CPLAN --runtime-plan-sha256 CPIN` and the same permit path/pin.
INACTIVE/ACTIVE/UNKNOWN responses bind source/contract/endpoint hashes. A checks
new sender routes, old fences, durable claim and C snapshot. Old keys never reopen.
Logical gateway addresses remain unchanged; the external transport adapter selects
only the matching pinned new physical receiver. The privately bound local NL1
Python registration shim uses the new NL1 forced SSH receiver, avoiding API engine
namespace privileges while preserving the original native request protocol.

Publisher timers are20s, nonpersistent, with no business restart/replay. Durable
request/response/native-result hashes live in `records/publications/ROLE/CYCLE`.
UNKNOWN blocks that publisher. Paid publication does NOT wait for renewal
maintenance (leases<=120s); chat/directory share the coordinator maintenance lock.
Initial SKIPPED or socket readiness never satisfies publication acceptance.

## Fresh load and TLS

Optional `load_publisher={script:pin,config:pin,identity:{name,uid,gid},output}`
invokes main's collector with `--config PATH --config-sha256 PIN --output PATH sample`.
Script/config paths must be readable by actual `fc-load`993:980. NEW output parent
is993:980 mode0755, outside captured/applied business state. C clears groups and
sets actual UID/GID; its30s timer starts only after admission. The exact API route
is `GET /status/server-load.json`. It validates config hash, all3 roles, original
sample ages<45s and valid<=90s envelope, then returns the native APK payload.
Absent/partial/stale results return503, never historic or empty fake current data.

TLS is the real HTTP listener on8443. New path and60s timer observers execute actual
SIGHUP reload and verify the served certificate. Lineage symlinks remain inside
the pinned TLS root. Optional retained renewal source must match
`3cfe3d667a2a8577df838c10db7e97f140986e981dbe13d3a2b1fae1696d23ba`.
The existing renewal job is not duplicated or modified. Its continuing schedule
and actual ACME/firewall lifecycle require main's explicit qualification.

## Evidence and bounds

Results use `fc-mesh-normal-target-result-v1`, shared operation fields, plan pin,
result/effect/pins and activation state. Snapshot is `capture_plan_sha256,
capture_sha256,applied_sha256,configuration_sha256,projection_sha256,runtime_sha256,
machine_id`. Runtime hash is raw immutable C configuration hash. `pins.archive`
is HTTP; `pins.native_archive` is maintenance API; `pins.signer_source` is the
native manifest used by request `expected_source_sha256`.

Permit schema `fc-mesh-successor-admission-v1` binds operation, manifest, C PLAN
hash (not config hash), effect, expiry, activation permission and seven-field
snapshot. B may retain `operation_plan_sha256`. Signer request/result and
`first-effect-intent/result.json` retain actual native requests, dispatch values,
hashes, timestamps and process/unit identity. ACQUIRED is not COMMITTED. Listener,
TLS and schema records remain separate; unknown requests never auto-replay.

`first_effect_scope=NATIVE_OWNER_ONLY` is deliberately not the first authoritative
effect across the target. API issuer counter writes and chat/publication sequence
writes can precede native owner acquisition. `NOT_ATTEMPTED` means no recorded
native dispatch, never proof that no authoritative effect occurred. Every result
sets `earlier_api_publication_effects_possible=true`,
`authoritative_effect_absence_proven=false`, and `old_writer_reopen_permitted=false`;
in particular, activation intent or partial activation cannot authorize RU rollback.
No listener marker is promoted into an API write receipt.

Coordinator timer dispatches a NEW operation every60s inactive. Each cycle binds
transfer/effect/admission, operation ID, process, created/expiry times and<=600s
deadline; writes check before AND after dispatch. Read-only recovery gets<=120s
additional grace. UNKNOWN or unsettled cycles stop further work. Default1440
cycles is roughly one day at the shortest cadence, NOT indefinite policy.
`max_publications` defaults10000 per role. A separately authorized curation/resume
procedure is required BEFORE these bounds; no automatic deletion, authority
extension, or OWNER extension is implemented.

Component tests cover actual HTTP identity/replay/serial/TLS reload, installed RU
acquisition, UID traversal, inactive binding, source separation, new route mapping,
receipt integrity and no replay after unknown activation. Full PID1 qualification
still must show at least two distinct scheduled cycles (COMMITTED then NOOP, or
two genuinely due commits), native publisher continuity, restarts and lost responses.
