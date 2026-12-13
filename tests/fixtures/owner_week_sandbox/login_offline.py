"""Networkless, disposable container check; deliberately not login acceptance."""

import base64
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, '/src')
from scripts import owner_week_login_sandbox as login
from scripts import owner_week_service_sandbox as sandbox

assert Path('/.dockerenv').exists() and os.geteuid() == 0
assert not sandbox.run(['ip', 'route', 'show', 'default']).stdout.strip()
spec = json.loads(Path('/input/new.json').read_bytes())
test = Path('/opt/fc-test')
test.mkdir(mode=0o700, parents=True)
for name in ('new', 'host-RU'):
    sandbox.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(test / name)])
shutil.copyfile(test / 'host-RU', test / 'host')
sandbox.put(test / 'known_hosts', '127.0.0.1 ' + ' '.join((test / 'host-RU.pub').read_text().split()[:2]) + '\n')
for name in sandbox.FILES:
    sandbox.put(Path('/opt/fc-source') / name, (Path('/src') / name).read_bytes(), 0o644)
for entry in spec['components'].values():
    sandbox.put(entry['path'], base64.b64decode(entry['bytes_b64']), entry['mode'])
sandbox.put('/etc/fc-owner-kvm-test', 'NO_PRODUCTION_AUTHORITY\n')
sandbox.put('/etc/fc-fixture-role', 'RU\n')
config = dict(schema=1, role='owner', issued_at=spec['issued_at'], expires_at=spec['forward_expires_at'],
    ports=[spec['ports'][node] for node in sandbox.core.NODES], ssh=sandbox.binding('/usr/bin/ssh'),
    key=sandbox.binding(test / 'new.pub'), pins=sandbox.binding(test / 'known_hosts'),
    host='root@127.0.0.1', ssh_port=22, targets=[sandbox.GATEWAYS[node] + ':22' for node in sandbox.core.NODES],
    guard=spec['paths']['guard_package'] + '/continuity_transport.py',
    guard_config=spec['paths']['guard_package'] + '/watchdog.json',
    guard_sha256=sandbox.core.digest(Path(spec['paths']['guard_package'] + '/watchdog.json').read_bytes()),
    interpreter='/usr/bin/python3.14')
actual_run = sandbox.run
login.guest_scope = lambda: None
sandbox.unit_state = lambda *args, **kwargs: dict(MainPID='0')
not_run = []
def offline_run(arguments, **kwargs):
    if arguments[0] == 'systemctl':
        not_run.append(arguments)
        return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
    return actual_run(arguments, **kwargs)
sandbox.run = offline_run
prepared = login.install(spec, config, Path('/input/accepted.py').read_bytes())
settings = json.loads(login.SETTINGS.read_bytes())
for directory in (Path('/opt/fc-source'), Path('/opt/fc-source/scripts')):
    directory.chmod(0o755)
runtime = Path('/run/user/993')
runtime.mkdir(parents=True, mode=0o700)
os.chown(runtime, 993, 993)
agent = subprocess.Popen(['runuser', '-u', login.USER, '--', 'ssh-agent', '-D', '-a', login.AGENT],
    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
try:
    deadline = time.monotonic() + 5
    while not Path(login.AGENT).exists() and time.monotonic() < deadline:
        time.sleep(.05)
    actual_run(['runuser', '-u', login.USER, '--', 'env', 'SSH_AUTH_SOCK=' + login.AGENT,
                'ssh-add', str(login.HOME / 'authority')])
    program = """
import json,sys
from pathlib import Path
sys.path.insert(0,'/opt/fc-source')
from scripts import owner_week_login_sandbox as login
settings=json.loads(login.SETTINGS.read_bytes())
accepted=login.load_accepted(settings)
plan,config=accepted.accepted_inputs()
assert accepted.usable_agent(login.AGENT,config)
assert not accepted.usable_agent('/run/user/993/missing.sock',config)
print(json.dumps(dict(accepted_inputs='PASS',real_agent_signature='PASS',uid=__import__('os').geteuid())))
"""
    observed = json.loads(actual_run(['runuser', '-u', login.USER, '--', '/usr/bin/python3.14', '-c', program]).stdout)
    for path in (login.HOME, login.PACKAGE, login.JOURNAL):
        assert path.stat().st_uid == 993 and path.stat().st_mode & 0o777 == 0o700
    assert len(list((login.HOME / '.config/systemd/user/default.target.wants').iterdir())) == 1
    assert not_run and prepared['status'] == 'PREPARED_NOT_ACTIVATED'
    print(json.dumps(dict(status='PASS',physical_login='NOT_RUN',systemctl='NOT_RUN',prepared=prepared,observed=observed)))
finally:
    os.killpg(agent.pid, signal.SIGTERM)
    agent.wait(timeout=10)
