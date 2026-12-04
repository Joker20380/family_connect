# 4 December: expired-channel recovery and legacy static metadata

## 20:15 UTC installed day continuity and scoped recovery

**Installed within the explicitly approved window; NOT a transfer/closure receipt.**
The newer observations here supersede the19:22 outage and19:24 preparation status below, without
erasing those failures. OWNER's subsequent instruction to restore service while away does not
authorize a later deadline. [Generated readback](2026-12-04-mesh-day-continuity-readback.json) selects
actual independent receipts and preserves original failed traffic alongside the diagnostic result.
Private raw evidence, profiles, source capsules and product state stay outside Git.

### Actual operation and service state

- The new ordinary scheduler attempt `scheduled-1796413280-8cea2ca8d5138841` rejects the expired
  directory with `DIRECTORY_INVALID`, commit not decided. Standard reconciliation ends ABORTED /
  ROLLED_BACK_READERS_STOPPED. All three archives independently verify `CLEANED_FENCED_ROLLBACK`.
  Do not rename that terminal outcome CLEANED. HTTP readers were stopped by that fenced rollback.
- After bounded publisher recovery, the new operation
  `owner-mesh-20261204-day-continuity-recovery-1` reaches COMMITTED. Its initial
  `NEW_DIRECTORY_NOT_READY` and failed operator invocation remain recorded. The original controller
  timeout is reconciled against the accepted PID1 operation, not treated as permission to replay.
  Known-operation forward reconciliation completes; independent RU/NL1/NL2 archive verification
  confirms CLEANED and absent owners. Floor/CRL27507 and leaf/CRL expiry23:48:51UTC are current
  observations, not the previous checkpoint's27504/27506 baseline. Protected product rows are unchanged.
- Current directory signatures/identity/expiry validation passes on all three nodes. Temporary
  publisher worker configurations are retired to root0600 audit files only after terminal completion;
  the two new gateway invocations remain active, without restarts. Original renewal15min and
  directory-sync30s timers are restored. The subsequent ordinary renewal poll succeeds without a
  new transaction: that is not a true due renewal. The next due threshold opens22:18:51UTC.
- HTTP is restored explicitly only after COMMITTED/unowned verification, because recovery correctly
  preserved its stopped prestate. Current HTTP invocation `bc4a07e00b6c47e6a9ecb885123c068a` runs
  unchanged root0600 archive58c5fde9. The initial post-renewal502 probe is preserved. Load invocation
  `2f9ebf53a9274e05bd1b843e2912e259` retains UID994/GID982,96MiB and6s deadline. Only its CPU cap
  is10%, with guarded5% restoration at the approved expiry. Actual UID994 reads take2.05–2.79s.
- Both NL AWG, TCP and paid-watch retain their original invocations. No AWG restart, general sshd
  restart, peer replacement, payment/deny bypass, recursive permission change or static paid sender
  normalization is used.12148 historical pending files retain inode/size. A naive initial12149-file
  comparison fails; its one absence already existed in the retained15:08 receipt and is NOT attributed
  to this transition. Both the failed comparison and its independently matched historical explanation
  remain. An expired cleanup timer is not a gateway service and is not required to remain active.

### Bound route, consumers and cleanup

The approved operation label is `continuity-20261205-1900`, distinct from the MESH transaction ID.
New registration stops **5December18:59:30UTC**; forwarding stops **18:59:59UTC**; forced-command
grants, expiry cleanup and load-budget restoration end **19:00UTC /20:00Brussels**. No daily rotation
or automatic extension is installed. Existing keys/pins/forced commands/identities are preserved.
The four additions listed in the19:22 scope are now applied without laptop-source-IP restrictions,
but retain their exact forced commands and absolute end. No unrestricted new admin grant is added.

OWNER unit `fc-mesh-owner-day-20261205-1900.service`, invocation
`8ff3ad50d11649e5a2af60dd101c2023`, uses the already accepted agent identity and bounded transport-only
reconnect. Stable PID1 sockets are
`/run/fc-mesh-owner-control-20261202/nl1-continuity-20261205-1900.sock` and its `nl2` counterpart,
0:982/0660, parent0:982/0750; independent inode readbacks are48466882/48466886 on device28.
Loopback48212/48196 feed the corresponding pinned NL SSH destinations. No application request is
automatically replayed on ACK loss. Native loss/reconnect qualification is not a production uplink
switch test, and neither is an OWNER-excluded reconnect proof.

Four exact consumer overrides `zzzz-continuity-20261205-1900.conf` bind renewal, directory sync,
load and HTTP to the new contracts. Root's preserved legacy carrier generation is
`owner-control-c72775966ed1-continuity-20261205-1900`; load's distinct installed generation is
`owner-control-065d2c8e0386-continuity-20261205-1900`; HTTP uses
`http-register-20261205-1900-568e3af18251`. The readback records all11 installed file hashes.
Load also receives the exact four-file package in its service-specific `owner-control-view` mount.
Both BindPaths and BindReadOnlyPaths are rendered, preserving the original writable publication
mount and its actual inode. Only three newly created public-package directories needed0755 after
umask created0700; exact prestate/intent/after metadata are retained. This is not a change to the
legacy paid-reconcile0664 prestate or any general read/post-CLOSE guard.

RU durable audit: `/root/fc-mesh-day-20261205-1900`; NL grant audits:
`/root/fc-mesh-day-grants-20261205-1900`. Consumer overrides/preimages, expiry/session bindings,
grant before-images, transition intents and completed readbacks remain there. Cleanup timers are
`fc-mesh-day-expiry-1900.timer` on RU and `fc-mesh-day-grant-cleanup-1900.timer` on both NL;
load restoration has its separately guarded receipt. A replacement controller must read these
receipts, current inodes/invocations and latest coordinator/participant state before any action;
completed transitions are not blindly re-executed. Returning to expired old overrides is NOT a
working rollback. New failures use current-state reconciliation, not the old manual/scheduled ID.

### Observed user-facing service and remaining NL2 failure

- 19:55:34 normal TLS `/friends/challenge` and `/friends/gateway-configuration/<node>` return200
  for BOTH NL; signatures verify, using the existing probe identity with unchanged keys.1.562s/
  1.225s include actual gateway registration. This is normal RU API acceptance for these requests,
  not normal NL1 API admission, a phone connection, a client upgrade or a new signer.
- Six consecutive public load samples after renewal contain both fresh NL nodes, ages8.58–31.85s,
  no reasons. The earlier post-budget six-sample result is retained separately. Actual panel
  production projection at20:11:35 reads20:10:29/31 NL snapshots, both AWG/TCP/MESH active and no
  NL issues. Ordinary collectors/importers run successfully; no healthy snapshots are hand-written.
  RU's existing AWG/TCP service observations remain failed/inactive, not silently turned green or
  repaired as part of this NL-only gateway recovery.
- Exact NL1 native47996b05 passes family authentication,4 HTTPS,3 DNS and expected NL1 egress.
  Exact NL2 nativee113e7e9 initially fails `room broker: bootstrap_protocol_rejected` after bootstrap
  family authentication; dedicated authentication/traffic is not reached. Original receipt/logs
  remain. Its matching gateway later reports RELIABLE_HANDSHAKE_TIMEOUT with no ACK; this later
  event does not establish the earlier client's exact rejection substage.
- One bounded diagnostic attempt uses the SAME retained NL2 profile and directory, without another
  profile issuance. Its source is the297-file capsule manifestc0007c08, not merely the historical
  Git label. The uninstrumented build reproduces e113e7e9 byte-for-byte; the only overlay attaches
  existing startup diagnostics.98 selected tests pass,11 fixture-dependent cases skip. Earlier
  incomplete-source/missing-fixture build results are retained. Diagnostic889149eb passes dedicated
  auth,4 HTTPS,3 DNS and expected NL2 egress at20:06:28. No protocol/deadline/retry/credential or
  production binary changes. This successful observation does NOT explain or erase the initial
  intermittent failure; exact failure-substage evidence remains missing. Do not label it flaky or
  claim sustained BOTH-NL handset acceptance from this diagnostic attempt.

Read-only OWNER unit `fc-mesh-day-observe-2245.service` records normal-TLS load each minute and
strictly pinned three-node operation/terminal/unit readbacks every5min, ending4December22:45UTC.
It performs no recovery, renewal trigger, grant update or policy change. The generated receipt
records only already observed samples; future uptime/due renewal are not claimed. Raw records are
`mesh-outage-20261204-1913/return-observation.jsonl`. Keep OWNER powered/networked; AC sleep is
already disabled, unchanged. Battery sleep policy is not altered. Phone and real uplink-switch
checks remain external inputs while the user is away.

### Qualification and transfer boundary

