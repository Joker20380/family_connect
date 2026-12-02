# 2 December — autonomous NL maintenance, operational qualification

## 22:25UTC temporary continuity staged; user traffic still not fully accepted

No reliable autonomous server route is established. To avoid a hidden expiry dependency, a new
temporary OWNER configuration is staged with issue22:04:52UTC and expiry04:00UTC3December,
within the unchanged6h guard. This is explicitly emergency continuity, NOT autonomy. Exact accepted
root8258/e68f8579 and load8578/a19aca2a code and ff1e3d89 stream helper are unchanged. New packages
end in `-continuity-2208`; root route/launcher hashes are8764d416/75cb5e62, load581c49cb/646359e4.
Restricted key grants retain the same source/key/forced command and have the same04:00 expiry;
original lines and old receipts remain preserved. One failed line-hash precondition caused no grant
write; fresh exact readback reconciled the newline representation before the separate staged action.

New OWNER unit `fc-mesh-owner-control-continuity-20261202.service`, invocation
`fd388a65264046428538246d999288f0`, is bounded to03:59:59UTC with Restart=no. Its two new Unix
sockets are root:982/0660 inside the existing root:982/0750 directory. Root reconciliation passes9.04s;
six load reads pass3.61–4.06s under UID994/GID982, CPU5%,96MiB,6s deadline and the real writable
mapping. The new sockets bind to canonical names inside the service namespace: no relaxed path
validator, arbitrary SSH proxy or changed host pins. Original forwarding remains active; production
consumers still use it. Consumer transition and retirement of old OWNER-only grants wait until the
natural operation is terminal. A no-op RuntimeMax property capability check was rejected without
changing the old unit; a separate bounded unit is used instead.

The newer accepted historical CLI7ea4ad28 also refuses NL2 HTTPS (0/4 then1/4); selecting it did
not fix the fresh failure. A small diagnostic CLI is built from the independently checked297-member
installed-runtime capsule a597d2ad, manifest c0007c08, with the two previously accepted CLI-only
egress-observation overlays (mux aec8fa82, tcp7e6d16ee). Core/wire/policy sources are unchanged.
Build e113e7e9266419ab4a845a19a5538b4d59a6eed599ad68d071afe65f251afe05 and targeted CLI tests
pass. No server executable is changed. Initial isolated build attempts fail on unavailable cache and
the existing Docker bridge; those failures are retained, and no Docker/network repair is attempted.

Exact-source native probes: NL2 authenticates but0/4 HTTPS; NL1 authenticates and4/4 HTTPS,
then0/3 DNS (5s deadlines). Neither completes egress acceptance. NL2 direct HTTPS at the node
previously passed4/4, while native transport witnesses retain retransmissions, unacknowledged DATA
and delayed delivery. These localize the observed user-path refusal after Family authentication,
not an expired-credential or proven provider cause. Original historical traffic failures remain separate.

CI6a2: Linux46976233546 and readiness46976233714 PASS. Phase046976233621 FAIL on the existing
`test_v1_live_marker_is_not_a_durable_retirement_witness`: a pending-marker file disappears between
enumeration and read. The test/owner-transition/admission sources are byte-identical to accepted ee8;
its focused rerun passes1/1. This is retained as a failed full run, not relabelled green or fixed by
unrelated HA changes. The transport's159 focused tests remain PASS; ee8 transport sources unchanged.

## 22:05UTC sustained/reconnect gate failed; candidate retired

The earlier component PASS does not survive the required loss/reconnection gate. Pausing only
the task's NL1 tunnel produces the expected readback refusal; the server removes its abandoned
listener under the dedicated15s/two-miss policy. After resume, repeated bounded SSH reconnects
fail. NL2 independently loses its connection and also fails reconnects. A subsequent complete
readback refuses both loopback endpoints. No mutation RPC, credential operation or consumer
switch uses this candidate. The original network/outage cause remains UNKNOWN.

