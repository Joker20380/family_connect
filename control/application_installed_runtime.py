"""Cold-runtime unit staging for an otherwise runtime-free, declared installation target."""
import hashlib
from pathlib import Path

from control.application_installed_arm import path_name
from control.capture_native import require
from control.capture_native import require
from control.docker_cold import boot, digest

PREFIX = 'fc-installed-runtime'
LEGACY = ('docker.service','docker.socket','containerd.service')


def render(source, python, runtime):
    source, python, runtime = map(lambda value: str(path_name(str(value))), (source,python,runtime))
    entry = (python+' -I -B -c "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));'
             'runpy.run_module(\'control.docker_boot\',run_name=\'__main__\')" '+source+' --root '+runtime+' --mode ')
    common = '[Service]\nWorkingDirectory='+source+'\nEnvironment=PYTHONDONTWRITEBYTECODE=1\nUMask=0077\n'
    return {
        'fccold.slice':'[Unit]\nDescription=FC mandatory runtime domain\n[Slice]\n',
        PREFIX+'-prepare.service':'[Unit]\nBefore='+PREFIX+'-policy.service '+PREFIX+'.service\n'+common+
            'Type=oneshot\nRemainAfterExit=yes\nExecStartPre='+python+' -I -B '+source+
            '/control/application_installed_bootstrap.py --contract /etc/fc-installed/application.json\n'+
            'ExecStart='+entry+'prepare\nTimeoutStartSec=25\n',
        PREFIX+'-policy.service':'[Unit]\nRequires='+PREFIX+'-prepare.service\nAfter='+PREFIX+'-prepare.service\n'+
            'Before='+PREFIX+'.service\n'+common+'Type=simple\nRestart=no\nTimeoutStopSec=10\n'+
            'ExecStartPre=/usr/bin/mkdir -p /run/docker/plugins\nExecStart='+entry+'policy\n',
        PREFIX+'.service':'[Unit]\nRequires='+PREFIX+'-policy.service\nAfter='+PREFIX+'-policy.service\n'+common+
            'Type=simple\nRestart=no\nDelegate=yes\nKillMode=control-group\nTimeoutStopSec=15\n'+
            'ExecStartPre=/usr/bin/mkdir -p /sys/fs/cgroup/fccold.slice\nExecStart='+entry+'runtime\n',
        **{name+'.d/10-fc-installed-interlock.conf':'[Unit]\nConditionPathExists=/run/fc-no-legacy-runtime-authority\n'
           for name in LEGACY},
    }


def blueprint(contract, support, unit_root=Path('/etc/systemd/system')):
    require(contract['socket'] == '/run/fc-installed-docker.sock','INSTALLED_RUNTIME_SOCKET')
    require(not Path('/run/fc-no-legacy-runtime-authority').exists(),'INSTALLED_LEGACY_AUTHORITY_PRESENT')
    source = Path(support['source'])
    engine = Path('/usr/bin/dockerd')
    planned = render(source,support['python'],contract['runtime'])
    files = [*sorted(source.rglob('*.py')),engine]
    sources = {str(path):digest(path) for path in files}
    sources.update({str(unit_root/name):hashlib.sha256(value.encode()).hexdigest() for name,value in planned.items()})
    protected = set()
    for member in contract['containers'].values():
        for bind in member['spec']['HostConfig'].get('Binds',[]):
            protected.add(str(path_name(bind.split(':',1)[0])))
    require(protected and len(protected) <= 32,'INSTALLED_PROTECTED_MAPPINGS')
    value = dict(schema=1,mode='fresh-root-every-boot',armed_boot=boot(),
        legacy_root='/var/lib/docker',engine=str(engine),engine_sha256=digest(engine),parent='fccold.slice',
        socket=contract['socket'],pidfile='/run/fc-installed-runtime.pid',protected=sorted(protected),
        forbidden_runtime_sockets=['/run/docker.sock','/run/containerd/containerd.sock'],sources=sources,
        bridges=contract['bridges'],publisher=contract['containers']['publisher'],
        configuration={'hosts':['unix://'+contract['socket']],'exec-root':'/run/fc-installed-engine',
            'pidfile':'/run/fc-installed-runtime.pid','bridge':'none','iptables':True,'ip6tables':True,
            'userland-proxy':False,'storage-driver':'overlayfs','features':{'containerd-snapshotter':True},
            'live-restore':False,'exec-opts':['native.cgroupdriver=systemd']})
    return value,planned
