# MESH capture integrity, receipt capacity and historical recovery — 5 December

This is a source-component checkpoint on the selected RU→NL1 branch, **not full composition,
production closure or admission**. Starting checkpoint50737e650b2db7101ae9ea57c7ccb3fcf977d010,
runtime5c5b3902418975d57673ef5d348598c73d1b1545. Main and existing work remain unchanged.

Source commit `2f180a49bcc4a6edb59a221deea146eda4c4595e` is committed, pushed normally and independently
matched to the remote branch. Main remains `dee8f899d4470a2d1377f33a1b8c33113fd6d163`.
The following documentation checkpoint does not change those executable inputs or deploy them.

## Fresh operating conditions

Latest12:48:26–27UTC readback supersedes the11:54 baseline below. A new real renewal
`scheduled-1796472726-b501caecf37fb4cd` is COMMITTED with independently hash-verified CLEANED
archives and no owner on RU/NL1/NL2. Floor/CRL is27513; both leaf/CRL expiries are16:12:38UTC.
Directories expire16:13:09.240752909/16:13:11.567895416UTC. This renewal used OWNER; no manual
dispatch, application replay or new permission was installed. Later polling is not counted as renewal.
RU HTTP is now16b606b7a141472ab424e6ae9bbbf261/PID3754774, not the11:54 instance. OWNER is active
905d0a1014714ce0b3e82029a258c467/NRestarts7, still bounded reconnect with the same config pin/window.
RU paid-watch is observed running3178d3016ad040d8bd1139d43553f647 with5720 restarts; current success
does not explain prior exit1 or recover discarded stderr. Keep its failure history/UNKNOWN.
Both NL paid-watch invocations remain unchanged/active. No enforcement or gateway change is made.

12:45 exact installed-window readback verifies RU `fc-mesh-day-expiry-1900.timer` at18:59:59UTC,
`fc-mesh-day-load-budget-restore-1900.timer` at19:00UTC and both NL
`fc-mesh-day-grant-cleanup-1900.timer` at19:00UTC. RU load CPU is10%; both NL load CPU is5%.
Keep the configured18:59:30 dispatch deadline and19:00 restoration; no rolling extension.
Evidence: `current-1250/`, `*-window-1245.private.json`, `OWNER-1250.txt` in the private evidence root.

Historical entry readback retained:

At11:54:47UTC all three independent archives verify CLEANED for the latest actual
`scheduled-1796462822-824347515a3a0620`; RU coordinator is COMMITTED and owners are null.
Floor/CRL27512 and both leaves expire13:27:37UTC; directories expire13:28:07/09UTC. This is a
real renewal through OWNER, not NOOP or autonomy. Earlier operations/failures are retained.
RU HTTP is now invocation80b0e98e271d430a9533d8f4d6c4b41c/PID3281092, not the nightly PID.
OWNER is active invocationb27cf8ab0b5e40ea9d88fc760294c7d1/NRestarts5. Its bounded-reconnect config
still hashesf952cf914fad0c11c5d7e8dfefbb574f4365ad6dbe593084c5dac2fc85355fa8; stable sockets
and four continuity consumer overrides remain bound to the approved19:00 window. This does not
explain earlier transport failures or prove OWNER-free reconnect. No grants/window changes occur.

Both NL AWG/TCP/paid-watch units are active with unchanged invocations. RU AWG remains failed,
TCP inactive, paid-watch observed running invocation57677afb6cb14aac925d18cd1f2c0ece with5630
restarts: this is not a healthy sustained prestate. Previously discarded stderr remains UNKNOWN;
no further historical journal search, logging mutation, enforcement disable or gateway restart.
The configured RU8443 public load returns both NL samples around12:00UTC, but this is not a full
user-path acceptance. Keep dispatch stop18:59:30, forwarding18:59:59 and cleanup/CPU10→5%19:00UTC.

## Source → payload correspondence

Exact5c5b code reproduces the reported counterexample: flip one issuer.key payload byte, keep
length/source unchanged, then capture and unchanged verify return WHOLE_STATE_VERIFIED_INACTIVE.
The failing regression and executable old-source reproduction are retained, not labelled flaky.

New intent v2 is the source manifest: full source entry inventory, logical/schema database hashes,
operation/plan/manifest/proof pins, original expiry and explicit committed-WAL/SHM policy. Capture v2
pins its exact bytes. Both capture and independent verify compare the complete payload name set;
ordinary files compare hash/size/kind/UID/GID/mode and directories compare metadata/composition.
SQLite compares kind/UID/GID/mode plus logical/schema state, explicitly merging committed WAL and
excluding SHM. Source inventories and logical databases are rechecked after copying. Payload SQLite
is rechecked before terminal publication. Same-size corruption now refuses
`SOURCE_PAYLOAD_MISMATCH:restricted/issuer.key`, retaining intent/evidence without a successful terminal.
Rehashing a corrupted payload into a new receipt cannot bypass its pinned source manifest.
Old terminals are neither modified nor silently upgraded; unbound v1 success is not new admission evidence.

