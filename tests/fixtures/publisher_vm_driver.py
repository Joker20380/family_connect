"""One durable pre-dispatch crashpoint in the marked synthetic publisher VM."""
import argparse
import json
import os
from pathlib import Path
import time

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
    print(json.dumps(phase(args.action, args.phase, args.operation, publisher_crash=crash)))


if __name__ == '__main__':
    main()
