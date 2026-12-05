# Even G2 → Codex (personal adapter 1.0.1)

Independent **Custom Agent** integration, not Even Terminal/Terminal Mode. The
existing Even Terminal 0.10.5 lacks `/v1/models` and `/v1/chat/completions`; leave
its process, paired connection and sessions untouched. This adapter uses only
Python 3 standard library and the installed Codex app-server's private **stdio**.
It does not expose app-server or install another model/API credential.

## Installation and boundaries

From the Family Connect checkout:

```sh
python3 integrations/even_codex/install.py --project "$PWD" --lan YOUR_PRIVATE_LAN_IP
systemctl --user status even-codex.service --no-pager
even-agent status
even-agent token
```

`even-agent token` prints the separate 256-bit bearer token **only in a terminal**.
Do not paste it in Codex, logs, Git, screenshots or URLs. Both HTTP routes require
it. `stream: true`, `model: openclaw`, and `x-openclaw-agent-id: main` do not select
another agent: responses always use ordinary JSON, never SSE. The full URL is
`http://LAPTOP_IP:18790/v1/chat/completions`; no redirects or trailing slash.

The installer stores code outside the checkout at `~/.local/share/even-codex`;
the only target repository is the resolved `--project` directory. No repo is
selected from an HTTP request. Config: `~/.config/even-codex/config.json`.
Private state/token/journal: `~/.local/state/even-codex` (0700; files 0600).
Full Codex history also stays in its normal local storage. Bridge logs redact
connection/auth tokens and secret-bearing JSON fields; do not treat arbitrary
tool output as safe to publish. Never ask the voice agent to print credentials.

Codex uses existing ChatGPT login, a verified available `gpt-6-astra` model,
`on-request` approvals and `workspace-write`, matching the pre-existing scoped
Even Codex launcher. Global Codex config/auth are not modified; this is **not**
the setup CLI's unrestricted permission profile. Do not copy the setup session
ID, use `resume --last`, disable approvals, or downgrade sandbox to make tests pass.
Project scoping is not read isolation: Codex can read files its normal sandbox
permits; only workspace writes are constrained. A bearer-token holder can issue
tasks and explicit approvals, so keep LAN HTTP on a trusted network only.

One lock owns one persistent thread. Its ID comes solely from `thread/start`,
then private state and `thread/resume`; ID/project/runtime are visible with
`even-agent status`. Do not concurrently open this dedicated thread in another
client. App-server is private to the service; existing Codex sessions are not resumed.

This installation scopes `model_catalog_json` to private metadata for the selected
model, taken from the existing Codex model cache. The global custom picker catalog
does not contain that model and caused fallback-metadata warnings. Global config,
login, selected model and reasoning effort remain unchanged. The installer accepts
`--model-catalog /absolute/private/catalog.json` and preserves this setting on
subsequent installs. Do not commit the private catalog or account cache.

## Быстрый старт: задачи через очки

После «Hey Even» говорите поручение обычным языком. Проект Family Connect уже
выбран; это отдельная постоянная сессия, не автоматически общий контекст всех
окон Codex. Формула поручения: **цель → ограничения → проверка результата**.

- Для анализа: «Найди причину ошибки подключения. Пока ничего не меняй».
- Для реализации: «Добавь понятное сообщение при потере сети. Меняй только
  связанный код, добавь и запусти подходящие тесты. Серверы не трогай».
- Для осторожной работы: «Сначала предложи план, без изменений файлов».
- Для продолжения после завершённого ответа: «Теперь реализуй предложенный план».

Дождитесь «Задача N принята», затем спрашивайте «статус» или «покажи результат».
Результат не приходит сам. Пока задача выполняется, новое обычное поручение
не ставится в очередь: дождитесь окончания или остановите текущую задачу.
Команды управления ниже произносите отдельно, без дополнительных просьб.
«Кто ты», «какая модель» и «на каком агенте ты сейчас работаешь» отвечают локально,
без нового обращения к модели. «Покажи мне статус» и «покажи мне результат» тоже
поддерживаются. Статус выполнения показывает прошедшее время; это не оценка
оставшегося времени. При долгом ожидании доступна остановка, а не скрытый перезапуск.

