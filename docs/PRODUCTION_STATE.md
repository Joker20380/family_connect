# Production state — current verified facts

Last strict production observation: **10 December 2026,17:47:25UTC**.
Latest real traffic sample: **18:09:09UTC**. Development observation: **19:58UTC**.
Historical evidence below retains its own timestamp; source changes are not deployments.

## Source, installation and applications

- LinuxData worktree `dad9`; branch `feature/device-technical-metadata-20261115`.
  Latest remote-verified executable before this checkpoint:
  `0c591f18d140db2dd4fd99ba16ec9c2e7110e682` (native executable pin correction).
  This checkpoint adds explicit proof-based host RPC reconciliation and its qualification.
- Source-only receiver gate: three independent kernels, actual native registration/paid
  enforcement/revocation, automatic clean-boot qualification, old-writer refusal and explicit
  SIGKILL/reboot recovery through restricted signed SSH pass. Kernel-n takes136.738s;
  actual RPC history crosses four boundaries with24 active records.192 regressions plus
  19 final outbound checks pass. This is NOT canonical authority transfer acceptance.
- Installed renewal source on all participants remains
  `e9fd31754bdf50c95842a1644f86ddb328b839ec1e0c9454daf08d3e9d17f0cc`.
  Full installed application-version inventory is still pending. No production changes here.
- Public artifacts checked13:09UTC: Android126/sequence9, Linux0.2.11/sequence9,
  Windows0.2.16/sequence12. Catalog expiry:14February2027 /25December2026 /31January2027.
- Prepared, NOT published: signed Android127 APK SHA256
  `9f4a17f3a27b23eb8e004ef651b3557dc0c8666e62dc7db61e7ded692e90fecc`;
  Linux0.2.12/package0.2.12~ci.preview.1 (six files); Windows unsigned0.2.17.
  Saved artifacts/b6e63b2c platform CI are verified; no re-sign, catalog change or identity reset.
- CI observed19:55UTC:0c591f18 Android48632090647 SUCCESS; phase048632090652 and
  Linux48632090622 running. Earlier fdd26baf native48623038161 succeeds; its phase0 failure
  at the interpreter pin-builder is reproduced and corrected. New code needs exact-SHA CI.

## Actual roles and continuity

| Role | Actual responsibility | Remaining dependency |
| --- | --- | --- |
| RU | Sole current authority/writer/signer and old-client API | NL still uses its control state |
| OWNER | Existing SSH forwarding/login launcher | Laptop, login, SSH-agent and home network |
| NL1 | MESH gateway, AWG/TCP; inactive migration material | Not admitted as production authority |
| NL2 | MESH gateway, AWG/TCP | RU/OWNER maintenance |

OWNER route `recovery-20261207-120248-7f4c1fd3` expires **14December12:02:48UTC**.
No automatic extension exists. The permanent login launcher does not make the laptop optional.
By **13December12:00UTC**, without accepted production admission, prepare a NEW bounded
continuity operation, verify it independently and define cleanup. Never edit old expiry/grants.

The owner excludes investigation/recovery of RU client AWG/TCP stops; their proposed cause
is unverified. Only bounded authority/renewal supervision remains necessary for NL continuity.
No broad journal scans, production experiments or working-consumer restarts during development.

## Latest genuine scheduled renewal

- Operation `scheduled-1796924668-a9c72abedcb9b182`, natural timer17:44:28UTC.
- Strict17:47:25 readback: **COMMITTED / CLEANED on RU, NL1, NL2 / no operation owners**.
- CRL/floor **27549**, matching SHA256
  `a5e7d93b1f5b8dc9cae5de6a98c4b9e8eb6347d7ed3c506fb6192ee08a3216cd`.
- Leaf/CRL expiry **10December21:45:09UTC**; due approximately**20:15:09UTC**.
  Directories valid until21:45:40/42UTC; authority until16January2027 22:36:48UTC.
- Bootstrap resumed17:45:40/42UTC. Actual AWG/TCP, paid-watch and server-load units active
  at readback. This is real renewal, not NOOP, but it still requires RU/OWNER.
- Existing single-instance bounded observer PID46642 is armed20:00–21:00UTC,120s polling,
  with this operation as baseline. No future PASS is claimed. Private prefix
  `mesh-migration-20261210/renewal-watch-2000`; do not duplicate or replay an operation.
  Strict previous receipt: `renewal-watch-1730-verified.private.json` in the same private root.

## Actual traffic and downtime

- Earlier13:12/13:13 and15:05 native identity/auth/4HTTPS/3DNS/expected-egress passes are
  historical, not evidence against later failures.
- Eight serialized17:38–17:45 samples: NL1 passes auth but2/4 HTTPS before renewal; NL2
  passes full matrices before renewal. Both fresh attempts fail during the offline barrier.
  Probe CPU quota differed from earlier checks; root cause is not inferred.
- Original probe without CPU quota: NL1 full PASS17:48:29UTC; NL2 auth then protocol
  rejection17:48:52UTC. One bounded NL2 follow-up passes the full matrix18:09:09UTC with
  unchanged accepted binary/identity and no restart. Failed samples remain retained.
- Latest point-in-time traffic passes on both NL; continuity remains **PARTIAL**. Offline
  renewal quiesces consumers; exact maximum simultaneous outage, persistent connections
  and uninterrupted API availability are not established. No zero-downtime claim.
- No physical Android acceptance. Existing identity/key bytes are preserved. Fresh panel,
  subscriptions/support and full old-client backward compatibility remain to be qualified.

## Public HTTPS

Actual NL1 certificate renewal12:02:08–12:02:15UTC changed the disk certificate, IP SAN
185.10.158.212, expiry**17December03:03:41UTC**, fingerprint
`2bf86f5b893afb5cd0a4f2a842b71f0bb898011780d449f99f79ef3db77a0836`.
Next observed timer window11December00:02:40UTC. Normal API8443 is not installed/accepted;
disk renewal does not prove its served certificate/reload. Numeric-IP TLS verification remains on.

## Gates and one next step

**NEXT: full canonical physical closure/capture/admission composition and normal scheduler/API
integration.** Receiver boundary evidence uses a bounded fixture issuer, not a canonical
capture/permit. Required gates include actual HTTP/receiver/PAM/PID1/cohort closure, complete
delivered state, exclusive authority claim, normal API/chat/scheduler, fresh backup/restore,
client compatibility and final CI. Do not execute production CLOSE before those gates.

Preserve accepted isolated1259 (082cbbd0) including real scheduled renewal and restart;
isolated1832 remains UNKNOWN, never replayed or reopened. Synthetic100,801-request soaks and
10,081-cycle history checks are accelerated equivalents, **not seven production days**.
New explicit reconciliation proves already completed host-v2 activation only; it cannot
erase unproven effects or reinterpret the historical v1 operation. After a first successor
write, RU must remain fenced and recovery must be forward from current NL1 state.

**Production autonomy is NOT achieved. Do not switch the laptop off for a week.**
Nearest credential event: due20:15:09UTC today, verified expiry21:45:09UTC.
LinuxData free11GiB at19:55UTC; no further large qualification without capacity review.
Remote free-space observations (~5.2GiB RU/~34GiB NL1/~35GiB NL2) are historical.

Details: [10December evidence](releases/2026-12-10-mesh-migration.md),
[operator procedure](operators/mesh-control-nl-migration.md),
[client handoff](releases/2026-12-04-mesh-client-handoff.md),
[retained operations](releases/2026-12-05-mesh-full-composition.md).
