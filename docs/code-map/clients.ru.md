# Клиенты по платформам

[Paired delivery diagnostics04.10](../releases/2026-10-04-paired-delivery-diagnostics.md),
source-only: `carrier/sessiontrace/delivery.go` задаёт bounded flow/fragment schema,
`reliablestream` и `telemost` собирают состояния, `sessiondiag.Sample` передаёт их
из `wholedevice`/`roombroker`. Android `RestrictedDelivery`/`RestrictedTrace` сохраняют
last8+first_failure через существующий `DiagnosticRing`; `scripts/correlate_restricted.py`
сопоставляет flow и message IDs без утверждения одновременности/причины потери.
Тесты: `delivery_test.go`, `diagnostic_test.go`, `reliable_framing_test.go`,
`RestrictedDeliveryTest`, `RestrictedTraceTest`, `test_restricted_correlation.py`.
Старые экспорты совместимы; новая диагностика ещё не установлена на owner63/gateway.

[Restricted session terminal diagnostics03.10](../testing/restricted-session-diagnostics.ru.md):
локальный patch, не rollout; общая safe-проекция Go/native/Android, первая причина
разрыва и session tag, без изменения transport/auth/retry policy.

[Общая карта](README.ru.md). Платформы используют общие форматы, но не один общий runtime.
Положительный Python/C# тест не доказывает работу Android VPN или Windows broker.

## Android

### Underlay selection —22 December source-only fix

`UnderlayAndroid` orders eligible physical networks by validation, active-network status,
then Ethernet/Wi-Fi/other/cellular preference with stable handle tie-breaking. Absence of
validation does not forbid restricted-network provisioning. HTTPS, RNS and provisioning
use this ordering without replaying a failed request on another network. `AutomaticVpnOwner`
retains the selected network before the TUN; `RestrictedTunnelEngine` uses its resolver and
the same `UnderlayAndroid.protect(int)` for native sockets (VPN protection then network bind).
Lost pinned networks fail closed; a new owner/session can select afresh. Native JNI still
uses the existing `protect(I)Z` callback; authentication, carrier and wire formats are unchanged.
[Tests, source-only status and physical gate](../releases/2026-12-22-android-underlay-selection.md).

### Protected ICE route — Android117 source candidate

`carrier/underlay.Network.RouteIPv4` derives the protected UDP source address without
transmitting a payload. `telemost.webRTCSettings` restricts host/STUN candidates to that
address for protected clients; unprotected server settings retain IPv4 behavior.
`underlay_test.go` covers real Pion multi-address/STUN and bidirectional VP8, plus denied,
closed and cancelled protection. No Java binding, wire, retry or auth policy change.
[Correlated116 system evidence and117 delivery gates](../releases/2026-11-04-mesh-protected-ice-route.md).

### Unified server picker — Android113

`GatewayPicker` now derives one ordered list from Russia plus the admitted gateway
registry, retaining the physical selection across every mode. `AutomaticConnection`
rejects Russia's unsupported MESH fallback; `FriendsAccessAndroid.normalProfiles` uses
the existing schema3 explicit-node vault for NL Auto. Secondary Auto/MESH readiness
remains node-scoped. `ServerLoad.parseAll` validates each status `nodes` binding without
country fallback; `ServerLoadPresentation` shares the85% threshold/segment model with
`ServerLoadMeter` and the selected-server bar. Missing/stale/CPU-only semantics remain.
`FriendsActivity.serverRow` uses the owner-selected hybrid flat list: right-aligned
squares/percentage, green selected fill and `ic_check`, not cards or radio circles.
`GatewayPickerTest`, load model tests and API27/API35 dashboard/language instrumentation
cover selection, refusal, meter geometry and rendering. Exact113 is signed, installed
in place on the owner phone and published with optional catalog7; MESH stability is separate.
[Release evidence](../releases/2026-11-04-android113-server-picker.md).

### Per-node MESH readiness — Android112 candidate

