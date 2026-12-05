"""Discover isolated retirement regressions, not native closure qualification."""

import importlib.util
import os
from pathlib import Path
import sys

import pytest


pytest.importorskip('fcntl', reason='retirement fixture requires Linux runtime facilities')
pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned isolated retirement fixture')

fixture_spec = importlib.util.spec_from_file_location(
    'mesh_transfer_retirement_regressions',
    Path(__file__).resolve().parent / 'fixtures/mesh_transfer_retirement.py')
fixture_module = importlib.util.module_from_spec(fixture_spec)
previous_path = sys.path[:]
previous_bytecode_policy = sys.dont_write_bytecode
try:
    fixture_spec.loader.exec_module(fixture_module)
finally:
    sys.path[:] = previous_path
    sys.dont_write_bytecode = previous_bytecode_policy

for entry_name, entry_function in vars(fixture_module).items():
    if entry_name.startswith('test_') and callable(entry_function):
        globals()[entry_name] = entry_function
