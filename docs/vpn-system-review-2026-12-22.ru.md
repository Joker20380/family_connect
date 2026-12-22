# Повторное инженерное ревью VPN — 22 декабря 2026

Задача **VPN-REVIEW-20261222**, по запросу владельца: заново оценить систему,
найти улучшения и зафиксировать их в документации. База исходников:
`e6db3dc177dc9c71d87e3894cdfb3e10dd29d235`, `main`; начальные рабочее дерево и индекс
чистые, удалённая `origin/main` совпала при проверке 22 декабря около 18:20 UTC.
Это ревью исходников и имеющихся эксплуатационных свидетельств, а не новый замер
работающих серверов. [Результат задачи и проверки](releases/2026-12-22-vpn-system-review.md).

## Основной вывод

Ближайшее улучшение продукта — устойчивость уже существующих путей подключения.
В проекте есть работающие AWG/TCP, интегрированный Android MESH, ограниченные очереди,
контроль допуска, сохранение состояния и содержательные проверки восстановления.
Однако успешный старт службы, аутентификация и короткий HTTPS-запрос ещё не дают
подтверждённой непрерывности VPN. Последние инциденты показывают разрывы между этими
уровнями, между исходниками и установленными байтами, между восстановлением вручную
и автономной эксплуатацией.

Два ближайших срока требуют отдельного внимания: записанный OWNER заканчивается
**23 декабря 12:59:59 UTC**, его транспорт — **13:00 UTC**; отслеживаемый каталог
Linux `pilot.json` истекает **25 декабря 14:33:17 UTC**. Первое — последний
операционный факт из отчёта, второе — свежий разбор файла в Git. В этой задаче
состояние OWNER и опубликованные байты каталогов повторно по сети не проверялись.

Рекомендуемый порядок: обеспечить управляемое продолжение служебного контура до
его срока, исправить восстановление AWG/TCP после watchdog, довести существующий
Android underlay fix до проверенного артефакта и локализовать длительные сбои MESH.
Истекающий каталог обслужить до его отдельного срока. Новые транспорты, массовое
расширение парка и перенос production DB пока увеличили бы объём непроверенных
состояний. Это рекомендация приоритета, не запуск перечисленных работ.

## Что проверено и где заканчивается доказательство

Использованы начало STATUS/PLAN, выбранные gates, карта документации, код Android,
gateway enforcement, maintenance health, MESH mux/underlay, updater и workflows.
Исторические отчёты открывались для конкретных вопросов: декабрьские восстановление
и underlay, текущие незавершённые HA-02 gates, различия source/public/installed.
Частные состояния, ключи, DB, профили и сырые пользовательские журналы не читались.

Метки ниже:

- **Код** — поведение непосредственно видно в указанной базе; это не подтверждает
  совпадение с установленным runtime.
- **Локальная проверка** — выполнена сейчас на публичных исходниках/синтетических
  входах, без серверов и устройства; точный объём указан в receipt.
- **Эксплуатационное свидетельство** — результат из датированного отчёта со своим
  временем, участниками и ограничениями; заново не измерен.
- **Предложение** — ещё не реализовано и не принято. Неизвестная причина остаётся
  неизвестной, даже если описан подходящий способ её проверить.

Полный Python/JVM/Go suite, сборки приложений, нагрузка, SSH, публичные HTTP-пробы,
эмуляторы и телефон в этом ревью не запускались. Не выдаём число старых тестов за
новую квалификацию. Физическая приёмка и результаты production остаются в STATUS.

## Карта проверяемой системы

