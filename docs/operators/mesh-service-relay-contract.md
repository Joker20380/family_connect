# MESH maintenance: explicit always-on service relay contract

Status: **DESIGN/HANDOFF ONLY — no relay address or existing access supplied; not qualified or installed.**
This remains a **fallback**, not the selected mandatory next route or a requirement to buy a VPS.
The current priority is independent management from the existing RU; the
[3December UDP delivery boundary](../releases/2026-12-03-mesh-ru-management-udp.md) records its latest gate.
The [reverse-transport refusal](../releases/2026-12-03-mesh-reverse-boundary.md) remains valid in its scope.
This contract is not an extension of the OWNER emergency lease or permission to use an arbitrary VPS.
Substituting SVC=RU does not repair the measured RU→NL path.

## Required operator input and connectivity gate

Supply the intended server's address, fixed outbound/source address if different, existing management
access (SSH user, port, local key reference and independently trusted host-key fingerprint), and
confirmation that it is an authorized, continuously running host. Do not send private keys in chat.
Also identify its administrator and the person responsible for transport-key rotation/expiry alerts.
No suitable host has yet been established in the current inventory. The retired/excluded addresses
186.246.45.246 and186.246.51.201 are not candidates. No purchase or provider message is authorized here.

The concrete proposed topology is **SVC-originated reverse forwarding to RU**, replacing the laptop's
network position, not reusing the failed NL→RU leg:

| Initiator | Destination | Purpose |
|---|---|---|
| SVC dedicated service UID | RU185.251.89.19:22 | Pinned transport-only SSH connection |
| Same SVC UID | NL1 185.10.158.212:22 | Carry inner end-to-end restricted SSH bytes |
| Same SVC UID | NL2 185.10.158.196:22 | Carry inner end-to-end restricted SSH bytes |
| RU renewal/directory/load | RU127.0.0.1:40212 /40196 | Inner SSH to the real NL1/NL2 identities |

Only the existing server SSH endpoints are needed; the new listeners are RU loopback-only.
Use exactly `-R 127.0.0.1:40212:185.10.158.212:22` and
`-R 127.0.0.1:40196:185.10.158.196:22` on SVC after these bindings are explicitly approved.
The two ports must be independently verified free, including dormant reverse-candidate custody.
This topology is **conditional on measured SVC→RU and SVC→both NL connectivity**. If any leg fails,
stop that candidate; neither a supplied IP nor one successful TCP connection qualifies it.
Establish bounded repeated authenticated read-only RPCs and sustained/reconnect observations from
the actual service namespaces before any mutation RPC or consumer switch.

## Trust, accounts and source binding

- RU retains coordinator, CA/signing material, restricted RPC private keys, locks and all operation
  state. No CA, Family identity or RPC key is copied to SVC. User VPN traffic stays in ordinary MESH.
- SVC has a new locked, non-login transport UID and one new transport-only key, generated there.
  Pin RU's independently verified real SSH host key; disable agent forwarding, connection multiplexing,
  interactive prompts, password fallback and user SSH configuration. The transport does not use MESH
  leaf/CRL material and therefore remains usable to replace expired MESH material.
- RU has a separate transport-only account/key grant, exact SVC source allowlist, no shell/session
  (`MaxSessions 0`), no PTY/X11/agent/tunnel, `AllowTcpForwarding remote`, `GatewayPorts no`,
  `PermitListen 127.0.0.1:40212 127.0.0.1:40196`, `PermitOpen none`, and per-account client liveness.
  Use valid OpenSSH options: `PermitOpen none` is an sshd setting, **not** `permitopen="none"` in
  authorized_keys. Test `sshd -t` and exact `sshd -T -C` effective values before reload. Default and
  unrelated account settings must stay unchanged.
- End-to-end inner SSH still authenticates the **real NL host keys under their real IPs**, using
  existing RU-held restricted keys and exact `family-restricted ... restricted-sync` or `root ... load`
  forced-command contracts. Never pin the relay as the NL endpoint or make a localhost host-key exception.
  Add only operation-owned, expiry-bounded source grants for the SVC egress address on NL, preserving
  original grants. Independently validate the existing source/role/action/operation response bindings.
- A distinct, reviewed `service-relay-loopback-v1` source/config/package profile is required. Do not
  relabel an arbitrary discovered configuration as trusted, widen the old OWNER six-hour validator,
  or pass nonexistent ProxyJump fields to current transport configuration. Bind exact relay/endpoint
  addresses, port pair, source/interpreter/helper bytes, modes, UID/GID, key/known_hosts and argv.
  SVC service-UID egress must be limited to the three listed destinations; no general-purpose proxy.
  Any necessary per-UID policy change needs its own prestate, narrow scope and restoration check.

