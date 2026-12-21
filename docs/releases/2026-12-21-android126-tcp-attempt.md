# One coordinated Android126 NL1/TCP attempt — 21 December 2026

## Scope and preflight

The owner selects one TCP attempt after the confirmed Russian beta126 AWG attempt
failed to provide connectivity. The RU renewal rollback did not remove that AWG
symptom. Phone identity and the attempt-time screen description are already confirmed;
neither is requested again. No AWG retry, APK/build, service restart, further rollback,
relay/R2, configuration/profile/identity/permission change is authorized or performed.
The single attempt is complete with user-reported VPN/site failure, not TCP acceptance
or incident resolution. Exact phone transmission and the failure boundary remain unproven.

One fresh RU read-only database transaction compares the already captured device,
AWG key and separate TCP identity to the live registration and Support ID mapping;
no alternate peer is substituted. Device is unrevoked. Current explicit-node schema3
selection sequence1 resolves NL1 to **185.10.158.212:443**, with the selected catalog's
bytes matching its database SHA256. Readback follows the current issuance catalog,
not an old AWG endpoint, a guessed default port, or a new profile issuance RPC.

On NL1, actual family-connect-friends-tcp.service ExecStart is
/opt/apps/family_connect/friends-tcp/xray run -config
/opt/apps/family_connect/friends-tcp/server.json. Runtime PID886663 owns the443
listener, active/NRestarts0, unchanged invocation. The friends VLESS inbound listens
on0.0.0.0:443. Its configured account and one bounded HandlerService inbounduser read
both match the confirmed TCP identity and device email. Paid-watch says
registered/applied/allowed, reason noncohort, revisions0. Registration/admission is
explicitly **not** evidence that the phone authenticated a new session.

## Attribution and authentication limits disclosed before testing

Effective Xray logging is loglevel none with StandardOutput=null and StandardError=null.
The preceding bounded journal read contains no entries. API exposes HandlerService only;
there is no StatsService, configured stats or per-user traffic counters. These settings
are not changed to improve diagnostics. A statsquery help probe exits2 with usage;
no reset or counter mutation is issued.

Available passive evidence is the address/port TCP stream metadata and kernel socket
state/counters. No stock record currently links a new remote tuple to this phone's
authenticated identity. Thus timing-correlated streams remain candidates, not proven
phone traffic; the old AWG endpoint and MESH egress are not used for attribution.
TCP payload lengths include TLS/transport handshakes and cannot by themselves establish
authenticated VLESS traffic, DNS success or a working VPN. If target authentication
remains unobservable, report UNPROVEN rather than interpreting it as denial or success.
The limitation was explicitly communicated before the owner was invited to connect.

## Bounded observation and coordination

Private observer unit fc-tcp-observation-20261221t1727z.service is diagnostic-only;
it does not replace or restart production. MainPID2817659, tcpdump2817670, ready receipt
**17:33:30.337UTC**, planned capture end **17:43:29.787UTC /20:43:29 Vladikavkaz**.
Preflight TCP server.json/xray hashes were rechecked before starting the observer.

- tcpdump on actual route interface eth0: numeric timestamps, TCP flags/sequence/ACK
  metadata and lengths; non-promiscuous, snaplen96,
  cap100000 packets, no pcap, hex output or payload file.
- Before/window/after snapshots every approximately5s: matching source-port TCP
  sockets and kernel counters, target admission state and identity consistency.
  Socket snapshots may miss short-lived flows; packet metadata is retained separately.
- Internal600s deadline stops tcpdump and saves after-state, selected production file
  hashes/unit properties and a bounded existing journal read. RuntimeMaxSec620,
  TimeoutStopSec6, KillMode=control-group, Restart=no bound cleanup independently.
- “TCP-наблюдение готово” was sent after actual capture/ready confirmation. Owner asked
  to retain the same physical network and beta126, choose NL1/TCP, connect once for
  at most90s, try sites, disconnect, and report start/result/UI. No simultaneous AWG.

The initial capture filter also included server-originated HTTPS to other hosts'443.
At17:36:52UTC a second diagnostic-only capture, unit
fc-tcp-port443-exact-20261221t1727z.service, was confirmed listening with an exact
local address/port filter before stopping the original tcpdump. It retains only packets
whose source or destination is185.10.158.212:443 and shares the original deadline.
The original metadata was filtered to this exact tuple remotely and in the local
partial archive; unrelated records were discarded, with transformation receipts/hashes
retained privately. Overlap is deduplicated. Initial capture statistics describe the
original broader filter, not solely inbound-listener traffic. Socket sampling continued.

Start notification was observed **17:35:17.701UTC**, not an exact phone-tap timestamp.
Owner reports: tunnel on, spinner never becomes green, “no connection to VPN”, and
**nothing opened**. These are results of the same attempt, not a second TCP/AWG attempt.
No independent DNS trace, exact disconnect timestamp or phone send trace is available.
At17:39:42UTC SIGINT was requested for only the two diagnostic observation units after
the outcome was received; production services were not signalled.

The latest technical source event read during the attempt was17:34:02.039UTC, before
the start notification: AWG preference, DISCONNECTED, attempt NONE. The retained
support event is16:54:21UTC. New read times do not turn these into TCP-attempt evidence
or contradict the confirmed attempt-time screen report. Neither a timing-correlated
stream nor payload lengths prove phone ownership, VLESS authorization or VPN data.
Unconfirmed phone emission cannot establish operator packet loss.

