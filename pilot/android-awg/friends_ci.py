"""Synthetic Friends UI acceptance on a disposable CI emulator; no beta signing key."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]

def ready_emulator():
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        result = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=10, check=True)
        devices = [line.split() for line in result.stdout.splitlines()[1:] if line.strip()]
        if len(devices) > 1 or any(not device[0].startswith("emulator-") for device in devices):
            raise SystemExit("Expected only one disposable emulator")
        if len(devices) == 1 and devices[0][1:] == ["device"]:
            serial = devices[0][0]
            boot = subprocess.run(["adb", "-s", serial, "shell", "getprop", "sys.boot_completed"],
                                  capture_output=True, text=True, timeout=10)
            if boot.returncode == 0 and boot.stdout.strip() == "1":
                return serial
        time.sleep(2)
    raise SystemExit("Disposable emulator did not become ready within 90 seconds")

def free_screen(serial):
    """Close what the system itself has put over the screen while the phone was starting.

    A slow start leaves the lock screen or a window such as "System UI isn't responding". It keeps the focus until
    somebody answers it, and a page under test would wait for the focus in vain. Only windows of the system are closed.
    """
    def shell(*command):
        return subprocess.run(["adb", "-s", serial, "shell", *command], capture_output=True, text=True,
                              errors="replace", timeout=60).stdout
    deadline = time.monotonic() + 60
    while True:
        focus = "; ".join(line.strip() for line in shell("dumpsys", "window").splitlines()
                          if "mCurrentFocus=" in line or "mFocusedApp=" in line)
        print("Focus of the phone: " + focus, flush=True)
        shell("wm", "dismiss-keyguard")
        if not re.search(r"Application (?:Not Responding|Error): ", focus):
            return focus
        if time.monotonic() > deadline:
            raise SystemExit("A window of the system does not close: " + focus)
        shell("uiautomator", "dump", "/data/local/tmp/fc-window.xml")
        window = shell("cat", "/data/local/tmp/fc-window.xml")
        for button in ("wait", "close"):
            place = re.search('resource-id="android:id/aerr_' + button + r'"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', window)
            if place:
                left, top, right, bottom = map(int, place.groups())
                shell("input", "tap", str((left + right) // 2), str((top + bottom) // 2))
                break
        else:
            shell("am", "broadcast", "-a", "android.intent.action.CLOSE_SYSTEM_DIALOGS")
        time.sleep(2)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy', action='store_true')
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Disposable GitHub emulator only")
    serial = ready_emulator()
    if not serial.startswith("emulator-"):
        raise SystemExit("Refusing to install a CI-signed APK on a physical device")
    sdk = int(subprocess.check_output(["adb", "-s", serial, "shell", "getprop", "ro.build.version.sdk"], text=True).strip())
    if args.legacy and sdk != 27:
        raise SystemExit("Legacy acceptance requires Android 8.1/API27")
    build = ROOT / "clients/android"
    gradle = ["gradle", "--no-daemon", "-PfcTestBuildType=friends", "-PfcFriendsCi=true", "-PfcTargetAbi=x86_64"]
    subprocess.run(gradle + [":app:assembleFriends", ":app:assembleFriendsAndroidTest"], cwd=build, check=True)
    apk, = (build / "app/build/outputs/apk/friends").glob("*.apk")
    subprocess.run(["adb", "-s", serial, "install", "-r", str(apk)], check=True)
    if sdk >= 33:
        subprocess.run(["adb", "-s", serial, "shell", "pm", "grant", "com.familyconnect.app.friends", "android.permission.POST_NOTIFICATIONS"], check=True)
    classes = ["AppLanguageRuntimeTest", "AppUpdateRuntimeTest", "DashboardLayoutRuntimeTest", "HomeViewsRuntimeTest",
               "SettingsRuntimeTest", "DialRuntimeTest", "RouteMapRuntimeTest", "ChatNotificationRuntimeTest",
               "ChatMenuRuntimeTest", "ChatScrollRuntimeTest", "VoiceBubbleRuntimeTest", "VoiceHoldRuntimeTest", "VoiceRuntimeTest", "InvitationRuntimeTest", "AndroidCompatibilityRuntimeTest", "TechnicalMetadataRuntimeTest", "ConnectionAttemptsRuntimeTest"]
    free_screen(serial)
    try:
        subprocess.run(gradle + [":app:connectedFriendsAndroidTest",
            "-Pandroid.injected.androidTest.leaveApksInstalledAfterRun=true",
            "-Pandroid.testInstrumentationRunnerArguments.fcInvitationCi=true",
            "-Pandroid.testInstrumentationRunnerArguments.class=" + ",".join("com.familyconnect.app." + c for c in classes)], cwd=build, check=True)
        images = ROOT / "android-ci-ui"
        if args.legacy:
            images = images / "api27"
        images.mkdir(parents=True, exist_ok=True)
        for name in ("dashboard-cpu-load.png", "server-row-cpu-load.png", "dashboard-failed-controls.png", "dashboard-mesh-substitute.png", "dashboard-mesh-substitute-320x512.png", "server-netherlands-1.png", "server-netherlands-2.png", "server-list.png", "server-list-en.png", "server-list-ru.png", "server-list-en-large.png", "server-list-ru-large.png", "android-compatibility-voice.png", "route-native.png", "route-globe.png", "route-flat.png", "dashboard-no-access.png", "home-simple.png", "home-simple-list.png", "home-simple-protocol.png", "window-countries.png", "window-transports.png",
                     "settings-all.png", "settings-subscription.png", "settings-messages.png", "settings-look.png", "settings-help.png", "settings-about.png", "settings-expert.png", "settings-apps.png", "settings-apps-chosen.png", "settings-offer.png"):
            subprocess.run(["adb", "-s", serial, "pull",
                "/sdcard/Android/data/com.familyconnect.app.friends/files/ui-acceptance/" + name,
                str(images / name)], check=True)
    finally:
        for package in ("com.familyconnect.app.friends.test", "com.familyconnect.app.friends"):
            subprocess.run(["adb", "-s", serial, "uninstall", package], timeout=60, check=False)

if __name__ == "__main__":
    main()
