# Server relay transport-only staging v1

This procedure is a review contract, not authorization to deploy. It preserves all four current
consumers, RU authority/state/serializer and candidate renewal, NL baseline and the finite OWNER.
The immutable private package supplies exact hosts, pins, boot IDs, source/config preimages,
accounts, paths, port pair, absolute window, source hashes and generated commands. Never execute
the descriptive unguarded subcommands in addition to the `step_*` commands.

## Ordering and admission

1. Review the sealed manifest and source commit, qualification receipts and host differences.
   Re-read accepted direct administrative targets/pins, protected files, consumer definitions,
   account/UID/GID absence, ports, own nft table and target paths. Check sufficient validity,
   storage and absence of an incident. Root TCP reachability does not admit the service UID.
2. Transfer only the five-file review closure and the separately pinned bootstrap over the
   accepted administrative path. Use the bootstrap's exact manifest/admission hashes. Its root-owned
   version directory, durable intent and independent byte readback precede any transport effects.
   Bootstrap never creates a key, grant or service; a partial bootstrap is UNKNOWN, not replayable.
3. Execute `step_NL1_prepare` with a fresh <=30s host/role/action admission. Generate the new
   transport-only key on NL1. Independently read its public key, custody, source/config/unit and
   exact route/expiry receipt. Do not export the private key, forward an agent or fabricate a fingerprint.
4. Deliver that verified public-only receipt to `step_RU_prepare` under its own fresh admission.
   Preserve unchanged root and unrelated-account effective sshd policy. Run `sshd -t` and exact
   `sshd -T -C` checks; only the narrow validated ssh.service reload is permitted, not restart.
5. Execute `step_NL1_activate` once. It checks files/custody, installs only its UID-specific egress,
   daemon-reloads and starts the exact unit. Independently read service/InvocationID/cgroup,
   root-owned sources, egress and both RU loopback routes. Test the actual service UID/namespace
   and pinned end-to-end destinations. A successful start is not network or application acceptance.
6. Cleanup within the absolute window: stop only the owned relay and remove its exact nft table,
   unit/files/account; independently wait for its RU SSH/PAM user-manager processes/listeners to
   exit, then acquire fresh RU cleanup admission and remove only the owned grant/drop-in/account.
   Validate sshd and preserved policies before narrow reload. Keep review sources, intents,
   receipts and UNKNOWN as evidence; they are not disposable transport scratch.

Admission does not extend the plan window. Each step has its own durable UNKNOWN intent before
effects, flock, fsync, deadline checks and no-replay guard. No shell is used for application calls.
No consumer timers are held by this transport-only procedure. The existing timer definitions,
enablement, processes and bindings must remain unchanged.

## Uncertainty and stop rules

Lost response: stop subsequent effects; use the independent read-only entrypoint and native
receipt/file/process/route facts. Do not rerun the step. Receipt-backed cleanup is allowed only
after proving every owned path/account/egress binding and process state. A partial install without
that proof, an expired window, unknown custody or changed preimage requires a new reviewed recovery
scope; the closure A/B/C protocol is unrelated and must not be used. Do not overwrite or delete
intents, install a fallback runtime, extend timestamps or restore an expired OWNER.

The isolated post-intent SIGKILL case deliberately remains UNKNOWN; destruction of its container
is evidence retention/fixture disposal, not production reconciliation. The successful fixture
waits for actual PAM user-manager drain rather than killing unrelated processes to pass cleanup.

## Lifecycle and final acceptance still required

The component keeps bounded StartLimit/reconnect and a finite absolute grant, never infinite retry.
The qualified independent test alert uses a separate local endpoint; an approved external HTTPS
recipient and production alert/recovery admission are still required before consumer migration.
Proposed operator: the existing authorized Family Connect operator, using direct administrative
access, not OWNER. Rotate by server-generated key, independently verified new route, bounded overlap,
exact old grant removal and confirmed old session exit. No application RPC is retried by transport.

The executable consumer profile and explicit lifecycle recovery admission remain isolated-only.
Their production versions must preserve source/custody/role/expiry checks; deleting that guard is
not integration. Current finite inner RPC/HTTP/load grants need a separate source/lifetime review.

Future acceptance must first prove isolation without laptop agent/sockets, then use an authorized
separate-host plan with independent observer/admin path: physical reboot without laptop login,
natural issuance and COMMITTED/CLEANED3/3, directory/registration/load, fresh NL1 profile/client
DNS/HTTPS/egress, failure alert and rotation. Container restart, SOURCE PASS and finite continuity
do not prove this. R2 remains NOT_ACCEPTED and is not a dependency of this byte-relay substitution.