`RestrictedGateway` keeps the legacy primary wire contract and storage namespace,
wraps secondary requests through the same HTTPS/relay routes, and checks the returned
node before exposing the inner native-compatible delivery. `RestrictedVault` uses
separate AndroidKeyStore aliases/AAD/files; `ReadinessReceiptStore` and `FriendsRestricted`
scope receipts, refresh futures, restart reconciliation and denial state to the node.
`AutomaticConnection` passes an explicit target to `RestrictedTunnelEngine`; default
Auto/chat paths continue using primary readiness. No cache-floor weakening or identity
reset. `RestrictedGatewayTest`, `RestrictedCacheTest` and the opt-in disposable
`RestrictedGatewayStorageRuntimeTest` cover targeting, replay floors, process restart,
cross-node ciphertext substitution and lost-file/key refusal on API27/API35.
`MeshMeetings` uses the same vault class under other names for the links of the second call service, which it may
discard and learn again ([record](../releases/2026-12-24-android-standing-meeting.ru.md)).
The second gateway/common writer and node-scoped HTTP backend are installed. Android112
exposes both MESH targets; it is not yet public or a handset traffic acceptance claim.
`GatewayPicker.readinessTargets` keeps primary foreground prewarm for Auto/chat and adds
the selected secondary in MESH mode. The existing timer and activation callback share
this selection; separate scopes/caches/ACKs remain in `FriendsRestricted`.
Operator `scripts/read_readiness_ack.py` can read an explicit node/device's receipt
under all-activated admission and require its reported version code. Device selection
comes from a private0600 file, not output/argv; missing scope never falls back or
selects the latest user. `tests/test_read_readiness_ack.py` covers readonly source and
packaged execution, wrong node/device/version, revocation/expiry and safe failure.
ACK receipt inspection is not an APK attestation or handset traffic acceptance.
[Current gates](../releases/2026-11-04-mesh2-android112.md).

### Transport-specific gateway picker — Android112 candidate

`GatewayPicker` defines explicit AWG/TCP nodes plus Russia, two Amsterdam-only MESH nodes
and country-based Auto choices. `FriendsActivity` retains the manual node across modes and recreation,
without persisting a selection or connecting during initialization. `GatewayPickerTest`
and `DashboardLayoutRuntimeTest` cover the model and real spinner callbacks on API27/35.
Public beta111 still contains the previous four-entry picker; this source change does
not alter installed APKs or add per-node load telemetry.
[Source/runtime checks and delivery boundary](../releases/2026-11-04-mesh2-android112.md).

### Android 8.1 compatibility release111 — 3 November

