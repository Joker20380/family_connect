# Предлагаемые задачи сотруднику

Статус всех карточек: **PROPOSED / NOT ASSIGNED / NOT STARTED**.
Это ограниченные подзадачи действующего [PLAN](../PLAN.md), не новые разрешения на
production. `H1/H2/H3` — локальные номера handover; исходные task IDs указаны ниже.
Владелец выбирает одну или несколько, фиксирует исполнителя, base SHA и write set.

## H1 — Воспроизводимая Android provisioning fixture

- **PLAN / цель:** `ANDROID-UNDERLAY-20261222`, устранить пробел qualification
  harness. Новый разработчик должен запустить проверку текущего provisioning кода
  из чистого clone, без tool cache ноутбука владельца.
- **Проблема/доказательство:** [22 декабря](../releases/2026-12-22-android-underlay-selection.md):
  network fixtures проходят, `--pipeline` падает и на baseline, и на candidate;
  устарели platform stubs (PackageManager/AWG/AppVpn, acceptSupport/native DNS).
  Удаление недостающих product вызовов ради зелёного теста запрещено.
- **Входы/write set:** `tests/fixtures/mobile_bootstrap/check_provisioning.py`,
  `provision_platform/`, `network_fixture/`, их README; точные классы продукта
  читаются из `selected` и `commands` этого runner. `UnderlayAndroid`,
  `ChatNetworkAndroid`, `AutomaticVpnOwner`, `RestrictedTunnelEngine` — только
  read/reference, менять продукт отдельно согласовывать. Tool bootstrap допустим
  внутри этого fixture, без нового общего build framework.
- **Границы/зависимости:** база57214f06; не менять admission, TLS, retry, native ABI,
  release version или transport policy. Не чинить весь исторический suite.
- **Доступ:** public source/Maven/SDK; личная GitHub-учётка для fork/PR. Ни SSH,
  ни телефон, ни private evidence, ни vault не нужны.
- **Воспроизведение:** RUNBOOK → JVM bootstrap → `check_provisioning.py --network-only`,
  затем в отдельный новый output `--pipeline`. Сохранить ожидаемый baseline failure.
- **Готовность:** на чистом окружении pipeline компилирует реальные выбранные
  классы; API27/28/35 cases проверяют одинаковые DNS/socket bindings, исключение VPN,
  loss/denied bind и отсутствие replay. Старый first-enumerated выбор должен
  проваливать соответствующий негативный сценарий; fixed проходит. Не выдавать
  stub PASS за Android kernel/physical acceptance. Все зависимости доступны без
  приватного cache, exact versions и способ проверки артефактов описаны.
- **Проверки:** runner default/network-only/pipeline с раздельными output;
  три Python contract файла из RUNBOOK, SDK35 compilation выбранных классов,
  локальные links/whitespace. Существующий failure не скрывать skip/assert deletion.
- **Сдача:** fork-ветка `handover/h1-provisioning-fixture`, PR в `main`, safe logs,
  JDK/dependency versions, baseline/fixed command+exit, перечень limits. Владелец
  проверяет поведение и merge. Deployment отсутствует и не требуется.

## H2 — Полная сборка нового underlay-кандидата, без выпуска

- **PLAN / результат:** delivery qualification для `ANDROID-UNDERLAY-20261222`;
  дать владельцу проверенный unsigned ARM64 artifact с provenance и точной картой
  remaining physical gates, а не обещание, что текущий публичный126 уже исправлен.
- **Проблема:** [source report](../releases/2026-12-22-android-underlay-selection.md)
  явно не подтверждает full app build/native/device. Published126 immutable.
- **Входы/write set:** `.github/workflows/clients.yml`, `clients/android/app/build.gradle`,
  `clients/android/control-tests/build.gradle`, `pilot/android-restricted/build.py`,
  `package_ci.py`, связанные tests и dated report. Продуктовый Java/native код
  только читать; обнаруженный дефект оформлять отдельно, не расширять task молча.
- **Зависимости:** H1 qualification; согласованный новый versionCode/versionName
  (не занимать127/128 наугад: вне main есть кандидаты); разрешение владельца на
  соответствующий CI run и расход ресурсов. Новую версию сопровождают STATUS/PLAN/
  report/RU-EN docs согласно release checklist. До выбора версии — только test build.
- **Доступ:** public fork/PR, owner-approved unprivileged CI/artifact retrieval;
  release write, private runners, APK/update signing, production и телефон не нужны.
- **Локальный старт:** RUNBOOK toolchain/build sequence. Для native/artifact брать
  exact workflow inputs, не `generated` из чужого checkout. Сборка не установка.
