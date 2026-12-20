# Opt-in runtime14 activation laboratory

Run only via `scripts/qualify_runtime14_activation.py`, with the exact installed baseline/API,
candidatee286fc42, unchanged serializer and proposed drop-in. The runner verifies these bytes before
launching. The output directory must be new. No production config, credentials, checkout mount,
host bus, host network or host cgroup mount is delivered.

The Dockerfile adds OpenSSH to the existing pinned Ubuntu24.04 systemd fixture image. The container
uses private PID/network/mount/cgroup namespaces, network none, tmpfs runtime directories and root
only inside the disposable system. Privileged is required for actual systemd mount hardening;
never add host namespace or mount options. Test SSH identities, CA and registry are freshly created.

`lab.py` first exercises baseline native renewal, then verifies terminal prestate, captures own holds,
takes the native flocks, installs the exact candidate drop-in, reloads and reads the actual unit,
and restores the holds. Candidate RU and baseline NL roles execute unmodified runtime modules.
`dispatch.py` unwraps the forced SSH envelope; it does not fabricate native RPC results.
`publisher.py` is an explicit test directory producer, not production bootstrap/client acceptance.
The HTTP/sync systemd workloads are idle. Roles have separate state roots and host keys but share
the isolated container; production OWNER sockets/PAM/agent custody and separate-host isolation
remain outside this fixture's proof.

The file named `sitecustomize.py` is delivered as `runtime14_fixture_probe.py` with an explicit
test-only `.pth` import, avoiding Ubuntu's unrelated system sitecustomize. It observes native call
boundaries, synchronizes a separate real registration writer, or exits the actual controller.
It never changes candidate return values or skips native guards. The remote lost-ACK probe exits
only after baseline node.py has performed the real action. Every case uses a new state/authority;
an uncertain operation is never replayed to repair a test.

Cases: `registration`, `before-effects`, `intent-death`, `owner-ack`, `partial-stage`, `terminal-death`.
The intent-death test **passes by proving NO_GO**, not by claiming recovery. Its changed DB is preserved
and explicit recovery still refuses. Owner/staging recovery is constrained to the tested registry
prestate and runs through the accepted serializer inside an owned transient service. Bare recovery
does not preserve the outer directory-timer hold and is not the qualified procedure.

The two-second timer and aged-but-valid newly generated fixture leaves make the tests bounded without
changing the OS clock or policy checks. They say nothing about production cadence or R2 latency.
Assertions distinguish NOT_STARTED/75, NOOP, ABORTED/75, RECOVERY_REQUIRED/75 and COMMITTED/0.

The runner retains its container on completion/refusal. Save its journals, native state, authority,
command/source manifests and private archive metadata; then stop only the container ID in that
run's receipt. Never interpret container shutdown as successful credential recovery. Incomplete
native states remain retained with their original failure. Do not remove shared images or volumes.

Additional explicit-closure cases are `closure-direct`, `closure-after-recover`,
`closure-restore-failure` and `closure-native-reader-refusal`. They use a separate recovery module,
not a changed candidate. The first two close the marked empty operation after real registration
and controller death, then require a new timer issuance and CRL advancement. Bare closure must fail.
The restore case masks only an owned fixture timer at the post-receipt synchronization point and
requires UNKNOWN/no next issuance. The final case deliberately uses unchanged baseline native RPC
for the proposed observer: actual RPC_SCHEMA must leave ACQUIRING/no replay. The privileged
PREOWNER_READ_ONLY_FIXTURE envelope exists only in this test adapter; it is not production access.
No successful fixture reader may be used to claim a production activation GO.
