# Russian Android provisioning and laptop management checks — 22 December 2026

Selected task: **AWG-TCP-RU-20261222**. **Current common configuration path passes;
NL2 SSH throttling is observed; affected-device cause and restoration remain open.**
Owner authorized checks after reporting AWG/TCP configuration/server-list errors in
Russia and asking whether laptop management was blocked. Device platform is Android;
owner currently cannot access it. No affected-device/browser/VPN attempt occurred.

## Scope and fresh results

Source baseline: clean main `7190c84d`. Read current STATUS/PLAN, H4 dependencies/gates,
Android code map and relevant recovery evidence. Used existing strict SSH pins for
RU185.251.89.19, NL1 185.10.158.212 and NL2 185.10.158.196; no retired/excluded host.
Private observations were collected19:54–20:00UTC. No production repair was attempted.

| Check | Result and boundary |
| --- | --- |
| Local OWNER | Active/running, same PID2175096/invocation, zero restarts; current transport deadline23December13:00UTC. Process state alone was not used as availability proof. |
| RU public status | HTTPS `/status/server-load.json`:200, bounded valid JSON,0.240s from laptop. Not a measurement from the affected Russian network. |
| NL1 configuration | Existing test identity: challenge200/0.264s; fresh explicit-node configuration200/1.478s at19:56:31–33UTC. |
| NL2 configuration | Same test identity: challenge200/0.271s; fresh explicit-node configuration200/1.569s at19:56:33–34UTC. |
| Returned material | Both responses pass the existing catalog/profile verifier with the application's public anchor, identity binding and expected NL endpoints. No cached response substituted for either request. |
| Actual HTTP management path | Running HTTP mount namespace aliases resolve to the current generation's socket device/inode pairs; its mounted SSH wrapper matches the current wrapper bytes. OWNER SSH child forwards57212→NL1:22 and57196→NL2:22. |
| NL transports and access enforcement | Both AWG/TCP/paid-watch units active; accepted17:57/17:59 invocations retained. Gateway/paid code hashes match the restoration report; paid dependencies remain present. |
| Peer/identity preservation | Read-only SQLite checks pass, peer counts68/16 before and after. Existing test identity key hashes unchanged; no phone identity was used or replaced. |

The system support Python runtime supplied the pinned identity dependencies
(`rns1.5.1`, `cryptography46.0.7`, `pyserial3.5`); project modules came from the
repository. No environment install or modification was necessary. Requests used
ordinary existing-test-identity challenge/proof/registration, not a new account or
an administrative bypass. Normal API registration reconciliation was allowed.

## NL2 SSH refusal and bounded follow-up

The first final-state read on NL2 failed before remote command execution, SSH exit255:
`kex_exchange_identification: read: Connection reset by peer`. Its local receipt was
written at **19:57:29.768902UTC**. RU/NL1 final reads had succeeded; this first NL2
failure is retained separately, not replaced by a later successful result.

One diagnostic follow-up at19:58:33 obtains unchanged NL2 services/16 peers and its
SSH limits. Effective `MaxStartups` is **10:30:100**, `PerSourceMaxStartups none`,
`LoginGraceTime120`. MaxStartups limits new concurrent connections that have not yet
authenticated, with probabilistic rejection beginning at its lower threshold.
It is not a failed key/signature check or proof of ISP filtering.

The initial160-record journal sample reached its cap. A separate narrow read of
**19:57:27–19:57:32UTC** returns all seven records without truncation. It contains:

- 19:57:29.755225: `beginning MaxStartups throttling`;
- 19:57:29.756257: `drop connection ... past MaxStartups`, source matching the
  current laptop administrative connection's public source.

This establishes a real server-side drop from that source and strongly supports
the observed administrative reset. The failed local SSH socket's source port was
not retained, so exact five-tuple attribution is not claimed. Raw source addresses
and ports remain private. The source/time match does not bind this event to the
Russian Android or to either successful test configuration request.

NL1 effective SSH limits are also10:30:100/none/120. Its bounded MaxStartups-filtered
journal query returns exit1 with no parsed records; no complete negative claim about
NL1 throttling is made from that result. The cause/composition of unauthenticated
connection pressure is not established on either host. No assumption of an attack
or a specific scanner is made.

Because current configuration registration traverses the OWNER forwards to NL SSH22,
NL2 admission throttling can interrupt that backend path. It is an observed reliability
issue, not yet the demonstrated cause of the reported Android configuration error.
Both fresh API requests in this window succeeded. No MaxStartups/sshd/firewall/access
policy was changed and no service was restarted to obtain the successful results.

## Remaining checks and acceptance

The owner cannot currently open the public status URL on the affected Android.
Its network/operator, Wi-Fi/mobile combination, selected node, installed version,
exact failing request/status and current device identity remain unverified here.
No country-wide availability or restored AWG/TCP traffic is claimed.

When that device is available, first observe HTTPS access to
`https://185.251.89.19:8443/status/server-load.json` over the same failing network
with VPN off. A browser response only proves that browser request: Android app
network selection, authenticated POST/admission and profile validation still need
separate attribution. The generic server-list error spans several exception paths.
Current explicit NL selection fetches a fresh configuration; its code does not use
the legacy country's IOException cache fallback. Do not assume a cached profile
explains the owner's working explicit-node connection.

Next server work requires attributing SSH admission pressure and qualifying a bounded
correction without weakening authentication or access enforcement. This diagnostic
turn does not authorize an arbitrary limit increase, permanent management migration,
HA/relay work or production policy change. H4 still requires a demonstrated correction
and real AWG/TCP DNS/HTTPS/egress, reconnect and continuity acceptance in the affected
network. Employee assignment and implementation remain pending.

## Versions, evidence, validation and rollback

Recorded versions unchanged: public Android0.1.18-beta126/catalog9,
Linux0.2.11/catalog9, Windows0.2.16/catalog12; owner Linux0.2.12~l03.2.13.
These are documentation baselines, not fresh installer/download/device verification.
No source/binary release, APK install, catalog/signature change, grant/identity reset,
material renewal intervention, database restore or deployment occurred.

Private scripts, intents, API bodies, unit/binding evidence, failure receipts and
sanitized summaries remain outside Git under
`/mnt/data/family-connect-work/ru-provisioning-20261222T1956Z/`. No persistent observer,
test VPN process or service was installed. All bounded client/SSH readers have exited.
The independent local OWNER read after the failed NL2 check still matches prestate.

Validation consists of the live checks above plus documentation content/link/whitespace
and staged-publication review. No application test suite or affected-phone PASS is
claimed. Git delivery is documentation only; rollback is an ordinary documentation
revert. There is no production configuration rollback, and current state must not be
replaced with historical snapshots.
