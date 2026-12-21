# FC-SERVER-AUTONOMY-CLOSURE-R1 — server transport component

## Decision and result

Started21December08:59UTC from clean4f9a3cdcaf7928aeb8e4f7a99940fecce709339d in the existing
worktree/session; no delegation. Decision map recorded in PLAN within the first30minutes.
Laptop independence is NOT achieved in production. A concrete missing component is implemented
and qualified: finite server-owned transport service with no agent/login dependency, restricted
remote grants, controlled reconnect, absolute expiry and actual process cleanup.

Minimal selected path retains RU coordinator/signer/authoritative state. Existing NL1 is a candidate
relay location, not a proven network route. The14-file installed candidate closure independently hashes
to e286fc429f14b270b370af0bb1308aa1b8a13916f11c4634ca9e056d07d08575. Static call audit:
runtime_controller → production_transport.SshNode.call → snapshot_command → /usr/bin/ssh;
no R2 import. Actual invocation→serializer binding is separately covered by retained installed
runtime14 acceptance. This audit is not fresh live admission. NL baseline remains
e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc.

The existing NL1 authority-transfer implementation requires closure/capture/delivery/target admission.
Those effects are unnecessary to replace an outer transport while inner RPC/signing state stays RU.
R2 remains NOT_ACCEPTED; its proof reuse, freshness and no-replay guards were not edited or bypassed.
No attempt was made to optimize1347 evaluations/23.018057s producer as an autonomy prerequisite.

## SOURCE and isolated systemd/SSH result

New files: server_relay_service.py, qualify_server_relay.py, server_relay_runtime.py and addressed
tests. Existing frozen/server_control sources, runtime14, serializers, pins and production units are
unchanged. See [component contract](../operators/server-relay-service.md) for executable scope.
50 source tests pass:26 new cases plus24 existing server-control regression cases.

Final fixture07 uses actual systemd259.9 system manager and SSH on the existing pinned base,
network-none, disposable keys only, no production connections/mutations. It proves:

- Enabled system service with exact UID/GID/hardening and independently read effective ExecStart.
  Poisoned manager SSH_AUTH_SOCK is absent from the actual child; no laptop/OWNER socket is mounted.
- Two real remote-forward listeners deliver SSH banners. Actual session/local-forward and foreign
  source requests using the test key are denied. This is transport acceptance, not credential RPC PASS.
- SSH child death and supervisor death both remove the old child and reconnect only the transport,
  with changed InvocationID and unchanged absolute expiry; RPC submissions0.
- Stop reaps the child and removes both listeners. Expiry returns78 without restart; restarting the
  expired config refuses without opening listeners. Wrong key/pin/config/source/custody/symlink,
  wrong target and port collision fail without successful transport acceptance.
- Fresh container system-manager boot starts the enabled service without user login, retaining config
  hash and expiry. Same host kernel/boot, one namespace and shared fixture destination are explicit
  differences from real server reboot, independent hosts and production inner authentication.

Measured component boundaries, not R2 speedups:

| Observation | Result |
| --- | ---: |
| Enable/start → both banner readbacks | 0.585169s |
| Child death → reconnect including configured10s backoff | 10.394605s |
| Absolute expiry → stopped/listeners absent observed | 0.132148s |
| Credential RPC submissions | 0 |

Actual journal contains child exits/reaping and SERVICE_STOP/LEASE_EXPIRED. Final service cleanup
checks no child/listeners. Fixture container is stopped PID0/exit130 and removed; exit130 is not
reported as a successful service transaction. Fixture01–03 setup refusals remain retained: wrong
systemd executable path, missing explicit group, and restrictive umask on public source parent.
Corrected only fixture setup and repeated on fresh state. Intermediate successful04–06 results are
not substituted for final07. No large historical suite, parser rerun, image build or VM occurred.

## R2 timing boundary correction

