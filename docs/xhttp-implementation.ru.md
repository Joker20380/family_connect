# XHTTP/TLS: исследование и реализация5.3в

## HTTP/2 over TLS и HTTP/3 over QUIC: дополнение23.12.2026

Запрос назначенного сотрудника проекта: добавить в VPN протоколы HTTP/2 поверх TLS
и HTTP/3 поверх QUIC (ориентир — AdGuard VPN). Реализация использует тот же
закреплённый Xray `d2758a023cd7f4174a5a5fa4ff66e487d4342ba0`, без новой зависимости
и без изменения существующих профилей. Собственный протокол AdGuard не
воспроизводится и совместимость с его серверами не заявляется: общий принцип тот
же — туннель в обычном HTTP/2 или HTTP/3 потоке на порту443.

Статус: **SOURCE + LOCAL_LOOPBACK_PASS**. Серверы, каталог, APK и публикации не
менялись; на телефоне и в реальной сети не проверялось. В опубликованную beta129
эти изменения не входят.

| Тип профиля | Внешний транспорт | Режимы |
| --- | --- | --- |
| `vless-xhttp-tls-v1` (прежний, не изменён) | HTTP/2, TLS, TCP | `packet-up` |
| `vless-xhttp-h2-v1` | HTTP/2, TLS1.3, TCP | `stream-one`, `packet-up` |
| `vless-xhttp-h3-v1` | HTTP/3, QUIC, UDP | `stream-one`, `packet-up` |

Поля прежние семь: `type, server, port, id, server_name, path, mode`. `stream-one` —
один двунаправленный поток вместо отдельных POST на каждую порцию отправки.
ALPN, отпечаток TLS и параметры QUIC профилем не задаются: h2 всегда `h2` с
отпечатком chrome, h3 всегда `h3` без uTLS (у QUIC его нет). `allowInsecure`,
`alpn`, `quicParams`, `stream-up`, `auto` и неизвестные типы отклоняются.

Изменённый код:

- `clients/desktop/profile_config.py` — parser и Xray config для Linux.
- Android `TcpProfile.java` — те же типы и режимы; `pilot/android-tcp/tcp-android.go`
  рендерит config и для h3 открывает один защищённый (`VpnService.protect`)
  UDP-сокет. Он сохраняет интерфейсы пакетной отправки ядра для QUIC, но отклоняет
  любую датаграмму не на endpoint профиля. Сессия h3 не может открыть TCP, а
  сессии TCP-профилей — UDP. Сокет принадлежит сессии и закрывается при остановке.
- Смена сети: `fcTcpReconnect` закрывает и UDP-сокет h3, а не только TCP-соединения.
  Сокет привязан к прежней сети, и без этого QUIC слал бы в него до своего idle
  timeout. После закрытия та же сессия открывает новый защищённый сокет.
- `scripts/xhttp_gateway_config.py` — `direct_config`: Xray сам завершает TLS1.3,
  отдельные inbound для h2 (TCP) и h3 (UDP), можно на одном номере порта.
  Сертификат читается из прежних фиксированных путей; частные адреса назначения
  блокируются тем же правилом. Два `--profile` дают общий `edge.json`.
  Nginx-вариант остаётся только для прежнего `tls-v1`: у него нет QUIC.
- `scripts/activate_windows_tcp.py` на23.12 явно отказывал новым типам: подписанная
  Windows-активация версий1/2 их не выражает. С активацией версии3 (раздел ниже)
  оба типа выдаются и принимаются Windows-клиентом.
- `tests/test_android_public_release.py` — новый reviewed SHA256 для `TcpProfile.java`
  с пометкой source only.

Проверка23.12 (host-check на закреплённом Go1.26.1; серверный Xray собран из
закреплённой ревизии на Go1.27.5, SHA256
`ca139e7894224c94b0be2af765a774456f862b4264ed8f731969f9be08ad8700`):

- `python3 -m scripts.check_xhttp --xray …` и то же с `--client-binary` (настоящий
  Android Go-мост на хосте):5 вариантов ×5 сценариев, по1,277,952 байта в обе
  стороны; неверные TLS-имя, доверие, UUID и path отклонены во всех вариантах.
- Смена сети на том же стенде: host-драйвер по SIGUSR1 вызывает настоящий
  `fcTcpReconnect`; во всех5 вариантах закрыт минимум один внешний сокет и та же
  сессия передаёт данные с первой попытки. Проверка отказывает, если закрытых
  сокетов нет.
