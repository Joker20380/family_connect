"""Finite emergency generation using the retained recovery primitives.

This is not an authorization provider for the automatic weekly backend.
Building a bundle and collecting a plan perform no production mutations.
"""

import argparse
import ast
import builtins
import hashlib
import json
import os
from pathlib import Path
import stat
import types


SCHEMA = "fc-emergency-owner-route-v1"
PREVIOUS_OPERATION = "recovery-20261207-120248-7f4c1fd3"
PREVIOUS_SHA = "f26b0dd7d8cd0e695b114730f5a90889e0432c33636996aee6df63b5ebada515"
PREVIOUS_ROOT = Path("/mnt/data/family-connect-work/fc-week-channel-20261207")
FROZEN = Path("/mnt/data/family-connect-work/fc-recovery-services-uidfix-20261206")
TOOLS = Path("/mnt/data/family-connect-work/fc-week-tools-20261207")
PORTS = {"nl1": 50212, "nl2": 50196}
TOOL_HASHES = {
    "fc_week_route.py": "d1a1e221c4cb3884c65bd38bf5c06aeac616b718852d406dee42859f3573c0f3",
    "fc_week_services.py": "b75ee807fc6673c34a6d48fb6d524902a85c99969278fd2d96a8758020d534cb",
    "fc_week_verify.py": "9d8498f34b3f1eaee1f687fda87a85edc492426330b46e383fd6f0208861805c",
    "fc_successor_observe.py": "1225924eafbe855fe3140000de47803beaa1d754759aa075c13c7c3f9d5e9c4e",
}


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path):
    path = Path(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and not before.st_mode & 0o022 and before.st_size <= 16 * 1024 * 1024,
                "UNSAFE_SOURCE")
        with os.fdopen(os.dup(descriptor), "rb") as stream:
            raw = stream.read(16 * 1024 * 1024 + 1)
        after = os.fstat(descriptor)
        fields = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                value.st_mtime_ns, value.st_ctime_ns)
        current = path.lstat()
        require(fields(before) == fields(after) and len(raw) == before.st_size
                and (current.st_dev, current.st_ino) == (before.st_dev, before.st_ino), "SOURCE_MOVED")
        return raw
    finally:
        os.close(descriptor)


def replace(source, old, new):
    require(source.count(old) == 1, "ADAPTER_PREIMAGE:" + old[:60])
    return source.replace(old, new, 1)


def function(source, name):
    node = next(item for item in ast.parse(source).body
                if isinstance(item, ast.FunctionDef) and item.name == name)
    return "\n".join(source.splitlines()[node.lineno - 1:node.end_lineno])


def constant(source, name):
    return next(ast.literal_eval(item.value) for item in ast.parse(source).body
                if isinstance(item, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == name for target in item.targets))


def isolated(name, path, source, imports):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    original_import = builtins.__import__

    def scoped_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in imports:
            return imports[name]
        return original_import(name, globals, locals, fromlist, level)

    module.__dict__["__builtins__"] = dict(vars(builtins), __import__=scoped_import)
    exec(compile(source, str(path), "exec"), module.__dict__)
    module.__loaded_sha256__ = digest(source.encode() if isinstance(source, str) else source)
    return module


EMERGENCY_GUARD = r'''
def emergency_transport_guard(plan,node):
 require(os.geteuid()==0,'ROOT_REQUIRED')
 require(node in ('RU','NL1','NL2'),'NODE_SCOPE')
 require(plan['schema']=='fc-emergency-owner-route-v1','EMERGENCY_SCHEMA')
 require(type(plan['created_at']) is int and type(plan['expires_at']) is int
  and 1800<=plan['expires_at']-plan['created_at']<=86400
  and plan['forward_expires_at']==plan['expires_at']-1,'EMERGENCY_WINDOW')
 require(plan['created_at']<=time.time()<plan['forward_expires_at']-300,'INSUFFICIENT_WINDOW')
 require(plan['emergency']['ports']=={'nl1':50212,'nl2':50196},'EMERGENCY_PORT_SCOPE')
 require(plan['predecessor']['operation']=='recovery-20261207-120248-7f4c1fd3'
  and plan['predecessor']['plan_sha256']=='f26b0dd7d8cd0e695b114730f5a90889e0432c33636996aee6df63b5ebada515',
  'EMERGENCY_PREDECESSOR_SCOPE')
'''

