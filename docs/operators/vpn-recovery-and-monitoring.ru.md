# Самовосстановление AWG/TCP, мониторинг VPN и выдача настроек

Пункты С2, С5 и С3 из [ТЗ](../vpn-reliability-spec-2026-12-22.ru.md). Самовосстановление
**установлено на NL1 и NL2** 24 декабря. Мониторинг, сообщения на телефон и новая выдача настроек
на серверы не ставились.

## 1. Самовосстановление (только NL1 и NL2)

**На сервер RU не ставить:** по решению владельца от 24 декабря AWG и TCP там остаются выключенными.
Скрипт и сам откажется там работать (`excluded-node`).

Когда контрольная служба падает, она останавливает AWG и TCP, а systemd сам их обратно не
поднимает. Скрипт раз в 10 секунд смотрит на три службы и при сбое запускает их вместе одной
командой. Порядок запуска прежний: сначала контрольная служба применяет решения о доступе, потом
стартуют AWG и TCP. Таймауты, права и настройки служб скрипт не меняет.

- Не больше 3 попыток за 10 минут, затем сообщение на телефон (если настроен раздел 3).
- Не вмешивается, если служба замаскирована, контрольную службу остановили командой
  `systemctl stop`, либо у AWG и TCP нет `After=` и `BindsTo=` на контрольную службу.
- Метку сбоя (`application-failed`) снимает только штатная команда `awg-gateway.py paid-recover`.

Сначала проверка без изменений. Нужен ответ `healthy`, при `unsafe-order`, `not-managed` или
`excluded-node` не ставить:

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

## 4. Выдача настроек (сервер настроек)

Сервер настроек запоминает выданный адрес. Известное устройство получает настройки сразу, даже если
VPN-сервер не отвечает, а регистрация подтверждается в фоне, не чаще раза в 10 минут. Через сутки без
подтверждения сначала снова спрашивается VPN-сервер. Доступ, оплата и отзыв проверяются при каждом
запросе, как раньше.

| | Сейчас | После установки |
| --- | --- | --- |
| Повторный запрос того же устройства | 1,5–2 с | сразу |
| VPN-сервер не отвечает, устройство известно | отказ 503 | настройки выдаются |
| Устаревшая подпись запроса | 403, как при отзыве доступа | 400 `stale-proof` |
| Слишком много незавершённых запросов | 403 | 429 `busy` |
| Причина сбоя | нигде не видна | в журнале службы: этап, код и время, без данных устройства |

**Собирать архив целиком из main нельзя.** На сервере работает обработчик с защитой резервных копий и
плавной остановкой, в main их нет. Сборщик берёт работающий архив, меняет в нём только
`friends_http.py` и `control/friends/access.py`, добавляет `control/friends/issued_configuration.py`
и отказывается, если на сервере другая версия.

**1. Узнать путь к работающему архиву** (`.pyz` в строке запуска) и скопировать этот файл на машину с
репозиторием:

```bash
systemctl show family-connect-friends-http-candidate.service -p ExecStart -p NRestarts
sha256sum /путь/из/ExecStart/friends-http.pyz
```

**2. Собрать новый архив и прогнать тесты** на машине с репозиторием:

```bash
python -m scripts.package_configuration_reply_overlay --baseline running.pyz --expected-sha256 СУММА --output friends-http.pyz > receipt.json
python -m pytest -q tests/test_configuration_reply_overlay.py tests/test_issued_configuration.py
```

**3. Положить архив на сервер в новую папку** с тем же владельцем и правами, что у работающего.
Старый архив не трогать. Сверить сумму с `candidate_sha256` из `receipt.json` и проверить запуск, эта
команда ничего не меняет:

```bash
/opt/apps/family_connect/friends-access/venv/bin/python -I /новая/папка/friends-http.pyz --help
```

**4. Переключить службу.** Добавить один файл настроек службы. По алфавиту он должен идти последним,
порядок видно в `systemctl cat`:

```ini
[Service]
ExecStart=
ExecStart=нынешняя строка запуска, в которой изменён только путь к архиву
StandardError=journal
```

```bash
systemctl daemon-reload
systemctl restart family-connect-friends-http-candidate.service
```

Делать это между плановыми выпусками ключей: прошлые установки во время выпуска останавливались с
`MATERIAL_WRITER_ACTIVE`. Служба сама завершит принятые запросы и начатые подтверждения. Обычно это
секунды, при зависшем VPN-сервере до полуминуты. Действующие VPN-подключения перезапуск не рвёт.

**5. Проверить:**

```bash
systemctl show family-connect-friends-http-candidate.service -p ExecStart -p NRestarts   # новый путь, 0
curl -s -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:18086/friends/configuration/nl   # 400
journalctl -u family-connect-friends-http-candidate.service -g 'configuration stage=' -n 20
```

Затем дважды подряд обновить настройки на тестовом устройстве: второй ответ приходит заметно быстрее,
адрес тот же. Коды в журнале: `REGISTRATION_TIMEOUT` и `SSH_UNAVAILABLE` означают, что VPN-сервер не
ответил, `REGISTRATION_FAILED` означает его отказ.

**Возврат:** удалить только свой файл настроек службы, затем `daemon-reload` и `restart`. Снова
заработает прежний архив. Базы не восстанавливать и отметки в `pending` не удалять. Файл
`issued-configurations.sqlite` хранит только выданные адреса, прежняя версия его не читает.
