import pytest

from scripts import ci_native_support_receipt as native


@pytest.fixture
def reports(tmp_path):
    for name in native.SUITES:
        (tmp_path/(name+'.xml')).write_text('<testsuite><testcase name="native"/></testsuite>')
    return tmp_path


def test_complete_native_qualification_requires_all_suites(reports):
    result = native.receipt(reports, 'a'*40)
    assert result['result'] == 'PASS'
    assert result['tests'] == 6 and result['source_commit'] == 'a'*40
    assert set(result['suites']) == set(native.SUITES)


@pytest.mark.parametrize('name', native.SUITES)
def test_missing_suite_never_produces_pass(reports, name):
    (reports/(name+'.xml')).unlink()
    result = native.receipt(reports, 'a'*40)
    assert result['result'] == 'FAIL'
    assert result['suites'][name]['result'] == 'NOT_RUN'


@pytest.mark.parametrize('content', ('<testsuite>', '<testsuite/>',
    '<testsuite><testcase><failure/></testcase></testsuite>',
    '<testsuite><testcase><error/></testcase></testsuite>',
    '<testsuite><testcase><skipped/></testcase></testsuite>'))
def test_partial_or_unsuccessful_legacy_suite_never_produces_pass(reports, content):
    (reports/'legacy-application.xml').write_text(content)
    result = native.receipt(reports, 'a'*40)
    assert result['result'] == 'FAIL'
    assert result['suites']['legacy-application']['result'] == 'FAIL'
