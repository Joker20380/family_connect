from scripts.inspect_staged_python import inspect_tree


def test_transitive_local_and_relative_imports_with_package_initializers():
    files = {'scripts/main.py': b'from app.worker import run\nimport requests\n',
        'src/app/__init__.py': b'import os\n',
        'src/app/worker.py': b'from . import helper\n', 'src/app/helper.py': b'from .more import data\n',
        'src/app/more.py': b'data = 1\n'}
    result = inspect_tree(files, 'scripts/main.py')
    assert set(result['files']) == set(files)
    assert result['external_imports'] == ['os', 'requests']
    assert result['missing_local'] == []
    assert not result['historical_deployment_identity_proven'] and not result['application_ready']


def test_source_is_never_executed_and_dynamic_closure_is_not_claimed(tmp_path):
    target = tmp_path / 'must-not-exist'
    files = {'scripts/main.py': f'open({str(target)!r}, "w").write("bad")\nexec("bad")\n'.encode()}
    result = inspect_tree(files, 'scripts/main.py')
    assert not target.exists()
    assert result['dynamic_code_sites'][0]['call'] == 'exec'
    assert result['file_access_sites'][0]['call'] == 'open'


def test_missing_local_and_parse_errors_are_evidence_not_success():
    files = {'scripts/main.py': b'import app.absent\nfrom app.worker import run\n',
        'src/app/__init__.py': b'', 'src/app/worker.py': b'def broken(\n'}
    result = inspect_tree(files, 'scripts/main.py')
    assert result['missing_local'] == ['app.absent']
    assert result['parse_errors'][0]['kind'] == 'SyntaxError'


def test_sibling_script_import_and_missing_entry():
    files = {'scripts/main.py': b'import helper\n', 'scripts/helper.py': b''}
    assert set(inspect_tree(files, 'scripts/main.py')['files']) == set(files)
    assert inspect_tree(files, 'scripts/absent.py')['missing_local'] == ['scripts/absent.py']


def test_relative_import_beyond_package_is_reported():
    result = inspect_tree({'main.py': b'from ..missing import value\n'}, 'main.py')
    assert result['missing_local'] == ['main.py:relative-import-beyond-package']