Для запроса разрешения используйте его номер, не номер задачи: «разрешаю 12»
или «отклоняю 12». Для вопроса: «ответ 12: только Android». Номер должен быть
распознан цифрами; если ответ отвергнут, проверьте актуальный запрос через «статус».
Простое «да» не заменяет адресное подтверждение. «Продолжай» не выдаёт разрешений.
Остановка не откатывает уже сделанные изменения. Не запускайте одновременно
конкурирующую работу с теми же файлами из другого окна Codex.

Действующие AGENTS.md разрешают commit/push завершённых изменений. Для задачи
только на ноутбуке явно добавляйте: «Не делай коммит и не отправляй в GitHub».
Песочница и запросы разрешений остаются действующими; голос не даёт безусловного
доступа к системе. Телефон должен иметь интернет и активный Tailscale, ноутбук —
быть включённым, не спать и выполнять пользовательские службы интеграции.

## Voice commands and lifecycle

- Ordinary task: durable receipt and immediate “Задача N принята. Выполняю…”.
  HTTP disconnect does not cancel work. One task at a time; no hidden task queue.
- `статус`, `покажи результат`: actual state/latest result, even while busy;
  also `покажи мне статус`, `статус задачи`, `что с задачей`, `покажи мне результат`,
  `результат задачи`. Running status includes elapsed time and a stop hint after60s.
- `кто ты`, `какая модель`, `какой агент`, `на каком агенте ты сейчас работаешь`:
  local runtime identity/status, without another model turn or approval grant.
- `продолжай`: new turn in the same thread, only after completion/interruption;
  not an approval and not an automatic replay of an uncertain action.
- `останови текущую задачу`: `turn/interrupt`; “прервано” only after the terminal
  event. Until then: “прерывание запрошено”. Finished work is not undone.
- `разрешаю 12`, `отклоняю 12`: only the currently pending numbered request,
  never a session-wide grant. Old/wrong IDs do nothing.
- `ответ 12: текст`: the numbered question. For multiple questions use
  `ответ 12: question_id=текст; other_id=текст`. MCP form elicitation takes JSON.
  Unsupported request types remain explicit waits naming the method, with local
  handling or stop required. Prompts are not silently accepted or timed out.

Approvals/answers/status/stop bypass the task worker. After process loss a task
without terminal evidence is **unknown**, never automatically retried. Restart
retains thread/history and blocks new work until local reconciliation:

```sh
systemctl --user stop even-codex.service
# Inspect private events.jsonl and Codex history; verify actual side effects first.
even-agent resolve-unknown --resolution 'Exact locally verified finding'
systemctl --user start even-codex.service
```

Even documents no conversation/request ID: it sends only the current message.
When supplied, `Idempotency-Key`, `X-Request-ID` or `request_id` are durably
deduplicated; reusing an ID with different text is refused. Otherwise identical
text within **180 seconds** is suppressed. This may suppress an intentional
repeat; change its wording or wait. Outside this window exactly-once delivery
cannot be guaranteed. No automatic notifications to glasses are claimed.

## LAN and remote access

USB-only diagnostic access (explicitly authorized by the owner):

```sh
adb reverse tcp:18790 tcp:18790
```

While that phone remains attached, `http://127.0.0.1:18790/v1/chat/completions`
on **the phone** is forwarded to the laptop. Both routes were verified from Android
through this mapping. This is a temporary USB exception to the usual “localhost
means phone” rule, **not** LAN/remote success. Remove with
`adb reverse --remove tcp:18790`. It does not change the phone's VPN slot.
If the connection works with USB but stops when unplugged, replace this temporary
localhost URL with the actual private tailnet URL after the enrollment below.
MIUI can separately deny UI input with `INJECT_EVENTS`; the owner must explicitly
enable “USB debugging (Security settings)” to permit ADB taps, or enter the fields
manually without that permission. Do not bypass it; this owner chose manual entry.

