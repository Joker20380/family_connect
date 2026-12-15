"""Offline writable-capsule startup/import regression; external effects stop at the boundary."""

import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time

import pytest

from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_images as images
from scripts import owner_week_issuance_launch as launch
from scripts import owner_week_timer_observer as references


@pytest.mark.parametrize('port,accepted', [(31212, True), (32212, True), (32768, False),
                                         (52212, False), (60999, False)])
@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
def test_native_fixture_ports_do_not_overlap_actual_guest_ephemeral_range(monkeypatch, tmp_path, port, accepted, role):
    ports = {generation: dict(nl1=port, nl2=31196) for generation in ('old', 'new')}
    specification = dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', route_ports=ports)
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(images, 'native_specification', lambda root: specification)
    monkeypatch.setattr(execution.os, 'geteuid', lambda: 0)
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', lambda: role)
    monkeypatch.setattr(execution, 'marker', lambda: None)
    monkeypatch.setattr(execution.runtime, 'verify_capsule', lambda *args: None)
    if role == 'RU':
        for generation in ('old', 'new'):
            (tmp_path / (generation + '.json')).write_text(json.dumps(dict(ports=ports[generation])))
    (tmp_path / 'source-manifest.json').write_text('{}')
    original = Path.read_text
    def read_text(path, *args, **kwargs):
        if str(path) == '/proc/sys/net/ipv4/ip_local_port_range':
            return '32768\t60999\n'
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', read_text)
    if accepted:
        assert execution.native_fixture_guard() == (role, specification)
    else:
        with pytest.raises(ValueError, match='ISSUANCE_NATIVE_EPHEMERAL_PORT_OVERLAP'):
            execution.native_fixture_guard()


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2'])
def test_native_image_exports_only_public_port_metadata_before_role_secrets(monkeypatch, tmp_path, role):
    specification = dict(scope='DISPOSABLE_NATIVE_QUALIFICATION_ONLY', production_credentials=[])
    ports = dict(old=dict(nl1=31212, nl2=31196), new=dict(nl1=32212, nl2=32196))
    monkeypatch.setattr(images, 'native_specification', lambda root: specification)
    for generation, value in ports.items():
        (tmp_path / (generation + '.json')).write_text(json.dumps(dict(ports=value, private='not-exported')))
    captured = []
    def write(path, value, *args):
        captured.append((path, value))
        raise RuntimeError('PORT_METADATA_CAPTURED')
    monkeypatch.setattr(images.issuance, 'write', write)
    with pytest.raises(RuntimeError, match='PORT_METADATA_CAPTURED'):
        images.native_role_keys(tmp_path / 'tree', tmp_path, tmp_path / 'absent-keys', role)
    assert captured == [(tmp_path / 'tree/opt/fc-test/native-executor.json', dict(specification, route_ports=ports))]
    assert 'route_ports' not in specification


def expression(capsule, module, function, target, context):
    tree = ast.parse((capsule / 'scripts' / (module.__name__.split('.')[-1] + '.py')).read_text())
    selected = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == function)
    if target == 'Popen':
        value = next(node.args[0] for node in ast.walk(selected) if isinstance(node, ast.Call) and
                     isinstance(node.func, ast.Attribute) and node.func.attr == 'Popen')
    else:
        value = next(node.value for node in ast.walk(selected) if isinstance(node, ast.Assign) and
                     any(isinstance(name, ast.Name) and name.id == target for name in node.targets))
    return eval(compile(ast.Expression(value), '<actual-generator>', 'eval'), dict(vars(module), **context))


def generated(capsule, name):
    spec = dict(operation='preview-sandbox-regression', paths=dict(sockets={'nl1': '/unused.sock'}))
    if name == 'boot':
        unit = expression(capsule, images, 'prepare_images', 'definition', {})
        return shlex.split(next(line.removeprefix('ExecStart=') for line in unit.splitlines() if line.startswith('ExecStart=')))
    if name in ('forced', 'receiver'):
        specification = importlib.util.spec_from_file_location('image_generator', capsule / 'scripts/owner_week_issuance_images.py')
        generator = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(generator)
        keys = capsule.parent / 'keys'
        keys.mkdir()
        for key in ('host-RU', 'host-NL1', 'host-NL2', 'old', 'new', 'sync'):
            (keys / key).write_text('offline-placeholder')
            (keys / (key + '.pub')).write_text('ssh-ed25519 offline-placeholder')
        tree = capsule.parent / 'tree'
        spec.update(ports=dict(nl1=51212, nl2=51196), forward_expires_at=time.time() + 600)
        generator.role_keys(tree, keys, 'RU' if name == 'forced' else 'NL1', dict(old=spec, new=spec))
        grants = (tree / str(images.PUBLIC).lstrip('/') / 'authorized_keys').read_text().splitlines()
        return shlex.split(re.search(r'command="([^"]+)"', grants[-1]).group(1))
    if name in ('observer', 'monitor'):
        module = 'owner_week_issuance_observer' if name == 'observer' else 'owner_week_issuance_execution'
        return expression(capsule, execution, 'start_observation', 'arguments', dict(module=module, spec=spec))
    if name == 'predecessor':
        return shlex.split(expression(capsule, execution, 'predecessor', 'proxy', dict(spec=spec, node='nl1')))
    if name == 'references':
        return expression(capsule, references, 'start', 'arguments', dict(operation=spec['operation'], timeout=300))
    if name == 'inside':
        function = 'admitted_host' if 'def admitted_host(' in (capsule / 'scripts/owner_week_issuance_launch.py').read_text() else 'host'
        command = expression(capsule, launch, function, 'command', dict(root=capsule.parent, name='unused', runner='runner'))
        index = command.index('--entrypoint')
        return [command[index + 1], *command[index + 3:]]
    raise AssertionError(name)


