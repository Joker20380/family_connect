# Existing RU management delivery — hosting access checkpoint,3 December2026

## Result and scope

From feature `5f8960fdf5f030aaf4babe9195df454ed20da25e`, **no autonomous RU→NL maintenance path
accepted**. Fresh read-only preflight12:37–12:39UTC confirms valid material and functioning OWNER-based
maintenance. The supplied access does not include verified provider-network administration. No concrete
provider configuration defect is established, so no network mutation is justified or performed.
No TCP/reverse/UDP/host-firewall/TC/XDP repeat, new tunnel, consumer switch, TTL/clock change, forced
renewal, operation replay, service restart or provider message. Main and support-only75 are untouched.

[Immutable sanitized receipt](2026-12-03-mesh-hosting-access.receipt.json), SHA256
`71cdb1f3b9c25a9bf7e1aa89cc047e36697eb3cba1b199295674f2c8a5f6a52e`.
Private readbacks and checksums remain under `/home/joker/.local/state/fc-mesh-hosting-20261203-1236`;
credentials, profiles, raw service/environment output and signed private state are not published.

## Fresh operational boundary

- Latest real due remains invocation `432b608cdc074570aeb2790a10d530cb`, operation
  `scheduled-1796298731-99c7f354ed37cb1b`, committed11:53:22UTC through OWNER. Fresh coordinator
  readback is COMMITTED/commit_decided; all3 latest terminal manifests verify CLEANED. Current state
  contains only completed ledger/lock, no owner/plan/reconciliation/start intent. Archived start
  intents remain evidence, not current unfinished work. No completed operation is replayed.
- Leaf/CRL expire **3December15:52:40UTC /16:52:40Brussels**. CRL/floor27499, authority signature
  and existing profiles verify; authority/issuer valid until **16January2027 22:36:48UTC**.
-12:37 invocation `8b5ce44891354319a39816c99733537f` emits **NOOP** at12:37:22.590952UTC,
  systemd result success/exit0. Do not attach the previous operation ID as a newly created NOOP
  operation or call it another renewal. The actual coordinator transaction remains the11:52 one.
- NL1 directory issued11:53:12.309989069UTC/expires15:53:09.770100551UTC; NL2 issued
  11:53:14.216980464UTC/expires15:53:12.043477205UTC. Current signatures/material validate and
  source/installed directory digests match on RU/NL. Repeated natural directory-sync invocations
  emit DIRECTORIES_SYNCED, latest observed `11c79f61afdc4d389534884ee4c73a1c`12:38:38UTC.
- RU HTTP reader invocation `1ab1bd20fd6f43019a9473a386bcae18`, NL1 gateway
  `fde24b4c649c4e339271a5a99554d467`, NL2 gateway `aa224f5df9ab43e98aa096ad9020d204`
  remain active with NRestarts0; no diagnostic restart was used.
- Public load HTTPS200 twice,12:38:45 and12:39:20UTC. Both observed_at values advance:
  NL1 20.1%→18.5% (latest age11s), NL2 9.3%→13.0% (age7s); reason=null.
- Installed route packages/dependencies/permissions and load's actual mounted socket inodes verify.
  Effective units NeedDaemonReload=no; lightweight fc-load UID994/GID982 mapping unchanged,
  CPUQuota50ms/s=5%, MemoryMax100663296=96MiB, existing6s call bound retained. No replacement
  by a heavy root adapter. No new sandbox qualification is claimed for a nonexistent server route.

**Traffic limits:** this readback does not repeat full native tests or establish current user stability.
The unchanged12:04 NL1 HTTPS0/4 failure after verified TLS and12:07 diagnostic-only full PASS both remain;
NL2 last unchanged12:05 full PASS does not close its historical unexpected EOF. See the
[preceding evidence](2026-12-03-mesh-ru-management-udp.md). Management repair cannot substitute for
separate authentication/4HTTPS/3DNS/egress acceptance on each NL. Initial outage cause stays UNKNOWN.

## Finite continuity, not autonomous maintenance

OWNER unit `fc-mesh-owner-control-continuity-20261203-1045.service` remains running under invocation
`0cdcc70a1afc4f4db98c94aabc41b959`, PID1402791, NRestarts0. It started10:49:30UTC;
RuntimeMax5h55m29s plans stop **16:44:59UTC**. Route configs and exactly owned grants expire
**16:45:00UTC /17:45Brussels**. No permission extension or background reconnect was added.

