# NL connectivity incident — 2 December 2026

Status: **NOT RECOVERED**, observation10:40–10:56UTC. Owner reports both NL nodes
unusable, missing load and failed connections, then requests urgent restoration.
This interrupts the planned support-only collector-profile qualification.27fa DONE,
component arming PASS and prior isolated support recovery scopes remain unchanged.

## Established facts

- Both current NL hosts respond to existing pinned SSH from OWNER. Independent
  TCP443 connects succeed in22/14ms. AWG/TCP/watch/load services run. This does not
  prove an authenticated user tunnel or every user's reachability.
- NL1 local load sample is12s old; NL2 sample5s old. RU HTTPS public load endpoint
  passes ordinary certificate validation and returns200, with only RU and an empty
  `nodes` map. Missing NL data is real, not a display-only explanation.
- RU→bothNL22/443 and bothNL→RU22/443/8443 time out. RU routes use the existing
  ens3 gateway. NL1 fail2ban has no banned addresses. Inspected host firewall rules
  do not establish a matching RU/NL drop; no firewall was disabled or modified.
- A simultaneous bounded header-only observation sees repeated RU TCP SYNs toward
  NL1:22 and no matching arrival at NL1. The precise upstream filtering/routing
  actor remains UNKNOWN. This does not establish a provider-wide or all-user block.
- A second line-buffered NL1 capture10:54:26–10:54:51UTC brackets a timed-out RU
  connection10:54:33–10:54:38UTC, again without matching SYN arrival. ICMP succeeds
  in both directions at≈45ms,2/2 packets each. TCP MTR retains its limited replies;
  nonresponsive intermediate routers are not themselves proof of the dropping hop.
  NL eth0 shows no attached XDP or ingress/egress tc filter; ordinary routes remain.
- Both installed gateway certificates and CRLs were issued05:26:51UTC and expired
  **09:26:51UTC**. Authority certificates remain valid until16January2027. NL1's
  bootstrap completes its four-hour process window, then fails immediate restarts;
  by09:30 it reaches start-rate limiting. The generic `bootstrap broker stopped`
  message does not independently prove its internal exception. NL2's process is
  still running; running does not make expired credentials acceptable.
- RU credential-renewal and paid-reconciliation services fail while their timers
  remain active. Node watcher receipts are fresh, but cached central decisions are
  approximately4.5hours old; the single observed cohort lease on each node expired.
  Other noncohort records remain present. No permissions, floors or expiry changed.
- RU also shows severe concurrent I/O pressure (full avg60≈75.59%) and memory
  pressure. This is retained as a separate availability risk, not proof of the
  inter-host packet loss cause. No disk cleanup, resource-limit change or reboot.

## Recovery boundary

No production recovery, deployment, restart, capture, support authority transfer or
new credentials have been performed. All observations use existing pinned SSH;
the initial NL2 default-known-hosts refusal is not bypassed: the established
inventory-known-hosts file supplies its already-approved pin.

The immediate technical prerequisite is restoration of the ordinary direct RU↔NL
TCP path. **Owner explicitly rejects emergency bypasses.** The suggested OWNER
relay was never installed and is not an authorized NEXT. No new listener, SSH
configuration, copied key, alternate route or firewall exception is introduced.

RIPE records identify RU allocation`RU-SPRINTHOST-RU-20180322` and NL allocation
`NL-INTERRACKS-20121120`; this does not establish the NL retail vendor. No usable
hosting-management connector was found; mail connector is not connected. Do not
claim a provider ticket was sent or a provider-side policy inspected.

After the hosting network restores the direct path, verify the existing restricted
load/management channels with the existing pins. Ordinary scheduled renewal must use its current
serialized controller and retained journals, not a copied old operator operation or
manual profile/CRL edits. Fail closed on an unresolved operation. After renewal,
independently check both installed leaf/CRL validity, bootstrap publications,
central decision renewal and fresh public NL samples. A working relay/load display
alone is not user VPN acceptance. Preserve all original failures. There is no
deployed change to roll back in this diagnostic checkpoint.

The existing renewal entry point is the installed
`family-connect-credential-renewal.service` invoking
`/var/lib/fc-profile-control/mesh-serialization-ea1bfc9/run_serialized_renewal.py`
with the retained mesh2 runtime/configuration. It has not been manually invoked.
No failed/completed HA support operation is reopened; support mailbox recovery is
not part of this incident's proposed normal-path recovery.

## Exact hosting escalation, prepared but NOT SENT

Please investigate direct TCP filtering between RU VPS`185.251.89.19` and NL
VPSs`185.10.158.212`/`185.10.158.196` on2December2026,10:40–10:56UTC. RU→NL ports22
and443 time out; NL→RU22/443/8443 also time out. ICMP works both ways,≈45ms. These
hosts are independently reachable by pinned SSH from the operator network. RU
packet capture shows outbound SYNs; simultaneous NL1 capture sees no arrival.
No matching host firewall/XDP/tc block was found. Please check upstream ACL,
anti-DDoS/security filtering and routing for these exact addresses and restore
normal direct TCP reachability without changing VPS addresses or credentials.
The interruption prevents monitoring and scheduled credential renewal. Retained
bounded MTR and header-only observations are available; no keys or user records
are needed for the network investigation.

## Evidence and source

Private bounded observations, scripts and raw journals:
`/mnt/data/fc-lab-storage-20261129/results/nl-incident-20261202T1041/`.
No message, private key, individual device record or profile is committed.
Inspection source is feature checkpoint`cee9bdbb`, runtime`cf9acc39`; production
runtime remains unchanged. This documentation change requires only link/scope and
whitespace validation, not a new historical application/arming/27fa test campaign.
