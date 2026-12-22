# VPN reliability, diagnostics and measured performance — 22 December 2026

## Selected work and initial checkpoint

**VPN-RELIABILITY-20261222 / VR-0: STARTED, not accepted or released.**
Owner supplied [this specification](../vpn-reliability-spec-2026-12-22.ru.md) and asked
to begin. The copied document preserves its original bytes. Its reference baseline is
`7190c84d`; actual initial main is `3f2e541d`. Existing untracked
`deploy/friends/ssh-admission/` and `scripts/qualify_ssh_admission.py` are separate work
and remain untouched. No subagents are used.

First dependency is continuity before the existing OWNER deadline23December12:59:59UTC
(transport13:00UTC; an HTTP consumer may stop30seconds earlier). The supplied local-time
deadline must not obscure this exact recorded UTC bound. Fresh local systemd observation
confirms current OWNER active/running, PID2175096, zero restarts. This is process evidence,
not fresh remote admission, certificate renewal or traffic acceptance.

The retained22December expired-material recovery wrapper cannot be replayed against a
working predecessor. Check applicability of the retained live-successor procedure, create
a distinct finite plan with fresh prestate and keep the original deadline/cleanup intact.
No deadline, certificate, access policy, private key or customer identity is changed at
this initial checkpoint. No production effect has yet occurred.

## Completion gates and outstanding decisions

1. VR-0: independently verify the new finite deadline, configuration from both gateways,
   authenticated MESH renewal and actual AWG/TCP/MESH DNS/HTTPS/egress. Keep failures;
   active units or a configuration200 are insufficient.
2. VR-1: implement the specified cache, Auto, connection truth and diagnostic contracts
   with regressions that demonstrate the original failures; include required Android CI.
   Baseline throughput and time-to-DNS require the specified real phone/network matrix.
3. VR-2: field qualification in the affected Russian network and dual-underlay delivery;
   VR-3: approved permanent custody and bounded server recovery/monitoring/fallback;
   VR-4: one measured performance change at a time; VR-5: new ingress only after evidence.

Owner decisions still needed at their dependent gates: permanent service-key location,
affected-network test device/operator/person, maximum cached-configuration age, second
hosting budget and unused Android version. The current finite procedure's maximum24-hour
window is preserved; no permanent-management acceptance is inferred from renewal.

## Versions, validation and recovery

Recorded distribution remains Android0.1.18-beta126/catalog9, Linux0.2.11/catalog9,
Windows0.2.16/catalog12; owner Linux0.2.12~l03.2.13. These are existing recorded versions,
not a fresh download/device verification. No build, installation, public distribution,
invitation link, catalog, release signature or release tag changes at this checkpoint.

Initial validation: source/specification comparison, current task/dependency review,
local OWNER process read; documentation/link/whitespace and staged publication checks.
Application/native/platform and live data acceptance have not yet run for this task.
This documentation checkpoint rolls back by ordinary Git revert, with no production
rollback. Operational continuation must retain prestate, single-use intents and receipts;
uncertain effects require independent reconciliation, never replay or blind rollback.
Private state, source capsules, test profiles and raw evidence stay outside Git.