Source `da9bd93b9a2ecd714b3bb2d675c7e02c669b5f29` is pushed and remote-verified.73 focused root
tests and actual OpenSSH/PID1 day-contract qualification pass, including heartbeat loss, controller
SIGKILL/replacement, stable UID994 sockets, no replay and absolute expiry. Phase0 **47409032080**,
wire **47409031842**, Linux **47409032060** are SUCCESS. The latter finishes dependencies, full
protocol/crash/packaging suite, GTK render/interaction, build and extracted runtime checks; it is
not the earlier cancelled Linux run. The old native-support361 PASS/1 FAIL handoff result remains
separate and is not superseded by this Linux result. Unchanged accepted independent component/TLS/
APK127 results retain only their established input scopes. No version bump, signing or publication.

No production sender launch path is retired. No full composed closure,27-table capture, independent
capture verification or NL1 admission is executed. RU remains the sole writer/signer; normal NL1 API,
permanent ingress/client rollout and126/desktop transition remain open. No true due renewal or
post-break control recovery with OWNER excluded is accepted. Therefore OWNER cannot be switched
off. After availability acceptance, resume the same complete transfer composition with these actual
live bindings, rather than treating an availability receipt as CLOSED or starting full HA/support75.

## 19:24 UTC exact longer-window decision

After the explicit proposal ending **2026-12-05T19:00:00Z (20:00Brussels)**, OWNER answers «да».
The continuity-20261205-1900 scope below is authorized, not yet installed or accepted. Engineering
changes only the finite maximum duration from6h to24h; absolute expiry,30s registration admission
margin, metadata/pins/exact argv, no application replay and terminal authentication refusal remain.
Require boundary tests and scoped native qualification before using the new package. Preserve
installed root-carrier generation differences; a current repository file is not its historical bytes.

Qualification:73 focused root tests pass; both delivered legacy carrier variants are additionally
checked with their exact route sets at86400seconds, expiry and86401 refusal. The isolated native
OpenSSH/PID1 fixture admits an actual86400second contract near its end and passes heartbeat loss,
SIGKILL/replacement, stable UID994 consumer socket inodes, no ACK-loss replay and absolute expiry.
It does not wait a full day or prove production uptime. Initial Docker bridge/private-cgroup startup
failures and the default container sshd port22 collision are retained. The final network-none fixture
uses the existing host-cgroup setup and stops only the disposable container's default sshd before
creating its dedicated test server; no host/production sshd or Docker network is modified.
Native qualification is complete; production installation/readbacks remain the next step.

## 19:22 UTC outage readback and proposed longer recovery window

**NOT RECOVERED. No production mutation in this incident.** OWNER reports another outage and,
after the expired-window diagnosis, requests longer continuity. The initial proposed00:30UTC end
was not approved; it is superseded by **2026-12-05T19:00:00Z /20:00Europe/Brussels**. This proposed
end requires a separate exact-window decision and qualification; neither a grant nor an extension
has been installed. The current carrier/transport guards allow at most21600seconds. Do not edit
only a timestamp, remove this guard, silently rotate grants, or describe a longer contract as tested.

### Observed failure, not another gateway restart

- OWNER transport `fc-mesh-owner-mobility-20261204-1602.service` lost its connection17:50:35UTC,
  automatically reattached17:50:41, then stopped at its authorized17:59:59 deadline with exit78.
  This reconnect is OWNER-assisted, not an excluded-OWNER acceptance proof.
- Both NL `fc-mesh-mobility-grant-cleanup-1553.service` executions report success. Fresh authorized
  key census confirms zero of the four exact mobility additions remain. Expired source-specific
  historical lines are retained; they are not current grants and must not be reinterpreted as such.
- RU expiry/socket cleanup and load-budget restoration report success. Both mobility sockets are
  inactive; load quota is50ms/sec (5%). Renewal invocation `b01e04f7de33403ab490ae87497f7085`
  fails226/NAMESPACE before application startup. The old consumer contract references the stopped
  temporary socket sources. A detailed renewal journal read timed out; that failed read is retained.
- Normal-TLS public load returnsHTTP200 with an empty `nodes` object. HTTP invocationa265ab00
  and load5bd0bfe9 are unchanged. This is a confirmed availability failure, not a successful load
  response. The19:13 AWG/TCP/paid-watch reads retain the earlier invocations on both NL; there
  are no AWG handshakes within180seconds. That is not proof of any particular phone's failure cause.
- Fresh RU transaction read: `scheduled-1796397595-bc1515a86cf198ec`, COMMITTED. Its RU/NL1/NL2
  archive manifests verify, terminal ledgers sayCLEANED, and all three owner records are absent.
  NL floor27506, leaf/CRL19:20:44UTC: the observed material has since expired. No operation replay.
  Directory byte hashes have changed since16:16 and retain the19:21 deadlines; do not reuse the
  earlier directory digest as a current baseline.
- Initial RU banner/full-read timeouts are retained. Subsequent strictly pinned, authenticated
  small reads succeed, using the existing accepted agent identity. Raw22 banner probes succeed
  from OWNER/NL2 and time out fromNL1;443 probes time out. These samples do not establish an
  autonomous server-to-server route, a permanent network repair, or a new approved admin grant.

Private readbacks and original failures stay in the mounted LinuxData incident directory
`mesh-outage-20261204-1913`; no key/profile/database is copied into Git. No large build/container
is created. Source70e91ae8 and installed runtimes are unchanged; this is a documentation checkpoint,
not a release, deployment, full CI result or service acceptance.

### Concrete pending operation: continuity-20261205-1900

Scope is availability recovery on the already selected RU/NL1/NL2, not production CLOSE/admission.
Target expiry is5December19:00:00UTC; new profile dispatch stops18:59:30, forwarding18:59:59,
and exact added grants expire/are cleaned19:00. No automatic extension. Before installation,
qualify a finite at-most86400second contract with this absolute end; preserve metadata/pin/argv
checks, terminal authentication refusal, transport-only reconnect and no RPC replay. The pending
long-window work is not covered by the earlier6h qualification merely because the source is similar.

Exact scope of the four proposed, source-IP-independent additions, all with existing keys,
`restrict`, the unchanged forced command, and `expiry-time="20261205190000Z"`:

| Host/account | Existing decoded public-key SHA256 | Forced command |
| --- | --- | --- |
| NL1/root | `9d3d91fca1533b4e0bc638082284e7e7d812eba8e6ac2e9d6d8066e5f6359593` | `/usr/bin/cat /opt/apps/family_connect/server-load/snapshot/snapshot.json` |
| NL1/family-restricted | `becc7b6efd7a7b91f128f12de7ab648b9b23ef396f259afeb4a888621948e202` | `/opt/apps/family_connect/friends-restricted/bin/restricted-sync-command` |
| NL2/root | `9d3d91fca1533b4e0bc638082284e7e7d812eba8e6ac2e9d6d8066e5f6359593` | `/usr/bin/cat /opt/apps/family_connect/server-load/snapshot/snapshot.json` |
| NL2/root | `9e48edd6899664f84bb27b1d23910b25eacd0c13c13407ee14003ba31bc17d4a` | `/usr/bin/python3 /opt/apps/family_connect/friends-awg/awg-gateway.py register` |

Root authorized-key files retainroot:root0600; NL1 restricted file retainsroot:GID9790640.
Preserve all existing lines and metadata. No new identity, general-shell grant, sshd restart,
source-bound fallback, recursive permissions change or replacement of permanent grants.
NL1's existing source-independent register grant and existing NL2 restricted route are not broadened.

Transport/consumer plan, contingent on fresh checked inputs and the exact-window decision:

1. Reconcile any newly unfinished coordinator operation first; never substitute the last known ID
   for UNKNOWN. Refresh terminal archives, owners, floors, directories and all source/binary/unit
   bindings. If unchanged, reuse the accepted components only in their actual scope. Preserve the
   original successful transaction; a new due attempt must use the installed executor's new ID.
2. Use the same accepted OWNER administrative public anchor
   `SHA256:lpgvRPkBNtqos0Ryiqt6uHzTE+OEozj/5aMCgNjl32E` and existing strict host pins. Reuse only
   loopback RU48212→NL1:22 and48196→NL2:22, after proving those ports unowned/free. New PID1 UDS
   sources are `/run/fc-mesh-owner-control-20261202/nl1-continuity-20261205-1900.sock` and its
   `nl2` counterpart, root:GID9820660 with root:GID9820750 parent. Persist session PID/start-time,
   nonce and listener bindings; watchdog may terminate only its exact forwarding session.
