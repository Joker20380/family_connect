# SERVER-LIST-20261226: the programs learn the servers from a signed list, not from their own code

**State: checkpoint, SOURCE only, 26 December 2026. Not finished; no program offers a server of the list yet.**

Owner decision: «это важно чтобы клиент даже если не обновился мог видеть новые сервера». Today every program
accepts exactly the two servers named in its code. Two signed documents replace that: the public list
(`/status/servers.json`, schema 1, domain `family-connect/server-list/v1`) names the servers and their places;
the catalogue of schema 4 brings the templates of a server in the authenticated reply to
`/friends/server-configuration/<id>`. The reference check is `provisioning/server_list.py`, the shared vectors are
`tests/vectors/server-list-v1.json` (built by `tests/server_list_vectors.py`), and every program must judge every vector
as it does. The two built-in servers `nl-amsterdam-1` and `nl-amsterdam-2` keep schema 3 and the earlier request.

## Step A, the checks in every program — checkpoint

| Program | Public list (schema 1) | Catalogue of the list (schema 4) | Test |
|---|---|---|---|
| Python (reference) | `provisioning/server_list.py` | the same file | `tests/test_server_list.py`, 50 passed |
| Android | `ServerList.java` (from the earlier checkpoint `741b766d`) | **new** `ServerCatalog.java`: `verify` for the floor, `verifyConfiguration` for the two profiles of the device | `ServerListTest`, **new** `ServerCatalogTest`: 6 tests pass on Java directly; the Gradle run is for CI |
| Windows | **new** `Core/ServerList.cs` | **new** `Core/ServerCatalog.cs`, returns the `FriendsConfiguration` that `NativeAwg` and `NativeTcp` already take | **new** `Tests/ServerListChecks.cs`: 3 accepted and 24 refused lists, 2 accepted and 16 refused configurations; built and run with .NET 10 on Linux, the Windows run is for CI |
| MESH engine (Go) | not needed, see below | **new** `carrier/desktopmesh/server_configuration.go`: `ServerCatalogFloor`, `VerifyServerFloors`, `VerifyServerResponse` beside the schema-2 ones | **new** `server_configuration_test.go`: passes with the earlier `Normal` tests |

Every check refuses the other schema: schema 4 is not taken for schema 2 or 3, and a catalogue of the two built-in
servers is not taken for one of the list. The name of a server is counted in code points in every program (Android counted
UTF-16 units before this step).

Two small changes beside the new files:

- `FriendsAwg.ValidateAddress` (Windows) accepted only `10.83.x.x` and `10.84.x.x`. A server of the list assigns from
  its own `10.X.0.0/16`, so it now accepts any second octet but 0 and 255. The two built-in servers are untouched.
- Three private helpers of `FriendsCatalog.cs` (`Tcp`, `Awg`, `Number`) became internal, so that the schema-4 check judges
  a template exactly as the schema-3 check does.

### The engine on Go

`carrier/desktopmesh/normal_configuration.go` is used by `clients/mesh/normal` (`fc-mesh`), which the Linux application
calls from `clients/linux/auto_configuration.py` for the mode «Авто»: the engine itself fetches and checks
`/friends/configuration/<country>` (schema 2) and applies the profile. The engine does not see the public list; the window
does. So the engine needs the schema-4 check only when a server of the list is chosen in «Авто» on Linux (or on Windows
with the same engine). That code is now in the source, **but the engines of Linux and Windows are built from the pinned
commit `2ca5cf37` and `clients/linux/auto_configuration.py` is pinned by SHA in `packaging/linux/system-reference.json`.**
Until a new pin, «Авто» on a server of the list is not possible on Linux and Windows; AWG and TCP through the Python
and C# paths do not need the engine. This is reported in the pull request as a step of its own; nothing pinned is changed here.

## Not done yet

Steps B (Android), C (Windows), D (Linux), E (server sources), F (the stand with a third server), G (iPhone and Mac) of the task.

## Checked

- `python -m pytest -q tests/test_server_list.py`: 50 passed.
- `go test -count=1 -run 'Server|Normal' ./desktopmesh` in `carrier`: ok.
- `clients/windows/Tests`: built with .NET 10.0.116 on Linux; `ServerListChecks.Run()` passed (the DPAPI checks of the same
  program run only on Windows, in CI).
- `ServerListTest` and `ServerCatalogTest` with `javac`/JUnit 4.13.2 on Java 17: 6 tests pass.

## Not checked

The Gradle build and the Android unit tests through Gradle; the Windows checks on Windows; the Go tests on Windows. All three
are the CI of the pull request. No program fetches a list yet, so nothing was checked against a server.

Rollback: one revert; nothing is installed or published.
