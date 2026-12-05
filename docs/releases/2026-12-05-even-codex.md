# EVEN-CODEX-1 — personal Even G2 / Codex checkpoint, 5 December 2026

## Scope and prestate

Owner explicitly selected personal voice control through **Even AI → Settings →
Agent configuration → Custom agent**, with remote access. The selected executor
is Codex; neither choice was asked again. This is a workstation integration, not
a Family Connect product release or permission to resume HA-02/HA-03 operations.
The latest recorded fleet deployment/recovery result at entry was the existing
27 November MESH forward-reconciliation report; no fresh fleet health claim is made.
Git was clean on existing `main`/`origin/main`, entry commit `dee8f899`.

Canonical target: `/mnt/data/PycharmProjects/family_connect`; the home-directory
PyCharm path refers to the same checkout. No ambiguity and no neighbouring project.
Source lives separately in `integrations/even_codex`; installed runtime is a copy
under `~/.local/share/even-codex`, not mutable app code in the running checkout.
The persistent thread ID is created by app-server and kept only in the private
state file, not selected from the setup task or `resume --last`. `even-agent status`
shows the exact thread ID and project. Never attach a competing client to it.

Detected pre-existing Even Terminal0.10.5 runs `even-terminal.service`; its installed
routes do not implement the Custom Agent pair. It and its sessions remain untouched
(same process observed before/after). Codex0.174.0 supports stdio, Unix and WebSocket
transports; this bridge uses **stdio only**, no app-server network listener.
Existing ChatGPT Pro login is reused without copying/replacing credentials. The
custom picker catalog lists DeepSeek entries, while the existing Even launcher
pins OpenAI `gpt-6-astra`; that model is verified by real successful replies here.
The same scoped `on-request`/`workspace-write` policy is retained, including network
disabled in the workspace sandbox. The setup CLI's unrestricted profile is not
inherited by the service; global Codex configuration is not changed.

## Installed and tested on the laptop

- Initial adapter **1.0.0**, updated to **1.0.1** in the follow-up below;
  system Python3.14.4, no extra runtime dependencies; user unit
  `even-codex.service`, enabled/active. User login autostart, not boot/linger guarantee.
- Separate 256-bit bearer token, protected directories0700/files0600, both endpoints
  reject a wrong token with401. Loopback and configured LAN-address models requests
  return200; chat returns200/application-json/nonempty `choices[0].message.content`.
  `stream:true` still returns JSON; `openclaw`/`main` are protocol compatibility values.
- Real Codex remembers “синий маяк482” across two sequential questions and again
  after a normal systemd restart, with the **same saved thread**. Actual test text
  includes a space before482; retained exact output is in the private journal.
- A safe `sleep45; printf EVEN_LONG_OK` command actually starts; status remains
  available during it. Stop issues `turn/interrupt`, then terminal `interrupted`
  confirms the response. No task writes, network changes or product work requested.
- Real `item/tool/requestUserInput` is exercised in a bounded Plan-mode test using
  the same bridge/HTTP handler. Busy status exposes the numbered question, wrong ID
  is rejected, `ответ N: синий` unblocks it, and the final reply confirms the color.
  The following test restores Default mode; normal voice commands use that mode.
- Real `item/commandExecution/requestApproval` for **only** `printf EVEN_APPROVAL_OK`
  is shown with a unique number. Explicit HTTP `разрешаю N` responds with `accept`,
  not `acceptForSession`; actual command/output and terminal completion are observed.
- Actual safe-task process-loss test kills only this bridge's main process through
  systemd; the service restarts with the same thread, an **unknown** task outcome
  and no additional task/execution. No operation is automatically replayed. The
  sleep-only test is explicitly reconciled locally before new work is enabled.
- 28 focused Python tests cover auth/JSON, concurrent requests, durable idempotency,
  fallback window, active ownership/project refusal, pending answers, stale IDs,
  MCP form response, unsupported request types, stop races, redaction and loss state.
  `py_compile`, shell syntax and whitespace checks are also run.

Live raw events and full history remain private, outside Git. Tests of uncommon
request types are protocol simulations, **not** claims of live verification of
every MCP server, device-authentication flow or tool. Unknown requests stay named
pending waits; they are not silently approved or reported as endless computation.

Even provides no guaranteed request/conversation ID. Stable caller IDs, if present,
are deduplicated durably. Without them the adapter suppresses identical text for
180 seconds; this is a heuristic, not exactly-once delivery. It can suppress an
intentional repeat, and cannot distinguish a delayed retry outside the window.
No unsolicited notification delivery to glasses is implemented or claimed.

## Network: mobile-data transport verified, owner reports G2 acceptance

At this checkpoint the LAN URL is:

`http://192.168.129.37:18790/v1/chat/completions`

