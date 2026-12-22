"""Prepare and summarize the physical-phone matrix; never run or invent measurements."""
import argparse
import csv
import io
import json
import math
import os
from pathlib import Path
import re
import statistics


CONDITIONS = [('NONE', 'NONE')] + [
    (mode, gateway) for gateway in ('NL1', 'NL2') for mode in ('AWG', 'TCP', 'MESH')]
NETWORKS = ('WIFI', 'CELLULAR')
METRICS = (
    'tap_to_dns_ms', 'download_1_mbps', 'upload_1_mbps', 'download_4_mbps',
    'upload_4_mbps', 'ttfb_ms', 'idle_latency_ms', 'loaded_latency_ms',
    'loss_pct', 'battery_pct_per_hour', 'server_cpu_pct', 'server_memory_mib',
    'duration_s', 'interruptions',
)
FIELDS = ('order', 'round', 'device_alias', 'network', 'mode', 'gateway', 'state',
          'failure_code', *METRICS)
STATES = ('NOT_RUN', 'SUCCESS', 'FAILED', 'ABORTED')
CAUSES = ('NONE', 'UNKNOWN', 'CONFIG_NETWORK', 'CONFIG_SERVICE', 'ACCESS_DENIED',
          'CONFIG_INVALID', 'STORAGE_FAILED', 'SERVER_NO_REPLY', 'CONNECTION_RESET',
          'CONNECTION_REFUSED', 'TLS_FAILED', 'DNS_FAILED', 'DATA_STALLED',
          'NETWORK_CHANGED', 'CANCELLED', 'MEASUREMENT_UNAVAILABLE')


def template(device='UNASSIGNED', rounds=5):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', device) or not 5 <= rounds <= 100:
        raise ValueError('Use a technical device alias and 5..100 rounds')
    rows = []
    # Rotate mode order in each round; retain one unprotected control in every round.
    for network in NETWORKS:
        for repetition in range(1, rounds + 1):
            shift = (repetition - 1) % len(CONDITIONS)
            for mode, gateway in CONDITIONS[shift:] + CONDITIONS[:shift]:
                row = dict.fromkeys(FIELDS, '')
                row.update(order=len(rows) + 1, round=repetition, device_alias=device,
                           network=network, mode=mode, gateway=gateway,
                           state='NOT_RUN', failure_code='NONE')
                rows.append(row)
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def read(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('Measurement file exceeds 2 MiB')
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if reader.fieldnames != list(FIELDS):
        raise ValueError('Unexpected measurement columns or column order')
    rows, seen, orders, devices = [], set(), set(), set()
    for number, row in enumerate(reader, 2):
        try:
            if None in row or any(value is None for value in row.values()):
                raise ValueError()
            order, repetition = int(row['order']), int(row['round'])
            if not 1 <= order <= 1400 or not 1 <= repetition <= 100 or order in orders:
                raise ValueError()
            if row['network'] not in NETWORKS or (row['mode'], row['gateway']) not in CONDITIONS:
                raise ValueError()
            key = (row['network'], row['mode'], row['gateway'], repetition)
            if key in seen or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', row['device_alias']):
                raise ValueError()
            if row['state'] not in STATES or row['failure_code'] not in CAUSES:
                raise ValueError()
            if (row['state'] in ('SUCCESS', 'NOT_RUN')) != (row['failure_code'] == 'NONE'):
                raise ValueError()
            row['order'], row['round'] = order, repetition
            for metric in METRICS:
                value = None if row[metric] == '' else float(row[metric])
                if value is not None:
                    if not math.isfinite(value) or not 0 <= value <= 1e9:
                        raise ValueError()
                    if metric in ('loss_pct', 'server_cpu_pct') and value > 100:
                        raise ValueError()
                    if metric == 'interruptions' and not value.is_integer():
                        raise ValueError()
                    if metric == 'duration_s' and value == 0:
                        raise ValueError()
                    if row['state'] == 'NOT_RUN':
                        raise ValueError()
                row[metric] = value
            if row['state'] != 'NOT_RUN' and row['device_alias'] == 'UNASSIGNED':
                raise ValueError()
            orders.add(order)
            seen.add(key)
            devices.add(row['device_alias'])
            rows.append(row)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f'Invalid measurement row {number}; values are not echoed') from None
    if not rows or len(devices) != 1:
        raise ValueError('Exactly one technical phone alias is required')
    return rows


