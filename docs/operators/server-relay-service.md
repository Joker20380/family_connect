# Server-owned relay component v1

Status: ISOLATED_COMPONENT_QUALIFIED; PRODUCTION_DEPLOYMENT_NO_GO. This is not a replacement
production authorization, an OWNER renewal or a whole-state relocation. Do not install from this
document. Existing finite production continuity remains active.

## Selected topology and custody

Keep coordinator, online signer, authoritative DB, runtime14 candidate and serializer on RU;
baseline restricted nodes remain NL1/NL2. A dedicated relay on an existing always-on server replaces
the laptop's network position only. NL1 is preferred but conditional: historical NL→RU authentication,
connect/reconnect failures are retained and no current service-namespace reachability is proven.
Authority relocation through mesh_transfer_operation is a separate, much broader closure/capture/
delivery/admission protocol, not a prerequisite for this byte transport.

scripts/server_relay_service.py implements the service lifecycle missing from the design in
[the relay contract](mesh-service-relay-contract.md). A new dedicated key is generated on the relay;
no laptop agent, administrator key, RU restricted RPC key, signer or user key is copied there.
An independently provisioned root-owned known_hosts file pins RU. End-to-end NL host pins and
restricted credentials stay with the RU consumer; observing an SSH banner is not inner RPC acceptance.

## Executable component contract

- Schema fc-server-relay-service-v1: exact two role bindings, distinct RU loopback listeners,
  fixed RU transport account, UID/GID, operation, absolute issued/expiry window and file bindings.
- Config is root:root0644 and bound by CLI SHA256. Source/config parents must be root-owned,
  non-symlink directories without group/world write. Files are pinned by bytes and exact custody;
  hard links/symlinks and changes during reads are rejected. Only the dedicated group can read
  the root-owned0440 transport key. Python, SSH and launcher origins are checked before dispatch.
- SSH is one -NT invocation, no payload/RPC, explicit IdentityAgent=none/ForwardAgent=no,
  identities-only public-key auth, strict pins, no user config, multiplexing or password fallback.
  Child environment contains only HOME=/nonexistent, PATH and LC_ALL. No agent/login is needed.
- Generated system service is wanted by multi-user.target, uses a dedicated non-login UID,
  readonly filesystem/home restrictions, no capabilities, control-group cleanup and bounded
  restart burst3/300s with10s backoff. Exit78 prevents retries for invalid config/auth/pins/expiry.
  Transport-only reconnect never resends application requests. RPC outcomes still require the
  existing native UNKNOWN/readback rules; this component does not decide transaction results.
- Wall deadline and monotonic remaining duration are checked while SSH runs. Restart never
  extends expires_at. Shutdown reaps the actual child. Bounded diagnostic prefix is8192bytes;
  only its hash/size/truncation, reason and exit are emitted, not credentials or raw stderr.
- ru_policy renders an account-specific Match and authorized-key line with exact source address,
  expiry and loopback PermitListen. MaxSessions0; no local/streamlocal forwarding, PTY, agent,
  X11 or tunnel. These bytes were tested by sshd -t/-T and actual denied session/local-forward/
  foreign-source attempts. Production merge/preimage and unrelated-account preservation are NOT qualified.

Lease ceiling31days comes from the existing server-relay design, not an extension of the accepted
finite OWNER/HTTP grants. Rotation owner/independent alert reference, alert at least7days before
expiry and overlap <=24h are required config inputs; strings do not prove alert delivery or authorize
rotation. Actual delivery, rekey, expiry/revocation and outage handling remain acceptance gates.
No automatic grant extension or scheduled mutating RPC has been added. Revoke a live connection by
stopping its owned service/session as well as removing the exact key grant; editing files alone
does not revoke the already authenticated SSH session.

## Reproducible isolated qualification

Run only with the existing exact base image and fresh LinuxData output:

```sh
umask 077
python3 scripts/qualify_server_relay.py --evidence /mnt/data/family-connect-work/server-relay-next-isolated
```

The runner refuses an existing output path or missing LinuxData mount. It uses pinned image
7110fc4a8e406dc110113d8e51d3934a41908a8a51eade613ac778ad5305179b, network-none/private cgroup,
actual systemd259.9 PID1 and SSH, fresh test keys only. No VM/image build, production access, user
DB or signer. Two logical destinations share a loopback fixture SSH server: not three-host admission.
The container restart proves fresh system-manager startup without login, not physical host reboot.
UID61020 is fixture-only. Root-owned evidence is retained; own stopped containers are removed.
Docker overlay is bounded small fixture state on the existing engine, not overflow for LinuxData.

Actual system service is enabled, independently read back, stopped and started by a fresh system
manager with unchanged config/expiry. Child and supervisor death test cgroup cleanup and reconnect.
Expired restart, wrong key/pin/target, changed source/config, key/parent custody, symlink and collision
are checked. These checks do not substitute for registration, material signatures or scheduled issuance.

## Concrete next package and stop conditions

The private review bundle seals launcher, runner, fixture/tests, generated isolated config/unit,
source hashes and final qualification readbacks. It is READY for repeating that isolated component
qualification on fresh state, not READY_TO_APPLY on production. No production install command is
provided with placeholder key/pins or unverified free ports.

Before a transport-only server qualification proposal can be admitted, collect the actual NL1
service host identity/OS/source/pins and free UID/GID/ports, independent management path and per-UID
egress policy. Fix a short initial window and exact new key/grant/config/service/cleanup preimages.
Required legs are relay→RU22 and relay→NL1/NL2 SSH, tested from the actual service namespace;
historic intermittent reverse connectivity cannot be papered over by a different topology label.
Key generation and grant installation are new production effects requiring review of that exact scope.

Next source integration gate is explicit four-consumer production-only binding: server_control_ssh
supports root restricted-sync and load UID994 only; it has no HTTP register route. Existing HTTP
carrier stop-dispatch/expiry and unit RuntimeMax remain finite. Do not simply widen their TTL/UID
allowlist, remove disposable-only guards, or bind a root proof to HTTP/load. Preserve candidate renewal,
directory baseline, existing serializer, all source/config mounts and original consumer deadlines.
Qualify registration/control/load, independent material readers and UNKNOWN/no-replay through the
new carrier before any proposed cutover. No authority transfer is part of this package.

Full acceptance additionally requires isolated OWNER-unavailable natural issuance and independent
COMMITTED/CLEANED3/3/no owners, floors/material/directory, fresh profile/client, registration/control,
real host reboot and independent alert/rotation. Then review a production disconnect plan with
independent observation/management, valid fallback and exact own-hold restoration. Timeout, lost
response, changed preimage, expired fallback or unknown ownership stops new effects; no blind retry.