READ_PREDECESSOR = r'''
audit=carrier_path.parent
stage=json.loads(secure_read(audit/'staged.json'))
rebound=json.loads(secure_read(audit/'consumers-rebound.json'))
require(old['operation']=='recovery-20261207-120248-7f4c1fd3'
 and old['plan_sha256']=='f26b0dd7d8cd0e695b114730f5a90889e0432c33636996aee6df63b5ebada515','EMERGENCY_PREDECESSOR_SCOPE')
require(stage['operation']==old['operation'] and rebound['operation']==old['operation'],'PREDECESSOR_RECEIPT_SCOPE')
predecessor=dict(operation=old['operation'],plan_sha256=old['plan_sha256'],
 expires_at=old['expires_at'],audit=P['old_audit'],consumer_manifest_binding=binding(carrier_path),
 consumer_manifest_sha256=binding(carrier_path)['sha256'],consumer_staged_binding=binding(audit/'staged.json'),
 consumers_rebound_binding=binding(audit/'consumers-rebound.json'),load_view=old['load_view'],
 load_view_files=stage['load_view_files'],dropin_bindings=stage['dropin_bindings'])
print(json.dumps(dict(prestate=result,predecessor=predecessor,
 carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']))))
'''


def checked_sources():
    tools = {name: read(TOOLS / name) for name in TOOL_HASHES}
    require(all(digest(tools[name]) == expected for name, expected in TOOL_HASHES.items()),
            "ACCEPTED_TOOL_CHANGED")
    hashes = constant(tools["fc_week_route.py"].decode(), "COMPONENT_HASHES")
    manifest = json.loads(read(FROZEN / "SHA256.json"))
    frozen = {name: read(FROZEN / name) for name in hashes}
    require(all(manifest[name] == expected == digest(frozen[name])
                for name, expected in hashes.items()), "FROZEN_COMPONENT_CHANGED")
    require(digest(read(PREVIOUS_ROOT / "plan.json")) == PREVIOUS_SHA, "PREDECESSOR_PLAN_CHANGED")
    return tools, frozen, hashes


def make_route(route_path):
    tools, frozen, hashes = checked_sources()
    route_path = Path(route_path).absolute()
    bundle = route_path.parent
    manifest = json.loads(read(bundle / "bundle.json"))
    for name, expected in manifest["files"].items():
        require(digest(read(bundle / name)) == expected, "EMERGENCY_BUNDLE_CHANGED:" + name)
    original = frozen["fc_route_recovery.py"].decode()
    adapted = original.replace("48212", "50212").replace("48196", "50196")
    adapted = replace(adapted, "owner['ports'] == [50212, 50196]", "owner['ports'] == [49212, 49196]")
    adapted = replace(adapted,
        "config=dict(old,issued_at=stage['config']['issued_at'],expires_at=stage['config']['expires_at'],",
        "config=dict(old,ports=stage['config']['ports'],issued_at=stage['config']['issued_at'],expires_at=stage['config']['expires_at'],")
    adapted = replace(adapted, "plan['carriers'] = observed['carriers']",
        "plan['carriers'] = observed['carriers']\n    plan['predecessor'] = observed['predecessor']\n"
        "    plan['emergency'] = EMERGENCY_BINDING\n    plan['successor'] = dict(bundle=" + repr(str(FROZEN)) + ")")
    native = isolated("_fc_emergency_native", route_path, adapted, {})
    native.SCHEMA = SCHEMA
    native.OLD_AUDIT = "/root/fc-mesh-route-" + PREVIOUS_OPERATION
    native.DEFAULT_OWNER = str(PREVIOUS_ROOT / "owner-package/owner.json")
    native.CARRIER_ROOTS = {
        "root": "/var/lib/fc-profile-control/owner-control-" + PREVIOUS_OPERATION + "-root",
        "load": "/var/lib/fc-profile-control/owner-control-" + PREVIOUS_OPERATION + "-load",
        "http": "/var/lib/fc-profile-control/http-register-" + PREVIOUS_OPERATION,
    }
    native.EMERGENCY_BINDING = dict(ports=PORTS, bundle=str(bundle),
        bundle_sha256=digest(read(bundle / "bundle.json")), components=hashes,
        builder_sha256=digest(read(bundle / "emergency_owner_recovery.py")))
    native.READ_RU = replace(native.READ_RU, "'carrier-plan.private.json'", "'consumers/manifest.json'")
    native.READ_RU = replace(native.READ_RU,
        "print(json.dumps(dict(prestate=result,carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']))))",
        READ_PREDECESSOR)
    guards = constant(tools["fc_week_route.py"].decode(), "WEEK_GUARDS")
    quiet = guards[guards.index("def quiet_guard"):].replace("week_transport_guard(plan,node)",
                                                            "emergency_transport_guard(plan,node)")
    quiet = quiet.replace("expected=P.get('current_credential_operation')",
        "expected=P.get('current_credential_operation')\n"
        " if node!='RU' and expected is None:expected=plan['prestate']['RU']['transaction']['operation_id']")
    native.REMOTE_COMMON += EMERGENCY_GUARD + quiet
    imports = {"fc_route_recovery": native}
    modules = [native]
    for name in ("fc_consumer_recovery.py", "fc_renewal_recovery.py", "restore_services.py"):
        module = isolated("_fc_emergency_" + name[:-3], FROZEN / name, frozen[name], imports)
        imports[name[:-3]] = module
        modules.append(module)
    base_fresh = native._fresh
    base_load = native.load_plan

    def assert_fresh(plan):
        base_fresh(plan)
        require(plan["emergency"] == native.EMERGENCY_BINDING, "EMERGENCY_BUNDLE_SCOPE")
        for name, expected in manifest["files"].items():
            require(digest(read(bundle / name)) == expected, "EMERGENCY_BUNDLE_CHANGED:" + name)
        require(plan["predecessor"]["operation"] == PREVIOUS_OPERATION
                and plan["predecessor"]["plan_sha256"] == PREVIOUS_SHA, "EMERGENCY_PREDECESSOR_SCOPE")

    def load_plan(directory):
        plan = base_load(directory)
        require(plan["emergency"] == native.EMERGENCY_BINDING, "EMERGENCY_BUNDLE_SCOPE")
        return plan

    def load_components(path):
        require(Path(path).absolute() == FROZEN, "FROZEN_LOCATION_CHANGED")
        return tuple(modules)

    def verify_predecessor(plan):
        raise RuntimeError("EXPIRED_PREDECESSOR_NOT_A_ROLLBACK_TARGET")

    native.load_plan = load_plan
    native._fresh = assert_fresh
    native.assert_fresh = assert_fresh
    native.load_components = load_components
    native.get_route = lambda plan: native
    native.verify_predecessor = verify_predecessor
    return native


