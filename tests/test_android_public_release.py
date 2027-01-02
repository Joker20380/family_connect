import base64
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from scripts.client_ci_scope import platforms


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('android_audio', ROOT / 'clients/android/audio/build.py')
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)


def test_android_changes_do_not_start_desktop_suites():
    assert platforms(['clients/android/app/build.gradle', 'pilot/android-restricted/build.py']) == {
        'android': True, 'windows': False, 'linux': False}
    assert platforms(['tests/test_android_public_release.py']) == {
        'android': True, 'windows': False, 'linux': False}
    assert all(platforms(['carrier/wholedevice/session.go']).values())
    assert not any(platforms(['docs/STATUS.md']).values())
    for path in ('tests/check_friends_configuration_android.py', 'tests/fixtures/friends_configuration/ConfigurationAccessTest.java'):
        assert platforms([path]) == {'android': True, 'windows': False, 'linux': False}


def test_android135_candidate_keeps_test_seam_disabled_and_requires_native_provenance():
    gradle = (ROOT / 'clients/android/app/build.gradle').read_text()
    assert 'versionCode 135' in gradle and "versionName '0.1.18-beta135'" in gradle
    assert "withBuildType('friends')) { builder -> builder.minSdk = 27 }" in gradle
    assert "buildConfigField 'boolean', 'PROVISIONING_TEST_SEAM', 'false'" in gradle
    assert 'src/provisioningResearch' not in gradle
    assert 'verifyFriendsRestrictedInputs' in gradle
    assert '--check-generated' in gradle
    assert 'file(restrictedDirectory).absolutePath' in gradle
    assert '--native-source-commit' in gradle


def test_android120_field_entry_matches_canonical_nl1_not_retired_gateway():
    from control_plane.apps.console.collector import SOURCES
    manifest = json.loads((ROOT / 'deploy/friends/restricted/cold-provision-deployment.json').read_text())
    binding = manifest['binding']
    assert manifest['node'] == binding['logical_gateway'] == 'nl-amsterdam-1'
    assert manifest['entry_host'] == SOURCES[manifest['node']]['host'] == '185.10.158.212'
    assert manifest['entry_host'] != binding['retired_host_not_an_alias'] == '186.246.45.246'
    assert SOURCES['gateway-nl']['host'] is None
    assert manifest['entry_host'] != SOURCES['nl-amsterdam-2']['host']
    receipt = json.loads((ROOT / binding['evidence']).read_text())
    assert receipt['catalogs'][0]['sha256'] == binding['routing_catalog_sha256']
    assert receipt['catalogs'][2]['sha256'] == binding['routing_forward_rollback_sha256']
    assert receipt['fresh_live_verification'] == 'NOT_RUN'
    assert 'never copy a key' in binding['identity_rule']


def test_signaling_read_classes_match_and_only_describe_what_happened():
    native = (ROOT / 'carrier/sessiontrace/trace.go').read_text()
    android = ROOT / 'clients/android/app/src/main/java/com/familyconnect/app'
    java = (android / 'RestrictedTrace.java').read_text()
    native_classes = re.search(r'SignalingReadErrorClasses = "([^"]+)"', native).group(1)
    java_classes = re.search(r'SIGNALING_READ_ERROR_CLASSES="([^"]+)"', java).group(1)
    assert native_classes == java_classes
    assert len(set(native_classes.split('|'))) == 12
    assert 'ReadErrorClass' in native and 'read_error_class,omitempty' in native
    assert 'signaling_read_error' in (android / 'DiagnosticRing.java').read_text()
    # A session that carried traffic is made again whatever ended it, so its trace decides nothing.
    recovery = (android / 'RestrictedRecovery.java').read_text()
    assert 'static Failure failure(int phase,boolean cancelled,boolean denied) {' in recovery
    assert 'read_error' not in recovery and 'terminal_reason' not in recovery


def test_public_invitation_offers_android135_and_corresponding_sources():
    landing = (ROOT / 'deploy/friends/invite/index.html').read_text()
    android = next(line for line in landing.splitlines() if line.lstrip().startswith('android:{'))
    assert 'Beta135 · Android 8.1+ · ARM64 · MESH' in android
    assert '/downloads/FamilyConnect-Test-0.1.18-beta135.apk' in android
    assert '/downloads/FamilyConnect-Android-0.1.18-beta135-source.tar.gz' in android
    assert '/downloads/FamilyConnect-Android-0.1.18-beta135-audio-source.tar.gz' in android
    assert 'beta60' not in android


@pytest.mark.parametrize('path,sequence,code,size,digest', [
    ('tests/fixtures/android_updates/public125-v2.json', 8, 125, 50470304,
     'f1c5bf578a5ca1e8e864a60fa9ab33249807e22c4552b5da984d126720e5740c'),
    ('tests/fixtures/android_updates/public126-v2.json', 9, 126, 50478496,
     '4f288cbb107ac46c8c99ec0e274f57a5e1e8164796796781c4a2c275b57e2134'),
    ('tests/fixtures/android_updates/public129-v2.json', 10, 129, 50515459,
     '44959567e64818efa73ce0e8fb8239420fb6bf33d5b0033e23d2d5f5a2b6bdc2'),
    ('tests/fixtures/android_updates/public133-v2.json', 11, 133, 50992250,
     '2c659feefaba11ed844e8504f4670e1745861515d464417459b28da594ab5b13'),
    ('tests/fixtures/android_updates/public134-v2.json', 12, 134, 51012730,
     'f5a17f3a943c886e438ea6e984ae5d057d68b2eb253c5871d2d57cda968cd33e'),
    ('updates/android-friends-v2.json', 13, 135, 51016826,
     '485cec9bb404fe0f95990fb963c89250971ac847482b9a86a96a2406798520c4'),
])
def test_public_android_catalogs_are_signed_sdk_bound_and_remain_optional(path, sequence, code, size, digest):
    envelope = json.loads((ROOT / path).read_bytes())
    payload = base64.b64decode(envelope['payload'], validate=True)
    anchor = base64.b64decode((ROOT / 'clients/desktop/update.pub').read_text().strip(), validate=True)
    Ed25519PublicKey.from_public_bytes(anchor).verify(
        base64.b64decode(envelope['signature'], validate=True), b'family-connect/android-update/v1\0' + payload)
    catalog = json.loads(payload)
    assert catalog['sequence'] == sequence and catalog['min_sdk'] == 27
    assert catalog['version_code'] == code and catalog['version'] == f'0.1.18-beta{code}'
    assert catalog['minimum_supported_version'] == 1 and catalog['mandatory_after'] == 0
    assert catalog['size'] == size
    assert catalog['sha256'] == digest
    assert catalog['url'] == f'https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.18-beta{code}.apk'
    assert catalog['signer_fingerprint'] == '67a90d1bfcd5a2c0666f0cff1b0ac5e43aaa661ca1196f89e879aa39fe20848a'
    assert 0 < catalog['expires_at'] - catalog['issued_at'] <= 90 * 86400


def test_server_load_ui_uses_one_fresh_country_bound_presentation():
    source = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/FriendsActivity.java').read_text()
    assert 'ServerLoadPresentation.from(serverLoads.get(loadTarget()),loadTarget(),' in source
    assert 'ServerLoadPresentation.from(serverLoads.get(code),code,' in source
    # The words under the header and the sections of the wheel get the same answer; without one the number is a dash and nothing is lit.
    assert 'if(offline)load=ServerLoadPresentation.from(null,loadTarget(),0,ru);' in source
    assert source.count('loadLine.show(') == 1 and source.count('dial.load(') == 1 and 'loadLine.show(load);dial.load(load);' in source
    line = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/LoadLine.java').read_text()
    assert 'Rows.set(value,load.percent==null?"—":load.figure(),ServerLoadMeter.color(load));setContentDescription(load.label());' in line
    wheel = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/TerminalUi.java').read_text().split('static final class Dial', 1)[1]
    assert 'int filled=load.filled(Wheel.SECTIONS);' in wheel and 'look.open()&&look!=HomeState.OFFLINE?lit:0' in wheel
    # The rows of the lists get the same answer and say nothing when there is none.
    assert 'ServerRow.show(parent,recycled,form,targetLabel(code),chosen,reachable,presentation)' in source
    row = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/ServerRow.java').read_text()
    assert 'figure.setText(load.percent==null?"—":load.value)' in row
    assert '200 Мбит/с' not in source
    model = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/ServerLoadPresentation.java').read_text()
    assert '!sample.country.equals(country)||!sample.fresh(now)' in model
    assert 'cpuOnly?sample.cpu:sample.percent' in model
    assert 'int filled(int marks){return percent==null?0:' in model
    assert 'channel utilization unknown' in model


def test_load_screenshots_export_only_from_disposable_emulator():
    helper = (ROOT / 'pilot/android-awg/friends_ci.py').read_text()
    assert 'os.environ.get("GITHUB_ACTIONS") != "true"' in helper
    assert 'if not serial.startswith("emulator-"):' in helper
    assert 'for name in ("dashboard-cpu-load.png", "server-row-cpu-load.png", "dashboard-failed-controls.png", "dashboard-mesh-substitute.png", "dashboard-mesh-substitute-320x512.png", "server-netherlands-1.png", "server-netherlands-2.png", "server-list.png", "server-list-en.png", "server-list-ru.png", "server-list-en-large.png", "server-list-ru-large.png", "android-compatibility-voice.png", "route-native.png", "route-globe.png", "route-flat.png", "dashboard-no-access.png", "home-simple.png", "home-simple-list.png", "home-simple-protocol.png", "window-countries.png", "window-transports.png",' in helper
    assert '"settings-all.png", "settings-subscription.png", "settings-messages.png", "settings-look.png", "settings-help.png", "settings-about.png", "settings-expert.png", "settings-apps.png", "settings-apps-chosen.png", "settings-offer.png"):' in helper
    assert '["adb", "-s", serial, "pull"' in helper
    assert '"-Pandroid.injected.androidTest.leaveApksInstalledAfterRun=true"' in helper
    assert helper.index('"pull"') < helper.index('finally:') < helper.index('"uninstall"')
    workflow = (ROOT / '.github/workflows/clients.yml').read_text()
    assert 'name: FamilyConnect-Android-ui' in workflow
    assert 'path: android-ci-ui/**/*.png' in workflow


