# OWNER shared-runtime contract — 28 November 2026

## Outcome: preparation checkpoint, NOT an installation acceptance

Continued `3fdea6605126241c5e937971856a4c2a16412cb8` in its existing
`feature/device-technical-metadata-20261115` worktree. Initial local/remote heads match.
The root checkout is clean `main` at `da94566acb770dc758a1e057f02bfef784585a75`;
its divergent newer work is preserved, not reset, merged or replaced.
Last accepted tested source remains `c39d50963ffa80130003baa270874e4633a81976`.
This checkpoint adds offline contract preparation and image verification, not a runtime upgrade.

The selected fresh shared-runtime installation cannot yet satisfy its input contract.
There is new, specific read-only evidence, not a reason to reopen accepted VM or B functionality:
**13 neighboring containers have `State.Running=true` AND `State.Restarting=true`, exit 2**.
Their bounded last-five-line logs report Python entrypoint ENOENT; the corresponding effective
bind paths exist but their selected script files do not. They have no active endpoint/IP in
their declared bridge, which is consistent with restarting, not proof of a network root cause.
Four of those containers additionally reference one exact image absent from Engine image inspect.
Replacing it with a current tag, rebuilding it or flattening a container export is not preservation
of the accepted image. No repair of these neighboring applications was attempted.

## Evidence and private matrix

`/mnt/data/fc-ha02-followup-20261127/docker-current-private.json` is root-owned0600;
read fails EACCES and noninteractive sudo requires authentication. It remains untouched.
A fresh read-only Docker API snapshot contains207 objects,17 selected by `State.Running`,190 stopped,
25 networks,26 volumes and23 available images. Equal counts do NOT prove ID equivalence with the
unreadable predecessor snapshot. Original207-object reconciliation remains explicitly open.

Private0700 root: `/mnt/data/fc-owner-contract-20261128`.
`contract-qualified.private.json` records all17 rows and190 stopped dispositions, exact image IDs,
verified archive references, exact effective command/config JSON pointers with source hashes,
environment/secret references without copying values, persistent Source/Destination/RW and backing
readback, volume metadata, network IDs/config/endpoints, published ports, declared dependencies,
restart policy and current readiness. Source-backed scripts are checked through the actual mount,
not through repository compose. Raw inspect/config/tail data stays private and outside Git/CI.
Files from the new snapshot and original evidence are not silently overwritten.

`BLOCKED` means this installation contract is not qualified; it is NOT a claim that every row has
an intrinsic runtime incompatibility. No `SUPPORTED` result is inferred from an exported image,
a healthy process, a volume name or the predecessor's host-network application test.

| Private alias | Verified exact image archive | Specific current contract blocker |
| --- | --- | --- |
| FC-publisher | Yes | protected backing identity EACCES; production bridge contract unqualified |
| FC-console | Yes | native volume/gate/alias backing identities EACCES; bridge/loopback-port contract unqualified |
| FC-postgres | Yes | existing PG volume backing identity EACCES; bridge contract unqualified |
| N01 | Yes | effective script bind ENOENT; restart loop exit2 |
| N02 | Yes | effective script bind ENOENT; restart loop exit2 |
| N03 | Yes | effective script bind ENOENT; restart loop exit2 |
| N04 | Yes | effective script bind ENOENT; restart loop exit2 |
| N05 | Yes | effective script bind ENOENT; restart loop exit2 |
| N06 | Yes | effective script bind ENOENT; restart loop exit2 |
| N07 | Yes | effective script bind ENOENT; restart loop exit2 |
| N08 | Yes | effective script bind ENOENT; restart loop exit2 |
| N09 | Yes | effective script bind ENOENT; restart loop exit2 |
| N10 | No | exact image absent AND effective script bind ENOENT; restart loop exit2 |
| N11 | No | same absent exact image AND effective script bind ENOENT; restart loop exit2 |
| N12 | No | same absent exact image AND effective script bind ENOENT; restart loop exit2 |
| N13 | No | same absent exact image AND effective script bind ENOENT; restart loop exit2 |
| N14 | Yes | existing PG volume backing identity EACCES; bridge contract unqualified |

Totals: **0/17 installation-qualified;13/17 exact images archived;4 currently healthy;13 restarting**.
Private aliases map to exact IDs/names in the matrix; neighbor names/configuration are not published.
No selected workload requests privileged/host-PID/devices/CapAdd/Docker-socket mounts in this snapshot.
That is not an acceptance of arbitrary management code or a second unprotected management path.
Neighbor scripts/readiness cannot be qualified from missing files; `running` must not substitute.

## Network/API contract, still closed

