# Windows MESH session pilot

The Windows service runs MESH as a session of a separate worker process, `fc-mesh.exe`,
built from the accepted native closure. CI has no gateway that worker could reach, so the
packaged worker can only be asked for its version and refused its commands there. This
pilot gives the service a worker it can finish a connection with: a stand-in that speaks
the worker's two private pipe protocols and takes its packet path from the pinned Xray
TUN inbound, which sends everything to a local fixture.

What runs for real, on Windows, as LocalSystem:

- the verified launch of the worker in a job, with the fixed environment and folder;
- the framed pipes in both modes (`--materials-stdio`, `--stdio`);
- the access-material owner and its protected storage (DPAPI) across service restarts,
  with what each worker tells of the meetings for the next one;
- `MeshNetwork.ps1` on a Wintun adapter named `fcmesh0`: addresses, MTU, routes, DNS
  rule, and their removal;
- the session supervisor: stages, retries, reconnection, refusals, cancellation;
- the journal and the recovery after the service process is killed;
- what the pipe shows to the session's owner and to another account.

What does not run: any MESH transport. The stand-in proves nothing about the real
worker, about a gateway, or about the worker's own Wintun code. Routes and DNS are the
scoped test ones of the session broker build (`198.18.0.1/32`, `fd79:fc:1::1/128`,
`.fcmesh-ci.invalid`), never the default route. The stand-in is built only by the
`windows-mesh` workflow and is never packaged; the service accepts it only because the
session broker of this pilot is built with its SHA-256.

Files:

- `worker/main.go`: the stand-in. It reads `stand-in-plan.json` next to its executable
  (the service gives a worker no arguments and no environment of the caller) and appends
  what it was asked and what it did to `stand-in-log.jsonl`: sizes and its own nonce,
  never key material.
- `build.ps1 -Engine <pilot/windows-tcp/build.ps1 output> -Output <fresh folder>`: builds
  the stand-in, puts the pinned Xray and the signed Wintun next to it and prints the
  SHA-256 for `-p:MeshWorkerSha256=`.
- `session_check.py <session broker folder> <result.json>`: twelve steps through the
  service's pipe. Refuses to run outside GitHub Actions, with an existing service or
  store, or with MESH network settings already present.

Plan steps, one per start attempt: `ok`, `exit` (the process ends after accepting the
start, which is what the accepted worker does today when its dial is refused),
`hold` (never gets past connecting), `fail:CODE` (reports the failure before a packet path
exists), `lose:CODE` (reports it after the service has acknowledged its routes and before
the connection is established; the accepted worker's code there is `UNKNOWN`),
`drop:CODE` (reports it four seconds after the connection is established).
`materials` refuses the access-material refresh with a code, `delay_ms` makes it slow.

Before the service is involved, `clients/windows/Tests` runs the service's access-material
owner, pipes and supervisor against the stand-in (`FC_MESH_STAND_IN=<path>`), on any
platform. A failure there is the stand-in's; a failure only in `session_check.py` is
the service's or Windows'.

Whether the adapter is gone is asked the way the service's cleanup asks: `Get-NetAdapter`
from a process started for the question. A process that listed the adapter while it existed
kept listing it as Down for 30 and for 90 seconds after Windows had removed it (measured on
the GitHub Windows runner through .NET `NetworkInterface`); a process started later did not.
