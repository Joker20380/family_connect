# MESH gateway from main on NL2 and NL1 — 24 and 25 December 2026

Task `MESH-ROLLOUT-20261224`, step 1, approved by the owner («если CI зелёный, ставь на NL2»). **Both NLs run the
gateway built from `main`: NL2 since 24 December 17:28 UTC, [NL1 since 25 December 17:41 UTC](#nl1-25-december).** No
application changed.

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

## NL1, 25 December

Condition of the owner-approved plan: a healthy day on NL2. From 24 December 17:28 to 25 December 17:37 UTC the gateway on NL2
was started ten times, each time by the installation or a scheduled renewal; no exit by itself, zero automatic restarts, strict
check PASS. Only five device sessions, the test client included, passed through it, so this is weak evidence about load. In the
same day the earlier program on NL1 ended by itself once, at 11:02:53 UTC with exit status 1; the cause is open.

| UTC | Step |
| --- | --- |
| 17:38 | Strict check PASS, 8055 s of headroom, tools bound to the [current route](2026-12-25-owner-successor-4.md) |
| 17:40 | Program staged, same SHA256; all options of the NL1 unit are known to it |
| 17:41:10 to 17:41:20 | Timers held, four files changed, gateway started, timers resumed |
| 17:41:22 | Independent readback PASS; AWG, TCP and paid-watch kept their processes |
| 17:41:29 | Strict check on all nodes PASS |
| 17:41:35 to 17:43:25 | Unchanged earlier client: login, 4 of 4 HTTPS, 3 of 3 DNS, exit through NL1, then 18 of 18 requests in the same session |

First scheduled renewal with the new gateway on both NLs: `scheduled-1798223935-34dfe235e9701d3f`, committed by 18:40:20 UTC,
strict check PASS, CRL 27677, certificate until 22:39:33 UTC. NL1 started again 18:40:02 UTC, zero automatic restarts. In its
first hour NL1 logged ten device logins, the test client included.

New node configuration of NL1: SHA256 `711f78f48f9162635bf2a929be83d2d2426fa812dca9c5a67d65527b2a8f5204`. Sessions of NL1 were
cut once by the installation, as a scheduled renewal does.

**Separate, not caused by this work:** at 16:38:31 UTC paid-watch hit its 12 s watchdog on both NLs in the same second, an hour
before the installation. The [self-recovery](2026-12-24-owner-successor-3.md) brought AWG and TCP back within 24 s on NL1
and 38 s on NL2; MESH kept running. The cause, probably shared storage of the hosting provider, is still open.

## Not checked

A phone, chat inside the tunnel, many devices at once, P1 and a Russian network.

## Rollback

`/root/fc-mesh-main-ac7eab6d-20261224` on each NL holds the earlier versions of the four files; the earlier program stays at
`/usr/local/lib/fc-profile-tools/frame-8216779f/gateway`. On the owner laptop, in
`/mnt/data/family-connect-work/mesh-rollout-20261224/ops`: `python3 window.py NL2 pause`, `python3 transition_run.py NL2
rollback`, `python3 window.py NL2 resume`; the same with NL1. Names of a window are used once, so a second one needs a new name.

## For the next route successor

The node configuration of NL2 and its program have new SHA256. The next successor must take `transition_main.py` from the
directory above in place of `transition.py`, and its `final_read.py` must expect `ecd2654e…` on NL2 (and on NL1 once
installed) instead of `3730ca99…`. With the old files its strict check refuses the node. Since 25 December 17:41 UTC the new values hold for
both NLs; `transition_main.py` reads the NL1 receipt by itself, `final_read.py` of the fourth successor must be changed for NL1.
