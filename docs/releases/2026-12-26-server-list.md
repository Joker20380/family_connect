# SERVER-LIST-20261226: the programs learn the servers from a signed list, not from their own code

**State: checkpoint, SOURCE only, 27 December 2026. Not finished; Android and Windows offer the servers of the list in their source, no program is built or published with it.**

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

## Step B, Android — checkpoint

The phone keeps the public list and offers its servers. Everything is in `clients/android/app/src/main/java/com/familyconnect/app`:

- **Fetching and keeping the list.** New `ServerListStore`: `GET https://185.251.89.19:8443/status/servers.json` (the server of the
  load, 5 s, at most 16384 bytes), `ServerList.verify` with the anchor key against the saved floor, the raw list in
  `server-list.json` of the no-backup directory, the sequence and the digest in the preferences `server-list`. An older list,
  a different list of the same sequence, another key, a failure of the network or of the storage: the list of before stays and
  nothing is shown. `FriendsActivity` loads the saved list in `onCreate`, asks for a fresh one in `onResume` at most once in
  15 minutes, and redraws the servers when the list changed; `ConnectionService` loads the saved list before it judges a saved
  choice. Without a list the two built-in servers are offered, as before.
- **The list, the names and the map come from the list.** `GatewayPicker.targets` are the identifiers of the current list;
  `GatewayPicker.name` gives the name of the list in the language of the phone (Russian for `ru`, else English), the two
  built-in servers keep their resource names; `GatewayPicker.place` gives the country by its code. `Globe.server` puts a
  server of the list at its longitude and latitude. `ServerList.offer` is the one place where the current list changes.
- **Load of every server.** `ServerLoad.parseAll` takes every node whose name has the form of an identifier; the country is
  the first two letters of the identifier, a node under another country is not taken.
- **The new request and a separate journal.** `FriendsAccessAndroid.Kind` names the three kinds of settings: `COUNTRY`
  (`/friends/configuration/`, schema 2), `GATEWAY` (`/friends/gateway-configuration/`, schema 3, the two built-in servers by
  name) and `SERVER` (`/friends/server-configuration/<id>`, schema 4, proof purpose `server:<id>`). A built-in server is a
  `GATEWAY` whatever the list says, so its proven way is untouched. The replies of the servers of the list are kept in their
  own journal `friends-server-configuration.enc` under their own key alias, 256 KiB at most (a schema-4 reply is about 11 KiB
  and the list holds up to 16 servers); the floor of the catalogue is shared by all of them and raised with every verified
  reply. Entries are judged by the form of the identifier, so the journal stays readable when a server is taken out.
- **Diagnostics and technical data.** `TechnicalMetadataSnapshot.gateway` and `ConnectionAttempts.gateway` accept any
  identifier of the form; the two built-in names stay.
- **A choice that is gone.** `GatewayPicker.retired` is true for «Россия» and for an identifier that is not in the current
  list; `FriendsActivity` and `ConnectionService` move such a choice to the first server of the list, the window says once
  «Выбранный раньше сервер больше не предлагается. Вместо него выбран %1$s.» (`gateway_moved`), the pattern of PR 148.
- **MESH.** `GatewayPicker.meshSupported` stays true for the two built-in servers only; on a server of the list MESH is shown
  unavailable («недоступен на этом сервере»), «Авто» chooses between AWG and TCP, as the task decided.

Tests added: `GatewayPickerTest` (a list offered: targets, names, the move of a vanished choice, MESH unavailable),
`GlobeTest` (Frankfurt of the vectors at 8.68, 50.11), `ServerLoadTest` (a node of the list, a node under another country, a
node with a name not of the form), `TechnicalMetadataTest` and `ConnectionAttemptsTest` (an identifier of the form),
`ServerListTest` (the list offered and the built-in one). Not covered by a unit test: `ServerListStore` and the `SERVER` branch
of `FriendsAccessAndroid` need the keystore and the network of a phone; they are checked on the stand (step F).

## Step C, Windows — checkpoint

The window keeps the public list and offers its servers. Everything is in `clients/windows`:

- **Fetching and keeping the list.** New `Core/ServerListStore.cs`: `GET https://185.251.89.19:8443/status/servers.json`
  (5 s, at most 16384 bytes), `ServerList.Verify` with `update.pub` beside the program against the saved floor, the raw list in
  `%LOCALAPPDATA%\FamilyConnect\server-list.json`, the sequence and the digest in `server-list.floor`. An older list, a
  different list of the same sequence, another key, a failure of the network or of the storage: the list of before stays and
  nothing is shown. `ServerList.Current` is the one list the program offers, `ServerList.Offer` the one place where it changes;
  without a list it is `ServerList.BuiltIn`. `MainForm` loads the saved list when it starts and asks for a fresh one with the
  timer of the loads at most once in 15 minutes.
