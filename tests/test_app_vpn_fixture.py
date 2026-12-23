import datetime
import http.server
import importlib.util
import itertools
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import threading

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import pytest


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'pilot/android-app-vpn'/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request_during_incomplete_handshake(tmp_path, server_type):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
                   .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
                   .not_valid_after(now+datetime.timedelta(hours=1))
                   .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]), False).sign(key, hashes.SHA256()))
    cert_path, key_path = tmp_path/'certificate.pem', tmp_path/'key.pem'
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_path, key_path)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'DIRECT')

        def log_message(self, *args):
            pass

    server = server_type(('127.0.0.1', 0), Handler, context)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    blocked = socket.create_connection(server.server_address, timeout=1)
    try:
        client = ssl.create_default_context(cafile=str(cert_path))
        with socket.create_connection(server.server_address, timeout=1) as connection:
            with client.wrap_socket(connection, server_hostname='localhost') as secure:
                secure.sendall(b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n')
                with secure.makefile('rb') as response:
                    assert b'DIRECT' in response.read()
    finally:
        blocked.close()
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)
    assert not worker.is_alive()


def test_incomplete_tls_handshake_does_not_block_other_probes(tmp_path):
    request_during_incomplete_handshake(tmp_path, load('fixture').RoutingHTTPServer)


def test_collect_retains_failed_probe_and_other_receipts(tmp_path, monkeypatch):
    module = load('run')
    results = iter([subprocess.CompletedProcess([], 0, '[{"ipv4_error":"SocketTimeoutException"}]', ''),
                    subprocess.CompletedProcess([], 1, '', 'missing'),
                    subprocess.CompletedProcess([], 0, '{"ok":true}', '')])
    monkeypatch.setattr(module.subprocess, 'run', lambda *args, **kwargs: next(results))
    assert module.collect_receipts(['adb'], tmp_path, ['routing', 'absent', 'catalog']) == ['absent']
    assert json.loads((tmp_path/'routing.json').read_text())[0]['ipv4_error'] == 'SocketTimeoutException'
    assert json.loads((tmp_path/'catalog.json').read_text()) == {'ok': True}


def fake_adb(tmp_path, monkeypatch, *installs):
    """Put a real adb process on PATH: each install either hangs or prints the given answer."""
    calls = tmp_path/'calls'
    for number, answer in enumerate(installs, 1):
        (tmp_path/f'answer-{number}').write_text(answer)
    adb = tmp_path/'bin/adb'
    adb.parent.mkdir()
    adb.write_text(f"""#!/bin/sh
shift 2
echo "$*" >> '{calls}'
[ "$1" = install ] || {{ echo "state of $1"; exit 0; }}
answer=$(cat '{tmp_path}/answer-'"$(grep -c '^install ' '{calls}')")
[ "$answer" = hang ] && exec sleep 60
echo "$answer"
case "$answer" in Failure*) exit 1;; esac
""")
    adb.chmod(0o755)
    monkeypatch.setenv('PATH', str(adb.parent), prepend=os.pathsep)
    module = load('run')
    monkeypatch.setattr(module, 'INSTALL_TIMEOUT', 1)
    return module, lambda: [line for line in calls.read_text().splitlines() if line.startswith('install ')]


def test_hung_installation_is_reported_and_repeated_once(tmp_path, monkeypatch, capsys):
    module, installs = fake_adb(tmp_path, monkeypatch, 'hang', 'Success')
    module.install(['adb', '-s', 'emulator-5554'], Path('app-debug.apk'), ['-r'])
    assert installs() == ['install -r app-debug.apk']*2
    report = capsys.readouterr().out
    assert 'adb install app-debug.apk: no answer in 1 s' in report
    assert 'state of shell' in report and 'state of logcat' in report


def test_installation_hung_twice_fails(tmp_path, monkeypatch):
    module, installs = fake_adb(tmp_path, monkeypatch, 'hang', 'hang', 'Success')
    with pytest.raises(RuntimeError, match='hung twice'):
        module.install(['adb', '-s', 'emulator-5554'], Path('app-debug.apk'), ['-r'])
    assert len(installs()) == 2


@pytest.mark.parametrize('answer, error', [('Failure [INSTALL_FAILED_INVALID_APK]', subprocess.CalledProcessError),
                                           ('Performing Streamed Install', RuntimeError)])
def test_refused_installation_is_not_repeated(tmp_path, monkeypatch, answer, error):
    module, installs = fake_adb(tmp_path, monkeypatch, answer, 'Success')
    with pytest.raises(error):
        module.install(['adb', '-s', 'emulator-5554'], Path('app-debug.apk'), ['-r'])
    assert len(installs()) == 1


WIFI_NOW = 'NetworkAgentInfo{network{100}  handle{432902426637}  ni{WIFI CONNECTED extra: } Score(60)}'
WIFI_BEFORE_ANDROID_12 = 'NetworkAgentInfo{ ni{[type: WIFI[], state: CONNECTED/CONNECTED, reason: (unspecified)]}  network{100}}'
MOBILE = 'NetworkAgentInfo{network{101}  handle{437197393933}  ni{MOBILE[LTE] CONNECTED extra: internet} nc{WIFI}}'


def one_network(monkeypatch, api, states):
    module, switched, clock = load('run'), [], itertools.count()
    monkeypatch.setattr(module, 'ask', lambda adb, query: next(states) if 'dumpsys' in query else switched.append(' '.join(query[2:])))
    monkeypatch.setattr(module, 'NETWORK_TIMEOUT', 5)
    monkeypatch.setattr(module.time, 'sleep', lambda seconds: None)
    monkeypatch.setattr(module.time, 'monotonic', lambda: next(clock))
    return lambda: module.leave_one_network(['adb'], api), switched


