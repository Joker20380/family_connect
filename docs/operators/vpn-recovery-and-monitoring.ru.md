# Самовосстановление AWG/TCP и мониторинг VPN

Пункты С2 и С5 из [ТЗ](../vpn-reliability-spec-2026-12-22.ru.md). Код готов и проверен локально,
**на серверы ничего не ставилось**. Порядок ниже выполняет владелец.

## 1. Самовосстановление (на каждом VPN-сервере)

Когда контрольная служба падает, она останавливает AWG и TCP, а systemd сам их обратно не
поднимает. Скрипт раз в 10 секунд смотрит на три службы и при сбое запускает их вместе одной
командой. Порядок запуска прежний: сначала контрольная служба применяет решения о доступе, потом
стартуют AWG и TCP. Таймауты, права и настройки служб скрипт не меняет.

- Не больше 3 попыток за 10 минут, затем сообщение на телефон (если настроен раздел 3).
- Не вмешивается, если служба замаскирована, контрольную службу остановили командой
  `systemctl stop`, либо у AWG и TCP нет `After=` и `BindsTo=` на контрольную службу.
- Метку сбоя (`application-failed`) снимает только штатная команда `awg-gateway.py paid-recover`.

Сначала проверка без изменений. Нужен ответ `healthy`, при `unsafe-order` или `not-managed` не ставить:

```bash
python3 -I transport-recovery.py --check
```

Установка файлов из `deploy/friends/recovery/`:

```bash
install -d -m 755 /opt/apps/family_connect/recovery
install -m 755 transport-recovery.py /opt/apps/family_connect/recovery/
install -m 644 family-connect-transport-recovery.service family-connect-transport-recovery.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now family-connect-transport-recovery.timer
journalctl -u family-connect-transport-recovery -n 20
```

**Перед любыми работами на сервере** поставить паузу, иначе скрипт поднимет остановленные AWG и TCP:

```bash
touch /run/family-connect-transport-recovery.hold   # пауза; после перезагрузки исчезает сама
rm /run/family-connect-transport-recovery.hold      # снять паузу
```

Возврат: `systemctl disable --now family-connect-transport-recovery.timer`. Другие службы не затрагиваются.

## 2. Мониторинг (на одной машине, не на VPN-сервере)

Раз в 5 минут для каждого сервера: выдача настроек тестовому устройству с проверкой подписи, затем
настоящий трафик через TCP и AWG (верный выход и больше 64 КБ данных). Отдельно сроки сертификата,
каталогов обновлений и OWNER. Сеть самой машины не меняется: AWG работает в отдельном сетевом
пространстве. Сообщение приходит после двух неудач подряд и ещё одно после восстановления.

Нужны: `curl`, `iproute2`, `/dev/net/tun`, три программы (`xray`, `amneziawg-go`, `awg`) из текущих
сборок, копия репозитория и окружение Python с `httpx`, `cryptography`, `rns`.

1. Создать отдельное тестовое устройство и активировать его обычным приглашением. Его папку с ключами
   указать в `identity`, права 0700.
2. Скопировать `deploy/friends/monitoring/vpn-monitor.example.json` в
   `/etc/family-connect/vpn-monitor.json` и проверить пути.
3. В `deadlines` указать текущий срок OWNER и обновлять его при каждом продлении: удалённо этот срок
   прочитать нельзя.
4. MESH и состояние служб подключаются готовой командой: код выхода 0 означает «работает».

```json
"commands": {"mesh:nl-amsterdam-1": ["/путь/к/проверке", "nl-amsterdam-1"]}
```

Пока команда для MESH не указана, мониторинг его **не проверяет**.

```bash
install -m 644 family-connect-vpn-monitor.service family-connect-vpn-monitor.timer /etc/systemd/system/
systemctl daemon-reload
systemctl start family-connect-vpn-monitor.service     # один прогон вручную
/opt/apps/family_connect/monitoring/venv/bin/python vpn-monitor.py --show
systemctl enable --now family-connect-vpn-monitor.timer
```

## 3. Сообщения на телефон

Скопировать `alerts.example.json` в `/etc/family-connect/alerts.json`, оставить один или оба канала:

- **Telegram:** бот от @BotFather, его `token` и `chat_id` получателя.
- **ntfy:** приложение ntfy и длинное случайное имя темы. Кто знает имя, тот может читать сообщения.

```bash
chmod 600 /etc/family-connect/alerts.json
echo '{"title": "Проверка", "text": "Уведомления работают"}' | python3 -I notify.py && echo отправлено
```

Для самовосстановления те же `notify.py` и `alerts.json` нужны на VPN-серверах:
`/opt/apps/family_connect/monitoring/notify.py`. Файл с секретами в репозиторий не добавлять.