## Final evidence and cleanup

Final archive contains76 before/window/after samples from17:33:29.787 to
17:39:43.670UTC. Identity matches and registered/applied/allowed hold throughout;
socket reads have zero errors. Exact-listener metadata after deduplication contains
1899 incoming and4522 outgoing packets, no retained out-of-filter tuples. Across
the whole listener,337 remote tuples have SYN/SYN-ACK/matching-ACK evidence and82
have bidirectional payload lengths. These are aggregate tuple observations, not
counts of this phone's sessions or authenticated VPN application data. Socket reuse
and unrelated clients preclude treating tuple counts as unique authenticated sessions.
The exact-filter capture ends with936 captured,948 received by filter, zero kernel
drops; the earlier broader capture also reports zero kernel drops. These counters
are capture diagnostics, not proof of complete packet delivery or phone transmission.

| Requested observation | Result for this device |
| --- | --- |
| TCP initiation | UNPROVEN: SYNs reach the listener, but no observed tuple is linked to the phone. |
| TCP establishment | UNPROVEN for the phone; aggregate three-way exchanges exist on the listener. |
| Device authorization | Registration/admission confirmed; session authentication unobservable with current logging. |
| Data exchange | Aggregate bidirectional TCP payload exists; authenticated phone VPN data remains UNPROVEN. |
| Phone DNS/sites | User reports nothing opened and no VPN health; DNS failure specifically is not independently established. |

The final authenticated technical snapshot has source time17:38:20.274UTC:
beta126/version126, Wi-Fi, preference TCP, DISCONNECTED, attempt NONE, transport NONE.
This is a later disconnected snapshot, not an attempt-time transmission trace.
Retained CANCELLED timestamp16:46:36.205UTC is old and not a new TCP failure event.
The saved device mapping/identity/revocation fields are unchanged. Exact tap/stop
times remain unknown; no simultaneous contradiction with the owner's screen is claimed.

Observer final receipt17:39:43.707UTC confirms signal-requested end and after-state.
Independent readback **17:43:49UTC** confirms both diagnostic units inactive/dead and
collected, original observer/capture and exact-capture main PIDs absent, exact-capture
cgroup absent. Both production units remain active with identical PIDs, invocation IDs,
NRestarts0 and success statuses; server.json/xray hashes match preflight. Existing
bounded Xray journal remains empty. No production service restart or policy change.

## Separate current material/issuance readback

Read-only reads at17:31–17:32UTC use RU's current issuer/CRL files and NL1's canonical
profile locator. NL2's actual service --family-config resolves to
/etc/fc-canonical-mesh2/profile.json; it is not assumed to share NL1's file layout.
Initial nonexistent-path probes and an8s RU journal timeout are retained privately.
The journal scan was not repeated; durable current receipts and installed public
material dates establish the following, without replay or forced issuance:

- Both NL gateway leaves: notBefore **21 December16:37:49UTC**, notAfter
  **21 December20:37:49UTC**. Current CRL on RU/NL1/NL2 has the same lastUpdate/nextUpdate,
  number27643. The earlier17:53:14UTC expiry is historical, not the current value.
- Both authority envelopes currently expire **16 January2027 22:36:48UTC**.
- Latest durable operation scheduled-1797871027-cb980b58f08b545d is COMMITTED,
  commit_decided=true, first_cause=null. Latest completed records are CLEANED on
  RU16:38:26UTC, NL1 16:38:29UTC and NL2 16:38:31UTC; receipt16:38:31UTC.
  This issuance is **after** the15:21UTC rollback, not merely a later NOOP evaluation.
- Latest RU renewal invocation observed17:22:07–17:22:18UTC exits0; directory-sync
  17:31:47–17:31:52UTC exits0. Both timers are active/waiting. Effective renewal
  command uses the serialization wrapper with the retained renewal runtime path;
  this task does not repeat the prior full runtime/import qualification.

## Evidence and acceptance limits

Private local evidence: ignored state-client-build/tcp-attempt-20261221T1727Z/.
Remote observer: /root/fc-tcp-observation-20261221T1727Z/ on NL1. Prestate, binding,
exact private target, issuance readbacks and startup receipt are retained locally;
customer identifiers/profiles/account credentials and raw flow records stay out of Git.

SHA256 receipts (private contents are not committed):

- final.private.tar: `5ec696c282056e87924649589975f046200585cabd5055e71b8cae5c9713b22b`.
- cleanup.private.json: `ffad67231c69978423d669a8a6d0714c149795c5faf76592c935aed96950436c`.
- support-after.private.json: `28435bf2e4ddddf161ca3883d9b6cf19307443a6cbdcea997cdb413fbef9c0dd`.
- observer-stop.private.json: `b5654cd6797e1a29a4d911d91aab7bf90da75fd5a2e1fcba492f67efad600e7e`.

The phone attempt and site outcome are reported; target flow attribution, session
authorization, independent DNS result and the exact failure boundary remain unproven.
No automatic repeat is authorized to fill these gaps.
No app version or public artifact changes; no new rollback path is introduced.
