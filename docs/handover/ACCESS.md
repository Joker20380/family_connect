# Доступы и секреты

**23 декабря — прямой GitHub write выбранному сотруднику:** владелец назначил
получателя и разрешил работу в основном репозитории без обязательного PR,
review или checks перед push. Приглашение с write отправлено00:04:16UTC;
ожидается принятие сотрудником. [Статус и Windows-инструкция](../releases/2026-12-23-github-write-access.md).
Это решение заменяет нижние рекомендации fork + PR для этого сотрудника.

**22 декабря19:21UTC — отдельное решение владельца:** подготовить сотруднику весь
проектный VPN-сейф в отдельной KDBX; владелец отправит файл сам. Копия с новым
паролем проверена, исходный сейф неизменён; фактическая передача/открытие сотрудником
ещё не подтверждены. [Точный scope и результат](../releases/2026-12-22-vpn-vault-handover.md).
Нижние ограничения H1–H4 описывают исходные назначения; это отдельное расширение
scope для выбранного файла, а не автоматическое разрешение для остальных задач.

## Принцип и фактическая модель

Администратор/владелец ресурсов — владелец Family Connect (`Joker20380` для GitHub);
GitHub-аккаунт сотрудника теперь выбран владельцем. Назначение разработки не передаёт ownership,
deployment, authority, offline signing или OWNER session.

GitHub API22 декабря подтвердил **public repository личного аккаунта**, не organization.
Для чтения/fork достаточно публичного доступа. Для PR нужна собственная учётная
запись сотрудника. У personal repository нет отдельной приглашаемой collaborator
роли read-only: collaborator означает write. Владелец теперь явно выбрал
**collaborator/write с прямым push**. Последнее чтение показало отсутствие защиты
`main`/required checks и пустой список rulesets; выбранный аккаунт пока имеет `read`.
Выдача и принятие приглашения фиксируются в текущем отчёте выше.
Репозиторий в organization не переносится.

## Исходный план H1–H3; GitHub workflow заменён решением 23 декабря

`Сотрудник TBD` в таблице не placeholder-аккаунт для API. Все сроки ниже — предложение
от момента назначения, не уже выданные grants. Для каждой фактической выдачи владелец
в закрытом реестре записывает дату, recipient, ресурс, scope, expires/review, проверку,
реальное vault item reference (если есть) и revocation result. Значений секретов нет.

| Кому / ресурс и среда | Задача и точные операции | Аутентификация / хранение / владелец | Срок и проверка | Отзыв |
| --- | --- | --- | --- | --- |
| TBD → GitHub public source + свой fork (dev) | H1–H3: clone, branch, push в **свой** fork, PR в main; без upstream write | Личный GitHub+MFA, личный credential helper/SSH key; секрет только у сотрудника; upstream Joker20380 | До завершения задач, review через14 дней; clone exact SHA и открытие draft PR | Закрыть незавершённый PR, остановить собственные runs; public clone/read отозвать невозможно |
| TBD → GitHub Actions / artifacts (test) | H2: смотреть approved run и скачать его artifact; H1/H3 — relevant PR checks | Личный GitHub login; владелец одобряет необходимый upstream run. Сначала проверить фактическую доступность UI/download без выдачи write | Review14 дней/конец задачи; exact run SHA, no-secrets permissions, safe artifact download | Отозвать отдельно выданные grants/tokens, отменить собственные pending jobs; если приглашали collaborator — удалить его |
| TBD → Maven/Google SDK/Go modules/public release assets (dev) | H1/H2: скачать pinned зависимости и публичные baseline bytes | Публичный HTTPS, без product token; checksum/source pins из Git; владелец dependency pin — maintainer | На задачу; hash/version/provenance readback | Частных grants нет; удалить только собственный disposable cache по правилам хранения |
| TBD → отдельное проектное vault/evidence хранилище, **условно** | Только если H3 потребует минимальный фрагмент, который нельзя публиковать; не default | Личный vault account либо отдельная KDBX с **только** одобренными записями; продукт/адрес/item IDs пока не подтверждены. Владелец выдаёт доступ | Предложение7 дней или сдача, что раньше; проверить только разрешённую запись без экспорта | Удалить share/account; отдельно решить ротацию реально раскрытых общих секретов и удаление копий |

