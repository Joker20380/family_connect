using System.Security.Cryptography;

namespace FamilyConnect;

// The worker process in --stdio mode. One process serves one session attempt.
internal interface IMeshWorker
{
    Task<MeshWorkerReply> Start(MeshIdentity materials, byte[] readiness, string? meetings, long attempt, long budget, int underlying);
    Task<MeshWorkerReply> Call(string action);
    // Stops the session and confirms that the process is gone; throws if it cannot.
    Task Close();
}

// Everything the session needs from the operating system, so the rules below can be
// exercised without Windows, a network or a worker.
internal interface IMeshPlatform
{
    TimeSpan Now { get; }
    Task Delay(TimeSpan time, CancellationToken token);
    // Refuses conflicting network settings and returns the physical uplink's interface index.
    Task<int> Prepare(CancellationToken token);
    bool Usable(int underlying);
    IMeshWorker Launch();
    // Address, routes and DNS of the worker's fcmesh0 adapter; Detach is idempotent.
    Task Attach(CancellationToken token);
    Task Detach();
}

// One user Connect of MESH: prepares access material, runs the worker, configures the
// tunnel after the worker's packet path is ready and reconnects after transient failures.
// Stages and failure codes follow the Linux service (clients/linux/mesh_service.py), except
// ROUTING_INTERRUPTED: setting routes takes seconds on Windows, long enough to lose a session in.
internal sealed class MeshSupervisor
{
    internal const int Attempts = 5;
    internal static readonly TimeSpan Startup = TimeSpan.FromSeconds(200), Routing = TimeSpan.FromSeconds(35);
    // How long an established session waits for the computer to get a network again.
    internal static readonly TimeSpan Offline = TimeSpan.FromMinutes(5);
    // A pause that overran by more than this was a sleeping computer, not a slow timer.
    static readonly TimeSpan Slept = TimeSpan.FromSeconds(30);
    static readonly HashSet<string> Transient = new(StringComparer.Ordinal)
    {
        "DEADLINE", "NETWORK_TIMEOUT", "NETWORK_ERROR", "EOF", "IO_CLOSED", "RELIABLE_CLOSED", "REMOTE_RESET",
        "RELIABLE_EXHAUSTED", "WORKER_EXITED", "UNDERLAY_UNAVAILABLE", "UNDERLAY_CHANGED", "HEALTH_UNAVAILABLE",
        "CHALLENGE_TIMEOUT", "CHALLENGE_TEMPORARY_SERVER_FAILURE", "FETCH_TEMPORARY_SERVER_FAILURE", "FETCH_NETWORK_FAILURE",
        // Named here, not by the worker: a session that ended while its routes were being set.
        "ROUTING_INTERRUPTED"
    };

    readonly IMeshPlatform platform;
    readonly MeshMaterials owner;
    readonly object gate = new();
    string state = "pending";
    string? error, detail, notice;
    // Access material must come from the gateway until a refresh has succeeded; see Connect.
    bool refresh = true;

    internal MeshSupervisor(IMeshPlatform platform, MeshMaterials owner)
    {
        this.platform = platform;
        this.owner = owner;
    }

    // State is "pending", "on" or "off". Error is a broker error code, Detail the native
    // reason behind it, Notice the stage of a connection that is still being established.
    internal (string State, string? Error, string? Detail, string? Notice) Status
    {
        get { lock (gate) return (state, error, detail, notice); }
    }

    internal static bool IsTransient(string reason) => Transient.Contains(reason);

    void Set(string next, string? code, string? reason, string? stage)
    {
        lock (gate) { state = next; error = code; detail = reason; notice = stage; }
    }

    void Stage(string stage)
    {
        lock (gate) { if (state == "pending") notice = stage; }
    }

    // A cleanup that failed earlier has now succeeded: the session is over.
    internal void Cleaned()
    {
        lock (gate) { if (state == "pending" && error == "mesh-cleanup-required") { state = "off"; error = detail = notice = null; } }
    }

    internal async Task Run(MeshIdentity materials, CancellationToken token)
    {
        try { await Session(materials, token); }
        catch (Exception)
        {
            // Nothing below is expected to throw. If it does, what remains on the computer is unknown.
            Set("pending", "mesh-cleanup-required", "PACKET_OR_IPC_FAILED", null);
        }
    }

