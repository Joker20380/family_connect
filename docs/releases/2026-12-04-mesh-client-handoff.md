# NL1 client handoff — prepared, not rolled out

## Selected transition

The successor remains NL1, `https://185.10.158.212:8443`. Existing Android126 and
distributed desktop clients retain the RU origin. The selected transition is an
**in-place client upgrade**, preserving each existing identity and local data, not
an HTTP redirect, re-enrollment, uninstall, cache reset or downgrade. A readiness
probe or synthetic issuance is not normal API acceptance. Do not shut the old API
merely because a signed client is available.

## Android127 delivery package

Reuse the accepted signed APK; do not unlock the vault, sign or rebuild it again.

- File: `FamilyConnect-Test-0.1.18-beta127-a56e7929.apk`.
- Private local directory: `/mnt/data/family-connect-work/owner-home/.local/state/fc-mesh-transfer-20261203-1845`.
- SHA256: `9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`.
- Size:50482592 bytes; package `com.familyconnect.app.friends`; version code127.
- ARM64,16KiB alignment; accepted payload and release certificate unchanged.
- Certificate SHA256: `67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a` (same as126).

Fresh5December00:32UTC hash verification matches the accepted bytes. `adb devices -l`
shows no device. No installation or public distribution has occurred. The missing
external input is the intended existing device, unlocked with USB debugging approved.

Once the complete server sequence is qualified and a device is available:

1. Select the intended serial from `adb devices -l`; inspect installed package/version
   with `adb -s SERIAL shell dumpsys package com.familyconnect.app.friends`. Stop if
   the package, identity-preserving upgrade path or signature differs. Do not print
   or export private client keys to logs.
2. Verify the exact APK SHA256 above; run
   `adb -s SERIAL install -r /mnt/data/family-connect-work/owner-home/.local/state/fc-mesh-transfer-20261203-1845/FamilyConnect-Test-0.1.18-beta127-a56e7929.apk`.
   Do not add `-d`, uninstall or clear application storage. A failed install is not
   permission to recreate the identity. Record package/version readback after install.
3. Before production admission, use only the separately isolated existing-identity
   rehearsal. Do not route production requests to an inactive issuer or wait for
   production issuance as a prerequisite to its legal activation.
4. After capture, independent verify, fresh old-writer fences and separate NL1
   admission: verify the normal NL1 API over default-trust TLS, existing identity
   challenge/proof consumption, fresh production issuance and retained revocations.
   Observe configuration/chat/metadata/subscription/load as applicable, then real
   NL1 and NL2 native traffic. Preserve lost-response UNKNOWN; do not replay a write.
5. Record a physical-device receipt separately from signing and CI. Until then127
   remains NOT_INSTALLED/NOT_PUBLISHED and126 remains the last distributed Android.

## Desktop transition

The source endpoints for Linux and Windows now point to NL1, including
`/status/server-load.json` and the protected DIRECT/readiness carrier. This does not
change installed releases. Use an accepted native artifact with this endpoint closure
for an in-place upgrade; never substitute current repository source for its installed
generation. Linux requires full-suite, rendering/interaction, six-file build and
extracted-runtime checks. Windows requires its native Windows gate and signed
independent catalog with a higher sequence. No new desktop version/catalog/package
is approved or published by this handoff. Linux47409032060 passed for da9bd93b; current
7656af20 Linux47454858355 is running, with dependencies complete and full suite in progress. A concrete
accepted desktop installer is still a missing delivery input. Keep existing identities
and do not silently redirect old binaries pinned to RU.

## Server-side dependency status

Fresh13:05UTC NL1 readback confirms the accepted TLS lifecycle source
`3cfe3d667a2a8577df838c10db7e97f140986e981dbe13d3a2b1fae1696d23ba`, IP-SAN certificate
through10December05:35:56UTC and active renewal timer. It also confirms **no nginx
binary/service and no normal HTTP candidate unit**. Permanent8443 ingress, a tested
certificate-reload hook and inactive normal API/coordinator/signer units are not yet
staged. The accepted TLS lifecycle is reused, not counted as that missing integration.
The normal API must explicitly bind relocated registry/root, notices export, local
gateway NL1 and the accepted transfer's new gate; signer/state activation is permitted
only by separate admission. Current synthetic HTTP8dc28681 acceptance is not production
readiness. Do not make production CLOSE until these downstream executors, recovery
paths and client delivery dependencies are executable and qualified together.

## Rollback boundary

Before a new owner's first accepted write, use only the reviewed operation's explicit
reconciliation/rollback; an UNKNOWN is not a failed write. After the first accepted
NL1 write, RU must stay fenced. Re-enabling the old writer or restoring a pre-transfer
database is not a valid rollback. Recovery must continue from the admitted successor's
durable state and preserved histories.