NL2→NL1 management banners pass3/3 in15–25ms, but the common NL→RU leg remains unreliable; this
does not qualify an alternative relay. The NLs have no assigned global IPv6 address; bounded
router-advertisement observation returns no prefix. No IPv6 configuration or firewall change is
made. A dedicated-user IPQoS trial does not qualify stable service. No additional trusted,
always-on server is established from the current inventory; excluded/retired addresses are not used.

The task's candidate units/expiry timers are stopped and disabled; exact unit/config files are
retained in private retirement custody. Only its added key lines are removed, restoring recorded
prestate hashes (including the original working OWNER grants). Its dedicated RU Match overrides
and public grants are retired after hash checks; sshd validates, and default effective policy
matches prestate. Task-owned listener sessions are retired; neither loopback endpoint remains.
New transport accounts/keys and source packages remain dormant in private custody, with no active
grant or scheduled reconnect. No hidden infinite retry remains. Existing gateways, profiles,
maintenance units and original timer policies are unchanged; no maintenance holds were introduced.

Evidence: `NL1-candidate-retired.private.json`, `NL2-candidate-retired.private.json`,
`RU-candidate-retired.private.json`, `reverse-after-loss.private.json`, plus original loss intents
and failure receipts in the private evidence directory. OWNER remains bounded until01:15UTC;
its replacement is NOT accepted. The next step is explicit bounded continuity and observation of
the natural due renewal, not a forced invocation or an unsupported autonomy claim.

## 21:32UTC component qualification

Source ee8c2baa47796f7b90ef196db42ad2ebc45649f1; adapter SHA256
552fbdfeb5ef prefix. Dedicated NL units/keys and RU loopback grants are installed for qualification,
not used by existing maintenance consumers yet. RU still owns authority, signing keys and state.
Transport grants expire2027-01-01 00:00UTC; schedule rotation by25December, never by extending
the emergency OWNER lease. OWNER is still active with its original01:15UTC3December deadline.

Real all-three readback at21:31:40 through the new transport validates public-authority, both
public-gateways, all inspect responses and reconciliation (NOOP, no due material). Four remote RPCs
complete1.73–2.04s. Six native fc-load reads complete3.52–4.41s under actual UID994/GID982,
CPU5%,96MiB and6s call deadline, with the original output bind. This is component qualification,
not installed-consumer, natural-renewal or OWNER-off acceptance.

159 tests pass, adding a real TCP stream whose server records a synthetic effect then loses the
reply: the stream connects once, does not resend and returns no invented acknowledgement. Existing
native controller tests separately qualify post-effect unknown-outcome reconciliation and terminal
no-repeat behavior. No synthetic mutation was sent to production business state.

Installation refusals are retained: an initial generated-script syntax error executes nothing;
NL2's different authorized-key location stops preparation before grants, then exact installed bytes
are reconciled without regenerating its key. Restrictive installer umask leaves new package paths
0700 and causes executable access refusal; only the newly created public-package/key-container
directory modes are corrected. A redundant invalid authorized-key `permitopen="none"` option is
removed; effective `PermitOpen none`, remote-only forwarding and MaxSessions0 remain enforced
by the dedicated-user Match blocks. A transient SSH reload state is read back, not blindly reloaded.

Intermittent establishment remains: bounded IPQoS=none tests do not improve acceptance and are
not deployed. Old stopped-client reverse sessions can retain listeners; exact task-owned sessions
are retired after command/PID checks, and dedicated-user ClientAliveInterval15/CountMax2 now bounds
server cleanup. Global/default SSH policy is byte-for-byte unchanged. Physical loss/reconnect is
being qualified before consumer migration. No claim that the original network cause is repaired.

Fresh user traffic: NL1 passes the complete native sequence. NL2 twice passes HTTP200/import and
Family authentication, then fails HTTPS parsing/mux (0/4 and2/4); DNS and egress tests are not reached.
TLS handshakes validate, but some streams close before an HTTP response is accepted. Credentials
are still current; these new failures are not attributed to expiry or the historical outage.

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
