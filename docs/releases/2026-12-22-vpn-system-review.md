# Повторный анализ VPN — 22 декабря 2026

Задача **VPN-REVIEW-20261222**, запрос владельца на анализ системы и документирование
доработок. **DOCUMENTED / implementation NOT_STARTED**. Основной результат —
[инженерное ревью с15 находками](../vpn-system-review-2026-12-22.ru.md): доказательства,
приоритеты, конкретные изменения, зависимости, gates и будущие метрики.
Это документационный checkpoint, не выпуск и не приёмка работоспособности VPN.

## База и scope

Рабочий каталог Family Connect, ветка `main`, исходный SHA
`e6db3dc177dc9c71d87e3894cdfb3e10dd29d235`. Начальные index/worktree чистые;
`git ls-remote origin refs/heads/main` около18:20UTC вернул тот же SHA.
Чужие worktrees и частное состояние не изменялись. Делегирование не использовалось.

Прочитаны текущие STATUS/PLAN и relevant architecture/code maps/runbooks; рассмотрены
Android lifecycle/underlay, AWG/TCP enforcement и systemd, maintenance health,
MESH mux/transport, CI scope и update catalogs. Последняя доступность взята из
[restoration18:03](2026-12-22-service-restoration.md) и
[cleanup18:13](2026-12-22-laptop-storage-cleanup.md). Обнаруженные ограничения кода
не объявляются совпадающими с установленным runtime без отдельной проверки.

## Результаты

- Сохранён ближайший operational deadline: OWNER23December12:59:59UTC,
  transport13:00UTC по [recovery report](2026-12-22-mesh-outage.md). Fresh live
  readback не выполнялся. Рекомендовано отдельное проверенное продолжение.
- Watchdog recovery и storage latency разделены: сбой группы служб доказан
  прежним incident receipt, initiating stall22 декабря остаётся неизвестным.
  `Restart=no` в tracked unit не подменяет effective policy работавшего сервера.
- Локально подтверждено, что narrow controller health не проверяет expiry материалов
  или data plane; network fixture-only changes не включают platform jobs через
  текущий selector; Java/Go MESH underlay явно требуют IPv4.
- Разбор tracked catalogs обнаружил ближайший expiry Linux25December14:33:17UTC.
  Windows expires31January2027 12:17:17UTC, Android14February2027 15:30:30UTC.
  Это разбор payload, не fresh public download/signature verification.
- Отдельно описаны открытые MESH continuity, Android artifact/device и AWG/TCP
  field gates, HA-02 recovery, объяснимые UI errors, deployment inventory,
  документационная навигация/retention и измерение capacity.

Все15 implementation items предложены, не выполнены. Существующие task IDs и
границы приёмки сохранены. Обновлены STATUS, PLAN, docs/README и architecture;
история не переписывалась и массово не переносилась.

## Проверки

Свежие проверки этого review не используют production credentials и не запускают VPN:

| Проверка | Результат / граница |
| --- | --- |
| Git status / HEAD / remote branch | Чистая исходная база, remote совпал с e6db3dc1 |
| Base64/JSON decode трёх tracked catalogs стандартной библиотекой | Версии, sequences и UTC expiry сведены в ревью; подпись/remote bytes заново не проверялись |
| `client_ci_scope.platforms()` на UnderlayProbe.java и check_provisioning.py по одному | Для обоих inputs Android/Windows/Linux=false; это воспроизведение пробела selection, не CI run |
| Извлечённая AST-функция `evaluate_health`, синтетические timer/service inputs | Недавний success→HEALTHY, remote alert UNAVAILABLE; stale→CRITICAL/CONTROLLER_STALE_CRITICAL. Никаких imports operational module/main/SSH |
| Статическое чтение underlay, updater, watcher, CI и UI | Подтверждает описанный source contract, не deployed runtime |
| Измерение documentation base | STATUS7342 / PLAN5251 / docs/README1780 строк до этого изменения |
| Changed documentation links / whitespace | PASS:6 files/1314 links,0 errors; `git diff --check` и staged whitespace PASS |
| Full documentation baseline / after change | До правок909 files/5817 links, после911/5875; тот же один прежний missing anchor, новых ошибок0; это не полный PASS |
| Staged publication guard / diff inspection | PASS:4176 index entries,0 blocked files; ровно6 reviewed Markdown files, index bytes совпадают с working copies, без state/build/private data |
| Структура ревью | VPN-R01–VPN-R15 присутствуют по одному, у каждого указан acceptance gate |

Единственный исходный full-docs blocker:
`docs/releases/2026-11-17-ios-mesh-bridge.md` ссылается на отсутствующий
`../../clients/ios/README.md#next-signed-iphone-prerequisites`.
Он относится к отдельному iOS handoff и здесь не исправлялся.
Новые ссылки на него не добавлялись; общий PASS по всем историческим документам
не заявляется. Внешние URL проверял только локальный parser; HTTP-проверок не было.

Python application suite/JVM/Go/native/APK/platform CI: **NOT_RUN**, поскольку
product source/tests не изменены и это документационный audit. Системный Python3.14.4
использован только для stdlib review probes/doc tooling; он не выдаётся за окружение
control/identity lockfiles. Предыдущие101 JVM/51 Python из Android checkpoint —
исторические результаты, в этой задаче не повторены.

## Версии, rollout, rollback и остаток

Версии не менялись: Android public/invitation `0.1.18-beta126`/126/catalog9;
Linux public/source `0.2.11`/catalog9, recorded installed owner `0.2.12~l03.2.13`;
Windows source/public `0.2.16`/catalog12, installed Windows не проверен.
Source-only underlay в main не является изменённым публичным126. Серверный deployment
SHA в этом audit не выводится из Git HEAD. Последний эксплуатационный результат
обычных NL TCP/API остаётся18:13UTC; MESH sustained gate остаётся открытым.

SSH, production writes/restarts, OWNER/agent/routes, credentials/DB, phone/эмулятор,
новая сборка, signing, catalogs, invitation и release tags не затрагивались.
Rollout относится только к обычному Git commit/push документации в существующий
upstream. Rollback — обычный revert документационного commit; runtime rollback
не требуется. Source push не исполняет рекомендации и не обслуживает deadlines.

Следующая работа выбирается отдельно из recommendation/dependency table ревью;
не запускаются автоматически H1–H4, R2/relay, HA-02 continuation или HA-03 cutover.
Открыты fresh management prestate, expiry maintenance, causal watchdog/MESH/field
corrections, Android artifact/device acceptance и три оставшихся HA-02 gates.
