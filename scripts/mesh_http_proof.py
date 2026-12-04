"""Bind accepted local retirement to a relocation; does not retire or activate anything."""
import argparse
import json
import os
from pathlib import Path
import re
import time

from scripts import mesh_http_retirement as retirement


def attest(root, plan_sha256, operation, manifest_sha256, expires_at, retirement_sha256, *, static_close=None):
    retirement.require(os.geteuid() == 0 and re.fullmatch('[a-z0-9-]{8,100}', operation) and
                       re.fullmatch('[a-f0-9]{64}', manifest_sha256), 'PROOF_SCOPE')
    retirement.require(type(expires_at) is int and 0 < expires_at - time.time() <= 600,
                       'PROOF_ABSOLUTE_DEADLINE')
    budget = retirement.Budget(expires_at)
    retirement.require(retirement.digest(Path(retirement.__file__).read_bytes()) == retirement_sha256,
                       'RETIREMENT_DEPENDENCY_PIN')
    raw = retirement.read(root / 'plan.json')
    retirement.require(retirement.digest(raw) == plan_sha256, 'RETIREMENT_PLAN_PIN')
    plan = json.loads(raw)
    retirement.require(plan['archive_sha256'] == retirement.ARCHIVE_SHA256, 'INSTALLED_HTTP_ARCHIVE_PIN')
    terminal = root / 'local-retired.json'
    retirement.require(terminal.is_file() and plan['activation_permitted'] is False,
                       'COMPLETED_RETIREMENT_REQUIRED')
    if static_close is not None:
        from scripts.mesh_static_close import load_plan
        static = load_plan(static_close[0] / 'plan.json', static_close[1])
        retirement.require(static['operation'] == operation and static['manifest_sha256'] == manifest_sha256 and
                           static['expires_at'] == expires_at and
                           static['http_retirement'] == dict(root=str(root), plan_sha256=plan_sha256,
                               source_sha256=retirement_sha256), 'HTTP_STATIC_OPERATION_BINDING')
    result = retirement.retire_bounded(root, plan_sha256, plan, terminal, budget, read_only=True,
                                       static_close=static_close)
    retirement.require(result['historical_pending'] == 'PRESERVED_NOT_SETTLED' and
                       result['whole_writer_cohort'] == 'NOT_ATTESTED' and
                       result['downstream_effects'] == 'NOT_ATTESTED', 'LOCAL_PROOF_SCOPE')
    budget.remaining()
    proof = dict(schema='fc-mesh-http-retirement-proof-v1', operation=operation,
                manifest_sha256=manifest_sha256, source_sha256=retirement.digest(Path(__file__).read_bytes()),
                retirement_sha256=retirement_sha256, retirement_plan_sha256=plan_sha256,
                terminal_sha256=retirement.digest(retirement.read(terminal)),
                pending_inventory_sha256=result['pending_inventory_sha256'],
                pending_count=result['pending_count'], gate=plan['gate'], unit=plan['unit'],
                archive_sha256=plan['archive_sha256'], expires_at=expires_at,
                observed_at=time.time(), result='LOCAL_RETIRED', history='PRESERVED_NOT_SETTLED',
                activation_permitted=False, whole_writer_cohort='NOT_ATTESTED',
                downstream_effects='NOT_ATTESTED')
    budget.remaining()
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--retirement-plan-sha256', required=True)
    parser.add_argument('--retirement-sha256', required=True)
    parser.add_argument('--operation', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--expires-at', type=int, required=True)
    parser.add_argument('--static-root', type=Path)
    parser.add_argument('--static-plan-sha256')
    args = parser.parse_args()
    retirement.require((args.static_root is None) == (args.static_plan_sha256 is None), 'STATIC_PROOF_ARGUMENTS')
    result = attest(args.root, args.retirement_plan_sha256, args.operation, args.manifest_sha256,
                    args.expires_at, args.retirement_sha256,
                    static_close=None if args.static_root is None else (args.static_root, args.static_plan_sha256))
    retirement.Budget(args.expires_at).remaining()
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