## Service, lifecycle and failure semantics

Run the SVC channel as a system service independent of login sessions. Require readonly source and
configuration, `ProtectSystem=strict`, `ProtectHome=yes`, `NoNewPrivileges=yes`, no broad writable
filesystem, no listening socket on SVC, and explicit key access only for its service UID. Use bounded
SSH connect and liveness settings, `ExitOnForwardFailure=yes`, `ConnectionAttempts=1`, and recorded
invocations. Systemd may reconnect **only the transport**, never replay an RPC payload or operation.
Use rate-limited reconnect with an explicit alert/failed state after a bounded burst; no silent endless
retry. Invalid pins/configuration and expiry must fail closed without automatic restart (distinct exit78).

Each approved grant/config has an absolute expiry, at most31days, and the service enforces the same
deadline even across restarts. Qualification starts with an explicitly bounded lease. Permanent hosting
does not mean immortal credentials: arrange an independent service-operator expiry alert seven days
before expiry, reviewed rotation with at most24h overlap, verification of the new key/route, and exact
old-grant revocation. Neither rotation nor alert delivery may depend on the MESH credentials being
renewed or on OWNER uptime. A missing rotation owner/alert route is an unresolved operational gate.
Revocation means remove only the bound grant, stop its exact connection/unit, verify both listeners
gone, and preserve all operation evidence and completed archives. Never regenerate unrelated keys.

Before production adoption, test transport death, server-side orphan-listener cleanup, restart with
remaining lease time, wrong key/pin/source/expiry, port collision and repeated restoration. A live
process/`active` state is not evidence that SSH authenticated or opened its listener. Qualify loss of
response **after an effect** on an isolated small fixture: one submission, no transport resend;
controller returns outcome-unknown and reconciles the real operation by independent readback.
Do not deliberately lose a production mutation response or replay a completed manual/scheduled ID.

## All three consumers and guarded transition

1. Capture current credentials/floors/directories, coordinator and every node's ownership/reconciliation/
   completed records; retain unit/drop-in/config preimages, exact grant lines and listener identity.
   Wait for oneshots to finish. Reconcile any real unresolved operation before changing transport.
   Preserve the working OWNER path; hold only affected maintenance timers if needed, recording their
   prior enabled/active states and monotonic policies. Do not stop MESH gateways for transport delivery.
2. Deliver a new immutable source-bound package, not the rejected reverse package or support75.
   Keep private `/var/lib/fc-profile-control` root-only; expose only public adapter files to load through
   its existing style of readonly package view. Verify installed hashes/modes/UID and interpreter/key
   access from the **actual mount namespace**, not merely root SSH. Avoid the prior startup-race error:
   wait for the intended process and bindings before checking their hashes.
3. Qualify separately: renewal UID0/effective600s deadline; directory-sync UID0/effective60s deadline;
   load **UID994/GID982, CPU5%, MemoryMax100663296, native6s calls** using its lightweight isolated
   interpreter path. Preserve real EnvironmentFile, effective hardening, writable output mapping and
   remaining loaded unit/drop-in bindings. Clearing `BindReadOnlyPaths` also requires checking the
   resulting writable `BindPaths`; never lose load's public output mapping or open the private parent.
4. Verify exact source→pinned SSH→forced RPC/readback chains, sustained connections and reconnect
   for both NL under these constraints. Only then change consumers between operations, daemon-reload,
   independently verify loaded/disk agreement and `NeedDaemonReload=no`, and restore original timers:
   renewal OnBoot120/OnUnitActive900; directory OnBoot30/OnUnitInactive30. Load remains its existing service.
5. Stop **only** the owned OWNER forwarding unit after all new-path gates pass. With OWNER forwarding
   stopped, require actual restricted RPCs, automatic directory updates, several fresh public load
   cycles, and full native HTTP200/import/Family-auth/HTTPS4/DNS3/NL-egress tests for each NL. Finally
   observe a **natural due renewal** through this path: invocation→actual operation→valid material and
   floor→COMMITTED/CLEANED all3→no owners→both complete user tests. No TTL/clock/cadence changes.
6. Remove only exact operation-owned obsolete OWNER grants/drop-ins after independent verification.
   Roll back transport only while its independently checked lease remains valid; never roll credentials
   back to an expired predecessor. Lost delivery response requires byte/unit/transaction reconciliation,
   not a blind rerun. If due arrives before route acceptance, keep the already authorized OWNER channel
   working and record that renewal as OWNER-topology only; do not allow expiry for a convenient test.

Completion requires all of these witnesses. Until an explicit server/access is supplied and measured,
this contract is ready for operator selection, **not evidence of an autonomous route**.