3. Use new immutable packages/config hashes, not edits to expired packages. Bind the new sources
   onto existing `nl1.sock`/`nl2.sock` aliases only for credential-renewal, restricted-directory-sync,
   server-load and the HTTP registration carrier. Preserve original SSH binaries/keys/pins and
   exact application argv; unrelated commands do not acquire a new route. For load, preserve
   UID994/GID982,96MiB,6s deadline, plus the explicit writable publication bind from
   `state-product-https/config/server-load` to `server-load/public`. Any temporary10% headroom is
   separately recorded and restored at expiry with the existing ownership/hash guards.
4. Persist preimages, metadata, desired bindings, intents and cleanup before changes. Hold only
   relevant scheduled producers while rebinding; drain accepted HTTP work using the qualified
   no-force-kill transition, preserving UNKNOWN/local writes. Do not kill one SSH child and call
   its parent work complete. Completed transition repeat reads the recorded/current result;
   partial/uncertain transitions require reconciliation, not replay or rollback to dead inodes.
5. Before enabling consumers, install absolute cleanup timers. Cleanup removes only exact new
   grant lines, stops only this operation's sockets/proxies/forwarding session, and restores only
   its owned load quota override. Preserve expiry as an independent authentication boundary.
   Accepted application work is not blanket-killed by cleanup. New calls fail closed after expiry.
6. Independent acceptance reads: actual namespaces/UIDs and mount inodes, safe empty registration
   rejection on both gateways, exact current renewal COMMITTED/CLEANED/unowned readbacks with new
   valid floor/leaf/CRL and matching directories, six BOTH-NL fresh normal-TLS load samples, and
   real phone list/AWG traffic on each server. A readiness probe is not a real registration/rollout.
   Qualify lost reply/process, replacement, completed repeat, long-window boundary and real uplink
   reconnect before claiming the corresponding result. Preserve all original failures.

No retired FC sender entrypoint has been closed by this incident. Full closure,27-table capture,
independent delivered verification and separate NL1 admission remain undone. RU is the writer/signer;
normal NL1 API/client rollout and full BOTH-NL user path are unaccepted. No genuine OWNER-excluded
due renewal/reconnect exists. This proposed window still needs the laptop; it does not make it safe
to switch OWNER off. The permanent fix remains the selected executable transfer, not endless windows.

## 16:24 UTC installed mobility recovery and actual consumer verification

- Source70e91ae8d8e4a4c80d296df871a08774484fe638 is pushed and remote-verified; installed reconnect
  runtime remains exact9f75144a/continuity source8a75781bf813. The later mount renderer changes no
  transport executable.70 selected tests pass, plus actual OpenSSH/PID1 loss/replacement/deadline
  and UID994 writable-publication fixtures. Wire47373556811 passes; Linux47373556856 and
  phase047373556709 are in progress, not accepted. Earlier native/support/CI failures remain separate.
- OWNER user unit `fc-mesh-owner-mobility-20261204-1602.service`, invocation
  `e5571f2649c044bcb4c8bcc01ffcaed8`, uses the independently verified existing administrative
  agent anchor with IdentitiesOnly=yes and strict host pins. Readback confirms that existing outer
  key has no source-IP restriction. No new administrative key/grant is installed. Its restart
  policy reconnects transport only; authentication/host-key/contract failure stops78.
- RU socket units `fc-mesh-mobility-nl1-1800.socket` and `fc-mesh-mobility-nl2-1800.socket` own
  stable root:9820660 sockets, proxying to loopback48212/48196. The remote watchdog has verified
  its own SSH ancestor/start time/listener descriptors. Forward expiry is17:59:59UTC; no old
  recovery socket listeners remain. General sshd/admin sessions are not restarted or killed.
- Actual HTTP invocation `a265ab00f943457e870444c158a44ed4` and load invocation
  `5bd0bfe99df0429ab9926401faebbdf7` are active with no automatic restarts after final correction.
  HTTP's independent completed repeat is read-only. Both exact live register routes reach the
  installed gateway and reject EMPTY input before mutation; this does not prove a real handset
  issuance. All12148 pre-drain pending marker inode/size pairs remain unchanged at readback.
- The load publication mapping is restored exactly, not replaced by a new output directory.
  Source and actual UID994 namespace target have the same device/inode. A public omission after
  that restoration is retained. A separate actual-systemd qualification under the original5% cap
  passes6/6 reads at4.06–4.81s;10% passes6/6 at2.27–2.53s. Only this collector receives temporary
  CPUQuota10% without a restart; UID994/GID982,96MiB,6s application deadline, keys/argv/pins and
  both bind lists are unchanged. This improves measured headroom but does not prove the exact
  cause of the earlier individual omission. `fc-mesh-mobility-load-budget-restore-1800.timer`
  restores5% at18:00 only after checking the owned override hash/current quota.
- Six consecutive ordinary TLS-verified public HTTP200 samples then contain BOTH node IDs and
  no failure reasons, ages6.18–33.75s, response0.13–0.21s. This checks node content/freshness,
  not just status200. NL AWG/TCP/paid-watch invocations stay unchanged. Current public load
  recovery is verified; handset reacceptance and a real uplink change with this new route are pending.

Recovery records are private under `/root/fc-mesh-mobility-20261204-1558` on RU. Its
`http-transition/transition.py` is the previously qualified drain/continue executor with explicit
new audit/drop-in/socket bindings. Completed repeat verifies without restarting. The load publication
repair, intermediate precondition refusals and original failed output are separate retained records.
Do not rerun initial stage/rebind scripts after an uncertain response: read these records and actual
invocations first. Reverting to old dead socket inodes is not an availability rollback. No successful
closure/capture document was fabricated and no old scheduled/manual operation was replayed.

Profile dispatch stops17:59:30UTC, forwarding17:59:59UTC, and four new IP-independent grants expire
and have exact-line cleanup at18:00UTC (19:00Brussels); these are not extended by leaf/CRL19:20:44.
Root timers are restored. Current scheduled-1796397595-bc1515a86cf198ec remains COMMITTED with
verified CLEANED RU/NL1/NL2 archives, null owners and floor27506. Accepted directory hashes remain
matched. RU retains writer/signer; no sender retirement, full closure,27-table capture, independent
verify, NL1 admission, normal API/client rollout or OWNER-excluded due/reconnect acceptance occurs.
Existing APK127/TLS results are not rebuilt or re-signed. Full handset user paths on both NL remain
an external input; OWNER cannot yet be switched off. Resume only the selected complete composition,
including these changed live transport/consumer inputs, not full HA/support75.

Only this incident's native containers and temporary native image are removed after journal retention;
the active OWNER package and compact original failures/private evidence remain on LinuxData.
Unfinished sender sources remain untracked and uninstalled. No main write/reset/merge was performed;
freshly observed main isdee8f899d4470a2d1377f33a1b8c33113fd6d163, not assumed from an older checkpoint.

## 16:14 UTC HTTP recovered; writable publication correction

HTTP now uses the stable sockets: invocationa265ab00f943457e870444c158a44ed4. Independent completed
repeat is read-only; both live-namespace exact registration routes reject empty input before any
paid-engine mutation. All12148 pre-transition pending marker inode/size pairs remain unchanged.
NL AWG/TCP/paid-watch invocations remain unchanged. The accepted existing agent key authenticates
with IdentitiesOnly=yes; OWNER transporte5571f26 is active without reconnects.

Keep two operational precondition failures: daemon-reload clears oneshot ExecStart execution
timestamps/status (not its executable/argv), and an earlier unit-cat check assumed the new drop-in
sorts last although zzzz-nl-replacement-runtime sorts later. Independent readback verifies the exact
unchanged argv, prior unit text with only the one known added section, and all other service guards;
no blind replay, old operation reuse or guard relaxation. Only then does continuation restart load
and launch the qualified HTTP drain executor; original timer states are restored.

The first load publication check returns200 but empty nodes/stale output. This is NOT recovery.
The new override's empty BindReadOnlyPaths assignment resets both systemd bind lists and omitted
load's prior writable publication mapping. Native inputs were incomplete for this dimension; it is
an introduced availability regression, not a provider or AWG failure. Original before/after unit
state and load's automatic restart are retained. The other three consumers had no writable binds.
`scripts/continuity_mounts.py` explicitly restores both lists after the reset.70 focused tests pass;
the isolated PID1 fixture verifies actual UID994 writes reach the original published-output source
while the readonly bind remains. The exact original publication mapping must now be restored and
both nodes checked for freshness before claiming load or handset recovery.

## 16:03 UTC administrative identity correction

Source42725fda is pushed/verified. Its first production outer transport fails authentication:
unlike the historical command it enforces IdentitiesOnly=yes. The diagnostics identity explicitly
named by the historical command was not the key that RU accepted; that command fell through to
another already-authorized identity in SSH-agent. A separate verbose read-only authentication
establishes the actual accepted public anchor. No new administrative key or server grant is added.
The initial reconnecting unit is stopped; its original publickey refusals and subsequent short
pre-auth "Not allowed at this time" response are retained, not labelled a provider failure.

