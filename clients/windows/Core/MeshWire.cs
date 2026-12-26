using System.Buffers;
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace FamilyConnect;

// A MESH failure with a stable code from the vocabulary shared with the Linux service.
internal sealed class MeshFailure : Exception
{
    internal string Code => Message;
    internal MeshFailure(string code) : base(MeshWire.IsCode(code) ? code : "MATERIALS_FAILED") { }
}

// A frame or reply that violates private pipe protocol v1.
internal sealed class MeshProtocolException : Exception
{
    internal MeshProtocolException() : base("Invalid MESH IPC") { }
}

// This computer's material for one MESH session. The broker supplies it, never the UI.
internal sealed class MeshIdentity : IDisposable
{
    internal byte[] Identity { get; }
    internal byte[] WireguardPublic { get; }
    internal byte[] Anchor { get; }
    internal string Profile { get; }

    internal MeshIdentity(byte[] identity, byte[] wireguardPublic, byte[] anchor, string profile = "P0")
    {
        if (identity.Length != 64 || wireguardPublic.Length != 32 || anchor.Length != 32 || profile is not ("P0" or "P1"))
            throw new ArgumentException("Invalid MESH material");
        Identity = identity.ToArray();
        WireguardPublic = wireguardPublic.ToArray();
        Anchor = anchor.ToArray();
        Profile = profile;
    }

    public void Dispose() => CryptographicOperations.ZeroMemory(Identity);
}

// Meetings is what the service keeps, protected, for the start of its next worker.
internal sealed record MeshWorkerReply(bool Ok, string State, string? Error, string? Interface, long? Mtu, string? Meetings = null);

internal sealed record MeshMaterialsReply(bool Ok, string Code, bool Validated, bool RelayAvailable, string Source,
    string Public, byte[]? Proposal, string ImportResult, string? Receipt);

// Private pipe protocol v1 of the service-owned MESH worker; see clients/mesh/README.md.
// Each frame is a four-byte unsigned big-endian length followed by UTF-8 JSON.
internal static class MeshWire
{
    internal const int MaxRequest = 96 << 10, MaxReply = 512 << 10, MaxCache = 70000, MaxReceipt = 4096, MaxReadiness = 65536, MaxMeetings = 8192;
    internal const string Interface = "fcmesh0";
    internal const int Mtu = 1280;
    const long MaxInteger = 9007199254740991;

    static readonly Regex CodePattern = new(@"\A[A-Z][A-Z0-9_]{0,63}\z", RegexOptions.CultureInvariant);
    static readonly Regex Probe = new(@"\A[a-f0-9]{32}\z", RegexOptions.CultureInvariant);
    static readonly Regex Version = new(@"\A[A-Za-z0-9._-]{1,64}\z", RegexOptions.CultureInvariant);
    static readonly UTF8Encoding Strict = new(false, true);
    static readonly JsonWriterOptions Compact = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    static readonly HashSet<string> Results = new(StringComparer.Ordinal)
    {
        "READY", "MISSING", "NATIVE_VALIDATION_FAILED", "BOOTSTRAP_VALIDATION_FAILED", "ATOMIC_IMPORT_FAILED",
        "PERSISTENCE_FAILED", "EXPIRED_ON_IMPORT", "ORCHESTRATOR_NOT_USABLE", "INTERNAL_ERROR", "STALE_STATE",
        "AUTHORIZATION_REJECTED", "FETCH_FAILED"
    };
    static readonly string[] ReceiptFields =
    {
        "version", "type", "correlation_id", "challenge_id", "fetch_id", "result", "provisioning", "bootstrap",
        "orchestrator_usable", "revision", "minimum_crl", "expires_at", "observed_at", "phase", "app_version",
        "version_code", "failure_reason"
    };

    internal static bool IsCode(string? value) => value is not null && CodePattern.IsMatch(value);

    internal static byte[] Frame(ReadOnlySpan<byte> json, int maximum)
    {
        if (json.Length == 0 || json.Length > maximum) throw new MeshProtocolException();
        var frame = new byte[4 + json.Length];
        BinaryPrimitives.WriteUInt32BigEndian(frame, (uint)json.Length);
        json.CopyTo(frame.AsSpan(4));
        return frame;
    }

    // Reads one frame. End of stream before a complete frame is EndOfStreamException.
    internal static async Task<byte[]> Read(Stream input, int maximum, CancellationToken token)
    {
        var size = new byte[4];
        await input.ReadExactlyAsync(size, token);
        uint length = BinaryPrimitives.ReadUInt32BigEndian(size);
        if (length == 0 || length > maximum) throw new MeshProtocolException();
        var raw = new byte[length];
        await input.ReadExactlyAsync(raw, token);
        return raw;
    }

