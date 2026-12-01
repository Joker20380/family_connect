# Legacy installed boundary after05a85b39

Status: implementation checkpoint, **NOT READY**. No production recovery or transition.
27fa installed lifecycle remains DONE. Historical FD44/45 remains UNKNOWN; accepted33ced2a3
Linux/Initial/phase0/readiness are not reopened retrospectively. Changed-source gates are separate.

## Executable changes

- `scripts/control_ha_support_recovery.py`: distinct read-only RECOVERY_REQUIRED preparation;
  live local accepted authority plus exact durable remote bindings, changed process/challenge and
  narrowly checked CLOSED/uninvalidated/unconsumed state. It does not create a normal proposal.
  `stop` writes intent before one pidfd SIGTERM; uncertain signal is not resent. A proven same-boot
  CLEAN_UNIT_EXIT is mandatory before Resume preparation, remote rollover or new authority.
  `apply` composes the existing endpoint/rollover/Resume, independent authenticated observation and
  semantic history check. Completed repeat observes rather than rerunning completed Resume.
  Partial preparation without a plan refuses; no snapshot rollback or inherited capture lease.
- `scripts/control_ha_support_observe.py`: local authority observation has a deliberately different
  result from joint normal acceptance. Joint observer retains remote ticket/consumed/fence checks
  and now independently brackets them with local observations.
- `scripts/fc_legacy_stage.py`: dedicated offline closure delivery to `/opt/fc-legacy-source` from
  complete verified `/opt/fc-legacy-payload`, preserving the existing pinned OS contract. Source,
  native dependencies and images use the existing complete package verifier, not just selected
  Python hashes. A separate declaration precedes normal preparation; staging validates that
  declaration, mappings, package, service UID access and exact units. Units remain under private
  staging evidence, never enabled/reloaded or copied into the live interlock by this command.
  Initial's `INSTALLED_LEGACY_DEDICATED_STAGE_REQUIRED` refusal remains unchanged.
- Separate package kind `fc-offline-legacy-stage-candidate-v1` / `assemble-legacy` binds the
  dedicated reader and destination. Cross-substituting Initial/legacy installer contracts refuses;
  original package schemas and receipts are unchanged. `installation_qualified=false` still means
  contents only, not installation acceptance. Package/installer subset tests36 PASS/1 explicit root skip.

## Qualification ledger

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/legacy-installed-after05a85b39`.
Each new test uses a new operation/root; no failed operation is replayed for PASS.

| Boundary | Executed result | Limits |
| --- | --- | --- |
| Broken before first proposal | First native test PASS,31.15s | Genuine user support/mailbox processes and restricted loopback SSH; fixture endpoint, not root rollover |
| Recovery faults/replacement controller |52 native context PASS,611.73s | Four new recovery cases: remote replies, lost SIGTERM reply, actual controller death after generation/after Resume; includes unchanged observer/preparation/Resume context |
| Dedicated delivery/repeat |21 unit tests PASS,1 explicit root skip | Includes existing installer tests; package verifier/dependency effects substituted in delivery unit tests |
| Root UID delivery / actual endpoint | Delivery attempt1 REFUSED, endpoint NOT_RUN | Root package retained tar uid1000; `LEGACY_DELIVERY_ROOT` before intent/effects, not a bypassed guard |
| Automatic collectors/full application reader | NOT_RUN | Support-open is not application acceptance |
| Legacy cold/ordinary boot | NOT_RUN | No weakening of Legacy.retired or BOOT_CHANGED |
| Successor package/changed-source CI | PENDING | Prior receipts are not successor acceptance |

Initial native setup attempt1 failed SSH authentication because the retired fixture authorization
directory was absent. Its log/XML are retained. Corrected lab authorization only; new attempt2
uses new operations. Context3 selected a nonexistent test path and ran no tests, retained as such.
Original OOM evidence and UNKNOWN memory growth/host pressure are unchanged. No memory/CPU
limit changes and no leak-fix claim. Isolated timings are not production downtime/RTO.

New packagea5b312d5 contents PASS, manifest9de5f163e5427df6cefe883d7dd17af0a94eb406a3fe701c81416723d867ef02;
`installation_qualified=false`. Separate root VM uses clean base read-only, own tmpfs5GiB disk cap,
4GiB guest RAM,4GiB memory reserve,1GiB ancillary budget; actual free/memory checks PASS before launch.
This boot creates the lab, not a legacy cold-transition acceptance. No protected target is used as
a mutable base. Delivery operator must use root ownership explicitly (`tar --no-same-owner`), not
relax the ownership guard. Source review also identified legacy runtime contract files omitted by
the Initial source subset; dedicated extraction includes both pinned support-capture JSON contracts.
New extraction/backend/package subset37 PASS/1 explicit root skip. Earlier source/package remains
immutable and is not promoted by a newer test result.

Root delivery86ee29bc manifestaa38ab32677cc01cebf2551efed75e4a5857f91e3be5cc6ae6dd33a37a1ece21
then refuses before intent because the new owner checker incorrectly applies regular-file write bits
to POSIX symlink mode0777. Corrected only symlink handling: root ownership and in-package resolved
target remain mandatory; writable directories/files and escaping links still refuse. This is a new
source correction, not a PASS for either refused package. Internal/escaping-link root regression added.

Production packet still requires actual root sequence evidence, exact successor closure, independently
qualified management recovery, host-profile qualification and bounded storage/retention. No implicit GC,
HA-02, kit, custody, source-host-free restore or onboarding completion.
