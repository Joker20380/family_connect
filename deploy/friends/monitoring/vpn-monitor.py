#!/usr/bin/env python3
"""Check the VPN the way a device uses it and warn a phone about trouble.

Every run, for every server: ask for settings with a test device, verify their signature,
then pass real HTTPS traffic through TCP and through AWG. AWG works in its own network
namespace, so routes and DNS of this machine never change. Checks that need other
programs (MESH traffic, services on the nodes) are commands from the configuration;
their exit code is the result. Dates that end soon are reported ahead of time.

Results stay in the state file: `vpn-monitor.py --show` prints them. The file has no
keys, profiles or addresses. A phone hears about a change once, through notify.py.
"""
import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

CONFIGURATION = Path('/etc/family-connect/vpn-monitor.json')
STATE = Path('/var/lib/family-connect-vpn-monitor/state.json')
RUNTIME = Path('/run/family-connect-vpn-monitor')
NOTIFIER = Path(__file__).resolve().with_name('notify.py')

NAMESPACE, INTERFACE = 'fc-monitor', 'fcmon0'
# Public addresses of the check itself: one reports the exit, the other is a 87 KB file.
TRACE = 'https://www.cloudflare.com/cdn-cgi/trace'
DATA = 'https://cdnjs.cloudflare.com/ajax/libs/jquery/3.7.1/jquery.min.js'
DATA_BYTES = 65536
FAILURES_BEFORE_ALERT = 2
HOUR = 3600
LIMITS = dict(owner=(24*HOUR, 6*HOUR), catalog=(14*24*HOUR, 3*24*HOUR), certificate=(48*HOUR, 12*HOUR))

SERVERS = {'nl-amsterdam-1': 'Амстердам 1', 'nl-amsterdam-2': 'Амстердам 2'}
KINDS = dict(settings='выдача настроек', tcp='TCP', awg='AWG', mesh='MESH', services='службы')
REASONS = dict(SERVICE_UNAVAILABLE='сервер настроек не отвечает или вернул ошибку', ACCESS_REJECTED='тестовому устройству отказано в доступе',
    INVALID_RESPONSE='ответ или подпись не прошли проверку', START_FAILED='программа проверки не запустилась',
    NO_REPLY='нет ответа через VPN', WRONG_EXIT='трафик вышел не через этот сервер',
    DATA_STALLED='соединение есть, но данные не доходят', COMMAND_FAILED='проверка завершилась ошибкой',
    TIMEOUT='проверка не уложилась во время', NO_SETTINGS='нет настроек для проверки', UNREADABLE='не удалось прочитать срок')


class Failed(Exception):
    """A known reason; never carries a profile, an address or program output."""


class NoNetwork(Exception):
    """The monitor itself is offline: nothing can be said about the VPN and nobody can be told."""


def run(arguments, *, timeout=20):
    return subprocess.run(arguments, check=True, capture_output=True, timeout=timeout).stdout.decode(errors='replace')


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def traffic(prefix, options, exit_address):
    """HTTPS through one tunnel: the right exit first, then more than 64 KB of data."""
    command = [*prefix, 'curl', '--disable', '--silent', '--fail', '--proto', '=https',
               '--connect-timeout', '8', '--max-time', '15', *options]
    try:
        answer = run([*command, TRACE])
    except subprocess.SubprocessError:
        raise Failed('NO_REPLY') from None
    if 'ip=' + exit_address not in answer.splitlines():
        raise Failed('WRONG_EXIT')
    try:
        size = run([*command, '--output', '/dev/null', '--write-out', '%{size_download}', DATA])
    except subprocess.SubprocessError:
        raise Failed('DATA_STALLED') from None
    if int(size) < DATA_BYTES:
        raise Failed('DATA_STALLED')


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def private(path, text):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as output:
        output.write(text)


