# Окружение и порядок работы

**23 декабря — текущий GitHub workflow:** владелец выбрал прямой write в основном
репозитории, без обязательного PR/одобрения. [Windows: вход, clone и push](../releases/2026-12-23-github-write-access.md).
Write-приглашение отправлено, ожидается принятие. Примеры fork/PR ниже относятся к
исходному предложению H1–H4 и не обязательны для выбранного сотрудника.

## Что проверено, а что ещё нет

22 декабря в этой сессии проверены Git/base/remote, наличие исходников команд,
GitHub ownership/visibility, публичные artifact HEAD и документация. Здесь **не**
выполнены fresh dependency install, JVM/Go/native/APK builds, emulator/phone onboarding.
В PATH текущей сессии есть Python3.14.4/pytest9.0.2, нет java/gradle/go; это не
проектный lockfile env и не подходящая замена. Старый owner cache не передаётся.
Команды ниже взяты из tracked runner/workflow и адаптированы к новому clone;
полный clean-machine прогон сотрудником остаётся приёмкой H1/H2, не объявлен PASS.

## Development: чистый checkout, без production credentials

Linux reference для build — Ubuntu24.04 (совместимые Windows/macOS пути проверять
отдельно). Git, Bash, curl, unzip, Python3.13 с venv; Android build tools также требуют
Python3.10 для Chaquopy. Не заменять системный Python владельца. Всё выполнять в
собственном checkout, не внутри working directories OWNER/других worktree.

```bash
git clone https://github.com/Joker20380/family_connect.git
cd family_connect
git checkout --detach 57214f063056b38a2806bf07e3d3b00117d5cffb
git status --short
git switch -c handover/h1-provisioning-fixture
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r control/requirements.lock -r device_identity/requirements.lock
python -m pip check
```

Ветка — пример H1, для H2/H3 своя из карточки; после назначения владелец может
выдать более новый **явный SHA**. Внешний SSH-agent/production env не нужны.
Для выбранного сотрудника `origin` — основной репозиторий; после принятия
write-приглашения разрешён прямой push. Fork остаётся необязательным вариантом.
Если pin недоступен/пакеты не устанавливаются — сохранить ошибку и остановить
dependency gate, не снимать pins/не ставить «latest».

### Закрепления и границы среды

| Контур | Источник закрепления / необходимые версии |
| --- | --- |
| Python focused tests | `control/requirements.lock` + `device_identity/requirements.lock`: в том числе pytest9.1.1, cryptography46.0.7, rns1.5.1; полный список в файлах, не requirements без lock |
| JVM | JDK17 (Temurin), Gradle8.11.1; Gson2.13.2, JUnit4.13.2, Hamcrest1.3, BouncyCastle1.85.2 из build.gradle/fixture |
| Android | `.github/workflows/clients.yml`: SDK platform35/build-tools35.0.0, NDK28.2.13676358, AGP8.9.2, Chaquopy16.1.0; Friends minSdk27/ARM64; Python3.10 для embedded build |
| Native | Android workflow Go1.26.1, `carrier/go.mod`/`go.sum`; Xray commit `d2758a023cd7f4174a5a5fa4ff66e487d4342ba0`; codec2 `06d4c11e699b0351765f10398abb4f663a984f36` |
| Более широкий backend/desktop | Не нужен H1–H3 по умолчанию. `scripts/ci_python313_env.sh`, provisioning/messenger locks; отдельно CPython3.14 launcher fixture. GTK4.8+/Adw1.2+, GI, Xvfb/dbus для Linux GUI |

В старом `pilot/android-restricted/README.md` ещё указан NDK27.2: для H2 берётся
**текущий clients.yml NDK28.2**, не смесь native inputs из старых инструкций.
`CONTRIBUTING.md` также содержит старые release labels; они не определяют version.
Для Windows требуется native CI, cross-build не runtime acceptance.

### Минимальные проверки без сети продукта

```bash
python -m pytest -q tests/test_android_public_release.py tests/test_restricted_android_contract.py tests/test_orchestrator_android_contract.py
python -m pytest -q tests/test_restricted_correlation.py
python3 scripts/check_public_docs.py docs/handover/README.md docs/handover/TASKS.md docs/handover/ACCESS.md docs/handover/RUNBOOK.md docs/handover/AGENT_BRIEF.md
git diff --check
```