def build(directory):
    tools, frozen, hashes = checked_sources()
    directory = Path(directory).absolute()
    require(not directory.exists() and directory.parent.resolve() == directory.parent,
            "FRESH_BUNDLE_DIRECTORY_REQUIRED")
    require(os.path.ismount("/mnt/data") and str(directory).startswith("/mnt/data/family-connect-work/"),
            "LINUXDATA_REQUIRED")
    require(os.statvfs("/mnt/data").f_bavail * os.statvfs("/mnt/data").f_frsize > 12 * 1024**3,
            "STORAGE_ADMISSION")
    directory.mkdir(mode=0o700)
    builder = read(__file__)
    wrapper = ("import hashlib, importlib.util\nfrom pathlib import Path\n"
        "path=Path(__file__).with_name('emergency_owner_recovery.py')\n"
        "raw=path.read_bytes()\nassert hashlib.sha256(raw).hexdigest()==" + repr(digest(builder)) + "\n"
        "spec=importlib.util.spec_from_file_location('_emergency_builder',path)\n"
        "module=importlib.util.module_from_spec(spec)\nexec(compile(raw,str(path),'exec'),module.__dict__)\n"
        "native=module.make_route(__file__)\nglobals().update({key:value for key,value in vars(native).items() if not key.startswith('__')})\n"
        "if __name__=='__main__':main()\n").encode()
    services = tools["fc_week_services.py"].decode()
    body = function(frozen["fc_consumer_recovery.py"].decode(), "build_carriers")
    services = replace(services, function(services, "build_carriers"),
                       body.replace("schema=SCHEMA", "schema='fc-consumer-recovery-v1'"))
    services = replace(services, "MAX_WINDOW = 604800", "MAX_WINDOW = 86400")
    services = replace(services, "MAX_WINDOW = 86400", "MAX_WINDOW = 86400\nBIND_KEYS = ('path', 'sha256', 'uid', 'gid', 'mode')")
    files = {"emergency_owner_recovery.py": builder, "fc_week_route.py": wrapper,
        "fc_week_services.py": services.encode(), "fc_week_verify.py": tools["fc_week_verify.py"],
        "fc_successor_observe.py": tools["fc_successor_observe.py"]}
    for name, raw in files.items():
        compile(raw, name, "exec")
        descriptor = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    value = dict(schema=SCHEMA, files={name: digest(raw) for name, raw in files.items()},
                 retained_tools=TOOL_HASHES, retained_components=hashes, effects="NONE_BUILD_ONLY")
    descriptor = os.open(directory / "bundle.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    return value


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True)
    args = parser.parse_args()
    result = build(args.build)
    print(json.dumps(dict(result="BUILT_NOT_AUTHORIZED_OR_QUALIFIED", files=result["files"])))


if __name__ == "__main__":
    main()