def check_tcp(profile, programs, folder):
    from clients.desktop.profile_config import parse_tcp, tcp_config
    server = parse_tcp(profile.tcp)
    configuration, port = tcp_config(server, 'fctcp' + secrets.token_hex(4)), free_port()
    configuration['inbounds'] = [dict(listen='127.0.0.1', port=port, protocol='socks', settings=dict(auth='noauth', udp=False))]
    configuration['outbounds'][0]['streamSettings'].pop('sockopt')
    private(folder/'tcp.json', json.dumps(configuration))
    process = subprocess.Popen([programs['xray'], 'run', '-config', str(folder/'tcp.json')],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for attempt in range(50):
            if process.poll() is not None:
                raise Failed('START_FAILED')
            with contextlib.suppress(OSError), socket.create_connection(('127.0.0.1', port), timeout=1):
                break
            time.sleep(.1)
        else:
            raise Failed('START_FAILED')
        traffic([], ['--noproxy', '', '--socks5-hostname', '127.0.0.1:' + str(port)], server['server'])
    finally:
        stop(process)


@contextlib.contextmanager
def namespace(dns):
    """A network of its own for one AWG check, removed in every case."""
    resolver = Path('/etc/netns')/NAMESPACE

    def remove():
        subprocess.run(['ip', 'netns', 'del', NAMESPACE], capture_output=True, timeout=10)
        shutil.rmtree(resolver, ignore_errors=True)

    remove()  # leftovers of an interrupted run
    try:
        resolver.mkdir(parents=True)
        (resolver/'resolv.conf').write_text('nameserver ' + dns + '\n')
        run(['ip', 'netns', 'add', NAMESPACE])
        yield ['ip', '-n', NAMESPACE]
    finally:
        remove()


def check_awg(profile, programs, folder):
    from clients.desktop.profile_config import parse
    parts = parse(profile.awg, allow_awg=True, allow_awg31=True)
    interface, exit_address = parts['Interface'], parts['Peer']['Endpoint'].rsplit(':', 1)[0]
    private(folder/'awg.conf', '\n'.join(line for line in profile.awg.splitlines()
                                         if line.split('=')[0].strip() not in ('Address', 'DNS', 'MTU')) + '\n')
    # The program starts outside, so its encrypted packets use the normal network;
    # only the tunnel side is moved into the namespace.
    process = subprocess.Popen([programs['amneziawg-go'], '-f', INTERFACE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for attempt in range(50):
            if process.poll() is not None:
                raise Failed('START_FAILED')
            if Path('/sys/class/net', INTERFACE).exists():
                break
            time.sleep(.1)
        with namespace(interface['DNS'].split(',')[0].strip()) as inside:
            try:
                run([programs['awg'], 'setconf', INTERFACE, str(folder/'awg.conf')])
                run(['ip', 'link', 'set', INTERFACE, 'netns', NAMESPACE])
                run([*inside, 'address', 'add', profile.address, 'dev', INTERFACE])
                run([*inside, 'link', 'set', INTERFACE, 'mtu', interface.get('MTU', '1280'), 'up'])
                run([*inside, 'route', 'add', 'default', 'dev', INTERFACE])
            except subprocess.SubprocessError:
                raise Failed('START_FAILED') from None
            traffic(['ip', 'netns', 'exec', NAMESPACE], ['--noproxy', '*'], exit_address)
    finally:
        stop(process)


def owner(configuration):
    """The test device, handled by the same code as the desktop client."""
    import httpx
    from provisioning.friends_owner import FriendsOwner
    return FriendsOwner(configuration['identity'], configuration['anchor'], http_factory=lambda: httpx.Client(
        base_url=configuration['server'], timeout=12, follow_redirects=False, trust_env=False))


def settings(configuration, gateway):
    from provisioning.friends import FriendsError
    try:
        return owner(configuration).configuration(gateway)
    except FriendsError as error:
        raise Failed(str(error).upper()) from None


def saved_settings(configuration, gateway):
    """The last verified profile, so that a silent settings server does not hide the state of the VPN."""
    store = owner(configuration)._store(selection=True)
    with store._locked() as directory:
        cache = store._current(directory)[0]
        if gateway not in cache:
            raise Failed('NO_SETTINGS')
        return store._verify(cache[gateway], gateway)


def check_network():
    """This machine without the VPN: tells a VPN failure from a lost connection of the monitor."""
    try:
        run(['curl', '--disable', '--noproxy', '*', '--silent', '--fail', '--proto', '=https', '--max-time', '15', TRACE])
    except subprocess.SubprocessError:
        raise Failed('NO_REPLY') from None


def check_command(arguments):
    try:
        run(arguments, timeout=120)
    except subprocess.TimeoutExpired:
        raise Failed('TIMEOUT') from None
    except (OSError, subprocess.SubprocessError):
        raise Failed('COMMAND_FAILED') from None


def certificate_end(address):
    host, port = address.rsplit(':', 1)
    with socket.create_connection((host, int(port)), timeout=10) as plain, \
            ssl.create_default_context().wrap_socket(plain, server_hostname=host) as secure:
        return ssl.cert_time_to_seconds(secure.getpeercert()['notAfter'])


def catalog_end(address):
    """Only the date: the applications themselves verify the signature."""
    import base64
    with urllib.request.urlopen(address, timeout=15) as response:
        return json.loads(base64.b64decode(json.loads(response.read(65537))['payload']))['expires_at']


def timed(check, *arguments):
    """(result, reason, milliseconds, value) of one check; an unknown error is a failure too."""
    started = time.monotonic()
    value, reason = None, ''
    try:
        value = check(*arguments)
    except Failed as error:
        reason = str(error)
    except Exception as error:
        reason = 'UNEXPECTED_' + type(error).__name__
    return not reason, reason, round((time.monotonic() - started)*1000), value


def collect(configuration, *, tools=None):
    """All checks of one run, one after another: this machine and the servers stay idle."""
    tools = tools or dict(settings=settings, saved=saved_settings, tcp=check_tcp, awg=check_awg, network=check_network,
                          command=check_command, certificate=certificate_end, catalog=catalog_end)
    checks, dates, tunnels = {}, [], []
    for gateway in configuration['gateways']:
        ok, reason, duration, profile = timed(tools['settings'], configuration, gateway)
        checks['settings:' + gateway] = (ok, reason, duration)
        if profile is None:
            profile = timed(tools['saved'], configuration, gateway)[3]
        for kind in ('tcp', 'awg'):
            if profile is None:
                checks[kind + ':' + gateway] = (False, 'NO_SETTINGS', 0)
                continue
            with tempfile.TemporaryDirectory(dir=configuration.get('runtime', RUNTIME)) as folder:
                checks[kind + ':' + gateway] = timed(tools[kind], profile, configuration['programs'], Path(folder))[:3]
            tunnels.append(checks[kind + ':' + gateway][0])
    if tunnels and not any(tunnels) and not timed(tools['network'])[0]:
        raise NoNetwork()
    for name, arguments in configuration.get('commands', {}).items():
        checks[name] = timed(tools['command'], arguments)[:3]
    for kind, entries in (('certificate', configuration.get('certificates', {})), ('catalog', configuration.get('catalogs', {}))):
        for name, address in entries.items():
            ok, reason, duration, until = timed(tools[kind], address)
            checks[kind + ':' + name] = (ok, '' if ok else 'UNREADABLE', duration)
            if ok:
                dates.append((kind, name, until))
    for name, until in configuration.get('deadlines', {}).items():
        dates.append(('owner', name, datetime.fromisoformat(until).timestamp()))
    return checks, dates


def title(name):
    kind, _, target = name.partition(':')
    if kind in ('certificate', 'catalog'):
        return ('Сертификат ' if kind == 'certificate' else 'Каталог ') + target
    return SERVERS.get(target, target) + ', ' + KINDS.get(kind, kind)


def update(state, checks, dates, now):
    """Remember the results; return the lines to send and the state to keep once they are sent."""
    bad, good, soon, records, warned = [], [], [], {}, {}
    for name, (ok, reason, duration) in checks.items():
        old = state['checks'].get(name, {})
        same = old.get('ok') == ok
        record = dict(ok=ok, reason=reason, duration_ms=duration, since=old['since'] if same else now, checked_at=now,
                      failures=0 if ok else old.get('failures', 0) + 1, alerted=old.get('alerted', False))
        if not ok and not record['alerted'] and record['failures'] >= FAILURES_BEFORE_ALERT:
            bad.append(title(name) + ': ' + REASONS.get(reason, reason))
            record['alerted'] = True
        elif ok and record['alerted']:
            good.append(title(name) + ': снова работает')
            record['alerted'] = False
        records[name] = record
    for kind, name, until in dates:
        key = kind + ':' + name + ':' + str(int(until))
        reached = [limit for limit in (*LIMITS[kind], 0) if until - now <= limit]
        announced = state['warned'].get(key)
        if reached and (announced is None or min(reached) < announced):
            announced, left = min(reached), max(0, int(until - now))
            label = {'owner': name, 'catalog': 'Каталог ' + name, 'certificate': 'Сертификат ' + name}[kind]
            ends = datetime.fromtimestamp(until, timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
            remaining = 'срок закончился' if not left else 'осталось ' + (
                str(left//(24*HOUR)) + ' дн.' if left >= 48*HOUR else str(left//HOUR) + ' ч.')
            soon.append(label + ': ' + remaining + ', до ' + ends)
        if announced is not None:
            warned[key] = announced
    lines = [*bad, *soon, *good]
    heading = 'VPN: есть проблема' if bad else 'VPN: скоро закончится срок' if soon else 'VPN: снова работает'
    return heading, lines, dict(checks=records, warned=warned, checked_at=now)


def load(path):
    try:
        value = json.loads(path.read_text())
        if type(value['checks']) is dict and type(value['warned']) is dict:
            return value
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return dict(checks={}, warned={})


def save(path, value):
    pending = path.with_suffix('.pending')
    pending.write_text(json.dumps(value, sort_keys=True))
    os.replace(pending, path)


def send(heading, lines):
    try:
        subprocess.run([sys.executable, '-I', str(NOTIFIER)], input=json.dumps(dict(title=heading, text='\n'.join(lines))).encode(),
                       check=True, capture_output=True, timeout=45)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def cycle(configuration, path, *, tools=None, deliver=send, now=None):
    now = int(time.time()) if now is None else now
    before = load(path)
    try:
        checks, dates = collect(configuration, tools=tools)
    except NoNetwork:
        print(json.dumps(dict(vpn_monitor=dict(error='NO_NETWORK'))), flush=True)
        return False
    heading, lines, after = update(before, checks, dates, now)
    delivered = not lines or deliver(heading, lines)
    if not delivered:
        # Keep the results, but leave the message pending for the next run.
        for name, record in after['checks'].items():
            record['alerted'] = before['checks'].get(name, {}).get('alerted', False)
        after['warned'] = {key: limit for key, limit in before['warned'].items() if key in after['warned']}
    save(path, after)
    print(json.dumps(dict(vpn_monitor=dict(failed=sorted(name for name, value in checks.items() if not value[0]),
                                           checks=len(checks), message='none' if not lines else 'sent' if delivered else 'NOT_SENT'))), flush=True)
    return delivered


def show(state):
    for name, record in sorted(state['checks'].items()):
        since = datetime.fromtimestamp(record['since'], timezone.utc).strftime('%d.%m %H:%M UTC')
        print(('работает ' if record['ok'] else 'НЕ РАБОТАЕТ ') + 'с ' + since + '  ' + title(name)
              + ('' if record['ok'] else ': ' + REASONS.get(record['reason'], record['reason'])) + f"  ({record['duration_ms']} мс)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=Path, default=CONFIGURATION)
    parser.add_argument('--state', type=Path, default=STATE)
    parser.add_argument('--show', action='store_true', help='print the last results and exit')
    options = parser.parse_args()
    if options.show:
        show(load(options.state))
        return 0
    os.umask(0o077)
    configuration = json.loads(options.config.read_text())
    if configuration.get('schema') != 1:
        raise SystemExit('Unsupported configuration')
    return 0 if cycle(configuration, options.state) else 1


if __name__ == '__main__':
    sys.exit(main())
