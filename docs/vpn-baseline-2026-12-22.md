# Physical-phone VPN baseline / Базовый замер на телефоне

**Prepared, NOT_RUN.** One physical USB Android12/API31 is connected; installed126 matches
its published APK and signer. MIUI denied the verified shell navigation tap, so automatic
input is unavailable pending owner action. APK129/full CI are still pending. This document
and the generated blank matrix contain no performance result. The affected Russian phone
remains unavailable. Follow the [selected specification](vpn-reliability-spec-2026-12-22.ru.md)
and [current execution record](releases/2026-12-22-vpn-reliability.md).

## Порядок / Procedure

1. После полного CI проверить скачанный APK129, его происхождение, ABI, подпись и номер;
   устанавливать поверх существующей версии, без удаления данных. Сохранить исходное
   состояние телефона и приложения. Неподписанный CI APK на телефон не устанавливать.
2. Использовать один телефон, одно положение, одинаковые условия питания/температуры,
   одинаковые публичные тестовые ресурсы, длительность и объём передачи. Перед каждой
   попыткой подтвердить выбранную физическую сеть и VPN-режим. Для мобильного прогона
   выключить Wi-Fi; для Wi-Fi — мобильные данные. Матрица обеих одновременно включённых
   сетей для Н5 выполняется отдельно, после базового замера.
3. Каждая сеть содержит пять кругов по семь условий: без VPN, AWG/TCP/MESH на NL1 и NL2.
   Порядок условий поворачивается между кругами. Это70 попыток,14 условий. Не делать все
   успешные повторы подряд и не удалять неудачи. Дополнительный круг добавлять полностью,
   сохраняя исходные строки. Строка без VPN не относится к конкретному шлюзу.
4. Записать загрузку и отдачу в1 и4 потока, время до DNS и первого байта, задержку в покое
   и под нагрузкой, потери, расход батареи, CPU/RSS сервера, длительность и число обрывов.
   Применять один измерительный инструмент и одинаковые лимиты трафика ко всем условиям;
   смена инструмента/ресурса/лимитов требует отдельной серии. Для батареи нужны измеренное
   изменение заряда и фактическое время; зарядка во время опыта делает такой замер
   несопоставимым. Не подставлять серверный или эмуляторный результат вместо телефона.
5. Неудачной попытке оставить `FAILED` и наблюдаемый код; отменённой — `ABORTED` и код.
   Неизмеренные числа оставить пустыми. Ноль означает измеренный ноль. Сохранить закрытые
   исходные результаты и связь с номером попытки; публичный отчёт не содержит серийный
   номер, IP, оператора/абонента, профиль, ключи или адреса посещённых сайтов.

Use the same physical phone, fixed measurement tool/resources, durations, byte limits,
power/temperature conditions and server observation window for every cell. Five rotated
rounds cover Wi-Fi and cellular, with VPN off and all three modes on both gateways.
Confirm the actual underlay before each trial. Record failed/aborted attempts in their
original order; missing values are not zero. Keep raw device identifiers and technical
evidence private. The simultaneous-underlay/recovery matrix is a separate Н5 acceptance.

## Files and summaries

The helper performs no network, phone, server or deployment actions. Output uses exclusive
creation and0600 permissions. Use an ignored local directory and a technical alias such as
`phone-1`; never use a subscriber/device identifier. A fresh template starts entirely
`NOT_RUN`. Keep each measured series and report immutable; create distinct output paths.

```sh
python3 scripts/vpn_baseline_report.py template \
  --device phone-1 \
  --output state-client-build/vpn-baseline/run-1.csv
python3 scripts/vpn_baseline_report.py report \
  --input state-client-build/vpn-baseline/run-1.csv \
  --output state-client-build/vpn-baseline/report-1
```

| Field | Meaning / Значение |
| --- | --- |
| `order`, `round` | Fixed trial order and repetition; preserve failed rows |
| `device_alias`, `network`, `mode`, `gateway` | One technical phone alias; WIFI/CELLULAR, NONE/AWG/TCP/MESH, NONE/NL1/NL2 |
| `state`, `failure_code` | NOT_RUN/SUCCESS/FAILED/ABORTED and fixed observed cause; no free-text diagnostics |
| `tap_to_dns_ms`, `ttfb_ms` | Tap-to-working-DNS and first-byte delay in milliseconds |
| `download_1_mbps`, `upload_1_mbps`, `download_4_mbps`, `upload_4_mbps` | Measured decimal Mbit/s, one/four concurrent streams |
| `idle_latency_ms`, `loaded_latency_ms`, `loss_pct` | Measured RTT without/with load and packet loss percentage |
| `battery_pct_per_hour` | Observed charge percentage-point loss normalized by actual observation duration |
| `server_cpu_pct`, `server_memory_mib` | Server process CPU normalized to total host capacity0–100%, RSS in MiB during the same trial |
| `duration_s`, `interruptions` | Actual trial exposure and observed disconnections |

The JSON retains every metric's sample count, median, nearest-rank p05/p95, outcome counts,
and each failed/aborted trial reference. Markdown shows a compact comparison. Throughput's
bad tail is p05; latency's is p95. With five samples these are observed min/max, not precise
population-tail estimates. All supplied values, including measurements during failures,
participate. Missing values are excluded explicitly and their sample counts remain visible.
SUCCESS does not fill missing measurements; incomplete rows keep the report INCOMPLETE.
No-VPN trials do not require tap-to-VPN-DNS or VPN-server CPU/RSS values.

`COMPLETE` means only that the required matrix and numeric measurements are present;
it does not assert that every connection succeeded or that an optimization/release passed.
The helper deliberately reports optimization decision NOT_ASSESSED. Before a performance
change, retain this baseline; after one change, repeat matched conditions. The selected
target median must improve by at least15%, with disconnections and loaded latency no more
than5% worse. Compare exposure, failures, missing/censored results and distributions;
an undefined zero-denominator comparison cannot establish acceptance. Keep P0/current
settings as the rollback until that gate passes. No tuning is authorized by an empty table.

Подготовленная таблица не закрывает У1. Нужны реальные данные телефона, затем сопоставимый
замер после одного изменения. Медиана целевого показателя должна вырасти минимум на15%,
обрывы и задержка под нагрузкой — ухудшиться не более чем на5%. До этого ускорение и
публичный выпуск не принимаются по этой таблице.
