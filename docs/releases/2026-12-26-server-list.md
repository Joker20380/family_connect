# SERVER-LIST-20261226: the programs learn the servers from a signed list, not from their own code

**State: checkpoint, SOURCE only, 27 December 2026. Not finished; Android, Windows and Linux offer the servers of the list in their source, no program is built or published with it.**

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

## Step D, Linux — checkpoint

The window keeps the public list and offers its servers. The pinned files (`clients/desktop/backend.py`, `clients/linux/*.py`,
`clients/rns/worker.py`, `provisioning/friends.py`, `provisioning/friends_catalog.py`) are not touched; everything new stands beside them.

- **Fetching and keeping the list.** New `provisioning/server_list_store.py`: `ServerListStore` fetches
  `GET https://185.251.89.19:8443/status/servers.json` (5 s, at most 16384 bytes), verifies it with `server_list.verify_list`
  and the packaged anchor `update.pub` against the saved floor, and keeps the raw envelope in
  `~/.local/share/family-connect/server-list.json` with the sequence and the digest in `server-list.floor.json` (0600; the list
  holds no secret, so it lives beside the other files of the person, not in the identity directory). An older list, a different
  list of the same sequence, another key, a damaged file, a failure of the network or of the storage: the list of before stays
  and nothing is shown. The same list again rewrites only a damaged file. The window reads the saved list when it starts and
  asks for a fresh one with the timer of the loads at most once in 15 minutes, off the GUI thread.
- **The list, the names and the map come from the list.** `app.offer` is the one place where the current list changes;
  `offered_servers` gives the identifiers the window offers (the two built-in without a list); `city_name` gives the name of
  the list in the language of the window, the two built-in servers keep their words; `where` gives the country by its code
  (`COUNTRIES`, about fifty codes, else the code itself) under the name in the sheet; `server_place` puts a server of the list
  at its longitude and latitude on the globe and the flat map, Amsterdam stays for the built-in two.
- **Load of every server.** With a list the window asks `ServerListStore.loads` for the load of every server named in the load
  document (`gateways.ru`, `gateways.nl` and every node whose name has the form of an identifier; a node under another country is
  left out). Without a list the pinned `backend.server_loads` answers as before. The key of a server of the list is `server:<id>`.
- **The new request and a separate journal.** `FriendsOwner.configuration` sends a server of the list (`friends_store.listed`:
  the form of an identifier that is not built-in) to `/friends/server-configuration/<id>` with the proof purpose `server:<id>`
  through the pinned `FriendsClient._post` and `_proof`, and `FriendsConfigurationStore(server=True)` verifies the reply with
  `server_list.verify_configuration` (schema 4) and keeps it in `friends.server-configuration.json` of the identity directory
  (0600, at most 16 entries, the oldest leaves when a seventeenth comes, 256 KiB); the floor of the catalogue is shared by the
  servers of the list and raised with every verified reply; entries are judged by the form of the identifier. A built-in server
  keeps `/friends/gateway-configuration/` and schema 3 whatever the list says. `FriendsOwner.connect` applies the two profiles
  of a listed server through the same `FriendsApplication` as before (`ServerConfiguration.tcp`/`.awg`).
- **A choice that is gone.** A saved `gateway_id` that the current list does not name moves to the first server, and the window
  says once «Выбранный раньше сервер больше не предлагается. Вместо него выбран …» (`moved_text`, the words of the phone and of
  Windows), the pattern of PR 148 (`moved_words`); the same when a fresh list takes the chosen server away while the window is
  open (`list_changed`). `route.json` keeps the identifier under `gateway_id` and its two-letter code under `country`.
- **MESH and «Авто».** On a server of the list the window says «Этот сервер доступен с AWG или TCP; MESH и «Авто» используют
  отдельный шлюз.»; `connect_auto` keeps `ru`/`nl` (the engine pin `2ca5cf37`).