Authentication, host-key and watchdog-contract refusals now end78, preventing a reconnect loop;
ordinary transport loss remains reconnectable.63 focused tests pass and the exact updated source
repeats the isolated native qualification successfully. The corrected configuration pins only the
public half of the same accepted agent identity; private material is neither copied nor exported.
The stable sockets remain staged and production HTTP/load consumers unchanged at this checkpoint.

## 15:57 UTC mobility cause and qualified bounded reconnect

The user briefly confirms recovery, then reports another outage after changing the laptop uplink.
Readbacks identify109.137.209.84 on all three hosts and the OWNER relay's15:40:40UTC timeout255.
The old unit has Restart=no; replacing its SSH-created Unix sockets also strands existing consumer
bind mounts. NL2 registration's temporary source grant does not cover this returned uplink.
This is not evidence that AWG daemons crashed. Current27506 terminal archives verify CLEANED on
all participants, owners null, leaf/CRL19:20:44UTC, accepted directory hashes unchanged.

The OWNER separately approves four IP-independent **existing-key forced-command** grants through
18:00UTC only: NL1 snapshot/restricted-sync and NL2 snapshot/register. Existing lines/metadata
remain; the additions retain restrict and expiry, with exact-line cleanup timers and private
preimages/intents/completion under `/root/fc-mesh-mobility-grants-20261204-1553`. No sshd restart,
general login grant, different identity or extension. NL1's existing register grant is unchanged.

`scripts/continuity_transport.py` reconnects only a transport session. Exact pinned SSH, identity,
host keys and two loopback reverse endpoints are bound in a private approved-window config.
Heartbeat loss makes a server watchdog terminate only its own verified SSH ancestor using a pidfd,
start time and both listening-socket descriptors. It neither restarts sshd nor replays a profile,
publication or renewal. Stable root:9820660 PID1 Unix sockets proxy to the loopback endpoints;
application mounts retain their inodes across backend reconnection. Outer retries use fresh SSH
sessions; disconnected application operations remain uncertain, not retried by this mechanism.

60 focused tests pass. `tests/fixtures/continuity_native.py`, executed only in an isolated root
OpenSSH/systemd container with network=none, qualifies heartbeat loss, controller SIGKILL,
replacement, unchanged socket inodes and UID994 consumer invocation, lost-response/no replay,
both endpoints, absolute expiry and unaffected sshd. First fixture fails before transport startup
because group982 is absent; the fixture explicitly supplies the actual identity contract. Corrected
qualification passes, then the exact final source passes again. The fixture uses synthetic byte
traffic, not production issuance or whole migration closure. Existing HTTP/lifecycle generations
are unchanged. Production activation and handset reacceptance remain NEXT at this checkpoint.

## 15:35 UTC active HTTP recovery and independent readback

Source `744dd6168e33363979a4b040dd18823e569f83e6` is pushed and remote-verified on the agreed
branch. The recovery executor installs only
`family-connect-friends-http-candidate.service.d/99-registration-continuity-20261204-1800.conf`.
It binds the pinned original SSH, the qualified HTTP carrier and the current two relay sockets in
this service's namespace; no host-wide SSH replacement and no chat/paid sender retirement.
Installed HTTP archive remains58c5fde9. Current invocation:
`ab45adb678b94b8998c4ba2f37c18e62`, PID211329 at readback. The old invocation drains under the
accepted KillMode=mixed/SendSIGKILL=no/infinite-stop lifecycle, with empty old cgroup before start.

The first activation explicitly refuses before any stop/drop-in because invocation5386 had changed.
This is subsequently explained by the NEW scheduled renewal, not treated as UNKNOWN→old operation:
`scheduled-1796397595-bc1515a86cf198ec`. Its verified RU archive records5386 in services-before and
a HTTP start intent at15:21:29UTC, matching new invocationa0c5a8e3. A bounded journal query times
out; the retained archive supplies the evidence instead. Fresh prestate is captured with all unit
bytes, argv and installed dependencies checked unchanged; the old prestate and refusal remain.
Only then does the same qualified executor drain/rebind/start the actual current invocation.

Independent execution of the retained continuation returns `COMPLETED_REPEAT_READ_ONLY` without
another restart. Real `nsenter -m` observations of the LIVE HTTP namespace confirm both exact
registration routes reach the installed forced gateway and return the expected empty-input error.
No registration payload, successful profile, user identity or remote-effect closure is fabricated.
The executor does not alter capture markers. Of12149 markers observed while HTTP was live,12148
retain the same inode and size; one is absent after normal drain. Its earlier active/uncertain state
was not captured, so this is not a blanket claim that12149 historical UNKNOWNs were cleared safely.
No missing marker is recreated, replayed or used to grant capture. Full closure remains absent.

Recovery after controller loss: inspect `/root/fc-http-registration-20261204-1800` first, then run
its pinned `transition.py` with `/usr/bin/python3.14 -I`. Completed repeats validate live state only.
A partial drain is waited for, never force-killed. A failed/uncertain start intent is not blindly
replayed. Original prestate, rebound prestate, activation/stop/start intents and completion/readback
are retained. Exact source SHA remainsc17e662e from the isolated native qualification. Source/grant
expiry is18:00UTC; new profile dispatch stops17:59:30 and OWNER relay stops17:59:59. Grants have
exact-line cleanup timers; the HTTP carrier remains fail-closed after expiry, with no silent fallback.

Fresh independent observations15:31–15:35UTC:

- New scheduled operation COMMITTED, exact RU/NL1/NL2 terminal archives verified CLEANED, no owners.
- Floor27506; both leaf/CRL expiry19:20:44UTC. RU and participants have matching accepted directory
  hashes (NL1 expires19:21:19.832UTC; NL2 expires19:21:23.127UTC). Timers are active as before.
- This renewal succeeds THROUGH OWNER after reconnect/source amendment. It does not accept a
  due renewal or connection recovery with OWNER excluded, and does not extend grants past18:00.
- Three independent public TLS-verified `/status/server-load.json` reads return200,0.247–0.266s,
  both NL node entries, sample ages16–34s. This replaces the earlier interrupted load observation.
- NL AWG/TCP/paid-watch retain their previous invocations (AWG since7November); no gateway or
  enforcement restart is part of this repair. NL1 has a recent handshake; NL2 has none within180s
  at that sample. Neither observation establishes the owner's handset identity or two-node acceptance.
- The latest RU paid-reconcile service remains failed with its timer active. It is not silently
  repaired by widening the HTTP carrier; its exact sender semantics and independent readbacks remain
  a separate necessary check before broad operational/closure acceptance.
-744dd616 wire47365044010 is SUCCESS; Linux47365043972 and phase047365043986 are IN_PROGRESS
  at observation. No unrelated native-support75 rerun, release build, signing or production change.

Transfer status remains explicit: no production entrypoint retired; no full closure,27-table capture,
independent capture verify or successor admission. RU is the writer/signer. Normal NL1 API and
APK127/desktop rollout are not accepted; beta126 clients still use RU. Directory and load readbacks
are verified, not the complete user path of both NL. OWNER cannot be switched off. The remaining
external input for this incident is the user's BOTH-NL phone connection/load check; complete
sender/receiver closure and separate NL1 admission remain missing engineering mechanisms.

## Historical custody fixture,14:12UTC

5f094a panel47348999478 passes the corrected collector source/native stage, then has69 setup
errors in the next102-case custody stage (33 pass,0 assertion failures). Artifact15850086492
ZIP SHA256124a8f7cd4fc8fb0f2b394fe846c138c113a5018e1eb3349a3a6c3297c3c19a0 retains the
exact cdc4d037-versus19d906 mismatch. That historical manifest must not be changed merely to
make today's repository source fit. Its fixture now loads the retained predecessor for all three
profiles, and three explicit tests prove that the relocated helper is rejected as HOST_SOURCE_CHANGED.
266 selected collector/custody checks pass with the lockfile-prepared Python image and explicit
UID1000. Preliminary host collection lacked RNS; the image's default console UID also correctly
failed SOURCE_SHAPE on UID1000 checkout files. Neither restriction is bypassed or counted as PASS.
No installed custody collector, capsule baseline, production source, gate or history is changed.
The relocated live OWNER configuration requires a separately explicit future custody binding;
this compatibility correction is not that acceptance or a capture permit.

## Approved source amendment and packaging correction,13:58UTC