- **The list, the names and the map come from the list.** The field of the server offers «Назначенный» (`nl`) and then every
  identifier of the current list; `MainForm.Pages.Bare` gives the name of the list in the language of the window, the two
  built-in servers keep their texts; `Where` gives the country by its code (`ServerList.Country`, about fifty codes, else the
  code itself). `Earth.Server` puts a server of the list at its longitude and latitude; Amsterdam stays for the built-in two.
- **Load of every server.** `ServerLoad.ParseAll` takes `gateways.ru`, `gateways.nl` and every node whose name has the form
  of an identifier; the country is the first two letters, a node under another country is not taken. `MainForm.LoadOf` is a
  plain lookup, so the two built-in servers show their node loads too.
- **The new request and a separate journal.** `FriendsAccessClient.Configuration` sends a server of the list to
  `/friends/server-configuration/<id>` with the proof purpose `server:<id>` and judges the reply by `ServerCatalog.VerifyConfiguration`
  (schema 4); a built-in server keeps `/friends/gateway-configuration/` and schema 3 whatever the list says. The replies of the
  servers of the list go to their own DPAPI journal `…friends-configuration.servers` with its own entropy, at most 16 entries
  (the oldest leaves when a seventeenth comes), 256 KiB raw; the floor of the catalogue is shared with the earlier journals and
  raised with every verified reply. Entries are judged by the form of the identifier, so the journal stays readable when a
  server is taken out. The broker accepts `friends-connect-tcp-<id>` and `friends-connect-awg-<id>` for an identifier of the form.
- **A choice that is gone.** `MainForm.Recall` and `ListServers` move a saved server that is not in the current list to
  «Назначенный» and the window says once «Выбранный раньше сервер больше не предлагается. Вместо него выбран …», the pattern of
  PR 148. The registry keeps the identifier of a listed server under `Gateway` and its two-letter code under `Country`.
- **MESH.** On Windows the MESH page never takes the choice of a server, so nothing changes there.

Checks added: `Tests/ServerListChecks.Offered` (the current list, the country names), `Tests/ServerListChecks.Kept` (a list
fetched, saved and read again; eleven refusals leave the list of before: older, same sequence and other list, another key,
damaged file, damaged floor, oversized body, HTTP 500, no network), `Tests/FriendsConfigurationVaultChecks` (the `.servers`
journal, the shared floor, the untouched legacy journal, a built-in server with schema 4 refused, another catalogue of the
same sequence refused, a server not in the catalogue refused, no network leaves the journal; DPAPI, so Windows only),
`Tests/FriendsAccessChecks` (the request of a listed server: path and purpose; a built-in keeps its path; invalid identifiers
are `invalid_input`), and in the window itself `MainForm.Checks.CheckServers` and `CheckKept` with the three-servers list of
the vectors (the field, the names, the countries, the place on the globe, the pick of Frankfurt through the sheet, the action
`friends-connect-awg-de-frankfurt-1`, the loads, the moved choice, the unchanged list, a saved choice remembered with the list
and moved without it), run by `/layout-test` in CI.

## Not done yet

Steps D (Linux), E (server sources), F (the stand with a third server), G (iPhone and Mac) of the task.

## Checked

- `python -m pytest -q tests/test_server_list.py`: 50 passed.
- `go test -count=1 -run 'Server|Normal' ./desktopmesh` in `carrier`: ok.
- `clients/windows/Tests`: built with .NET 10.0.116 on Linux; `ServerListChecks.Run()` passed (the DPAPI checks of the same
  program run only on Windows, in CI).
- `ServerListTest` and `ServerCatalogTest` with `javac`/JUnit 4.13.2 on Java 17: 6 tests pass.
- Step B: the whole Android application (with the generated AWG sources, a generated `R` and stubs of the Chaquopy classes)
  and all its unit tests compiled with `javac` against `android.jar` of API 35; all 756 unit tests passed with JUnit 4.13.2
  from `clients/android/app`.
- Step C: `dotnet build clients/windows/Tests/Tests.csproj -c Release` and `dotnet build clients/windows/FamilyConnect.csproj -c Release`
  on Linux with .NET 10.0.116; `dotnet run --project clients/windows/Tests/Tests.csproj -c Release` passed: «Server list: 3 accepted
  and 24 refused», «Server catalogue: 2 accepted and 16 refused», «Server list offered», «Server list kept: fetched, saved, read
  again; 11 refusals left the list of before», «Windows friends HTTP: activation/referral, the servers of the list and 12 rejection
  checks passed» (the DPAPI checks of the journals skip on Linux).

## Not checked

The Gradle build, lint and the Android unit tests through Gradle (the Chaquopy plugin is not reachable from the development
machine); the Windows checks on Windows (`/layout-test` with `CheckServers` and `CheckKept`, the DPAPI journal checks); the Go
tests on Windows. All are the CI of the pull request. The fetch of the list and
the schema-4 request were not made against a server: the settings server publishes no `servers.json` yet (step E) and there is
no third server (step F).

Rollback: one revert; nothing is installed or published.
