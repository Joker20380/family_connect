# Production client incident — 21 December 2026

## Result: OPEN, traffic refusal reproduced

The user's Russian client complaint takes precedence over relay engineering. Existing staging
operation remains consumed, inactive prepared resources unchanged. No production configuration,
OWNER, permission, trust, paid-watch, consumer or timer change was performed. No renewal,
activation, restart, observer replay, new build or VM was run.

| Boundary | NL1 | NL2 |
| --- | --- | --- |
| Fresh public challenge/profile | HTTP200/200, 11:49:11UTC | HTTP200/200, 11:50:39–40UTC |
| Native profile validation | exit0, CRL27641/current | exit0/current |
| Selected node/transport | nl-amsterdam-1 / telemost-webrtc | nl-amsterdam-2 / telemost-webrtc |
| Bootstrap carrier/auth/descriptor | confirmed11:49:15 /20 /35 | confirmed11:52:36 /40 /46 |
| Dedicated Family authentication | accepted11:49:55 | accepted11:53:01 |
| TCP opens / end-site TLS | 4/4 /4 verified | 4/4 /4 verified |
| HTTPS | 1/4, first failure11:50:18.839144 | 3/4, first failure11:53:17.183040 |
| DNS / expected egress | NOT_REACHED / NOT_REACHED | NOT_REACHED / NOT_REACHED |
| Probe finish | 11:50:20UTC, exit1 | 11:53:23UTC, exit1 |
| Own process cleanup | process absent, identity unchanged | process absent, identity unchanged |

Both processes report `HTTPS response invalid`. The public profile endpoint was RU HTTPS8443;
freshly delivered signed directory seeds selected the Telemost bootstrap endpoints. Exact URLs,
gateway identities, source bindings, raw events and timestamps are retained privately, not in Git.
The loopback broker option is deliberately unavailable in this accepted probe: bootstrap uses
the directory obtained in this invocation, not an old cache or an administrative forward.
This qualifies neither the installed Russian client nor other available transports.

## Proven first boundary and limits

The pinned NL1 executable SHA256 is
`344db2c25d978473a096f70e83d23fe8a9ee618f4ac1951e330bfc9fee0b5a02`;
NL2 is `0552949c1b45375cc42c08c2956a5dd51b75e93f259635a99faa3c66440c59e2`.
The existing importer SHA256 is
`2ba0f671043f491124c1508d150f7a5ab127e676d6d8e0c80977d0a3309dbac5`.
Source inspection maps the final returned error to tcpHTTPS → http.ReadResponse, after successful
TLS verification and request write. Per-stream error details are not emitted and concurrent results
are collected separately; this final error cannot be assigned conclusively to the earliest failed
HTTPS event. The implementation discards the original read/parser error.
It does not retain failed HTTP headers or HTTP status. Therefore the exact underlying EOF,
timeout, malformed response or carrier cause is UNKNOWN, not a proven server repair target.

The HTTPS requests target example.com and speed.cloudflare.com. NL1 has three failed HTTPS
checks and one successful2048-byte response; NL2 has one failed response read and three successful
responses. Four opens succeed; local mux LeaseRejected and ProtocolErrors are zero. FlowStalls
and resets are observations, not causal proof. The probe returns before its subsequent three DNS
queries and egress check when HTTPS fails; zero DNS passes must not be reported as a DNS failure.

Bounded accepted NEW-adapter NL1 reads preserve unit identity and targeted receiver/paid-watch
logs. A fixed11:49:10–11:50:25 receiver interval contains READY, CLIENT_ISSUED, bootstrap_handoff,
family_auth, ACTIVE and session_profile events. Timestamps alone do not prove every log event
belongs to this probe. An initial100-entry read was output-truncated, recorded as such; the
separate fixed-interval read fits its bound. No wide journal scan or timed-out-query retry.

Own diagnostic identity's actual NL1 enforcement record at11:53:50UTC: enabled paid-transports-v2,
one matching record, registered/applied/allowed, noncohort, no preparation, boot matches and
approximately88s remaining on its recorded deadline. No rejection is established for this identity.
This is not evidence about another customer's paid status. No policy was disabled or changed.

## Execution integrity

One fresh profile request sequence and one traffic process were used per node. NL2 local selector
construction initially raised tuple-unpack ValueError before importer/traffic process creation.
That failure is retained. The corrected selector launched the first and only NL2 traffic process
using the already freshly delivered profile, with an explicit under180s check; it did not repeat
profile delivery or a failed network probe. The client binaries/importer were not rebuilt or changed.
The accepted180s probe bound was retained; both actual processes returned exit1 before it.
Runner exit0 is not a client PASS: the native traffic receipts and OS exits are authoritative.

Private evidence is under the client-incident-20261221T1148Z task root on LinuxData, with a
file-hash protection registry. Approximately1.4MB is retained, including private delivered
profiles, diagnostics, original wrapper failure and readbacks. No private identity/key/profile
is committed. No disposable process remains; no protected staging/evidence object was deleted.
Free bytes before/after: root7,300,317,184→7,295,610,880;
LinuxData12,789,403,648→12,787,834,880. Inodes were checked; no build/archive was created.

## Production and next gate

The existing strict11:33 proof is reused, not rerun or relabelled fresh: CRL27641,
COMMITTED/CLEANED3/3, expiry21December15:08:20UTC. OWNER22December07:53:59,
HTTP07:53:30, grants07:54:00; next due remains unasserted here.
Historical NL2 traffic FAIL and observer UNKNOWN remain separate from this new failed NL2 probe.

No applicable qualified recovery is established for the observed HTTPS response-read boundary.
Renewal, broad restarts or paid/trust changes would not follow from these facts and were not applied.
RUSSIA_CLIENT_PATH_UNKNOWN: no fresh Russian attempt diagnostics were supplied in this block.
Required next evidence is one attempt's time/timezone, operator/network, node/transport, error and
whether internet works without VPN; no private profile or keys. No Russia blocking or Telemost
outage attribution is made. SERVER/OWN_CLIENT_PASS is explicitly NOT established. Relay development
does not resume automatically; production client incident remains the selected priority.