After the separate user approval, exactly109.137.209.84 was appended to the pinned forced-command
grants for root NL1/NL2 and the restricted NL1 user. Commands, keys and18:00UTC expiry are unchanged;
old entries are retained. Each host keeps intent, exact preimages and completed readback under
`/root/fc-mesh-source-amendment-20261204-1800`. Atomic replacement preserves file metadata and
`sshd -t` passes, without a daemon restart. No other access or duration is added.
Standard root readback now passes (exit0,11.419s, reconciliation PASS), following the actual changed
source binding; the original NL1 refusal is retained. Forwarding invocation11c63995aceb4f41ab991ed8e6f5efad
is active, Restart=no, with17:59:59UTC stop. Grants expire18:00UTC; no further window is approved.
Fresh13:56UTC observations independently retain the current COMMITTED operation, exact CLEANED
archives/unowned participants, floor27505 and16:38:29UTC expiry, matching directories and unchanged
active gateways. This is OWNER-assisted continuity, not autonomous renewal or reconnect acceptance.

Control-panel47346220847/55d7 fails11 of159 selected tests at CANDIDATE_PIN. The source change was
explicitly admitted operationally but its packaging candidate still pinned the predecessor helper.
Artifact15848470224 is retained (ZIP SHA256
`d18914ec8545ee975df6093815222a308e779bdf03545d8c101da5c3462e7bd3`).
The correction pins collector_binding tocdc4d037ba09cb28155e817348df3be4753c3900d4831846e27da8f8b60a6278,
admits the exact19d906 predecessor only in history, and preserves its full bytes for rollback.
Receipt baseline remains mandatory-v1; the separate candidate label names relocated-probe-v1.
No reader/admission/source guard is loosened.161 workflow-selected tests and72 fresh-process,
network-isolated UID1000 namespace cases pass, including old and canonical probe scopes.
Two preliminary container invocations failed before tests (missing/usr/bin/python3; nonroot image
USER); the explicit root disposable container supplies the expected interpreter alias. These are
not production changes. Corrected panel CI is still required; no release or deployment is implied.
a208 phase047343565581 is SUCCESS. Linux47343565700 passed dependency preparation but was
superseded/cancelled during the full suite, before render/build/extracted gates; it is not PASS.

## 15:27 UTC source change and qualified registration recovery

At14:58:54UTC the OWNER user forwarder exits255, explicitly reporting a timeout to RU. A stale
RU reverse-forward session remains listening. Fresh coordinator/participant readbacks establish
the exact `owner-mesh-20261204-expired-channel-recovery-1` as COMMITTED/CLEANED/unowned all three,
floor27505, leaf/CRL expiry16:38:29UTC. Only the orphan forwarding session is terminated after
PID/start-time/socket-FD/empty-child/source checks, using pidfd SIGTERM; general sshd is untouched.
Fresh relay invocation `4cf35b731425452889980beb0132bff1` retains18:00 expiry/17:59:59 stop/Restart=no.

Both NL report OWNER source94.109.163.8, not the previously approved109.137.209.84. Initial NL1
restricted readback is REFUSED, not a successful retry. The separate subsequent OWNER decision
authorizes this exact new source within the same18:00 window. NL1 load/restricted and NL2 load/
register receive narrowly added source-bound forced grants; previous lines and metadata remain.
Each node retains intent/preimages/completion under `/root/fc-mesh-source-amendment-20261204-1518`.
An18:00 UTC cleanup timer removes only the exact additions; expiry independently denies new auth.
No shell grant, identity change or sshd restart. Root readbacks then pass all six RU/NL phases.

The load collector is restarted once to remount the recreated sockets. Its immediate namespace
assertion fails; independent reconciliation of invocation `611f95ea339e42a382d3a2e931714dec` verifies
the actual mounts without another restart and restores both original timers. An earlier operator
precheck fails before mutation because its string replacement also altered the retained unit text;
the corrected comparison uses the unmodified prestate. Both failures are retained in private evidence.

`scripts/http_registration_ssh.py` is a separate HTTP-only carrier, not a relaxation of the existing
renewal/load adapter. It checks exact root-owned config/dependencies, installed archive/key/pins,
two exact register argv, root-owned sockets and a finite window. New dispatch stops17:59:30UTC;
the stream expires18:00. Selected failures never fall back or replay; unrelated HTTP SSH retains
the original binary/argv, including after expiry. The permanent source/global SSH is not replaced.
Staged package: `/var/lib/fc-profile-control/http-register-20261204-1800-9a2c2893c8db`.
The installed HTTP remains58c5fde9, invocation5386fc64, until the separately reconciled transition.

Qualification:53 selected tests PASS/one explicit native skip in the prepared image. The native
user-systemd test initially fails BEFORE listening because the host interpreter lacks RNS; journal
preserves ModuleNotFoundError. Installing the identity lock into a private test venv yields1 PASS.
The actual installed lifecycle source matches the tested source. The isolated root/PID1 transition
qualifies an admitted late child, controller SIGKILL while draining, replacement controller,
ignored completed response and completed repeat without restart. Operator SHA256:
`c17e662ee358621017c3e9f26d3e16dd2f16c77d4ac681868ecf1e1badb4de89`.
Qualification first finds a missing inactive InvocationID lookup (fixed with an explicit optional
read), then a fixture missing its SSH mount source (supplied only in the isolated fixture). Neither
failure is suppressed or called flaky. The fixture uses synthetic SSH for mount lifecycle only.

Separately, real strict-pinned SSH with the installed registration key reaches BOTH actual gateway
generations69f32dbf, at2.367/1.673s. Empty input is deliberately rejected before paid_engine/DB work.
The initial expected JSONDecodeError assertion was wrong: inspection of the pinned installed
gateway confirms its outer handler emits `Open AWG service unavailable`; the observed original
result is retained. No registration request, peer change or paid operation is replayed.

Production HTTP activation and phone acceptance are still pending at this source checkpoint.
The recovery executor and exact prestate/intent/qualified bytes are retained privately; do not
fabricate closure proofs from this availability transition. At expiry the carrier remains closed
for register, not automatically replaced with an unqualified direct fallback. Rollback requires
graceful draining and removal of only the new service drop-in; it is not proof direct RU→NL works.

## 14:25 UTC corrected incident: profile registration and load are separate

The user retracts the earlier broad recovery observation: only NL2 AWG connects intermittently,
and the app sometimes reports “Не удалось получить список серверов”. Do not treat the13:47
panel recovery or another device's handshake as acceptance of this phone's two-node path.
In the Android explicit AWG flow this generic message can mean profile acquisition failed BEFORE
starting the tunnel. Recent reporting devices identify beta126; none proves a127 installation.

Read-only inspection pins the **installed**, running RU HTTP archive to
`58c5fde9b91a8997a2ebe2c881c43d8032eb82899d1d3c510390dd61efdab627`;
its current invocation is5386fc64e88b4f1c864c4ebd5e3b26d9. Its explicit-gateway handler first
validates identity/catalog/paid policy, then calls SSH `register` with a15s subprocess bound
and5s connect bound, before returning the profile. It does NOT use the restricted-renewal or
load continuity namespace. No source from today's repository was substituted for this inspection.

At14:20:43UTC read-only TCP/banner probes from RU time out to BOTH NL. At14:24:39UTC probes
using the actual registration identity and strict host pins, **with `-N` and no remote command**,
time out connecting to NL1 after5.033s; NL2 authenticates successfully. The bounded auth-only
NL2 connection is then closed. This establishes a failing/intermittent dependency consistent
with the reported profile-fetch failures, not the terminal result of a particular handset request.
HTTP stdout/stderr are null; bounded journal reads returned no data and are not success evidence.
The inspected NL1 ingress allows TCP22, its fail2ban set does not include RU, and NL2 has no
fail2ban unit. These observations do not identify a provider or prove that every network path works.
No AWG, Xray, peer, firewall, paid-watch, sshd or product identity was changed during this incident.

### Load restoration, actual effect and reconciliation

The RU load collector was still mounted to `owner-control-a19aca2a8438-continuity-20261203-2232`
and the expired old sockets. Its public JSON had only RU and an empty `nodes` object, while
both NL's own snapshots were fresh. Following the separately approved source amendment, six
new reads through the18:00 channel pass at UID994/GID982, CPUQuota5%, MemoryMax96MiB and the
UNCHANGED6s deadline (3.999–5.982s). The earlier pre-amendment6s failure is retained, not relabeled.

