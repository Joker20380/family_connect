# Мессенджер, объявления и диагностика

[Общая карта](README.ru.md).

## Ядро мессенджера

Корень: [messenger](../../messenger/). Чтение начать с `chat.py` и `server.py`, затем
выбрать слой ниже. Старые этапы в README этого каталога не являются текущим статусом UI.

| Файлы | Назначение | Граница |
| --- | --- | --- |
| chat.py, codec.py | Состояние чата и wire-представление | Лимиты/типы/подписи; не произвольные команды из сообщения |
| store.py, local.py | Локальные данные и операции | Сохранение/identity, не «транспорт доставил — значит записано» |
| delivery.py, sync.py | Доставка, повторы и синхронизация | Отдельные прикладные подтверждения/идемпотентность |
| mailbox.py | Почтовый ящик служебного обмена сообщениями | Отличать от managed configuration journal |
| relay.py, server.py | Закрытый relay и daemon entry point | Operator config/volume/identity, ограничения ресурсов |
| membership.py, admission.py | Участники и допуск | Закрытый relay не означает открытый доступ любому peer |
| service_events.py | Сервисные события | Не содержимое пользовательского трафика в диагностике |
| subscription_view.py | Проверка персонального ответа, snapshot/event pairing, проекция подписки | Не источник прав; encrypted store, ревизии, durable read/notified; snapshot без события не подтверждает платёж |

Friends допуск расположен отдельно: `control/friends/chat.py`, `chat_sync.py` и
`deploy/friends/chat-sync.py`. Его изменение требует проверки membership/revoke,
а не только UI отправки. Runbooks: [Reticulum messenger](../reticulum-messenger.ru.md),
[ядро](../../messenger/README.ru.md), [приёмка уведомлений](../testing/messenger-notices.ru.md).

## Android integration

`ChatActivity` отвечает за экран, `ChatThreadView`/`ChatVoiceView`/`ChatAudio` — представление
и голос, `ChatDeliveryService`/`ChatRestartReceiver` — фон и restart,
`ChatNotifications` — уведомления. `ChatKeyVault`, `ChatStoreCipher`, `ChatLocalAndroid`,
`ChatNetworkAndroid`, `ChatRuntime` связывают ключи/локальное состояние с Python.
Bridge-файлы: `fc_chat_store.py`, `fc_chat_transport.py`, `fc_rns_transport.py` в
`clients/android/app/src/main/python/`. Не переносить тяжёлую сеть в UI thread.
С ANDROID-MESSENGER-CORE2-20261225 первые два работают на втором ядре `messenger/v2`: учётная запись первого ядра
переносится при первом открытии, почтовое соединение остаётся между обменами и уступает сеанс управляющему каналу.
Состав Python в приложении задаёт `clients/android/chat-python.gradle`; LXMF и первое ядро несёт только приёмочное
приложение `clients/android/chat-runtime`.
[Отчёт](../releases/2026-12-25-android-messenger-core.ru.md).
С ANDROID-MESSENGER-SCREEN-20261225 экран не опрашивает хранилище: ядро вызывает `ChatStoreListener`, а
`ChatRuntime.storeChanged` обновляет экран; всё, что экран показывает, приходит одним запросом `view`. Окно
длинной переписки ведёт `ChatWindow`, файлы читает и подписывает `ChatFiles`.
[Отчёт](../releases/2026-12-25-android-messenger-screen.ru.md).
С ANDROID-MESSENGER-VOICE-20261225 приложение записывает и воспроизводит Codec2 700C и 1200. Какие режимы
приложение называет собеседникам и в каком режиме записывать для данного собеседника, решает `VoiceCompatibility`;
номера режимов для библиотеки переводит `clients/android/audio/native/radio.c`; список выбора в настройках рисует
`RadioSettings`. [Отчёт](../releases/2026-12-25-android-messenger-voice.ru.md).

Тесты: `messenger/tests`, Android `Chat*Test`, instrumented UI/voice/notification tests.
Пилот подтверждал текст/правки/голос и уведомления с выключенным экраном. Долгий Doze,
OEM/restart и точные задержки требуют отдельных проверок; desktop parity не подтверждён.

## Сервисные объявления и измерения

`SubscriptionUi`/`SubscriptionPresentation` показывают персональный статус.
`SubscriptionRequest`/`SubscriptionRefreshGate` и `ChatRuntime` обновляют его только
при открытии экрана или Refresh через существующий HTTPS/identity vault/WORKER.
После проверки `fc_chat_store.py` сохраняет проекцию; штатная доставка вызывается
после durable save и при открытии приложения. Только фактический фокус отмечает
прочтение. Запуск приложения не получает новые события подписки в фоне.
Тесты: `test_subscription_http.py`, `test_subscription_package.py`,
`test_subscription_android_delivery.py`, Android `Subscription*Test`.


- `control/friends/notices.py`, `scripts/service_notices.py`, `publish_service_notice.py`:
  операторские/авторизованные объявления. Публикация является внешним действием,
  запускать только в рамках конкретного задания.
- `deploy/server-load/monitor.py`, `publish.py`, `install.py`: сбор/публикация метрик
  нагрузки. Это не доказательство числа уникальных людей: устройства, peers и люди
  различаются. Проверки — `tests/test_server_load_monitor.py` и клиентские load tests.
- `telemetry/events.py`: контракт ограниченных кодов ошибок, не готовый централизованный
  сборщик событий. Не приписывать ему существующую аналитическую платформу.

Сообщения/вложения, invitation tokens, личные конфигурации и private keys не включать
в отчёты об ошибках. Для диагностики различать отказ авторизации, потерю carrier,
задержку записи и отсутствие ACK; один status «не работает» скрывает разные слои.

Внешняя зависимость membership — синхронное время RU/NL.
`deploy/time/family-connect.sources` содержит дополнительный NTS-источник;
[приёмка новых серверов и диагностика](../server-time-and-chat-sync.ru.md).
Приёмник сохраняет fail-closed TTL, runtime код не изменён.

Восстановление mailbox identity/spool проверяет `scripts/vault_restore_probe.py`:
реальные preflight/start/stop в network-none контейнере, без публичного announce.
[Runbook](../vault-restore-rehearsal.ru.md); client-to-client recovery ещё не принят.
