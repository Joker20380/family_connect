# Server relay integration and transport staging — 21 December 2026

Selected task: FC-SERVER-RELAY-INTEGRATION-STAGING-R1. Same session/worktree; no delegation,
VM/images, R2 execution, production staging or consumer cutover. RU retains authority and state.

## Checkpoint: native consumer integration

Bounded accepted NEW adapter09:31UTC reads real identities, unit definitions, mounts, runtime
config hashes, accounts, host public keys, firewall and network routes. Additional09:44 read
captures exact current carrier/config and grant preimages privately. NL1 root TCP handshakes:
RU via eth0/gateway185.10.158.1, NL2 via eth0, NL1 self via lo; source185.10.158.212 in all three.
No new key or grant was created on production. Root connectivity is not future service-UID proof.
The accepted administrative SSH path is direct to each host with existing pins, not through the
proposed relay; no admin private key or laptop agent is delivered to RU/NL1.

| Consumer | Real caller | Preserved protocol | Isolated evidence / remaining boundary |
| --- | --- | --- | --- |
| Renewal | RU root, runtime14 candidate + original serializer | family-restricted / restricted-sync, CREDENTIAL_RENEWAL_RPC | Native scheduled issuance, independent COMMITTED/CLEANED3/3; fresh fixture keys and sudo envelope, not production admission |
| Directory/security snapshot | RU root, baseline scheduled_evaluate | family-restricted / restricted-sync, READ_ONLY_SECURITY_SNAPSHOT | Both signed native storage snapshots through SSH; full directory service integration still being completed |
| Load | RU fc-load994:982, pinned monitor | root / load, bounded JSON | Actual monitor.remote through SSH to both roles, real procfs counters; fixture receiver samples counters rather than production cat of published snapshot |
| HTTP registration | RU root, pinned HTTP archive | root / register; original key/pins argv | Real challenge/activation/registration, paid receiver/DB and actual AWG/Xray on NL1; NL2 native HTTP not yet exercised |

`server_consumer_transport_v1` is a new source identity, not a rewrite of frozen
server_control_ssh/server_control_stream/http_registration_ssh. It binds dynamic endpoints,
UID/GID, key/pin bytes and custody, interpreter/adapter origins and exact caller argv. Load-owned
key/pins retain994:982 custody. It neither caches responses nor retries application calls.
Absolute transport lease is at most31days; the old finite HTTP TTL is not extended. The current
profile explicitly refuses production provenance. Production-only admission/cutover is separate.

Qualification:76 targeted source and frozen-adapter regression tests. Private native14 result:
`ISOLATED_INTEGRATION_NOT_PRODUCTION_ACCEPTANCE`, exit0; stopped container PID0, removed,
overlay202,567,680B. Runtime14/API/serializer bytes come from a verified code-only capsule;
all identities/authority and databases are newly created in isolation. No retained transaction
or credentials are replayed. Real systemd/SSHD/SSH/PAM/sudo/process/filesystem boundaries run
inside one network-none container with test public-address aliases on lo, not separate hosts.

Initial setup refusals remain private evidence: missing reader group/sudo, restricted grant
traversal, source-parent custody, initial listener readiness, noncanonical fixture RPC, load
import visibility, HTTP catalog loopback prohibition and paid-state mode. These were fixed on
fresh own states, not by weakening source/runtime/SSH/material guards or replaying effects.

Private root: `/mnt/data/family-connect-work/server-relay-integration-20261221T0930Z`.
No secrets, configs, private DBs, test private keys or raw evidence are committed.

## Outstanding gates at this checkpoint

Actual service-UID network/egress and server-generated grant/pin admission need separately
reviewed transport-only staging. Native four-consumer checks do not authorize staging or cutover.
Prolonged outage, independent alert, explicit recovery, rotation/revocation and exact production
install/readback/cleanup qualification continue in this selected block. Production recipient,
real host reboot, OWNER-unavailable issuance/client/control and grant lifecycle acceptance remain
distinct. Historical R2 NOT_ACCEPTED, observer UNKNOWN and NL2 traffic FAIL are unchanged.

Production material/client acceptance is not repeated by these tests. Last accepted strict08:23:57
CRL27640 expires12:23:03/due10:53:03 on21December; OWNER22December07:53:59/cutoff05:53:59.
Bounded post-due observation is required only after the actual scheduled run, without manual renewal.
