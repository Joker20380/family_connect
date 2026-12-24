"""Build a disposable local authenticated worker; never a release artifact."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[3]


def with_imports(text, *packages):
    """Import what an addition needs. The source may import some of it itself."""
    before, opening, after = text.partition('import (')
    if not opening:
        raise ValueError('Expected an import block')
    present = after.partition(')')[0]
    missing = ''.join(f'\n "{package}"' for package in packages if f'"{package}"' not in present)
    return before + opening + missing + after


def session_overlay(text):
    signature = 'func openDirectoryWithTransport(ctx context.Context, raw []byte, directory bootstrap.Directory, network *underlay.Network, event func(string), transport *PacketTransport) (*Session, error) {'
    if text.count(signature) != 1:
        raise ValueError('Expected the single common directory/transport boundary')
    text = with_imports(text, 'os', 'net/netip')
    return text.replace(signature, signature + '\n return l021Open(ctx, raw)\n}\n\n' +
                        signature.replace('openDirectoryWithTransport(', 'unusedProductionDirectoryWithTransport('))


def gateway_overlay(text):
    return with_imports(text, 'time') + '\n' + (ROOT / 'tests/fixtures/mesh_combined/broker.go.txt').read_text()


def build(go, output, xray_source):
    sys.path.insert(0, str(ROOT))
    from scripts.build_desktop_mesh import XRAY_REVISION, PATCH_SHA256, digest
    output.mkdir(parents=True, exist_ok=False)
    patch = ROOT / 'clients/mesh/xray-packet-boundary.patch'
    assert digest(patch) == PATCH_SHA256
    archive = output / 'xray.tar'
    subprocess.run(['git', '-C', str(xray_source), 'archive', '--format=tar', '-o', str(archive), XRAY_REVISION], check=True)
    xray = output / 'xray'
    xray.mkdir()
    with tarfile.open(archive) as bundle:
        bundle.extractall(xray, filter='data')
    subprocess.run(['git', 'apply', str(patch)], cwd=xray, check=True,
                   env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(output)))
    source = ROOT / 'carrier/wholedevice/session.go'
    text = session_overlay(source.read_text())
    replacement = output / 'session.go'
    replacement.write_text(text + '\n' + Path(__file__).with_name('session.go.txt').read_text())
    overlay = output / 'overlay.json'
    owner = ROOT / 'carrier/restrictedchat/owner.go'
    owner_text = owner.read_text()
    for operation in ('owner.active++', 'owner.active--'):
        assert owner_text.count(operation) == 1
        owner_text = owner_text.replace(operation, operation + '\n wholedevice.L021Event(fmt.Sprintf("leases:%d", owner.active))')
    owner_replacement = output / 'owner.go'
    owner_replacement.write_text(owner_text)
    coordinator = ROOT / 'carrier/restrictedowner/owner.go'
    coordinator_text = with_imports(coordinator.read_text(), 'net', 'os', 'encoding/json', 'io')
    coordinator_text = coordinator_text.replace('close(owned.done)\n\tmanager.mu.Unlock()',
        'close(owned.done)\n\tmanager.mu.Unlock()\n l021Drained()')
    coordinator_text += '''
func l021Drained() {
 connection, err := net.DialTimeout("tcp", os.Getenv("FC_L021_EVENTS"), time.Second)
 if err != nil { panic(err) }
 defer connection.Close()
 connection.SetDeadline(time.Now().Add(15*time.Second))
 json.NewEncoder(connection).Encode(map[string]string{"event":"drained"})
 var reply [1]byte
 if _, err := io.ReadFull(connection, reply[:]); err != nil { panic(err) }
}
'''
    coordinator_replacement = output / 'coordinator.go'
    coordinator_replacement.write_text(coordinator_text)
    gateway = ROOT / 'carrier/roombroker/gateway.go'
    gateway_replacement = output / 'gateway.go'
    gateway_replacement.write_text(gateway_overlay(gateway.read_text()))
    overlay.write_text(json.dumps({'Replace': {str(source): str(replacement), str(owner): str(owner_replacement),
                                               str(coordinator): str(coordinator_replacement), str(gateway): str(gateway_replacement)}}))
    module = output / 'fixture.mod'
    module.write_text((ROOT / 'clients/mesh/go.mod').read_text().replace('../../carrier', str(ROOT / 'carrier')))
    with module.open('a') as destination:
        destination.write('\nreplace github.com/xtls/xray-core => ' + str(xray) + '\n')
    module.with_suffix('.sum').write_bytes((ROOT / 'clients/mesh/go.sum').read_bytes())
    environment = dict(os.environ, CGO_ENABLED='1', GOTOOLCHAIN='local', GOWORK='off')
    subprocess.run([go, 'build', '-race', '-buildvcs=false', '-overlay=' + str(overlay), '-modfile=' + str(module),
                    '-ldflags=-checklinkname=0', '-o', str(output / 'fc-mesh-fixture'), './cmd/fc-mesh'],
                   cwd=ROOT / 'clients/mesh', env=environment, check=True)
    (output / 'fixture-build.json').write_text(json.dumps(dict(
        kind='current-source-test-overlay-not-release',
        source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        source_tree=subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=ROOT, text=True).strip(),
        go=subprocess.check_output([go, 'version'], text=True).strip(),
        xray_revision=XRAY_REVISION, patch_sha256=PATCH_SHA256,
        binary_sha256=digest(output / 'fc-mesh-fixture'),
        overlays={str(Path(original).relative_to(ROOT)): dict(source_sha256=digest(Path(original)),
                  overlay_sha256=digest(Path(replaced))) for original, replaced in
                  json.loads(overlay.read_text())['Replace'].items()}), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--go', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--xray', type=Path, required=True)
    arguments = parser.parse_args()
    build(arguments.go, arguments.out.resolve(), arguments.xray.resolve())