- **Готовность:** полный app compile, unit/lint/native/payload/platform checks
  проходят на exact SHA; artifact извлечён из успешного run, hashes/ABI/package/
  version/source closure проверены, production secrets отсутствуют. Исходный126
  APK/catalog/source byte-identical. Каждый failed/not-run gate явно сохранён.
  Список counts сам по себе не acceptance.
- **Проверки:** действующий Android job `clients.yml`, включая API27/28/31/35,
  native race и packaging/provenance; локальная subset не заменяет job. До владельца
  доводится отдельная матрица phone: Wi-Fi+cellular, только Wi-Fi, только cellular,
  loss/reconnect; bootstrap/Family auth/DNS A+AAAA/HTTPS/continued exchange и сохранение
  identity. Phone tests, подпись, installation/publication — **не scope H2**.
- **Сдача:** `handover/h2-underlay-candidate`, PR, run ID/SHA и artifact
  `FamilyConnect-Android-restricted-arm64`, checksum manifest, краткий gate report
  с физической приёмкой NOT_RUN. Не прикладывать APK к Git. Владелец ревьюит/merge,
  отдельно выполняет signing, phone acceptance и решает выпуск.

## H3 — Офлайн-корреляция обратной доставки MESH

- **PLAN / результат:** аналитический source/test slice `MESH-EMERGENCY-20261221`:
  различать «gateway записал блок», «клиент получил RTP», «собрал message»,
  «подтвердил» и «не хватает evidence» без ложной причинной связи.
- **Проблема/доказательство:** [21 декабря22:55](../releases/2026-12-21-mesh-emergency.md):
  initial pass, continuation16/18 fail; gateway write наблюдался, клиентская
  reception/reassembly этого же блока ещё не установлена. Нельзя назначать restart
  или обвинять сеть по совпадению времени/счётчиков.
- **Входы/write set:** `scripts/correlate_restricted.py`,
  `tests/test_restricted_correlation.py`, небольшие synthetic fixtures в `tests/`.
  Read-only ориентиры: `carrier/sessiontrace/delivery.go`, `carrier/sessiondiag/`,
  `carrier/reliablestream/`, `carrier/telemost/`, Android `RestrictedDelivery.java`,
  `RestrictedTrace.java`, `DiagnosticRing.java`. Недостающее instrumentation только
  предложить отдельным patch design; не включать диагностические флаги на серверах.
- **Границы/зависимости:** независима от H1/H2 при непересекающемся write set.
  Только offline parsing/tests; нет wire/TLS/policy/retry/timeout изменений.
  Достаточны synthetic IDs/events. Если реальный schema gap нельзя понять по Git,
  владелец готовит минимальный обезличенный fragment, не весь raw export/journal.
- **Доступ/воспроизведение:** public source; `python -m pytest -q
  tests/test_restricted_correlation.py` в lockfile venv. Не вызывать live capture,
  не собирать browsing metadata или support logs с production.
- **Готовность:** fixture matching session/flow/message связывается; разные sessions,
  missing tags, truncated journal, out-of-order/duplicate/late-after-cleanup events
  не создают ложную доставку/причину. UNKNOWN остаётся UNKNOWN; данные клиента и
  gateway различимы; output allowlisted, без payload/URL/identity. Тест должен
  ловить ошибочное сопоставление, а не только проверять число строк.
- **Проверки:** focused Python correlation suite, negative malformed/schema/privacy
  cases; если понадобятся Go changes — сначала согласовать scope, потом native
  tests соответствующих packages. Offline acceptance **не закрывает live incident**.
- **Сдача:** `handover/h3-mesh-correlation`, PR, synthetic input/output example,
  объяснение доказуемого/неизвестного и safe test log. Владелец ревьюит; только
  владелец может отдельно разрешить live diagnostic attempt/production deployment.

## Конфликты и согласование

Общие файлы: STATUS/PLAN/release report, `clients.yml`, Android build.gradle и
public-release tests; shared resources: versions/catalog sequences, CI runners,
generated directories, emulator qualification lock, physical phone, OWNER/SSH-agent.
H1 и H2 последовательно: H1 review/merge → согласование нового base SHA → H2.
H3 может идти отдельно только после явного назначения; не означает разрешение
использовать subagents. Shared docs обновляет исполнитель отдельным малым diff,
который владелец сверяет непосредственно перед merge. Не приносить старый PLAN
из другого worktree, не переносить c18bf7c9 целиком и не cherry-pick без review.

До работы обменяться: карточка → base SHA → точные файлы → предполагаемые проверки
→ владелец review → разрешённые CI ресурсы. При пересечении остановить правки
общего файла, согласовать очередь; существующую работу не reset/clean/stash.
Fleet ONB, HA-02 capture, HA-03 cutover, server relay/R2, signing, paid-watch/deny,
Android phone probes и production repair **не входят** в эти карточки.