def test_android81_acceptance_preserves_modern_gates_and_native_lifecycle():
    workflow = (ROOT / '.github/workflows/clients.yml').read_text()
    assert 'api-level: 35' in workflow and 'api-level: 27' in workflow
    assert workflow.count('python3 -u pilot/android-awg/run.py 2>&1 | tee ') == 2
    phones = workflow.split('  android-phones:\n', 1)[1].split('  android-release:\n', 1)[0]
    transports = [phone for phone in phones.split('          - phone: ')[1:] if 'pilot/android-awg/run.py' in phone]
    assert len(transports) == 2 and all('            transports: true\n' in phone for phone in transports)
    assert '        if: matrix.transports\n        run: python3 pilot/android-awg/report_control_ci.py\n' in phones
    assert "bash -o pipefail -c 'python3 -u pilot/android-awg/friends_ci.py --legacy 2>&1 | tee android-legacy-friends-runtime.log'" in workflow
    helper = (ROOT / 'pilot/android-awg/friends_ci.py').read_text()
    assert 'if args.legacy and sdk != 27:' in helper
    assert 'if sdk >= 33:' in helper
    assert 'AndroidCompatibilityRuntimeTest' in helper


def test_emulator_runner_failures_remain_fatal_and_are_retained(tmp_path):
    workflow = (ROOT / '.github/workflows/clients.yml').read_text()
    for runner, log in [('run.py', 'android-emulator-runner.log'),
                        ('friends_ci.py', 'android-friends-runtime.log')]:
        assert f"bash -o pipefail -c 'python3 -u pilot/android-awg/{runner} 2>&1 | tee {log}'" in workflow
        assert f'            {log}\n' in workflow
    module_spec = importlib.util.spec_from_file_location('android_ci_report', ROOT / 'pilot/android-awg/report_ci.py')
    reporter = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(reporter)
    (tmp_path / 'android-emulator-runner.log').write_text('subprocess.TimeoutExpired: bounded synthetic log capture\n')
    (tmp_path / 'android-friends-runtime.log').write_text('subprocess.CalledProcessError: synthetic UI runner\n')
    (tmp_path / 'android-legacy-friends-runtime.log').write_text('subprocess.CalledProcessError: synthetic API27 runner\n')
    assert len(reporter.report(tmp_path)['hints']) == 3


@pytest.mark.parametrize('states', [
    ['emulator-5554\toffline', 'emulator-5554\tdevice'],
    ['', 'emulator-5554\tdevice'],
])
def test_ui_runner_waits_for_disposable_emulator_before_starting_tests(monkeypatch, states):
    import subprocess
    module_spec = importlib.util.spec_from_file_location('friends_ci', ROOT / 'pilot/android-awg/friends_ci.py')
    helper = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(helper)
    remaining = iter(states)
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        output = 'List of devices attached\n' + next(remaining) + '\n' if command == ['adb', 'devices'] else '1\n'
        return subprocess.CompletedProcess(command, 0, output, '')
    monkeypatch.setattr(helper.subprocess, 'run', run)
    monkeypatch.setattr(helper.time, 'sleep', lambda seconds: None)
    assert helper.ready_emulator() == 'emulator-5554'
    assert calls[-1] == ['adb', '-s', 'emulator-5554', 'shell', 'getprop', 'sys.boot_completed']
    assert len(calls) == 3


@pytest.mark.parametrize('devices', ['physical-device\tdevice', 'emulator-5554\tdevice\nemulator-5556\tdevice'])
def test_ui_runner_refuses_physical_or_ambiguous_target(monkeypatch, devices):
    import subprocess
    module_spec = importlib.util.spec_from_file_location('friends_ci', ROOT / 'pilot/android-awg/friends_ci.py')
    helper = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(helper)
    monkeypatch.setattr(helper.subprocess, 'run', lambda command, **kwargs:
                        subprocess.CompletedProcess(command, 0, 'List of devices attached\n' + devices, ''))
    with pytest.raises(SystemExit, match='only one disposable emulator'):
        helper.ready_emulator()


def test_ui_runner_offline_wait_is_bounded(monkeypatch):
    import subprocess
    module_spec = importlib.util.spec_from_file_location('friends_ci', ROOT / 'pilot/android-awg/friends_ci.py')
    helper = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(helper)
    ticks = iter([0, 0, 91])
    monkeypatch.setattr(helper.time, 'monotonic', lambda: next(ticks))
    monkeypatch.setattr(helper.time, 'sleep', lambda seconds: None)
    monkeypatch.setattr(helper.subprocess, 'run', lambda command, **kwargs:
                        subprocess.CompletedProcess(command, 0, 'List of devices attached\nemulator-5554\toffline\n', ''))
    with pytest.raises(SystemExit, match='within 90 seconds'):
        helper.ready_emulator()


def screen_of_the_emulator(monkeypatch, windows, tree=''):
    """The helper with a phone whose focused window changes after every press; returns the helper and what was sent to the phone."""
    import subprocess
    module_spec = importlib.util.spec_from_file_location('friends_ci', ROOT / 'pilot/android-awg/friends_ci.py')
    helper = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(helper)
    sent = []
    def run(command, **kwargs):
        assert command[:4] == ['adb', '-s', 'emulator-5554', 'shell']
        shell = command[4:]
        sent.append(shell)
        output = {'dumpsys': f'  mCurrentFocus={windows[0]}\n  mFocusedApp=null\n', 'cat': tree}.get(shell[0], '')
        if shell[:2] in (['input', 'tap'], ['am', 'broadcast']) and len(windows) > 1:
            windows.pop(0)
        return subprocess.CompletedProcess(command, 0, output, '')
    monkeypatch.setattr(helper.subprocess, 'run', run)
    monkeypatch.setattr(helper.time, 'sleep', lambda seconds: None)
    return helper, sent


HOME = 'Window{1a2b3c u0 com.google.android.apps.nexuslauncher/.NexusLauncherActivity}'
SILENT = "Window{4d5e6f u0 Application Not Responding: com.android.systemui}"


def test_ui_runner_presses_wait_when_the_system_reports_a_silent_program(monkeypatch):
    tree = ('<node text="Close app" resource-id="android:id/aerr_close" bounds="[10,100][110,140]" />'
            '<node text="Wait" resource-id="android:id/aerr_wait" bounds="[10,150][110,190]" />')
    helper, sent = screen_of_the_emulator(monkeypatch, [SILENT, HOME], tree)
    assert HOME in helper.free_screen('emulator-5554')
    assert [shell for shell in sent if shell[0] in ('input', 'am')] == [['input', 'tap', '60', '170']]
    assert ['wm', 'dismiss-keyguard'] in sent


def test_ui_runner_closes_a_system_window_without_buttons_and_leaves_a_free_screen_alone(monkeypatch):
    helper, sent = screen_of_the_emulator(monkeypatch, [SILENT, HOME])
    helper.free_screen('emulator-5554')
    assert [shell for shell in sent if shell[0] in ('input', 'am')] == [['am', 'broadcast', '-a', 'android.intent.action.CLOSE_SYSTEM_DIALOGS']]
    helper, sent = screen_of_the_emulator(monkeypatch, [HOME])
    helper.free_screen('emulator-5554')
    assert not [shell for shell in sent if shell[0] in ('input', 'am', 'uiautomator')]


def test_ui_runner_does_not_wait_forever_for_a_system_window(monkeypatch):
    helper, sent = screen_of_the_emulator(monkeypatch, [SILENT])
    ticks = iter([0, 0, 61])
    monkeypatch.setattr(helper.time, 'monotonic', lambda: next(ticks))
    with pytest.raises(SystemExit, match='does not close: .*com.android.systemui'):
        helper.free_screen('emulator-5554')


def test_the_page_under_test_must_still_get_the_focus_itself():
    runner = (ROOT / 'pilot/android-awg/consolidated_ci.py').read_text()
    assert runner.index("if method == 'verifyUpgradeAndSubscriptionScreen':\n            free_screen(serial)") < runner.index("'am', 'instrument'")
    page = (ROOT / 'tests/android-consolidated/java/com/familyconnect/app/ConsolidatedStorageRuntimeTest.java').read_text()
    assert 'assertNotNull("Actual foreground subscription page",page);' in page and 'assertTrue(page.hasWindowFocus());' in page