    async Task Session(MeshIdentity materials, CancellationToken token)
    {
        int failures = 0, waits = 0;
        long attempt = 0;
        bool established = false;
        // Time spent waiting without a network. Only the pauses count: the clock runs on while the
        // computer sleeps, and a night's sleep must not use up the limit.
        var offline = TimeSpan.Zero;
        while (!token.IsCancellationRequested)
        {
            var (failure, reached, clean, unlinked) = await Connect(materials, ++attempt, token);
            if (!clean)
            {
                // Routes or DNS may still point at a tunnel that is gone. Never continue over that.
                Set("pending", "mesh-cleanup-required", failure, null);
                return;
            }
            if (token.IsCancellationRequested) break;
            if (reached) { failures = 0; established = true; }
            if (!Transient.Contains(failure))
            {
                Set("off", failure is "AUTHORIZATION_REJECTED" or "FAMILY_REJECTED" ? "mesh-access-denied" : "mesh-session-failed", failure, null);
                return;
            }
            int pause;
            if (established && unlinked)
            {
                // The computer has no network at all (sleep, Wi-Fi change). Nothing can leave it,
                // so waiting costs no attempt; it only has its own limit.
                if (offline >= Offline)
                {
                    Set("off", "mesh-recovery-exhausted", failure, null);
                    return;
                }
                pause = Math.Min(30, 1 << Math.Min(++waits, 5));
                offline += TimeSpan.FromSeconds(pause);
            }
            else
            {
                offline = TimeSpan.Zero;
                waits = 0;
                if (++failures >= Attempts)
                {
                    Set("off", "mesh-recovery-exhausted", failure, null);
                    return;
                }
                pause = Math.Min(30, 1 << Math.Min(failures, 5));
            }
            Set("pending", established ? "mesh-reconnecting" : "mesh-retrying", failure, null);
            var paused = platform.Now;
            try { await platform.Delay(TimeSpan.FromSeconds(pause), token); }
            catch (OperationCanceledException) when (token.IsCancellationRequested) { break; }
            if (platform.Now - paused > TimeSpan.FromSeconds(pause) + Slept)
            {
                // The computer slept through this pause. It has just woken up and gets the whole
                // limit, with short pauses, to find its network again.
                offline = TimeSpan.Zero;
                waits = 0;
            }
        }
        Set("off", null, null, null);
    }

