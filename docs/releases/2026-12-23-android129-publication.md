# Android129 publication — 23 December 2026

**PUBLIC — 23 December 00:02UTC.** Android0.1.18-beta129/code129 is available through both invitations and the optional signed catalog10. The owner explicitly requested publication before further phone tests; physical/field/performance acceptance is deferred, not PASS.

## Exact delivery

- Package`com.familyconnect.app.friends`, ARM64, Android8.1+/minSDK27; non-debuggable.
- Artifact source`2e802782c1d28f8eaf93d89799933a3eca491af1`; hosted Client builds51193785055 Android job158119819538 PASS. Later release metadata/paid-policy commits do not change this APK source.
- Existing signer`67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a`. Private signing material stayed local; password was entered only in the local vault dialog.
- Catalog10 is optional: minimum supported version1, mandatory_after0. Legacy descriptor and both `/i/` and `/invite/` match. Public126 remains retained; Linux/Windows unchanged.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| [FamilyConnect-Test-0.1.18-beta129.apk](https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.18-beta129.apk) | 50515459 | `44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2` |
| [FamilyConnect-Android-0.1.18-beta129-source.tar.gz](https://185.251.89.19:8443/downloads/FamilyConnect-Android-0.1.18-beta129-source.tar.gz) | 18527939 | `63dce3d9dc8e0603ae8df121b5059dbd13f56a73d62e191391afd7a1802888ea` |
| [FamilyConnect-Android-0.1.18-beta129-audio-source.tar.gz](https://185.251.89.19:8443/downloads/FamilyConnect-Android-0.1.18-beta129-audio-source.tar.gz) | 7602634 | `f30d64ef2d1fdc4ef9861c16301eff3ed2a45df3cf946aa80e011e41ed02bc02` |

[Sanitized artifact/runtime manifest](2026-12-23-android129-artifacts.json).

## Changes and evidence

Verified encrypted AWG/TCP configuration caching without an age limit preserves signature, device/server binding, version floors and denial handling. Bounded foreground refresh and last-successful-normal Auto ordering are included. Current-session handshake/DNS readiness, connection deadlines, a bounded local attempt journal, consented diagnostics and one bounded DATA measurement are included, along with Wi-Fi/mobile underlay selection correction. A diagnostic disk-write failure retains the attempt ID in memory; failed storage does not promise persistence across process death.

Hosted exact-source Android native/JVM/lint and API35/API27 lifecycle/Friends/control, API28/API31 routing gates passed before the ARM64 release build. Local source checks previously passed523 Android unit tests and86 relevant Python checks. Downloaded unsigned APK matched the CI receipt, native/audio provenance and exact ABI; package/minSDK/non-debuggable and16KiB alignment verified. Signed output uses the existing certificate. Full public HTTPS files match the signed/local SHA256 and sizes; APK Range206, suffix resume and unsatisfiable416 responses pass; both invitation/CSP/catalog signatures agree. These artifact/protocol results do not replace physical-device acceptance.

All four exact-source hosted workflows passed, including phase0.198 focused paid-policy/package/126-compatibility checks passed; signed129 is accepted and unsigned129/other-release hashes are refused. Paid descriptor source5ea8e647 was pushed and independently matched to remote main.27 release/catalog contract checks pass after updating publication metadata;16 changed Markdown documents pass link/content checks, and staged source inspection finds no blocked/private files.

Exact signed129 paid descriptor is added while preserving108/119/123/125/126. Only `control/friends/paid_beta.py` changes in the four actual runtime archives. HTTP transitions through a normal graceful stop/start; old HTTP bytes are retained. Operator/reconciler code is replaced with pinned backups, separate collector receives the corresponding overlay, both local collector pins update under the monitor lock and its timer resumes. Transport/watchdog policies, databases, keys and historical uncertain markers are preserved. No forced payment/renewal or RU recovery accompanies this publication.

The first paid installation refused `MATERIAL_WRITER_ACTIVE` before any remote installation intent or effect. Independent readback confirmed all original archives/HTTP process and absent drop-in; the local monitor timer was restored. Both ordinary writers then completed successfully. A distinct second attempt installed the four policies and independently read them back at22December23:59:30UTC. The later normal read-only monitor cycle completed23December00:01:13UTC with3 imported sources and0 production writes; this is not physical-phone or fresh metadata acceptance.

Public assets were staged00:00:09UTC, routes exposed00:00:35UTC, full external assets verified00:01:42UTC, invitations/legacy/catalog advertised00:02:14UTC and independent discovery completed00:02:24UTC. No old asset was replaced. These are actual runtime/publication times, separate from source commits.

## Deferred checks and known limits

Owner phone remains exact published126. No129 installation, reset, consent change, private-key export or post-update data-preservation acceptance occurred. Earlier bounded UI prestate includes own identity card/support fingerprint/settings/contacts. The observed support history was empty and confirmation unavailable; full retained app selections were not inspected. Raw phone and canonical values remain private. Fresh phone authentication, identity/history/settings comparison, dual-underlay/Russian-network failures and70-trial speed/baseline measurements are DEFERRED_BY_OWNER. The affected Russian phone remains unavailable.

NL2 MESH intermittency remains open: one earlier authenticated session had2/4 HTTPS successes; a later independently correlated successful session does not repair it. Five terminal protocol errors remain of unproven timing/cause. Ordinary paid reconciliation applies both NL nodes but gateway-ru is unavailable; RU AWG/TCP/watchdog degradation predates publication and was not repaired. Two-origin DATA_STALLED detection, repeated10-minute DATA checks/Auto action, excluded-own-UID native DATA route and further ТЗ stages remain incomplete. This is not completion of the full reliability specification.

## Recovery and evidence custody

Immutable APK/source/audio use separate129 names; never replace the published bytes or downgrade installed Android. Client correction needs a higher versionCode; catalog correction needs a sequence greater than10. Public126 files and original four ingress files remain retained. Publication stages assets first, verifies their public bytes, then updates invitation/legacy discovery and signed catalog last. Owned server configuration/code rollback must reconcile actual state and preserve all current user databases, keys, profiles and uncertain operations. The exact paid transition retains preimages under `/opt/apps/family_connect/private-paid129-20261223/backup`; the publication journal and original ingress files are under `/root/fc-android129-publication-20261223`. After public129, recovery must preserve its exact paid descriptor: restoring the old126-only policy would reject new129 payments/grace. The local old-policy rollback is therefore blocked after publication; use a compatible forward correction. Never restore an older product database or relax deny/payment enforcement.

Private evidence is under the task-local `publication129-*`, `signing129-1`, `paid129-load-1` and `public129-readback-1` records; raw state, source capsules and secrets stay outside Git. Only sanitized source, descriptors/checksums and documentation are committed. No public notification broadcast or automatic continuation of phone/server tuning follows publication.