def test_accepted_android_ui_and_mesh_are_not_replaced_with_old_main(tmp_path):
    patch = ROOT / 'tests/fixtures/device_technical_metadata/beta125-to126.patch'
    assert hashlib.sha256(patch.read_bytes()).hexdigest() == 'd465e822bf098ac678f36ed4c964299d50f91634302d14b643ff6286f6df2d5e'
    metadata_overlay = {
        'ConnectionTerminal.java': '008f6aa25ff16fec0e49746dfe74a884e6db3b0ef47f2a804d739196478eb17a',
        'FriendsAccessAndroid.java': '97e21b93387a9a48616d291e6ab3fcce7f24eb1f72643776a7e6a29d8cc7ab39',
    }
    reliability_patch = ROOT / 'tests/fixtures/friends_configuration/cache-fallback.patch'
    assert hashlib.sha256(reliability_patch.read_bytes()).hexdigest() == '329fdb0902872dcf28e7ea82d78e1ead11d58d46481300248c944ca2349fa009'
    # Settings requested while the attempt waits for them and renewed through the running VPN; source only.
    renewal_patch = ROOT / 'tests/fixtures/friends_configuration/vpn-renewal.patch'
    assert hashlib.sha256(renewal_patch.read_bytes()).hexdigest() == '6128965c815a5812e60cf72b30f88f881046cba047fdc9c219b1290c140ac6bb'
    # Names wait for the tunnel while the start waits for the settings server; source only.
    waiting_patch = ROOT / 'tests/fixtures/friends_configuration/waiting-names.patch'
    assert hashlib.sha256(waiting_patch.read_bytes()).hexdigest() == '2fd367b2ef32d0d2b7e2f6449f1822a8570843025576ef5653b1ccea11500507'
    # SERVER-LIST-20261226: a server of the signed list is asked by its own request (schema 4) into a journal of its own; source only.
    server_list_patch = ROOT / 'tests/fixtures/friends_configuration/server-list.patch'
    assert hashlib.sha256(server_list_patch.read_bytes()).hexdigest() == '3714211b79c068e644bfadc97514e6d18f91cb140d58c4b146a8d1561a595904'
    restored = {}
    for filename, digest in metadata_overlay.items():
        name = 'clients/android/app/src/main/java/com/familyconnect/app/' + filename
        expected = 'c9b4d82382746cc6c76c1f12b10fcfeeaf277a65721cbcd82f8d4724244cce9f' if filename == 'FriendsAccessAndroid.java' else digest
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
        restored[name] = destination
    subprocess.run(['git', 'apply', '--reverse', str(server_list_patch)], cwd=tmp_path, check=True, capture_output=True)
    assert hashlib.sha256((tmp_path / 'clients/android/app/src/main/java/com/familyconnect/app/FriendsAccessAndroid.java').read_bytes()).hexdigest() == '2cd7faadd819856b1044880bb7e4ef62ce8b391dfdb6baf4891c45a7ebc3a8a3'
    subprocess.run(['git', 'apply', '--reverse', str(waiting_patch)], cwd=tmp_path, check=True, capture_output=True)
    assert hashlib.sha256((tmp_path / 'clients/android/app/src/main/java/com/familyconnect/app/FriendsAccessAndroid.java').read_bytes()).hexdigest() == '1d222e11b6d19bc2f3886a81033aa5ff83c3e2cf9c4411b91a70c1335ffeb004'
    subprocess.run(['git', 'apply', '--reverse', str(renewal_patch)], cwd=tmp_path, check=True, capture_output=True)
    assert hashlib.sha256((tmp_path / 'clients/android/app/src/main/java/com/familyconnect/app/FriendsAccessAndroid.java').read_bytes()).hexdigest() == 'eaa3ce17edd3ec46fc687f96ff5db3f49803b97978f3091a7a1cf6326f91e19d'
    subprocess.run(['git', 'apply', '--reverse', str(reliability_patch)], cwd=tmp_path, check=True, capture_output=True)
    for filename, digest in metadata_overlay.items():
        assert hashlib.sha256((tmp_path / 'clients/android/app/src/main/java/com/familyconnect/app' / filename).read_bytes()).hexdigest() == digest
    subprocess.run(['git', 'apply', '--reverse', str(patch)], cwd=tmp_path, check=True, capture_output=True)
    reference = json.loads((ROOT / 'clients/shared/android106-reference.json').read_text())
    reviewed_ui109 = {
        'ConnectionTerminal.java': '6aedb6c35dd9119d9005e5e6f328ef7b7c23eb1d9e0e6f2e007a34ce0913d582',
        'ConnectionTerminalView.java': 'e2e543655f0e9191ebc037e239852df3f7407e44c02260a60d42134a3cf91804',
        'TerminalUi.java': 'a7ba76489e0605a63b38b1113445dc149b89a871db2aad3529af8b6121b6bc41',
        'Ui60Presentation.java': '47f67af0f36f4219f092bcc5f5b7fa5c17f51725a8e60fb865649cb168f4b744',
    }
    reviewed_gateway_selection = {
        'ServerLoad.java': 'eea65b43cbb53f338c516e91b0f84531ce48ecd62ed1253b5d49b9fa3962cf41',
        'ControlFriendsCatalog.java': '04f2fad75383465fd338c2ae2bad8ca9712cbb8ff9f26385c2b45ef4a8394cf2',
        'FriendsAccessAndroid.java': '8ee37ad8f38e6413cdb8b32f6f6b76e3dcdff609bcb6a1e3a7032b6088327b35',
        'FriendsConfigurationVault.java': '4d76d775ddf03fd6892e66152f75629ee4825d618de37d613255f60cb94d5fec',
    }
    reviewed_android81 = {
        'AppUpdate.java': '45aa84d5195cd74095523af61dc28f8d5a3c132e2172dc08604066d6ad95b31e',
        'AppUpdateUi.java': '716ef54432385e932717dd34ce2c5c0d7acc644f2c5fe568c74b4de0abe71046',
        'ChatActivity.java': '34aec6a30af77ece7753ee65ac592fd97a2fb3af8d19721de3edfb14e623e488',
        'RadioSettings.java': 'dcda8f1f9e8e326642e738323f93b51e197623b08470fb977d3dc9ddec46c022',
    }
    reviewed_gateway_readiness = {
        'AutomaticConnection.java': '599419b0dabed171117a271405bb50d040803ee35c8f940c396c0e638be3f9b5',
        'FriendsAccessAndroid.java': '3c243fb137cb79c3889bcb4641bd903cf2c71023cd86ee0232902eb3b90590f7',
        'FriendsRestricted.java': '3b66d4452c8d2f550d60e5e34a8cb232218616208e816a36e1f8b38e04edc670',
        'ReadinessReceiptStore.java': '09549b755e43ebfe970593f5ee64bee52566549bbc4f82be936bcd2bf8473d90',
        'RestrictedTunnelEngine.java': '0b9bcd34f9f7829a832c9b091ac6fde6a7a24480448c73ad4b99e676c1586470',
        'RestrictedVault.java': '160fff98281d78fd769c88fbcdd8ffce5e05a64e6e4c0e28e0165d45bee1f432',
    }
    reviewed_slow_link_recovery = {
        'RestrictedRecovery.java': '18c572db0f92e2cc0bbf054f64d21e008336a8d96ea9fb9f530b591fb1e3c028',
    }
    reviewed_idle_ack_recovery = {
        'DiagnosticRing.java': '20ad8811578eda5b4dc3d2a56a5316752e07cf25837dc1f144d12491024d8101',
        'RestrictedTrace.java': '4810d2c168bd9b01d1a59516a6d9f79b278e91eb016ebef413b597fc174b1e41',
        'RestrictedRecovery.java': '5fc3a518a74c1e05de1d99216ee9196e400fad3338994b8150caaa207cb75a00',
    }
    reviewed_signaling_read_diagnostics = {
        'DiagnosticRing.java': 'd6f0f8888164384c2c07627a283a00a9e2383e1488a177816b4f1352f92d0c68',
        'RestrictedTrace.java': '34a50256ffd04d98cb29274be2c5b800a18a7756c47f5da4568e3bc5a5418561',
    }
    reviewed_subscription_beta119 = {
        'ChatActivity.java': '4a1e7a28cc374aef5d72664237a2c4dff8cd8d078aff760a1e996646bfb75a0d',
        'ChatLocalAndroid.java': 'd5a01e8137b10b577b7e84e35980b64f0a2f42739bd588a74b868ac5388ecf15',
        'ChatNotifications.java': '75f7b6e2a188df6e87a084afddb6238707927c1567a93abac1b0f2ba2ed64f42',
        'ChatRuntime.java': '4568fd78a2b63ab764b1d11d38976238abf7984f9063676d8167f05bc124b32b',
        'FriendsAccessAndroid.java': '98563acb61287b7272adf3f74d3d9705b2d37c192420ce5bae63f51dcc638a24',
    }
    reviewed_inherited_renewal_beta119 = {
        'FriendsRestricted.java': '8c8228f2188f0bc09348586ce4c9bf0585ab51c4c7894f3d1cf4faacd641f70a',
        'NativeRestricted.java': 'bcf81d360910e4348133dffa13901701e2cf4461b26c1f21b5b4d872b2d2a867',
        'RestrictedTunnelEngine.java': 'b8cb9725620a1086dfafa907b3edb5126282cc9e500bd990e3a162cb71b795c3',
    }
    reviewed_cold_candidate_9bf02724 = {
        'ChatNetworkAndroid.java': '181fa6d969786cf46aac0840abb35d2e7da1b1ecf65951f7e215ca8e307ce9cf',
        'ConnectivityOrchestrator.java': '93b6d8c322ad95ef74594aab2ce30a1b2fea02d54d2ac06b4a3308fe3664224e',
        'DiagnosticRing.java': '5c9db0e90368bfd642446f735d856ae2960026ba6fc48ce41ffbd4e72c32ea61',
        'FriendsAccessAndroid.java': '8c26c43dec6210318911785231c673546dce98505e642cedb0326e0d8b5f6642',
        'FriendsRestricted.java': '985bd6739c38c28537112dead9217f0cf1471a5c51433c51cbc5b17c1415cce8',
        'NativeRestricted.java': '4b79103dd6e67039d95eae83af0bcc3df30f298f0d92221fc53f5c97bdc75939',
        'ReadinessBootstrapRoute.java': 'b1f21dfb01d7a79cef793d898b8b58c99b324c75c53d745c47b370f679bbe5ef',
        'ReadinessFetchTrace.java': 'c91f00af4852bdc9cee839cf7db4a798ac387781d8d9d36a5f730c37e8915cc8',
        'ReadinessProduct.java': '3f63c57c4b543df769a96a72599f3380ba8fb32af4c5ddede6b21b6e36ae7074',
        'RestrictedTunnelEngine.java': 'b331aa8c3678fdaf12a0552239cd3e6927c23028b95493b741d96faf23c80740',
    }
    reviewed_consolidated_beta121 = {
        'FriendsAccessAndroid.java': 'f4eb3235f067d91e66109e8d18e8a7c9986b42d6b92cd6b0d4e2661c6c54f3e7',
    }
    reviewed_app_vpn_beta122 = {
        'AutomaticConnection.java': 'f393817ca84ccc444203d4bfad9be7943fef65c7351981c2dc32ebc8b88f6a48',
        'AutomaticNormalEngine.java': '360cfbe0399ed03d5cf1b56525cb712b84a688f6efd7aa5b6cab6073a56f1484',
        'AutomaticVpnOwner.java': '64d120873786b263ce04eb62b8fcbfd093f6c7affe5363ea07b8090cd034c712',
        'NativeRestricted.java': 'c86f49e49dbf8b01d3b67a949665952c6c7cfd784d89bb8d85bb38a044cc4cd6',
        'NativeTcp.java': 'fc9b01ee9b735e9fbc0ec2768eba0724e07b2ebfed0fff621a1facd2a02c3657',
        'RestrictedTunnelEngine.java': 'd506c0bc2b95cd6e34aedb2e05b91a8350613d5b4de9a5cf869a8c236cbc8a6d',
        'TcpTunnelEngine.java': '1615e4646de0b68d5b3f470f57fa20149c8a9f5e1dfa1afe512739f44faa655d',
        'TunnelEngine.java': 'f1c16279b1ea466b5d0a76ad249f50c91e544c0a5abcfaa4bcdc24957b20bd4e',
        'VpnHealth.java': '01e7b553c995958dd1e882fbc929bdfff3d7ff805bb0ac69738d579b1f6646aa',
    }
    reviewed_app_vpn_recovery_beta123 = {
        'MainActivity.java': 'ae04b97387cd9f67ce6e80bd01c31b411168e538c1c3a60a4516ab715aa0e4ad',
        'ControlOperations.java': 'bfa026bd45010ce410a8ed5e82240d72a36f73ce4311835bc8e72d9d608d6626',
    }
    reviewed_support_candidate_beta124 = {
        'ChatActivity.java': '80b89cfcdc9e6f095bf074f76cc929be5d686573f4828074de40daad594331a5',
        'ChatLocalAndroid.java': '96e1ce4463a0476dd610779c9f52818dcc77b6359dea105303ae96782277a414',
        'ChatRuntime.java': '93e0e57e3365a77e7722ed1a476422e61fd480836875a820fdb79ed82f74b3f4',
        'FriendsAccessAndroid.java': 'e21901751a49b8fece4d210878382781c0e44814896412e67d70050ff1391b5d',
    }
    reviewed_support_candidate_beta125 = {
        'FriendsAccessAndroid.java': 'ccc24fb4d9236773227e1e26a9ae812812ab47f1c455a2f97b0ba5830c60259a',
    }
    reviewed_underlay_source_only_20261222 = {
        'AutomaticVpnOwner.java': 'f849d5adfc998e254c565bd9e053992abc6f093519d17163afe635e88d5847d9',
        'ChatNetworkAndroid.java': '5ac70296f866397154029f70f3d34e5baf8993c2af0fe7978d956e9ea0d0bac2',
        'ControlRnsAndroid.java': '38b54bad1bb2a9a0ddac57219cfcdae60171f59d196cfb2f53bff9deabc85171',
        'NativeRestricted.java': 'de4611e53d6dd9f354de91b88e47360d74fa8b20cf461cc6df4f6294123655d7',
        'RestrictedTunnelEngine.java': '0af0262fd8098036367e89c37356a443f3e78f4b01d8b6d4da7acbbec3301a03',
        'UnderlayAndroid.java': 'a1cd2e04c2b4522e88e4be5ab63e25975fac09acd9ffbb539467f3eee297c59a',
    }
    reviewed_reliability_source_only_20261222 = {'AutomaticConnection.java': '6e02a81019b5fb95229ce508c4c97d4df9019bb3b69b95c31217b3b055c10bcf', 'ConnectivityOrchestrator.java': '3ae0bdde7c7d80e7cbb01062c25acc7a3eb8a749786e82c7d4b47efc7ed1795c', 'AutomaticNormalEngine.java': 'd609d0ffb199ec73e6280ed645964d70ce8b676690e4cc7e91dc849667d130c0', 'TunnelEngine.java': 'e47fad6d93b469cdb62fe0061393abcfae78d90340a4f3e2ae26c045b7462c66', 'TcpTunnelEngine.java': '9d20f27e42ea9cde1e278de466cd7c3a70943b6bae76612e0974b6a2cd015013', 'DiagnosticRing.java': 'c00ffe04827ec78752dffa4d7d4b86f5203d4d85cb37e44cad2e420d3169dc89', 'ConnectionTerminalView.java': 'e7dbdbd793f4f2e2d5372e2d7629270ff45d3dd7ed2f679ac427ee7fbbc189cf', 'Diagnostics.java': '1ea1ea8765c65fb1c0c2ab4f58be84bdfd8ca2a2bd3bd3a73cbbc82ccbf258b2', 'SupportSnapshot.java': '9dbcdb54d9f0977260dabe42e0114fb2b8347e6e9e72fbac23056a5af2108785', 'NativeTcp.java': '6db96a084f1b77b505884c0668a8545167aa10e61f2e653950fd1b6eec8dbe43', 'RestrictedCache.java': 'a3f6c67ca973fd1abc8fbe0241152946b369bd94e9adf81aebc32469ba11e85e', 'RestrictedTunnelEngine.java': 'af1ac9c55ed3394a40dd734846881e65f950fc5378040a14c33c34e2d3789f4f', 'FriendsRestricted.java': '6e131cb5e27aa12f02d5bcb56be38120a196fc20012915c9383fbf3b88160026', 'ReadinessFetchTrace.java': '758231029fc83bdcefc95d1e42a212a43f9f0c196ec647aa009d196fd7f0aa23'}
    reviewed_transfer_source_only_20261222 = {
        'AutomaticConnection.java': 'a591a3111635cead8dc2988f1033d18951178133a524455d64f94c6f342c5d45',
        'AutomaticNormalEngine.java': '4e6cae2e07e6f3d0ac2839c23be289bb15c465748a8e13b38abeae8d93654bec',
        'AutomaticVpnOwner.java': 'b863fb198d5d71d3d0cfada6ad97c08729e2d5ed0246df1e958efcf5bb542295',
        'ConnectivityOrchestrator.java': '516ae24a17865e7eb999b757b4de7558566fe6a2bf98389e3d21a7d1a166500e',
        'NativeTcp.java': 'fae3f0bdcb2ca28bd5ed54e51975bcc85510b2275b9165a8fb14f3fb951436bc',
        'TcpTunnelEngine.java': 'f92126281dd1565b6dc4c83938b25c78ff243c5675308ad673ed27a75dd67517',
        'TunnelEngine.java': '59d7d9454c7217289ca327ca69baa6387dea4ad767079b4e2732bf40d8b61dc3',
        'UnderlayAndroid.java': 'c3219ecbe27a461c5c32043dc2b1a1fb105af62ee292a26a4eeacd49ce3c9b3c',
    }
    reviewed_settings_renewal_source_only_20261223 = {
        'AutomaticConnection.java': 'b0738ba845d3771e25c0ab94ad9694a86f0f03026bddcc3bfdf214770bd92200',
        'FriendsConfigurationVault.java': 'cdd810cb9372f3c1402fe72ca2509d5570154bf2af0d7c4d80f241d6d3801f85',
    }
    # AWG starts with its sockets already outside the VPN and refuses what the server would drop; source only.
    reviewed_awg_first_packet_source_only_20261223 = {
        'AutomaticNormalEngine.java': '2efa0e5c5737cd831c224a8a23b7cc1ce1cb6ea29b14bce889c9e9c04a5f2e6c',
    }
    # DNS questions asked before the tunnel wait for it instead of being lost; source only.
    reviewed_waiting_dns_source_only_20261223 = {
        'AutomaticConnection.java': '00e3abca798b5864a7e414f523db5892b5a196c86fd7958328faa7858317ef22',
        'AutomaticNormalEngine.java': 'f98278877b254d667665ab990165b917d756e0e26c290af0ebc2705db883394b',
        'AutomaticVpnOwner.java': '8b25532f429d91b68fa2c3484d21319033d77fc0bc254170bf371b144c510553',
        'RestrictedTunnelEngine.java': '6ad9a03891b395c0c78ada6b967c66ebeba470ef69154d9c6f8d94d2966b3b85',
        'VpnHealth.java': '047fb5621479118b98b763412592eb4da1b520ebb1a65a48c94116dfce162155',
    }
    # MESH goes on through the other Dutch server when the chosen one is silent or full; source only.
    reviewed_mesh_second_server_source_only_20261224 = {
        'AutomaticConnection.java': 'd576711826181f4d0ceb6391f2442866d51b7d2fbbbad4337ecd990fe76b7407',
        'Diagnostics.java': '6b38e03893ec0e77c43ead758c0592feb30140ba0fe7fd5b6b25325fa6bd06d4',
        'RestrictedTunnelEngine.java': '9c9188bd180aaded4ccb9a1cee1b9b801c229f5f2386b41e19acdd25e8a56d31',
    }
    # A cut connection is made again by itself and is no longer told as a refused access; source only.
    reviewed_mesh_interruptions_source_only_20261224 = {
        'RestrictedRecovery.java': '346ac861f9b207d28cae019b6be29131c86cde8d102e6940a3bd8ea4aff4973f',
        'RestrictedTunnelEngine.java': '24a138ec528610b81200c33dd626812916569688ab58db4fc0799e3c3f299424',
    }
    # A MESH start does not depend on the settings server any more, and a lost one goes on through the other server; source only.
    reviewed_mesh_limited_networks_source_only_20261224 = {
        'AutomaticConnection.java': 'd08c103d747f4035ad1eee22954f8e8fad3757927d61ad1b8f8f8807465e9568',
        'Diagnostics.java': '260ab75026338cca6a3b4df34234e002c3a35154fa6e78f7cfb6c27908e35027',
        'FriendsRestricted.java': '0666f1f1a9a0a60429b02ca2726bb51d78120d562b96e50e985da7fb8dd98773',
        'RestrictedBootstrap.java': '2e6b5337d23a03d175da3ccf92784aea04f7805b9cd99271d844f7906be5cc8a',
        'RestrictedTunnelEngine.java': '125f853733f99beaf42728c81382b8e3ae6436d9354855d7ac60df8efabd0668',
        'ServerLoad.java': '2b43a7f4068e7096434c6f07bd10355b812d0ca1b1502ac9bf9b6a64ce87945b',
    }
    # Auto begins with MESH where only MESH gets through, and goes back to TCP as soon as it passes; source only.
    reviewed_auto_closed_networks_source_only_20261224 = {
        'AutomaticConnection.java': 'c6b03a713f68e918fcef5c7e79904cd438fe225fe2890cb61c997f1b4c9f10d0',
        'ConnectivityOrchestrator.java': '6969b329a2d135e24eab0f76f8f85b45801fb382a818af83b030e1a2e53d00cd',
        'RestrictedHealthPolicy.java': '81ab1b7d3aa7f7269c119141a9e596f9f44b3c7ca0b4507e60c83cdacf262788',
    }
    # MESH keeps where its servers wait in a second call service and goes there when the first one is closed; source only.
    reviewed_mesh_meetings_source_only_20261224 = {
        'NativeRestricted.java': '706aeb1c3f767375941dd77c4f824f0d7337b7c8465960c36962384320f30dc5',
        'RestrictedStartup.java': 'a6963de5b07d02cc8e89c12e5825bd950aa3538050a0ea31de93a5fcb7132b4e',
        'RestrictedTunnelEngine.java': 'e53914dd777b8ad03c027296bb9a91fd5cd10b372fd0be34f7768695ec98a2ac',
        'RestrictedVault.java': 'd03008ba588a53fbfe7fe6125745be73204f0f6296c2145c389973c01c29434f',
    }
    # A start begins in the meeting of the server: its record tells why that led nowhere, and Auto asks the service of the
    # meetings beside the usual one; source only.
    # The messenger does not enter MESH on its own while a MESH VPN is up: the engine counts itself; source only.
    reviewed_chat_pace_source_only_20270102 = {
        'RestrictedTunnelEngine.java': '26d0fd287b1745d949db70006cddd8d513aa11ceb488b8a3ad06fb92dd4da0b1',
    }
    reviewed_mesh_meetings_first_source_only_20261226 = {
        'AutomaticConnection.java': '878f312b4757634a4c90e107577c2e354df2e30bf2db1902d94de950fd008d47',
        'Knock.java': '883bcf026d3f9a5538170652c82dfa1c78165aa56ed7d7447b20f18ef83a23e6',
        'RestrictedStartup.java': '1442ba0f5c1ffe3cf3bed50b8d893994c6fcd44a7fed3bd44bf4ea5dec165da7',
        'TcpBeside.java': '4428c66460a6d736ba45c6912ed7b23e9b3018ce1e98230c4f5a520a210b3452',
    }
    # Tact VPN instead of Family Connect and EXIT, and the size of the name in the header; source only.
    reviewed_rename_source_only_20261224 = {
        'AutomaticNormalEngine.java': '3fa7dfc9c87630ae9c3d51e1658fea6d1df77a301c72e8ef8bf0769c1c72ff04',
        'AutomaticVpnOwner.java': 'e4428a56091b65bfe76b75a45603c90265b73d8bb3d4359017f93effe4d5f2ff',
        'ChatNotifications.java': '351d1d91037745086730bfffd025e2b8992c472963830b189bfaaaa3c611db64',
        'DeviceSupport.java': 'ac4c96a336f64bd0c3a8c8444042b477d90e499479dd1b905cd82564dac7d539',
        'DiagnosticsProvider.java': 'e0cfb1af598e5c5891474274f686276010220ce4bd53e3bbfcda967438615313',
        'ReferralActivity.java': 'e3a68bceeb9053c5dd75ae9d8d3e25acdd5307beebcd05ddbc746b257a09c169',
        'TcpTunnelEngine.java': '33a2371a6b70a5e7fbfdc33c958883086c1714a8603a69c30e5a2af21915ec4b',
        'TerminalUi.java': 'eb6e7a1d016d40da6ef1a62e12f1298396117db485f4373402306f2f7ad07978',
        'UpdateApkProvider.java': '37a0a8f981e2e218f87190f9cfbdf8c9a70e3e6e5794734b849b08eeda4aae0c',
    }
    # The globe and the near map instead of the flat one; source only.
    reviewed_globe_source_only_20261225 = {
        'RouteMapView.java': '3a4ecce7fa88fa2379e6555218b6edc4edc9eec2ed07a30f6f27e5cdfe124d01',
        'Ui60Presentation.java': '0e61ec29f485f68b7e8ad85bcb5340de843696ff4efd2edb581daaf7fc6a5658',
    }
    # The main screen in two views, the Route screen and the common look; the messenger gets the new title only; source only.
    reviewed_home_source_only_20261225 = {
        'ChatActivity.java': '8f58c19639fec08317267c918f3097f4a61728f61523b479cb8e2c8f56fc8218',
        'LiveNetworkPanel.java': '83feb3201e8f55206ea1502085bea1b4ad3c034ad77e3ce109e157444108ef19',
        'RouteMapView.java': '3d46690241f57caff3635589533536c3f98bc406ce0c9a28adfeaa6c45a1cc89',
        'TerminalUi.java': '7ce8d330bbd6377aef51f45e4b60da251e8d788539785cc6b63519aca3824a04',
    }
    # The settings by sections. The consents, the export of the diagnostics and the check of an update keep their meaning; source only.
    reviewed_settings_source_only_20261225 = {
        'AppUpdateUi.java': 'b62a3dc5e65bf544d46517343de2b6f72520554137e9960046d7cd2dc3c8a116',
        'ConnectionTerminalView.java': 'ad5c491c62a822209821819c57a1330707ae64231a53de9175a9e0b27fa54fb8',
        'DeviceSupport.java': 'abc3376f1cd810d824a6a39323916859a1797095cf6b0c596e3583e8815f970d',
        'Diagnostics.java': '9e5cd632401293c589c0797b5299af4b92e526c4c66df31cac0f51fe88b36f78',
        'RadioSettings.java': 'ca41dc5a3a5aa79d94225d9ff50535d63938f5b0486e86cb8c73864e35f37498',
        'ReferralActivity.java': '95bfb6eb54e3118d9feb5a32350cd9a368190c6ef664c77e3db8e152644f06a2',
        'SupportAccess.java': 'cd865eac58bf642b5a4d18e992fb257745b1a0ae6cb0db5ce1a179b4eb783fe7',
        'SupportAutomation.java': '4182cb04dfe68ce9cb8eb7f8e93af4a264a9922345e2210ea1d42448b3a72ed0',
        'TerminalUi.java': '5d3eb4c300767315e21abb2ae5f5cb86e916a067cf860f7b6cc7d9820883222e',
    }
    # The messenger screen on the second core: the store tells the screen of its changes, a conversation is shown
    # as a window of pages, small files are sent and saved, messages are deleted on this device; source only.
    reviewed_messenger_screen_source_only_20261225 = {
        'ChatActivity.java': '3d0d3d475c0b51b6f1269080d8aba763ff938c6bd93e9e7ec6c813f311d41434',
        'ChatLocalAndroid.java': '63f5486dabd8d4227f89adff0e67c71a026fbf7f8ff4ebe8ee87f7d2b8c9d5cd',
        'ChatRuntime.java': 'e4a515299ea71eb392d6e63cac7076e551efa3a02df72125bfc2514b47ed8389',
        'ChatThreadView.java': 'c1585d5786c92ebbaedf0781daa9a4a94413019032ef6de7117cf78c25f60d86',
    }
    # Voice modes Codec2 700C and 1200 in the Android application: the application names what its codec makes,
    # records a light mode only for a contact whose application plays it and offers both in the settings; source only.
    reviewed_messenger_voice_source_only_20261225 = {
        'ChatActivity.java': '1e0db2c8dc482bf703f531af091af7483181f966bc8d3667a34a3b03c6b8c941',
        'ChatLocalAndroid.java': 'ab15617258144f594603382c310da0056fb2edf0f3bd196add72071b02de70c2',
        'ChatRuntime.java': '5dacc9b61818c22b21495defaf93e174be5fb7dc6a1e135a574554956b7c7aaf',
        'RadioCodec.java': 'b59bcd54ddaed13e179aed8d4ce196d4615e8c4fdf7743ac4ea4cbcc9975778d',
        'RadioSettings.java': '9d58b611acfd459ba5e93771a6dc32bfbe73c6001c1403776c8d3828ccbe2422',
    }
    # Auto asks the modes after the one that it is opening and goes on with the first that answers; source only.
    reviewed_auto_modes_at_once_source_only_20261225 = {
        'AutomaticConnection.java': '8c6c80f9f6666fb0240ac864632bce4f2255f48bef357aa197f4fb077aca1a5c',
        'ConnectivityOrchestrator.java': 'e0176e1b1f8ae02d06ad4b840f774d9f979844a055a5047aa0f012b9710c9822',
    }
    # The smileys of the chats make three rounds and rest until the message is touched, as in the window for Linux.
    reviewed_smiley_source_only_20261226 = {
        'ChatSmileyTextView.java': 'bc575678be00587c445eb8be5d2503c83e3a954217e14098d160b764ee9081c4',
    }
    # The approved look: the colours, the wheel and the flat map of the earlier application, the load of the server on
    # the ring, the row under the header, «Options» of the chats. What the screens do stays as it was; source only.
    reviewed_look_source_only_20261226 = {
        'AppUpdateUi.java': 'ed592f1b005ee06e78c1c1d173f02c001528bd582c23f5fac7c267953b03baa9',
        'ChatActivity.java': 'edc2d7eaab734fbbdcc00a7570d4fa11ad408ee9b08b9e7850b3570bb88a544a',
        'LiveNetworkPanel.java': 'e8957bb2a4953bbbaf9ab3f395562b04ef605c61baf51d7df75411851bc256f4',
        'RadioSettings.java': '33135fd4fa385e7da1fa8fb51854aaab6139a9c23c5749ffee8a4eedf34474ef',
        'ReferralActivity.java': '03f1ee4fd0af9fd815bdf18f606fe32fcb34b8ca0fd33b981c174d6bab49c338',
        'RouteMapView.java': '359fbe0a6e08f09215169292c071867b173a886ba5c0a8ad4bea8afb397ab0b5',
        'TerminalUi.java': '304388e7b7200375f49e7ec513a5d417a3a306803675860dd27dda7fb905f276',
    }
    # The flat map of the main screen as in the other programs: a sea as dark as the window, a land as light on every
    # screen as on the map of the earlier ones; source only.
    reviewed_map_source_only_20261226 = {
        'RouteMapView.java': 'dbb87144122325ae6e79dd1dc6762589f1123deac1965eaf3cae01106e4f9edb',
        'TerminalUi.java': 'd44ccd873ba6b14bf0679b1f3f555e6bbc6e983c4365dffde75fc3d7a9033e1b',
    }
    # SERVER-LIST-20261226: the servers of the signed list are fetched, kept, offered, named, placed and loaded; a listed server is
    # asked by its own request into a journal of its own (FriendsAccessAndroid.java is pinned above, through its patch); source only.
    reviewed_server_list_source_only_20261226 = {
        'AttemptView.java': 'c7011708252a3ee5daa0fd6e95761b211d9d7188cd45107b2c994884b16cec44',
        'ConnectionAttempts.java': 'af4db658f391a22e66afdc3be8d84f84c4110f9c5d0ed764ebbbe8090e3155c9',
        'ConnectionService.java': 'b41b595cdd12f2a9f1345014b3ad2a63bd4f58bf5de975806845208de8f66575',
        'ControlEnrollmentEnvelope.java': '70c94028d7567ba18859f85dd362af9f8961c7160ce92afa92fad926bbad871f',
        'FriendsActivity.java': '9585c11f101022b6b16912d5b17952fbe408c13e7c0d419f3cc3151a81ee5442',
        'FriendsConfigurationVault.java': '9a70dc2902920c0f4e364e7aee0ac86ce94c3fd319ed649a87f8266c2e182497',
        'GatewayPicker.java': 'd9ea3b4cf98893e7511af56709281cb494d962a8eae90cef91a53d57ac6c226d',
        'Globe.java': 'ad2fa8fefd841c37d770fe16f2392f7c35ae836a9fe7eed5ce94c6f00dc1ec03',
        'HomeSimple.java': '774888e85a1d6e596fb0d40b42a99fe3f962ef9ca74077414a34ae60ed1033bb',
        'ServerCatalog.java': '4c2fe687c55a2661c89a9987a8ecd9a1a163a66c6eea14d1d851ff10d4aa8f6b',
        'ServerList.java': '74b98bd7c83da010da4af1b13dde73b332ec8b0dd28d909ae0eaf466668876a5',
        'ServerListStore.java': 'f102378530ba99791d9e4273b13595fd12aad9d5a02d52fdbbf773253c7248c5',
        'ServerLoad.java': '411271b509b458e89a493781c1a483fc705b617d2ce74a93dfc3d5aaa0459753',
        'TechnicalMetadataSnapshot.java': 'c38770ef17203ecf970803d2db128bd52b8b2d0fc0ac1ccd4e862c8d7b519b35',
    }
    reviewed_transfer_source_only_20261222.update(reviewed_settings_renewal_source_only_20261223)
    reviewed_transfer_source_only_20261222.update(reviewed_awg_first_packet_source_only_20261223)
    reviewed_transfer_source_only_20261222.update(reviewed_waiting_dns_source_only_20261223)
    reviewed_transfer_source_only_20261222.update(reviewed_mesh_second_server_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_mesh_interruptions_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_mesh_limited_networks_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_auto_closed_networks_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_mesh_meetings_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_rename_source_only_20261224)
    reviewed_transfer_source_only_20261222.update(reviewed_auto_modes_at_once_source_only_20261225)
    reviewed_transfer_source_only_20261222.update(reviewed_mesh_meetings_first_source_only_20261226)
    reviewed_transfer_source_only_20261222.update(reviewed_chat_pace_source_only_20270102)
    for filename, digest in reviewed_underlay_source_only_20261222.items():
        digest = reviewed_reliability_source_only_20261222.get(filename, digest)
        digest = reviewed_transfer_source_only_20261222.get(filename, digest)
        assert hashlib.sha256((ROOT / 'clients/android/app/src/main/java/com/familyconnect/app' / filename).read_bytes()).hexdigest() == digest
    # HTTP/2 stream and HTTP/3 QUIC profile types; source only, not part of published beta129.
    reviewed_http_tunnel_source_only_20261223 = {
        'TcpProfile.java': '1bc48698675cb9247410d82b692fb292f5df42253bd9dc3e5b49be0ad66ea91e',
    }
    # Counts of the MESH bootstrap room in the exported start record; source only.
    reviewed_seed_room_source_only_20261223 = {
        'RestrictedStartup.java': '69dfc182c49065b3a21fff87f8caeef5e2814cf1c0dd62527f371ca8d05a51df',
    }
    # What each lane of single packets has measured, in the exported record; source only.
    reviewed_single_packets_source_only_20261224 = {
        'SpeedReceipt.java': '9f6c0bb4452d2e2fd3200ce30d11fc6bc0f05be8bcef7a90c57fcea975492c27',
    }
    reviewed_handlers = {**reviewed_ui109, **reviewed_gateway_selection, **reviewed_android81,
                         **reviewed_gateway_readiness, **reviewed_slow_link_recovery,
                         **reviewed_idle_ack_recovery, **reviewed_signaling_read_diagnostics,
                         **reviewed_subscription_beta119, **reviewed_inherited_renewal_beta119,
                         **reviewed_cold_candidate_9bf02724, **reviewed_consolidated_beta121,
                         **reviewed_app_vpn_beta122, **reviewed_app_vpn_recovery_beta123,
                         **reviewed_support_candidate_beta124, **reviewed_support_candidate_beta125,
                         **reviewed_underlay_source_only_20261222, **reviewed_reliability_source_only_20261222,
                         **reviewed_transfer_source_only_20261222,
                         **reviewed_http_tunnel_source_only_20261223,
                         **reviewed_seed_room_source_only_20261223,
                         **reviewed_single_packets_source_only_20261224,
                         **reviewed_mesh_meetings_source_only_20261224,
                         **reviewed_mesh_meetings_first_source_only_20261226,
                         **reviewed_rename_source_only_20261224,
                         **reviewed_globe_source_only_20261225,
                         **reviewed_home_source_only_20261225,
                         **reviewed_settings_source_only_20261225,
                         **reviewed_messenger_screen_source_only_20261225,
                         **reviewed_messenger_voice_source_only_20261225,
                         **reviewed_look_source_only_20261226,
                         **reviewed_smiley_source_only_20261226,
                         **reviewed_map_source_only_20261226,
                         **reviewed_server_list_source_only_20261226}
    # The messenger enters MESH on its own seldom and says so when a person sends; source only.
    reviewed_handlers.update({
        'ChatCarrier.java': 'ff25961eb0010847850119324d2775915b3333e89e5ca1040b5808d17bbb2f48',
        'ChatLocalAndroid.java': 'ceab7e6c3fe493f9dfc11568ed46cdc0cee8581c55c97f1d75453127afee6942',
        'RestrictedTunnelEngine.java': '26d0fd287b1745d949db70006cddd8d513aa11ceb488b8a3ad06fb92dd4da0b1',
    })
    reviewed_resources = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '89b334900a7febe2e50bfe06d593673961c320704a16ead76c09d9baa22ea279',
        'clients/android/app/src/main/res/values/strings.xml': '85e40c0044eaec9ebe8fb6f77d0a026ddc6bead90fb044237abd23b305fd2c39',
        'clients/android/app/src/main/res/values-ru/exit_radio.xml': 'bb5198a35cf336c3b364bb5ecd65285a948614a4f60b3d1434cec0e7d9b7608b',
        'clients/android/app/src/main/res/values/exit_radio.xml': 'f0147662d5ca508fba482cca46906a2198b2f7f4ae72d692a61631123ad07404',
    }
    reviewed_subscription_resources_beta119 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '120dfc00876e5603eb04edc3422023f6daf113744e3f112fa79136e9587af30e',
        'clients/android/app/src/main/res/values/strings.xml': 'e5db89007bb81fe8a7a78632eb8bd29ef2d1a35ca7f85970e8cc709f289e3b23',
    }
    reviewed_app_vpn_resources_beta122 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '77c9a48fbd500c1bfa80b1efb895e8a1976a621d53668b9a57d47c650f3f17c7',
        'clients/android/app/src/main/res/values/strings.xml': 'b9fe19d231f4dd80526178826b2213f602f6286ba480ca9fc9deb5874d691711',
    }
    reviewed_app_vpn_catalog_resources_beta123 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '025b8c5f82d87a54693660e288515e9e012d9da8c7b5876c5d0f1effe19f61fe',
        'clients/android/app/src/main/res/values/strings.xml': '5db570467d29199a7b6f93a7911494a0093269c6601cbc6b46c61f5871372303',
    }
    reviewed_support_resources_beta124 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '8c0837cbf6c56fcc0917f4db3ff89a4f90726abc604b7fe58d4d909c606038fc',
        'clients/android/app/src/main/res/values/strings.xml': '42b13c1ef5351aaed6e8323f634e341b72ea34b5a588e9313b8b38d2b4da6288',
    }
    reviewed_mesh_second_server_resources_20261224 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': 'c6f2af15a8d5ba9c9a8498bbdeeac5e173d918907e89f13347eeeb67e3dce738',
        'clients/android/app/src/main/res/values/strings.xml': 'e3bc2193a37b75f5043160c31725e8db3ab25fb24a9bef579803ef10374d1158',
    }
    # The other server may take over after a loss as well, so the line names no fault; source only.
    reviewed_mesh_limited_networks_resources_20261224 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': 'f2bf27a77d371564d150806ac476d86dc0b560a91ef2126ad30f31213183cb81',
        'clients/android/app/src/main/res/values/strings.xml': 'abd80041a84b47408083cf2dda542dcea96f2c3955ed8e49ac981c88219242af',
    }
    # The names, the new mark and the line under the name.
    reviewed_rename_resources_20261224 = {
        'clients/android/app/src/main/res/values/colors.xml': '70ebba20fbd9a231bcd09fc85d409dafc0c041356fec81d694c2f96a89a252b3',
        'clients/android/app/src/main/res/drawable/ic_brand.xml': '03cdd478b63b761a72a9a850e848d643bc31cf230c0c66f54316c8c5825506ce',
        'clients/android/app/src/main/res/drawable/ic_launcher_foreground.xml': 'cd6365cab7e9856bb2aa7445af3acd84d503de0eadd75b29369e7391ddd7c986',
        'clients/android/app/src/main/res/drawable/ic_launcher_monochrome.xml': 'ad4474e3d1e290d99da646a191d12e8fffc8b1b79d956894438a2caf595e0edc',
        'clients/android/app/src/main/res/drawable/ic_shield.xml': '4f824f2dfd82325670e6799c1051803744f5f235434936424c7542e01cfb17af',
        'clients/android/app/src/main/res/values-ru/connection_terminal.xml': 'd96e3e97637d2be460433e22e973c37c3b6effb4c14ab96a46e92d72c22c8b61',
        'clients/android/app/src/main/res/values-ru/exit_radio.xml': 'aedc6d482909c9cfc22ff817d51dfc8025795fafffac8a8296dae8ef8cb67f09',
        'clients/android/app/src/main/res/values-ru/readiness.xml': '597d7fc004d17c6ce3892b2042596d579fcb4168d29b91fa5c8fef52722ea85e',
        'clients/android/app/src/main/res/values-ru/strings.xml': '3759fcf5bc1c7d700d4ada26b2885cef15c5cdc074890c9c531b3f279c05f589',
        'clients/android/app/src/main/res/values/connection_terminal.xml': '829111cba260b09a67288f97d5c2cba6dde08e93825a828983d3f6dd07c18374',
        'clients/android/app/src/main/res/values/exit_radio.xml': '171b71f001fea2cedec5fb34f3c563aeefababaf04216573aea0eca34d7d6027',
        'clients/android/app/src/main/res/values/readiness.xml': 'd98ca00249b65b048fa4236ed37d02fb3e54d4572071a8c0b3a875b0ab7de9a8',
        'clients/android/app/src/main/res/values/strings.xml': '78c69a0a3538b0bacf20178093652f09370ba628fa6ed85db90700d820f23b48',
    }
    # Amsterdam 1 and 2 as in the operator panel, and the words of the globe.
    reviewed_globe_resources_20261225 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '8ec31f067257081c7ee22b513353ee7e3b5750148751b1823f4f9f5df221ac35',
        'clients/android/app/src/main/res/values/strings.xml': '895dbd64d9f8d519616e5a67c78650ef1a999ecc342adc523dbfee48abf38927',
    }
    # The names of the four sections are the names of their screens; words that the earlier screen alone used are gone.
    reviewed_home_resources_20261225 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '9c6bf44125f754561c1ccb090a2cf01d6828bd069a9b9e2fe3d764ee5a346bfc',
        'clients/android/app/src/main/res/values/strings.xml': '4d9524e319e887a7add3bd92d178f53bc540632220c2c6cce2684dd5d5dee2c7',
    }
    # The words of the settings are in a file of their own; words that the earlier list alone used are gone.
    reviewed_settings_resources_20261225 = {
        'clients/android/app/src/main/res/values-ru/exit_radio.xml': 'fd6104f6da1a2fcb08a27babab0bc1c06e5fadc5ab14019cb5facb45275f3cec',
        'clients/android/app/src/main/res/values-ru/readiness.xml': '9db4296f07053a4fa2acb9de13e98f70384ceb78186697fe7f186ab372fb41b9',
        'clients/android/app/src/main/res/values-ru/speed_profile.xml': 'e2efb4f059d6170c2c75a1cac7f76d35f0a284b0e254e34273826688c77d2974',
        'clients/android/app/src/main/res/values-ru/strings.xml': '8e1f6ecacde60b47c06673a0e6c9c569976174bf60b26ee2c4e164d215747068',
        'clients/android/app/src/main/res/values/exit_radio.xml': '808ca59a0b79212f2dddd4fcf3d019cb8e3159c74665293306ae53e8fbfb39e7',
        'clients/android/app/src/main/res/values/readiness.xml': '0aa07862c526a99b1efe91399997d37a6a49e7d829946d3bf03e06eafb2e99ca',
        'clients/android/app/src/main/res/values/speed_profile.xml': 'f9a0e52de048b49efc682da085a013837910142b93ed27acc1ceaeb8520f487b',
        'clients/android/app/src/main/res/values/strings.xml': '3d4b1866dd93c320dacfb64196ba7203a178dea2b1aa62891a8ec6649eaf6e06',
    }
    # The amber beat of the mark has the yellow of the application.
    reviewed_logo_resources_20261225 = {
        'clients/android/app/src/main/res/drawable/ic_brand.xml': '37a3fc2129d9f17d770878036afceb10bafd0ea0924077b3bcc9318c6622da1b',
        'clients/android/app/src/main/res/drawable/ic_launcher_foreground.xml': 'd520e6c1651fb3f60ec84818ee435119b36c8ea8d189b7f0add4312fb4a1c851',
    }
    # «Protocol» instead of «method», the word of the menu of the chats and the frame of the questions of the system.
    reviewed_look_resources_20261226 = {
        'clients/android/app/src/main/res/values-ru/strings.xml': '589d1e2ea941576d01d25b74765628887b57a974be43ae4007186e6a6f925c44',
        'clients/android/app/src/main/res/values/exit_theme.xml': 'dc08176d9981a4ca2f32f44ab82838a1dfe5e945812fc8db6afed01d6911f45a',
        'clients/android/app/src/main/res/values/strings.xml': '8aaf026e604756ce649036b284bdf97112b06709234e40f53cabda2eedfaa801',
    }
    # The new mark: a hexagon of six sides, the upper one is a yellow letter T, on the ground of its drawing.
    reviewed_hexagon_resources_20261226 = {
        'clients/android/app/src/main/res/drawable/ic_brand.xml': '80b856dee1db989a170540204f9edd5ecc88b4bc47e88910ee55ab29d20c44c3',
        'clients/android/app/src/main/res/drawable/ic_launcher_foreground.xml': '7f64b4d007e67ff1c5fee710acfc878030e426211fe25468ec261e34fff39eb6',
        'clients/android/app/src/main/res/drawable/ic_launcher_monochrome.xml': '905dd9a5c6ec9e8ad099ba18e3dcc9081c35c8ae973e44282af11975c0eaf591',
        'clients/android/app/src/main/res/drawable/ic_shield.xml': 'f486ea51fcefab79246da06c52c9e395d06c535aedb2165d8f5396f3c8661e6b',
        'clients/android/app/src/main/res/values/colors.xml': 'a38593f288c675249a7c21851fb0ca7ea24c8eeb219df263baa84e29e595372c',
    }
    # SERVER-LIST-20261226: the words of the servers of the list and of a chosen server that is gone; source only.
    reviewed_server_list_resources_20261226 = {
        'clients/android/app/src/main/res/values-ru/servers.xml': '05c031afc2b8c2b2837d237d68aff92ee3a529b3e22644fc60e894b1bad944c0',
        'clients/android/app/src/main/res/values-ru/strings.xml': '0890ebc06e6b27132a9ad33a44bf0408b90475a19b6d1b9e9558f352ae9218e2',
        'clients/android/app/src/main/res/values/servers.xml': '3bebbe639d5acf186092bc9da3f40dfeb4f7ad0d586b5d470fdbf298a9f2dfdb',
        'clients/android/app/src/main/res/values/strings.xml': '63dd7a2cee5d4677b7257ba4d6e3cbdbbfab7903936a3fdb39f9dad2a66e0dff',
    }
    reviewed_resources = {**reviewed_resources, **reviewed_subscription_resources_beta119,
                          **reviewed_app_vpn_resources_beta122, **reviewed_app_vpn_catalog_resources_beta123,
                          **reviewed_support_resources_beta124, **reviewed_mesh_second_server_resources_20261224,
                          **reviewed_mesh_limited_networks_resources_20261224,
                          **reviewed_rename_resources_20261224,
                          **reviewed_globe_resources_20261225,
                          **reviewed_home_resources_20261225,
                          **reviewed_settings_resources_20261225,
                          **reviewed_logo_resources_20261225,
                          **reviewed_look_resources_20261226,
                          **reviewed_hexagon_resources_20261226,
                          **reviewed_server_list_resources_20261226}
    changes = {'clients/android/app/src/main/java/com/familyconnect/app/FriendsActivity.java',
               'clients/android/app/src/main/java/com/familyconnect/app/ConnectionService.java',
               'clients/android/app/src/main/java/com/familyconnect/app/ChatAudio.java'}
    for name, expected in reference['android_ui_and_handlers'].items():
        if name not in changes:
            reviewed = reviewed_resources.get(name, reviewed_handlers.get(Path(name).name, expected))
            assert hashlib.sha256(restored.get(name, ROOT / name).read_bytes()).hexdigest() == reviewed, name


