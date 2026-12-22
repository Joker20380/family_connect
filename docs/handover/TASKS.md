# Задачи сотруднику

**H4 — задача, запрошенная владельцем22 декабря; приоритет передачи.** Исполнитель
не назначен; владелец выполнил ограниченную проверку выдачи конфигурации, исправление
не начато. H1–H3 остаются **PROPOSED / NOT ASSIGNED / NOT STARTED**.
Это ограниченные подзадачи действующего [PLAN](../PLAN.md), не новые разрешения на
production. `H1/H2/H3/H4` — локальные номера handover; исходные task IDs указаны ниже.
Владелец выбирает одну или несколько, фиксирует исполнителя, base SHA и write set.

## H4 — Восстановить AWG и TCP в затронутой российской сети

**Task ID: `AWG-TCP-RU-20261222`. OWNER_DIAGNOSIS_STARTED / ASSIGNMENT_PENDING / IMPLEMENTATION_NOT_STARTED.**
Пользовательский результат: существующий пользователь в той российской сети,
где сейчас происходит отказ, подключается **отдельно через AWG и через TCP**,
получает рабочие DNS/HTTPS и устойчивый обмен. Работа только в сети владельца,
зелёный интерфейс или переключение на MESH не являются выполнением этой задачи.
Не обобщать наблюдение на всех операторов и всю Россию.

### Исходные факты и гипотезы

- **Проверка владельца19:54–20:00UTC22 декабря:** свежая выдача конфигураций обоих
  NL через отдельную существующую тестовую identity проходит200 с проверкой подписей;
  действующий HTTP namespace использует текущие OWNER sockets/wrapper. На NL2 отдельно
  зафиксирован отказ нового административного SSH и совпадающий по времени/source
  серверный drop по MaxStartups10:30:100. Это реальное ограничение серверного SSH,
  способное мешать регистрации, но не доказанная причина ошибки телефона. Android
  сейчас недоступен владельцу; его сеть/узел/request outcome не проверены. Службы,
  peer counts, OWNER и ключи сохранены, настройки SSH не менялись.
  [Результаты и пределы атрибуции](../releases/2026-12-22-ru-provisioning-check.md).
- **Уточнение владельца22 декабря:** отказ касается «только awg и tcp»; предложена
  гипотеза блокировки управления на ноутбуке. Затем уточнён симптом: не удаётся
  получить конфигурацию/список серверов; точный request/HTTP outcome неизвестен.
  Отдельная работоспособность MESH этим ответом не измерена. VPN-трафик AWG/TCP
  идёт к выбранному NL, но серверная регистрация при выдаче конфигурации зависит
  от служебного пути через OWNER. Сначала различить недоступность API из сети
  клиента и отказ серверной регистрации; сохранённый профиль в контрольной сети сам
  по себе не исключает общего сбоя выдачи. Новых runtime/сетевых проверок нет.
- **Новое сообщение владельца22 декабря:** AWG/TCP в России не работают, в его
  собственной сети работают; отсутствие блокировок серверов подтверждено.
  Это исходное условие задачи, не повод снова вслепую проверять весь firewall или
  менять IP. Привязку проведённой проверки к сети/узлу/времени/типу блокировки
  сохранить в закрытом receipt при назначении; handover новых сетевых проверок
  не выполнял. Сеть/оператор/клиент работающей контрольной точки ещё не указаны.
- **Гипотеза, не диагноз:** возможна избирательная фильтрация UDP/AWG либо TCP
  VPN-handshake/профиля трафика, в том числе DPI. Доступность сервера/IP, HTTP,
  SSH или даже TCP connect не означает успешную передачу именно VPN-сеанса.
  Она также не доказывает наличие фильтрации. Нельзя смешивать server-side ban,
  provider ACL, transit loss и фильтрацию конкретного протокола на пути клиента.
- Альтернативы проверять по стадии отказа: клиент не отправляет трафик/выбирает
  другую physical network; профиль/endpoint/совместимость native engine; session
  authentication/параметры TCP REALITY; обратный путь/NAT/UDP loss; после handshake —
  TUN/routes, DNS, MTU/PMTUD. Underlay source fix для MESH не считается исправлением
  AWG/TCP и не доставлен в опубликованный126.
