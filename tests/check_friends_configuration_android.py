"""Exercise the actual Android configuration adapter with synthetic HTTPS/vault seams."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path)
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--classpath')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    source = (args.source_root or repository).resolve()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    classes = output / 'classes'
    classes.mkdir()
    state = output / 'state'
    state.mkdir()
    java = source / 'clients/android/app/src/main/java'
    fixtures = repository / 'tests/fixtures/friends_configuration'
    if args.classpath:
        classpath = args.classpath
    else:
        cache = (args.tools / 'gradle-home' if args.tools else Path(os.environ.get('GRADLE_USER_HOME', Path.home() / '.gradle'))) / 'caches/modules-2/files-2.1'
        classpath = os.pathsep.join(str(next(cache.rglob(name))) for name in (
            'gson-2.13.2.jar', 'junit-4.13.2.jar', 'hamcrest-core-1.3.jar', 'bcprov-jdk18on-1.85.2.jar'))
    executables = {name: str(args.tools / 'jdk/bin' / name) if args.tools else shutil.which(name)
                   for name in ('javac', 'java')}
    if not all(executables.values()):
        parser.error('A JDK is required')
    selected = [java / 'com/familyconnect/app/FriendsAccessAndroid.java',
                source / 'clients/android/app/src/provisioningDisabled/java/com/familyconnect/app/ProvisioningTestGate.java']
    inputs = [*sorted(fixtures.glob('*.java')), *selected,
              source / 'clients/android/app/src/test/java/com/familyconnect/app/ConfigurationRefreshTest.java',
              source / 'clients/android/app/src/test/java/com/familyconnect/app/ConfigurationRenewalTest.java',
              source / 'clients/android/app/src/test/java/com/familyconnect/app/NormalReadinessTest.java',
              source / 'clients/android/app/src/test/java/com/familyconnect/app/DataTransferProbeTest.java',
              source / 'clients/android/app/src/test/java/com/familyconnect/app/ConnectionAttemptsTest.java']
    commands = [
        [executables['javac'], '-J-Xmx256m', '-J-XX:ActiveProcessorCount=2', '-sourcepath', str(java),
         '-cp', classpath, '-d', str(classes), *map(str, inputs)],
        [executables['java'], '-Xmx128m', '-XX:ActiveProcessorCount=2', '-Dfixture.state=' + str(state), '-Dfixture.attempt.report=' + str(output / 'attempt-report.json'),
         '-cp', str(classes) + os.pathsep + classpath, 'org.junit.runner.JUnitCore',
         'com.familyconnect.app.ConfigurationAccessTest', 'com.familyconnect.app.ConfigurationRefreshTest',
         'com.familyconnect.app.ConfigurationRenewalTest',
         'com.familyconnect.app.NormalReadinessTest', 'com.familyconnect.app.DataTransferProbeTest', 'com.familyconnect.app.ConnectionAttemptsTest'],
    ]
    receipt = {'scope': 'Actual adapter/signature/profile logic; synthetic Android storage, clock and HTTPS',
               'source_inventory': {str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest() for p in selected},
               'commands': []}
    for index, command in enumerate(commands):
        log = output / f'check-{index}.log'
        with log.open('xb') as stream:
            result = subprocess.run(command, cwd=repository, stdout=stream, stderr=subprocess.STDOUT, timeout=90)
        receipt['commands'].append({'exit': result.returncode, 'log': log.name, 'sha256': hashlib.sha256(log.read_bytes()).hexdigest()})
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        print(log.name, 'exit=' + str(result.returncode), flush=True)
        if result.returncode:
            raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