| Уровень | Основные точки кода | Что важно для эксплуатации |
| --- | --- | --- |
| Доступ и конфигурация | [Friends API](../deploy/friends/access-api.py), [FriendsAccessAndroid](../clients/android/app/src/main/java/com/familyconnect/app/FriendsAccessAndroid.java), [restricted](../control/friends/restricted.py) | Доступность API, допуск конкретного устройства и успешная выдача конфигурации — отдельные результаты |
| Android lifecycle | [ConnectionService](../clients/android/app/src/main/java/com/familyconnect/app/ConnectionService.java), [ConnectivityOrchestrator](../clients/android/app/src/main/java/com/familyconnect/app/ConnectivityOrchestrator.java), [AutomaticVpnOwner](../clients/android/app/src/main/java/com/familyconnect/app/AutomaticVpnOwner.java) | Один владелец VPN, удержание защитных маршрутов, отмена и ограниченное восстановление |
| Обычные транспорты | [gateway wrapper](../deploy/friends/awg-gateway.py), [transport_gateway](../control/friends/transport_gateway.py), [paid unit](../deploy/friends/paid-transport/family-connect-paid-watch.service) | AWG/TCP зависят от применения актуального допуска и жизненного цикла watcher |
| MESH data plane | [wholedevice](../carrier/wholedevice/session.go), [mux](../carrier/tcpforward/mux.go), [ReliableStream](../carrier/reliablestream/README.md), [underlay](../carrier/underlay/network.go) | TCP/DNS → mux → Family session → ReliableStream → VP8/RTP/Telemost; общий нижний поток влияет на задержку всех верхних потоков |
| Служебные материалы | [maintenance](../deploy/friends/restricted/maintenance/production_controller.py), [health](../deploy/friends/restricted/maintenance/renewal_health.py) | Сроки материалов, действующий путь управления, transaction outcome и фактическая публикация должны проверяться вместе |
| Fleet и восстановление | [leases](fleet-leases.ru.md), [fencing](fleet-gateway-fencing.ru.md), [PLAN](PLAN.md) | Репликация отдельно от согласованного снимка всех writers и независимого восстановления |
| Поставка | [client CI](../.github/workflows/clients.yml), [scope selector](../scripts/client_ci_scope.py), [Linux updater](../clients/desktop/updates.py), [Windows updater](../clients/windows/Updates.cs) | Версия исходников, artifact, installed runtime, invitation и каталог — разные состояния |

MESH здесь означает Media Encapsulated Secure Hop: текущий media transport, а не
децентрализованную многопереходную сеть. Reticulum control/recovery не является
обязательным каналом всего пользовательского IP-трафика. Home Gateway и второй
provider остаются отдельным backlog по [архитектуре](architecture.md) и
[design](reticulum/HOME_GATEWAY_DESIGN.md).

### Версии и последняя известная доступность

| Компонент | База ревью | Граница уверенности |
| --- | --- | --- |
| Android public / invitation | `0.1.18-beta126`, code126, catalog9 | [Публикация](releases/2026-11-16-android126-publication.md); новые underlay-правки в main ещё не являются этим APK |
| Android source | build.gradle всё ещё beta126/code126, но содержит source-only fix | [22 декабря](releases/2026-12-22-android-underlay-selection.md): полная сборка и dual-network physical gate не пройдены |
| Linux public / source VERSION | `0.2.11`, catalog9 | Значения в Git; свежие download/hash/installed checks не выполнялись |
| Linux владельца | `0.2.12~l03.2.13` | Последняя запись cleanup 22 декабря 18:13 UTC, не версия публичного каталога |
| Windows public / source | `0.2.16`, отдельный catalog12 | Git и [handover](handover/README.md); установленный Windows сейчас неизвестен |
| Обычный VPN NL1/NL2 | После восстановления оба configuration API200, TCP HTTPS/expected egress PASS | [18:03](releases/2026-12-22-service-restoration.md), повторные checks в [cleanup18:13](releases/2026-12-22-laptop-storage-cleanup.md); не новая AWG/российская field matrix |
| MESH NL1/NL2 | Control recovered, sustained data gate открыт | В 13:43 sustained NL1 9/18, NL2 15/18; в 18:03 NL1 short PASS, NL2 HTTPS2/4, DNS/egress не достигнуты |

Последние строки совместимы: исправленный доступ к конфигурации и короткий TCP PASS
не закрывают длительный MESH-тест или проблему другого пользователя в другой сети.

## Реестр улучшений

P0 — ближайший известный срок, требующий решения для сохранения доступности.
P1 — существенная надёжность/поставка, до расширения использования. P2 — следующая
инженерная итерация после основных отказов. Это 15 точек улучшения, а не 15 новых
подтверждённых программных дефектов. Все implementation items ниже **PROPOSED**;
существующие задачи сохраняют свои IDs и gates.