Первую строку выбирать для H1/H2, вторую для H3. Это не весь release suite и не
запуск production API. Synthetic vectors уже в `tests/vectors/`, correlation fixtures
создаются в `tests/test_restricted_correlation.py`; production credentials не нужны.
При TestClient stall сохранить command/timeout, не объявлять PASS: известный
sandbox случай решается обычным разрешённым outside-sandbox запуском, не отключением теста.

### JVM fixture без owner cache

После установки JDK17 и Gradle8.11.1 из официальных дистрибутивов и проверки их
контрольных сумм установить `JAVA_HOME` на **фактический** JDK. Следующий bootstrap
заполняет структуру, которую ожидает tracked `check_provisioning.py`; это не ссылка
на cache владельца. Commands proposed для новой машины, здесь не исполнялись.

```bash
test -x "$JAVA_HOME/bin/javac"
export TOOLS="$PWD/state-client-build/handover-dev/tools"
mkdir -p "$TOOLS"
test ! -e "$TOOLS/jdk" && ln -s "$JAVA_HOME" "$TOOLS/jdk"
export GRADLE_USER_HOME="$TOOLS/gradle-home"
gradle --version
gradle --no-daemon -p clients/android/control-tests test
python tests/fixtures/mobile_bootstrap/check_provisioning.py --tools "$TOOLS" --output state-client-build/handover-network-01 --network-only
python tests/fixtures/mobile_bootstrap/check_provisioning.py --tools "$TOOLS" --output state-client-build/handover-jvm-01
python tests/fixtures/mobile_bootstrap/check_provisioning.py --tools "$TOOLS" --output state-client-build/handover-pipeline-01 --pipeline
```

Gradle control-tests загружает четыре требуемых jar в указанный cache; runner
ищет точные filenames. Не брать неизвестные jar из сообщения/чужой папки.
Последняя команда на base **ожидаемо не проходит** из-за platform stubs: это H1,
не повод менять продукт. Existing output вызывает отказ намеренно; выбрать новое
имя, не стирать прошлое evidence. Отсутствующий jar даёт ошибку до compilation.
SDK subset compilation не равен компиляции всего приложения.

## Test/build: H2, без подписи/установки

Локальная безопасная конфигурация (пути определяет сотрудник): `JAVA_HOME`,
`ANDROID_HOME`, `ANDROID_NDK_HOME=$ANDROID_HOME/ndk/28.2.13676358`,
`GRADLE_USER_HOME=$TOOLS/gradle-home`, `FC_TEST_GO` — собственный Go1.26.1.
Никаких API secrets, реальных invite/profile/certificates или server `.env`.
`sdkmanager 'platforms;android-35' 'build-tools;35.0.0' 'ndk;28.2.13676358'`
устанавливает declared Android inputs после принятия сотрудником необходимых licences.

Полный порядок — [Android jobs](../../.github/workflows/clients.yml), не запуск
всего YAML как shell. `android`: control conformance → native race/contracts → pinned AWG →
audio corresponding source → Xray/restricted JNI → release native → unsigned ARM64 →
payload/provenance check. `android-phones`: isolated runtime tests на шести эмуляторах
одновременно, все с одной и той же сборкой. `android-release` появляется, только когда
прошли все шесть, и отдаёт ARM64 для подписи.
Core команды после подготовки **всех** generated inputs и согласования версии:

```bash
ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358" python3.10 pilot/android-awg/build.py
# Pinned codec2/Xray checkouts и audio/restricted generation: точные команды clients.yml.
gradle --no-daemon -p clients/android -PfcTargetAbi=arm64-v8a -PfcFriendsCi=false -PfcBuildPython="$(command -v python3.10)" :app:assembleFriends :app:testFriendsUnitTest :app:lintFriends
python3.10 pilot/android-restricted/package_ci.py --source-commit "$(git rev-parse HEAD)" --out state-client-build/handover-package-01 --apksigner "$ANDROID_HOME/build-tools/35.0.0/apksigner" --android-only
```