**Restart=no:** a lost forward does not restart automatically. New renewal/directory/load SSH work
will fail; current MESH credentials do not expire solely because SSH forwarding is lost. Subsequent
stale load/catalogs and eventual expiry remain real risks. Keeping the laptop powered on is insufficient.
Do not blindly restart the old relative-RuntimeMax unit across its absolute authorization boundary.

Renewal remains enabled/active, OnBoot120s/OnUnitActive900s/Accuracy10s; directory remains
OnBoot30s/OnUnitInactive30s/Accuracy1s. No own holds. Observed NextElapse renewal12:52:12UTC and
directory12:39:08UTC. Due threshold opens14:22:40UTC; first eligible poll expected around14:37UTC,
**PENDING**, not forced or accepted in advance. The current finite path covers that expected poll.

Before16:45UTC, while that permission is valid, inspect the real due result and, if provider repair is
still blocked, perform a separately recorded bounded continuation using the accepted
[guarded continuity procedure](2026-12-03-mesh-morning-renewal-continuity.md). Preserve fresh prestate,
wait current oneshots, check ownership, apply exact new permission bindings, independently read back,
restore timers and retire only owned superseded grants. This checkpoint installs no future watcher or
automatic extension and cannot guarantee unattended continuity beyond16:45. OWNER-off is not safe yet.

## Missing hosting boundary and exact next action

Bounded supplied-access inventory: current inventory/strict pins, public enrollment and exact private
registration-permit schema, local application credential **names/scope only**, configured environment
variable names and relevant connector discovery. `control_plane/README.md` documents the local
operator login as a Family Connect console account, not hosting. The signed NL2 enrollment names
trainhosting/amsterdam but grants enrollment actions, not provider firewall/API authority. Provider
connector search returned unrelated services; none was installed or used. No browser cookies,
password stores, unrelated accounts/mail or guessed login/API endpoints were examined.

Result: **no already supplied authenticated panel/API/session with the required provider scope was
found or verified**. This bounded result is not proof that the owner has no hosting account. Provider
ACL/events/vNIC/vSwitch/additional-address inventory is therefore **NOT READ**, not PASS or absent.
RIPE allocation labels do not establish retail-account ownership or responsibility for the drop.

Use the [ready unsent request](2026-12-02-mesh-transport-boundary.md#hosting-access-handoff--3december1244utc)
with the exact51871/UDP peers and12:06:05.288564–12:06:43.346336UTC window. Needed actor is the
**hosting network/NOC for the actual RU/NL accounts**, or an explicitly supplied authorized panel/API
URL, account/project/server IDs and secure existing-access reference. NL2's enrollment names
TrainHosting; RU/NL1 retail-account identification remains for the actual account owner, not guessed.
No request sent. No specific provider-rule edit can be safely prescribed without that observation.

**One NEXT:** repair/observe the measured existing RU guest-egress→NL guest-ingress boundary through
that authorized provider interface/operator. New probe only after a concrete change or a coordinated
window with additional observation. Then qualify bidirectional loss/recovery, a supported isolated
management tunnel, all3 real-sandbox consumers, guarded OWNER-off migration, automatic fresh
directory/load, natural COMMITTED/CLEANED due/no owners and both full native paths. The
[service-relay contract](../operators/mesh-service-relay-contract.md) remains fallback, not procurement.

## Checks and preservation

Read-only node validators PASS, dependency/socket checks PASS, advancing public load PASS. No
production files changed; there is no new installed candidate or production rollback to perform.
Documentation/JSON/relative links/whitespace and evidence checksums checked for this checkpoint.
`git diff 6aae8014..5f8960fd` contains only documentation, so accepted phase0 **47094742227 SUCCESS**
applies to unchanged runtime/test/CI inputs only. The new phase0 **47105015536/5f8960fd remains
in_progress** at12:43:23UTC, not reported green. Prior HTTP-transition failure remains separate/UNKNOWN.
No full historical suite or VM is started for this documentation/access-boundary change. Original
receipts, network captures, failures, main, support75 and queued HA/application acceptance remain intact.