- `scripts/package_linux.py` packages `provisioning/server_list.py` and `server_list_store.py` with the application; so does
  `scripts/package_control.py` for the paired control preview (found by the `linux-control` check of PR 149: the preview's GUI
  could not import `friends_store`, which reads the form of the identifier from `server_list`).

Tests added: `tests/test_server_list_store.py` (fetched, kept, read again; ten failures that leave the list of before; another
key; damaged files; the loads of every server), `tests/test_friends_server_store.py` (the journal of the servers of the list:
its own file, the shared floor, a built-in server and wrong names refused before any fetch, an older or another catalogue of
the same sequence refused, the newest sixteen kept), `tests/test_friends_owner.py` (the request of a listed server: purpose,
path, journal, resume, the apply through `FriendsApplication`, denial leaves the journal, wrong names reach no network, a
built-in keeps its request), `clients/desktop/tests/test_gateway_selection_gui.py` (the servers of the list in the window:
names, countries, places, the pick in the sheet, the key of the load, the loads of the rows, the connection, the MESH words,
a list that takes the chosen server away, no list) and `clients/desktop/tests/test_linux_window_gui.py` (a saved server
without a list moves and is said once, the list arrives while the window is open, the next start reads the saved list and
keeps the choice, a damaged list offers the built-in servers).

## Step E, the server — checkpoint

Only sources: nothing is installed on a server, nothing is signed with a release key, nothing is published. The two built-in
servers keep `/friends/gateway-configuration/<id>` and the catalogue of schema 3 untouched; everything of the list stands beside.

- **The catalogue of schema 4 on the settings server.** New `control/friends/server_catalog.py`. The signed catalogue lives
  under `friends-access/server-catalog/<sha256>.catalog.json` beside its anchor key `anchor.pub` (a 0700 directory, 0600 files,
  read through `gateway_routing.private_read`, at most 16384 bytes) and is checked with `server_list.verify_catalog`, the rule
  of every program. The root-only operation `install-server-catalog` of `gateway_routing.administer` (fields `schema`, `action`,
  `operation_id`, `catalog_sha256`, `previous_sha256`) records it in the append-only table `server_catalog_events` (no update,
  no delete; one row per sequence): the same operation again answers `UNCHANGED`; a catalogue of another key, of schema 3, with
  a sequence not above the installed one, or named after another `previous_sha256` is refused and the installed one stays.
  `server-catalog-status` tells the sequence and the servers. `server_catalog.configuration` gives the envelope and the address
  of the TCP server of a listed server to an active device with an invite, and refuses a built-in name, a name not of the form,
  a server the catalogue does not name, a revoked device, a damaged file.
- **The purpose `server:<id>`.** `control/friends/access.py` accepts a challenge for `server:<id>` when the identifier has the
  form and is not built-in (`server_purpose`), bound to a registered device as `gateway:<id>` is.
- **The new request.** `deploy/friends/access-api.py` answers `POST /friends/server-configuration/<id>` for an identifier of the
  form that is not built-in (`listed_path`; the built-in names and anything else are 404 as before): the proof must carry
  `server:<id>`, the country is the first two letters, the catalogue comes from `server_catalog.configuration`, the address is
  issued and kept by `issued_configuration.address` under the identifier as for the built-in servers, and the reply holds
  `device`, `country`, `address`, `tcp_id`, `catalog` and `gateway_id`. `register(local, host, record)`: the gateway of this
  host is asked locally only for the `ru` of the earlier request; every other server, the servers of the list included, is
  asked over the pinned SSH channel (`root@<host> register`, the host from the catalogue), so a new server needs its public key
  in `known_hosts` and the registration key accepted, as the second Amsterdam server has. A server the catalogue does not name
  is 503, never a refusal of the device.
