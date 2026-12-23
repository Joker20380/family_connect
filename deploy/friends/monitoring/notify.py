#!/usr/bin/env python3
"""Send one operational message to a phone through Telegram or ntfy.

Reads {"title": "...", "text": "..."} from stdin. Channels and their secrets come only
from /etc/family-connect/alerts.json, which must be readable by its owner alone; they
are never printed. Channels are tried in order until one accepts the message, so a
second one covers a blocked first one. Exit code 0 means that a service accepted it.

    echo '{"title": "Проверка", "text": "Уведомления работают"}' | notify.py
"""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import urlsplit

CONFIGURATION = Path('/etc/family-connect/alerts.json')
TIMEOUT_SECONDS = 10
LIMIT_BYTES = 3500  # both services cut or refuse messages above 4096


def require(ok, code):
    if not ok:
        raise ValueError(code)


def load(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
            'CONFIGURATION_NOT_PRIVATE')
    value = json.loads(path.read_text())
    require(type(value) is dict and value.get('schema') == 1 and type(value.get('channels')) is list
            and value['channels'], 'NO_CHANNELS')
    return value['channels']


def cut(text, limit=LIMIT_BYTES):
    raw = text.encode()
    return text if len(raw) <= limit else raw[:limit].decode(errors='ignore') + '…'


def request(channel, title, text):
    """Address, extra headers and JSON body for one channel."""
    if channel.get('type') == 'telegram':
        token, chat = channel.get('token'), channel.get('chat_id')
        require(type(token) is str and re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+', token) and type(chat) in (int, str) and chat != '',
                'TELEGRAM_SETTINGS')
        return 'https://api.telegram.org/bot' + token + '/sendMessage', {}, dict(chat_id=chat, text=cut(title + '\n' + text))
    if channel.get('type') == 'ntfy':
        server, topic, token = channel.get('server', 'https://ntfy.sh'), channel.get('topic'), channel.get('token', '')
        require(type(topic) is str and re.fullmatch('[A-Za-z0-9_-]{1,64}', topic) and type(token) is str, 'NTFY_SETTINGS')
        return server.rstrip('/') + '/', {'Authorization': 'Bearer ' + token} if token else {}, dict(
            topic=topic, title=cut(title, 200), message=cut(text), priority=4)
    raise ValueError('UNKNOWN_CHANNEL')


def post(address, headers, body, *, connect=http.client.HTTPSConnection):
    """One HTTPS request without redirects: a redirect could carry the secret elsewhere."""
    parts = urlsplit(address)
    require(parts.scheme == 'https' and parts.hostname and parts.username is None, 'HTTPS_REQUIRED')
    connection = connect(parts.hostname, parts.port or 443, timeout=TIMEOUT_SECONDS)
    try:
        connection.request('POST', parts.path, json.dumps(body).encode(), {'Content-Type': 'application/json', **headers})
        response = connection.getresponse()
        response.read(65536)
        require(response.status == 200, 'HTTP_' + str(response.status))
    finally:
        connection.close()


def deliver(channels, title, text, *, send=post):
    """Try the channels in order; returns the errors, or None after the first success."""
    errors = []
    for number, channel in enumerate(channels, 1):
        try:
            send(*request(channel, title, text))
            return None
        except ValueError as error:
            errors.append(f'{number}:{error}')
        except (OSError, http.client.HTTPException) as error:
            errors.append(f'{number}:{type(error).__name__}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=Path, default=CONFIGURATION)
    options = parser.parse_args()
    try:
        message = json.loads(sys.stdin.read(65536))
        require(type(message) is dict and all(type(message.get(name)) is str and message[name] for name in ('title', 'text')),
                'INVALID_MESSAGE')
        errors = deliver(load(options.config), message['title'], message['text'])
    except (OSError, ValueError) as error:
        # Text of a JSON error could quote the file, so only known codes are printed.
        errors = [str(error) if re.fullmatch('[A-Z_0-9]+', str(error)) else type(error).__name__]
    if errors:
        print('Message was not delivered: ' + ', '.join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
