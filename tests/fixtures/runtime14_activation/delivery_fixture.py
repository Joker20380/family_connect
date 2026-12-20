"""Isolated operator root-SSH channel; unchanged NEW transport entrypoint bytes."""
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
import time

from lab import ROOT, PYTHON, CANDIDATE, BASE, run, put, encoded, sha, unit, write_unit
from runtime14_preowner_delivery import PROTOCOL, REMOTE_READER, deliver


def adapter():
    import operator_adapter as route
    route.HOSTS = {'RU': '127.0.0.4', 'NL1': '127.0.0.5', 'NL2': '127.0.0.6'}
    route.REMOTE_COMMON = json.loads((ROOT / 'operator-common.json').read_bytes())
    key = str(ROOT / 'operator/client')
    local = dict(ssh_binding=route.local_binding('/usr/bin/ssh'),
        pins_binding=route.local_binding(str(ROOT / 'operator/pins')),
        public_identity_binding=route.local_binding(key), nl_admin_identity=key)
    created = int(Path(key).stat().st_mtime)
    plan = dict(local=local, provenance=json.loads((ROOT / 'operator-provenance.json').read_bytes()),
        created_at=created, forward_expires_at=created + 3600)
    plan['_sha256'] = sha(encoded(plan))
    return route, plan


def sources():
    return {name: (ROOT / (name + '.py')).read_text()
        for name in ('runtime14_preacquire_verifier', 'runtime14_preowner_observe')}


def setup():
    directory = ROOT / 'operator'
    directory.mkdir(mode=0o700)
    run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(directory / 'client')])
    put(directory / 'authorized', 'restrict ' + (directory / 'client.pub').read_text())
    pins = ''
    for role, address in [('ru', '127.0.0.4'), ('nl', '127.0.0.5'), ('nl2', '127.0.0.6')]:
        key = directory / ('host-' + role)
        run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)])
        pins += address + ' ' + ' '.join(key.with_suffix('.pub').read_text().split()[:2]) + '\n'
        config = directory / ('sshd-' + role)
        put(config, '\n'.join(['Port 22', 'ListenAddress ' + address, 'HostKey ' + str(key),
            'AuthorizedKeysFile ' + str(directory / 'authorized'), 'PidFile /run/sshd-operator-' + role + '.pid',
            'PermitRootLogin prohibit-password', 'PasswordAuthentication no', 'KbdInteractiveAuthentication no',
            'UsePAM no', 'AllowUsers root', 'LogLevel VERBOSE', 'StrictModes yes']) + '\n')
        write_unit('fc-operator-sshd-' + role + '.service', '[Service]\nExecStart=/usr/sbin/sshd -D -e -f ' + str(config) + '\n')
    put(directory / 'pins', pins)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'start', *['fc-operator-sshd-' + role + '.service' for role in ('ru', 'nl', 'nl2')]])
    route, plan = adapter()
    put(ROOT / 'evidence/operator-adapter-plan.json', encoded(plan))
    put(ROOT / 'evidence/operator-adapter-argv.json', encoded({role: route._ssh_argv(plan, role) for role in route.HOSTS}))


def participants_for(operation, nonce, config_path, roles=('RU', 'NL', 'NL2')):
    route, plan = adapter()
    raw_sources = sources()
    hashes = {name: sha(raw.encode()) for name, raw in raw_sources.items()}
    def read(role):
        config = CANDIDATE / 'node-fleet.json' if role == 'RU' else ROOT / (role + '.json')
        request = dict(operation=operation, nonce=nonce, role=role,
            runtime=str(CANDIDATE / 'renewal' if role == 'RU' else BASE), config=str(config), config_sha256=sha(config.read_bytes()))
        if role == 'RU':
            return json.loads(run([PYTHON, '-E', '-s', '-B', '/lab/runtime14_preowner_observe.py'], input=encoded(request)))
        route_role = 'NL1' if role == 'NL' else role
        started = time.time()
        value = route.remote_json(plan, route_role, REMOTE_READER,
            dict(request=request, sources=raw_sources, hashes=hashes, binding=dict(phase='admission', operation=operation,
                nonce=nonce, target='root@' + route.HOSTS[route_role], transaction_sha256=sha((ROOT / 'state/coordinator/transaction.json').read_bytes()))),
            timeout=10, interpreter=PYTHON, evidence_dir=ROOT / 'evidence')
        value['authenticated_interval'] = [started, time.time()]
        put(ROOT / ('evidence/admission-' + nonce + '-' + role + '.json'), encoded(value))
        return value['reading']
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        return dict(zip(roles, pool.map(read, roles)))


def bind_scope(scope):
    route, plan = adapter()
    scope['observer'] = dict(protocol=PROTOCOL, mailbox=scope['coordinator'] + '/delivery-' + scope['nonce'],
        wrapper_unit='fc-preowner-closure.service',
        recovery_sha256=sha((ROOT / 'runtime14_preowner_recovery.py').read_bytes()),
        source_sha256=sha((ROOT / 'runtime14_preowner_delivery.py').read_bytes()),
        adapter_plan_sha256=plan['_sha256'], adapter_argv={role: route._ssh_argv(plan, role) for role in route.HOSTS},
        targets={'NL': 'root@127.0.0.5', 'NL2': 'root@127.0.0.6'},
        interpreters={role: PYTHON for role in ('RU', 'NL', 'NL2')},
        reader_hashes={name: sha(raw.encode()) for name, raw in sources().items()})
    if (ROOT / 'runtime14_preowner_hold_restore.py').exists():
        scope['observer']['hold_restore_sha256'] = sha((ROOT / 'runtime14_preowner_hold_restore.py').read_bytes())
    return scope


def start_operator(scope, label, tamper=False):
    path = ROOT / ('evidence/' + label + '-operator-scope.json')
    put(path, encoded(scope))
    context = ROOT / ('evidence/' + label + '-adapter-context.py')
    code = 'from delivery_fixture import adapter\nroute,PLAN=adapter()\n'
    if tamper:
        code += ('from runtime14_preowner_delivery import MAILBOX_WRITE\nimport copy\noriginal=route.remote_json\n'
            'def altered(plan,node,program,payload,**kwargs):\n'
            ' if program==MAILBOX_WRITE:\n'
            '  payload=copy.deepcopy(payload)\n'
            '  payload["response"]["participants"]["NL"]["binding"]["challenge"]="0"*32\n'
            ' return original(plan,node,program,payload,**kwargs)\nroute.remote_json=altered\n')
    put(context, code)
    command = [PYTHON, '/lab/runtime14_preowner_delivery.py', '--adapter-context', str(context),
        '--adapter-context-sha256', sha(context.read_bytes()), '--scope', str(path),
        '--scope-sha256', sha(path.read_bytes()), '--evidence', str(ROOT / ('evidence/' + label + '-operator'))]
    put(ROOT / ('evidence/' + label + '-operator-argv.json'), encoded(command))
    output = (ROOT / ('evidence/' + label + '-operator.log')).open('xb')
    process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
    output.close()
    return process


if __name__ == '__main__':
    route, plan = adapter()
    scope = json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(deliver(route, plan, scope, sources(), ROOT / 'evidence')))