Bind only loopback and the configured LAN IP, not `0.0.0.0` or a public interface.
After changing Wi-Fi, update `listen` in private config and restart. Missing LAN
address is logged while loopback remains available. Check firewall and guest-Wi-Fi
isolation. If UFW blocks the port, the owner must run a narrow rule, for example
`sudo ufw allow in on wlp0s20f3 proto tcp from PHONE_IP to LAPTOP_IP port 18790`.
Do not open WAN/router ports. Remove that exact rule with `sudo ufw delete ...`.

Remote preparation uses official Tailscale static Linux binaries, a separate
**userspace** daemon (no sudo/TUN or existing host-route changes), and private
TCP Serve to loopback. Installation alone is not tailnet login or remote success.
The pinned official Linux amd64 archive/checksum is in the setup helper:

```sh
sh ~/.local/share/even-codex/tailscale-setup.sh download
sh ~/.local/share/even-codex/tailscale-setup.sh install
sh ~/.local/share/even-codex/tailscale-setup.sh login
sh ~/.local/share/even-codex/tailscale-setup.sh expose
```

Login in the browser as the owner; do not share the login link. Use the resulting
`100.x.x.x` in the full HTTP URL. Do not enable Funnel/public exposure. For a DNS
hostname Even requires HTTPS, so this setup uses the numeric tailnet address.
In Even's existing Custom agent, change only the URL to
`http://ACTUAL_TAILSCALE_IP:18790/v1/chat/completions`; keep the same name and token.
Never paste the placeholder: take the assigned numeric IP from `expose` after login.
On Android install Tailscale and sign into the same tailnet, then connect it.
**Android has one VPN slot**: this can disconnect Family Connect's VPN; switching
back can disconnect Tailscale. No simultaneous-VPN promise is made. Keep LAN for
the first test without changing the phone VPN. Alternative simultaneous access
requires separately designed/verified routing, not an unreviewed public relay.
For remote acceptance, disconnect USB, turn off phone Wi-Fi, leave mobile data and
Tailscale connected, save the new Even URL, then request the project name and result
through G2. Keep the laptop awake and its user services running. Laptop-local tests
do not establish this mobile-data/glasses path.

## Service, tests and removal

```sh
systemctl --user restart even-codex.service
systemctl --user stop even-codex.service
systemctl --user start even-codex.service
systemctl --user is-active even-codex.service
python3 -m pytest -q integrations/even_codex/test_bridge.py
```

Autostart is at user login; without linger it is not guaranteed after logout.
Linger is an optional owner command `sudo loginctl enable-linger "$USER"`.
Laptop must remain awake/online; sleep policy is not changed. Restart during
work attempts interruption; an unconfirmed outcome remains unknown.

Removal, preserving all private history and credentials for deliberate disposal:

```sh
systemctl --user disable --now even-codex.service even-codex-tailscale.service
rm -f ~/.config/systemd/user/even-codex.service ~/.config/systemd/user/even-codex-tailscale.service
rm -f ~/.local/bin/even-agent
systemctl --user daemon-reload
```

Remove the dedicated device from Tailscale if enrolled. Code/config/private state
are intentionally retained; delete those three **even-codex** directories only
after deciding to discard the connection token and local audit/history. Never
delete `.codex` or the separate **even-terminal** directories to remove this bridge.

## Sources and acceptance

- https://support.evenrealities.com/hc/en-us/articles/18505639031055-Custom-Agent-Setup-Guide
- https://developers.openai.com/codex/app-server
- https://developers.openai.com/codex/auth
- https://tailscale.com/kb/1112/userspace-networking
- https://tailscale.com/kb/1242/tailscale-serve

Generated schemas from installed Codex are authoritative for RPC payloads. Local
unit/protocol tests are not a real G2 voice test. Record live model/context,
restart/stop/wait outcomes and phone/remote blockers in the dated checkpoint.
Only a voice request from G2 and the displayed reply complete end-to-end acceptance.
