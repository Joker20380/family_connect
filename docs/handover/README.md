# Передача задач Family Connect

**Дополнение23 декабря:** GitHub-получатель выбран; владелец поручил выдать
прямой write без обязательного PR/одобрения. [Выдача и Windows-инструкция](../releases/2026-12-23-github-write-access.md).
Write-приглашение отправлено, ожидается принятие; нижнее описание исходной
подготовки историческое. Карточка разработки отдельно не назначена.

**Дополнение22 декабря19:21UTC:** по отдельному выбору владельца подготовлена
[KDBX-копия всего проектного VPN-сейфа](../releases/2026-12-22-vpn-vault-handover.md)
с новым паролем. Владелец передаст файл сам; доставка и открытие сотрудником
пока не подтверждены. Исходные задания/роли ниже сохраняют свой отдельный scope.

Подготовлено **22 декабря 2026**, задача `HANDOVER-20261222`. Это передача отдельных
задач, не управления инфраструктурой. Получатель и назначения ещё не определены;
приглашения, ключи, токены и рассылка **не выполнялись**.

**Дополнение22 декабря:** владелец запросил приоритетную задачу
[H4 — восстановление AWG/TCP в российской сети](TASKS.md#h4--восстановить-awg-и-tcp-в-затронутой-российской-сети).
AWG/TCP работают в сети владельца, но не у затронутого пользователя в России;
владелец подтверждает отсутствие блокировок серверов. Фильтрация именно VPN-трафика
остаётся гипотезой наряду с клиентским/профильным/сетевым отказом. Нужна локализация
и исправление с приёмкой в проблемной сети. Исполнитель ещё не назначен;
постановка не запускает live наблюдения и не выдаёт production-доступ.

## Порядок начала

1. Владелец выбирает карточку в [TASKS](TASKS.md), исполнителя и базовый SHA.
2. Исполнитель читает [AGENTS](../../AGENTS.md), начало [STATUS](../STATUS.md),
   current-priority [PLAN](../PLAN.md), затем карточку и её зависимости/gates.
3. [RUNBOOK](RUNBOOK.md) — чистое окружение, проверки и PR; [ACCESS](ACCESS.md) —
   минимальные права и передача секретов; [AGENT_BRIEF](AGENT_BRIEF.md) — старт агента.
4. До первой правки согласовать write set и текущую работу владельца. Предложенная
   карточка не разрешает начать её или следующий пункт PLAN автоматически.
   Для H4 отдельно согласовать тестера/окна и owner-run сбор evidence; H1–H3 —
   прежние предложения, не обязательная очередь перед анализом AWG/TCP.

## Исходная точка и достоверность

Проверка checkout начата **2026-12-22 10:43 UTC**. Репозиторий
`Joker20380/family_connect`, ветка `main`, исходный SHA
`57214f063056b38a2806bf07e3d3b00117d5cffb`. `origin` — этот же GitHub-репозиторий;
`git ls-remote origin refs/heads/main` в 10:45 UTC совпал с HEAD.
Рабочий каталог и индекс на входе чистые. Этот SHA — **база пакета**, не SHA
установленного сервера и не будущий commit документации.

GitHub read-only API 22 декабря около 10:45 UTC: репозиторий **public**, владелец
типа **User**, default branch `main`; поиск открытых PR вернул пустой результат.
Это не доказывает отсутствия параллельной работы. `git worktree list` обнаружил
много отдельных checkout: Android, iOS, subscription, RU и
`feature/owner-production-contract-r1-20261213` на
`c18bf7c9aa161233da4425425df3108d09563eb9`. Последний проверен: рабочее дерево чистое,
но содержит другой PLAN и незавершённые gates. Остальные worktree не аудированы
на незакоммиченные правки; не удалять, не prune, не переключать и не сливать их.
Регистрация worktree не доказывает, что в нём сейчас работает процесс.

### Версии: source / public / installed

| Что | Установленный факт и источник | Время наблюдения / ограничение |
| --- | --- | --- |
| Android source в этой базе | `clients/android/app/build.gradle`: beta126/code126, но Java уже содержит новый underlay fix | Read-only 22 декабря; это **не** байты публичного126, не полный APK build |
| Новый Android | [Source checkpoint](../releases/2026-12-22-android-underlay-selection.md): 101 JVM, 51 Python, SDK35 subset; legacy pipeline не проходит | 22 декабря 00:13 UTC, исторические проверки, в этой задаче не повторены; полная сборка/physical dual-network pending |
| Android public / invitation | [Публикация126](../releases/2026-11-16-android126-publication.md), `updates/android-friends-v2.json`: beta126/code126/catalog9; SHA256 APK `4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134` | Полный download/signature/invitation PASS 16 ноября 20:42:19 UTC; сейчас HEAD APK200/50478496 bytes, **не** повторная проверка hash, подписи или invitation |
| Android владельца | [21 декабря, регистрация и export](../releases/2026-12-21-mesh-emergency.md): диагностика beta126; владелец сообщил восстановление при выключении mobile data | Последние записи 21 декабря 23:53–23:59 UTC / 22 декабря 00:13 UTC; не свежий ADB readback, не dual-network acceptance |
| Android127 source вне main | `clients/android/app/build.gradle` в c18bf7c9: beta127/code127 | Прочитано из Git22 декабря; не новый artifact, installed или public proof |
| Android beta128 вне main | Упомянут как отдельная source-only работа в [rollback report](../releases/2026-12-21-server-runtime-rollback.md); не установлен/не распространялся этим rollback | 21 декабря; точный новый artifact/SHA не подтверждён этим комплектом. Не присваивать следующую версию без владельца |
| Windows source/public | `clients/windows/FamilyConnect.csproj`: 0.2.16; `updates/windows.json`: 0.2.16/sequence12, artifact `491a731edbf80887122844bebcccb8741e701b03816202f9a9b77c77855e8a65` | HEAD200/49955605 bytes 22 декабря 10:45:45 UTC; installed Windows здесь не проверен |
| Linux | Корневой `VERSION` = 0.2.11; `updates/pilot.json`: public0.2.11/sequence9, artifact `3aaf6e0661b5dd9e6136f12d96c66b2ad103c7fa8b0fc9c47a6db918c511b795` | HEAD200/82897 bytes в том же окне; STATUS хранит owner0.2.12~l03.2.13, это историческая запись, не новый installed readback |
| Renewal runtime RU/NL | [Rollback manifest](../releases/2026-12-21-server-runtime-rollback.json): RU возвращён на агрегат `e9fd3175…`, такой же baseline у NL; заменён RU `e286fc42…` | 21 декабря 15:21:48 UTC; это hash набора14 модулей, **не Git commit**. Современные OWNER/socket wrappers сохранены |
| NL MESH gateway binary | SHA256 `70e6c0fc1b920ad308e24667be94f674c34979dab6aa518e1a8194fff7c131b6` на обоих NL по rollback report | 21 декабря; свежего SSH/process/hash чтения в handover нет |

Все три HEAD выполнены с обычной TLS-проверкой; конечные URL взяты из Git-каталогов.
Каталоги здесь декодированы для чтения, не повторно квалифицированы как текущая
server discovery. Нет утверждения «весь production актуален/здоров». Необходимости
в SSH, панели или пользовательской диагностике для подготовки этого пакета нет;
они не запускались. Истёкшие headroom/CRL/grants из старых отчётов не продлеваются
этой документацией. Иные опубликованные экспериментальные артефакты не перечислены
исчерпывающе; их наличие не делает их текущим рекомендованным релизом.

## Карта системы

Навигация: [основной README](../../README.md), [карта модулей](../code-map/README.ru.md),
[backend](../code-map/backend.ru.md), [clients](../code-map/clients.ru.md),
[operations](../code-map/operations.ru.md), [архитектура](../architecture.md).
Некоторые вводные/code-map датированы сентябрём: топология модулей полезна,
старые версии и планы не имеют приоритета над текущими STATUS/PLAN.

- **RU** — действующая центральная сторона регистрации/Friends HTTP, policy,
  coordinator, renewal/выдачи и directory publication; также собственные AWG/TCP.
  **NL1/NL2** — разные выходные gateway и участники согласования профилей/материалов,
  а не два независимых master всех баз. В текущем PLAN HA-02 не закрыт; HA-03
  production database cutover не выполнен. Приёмка одного NL не заменяет другого.
- **MESH**: Android VPN owner → Family admission/TLS и mux/ReliableStream →
  VP8/RTP/Telemost → NL gateway → Internet TCP/DNS. Это не peer discovery/multihop.
  **AWG** — отдельный AmneziaWG/UDP engine и peer/application state;
  **TCP** — отдельный Xray/REALITY TCP путь. CONNECTED/UI, наличие профиля и
  handshake не равны успешным DNS/HTTPS. [Транспорты](../android-transports.ru.md).
- **Регистрация и допуск**: приглашение → локальная identity → challenge/proof →
  активация/запись устройства → проверка текущей политики → выдача профиля/material
  → клиентская проверка → готовность/применение. `control/friends/access.py`,
  `deploy/friends/access-api.py`, `provisioning/friends.py`, Android Friends*/Restricted*.
  Activated, paid grant, readiness ACK и authenticated gateway session — разные
  факты. Support ID служит поиску, не авторизации. Открытие Invite a friend может
  выдавать capability: это не read-only проверка. Не пере-регистрировать устройство
  ради исправления сети. ProductStore, Friends и Django console — не одна база.
- **Renewal** обновляет краткоживущие материалы с operation journal/terminal checks;
  **directory** доставляет согласованные сведения о gateway, но не заменяет issuance.
  **Signer** утверждает конфигурации/материалы в своей trust domain; release signer
  отдельно подписывает приложения/каталоги. `deploy/friends/restricted/maintenance/`
  — входы runtime_controller/production_controller/production_node. **Authoritative
  state** — действующие DB, revocations, revisions/floors, locks, intent/terminal
  journals и bindings, не HEAD, cache, source capsule или старая копия БД.
- **OWNER** — действующий контур управления на ноутбуке, не роль нового сотрудника.
  [Readback21 декабря](../releases/2026-12-21-owner-transport-incident.md) проверил
  actual parent/SSH child, их SSH-agent и RU→OWNER→NL routes/consumer namespaces.
  Shell agent не заменяет agent процесса. Ноутбук/сеть/agent остаются зависимостью
  управления; выключение ноутбука нельзя считать безопасным только потому, что
  пользовательский VPN идёт через сервер. Renewal/directory могут зависеть от
  этого канала. Агент/ключи владельца сотруднику не передаются.
- **Server relay / R2**: последняя относящаяся к21 декабря запись в main —
  `STOPPED_RU_PREPARE_PARENT_CUSTODY`; activation и consumer cutover **NOT_RUN**.
  NL1 prepare residue не очищен: отсутствует ожидаемый activation receipt.
  Это не работающий независимый server relay. «R2» без точного task/receipt ID
  неоднозначен (в истории есть несколько R2); новый успешный финальный gate не
  найден, работа paused. Ветка c18bf7c9 содержит более старый design/handoff relay
  и незакрытый physical 2B.1, а не доказательство завершения21 декабря. Владелец
  должен назвать конкретный successor/receipt перед возобновлением; не синтезировать
  receipt и не удалять residue. Этот комплект R2 не назначает сотруднику.

## Открытые границы

Текущий underlay fix source-complete, но delivery/device gate pending.
Отдельный [MESH incident](../releases/2026-12-21-mesh-emergency.md) остаётся OPEN:
21 декабря22:55 UTC initial data pass, continuation16/18 fail, отсутствует полная
корреляция gateway write → client RTP/reassembly. 8s diagnostic deadline — не
универсальная оценка браузера и не доказательство provider blocking.
RU AWG уже был failed/timeout до rollback; попытки AWG/TCP с телефона не дали
подтверждённой сквозной связности. Не заменять эти факты количеством unit tests.

Закрытая навигация владельца: локальный ignored
`state-client-build/handover-20261222/OWNER_ONLY.md`. Она не нужна для запуска
development, не включается в PR/рассылку и не означает наличие доступа сотрудника.
При конфликте сведений — остановить спорную операцию и согласовать свежий источник,
не выбирать более удобный исторический PASS.