- **nginx.** `deploy/friends/gateway-selection-location.conf` gets
  `location ~ "^/friends/server-configuration/[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?$"` (POST only, 8k body, the settings
  application at 18084). New `deploy/server-list/publish.py` inserts `location = /status/servers.json` (alias
  `/etc/fc/server-list/servers.json`, GET only, `no-store`) before `/invite/` in `nginx.conf` and `nginx-final.conf` of the HTTPS
  container with backups `.before-server-list-20261226`, `nginx -t` and a HUP, and puts everything back when a step fails (the
  pattern of `deploy/server-load/publish.py`). New `deploy/server-list/install.py` checks a list signed offline with the anchor
  key and against the list published before (the sequence must be above it, as the programs demand) and writes it to
  `state-product-https/config/server-list/servers.json` (0644 whatever the umask of the operator, `fchmod`: the list is public and
  holds no address, key or credential).
- **The closed inventory of the HTTP bundle.** `deploy/friends/restricted/http-runtime-files.json` names
  `control/friends/server_catalog.py` and `provisioning/server_list.py`, so the bundle holds them and the closure test asks for them.
- **The load by identifier.** `deploy/server-load/monitor.py` takes every node of the inventory whose name has the form of an
  identifier (at most 16, one host each) and asks it over the read-only SSH channel; the sample must report the country of the
  identifier (`node_country`) and the identifier itself, or it is left out. `gateways.nl` is the first Amsterdam server as before.
- **The identifier by its form.** `technical_metadata.py` (`session.gateway`) and `diagnostics.py` (the gateway of an attempt and
  of its events, `allowed_gateway`) accept the identifiers by their form; `deploy/friends/attempt-diagnostics-runtime.patch`, the
  delta of the running diagnostics module, is regenerated with the serving bytes unchanged (`30d25321…`).
  `transport_policy.py` is **not changed** (a decision changed by the CI of PR 149: the first version of step E taught it the form of
  the identifier, but the builders of the paid-transport kits, `scripts/package_transport_diagnostics.py`, `package_ru_lifecycle.py`
  and `package_transport_node_recovery.py`, refuse every change of that module against the installed nodes, `POLICY_CHANGE_FORBIDDEN`).
  Instead a server of the list is not a node of the paid-transport enforcement: `access-api.py` answers `/friends/server-configuration/<id>`
  without consulting `node_for_host` and `configuration_decision`, which stay with the built-in two (their three lines are kept
  as the paid-transport kit inserts them). That is consistent with the scope: MESH and the paid transports stay on the built-in servers.
  `readiness_receipts.py` is unchanged: its gateway check concerns MESH, which is not in scope on a server of the list.
- **The address network of a new server.** `deploy/friends/install-awg.py <id> <network>` installs the gateway of a server of
  the list with its own `10.X.0.0/16` (`network_for`: the form of the identifier, a /16 of `10.`, never the `10.83`/`10.84` of
  the two first; `ru` and `nl` keep their fixed networks and their call as before). `awg-gateway.py` already issues addresses
  from `settings.json`, so the network of the catalogue entry and the network of the gateway are the same by the operator's hand.
- **Signing offline.** New `scripts/sign_server_catalog.py` signs a schema-4 catalogue with the key of the templates
  (`signing_key`), refuses a sequence not above `--previous`, writes 0600 and never writes over a file; the templates carry
  placeholders only.
- **The delta of the running handler.** `tests/fixtures/serving_http/configuration-reply-source.patch` is the difference between
  the handler that serves today and the source; it is regenerated so that the serving bytes stay exactly the pinned ones
  (`scripts/package_configuration_reply_overlay.py`, `tests/test_technical_metadata_overlay.py`).
- **Android, a CI fix.** `clients/android/control-tests/build.gradle` compiles `ServerList.java` and its test with
  `ConnectionAttempts.java`, which accepts an identifier of the form since step B (the `golden` check of PR 149 failed on it).