    async Task<(string Failure, bool Reached, bool Clean, bool Unlinked)> Connect(MeshIdentity materials, long attempt, CancellationToken token)
    {
        IMeshWorker? worker = null;
        byte[]? readiness = null;
        bool prepared = false, attached = false, reached = false, unlinked = false;
        string failure = "CANCELLED";
        try
        {
            Stage("mesh-access");
            int underlying;
            try
            {
                // Detach below also clears what an interrupted Prepare or Attach left behind.
                prepared = true;
                underlying = await platform.Prepare(token);
            }
            catch (MeshFailure fault) when (fault.Code == "UNDERLAY_UNAVAILABLE")
            {
                // No uplink was found before anything was started.
                unlinked = true;
                throw;
            }
            catch (Exception fault) when (fault is not (MeshFailure or OperationCanceledException))
            {
                throw new MeshFailure("NETWORK_SETUP_FAILED");
            }
            var startup = platform.Now + Startup;
            // The worker stores a five-minute cooldown even for a fetch that failed. Without "required"
            // the next attempt would skip the gateway and end on a missing or expired cache.
            bool required = refresh;
            refresh = true;
            readiness = await owner.Resolve(materials, underlying, startup, required, token);
            refresh = false;
            token.ThrowIfCancellationRequested();
            long remaining = (long)(startup - platform.Now).TotalMilliseconds;
            if (remaining <= 0) throw new MeshFailure("DEADLINE");
            Stage("mesh-transport");
            worker = platform.Launch();
            // The worker may come from an older engine, which refuses a field it does not know.
            bool keeps = owner.Meetings is not null && (await worker.Call("status")).Meetings is not null;
            MeshWorkerReply? next = await worker.Start(materials, readiness, keeps ? owner.Meetings!.Load() : null, attempt, Math.Min(200000, remaining), underlying);
            var limit = startup + Routing;
            while (!token.IsCancellationRequested)
            {
                var reply = next ?? await worker.Call("status");
                next = null;
                if (reply.Meetings is not null) owner.Meetings?.Keep(reply.Meetings);
                if (!reply.Ok)
                {
                    // The uplink went away between Prepare and start.
                    if (reply.Error == "UNDERLAY_UNAVAILABLE") throw new MeshFailure("UNDERLAY_UNAVAILABLE");
                    // The worker has already ended the session, in practice because its 30 seconds for
                    // the routes ran out. The refusal carries no reason, so the next status is read for it.
                    if (reply.Error == "ROUTE_ACK_REJECTED" && attached && reply.State is ("FAILED" or "DISCONNECTED")) continue;
                    throw new MeshFailure("WORKER_PROTOCOL_REJECTED");
                }
                switch (reply.State)
                {
                    case "PACKET_READY":
                        if (attached || reply.Interface != MeshWire.Interface || reply.Mtu != MeshWire.Mtu)
                            throw new MeshFailure("WORKER_PROTOCOL_REJECTED");
                        Stage("mesh-routes");
                        try { await platform.Attach(token); }
                        catch (Exception fault) when (fault is not (MeshFailure or OperationCanceledException))
                        {
                            throw new MeshFailure("NETWORK_SETUP_FAILED");
                        }
                        attached = true;
                        token.ThrowIfCancellationRequested();
                        // The worker waits 30 seconds for this assertion, then closes its packet path.
                        next = await worker.Call("routed");
                        continue;
                    case "CONNECTED":
                        if (!attached) throw new MeshFailure("WORKER_PROTOCOL_REJECTED");
                        if (!reached)
                        {
                            reached = true;
                            lock (gate) { if (!token.IsCancellationRequested) { state = "on"; error = detail = notice = null; } }
                        }
                        break;
                    case "FAILED":
                    case "DISCONNECTED":
                        string reason = reply.Error ?? "UNKNOWN";
                        if (Transient.Contains(reason) || reason is "FAMILY_REJECTED" or "RELIABLE_PROTOCOL" or "MUX_PROTOCOL" or "CANCELLED")
                            throw new MeshFailure(reason);
                        // Between its packet path and CONNECTED the worker has no name for what ended
                        // the session: it says UNKNOWN both when the transport closed and when its wait
                        // for the routes ran out. The gateway had accepted this device by then, so this
                        // is not a refusal. Another attempt opens the session again, and a device that
                        // has lost its access is refused there.
                        throw new MeshFailure(reason == "UNKNOWN" && attached && !reached ? "ROUTING_INTERRUPTED" : "AUTH_OR_STARTUP_FAILED");
                    case "CONNECTING":
                    case "TRANSPORT_READY":
                    case "ROUTE_CONFIRMING":
                        break;
                    default:
                        throw new MeshFailure("WORKER_PROTOCOL_REJECTED");
                }
                if (reply.State != "CONNECTED" && platform.Now >= limit) throw new MeshFailure("DEADLINE");
                if (!platform.Usable(underlying)) throw new MeshFailure("UNDERLAY_CHANGED");
                await platform.Delay(TimeSpan.FromSeconds(1), token);
            }
        }
        catch (MeshFailure fault) { failure = fault.Code; }
        catch (OperationCanceledException) when (token.IsCancellationRequested) { }
        catch (Exception fault) when (fault is IOException or TimeoutException) { failure = "WORKER_EXITED"; }
        catch (Exception) { failure = "PACKET_OR_IPC_FAILED"; }
        finally
        {
            if (readiness is not null) CryptographicOperations.ZeroMemory(readiness);
        }
        lock (gate) { state = "pending"; notice = null; }
        bool clean = true;
        // The worker owns the adapter, so it goes first; then routes and DNS can be confirmed gone.
        if (worker is not null)
        {
            try { await worker.Close(); }
            catch (Exception) { clean = false; }
        }
        if (prepared)
        {
            try { await platform.Detach(); }
            catch (Exception) { clean = false; }
        }
        return (token.IsCancellationRequested && clean ? "CANCELLED" : failure, reached, clean, unlinked);
    }
}