def test_route_globe_is_drawn_offline_and_keeps_no_place_of_the_phone():
    code = {name: (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app' / name).read_text()
            for name in ('Globe.java', 'WorldMap.java', 'RouteSign.java', 'RouteMapView.java', 'RouteLocation.java')}
    for name, source in code.items():
        for forbidden in ('WebView', 'java.net', 'HttpURLConnection', 'SharedPreferences', 'getPreferences', 'FileOutputStream',
                          'openFileOutput', 'android.util.Log', 'System.out', 'Diagnostic', 'setRepeatCount', 'Choreographer'):
            assert forbidden not in source, (name, forbidden)
    # A server gets a mark only at a confirmed place: the two built-in servers in Amsterdam, a server of the signed list where the
    # list puts it, the Russian one nowhere (its city is not known).
    assert 'if(target.equals("nl")||ControlFriendsCatalog.explicit(target))return AMSTERDAM;' in code['Globe.java']
    assert 'ServerList.current().find(target);return server==null?null:at(server.longitude,server.latitude);' in code['Globe.java']
    maps = ROOT / 'clients/android/app/src/main/assets/maps'
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in maps.glob('*.bin')} == {
        'coast.bin': '05eebd056794326d6fd83ca7cf6daad24c0a70af464a0eeda84f36e6dcc69179',
        'land-dots.bin': 'bbe680ca83f2d09684c44988ff1e017f79aafbf90d8f9f43d9be98b15313bb0d'}
    source = re.search(r"SOURCE\s*=\s*'([0-9a-f]{64})'", (ROOT / 'clients/android/maps/build.py').read_text()).group(1)
    notice = (maps / 'NOTICE.txt').read_text()
    assert source in notice and 'Copyright 2013-2019 Michael Bostock' in notice and 'public domain' in notice


