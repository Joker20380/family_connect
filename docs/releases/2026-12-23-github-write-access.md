# Прямой доступ сотрудника к GitHub — 23 декабря 2026

**23 декабря00:04:16UTC — INVITED_AWAITING_ACCEPTANCE.** Владелец выбрал
GitHub-аккаунт сотрудника и явно поручил выдать write в
`Joker20380/family_connect`, с прямым push без обязательного PR или одобрения.
Это заменяет прежнюю рекомендацию fork + PR для выбранного сотрудника.
Точный получатель указан владельцем в закрытой переписке; секреты здесь не хранятся.

Репозиторий публичный, принадлежит личному аккаунту `Joker20380`; приглашённый
collaborator получает право записи. Последнее чтение GitHub показало `main`
без защиты/required checks и пустой список rulesets. Перед приглашением API
возвращал для выбранного сотрудника только `read`.

Подключённый GitHub-инструмент не предоставляет команду управления участниками.
Подготовлен официальный GitHub CLI2.108.0, архив сверён с опубликованной суммой.
Владелец завершил GitHub device flow; CLI подтвердил аккаунт `Joker20380`.
API принял приглашение с `permission=push`; отдельное чтение списка приглашений
подтвердило выбранного получателя и `permissions=write`. Принятие ещё ожидается:
effective permission при последнем чтении остаётся `read`. Идентификатор приглашения
и точный получатель сохранены в локальном закрытом receipt.
Мастер-пароли, OAuth-токены и одноразовые коды в Git не записываются.

## Windows: собственный аккаунт и основной репозиторий

Установить Git и GitHub CLI, затем открыть новое окно PowerShell:

```powershell
winget install --id Git.Git -e --source winget
winget install --id GitHub.cli -e --source winget
```

После принятия приглашения войти под **собственным** GitHub-аккаунтом:

```powershell
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
git clone https://github.com/Joker20380/family_connect.git
cd family_connect
git config user.name "Имя Фамилия"
git config user.email "Email сотрудника в GitHub"
```

Если уже клонирован форк, выполнить в существующей папке вместо нового clone:

```powershell
git remote set-url origin https://github.com/Joker20380/family_connect.git
git fetch origin
```

Для работы в `main` в чистой рабочей копии выполнить `git switch main`, затем
`git pull --ff-only origin main`, коммитить выбранные файлы и выполнять
`git push origin main`. Незакоммиченные правки сохранять; при расхождении истории
разобрать изменения, не применять force/reset/clean. PR и одобрение владельца
для прямого push не требуются. Автоматические CI могут продолжать запускаться.

## Результат и отзыв

Отправка приглашения завершена. Открытые пункты: принятие сотрудником,
подтверждение фактического write и начало работы на Windows. Windows-команды
приведены как инструкция, на машине сотрудника здесь не исполнялись.
Сотрудник открывает [приглашение](https://github.com/Joker20380/family_connect/invitations)
под своим аккаунтом и принимает его.
Отзыв: удалить collaborator или отменить непринятое приглашение в
[настройках доступа](https://github.com/Joker20380/family_connect/settings/access).
Отзыв write не удаляет уже скачанный публичный clone.

Это изменение доступа к исходникам; версии приложений, каталоги и production
не меняются. Текущая публикация Android ведётся отдельно в
[своём отчёте](2026-12-23-android129-publication.md).

Проверки документации: `scripts/check_public_docs.py` для шести затронутых документов,
`git diff --cached --check` и `scripts/check_public_sources.py` — PASS. Проверка
исходников охватила4213 записей индекса,0 заблокировано; последние правки отчёта
повторно проверены теми же правилами. Runtime/сборки для этой задачи не требуются.