@pytest.mark.parametrize('wifi', [WIFI_NOW, WIFI_BEFORE_ANDROID_12])
def test_probes_start_only_on_the_mobile_network(monkeypatch, wifi):
    states = iter([f'Active default network: 100\n{wifi}\n{MOBILE}', f'Active default network: 101\n{wifi}\n{MOBILE}',
                   'Active default network: none', f'Active default network: 101\n{MOBILE}'])
    leave, switched = one_network(monkeypatch, 31, states)
    assert leave() == 'mobile' and next(states, None) is None
    assert switched == ['data enable']+['wifi disable']*4


def test_probes_start_only_on_wifi_where_android_reopens_its_mobile_network(monkeypatch):
    states = iter([f'Active default network: 100\n{WIFI_NOW}\n{MOBILE}', f'Active default network: 100\n{WIFI_NOW}'])
    leave, switched = one_network(monkeypatch, 35, states)
    assert leave() == 'Wi-Fi' and next(states, None) is None
    assert switched == ['wifi enable']+['data disable']*2


@pytest.mark.parametrize('api, left, state', [(31, 'Wi-Fi', WIFI_NOW), (35, 'mobile', MOBILE)])
def test_emulator_without_the_wanted_network_keeps_the_other(monkeypatch, capsys, api, left, state):
    states = iter(['Active default network: none']*6+[f'Active default network: 104\n{state}'])
    leave, switched = one_network(monkeypatch, api, states)
    assert leave() == left and next(states, None) is None
    assert switched[-2:] == {'Wi-Fi': ['wifi enable', 'data disable'], 'mobile': ['data enable', 'wifi disable']}[left]
    assert 'network alone in 5 s:\nActive default network: none' in capsys.readouterr().out


def test_emulator_without_any_network_is_an_error(monkeypatch):
    leave, _ = one_network(monkeypatch, 35, itertools.repeat('Active default network: none'))
    with pytest.raises(RuntimeError, match='neither'):
        leave()


def test_failed_instrumentation_is_explained_in_the_job_log(monkeypatch, capsys):
    module = load('run')
    test = 'serviceConnectPendingAndResumeUseDifferentSnapshots'
    log = ['12-23 03:20:00.000 I/chatty  (  1): unrelated']*3
    log += ['12-23 03:20:30.000 E/TestRunner( 900): assumption failed: skipped(com.familyconnect.app.AppVpnRuntimeTest)']
    log += [f'12-23 03:21:{number % 60:02}.000 D/ConnectivityService(  500): event {number}' for number in range(300)]
    log += ['12-23 03:21:59.980 W/libc    ( 2065): Access denied finding property "ro.hardware.chipname"',
            '12-23 03:21:59.990 I/wpa_supplicant(  700): wlan0: CTRL-EVENT-DISCONNECTED',
            f'12-23 03:22:00.000 E/TestRunner( 900): failed: {test}(com.familyconnect.app.AppVpnRuntimeTest)',
            '12-23 03:22:09.000 D/ConnectivityService(  500): after the failure']
    asked = []
    monkeypatch.setattr(module, 'ask', lambda adb, query: asked.append(query) or '\n'.join(log))
    module.report_failure(['adb'], f"""INSTRUMENTATION_STATUS: test={test}
INSTRUMENTATION_STATUS_CODE: -2
INSTRUMENTATION_RESULT: stream=
There was 1 failure:
1) {test}(com.familyconnect.app.AppVpnRuntimeTest)
java.lang.AssertionError: State timeout: checking {'A'*80}
FAILURES!!!
INSTRUMENTATION_CODE: -1
""", '12-23 03:20:00.000')
    assert asked[0][-2:] == ['-T', '12-23 03:20:00.000']
    report = capsys.readouterr().out
    assert report.startswith('INSTRUMENTATION_RESULT:') and 'State timeout: checking [redacted]' in report
    assert report.count(test) == 2 and 'event 299' in report and 'CTRL-EVENT-DISCONNECTED' in report
    assert 'unrelated' not in report and 'event 100\n' not in report and 'after the failure' not in report
    assert 'Access denied' not in report


def test_ci_retains_per_app_setup_and_service_failure_evidence():
    workflow = (ROOT/'.github/workflows/clients.yml').read_text()
    for api in (35, 27, 28, 31):
        assert (f"bash -o pipefail -c 'python3 -u pilot/android-app-vpn/run.py --serial emulator-5554 "
                f'--out "$RUNNER_TEMP/app-vpn-api{api}" 2>&1 | tee "$RUNNER_TEMP/app-vpn-api{api}-harness.log"\'') in workflow
    upload = workflow.split('name: Save per-app routing receipts', 1)[1].split('      - name:', 1)[0]
    assert 'if: always()' in upload
    for path in ('app-vpn-api*-harness.log', 'app-vpn-api*/fixture.log',
                 'app-vpn-api*/fixture/awg.log', 'app-vpn-api*/fixture/xray.log',
                 'app-vpn-api*/fixture/traffic.json', 'app-vpn-api*/service.json'):
        assert '${{ runner.temp }}/'+path in upload
    fixture_paths = {line.strip() for line in upload.splitlines() if '/fixture/' in line}
    assert fixture_paths == {'${{ runner.temp }}/app-vpn-api*/fixture/'+name
                             for name in ('awg.log', 'xray.log', 'traffic.json', 'dns.json')}
