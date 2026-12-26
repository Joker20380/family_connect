# Review before the next MESH gateway — 26 December 2026

Task `MESH-GATEWAY-20261226`, selected by the owner: «давай приступим к анализу того кода что прислал сотрудник и начнем
внедрять». **REVIEWED and BUILT; NOT INSTALLED.** Both NLs still run the gateway `ecd2654e…` from `ac7eab6d`.

## What was read

| Change | Result |
| --- | --- |
| PR 118 and 120, МТС Линк first and Telemost in reserve | No blocking error found. Nothing changes for people until the operator names a meeting |
| `MESH-UPLOAD-20261225`, search for the speed of `packets` | No blocking error found. The mode is off on the servers |
| PR 121, the first answer through Telemost | No blocking error found. This is the part that people get from the gateway at once |
| PR 119, look of the Android application | Read for behaviour: colours, layout, the choice of the protocol in the simple mode. The logic of the VPN is not touched. Not merged, its CI was running |

Two small things for the employee, neither stops the installation:

- `readPackets` counts a voice once for each incoming track. If the service gives the track of somebody who left to
  somebody new, the new one is not noticed, and the first answer waits as before. Only the mode `packets` is concerned.
- `TestEndOfTheConnection` of `carrier/mtslink` has a limit of 2 s and failed once in 20 runs on `main` under load.

## Build and tests

| What | Value |
| --- | --- |
| Source | `13bddab3da7163c80cb6014ce7314318d4a57f0a`; `carrier/` of `main` after the merge `32e97a09` is the same |
| Build | Go 1.26.1, CGO 1, `-trimpath -buildvcs=false`, no tags; two builds byte-equal |
| Program | `b5a54183ca971048b39709861f1cab539bd9dc74fed6a25068eef116b04d733f` |

CI of the pull request is green. The whole suite of `carrier/telemost` with the race detector passes in a clean container with
one network card. On the owner's laptop itself three of its tests fail, in the same way with the installed source: the machine has more
than twenty Docker bridges.

Before the installation: the strict check of all three nodes PASS at 06:18 UTC, and every option of the NL2 unit is known to the
new program. Tools: `/mnt/data/family-connect-work/mesh-rollout-20261226/ops`.

## Order of the installation

1. NL2, then the client check: login, HTTPS, DNS, exit, one session kept.
2. After the next scheduled renewal and a day without an exit by itself, NL1.
3. МТС Линк only after a separate account, a standing meeting and a measurement.

Rollback is the previous program and its four files, by `window.py NLx pause`, `transition_run.py NLx rollback`, `window.py NLx resume`.

## Route of MESH

The fifth successor `recovery-20261226-055043-7289f383` was installed at 05:51 to 05:53 UTC by another session on the owner's laptop, final readback
PASS. **The route ends on 27 December at 05:39:59 UTC, 06:39:59 in Brussels.** This replaces the end of 26 December 13:09:59 UTC in
the [record of the stop](2026-12-26-mesh-expired-material.md).
Private files: `/mnt/data/family-connect-work/owner-successor-20261226T0555Z/`.
