# RENAME-TACT-VPN-20261224: the product is called Tact VPN

An employee of the project chose the name on 24 December 2026: "Tact VPN" everywhere, "TactVPN" where a space is
not possible. The second name, EXIT, is removed as well. The website goes out with the new name on the same day, by the
word of the employee; the rest is SOURCE only: nothing is built or installed.

## Changed

- Website, invitation page, operator panel, greeting of the support bot, README files.
- Android: name under the icon, header, notifications, texts, name of the VPN session. Linux: windows, menu entry,
  notifications, texts; an entry made by an earlier installation gets the new name at the first start.
- Windows: window, installer, shortcuts, names of the services in the system list. Shortcuts with the earlier names are
  removed by the installer. A new installation goes to `Program Files\Tact VPN`; an update stays in its folder.
- iPhone and Mac: name of the application, screens, name of the VPN in the system.
- Saved files: `TactVPN-diagnostics*.json`, `TactVPN-update.apk`.
- The line under the name: «Связь на высоких скоростях», "High-speed connection", instead of «Связь для вашей семьи». It is
  on the screen on Windows and Linux; on Android the text is kept in the resources, no screen shows it.
- Size of the header text on Android and Linux is 26 instead of 32, so that the longer name fits.

- The mark: the door of EXIT gives way to a hexagon of six beats, one of them amber, with the letter T, chosen by the
  employee. The source is `res/drawable/ic_brand.xml`; `scripts/generate_*_icon.py` draw the pictures from its copy
  `clients/assets/linux-door.xml`. Names of the picture files are kept. The iPhone
  application has no icon yet. The large mark beside the questions on the website was missed in #88 and replaced later.
  On 25 December the employee gave an exact drawing with even gaps: a regular hexagon, `#98F5D9`, `#FFAF43`, on
  `#041812`. It is used everywhere as given; the icons for computers take the size of the mark from it too. Tests were not
  run after this replacement, by the word of the employee.
- The yellow beat, in the evening of 25 December, by the word of the employee: one beat of the mark is `#DBB674`, the yellow
  of the application, instead of `#FFAF43`. The drawing, the mint colour and the background are the same. Changed at once
  on Android, in the icons for Windows, Linux and Mac, in the headers of both computer applications, on the website, in the
  panel and on the invitation page; a comparison of the icons before and after shows a difference inside that beat only.
- Another drawing, in the evening of 26 December, by the word of the employee: a hexagon that lies on its side, its upper side is
  a yellow letter T. It replaces the mark described above everywhere ([record](2026-12-26-logo-hexagon.ru.md)).

## Kept on purpose

- `com.familyconnect.*`, `familyconnect:` links, `FamilyConnect.exe`, `FamilyConnectBroker`, storage folders and
  registry keys: a change would make another application, without the activation and the data of the person.
- Names of published files (`FamilyConnect-Setup-…`, `FamilyConnect-Linux-…`, `FamilyConnect-Test-…`): installed
  versions accept an update only under these names.
- Protocol and signature labels, server addresses and paths, the repository, `@connectfamily_bot`.
- LICENSE: the owner of the rights decides about it. User guides change with the first builds under the new name.

## Checks

The website, the invitation page, the headers as drawings and the icons were looked at in Chromium. Not all Python tests
pass on the development machine. The failures of six files were compared with `main` and occur there too; those of
`test_android_tcp_fixture.py` and `test_http_candidate_preflight.py` were not compared. CI decides. Pinned sums were renewed for the changed
Android sources, the Linux backend and the subscription view; the comparison of Linux chat texts with the accepted
Android 106 texts allows the name to differ. No application was started by hand: builds and screens of the
applications are left to CI of the pull request.

## Remaining

The panel is installed on the owner laptop. Put the invitation page on its server, update the bot, release new builds. Until then installed
applications show the earlier names. Rollback is one revert.