| ID | Приоритет | Предмет | Основание |
| --- | --- | --- | --- |
| VPN-R01 | P0 | Устранить зависимость непрерывного MESH management от конечного OWNER | Эксплуатационное свидетельство, срок23 декабря |
| VPN-R02 | P1 | Согласованное восстановление watcher и AWG/TCP | Доказанный инцидент и startup/dependency код; причина исходного stall открыта |
| VPN-R03 | P1 | Контролировать задержки persistence внутри enforcement budget | Код и прежние incident evidence; причина события22 декабря не доказана |
| VPN-R04 | P1 | Разделить controller health, material validity и data availability | Код + локальная синтетическая проверка health |
| VPN-R05 | P1 | Локализовать длительную задержку MESH по стадиям | Не пройден sustained gate; архитектурный общий поток |
| VPN-R06 | P1 | Доставить и физически проверить Android underlay fix | Source complete, device/artifact gate pending |
| VPN-R07 | P1 | Включить ключевые regression fixtures в CI и его scope | Локально воспроизведён пропуск platform jobs для fixture-only change |
| VPN-R08 | P2 | Явный контракт IPv4/IPv6 underlay и DNS | Java/Go прямо требуют IPv4 underlay |
| VPN-R09 | P1 | Закрыть AWG/TCP field-проблему в затронутой сети | Owner report; причинная граница ещё не установлена |
| VPN-R10 | P1 | Обслуживание сроков update catalogs | Свежий разбор Git; Linux expiry25 декабря |
| VPN-R11 | P1 | Единый проверяемый реестр source/build/install/public | Документированные разные версии и установленные агрегаты |
| VPN-R12 | P1 | Доказать независимое восстановление в оставшемся HA-02 scope | Current PLAN: три критерия partial |
| VPN-R13 | P2 | Сохранить тип отказа конфигурации до UI/диагностики | Код общего catch и общий текст server-list error |
| VPN-R14 | P2 | Сократить current state и управлять сроком хранения evidence | Измеренный объём документации и retirement архивов |
| VPN-R15 | P2 | Ввести измеряемый ресурсный профиль и product SLI | Лимиты в коде есть; свежая multi-user qualification здесь отсутствует |

### VPN-R01 — конечный служебный контур

В [инциденте22 декабря](releases/2026-12-22-mesh-outage.md) последовательно
наблюдались окончание OWNER, исчезновение RU sockets, отказ consumers226/NAMESPACE
и затем expiry материалов. Новый finite recovery восстановил контур, но его
следующий срок уже известен. Дополнительный gateway сам по себе эту зависимость
не устраняет. Это известная эксплуатационная зависимость, не новый отказ,
обнаруженный свежей SSH-проверкой этого ревью.

**Доработка:** разделить ближайшее продолжение по свежему конечному плану и
постоянное управление без laptop/interactive agent. Перед продолжением заново
проверить фактический OWNER, полномочия, routes, consumers и остаток сроков.
Постоянный вариант принять по его точному source/runtime и согласованной модели
хранения ключей; незавершённый relay/R2 не объявлять готовым по наличию исходников.

**Gate:** в изолированном rehearsal отключение исходного ноутбука/агента и reboot
управляющего узла не прекращают обычное допустимое продление/публикацию; недоступный
authority сохраняет штатный отказ по срокам. Затем отдельно проверенная рабочая
установка и её rollback. Временное продолжение закрывает только новый конечный
интервал, не постоянную автономность. Сроки сертификатов и проверку допуска не ослаблять.

### VPN-R02 — lifecycle watcher и зависимых VPN engines

[Отчёт восстановления](releases/2026-12-22-service-restoration.md) фиксирует
watchdog12s, остановку обоих engines, повторные старты watcher и неудачную первую
попытку NL2 из-за оставшегося старого startup window. Координированный restart
восстановил сервис, но не устранил причину stall. В исходниках `watch()` посылает
READY, затем до15 раз ждёт активных engines с tick2s; их drop-in содержит
`BindsTo`/`After` на watcher. READY тут ещё не означает полезный трафик.

