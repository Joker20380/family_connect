"""Offline in-place storage-format fixtures, never owner installs or historical APK acceptance."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from friends_ci import free_screen, ready_emulator

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = 'com.familyconnect.app.friends'
# The line of a connected network in dumpsys connectivity, on Android 8.1 as on 15.
NETWORK = re.compile(r'NetworkAgentInfo\{.*\bni\{(?:\[type: )?(?:WIFI|MOBILE)\b.*')


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Disposable hosted emulator only')
    serial = ready_emulator()
    adb = ['adb', '-s', serial]
    sdk = int(subprocess.check_output(adb+['shell', 'getprop', 'ro.build.version.sdk'], text=True, timeout=10).strip())
    build = ROOT/'clients/android'
    gradle = ['gradle', '--no-daemon', '-PfcTestBuildType=friends', '-PfcFriendsCi=true', '-PfcTargetAbi=x86_64']
    output = ROOT/'android-ci-ui'
    output.mkdir(exist_ok=True)
    results = []
    def run(command, **kwargs):
        return subprocess.run(command, check=True, timeout=600, **kwargs)
    def offline():
        """Switch Wi-Fi and mobile data off and wait until the emulator has neither."""
        deadline = time.monotonic()+60
        while True:
            # Every time, not once: a command given right after the boot can be lost.
            for network in ('wifi', 'data'):
                run(adb+['shell', 'svc', network, 'disable'])
            state = run(adb+['shell', 'dumpsys', 'connectivity'], capture_output=True, text=True, errors='replace').stdout
            left = NETWORK.findall(state)
            if not left and 'Active default network: none' in state:
                return
            if time.monotonic() > deadline:
                raise RuntimeError('The emulator is still online: '+'; '.join(line[:200] for line in left[:4]))
            time.sleep(1)
    def build_version(version, init):
        init.write_text("allprojects { afterEvaluate { project -> if (project.path == ':app') { "
                        "android.sourceSets.androidTest.java.srcDir('"+str(ROOT/'tests/android-consolidated/java')+"'); "
                        "android.defaultConfig.versionCode = "+str(version)+"; "
                        "android.defaultConfig.versionName = '0.1.18-beta"+str(version)+"' } } }\n")
        run(gradle+['--init-script', str(init), ':app:assembleFriends', ':app:assembleFriendsAndroidTest'], cwd=build)
        apk, = (build/'app/build/outputs/apk/friends').glob('*.apk')
        tests, = (build/'app/build/outputs/apk/androidTest/friends').glob('*.apk')
        run(adb+['install', '-r', str(apk)])
        run(adb+['install', '-r', str(tests)])
        if sdk >= 33:
            run(adb+['shell', 'pm', 'grant', PACKAGE, 'android.permission.POST_NOTIFICATIONS'])
    def instrument(method, version):
        if method == 'verifyUpgradeAndSubscriptionScreen':
            free_screen(serial)  # The page must get the focus by itself; a window of the system would keep it.
        result = run(adb+['shell', 'am', 'instrument', '-w', '-e', 'fc_disposable', 'true',
                    '-e', 'sourceVersion', str(version), '-e', 'class',
                    'com.familyconnect.app.ConsolidatedStorageRuntimeTest#'+method,
                    PACKAGE+'.test/androidx.test.runner.AndroidJUnitRunner'], capture_output=True, text=True)
        print(result.stdout, flush=True)
        if method == 'verifyUpgradeAndSubscriptionScreen':
            subprocess.run(adb+['pull', '/sdcard/Android/data/'+PACKAGE+'/files/ui-acceptance/consolidated-subscription-'+str(version)+'.png', str(output)], timeout=30, check=False)
        if 'OK (1 test)' not in result.stdout:
            free_screen(serial)  # Says in the log which window had the focus.
            raise RuntimeError('Storage fixture instrumentation failed')
    try:
        offline()
        with tempfile.TemporaryDirectory(prefix='fc-upgrade-ci-') as temporary:
            init = Path(temporary)/'version-fixture.gradle'
            for version in (119, 120, 121):
                build_version(version, init)
                offline()  # The build took minutes, and a phone may bring a network back after its start.
                instrument('prepareHistoricalFormat', version)
                run(adb+['shell', 'am', 'force-stop', PACKAGE])
                build_version(122, init)
                instrument('verifyUpgradeAndSubscriptionScreen', version)
                if not (output/('consolidated-subscription-'+str(version)+'.png')).is_file():
                    raise RuntimeError('Actual subscription visual evidence missing')
                instrument('saveAppPolicyForRestart', version)
                run(adb+['shell', 'am', 'force-stop', PACKAGE])
                instrument('verifyAppPolicyAfterRestartOrReplacement', version)
                apk, = (build/'app/build/outputs/apk/friends').glob('*.apk')
                run(adb+['install', '-r', str(apk)])
                instrument('verifyAppPolicyAfterRestartOrReplacement', version)
                results.append(dict(from_version=version, to_version=122, status='PASS',
                    scope='in-place format fixture; exact historical vault source, not historical signed APK'))
                for package in (PACKAGE+'.test', PACKAGE):
                    run(adb+['uninstall', package])
        (output/'consolidated-storage.json').write_text(json.dumps(results, indent=2)+'\n')
    finally:
        run(adb+['shell', 'svc', 'wifi', 'enable'])
        run(adb+['shell', 'svc', 'data', 'enable'])
        for package in (PACKAGE+'.test', PACKAGE):
            subprocess.run(adb+['uninstall', package], timeout=60, check=False)


if __name__ == '__main__':
    main()