def test_home_screen_needs_no_new_permission_and_keeps_only_the_chosen_view():
    app = ROOT / 'clients/android/app/src/main'
    names = ('Wheel', 'WheelMotion', 'WheelArt', 'HomeState', 'HomeSizes', 'HomeHead', 'HomeFull', 'HomeSimple', 'StateBlock',
             'NetworkReadings', 'LiveNetworkPanel', 'LoadTicks', 'LoadLine', 'ModeSwitch', 'WorldMap', 'Rows', 'Sheet', 'ServerRow', 'RoutePage')
    for name in names:
        source = (app / 'java/com/familyconnect/app' / (name + '.java')).read_text()
        for forbidden in ('WebView', 'java.net', 'HttpURLConnection', 'SharedPreferences', 'getPreferences', 'FileOutputStream',
                          'openFileOutput', 'android.util.Log', 'System.out', 'ConnectionService.', 'requestPermissions'):
            assert forbidden not in source, (name, forbidden)
    permissions = re.findall(r'<uses-permission android:name="android\.permission\.(\w+)"', (app / 'AndroidManifest.xml').read_text())
    assert sorted(permissions) == ['ACCESS_COARSE_LOCATION', 'ACCESS_NETWORK_STATE', 'FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_SPECIAL_USE',
                                   'INTERNET', 'POST_NOTIFICATIONS', 'QUERY_ALL_PACKAGES', 'READ_BASIC_PHONE_STATE',
                                   'RECEIVE_BOOT_COMPLETED', 'RECORD_AUDIO', 'REQUEST_INSTALL_PACKAGES']
    activity = (app / 'java/com/familyconnect/app/FriendsActivity.java').read_text()
    assert set(re.findall(r'\.put(?:Boolean|String)\("(\w+)"', activity)) == {
        'activated', 'device', 'country', 'gateway_id', 'transport', 'session_country', 'motion', 'simple_view'}
    # The approximate place is asked for only while a map is on the screen.
    assert 'private void follow(){if(loadResumed&&place.permitted()&&(route!=null||!simple&&dashboardRoot.getParent()!=null))place.start();else place.stop();}' in activity
    # The dotted letters are the ones of the website.
    assert "ROOT / 'site/fonts'" in (ROOT / 'clients/android/fonts/build.py').read_text()
    assert {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (app / 'res/font').iterdir()} == {
        'fc_matrix.ttf': '0572f4d39f46a074a5a4be232a86d8a8c9f98fbdf9142ed914d727e4bd25a7ae',
        'fc_matrix_solid.ttf': '606325bc702aa8feaad2d84947d922f3f531078feacd7e131f2be28f69fef3a0'}