`AppUpdate` parses signed `min_sdk` (legacy catalogs default31), checks SDK support
and reserves100% for a length/SHA-verified transfer. `AppUpdateUi` rejects incompatible
downloads and separates archive verification. `scripts/sign_update.py` derives the
SDK floor from verified APK metadata; publisher/discovery retain signature guards.
`VoiceCompatibility` and `RadioSettings` select existing Codec2 below API29, retaining
peer confirmation in `ChatActivity`; Opus recording remains Android10+.
`AndroidCompatibilityRuntimeTest` checks native audio/capture and mode UI on disposable
Friends emulators. CI includes API27 alongside35; exact111 passes both and is publicly
distributed with optional signed catalog6. Actual Huawei/ARM64 field recovery is still
unconfirmed; immutable110 remains available but requires12+ and must not be replaced.
[Exact tests, historical65 proof and pending gates](../releases/2026-11-03-android-update-incident.md#authorized-compatibility-implementation-and-historical-proof).

### Unreleased failed-state controls — 1 November

`Ui60Presentation` defines route-selection, button-action, pending-animation and queued-reconnect
gates shared by `FriendsActivity` and `TerminalUi.Dial`. FAILED retains the fail-closed VPN until
the user disconnects or explicitly selects a replacement route. Selection in FAILED uses the
existing Disconnect → service cleanup/owner release → off → queued reconnect sequence.
Busy/transitional/cleanup-required states never start or select a replacement; failed cleanup
keeps the guard. Failed/cleanup-required buttons and accessible dials say Disconnect, not Connect.
`Ui60PresentationTest`, `ConnectivityOrchestratorTest` and `test_orchestrator_android_contract.py`
cover this binding and cleanup-before-replacement. Source only: installed/public108 unchanged;
future approved release still requires Android CI and physical interaction/cleanup acceptance.


Private58 hook fix03.10 supersedes the earlier build-only notes: debug-source
`DiagnosticLauncher` resolves the installed package launch Intent and bounds missing
launcher/start exceptions. `OrchestratorDiagnosticActivity` checks durable deny-flag
commit/readback and writes fsynced ON/OFF evidence. No main transport source changes.
`src/testDebug/.../DiagnosticLauncherTest` has5 JVM cases; Python source/manifest
contracts and opt-in `test_android_acceptance_hook_device.py` verify private58 ON/OFF
and fresh-process OFF. Public Friends manifest has no diagnostic Activities.
Private58 installed; READY persisted. Physical CONNECT blocked on MIUI input permission,
not hook navigation; override OFF. [Current evidence](../releases/2026-10-03-5n-physical-hook-fix-and-rehearsal.ru.md).

Physical acceptance03.10: private57 is built/signed only from exact committed0615953
source with an isolated Gradle init overlay: Friends debuggable and existing
`src/debug` Activities/manifest. `OrchestratorDiagnosticActivity` sets existing
`deny_awg/deny_wg/deny_tcp`; `AutomaticConnection` emits structured events and treats
those normal candidates as unavailable. Restricted implementation remains unchanged.
No tracked public build/runtime source change. Not installed/enabled; Redmi still55
because credential reload prerequisite failed and was rolled back before Android work.
218 unit tests/lint/APK checks PASS. [Current checkpoint](../releases/2026-10-03-5n-physical-restricted-rehearsal.ru.md).

Attempt15,02.10: same-source private canary55 installed in place over54 and final
hash/package/signer verified; no Android source change/reset. App challenge503,
no authoritative READY/ACK observed; restricted server rollout rolled back. UI
gestures did not gate acceptance. Phone remains55; no public/FIELD release.
[Attempt15](../releases/2026-10-02-5n-prov1-attempt15.ru.md) supersedes older installation
checkpoints below; restart/rehearsal/user-traffic acceptance remains unperformed.

5N-DEVICE-READINESS-RECEIPT,02.10: `ReadinessProduct` separates import/evaluate/publish;
`RestrictedCache.importProduct/evaluate` validates native credentials/directory, atomic
vault readback and the same `usable()` used by `RestrictedTunnelEngine`. Safe v1
`ReadinessImportResult` goes to private AtomicFile `ReadinessReceiptStore`, then the
existing `FriendsAccessAndroid`/`FriendsReadinessProtocol` HTTPS proof/ACK path.
`FriendsRestricted` revalidates encrypted state once per process before normal prewarm;
previous receipt is never a readiness authority. BuildConfig supplies the app version.
`control/friends/readiness_receipts.py` binds challenge/fetch/ACK, and packaged
`--readiness-ack` read-only server inspection feeds `OwnerProduct.observe`; UI is
supplemental. No exported component, signing API or app private-state dump.
Private canary55 built/signed only, not installed; [evidence/schema](../releases/2026-10-02-5n-device-readiness-receipt.ru.md).

Attempt14,02.10: private canary54 installed in place on owner Redmi, APK/signature
verified; no Android source change. Server gates PASS, but owner readiness UI
observation failed (ADB input255); correlated import/cache acceptance unverified.
Server restricted stack rolled back, phone stays54; no public/FIELD release.
[Exact outcome](../releases/2026-10-02-5n-prov1-attempt14.ru.md).

5N-ANDROID-CANARY-BUILD,02.10: clean-source `4bb53b0` now packaged as private
canary54/code54 with the product helper/diagnostics below. Full Gradle PASS,
204 app JVM tests,149 separate overlapping control JVM tests, lint0errors/37warnings;
fresh exact arm64 JNI and existing beta signature. At build gate: not installed/distributed.
No Android source changes in this build gate. Stale ignored Chaquopy venv repaired,
not a build-script defect. [Artifact and setup](../releases/2026-10-02-5n-android-canary-build.ru.md).

5N-OWNER-PROOF-HANDOFF,02.10: normal product prewarm remains in `FriendsRestricted`.
`FriendsReadinessProtocol` holds the unchanged challenge/sign/fetch sequence for
JVM testing; `FriendsAccessAndroid` remains its normal HTTPS transport. The
package-private `OwnerPrewarmReceipt` adds random request correlation IDs and
allowlisted result/revision/expiry diagnostics, never a signing/export endpoint.
Native validation plus `RestrictedCache.accept` still precedes import success.
[Server/product acceptance split](../../deploy/friends/restricted/OWNER_PROOF_HANDOFF.md).
Source only: no new APK/version/install; physical proof is not supplied by local tests.

Попытка №2,01.10: приватный `0.1.18-canary53-prov1`/53 из `e808f50` полностью
собран: fresh arm64 JNI,194 JVM tests PASS, lint0errors/36warnings. `.friends`,
non-debuggable, прежняя beta-подпись; совместимость с установленным field52
проверена. Установки/публикации нет, это не финальный FIELD artifact. Physical
prewarm не начат из-за RU runtime import failure; restricted stack откачен.
[Хэши и provenance](../releases/2026-10-01-5n-prov1-production-restricted-provisioning.ru.md).

5N-PROV-1 local-only: `FriendsAccessAndroid.restrictedReadiness` authenticates with
existing `ControlIdentity` proof, no pre-existing Family TLS. `FriendsRestricted`
provides single-flight bounded prewarm; `RestrictedCache` validates/rejects replay
and retains old state on failure; `RestrictedVault` commits one Keystore-encrypted
AtomicFile. `FriendsReadiness` exposes only redacted production state.
The04.10 local early-refresh patch keeps the persisted300s attempt cooldown but no
longer suppresses foreground refresh merely because cached credentials are unexpired.
`ReadinessRefreshTest` covers scheduled challenge/fetch/import/ACK from retained valid
old state; native/Keystore/physical acceptance is a separate release gate.
[Scope and rollout status](../releases/2026-10-04-readiness-early-refresh.md).
`NativeRestricted.validateDelivery/beginReady` bridge to
`carrier/wholedevice/provisioning.go`: root delegation/X509/CRL/BOOT-1 checks and
in-memory TLS key from existing identity. `RestrictedTunnelEngine` uses that bundle
for real `.friends`; legacy fixture-file path remains diagnostic-only.
JVM tests: `RestrictedCacheTest`; native tests: `wholedevice/provisioning_test.go`.
5N-TIME-COMPAT: shared `tests/vectors/bootstrap-timestamps.json` exercises native
directory parsing and JVM `Instant` replay ordering; Go canonical UTC serializers
are in `carrier/bootstrap/directory.go`. Java equal-issued conflict guards unchanged.
Real Keystore/process-restart/production-control validation still requires the
authorized deployment and in-place private APK; no new APK shipped in this gate.

MVP Auto: `ConnectivityOrchestrator` — pure deterministic policy/tests;
`RestrictedRecovery` — pure allowlisted native first-failure classification;
`RestrictedRecoveryTest` + `ConnectivityOrchestratorTest` cover retry exhaustion,
one fresh attempt, cleanup/denial/cancellation and owner AUTH race. Unknown causes
stay terminal; runtime adapter samples evidence once before cleanup.
`MeshNetworks` и `PhoneNetwork` — сети, где проходит только MESH: там он идёт первым, не дольше 12 часов после
доказательства; `Knock` — пустое соединение с адресом TCP, по которому `NormalReadiness` решает, сколько ждать молчащий
режим; `TcpBeside` — вопрос DNS через настоящий модуль TCP рядом с MESH; `ReturnTimes` — когда спрашивать и когда
возвращаться. Тесты: `MeshFirstTest`, `KnockTest`, `TcpBesideTest`, `ReturnTimesTest`, `MeshNetworksTest`, на эмуляторе
`TcpBesideRuntimeTest`. [Причина и измерения](../releases/2026-12-24-auto-closed-networks.ru.md).
Пока открывается первый режим и молчит, `ConnectivityOrchestrator.silent()` спрашивает следующие: TCP тем же пустым
соединением, MESH пустым соединением с сервисом конференций. Ответивший получает очередь, туннель и интерфейс всегда
одни. Тесты: `ModesAtOnceTest`. [Правило и числа](../releases/2026-12-25-auto-modes-at-once.ru.md).
`AutomaticConnection` — adapter/lifecycle host на existing ConnectionService worker;
`AutomaticVpnOwner` — full-route guard и TUN handover в existing TcpVpnService; первый guard без DNS,
`hold()` закрывает и имена, `attach()` отдаёт этот же интерфейс MESH; прежний интерфейс остаётся открытым до
следующей замены, чтобы Android не дал его имя новому;
`AutomaticNormalEngine` — existing AWG JNI/NativeTcp без второго service owner.
`WaitingDns` — вопросы DNS, заданные блокирующему VPN: ждут в памяти до 10 секунд, отвечает первый
проверенный туннель через тот же `probeDns`. До Android 12 ждут только вопросы об IPv4. [Причина и измерения](../releases/2026-12-23-auto-waiting-dns.ru.md).
Общая библиотека AWG/TCP: `pilot/android-awg/build.py`; `protect-bind.go` выводит сокеты из-под VPN до
первого пакета, `refuse-tun.go` сразу отклоняет пакеты с адресов вне профиля, `go-boottime.patch` — часы,
которые идут во сне телефона. [Причины и измерения](../releases/2026-12-23-awg-start-and-sleep.ru.md).
Пакеты телефона обе половины берут только после своего запуска: AWG в `health-tun.go` (`start()`), TCP в
`pilot/android-tcp/xray-tunnel.patch` (там же закрытие TUN и конец потоков UDP). `VpnHealth` в начале
подключения повторяет вопрос через 0,25 с, потом реже; дальше спрашивает по одному разу.
[Причина и измерения](../releases/2026-12-23-auto-waiting-dns.ru.md).
`RestrictedTunnelEngine` поддерживает shared-owner mode; native → `wholedevice.OpenCached`
получает свежий BOOT-1 descriptor без fake control probe. Main/Friends default Auto,
manual diagnostics и managed recovery сохранены. Private bounded events не содержат
URL/destination. [Точный scope/physical ledger](../releases/2026-09-30-mvp-connectivity-orchestrator.ru.md).

5N.6 diagnostic binding: `ConnectionService` → `RestrictedTunnelEngine` → existing
`TcpVpnService` → `NativeRestricted` → `pilot/android-restricted/packet` (existing
Xray/gVisor TUN engine) → shared `carrier/wholedevice` → existing Mux/Family DNS.
`carrier/underlay` защищает HTTPS/WebSocket/ICE/media/provider DNS до TUN через
тот же VpnService.protect. Dedicated readiness предшествует TUN capture; failure
держит TUN и не включает direct fallback. Debug-only activity использует реальный
permission flow, отдельного VPN owner нет. Normal AWG/TCP factory не заменена.
Физический результат/ограничения — [EU-6 report](../releases/2026-09-30-webrtc-eu6-android-full-device.ru.md),
сборка/entry points — [runbook](../../pilot/android-restricted/README.md).

5N-BOOT-1: `carrier/bootstrap` — directory/cache, one-lease carrier envelope,
Family-authenticated control-only protocol и separate seed manager.
`carrier/cmd/bootstrap-broker` — disposable mTLS preparation + seed process;
`carrier/cmd/telemost-binary/bootstrap.go` — explicit refresh/recover diagnostic
path, затем existing dedicated Family binding/Mux. `BootstrapMode`/`ProbeService`
дают только mode, guarded control endpoint и no-backup cache path; второй Java
network stack не создаётся. [Runbook](../../carrier/bootstrap/README.md) ·
[Report/physical PASS](../releases/2026-09-30-webrtc-5n-boot1-bootstrap.ru.md).

Изолированный **5N.2 test endpoint** находится отдельно:
`clients/android/telemost-runtime` (`ProbeActivity` → `ProbeService` → `NativeRun`),
`pilot/android-telemost/{build,live}.py` — только build/operator wrappers.
Он запускает **тот же** `carrier/cmd/telemost-binary` как Android PIE из nativeLibraryDir,
а не новый Java WebRTC/JNI stack. Не импортирует `FriendsActivity`/`ConnectionService`,
не меняет production Transport selection, `pilot/android-{tcp,awg}` или Chaquopy.
Текущий product TCP protect hook остаётся в `NativeTcp`/`TcpVpnService` и Go TCP runtime;
test carrier sockets **не protected**, будущий bridge описан в
[отдельном runbook](../../clients/android/telemost-runtime/README.md).

5N.4 single TCP: `carrier/tcpforward` содержит wire/policy/client/gateway; concrete
`familysession.Session.ClaimTCP` допускает одну сессию правильной роли после auth.
`carrier/cmd/telemost-binary/tcp.go` — echo/HTTPS/fault test client и5s telemetry;
`pilot/android-telemost/tcp_acceptance.py`/`tcp_fixture.py` — disposable fixtures,
exact validation и cleanup. APK code3/5N.4-test-only, app-private tcp.input; product
UI/VPN runtime не меняются. [Evidence](../releases/2026-09-28-webrtc-eu4-single-tcp.ru.md).

Корень: [clients/android](../../clients/android/). Основные Java-файлы в
`app/src/main/java/com/familyconnect/app/`; ресурсы в `app/src/main/res/`, Python bridge
в `app/src/main/python/`. Gradle `app/build.gradle` определяет variant/ABI/version.

| Группа | Главные файлы | Роль |
| --- | --- | --- |
| UI/вход | FriendsActivity, MainActivity, FamilyApplication | Friends UI и отдельный managed/pilot экран, lifecycle |
| Friends | FriendsAccessAndroid, FriendsIdentityVault | API/доступ и защищённая identity; не подменять ControlIdentityVault |
| VPN | ConnectionService, TunnelEngine, Transport, ProfileStore | Один service worker/engine, профили, старт/остановка |
| Проверка профиля | ProfileValidator, AwgParameters, TcpProfile | Строгий разбор, ограничения, AWG/REALITY параметры |
| TCP и health | TcpVpnService, VpnHealth, ControlTrafficHealth | Туннель и проверка связи; connect не равен полезному трафику |
| Managed protocol | ControlProtocol, ControlProfiles, ControlIdentity | Signature/decrypt/schema и локальные ключи |
| Managed state | ControlJournal, ControlJournalVault, ControlTransaction | Durable state, apply/rollback/recovery, local selection |
| Managed boundary | ControlApplication, ControlOperations, ControlMutationGate, ControlStartup | Owner, недопуск параллельных ручных мутаций, восстановление |
| Managed ingress | ControlEnrollment*, ControlRnsAndroid, ControlTrust | Enrollment, RNS carrier и закреплённое доверие |
| Обновления | AppUpdate, AppUpdateUi, UpdateApkProvider | Проверка/получение APK, интерфейс установки |
| Chat | ChatActivity, ChatDeliveryService, Chat* | См. отдельную карту мессенджера |

MainActivity/ConnectionService теперь подключены в исходниках к selectGateway через
ControlSelection (admission/recovery/reconnect); JVM tests и Java compile прошли,
device acceptance ещё нет. Preferences — кэш выбранного ID, journal authoritative.
AWG3.1 managed capability default false. Local journal schema2 не равен wire schema2.
Friends/native AWG3.1 уже существовал отдельно. Детали — [managed map](../managed-control-code-map.ru.md).

Проверки: `app/src/test` (JVM), `control-tests` (изолированная Java suite),
`app/src/controlTest` (общие runners), `app/src/androidTest` (устройство/эмулятор).
`ControlSelectionRuntimeTest` проверяет selection/reopen/rollback на настоящем
encrypted journal, но с имитацией VPN; только пустой debug pilot с явным
`fc_disposable=true`. Тест прошёл на Redmi Note 9 Pro/API31; также прошли protocol/JSON
и Python/RNS tests. [Результат](../releases/2026-09-24-android-selection-device.ru.md). `chat-python.gradle` принимает
`-PfcBuildPython=/path/to/python3.10` для сборки совместимого Python payload.
[Сборка, ограничения и порядок запуска](../releases/2026-09-24-android-selection-runtime-preparation.ru.md).
Использовать соответствующий Gradle variant; не устанавливать test-signing APK поверх
пользовательской установки с другой подписью. Engine/dependency payload в generated
каталогах не редактировать как собственный Java-код.

## Linux/desktop Python

| Модуль | Входы/файлы | Граница |
| --- | --- | --- |
| GTK UI | clients/desktop/app.py, friends_ui.py, friends_qr.py | GTK4/libadwaita, UI события и отображение |
| Backend | clients/desktop/backend.py | Profile/import/connect/disconnect, shared operation ownership |
| Профили | clients/desktop/profile_config.py | WG/AWG/REALITY parser, strict fields и локальная материализация |
| Friends owner | provisioning/friends_owner.py, friends_application.py | Сеть/хранилище/применение вне UI thread |
| Обновления | clients/desktop/updates.py | Signature/version/floor отдельно от VPN config |
| Привилегированный слой | clients/linux/awg-helper.py, tcp-helper.py, control-route-helper.py | Root-side проверка операций и маршрутов |
| Установка | clients/desktop/install-linux.sh, clients/linux/install-*.py и install-*.sh | Изменяет host; не запускать как unit-test |

Checks: `clients/desktop/tests`, `layout_check.py`, `friends_ui_check.py`,
`recovery_check.py`; окружение GTK/display и необходимые команды описаны в
[clients workflow](../../.github/workflows/clients.yml). GUI CI overrides не переносить
в настройки установленного приложения. Reference managed runner — `provisioning/runtime.py`.

## Windows

Корень: [clients/windows](../../clients/windows/).

| Слой | Файлы | Ответственность |
| --- | --- | --- |
| Вход/экран | Program.cs, MainForm.cs, SingleWindowApplication.cs | CLI режимы, WinForms, одна пользовательская сессия |
| Broker | Broker.cs, Wire.cs, Native.cs | Привилегированные операции, named pipe и проверка доверенной службы |
| Защищённое состояние | Store.cs, FriendsIdentityVault.cs, FriendsConfigurationVault.cs | Права/DPAPI/platform storage |
| Общие форматы | Core/Activation.cs, FriendsAccessClient.cs, FriendsCatalog.cs | Активация, HTTP proof, каталоги |
| Managed verifier | Core/ControlProtocol.cs, ControlProfiles.cs, ControlIdentity.cs | Проверка конфигурации; не готовый Windows managed journal |
| VPN | Core/AwgProfile.cs, Core/TcpProfile.cs, Core/TransportSequence.cs | Профили и порядок попыток |
| TCP runtime | TcpEngine.cs, TcpSession.cs, TcpNetwork.cs/.ps1, TcpHealth.cs | Процесс/сессия/маршруты/health |
| Updates/installer | Updates.cs, build.ps1, setup.iss | Подписанный отдельный каталог Windows и immutable installer |

Checks: `Tests` для контрактов, `BrokerTests` для broker и native workflows
`windows-control.yml`, `windows-awg.yml`, `windows-tcp.yml`. C# Tests запускаются и
на Linux, но DPAPI/Windows runtime там пропускаются. Native установку/права/откат
подтверждать на Windows. Не обходить broker прямым вызовом процесса из GUI.

## Перед изменением общего формата

Сначала изменить контракт и подписанные test vectors, затем все три verifier/parser,
добавить capability/version gate и native application tests. Не считать одинаковые
имена полей доказательством одинаковой поддержки. Старые версии должны отказывать
без частичного применения и без молчаливого удаления параметров защиты.

`ControlServiceAdmissionRuntimeTest` — три подготовленных проверки реальной Android-службы:
invalid gateway, отсутствие enrollment/повтор, отмена permission callback в MainActivity.
Только пустой debug `.pilot` с `fc_disposable=true`; проверяет отсутствие новых
managed secrets/profiles и освобождение owner/завершение службы. Сборка прошла,
выполнение на устройстве пока не подтверждено; системный VPN dialog и туннель не проверяются.
[Состояние и запуск](../releases/2026-09-24-android-service-admission.ru.md).

## XHTTP/TLS: checkpoint5.3в

[Полная карта и ограничения](../xhttp-implementation.ru.md).
Python `profile_config.py` и Android `TcpProfile`/`pilot/android-tcp/tcp-android.go`
понимают строгий XHTTP/TLS профиль; Windows `TcpProfile` — activation version2,
issuer `scripts/activate_windows_tcp.py`. Shared fixture `windows-xhttp-v2.json`.
Origin/Nginx renderer: `scripts/xhttp_gateway_config.py`; сетевые проверки:
`scripts/check_xhttp.py`, `pilot/android-tcp/host-check/`, workflow `xhttp.yml`.
Friends catalog и managed vless-reality schema явно не допускают подмену новым типом;
выдача, UI, fleet и реальные белые списки ещё не интегрированы. Локальные тесты
не означают rollout; версии публичных приложений прежние.