Это не самодостаточная трёхстрочная полная сборка: промежуточные native/audio steps
обязательны, ссылка сохраняет один источник команд. Нельзя обходить provenance
guard старым `generated` или ручным редактированием receipt. Результат в GitHub
Actions → exact `Client builds` run → `FamilyConnect-Android-restricted-arm64`
(не `Android-arm64-before-phones`: это та же сборка до проверки на эмуляторах);
скачивание через собственный login, сверка SHA/manifest/signature-state. Public126
baseline и source/audio доступны по [immutable manifest](../releases/2026-11-16-android126-publication.md).
Истёкший CI artifact восстанавливается новой сборкой exact source с новыми receipts,
не переписыванием старого опубликованного релиза.

Emulator на ноутбуке владельца: только NVIDIA `-gpu host`, PRIME, KVM `-accel on`,
проверить фактический guest GLES до теста; одна AVD и общий qualification lock,
включая контейнеры. Если lock/path или NVIDIA не подтверждены — STOP/владелец.
Software flags из hosted CI нельзя копировать на ноутбук. Использовать approved
hosted CI либо отдельную согласованную test machine. Новый renderer fallback запрещён.
Физическая приёмка требует нового согласования, не повторять старые phone probes.

## Что вне Git и что передавать

| Категория | Источник / восстановление | Нужна ли сотруднику |
| --- | --- | --- |
| JDK/SDK/Gradle/Go, jars/modules | Official distributions + tracked versions/checksums; создать свой cache | Да, скачать; owner cache/домашний каталог не передавать |
| `.venv`, generated native/audio, build output | Lockfiles и workflow exact source; build receipts и licenses | Создать заново; не принимать старые bytes без provenance |
| APK/source/audio baseline | Public immutable manifest и trusted HTTPS; проверить digest | По необходимости H2; не production credentials |
| Synthetic Android/correlation fixtures | Git `tests/fixtures/mobile_bootstrap`, `tests/vectors`, correlation tests | Да, уже в clone; реальные device identities не нужны |
| Private raw diagnostics / state-client-build capsules | Владелец хранит на месте; отдаёт лишь минимальную обезличенную производную при необходимости | Не default; raw export не включать в CI/PR |
| OWNER packages, agent/pins и current process bindings | Retained owner inventory/effective units; не восстанавливать по примерному path | Нет; не зависимость dev environment |
| Server configs/DB/profiles/authority/floors/intents/backups | Закрытый согласованный inventory/capture; восстановление только отдельным qualified runbook | Нет; не копировать в staging и не генерировать фиктивные replacement receipts |
| Signing KDBX/keystore/update key/recovery media | Offline owner custody, [signing](../android-vault-signing.ru.md), [recovery policy](../secrets-and-recovery.ru.md) | Нет; владелец подписывает после gates |

Наличие/восстановимость внешнего recovery media и общий vault здесь не проверены.
Никакого архива ноутбука, VM, CAS или полного evidence массива не создаётся.

## H4: локальный старт и согласованный field gate

