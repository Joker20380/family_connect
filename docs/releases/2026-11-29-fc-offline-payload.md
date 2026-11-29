# FC-only offline payload — capacity/preparation checkpoint

**Capacity successor afterb09cb7d2:** the separately authorized cleanup is complete. LinuxData now has
21630189568 bytes available: both3036676096-byte assembly/contents and8388608000-byte offline install/boot
screens pass, leaving18593513472/13241581568 bytes. See the
[executed storage report](2026-11-29-build-storage.md#completed-expanded-cleanup-afterb09cb7d2).
The old refusal and preparation receipts below remain historical evidence, not current capacity blockers.
No package was assembled or installed in the cleanup iteration; dependency/installer/content/offline-use
gates remain open. Recheck capacity immediately before allocation. Do not rerun the old cleanup command:
its original refusal and the separate completed successor batches are preserved.

Continuation of `0299a55a2677002617e180b9863c4af1070d2f29`; application/native source remains
`dd50f5377727172b6da5cd1bffef43b808ffceb4`. **No installation package or offline execution PASS.**
The accepted VM, its reservation/backing and evidence were not opened for installation.
Its113.473881s/169.631979s continuation/ordinary-boot acceptances remain valid and separate.

## Verified existing inputs

The existing strict cleanup-successor reader verifies177 objects/3 selected FC/174 inactive;
historical207-object verification and UNKNOWN fields are not rewritten or reactivated. A fresh read-only
Docker snapshot matches all177 IDs, commands, configuration, normalized mounts/network attachments and
storage descriptors. Three FC remain healthy with unchanged StartedAt. No new privileged backing/IPC
observation is claimed, and no Docker mutation, host-service restart or VM launch occurred.

The existing OCI verifier re-reads the614546432-byte original export and verifies the three selected
linux/amd64 closures: roots/platform, manifest/config identities, blob hashes, layer diff IDs and shared
layers. Unique selected blobs occupy**186807552 bytes**. The519382528-byte uncompressed layer-stream sum
is **not** runtime footprint. A separate preparation reader re-hashes the selected blobs/source/base
inputs; this does not verify a newly assembled package.

| Role | Selected manifest SHA256 | Imported config SHA256 |
| --- | --- | --- |
| Publisher | `35158514371e2a321643dbfe4b64b9a87a9b85b32228a5184d2c95e3b8ac19e8` | `113bfda41d74bbda7b3cb173e4ad4eeda721a7e172b2b95980c8723e3e249c32` |
| Console | `3af9fbf95b36b33f1c0414ac41b84687f502391e311ff0bc35658cbf50da5cb1` | `c9033067845347fc8e5dbe7c3fe83f5402c3de6b6c04e4a9a6d1eca05dad10b5` |
| PostgreSQL | `7456ef82e5f5bc43d997f4781bbd7c0d6389bff397564649a356e206ba473aee` | `1bea307dfb3ee30541a7acf7de14b58bcd6948da98e5d31a04c627c4d35ec64b` |

PostgreSQL's selected manifest is beneath root
`18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73`.
Other roots equal their selected manifests, **not** their config IDs. A new importer must preserve this
mapping rather than require manifest/config equality across stores.

## A/B/C contract draft

This is a requirements/dependency projection, not a deployable manifest. Capsule hashes and native ELF
candidates are recorded privately. A host candidate is not substituted for an accepted guest component.

- **A — delivered software:** three image closures; dd50 application/lifecycle/ledger/deadline and
  cold-boot/AuthZ/cgroup helpers; accepted support worker/handoff/replacement/mailbox/collectors;
  Engine29.1.3/CLI/containerd/shim/runc/proxy/init; Python interpreter/stdlib/extensions/locked imports;
  units/timers/templates; verifier, install-existing-inputs/bootstrap/recovery/readback and instructions.
  Host dockerd matches the accepted binary hash. Other executable/Python environment bindings still
  need comparison with the accepted guest inventory before delivery; no accepted component was rebuilt.
- **B — proposed base OS:** narrow Ubuntu26.04 amd64/glibc ABI, systemd PID1/delegated cgroupv2, procfs,
  overlayfs/tmpfs, namespaces/bridge/veth/netfilter; systemctl, shell/coreutils/date, mount/util-linux,
  iproute2 and required iptables/nft path. Observed ELF edges include loader/glibc, libsystemd,
  libseccomp, libnftables+mnl+nftnl+xtables/jansson/gmp; Python libm/zlib/expat and extension dependencies.
  Exact versions/ABI checks remain pending. No apt/pip/pull/download fallback or implicit OS dependency.
- **C — external inputs:** existing PostgreSQL cluster/ABI/ownership; console native state, capture
  gates, aliases, publisher token reference and all accepted binds; support persistent store/key and
  collector credential/config references; explicit target mappings, UID/GID/access and quiescent prestate.
  Missing inputs must refuse before mutation. Working credentials/HA key/old authority/boot/PID bindings/
  capture lease are not software payload. `application_prepare.py`, `seed_demo` and `vm-reader` remain
  lab-only; no demo substitution or automatic enrollment of inactive objects.

Concrete remaining rows: accepted **`/opt/basic-python` interpreter/venv/native closure**, installed
units' complete ExecStart/ExecStartPre/WorkingDirectory/environment references, and a fresh existing-input
installer. The lab arming script reads an existing `/opt/fc-application`; it is **not** that installer.
These gaps are recorded rather than masked by reuse of the populated accepted VM.

## Separate export/packing/verification capacity

LinuxData `/mnt/data`: ext4, UUID`555f6113-dfe5-4df8-9ce4-7ea92be8c1b3` verified. Initial free2684837888
bytes; independent preparation readback2676584448 bytes. No cross-filesystem sum or old VM preflight reuse.

One bounded proposed sequence uses a directory package, relocated on the same filesystem for the separate
reader, without a second extracted tree/archive. A new overlay would use the existing **clean Ubuntu OS
base**, SHA256`7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9`, not any accepted/failed
FC disk. Only the finished package would be shared read-only, with external egress disabled and no
checkout/capsule/prior image store/origin share. No disk exists for this plan. The clean base's prerequisites
and absence of FC state still require verification before launch.

| Stage | Concurrent additions, bytes | Total with reserve |
| --- | --- | ---: |
| Direct assembly | package805306368 + scratch16777216 + ancillary67108864 |3036676096|
| Relocated contents/dependency reader | same directory and bounded streaming scratch |3036676096|
| Isolated install/application acceptance + ordinary boot | package805306368 + overlay5368709120 + ancillary67108864 |8388608000|

Each total includes preparation reserve2147483648 **once**. Peak is the maximum, not the sum of stages.
Existing archives/capsules/OS base are read in place. Image import and installed software are inside
the guest overlay, not additional host allocations. These are enforced planning ceilings, **not measured
finished-payload size or installation peak**. A dependency closure exceeding a ceiling refuses before
allocation and requires a new calculation.

Guest allocation caps: two generations at1792MiB each, installed native/Python/support512MiB,
OS writes256MiB, synthetic data128MiB, evidence64MiB, QCOW metadata128MiB. Total4898947072 bytes,
plus469762048 cap headroom within5GiB. Separately require512MiB guest free/24GiB virtual capacity.
Prior measured generations1734606848/1734553600 motivate the ceiling, not a fresh-install guarantee.
Keep-size reservation, RO backing/QMP, RLIMIT_FSIZE and CORE=0 are mandatory. This is not a portable backup.

**Capacity FAIL:**8388608000 required versus2676584448 available: **5712023552 bytes missing**.
No package/export/import/stand started; actual new installation peak remains unmeasured.

## Finite authorized cleanup: prepared, not applied

Reviewed exact cohort under `state-client-build/linux-candidate-l032-20261025`:
`build-1`, `build-2`, `build-3`, `build-4`, `build-final-1`, `build-final-2`.
Only54 generated staging files at least1MiB qualify, each byte-identical to a named member of its retained
final `.deb`. Allocated total**1201872896 bytes**. All final DEB/AppImage/tar hashes match delivery receipts;
12792 retained files/symlinks (including sources, JSON, logs/receipts) independently verify. No whole build
tree, JNI locator, AVD, LocalHistory, dependency environment, Docker object or VM payload is selected.

A pinned helper was offered through a separate local Ptyxis/sudo terminal. Local sudo exited without
running the helper: no deletion intent/result. The idle wrapper was closed; **no delayed deletion remains**.
No password was collected. Root-wide current process/reference checks therefore remain unpassed;
all54 candidates remain. Actual cleanup/free-space gain: **zero**, not the potential1.20GB.

Owner-local retry of this exact batch (refuses current consumers/drift):

```sh
bash /mnt/data/fc-lab-storage-20261129/results/offline-payload-20261129/cleanup-local.sh
```

Even full nominal reclamation leaves at least**4510150656 bytes missing**, before new evidence/background
writes. One concrete continuation is the same bounded plan with this authenticated batch **plus5GiB
additional free LinuxData capacity**, checked afresh. That is a capacity requirement, not permission to
reclaim protected data. No broader audit/cleanup, repartitioning or reservation reduction is attempted.

## Evidence and next gate

Private root:`/mnt/data/fc-lab-storage-20261129/results/offline-payload-20261129`.
`input-sizing.private.json`, `images-readback.private.json`, `successor-readback.private.json`,
`payload-contract-draft.private.json`, `capacity-plan.private.json`, the exact cleanup manifest,
`local-authentication.private.json` and `preparation-independent.private.json` distinguish the claims.
The independent reader verifies **existing inputs and arithmetic**, not a new package.
The finite preparation snapshot contains20 files/8225310 bytes; its separate index reader passes,
index SHA256`a5e7e8672da4ca853cdd373a18961b3f2f48f2fd28fe8c001ca0fec74c21a581`.
Bounded allocated-size reconnaissance retains EACCES records as unknown, not deletion candidates.

No repository application/assembler/installer code changed; no unchanged runtime/Android/B CI repeated.
Private Python preparation helpers compile; docs receive whitespace/link checks. Source pins,
accepted VM results and historical failed operations remain unchanged.

**Single NEXT:** satisfy the8388608000-byte LinuxData gate (including the pending authenticated finite
batch), then close the enumerated dependency rows and implement/verify the real payload. Package contents
verification, offline install/use and its application acceptance remain **not run**. Production impact/
installation, encrypted fleet kit/custody/linked resume/source-host-free business restore, HA-02 and
onboarding retain separate acceptance gates.

Final result: «Подготовил VPS → указал IP, доступ и роли → запустил ввод → получил проверенный активный узел».