## Measured inventory capacity

The current private census contains21,336 entries:486 directories and20,850 files, maximum relative
path107 characters and1,326,910 total path characters. Canonical source inventory is4,422,615 bytes,
already beyond the generic2MiB reader. The mapping is the same244-entry/six-root projection, not a
recursive copy of the venv/application or static originals.

| Document | Current inventory JSON bytes | Twice inventory +4MiB envelope allowance | Reader limit |
| --- | ---: | ---: | ---: |
| intent.json | 4,422,615 | 13,039,534 | 33,554,432 |
| capture.json | 4,422,615 | 13,039,534 | 33,554,432 |
| applied.json | 4,654,201 | 13,502,706 | 33,554,432 |

These are inventory contributions and explicit conservative envelope allowances, not invented actual
production receipts. No production capture is taken. Final closed inventory is still required;
preflight and capture reject excess capacity rather than relying on a fixed future journal name list.

The root round trip uses30,000 synthetic journal files in500 directories, with longer names than
the observed maximum and the same high file/directory ratio. Actual durable documents measure
8,613,280 /8,613,546 /8,795,380 bytes for intent/capture/applied. Save → bounded read → independent
verify → apply → completed repeats passes within the original600s test window. Generic read still
refuses all three; it is not relaxed. Schema-specific read preserves root ownership, no writable
group/other, no symlink/hardlink, bounded read, stable inode/metadata, schema/count/path limits.
Same-UID root readability uses an actual read; differing target UID still uses setgroups/setgid/setuid.

## Expired durable recovery

Explicit `--history` verifies/reconciles retained capture and already applied inactive target with
an independent120s read-only observation budget. Original plan, expiry, UNKNOWN and terminal bytes
remain unchanged. Delivered proof copies are used. Missing/partial output is retained, not recreated;
expired ordinary capture/continue/apply still refuse. Historical read never grants admission or
authorizes a new modifying step. A separate fresh effect authority/live-fence mechanism remains needed.

268 focused root tests pass, including the accepted sender/static/HTTP/receiver/SSH/job selections,
committed WAL, corruption/rehashed receipts, large receipt round trips, terminal read/save/fsync
deadlines and real SIGKILL after partial/terminal capture and terminal apply followed by replacement
after expiry. Full installed receiver composition is not replaced by these synthetic closure fixtures.
Intermediate failures remain: old-source corruption acceptance; a missing precondition timestamp
in the scale fixture; a source-pin refusal when the live checkout changed during a long test. The
final test uses frozen source mounts and does not relax either deadline or source guards.

Final candidate root selection:268 PASS in194.39s; CI-context checks27 PASS; public-source guard
zero blocked files. Fresh candidate preflight on RU observes21,434 entries/four SQLite/all27 tables,
with4,442,599-byte source inventory and4,675,258-byte mapped target inventory. Its capsule is
`/run/fc-mesh-projection-preflight-09da94bb1ea1`; it changes no business state or production metadata.
All256 installed sender bindings still match. The older21,336 census and calculations remain retained.

Delivered recovery is also executed independently on inactive NL1, not only in the local process:
operation `synthetic-recovery-1796472994302267145`, capture pin
`5aec96b1522d7f1d7c1fa8faf134e20be7ecc7145bf06cd9271d84013df7572f`, plan pin
`1b80eb3e646fc2776666eabad323432afbccfda5b8201f4cdda88f87a4a24a3f`.
The source controller is SIGKILLed after durable capture; NL1 independently verifies the delivered
artifact and applies to `/var/lib/fc-mesh-capture-recovery-20261205-1215/target` under its actual
machine identity. Its apply controller is SIGKILLed after durable terminal. After the real wall-clock
expiry1796473114, replacement verification succeeds without copying or changing either terminal;
ordinary expired apply refuses. Applied pin is
`e6b1eb03c114c1ec03968b1a9842bcd65c6fa3bb765bdb47a1ddf07d67a9ab1a`.
This explicitly uses synthetic business data/closure fixtures: it is **NOT** full cohort acceptance,
production target apply or admission. No real API/signer starts. Preserve the initial fixture setup
failure (missing container machine-id) and transport permission failure; successor uses a new
synthetic operation, not a rewritten expired plan. Remote result: `delivery-verification-3.log`.

## Still required before production CLOSE

