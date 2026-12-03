"""Bounded NL1 IP-certificate maintenance, independent of MESH credentials."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path('/var/lib/fc-mesh-control-tls-20261203')
TAG = 'fc-mesh-nl1-tls-lifecycle'
PEER = '185.10.158.212'
CHAIN = ('inet', 'family_connect_ingress', 'input')
MATCHES = [
    {'match': {'op': '==', 'left': {'meta': {'key': 'iifname'}}, 'right': 'eth0'}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'ip', 'field': 'daddr'}}, 'right': PEER}},
    {'match': {'op': '==', 'left': {'payload': {'protocol': 'tcp', 'field': 'dport'}}, 'right': 80}},
    {'accept': None},
]


def run(*arguments):
    return subprocess.check_output(arguments, timeout=10, text=True, stderr=subprocess.PIPE)


def rules():
    value = json.loads(run('/usr/sbin/nft', '-j', 'list', 'chain', *CHAIN))
    chains = [entry['chain'] for entry in value['nftables'] if 'chain' in entry]
    if len(chains) != 1 or chains[0].get('policy') != 'drop':
        raise ValueError('FIREWALL_CHAIN_BINDING')
    return [entry['rule'] for entry in value['nftables'] if 'rule' in entry]


def own_rule():
    matches = [rule for rule in rules() if rule.get('comment') == TAG]
    if len(matches) > 1:
        raise ValueError('AMBIGUOUS_FIREWALL_RULE')
    if matches:
        rule = matches[0]
        if rule.get('expr') != MATCHES or (rule.get('family'), rule.get('table'), rule.get('chain')) != CHAIN:
            raise ValueError('FOREIGN_FIREWALL_RULE')
        return rule


def cleanup():
    rule = own_rule()
    if rule:
        run('/usr/sbin/nft', 'delete', 'rule', *CHAIN, 'handle', str(rule['handle']))
    if own_rule() is not None:
        raise ValueError('FIREWALL_CLEANUP_FAILED')


def open_challenge():
    if own_rule() is not None:
        raise ValueError('UNRECONCILED_FIREWALL_RULE')
    arguments = ('add', 'rule', *CHAIN, 'iifname', 'eth0', 'ip', 'daddr', PEER,
                 'tcp', 'dport', '80', 'accept', 'comment', '"' + TAG + '"')
    run('/usr/sbin/nft', '--check', *arguments)
    run('/usr/sbin/nft', *arguments)
    if own_rule() is None:
        raise ValueError('FIREWALL_READBACK_FAILED')


def certbot_command(dry_run):
    command = [str(ROOT / 'venv/bin/certbot'), 'renew', '--non-interactive', '--no-random-sleep-on-renew',
               '--cert-name', 'family-connect-nl-control', '--config-dir', str(ROOT / 'production/config'),
               '--work-dir', str(ROOT / 'production/work'), '--logs-dir', str(ROOT / 'production/logs')]
    if dry_run:
        command.append('--dry-run')
    return command


def renew(dry_run):
    invocation = os.environ.get('INVOCATION_ID', '')
    if not re.fullmatch('[a-f0-9]{32}', invocation):
        raise ValueError('SYSTEMD_INVOCATION_REQUIRED')
    evidence = ROOT / 'lifecycle' / invocation
    evidence.mkdir(mode=0o700)
    certificate = ROOT / 'production/config/live/family-connect-nl-control/fullchain.pem'
    before = hashlib.sha256(certificate.read_bytes()).hexdigest()
    started = time.time()
    result = {'invocation': invocation, 'dry_run': dry_run, 'started': started, 'before_sha256': before}
    try:
        open_challenge()
        with (evidence / 'certbot.log').open('xb') as output:
            process = subprocess.run(certbot_command(dry_run), stdout=output, stderr=subprocess.STDOUT, timeout=170)
        result['exit'] = process.returncode
        if process.returncode:
            raise ValueError('CERTBOT_FAILED')
    finally:
        cleanup()
        result.update(finished=time.time(), after_sha256=hashlib.sha256(certificate.read_bytes()).hexdigest(),
                      firewall_closed=True)
        with (evidence / 'result.json').open('x') as stream:
            json.dump(result, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('renew', 'cleanup'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise ValueError('ROOT_REQUIRED')
    os.umask(0o077)
    with (ROOT / 'lifecycle.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == 'cleanup':
            cleanup()
        else:
            print(json.dumps(renew(args.dry_run)))


if __name__ == '__main__':
    main()