Production has three named local bridge networks: an internal FC database network, a noninternal
FC UI network, and a noninternal neighbor network. FC console/publisher attach to both FC networks;
FC PG attaches to the internal one. Only console publishes8000/tcp→127.0.0.1:8765. Neighbors declare
their separate bridge; only their database currently has an active endpoint. IPAM is default,
IPv6 disabled, network driver options empty. Full IDs/subnets/aliases are in the private matrix.
All17 existing restart policies are `unless-stopped`. A fresh runtime must preserve neighbors'
semantics and explicitly enroll the three FC processes under their mandatory parent/restart=no.

The required finite API set is image load (no pull/build), local volume inspect/create **bound to
the independently verified existing backing**, bridge create/connect/disconnect/delete, container
create/inspect/start/logs/exec/stop/restart/update/delete and exec start. Global network/volume/image
prune, swarm and plugin installation are not needed. The current `capture_docker.py` refuses the
four network mutations even in OPEN. Four new regression cases demonstrate that refusal; they are
not real-Engine network acceptance. No allow-all, runtime/socket split or policy relaxation is added.
Implementation and native bridge/DNS/port qualification wait for the selected deployment contract,
rather than claiming a successful application transfer using non-runnable inputs.

The accepted AuthZ-unavailable result remains: existing neighbor processes can survive while the
shared management API refuses requests. Full17-workload AuthZ failure/recovery was not exercised.
Gate.drain, UNKNOWN, FC enrollment and every accepted source/authority binding stay unchanged.

## Offline assets, measurements and retention

Read-only Engine export: `/tmp/fc-owner-package-20261128/available-images.tar`,614546432 bytes,
SHA256 `befe34826eb1dc073baa29e95f0ceb6b635d021eb13cb88ff892cc6440daf0fd`.
It contains six exact OCI roots for the13 available-image workloads. The separate reader verifies
root index→selected linux/amd64 manifest→config→compressed layer hashes and uncompressed diff IDs.
It does not equate Docker29 OCI index IDs with config hashes or claim unexported ARM variants.
Both the contract builder and a separate CLI process verify the archive; their image receipts match.
A pinned copy of the reader also succeeds from `/`, outside the checkout with no PYTHONPATH;
this verifies the image reader's independence, not a source-host-free installation package.
75 unique layer streams expand to1866786816 bytes. Available active-image `Size` sum is729681436 bytes;
shared layers make that sum neither a unique footprint nor a peak-use measurement.
Export elapsed14.140367s is **not** a recovery/downtime measurement.

This is a private partial image export on tmpfs, not durable custody and not an installation package.
It does not include the absent seventh image, missing neighbor source capsules, all runtime/interpreter
and helper dependencies, enrollment units/rules, qualified synthetic replacements, complete per-row
readbacks or executable whole-set recovery. Existing VM evidence tar is also still incomplete.
No artifact was published or represented as a fleet recovery kit.

Observed available space after preparation: OWNER data filesystem1346449408 bytes; root3350343680;
tmpfs14683107328. These are point-in-time observations, not reservations. Layer stream size is not
an independently measured runtime footprint, peak staging or mandatory business-storage reserve.
All three whole-set measurements remain unavailable; therefore intervention/storage preflight is
**REFUSED**, not waived using the old FC-only935MB estimate. No VM boot/full-set enrollment was started.
Current+one previous inactive-generation retention is not implemented/qualified. No cleanup/prune,
business-path deletion, legacy-layer deletion or removal of immutable failure/UNKNOWN evidence occurs.

## Disposition of190 stopped objects

Every current stopped ID has a private metadata reference, image availability, mount/backing mapping,
restart policy and writable-layer reference. All190 images exist in the current image store; only19
stopped objects happen to use one of the six exported roots. There are552 mount references, not552
unique business stores. **Metadata is copied; business data and writable layers are retained in place,
not independently archived.** Their root-level access/copy remains unqualified. No stopped object is
started, deleted or imported as legacy task/restart metadata into the fresh runtime.

Future supported route must be explicit selected-object API recreation from its exact image/config,
retained external backing plus separately preserved writable data, with the same resource-boundary
and readiness gates. It is a conditional procedure, not currently accepted reactivation for190 objects.
Missing archived data, opaque mounts, new empty same-named volumes or unknown effects refuse launch.
Reopening old shared Docker metadata/socket would bypass FC isolation and is NOT the recovery route.
Thus recovery of17 active objects would not by itself preserve availability of all207 Docker objects.

## Continuation of2ea85528: durable staging checkpoint

The new private root-filesystem directory `~/.local/share/fc-input-staging-20261128` is outside
all current207 container mount sources and the inspected system/user path units, installed units
and readable cron configuration. Root crontabs remain EACCES; this is not an exhaustive audit of
privileged automation. It is a new opaque-artifact directory, not a live source tree, watcher target
or enrollment location. No recovered input is executed or written to an existing bind path.