The complete finite renewal/directory/manual/receiver/PAM/PID1 producer and permanent fences are
not implemented here. Existing installed sender/HTTP/static and receiver components retain only
their accepted scopes. Neither a CLEANED renewal nor unit-test CLOSED JSON proves the full cohort.
Separate admission, first-successor-write recovery and actual normal API/coordinator/signer units
using this mapping, permanent8443 ingress and certificate reload still require implementation and
end-to-end native qualification. No production entrypoint is closed; no production capture, verify,
target apply, admission or first NL1 writer effect occurs. RU remains the writer/signer.

APK127/signature remain unchanged; phone upgrade is a separate external acceptance. Old126/desktop
remain RU-bound. New Linux bytes must use a new immutable version/catalog; Windows still requires
an accepted artifact. No client rollout or normal NL1 API acceptance is claimed. OWNER-free due
renewal, reconnection, directory/load and both complete user paths are not accepted; OWNER-off is unsafe.

## Backend and acceptance boundary

Fresh readback reuses the actual NL1 API archive
`8dc28681029ec74b574c91fbc5cec31b13d82aa9817391ded108cdf5844663fe` and TLS lifecycle source
`3cfe3d667a2a8577df838c10db7e97f140986e981dbe13d3a2b1fae1696d23ba`. The IP-SAN certificate ends
10December05:35:56UTC and its maintenance timer is active. There is still no normal API unit,
nginx binary or8443 listener; no normal ingress/reload staging was installed in this turn.
`normal-api.json` from inactive apply is a checked mapping, not a running consumer of that mapping.
The actual target load identity isfc-load993:980, not source994:982; historic load is not a fresh sample.
The accepted APK127 hash is checked again unchanged; no signing/build/vault access, installation or
catalog publication occurred. The existing [handoff](2026-12-04-mesh-client-handoff.md) remains applicable.

| Required result | Actual outcome in this iteration |
| --- | --- |
| Source→payload, receipt size, expired recovery | Implemented and qualified on exact new source; old failures retained |
| Full actual writer/receiver composition | NOT DONE; no full operation or real unified closure proof produced |
| Production closure | NOT DONE; none of the15 static paths, renewal/directory admissions or receiver lifetimes retired |
| Capture / delivered verify / inactive apply | Synthetic recovery fixture PASS; production capture/verify/apply NOT DONE |
| Separate admission / first successor effect | NOT IMPLEMENTED; no NL1 production write or signer activation |
| Normal API / client rollout | NOT ACCEPTED; archive/TLS reused, real ingress/reload/units missing;127 not installed |
| OWNER-free due renewal / reconnect / both user paths | NOT ACCEPTED; latest real due renewal is OWNER-assisted; OWNER-off unsafe |

The missing finite closure mechanism specifically includes installed
`mesh-serialization-ea1bfc9/run_serialized_renewal.py` and the `mesh2-fcb3116414571654/renewal`
scheduled/controller/node paths outside static15, plus their manual/RPC admissions and already
accepted work. CLEANED27513 does not prevent the next launch. Existing local receiver/SSH/jobs
observers still explicitly report downstream/full-launch scope NOT_ATTESTED; a unified producer
must join those lifetimes with independent engine/mailbox readbacks before it may emit CLOSED.
No script in this change upgrades those partial observations. These are unfinished engineering
dependencies, not a newly established external blocker, a need to select NL1 again or missing OWNER
permission. The absent phone affects physical upgrade only, not permission to finish backend work.

## Evidence and gate scope

Private evidence: `/mnt/data/family-connect-work/mesh-transfer-20261205-1155/` (not Git):
`baseline.private.jsonl`, node current/dependency readbacks, `inventory.private.json`,
`receipt-capacity.json`, `integrity-repro.log`, `legacy-confirmed.log`, `focused-final.log`,
`context-tests.log`, source capsules and separate delivered-fixture receipts. Synthetic fixtures
carry explicit NOT_COHORT_ACCEPTANCE scope. Keep original private data/keys/capsules and old failures.
Local capacity preflight: LinuxData mountedext4,64GB free,18.85M free inodes; no protected reservation
or active backing is removed. Disposable test containers are removed, compact logs/capsules retained.

Starting5c5b Linux47465545410, phase047465545464 and wire47465545432 are SUCCESS attempt1, reused
only for unchanged inputs. All source2f180 attempt1 workflows finish SUCCESS by12:52UTC:
wire47519180347; Linux47519180318/job145671441317, including full-suite/render/build/extracted-runtime;
phase047519180507, including tests/cargo job145671441703 and full failover job145671441902. The12:48
IN_PROGRESS observation is superseded by terminal results, not by cancellation or another attempt.
No cancellation/restart/retry-to-green is performed. No native-support rerun solely for workflow
count;27fa/support75/HA-02/custody/onboarding remain
separate. Source/checkpoint pushes are not deployment, public release or transfer acceptance.
