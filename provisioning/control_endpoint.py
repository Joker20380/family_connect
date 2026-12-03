"""Build-bound MESH control owner; no network discovery or request replay."""

import re

HOST = '185.10.158.212'
PORT = 8443
ORIGIN = 'https://' + HOST + ':' + str(PORT)


def url(path):
    if (type(path) is not str
            or not re.fullmatch(r'/(?:friends/[a-z0-9/-]+|status/server-load\.json)', path)
            or '//' in path or path.endswith('/')):
        raise ValueError('Invalid control path')
    return ORIGIN + path
