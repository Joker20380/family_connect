"""Preserve both systemd bind lists when replacing a continuity socket source."""


def override(readonly, writable=''):
    for value in (readonly, writable):
        if not isinstance(value, str) or any(character in value for character in '\n\r\0'):
            raise ValueError('BIND_LIST_INVALID')
    if not readonly:
        raise ValueError('READONLY_BIND_LIST_EMPTY')
    return ('[Service]\nBindReadOnlyPaths=\nBindPaths=' + writable +
            '\nBindReadOnlyPaths=' + readonly + '\n')
