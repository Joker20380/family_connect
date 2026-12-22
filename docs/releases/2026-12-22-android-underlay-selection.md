# 22 December — Android underlay selection, source-only

## Observation and scope

The owner reports «отлично. все заработало» after the proposed temporary mobile-data-off,
Wi-Fi-only Support ID refresh. Preserve this as user-reported recovery, not an independently
measured full MESH PASS or proof of operation with both networks enabled. No further phone
test, ADB, diagnostic collection or server action occurs in this source-fix block.

The [previous incident](2026-12-21-mesh-emergency.md) retained valid cached MESH material,
SEED_CONNECT timeout, and HTTPS explicitly choosing cellular despite a Wi-Fi overall
observation. Source comparison matched published126. The original implementation chose
the first eligible `getAllNetworks()` entry; enumeration order is not route preference.
Automatic MESH also discarded the pre-TUN DNS choice and selected a resolver independently
of its native protected sockets. This is a demonstrated client defect. The export does not
prove which DNS packet/carrier request timed out or establish a gateway-authenticated session.
The separate earlier sustained-MESH-latency failures remain open.

## Source change

- One physical-network ordering: INTERNET+NOT_VPN required; validated networks first,
  active physical network next, then Ethernet/Wi-Fi/other/cellular and stable handle ties.
  A validated active cellular network beats non-default Wi-Fi; validated cellular beats
  unvalidated Wi-Fi. When all are unvalidated, physical fallback remains permitted for
  restricted-network operation. Validation is preference, not proof of reachability.
- HTTPS, RNS binding and provisioning selection share this ordering. A selected request's
  open/bind failure is not retried on another network. Existing proof/nonce/application
  RPC semantics are untouched. A subsequent independent request can select afresh.
- The automatic owner retains the selected physical `Network` before creating its TUN.
  MESH obtains IPv4 DNS from that network and passes a pinned public JNI protector object.
  Each native socket requires existing `VpnService.protect` success followed by binding
  to the same network. Missing DNS/network or a denied/failed bind fails closed, without
  switching a socket behind an existing session. A new owner selects afresh; seamless
  migration of an existing MESH session is not promised.
- Native Java parameters accept the callback object rather than only `VpnService`;
  existing C entrypoints and `protect(I)Z`, native binary sources, trust, floors, identity,
  profile, readiness admission, timeout and carrier protocols remain unchanged.

## Checks and limitations

Private local evidence: `state-client-build/android-underlay-20261222/` (not Git).

| Check | Result |
| --- | --- |
| Pre-change HTTPS implementation with the new dual-network fixture | Expected FAIL: `HTTPS uses selected Wi-Fi`; cellular was enumerated first |
| Corrected actual Java adapter/network fixture | PASS for API27/28/35 modeled capabilities; active/validated preference, VPN exclusion, DNS/bind consistency, loss/denial/no replay |
| Existing targeted JVM regression selection |101 passed; readiness, cache, bootstrap, cancellation, diagnostic and orchestrator contracts |
| `test_android_public_release.py`, `test_restricted_android_contract.py`, `test_orchestrator_android_contract.py` |51 passed, including new MESH wiring assertions |
| Android35 SDK `javac`: UnderlayAndroid, ChatNetworkAndroid, NativeRestricted and resolved dependencies | PASS; existing deprecated network-enumeration API warning retained |
| Historical `--pipeline` compilation | NOT PASSED on both retained pre-change sources and candidate; missing current PackageManager/AWG/AppVpn platform coverage, `acceptSupport` and native DNS fixture declarations |
| APK, full Android build, native/device dual-network MESH | NOT RUN; not replaced by stub tests or SDK compilation |

Initial helper invocation also failed because the old tool cache no longer contained its
dependency jars. Exact declared dependencies were fetched into this task's private tool
directory from Maven Central and checked against its published checksums. Existing JDK/SDK
were reused; no VM or emulator. Failed checks and their logs remain retained. Only necessary
new Network/protector fixture signatures were adapted; unrelated legacy fixture gaps were
not repaired. Immutable public APK/catalog/source hashes remain unchanged; the historical
anti-regression test has a separately labeled source-only delta, not a new release claim.

## Delivery, preservation and next gate

Installed/public Android remains **0.1.18-beta126 /126**. No APK built, signed, installed or
distributed, no catalog or invitation change, no version bump. Production services, current
OWNER/agent/routes/consumer bindings, RU rollback baseline, materials, authority, DB,
registrations and permissions were not touched. No background observer was started.
The source checkpoint uses `[skip ci]` to avoid automatically starting the client workflow's
APK/emulator builds in this source-only block. Platform/native CI remains explicitly pending,
not waived and not reported green; local focused checks above are the completed evidence.

For the existing phone the reported workaround remains Wi-Fi with mobile data disabled;
these source changes cannot fix an already installed binary. Delivery requires a new version
(never replacement126 bytes), applicable Android/native CI and physical tests: Wi-Fi plus
cellular simultaneously, Wi-Fi-only, cellular-only, and loss/reconnect. For MESH, require
bootstrap/Family authentication, DNS A/AAAA, HTTPS and bounded continued data exchange,
with failures retained. Do not collect diagnostics or operate the phone without renewed
task-specific authorization. No automatic APK/production rollout follows this checkpoint.

Source rollback, if needed, is a normal revert of this source-only commit; no production
rollback is needed or authorized by this report. Historical expiry/PID/PASS observations
are not refreshed by these local tests.