- **Three more fixes of the checks of PR 149, found by its CI.** `tests/test_android_public_release.py` guards the accepted
  Android sources by their digests: the files of step B are pinned under their own review set
  (`reviewed_server_list_source_only_20261226`, the words under `reviewed_server_list_resources_20261226`), and
  `FriendsAccessAndroid.java` through a new layer `tests/fixtures/friends_configuration/server-list.patch` that comes off first;
  the test of the globe names the new place of a server. The Windows check `FriendsConfigurationVaultChecks` (DPAPI, Windows
  only) expected the vector `same-sequence-other-catalogue` to be refused by the journal of the list; that vector is the same
  catalogue, refused in the shared vectors only against another previous hash, so the journal rightly accepts it again. The
  check now accepts it, and refuses another catalogue of the same sequence signed with the seed of the vectors
  (`ServerListChecks.OtherCatalogueOfTheSameSequence`); the same refusal is checked on every platform in `ServerListChecks`.
  The synthetic vault of `tests/check_friends_configuration_android.py` (`tests/fixtures/friends_configuration/PlatformFixtures.java`)
  learns the journal of the servers of the list, which `FriendsAccessAndroid.java` names since step B.

Tests added: `tests/test_install_awg_network.py`, `tests/test_server_catalog.py` (install, status, the reply; built-in, unknown and wrong names refused; a revoked
device; only a newer catalogue replaces the installed one; another key or schema 3 is not installed; the purposes; the HTTP
request through the real handler: 404 for the built-in names, `stale-proof` for a proof of another purpose, 503 without the
server in the catalogue, 200 twice with one registration over SSH, the reply verified by `server_list.verify_configuration`;
`register` locally only for the gateway of this host; the signing script), `tests/test_server_list_install.py`,
and additions in `tests/test_server_load_monitor.py`, `tests/test_technical_metadata.py`,
`tests/test_online_diagnostics.py` and the nginx matrix of `tests/test_friends_http_runtime.py` (the public list served, the
new path, the wrong names).

To do on the stand (step F), not in code: `state-product-https/config/server-list/` must be readable in the HTTPS container
as `/etc/fc/server-list/` (the `config` directory is `/etc/fc`), the third server's public key in `known_hosts` of the
settings server, its registration key accepted, the `anchor.pub` under `friends-access/server-catalog/`, and
`gateway-selection-location.conf` installed with the new location.

## Step F, the stand with a third server — checkpoint, the stand in one process only

Nothing was installed on a server and no device connected: the owner's rule for this work. What can be done without a
server is done: the whole chain of the stand runs in one process, from a list signed with a test key to the settings of
the third server in the Linux program, in `tests/test_server_list_stand.py`:

1. a list (the three servers of the vectors) and a catalogue of schema 4 are signed with a test key by
   `scripts/sign_server_list.py` and `scripts/sign_server_catalog.py`; the anchor of the test key is not the anchor of the vectors;
2. the list is installed where nginx reads it (`deploy/server-list/install.py`, the test anchor) and the catalogue is installed on
   the settings server by `install-server-catalog`;
3. the real handler of `deploy/friends/access-api.py` serves `/status/servers.json` and `/friends/server-configuration/de-frankfurt-1`;
   the third server registers the device over the (faked) SSH channel once;
4. the Linux program fetches and keeps the list, names Frankfurt in both languages, is activated with an invitation, asks the
   settings of the third server with `server:de-frankfurt-1`, verifies the reply with the test anchor, keeps it in its own
   journal, starts again without a second registration, and applies the TCP profile of the third server through the driver.
   A program with the anchor of the vectors sees no list; a listed server the catalogue does not name is a temporary failure;
   an older list is refused where it is installed; the test key is in no file of the program.

The real stand, when the owner gives a third server (nothing of this is done or started here):

- **The fixes of the `failover` check (the whole pytest).** `transport_policy.py` returned to the bytes of `main` and the listed
  server taken out of the paid-transport enforcement (above); `attempt-diagnostics-runtime.patch` regenerated;
  `deploy/server-list/install.py` sets the mode of the list and of a directory it makes itself (the runner of the CI has a
  restrictive umask, the list came out 0600); `tests/test_server_catalog.py` serves the listed server with the enforcement of
  the three on; `tests/test_transport_policy_nodes.py` removed with the change it tested.
