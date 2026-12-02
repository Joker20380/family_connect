import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from scripts import control_ha_support_settlement as settlement
from scripts import control_ha_support_replace as replacement
from scripts.control_ha_initial import save


def verify_root_stage():
    assert os.geteuid() == 0 and os.environ.get('FC_TEST_ROOT_SETTLEMENT') == '1'
    with tempfile.TemporaryDirectory(prefix='fc-settlement-root-', dir='/tmp') as temporary:
        root = Path(temporary)
        root.chmod(0o755)
        participant = root/'participant'
        participant.mkdir(mode=0o700)
        os.chown(participant, 997, 980)
        recovery = root/'control'
        recovery.mkdir(mode=0o700)
        save(recovery/'plan.json', dict(observed=dict(local=dict(binding={'stage_fixture': True}))))
        previous = SimpleNamespace(participant=participant, baseline_variant=None,
            plan=dict(uid=997, gid=980, artifact='/not-executed/archive', baseline='/not-executed/baseline',
                      baseline_pins={}, gate='/not-executed/gate', gate_pins={}))
        old_umask = os.umask(0o077)
        try:
            directory = settlement.stage(previous, recovery, 'a'*64, {})
        finally:
            os.umask(old_umask)
        before = {path.name: (settlement.checksum(path), path.stat().st_ino, path.stat().st_mtime_ns)
                  for path in directory.iterdir()}
        assert settlement.stage(previous, recovery, 'a'*64, {}, create=False) == directory
        assert before == {path.name: (settlement.checksum(path), path.stat().st_ino, path.stat().st_mtime_ns)
                          for path in directory.iterdir()}
        code = ('import hashlib,json,os;from pathlib import Path;'
                'root=Path(os.environ["FIXTURE_DIRECTORY"]);'
                'assert os.geteuid()==997 and os.getegid()==980;'
                'print(json.dumps({path.name:hashlib.sha256(path.read_bytes()).hexdigest() '
                'for path in root.iterdir()}))')
        result = subprocess.check_output([sys.executable, '-I', '-B', '-c', code], user=997, group=980,
            extra_groups=[], env=dict(os.environ, FIXTURE_DIRECTORY=str(directory)), text=True, timeout=10)
        assert json.loads(result) == {name: value[0] for name, value in before.items()}
        assert not (directory/'ready.json').exists()
        assert not (directory/'terminal.json').exists()
        from scripts.control_ha_initial import private
        try:
            private(directory, directory=True)
        except ValueError as error:
            assert str(error) == 'INITIAL_PATH_OWNER'
        else:
            raise AssertionError('Initial owner guard was relaxed')
        assert settlement.checksum(directory/'admission.py') == settlement.checksum(replacement.admission.__file__)


@unittest.skipUnless(os.geteuid() == 0 and os.environ.get('FC_TEST_ROOT_SETTLEMENT') == '1',
                     'explicit isolated root staging fixture required')
class RootStage(unittest.TestCase):
    def test_service_owned_companion_without_initial_owner_relaxation(self):
        verify_root_stage()


if __name__ == '__main__':
    unittest.main()
