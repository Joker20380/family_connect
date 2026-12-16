"""Versioned derivative composition; frozen originals and production callers stay unchanged."""

import ast
import hashlib
import inspect
from pathlib import Path
import textwrap

from scripts import owner_week_login_adapter as original
from scripts import owner_week_command_acceptance as native
from scripts import owner_week_login_contract as contract
from scripts import owner_week_login_systemd_probe as probe
from scripts.owner_week_login_invariance_review import require
from scripts import owner_week_login_invariance_review as review
from scripts import owner_week_login_lifecycle as lifecycle


def replace_once(source, before, after):
    require(source.count(before) == 1, 'DERIVATIVE_PREIMAGE')
    return source.replace(before, after, 1)


def provenance():
    require(hashlib.sha256(Path(original.__file__).read_bytes()).hexdigest() ==
            'cdb83fe77e9d90bb6f71fccc68272769613122504850b735f964ce1fb8249135' and
            hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest() ==
            '57bd00d2ebb3cd0cadd429f3f34e3d28871010c263f41206dd497ba44a8b677f', 'FROZEN_DERIVATION_INPUT_CHANGED')
    return dict(schema=contract.SCHEMA, production_admission=False,
        sources={module.__name__: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                 for module in (original, native, contract, probe, review, lifecycle)},
        adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def render(accepted, plan, config_sha256):
    source = original.render(accepted, plan, config_sha256).decode()
    probe_source = Path(probe.__file__).read_text()
    insert = ("R3_SCHEMA = " + repr(contract.SCHEMA) + '\nR3_PROVENANCE = ' + repr(provenance()) +
              "\nR3_PROBE = {'__name__': '_bound_login_reader'}\nexec(" + repr(probe_source) +
              ", R3_PROBE)\n" + contract.CLIENT + '\n')
    source = replace_once(source, 'def r1_owner_process():', insert + 'def r1_owner_process():')
    tree = ast.parse(source)
    node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'r1_owner_process')
    lines = source.splitlines(keepends=True)
    lines[node.lineno-1] = 'def r3_launch_process():\n'
    lines[node.end_lineno:node.end_lineno] = [
        "\ndef r1_owner_process():\n if os.environ.get('FC_LOGIN_CONTRACT_ROLE')=='reader':return r3_process()\n"
        " require(__name__=='__main__' and os.environ.get('INVOCATION_ID'),'LOGIN_PROCESS_CONTEXT')\n"
        " return r3_launch_process()\n"]
    source = ''.join(lines)
    substitutions = {
        'def install():\n    plan, config = accepted_inputs()':
            "def install():\n    plan, config = accepted_inputs()\n    r3_witness('begin')",
        "    require(running(after) and all(after.get(key) == before.get(key)\n"
        "            for key in ('MainPID', 'InvocationID', 'ExecStart')), 'LIVE_OWNER_CHANGED_DURING_INSTALL')":
            "    require(running(after), 'LIVE_OWNER_CHANGED_DURING_INSTALL')\n    r3_witness('install-finish')",
        'def r2_catalog_prestate():\n paths=r2_paths();resources=':
            "def r2_catalog_prestate():\n proof=r3_witness('prestate')\n paths=r2_paths();resources=",
        "record=dict(schema='fc-owner-login-resources-v1',operation=OPERATION,plan_sha256=PLAN_SHA,":
            "record=dict(schema=R3_SCHEMA,owner_contract=proof,operation=OPERATION,plan_sha256=PLAN_SHA,",
        " require(all(owner.get(key)==intent['owner'].get(key) for key in ('MainPID','InvocationID','ExecStart')),\n"
        "  'LOGIN_CATALOG_OWNER_CHANGED')":
            " proof=r3_witness('catalog-finish')\n require(intent['schema']==R3_SCHEMA,'LOGIN_CATALOG_VERSION')",
        ' record=dict(operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,expires_at=EXPIRY,':
            ' record=dict(schema=R3_SCHEMA,owner_contract=proof,operation=OPERATION,plan_sha256=PLAN_SHA,config_sha256=CONFIG_SHA,expires_at=EXPIRY,',
        " result.update(resource_catalog=record,resource_catalog_binding=binding(root/'resources.json'),":
            " proof=r3_witness('read-status' if os.environ.get('FC_LOGIN_CONTRACT_ROLE')=='reader' else 'install-status')\n"
            " require(record['schema']==intent['schema']==R3_SCHEMA,'LOGIN_CATALOG_VERSION')\n"
            " result.update(owner_contract=proof,resource_catalog=record,resource_catalog_binding=binding(root/'resources.json'),",
    }
    for before, after in substitutions.items():
        source = replace_once(source, before, after)
    compile(source, '<login-v3-source-offline>', 'exec')
    return source.encode()


def acceptance_method():
    source = textwrap.dedent(inspect.getsource(native.NativeCommandAcceptance.login))
    source = replace_once(source,
        "all(owner[key] == original['owner'][key] for key in ('MainPID', 'InvocationID', 'ExecStart'))",
        'self.login_contract.verify_readback(command, observed)')
    namespace = dict(vars(native))
    exec(compile(source, '<derived-login-v3-acceptance>', 'exec'), namespace)
    namespace['login'].source_sha256 = hashlib.sha256(source.encode()).hexdigest()
    return namespace['login']


class BoundLoginAcceptance(native.NativeCommandAcceptance):
    login = acceptance_method()

    def __init__(self, *arguments, login_contract, **keywords):
        require(type(login_contract) is contract.LifetimeController, 'TRUSTED_LIFETIME_CONTROLLER_REQUIRED')
        self.login_contract = login_contract
        super().__init__(*arguments, **keywords)
        self.source_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    def verify(self, command, intent, evidence, now):
        require(command.stage == 'PREPARE_LOGIN_LAUNCHER', 'LOGIN_ONLY_SOURCE_CANDIDATE')
        require(self.login_contract.mode == self.controller_mode, 'LOGIN_ACCEPTANCE_MODE_MISMATCH')
        require(not self.login_contract.consumed and self.login_contract.failure is None,
                'UNKNOWN_OR_CONSUMED_NO_REPLAY')
        try:
            result = super().verify(command, intent, evidence, now)
            result.update(schema=contract.SCHEMA, qualification=self.qualification,
                          production_admission=False, full_r2_acceptance=False,
                          acceptance_source_sha256=self.source_sha256,
                          acceptance_method_sha256=type(self).login.source_sha256)
            return result
        except Exception as error:
            self.login_contract.refuse(error)
            raise


class SourceOfflineAcceptance(BoundLoginAcceptance):
    controller_mode = 'SOURCE_OFFLINE'
    qualification = 'SOURCE_OFFLINE_ONLY'


class DisposableComponentAcceptance(BoundLoginAcceptance):
    controller_mode = 'DISPOSABLE_COMPONENT'
    qualification = 'DISPOSABLE_COMPONENT_READBACK_NOT_FULL_R2'

    def verify(self, command, intent, evidence, now):
        from scripts.owner_week_login_binding import DisposableLoginContext
        context = self.login_contract.execution_context
        require(type(context) is DisposableLoginContext and context.collect_ns == self.login_contract.collect_ns,
                'LOGIN_DISPOSABLE_ACCEPTANCE_CONTEXT')
        context.check()
        result = super().verify(command, intent, evidence, now)
        context.check()
        return result


LOGIN_READBACK = native.LOGIN_READBACK


def readback_request(path):
    return dict(script=str(path), source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