Laptop loopback/LAN-address self-tests pass. **Actual Android TCP request via ADB
over the shared Wi-Fi times out**, despite both devices having addresses on the
same subnet. UFW is active; its existing Even Terminal setup used another port and
older subnet. `sudo -n` requires authentication; firewall rules/kernel logs cannot
be inspected with current access. UFW versus Wi-Fi peer isolation is therefore
not conclusively distinguished. No broad firewall exception or router forwarding
was added. Owner may first apply this narrow rule locally, then repeat the test:

```sh
sudo ufw allow in on wlp0s20f3 proto tcp from 192.168.129.42 to 192.168.129.37 port 18790
```

If the Wi-Fi blocks peer access, use a trusted shared Wi-Fi or the private tailnet.
These are observed DHCP addresses, not fixed permanent addresses; update the
private config and exact firewall rule if either device changes address.

The owner then explicitly authorized operation of the USB-connected phone.
`adb reverse tcp:18790 tcp:18790` is installed; both authenticated HTTP routes
actually return200/application-json from physical Android through USB. The
temporary working phone URL is **`http://127.0.0.1:18790/v1/chat/completions`**.
Here localhost works only because of the explicit USB forwarding; unplugging
the phone removes this connectivity, and this is not remote acceptance.
Even Android2.5.0/build250 is already on its Custom agent edit screen, with the
agent name entered and URL/token fields empty. A normal ADB tap is explicitly
denied by MIUI `INJECT_EVENTS`. User authorization does not override the OS:
“USB debugging (Security settings)” must be granted by the owner. No accessibility,
root, shell-permission or other workaround bypasses that restriction here.
Owner reports that Xiaomi-account gating blocks that option and chooses manual
entry instead. Even's edit screen is restored; name and USB URL are supplied,
and the bearer token is displayed only in a local graphical terminal for copying.
The owner subsequently reports that it works after manual entry, then stops when
USB is unplugged. This is owner-reported USB success, consistent with the temporary
localhost forwarding; it is not internet acceptance or an independently observed
voice/display test. No MIUI account or input restriction is bypassed.

No usable pre-existing phone/laptop protected route was found. Installed official
Tailscale **1.106.4** static amd64 binaries, SHA256 checked against the official
HTTPS `.sha256`: `b2ed0c7b6109669d690ceef57e9112a0fc24f45c5cafacdc2ae999a91d1050f1`.
Private `even-codex-tailscale.service` uses userspace networking, no root/TUN or
host routing change. Initially it was active but **Logged out**. Enrollment must
be performed by the owner, not inferred from installed binaries.
On the owner's continuation request, the login link is opened in the local browser
without printing it to captured output, and Tailscale is opened on Android. A local
graphical terminal runs login followed by private Serve on successful enrollment.
The initial observed state was `NeedsLogin`; no phone identity, VPN permission
or account was chosen automatically. The owner subsequently confirmed login on
both devices. Fresh daemon status now verifies `Running`, self online, an online
Android peer and no health warnings. The assigned numeric tailnet address is read
from this daemon, not guessed; the exact full URL is supplied directly to the owner.

```sh
sh ~/.local/share/even-codex/tailscale-setup.sh login
sh ~/.local/share/even-codex/tailscale-setup.sh expose
```

The helper disables acceptance of DNS/routes and configures private TCP Serve
only after login, forwarding tailnet18790 to127.0.0.1:18790. No Funnel/public URL.
On Android, Tailscale was absent at entry. After explicit owner authorization to
operate the USB phone, official **1.106.4 universal APK** was downloaded, matched
to the official HTTPS checksum
`2e74591e1f7ddee4d1070ebe3b1cd7a5786dd882759d0d9a7ca25552147ca7e1`,
and `adb install -r` completed **Success**. The owner has now completed login and
connected the phone VPN. **That occupies Android's single VPN slot and may
disconnect Family Connect VPN.** This conflict was disclosed before connection.
Fresh Serve status confirms only TCP18790 forwarding to127.0.0.1:18790, with no
public Funnel. The existing Codex thread, model, approval policy and token remain
unchanged; no bridge restart or task execution is needed for this network change.

Physical-phone network qualification now passes:

- Android shell sends HTTP directly to the laptop's assigned tailnet IP, not its
  USB localhost mapping. Both routes reject a wrong token with401.
- Authenticated GET models and POST chat/status return200/application-json, with
  a nonempty chat message; Even's `openclaw`/`main` and `stream:true` are accepted.
- Phone prestate Wi-Fi on/mobile data on is checked. Wi-Fi is temporarily disabled;
  both authenticated routes still return200 through mobile data and Tailscale.
  The original Wi-Fi enabled state is restored in a `finally` block and verified.
