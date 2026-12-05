import importlib.util
from pathlib import Path
import sys


fixture_spec = importlib.util.spec_from_file_location(
    'mesh_transfer_chain_regressions', Path(__file__).parent / 'fixtures/mesh_transfer_chain.py')
fixture_module = importlib.util.module_from_spec(fixture_spec)
sys.modules[fixture_spec.name] = fixture_module
fixture_spec.loader.exec_module(fixture_module)

for entry_name, entry_function in vars(fixture_module).items():
    if entry_name.startswith('test_') and callable(entry_function):
        globals()[entry_name] = entry_function
