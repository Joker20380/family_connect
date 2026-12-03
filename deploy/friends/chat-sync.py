"""Root-owned timer entry point; never emits the membership list."""
import argparse
from pathlib import Path
import sys
if __name__=='__main__':sys.path.insert(0,'/opt/apps/family_connect/friends-access/app')
from control.capture_gate import Busy, Gate
from control.friends.access import Access
from control.friends.chat import ChatAccess
from control.friends.chat_sync import synchronize
from control.friends.chat_sync import ROOT

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture-gate',type=Path)
    parser.add_argument('--root',type=Path,default=ROOT)
    args=parser.parse_args(argv)
    if not args.root.is_absolute() or args.root!=args.root.resolve():parser.error('Canonical absolute registry root required')
    try:
        with Gate(args.capture_gate).operation():
            access=Access(args.root/'access.db')
            snapshot,node=synchronize(ChatAccess(access),root=args.root)
            if (args.root/'chat-support.json').exists():
                from control.friends.support import publish
                publish(access,args.root,node)
    except Busy:return 75
    except Exception:return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
