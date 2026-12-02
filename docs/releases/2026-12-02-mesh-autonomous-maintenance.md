# 2 December — autonomous NL maintenance, operational qualification

## 21:02UTC source checkpoint, not deployment or acceptance

Base b15d38b93bb9c9098e9b05f7f8b10e6a0cf3e4f6. Fresh20:58UTC independent RU/NL1/NL2
readbacks: no ownership; the manual recovery remains COMMITTED/CLEANED; signed directories
validate; both gateways retain their accepted invocation/PID without restart. Leaf/CRL expire
23:48:44UTC, floor27494, minimum revision1. Authority is unchanged through16January2027.
OWNER forwarding remains active, with the original01:15UTC3December deadline.

Direct authenticated read-only RPC qualification in the renewal sandbox still refuses before
a complete response; bounded reverse NL→RU22 checks each return one SSH banner and two timeouts.
Neither a banner nor intermittent TCP establishes an accepted authenticated route. The cause of
the historical outage remains UNKNOWN. No historical receipt is replaced.

## Candidate contract

`scripts/server_control_ssh.py` and `scripts/server_control_stream.py` implement a separate
`nl-originated-loopback-v1` profile, not an extension of the emergency OWNER adapter. Each NL
opens a server-managed reverse SSH connection to RU, exposing only a distinct RU loopback port
(NL1:40212, NL2:40196), terminating at its own SSH22. The inner RU SSH retains the actual NL
hostname, host key, restricted service key, forced command and exact source-bound RPC contract.
No MESH payload traffic, authority, coordinator state or signing key moves into this transport.

Two distinct transport keys must remain on their respective NL. Dedicated RU identities must
permit remote forwarding only to their single loopback port: no session, local forwarding,
streamlocal forwarding, PTY, agent, X11 or tunnel. NL system services run as a separate nonroot
transport identity with read-only files, no writable state, bounded connect timeout and server
alive checks. Restart may reconnect the byte transport; it never replays an RPC. Callers perform
one exec and require existing operation-bound readback after an unknown outcome.

Transport grants have an explicit absolute expiry, capped at31days, independent of MESH leaf/CRL.
Each running tunnel receives an absolute-expiry alarm; restart does not extend it. Exact installed
key grants must have the same expiry. Rotation requires new endpoint keys, verified host pins,
staged exact configuration/bytes and read-only sandbox qualification before switching. Revoke
only an identified key/line and stop its service; never delete existing management keys. Establish
and document the installed expiry and rotation deadline before acceptance. No hidden indefinite
process or emergency lease bypass is authorized by this source checkpoint.
Tunnel validation returns78; installed units must use `RestartPreventExitStatus=78` so an
expired or changed grant stops rather than causing an endless retry of rejected configuration.

The RU adapter allowlists exact UID/argv, original SSH, helper/interpreter, source/config,
key/known_hosts hashes/modes and fixed node-to-loopback mappings. Actual load UID994/GID982,
CPU5%,96MiB,6s deadline and original writable/output mappings remain mandatory qualification gates.

## Checks and next gate

158 focused tests PASS: server/OWNER adapters, multi-gateway renewal, connection recovery,
serialized renewal. These include unknown post-effect replies and terminal no-repeat recovery;
new adapter tests prove single exec, exact identity/endpoint/pins, changed-byte refusal and
absolute expiry on tunnel restart. Production physical disconnect/reconnect, all3 consumers,
OWNER-off full user probes and natural due renewal remain NOT_RUN/PENDING.

Private evidence: `/mnt/data/fc-lab-storage-20261129/results/mesh-autonomous-20261202`.
Keep OWNER working until replacement qualifies. Hold only relevant timers between operations,
wait current oneshots, preserve exact prestate, restore their original policy. Rollback transport
only to the still-valid OWNER route; never roll valid profiles back to expired predecessors.
No support75 delivery, HA/application VM, disk cleanup, main change or provider message.