- **The desk.** A test Ed25519 seed of 32 bytes (0600, never the release key); the list payload (schema 1, a sequence above
  the published one, the three servers with names, countries and places); the catalogue payload (schema 4, `access`
  `invite-test`, one entry per server with `country`, `gateway_id`, `network`, the TCP template with `DEVICE_CREDENTIAL`
  and the AWG template with `LOCAL_DEVICE_KEY`/`ASSIGNED_ADDRESS`); `sign_server_list.py` and `sign_server_catalog.py`.
- **The third server.** `deploy/friends/install-awg.py <id> 10.X.0.0/16` with the network of its catalogue entry, the TCP
  gateway as the second Amsterdam server has it, its host key in `friends-awg/known_hosts` of the settings server, the
  registration key of the settings server accepted for `register` only, the read-only key of the load monitor.
- **The settings server.** The HTTP bundle of this branch (`scripts/package_friends_http.py`, the candidate route of
  `scripts/friends_http_transition.py`) with `gateway-selection-location.conf` of this branch; the test anchor at
  `friends-access/server-catalog/anchor.pub` (0700/0600; for the stand only, the release anchor takes its place at the
  release); the catalogue file `<sha256>.catalog.json` beside it and the request file for
  `friends_http.pyz --gateway-routing-request <file>` with `install-server-catalog`; `deploy/server-list/install.py servers.json
  --anchor <test anchor>` and `deploy/server-list/publish.py` once; the third server in `nodes` of the load monitor and, with
  enforcement on, in `transport-enforcement.json`.
- **The programs.** Stand builds of Android, Windows and Linux from this branch with the test anchor in place of
  `update.pub`, never published. In each: the three servers with their names, places and loads; the third chosen; AWG and TCP
  connect and carry traffic; MESH and «Авто» on it say they are unavailable; the two built-in servers connect as before;
  a list of the next sequence without the third server moves the choice with the one-time notice; an older list and a list
  of another key change nothing; the load of the third server on its ring.
- **Release.** Only after the stand: the list and the catalogue signed with the release key (`sign_server_list.py`,
  `sign_server_catalog.py`), the release anchor, the bundle promoted, and the programs as released, which carry `update.pub`.

## Step G, iPhone and Mac — the owner's decision: unchanged

The applications for iPhone and Mac (`clients/ios`, `clients/macos`, the same sources) have two kinds of connection: MESH,
whose server the service assigns (Amsterdam), and HTTP/2 and HTTP/3, whose gateway a signed activation file sets for one
device. They have no AWG and no TCP (REALITY), the two ways by which a server of the list is reached; MESH on a server of
the list is not in scope of this task. So a server of the list can be shown there but not chosen for a connection today.
The choice was the owner's: show the list without a connection, leave iPhone and Mac unchanged until they have AWG or TCP,
or let only the shared Go code learn the list. **The owner chose (27 December, 06:08 UTC) to leave them unchanged**: a server
of the list cannot be chosen there anyway, and a list of servers one cannot connect to would only confuse. Nothing in
`clients/ios` or `clients/macos` is changed; step G returns when those applications have AWG or TCP, and the shared vectors
`tests/vectors/server-list-v1.json` are the gate of that day as they were of step A.

## To know

A gateway of the schema-4 catalogue is about 720 bytes at today's template, and the payload of a signed envelope is at most
8192 bytes (`server_list._envelope`, the rule of every program), so one catalogue holds about eleven servers, not the sixteen
the list may name. Step E must either keep the catalogue within that or raise the payload limit in every program at once.

## Not done yet

The real stand of step F (a third server, stand builds with a test anchor, every program connected): nothing is installed
or published here. Step G is decided: iPhone and Mac stay as they are (see above). The catalogue of schema 4 holds about eleven servers
(see «To know»); the limit is not raised here. A new engine pin for «Авто» on a server of the list (Linux, Windows).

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
- Step D: `python -m pytest -q tests/test_server_list_store.py tests/test_friends_server_store.py tests/test_friends_owner.py
  tests/test_friends_store.py tests/test_friends_floor.py tests/test_friends_application.py tests/test_gateway_selection.py
  tests/test_server_list.py`: all passed on Python 3.13. The window on Python 3.12 with GTK 4.14 under Xvfb:
  `test_gateway_selection_gui.py` and `test_poll_disconnect_gui.py` (54 passed), `test_linux_window_gui.py` (the new test and
  25 others passed; `test_the_code_for_a_friend_is_read_by_another_program` fails on the development machine without the
  list as well, it needs the QR libraries), `map_check.py`, `app.py --smoke`, `layout_check.py`, the desktop pytest without the GUI files.
