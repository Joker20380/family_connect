using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace FamilyConnect;

// One bounded exchange with a fresh worker in --materials-stdio mode: one request frame in,
// one reply out. Fails with DEADLINE, CANCELLED or MATERIALS_WORKER_FAILED.
internal delegate Task<byte[]> MeshExchange(byte[] frame, TimeSpan budget, CancellationToken token);

// Protected, atomic storage owned by the service. Read returns null when nothing is stored.
internal interface IMeshStore
{
    byte[]? Read();
    void Write(byte[] raw);
}

// What the last session has told of the meetings of its gateway, for the next one. Nothing
// depends on it: a session without it begins in Telemost and is told everything anew, so
// whatever goes wrong with the storage stays here.
internal sealed class MeshMeetings(IMeshStore store)
{
    string? notes;

    internal string Load()
    {
        if (notes is not null) return notes;
        notes = "{}";
        try
        {
            if (store.Read() is byte[] raw)
            {
                MeshWire.Parse(raw, MeshWire.MaxMeetings).Dispose();
                notes = Encoding.UTF8.GetString(raw);
            }
        }
        catch (Exception) { }
        return notes;
    }

    internal void Keep(string told)
    {
        if (told == notes) return;
        notes = told;
        try { store.Write(Encoding.UTF8.GetBytes(told)); }
        catch (Exception) { }
    }
}

// Prepares access material for a MESH session. The native worker validates everything; this
// owner only keeps the validated cache and reports the outcome. It mirrors the transactions
// of the Linux service (clients/linux/mesh_materials.py) so both desktops behave alike.
internal sealed class MeshMaterials
{
    readonly MeshExchange native;
    readonly IMeshStore cache;
    readonly IMeshStore? receipts;
    readonly Func<TimeSpan> clock;
    readonly string appVersion;
    readonly long versionCode;
    bool reconciled;

    internal string AcknowledgementState { get; private set; } = "UNKNOWN";
    internal MeshMeetings? Meetings { get; }

    internal MeshMaterials(MeshExchange native, IMeshStore cache, IMeshStore? receipts, Func<TimeSpan> clock, string appVersion, long versionCode, MeshMeetings? meetings = null)
    {
        Meetings = meetings;
        this.native = native;
        this.cache = cache;
        this.receipts = receipts;
        this.clock = clock;
        this.appVersion = appVersion;
        this.versionCode = versionCode;
    }

    byte[]? ReadCache()
    {
        byte[]? raw;
        try { raw = cache.Read(); }
        catch (Exception) { throw new MeshFailure("PERSISTENCE_FAILED"); }
        if (raw is null) return null;
        try { MeshWire.Parse(raw, MeshWire.MaxCache).Dispose(); }
        catch (MeshProtocolException) { throw new MeshFailure("PERSISTENCE_FAILED"); }
        return raw;
    }

    void WriteCache(byte[] proposal)
    {
        try
        {
            cache.Write(proposal);
            if (cache.Read() is not byte[] stored || !stored.AsSpan().SequenceEqual(proposal)) throw new IOException("MESH cache readback");
        }
        catch (Exception) { throw new MeshFailure("PERSISTENCE_FAILED"); }
    }

    async Task<MeshMaterialsReply> Call(byte[] frame, ulong identifier, TimeSpan budget, CancellationToken token)
    {
        try
        {
            if (token.IsCancellationRequested) throw new MeshFailure("CANCELLED");
            if (budget <= TimeSpan.Zero) throw new MeshFailure("DEADLINE");
            return MeshWire.MaterialsReply(await native(frame, budget, token), identifier);
        }
        finally { CryptographicOperations.ZeroMemory(frame); }
    }

    long Budget(TimeSpan deadline, long maximum) =>
        Math.Min(maximum, Math.Max(1, (long)(deadline - clock()).TotalMilliseconds));