def test_settings_give_no_consent_by_themselves_and_tell_everything_in_both_languages():
    app = ROOT / 'clients/android/app/src/main'
    code = {path.stem: path.read_text() for path in (app / 'java/com/familyconnect/app').glob('*.java')}
    for name in ('SettingsUi', 'SettingsPage', 'HelpPage', 'ExpertPage', 'SubscriptionState', 'Moments', 'Knob', 'Sign'):
        for forbidden in ('WebView', 'java.net', 'HttpURLConnection', 'SharedPreferences', 'getPreferences', 'FileOutputStream',
                          'openFileOutput', 'android.util.Log', 'System.out', 'requestPermissions', 'setRepeatCount', 'INFINITE'):
            assert forbidden not in code[name], (name, forbidden)
    # Each consent has one way in: the button of a window that says what is sent. Closing the window in any other way gives none.
    page = code['HelpPage']
    assert 'consent(R.string.online_title,R.string.online_lead,()->SupportAutomation.allow(activity),R.string.online_text)' in page
    assert ('consent(R.string.tech_title,R.string.tech_lead,()->TechnicalMetadataUpload.consent(activity,true),'
            'R.string.tech_text,R.string.tech_text_more)') in page
    assert 'sheet.button(R.string.allow,true,allow);sheet.button(R.string.not_now,false,()->{});return sheet;' in page
    assert {name: source.count('SupportAutomation.allow(') for name, source in code.items() if 'SupportAutomation.allow(' in source} == {'HelpPage': 1}
    assert {name: source.count('TechnicalMetadataUpload.consent(') for name, source in code.items()
            if 'TechnicalMetadataUpload.consent(' in source} == {'HelpPage': 2}
    assert '.putLong("until",System.currentTimeMillis()+7L*86400000)' in code['SupportAutomation']
    texts = [{item.attrib['name']: ''.join(item.itertext()) for item in ET.parse(app / 'res' / folder / 'settings.xml').getroot()}
             for folder in ('values', 'values-ru')]
    assert texts[0].keys() == texts[1].keys()
    for text in texts:
        for words in ('IP', 'Support ID', '7'):
            assert words in text['online_text']
        for words in ('SIM', 'gateway', 'ASN', 'GPS', 'IMEI', 'SSID/BSSID', 'cell ID'):
            assert words in text['tech_text']
        assert '7' in text['tech_text_more'] and 'P0/P1/P2' in text['usb_text'] and 'root' in text['usb_text']
    # The support names the places of its code as the programs do: the one of the phone and of the computer, and the one of earlier versions.
    section, code_name = texts[1]['set_help'], texts[1]['help_code']
    settings = ET.parse(app / 'res/values-ru/strings.xml').getroot().find("string[@name='dashboard_settings_short']").text
    desktop = (ROOT / 'clients/desktop/app.py').read_text()
    for words in (settings, section, code_name):
        assert f"('{words}', '" in desktop or f"('{words}','" in desktop, words
    earlier = json.loads((ROOT / 'clients/shared/android106-ui.json').read_text())['strings']['ru']['support_title']
    assert earlier == 'О приложении / Диагностика'
    for path in ('telegram_worker.py', 'threads.py'):
        source = (ROOT / 'control_plane/apps/console' / path).read_text()
        assert 'код поддержки (Support ID)' in source and f'{settings}, раздел «{section}»' in source
        assert f'В прежних версиях, на телефоне и на компьютере, это раздел «{earlier}»' in source