    // Strict JSON object: valid UTF-8, no duplicate keys, nesting of at most 16, bounded size.
    // The document refers to the caller's buffer, which must outlive it unchanged.
    internal static JsonDocument Parse(ReadOnlyMemory<byte> raw, int maximum)
    {
        if (raw.Length == 0 || raw.Length > maximum) throw new MeshProtocolException();
        JsonDocument? document = null;
        try
        {
            Strict.GetCharCount(raw.Span);
            document = JsonDocument.Parse(raw, new JsonDocumentOptions { MaxDepth = 32 });
            if (document.RootElement.ValueKind != JsonValueKind.Object) throw new MeshProtocolException();
            Bounded(document.RootElement, 0);
            var result = document;
            document = null;
            return result;
        }
        catch (Exception error) when (error is JsonException or ArgumentException)
        {
            throw new MeshProtocolException();
        }
        finally { document?.Dispose(); }
    }

    static void Bounded(JsonElement value, int depth)
    {
        if (depth > 16) throw new MeshProtocolException();
        if (value.ValueKind == JsonValueKind.Object)
        {
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in value.EnumerateObject())
            {
                if (!seen.Add(property.Name)) throw new MeshProtocolException();
                Bounded(property.Value, depth + 1);
            }
        }
        else if (value.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in value.EnumerateArray()) Bounded(item, depth + 1);
        }
    }

    static bool Integer(JsonElement root, string name, out long value)
    {
        value = 0;
        return root.TryGetProperty(name, out var item) && item.ValueKind == JsonValueKind.Number &&
            !item.GetRawText().AsSpan().ContainsAny('.', 'e', 'E') && item.TryGetInt64(out value);
    }

    static bool Flag(JsonElement root, string name, out bool value)
    {
        value = false;
        if (!root.TryGetProperty(name, out var item) || item.ValueKind is not (JsonValueKind.True or JsonValueKind.False)) return false;
        value = item.GetBoolean();
        return true;
    }

    static string? Text(JsonElement root, string name) =>
        root.TryGetProperty(name, out var item) && item.ValueKind == JsonValueKind.String ? item.GetString() : null;

    // Canonical standard base64 only; the worker never sends another form.
    static byte[]? Bytes(string? value, int? size = null, int? maximum = null)
    {
        if (value is null) return null;
        var raw = new byte[value.Length / 4 * 3 + 3];
        if (!Convert.TryFromBase64String(value, raw, out int count)) return null;
        raw = raw.AsSpan(0, count).ToArray();
        if (Convert.ToBase64String(raw) != value || (size is int exact && count != exact) ||
            (maximum is int limit && (count == 0 || count > limit))) return null;
        return raw;
    }

    internal static MeshWorkerReply WorkerReply(ReadOnlyMemory<byte> raw, ulong identifier)
    {
        using var document = Parse(raw, MaxReply);
        var root = document.RootElement;
        foreach (var property in root.EnumerateObject())
        {
            if (property.Name is not ("schema" or "id" or "ok" or "state" or "error" or "interface" or "mtu" or "snapshot" or "meetings"))
                throw new MeshProtocolException();
        }
        bool told = root.TryGetProperty("meetings", out var meetings);
        if (told && meetings.ValueKind != JsonValueKind.Object) throw new MeshProtocolException();
        if (!Integer(root, "schema", out long schema) || schema != 1 || !Integer(root, "id", out long id) || id <= 0 ||
            (ulong)id != identifier || !Flag(root, "ok", out bool ok)) throw new MeshProtocolException();
        return new(ok, Text(root, "state") ?? "", Text(root, "error"), Text(root, "interface"),
            Integer(root, "mtu", out long mtu) ? mtu : null, told ? meetings.GetRawText() : null);
    }

    internal static MeshMaterialsReply MaterialsReply(ReadOnlyMemory<byte> raw, ulong identifier)
    {
        JsonDocument document;
        try { document = Parse(raw, MaxReply); }
        catch (MeshProtocolException) { throw new MeshFailure("MATERIALS_PROTOCOL_REJECTED"); }
        using (document)
        {
            var root = document.RootElement;
            bool Reject() => throw new MeshFailure("MATERIALS_PROTOCOL_REJECTED");
            foreach (var property in root.EnumerateObject())
            {
                if (property.Name is not ("schema" or "id" or "ok" or "code" or "source" or "device" or "public" or
                    "validated" or "durable" or "storage_required" or "candidate_sha256" or "cache_proposal" or
                    "relay_available" or "import_result" or "receipt")) Reject();
            }
            string? code = Text(root, "code");
            if (!Integer(root, "schema", out long schema) || schema != 1 || !Integer(root, "id", out long id) || id <= 0 ||
                (ulong)id != identifier || !IsCode(code)) Reject();
            if (!Flag(root, "ok", out bool ok) || !Flag(root, "validated", out bool validated) || !Flag(root, "durable", out bool durable) ||
                !Flag(root, "storage_required", out bool storage) || !Flag(root, "relay_available", out bool relay)) Reject();
            if (durable || (validated && (!ok || code != "READY"))) Reject();
            string? publicText = Text(root, "public");
            var identity = Bytes(publicText, size: 64);
            if (identity is null || Convert.ToHexStringLower(SHA256.HashData(identity))[..32] != Text(root, "device")) Reject();
            string source = "";
            if (root.TryGetProperty("source", out var sourceItem))
            {
                source = sourceItem.ValueKind == JsonValueKind.String ? sourceItem.GetString()! : "?";
                if (source is not ("" or "FRESH" or "VALIDATED_CACHE")) Reject();
            }
            string result = "";
            if (root.TryGetProperty("import_result", out var resultItem))
            {
                if (resultItem.ValueKind != JsonValueKind.String || !Results.Contains(resultItem.GetString()!)) Reject();
                result = resultItem.GetString()!;
            }
            string? receipt = null;
            if (root.TryGetProperty("receipt", out var receiptItem))
            {
                if (!ValidReceipt(receiptItem)) Reject();
                receipt = receiptItem.GetRawText();
            }
            byte[]? proposal = null;
            if (storage)
            {
                proposal = Bytes(Text(root, "cache_proposal"), maximum: MaxCache);
                if (proposal is null || Convert.ToHexStringLower(SHA256.HashData(proposal)) != Text(root, "candidate_sha256")) Reject();
                try { Parse(proposal, MaxCache).Dispose(); }
                catch (MeshProtocolException) { Reject(); }
            }
            else if (root.TryGetProperty("cache_proposal", out _) || root.TryGetProperty("candidate_sha256", out _)) Reject();
            return new(ok, code!, validated, relay, source, publicText!, proposal, result, receipt);
        }
    }

    static bool ValidReceipt(JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Object) return false;
        int count = 0;
        foreach (var property in value.EnumerateObject())
        {
            if (Array.IndexOf(ReceiptFields, property.Name) < 0) return false;
            count++;
        }
        string? result = Text(value, "result");
        if (count != ReceiptFields.Length || result is null || !Results.Contains(result)) return false;
        bool ready = result == "READY";
        var numbers = new Dictionary<string, long>(StringComparer.Ordinal);
        foreach (var name in new[] { "version", "revision", "minimum_crl", "expires_at", "observed_at", "version_code" })
        {
            long minimum = ready || name is "version" or "observed_at" or "version_code" ? 1 : 0;
            if (!Integer(value, name, out long number) || number < minimum || number > MaxInteger) return false;
            numbers[name] = number;
        }
        foreach (var name in new[] { "correlation_id", "challenge_id", "fetch_id" })
        {
            if (Text(value, name) is not string probe || !Probe.IsMatch(probe)) return false;
        }
        string provisioning = ready ? "PRESENT_VALID" : "NOT_READY";
        return numbers["version"] == 1 && Text(value, "type") == "READINESS_IMPORT_RESULT" &&
            Text(value, "correlation_id") == Text(value, "challenge_id") && Text(value, "challenge_id") != Text(value, "fetch_id") &&
            Flag(value, "orchestrator_usable", out bool usable) && usable == ready && Text(value, "phase") is "import" or "restart" &&
            Text(value, "app_version") is string version && Version.IsMatch(version) &&
            Text(value, "provisioning") == provisioning && Text(value, "bootstrap") == provisioning &&
            Text(value, "failure_reason") == (ready ? "NONE" : result) && (!ready || numbers["expires_at"] > numbers["observed_at"]);
    }

    // Requests. The returned frame may hold private material; the sender erases it after use.
    static byte[] Request(int capacity, Action<Utf8JsonWriter> body)
    {
        var buffer = new ArrayBufferWriter<byte>(capacity + 1024);
        try
        {
            using (var writer = new Utf8JsonWriter(buffer, Compact))
            {
                writer.WriteStartObject();
                writer.WriteNumber("schema", 1);
                body(writer);
                writer.WriteEndObject();
            }
            return Frame(buffer.WrittenSpan, MaxRequest);
        }
        finally { buffer.Clear(); }
    }

    static void Private(Utf8JsonWriter writer, MeshIdentity materials)
    {
        writer.WriteBase64String("identity", materials.Identity);
        writer.WriteBase64String("anchor", materials.Anchor);
        writer.WriteBase64String("wireguard_public", materials.WireguardPublic);
    }

    static void Attempt(Utf8JsonWriter writer, string challenge, string fetch)
    {
        writer.WriteStartObject("attempt");
        writer.WriteString("challenge_id", challenge);
        writer.WriteString("fetch_id", fetch);
        writer.WriteEndObject();
    }

    static void Cached(Utf8JsonWriter writer, byte[]? cached)
    {
        if (cached is null) return;
        writer.WritePropertyName("cached");
        writer.WriteRawValue(cached, true);
    }

    internal static byte[] Refresh(MeshIdentity materials, byte[]? cached, int underlying, long budget, bool required, string challenge, string fetch) =>
        Request(cached?.Length ?? 0, writer =>
        {
            writer.WriteNumber("id", 1);
            writer.WriteString("action", "refresh");
            Private(writer, materials);
            Cached(writer, cached);
            writer.WriteNumber("underlying_index", underlying);
            writer.WriteNumber("budget_ms", budget);
            writer.WriteBoolean("required", required);
            Attempt(writer, challenge, fetch);
        });

    internal static byte[] Inspect(string publicIdentity, byte[] anchor, byte[] cached) =>
        Request(cached.Length, writer =>
        {
            writer.WriteNumber("id", 2);
            writer.WriteString("action", "inspect");
            writer.WriteString("public", publicIdentity);
            writer.WriteBase64String("anchor", anchor);
            Cached(writer, cached);
        });

    internal static byte[] Receipt(MeshIdentity materials, byte[]? cached, string challenge, string fetch, string phase,
        string appVersion, long versionCode, string importResult) =>
        Request(cached?.Length ?? 0, writer =>
        {
            writer.WriteNumber("id", 3);
            writer.WriteString("action", "receipt");
            Private(writer, materials);
            Cached(writer, cached);
            Attempt(writer, challenge, fetch);
            writer.WriteString("phase", phase);
            writer.WriteString("app_version", appVersion);
            writer.WriteNumber("version_code", versionCode);
            if (importResult.Length > 0 && importResult != "READY") writer.WriteString("import_result", importResult);
        });

    internal static byte[] Acknowledge(MeshIdentity materials, string receipt, int underlying, long budget) =>
        Request(receipt.Length, writer =>
        {
            writer.WriteNumber("id", 4);
            writer.WriteString("action", "ack");
            Private(writer, materials);
            writer.WritePropertyName("receipt");
            writer.WriteRawValue(receipt, true);
            writer.WriteNumber("underlying_index", underlying);
            writer.WriteNumber("budget_ms", budget);
        });

    internal static byte[] Start(ulong identifier, MeshIdentity materials, byte[] readiness, string? meetings, long attempt, long budget, int underlying) =>
        Request(readiness.Length + (meetings?.Length ?? 0), writer =>
        {
            writer.WriteNumber("id", identifier);
            writer.WriteString("action", "start");
            writer.WriteStartObject("start");
            writer.WriteNumber("attempt", attempt);
            writer.WriteNumber("budget_ms", budget);
            writer.WriteString("profile", materials.Profile);
            writer.WriteString("resolver", "1.1.1.1:53");
            writer.WriteNumber("underlying_index", underlying);
            writer.WritePropertyName("readiness");
            writer.WriteRawValue(readiness, true);
            if (meetings is not null)
            {
                writer.WritePropertyName("meetings");
                writer.WriteRawValue(meetings, true);
            }
            writer.WriteBase64String("identity", materials.Identity);
            writer.WriteBase64String("anchor", materials.Anchor);
            writer.WriteEndObject();
        });

    internal static byte[] Command(ulong identifier, string action)
    {
        if (action is not ("status" or "routed" or "stop")) throw new ArgumentException("Invalid MESH command");
        return Request(0, writer =>
        {
            writer.WriteNumber("id", identifier);
            writer.WriteString("action", action);
        });
    }
}
