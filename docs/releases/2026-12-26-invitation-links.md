# Invitation links: one form for every program (26 December 2026)

## Cause

The running service answered `/friends/referral/issue` with `https://185.251.89.19:8443/i/#…`. Android and the client code of Linux take that
link; Windows, iPhone and Mac accept only `/invite/#…`. By their code, a friend could not be invited from there. A `/i/` link could
not be entered by hand in the windows for Linux, Windows, iPhone and Mac either. The older files in `friends-access/app` have the other
form and are not what runs: the service runs an archive.

## Server: INSTALLED 26 December 14:45 UTC

One member of the archive differs, `control/friends/referrals.py`, by one line: `/i/#` became `/invite/#`.

| | Archive | SHA-256 |
|---|---|---|
| Before | `/opt/apps/family_connect/private-paid129-20261223/http.pyz` | `a9bd36764def0393943d59c05f32977736ca6c4643fae7dc3232e29f4c12f85d` |
| Now | `/opt/apps/family_connect/private-invite-link-20261226/http.pyz` | `fa6583a590a4cb081c2835407efd1c899c54a48e7ae028df060a3ddd3c7ebbf0` |

Tested before: both archives on an empty database, with a link issued, claimed and activated; installation, two failures and the rollback
against an imitation of systemd. Installed with a clean stop, 8.2 s from the stop to the confirmed answer. No database, key or access changed. The
page `/i/` still answers, so older links still open.

**Rollback:** `bash run.sh rollback` in the private folder. It removes only the drop-in `…-invite-link.conf`, which it compares first, and starts the
previous archive. Private evidence: `/mnt/data/family-connect-work/invite-link-server-20261226/`.

## Programs: SOURCE only

Windows, iPhone, Mac and the field in the window for Linux take both forms (PR 138), because `/i/` links have already been given out.

## Not checked

A real link asked for by a released program after the change.