def test_accepted_jni_startup_observation_helper_is_in_public_source():
    helper = ROOT / 'pilot/android-restricted/native/startup_owner.go'
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == 'f9e96fdad59e255dc4808a196e146265d3ad77ead697b7ac33b2ebdbf99700f5'
    assert 'func retainStartup(' in helper.read_text()
    assert 'func startupStats(' in helper.read_text()
    assert '//go:build' not in helper.read_text()


def test_audio_linker_rejects_missing_speech_objects(tmp_path):
    with pytest.raises(ValueError, match='Incomplete'):
        audio.objects_for_link(tmp_path)


def test_audio_linker_requires_codebooks_and_excludes_other_modes(tmp_path):
    objects = tmp_path / 'src/CMakeFiles/codec2.dir'
    objects.mkdir(parents=True)
    for name in audio.SPEECH:
        (objects / (name + '.o')).touch()
    with pytest.raises(ValueError, match='codebooks'):
        audio.objects_for_link(tmp_path)
    (objects / 'codebook.c.o').touch()
    (objects / 'unrelated.c.o').touch()
    selected = audio.objects_for_link(tmp_path)
    assert len(selected) == len(audio.SPEECH) + 1
    assert not any(path.name == 'unrelated.c.o' for path in selected)


def test_workflow_exports_corresponding_source_without_building_gateway():
    workflow = (ROOT / '.github/workflows/clients.yml').read_text()
    android = workflow.split('  android:\n', 1)[1].split('  windows:\n', 1)[0]
    assert 'audio-generated/corresponding-source/' in android
    assert '--android-only' in android
    assert 'go build -trimpath -o ../restricted-release/bootstrap-broker' not in android
    assert 'go list -deps' in android
    assert 'mapfile -t packages < "$RUNNER_TEMP/android-carrier-packages"' in android
    assert '< <(go list' not in android
    assert './wholedevice ./restrictedowner ./startupdiag ./sessionprofile' in android
    assert 'go test -race "${packages[@]}"' in android
    assert 'go test -race ./...' not in android


