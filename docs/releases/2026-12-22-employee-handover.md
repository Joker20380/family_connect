# 22 December 2026 — employee task handover

Task `HANDOVER-20261222`: documentation-only preparation requested by the owner.
Package: [handover](../handover/README.md). Recipient, task selection and access dates
remain unassigned; H1/H2/H3 are proposals, not started implementation or deployment.

## Baseline and observations

- Initial `main` clean at `57214f063056b38a2806bf07e3d3b00117d5cffb`;
  remote main readback matched at22December10:45UTC. Other registered worktrees
  retained; owner-production-contract branch separately inspected, not merged.
- GitHub read-only API: public, personal User owner, default main; open-PR search
  returned no entries. This does not exclude parallel uncommitted/local work.
- Trusted-HTTPS HEAD checks22December10:45:45UTC: Android126 APK200/50478496,
  Windows0.2.16 installer200/49955605, Linux0.2.11 archive200/82897 bytes.
  Digests/versions/sequences read from tracked catalogs, not freshly downloaded
  payload/signature verification. Invitation/discovery not requalified.
- Server installed assertions are explicitly attributed to21December rollback,
  OWNER and MESH reports. No SSH, admin login, diagnostics collection or phone action.
  RU baseline aggregatee9fd3175 and NL binary70e6c0fc are not Git HEAD evidence.
- Main Android source still labels126 but includes unbuilt underlay changes;
  published/last observed owner126 unchanged. Other beta128 source work is not
  an installed release. Server relay activation/cutover remain NOT_RUN in latest
  main receipt; R2 identification/completion not newly established.

## Scope and gates

Five linked documents provide source state, bounded task cards, dev/test/production
separation, declared tool versions, clean-cache commands, least-privilege access,
secrets/offboarding and agent brief. Closed owner navigation stays under ignored
`state-client-build/handover-20261222/OWNER_ONLY.md`, without secret values.
No raw evidence, source capsules, VM/CAS archives, profiles, DB or keys are copied.

Package link validation: six new Markdown documents,37 links, zero errors;
three modified navigation/state documents,1177 links, zero errors.
`git diff --check` and staged whitespace checks pass. The local companion is
confirmed ignored and mode0600 under a0700 directory. Staged publication guard:
4171 index entries, zero blocked files; staged paths/diff reviewed, docs only.
No product suite/build is claimed for a documentation-only
change. Fresh install/JVM/Go/APK/physical onboarding on the employee machine is NOT_RUN.
The host PATH lacks Java/Gradle/Go; system pytest9.0.2 is not lockfile9.1.1.

## Versions, rollout and rollback

No versions, tags, binaries, invitations/catalogs, policy, permissions, server units,
OWNER/agent, keys or DB changed. Public Android126/catalog9, Windows0.2.16/catalog12
and Linux0.2.11/catalog9 remain the documented release baselines, not fresh installed
platform acceptance. Source commit/push is documentation delivery only.
Rollback: ordinary reviewed revert of this documentation commit if required; no
production rollback or state restore applies. Underlay delivery/physical gates,
MESH latency incident, HA/relay uncertainty and retained protected evidence remain.

Owner actions: choose recipient/task/base, confirm fork/CI and reviewer, resolve any
conditional private channel, reserve a new version only for H2, then separately
authorize physical/signing/deployment gates if needed. No invitations or secrets
are issued before those decisions.

## AWG TCP follow-up — owner-requested task

Later22December owner requests an employee task to resolve AWG/TCP failure in Russia:
both work in the owner's network, and server blocking has been excluded by the owner.
Source baseline for this addition: clean main0251ab4f. These are attributed owner
observations; this turn does not repeat host/provider/network checks or infer a
country-wide result. Selective VPN protocol filtering/DPI is a hypothesis, not an
established cause. Historical21December missing device emission/flow attribution
is preserved rather than rewritten as proof of blocking.

Added priority H4 / `AWG-TCP-RU-20261222`: exact failed/control baseline, attributed
bidirectional observation, correction in the demonstrated component, real DNS/HTTPS/
expected egress/continuity/reconnect acceptance for both modes in the affected network.
An analysis report or MESH workaround alone is not completion. Updated all five handover
documents with conditional owner-run field evidence, access boundaries, local fixture
entrypoints and conflicts with Android work. H1–H3 remain proposals; H4 is requested,
but recipient and windows are pending and implementation has not started.

No tests against production or devices, captures, grants, signing, version/config changes
or deployment. Previously recorded public/installed baselines are not reverified here.
Documentation-only validation: nine changed documents /1227 links, zero link/anchor
errors; whitespace passes. Staged publication guard checks4171 entries with zero
blocked files; reviewed diff contains documentation only. No product test/build
PASS claimed. Rollback is a normal
documentation revert, not restoration of production state. Remaining owner inputs:
assignee, affected/control client versions and networks/operator, selected node, tester
consent and bounded windows; private-channel setup only if evidence must be shared.

## Laptop management hypothesis — owner clarification

Later22December the owner clarifies that only AWG/TCP fail in the affected Russian
network and asks whether the laptop is blocked. This is a question and field report,
not evidence of filtering or an independently measured MESH success. Source/document
review at4533ed6e separates the ordinary client-to-NL VPN path from management.

The [OWNER incident](2026-12-21-owner-transport-incident.md#ru-forwarding-and-current-consumers)
documents HTTP/registration consumers using RU-to-OWNER-to-NL transport. The
[latest recovery](2026-12-22-service-restoration.md) records configuration503→200
and actual TCP traffic on both NLs; those are historical checks, not fresh health.
Current source `deploy/friends/access-api.py` performs gateway registration before
returning a configuration. Thus a management failure can prevent configuration
delivery even when engines run. A previously cached working profile elsewhere
does not exclude that failure. Once a valid profile is available, direct VPN
handshake/data failure needs its own client/server evidence; it does not identify
the laptop or prove DPI. Existing MESH renewal dependence is a separate known risk.

The owner subsequently identifies the symptom as failure to obtain configuration
or the server list. This prioritizes provisioning diagnosis; the UI description
does not identify the exact endpoint, HTTP status or failing hop. Missing evidence
is client-to-API request outcome versus server-side registration failure, correlated
to the affected device. H4 dependencies and field acceptance
remain unchanged; implementation/live windows have not started. No SSH, device
action, capture, service restart, deployment, key/DB/policy or version change.
Recorded public Android0.1.18-beta126/catalog9, Linux0.2.11/catalog9,
Windows0.2.16/catalog12 and owner Linux0.2.12~l03.2.13 are unchanged and not reverified.
Validation is documentation content/links/whitespace and staged publication review;
no application tests or new availability PASS. Delivery is documentation only;
rollback is an ordinary documentation revert, with no production rollback.