- [AWG окно21 декабря](../releases/2026-12-21-android126-awg-source-window.md):
  19:36:48–19:40:58UTC, нет candidate UDP/нового peer handshake/counter progress;
  пользователь сообщил попытку/нет связи, но exact device emission и tap/window
  correlation отсутствуют. Это не доказательство блокировки пакетов оператором.
- [TCP окно21 декабря](../releases/2026-12-21-android126-tcp-attempt.md):
  TCP exchanges на listener есть, однако принадлежность потока телефону,
  authentication и пользовательские данные не установлены. Агрегаты и общий NAT
  не заменяют device-bound trace. [Проверка адреса](../releases/2026-12-21-android126-source-ip-audit.md)
  — исторический источник с собственными limits, не новый country-wide verdict.

### Модули, границы и зависимости

Первый этап — чтение и локальное воспроизведение. Точки входа:
`clients/android/app/src/main/java/com/familyconnect/app/`:
`ConnectionService.java`, `TunnelEngine.java`, `TcpTunnelEngine.java`,
`NativeTcp.java`, `TcpVpnService.java`, `TcpProfile.java`, `ProfileValidator.java`,
`AutomaticVpnOwner.java`, `UnderlayAndroid.java`, `FriendsAccessAndroid.java`.
Native/build/fixtures: `pilot/android-awg/build.py`, `run.py`, `friends_ci.py`,
`pilot/android-tcp/readiness.py`, `tests/test_awg31_vectors.py`,
`tests/test_android_tcp_fixture.py`; Java tests в `clients/android/app/src/test/java/`
— `Awg31ProfileTest`, `ControlAwg31Test`, `TcpProfileTest`, `ProfileValidatorTest`.
TCP Python fixture проверяет ownership/readiness стенда, не реальный REALITY tunnel.
Серверные reference entrypoints: `deploy/friends/awg-gateway.py`,
`deploy/friends/install-awg.py`, `deploy/friends/install-tcp.py` и соответствующий
[runbook](../../deploy/friends/README.md). Install-скрипты **не запускать** как диагностику.
Если затронутый клиент не Android — сначала уточнить платформу и изменить write set,
не переносить Android-выводы на другую реализацию.

После локализации — минимальный исправляющий patch в **подтверждённом** компоненте
и regression test на воспроизведённый отказ. До правки согласовать конкретный write
set с владельцем; source PR не разрешает production apply. Нельзя ослаблять
authentication/encryption/deny, менять private identity, очищать app data или
перерегистрировать пользователя; запрещены массовые рестарты, смена endpoint/port
наугад, HA/relay/R2, transfer authority и общая перестройка VPN.

H4 не требует завершения H1/H2/H3 для анализа существующего126. При необходимости
нового APK — отдельная version reservation, применимые H1/H2/platform gates,
owner signing/installation. База постановки: `0251ab4f`; точный implementation
base фиксировать после назначения, без автоматического merge других кандидатов.

### План воспроизведения и доказательства

1. Зафиксировать приватно: затронутую сеть/оператора и Wi-Fi/mobile, устройство/OS,
   exact client version/ABI, выбранный узел, actual endpoint/transport, свежую
   admission/profile consistency и VPN-off обычную связность. Для рабочей точки
   владельца — те же поля. Private profiles/keys не копировать между устройствами;
   сравнивать безопасные manifests/параметры, сохранять существующие identities.
2. Локально воспроизвести relevant adapter/profile/routing cases на synthetic
   fixtures. Выбрать минимальную **двустороннюю** наблюдаемость до live попытки:
   клиентская emission/receive и серверный exact peer/flow, clocks и limits.
   Если штатная диагностика этого не даёт — сначала предложить bounded
   instrumentation/разрешённую точку наблюдения, а не ещё одно слепое окно.
3. После отдельного согласования владельца и тестера: один узел, одна реальная
   проблемная сеть, последовательно AWG и TCP, одно заранее объявленное окно на
   протокол. Подтвердить готовность reader/capture **до** просьбы нажать Connect;
   записать actual tap/start/stop и проверить принадлежность потока устройству.
   CGNAT/public IP/time alone недостаточны. Нет emission или неверный overlap —
   результат UNATTRIBUTED/NOT_ATTEMPTED, не «оператор режет». Ошибка — stop/readout,
   не бесконечные retries. Время/объём каждого окна и cleanup согласовать заранее.
