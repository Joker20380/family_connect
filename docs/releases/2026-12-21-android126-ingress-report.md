# Android126 incident: passive technical-report ingress observation

## Selected scope

The owner authorizes inspection of the existing HTTPS metadata path, followed by one
bounded passive observation of a normal report from the already confirmed phone.
No new AWG/TCP connection, APK, production/configuration/API change, restart, identity
change or permission change. No proof/nonce replay or handler invocation by the observer.
This is a narrower server-side alternative to the earlier manual-IP/router prerequisite;
those prerequisites are not assumed necessary without checking this existing path.

## Live path, not repository-only evidence

Readbacks identify the running `family-connect-product-https` container: host networking,
master PID794445, worker PID884230, nginx invoked with `-c /etc/fc/nginx.conf`.
The configuration directory is a read-only mount from the production host. `nginx -T`
in that same container with the actual configuration argument succeeds and reports a
single configuration file. Its mtime predates the current worker generation; live hash
is retained and rechecked before starting observation. No reload is performed.

The exact metadata location in the TLS8443 server proxies to the loopback18086 listener.
It sets `X-FC-Ingress-Peer $remote_addr`, clears forwarded-address headers and has no
real-IP/proxy-protocol rewriting directive in the inspected configuration. Thus this
header is generated from nginx's connection peer, not selected from a client-supplied
header. Metadata access logging is off and error logging points to `/dev/null`.
The static dump is a reparse of the actual mounted file, not a memory dump of nginx;
process arguments, file age/hash and worker generation provide the configuration lineage.

The upstream listener belongs to HTTP PID1315683, invocation
eac4b27037d64c928883c73ae5a1a31d. Its actual command loads the activation `friends-http.pyz`.
Ingress and HTTP process share the host network namespace. The installed archive's
entry point, handler, access verifier and metadata store are inspected without executing
them. The live handler completes the authenticated proof for the exact report digest,
stores device/epoch/sequence/digest/enabled/received, and returns report_id/received_at.
This installed implementation is not assumed byte-identical to current repository code.

## Passive observer and privacy boundary

The diagnostic observer sees only the loopback TCP18086 exchange. tcpdump writes pcap
to a pipe consumed in memory, never to a capture file. Complete requests are bounded
to the existing metadata size limit. Nonmatching paths/devices are discarded in memory;
no HTTP bodies, proofs, signatures, cookies, profiles or other users' records are saved.
Core dumps and observer stdout/stderr are disabled. The observer never sends an HTTP
request, calls an application handler or reuses authentication material.

Acceptance requires all of:

1. A captured TCP generation beginning with SYN/SYN-ACK; request and response belong
   to this same connection, not a timing-only join. Gaps/conflicting overlaps, unsupported
   framing, duplicate headers, truncation and incomplete exchanges fail closed.
2. The exact metadata POST path and proof identity matching the confirmed device,
   reread from the registration/support mapping in query-only mode. No alternative peer.
3. A new report epoch/sequence, exact report-id derivation and digest of the original
   report string; fresh report session state DISCONNECTED/attempt NONE/transport NONE.
4. A complete HTTP200 response with the same report_id and enabled receipt, followed
   by a read-only accepted-record lookup for this exact device matching epoch, sequence,
   digest, enabled and received time. This uses the existing handler's acceptance rather
   than trying to authenticate or replay the proof independently.

Saved address is labelled **source of this HTTPS request**. Reported disconnected state
is not proof of all underlay routing. Nonpublic/known gateway sources are flagged rather
than substituted for the original network; MESH egress must not become a phone-source
claim. Shared NAT, other VPNs/proxies, RU-versus-NL paths and historical address changes
remain limitations. Nothing identifies the earlier AWG/TCP attempts retrospectively.

## Isolated qualification and bounded window

Before asking for phone activity,20 isolated synthetic TCP/HTTP exchange tests with a
temporary SQLite accepted-record fixture pass locally and on the server. They cover
correct/segmented exchange, foreign identity, incomplete request/response, wrong response
ID, wrong DB digest, response on another connection, unrelated path, duplicate ingress
header, unsupported framing, TCP gap/retransmission, missing/wrong handshake,429,
unarmed/old/connected/stale report and packet truncation. No production API is exercised.

Diagnostic unit `fc-ingress-observation-20261221.service` starts once, with observer
PID1427197 and capture PID1427198. Internal deadline285s, RuntimeMaxSec295,
TimeoutStopSec3, KillMode=control-group, Restart=no bound the window to less than5min.
Ready notice is sent only after capture readiness; a separate arming timestamp excludes
earlier requests. One matching accepted report ends observation early. Final collection
independently checks both PIDs, cgroup and unit state, plus production preservation.

## Normal client trigger

Published beta126 source ba3e93703d407c945350c1187e3738d25a3c9eab matches the inspected
TechnicalMetadataUpload/Schedule/FriendsActivity files. Activity creation, connection
state changes and default-network callbacks call the upload scheduler. Successful clean
uploads schedule the next background flush in6h, not every minute; the60s interval is a
minimum for event-driven uploads, with failure backoff up to30min. Merely leaving an
already-open, unchanged application visible does not guarantee a new report in5min.
If no exchange occurs, the source-level trigger limitation must not be presented as a
proven phone-side failure without additional device evidence. Consent is not toggled
and no forced VPN connection or replay is used to manufacture a report.

## Result

Window **18:32:40.346–18:37:25.397UTC**, armed after the ready notice at18:32:52.732UTC.
It ends normally after285.05s, without extension or a second window. Capture exits0:
770 packets captured/processed,1540 received by the loopback filter, zero kernel drops.
These are whole-upstream capture counters, not device/report counts or delivery proof.
No target HTTP status or fully correlated accepted target report is emitted; error=null.
No address is obtained, and none is inferred from unrelated exchanges or time alone.

Independent metadata readback is exactly equal to prestate: last accepted record remains
**18:13:39UTC**, with unchanged epoch/sequence/digest/enabled/received. Thus no new accepted
target metadata record is demonstrated in the window. This does not prove that the phone
never attempted transmission, nor identify whether an upstream/challenge/client failure
occurred. The verified normal trigger/scheduling limitation is described above; actual
execution of that trigger on the phone is not confirmed. Keeping an already-created screen
open is not equivalent to a new Activity.onCreate event.

Independent cleanup at**18:37:27UTC** confirms observer1427197 and capture1427198 absent,
their unit inactive/dead/collected and cgroup absent. Nginx file hash and master/worker
generation match prestate; HTTP unit PID/invocation/ExecStart/status/NRestarts are unchanged.
No production changes, consent changes, app/service restarts or application RPC replay.
Final installed-archive and observer-script hashes match prestate/qualification. The
remote diagnostic directory contains only the seven expected code/target/receipt/test
files and no raw capture. Private final receipt SHA256:
`8b458b9a4ecd303a9f803d8aadb49a307173c196b1ebe2705c5edd7b1172548a`.

Completed: live ingress/handler/namespace check, isolated correlation/privacy checks,
one bounded window, independent accepted-record readback and verified cleanup. Pending:
one fresh accepted report produced by a normal client trigger in a separately coordinated
window. This is not a request to connect VPN now or automatically start another observer.
The existing server path remains the selected option; no return to demanding a manually
provided IP or router access is warranted by this result.

Raw addresses and any accepted report identifiers/digests stay in ignored private
`state-client-build/ingress-report-observation-20261221/` evidence only.
