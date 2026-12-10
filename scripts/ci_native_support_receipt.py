"""Require every mandatory native support suite, including cancelled-run evidence."""
import json
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

SUITES = ('support-native', 'support-settlement', 'support-production-profile',
          'support-root-stage', 'owner-transition', 'legacy-application')


def receipt(root, source):
    suites = {}
    for name in SUITES:
        path = root/(name+'.xml')
        if not path.is_file():
            suites[name] = dict(result='NOT_RUN', tests=0)
            continue
        try:
            cases = list(ET.parse(path).iter('testcase'))
            counts = {kind: sum(case.find(kind) is not None for case in cases)
                      for kind in ('failure', 'error', 'skipped')}
            suites[name] = dict(result='PASS' if cases and not any(counts.values()) else 'FAIL',
                                tests=len(cases), **counts)
        except ET.ParseError:
            suites[name] = dict(result='FAIL', tests=0, reason='INCOMPLETE_XML')
    passed = all(value['result'] == 'PASS' for value in suites.values())
    return dict(source_commit=source, tests=sum(value['tests'] for value in suites.values()),
                result='PASS' if passed else 'FAIL', suites=suites)


def main():
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if source != os.environ['GITHUB_SHA']:
        raise ValueError('NATIVE_QUALIFICATION_SOURCE_CHANGED')
    root = Path(os.environ['RUNNER_TEMP'])
    value = receipt(root, source)
    (root/'support-native-receipt.json').write_text(json.dumps(value, sort_keys=True)+'\n')
    if value['result'] != 'PASS':
        raise ValueError('NATIVE_QUALIFICATION_INCOMPLETE_OR_FAILED')


if __name__ == '__main__':
    main()
