# 20December2026 — one qualified RU-only production activation

## Result and immutable inputs

**ACTIVATION_CONFIRMED / SCHEDULED_ISSUANCE_PENDING.** Installation was executed once; its
success is not credential issuance or full production acceptance of the candidate's scheduled path.

- Source checkpoint: `2ebfa06b9ec8f154456aab7fb4bd5036cfb851df`.
- Assessment: `268a01346896d0a92ac23ad8134abec9ee1603ed7b29f77ec23a132c049ed558`.
- Candidate: `e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575`.
- Baseline: `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
- Live admission: `e6ba8c1a72dd77e22e85508fd3188fe5510f2e23cad4fcf9a1fac72d63f5490f`.

All144 assessment members and13 retained qualification receipts were checked. No candidate/helper
bytes were rebuilt or modified. The old review assessments and UNKNOWN/NO_GO outcomes remain intact.
The [sanitized application manifest](runtime14-production-activation-manifest.json) records the
exact new config/drop-in/helper hashes and private evidence digests, not private configurations.

## Admission and actual effect scope

Preparatory independent reads used the accepted NEW operator root-SSH adapter. Actual installed
baseline source/config/API/serializer, current COMMITTED/CLEANED3/3 transaction, absent participant
effects/owners, target absence, timer definitions/enablement and finite transport were checked.
RU had5,461,848,064 free bytes during preparatory discovery, far above this approximately0.31MB
payload; fresh admission rechecked space. This was not a VM build or a relaxed VM storage gate.
43 accepted local pins remained unchanged. OWNER had more than two hours' required reserve.

A read-only native `inspect` for both NL roles, using the installer's actual root launch environment
and exact existing SSH argv, returned exit0/PASS. The apparent difference from the service's SSH
mount namespace was therefore **not** promoted to a missing-environment diagnosis or bypass.
Independent NL root readers then supplied fresh nonce-bound source/config/archive/current-state
observations within the installation admission. RU native checks and locks stayed in the installer.

Admission17:34:15.538545–17:34:45.538545UTC was never renewed after effects. The fixed qualified
`runtime14_preacquire_activation.py --plan … --plan-sha256 … --payload …` entrypoint ran through
the accepted adapter, with root-owned sealed inputs and the exact `commands.json` argv structure.
The small delivery envelope only verified/staged exact package bytes/plan/argv and invoked that CLI;
it did not replace native admission, holds, locking, fsync, installation, acceptance or restoration.

Actual production changes:

| Target | Installed binding |
|---|---|
| `/var/lib/fc-profile-control/runtime14-preacquire-e286fc429f14b270/renewal` |14 files; candidate aggregatee286fc42 |
| Same root, `node-fleet.json` | SHA256 `c4639f3a2b38474c9d7fd3e212f00a022e631f1a84d106871355e964148ba046` |
| Same root, `controller-fleet.json` | SHA256 `8501e1237cb2f2578e536a23e0fcced8df1e1e0760b269339335f1f8ebec6edc` |
| `family-connect-credential-renewal.service.d/zzzzzzz-runtime14-preacquire.conf` | SHA256 `61ba063392498206f2efb32ae17c31081bd6392ad315aeeb4a5756cafacaaf40` |
| `/var/lib/fc-profile-control/preowner-closure-edfabaaeb5213654` | Six exact pinned helpers; retained own payload/plan/command evidence |

The effective chain is unchanged Python/serializer → candidate `runtime_controller.py` → candidate
controller/node configs, scheduled mode. Serializer SHA256 remains
`9a0df90fbfe461f3e826d31bb9124b4c3dc50d2ecac273c927ff14c9bc238353`.
NL1/NL2 remain baselinee9fd3175 with their original configs. Directory service definition, protected
unit properties/transport mounts, DB/coordinator paths, authority/trust/keys/grants/floors and OWNER
are unchanged. Native activation intent/readback/receipt are in the existing coordinator, not a new
credential ledger. The installer records zero direct credential mutations.

## Independent activation acceptance

17:35:23UTC independent readback verifies actual source bytes/import origins/configs, all six helper
hashes, effective serializer/child argv, protected properties, original transaction and native receipt.
The original renewal and directory timer definitions are unchanged, enabled and active. Installer
exit0 and absence of its process are confirmed; there are no unresolved owned holds or workers.
Retained payload/evidence is intentional custody, not an unowned temporary installation.

Unchanged strict17:35:28 checks actual materials/trust/signatures/floors/directories and
COMMITTED/CLEANED3/3/no owners. That strict reader retains its frozen baseline material-validation
inputs; the separate versioned verifier proves the **actual candidate RU entrypoint**, rather than
pretending the old source reader establishes mixed-runtime execution. Four NEW consumer bindings,
HTTP/load and finite control transport are separately checked.

Current transaction remains `scheduled-1797781911-0a613d19f85d1b99`, CRL27634, expiry
**20December19:52:20UTC**, due **18:22:20UTC**. No new issuance is attributed to installation.
NL1 fresh client completes17:37:14UTC: profile200, authenticated, DNS3/3, HTTPS4/4, mux PASS,
expected egress, unchanged existing identity, actual exit0. NL2 control/material proof passes;
its historical trafficFAIL is not repaired or reclassified by this block.

| Measured boundary | UTC / elapsed | Meaning |
|---|---|---|
| Original live admission |17:34:15.538545 →17:34:45.538545 | Fixed30s scope |
| Exact installer subprocess |17:34:18.935136 →17:34:31.927922 /12.992786s | Actual exit0, no retry |
| Admission start → installer exit |16.389376s | Contains the installer interval; do not add them |
| Independent activation readback |17:35:23.674717 | Not a new installation admission |
| Current-material strict |17:35:28 | Existing CRL27634; not new issuance |
| First actual candidate invocation |17:36:55 →17:37:07 / displayed12s | Timer/service identity and exit0 observed |
| New candidate issuance / holds-only duration |PENDING / UNKNOWN | Not measured as zero |

The first candidate invocation is `182e437956a5467abae8f7e65bc1e557`. The terminal and last issuance
receipt still refer to the prior operation. One bounded journal retrieval timed out; the exact
stdout classification remains UNKNOWN. Neither new issuance nor an explicitly read NOOP is claimed.

## One post-due observer, not a future PASS

Actual timer definition: OnUnitActiveSec15min, AccuracySec10s.17:38:11 readback reports the next
monotonic deadline corresponding to17:51:55.604972UTC.18:36:55 is a **cadence projection**, not an
observed trigger:18:21:55 precedes policy due18:22:20. The installed policy's90-minute leaf/CRL
threshold is unchanged. The observer starts20s before the projected post-due invocation.

- Local identity: `fc-runtime14-postdue-20261220-183635.timer` / `.service`.
- Start: **20December18:36:35UTC**; read window600s; strict budget90s; client budget230s;
  hard service deadline **18:52:35UTC**. No waiting for that tick in this task.
- Source SHA256: `574438f2b85ee7d945fc9913b2fa60643b201f413470b4b8c2d54696606c20c9`.
- Private root: `/mnt/data/family-connect-work/runtime14-apply-20261220T1727Z`.
- Scheduling receipt: `observer-schedule-receipt.json`; future result: `post-due-observer.result.json`;
  detailed reads: `post-due-observation/`; bounded client: `client-NL1-after-candidate-issuance/`.

This is the existing accepted bounded observer method with explicit current plan/baseline/due/output
bindings, not a new monitoring framework. Additional read-only checks require marked candidate
transaction protocol, pinned actual runtime/config/argv, actual timer/service timestamps/InvocationID,
new operation, independently verified CRL/leaf advancement and the existing NL1 client probe.
It performs no manual renewal, registration, closure, activation, rollback or automatic retry.
The local service has explicit existing agent binding, Restart=no and a hard runtime limit.
Scheduling was read back; **its result is still PENDING**. Laptop/agent availability is necessary.

## Classification, preservation and next gate

- **SOURCE/OFFLINE:** inherited exact package/57 addressed tests; hashes checked anew, no changed
  runtime/tests and no unnecessary large suite rerun.
- **PHYSICAL_FIXTURE:** retained13 final systemd/SSH cases; not rerun or relabelled production proof.
- **PRODUCTION:** one activation confirmed and current NL1 client PASS; separate candidate scheduled
  issuance remains PENDING. OWNER21December08:59:59, cutoff06:59:59, HTTP stop08:59:30 unchanged.

Preparation-only diagnostics were retained: root-custody read of a product-owned transaction was
corrected to the native reader; an exclusive local receipt collision happened before dispatch; an
observer-preparation import collision invoked an obsolete read-only check, which refused. None
replayed an installation or modified frozen sources. The final bounded journal timeout remains UNKNOWN.
No protected evidence, authority, historical CAS/pins/receipts or shared resources were deleted.

Next: read the single observer's actual outcome. On UNKNOWN retain original evidence, read current
state independently and do not replay effects. Qualified preowner A/B/C is not generic installation
repair, and baseline must not be re-enabled over an incomplete candidate operation. R2's full120s,
natural-run and complete R2 acceptance remain open. Laptop-off autonomy still requires server renewal,
directory, registration and necessary control operations to continue without the laptop; this
operator-dependent finite channel and observer do not demonstrate it.

## Publication checks

Changed-document links, JSON/admission bounds, staged privacy scan and whitespace checks pass.
The full-index `check_public_sources.py` reports one existing failure in
`tests/test_owner_week_issuance_images.py:118`: the unchanged synthetic private-key-census test
constructs a PEM marker around64 literal `A` characters. It is not secret material. This block
does not edit that test, add an exception or claim the whole-index guard passed. CI is read once
after the checkpoint push; no waiting or rerun is requested.