- `host-check/build.py`: `go test -race`,12 тестов, включая изоляцию UDP-сокета,
  замену сокета h3 при смене сети и рендер h2/h3.
- Python: `test_xhttp.py`, `test_xhttp_contract.py`, `test_windows_tcp_activation.py`
  и `test_android_public_release.py` —100 passed. Java `ControlXhttpProfileTest` +
  `TcpProfileTest`:11 passed (запуск javac/JUnit напрямую; Gradle-зависимости в
  этой среде недоступны, полный control suite и сборка APK не запускались).
  C# не запускался и не менялся.
- Разовый замер на loopback,96МБ, один поток (показывает только накладные расходы
  процессора, не скорость в сети): отправка `stream-one` h2 ≈2200Мбит/с и h3
  ≈985Мбит/с против ≈250Мбит/с у `packet-up`; приём1200–1700Мбит/с у всех.

Не сделано и требуется до включения пользователям: UDP/443 и TCP/443 на шлюзах и
их firewall, сертификат и DNS-имя, выдача профилей по устройствам через
fleet/access и отзыв, capability в подписанном каталоге (старые приложения новые
типы отклонят), сборка native ABI и проверка на телефоне (protect, Doze, реальная
смена Wi-Fi/мобильной сети), порядок в Auto, диагностические коды причин для QUIC
(сейчас отказ h3 виден только как таймаут), Windows activation version3, замеры в
реальной мобильной сети. HTTP/3 зависит от доступности UDP: при его блокировке
нужен откат на h2.

### Windows: активация версии3 (23.12.2026)

Запрос назначенного сотрудника проекта: довести Windows-клиент до HTTP/2 и HTTP/3.
Пункт «Windows activation version3» из списка выше закрыт на уровне исходников.

- `clients/windows/Core/TcpProfile.cs`: подписанная активация `version=3` несёт те же
  семь полей профиля. К полям версии2 добавлены `http` (`h2` или `h3`) и `xhttpMode`
  (`stream-one` или `packet-up`); `publicKey` и `shortId` пустые, как в версии2.
  Домен подписи, привязка к ключу устройства, срок импорта и защита от отката
  последовательности прежние. Версии1 и2 читаются и сериализуются байт в байт как
  раньше; `http` или `xhttpMode` в них отклоняются.
- Конфигурация движка совпадает с `clients/desktop/profile_config.py`: h2 — `alpn
  ["h2"]` и отпечаток chrome, h3 — только `alpn ["h3"]`. `alpn`, `allowInsecure`,
  `quicParams`, отпечаток и любые другие поля в подписанном профиле отклоняются как
  неизвестные. `sockopt.interface` указывает физический интерфейс и для TCP, и для
  UDP-сокета QUIC: в закреплённом Xray Windows-ветка `DialSystem` применяет
  `IP_UNICAST_IF` к обоим (сверено по исходникам ревизии `d2758a02`).
- `scripts/activate_windows_tcp.py` выдаёт версию3 для `vless-xhttp-h2-v1` и
  `vless-xhttp-h3-v1`. Прежний `vless-xhttp-tls-v1` остаётся версией2. Старые
  Windows-клиенты (до этой правки) версию3 отклоняют целиком, поэтому выдавать её
  можно только обновлённому клиенту.
- Фикстуры Python→C#: `tests/fixtures/windows-http2-v3.json` и
  `windows-http3-v3.json` (ключ только для тестов совместимости, тот же что у
  `windows-tcp-v1`).

### Windows: служба, окно и проверки (23.12.2026)

Статус Windows-части: **SOURCE + WINDOWS CI**, версия 0.2.17 не выпущена
([отчёт](releases/2026-12-23-windows-http-mesh.ru.md)).

