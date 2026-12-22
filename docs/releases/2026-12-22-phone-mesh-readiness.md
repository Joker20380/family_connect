# Phone MESH readiness recovery — 22 December 2026

**WIFI_ONLY_RECOVERY / OWNER_CONFIRMED; permanent dual-network correction remains open.**
Owner reported that MESH did not connect on the phone after laptop cleanup. Fresh diagnosis
found working gateway/control paths and stale phone readiness. Following one requested
Wi-Fi-only NL1 attempt, the server accepted fresh readiness and the owner confirmed
“Подключилось”. No server repair, application deployment or registration reset was needed.

## Diagnosis and attribution

Started with clean `main` at `e6db3dc1`, after completed cleanup. Read current STATUS/PLAN,
relevant recovery reports, architecture and Android transport/code-map documentation.
No attached ADB device was available. Owner explicitly enabled online diagnostics and
provided the current Support ID. That ID resolved to the previously verified owner
registration; its raw value, device identifiers, reports and session data stay outside Git.

Fresh pinned RU/NL1/NL2 reads at18:22 UTC show active gateway/control paths, successful
scheduled renewal/directory services and existing OWNER sockets. The current transaction
remains COMMITTED/CLEANED; strict verifier passes, all43 local pins match, leaf/CRL27650
remain valid until20:06:32 UTC. This is not the earlier expired-material/server outage.

One existing-test-identity public MESH attempt per node obtains fresh readiness200 and
passes native import, Family authentication, DNS3/3, HTTPS4/4 and expected NL egress.
Both native probes exit0 and identity keys remain unchanged. No administrative data tunnel,
route change, registration reset or retry-until-PASS. This bounded success does not close
prior sustained-latency or physical-phone gates.

The original result wrapper recognized only `fleet_probe_egress`, while NL2 emitted
`mesh2_probe_egress` with `expected_ams2_egress=true`, verified end-site TLS and HTTP200.
It therefore incorrectly marked NL2 egress absent and exited1. The failed assessment is
retained; a separate assessment of the existing raw events corrects that reporting error.
No second probe was used to obtain this result.

For the exact owner registration:

- Last available online snapshot sampled/received **18:23:53 UTC**: beta126, WIFI,
  DISCONNECTED, NOT_READY, capture closed, terminal reason UNKNOWN, no session tag.
  This snapshot cannot identify the failed carrier/DNS request or prove a chosen underlay.
- Last prior readiness fetch **07:21:17**, READY ACK07:21:18; its material expired
  **10:38:05 UTC**. No current cached certificate row existed at initial inspection.
  Native current grant, trust and directory validation passed; missing cached issuance
  alone is not a revoked registration or a reason to synthesize a replacement identity.
- The first read-only helper assumed a certificate row and stopped on `None`; its corrected
  bounded reader recorded absence explicitly. This was an observer failure, not a server
  mutation or a demonstrated production exception.

## Phone recovery and limits

Requested exactly one practical workaround check: mobile data off, Wi-Fi retained,
Amsterdam1 selected, MESH Connect, foreground application. Owner reports **connected**.
Server observations independently show challenge18:26:37, fetch **18:26:38**, ACK
**18:26:39 UTC**, beta126, import READY, provisioning/bootstrap PRESENT_VALID,
`orchestrator_usable=true`, failure_reason NONE. The current recipient certificate is now
present and valid until20:06:32; all12 native grant/trust/directory/certificate signature,
recipient, key, family/revision/role and non-revocation checks pass. Private keys remain
on their existing hosts/devices; only established functional verification was performed.

The final online read still returns the18:23:53 snapshot. No fresh phone session tag,
traffic counters or gateway-session correlation was obtained. Connection success is
therefore attributed to the owner's explicit report plus fresh server readiness, not to
that older DISCONNECTED snapshot or the separate test identity's traffic.

The [known Android underlay defect and source candidate](2026-12-22-android-underlay-selection.md)
remain relevant: published126 may select cellular despite available Wi-Fi. This incident
adds a successful Wi-Fi-only workaround observation, not packet-level proof of which
request failed originally. The candidate is **source-only**; no new APK was built,
signed, installed or published. Keep mobile data disabled while using this Wi-Fi workaround.
A permanent fix still needs a new immutable version, applicable Android/native CI and
physical dual-network/handoff validation. No automatic release is started by this incident.

## Preservation, evidence and completion

No server restart, code/configuration/policy change, device reset or database restore.
Paid/deny enforcement, OWNER and current server runtimes remain in place.
Normal phone readiness is the only observed new recipient issuance; no authority-wide
renewal was forced. Android remains0.1.18-beta126/126; installed Linux0.2.12~l03.2.13 and
public catalogs/artifacts are unchanged. Existing sustained MESH latency and finite OWNER
management deadlines remain open as recorded in STATUS/PLAN.

Private readbacks and retained failures are in
`/mnt/data/family-connect-work/mesh-incident-20261222T182215Z/`, outside Git. Only the exact
consented device snapshot was queried; no persistent diagnostic collector was started.
Reader/probe processes exited. Owner can now disable online diagnostics; phone-side disable
has not been independently confirmed. No server/code rollback is necessary; reversing
Wi-Fi-only settings may re-expose the uncorrected installed dual-network behavior.

Applicable checks: live read-only/native and bounded client checks above, documentation
links/content/whitespace and staged public-source guard. No source test suite or release
qualification is claimed. Immediate phone connection workaround is accepted by the owner;
permanent dual-network correction and sustained/field acceptance remain separate open gates.