HARNESS = '''import importlib,json,runpy,sys
from pathlib import Path
script=Path(sys.argv[1]);sys.argv=sys.argv[1:]
capsule=script.parents[1]
class Boundary(Exception): pass
def trace(frame,event,arg):
    if event=='call' and frame.f_code.co_filename.startswith(str(capsule)) and frame.f_code.co_name in (
        'guest_agent','forced','proxy','collect','monitor','serve','inside','receiver'):
        raise Boundary()
    return trace
sys.settrace(trace)
try:
    runpy.run_path(str(script),run_name='__main__')
except Boundary:
    sys.settrace(None)
else:
    raise AssertionError('startup boundary not reached')
sys.path.insert(0,str(capsule))
manifest=json.loads((capsule/'issuance-sources.json').read_bytes())
for name in manifest:
    if name.startswith('scripts/'):
        importlib.import_module(name[:-3].replace('/','.'))
from scripts import owner_week_issuance_runtime as runtime
if sys.version_info >= (3,14):
    runtime.snapshot_module()
runtime.verify_capsule(capsule,manifest)
print(json.dumps(dict(status='PASS',scope='OFFLINE_IMPORTS_ONLY',files=len(manifest),version=sys.version,dont_write_bytecode=sys.dont_write_bytecode)))
'''


@pytest.mark.parametrize('name', ['boot', 'forced', 'observer', 'monitor', 'predecessor', 'references', 'inside', 'receiver'])
def test_actual_generated_entrypoint_writable_capsule(tmp_path, name):
    capsule = tmp_path / 'capsule'
    manifest = launch.runtime.stage_capsule(capsule)
    revision = os.environ.get('FC_ISSUANCE_REGRESSION_REVISION')
    if revision:
        for relative in manifest:
            raw = subprocess.check_output(['git', 'show', revision + ':' + relative])
            (capsule / relative).write_bytes(raw)
            manifest[relative] = launch.issuance.core.digest(raw)
        (capsule / 'issuance-sources.json').write_text(json.dumps(manifest))
    command = generated(capsule, name)
    script_index = next(index for index, item in enumerate(command) if item.endswith('.py'))
    script = capsule / 'scripts' / Path(command[script_index]).name
    harness = tmp_path / 'boundary.py'
    harness.write_text(HARNESS)
    argv = [*command[:script_index], str(harness), str(script), *command[script_index + 1:]]
    environment = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
    work = Path('/mnt/data/family-connect-work')
    package = work / 'week-successor-2b1-native-20261212/prepared-reviewed/executable_sources'
    dependencies = work / 'week-successor-2b1-native-root-20261212/dependencies'
    argv = ['docker', 'run', '--rm', '--network', 'none', '-v', str(tmp_path) + ':' + str(tmp_path),
            '-v', str(package / launch.runtime.native.RUNTIME.lstrip('/')) + ':' + launch.runtime.native.RUNTIME + ':ro',
            '-v', str(dependencies) + ':' + launch.runtime.native.PUBLIC + ':ro',
            '--entrypoint', command[0], launch.sandbox.RUNNER_IMAGE if name == 'inside' else launch.sandbox.BASE_IMAGE,
            *argv[1:]]
    result = subprocess.run(argv, env=environment, capture_output=True, timeout=30)
    assert result.returncode == 0, (command, result.stderr.decode())
    assert '-B' in command[:script_index]
    launch.runtime.verify_capsule(capsule, manifest)
    assert not list(capsule.rglob('*.pyc'))
    for extra in ('unexpected.txt', 'extra.pyc'):
        (capsule / extra).write_bytes(b'unmanifested')
        with pytest.raises(Exception, match='ISSUANCE_CAPSULE_UNMANIFESTED'):
            launch.runtime.verify_capsule(capsule, manifest)
        (capsule / extra).unlink()