`scripts/stage_runtime_inputs.py` rejects overlapping activation paths, symlink aliases, reuse,
insufficient reserve, changed inputs, hash/size failures and time-budget overruns. Output is0600
under0700; failed copies are retained without a success receipt. Source remains untouched.
The helper requires explicit automation review for its CLI; it does not discover all launch paths.
The partial614546432-byte archive retains SHA256
`befe34826eb1dc073baa29e95f0ceb6b635d021eb13cb88ff892cc6440daf0fd`.
Copy readback compares every byte, hashes again and fsyncs file/directory. Fifteen original
inventory/reader/export receipts are copied with their own exact-byte receipts and source linkage.
Independent reader execution from `/`, without PYTHONPATH, revalidates all six roots/configs/layers.
The tmpfs original is retained. Free root space immediately after the archive copy:2741915648 bytes.
Preflight reserves2GiB plus256MiB for bounded evidence/source staging; this is NOT a measured runtime
footprint, peak recovery budget or required business-storage reserve. No prune or deletion occurs.

Tests:76 focused checks PASS (12 staging,19 contract/archive,45 unchanged Docker boundary),8.16s.
New preparation code only; unchanged VM/Android application acceptance is not rerun. Exact current
207 IDs match the previous accessible inventory; the root0600 predecessor is still unreadable.
Source reconstruction and its final matrix remain in progress at this checkpoint. Installation,
impact packet and fleet kit remain NOT READY. No version, installed artifact or public B change.

## Production impact packet and next step

Packet status: **NOT READY / no expanded production scope requested**. The impact remains all17
workloads, shared Docker/containerd management, and for a cold host transition the OWNER user session,
VPN/network clients, support, SSH, collectors and schedulers. No host/neighbor/owner-app/vault mutation,
production stop/reboot, interlock migration, schema install, release tag, catalog update or deploy occurs.
Installed Engine29.1.3 and FC image IDs remain as captured; client/public versions and B=false unchanged.
There is no production rollback to perform for this read-only preparation. Do not run the VM-only
recovery recipe on OWNER. Executable data-preserving whole-set recovery and interruption/reboot timing
remain required before a production window can be proposed; old101–133s FC results are not that budget.

**Single next engineering step:** reconstruct the unchanged pinned deployment input closure for
N01–N13: recover the13 original effective script inputs and the exact absent image forN10–N13 from
retained, identity-verified source/image archives, then resolve the original snapshot/backing identities
with authorized read access. No neighbor redesign or tag substitution. If those exact bytes cannot
be recovered, present that named incompatibility for an explicit scope decision, not a silent rebuild.
Once this input gate closes, the finite bridge/API implementation and offline full-set VM qualification
can proceed. The existing broken neighbor baseline is not repaired in production by this task.

## Accepted B and remaining modernization gates

B is an accepted technical candidate: automatic basic, authenticated metadata upload/sample/revoke,
panel projection and faults during actual IPv4/IPv6 AWG traffic stay accepted. Exactc39d5096 workflows
Client46164967375, phase046164967303, Linux46164967335, readiness46164967382 remain SUCCESS; these are
not new pending UX/upload/traffic/CI tasks. Accepted application recovery/new authority/independent IPC,
exact-image login/pages/cycles, replacement controller and next reboot also remain accepted in their scope.
Historical refusals remain evidence, not active NEXTs without new proof of a defect in that component.

Separate B release gates: ARM64 **basic-enabled runtime**; signed matching-package identity/state-preserving
upgrade; new-server-schema HA capture/restore; public processing-basis/store conditions; agreed rollout
API→collectors→panel→client. The unsigned Friends ARM64 basic=false artifact closes none of the first
two gates. Public/production B remains off; no queue expansion follows from this preparation.

Still later: RU/NL/OWNER all-writer capture, encrypted kit, independent kit verification, linked fleet
resume, custody and source-host-free restore. Mandatory final product outcome remains:
«Подготовил VPS → указал IP, доступ и роли → запустил ввод → получил проверенный активный узел».

## Verification and reproducible entrypoints

Use an environment installed from `control/requirements.lock` and `device_identity/requirements.lock`.
Final local result: **64 PASS /0 skips in8.13s**, including19 preparation/archive/network-refusal
cases and45 unchanged Docker admission/domain guards. `pip check` passes in the locked environment;
new documentation links and `git diff --check` pass. No native17-workload acceptance is inferred.
`python -m pytest -q tests/test_owner_runtime_contract.py tests/test_capture_docker.py tests/test_capture_docker_domain.py`
qualifies the offline reader/preparation and retained policy guards; it is not full17-workload acceptance.
Run `python -m scripts.owner_runtime_contract --inventory PRIVATE_ROOT --archive PRIVATE_IMAGE_TAR --out NEW_PRIVATE_JSON`.
The output parent must be private0700; files are0600/exclusive, no overwrite or secret values on stdout.
The independent reader is `python -m scripts.verify_runtime_images --archive PRIVATE_IMAGE_TAR --image sha256:EXACT_ID --out NEW_PRIVATE_JSON`
(repeat `--image` for each exact root). Both read images without loading/executing them and perform no cleanup.