Only `family-connect-server-load.service` was rebound and restarted once. Its existing drop-in
filename is retained, but its exact package/socket contents point to `recovery-20261204-1800`.
Intent, preimage, replacement hash and restart intent are retained under
`/root/fc-mesh-recovery-20261204-1800/load-rebinding-1425`. Unrelated service properties, resource
limits and protection settings are compared unchanged. An immediate post-restart UID assertion
failed; the failing sample's complete `/proc/status` was not retained, so its specific cause is
not asserted. Independent reconciliation of the SAME new invocation
`00cd0ef8074d48f2b7a16e3beb491e40` confirms UID994/GID982, exact mounted wrapper bytes and
both live socket device/inode bindings. It records completed state without another restart.

Three independent public requests to the existing RU `/status/server-load.json` endpoint return
HTTP200 with normal TLS verification,0.158–0.160s latency, both named NL nodes and sample ages
6–28s. This verifies load delivery, NOT normal NL1 API acceptance, handset AWG traffic or autonomy.
Rollback restores only the retained drop-in atomically, reloads systemd and restarts only this
collector; the old lease is expired and is explicitly NOT a working availability fallback.
The installed route fails closed at the approved18:00 deadline; OWNER forwarding stops17:59:59.

### Proposed bounded registration recovery — NOT authorized/applied

Operation: `owner-profile-registration-continuity-20261204-1800`.
Absolute end: **2026-12-04T18:00:00Z (19:00 Europe/Brussels)**; no extension is proposed.
The new privilege is ONLY one additional NL2 `/root/.ssh/authorized_keys` line for the existing
registration public-key SHA256
`9e48edd6899664f84bb27b1d23910b25eacd0c13c13407ee14003ba31bc17d4a`:
the exact current OWNER source retained in the private preflight, `restrict`,
`expiry-time="20261204180000Z"`, same forced command
`/usr/bin/python3 /opt/apps/family_connect/friends-awg/awg-gateway.py register`.
Keep the original RU-source grant and all unrelated grants byte-for-byte; no sshd restart.
The current NL1 registration grant already has no source restriction; do not broaden or replace it.
The proposed added-line hash is
`15d6af2373d70ee1a43d5608c89558e5b9ae70dbfc3253315aa4c9e4a193f4d5`.
NL2 installed register source is69f32dbfdf0db5f57fb598d58935b5f2b098e53d0c0e2ac24517ad299ced26bf,
root:root0600. Private preflight retains exact original bytes/metadata; no write was issued.

The proposed consumer is ONLY the selected RU HTTP service's exact installed registration argv:
the existing `friends-awg/registration-key`, `friends-awg/known_hosts`, root@185.10.158.212 or
root@185.10.158.196 and terminal `register`, through the existing finite OWNER sockets.
Keep strict target pins and stdin/stdout semantics, one dispatch/no response-loss replay.
Do not silently redirect chat-sync, paid-reconcile, administrative SSH or other consumers.
The service-scoped carrier and graceful receiver transition still require implementation and
qualification; this grant preflight is NOT an executable full recovery or closure receipt.
Before activation, qualify exact argv/source/expiry, no replay, original unrelated command paths,
receiver drain/accepted jobs, controller-loss reconciliation and both downstream readbacks.

Stop new registration dispatch by17:59:30UTC, preserve the existing forwarding stop17:59:59UTC
and grant expiry18:00UTC. Cleanup removes only the exact added line, keeps preimages/intent and
does not undo accepted peer/sequence/state effects. Any unfinished remote effect remains pending
for independent reconciliation, never inferred complete from a killed local SSH process. Inspect
the real receiver/AWG/Xray state, load endpoint and actual handset path separately after recovery.
This registration grant was not covered by the earlier restricted/load source amendment and
requires a separate decision; no such new grant or HTTP redirection has been installed.

Migration status remains: no production entrypoint CLOSE, no full closure, no27-table capture,
no independent capture verify and no successor admission. RU remains writer/signer. Normal NL1
API and client rollout, both-node full user path, OWNER-excluded due renewal and reconnect remain
unaccepted; OWNER cannot yet be switched off. The sender-unit source draft stays uninstalled.
The earlier473ce37c push failed at DNS resolution; a subsequent ordinary push succeeds and the
remote branch is verified at473ce37cab4df045d5a909885d06af967a5eef47. That source still needs its
fresh scoped CI result; this incident documentation is not a replacement for its required gates.

## 13:29 UTC final readback and native CI result

RU freshly identifies `owner-mesh-20261204-expired-channel-recovery-1` as COMMITTED with
the retained NEW_DIRECTORY_NOT_READY cause. An independent targeted read verifies this
exact operation's CLEANED archive on RU/NL1/NL2 and absence of every owner. A generic earlier
listing used dictionary order and therefore showed old scheduled archives, not the current
operation; it was corrected to timestamp order. A subsequent RU journal read timed out and
is retained as a read failure. The final targeted state/archive read does not need journalctl,
does not mutate or retry an operation, and does not substitute the historical scheduled ID.
NL gateway invocations remain unchanged/NRestarts0; floor27505 and16:38:29UTC expiry remain.

TLS source, service, timer and dependency-lock bytes are independently reread from NL1 and
match all four accepted hashes. The currently running maintenance is not permanent normal API
ingress or reload integration. OWNER is still required; stop17:59:59UTC/grants18:00UTC remain
the only approved current window. A future window still requires its own separate decision.

Native-support47339224675 at2262a97f is SUCCESS. Downloaded artifact15845017350 has ZIP SHA256
`2d61c2a2c1feed2440ad9e649e62df5c60d34b8bfee7a795a80aeea6dbf574e6`. The primary native suite
is364 PASS/0 skip; settlement20, production-profile202, root-stage1, OWNER-transition28 and
legacy-application63 also have zero failures/errors/skips. All workflow stages, including its
complete-execution gate, pass. The originalab10 361/1 remains an unexplained historical refusal;
its artifact did not preserve the terminal cause and this diagnostic run did not reproduce it.
It is not declared flaky, overwritten or retroactively accepted. No production support75 change.

Corrected sourcea2089b78ca065865bd821c255ca9854ccd12c7f0 is pushed and remote-verified.
Linux47343565700 and phase047343565581 are running; wire47343565515 is SUCCESS. Native inputs
are unchanged from2262 and that independent workflow is not restarted. This documentation-only
successor does not replace the required source CI gates. No full closure, capture, independent
verify, NL1 admission, normal API rollout or OWNER-free due/reconnect acceptance is claimed.

## Addressed new CI fixture failure

a959 phase047337993119 completes failover successfully but fails the root context in
`test_legacy_metadata_transition_preserves_original_and_paid_watch_access`. Artifact
15844855807 ZIP SHA256 `61dc784cfcc563b440ab193911d6a8ac9832a6154f32d08b89d9a5a4abaab2da`
retains the exact reason: UID1000 cannot execute the runner-private
`/home/runner/work/_temp/fc-python313-env/bin/python`. The directory-write assertion
was not reached. Standard, snapshot314 and native314 contexts return0; this is not
an overall phase0 PASS or a native-support workflow result.

The test now forks from its existing interpreter, clears supplementary groups, sets
all real/effective/saved UID/GID values to1000, verifies them with getresuid/getresgid,
and only then attempts the parent-directory creation through the inherited descriptor.
UID transition failure is a different exit and cannot pass as a permission refusal.
Production code/read/post-CLOSE guards do not change.118 focused static/HTTP/capture
checks pass with a deliberately root-private Python path. The first local fork test
found the fixture's patched geteuid function; its failure remains, and the final check
uses the real getresuid/getresgid system calls instead. No skipped assertion or relaxed
permission is used. A new scoped Linux/phase0 job is required for this corrected test;
do not rerun the independent native2262 job whose inputs are unchanged.

### Required gates and scoped reuse

| Gate | Current evidence / limit |
| --- | --- |
| Legacy static metadata | a959 runtime,118 focused checks and actual-byte/native1247 SIGKILL/replacement/repeat; no production installation |
| Receiver/PAM/mailbox/jobs | Relevant runtime files are byte-unchanged fromab10; reuse component scope, never infer full CLOSED |
| HTTP composition | HTTP source is unchanged; static dependency changed and was requalified in1247; no whole-cohort claim |
| Full closure and admission | Missing executable sender/alternate-path/downstream composition and separate admission; production remains blocked |
| Capture/independent verify | Existing continue/reconcile unchanged; no production capture or verify has run |
| TLS lifecycle | Source/unit/timer repository hashes match accepted3cfe/05db/82a; fresh installed source and timer readback, not normal API/reload acceptance |
| Android127/native client | a56 client/native/provisioning/identity paths have no diff; signed APK hash matches; retain accepted result, no rebuild/sign/rollout |
| Linux | Dependency step succeeds on new runners; original cancelled run and later superseded run remain distinct; corrected full-suite/render/build/extracted gates pending |
| Native support | Originalab10 361/1 retained;2262 diagnostic-only job running, no support75 deployment |
| Real autonomy | No OWNER-excluded due renewal or post-break control recovery; OWNER must remain available within the approved window |

