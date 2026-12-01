"""Bounded child reason protocol; traceback categories are not primary reasons."""
import json
import re
import sys

PREFIX = 'FC_APPLICATION_CHILD_REASON '
CODE = r'(?:INITIAL|PUBLISHER|APPLICATION|LAB|LEGACY)_[A-Z][A-Z0-9_]{1,100}'


def emit(error):
    if type(error) is ValueError and len(error.args) == 1 and type(error.args[0]) is str and re.fullmatch(CODE,error.args[0]):
        try:
            print(PREFIX+json.dumps(dict(schema=1,error_type='ValueError',reason=error.args[0])),file=sys.stderr,flush=True)
        except Exception:
            pass


def primary(errors):
    if len(errors) > 131072:
        return None
    lines = [line for line in errors.splitlines() if line.startswith(PREFIX.encode())]
    if len(lines) != 1 or len(lines[0]) > 512:
        return None
    try:
        from scripts.control_ha_mailbox_startup import unique
        value = json.loads(lines[0][len(PREFIX):],object_pairs_hook=unique)
        if (type(value) is dict and set(value) == {'schema','error_type','reason'} and
                type(value['schema']) is int and value['schema'] == 1 and value['error_type'] == 'ValueError' and
                type(value['reason']) is str and re.fullmatch(CODE,value['reason'])):
            return value
    except (ValueError,TypeError,UnicodeDecodeError):
        pass
    return None