CI из fork может требовать owner approval; изменение workflow не запускать на
привилегированном runner и не давать fork-коду production secrets. Если артефакт
недоступен, владелец выгружает **проверенный безопасный artifact**, а не передаёт
свой token/session. Не создавать общий PAT. Повышение permissions workflow — отдельный review.

### Проверенные категории: не выдавать автоматически

| Ресурс | Решение для H1–H3 / причина | Что нужно при будущем изменении scope |
| --- | --- | --- |
| RU/NL1/NL2 production SSH, OWNER, SSH-agent | **Нет доступа**; задачи offline/build | Новая карточка, fresh prestate, конкретные команды, отдельный account/forced-command и независимые pins; обычный SSH shell сам по себе не read-only |
| Админ-панель / support / logs | **Нет**: персональные записи, управляющие действия; Support ID не даёт прав | Подтвердить реальную модель permissions; до этого owner-curated sanitized extract, не выдуманная viewer-role |
| Friends/Product/console DB, backups, authority/journals | **Нет**; production копии не fixtures | Только отдельное разрешение/минимальный export; нельзя заменять базы или сбрасывать floors/intents |
| Container registry / production images | **Нет**; source/public dependencies достаточны | Если появится private build dependency, отдельный repo-scoped pull credential с expiry, без push/admin |
| Hosting/provider console, DNS/registrar | **Нет**, не нужны ни для сборки, ни для офлайн-теста | Отдельная operational задача, фактические provider roles, владелец approve |
| Telemost OAuth / внешние API / payments | **Нет**; synthetic carrier/events | Отдельная service/test account, bounded scopes/quotas и nonproduction endpoint; не общий production token |
| APK keystore, update signing, authority private keys, MFA recovery | **Не передавать**; H2 выдаёт unsigned artifact | Подпись делает владелец по существующему runbook; admin права сотрудника не решают этот gate |
| Test/staging | Отдельный постоянный staging в этом handover не подтверждён | Disposable local fixtures/непривилегированные CI runners. Не называть production test/staging |

## H4 — условный доступ к диагностике

`AWG-TCP-RU-20261222` требует сопоставления двух сторон **конкретной** попытки,
но это не разрешение сотруднику на административный SSH. Рекомендованный маршрут:
владелец выполняет согласованные bounded production reads, российский тестер
явно согласует phone/network observation; сотрудник получает минимальный
обезличенный набор и работает с source/fixtures в своём fork. Raw tuples/device
IDs и captures остаются в закрытом inventory; профиль/ключи не передаются.

| Кому / ресурс и среда | Задача / операции | Аутентификация, custody и владелец | Срок / проверка | Отзыв |
| --- | --- | --- | --- | --- |
| TBD → public source/fork/CI (dev/test) | H4: analysis, regression, PR; CI только relevant patch | Та же личная GitHub-модель, что H1–H3; без upstream admin/production secrets | На назначенную задачу, review14 дней; clean fixture run и PR | Отозвать только реальные grants, public read неотзываем |
| TBD → обезличенные attempt receipts (private test evidence) | H4: client/server correlation, без browsing payload/ключей/полного журнала | Owner-curated export через подтверждённый private channel из раздела ниже; vault references пока не заданы | Предложение7 дней/конец анализа; проверить schema/redaction/attempt ID | Закрыть share, удалить разрешённые рабочие копии с подтверждением; originals сохраняет владелец |
| Владелец + согласившийся тестер → текущий node/device (production/field) | H4: один заранее согласованный bounded read/attempt на протокол, затем отдельная приёмка | Их существующие персональные средства доступа; сотруднику owner SSH-agent/root/phone account не выдаются | Только согласованное окно; готовность обеих точек до Connect, UTC/flow provenance и cleanup | Остановить собственные readers/captures, проверить отсутствие PIDs/units; не менять работающие services |