## 13:14 UTC closure blockers and current operation

Fresh13:04–13:05 independent observations retain the same new operation, all three CLEANED
archives verified, no owners, floor27505, leaf/CRL16:38:29UTC and matching directories.
NL1/NL2 gateway invocations remain `8cd96dc404a84c15a178b1200c7bd652` /
`33ce436384a74456936ef11ce065d8e0`, NRestarts0. OWNER window1800 remains active under
invocation `9b2e888e973d472bb80d4ef46c05e5ee`, Restart=no; no extension is installed.

The additional unchanged-profile load diagnostic retains NL1 success5.936s followed by
NL2's6s timeout (7.602s including kill/reap), UID994/GID982, CPU5%,96MiB. Captured stderr
is BrokenPipe in the stream after the caller times out; this is a consequence, **not an
established transport root cause**. No production load migration, timeout/quota increase,
new grants or successful-load claim follows. Its old expired consumer binding remains a
specific outstanding continuity defect. Root renewal/directory bindings are the new ones.

[Fresh installed sender observation](2026-12-04-mesh-installed-sender-observation.json)
records hashes/metadata only; raw installed source/configuration stays private. It finds nine
additional FC archive launch paths outside the static-six cohort: seven historical HTTP
archives in friends-access plus private-paid-transport-v2/friends-http.pyz and paid-operator.pyz.
The latter two have root:root0664 and1000:1000:0664 respectively. No generic reader exception,
untracked permission repair or production closure is applied to them. Bounded installed
inventory is not an exhaustive audit of root commands and not proof these paths are retired.

Actual chat74234eb8 imports the installed app, notably chat_sync f65d3efb and chat23660396,
not today's repository. Its snapshot commits the sequence before SSH; support fcb13432 may
publish after a successful chat ACK. Paidff4601aa main invokes transport_reconcile5ab44907,
which catches each node error and continues the remaining node loop. Its12s per-command
timeout is not a whole-invocation settlement. Fresh census even observes the live chat parent
and SSH child in the same service cgroup; a previous PID0 snapshot is not a current stop permit.
Neither publication nor local committed changes can be rolled back/replayed on missing ACK.

**No production launch path has been closed.** Missing mechanisms are the complete installed
sender/alternate-launch lifetime executor, its composition with receiver/PAM/mailbox/PID1 jobs
and independent engines, and separate admission after capture/verify/live fences. Thus no full
CLOSED proofs,27-table capture, independent delivered verification or successor admission exist.
RU remains writer/signer. This checkpoint does not replace the requested full composition with
a successful partial receipt. Paid-watch, active gateways, shared sshd and administrative/control
access are not retired. The [exact client handoff](2026-12-04-mesh-client-handoff.md) also records
the unstaged normal API/ingress/reload dependencies, unchanged signed127 and missing device/
accepted desktop installer. Production issuance follows legal admission, not a circular pre-gate.

Source2262a97f was pushed and remote-verified. New native-support47339224675 is running with
the diagnostic assertion. New Linux47339224720 supersedes a959's47337993188 under the existing
`control-preview-${github.ref}` cancel-in-progress policy: the latter's dependencies passed,
but it was cancelled in the full suite, before render/build/extracted-runtime. That cancellation
is not another dependency outage and not an overall PASS. Wire47339224741 is SUCCESS; no
manual duplicate run or production support75 change. Historical ab10 native361/1 remains a
separate unresolved fact even if a later run passes. Final mandatory gates remain open.

Task scratch occupies about5.1MiB on mounted LinuxData; ephemeral test containers are removed.
Retain the original failures, private source/metadata snapshots and native traffic receipts for
the named unfinished closure task. No VM, SDK, signing copy or large build tree was created;
no shared Docker service/network was repaired or pruned. Main and separate HA/support/custody/
onboarding results remain untouched.

## 13:00 UTC traffic and scoped CI follow-up

Reused the accepted native binaries (NL1 `47996b050529269c9007354adf05c28eb83368727f40006c2149d12b94308e5c`,
NL2 `e113e7e9266419ab4a845a19a5538b4d59a6eed599ad68d071afe65f251afe05`) and unchanged existing
identity. Fresh sequential probes at12:48/12:49 UTC pass authenticated family, HTTPS4/4,
DNS3/3, expected egress and mux; both native processes are reaped. HTTP readiness and
native import return200. No SSH user-traffic forwarding is used. Receipts stay private
in the current LinuxData task directory. This does not accept normal NL1 API, upgrade a
physical device or prove OWNER-free operation. Host import failures before execution
remain recorded; the reused dependency container supplied the missing imports.

Original native-support47244815440 artifact contains XML/log/receipt/collector-sandbox,
but no original terminal-failure reason. It records361 PASS/1 FAIL before SIGKILL at
`accepted()`: expected HANDOFF_OPEN_CAPTURE_DENIED, got MANUAL_RECONCILIATION_REQUIRED.
The diagnostic-only test assertion now includes the terminal-failure, participant drain
error and handoff recovery intent on that exact refusal. Two focused cases pass,
including an absent terminal document with the original drain error retained. Runtime
guards, timeout and production support-only75 are unchanged. This is diagnostic readiness,
not resolution of the original failure; a new isolated native result is still required.
The first local collection lacked LXMF; the successful2-test run used the existing image
with the hash-locked messenger dependency in an ephemeral directory. No shared Docker
network or service was changed when the default bridge was found absent.

Original Linux47244815414 reached the60-minute limit during Local HTTP contract proxy
dependency preparation and was CANCELLED before the suite/render/build/extracted checks.
The exact stalled download is not established by the available log excerpt. New scoped
candidatea959b31d Linux47337993188 passes that dependency step and reaches the full suite,
confirming this obstacle is absent on the new runner, not establishing the old root cause
or an overall PASS. Wire47337992997 is SUCCESS; phase047337993119 is pending. These are
source CI runs, not deployment. Accepted historical phase0/wire/runtime inputs retain only
their original scope; no independent workflow was manually rerun without changed inputs.

## Scope and fresh prestate

Selected work resumes checkpoint `7f2e733d` on the existing
`feature/device-technical-metadata-20261115` worktree. Its successor `26dbf5cf`
contains the separately authorized storage relocation; `main` is not changed.
No HA-03, full HA-02, support-only75, release signing or new client build is included.

Independent strict-SSH observations at 12:30:44 UTC / 13:30:44 Brussels find:

- Coordinator still `scheduled-1796349172-8eb005b411f46d2e`, COMMITTED. All three
  corresponding terminal archives verify CLEANED; all three owners are absent.
- Floor 27504; leaf/CRL expired at 05:53:33 UTC. NL1/NL2 bootstrap units are failed,
  PID0, exit1, last exit about05:56 UTC. Their directories are expired too.
- OWNER reconnect invocation `d1ddc194056b4d65af6ecb0470f7559b` ended at04:29:59 UTC,
  Result=timeout, Restart=no. Renewal/directory/load still bind the expired2232 route.
- Independent paid-watch services remain active. No old operation is replayed.

The user separately approved the new recovery/continuity window ending
**2026-12-04 18:00:00 UTC / 19:00:00 Europe/Brussels**. The old08:30 proposal is
not used as permission. New operation: `owner-mesh-20261204-expired-channel-recovery-1`.
The new forwarding uses `nl1-recovery-20261204-1800.sock` and
`nl2-recovery-20261204-1800.sock` under `/run/fc-mesh-owner-control-20261202`, mapped
to the existing NL1/NL2 SSH endpoints. OWNER stop is17:59:59 UTC, Restart=no;
restricted grant/adapter expiry is18:00 UTC, without automatic continuation.

The first grant attempt refused the changed OWNER source address before any grant
write. That refusal and unchanged grant hashes are retained privately. New grants
retain the same keys/forced commands and pin only the independently observed new
OWNER source, not a widened subnet. Old lines and unrelated grants are preserved.
Root maintenance sandbox qualification passes. The distinct load sandbox reports
NL1 success5.498s followed by NL2 exceeding its existing6s bound; that result is
preserved, not accepted or explained away. Root renewal/directory bindings alone
were switched initially; load remained on its old binding pending diagnosis.

The new recovery first returned runtime75 / wrapper1, RECOVERY_REQUIRED,
commit_decided=true, `NEW_DIRECTORY_NOT_READY`; protected product rows were unchanged.
This refusal is retained. The accepted forward procedure verifies the current
coordinator/node readbacks under locks and starts each already-committed current
gateway exactly once. The same operation then completes COMMITTED, retaining
`first_cause=NEW_DIRECTORY_NOT_READY`. Independent three-node checks verify CLEANED,
no owners, floor27505, leaf/CRL through **16:38:29 UTC**, valid directories and unchanged
authority. Temporary publisher configs are retired and original timer policies restored.
This is RU recovery through OWNER, **not NL1 transfer or autonomous renewal**.