Executable transition.verify_journal constrains effect_at before admission expiry for stages through
SWITCH_CONSUMERS; fresh_boundary enforces original admission on those stages. Collection,
authorization, prerequisites and all modifying pre-switch work remain inside the original120s.
After timely proven SWITCH, independent VERIFY_BINDINGS/RESTORE_OWN_TIMERS use their own fresh
observations and switch proof; the contract does not impose120s on the entire shutdown/cleanup.
147.418176s is the failed executor return, not successful collect→actual SWITCH. Subtracting120
from that total does not yield a precise required optimization. Historical observed late QUALIFY
effect remains invalid; full login/drain/SWITCH/confirmation costs remain UNKNOWN. No old receipt,
timestamp, effect or UNKNOWN was changed or continued.

## Next qualification and production boundary

The exact-source component bundle is reviewable and executable for isolated requalification.
Private review-package-v1/manifest.json SHA256:
ede9762ce1e551c2a3acc2277a2b0a647ff0a936f85a0b97093457a313d3f21e.
Seven source/test inputs are sealed; launcher409ea46764bb4c1e7fd001d58ca88df02e9eea23db432af0cf37bda9dd20a672,
runner546ddfe74f7a711ea5c277eeb814691e0f8ba86020bec1a65e6e16d9f85b1d80,
fixture99151b25562448c3d5125c5e35911b21247dc0fd3d4bde493ac02bb35d230ed8.
Both final commands.json commands run successfully from that sealed source tree, including a fresh
network-none system-manager fixture; package-command-results.json retains exit0/0. Generated isolated
unit/config hashes and absolute expiries are historical fixture inputs, not production admission.
Production deployment remains NO_GO: no qualified current NL1 service-namespace network legs,
new transport identity/grants, egress policy or independent alert delivery. Existing server_control_ssh
does not support HTTP registration, and finite HTTP/carrier deadlines cannot be widened implicitly.
Four production-only consumer bindings/admission and actual OWNER-unavailable issuance/client/
registration/control acceptance remain required before cutover. This is a concrete integration gap,
not evidence that authority must move or that another R2 VM would prove autonomy.

Next effect proposal is only staging/qualifying a dedicated server transport identity and two owned
listeners with unchanged consumers, exact source/pins/preimages, short initial lease and independently
observed cleanup. It is NOT authorized for application by this component receipt. Exact new key,
host/resource/custody and network measurements must complete that plan first; no fabricated inputs
or production install commands are supplied. Lifecycle cap31days is a design constraint; named
rotation/independent seven-day alert and <=24h overlap still need actual qualification.

## Production and preservation

No production commands/mutations were run in this source block. Last verified production result
remains21December08:23:57 strict, scheduled-1797841354-d11d70a55fc6d7a0/CRL27640,
COMMITTED/CLEANED3/3. Material expiry12:23:03/due10:53:03UTC; OWNER22December07:53:59,
HTTP07:53:30, grants07:54:00, organizational cutoff05:53:59. No due was crossed while qualifying
this component, so no unnecessary remote polling/manual renewal or observer replay was performed.
Separate NL1 client08:00:25 predates that issuance. NL2 trafficFAIL and historical observer UNKNOWN
remain unchanged. Finite continuity is not laptop-off acceptance.

Private evidence: /mnt/data/family-connect-work/server-autonomy-20261221T0859Z.
Shared base/toolchain reused; each own container is stopped and removed. Authority, previous
UNKNOWN images, CAS chains, receipts, pins and running production dependencies are untouched.
No LinuxData load is moved to root; the existing Docker engine uses only small temporary overlays,
largest25,710,592B, removed with each own container. No global prune or new large images.
Root free7,350,517,760→7,341,367,296B/inodes8,554,221→8,554,178; LinuxData
13,906,411,520→13,905,387,520B/inodes18,523,260→18,523,081. These filesystem deltas include
background writes, not just this task. Own retained evidence occupies844KiB before its compact
registry. No >1GiB task growth. Component requalification budget: existing base, <=64MiB temporary
overlay and <=16MiB evidence, with1GiB free reserve on each filesystem; no full-image reservation.
Any future KVM still needs its separate authorization/forecast and unchanged post-image >12GiB gate.
Completed containers and their disposable keys are removed; small source-test files and bounded
failure/readback receipts remain with the sealed package for reproducibility. No unrelated cleanup.
