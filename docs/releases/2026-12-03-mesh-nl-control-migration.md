# NL1 MESH control relocation — preparation checkpoint,3 December2026

**Active control remains RU; no production ownership transfer.** New owner direction selects an
existing NL, not a new VPS or another unchanged RU↔NL network experiment. Starting feature is
`5b16033347c30568821ac200dc1adc6d3cf0f5f5`; main and support75 remain untouched.
[Migration/state/writer manifest](../operators/mesh-control-nl-migration.md).

## Fresh state and selected target

13:51UTC strict-pinned reads confirm operation `scheduled-1796298731-99c7f354ed37cb1b`
COMMITTED, independently verified CLEANED archives on all3, no current owners. Floor27499 and
leaf/CRL15:52:40UTC remain valid; authorities expire16January2027 22:36:48UTC. Directories validate,
gateways remain on their11:53 invocations without restart. OWNER invocation
`0cdcc70a1afc4f4db98c94aabc41b959` remains active, Restart=no, stop16:44:59UTC/permission16:45UTC.
Next natural due is still expected around14:37UTC, not a forced operation or an accepted future PASS.

**Selected target: NL1 185.10.158.212.** Ubuntu26.04.1/Python3.14.4 and resolved interpreter SHA
`52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41` match RU's installed runtime.
Two CPUs, available RAM1,190,516KiB, free disk35,292,745,728bytes; measured load0.87/0.72/0.76.
Current Family Connect cgroups report oom/oom_kill0. This is current-cgroup evidence, not proof of no
historical OOM. NL2 has more free RAM/disk but a different Python3.12.3/Ubuntu24.04.5 baseline; NL1
avoids an unnecessary interpreter/dependency migration. Production API co-location remains unqualified.

## Authenticated server-only RPC qualification

At14:11UTC NL1 executes real source/role/operation-bound restricted RPC against **both NL1 and NL2**
using the preserved RPC key and existing strict final host pins, without RU or OWNER as carrier.
Invocation `6651f23c0ce54c658d62fca05acedb8e`, UID/GID0, ProtectSystem=strict,
ProtectHome=yes, PrivateTmp=yes, NoNewPrivileges=yes, AF_INET/INET6/UNIX; only dedicated probe state
writable. Renewal's actual10min start/90s stop bounds are retained. The bounded unit completes0 in
19.520s, peak17MiB. `inspect` and `public-gateway` pass, including a new SSH connection after an
intentionally terminated response stream; pre/post inspect hashes match. Wrong source is rejected
with RPC_RESPONSE_BINDING. Mutation RPC count is **zero**; this does not qualify loss after a business
effect or production writer transfer. No broad management key or firewall permission was introduced.

NL1's own forced-command grant was temporarily extended only for its exact source IP with16:45UTC
expiry, then restored byte-for-byte. NL2's existing restricted grant already permits this route.
Only a root-private copy of existing RPC credentials and two pinned runtime modules was staged under
`/var/lib/fc-mesh-control-move-20261203-1351`; no authority/private signer/registry was copied there.
The first both-node harness kept RemainAfterExit and its waiter timed out: terminal exit0/read-only
state was reconciled, its own unit stopped and exact grant restored before the corrected qualification.
Original failed harness outputs are preserved; they are not reported as network failures.

Private evidence: `/home/joker/.local/state/fc-mesh-control-move-20261203-1351`.
Other retained read-only failures: symlink rejected by the capacity helper; bounded RU journal timeout;
one RU SSH readback timeout; optional missing RU family-restricted account lookup. No service restart
or unsafe recovery was applied in response. Corrected NL capacity read uses current cgroup counters.

## Client candidate and remaining gates

Implemented source-bound **NL1 endpoint** for Android Friends API/load, desktop Friends API/load,
chat HTTP request identity and readiness relay. TLS verification, proof semantics, identities, caches,
floors, redirect refusal and no replay are preserved. No new discovery/cryptography mechanism.
Android127 is a **source candidate**, not signed/installed/public. Public126/catalog9 is immutable.
Exact previous Android UI/native source guards remain checked through the narrow reversible endpoint
projection; accepted code is not replaced by an old main snapshot.

98 focused Python checks PASS;96 adjacent client/readiness checks PASS (overlapping selections, not
194 unique tests). Platform CI, signed packages, NL1 public TLS/API, full-state fencing/transfer and
co-located production writers are **PENDING**. Existing release clients cannot be silently redirected.
Current owner phone has no ADB connection; no install or fresh native user-path acceptance is claimed.

**Next:** qualify the NL1 client-delivery and single-writer transfer boundary before changing ownership.
Do not disable current RU/OWNER maintenance merely because the NL-to-NL read-only path passed.
Natural due after migration, OWNER-off maintenance and both full native tests remain mandatory.
Historical NL1 HTTPS failures/NL2 EOF, original UNKNOWN and all earlier acceptances remain in scope.

## Client packaging follow-up,14:25UTC

Source checkpoint `4b306f455f73392c3a47c67610aa33f520d8b2e5` is pushed and remote-verified.
CI47124762924 exposed a real new closure omission: Linux bundle imported the new endpoint module
without packaging it. Both explicit Linux package manifests now include `control_endpoint.py`, with
an isolated bundle-import regression.91 focused package/endpoint/owner/readiness/vector checks PASS
using the locked environment plus the matching system GI bindings. Initial local environments lacking
GI or LXMF failed distinctly; no dependency failure is called a product PASS.

Android readiness wire47124763120 and Windows control conformance47124763151 PASS on4b306f45.
Desktop Auto47124763003 refuses48 existing Android106 carrier-source mismatches; these carrier inputs
and reference manifests are unchanged by this endpoint change. That refusal is preserved, not waived
by modifying accepted hashes. Platform build/release gates remain pending; nothing is signed/published.
The legacy readiness installer accepts a three-file closure and is not applicable unchanged to the
new endpoint-dependent relay. Any new server package must explicitly include that dependency.
