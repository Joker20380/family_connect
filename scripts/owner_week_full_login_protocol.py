"""Full-disposable v4 protocol; component v3 implementation is an immutable preimage."""

import base64
import inspect
import os
from pathlib import Path
import subprocess

from scripts import owner_week_login_contract as lifetime
from scripts import owner_week_login_contract_adapter as derivative
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


SCHEMA = 'fc-full-disposable-login-v4'
NAMESPACE = 'family-connect-full-disposable-login-v4'
PRINCIPAL = 'full-disposable-login-controller'


def signature_verify(public, signature, body, namespace=NAMESPACE, principal=PRINCIPAL):
    words = public.decode('ascii').strip().split()
    core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'FULL_LOGIN_PUBLIC_KEY')
    descriptors = []
    try:
        for name, raw in [('signers', (principal+' namespaces="'+namespace+'" '+' '.join(words[:2])+'\n').encode()),
                          ('signature', signature)]:
            descriptor = os.memfd_create('fc-login-'+name, os.MFD_CLOEXEC)
            descriptors.append(descriptor)
            os.write(descriptor, raw)
            os.lseek(descriptor, 0, os.SEEK_SET)
        result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'verify', '-f', '/proc/self/fd/'+str(descriptors[0]),
            '-I', principal, '-n', namespace, '-s', '/proc/self/fd/'+str(descriptors[1])], input=core.canonical(body),
            capture_output=True, pass_fds=descriptors, timeout=10)
        core.require(result.returncode == 0, 'FULL_LOGIN_SIGNATURE_NOT_VERIFIED')
    finally:
        for descriptor in descriptors:
            os.close(descriptor)


def sign(key, body):
    result = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(key), '-n', NAMESPACE],
        input=core.canonical(body), capture_output=True, timeout=10)
    core.require(result.returncode == 0, 'FULL_LOGIN_SIGNING_UNKNOWN')
    return base64.b64encode(result.stdout).decode('ascii')


def controller_source():
    source = inspect.getsource(lifetime.LifetimeController)
    replace = derivative.replace_once
    begin = source.index("        require(mode in ('SOURCE_OFFLINE', 'DISPOSABLE_COMPONENT')")
    end = source.index('        self.mode, self.execution_context', begin)
    source = source[:begin] + """        from scripts.owner_week_full_login import FullContext
        require(mode == 'FULL_DISPOSABLE_V4' and type(execution_context) is FullContext,
                'FULL_LOGIN_CONTEXT_REQUIRED')
        execution_context.controller_scope(binding, collect_ns)
""" + source[end:]
    source = replace(source, 'class LifetimeController:', 'class FullLifetimeController:')
    source = replace(source, "hashlib.sha256(Path(__file__).read_bytes()).hexdigest()", "hashlib.sha256(Path(full_source_file).read_bytes()).hexdigest()")
    source = replace(source, "self.address = str(self.directory / 'lifetime.sock')",
        "self.address = '\\0fc-login-witness-' + hashlib.sha256(str(self.directory).encode()).hexdigest()[:32]")
    source = replace(source, "sequences = dict(installer=['begin', 'prestate', 'install-finish', 'catalog-finish', 'install-status'],\n                         reader=['read-status', 'read-process'])",
        "sequences = dict(installer=['begin', 'prestate', 'install-finish', 'catalog-finish', 'install-status']\n"
        "            if len(self.sequence) <= 5 else list(self.sequence), reader=['read-status', 'read-process'])\n"
        "        require(role != 'installer' or not self.sequence, 'FULL_LOGIN_INSTALL_NO_REPLAY')\n"
        "        self.cycle = len(self.sequence)")
    source = replace(source, "self.directory / ('witness-' + stage + '.json')",
        "self.directory / ('witness-' + str(len(self.sequence)) + '-' + stage + '.json')")
    for suffix in ('intent', 'result', 'finalization'):
        source = replace(source, "role + '."+suffix+".json'", "role + '-' + str(self.cycle) + '."+suffix+".json'")
    source = replace(source, '(self.collect_ns + DEADLINE_NS - time.monotonic_ns()) / 1e9',
        'self.execution_context.remaining(role)')
    source = replace(source, '(self.collect_ns+DEADLINE_NS-time.monotonic_ns())/1e9',
        'self.execution_context.remaining(role)')
    source = replace(source, 'FC_LOGIN_CONTRACT_SOCKET=self.address,',
        "FC_LOGIN_CONTRACT_SOCKET='@'+self.address[1:],")
    source = replace(source, "return validate(self.expected, self.before, value, action_ns=self.action_ns,\n            now_ns=time.monotonic_ns(), now_wall=time.time(), collect_ns=self.collect_ns)",
        "return validate_live(self, value)")
    source = replace(source, '        self.consumed = True\n        return True',
        "        self.last_verified = digest(observed)\n        return True")
    source = replace(source, 'if not self.consumed and self.failure is None:',
        "if not getattr(self, 'last_verified', None) and self.failure is None:")
    return source


def validate_live(controller, value):
    context = controller.execution_context
    context.current()
    arguments = dict(action_ns=controller.action_ns, now_ns=lifetime.time.monotonic_ns(),
        now_wall=lifetime.time.time(), collect_ns=controller.collect_ns)
    validator = post_switch_validate if context.switched() else pre_switch_validate
    return validator(controller.expected, controller.before, value, **arguments)


_post_source = derivative.replace_once(inspect.getsource(lifetime.validate),
    'and now_ns - collect_ns < DEADLINE_NS', 'and before[\'started_monotonic_ns\'] - collect_ns < DEADLINE_NS')
_pre_namespace = dict(vars(lifetime), SCHEMA=SCHEMA)
exec(compile(inspect.getsource(lifetime.validate), '<full-login-pre-switch-validator>', 'exec'), _pre_namespace)
pre_switch_validate = _pre_namespace['validate']
_post_namespace = dict(vars(lifetime), SCHEMA=SCHEMA)
exec(compile(_post_source, '<full-login-post-switch-validator>', 'exec'), _post_namespace)
post_switch_validate = _post_namespace['validate']
_controller_namespace = dict(vars(lifetime), full_source_file=__file__, validate_live=validate_live, SCHEMA=SCHEMA)
exec(compile(controller_source(), '<full-login-lifetime-v4>', 'exec'), _controller_namespace)
FullLifetimeController = _controller_namespace['FullLifetimeController']


def render(accepted, plan, config_sha256):
    source = derivative.render(accepted, plan, config_sha256).decode()
    source = derivative.replace_once(source, 'R3_SCHEMA = '+repr(lifetime.SCHEMA), 'R3_SCHEMA = '+repr(SCHEMA))
    source = derivative.replace_once(source, "channel.connect(os.environ['FC_LOGIN_CONTRACT_SOCKET'])",
        "channel.connect('\\0'+os.environ['FC_LOGIN_CONTRACT_SOCKET'][1:])")
    source = derivative.replace_once(source,
        "R3_PROVENANCE['sources']['scripts.owner_week_login_contract']",
        repr(core.digest(Path(__file__).read_bytes())))
    compile(source, '<full-login-derived-v4>', 'exec')
    return source.encode()


def provenance():
    return dict(schema=SCHEMA, component=derivative.provenance(),
        protocol_source_sha256=core.digest(Path(__file__).read_bytes()),
        controller_sha256=core.digest(controller_source().encode()),
        post_switch_validator_sha256=core.digest(_post_source.encode()),
        acceptance_method_sha256=derivative.BoundLoginAcceptance.login.source_sha256)
