# OWNER week-to-week preparation v1

Task `OWNER-WEEK-SUCCESSOR-1` is an offline source/preparation gate, not permission
to switch production. Use `scripts/owner_week_successor.py`. It has **no apply,
renewal, systemd installation, grant installation or cleanup execution command**.
The legacy week and incident packages remain unchanged.

## Trust and inputs

The caller supplies a separately approved `fc-owner-week-trust-v1` contract and
its SHA256. A self-consistent plan is not a trust anchor. The contract binds:

- `root`, operator `uid`/`gid`, accepted `operation`, `plan_sha256`, absolute
  `expires_at` and `forward_expires_at`;
- `files`: relative paths mapped to exact SHA256/UID/GID/mode records for the
  plan, digest file, OWNER runtime/configuration, grants, prepare/forward,
  consumer/terminal receipts and every retained operation intent;
- `acceptance`: path and file binding of the accepted repair result, including
  persistent login-launcher acceptance and saved OWNER resource ownership;
- `login_source`: path and binding of the reviewed autostart source;
- `conflicting_operations`: reviewed unresolved operations; any entry refuses.

Keep this contract, receipts, configurations, component payloads and private
reports outside Git in a mode0700 LinuxData directory. Files are mode0600 or
the retained exact read-only mode. Do not generate trust by accepting an
arbitrary directory's own manifest. Review the external operation/plan anchor
and receipt custody first; preserve the approved contract digest independently.
The tool intentionally does not auto-create or auto-approve a trust contract.

The v1 input adapter checks exact reviewed legacy tool hashes and reconstructs
the actual accepted consumer manifest from the saved predecessor inputs.
Its hash must equal staged, qualified and rebound receipts. The adapter is
version-pinned; reusable generation logic has no fixed predecessor date,
operation, expiry or port pair. Future accepted input formats require an
explicit reviewed adapter, not automatic trust in an offline preview.

## Offline command

```sh
python3 -B scripts/owner_week_successor.py --offline-check \
  --predecessor "$ACCEPTED_WEEK_DIRECTORY" \
  --legacy-tools "$REVIEWED_WEEK_TOOLS" \
  --trust "$PRIVATE_TRUST_CONTRACT" --trust-sha256 "$APPROVED_CONTRACT_SHA256" \
  --output "$PRIVATE_NEW_OUTPUT" --nl1-port 50212 --nl2-port 50196
```

Port arguments are candidates, not a claim that production ports are free. The
pure preparation API also accepts a retained occupied-resource inventory. It
rejects parent/ancestor overlaps and occupied ports, units, sockets and directories.
Production requires a fresh authoritative inventory. Output must not exist; its
parent must be private and operator-owned. No output is written until all checks
succeed. An audit hook rejects process creation, exec/system and socket operations.
No SSH-agent is contacted.

The check first reproduces `PREVIOUS_PLAN_IDENTITY` and
`DAY_SOURCE_PREIMAGE:http-registration` from the old tools. It then prepares two
successor previews from real saved carrier bytes, without SSH/systemctl/network
or a production plan. Their schema is `fc-owner-week-preparation-v1`, with
`simulation_only=true` and `production_apply_allowed=false`. The second preview
is a simulation, **not an accepted operational successor**. Timestamps are scenario
data, not an activation permit/reservation. Expired predecessors and less than1800s
headroom refuse.

## Prepared components and invariants

- Exact604800s window; forwarding ends at expiry minus1s. HTTP
  `stop_dispatch_at` retains the expiry-minus30s dispatch boundary.
- Eleven root/load/HTTP carrier files preserve approved Python/zipapp bytes;
  only route bindings, paths, times, wrapper hashes and manifests change.
  Weekly helpers never receive another86400→604800 patch.
- New OWNER/watchdog configs, unchanged runtime, four socket/proxy unit payloads
  with accepted hardening, and a generation-bound login interface:21 hashed
  component entries in a private artifact, not installed files.
- Grant requests preserve commands, fingerprints and authorized-key destinations;
  no new authorized_keys lines are generated/installed. NL2's two accepted grants
  sharing one file do not require two receipt entries.
- Exact accepted SSH-agent checking functions are preserved as a compiled but
  unexecuted module: expected public key exactly once, `ssh-add -T`, and stable
  operator-owned socket identity. Offline login decisions consume explicit proof
  records; they do not claim a live signature check.
- Cleanup selects only the named new generation, retains every ancestor and
  refuses UNKNOWN/nonterminal outcomes. Cleanup descriptions are not executable.
- Unreviewed intents, missing terminal receipts or conflicting operations refuse;
  no automatic replay or rewriting of historical evidence occurs.

## Reproducible tests

```sh
FC_WEEK_SUCCESSOR_TRUST="$PRIVATE_TRUST_CONTRACT" \
FC_WEEK_SUCCESSOR_TOOLS="$REVIEWED_WEEK_TOOLS" \
python3 -B -m pytest -q -p no:cacheprovider tests/test_owner_week_successor.py
```

Real-package tests skip without private inputs; such a run is **not** offline
acceptance. The accepted run must have no skips. Tests cover retained inputs,
cloned-byte corruption, UID/GID/mode/hash and receipt failures, expiry/headroom,
604801 refusal, conflicts, three-generation preservation, cleanup UNKNOWN/no-replay,
login binding and effect-free CLI checks.

## Integration boundary

IMPLEMENTATION/OFFLINE ACCEPTANCE do not imply PRODUCTION READINESS. A separately
authorized task must bind fresh live prestate/ownership/free-resource observations,
qualify generated components in actual root/load/HTTP sandboxes, supply a reviewed
apply/rollback adapter and install/qualify the new generation's persistent login
launcher. That adapter must consume the explicit predecessor contract, not reuse
legacy date/port guards. Actual SSH-agent, grants, timers, terminal/no-owner state,
material and directory proofs remain gates. No live checks, consumer switch,
retirement or OWNER-off acceptance occurs in this source-only task.