**Существенное различие:** tracked unit содержит `Restart=no`, тогда как в отчёте
работающий watcher перезапускался. Поэтому нельзя автоматически приписать всю
live restart policy этому файлу. Нужен свежий inventory effective unit + drop-ins
и executable до изменения. Сам `BindsTo` не доказывает обратный старт dependents.

**Доработка:** одна явная state machine recovery всей группы с ограничением попыток,
новым startup window и проверкой enforcement до допуска трафика. Автоматическое
действие только для однозначно восстановимого состояния; UNKNOWN/незавершённые
операции требуют штатного reconciliation. Не заменять recovery циклом restart.

**Gate:** native systemd fixture воспроизводит утрату watcher, остановку dependents,
старт со старым/новым окном и reboot на точных устанавливаемых units; отдельно
проверяет deny, expiry, сохранение peers, отсутствие поздних effects, затем
configuration API + DNS/HTTPS/egress. Использовать существующие
[watch fence tests](../tests/test_transport_watch_fence.py) и
[systemd runner](../scripts/test_paid_transport_systemd.py), расширяя их по дефекту.

### VPN-R03 — медленная запись и enforcement budget

В `transport_gateway.py` operation budget8s, `write()` синхронно выполняет file
fsync, replace и directory fsync. Watchdog в tracked unit12s; heartbeat следует
после `engine.apply()`. Проверки времени до/после операции не отменяют уже идущий
kernel fsync. При stall безопасный отказ может остановить оба обычных транспорта.
Это видимая связь доступности с storage latency, а не доказанная причина нового
инцидента. Уже имеющиеся stage/call diagnostics и счётчик потерянных сообщений
следует использовать до добавления ещё одного регистратора.

**Доработка:** измерить p95/p99/max lock wait, query, file/directory fsync и gaps;
связать с pressure/I/O наблюдениями того же интервала. Уменьшать лишнюю запись и
диагностическую нагрузку только после измерения и проверки durability. Heartbeat
без успешной проверки enforcement не считать исправлением; простое увеличение
8/12s не доказывает надёжность и затрагивает границу допуска.

**Gate:** controlled slow-fsync/lock/engine-query/ENOSPC сценарии сохраняют first
cause, durable intent и запрет просроченного доступа; после освобождения ресурса
recovery имеет ограниченный результат. К существующим
[budget tests](../tests/test_transport_budget.py) нужны native persistence/lifecycle
проверки соответствующей правки, не только таймер в mock.

### VPN-R04 — health должен отвечать на конкретный вопрос

`renewal_health.evaluate_health()` получает только состояние/время таймера и
Result/ExecMainStatus службы. Недавний timer и exit0 дают `HEALTHY`,
`remote_alert_delivery=UNAVAILABLE`. Локальный синтетический вызов это подтвердил;
stale timer правильно даёт `CONTROLLER_STALE_CRITICAL`. Функция не принимает
материалы, directory, current transaction proof или результат клиентского трафика.
Это узкая controller-health функция; её зелёный статус нельзя использовать как
общий service-health. Наличие других мониторов в проекте этим не отрицается.

**Доработка:** в агрегированной витрине отдельно показывать controller freshness,
authority/material headroom, current publication/consumer readiness, data probes
и доставку alert. У каждого результата нужны observed_at, expires_at/freshness,
source/runtime и UNKNOWN/STALE. Отдельно проверять внешний канал оповещения:
запись alert в локальный journal не равна его получению оператором.

**Gate:** синтетические случаи «timer0, материал истёк», «NOOP без новой выдачи»,
«публикация частичная», «внешний монитор недоступен» не получают общий зелёный статус.
Два NL и обычные/MESH пути учитываются независимо. Для проб использовать отдельную
разрешённую test identity и bounded targets; продуктовые запросы не переигрывать.

### VPN-R05 — длительная передача MESH

Сохранённые sustained failures и короткий NL2 HTTPS2/4 показывают незакрытую
data-plane проблему после успешной аутентификации. В исходниках есть один mux
writer и общий ordered ReliableStream; [MUX contract](../carrier/tcpforward/MUX.md)
прямо описывает head-of-line задержку при recovery. Это архитектурная особенность,
не установленная причина декабрьского stall. Scheduler fairness и direct HTTPS200
на gateway её не локализуют и не дают SLA туннеля.

