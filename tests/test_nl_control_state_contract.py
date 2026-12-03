import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_every_actual_http_route_has_one_full_state_and_effect_class():
    contract = json.loads((ROOT / 'deploy/friends/restricted/nl-control-state-contract.json').read_bytes())
    source = (ROOT / 'deploy/friends/access-api.py').read_bytes()
    assert hashlib.sha256(source).hexdigest() == contract['source_sha256']
    tree = ast.parse(source)
    handler = next(item for item in tree.body if isinstance(item, ast.ClassDef) and item.name == 'Handler')
    method = next(item for item in handler.body if isinstance(item, ast.FunctionDef) and item.name == 'do_POST')
    comparison = next(item for item in ast.walk(method) if isinstance(item, ast.Compare) and
                      isinstance(item.left, ast.Attribute) and item.left.attr == 'path' and
                      isinstance(item.ops[0], ast.NotIn))
    allowed = ast.literal_eval(comparison.comparators[0])
    recorded = [route for group in contract['groups'].values() for route in group['routes']]
    assert len(recorded) == len(set(recorded)) and set(recorded) == set(allowed)
    assert all(group['stores'] and group['effects'] for group in contract['groups'].values())
    assert all('access.db' in group['stores'] for group in contract['groups'].values())
    assert len(contract['observed_production_table_names']) == 27
    assert contract['full_registry_transfer_required'] is True
    assert contract['admission']['activation_permitted'] is False