def test_runtime_consent_harness_targets_system_button_and_checks_quiet_notification():
    harness = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AwgRuntimeTest.java').read_text()
    assert '"com.android.vpndialogs".contentEquals(node.getPackageName())' in harness
    assert 'findAccessibilityNodeInfosByViewId("android:id/button1")' in harness
    assert 'node.isVisibleToUser()' in harness
    assert 'automation.injectInputEvent(down,true)' in harness
    assert 'System VPN confirmation not found: roots=' in harness
    assert 'FLAG_ONLY_ALERT_ONCE' in harness and 'FLAG_ONGOING_EVENT' in harness
    assert 'quietNotification();traffic(type);quietNotification();' in harness


def test_runtime_consent_requires_awake_unlocked_emulator_without_bypassing_dialog():
    harness = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AwgRuntimeTest.java').read_text()
    consent = harness.split('void revokeThroughSystemDialog()', 1)[1].split('void quietNotification()', 1)[0]
    assert consent.index('shell("input keyevent 224")') < consent.index('consentCommand("am start -W -n ')
    assert 'shell("wm dismiss-keyguard")' in consent
    assert 'assertTrue("System VPN consent requires an interactive display",power.isInteractive())' in consent
    assert 'assertFalse("System VPN consent blocked by keyguard",keyguard.isKeyguardLocked())' in consent
    assert 'android.os.SystemClock.elapsedRealtime()+15000' in consent
    assert 'system_roots=' in consent and 'interactive=' in consent and 'locked=' in consent
    assert 'ACTIVATE_VPN allow' not in consent
    assert 'assertTrue("System VPN confirmation not found:' in consent and ',clicked);' in consent
    activity = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/RevokeVpnActivity.java').read_text()
    assert 'FLAG_KEEP_SCREEN_ON' in activity
    assert 'VpnService.prepare(this)' in activity and 'startActivityForResult(permission,1)' in activity
    runner = (ROOT / 'pilot/android-awg/run.py').read_text()
    assert "'logcat','-d','-b','main','-b','system','-b','crash','-t','2000'" in runner


def test_consent_diagnostics_are_bounded_and_do_not_dump_view_text_or_material():
    harness = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AwgRuntimeTest.java').read_text()
    consent = harness.split('void revokeThroughSystemDialog()', 1)[1].split('void quietNotification()', 1)[0]
    assert 'captured.size()<16384' in consent and 'packages.size()<8' in consent
    assert 'root.getText()' not in consent and 'getContentDescription()' not in consent
    assert 'appops get ' in consent and 'ACTIVATE_VPN allow' not in consent
    activity = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/RevokeVpnActivity.java').read_text()
    assert 'prepare_requires_confirmation=' in activity and 'activity_result request=' in activity
    runner = (ROOT / 'pilot/android-awg/run.py').read_text()
    assert "'FCConsent:I','*:S'" in runner and 'result.stdout[-65536:]' in runner
    assert runner.index('peer.kill()') < runner.index("'FCConsent:I'")
    diagnostics = (ROOT / '.github/workflows/clients.yml').read_text().split('name: FamilyConnect-Android-runtime-diagnostics', 1)[1].split('- uses:', 1)[0]
    assert 'android-consent.log' in diagnostics


def test_consent_answers_a_not_responding_window_of_another_process_only():
    harness = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AwgRuntimeTest.java').read_text()
    consent = harness.split('void revokeThroughSystemDialog()', 1)[1].split('void quietNotification()', 1)[0]
    assert '"android".contentEquals(root.getPackageName()))keepWaiting(root,' in consent
    waiting = consent.split('void keepWaiting(', 1)[1]
    assert waiting.index('assertFalse("The tested application stopped responding",') < waiting.index('ACTION_CLICK')
    assert '"android:id/aerr_wait"' in waiting and 'aerr_close' not in consent
    assert '", covering="+covering,clicked);' in consent
    runner = (ROOT / 'pilot/android-awg/run.py').read_text()
    assert "'am_anr:I','am_crash:I','FCConsent:I','*:S'" in runner


def test_runtime_ui_checks_match_retained_async_and_scroll_contracts():
    layout = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/DashboardLayoutRuntimeTest.java').read_text()
    audio = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/VoiceBubbleRuntimeTest.java').read_text()
    assert 'Dashboard must not scroll' not in layout
    assert 'Navigation must not scroll' in layout
    assert 'Scroll viewport must fit' in layout
    assert 'Control touch height' in layout
    assert 'verifyFailureControls(activity,root,w,h)' in layout
    assert 'selector.isShown()' in layout and 'selector.isEnabled()' in layout
    assert '"dashboard-failed-controls.png"' in layout
    assert 'verifySubstitute(activity,root,w,h)' in layout and '"dashboard-mesh-substitute.png"' in layout
    assert 'Synthetic failure requires an empty CI device' in layout
    assert 'audio.selected("preview")&&audio.playing("preview")' in audio
    assert 'Async audio must prepare and start before pause/seek' in audio
    assert 'Paused audio seek must advance' in audio


def test_language_runtime_waits_for_recreated_activity_not_old_matching_text():
    source = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AppLanguageRuntimeTest.java').read_text()
    assert 'previous.set(activity)' in source
    assert 'activity!=previous.get()' in source
    assert '!activity.isFinishing()&&!activity.isDestroyed()' in source
    assert 'language.equals(activity.getResources().getConfiguration().getLocales().get(0).getLanguage())' in source
    assert 'SystemClock.elapsedRealtime()+15000' in source
    assert 'Old settings callback cannot undo a newer language selection' in source
    settings = (ROOT / 'clients/android/app/src/main/java/com/familyconnect/app/SettingsUi.java').read_text()
    assert '!selectedLanguage.equals(AppLanguage.selected(activity))' in settings


def test_only_the_diagnostic_run_may_go_without_the_mesh_library():
    workflows = {path.name: path.read_text() for path in (ROOT / '.github/workflows').glob('*.yml')}
    assert [name for name, text in workflows.items() if 'FC_WITHOUT_MESH_LIBRARY' in text] == ['android-diagnostic.yml']
    assert 'pilot/android-restricted/build.py' not in workflows['android-diagnostic.yml']
    assert 'pilot/android-restricted/build.py --abi x86_64' in workflows['clients.yml']