**Доработка:** по exact session/stream сопоставить upstream connect/read/write,
mux enqueue/dequeue/credit, ReliableStream ACK/consumption и client deadline.
Разделить upstream latency, starvation, head loss, медленного потребителя и
carrier/provider delay. В тесте явно различать первую ошибку persistent connection
и последующие ошибки уже закрытого соединения; не считать их независимыми сетевыми
отказами. Сравнение нового соединения — другой заранее объявленный сценарий.

**Gate:** причинная гипотеза воспроизводится в ограниченном fixture, минимальная
правка устраняет её при прежних budgets. Далее существующие gates
MESH-RECOVERY-20261222: оба NL DNS/HTTPS/egress и same-session continuity,
затем physical-phone acceptance. Сохранить все failures. Увеличение timeout,
повтор до PASS или переход на новый протокол эту задачу не закрывают.

### VPN-R06 — Android исправлен в source, но не доставлен

Текущий `UnderlayAndroid.ordered()` ранжирует validated/default physical networks;
`AutomaticVpnOwner` удерживает pre-TUN network, DNS и protected sockets используют
тот же выбор. Это разумная минимальная коррекция известного first-enumerated defect.
Она не меняет уже установленный126. Сохранение Network до завершения owner также
означает, что бесшовная миграция существующей MESH session не следует из этого fix.

**Доработка:** завершить ANDROID-UNDERLAY-20261222 по H1/H2: исправить harness,
получить полную сборку exact source, проверить native/JNI и новый immutable artifact.
Номер версии выбирать с учётом уже занятых в других ветках127/128, а не механически
«126+1». Loss/reconnect должен создавать корректного нового owner, сохранять identity,
отменять старую работу и не отправлять приложения напрямую при смене сети.

**Gate:** на одной физической установке Wi-Fi+cellular, Wi-Fi-only, cellular-only,
утрата выбранной сети и повторное подключение; отдельно DNS/socket consistency,
Family auth, traffic и очистка. JVM fixtures, SDK subset compile и owner workaround
не заменяют эту приёмку. Использовать существующие [H1/H2](handover/TASKS.md).

### VPN-R07 — regression должен попадать в обязательную проверку

Локальный вызов `client_ci_scope.platforms()` с одним изменённым
`tests/fixtures/mobile_bootstrap/network_fixture/UnderlayProbe.java` вернул false
для всех платформ; то же для `check_provisioning.py`. Поиск по tracked workflows
не обнаружил вызова этого network-only runner. Изменение product Java запускает
Android job, однако это не доказывает исполнение новой самостоятельной fixture.
Также `transport-readback.yml` не включает `deploy/friends/paid-transport/**`
в paths, хотя unit/drop-in меняют проверяемый lifecycle. Другие CI workflows
могут выполняться: речь о конкретных gates, не об отсутствии CI вообще.

**Доработка:** привязать fixture/runner и unit-only changes к соответствующему
обязательному gate; устранить известные pipeline stubs в рамках H1. Сохранить
дешёвые source-contract assertions как дополнительный слой, но доказательство
поведения получать исполнением actual Java/native/systemd. Не строить все платформы
на каждую документационную правку.

**Gate:** fixture-only и unit-only PR реально запускают предназначенный job;
новый network test падает на прежнем выборе и проходит на исправленном. На чистом
окружении доступны закреплённые зависимости. Обязательные release gates не
становятся optional, skip или success вследствие отсутствующего инструмента.

### VPN-R08 — IPv6 underlay и DNS

`UnderlayAndroid.resolver()` принимает только Inet4Address. Native
`underlay.New()` требует `To4()`, resolver использует `udp4`/`tcp4`, `control()`
отклоняет иные семейства. Поэтому сеть с только IPv6 resolver не поддерживается
этим MESH underlay. Это подтверждённая граница реализации, не доказанный дефект
конкретного российского подключения. DNS AAAA внутри туннеля, захват IPv6 route
и достижимость provider по IPv6 — три разных свойства.