4. Для **AWG** отдельно установить: client UDP emit → server receive → ответ/
   authenticated handshake → client receive → tunnel TX/RX → DNS/HTTPS.
   Для **TCP**: SYN/connect → transport authentication/handshake → tunnel data
   → DNS/HTTPS. SYN-ACK — не успех REALITY; TCP FIN/RST без привязки и причины
   не доказывает DPI. Metadata достаточно; secret profile и payload не собирать.
5. Контроль в рабочей сети владельца: сопоставимые version/protocol/node/settings
   и те же разрешённые test targets. Если доступны согласованные same-device
   Wi-Fi/mobile пробы — менять по одной переменной. Разные устройства/версии
   явно учитывать; работа за пределами проблемной сети — контроль, не её acceptance.
6. По первой доказанной границе выбрать исправление и negative regression.
   Если наблюдения только с endpoints не различают filtering/loss/middlebox,
   записать точный факт/UNKNOWN, не выдавать сетевую гипотезу за причину. Если
   восстановление протокола в этой сети пока не достигнуто — задача OPEN/BLOCKED
   с конкретным следующим необходимым доказательством/решением владельца, не PASS.

### Доступы, сдача и критерии готовности

- **Доступы:** source/fork/PR и local synthetic fixtures. Live evidence по умолчанию
  собирает владелец, сотрудник получает минимальный обезличенный набор. Персональный
  bounded diagnostic доступ — только отдельная выдача по [ACCESS](ACCESS.md#h4--условный-доступ-к-диагностике),
  не root/OWNER agent. Phone/router consent обязателен, credential sharing не нужен.
- **Проверки:** focused Python AWG vectors/TCP fixture из RUNBOOK, regression
  затронутого Java/native компонента и его platform CI; schema/redaction/cleanup
  для диагностического patch. Нельзя принять серверное исправление только по JVM
  либо unit tests; ошибку из проблемной сети подтверждать там же.
- **Поведенческий gate:** на том же затронутом российском подключении каждый режим
  отдельно даёт подтверждённый peer/session, успешные DNS и HTTPS через VPN с
  ожидаемым egress, а не direct bypass. После исправления — три последовательных
  штатных подключения/отключения и один10-минутный bounded data session на каждый
  протокол, без необъяснённых stalls/handshake loops; интервалы согласовать до теста.
  Контрольная рабочая сеть не регрессирует, identity/profile и enforcement сохранены.
  Пропущенный gate — NOT_RUN; это не гарантия всех сетей России.
- **Сдача:** ветка `handover/h4-awg-tcp-ru`, PR, before/after stage table для **обоих**
  протоколов/сетей, causality limits, safe synthetic reproduction, exact command/SHA/
  test results, artifact/config diff при необходимости, rollback и cleanup receipts.
  Raw captures, tuple/device IDs, профили, keys/DB — только закрытый owner inventory.
  Если есть только diagnosis/proposal — это промежуточный результат, не решение.
- **Ревью/apply:** владелец проверяет и принимает исправление. Только владелец
  разрешает и выполняет production apply, подпись/phone install и организует
  реальную приёмку с российским тестером. Переход на MESH/другой транспорт может
  быть отдельным согласованным workaround, но не закрывает восстановление AWG/TCP.

## H1 — Воспроизводимая Android provisioning fixture

- **PLAN / цель:** `ANDROID-UNDERLAY-20261222`, устранить пробел qualification
  harness. Новый разработчик должен запустить проверку текущего provisioning кода
  из чистого clone, без tool cache ноутбука владельца.
- **Проблема/доказательство:** [22 декабря](../releases/2026-12-22-android-underlay-selection.md):
  network fixtures проходят, `--pipeline` падает и на baseline, и на candidate;
  устарели platform stubs (PackageManager/AWG/AppVpn, acceptSupport/native DNS).
  Удаление недостающих product вызовов ради зелёного теста запрещено.
- **Входы/write set:** `tests/fixtures/mobile_bootstrap/check_provisioning.py`,
  `provision_platform/`, `network_fixture/`, их README; точные классы продукта
  читаются из `selected` и `commands` этого runner. `UnderlayAndroid`,
  `ChatNetworkAndroid`, `AutomaticVpnOwner`, `RestrictedTunnelEngine` — только
  read/reference, менять продукт отдельно согласовывать. Tool bootstrap допустим
  внутри этого fixture, без нового общего build framework.
- **Границы/зависимости:** база57214f06; не менять admission, TLS, retry, native ABI,
  release version или transport policy. Не чинить весь исторический suite.
- **Доступ:** public source/Maven/SDK; личная GitHub-учётка для fork/PR. Ни SSH,
  ни телефон, ни private evidence, ни vault не нужны.
- **Воспроизведение:** RUNBOOK → JVM bootstrap → `check_provisioning.py --network-only`,
  затем в отдельный новый output `--pipeline`. Сохранить ожидаемый baseline failure.
- **Готовность:** на чистом окружении pipeline компилирует реальные выбранные
  классы; API27/28/35 cases проверяют одинаковые DNS/socket bindings, исключение VPN,
  loss/denied bind и отсутствие replay. Старый first-enumerated выбор должен
  проваливать соответствующий негативный сценарий; fixed проходит. Не выдавать
  stub PASS за Android kernel/physical acceptance. Все зависимости доступны без
  приватного cache, exact versions и способ проверки артефактов описаны.
- **Проверки:** runner default/network-only/pipeline с раздельными output;
  три Python contract файла из RUNBOOK, SDK35 compilation выбранных классов,
  локальные links/whitespace. Существующий failure не скрывать skip/assert deletion.
- **Сдача:** fork-ветка `handover/h1-provisioning-fixture`, PR в `main`, safe logs,
  JDK/dependency versions, baseline/fixed command+exit, перечень limits. Владелец
  проверяет поведение и merge. Deployment отсутствует и не требуется.

## H2 — Полная сборка нового underlay-кандидата, без выпуска

- **PLAN / результат:** delivery qualification для `ANDROID-UNDERLAY-20261222`;
  дать владельцу проверенный unsigned ARM64 artifact с provenance и точной картой
  remaining physical gates, а не обещание, что текущий публичный126 уже исправлен.
- **Проблема:** [source report](../releases/2026-12-22-android-underlay-selection.md)
  явно не подтверждает full app build/native/device. Published126 immutable.
- **Входы/write set:** `.github/workflows/clients.yml`, `clients/android/app/build.gradle`,
  `clients/android/control-tests/build.gradle`, `pilot/android-restricted/build.py`,
  `package_ci.py`, связанные tests и dated report. Продуктовый Java/native код
  только читать; обнаруженный дефект оформлять отдельно, не расширять task молча.
- **Зависимости:** H1 qualification; согласованный новый versionCode/versionName
  (не занимать127/128 наугад: вне main есть кандидаты); разрешение владельца на
  соответствующий CI run и расход ресурсов. Новую версию сопровождают STATUS/PLAN/
  report/RU-EN docs согласно release checklist. До выбора версии — только test build.
- **Доступ:** public fork/PR, owner-approved unprivileged CI/artifact retrieval;
  release write, private runners, APK/update signing, production и телефон не нужны.
- **Локальный старт:** RUNBOOK toolchain/build sequence. Для native/artifact брать
  exact workflow inputs, не `generated` из чужого checkout. Сборка не установка.
- **Готовность:** полный app compile, unit/lint/native/payload/platform checks
  проходят на exact SHA; artifact извлечён из успешного run, hashes/ABI/package/
  version/source closure проверены, production secrets отсутствуют. Исходный126
  APK/catalog/source byte-identical. Каждый failed/not-run gate явно сохранён.
  Список counts сам по себе не acceptance.
- **Проверки:** действующий Android job `clients.yml`, включая API27/28/31/35,
  native race и packaging/provenance; локальная subset не заменяет job. До владельца
  доводится отдельная матрица phone: Wi-Fi+cellular, только Wi-Fi, только cellular,
  loss/reconnect; bootstrap/Family auth/DNS A+AAAA/HTTPS/continued exchange и сохранение
  identity. Phone tests, подпись, installation/publication — **не scope H2**.
- **Сдача:** `handover/h2-underlay-candidate`, PR, run ID/SHA и artifact
  `FamilyConnect-Android-restricted-arm64`, checksum manifest, краткий gate report
  с физической приёмкой NOT_RUN. Не прикладывать APK к Git. Владелец ревьюит/merge,
  отдельно выполняет signing, phone acceptance и решает выпуск.

## H3 — Офлайн-корреляция обратной доставки MESH

- **PLAN / результат:** аналитический source/test slice `MESH-EMERGENCY-20261221`:
  различать «gateway записал блок», «клиент получил RTP», «собрал message»,
  «подтвердил» и «не хватает evidence» без ложной причинной связи.
- **Проблема/доказательство:** [21 декабря22:55](../releases/2026-12-21-mesh-emergency.md):
  initial pass, continuation16/18 fail; gateway write наблюдался, клиентская
  reception/reassembly этого же блока ещё не установлена. Нельзя назначать restart
  или обвинять сеть по совпадению времени/счётчиков.
- **Входы/write set:** `scripts/correlate_restricted.py`,
  `tests/test_restricted_correlation.py`, небольшие synthetic fixtures в `tests/`.
  Read-only ориентиры: `carrier/sessiontrace/delivery.go`, `carrier/sessiondiag/`,
  `carrier/reliablestream/`, `carrier/telemost/`, Android `RestrictedDelivery.java`,
  `RestrictedTrace.java`, `DiagnosticRing.java`. Недостающее instrumentation только
  предложить отдельным patch design; не включать диагностические флаги на серверах.
- **Границы/зависимости:** независима от H1/H2 при непересекающемся write set.
  Только offline parsing/tests; нет wire/TLS/policy/retry/timeout изменений.
  Достаточны synthetic IDs/events. Если реальный schema gap нельзя понять по Git,
  владелец готовит минимальный обезличенный fragment, не весь raw export/journal.
- **Доступ/воспроизведение:** public source; `python -m pytest -q
  tests/test_restricted_correlation.py` в lockfile venv. Не вызывать live capture,
  не собирать browsing metadata или support logs с production.
- **Готовность:** fixture matching session/flow/message связывается; разные sessions,
  missing tags, truncated journal, out-of-order/duplicate/late-after-cleanup events
  не создают ложную доставку/причину. UNKNOWN остаётся UNKNOWN; данные клиента и
  gateway различимы; output allowlisted, без payload/URL/identity. Тест должен
  ловить ошибочное сопоставление, а не только проверять число строк.
- **Проверки:** focused Python correlation suite, negative malformed/schema/privacy
  cases; если понадобятся Go changes — сначала согласовать scope, потом native
  tests соответствующих packages. Offline acceptance **не закрывает live incident**.
- **Сдача:** `handover/h3-mesh-correlation`, PR, synthetic input/output example,
  объяснение доказуемого/неизвестного и safe test log. Владелец ревьюит; только
  владелец может отдельно разрешить live diagnostic attempt/production deployment.

## Конфликты и согласование

Общие файлы: STATUS/PLAN/release report, `clients.yml`, Android build.gradle и
public-release tests; shared resources: versions/catalog sequences, CI runners,
generated directories, emulator qualification lock, physical phone, OWNER/SSH-agent.
H1 и H2 последовательно: H1 review/merge → согласование нового base SHA → H2.
H3 может идти отдельно только после явного назначения; не означает разрешение
использовать subagents. Shared docs обновляет исполнитель отдельным малым diff,
который владелец сверяет непосредственно перед merge. Не приносить старый PLAN
из другого worktree, не переносить c18bf7c9 целиком и не cherry-pick без review.

До работы обменяться: карточка → base SHA → точные файлы → предполагаемые проверки
→ владелец review → разрешённые CI ресурсы. При пересечении остановить правки
общего файла, согласовать очередь; существующую работу не reset/clean/stash.
Fleet ONB, HA-02 capture, HA-03 cutover, server relay/R2, signing, paid-watch/deny,
Android phone probes и production repair **не входят** в эти карточки.

Последнее ограничение относится к самостоятельным действиям сотрудника: H4 требует
отдельно согласованных owner-run наблюдений/приёмки и, при необходимости, apply.
H4 имеет приоритет передачи перед предложенными H1–H3, но ещё не запущена.
Пересечения H4 с H1/H2: Android owner/network/service классы, native build,
версия APK и physical phone. Не назначать одновременные правки этих файлов или
телефонные окна; сначала согласовать диагноз и минимальный patch/write set.