def describe(values):
    values = sorted(values)
    if not values:
        return dict(n=0, median=None, p05=None, p95=None)
    return dict(n=len(values), median=statistics.median(values),
                p05=values[max(0, math.ceil(len(values) * .05) - 1)],
                p95=values[math.ceil(len(values) * .95) - 1])


def summarize(rows):
    cells = []
    for network in NETWORKS:
        for mode, gateway in CONDITIONS:
            selected = sorted((r for r in rows if (r['network'], r['mode'], r['gateway']) ==
                               (network, mode, gateway)), key=lambda r: r['order'])
            attempted = [r for r in selected if r['state'] != 'NOT_RUN']
            completed = [r for r in selected if r['state'] in ('SUCCESS', 'FAILED')]
            counts = {state: sum(r['state'] == state for r in selected) for state in STATES}
            required = [m for m in METRICS if mode != 'NONE' or m not in
                        ('tap_to_dns_ms', 'server_cpu_pct', 'server_memory_mib')]
            metrics = {m: describe([r[m] for r in attempted if r[m] is not None]) for m in METRICS}
            cells.append(dict(network=network, mode=mode, gateway=gateway, counts=counts,
                              complete=len(completed) >= 5 and not counts['NOT_RUN'] and not counts['ABORTED']
                              and all(all(r[m] is not None for m in required) for r in completed),
                              attempt_count=len(attempted),
                              success_rate=counts['SUCCESS'] / len(attempted) if attempted else None,
                              metrics=metrics,
                              failures=[{k: r[k] for k in ('order', 'round', 'state', 'failure_code')}
                                        for r in attempted if r['state'] != 'SUCCESS']))
    return dict(schema=1, scope='PHYSICAL_MEASUREMENT_SUMMARY_NOT_RELEASE_ACCEPTANCE',
                state='COMPLETE' if all(c['complete'] for c in cells) else 'INCOMPLETE',
                device_alias=rows[0]['device_alias'], rows=len(rows), cells=cells,
                percentile_method='nearest-rank; with five samples p05/p95 are min/max',
                missing_values='not replaced by zero; failed and aborted attempts retained',
                optimization_decision='NOT_ASSESSED; requires matched before/after evidence')


def markdown(report):
    lines = ['# Physical VPN baseline', '',
             f"State: **{report['state']}**. No release or optimization acceptance.", '',
             'Values use all recorded measurements, including failed attempts. Missing values remain missing.',
             'p05/p95 use nearest rank; five repeats describe observed extremes, not a precise population tail.', '',
             '| Network | Gateway | Mode | Success / attempts | Failed / aborted / not run | Download 1 median / p05 Mbps | Loaded latency median / p95 ms |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    def value(number):
        return '—' if number is None else f'{number:.3f}'
    for cell in report['cells']:
        counts, metrics = cell['counts'], cell['metrics']
        download, latency = metrics['download_1_mbps'], metrics['loaded_latency_ms']
        lines.append(f"| {cell['network']} | {cell['gateway']} | {cell['mode']} | "
                     f"{counts['SUCCESS']} / {cell['attempt_count']} | "
                     f"{counts['FAILED']} / {counts['ABORTED']} / {counts['NOT_RUN']} | "
                     f"{value(download['median'])} / {value(download['p05'])} (n={download['n']}) | "
                     f"{value(latency['median'])} / {value(latency['p95'])} (n={latency['n']}) |")
    lines.extend(['', 'All metrics and individual failed/aborted trial references are retained in the JSON report.', ''])
    return '\n'.join(lines)


def exclusive(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8', newline='') as stream:
        stream.write(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('template')
    prepare.add_argument('--output', type=Path, required=True)
    prepare.add_argument('--device', default='UNASSIGNED')
    prepare.add_argument('--rounds', type=int, default=5)
    report = commands.add_parser('report')
    report.add_argument('--input', type=Path, required=True)
    report.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'template':
        exclusive(args.output, template(args.device, args.rounds))
    else:
        result = summarize(read(args.input))
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        exclusive(args.output / 'summary.json', json.dumps(result, indent=2) + '\n')
        exclusive(args.output / 'summary.md', markdown(result))
        print(json.dumps(dict(state=result['state'], trials=result['rows'], cells=len(result['cells']))))


if __name__ == '__main__':
    main()