**Доработка:** сначала точное сообщение о несовместимом underlay и матрица
IPv4/dual-stack/IPv6-only+NAT64; затем решение, нужен ли полноценный IPv6 underlay
в ближайшем scope. Поддержка потребует согласования Java/JNI/native protection,
resolver и ICE, а не добавления одной строки IPv6 DNS или direct fallback.

**Gate:** проверка утечек/отмены/маршрутов, отсутствие обхода protect, реальная
provider connectivity во всех заявленных вариантах; неподдерживаемые варианты
отказывают объяснимо. General UDP/QUIC приложений — отдельная capability, её нельзя
обещать по результату TCP/DNS-теста.

### VPN-R09 — AWG/TCP в проблемной сети

Владелец сообщает о работающей контрольной сети и отказе обоих протоколов у
российского пользователя; серверная блокировка исключена им. Selective filtering,
loss, профиль, клиентский маршрут или MTU остаются различимыми гипотезами.
Новый протокол или общий серверный restart сейчас не являются причинной коррекцией.

**Доработка и gate:** следовать уже согласованной [H4](handover/TASKS.md#h4--восстановить-awg-и-tcp-в-затронутой-российской-сети):
привязанные двусторонние попытки, минимальная правка после установленной границы,
оба протокола с DNS/HTTPS/expected egress, три штатных connect/disconnect и
10-минутная data session для каждого в той же проблемной сети. Контрольная сеть
не регрессирует. Исполнитель/окна pending; это не новая просьба владельцу повторить
диагностику. H1–H3 не становятся обязательными предшественниками H4.

### VPN-R10 — срок каталога Linux

Свежий локальный разбор публичных по назначению tracked JSON дал:

| Файл | Версия / sequence | expires_at UTC |
| --- | --- | --- |
| [pilot.json](../updates/pilot.json) | Linux0.2.11 /9, legacy shared catalog | **2026-12-25 14:33:17** |
| [windows.json](../updates/windows.json) | Windows0.2.16 /12 | 2027-01-31 12:17:17 |
| [android-friends-v2.json](../updates/android-friends-v2.json) | Android beta126 /9 | 2027-02-14 15:30:30 |

`clients/desktop/updates.py::verify()` требует `issued_at <= now < expires_at`.
Если клиент получит именно эти неизменённые байты после срока, каталог будет
отклонён. Это отказ получения доверенного update catalog, не остановка уже
работающего VPN. Свежая подпись/download/publication verification здесь не выполнена.

**Доработка:** inventory сроков/ответственный/оповещение заранее; до25 декабря
проверить фактический public catalog и immutable assets, подготовить допустимое
обновление каталога с увеличенным sequence по [release runbook](releases.md).
Отдельное обслуживание подписи не означает обязательной перепаковки старых binaries.
Существующие байты версии/тега не заменять, ключ остаётся offline.

**Gate:** старый каталог штатно отклоняется после expiry; новый после применимых
проверок/подписи принимается текущими клиентами и не откатывает floors. Public
download, artifact hash и invitation/version matrix сверены. Не продлевать
подписанное содержимое редактированием JSON без штатной подписи.

### VPN-R11 — реестр фактически поставленного кода

Версии выше уже различаются; maintenance report использует aggregate14 modules,
а не Git SHA; некоторые рабочие runtime принадлежат другим worktrees/капсулам.
Риск — исправлять не те байты и принимать CI main за проверку установленной службы.
Текущая документация эти различия честно хранит, но оператору приходится собирать
их из нескольких документов.

**Доработка:** один machine-readable release/deployment inventory: component,
source commit+source manifest, build job/artifact digest, effective config schema,
installed observation/time, public catalog sequence и acceptance state. Генерировать
краткую таблицу из него. Публичный вариант содержит только безопасные fingerprints
и версии; topology bindings, identities, paths к секретам и частные receipts остаются
локальными. Не превращать inventory во второй авторитет для выдачи доступа.

**Gate:** independent readback обнаруживает mixed deployment и истёкшую observation,
чистая сборка проверяет closure точного артефакта, rollback code сохраняет текущие
данные/монотонные floors. Source-only correction не меняет колонку installed/public.

### VPN-R12 — восстановление и HA

Текущий CONTROL-HA/HA-02 сохраняет isolated replication PASS и три partial gates:
current inputs/trust/journal, installed all-writer coherent capture, independent
full recovery. Существование копии или репликации не подтверждает восстановление
без исходного ноутбука. Прежние times/PIDs не являются свежими разрешениями.

**Доработка:** завершать существующий HA-02 на его authoritative source: полный
writer/dispatcher barrier, общий согласованный capture, независимая custody и
source-host-free restore. Не создавать альтернативную HA-ветку или HA-03 DB cutover
как побочный результат ревью. Точная рабочая версия каждого компонента — вход R11.

**Gate:** сохранены post-ACK writes, floors, UNKNOWN и transaction outcomes;
stale snapshot отклонён, restore работает без исходного source host, а штатные
consumers независимо проверены. Измерить RTO/RPO в этом scope. Изолированное
leader-election время не является production RTO или доказательством RPO0.

### VPN-R13 — объяснимые отказы клиенту

Ручная ветка `FriendsActivity.connectNow()` ловит общий Exception при profile
fetch/save и оставляет `ready=false`; UI показывает `friends_unavailable` — «Не удалось
получить список серверов». Получение списка, configuration503, ошибка проверки
профиля и локальной записи могут выглядеть одинаково. Реальный configuration503
так и проявился [22 декабря](releases/2026-12-22-service-restoration.md).
Auto/MESH из этого метода передаются непосредственно ConnectionService; их
диагностические ветки нужно проверять отдельно, общий catch к ним не приписывается.

**Доработка:** типизированный итог NETWORK / SERVICE_UNAVAILABLE / ACCESS_REJECTED /
INVALID_CONFIGURATION / LOCAL_STORAGE с безопасным сообщением и ссылкой на обычную
диагностику. Подробный stage/code сохранять до UI; пользователю не показывать
stacktrace, адреса профиля и ключи. Для transient ошибки корректно предложить
повтор, для denied не советовать бесконечные retries или сброс приложения.

**Gate:** fixture для503, сетевого timeout, корректного denial и ошибки vault
даёт разные результаты без потери identity/старого допустимого состояния;
RU/EN и lifecycle UI проверены. Автоматический replay одноразового proof не добавляется.

### VPN-R14 — текущая документация и хранение свидетельств

В базе ревью STATUS7342 строки, PLAN5251, docs/README1780. В них одновременно
хранятся входная точка и длинная история. Более того, некоторые карты содержат
сентябрьские «current/not implemented», хотя поздние результаты живут в STATUS.
Полный link check до правок обнаружил одну прежнюю сломанную iOS-ссылку; точный
адрес записан в receipt. Это повышает стоимость каждого нового расследования.
Cleanup отдельно сообщает об уничтожении части raw archives: ссылка в отчёте
не доказывает сохранность исходного evidence.

**Доработка:** отдельной документационной задачей оставить в STATUS краткий
version/service/active-task snapshot и открытые gates; в PLAN — выбранную задачу
и компактную очередь, остальные checkpoints перенести с сохраняемыми ссылками
в history. README сделать маршрутизатором. Ввести evidence manifest со статусами
RETAINED / RETIRED / MISSING, размером, владельцем и retention class; не публиковать
частное содержимое. Открытый incident evidence и recovery assets отделить от
воспроизводимых build caches, учитывать disk headroom до аварии.

**Gate:** старые входящие ссылки сохранены, active NEXT однозначен, версии не
переписаны задним числом, новые документы проходят link check; удалённые raw bytes
не обозначаются доступными. В этом ревью добавлена навигация, массового переноса
истории и новой очистки не выполнялось.

### VPN-R15 — измеряемая эксплуатационная ёмкость

Mux уже имеет default16/hard32 stream slots, отдельные DNS limits, byte credit,
ограниченные очереди и fairness; Orchestrator — bounded deadlines/retries.
Это сильные базовые решения. Но одно соединение с хорошей скоростью или сохранённый
короткий probe не доказывают multi-user capacity, p95 задержки и стоимость одного
MESH пользователя на gateway/provider. Не предлагается увеличивать caps без замеров.

**Доработка:** после R05 описать профиль нагрузки и ресурсный envelope: пользователи,
streams/user, DNS mix, reconnect churn, slow consumers, CPU/RSS/FD, bandwidth и
доля control traffic. Сравнить AWG/TCP/MESH на одинаковом workload, сохранив scope
TCP/DNS и ограничения UDP. Тестировать заявленный cap и отказ следующего запроса.

**Gate:** bounded isolated load остаётся в заданных memory/queue limits; control
операции не голодают, rejected load учитывается, после cancel нет роста sockets/
workers. Затем отдельно ограниченный operational canary. Числа capacity/SLO до
этой приёмки обозначаются неизвестными, а не оцениваются по числу unit-тестов.

## Предлагаемая последовательность и зависимости

| Шаг после отдельного выбора работы | Зависимости | Проверяемый результат |
| --- | --- | --- |
| R01: ближайший management deadline | Свежие prestate, retained recovery sources, действующая authority | Новый допустимый интервал либо принятый постоянный вариант до окончания текущего |
| R10: срок update catalog | Фактические public bytes, immutable assets, штатный offline release process | Каталог обслужен до25 декабря; source push сам по себе этого не делает |
| R02–R04: обычный VPN и наблюдаемость | Effective units/runtime inventory, первичная причина/ограниченный fixture | Enforcement сохранён; восстановление и health не сообщают ложный успех |
| R06–R07: underlay delivery | Существующие H1/H2, exact-source CI и новая версия | Qualified artifact + physical dual-network gate |
| R05 и R09: фактические сетевые отказы | Attributed evidence; для H4 согласованный field window | Каждый инцидент закрыт на своём пути, с control non-regression |
| R11–R12: самостоятельное управление/восстановление | Существующие HA-02 gates и authority/custody | Проверяемый installed inventory и независимое восстановление |
| R08/R13–R15 | Измеренный пользовательский приоритет, стабильная база | Совместимость, понятный UI, читаемая документация и измеренная ёмкость |

Таблица не назначает исполнителей и не включает автоматическую реализацию после
аудита. H4 сохраняет приоритет для employee handover; Android build не является
обязательной предпосылкой для локализации всех AWG/TCP отказов. Постоянное управление
не требует объявлять незавершённую миграцию DB уже принятой.

## Метрики и общие критерии будущей приёмки

| Сигнал | Как его трактовать |
| --- | --- |
| Connect success и time-to-usable p50/p95/p99 | По версии, транспорту, узлу и типу сети; успех после DNS/HTTPS/egress, а не только READY |
| Same-session continuity | Заранее заданные окно и workload; first failure отдельно от cascading failures; все попытки в знаменателе |
| Сроки controller/material/catalog | Остаток до фактического expiry, возраст observation и запас на проверенное восстановление; без silent TTL extension |
| Watchdog/storage | Stage duration, gap, rejected operations и diagnostic drops; missing telemetry обозначается UNKNOWN |
| Ресурсы | CPU/RSS/FD/active streams/queue age/credit wait; low CPU не доказывает низкую задержку |
| Recovery | Измеренный scope RTO/RPO, current/post-ACK/stale-state checks, отсутствие зависимостей от исходного host |
| Release | Source/build/installed/public/invitation отдельно; exact artifact и соответствующая platform acceptance |

До каждой будущей проверки фиксировать workload, окно, timeout, критерий и
остановку; после — результат, исходную ошибку, cleanup и rollback path. Не менять
порог после неудачи ради PASS. Privacy сохраняется: без истории сайтов, payload,
идентификаторов пользователей и секретов в публичных метриках/репозитории.

Сохраняемые сильные стороны: один VPN owner и fail-closed routing, существующая
проверка допуска и signed expiry, ограниченные queues/retries, запрет восстановления
устаревших floors и неопределённых effects, offline release signing, независимые
native/platform gates. Их следует укреплять наблюдаемостью и поставкой, а не
отключать ради кратковременного восстановления доступности.