    // Reports the import outcome to the control plane. This is telemetry: no failure here
    // may change whether the session can start.
    async Task Publish(MeshIdentity materials, byte[]? cached, int underlying, TimeSpan deadline, string challenge, string fetch,
        string phase, string result, bool send, CancellationToken token)
    {
        if (receipts is null || token.IsCancellationRequested || clock() >= deadline) return;
        AcknowledgementState = "UNKNOWN";
        try
        {
            var limit = deadline - clock();
            var reply = await Call(MeshWire.Receipt(materials, cached, challenge, fetch, phase, appVersion, versionCode, result), 3,
                limit < TimeSpan.FromSeconds(5) ? limit : TimeSpan.FromSeconds(5), token);
            if (reply.Proposal is not null || !reply.Ok || reply.Code != "RECEIPT_READY" || reply.Receipt is null) return;
            Persist(reply.Receipt, send ? "ACK_PENDING" : "UNKNOWN");
            if (!send || token.IsCancellationRequested || clock() >= deadline) return;
            limit = deadline - clock();
            var acknowledged = await Call(MeshWire.Acknowledge(materials, reply.Receipt, underlying, Budget(deadline, 15000)), 4,
                limit < TimeSpan.FromSeconds(15) ? limit : TimeSpan.FromSeconds(15), token);
            if (acknowledged.Proposal is not null || !acknowledged.Ok || acknowledged.Code != "ACK_RECEIVED") return;
            Persist(reply.Receipt, "ACK_RECEIVED");
        }
        catch (Exception error) when (error is MeshFailure or IOException or FormatException or ArgumentException) { }
    }

    void Persist(string receipt, string state)
    {
        AcknowledgementState = state;
        try
        {
            var raw = Encoding.UTF8.GetBytes("{\"payload\":" + receipt + ",\"ack_state\":\"" + state + "\"}");
            if (raw.Length <= MeshWire.MaxReceipt) receipts!.Write(raw);
        }
        catch (Exception) { }
    }

    static string ProbeId()
    {
        Span<byte> value = stackalloc byte[16];
        RandomNumberGenerator.Fill(value);
        return Convert.ToHexStringLower(value);
    }

    // Returns the validated readiness document for the worker's start command.
    internal async Task<byte[]> Resolve(MeshIdentity materials, int underlying, TimeSpan deadline, bool required, CancellationToken token)
    {
        string result = "", challenge = ProbeId(), fetch = ProbeId();
        while (fetch == challenge) fetch = ProbeId();
        try
        {
            var cached = ReadCache();
            if (!reconciled)
            {
                reconciled = true;
                bool pending = false;
                if (cached is not null)
                {
                    using var document = MeshWire.Parse(cached, MeshWire.MaxCache);
                    pending = document.RootElement.TryGetProperty("receipt_context", out _);
                }
                await Publish(materials, cached, underlying, deadline, challenge, fetch, "restart", "", pending, token);
            }
            var reply = await Call(MeshWire.Refresh(materials, cached, underlying, Budget(deadline, 200000), required, challenge, fetch), 1,
                deadline - clock(), token);
            result = reply.ImportResult;
            if (reply.Proposal is not null) WriteCache(reply.Proposal);
            if (token.IsCancellationRequested) throw new MeshFailure("CANCELLED");
            if (!reply.Ok || !reply.Validated) throw new MeshFailure(reply.Code);
            var saved = ReadCache() ?? throw new MeshFailure("PERSISTENCE_FAILED");
            var inspected = await Call(MeshWire.Inspect(reply.Public, materials.Anchor, saved), 2, deadline - clock(), token);
            if (inspected.Proposal is not null || inspected.Public != reply.Public || !inspected.Ok || !inspected.Validated)
                throw new MeshFailure("PERSISTENCE_FAILED");
            if (token.IsCancellationRequested) throw new MeshFailure("CANCELLED");
            if (clock() >= deadline) throw new MeshFailure("DEADLINE");
            byte[] readiness;
            using (var document = MeshWire.Parse(saved, MeshWire.MaxCache))
            {
                var root = document.RootElement;
                if (!root.TryGetProperty("denied", out var denied) || denied.ValueKind != JsonValueKind.False ||
                    !root.TryGetProperty("response", out var response) || response.ValueKind != JsonValueKind.Object)
                    throw new MeshFailure("PERSISTENCE_FAILED");
                readiness = Encoding.UTF8.GetBytes(response.GetRawText());
            }
            if (result.Length > 0) await Publish(materials, saved, underlying, deadline, challenge, fetch, "import", result, true, token);
            if (token.IsCancellationRequested)
            {
                CryptographicOperations.ZeroMemory(readiness);
                throw new MeshFailure("CANCELLED");
            }
            return readiness;
        }
        catch (MeshFailure error)
        {
            if (result.Length > 0 && error.Code != "CANCELLED")
            {
                string failure = error.Code == "PERSISTENCE_FAILED" ? "PERSISTENCE_FAILED" : result;
                if (failure == "READY") failure = "INTERNAL_ERROR";
                await Publish(materials, null, underlying, deadline, challenge, fetch, "import", failure, true, token);
            }
            throw;
        }
    }
}