- USB remains attached solely to drive the diagnostic shell; the HTTP destination
  is the tailnet IP, so ADB reverse is not the HTTP transport. This is a real mobile
  network test, not yet a physically unplugged Even/G2 voice-display test.

The private receipt is `~/.local/state/even-codex/remote-network-check.json`, outside
Git. The token is passed via shell stdin, not command arguments or source/logs.
The owner was instructed to replace only the existing Even Custom Agent URL with
the supplied tailnet URL, preserving name/token, and perform a cable-free G2 test.
The subsequent owner response is “все работает”, followed by a request for usage
instructions. This closes the user-reported end-to-end acceptance gate; it does
not convert the shell tests into an independently observed glasses display test.

## Handoff and rollback

Agent display name: **Codex — Family Connect**. Token: run `even-agent token`
in a local laptop terminal (never from a captured command/log). Project/session:
`even-agent status`. Normal start/status/restart/stop commands and removal are in
[the integration runbook](../../integrations/even_codex/README.md).

Tailscale mobile-data reachability is now verified. Replace only the full URL in
the existing Custom agent, save/select it, unplug USB and turn off phone Wi-Fi
while keeping mobile data and Tailscale connected. Then say
**“Hey Even, назови подключённый проект”**.
An acceptance acknowledgement may arrive before the result; then say **“покажи
результат”**. The owner now confirms this setup works. ADB HTTP testing is not a
glasses voice test; the physical-device acceptance is explicitly owner-reported.
No unsolicited notification delivery is implemented or claimed. The runbook now
includes a Russian task/permission quickstart. At acceptance runtime was1.0.0;
the follow-up below installs1.0.1 without product version changes. Direct LAN
reachability is still an optional unresolved path,
not a blocker for the verified Tailscale route.

## Follow-up: repeated busy replies, adapter1.0.1

The owner reported repeated “task12 running; new execution not started”. The
private journal proves that the identity question's turn actually completed after
304.78s, with first answer output only around303s. Intervening normal prompts were
refused by the single-worker policy, not queued, and are not replayed by this fix.
No pending approval or lost-process state explains that observed interval.

The selected model was missing from the global custom picker catalog. App-server
explicitly warned about fallback metadata and possible performance degradation.
The existing Codex cache contains matching model metadata (cache dated26September);
a private selected-model-only snapshot is now passed via scoped CLI configuration.
The warning disappears. This is a verified configuration defect, not proof that
it alone caused the original delay; no refreshed-cache or universal latency claim.
Global configuration/login, model choice, reasoning effort and approval/sandbox
policies remain unchanged. No competing app-server attaches to the saved thread.

Adapter1.0.1 also adds local identity responses, elapsed-time status with a stop
hint after60s, exact natural-language control aliases and explicit no-queue guidance.
It does not kill slow jobs automatically, broaden approval matching or turn
unaccepted utterances into deferred execution. The installer retains the optional
private model catalog on subsequent installs.

Validation:32 focused tests, including busy admission, control aliases, local
identity during pending permission, and scoped process policy/transport; Python
compile and documentation checks pass. After an idle-only service update, a safe
no-tools/no-files live probe finishes in4.62s with the expected response, and local
identity replies in0.01s without a new job. No model-metadata warning occurs in the
probe; saved thread and token persist. Private receipt: `metadata-fix-check.json`
in the existing state directory. No original refused owner task is submitted.

Rollback for this update: after confirming no active task, stop only
`even-codex.service`; restore `bridge.py` and `README.md` from the private
`~/.local/state/even-codex/rollback-1.0.0/` directory to the installed runtime,
restore that directory's `config.json` to `~/.config/even-codex/config.json`, then
start the service. Retain the state/thread/token; do not stop Tailscale or other
Codex/Family Connect services. No product installer, fleet deployment, public
catalog, invitation version or signing material changes in this follow-up.

Rollback: disable/stop only `even-codex.service` and the separate
`even-codex-tailscale.service`; remove their unit files/launcher as documented.
Retain private state and Codex history until deliberately discarded. If the owner
adds the narrow UFW rule, remove that exact rule with `sudo ufw delete allow ...`.
Do not delete or stop Even Terminal, existing Codex tasks or Family Connect services.
No signing key, product DB, backup, public installer or update catalog is touched;
installed/public/invitation product versions are unchanged.

Sources: [Even official guide](https://support.evenrealities.com/hc/en-us/articles/18505639031055-Custom-Agent-Setup-Guide),
[Codex app-server](https://developers.openai.com/codex/app-server),
[Codex auth](https://developers.openai.com/codex/auth),
[Tailscale userspace](https://tailscale.com/kb/1112/userspace-networking),
[Tailscale Serve](https://tailscale.com/kb/1242/tailscale-serve).
