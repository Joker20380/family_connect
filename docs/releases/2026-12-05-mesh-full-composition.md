# MESH RU → NL1: executable composition checkpoint, 5 December 2026

## Scope and baseline

Selected branch: `feature/device-technical-metadata-20261115`. Starting checkpoint
`80d5665f2426221f5b445c99941c83568f592a25`; accepted capture runtime
`2f180a49bcc4a6edb59a221deea146eda4c4595e`. Main remains `dee8f899` and is not changed.
Accepted Linux47519180318, phase047519180507 and wire47519180347, attempt1 SUCCESS,
remain evidence for unchanged inputs; they do not qualify the new source or the migration.

At13:35UTC all three nodes report operation
`scheduled-1796472726-b501caecf37fb4cd` COMMITTED with verified CLEANED terminal archives
and no current owner. Floor27513; leaf/CRL through16:12:38UTC. This is OWNER-assisted,
not OWNER-free acceptance. At14:05 RU HTTP invocation remains16b606b7/PID3754774;
OWNER has changed to68d74f8b/PID679026, NRestarts11. Consumers retain their stable sockets
and bounded reconnect. RU paid-watch reports5849 restarts: its discarded diagnostic
UNKNOWN is preserved, and running does not establish a healthy prestate.

Approved stop times remain18:59:30UTC dispatch,18:59:59 forwarding and19:00 grants/cleanup
and temporary RU CPU10%→5% restoration, 5December2026.19:00UTC is20:00Brussels.
No extension or production policy mutation is performed by this checkpoint.

## New executable interfaces

- `scripts/mesh_transfer_operation.py --plan PATH --plan-sha256 SHA ACTION` uses one
  pinned operation, participants, manifest and original deadline. Native closure/delivery
  adapters have separately pinned argv, plans and sources; shell evaluation is forbidden.
  The existing capture, delivered verifier and inactive target-apply implementations are
  called directly. Only the six final proof hashes may fill the frozen capture template.
- `scripts/mesh_successor_admission.py --plan PATH --plan-sha256 SHA ACTION` is a separate
  admission gate. It binds the verified capture/applied mapping/runtime, rechecks actual
  inactive target units and fresh six-role old fences, and reserves the canonical
  `/var/lib/fc-mesh-successor/authority` registry. A different target/controller root does
  not create an independent admission registry.
- Durable intent plus read-only status/reconciliation preserves uncertainty after a lost
  response. `--history` does not extend capture authority or permit another admission.
  New normal-runtime cycles require their own bounded cycle record and the retained exact
  admission permit, rather than editing the transfer expiry.
- First-effect verification reads the real signer request/result chain and native owner
  or checksummed terminal history. Listener startup is not a write. Native owner acquisition
  is an authoritative effect and forbids automatic RU rollback, but is explicitly NOT a
  completed migration or completed credential issuance.

The new cohort/proof producer, mapped runtime and native-chain fixtures are still under
integration. Their presence in a working checkout is not an accepted executable chain.

## Composer/admission component checks

37 focused root tests PASS in23.68s, including actual SIGKILL/lost responses, retained
UNKNOWN/no replay, immutable proof-slot materialization, target/apply recovery, stale and
foreign live fences, canonical-registry exclusivity, rejection of already-live target
writers, post-expiry read-only cycle evidence and the final post-I/O budget check. Durable
terminals survive a late reply. These tests deliberately use component adapters and do
not replace the native receiver/engine chain. Both isolated `-I -B --help` entrypoints
pass. The exact test command, image ID and four source hashes are retained in
`B-checkpoint-37-tests.log` at the private evidence locator below.

## Evidence and retained boundaries

Private evidence locator: `mesh-composition-20261205-1334` under the existing
`/mnt/data/family-connect-work` evidence area. It contains bounded operational readbacks,
the fresh256-binding sender runtime match, actual installed receiver/mailbox/runtime
capsules, and native substrate observations. Keys, profiles, databases and raw capsules
remain outside Git.

The disposable stand has real PID1, SSH/PAM/logind, actual installed AWG/Xray/receiver
and mailbox applications and isolated synthetic state. It has no production network
route. Its native directory publisher uses the existing real gatewayruntime/SeedManager/
FamilyTLS core with the isolated packet provider; this does not attest production Telemost
or the full production MESH user path. Earlier preparation failures remain in the evidence
directory; they are not erased by a later successful preparation.

No full operation/evidence PASS is claimed yet. Production closure/capture/independent
verify/apply/admission are NOT_RUN. NL1 normal8443/API and client rollout are not accepted.
APK127 remains unchanged; physical upgrade requires the absent phone. Old126/desktop
RU-origin transition and an immutable new Linux version/catalog remain separate rollout
requirements; existing0.2.11 bytes must not be overwritten. RU remains sole writer/signer.
OWNER-free due renewal, reconnect and both-NL user paths remain NOT_ACCEPTED; OWNER-off
is unsafe. Do not start production CLOSE until the entire downstream chain and recovery
have passed, and do not reopen RU after an accepted successor authoritative effect.