- Служба: `activate-http` кладёт профиль версии 3 в отдельную ячейку пользователя
  (HTTP/2 и HTTP/3 хранятся раздельно), `connect-http2` и `connect-http3` запускают
  прежнюю сессию TCP с новым транспортом движка
  ([контракт](windows-tcp-session.ru.md#http2-и-http3)).
- Откат: подключение объявляется установленным только после пробы через туннель. Если
  попытка HTTP/3 закончилась, не дав рабочего туннеля, и сохранён профиль HTTP/2,
  служба переходит на него и сообщает `http3-fallback`; окно показывает «HTTP/3 не
  подключился в этой сети. Работаем через HTTP/2.» Порядок в Auto не менялся.
- Проверено на Windows CI: четыре сочетания (h2 и h3, `stream-one` и `packet-up`) через
  настоящий Wintun против локального XHTTP-сервера, по 6 запросов и 1 МиБ в обе
  стороны, с конфигурациями, которые строит код клиента; поведение службы с профилями
  HTTP, включая откат, на тестовом пути данных пилота. Те же конфигурации проходят
  пару настоящих Xray в `xhttp.yml` на Linux.
- Не проверено: рабочий шлюз (его серверной части нет), сеть, которая отбрасывает
  QUIC, цепочка от импорта профиля до запроса через XHTTP внутри службы.

**Приоритет25.09 уточнён:** [Restricted Android→Telemost VP8→Linux EU](PLAN.md)
без обязательного Windows Home Gateway/IP-over-RNS. Reticulum control/recovery
сохраняется. [Решение в существующем дизайне](reticulum/HOME_GATEWAY_DESIGN.md).
Добавлены WEBRTC-EU-1–6/5N; сначала binary/auth, затем TCP+DNS/full-device.
Текущий scope — документация/preparation; существующие AWG/TCP/XHTTP не заменяются.

## WebRTC underlay: дополнение25.09

Добавлен отдельный кандидат достижимости: Reticulum frames через WebRTC
видеосервиса, с изолированными WB/Telemost/VK providers. Первый PoC-кандидат —
WB/VP8; доступность на целевой SIM не подтверждена. Это дополнение, не замена
существующего XHTTP/direct пути. [План](PLAN.md) · [Дизайн](reticulum/HOME_GATEWAY_DESIGN.md).
Текущая работа ограничена документацией/preparation; API/live/device tests не запускались.

## Уточнение стратегии25.09 — Home Gateway

Главная цель — защищённое соединение телефон↔домашний Windows при активных
мобильных белых списках. Reticulum отвечает за control/discovery/negotiation;
data plane выбирается отдельно. [Актуальный план](PLAN.md) ·
[Дизайн](reticulum/HOME_GATEWAY_DESIGN.md). Сначала проверить достижимость control
и data ingress, затем relay-assisted session; прямой путь — оптимизация.
XHTTP/TLS — существующий кандидат, не доказанный обход ограничений и не готовый
reverse tunnel до домашнего ПК. Этот приоритет не означает автоматическое
возобновление всех прежних задач5.3в или закрытие их acceptance.

24.09.2026. Запрос пользователя: обязательная поддержка сетей с белыми списками,
ориентир Shuka. Первый регион испытаний — Краснодар; оператор пока неизвестен.
Телефон/абонентские данные в репозитории не хранятся. Это обзор найденных первичных
источников и реализация выбранного кандидата, не исчерпывающая спецификация Shuka.

## Что известно из источников

| Источник | Подтверждённое содержание | Что из него не следует |
| --- | --- | --- |
| [Shuka, сообщения об «Атлантиде»](https://t.me/s/ShukaVPN?before=34) | Заявлен режим для ограниченной мобильной сети; исторически отмечались нестабильность, обновления подписки и применение только при отказе обычных локаций | Точный протокол, текущие адреса, доступность в Краснодаре и гарантированное восстановление не установлены |
| [Разработчик Xray: XHTTP](https://github.com/XTLS/Xray-core/discussions/4113) | HTTP-транспорт с пакетной/потоковой отправкой, TLS/REALITY, HTTP2/3 и вариантами работы через промежуточные HTTP-узлы | Наличие XHTTP не подтверждает доступность конкретного CDN у оператора |
| [Официальный пример XHTTP + Nginx](https://github.com/XTLS/Xray-examples/blob/main/VLESS-TLS-SplitHTTP-CaddyNginx/nginx.conf) | Reverse proxy к локальному HTTP origin | Пример не является нашим готовым production deployment |
| [REALITY](https://xtls.github.io/en/config/transports/reality.html) | TLS-подобная защита совместима в том числе с RAW и XHTTP | Подмена внешнего вида не меняет маршрутизацию к IP |
| [Cloudflare gRPC](https://developers.cloudflare.com/network/grpc-connections/) | Требуются включённая поддержка, TLS/HTTP2/ALPN и корректные параметры; есть ограничения продуктов | Это не рекомендация выбранного CDN и не доказательство работы в российских белых списках |
| [Tor: transports](https://support.torproject.org/tor-browser/circumvention/unblocking-tor/) | meek использует облачное/CDN направление, Snowflake — волонтёрские прокси, WebTunnel выглядит как HTTPS | Эти варианты не включаются автоматически в наш Xray runtime и требуют самостоятельной интеграции |

Первоначальная попытка открыть Telegram без параметра не удалась. Затем указанная
выше историческая страница прочитана; сообщения с обновлениями сентября2025 нельзя
выдавать за измерения сентября2026. «Белые списки» — продуктовый режим, а не название
единственного протокола. Протокол Shuka остаётся неизвестным.

## Решение для Family Connect

Первый реализуемый кандидат — VLESS/XHTTP/TLS, packet-up, HTTP2 поверх TCP.
Это наше инженерное решение: переиспользуем закреплённый Xray, существующий TCP
TUN/owner/routing и не добавляем зависимость от UDP на первом участке. Закрепление:
`d2758a023cd7f4174a5a5fa4ff66e487d4342ba0` (v26.3.27); сверены
[реальный dialer](https://github.com/XTLS/Xray-core/blob/d2758a023cd7f4174a5a5fa4ff66e487d4342ba0/transport/internet/splithttp/dialer.go)
и [TLS-конфигурация](https://github.com/XTLS/Xray-core/blob/d2758a023cd7f4174a5a5fa4ff66e487d4342ba0/infra/conf/transport_internet.go),
а не только документация latest. XHTTP выполняет TCP dial через DialSystem;
Android продолжает ограничивать endpoint и привязывать соединения к своей сессии.

Схема для проверки: клиент → доступный TLS ingress (свой reverse proxy либо CDN)
→ origin Xray → интернет. При необходимости отдельного egress потребуется ещё
настроить защищённый участок ingress→egress: текущий renderer выпускает direct-egress
origin, каскад и fleet provisioning не объявляются готовыми.

Сравнение вариантов — проектные выводы:

- Достижимый IP + прежний REALITY: меньше изменений, но сначала нужен этот IP.
- XHTTP/TLS + HTTP proxy/CDN: выбран для первого стенда; необходимы совместимость
  потоковых ответов, отключение cache/buffering, допустимые лимиты и доступность ingress.
- WebSocket/gRPC — альтернативы для последующего сравнения. Не добавлять все сразу
  без измеримого преимущества; streaming ограничения посредника проверяются отдельно.
- HTTP3/QUIC — не первая реализация: UDP может быть недоступен. Возможности протокола
  и поддержка конкретного CDN не равны доступности сети.
- meek/Snowflake/WebTunnel — отдельные кандидаты, особенно для recovery; потребуется
  собственная оценка client runtime, доставки bootstrap и стоимости эксплуатации.

Если TLS завершается у CDN, CDN входит в доверенную инфраструктуру: он видит
VLESS credential, адреса назначений и данные, не защищённые внутренним TLS приложения.
Нельзя обещать end-to-end шифрование произвольного payload до origin при такой схеме.
Signed/encrypted control envelopes остаются отдельной защитой. Для недоверенного
посредника нужна дополнительная сквозная защита; она в этой итерации не реализована.

Домен может быть в .ru, .com, .net и т.д.; зона не даёт автоматического попадания в
белый список. Нужны управление DNS, проверяемый сертификат и совместимое размещение.
Пользователь предоставил существующий домен, его NS обслуживает Timeweb. DNS
не менялся. Для входа планируется отдельный поддомен; основная A-запись относится
к хосту вне разрешённого контура и не используется для развёртывания.
Новый CDN/сервер пока не выбран.

## Реализованный контракт и карта кода

JSON-профиль `vless-xhttp-tls-v1`: ровно `type, server, port, id, server_name, path, mode`.
`server` — канонический IPv4 (исключены loopback/нулевая/мультикастовая области),
`server_name` — DNS-имя для TLS и Host, `id` — ненулевой канонический UUID.
`path` — один сегмент16–128 символов из `[A-Za-z0-9_-]` с `/` по краям;
`mode` строго `packet-up`. Для реального профиля path создаётся случайно; это
не замена аутентификации UUID. Запрещены extra, downloadSettings, произвольные
headers/outbounds и ослабление проверки TLS. Ни browser dialer, ни H3 не включены.

| Код | Реализованная роль |
| --- | --- |
| `clients/desktop/profile_config.py` | Parser и Xray config; Linux helper/backend используют его при ручном импорте TCP-профиля. Mark/маршруты прежние |
| Android `TcpProfile.java`, `pilot/android-tcp/tcp-android.go` | Java/Go parser, регистрация splithttp и TLS renderer; прежние endpoint restriction, owner, protect, close barrier |
| `clients/windows/Core/TcpProfile.cs` | Подписанная активация version2 с XhttpPath; прежний TCP session host получает TLS/XHTTP config |
| `scripts/activate_windows_tcp.py` | Offline issuer version2; version1 REALITY не меняет подписанные bytes |
| `scripts/xhttp_gateway_config.py` | Генератор origin+Nginx в новом приватном каталоге; plaintext listener только127.0.0.1; private/reserved destinations блокируются routing rule |
| `scripts/check_xhttp.py` | Реальные loopback клиент/сервер, локальный сертификат, двусторонние данные и отрицательные сценарии |
| `pilot/android-tcp/host-check/` | Компиляция настоящего bridge Go-кода; host stub только для Android protect callback |
| `.github/workflows/xhttp.yml` | Автоматическое повторение сетевых проверок с pinned Xray; новый workflow сам по себе не результат CI |

Managed transport schema2 по-прежнему не принимает XHTTP под названием vless-reality.
Friends signed catalog также явно оставлен на прежних типах. Это предотвращает
выдачу нового профиля старым установленным приложениям. Python, Java и C# проверки
этой границы сохраняются. Старый Windows клиент отвергает activation version2;
старые REALITY grants остаются version1 и сериализуются без дополнительного поля.

## Воспроизведение и эксплуатационные границы

```sh
python3 -m scripts.xhttp_gateway_config --profile /private/profile.json --output /private/new-origin
python3 -m scripts.check_xhttp --xray /path/to/pinned/xray
python3 pilot/android-tcp/host-check/build.py --core /path/to/pinned/checkout --output /private/new-host-build
python3 -m scripts.check_xhttp --xray /path/to/pinned/xray --client-binary /private/new-host-build/android-host-driver
```

Renderer не создаёт TLS-сертификаты, не регистрирует клиентов в API, не развёртывает
службу и не выдаёт один credential всем абонентам. Он задаёт одного тестового клиента;
полноценная выдача/отзыв по пользователям должна идти через fleet/access.
Nginx snippet рассчитан на версию с `http2 on`; необходимо выполнить `nginx -t` на
выбранном образе и добавить supervision, firewall, limits и управление сертификатами
перед rollout. Его прохождение в этой итерации не заявляется. Внешний CDN также
должен проверять сертификат origin, сохранять Host/path и не кешировать transport.

Lab сознательно заменяет public endpoint на loopback, разрешает свой echo destination
и использует временный CA только через environment дочернего процесса. В профиль
никогда не добавляется allowInsecure. Host driver не проверяет реальный Android
VpnService.protect/JNI/TUN. Windows checks на Linux не подтверждают DPAPI/службу ОС.

Не закрыты: Friends UI/новый подписанный каталог и capability выдачи, fleet leases/
revoke/метрики ingress, публичный TLS/CDN стенд, native Android ABI build/device,
Windows native CI и TUN, полноценный Linux TUN, реальная мобильная сеть Краснодара,
блокировка входа и доставка замены без основного API. Режим нельзя объявлять готовым
«обходом белых списков» по одному локальному тесту.

## Кандидат CDN после проверки DNS

Timeweb DNS не означает наличие аккаунта или подключённого Timeweb Cloud CDN.
Изучены [настройка origin/домена](https://timeweb.cloud/docs/cdn/settings/origin-and-domains)
и [кеширование](https://timeweb.cloud/docs/cdn/settings/cache): сервис предусматривает
CNAME собственного домена и HTTPS к origin, а заголовки источника влияют на cache.
Это делает его кандидатом для стенда, но открытые страницы не подтверждают нужные
нам POST/streaming ограничения или прохождение российских белых списков. Покупка
не выполнена; CNAME target нельзя выдумать до создания/получения ресурса провайдера.
Перед выбором сравнить доступность и ограничения минимум с независимым ingress.
