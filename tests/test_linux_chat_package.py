import ast
import subprocess
import sys

from scripts.package_linux import assemble_bundle, audit, LEGACY_TAR, ROOT


def test_every_module_of_the_window_is_in_the_package(tmp_path):
    """A module that is left out takes the chats away without an error: the window simply opens without them."""
    bundle, desktop = tmp_path / 'bundle', ROOT / 'clients/desktop'
    assemble_bundle(bundle)
    packed = {path.stem for path in (bundle / 'clients/desktop').glob('*.py')}
    ours = {path.stem for path in desktop.glob('*.py')}
    for name in packed:
        for node in ast.walk(ast.parse((desktop / (name + '.py')).read_text())):
            wanted = [item.name for item in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
            assert set(wanted) & ours <= packed, (name, wanted)
    assert 'messenger_look' in packed and not {name for name in packed if name.endswith('_check')}
    for name, source in (('Roboto.txt', 'fonts/roboto-LICENSE.txt'), ('maps-NOTICE.txt', 'maps/NOTICE.txt')):
        assert (bundle / 'licenses' / name).read_bytes() == (ROOT / 'clients/assets' / source).read_bytes()


def test_new_chat_runtime_closure_and_legacy_shape(tmp_path):
    bundle = tmp_path / 'bundle'
    assemble_bundle(bundle)
    audit(bundle)
    assert len(LEGACY_TAR) == 6
    assert (bundle / 'messenger/admission.py').is_file()
    assert (bundle / 'messenger/support.py').is_file()
    # Every module of the second core except its benchmark, and nothing else from that directory.
    assert sorted(path.name for path in (bundle / 'messenger/v2').iterdir()) == sorted(
        path.name for path in (ROOT / 'messenger/v2').glob('*.py') if path.name != 'bench.py')
    assert (bundle / 'provisioning/chat_audio.py').is_file()
    assert (bundle / 'clients/desktop/chat_voice.py').is_file()
    assert (bundle / 'clients/desktop/chat_notifications.py').is_file()
    assert (bundle / 'clients/desktop/chat_daemon.py').is_file()
    assert (bundle / 'clients/desktop/messenger_window.py').is_file()
    assert (bundle / 'clients/desktop/messenger_widgets.py').is_file()
    assert (bundle / 'clients/desktop/messenger_look.py').is_file()
    # The Meshtastic device: its connection in the service and its screen in the window.
    assert (bundle / 'provisioning/chat_radio.py').is_file()
    assert (bundle / 'clients/desktop/messenger_radio.py').is_file()
    assert (bundle / 'clients/desktop/chat_announcements.py').is_file()
    assert (bundle / 'provisioning/chat_client.py').is_file()
    assert (bundle / 'provisioning/chat_rpc.py').is_file()
    assert (bundle / 'provisioning/chat_admin.py').is_file()
    assert (bundle / 'provisioning/chat_events.py').is_file()
    assert (bundle / 'provisioning/chat_bridge.py').is_file()
    assert (bundle / 'provisioning/chat_bridge_protocol.py').is_file()
    assert (bundle / 'provisioning/chat_direct.py').is_file()
    assert (bundle / 'provisioning/support.py').is_file()
    assert (bundle / 'provisioning/support_client.py').is_file()
    assert (bundle / 'clients/desktop/support_daemon.py').is_file()
    assert (bundle / 'VERSION').read_text().strip() == '0.2.11'
    assert 'LGPL-2.1' in (bundle / 'licenses/audio-runtime-notices.txt').read_text()
    assert (bundle / 'licenses/LXMF.txt').read_text().startswith('Reticulum License')
    for path in bundle.rglob('*.py'):
        ast.parse(path.read_text())
    script = ('import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
              'sys.path.insert(0,str(Path(sys.argv[1])/"clients/desktop"));'
              'from provisioning.chat_owner import ChatOwner;'
              'from provisioning.chat_bridge import ChatBridge;'
              'from provisioning.chat_direct import DirectBridge;'
              'from provisioning.chat_mailbox import ExistingExitMailbox;'
              'from provisioning.support_client import SupportClient;'
              'import support_daemon;from support_daemon import SupportSession;'
              'from chat_daemon import ChatService;'
              'from messenger.admission import message;'
              'from messenger.v2.local import LocalChat;'
              'assert sys.modules[ChatOwner.__module__].LocalChat is LocalChat;'
              'assert "LXMF" not in sys.modules and "messenger.local" not in sys.modules;'
              'assert ChatOwner.__module__=="provisioning.chat_owner";'
              'assert Path(sys.modules[ChatBridge.__module__].__file__).is_relative_to(sys.argv[1]);'
              'assert ExistingExitMailbox.ROUTES==("SYSTEM","EXISTING_EXIT");'
              'assert DirectBridge.ROUTE=="DIRECT";'
              'assert Path(sys.modules[DirectBridge.__module__].__file__).is_relative_to(sys.argv[1]);'
              'assert support_daemon.version_info(sys.argv[1])==("0.2.11",2011);'
              'assert Path(support_daemon.__file__).is_relative_to(sys.argv[1]);'
              'assert Path(sys.modules[SupportClient.__module__].__file__).is_relative_to(sys.argv[1]);'
              'assert Path(sys.modules[ChatService.__module__].__file__).is_relative_to(sys.argv[1]);'
              'assert SupportSession(None,lambda: {},2011).status()["enabled"] is False;'
              'assert sys.argv[1] in __import__("provisioning").__file__;'
              'assert sys.argv[1] in __import__("messenger").__file__')
    result = subprocess.run([sys.executable, '-c', script, str(bundle)], cwd=tmp_path,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    # The messenger works from the bundle alone: account, contact, a message there and its receipt back,
    # registration proof, a setting, the screens' reads. Modules that load on first use are found here.
    result = subprocess.run([sys.executable, '-c', FLOW, str(bundle), str(tmp_path / 'accounts')], cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


FLOW = '''
import base64, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from messenger.v2.local import LocalChat

def carry(source, target):
    core = source._core
    for ident in core.server_pending():
        if core.store.outbox_entry(ident) is not None:
            token = core.begin_attempt(ident)
            target._core.receive(core.blob(ident, token))
            core.finish_attempt(ident, token, relayed=True)

root = Path(sys.argv[2])
root.mkdir(mode=0o700)
alice = LocalChat(root / "alice", os.urandom(32), create=True, platform="linux", version=2011, settings=("desktop-voice-v1",))
bob = LocalChat(root / "bob", os.urandom(32), create=True, platform="linux", version=2011)
first, second = alice.profile(), bob.profile()
alice.trust_contact(second["public"], second["fingerprint"])
bob.trust_contact(first["public"], first["fingerprint"])
challenge = base64.b64encode(os.urandom(32)).decode()
assert len(alice.enrollment_proof("ab" * 16, challenge)["chat_signature"]) == 128
sent = alice.queue(second["address"], "from the bundle")
carry(alice, bob)
carry(bob, alice)
assert [item["text"] for item in bob.inbox()] == ["from the bundle"]
assert bob.conversations()[0]["unread"] == 1
assert alice.page(second["address"])["messages"][0]["status"] == "recipient_stored"
assert alice.history(second["address"], offset=0, limit=50)["messages"][0]["id"] == sent
alice.save_setting("desktop-voice-v1", {"mode": 16, "confirmed": []})
assert alice.setting("desktop-voice-v1")["mode"] == 16
assert alice.accept_events([]) is not None and alice.service_events() == []
for chat in (alice, bob):
    chat.close()
assert all(Path(module.__file__).is_relative_to(sys.argv[1]) for name, module in sys.modules.items()
           if name.split(".")[0] in ("messenger", "provisioning") and getattr(module, "__file__", None))
'''