- Step E: `python -m pytest -q tests/test_server_catalog.py tests/test_server_list_install.py
  tests/test_friends_access.py tests/test_gateway_selection.py tests/test_gateway_routing.py tests/test_server_load_monitor.py
  tests/test_technical_metadata.py tests/test_online_diagnostics.py tests/test_transport_enforcement.py tests/test_issued_configuration.py`
  and `tests/test_configuration_reply_overlay.py tests/test_technical_metadata_overlay.py` (the delta of the running handler),
  `tests/test_subscription_http.py tests/test_online_runtime_package.py tests/test_paid_boundary.py tests/test_paid_beta.py
  tests/test_served_publishers.py tests/test_server_list.py tests/test_server_list_store.py tests/test_server_load_install.py`
  and the other tests that import the changed modules: all passed on Python 3.13 (670 and more). `tests/test_friends_http_runtime.py`
  with the local nginx 1.24 (`FC_TEST_NGINX`, as a user other than root): 33 passed, 1 skipped, the nginx matrix of both modes
  included. The control-tests set of Android with `ServerList.java` compiled with `javac` and its 17 JUnit tests passed.
- Step F: `python -m pytest -q tests/test_server_list_stand.py tests/test_install_awg_network.py`: passed (the chain of the stand in one
  process, the network of a new server).
- `main` at `e6a058bc` (PR 150 and PR 151, the website and the operator panel) is merged into the branch on 27 December; the
  only conflicts were the journal entries, both kept; the branch held PR 148 before. The Android pins of this record are unchanged
  by the merge (the merged Android sources are byte for byte those pinned); `tests/test_android_public_release.py` passes (36),
  the GTK tests pass under Xvfb (30, the 3 of the QR libraries fail without them as before), the Windows Tests project passes on Linux.
- The fixes of the checks: `tests/test_transport_package.py`, `tests/test_attempt_diagnostics_overlay.py`, `tests/test_server_list_install.py`,
  `tests/test_server_catalog.py` and the serving overlays pass (190), with `tests/test_paid*.py`, `tests/test_transport*.py`,
  `tests/test_friends_http_runtime.py` (without nginx) and the step-E files: 967 passed, 16 skipped;
  `python3 tests/check_friends_configuration_android.py` passes (91 JUnit tests); `tests/test_android_public_release.py` passes (36); `dotnet run --project clients/windows/Tests/Tests.csproj -c Release`
  on Linux passes with the new same-sequence check («Server catalogue: 2 accepted and 16 refused»); the DPAPI journal check of the
  same thing runs on Windows in CI.

## Not checked

The Gradle build, lint and the Android unit tests through Gradle (the Chaquopy plugin is not reachable from the development
machine); the Windows checks on Windows (`/layout-test` with `CheckServers` and `CheckKept`, the DPAPI journal checks); the Go
tests on Windows; the Linux candidate package and the GUI tests on the Python of CI. All are the CI of the pull request. The fetch of the list and
the schema-4 request were not made against a server: the settings server publishes no `servers.json` yet (step E) and there is
no third server (step F). Step E: the blue-green and candidate checks (`tests/test_http_transition.py`,
`tests/test_http_candidate_preflight.py`) fail on the development machine with and without this change (they need the fixtures of
CI) and are the CI of the pull request; the Gradle build of `control-tests`; nothing against a server: no catalogue of schema 4
is signed, no list is published, `publish.py` and `install.py` of `deploy/server-list` ran against no container.

Rollback: one revert; nothing is installed or published.
