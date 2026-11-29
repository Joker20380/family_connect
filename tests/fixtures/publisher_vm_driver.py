"""One durable pre-dispatch crashpoint in the marked synthetic publisher VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid

from application_runtime import phase
from control.docker_cold import publish


def main():
    assert os.geteuid() == 0 and Path('/etc/fc-disposable-vm').read_text() == 'fc-cold-vm-20261128'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['apply', 'observe', 'resume'])
    parser.add_argument('phase')
    parser.add_argument('operation', type=Path)
    args = parser.parse_args()
    home = Path(__file__).resolve().parent
    def crash(point):
        if point == 'before-create' and not (home / 'continue-authorized').exists():
            plan = json.loads((args.operation / 'plan.json').read_bytes())
            assert (args.operation / 'application-publisher-intent.json').exists()
            publish(args.operation / 'publisher-crashpoint.json', dict(point=point,
                binding=plan['publisher']['binding'], boot=plan['publisher']['boot'], pid=os.getpid()))
            while not (home / 'continue-authorized').exists():
                time.sleep(.05)
    try:
        print(json.dumps(phase(args.action, args.phase, args.operation, publisher_crash=crash)))
    except Exception as error:
        text = str(error)
        category = text if re.fullmatch(r'(?:PUBLISHER|LAB|APPLICATION)_[A-Z0-9_]{1,100}', text) else 'LAB_CALLBACK_EXCEPTION'
        diagnostic = dict(operation=args.operation.name, phase=args.phase, action=args.action,
            source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            error_type=type(error).__name__, category=category, exit_status=1, errno=getattr(error, 'errno', None))
        try:
            publish(args.operation / ('driver-diagnostic-' + uuid.uuid4().hex + '.json'), diagnostic)
        except Exception as evidence_error:
            diagnostic['receipt_error'] = type(evidence_error).__name__
        print(json.dumps(diagnostic), file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