Начать с [карточки H4](TASKS.md#h4--восстановить-awg-и-tcp-в-затронутой-российской-сети),
[AWG source window](../releases/2026-12-21-android126-awg-source-window.md),
[TCP attempt](../releases/2026-12-21-android126-tcp-attempt.md) и точной client version.
Рабочий fork branch — `handover/h4-awg-tcp-ru`. H1/H2 build setup применяется только
если нужен Android patch, не как повод немедленно собирать/устанавливать новый APK.
В lockfile venv для начального source/fixture baseline:

TCP fixture требует Linux `/proc`, создаёт дочерние процессы и listeners, включая
wildcard/fixed ports. Запускать только в собственном disposable namespace/container
без внешней сети, с заранее установленным venv, не в host network OWNER или production.
Пропуск на другой OS не считать PASS. Этот test проверяет стенд, не session REALITY.

```bash
python -m pytest -q tests/test_awg31_vectors.py tests/test_android_tcp_fixture.py
```

Это локальные проверки, не доказательство работы в российской сети; в handover
они не запускались. Native/emulator scripts могут менять сеть/создавать процессы:
не запускать `pilot/android-awg/run.py` или `friends_ci.py` на рабочей машине без
прочтения их scope и согласованной disposable среды. Production install scripts
не использовать как тесты. Подготовить synthetic regression по выявленной стадии.

Для live этапа заранее согласовать узел, affected network/operator, устройство,
версию, протокол, clocks, точный способ device-to-flow attribution, test targets,
длительность/лимит capture, кто нажимает Connect и кто читает сервер. Default —
владелец/тестер собирают evidence, сотрудник не получает SSH. Убедиться в двухсторонней
готовности, только потом один старт; при first failure завершить окно и разобрать
результат. Не добавлять diagnostic VPNService, который заменит исследуемый VPN.
Маршрутизатор/AP/phone logs — только с разрешением владельца этих устройств;
недоступная точка наблюдения остаётся ограничением, а не причиной расширять capture.

Safe отчёт: alias попытки/узла/сети, UTC/погрешность часов, version/protocol,
last confirmed stage/first missing stage, directions/counts, принадлежность потока,
DNS/HTTPS/egress result и evidence limitations. Raw addresses, identifiers и bytes —
только private owner inventory, без payload/ключей/профилей/полного массива logs.
Не сопоставлять телефон с серверным потоком лишь по public IP или близкому времени.

Исправление/rollback согласовывается после diagnosis. Приёмка каждого режима в
исходной проблемной сети и сохранность работающей контрольной сети обязательны;
точная последовательность — в TASKS. Исполнитель сдаёт PR/результаты, владелец
выполняет отдельно разрешённые production apply/signing/install. Cleanup и
offboarding — общие правила ниже и [H4 access](ACCESS.md#h4--условный-доступ-к-диагностике).

## Рабочие правила, production и инцидент

- Самостоятельно: выбранный source/test/doc write set, собственные synthetic tests,
  fork commits/PR, безопасный краткий отчёт. Не удалять исходные failure logs.
- Согласовать: общий файл, version, workflow privileges/cost, дополнительный scope,
  реальные данные/телефон/сеть, live probes, серверные actions, запуск следующей задачи.
- Сдача PR: task/base/head SHA, user behavior before/after, exact commands/env/exit,
  artifact hash/run, remaining NOT_RUN/UNKNOWN, no-deploy statement, source rollback.
  Владелец ревьюит/merge. Standing main push владельца не даёт сотруднику upstream
  write. Не force-push/rewrite shared history; логические законченные changes фиксировать
  в своей согласованной ветке. Общие правила: [CONTRIBUTING](../../CONTRIBUTING.md).
- Production deployment только владелец по [release runbook](../releases.md),
  [updates](../updates.en.md) и применимому operational runbook; этот пакет deployment
  не разрешает. Даже «read-only» script сначала проверить по коду: installer, resume,
  sign, activate, capture и RPC replay не health check.
- Чтение состояния: для сотрудника — STATUS, dated reports, свои тестовые logs/CI.
  Реальные unit/namespace/current pins и sanitized journal window при необходимости
  читает владелец; не полные env/page bodies/DB. [Support boot/resume](../operators/support-boot-resume.md)
  содержит важные различия observer/Resume, **не инструкция выполнить resume сейчас**.
- При инциденте остановить **свои** тесты, записать UTC/command/last-good/affected
  boundary без секретов, уведомить владельца; сохранить uncertainty/evidence.
  Не restart сервисы, не менять deny/paid-watch, не re-enroll, не чистить journal,
  не продлевать исторические grants, не трогать MicroTrader или запрещённые хосты.
- Cleanup: runner в foreground — Ctrl-C и проверить exit; иначе TERM только PID
  из собственного run receipt с проверкой command/owner. Gradle `--stop` только
  со своим `GRADLE_USER_HOME`; контейнер — только recorded собственный ID/project.
  Никогда `pkill -f`, `docker system prune`, общий `adb emu kill` или global cleanup.
  Отдельный emulator останавливается по своему подтверждённому serial после lock.
- Возврат source: неприменённые собственные правки сначала сохранить patch/receipt,
  затем адресно вернуть после проверки diff; опубликованное — обычный reviewed revert.
  Не `git reset --hard`/`clean`, не stash чужой работы, не restore production DB из
  старого snapshot. Для этой docs-only передачи production rollback не нужен.
- Завершение сотрудничества — полный checklist [ACCESS](ACCESS.md#завершение-доступа),
  включая реальные sessions и ротацию раскрытого общего пароля, не только vault share.
