# RETIRED-ADDRESS-20261226: the last uses of the retired Amsterdam server in the applications

**State: SOURCE only, 26 December 2026. It reaches people with the next versions of Android and Windows.**

The Amsterdam server `186.246.45.246` was [replaced](2026-10-30-nl-gateway-replacement.md) and retired. Two places in the applications still named it.

| Where | What people had | Now |
|---|---|---|
| Android, `rns-relay.json` | When the registration server in Russia does not answer, the application asks for the login data of MESH over Reticulum through Amsterdam. The address was the retired one, so this spare way could not work. | Amsterdam 1, `185.10.158.212`, the same port and key. The desktop programs had this correction [earlier the same day](2026-12-26-linux-tact-owner-install.md). |
| Windows, the load of the server | For a stored profile of Amsterdam without a server list the load stayed empty. | The load of Amsterdam 1. Amsterdam 2 has no load of its own in this program and stays empty. |

`Backend.server_load` of the desktop program names the retired server too. Nothing calls it; it is left for a later cleaning.

The file of Android 106 is a part of the reference the desktop programs are compared with. Its exact copy is now
`clients/shared/android106-rns-relay.json`. **The next pin of the MESH engine must add that path to `paths` of `native-reference.json`.**
A test now demands that Android and the desktop programs name the same server.

## Checked

- One request over the spare way to the address of the Android file, from the owner's laptop: an answer in 0.3 s, status 400, as an empty request deserves.
- The tests of the reference, the pinned engine, the public Android release and the worker: 93 passed, 1 skipped.

## Not checked

A phone, and a network where the server in Russia is really closed. The load on a real Windows computer.

Rollback: one revert.