Если owner-run evidence недостаточно и нужен прямой доступ сотруднику, сначала
отдельное решение: точный node и read operation allowlist, личный public SSH key,
проверенные pins, ограниченная учётная запись/forced-command, закрытый журнал выдачи,
автоматическое истечение не позже конца окна. Обычный shell/root/tcpdump privilege
не является read-only ролью; не обещать готовый RBAC, которого нет. Владелец сначала
проверяет доступность разрешённых операций и отказ остальных, потом выдаёт grant.
Отзыв: account/key/forced-command grant и действующие sessions; проверка отказа.
Ротация общих секретов нужна лишь при реальной передаче. Сейчас никаких grants нет.

Production apply, APK подпись/установка, замена профилей, server configs и firewall
не входят в diagnostic grant и остаются отдельным owner decision после review.

## Защищённая передача

[Политика](../secrets-and-recovery.ru.md) описывает offline encrypted custody;
[Android signing](../android-vault-signing.ru.md) подтверждает существующий workflow
KeePassXC. Это **не подтверждение** настроенного совместного vault или его URL.
Для исходных H1–H3 полный signing/recovery vault не выдаётся: KeePassXC не предоставляет
отзыва уже скопированного master password/KDBX или серверных per-entry ACL.

Для текущих H1/H2/H3 **секреты вообще не нужны**. Если изменится scope:

1. Сначала владелец выбирает существующее подходящее проектное хранилище и подтверждает
   его правила; записывает реальные record IDs только в закрытом реестре.
2. При отсутствии совместного хранилища: отдельная проектная KDBX только с одобренными
   task-specific записями, не копия master vault; encrypted file через согласованный
   private канал, пароль и проверка получателя по независимому каналу (например,
   подтверждённый звонок). Ничего не отправлять в этот чат/Git/email body.
   Это вариант для согласования, сейчас ни файл с секретами, ни share не создаются.
3. Для сервисов предпочтительны личные accounts/scoped expiring tokens. Если сервис
   допускает лишь общий пароль, явно записать это и перечень получателей/потребителей:
   выданный пароль может быть скопирован; требуется ротация при offboarding.
4. Не менять текущие ключи/пароли/token сейчас: они могут обслуживать OWNER/CI/серверы.
   Не выводить `.env`, cookie, `printenv`, private keys, профили, базы или MFA codes.

## SSH, только при отдельном назначении

Сотрудник создаёт passphrase-protected ключ **на своей машине**, передаёт только `.pub`;
владелец сверяет public fingerprint по независимому каналу. Private key не покидает
машину сотрудника. Не копировать `~/.ssh`, не предоставлять OWNER agent, не включать
agent forwarding. Pins берутся из принятого owner inventory, а не доверяются первому
`ssh-keyscan`. `StrictHostKeyChecking=yes`; mismatch — STOP, без удаления known_hosts.
Публичный ключ сейчас не нужен и не запрашивается для предложенных offline задач.

## Завершение доступа

Владелец сверяет **фактически выданный** реестр, а не все категории таблицы:
GitHub collaborator/team/token/App grants, CI dispatch/self-hosted runner grants,
SSH authorized_keys/accounts/sessions, API tokens, vault shares и evidence links.
Отдельно аннулирует каждый применимый grant и проверяет отказ **без публикации секретов**.
Завершить собственные CI/jobs/SSH sessions; простое удаление SSH key не завершает
уже открытые sessions. Владелец сохраняет audit receipt, work/result и protected evidence.
Попросить удаление разрешённых временных копий с подтверждением, но не обещать
технически доказуемое исчезновение public clone или уже скачанного файла.
Общие пароли/секреты, которые действительно раскрывались, ротировать согласованно
с dependent services и rollback; удаление vault share не делает известный пароль
недействительным. В этой подготовке ничего не отзывается и не ротируется.
