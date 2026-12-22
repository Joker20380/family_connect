# Стартовый промпт агента сотрудника

Скопировать после заполнения владельцем task и SHA; незаполненные поля не разрешают
выбирать следующую работу автоматически.

> Работаем только в собственном clone Family Connect, не MicroTrader.
> Моя назначенная карточка: **[H4 / H1 / H2 / H3 — выбрать одну]** из docs/handover/TASKS.md.
> Согласованный base SHA: **[вставить точный SHA]**; reviewer/deployer — владелец проекта.
> Прочитай AGENTS.md, начало docs/STATUS.md и current-priority docs/PLAN.md, карточку,
> её зависимости/gate, docs/handover/README.md, ACCESS.md, RUNBOOK.md и нужную code-map.
> Сначала git status и base; сохрани чужую работу. Не объявляй HEAD установленной версией.
> Согласуй write set, работай только в нём и своей fork-ветке. Subagents не использовать.
> Разрешены source/tests/docs и локальные synthetic fixtures. Production, OWNER/agent,
> SSH, реальные devices/DB/logs, relay/R2, authority/capture, paid-watch/deny, signing,
> version allocation и publication не разрешены этой карточкой; H2 требует отдельно
> согласованной версии и CI. Не запускать installer/resume/sign как проверки.
> Для H4 (`AWG-TCP-RU-20261222`) цель — восстановить оба режима в затронутой
> российской сети, не только собрать отчёт. Отсутствие блокировок серверов подтверждено
> владельцем; protocol filtering/DPI — проверяемая гипотеза, не готовый диагноз.
> Live evidence/phone attempts по умолчанию выполняют владелец и согласившийся тестер
> в отдельно утверждённые окна. Не повторять слепой server-only capture, не считать
> SYN-ACK/UI CONNECTED или переход на MESH выполнением. Самостоятельно — source,
> synthetic regression и PR в согласованном write set, без production apply.
> Не запрашивай private keys/профили/БД и не копируй owner cache. Secrets в stdout/Git/CI
> запрещены. При нехватке evidence сохраняй UNKNOWN, не делай вывод из времени/старого PASS.
> Проверяй поведение и negative cases согласно карточке; failed/not-run не скрывать.
> Сдай PR: task/base/head, user-visible результат, exact commands/versions/exit,
> safe logs/artifact manifest, remaining gates, source rollback и no-deploy statement.
> Останови только свои процессы, сохрани evidence, не начинай следующую задачу.

Если task/SHA не заполнены — можно читать пакет и готовить своё окружение без секретов;
назначение уточнить у владельца до правок. При изменении scope сначала обновить карточку.
