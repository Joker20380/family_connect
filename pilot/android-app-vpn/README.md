# Per-app Android routing fixture

This directory is exclusively a synthetic, disposable-emulator fixture. Alpha
and Beta are separate APKs/UIDs. They issue their own default-network DNS and
certificate-verified HTTPS requests; neither shell traffic nor two requests from
the VPN owner count as independent application routing.

`fixture.py` starts a real pinned AWG userspace peer and pinned Xray REALITY peer,
plus distinct direct and VPN TLS responders. Its CA/key are generated per run.
Only the CA in `probe-assets/` belongs in probe APKs. Never pass the entire output
directory as `fcProbeAssets`. The static WG/REALITY keys and UUID in these sources
are test-only and have no production authority. No production profiles are used.

Routing no longer depends on an external answer for `example.com`. Every probe
uses `InetAddress.getAllByName(nonce + ".routing.test")` with the unchanged eight-second
deadline, from the same Alpha/Beta UID. The disposable emulator's physical DNS
destination10.0.2.3 is redirected only for UDP queries containing the DNS wire suffix
`.routing.test`, to a loopback responder; DIRECT answers
198.18.0.1/fd79:fc::2 are distinct from VPN198.19.1.1/fd79:fc::1. VPN DNS1.1.1.1 is
not redirected. Nonce names prevent cache hits from substituting for a query.
Guest private DNS is explicitly off for this controlled fixture, with prestate and
owned-rule cleanup receipts; the original setting is restored even after refusal.
Host/production DNS is never changed. This is system-resolver/UID routing acceptance,
not external DNS availability or private-DNS qualification. Public names and TCP DNS
connections keep their original destination: a TCP-only guest resolver is not qualified by
this fixture and must fail the positive routing assertion rather than obtain a fallback PASS.
The host responder's UDP/TCP wire handling is tested separately. Matching a TCP SYN by a later
query's bytes cannot safely scope DNAT, so there is deliberately no broad TCP redirection.
This avoids changing Android's public NetworkMonitor answers. Both positive DIRECT
and VPN assertions remain mandatory. Refused cleanup cannot publish a PASS.

The retained API35 outside-VPN packet trace proves external NXDOMAIN replies to
the same Beta UID's A/AAAA requests; it does **not** explain the earlier API28
8001ms timeout. Original external-resolver artifacts remain separate. The existing
bounded failure-time activity/input/logcat diagnostics also preserve a later ANR
without treating one successful rerun as its explanation.

The MESH policy test invokes the production owned-TUN attachment and uses the
REALITY carrier behind it. This proves Android application selection and guard
replacement, **not MESH wire, cold-entry, readiness or provider qualification**.
Auto tests run its real AWG/TCP handoff and native carrier DNS health, with a
debug-only lost-carrier trigger. They do not fake routing results.

Private outputs, emulator images, generated native code, keys, probes, APKs and
screenshots stay outside Git. Run one emulator at a time under the repository's
shared qualification lock; the owner's host requires KVM/NVIDIA rendering.

The dedicated instrumentation class is `AppVpnRuntimeTest`, enabled only with
`fc_app_vpn=true`. It rejects physical devices. The ordinary historical lifecycle
suite does not silently count this opt-in class as routing acceptance.

Implementation and acceptance are still in progress; see the dated task report.