## Explicit legacy static transition

Fresh read-only RU bytes confirm all six static source pins. In particular:

- `private-paid-transport-v2/paid-reconcile.pyz`: `ff4601aa3bb0990b4f8566aadde1fd6b12120bffbd912b4b901e2d77a114d6aa`,
  UID/GID1000:1000,0664; its immediate parent is root:root0700.
- `friends-access/chat-sync.py`: `74234eb8ef84e6d0a140a1da4f20f968c50f863ac815680b874e3799b65ad294`.
- `/opt/apps/family_connect` itself is1000:1000,0775: protecting only the final
  file would still allow directory-entry replacement by the ancestor owner/group.

`mesh_static_close` v2 separates `before` and `after` metadata. The only writable
legacy input exception is the exact paid archive/path/hash/1000:1000:0664 tuple.
It uses a bounded no-follow descriptor read, checks inode/size/mtime/ctime/link count
and hashes the bytes; shared HTTP `read()` is **unchanged**. The CLOSED archive is
root:root0600 and continues to require the strict reader. Other file metadata may
not be changed by this exception.

The v2 plan inventories every parent inode/device and metadata. Its only parent
transition is the exact application root1000:1000:0775 → root:1000:0755, with a durable
intent before nonrecursive fchown/fchmod. Original metadata remains in the pinned
plan, originals remain in the private operation directory, and controller recovery
recognizes the intermediate ownership change before chmod. Final/repeat observations
require protected parents and CLOSED files; they never recreate a lost fence.
All existing traversal bits remain; confirmed root service readers retain access.
Paid-watch is outside the static cohort and is not modified or stopped.

This parent transition is **not deployed**. It is an explicit part of the future
closure plan, not an unrecorded preparatory chown/chmod. Restoring legacy dispatch
after successor admission is prohibited; original bytes/metadata provide custody
and readback, not unconditional rollback authorization.

## Qualification and preserved failures

- 118 root tests pass: static/HTTP/whole-state contracts, exact1000:1000:0664 input,
  parent replacement/write refusal, permanent metadata guards, actual SIGKILL after
  parent chown and archive replacement, replacement controller and completed repeat.
  Log SHA256 `5db4187253fda30c6342358b81413dc1125e2ecd7c8634b0b21406d2d4916a2f`.
- Isolated NL1 PID1/mount-namespace fixture1247 uses all six **actual installed bytes
  and production metadata**, mounting a private complete application root rather than
  changing the live parent. It kills the controller after parent ownership change and
  after paid archive replacement, then resumes with a new controller. HTTP retirement,
  all six denied manual dispatches, readonly completed repeat and seven unchanged
  historical pending markers pass. Actual gateway/mailbox/paid-watch invocations are
  unchanged; temporary units/drop-ins are removed. Private result SHA256
  `19540598fb46fae5e0cbe4bbf8c84c72daa818f17b43976621770bae4c1875c3`.
- Original unit-test FD-shadowing failure is retained, fixed by keeping the controller
  lock descriptor distinct from the temporary-file descriptor. Fixture1245 incorrectly
  overwrote its service-baseline variable with file metadata; its failed cleanup assertion
  is retained (`7c8fd63bf5eb1980f9f1efb4cf7eab4330ef80b9fcd9976027b8b5ed89acc50c`).
  Corrected1246/1247 compare the real preserved service baselines.

The result remains `STATIC_ADMISSION_CLOSED`, **not CLOSED**. No production entrypoint
has been closed. The full actual sender invocation/alternate-path and downstream
composition is unfinished; capture27 tables, independent delivered verify and separate
NL1 admission have **not** run. RU remains the writer/signer. Normal NL1 API acceptance,
126/desktop transition, sustained load, OWNER-excluded due renewal and control reconnect
remain open. `adb devices -l` reports no device; signed127 is not an installed rollout.
Next due opens15:08:29 UTC, within the newly authorized OWNER window; a poll/NOOP is
not renewal acceptance. OWNER cannot yet be powered off.

Production rollback/recovery: retain the new current operation/material and use its
ordinary reconciliation on response loss; do not replay the old scheduled/manual IDs
or restore expired profiles/grants. Stop/remove only this window's forwarding and
exact new grant/drop-in bindings, preserving unrelated services, keys and evidence.
No production writer rollback is authorized after the first accepted NL1 write.
Raw state, originals and failure evidence stay private on LinuxData; no signing key,
profile, database, backup or source capsule is committed.
# Panel / AWG follow-up, 4 December13:40UTC

User still observes MESH service failures in the local panel, then reports phone AWG failure
while MESH connects. Fresh13:35/13:39UTC gateway readbacks preserve both recovery invocations,
active/running, NRestarts0. The panel database instead retains12:09UTC failed snapshots.
The inventory timer fails before collection with CAPTURE_UNAVAILABLE; direct diagnostic gives
GATE_PATH. Storage relocation replaced the old family-connect ancestor with a symlink and
changed all four pinned objects in each user collector gate. Do not refresh projections manually
or weaken no-symlink/inode checks. Prepare canonical root bindings with original source hashes,
retained gates/markers and explicit relocation evidence, then run ordinary collection/import.

The relocated probe runtime must remain a recognized mandatory installed scope. The narrow
source change registers its physical LinuxData path and retains the old path as mandatory;
missing binding, symlink gate, changed pins and role guards still refuse.89 focused binding/
collector tests pass. Installation and actual panel readback are pending at this source checkpoint.

Separately, OWNER reverse forwarding failed13:20:08UTC with server timeout (not a scheduled end).
The same18:00 approved window is reused by reconnect1340, with no grants added/extended and
stop17:59:59UTC. Its initial root readback exits0 but contains NL1 Permission denied, hence the
asserted reconciliation PASS is correctly refused. Fresh SSH source changed to109.137.209.84,
whereas the new-window grants bind94.109.154.202. The prior successful13:29 narrative did not
establish a fresh live OWNER channel. Both original maintenance timers are restored with this
refusal retained; no renewal is replayed. A changed grant requires an explicit bounded decision.

Both AWG units remain active with their original November invocations. NL1 has three recent
handshakes; NL2 has none in the five-minute observation. This is not proof of the phone's path.
No AWG restart, peer reissue, payment/deny bypass or firewall alteration is performed.

## Panel recovery and phone observation,13:47UTC

User confirms AWG connects and the panel is alive. Source55d7ad446f39c206cd34c321ea1f08c2686358a1
is pushed/remote-verified.89 focused tests plus15 native UID1000 cases in network-isolated
containers pass: all three installed scopes, normal admission, missing binding, replaced pins,
closed admission and changed source. No live gates are used by the fixture.

The operational correction pauses only the two user collection timers, waits for their cycles,
takes both gates' exclusive admission/operation locks, and retains every815 inventory/101 probe
marker unchanged. Three root-owned0644 binding files now explicitly pin canonical LinuxData
gate paths/current inodes; the probe source alone is upgraded to the recognized canonical scope.
Its source hash and application path are updated explicitly. Other installed source hashes,
main checkout, panel images, data, and historical uncertainty remain unchanged. Intent/preimages/
after-hashes and completed receipt remain private under mesh-resume-20261204-1240/panel-bindings-1348.
Rollback requires fresh cycle/lock holds and the exact preimages; restoring old bindings alone
would deliberately fail closed against the moved storage, not make the old path valid again.

Original timers are restored. Ordinary13:44:46–13:44:58 collection imports RU/NL1/NL2 and technical
metadata; independent TCP observations also import all three. The next automatic cycle succeeds.
Actual panel production projection at13:47 reads13:46:03/06 snapshots with AWG and MESH active
on both NL. No hand-authored healthy snapshots or bypass of admission/import were used.

The latest reporting device had READY/TRANSPORT on Wi-Fi at13:39, with its peer registered and
allowed on both nodes, but no recent handshake. It obtains NL1 handshake13:46:04 and grows both
counters in the following minute. This does not identify why the previous attempt failed or prove
the NL2 phone path. The bounded header-only observer returns137 on NL1 after its kill deadline
and124 on NL2; preserve those outcomes, not a clean packet-capture PASS. No AWG mutation occurs.

An explicit source-grant amendment was requested for109.137.209.84, same forced-command keys
and participants (root NL1/NL2, restricted-user NL1), same18:00UTC end and17:59:59 forwarding stop.
No new grants or extension are installed without that decision. Reconnect alone is not root
qualification: NL1 refuses the changed source address. Full migration gates remain open.
