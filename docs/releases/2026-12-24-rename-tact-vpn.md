# RENAME-TACT-VPN-20261224: the product is called Tact VPN

An employee of the project chose the name on 24 December 2026: "Tact VPN" everywhere, "TactVPN" where a space is
not possible. The second name, EXIT, is removed as well. SOURCE only: nothing is built, published or installed.

## Changed

- Website, invitation page, operator panel, greeting of the support bot, README files.
- Android: name under the icon, header, notifications, texts, name of the VPN session. Linux: windows, menu entry,
  notifications, texts; an entry made by an earlier installation gets the new name at the first start.
- Windows: window, installer, shortcuts, names of the services in the system list. Shortcuts with the earlier names are
  removed by the installer. A new installation goes to `Program Files\Tact VPN`; an update stays in its folder.
- iPhone and Mac: name of the application, screens, name of the VPN in the system.
- Saved files: `TactVPN-diagnostics*.json`, `TactVPN-update.apk`.
- Size of the header text on Android and Linux is 26 instead of 32, so that the longer name fits.

## Kept on purpose

- `com.familyconnect.*`, `familyconnect:` links, `FamilyConnect.exe`, `FamilyConnectBroker`, storage folders and
  registry keys: a change would make another application, without the activation and the data of the person.
- Names of published files (`FamilyConnect-Setup-…`, `FamilyConnect-Linux-…`, `FamilyConnect-Test-…`): installed
  versions accept an update only under these names.
- Protocol and signature labels, server addresses and paths, the repository, `@connectfamily_bot`.
- LICENSE: the owner of the rights decides about it. User guides change with the first builds under the new name.

## Checks

The website and the invitation page were looked at in Chromium. By request of the employee the tests were
not run to the end; no application was built or started. The Windows installer, the header on a phone and the Linux
window have not been seen. The comparison of Linux chat texts with the accepted Android 106 texts now allows the name to differ.

## Remaining

Publish the website (`Publish website`, by hand), put the invitation page on its server, rebuild and install the panel
and the bot, release new builds. Until then installed applications show the earlier names. Rollback is one revert.
