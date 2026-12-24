# MESH gateway from main on NL2 — 24 December 2026

Task `MESH-ROLLOUT-20261224`, step 1, approved by the owner («если CI зелёный, ставь на NL2»). **NL2 runs the gateway
built from `main`. NL1 still runs the frame fix of 23 December and follows after a day.** No application changed.

## Why not the merge

The recipe of the rollout page gave 36 conflicts on the real production source. That source forked in November and held
older versions of 52 files. The gateway is now built from `main`, which got the three things of its own that the servers
use (PR 77): `--chat-services` with `--chat-api-target`, `--seed-rotate-after`, and P1 for the devices named in
`speed-target` and `speed-targets`. Not carried over: `mux-counters` and `rtp-pacing` (off on the servers),
`--research-*`, the event `session_profile` and the application receipts of `FC_FATAL_RECEIPT_DIR`.

## Build and checks before

| What | Value |
| --- | --- |
| Source | `ac7eab6dd3f1a8fdc981cc830cc670e5a770643b`, same `carrier/` after the merge `24e7f27a` |
| Build | Go 1.26.1, CGO 1, `-trimpath -buildvcs=false`, no tags; two builds byte-equal |
| Program | `ecd2654e88b943c74732b99d19cdb5e6164571d06f5054f7ffa6becde3f61c00` |
| Path | `/usr/local/lib/fc-profile-tools/main-ac7eab6d/gateway` |

CI of `ac7eab6d` is green. The first run on `4e0cfaef` failed: a contract test reads the text of the stream limit, and the
new field stood before it; the order was changed, not the test. `TestMeetingOfMTSLink` is unstable, on unchanged `main` as
well (2 of 15 runs); that path is switched off.

## Installation on NL2

Renewal timers held 17:28:06 to 17:28:13 UTC with automatic resume. Four files changed as on 23 December: locator, node
configuration, snapshot configuration and the path in the unit. The gateway started 17:28:09 UTC and went back to its
earlier shared room (`bootstrap_seed_rejoined`). AWG, TCP and paid-watch kept their processes.

The first strict check at 17:28:20 refused `CURRENT_DIRECTORY_MISMATCH:NL2`, because the RU server had not yet fetched the
new directory; the normal synchronisation did so and the check passed within half a minute.

The unchanged earlier client through the new gateway, 17:29 to 17:30 UTC: login, 4 of 4 HTTPS, 3 of 3 DNS, exit through
NL2, then 18 of 18 requests in the same session.

## First renewal and first real session

The scheduled renewal `scheduled-1798134781-2c26769d55efd98c` stopped the gateway 17:53:32 and started it 17:54:09 UTC; strict
check `COMMITTED_CLEANED_CURRENT` on all nodes, zero restarts. The gateway went back to both of its earlier rooms. The same
client check at 17:56 passed again: 4 of 4, 3 of 3, 18 of 18.

A device that is not the test client had a session from 17:36 to 17:53 with about 53 MB towards it, ended only by the planned
stop. `turnc ERROR ... CreatePermission` in the log is not new: both servers had it with the earlier program since 22 December.

## Not checked

A phone, chat inside the tunnel, many devices at once, P1 (NL2 has no such setting) and a Russian network.

## Rollback

`/root/fc-mesh-main-ac7eab6d-20261224` on NL2 holds the earlier versions of the four files; the earlier program stays at
`/usr/local/lib/fc-profile-tools/frame-8216779f/gateway`. On the owner laptop, in
`/mnt/data/family-connect-work/mesh-rollout-20261224/ops`: `python3 window.py NL2 pause`, `python3 transition_run.py NL2
rollback`, `python3 window.py NL2 resume`. Names of a window are used once, so a second one needs a new name.

## For the next route successor

The node configuration of NL2 and its program have new SHA256. The next successor must take `transition_main.py` from the
directory above in place of `transition.py`, and its `final_read.py` must expect `ecd2654e…` on NL2 (and on NL1 once
installed) instead of `3730ca99…`. With the old files its strict check refuses NL2.
