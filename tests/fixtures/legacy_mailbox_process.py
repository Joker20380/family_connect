"""Native mailbox test entry with the production --manifest startup argument."""
import argparse
from pathlib import Path
import runpy
import sys

parser = argparse.ArgumentParser()
for name in ('root', 'manifest', 'allowed', 'owner'):
    parser.add_argument('--'+name, required=True)
args = parser.parse_args()
entry = Path(__file__).with_name('mailbox_startup.py')
sys.argv = [str(entry), args.root, args.manifest, args.allowed, args.owner]
runpy.run_path(str(entry), run_name='__main__')
