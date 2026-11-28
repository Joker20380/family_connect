"""One bounded reboot of the marked loopback-only VM, with a separately timed reader."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vm', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--interrupt', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(parents=True, exist_ok=False)
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=3', '-o', 'StrictHostKeyChecking=yes',
           '-o', 'UserKnownHostsFile=' + str(args.vm / 'known_hosts'), '-i', str(args.vm / 'ssh-key'),
           '-p', '22228', 'root@127.0.0.1']
    def run(command, seconds=10):
        return subprocess.run([*ssh, command], capture_output=True, timeout=seconds)
    marker = run('cat /etc/fc-disposable-vm')
    assert marker.returncode == 0 and marker.stdout == b'fc-cold-vm-20261128', 'NOT_DISPOSABLE_VM'
    old = run('cat /proc/sys/kernel/random/boot_id').stdout.decode().strip()
    assert len(old) == 36
    started = time.monotonic()
    record = dict(old_boot=old, start_monotonic=started, observations=[], capture_lease=None)
    receipt = args.out / 'host.json'
    receipt.write_text(json.dumps(record))
    run('systemctl reboot', seconds=15)
    interrupted = False
    while time.monotonic() - started < 660:
        try:
            response = run('BOOT=$(cat /proc/sys/kernel/random/boot_id); echo BOOT=$BOOT; '
                'OP=/var/lib/fc-boot2-vm/boots/$BOOT; test ! -f $OP/application-console-complete.json || '
                'echo CONSOLE_ACCEPTED; systemctl show fc-application.service -p ActiveState -p SubState -p Result', seconds=8)
            text = response.stdout.decode()
        except subprocess.TimeoutExpired:
            text = 'SSH_RESPONSE_TIMEOUT'
        record['observations'].append(dict(elapsed=time.monotonic()-started, state=text))
        receipt.write_text(json.dumps(record, indent=2))
        if 'BOOT=' in text and 'BOOT=' + old not in text:
            if args.interrupt and not interrupted and 'CONSOLE_ACCEPTED' in text:
                effect = run('OP=/var/lib/fc-boot2-vm/boots/$(cat /proc/sys/kernel/random/boot_id); '
                    'systemctl show fc-application -p MainPID; '
                    'sha256sum $OP/application-{images,postgres,support,console}-complete.json; '
                    'systemctl kill --kill-whom=all --signal=SIGKILL fc-application; sleep 1; '
                    'systemctl start --no-block fc-application', seconds=15)
                record['interruption'] = dict(elapsed=time.monotonic()-started, status=effect.returncode,
                                              evidence=(effect.stdout+effect.stderr).decode())
                receipt.write_text(json.dumps(record, indent=2))
                assert effect.returncode == 0, 'COORDINATOR_INTERRUPTION_FAILED'
                interrupted = True
            elif 'SubState=exited' in text or 'ActiveState=failed' in text:
                assert 'SubState=exited' in text and (interrupted or not args.interrupt), 'APPLICATION_NOT_RECOVERED'
                reader = run('python3 /opt/application_readback.py', seconds=60)
                (args.out / 'independent.json').write_bytes(reader.stdout+reader.stderr)
                record.update(independent_reader_status=reader.returncode,
                    interruption_to_verified_application_seconds=time.monotonic()-started)
                receipt.write_text(json.dumps(record, indent=2))
                assert reader.returncode == 0, 'INDEPENDENT_APPLICATION_READBACK_FAILED'
                print(json.dumps(dict(result='VM_APPLICATION_VERIFIED', seconds=record['interruption_to_verified_application_seconds'],
                                      interrupted=interrupted, capture_lease=None)))
                return
        time.sleep(.2 if args.interrupt and 'BOOT=' in text and 'BOOT=' + old not in text else 2)
    raise TimeoutError('APPLICATION_BOOT_RECOVERY_BUDGET')


if __name__ == '__main__':
    main()
