using System.Buffers.Binary;
using System.Diagnostics;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using FamilyConnect;

// MESH protocol, access-material and session rules. They run on every platform; with
// FC_MESH_WORKER set to a built worker they also check the wire format against it.
internal static class MeshTests
{
    static int checks;
    static void Check(bool condition, string what)
    {
        checks++;
        if (!condition) throw new Exception("MESH check failed: " + what);
    }

    static void Rejects<T>(Action action, string what) where T : Exception
    {
        try { action(); }
        catch (T) { checks++; return; }
        throw new Exception("MESH check accepted: " + what);
    }

    static async Task<string> Fails(Func<Task> action, string what)
    {
        try { await action(); }
        catch (MeshFailure failure) { checks++; return failure.Code; }
        throw new Exception("MESH check did not fail: " + what);
    }

    static byte[] Utf8(string text) => Encoding.UTF8.GetBytes(text);
    static JsonElement Body(byte[] frame)
    {
        Check(BinaryPrimitives.ReadUInt32BigEndian(frame) == frame.Length - 4, "frame length is big-endian");
        using var document = MeshWire.Parse(frame.AsMemory(4), MeshWire.MaxRequest);
        return document.RootElement.Clone();
    }
    static string[] Names(JsonElement value) => value.EnumerateObject().Select(item => item.Name).OrderBy(name => name, StringComparer.Ordinal).ToArray();
    static bool Same(string[] actual, params string[] expected) => actual.SequenceEqual(expected.OrderBy(name => name, StringComparer.Ordinal));

    static readonly byte[] Private = Enumerable.Range(1, 64).Select(value => (byte)value).ToArray();
    static readonly byte[] PublicIdentity = Enumerable.Range(101, 64).Select(value => (byte)value).ToArray();
    static readonly byte[] Wireguard = Enumerable.Range(33, 32).Select(value => (byte)value).ToArray();
    static readonly byte[] Anchor = Enumerable.Range(65, 32).Select(value => (byte)value).ToArray();
    static MeshIdentity Material() => new(Private, Wireguard, Anchor);
    static string Device => Convert.ToHexStringLower(SHA256.HashData(PublicIdentity))[..32];
    const string Challenge = "00112233445566778899aabbccddeeff", Fetch = "ffeeddccbbaa99887766554433221100";

    static string Receipt(string result = "READY", string phase = "import", Action<Dictionary<string, object>>? change = null)
    {
        bool ready = result == "READY";
        var value = new Dictionary<string, object>
        {
            ["version"] = 1, ["type"] = "READINESS_IMPORT_RESULT", ["correlation_id"] = Challenge, ["challenge_id"] = Challenge,
            ["fetch_id"] = Fetch, ["result"] = result, ["provisioning"] = ready ? "PRESENT_VALID" : "NOT_READY",
            ["bootstrap"] = ready ? "PRESENT_VALID" : "NOT_READY", ["orchestrator_usable"] = ready, ["revision"] = ready ? 7 : 0,
            ["minimum_crl"] = ready ? 3 : 0, ["expires_at"] = ready ? 2000 : 0, ["observed_at"] = 1000, ["phase"] = phase,
            ["app_version"] = "windows-0.2.18", ["version_code"] = 2018, ["failure_reason"] = ready ? "NONE" : result
        };
        change?.Invoke(value);
        return JsonSerializer.Serialize(value);
    }

    static byte[] Reply(ulong id, string code, bool ok = true, bool validated = false, byte[]? proposal = null, string? result = null,
        string? receipt = null, Action<Dictionary<string, object>>? change = null)
    {
        var value = new Dictionary<string, object>
        {
            ["schema"] = 1, ["id"] = id, ["ok"] = ok, ["code"] = code, ["device"] = Device, ["public"] = Convert.ToBase64String(PublicIdentity),
            ["validated"] = validated, ["durable"] = false, ["storage_required"] = proposal is not null, ["relay_available"] = false
        };
        if (proposal is not null)
        {
            value["cache_proposal"] = Convert.ToBase64String(proposal);
            value["candidate_sha256"] = Convert.ToHexStringLower(SHA256.HashData(proposal));
        }
        if (result is not null) value["import_result"] = result;
        if (receipt is not null) value["receipt"] = JsonSerializer.Deserialize<JsonElement>(receipt);
        change?.Invoke(value);
        return JsonSerializer.SerializeToUtf8Bytes(value);
    }

    sealed class Memory : IMeshStore
    {
        internal byte[]? Value;
        internal bool Broken;
        internal int Writes;
        public byte[]? Read() => Broken ? throw new IOException("store") : Value?.ToArray();
        public void Write(byte[] raw) { if (Broken) throw new IOException("store"); Value = raw.ToArray(); Writes++; }
    }

    static void Wire()
    {
        var frame = MeshWire.Frame(Utf8("{\"a\":1}"), MeshWire.MaxRequest);
        Check(frame.Length == 11 && frame[0] == 0 && frame[1] == 0 && frame[2] == 0 && frame[3] == 7, "four-byte big-endian length");
        Rejects<MeshProtocolException>(() => MeshWire.Frame(ReadOnlySpan<byte>.Empty, MeshWire.MaxRequest), "empty frame");
        Rejects<MeshProtocolException>(() => MeshWire.Frame(new byte[MeshWire.MaxRequest + 1], MeshWire.MaxRequest), "oversized request");
        Check(MeshWire.Read(new MemoryStream(frame), MeshWire.MaxReply, default).Result.AsSpan().SequenceEqual(Utf8("{\"a\":1}")), "frame read");
        Rejects<AggregateException>(() => MeshWire.Read(new MemoryStream(frame, 0, 9), MeshWire.MaxReply, default).Wait(), "truncated frame");
        Rejects<AggregateException>(() => MeshWire.Read(new MemoryStream(new byte[] { 0, 0, 0, 0 }), MeshWire.MaxReply, default).Wait(), "zero length");
        Rejects<AggregateException>(() => MeshWire.Read(new MemoryStream(new byte[] { 0, 8, 0, 1, 1 }), MeshWire.MaxReply, default).Wait(), "length above the reply limit");

        string Nested(int depth) => string.Concat(Enumerable.Repeat("{\"a\":", depth)) + "1" + new string('}', depth);
        MeshWire.Parse(Utf8(Nested(16)), MeshWire.MaxReply).Dispose();
        foreach (var invalid in new[] { Nested(17), "{\"a\":1,\"a\":2}", "{\"a\":{\"b\":1,\"b\":1}}", "[1]", "1", "{\"a\":1} {}", "{\"a\":NaN}", "{'a':1}", "{\"a\":1,}", "" })
            Rejects<MeshProtocolException>(() => MeshWire.Parse(Utf8(invalid), MeshWire.MaxReply).Dispose(), "strict JSON " + invalid);
        Rejects<MeshProtocolException>(() => MeshWire.Parse(new byte[] { (byte)'{', (byte)'"', 0xff, (byte)'"', (byte)':', (byte)'1', (byte)'}' }, MeshWire.MaxReply).Dispose(), "invalid UTF-8");
        Rejects<MeshProtocolException>(() => MeshWire.Parse(Utf8("{\"a\":\"" + new string('x', 64) + "\"}"), 32).Dispose(), "bounded size");

        var worker = MeshWire.WorkerReply(Utf8("{\"schema\":1,\"id\":3,\"ok\":true,\"state\":\"PACKET_READY\",\"interface\":\"fcmesh0\",\"mtu\":1280,\"snapshot\":{\"events\":[]}}"), 3);
        Check(worker == new MeshWorkerReply(true, "PACKET_READY", null, "fcmesh0", 1280), "worker reply");
        Check(MeshWire.WorkerReply(Utf8("{\"schema\":1,\"id\":3,\"ok\":true,\"state\":\"CONNECTED\",\"meetings\":{\"links\":[\"a\"]}}"), 3).Meetings == "{\"links\":[\"a\"]}", "worker reply with meetings");
        var failed = MeshWire.WorkerReply(Utf8("{\"schema\":1,\"id\":9,\"ok\":false,\"state\":\"FAILED\",\"error\":\"NETWORK_TIMEOUT\"}"), 9);
        Check(!failed.Ok && failed.State == "FAILED" && failed.Error == "NETWORK_TIMEOUT" && failed.Mtu is null, "worker failure reply");
        foreach (var invalid in new[]
        {
            "{\"schema\":1,\"id\":4,\"ok\":true,\"state\":\"CONNECTED\"}", "{\"schema\":2,\"id\":3,\"ok\":true,\"state\":\"CONNECTED\"}",
            "{\"schema\":1,\"id\":3,\"ok\":1,\"state\":\"CONNECTED\"}", "{\"schema\":1,\"id\":3,\"ok\":true,\"state\":\"CONNECTED\",\"secret\":1}",
            "{\"schema\":1.0,\"id\":3,\"ok\":true,\"state\":\"CONNECTED\"}", "{\"schema\":1,\"id\":\"3\",\"ok\":true,\"state\":\"CONNECTED\"}",
            "{\"schema\":1,\"ok\":true,\"state\":\"CONNECTED\"}", "{\"schema\":1,\"id\":3,\"ok\":true,\"state\":\"CONNECTED\",\"meetings\":[]}"
        }) Rejects<MeshProtocolException>(() => MeshWire.WorkerReply(Utf8(invalid), 3), "worker reply " + invalid);

        var cache = Utf8("{\"denied\":false,\"response\":{\"version\":1}}");
        var ready = MeshWire.MaterialsReply(Reply(1, "READY", validated: true, proposal: cache, result: "READY", change: value => value["source"] = "FRESH"), 1);
        Check(ready.Ok && ready.Validated && ready.Code == "READY" && ready.Source == "FRESH" && ready.ImportResult == "READY" &&
            ready.Proposal!.AsSpan().SequenceEqual(cache) && ready.Public == Convert.ToBase64String(PublicIdentity) && ready.Receipt is null, "validated materials reply");
        var denied = MeshWire.MaterialsReply(Reply(1, "AUTHORIZATION_REJECTED", ok: false, result: "AUTHORIZATION_REJECTED"), 1);
        Check(!denied.Ok && !denied.Validated && denied.Code == "AUTHORIZATION_REJECTED" && denied.Proposal is null && denied.Source == "", "denied materials reply");
        Check(MeshWire.MaterialsReply(Reply(3, "RECEIPT_READY", receipt: Receipt()), 3).Receipt is not null, "ready receipt");
        Check(MeshWire.MaterialsReply(Reply(3, "RECEIPT_READY", receipt: Receipt("FETCH_FAILED", "restart")), 3).Receipt is not null, "failure receipt");
        var changes = new (string Name, Action<Dictionary<string, object>> Change)[]
        {
            ("durable", value => value["durable"] = true), ("validated without ok", value => { value["validated"] = true; value["ok"] = false; }),
            ("validated with another code", value => { value["validated"] = true; value["code"] = "MISSING"; }),
            ("device mismatch", value => value["device"] = new string('0', 32)), ("missing public", value => value.Remove("public")),
            ("short public", value => value["public"] = Convert.ToBase64String(new byte[63])), ("padded public", value => value["public"] = Convert.ToBase64String(PublicIdentity) + "\n"),
            ("unknown source", value => value["source"] = "DISK"), ("unknown import result", value => value["import_result"] = "MAYBE"),
            ("lowercase code", value => value["code"] = "ready"), ("unknown field", value => value["identity"] = "x"),
            ("schema", value => value["schema"] = 2), ("identifier", value => value["id"] = 2), ("missing flag", value => value.Remove("relay_available")),
            ("non-boolean flag", value => value["ok"] = "true"), ("proposal without storage", value => value["cache_proposal"] = "e30="),
            ("digest without storage", value => value["candidate_sha256"] = new string('0', 64)),
            ("storage without proposal", value => value["storage_required"] = true)
        };
        foreach (var (name, change) in changes)
            Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Reply(1, "READY", change: change), 1), "materials reply: " + name);
        Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Reply(1, "READY", proposal: cache, change: value => value["candidate_sha256"] = new string('0', 64)), 1), "proposal digest");
        Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Reply(1, "READY", proposal: Utf8("[1]")), 1), "proposal is not an object");
        Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Reply(1, "READY", proposal: Utf8("{\"a\":1,\"a\":2}")), 1), "proposal with duplicate keys");
        Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Utf8("[]"), 1), "reply is not an object");
        var receipts = new (string Name, string Receipt)[]
        {
            ("version", Receipt(change: value => value["version"] = 2)), ("type", Receipt(change: value => value["type"] = "OTHER")),
            ("correlation", Receipt(change: value => value["correlation_id"] = Fetch)), ("same probes", Receipt(change: value => value["fetch_id"] = Challenge)),
            ("uppercase probe", Receipt(change: value => value["challenge_id"] = Challenge.ToUpperInvariant())),
            ("usable on failure", Receipt("FETCH_FAILED", change: value => value["orchestrator_usable"] = true)),
            ("phase", Receipt(change: value => value["phase"] = "boot")), ("application", Receipt(change: value => value["app_version"] = "windows 0.2.17")),
            ("provisioning", Receipt(change: value => value["provisioning"] = "NOT_READY")), ("bootstrap", Receipt(change: value => value["bootstrap"] = "NOT_READY")),
            ("failure reason", Receipt("FETCH_FAILED", change: value => value["failure_reason"] = "NONE")),
            ("expired", Receipt(change: value => value["expires_at"] = 1000)), ("zero revision", Receipt(change: value => value["revision"] = 0)),
            ("unsafe integer", Receipt(change: value => value["revision"] = 9007199254740992)), ("fractional", Receipt(change: value => value["observed_at"] = 1000.5)),
            ("missing field", Receipt(change: value => value.Remove("failure_reason"))), ("extra field", Receipt(change: value => value["token"] = "x")),
            ("unknown result", Receipt(change: value => value["result"] = "FINE"))
        };
        foreach (var (name, receipt) in receipts)
            Rejects<MeshFailure>(() => MeshWire.MaterialsReply(Reply(3, "RECEIPT_READY", receipt: receipt), 3), "receipt: " + name);

        using var material = Material();
        var refresh = Body(MeshWire.Refresh(material, cache, 7, 200000, true, Challenge, Fetch));
        Check(Same(Names(refresh), "schema", "id", "action", "identity", "anchor", "wireguard_public", "cached", "underlying_index", "budget_ms", "required", "attempt") &&
            refresh.GetProperty("schema").GetInt32() == 1 && refresh.GetProperty("id").GetInt32() == 1 && refresh.GetProperty("action").GetString() == "refresh" &&
            refresh.GetProperty("identity").GetBytesFromBase64().SequenceEqual(Private) && refresh.GetProperty("anchor").GetBytesFromBase64().SequenceEqual(Anchor) &&
            refresh.GetProperty("wireguard_public").GetBytesFromBase64().SequenceEqual(Wireguard) && refresh.GetProperty("cached").GetRawText() == Encoding.UTF8.GetString(cache) &&
            refresh.GetProperty("underlying_index").GetInt32() == 7 && refresh.GetProperty("budget_ms").GetInt64() == 200000 && refresh.GetProperty("required").GetBoolean() &&
            Same(Names(refresh.GetProperty("attempt")), "challenge_id", "fetch_id") && refresh.GetProperty("attempt").GetProperty("challenge_id").GetString() == Challenge &&
            refresh.GetProperty("attempt").GetProperty("fetch_id").GetString() == Fetch, "refresh command");
        Check(!Body(MeshWire.Refresh(material, null, 7, 1, false, Challenge, Fetch)).TryGetProperty("cached", out _), "no cache is sent as an absent field");
        var inspect = Body(MeshWire.Inspect(Convert.ToBase64String(PublicIdentity), Anchor, cache));
        Check(Same(Names(inspect), "schema", "id", "action", "public", "anchor", "cached") && inspect.GetProperty("id").GetInt32() == 2 &&
            inspect.GetProperty("public").GetBytesFromBase64().SequenceEqual(PublicIdentity), "inspect command carries no private material");
        var receiptCommand = Body(MeshWire.Receipt(material, null, Challenge, Fetch, "restart", "windows-0.2.18", 2018, ""));
        Check(Same(Names(receiptCommand), "schema", "id", "action", "identity", "anchor", "wireguard_public", "attempt", "phase", "app_version", "version_code") &&
            receiptCommand.GetProperty("id").GetInt32() == 3 && receiptCommand.GetProperty("phase").GetString() == "restart" &&
            receiptCommand.GetProperty("app_version").GetString() == "windows-0.2.18" && receiptCommand.GetProperty("version_code").GetInt64() == 2018, "receipt command");
        Check(!Body(MeshWire.Receipt(material, cache, Challenge, Fetch, "import", "windows-0.2.18", 2018, "READY")).TryGetProperty("import_result", out _), "a ready import names no failure");
        Check(Body(MeshWire.Receipt(material, null, Challenge, Fetch, "import", "windows-0.2.18", 2018, "FETCH_FAILED")).GetProperty("import_result").GetString() == "FETCH_FAILED", "failed import result");
        var acknowledge = Body(MeshWire.Acknowledge(material, Receipt(), 7, 15000));
        Check(Same(Names(acknowledge), "schema", "id", "action", "identity", "anchor", "wireguard_public", "receipt", "underlying_index", "budget_ms") &&
            acknowledge.GetProperty("id").GetInt32() == 4 && acknowledge.GetProperty("receipt").GetProperty("result").GetString() == "READY", "acknowledgement command");
        var readiness = Utf8("{\"version\":1,\"nested\":{\"list\":[1,2,3]}}");
        var start = Body(MeshWire.Start(1, material, readiness, null, 2, 150000, 7));
        var settings = start.GetProperty("start");
        Check(Same(Names(start), "schema", "id", "action", "start") && start.GetProperty("action").GetString() == "start" &&
            Same(Names(settings), "attempt", "budget_ms", "profile", "resolver", "underlying_index", "readiness", "identity", "anchor") &&
            settings.GetProperty("attempt").GetInt64() == 2 && settings.GetProperty("budget_ms").GetInt64() == 150000 && settings.GetProperty("profile").GetString() == "P0" &&
            settings.GetProperty("resolver").GetString() == "1.1.1.1:53" && settings.GetProperty("underlying_index").GetInt32() == 7 &&
            settings.GetProperty("readiness").GetRawText() == Encoding.UTF8.GetString(readiness) && settings.GetProperty("identity").GetBytesFromBase64().SequenceEqual(Private), "start command");
        settings = Body(MeshWire.Start(1, material, readiness, "{\"links\":[\"a\"]}", 2, 150000, 7)).GetProperty("start");
        Check(Names(settings).Length == 9 && settings.GetProperty("meetings").GetRawText() == "{\"links\":[\"a\"]}", "start command with meetings");
        foreach (var action in new[] { "status", "routed", "stop" })
        {
            var command = Body(MeshWire.Command(5, action));
            Check(Same(Names(command), "schema", "id", "action") && command.GetProperty("id").GetUInt64() == 5 && command.GetProperty("action").GetString() == action, action + " command");
        }
        Rejects<ArgumentException>(() => MeshWire.Command(1, "start"), "start without material");
        Rejects<MeshProtocolException>(() => MeshWire.Refresh(material, new byte[MeshWire.MaxRequest], 7, 1, true, Challenge, Fetch), "request above the worker's limit");
        Rejects<ArgumentException>(() => new MeshIdentity(new byte[63], Wireguard, Anchor), "short identity");
        Rejects<ArgumentException>(() => new MeshIdentity(Private, Wireguard, Anchor, "P2"), "unknown profile");
        var erased = new MeshIdentity(Private, Wireguard, Anchor);
        erased.Dispose();
        Check(erased.Identity.All(value => value == 0) && Private[0] == 1, "disposal erases only the session's copy");
    }

    // A scripted native side: answers by action and records what the owner asked.
    sealed class Native
    {
        internal readonly List<JsonElement> Requests = new();
        internal readonly Dictionary<string, Func<JsonElement, byte[]>> Answers = new();
        internal Func<string, Task>? Before;
        internal TimeSpan Clock;
        internal readonly List<TimeSpan> Budgets = new();
        internal string[] Actions => Requests.Select(request => request.GetProperty("action").GetString()!).ToArray();

        internal async Task<byte[]> Exchange(byte[] frame, TimeSpan budget, CancellationToken token)
        {
            var request = Body(frame);
            Requests.Add(request);
            Budgets.Add(budget);
            string action = request.GetProperty("action").GetString()!;
            if (Before is not null) await Before(action);
            return Answers[action](request);
        }
    }

    static (Native Native, Memory Cache, Memory Receipts, MeshMaterials Owner) Owner(byte[]? stored = null)
    {
        var native = new Native();
        var cache = new Memory { Value = stored };
        var receipts = new Memory();
        var proposal = Utf8("{\"denied\":false,\"response\":{\"version\":1,\"token\":\"t\"},\"receipt_context\":{\"x\":1}}");
        native.Answers["refresh"] = _ => Reply(1, "READY", validated: true, proposal: proposal, result: "READY", change: value => value["source"] = "FRESH");
        native.Answers["inspect"] = _ => Reply(2, "READY", validated: true);
        native.Answers["receipt"] = request => Reply(3, "RECEIPT_READY", receipt: Receipt(request.TryGetProperty("import_result", out var result) ? result.GetString()! : "READY", request.GetProperty("phase").GetString()!));
        native.Answers["ack"] = _ => Reply(4, "ACK_RECEIVED");
        return (native, cache, receipts, new MeshMaterials(native.Exchange, cache, receipts, () => native.Clock, "windows-0.2.18", 2018));
    }

    static async Task Materials()
    {
        using var material = Material();
        var limit = TimeSpan.FromSeconds(200);

        var (native, cache, receipts, owner) = Owner();
        var readiness = await owner.Resolve(material, 7, limit, true, default);
        Check(Encoding.UTF8.GetString(readiness) == "{\"version\":1,\"token\":\"t\"}", "readiness is the stored response, byte for byte");
        Check(native.Actions.SequenceEqual(new[] { "receipt", "refresh", "inspect", "receipt", "ack" }), "first import: restart receipt, refresh, read-back inspection, import receipt, acknowledgement");
        Check(native.Requests[0].GetProperty("phase").GetString() == "restart" && !native.Requests[0].TryGetProperty("cached", out _), "restart receipt without a cache");
        Check(native.Requests[1].GetProperty("required").GetBoolean() && !native.Requests[1].TryGetProperty("cached", out _) && native.Requests[1].GetProperty("budget_ms").GetInt64() == 200000, "first refresh is required and bounded");
        Check(native.Requests[2].GetProperty("cached").GetRawText() == Encoding.UTF8.GetString(cache.Value!) && !native.Requests[2].TryGetProperty("identity", out _), "inspection reads back what was stored");
        Check(native.Requests[3].GetProperty("phase").GetString() == "import" && !native.Requests[3].TryGetProperty("import_result", out _) &&
            native.Requests[4].GetProperty("receipt").GetProperty("phase").GetString() == "import" && native.Requests[4].GetProperty("budget_ms").GetInt64() == 15000, "import receipt is acknowledged");
        string attempt = native.Requests[1].GetProperty("attempt").GetRawText();
        Check(native.Requests.Where(request => request.TryGetProperty("attempt", out _)).All(request => request.GetProperty("attempt").GetRawText() == attempt) &&
            native.Requests[1].GetProperty("attempt").GetProperty("challenge_id").GetString() != native.Requests[1].GetProperty("attempt").GetProperty("fetch_id").GetString(), "one attempt identifies every step");
        Check(owner.AcknowledgementState == "ACK_RECEIVED" && cache.Writes == 1 && Encoding.UTF8.GetString(receipts.Value!).EndsWith(",\"ack_state\":\"ACK_RECEIVED\"}", StringComparison.Ordinal), "receipt outcome is kept");
        Check(native.Budgets[0] == TimeSpan.FromSeconds(5) && native.Budgets[4] == TimeSpan.FromSeconds(15) && native.Budgets[1] == limit, "native budgets");

        native.Requests.Clear();
        native.Answers["refresh"] = _ => Reply(1, "READY", validated: true, change: value => value["source"] = "VALIDATED_CACHE");
        await owner.Resolve(material, 7, limit, false, default);
        Check(native.Actions.SequenceEqual(new[] { "refresh", "inspect" }) && !native.Requests[0].GetProperty("required").GetBoolean() &&
            native.Requests[0].GetProperty("cached").GetRawText() == Encoding.UTF8.GetString(cache.Value!) && cache.Writes == 1, "later attempts reuse the validated cache and report nothing new");

        (native, cache, receipts, owner) = Owner(Utf8("{\"denied\":false,\"response\":{\"version\":1},\"receipt_context\":{}}"));
        native.Answers["refresh"] = _ => Reply(1, "READY", validated: true);
        await owner.Resolve(material, 7, limit, true, default);
        Check(native.Actions.SequenceEqual(new[] { "receipt", "ack", "refresh", "inspect" }) && native.Requests[0].TryGetProperty("cached", out _), "an unacknowledged earlier import is reported after a restart");

        (native, cache, receipts, owner) = Owner();
        native.Answers["refresh"] = _ => Reply(1, "AUTHORIZATION_REJECTED", ok: false, result: "AUTHORIZATION_REJECTED");
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "denied refresh") == "AUTHORIZATION_REJECTED", "the native refusal is the failure");
        Check(native.Actions.SequenceEqual(new[] { "receipt", "refresh", "receipt", "ack" }) && native.Requests[2].GetProperty("import_result").GetString() == "AUTHORIZATION_REJECTED" &&
            !native.Requests[2].TryGetProperty("cached", out _) && cache.Value is null, "a refused import is reported and nothing is stored");

        (native, cache, receipts, owner) = Owner();
        native.Answers["refresh"] = _ => Reply(1, "FETCH_NETWORK_FAILURE", ok: false);
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "network failure") == "FETCH_NETWORK_FAILURE" && native.Actions.SequenceEqual(new[] { "receipt", "refresh" }), "no import result, no import receipt");

        (native, cache, receipts, owner) = Owner();
        native.Answers["inspect"] = _ => Reply(2, "MISSING");
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "read-back") == "PERSISTENCE_FAILED" &&
            native.Requests[^2].GetProperty("import_result").GetString() == "PERSISTENCE_FAILED", "a cache that does not validate after storing is a persistence failure");

        (native, cache, receipts, owner) = Owner();
        native.Answers["inspect"] = _ => Reply(2, "READY", validated: true, change: value =>
        {
            var other = new byte[64];
            value["public"] = Convert.ToBase64String(other);
            value["device"] = Convert.ToHexStringLower(SHA256.HashData(other))[..32];
        });
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "another identity") == "PERSISTENCE_FAILED", "inspection must name the same identity");

        foreach (var stored in new[] { "{\"denied\":true,\"response\":{\"version\":1}}", "{\"response\":{\"version\":1}}", "{\"denied\":false,\"response\":[1]}", "{\"denied\":false}" })
        {
            (native, cache, receipts, owner) = Owner();
            native.Answers["refresh"] = _ => Reply(1, "READY", validated: true, proposal: Utf8(stored), result: "READY");
            Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), stored) == "PERSISTENCE_FAILED", "unusable stored cache " + stored);
        }

        (native, cache, receipts, owner) = Owner();
        cache.Broken = true;
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "broken store") == "PERSISTENCE_FAILED" && native.Requests.Count == 0, "an unreadable store stops before any exchange");
        (native, cache, receipts, owner) = Owner(Utf8("not json"));
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "corrupt cache") == "PERSISTENCE_FAILED", "a corrupt cache is never replaced silently");

        (native, cache, receipts, owner) = Owner();
        native.Answers["receipt"] = _ => Reply(3, "INVALID_MATERIALS_COMMAND", ok: false);
        native.Answers["ack"] = _ => throw new IOException("offline");
        Check((await owner.Resolve(material, 7, limit, true, default)).Length > 0 && receipts.Value is null, "receipt failures never block a session");
        (native, cache, receipts, owner) = Owner();
        native.Answers["ack"] = _ => Reply(4, "NETWORK_TIMEOUT", ok: false);
        Check((await owner.Resolve(material, 7, limit, true, default)).Length > 0 && owner.AcknowledgementState == "ACK_PENDING", "an unacknowledged receipt stays pending");
        (native, cache, receipts, owner) = Owner();
        receipts.Broken = true;
        Check((await owner.Resolve(material, 7, limit, true, default)).Length > 0, "receipt storage failures never block a session");

        (native, cache, receipts, owner) = Owner();
        using (var cancel = new CancellationTokenSource())
        {
            native.Before = action => { if (action == "refresh") cancel.Cancel(); return Task.CompletedTask; };
            Check(await Fails(() => owner.Resolve(material, 7, limit, true, cancel.Token), "cancelled") == "CANCELLED" && native.Actions.SequenceEqual(new[] { "receipt", "refresh" }), "cancellation stops the transaction and reports nothing");
        }
        (native, cache, receipts, owner) = Owner();
        native.Before = action => { if (action == "inspect") native.Clock = limit; return Task.CompletedTask; };
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "deadline") == "DEADLINE", "the startup deadline covers the whole transaction");
        (native, cache, receipts, owner) = Owner();
        native.Clock = limit;
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "expired") == "DEADLINE" && native.Requests.Count == 0, "no exchange starts after the deadline");
        (native, cache, receipts, owner) = Owner();
        native.Answers["refresh"] = _ => Utf8("{\"schema\":1,\"id\":1,\"ok\":false,\"code\":\"INVALID_MATERIALS_COMMAND\",\"validated\":false,\"durable\":false,\"storage_required\":false,\"relay_available\":false}");
        Check(await Fails(() => owner.Resolve(material, 7, limit, true, default), "rejected command") == "MATERIALS_PROTOCOL_REJECTED", "a reply without an identity is a protocol failure");
    }

    sealed class Worker : IMeshWorker
    {
        internal readonly Queue<MeshWorkerReply> Replies = new();
        internal readonly List<string> Calls;
        internal MeshWorkerReply Last = new(true, "CONNECTED", null, "fcmesh0", 1280);
        internal Exception? Fault, CloseFault;
        internal long Attempt, Budget;
        internal int Underlying;
        internal string? Meetings, Knows = "{}";
        bool started;
        internal Worker(List<string> calls) { Calls = calls; }
        MeshWorkerReply Next() => Fault is not null && Replies.Count == 0 ? throw Fault : Replies.Count > 0 ? Last = Replies.Dequeue() : Last;
        public Task<MeshWorkerReply> Start(MeshIdentity materials, byte[] readiness, string? meetings, long attempt, long budget, int underlying)
        {
            Calls.Add("start");
            started = true;
            Attempt = attempt; Budget = budget; Underlying = underlying; Meetings = meetings;
            if (Encoding.UTF8.GetString(readiness) != "{\"version\":1,\"token\":\"t\"}") throw new Exception("readiness was not passed to the worker");
            return Task.FromResult(Next());
        }
        public Task<MeshWorkerReply> Call(string action)
        {
            Calls.Add(action);
            return Task.FromResult(started ? Next() : new(true, "DISCONNECTED", null, null, null, Knows));
        }
        public Task Close() { Calls.Add("close"); return CloseFault is null ? Task.CompletedTask : Task.FromException(CloseFault); }
    }

    sealed class Platform : IMeshPlatform
    {
        internal readonly List<string> Calls = new();
        internal readonly List<Worker> Workers = new();
        internal readonly List<double> Delays = new();
        internal readonly Queue<Action<Worker>> Scripts = new();
        internal Exception? PrepareFault, AttachFault, DetachFault;
        internal Func<Platform, Task>? Tick;
        internal Func<bool> Alive = () => true;
        internal TimeSpan Clock;
        public TimeSpan Now => Clock;
        public async Task Delay(TimeSpan time, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            Delays.Add(time.TotalSeconds);
            Clock += time;
            if (Tick is not null) await Tick(this);
            token.ThrowIfCancellationRequested();
        }
        public Task<int> Prepare(CancellationToken token) { Calls.Add("prepare"); return PrepareFault is null ? Task.FromResult(7) : Task.FromException<int>(PrepareFault); }
        public bool Usable(int underlying) => underlying == 7 && Alive();
        public IMeshWorker Launch()
        {
            Calls.Add("launch");
            var worker = new Worker(Calls);
            if (Scripts.Count > 0) Scripts.Dequeue()(worker);
            Workers.Add(worker);
            return worker;
        }
        public Task Attach(CancellationToken token) { Calls.Add("attach"); return AttachFault is null ? Task.CompletedTask : Task.FromException(AttachFault); }
        public Task Detach() { Calls.Add("detach"); return DetachFault is null ? Task.CompletedTask : Task.FromException(DetachFault); }
    }

    static readonly MeshWorkerReply Connecting = new(true, "CONNECTING", null, null, null), Transport = new(true, "TRANSPORT_READY", null, null, null),
        Packet = new(true, "PACKET_READY", null, "fcmesh0", 1280), Confirming = new(true, "ROUTE_CONFIRMING", null, "fcmesh0", 1280),
        Connected = new(true, "CONNECTED", null, "fcmesh0", 1280);
    static MeshWorkerReply Failed(string reason) => new(true, "FAILED", reason, null, null);
    static void Healthy(Worker worker) { foreach (var reply in new[] { Connecting, Transport, Packet, Confirming, Connected }) worker.Replies.Enqueue(reply); }

    static (Platform Platform, Native Native, MeshSupervisor Supervisor) Session()
    {
        var platform = new Platform();
        var (native, _, _, owner) = Owner();
        return (platform, native, new MeshSupervisor(platform, new MeshMaterials(native.Exchange, new Memory(), new Memory(), () => platform.Clock, "windows-0.2.18", 2018)));
    }

    // What a worker tells of the meetings goes to the next one, also after the service has been
    // started anew, and no trouble with its storage reaches a session.
    static async Task Meetings()
    {
        const string first = "{\"links\":[\"a\"]}", ended = "{\"links\":[\"a\"],\"lately\":{\"broken\":\"now\"}}";
        using var material = Material();
        var stored = new Memory();
        string? knows = "{}";
        async Task<string?[]> Run(IMeshStore? store, params MeshWorkerReply[][] scripts)
        {
            var platform = new Platform();
            var (native, _, _, _) = Owner();
            var supervisor = new MeshSupervisor(platform, new MeshMaterials(native.Exchange, new Memory(), new Memory(), () => platform.Clock, "windows-0.2.18", 2018,
                store is null ? null : new MeshMeetings(store)));
            foreach (var script in scripts) platform.Scripts.Enqueue(worker => { worker.Knows = knows; foreach (var reply in script) worker.Replies.Enqueue(reply); });
            await supervisor.Run(material, default);
            Check(platform.Calls.Take(4).SequenceEqual(store is null ? ["prepare", "launch", "start", "status"] : ["prepare", "launch", "status", "start"]),
                "only a service that keeps meetings asks the worker for them: " + string.Join(",", platform.Calls));
            Check(supervisor.Status.Detail == "RELIABLE_PROTOCOL", "meetings change nothing else in a session: " + supervisor.Status);
            return platform.Workers.Select(worker => worker.Meetings).ToArray();
        }
        MeshWorkerReply Lost(string? told) => Failed("NETWORK_TIMEOUT") with { Meetings = told };
        MeshWorkerReply Over(string? told) => Failed("RELIABLE_PROTOCOL") with { Meetings = told };

        var given = await Run(null, [Connecting, Over(null)]);
        Check(given.SequenceEqual([null]), "a service that keeps nothing gives no meetings");
        given = await Run(stored, [Connecting, Transport with { Meetings = first }, Lost(ended)], [Connecting, Over(null)]);
        Check(given.SequenceEqual(["{}", ended]) && stored.Writes == 2 && Encoding.UTF8.GetString(stored.Value!) == ended, "the next worker is given what the last one has told at its end: " + string.Join(" ", given));
        given = await Run(stored, [Connecting, Over(ended)]);
        Check(given.SequenceEqual([ended]) && stored.Writes == 2, "a new service process goes on with it and writes only what is new");
        knows = null;
        given = await Run(stored, [Connecting, Over(null)]);
        Check(given.SequenceEqual([null]) && stored.Writes == 2, "a worker of an older engine, which refuses unknown fields, gets no meetings and leaves them stored");
        knows = "{}";
        foreach (var damaged in new[] { "", "[]", "{", "{\"a\":1,\"a\":2}", "{\"links\":[\"" + new string('a', MeshWire.MaxMeetings) + "\"]}" })
        {
            var store = new Memory { Value = Utf8(damaged) };
            given = await Run(store, [Connecting, Lost(first)], [Connecting, Over(first)]);
            Check(given.SequenceEqual(["{}", first]) && Encoding.UTF8.GetString(store.Value) == first, "damaged meetings are as good as none and are replaced");
        }
        given = await Run(new Memory { Broken = true }, [Connecting, Lost(first)], [Connecting, Over(ended)]);
        Check(given.SequenceEqual(["{}", first]), "a service whose storage fails still knows what it was told");
    }

    static async Task Supervisor()
    {
        using var material = Material();

        var (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(Healthy);
            var seen = new List<string>();
            platform.Tick = current =>
            {
                var status = supervisor.Status;
                seen.Add(status.State + "/" + status.Notice);
                if (status.State == "on" && current.Delays.Count >= 6) cancel.Cancel();
                return Task.CompletedTask;
            };
            Check(supervisor.Status == ("pending", null, null, null), "a session starts pending");
            await supervisor.Run(material, cancel.Token);
            Check(platform.Calls.SequenceEqual(new[] { "prepare", "launch", "start", "status", "status", "attach", "routed", "status", "status", "status", "close", "detach" }),
                "order: preflight, worker, packet path, routes, route assertion; the worker closes before routes are removed: " + string.Join(",", platform.Calls));
            Check(seen.Take(4).SequenceEqual(new[] { "pending/mesh-transport", "pending/mesh-transport", "pending/mesh-routes", "on/" }) && supervisor.Status == ("off", null, null, null),
                "stages are visible while connecting, on only after CONNECTED, off after Disconnect: " + string.Join(",", seen));
            Check(platform.Workers[0].Attempt == 1 && platform.Workers[0].Budget == 200000 && platform.Workers[0].Underlying == 7 &&
                native.Requests.First(request => request.GetProperty("action").GetString() == "refresh").GetProperty("required").GetBoolean(), "first attempt requires fresh material within the startup budget");
        }

        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(worker => { Healthy(worker); worker.Replies.Enqueue(Failed("HEALTH_UNAVAILABLE")); });
            platform.Scripts.Enqueue(Healthy);
            var seen = new List<(string, string?, string?, string?)>();
            platform.Tick = current =>
            {
                seen.Add(supervisor.Status);
                if (current.Workers.Count == 2 && supervisor.Status.State == "on") cancel.Cancel();
                return Task.CompletedTask;
            };
            await supervisor.Run(material, cancel.Token);
            Check(seen.Contains(("pending", "mesh-reconnecting", "HEALTH_UNAVAILABLE", null)) && platform.Delays.Contains(2) && platform.Workers[1].Attempt == 2 &&
                platform.Calls.Count(call => call == "detach") == 2 && platform.Calls.Count(call => call == "close") == 2 && supervisor.Status.State == "off",
                "a lost session is cleaned, retried after two seconds and restored");
            Check(native.Requests.Where(request => request.GetProperty("action").GetString() == "refresh").Select(request => request.GetProperty("required").GetBoolean()).SequenceEqual(new[] { true, false }),
                "a reconnect may use the validated cache");
        }

        (platform, native, supervisor) = Session();
        for (int index = 0; index < 5; index++) platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("NETWORK_TIMEOUT")));
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-recovery-exhausted", "NETWORK_TIMEOUT", null) && platform.Workers.Count == 5 && platform.Delays.SequenceEqual(new double[] { 2, 4, 8, 16 }) &&
            platform.Calls.Count(call => call == "detach") == 5, "five failed attempts with growing pauses end the session");

        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            int cycle = 0;
            for (int index = 0; index < 7; index++) platform.Scripts.Enqueue(worker => { Healthy(worker); worker.Replies.Enqueue(Failed("REMOTE_RESET")); });
            platform.Tick = current => { if (current.Workers.Count == 7 && supervisor.Status.State == "on" && ++cycle > 0) cancel.Cancel(); return Task.CompletedTask; };
            await supervisor.Run(material, cancel.Token);
            Check(platform.Workers.Count == 7 && supervisor.Status == ("off", null, null, null), "a session that keeps reconnecting successfully is not abandoned");
        }

        var refusals = new (string Reason, string Error, string Detail)[]
        {
            ("FAMILY_REJECTED", "mesh-access-denied", "FAMILY_REJECTED"), ("RELIABLE_PROTOCOL", "mesh-session-failed", "RELIABLE_PROTOCOL"),
            ("SOMETHING_NEW", "mesh-session-failed", "AUTH_OR_STARTUP_FAILED"), ("CANCELLED", "mesh-session-failed", "CANCELLED")
        };
        foreach (var (reason, error, detail) in refusals)
        {
            (platform, native, supervisor) = Session();
            platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed(reason)));
            await supervisor.Run(material, default);
            Check(supervisor.Status == ("off", error, detail, null) && platform.Workers.Count == 1 && platform.Calls.Last() == "detach", "permanent worker failure " + reason);
        }

        (platform, native, supervisor) = Session();
        native.Answers["refresh"] = _ => Reply(1, "AUTHORIZATION_REJECTED", ok: false, result: "AUTHORIZATION_REJECTED");
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-access-denied", "AUTHORIZATION_REJECTED", null) && platform.Workers.Count == 0 && platform.Calls.SequenceEqual(new[] { "prepare", "detach" }),
            "a device without MESH access never starts a worker");

        var protocol = new (string Name, Action<Worker> Script)[]
        {
            ("another interface", worker => { worker.Replies.Enqueue(Connecting); worker.Replies.Enqueue(Packet with { Interface = "fcmesh1" }); }),
            ("another MTU", worker => worker.Replies.Enqueue(Packet with { Mtu = 1500 })),
            ("connected without routes", worker => worker.Replies.Enqueue(Connected)),
            ("packet path twice", worker => { worker.Replies.Enqueue(Packet); worker.Replies.Enqueue(Packet); }),
            ("rejected command", worker => worker.Replies.Enqueue(Connecting with { Ok = false })),
            ("unknown stage", worker => worker.Replies.Enqueue(Connecting with { State = "READY" }))
        };
        foreach (var (name, script) in protocol)
        {
            (platform, native, supervisor) = Session();
            platform.Scripts.Enqueue(script);
            await supervisor.Run(material, default);
            Check(supervisor.Status == ("off", "mesh-session-failed", "WORKER_PROTOCOL_REJECTED", null) && platform.Calls.Last() == "detach" && platform.Calls.Contains("close"), "worker protocol: " + name);
        }

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(Healthy);
        platform.AttachFault = new IOException("routes");
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-session-failed", "NETWORK_SETUP_FAILED", null) && !platform.Calls.Contains("routed") && platform.Calls.TakeLast(2).SequenceEqual(new[] { "close", "detach" }),
            "routes that cannot be set are never asserted to the worker and are still cleaned");

        (platform, native, supervisor) = Session();
        platform.PrepareFault = new IOException("conflict");
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-session-failed", "NETWORK_SETUP_FAILED", null) && native.Requests.Count == 0, "a network conflict stops before any exchange");

        (platform, native, supervisor) = Session();
        platform.PrepareFault = new MeshFailure("UNDERLAY_UNAVAILABLE");
        platform.Tick = current => { if (current.Delays.Count == 2) current.PrepareFault = null; return Task.CompletedTask; };
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("FAMILY_REJECTED")));
        await supervisor.Run(material, default);
        Check(platform.Delays.Take(2).SequenceEqual(new double[] { 2, 4 }) && supervisor.Status.Detail == "FAMILY_REJECTED" && platform.Workers[0].Attempt == 3, "a missing uplink is waited for");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(Healthy);
        platform.DetachFault = new IOException("policy");
        using (var cancel = new CancellationTokenSource())
        {
            platform.Tick = _ => { if (supervisor.Status.State == "on") cancel.Cancel(); return Task.CompletedTask; };
            await supervisor.Run(material, cancel.Token);
            Check(supervisor.Status == ("pending", "mesh-cleanup-required", "CANCELLED", null), "network settings that cannot be restored keep the session closed to new connections");
        }
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Failed("NETWORK_TIMEOUT")); worker.CloseFault = new IOException("alive"); });
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("pending", "mesh-cleanup-required", "NETWORK_TIMEOUT", null) && platform.Workers.Count == 1 && platform.Calls.Last() == "detach", "a worker that cannot be stopped is never retried over");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Connecting));
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("FAMILY_REJECTED")));
        await supervisor.Run(material, default);
        Check(platform.Delays.Count(delay => delay == 1) == 235 && platform.Workers.Count == 2, "a worker that never becomes ready is replaced after the startup and routing deadlines");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { Healthy(worker); });
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("FAMILY_REJECTED")));
        bool alive = true;
        platform.Alive = () => alive;
        platform.Tick = current => { if (supervisor.Status.State == "on") alive = false; else if (current.Workers.Count == 1 && current.Delays.Last() == 2) alive = true; return Task.CompletedTask; };
        await supervisor.Run(material, default);
        Check(platform.Workers.Count == 2 && platform.Calls.Count(call => call == "detach") == 2, "a lost uplink restarts the session on the current one");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Connecting); worker.Fault = new EndOfStreamException(); });
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Connecting); worker.Fault = new TimeoutException(); });
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Connecting); worker.Fault = new MeshProtocolException(); });
        await supervisor.Run(material, default);
        Check(platform.Workers.Count == 3 && supervisor.Status == ("off", "mesh-session-failed", "PACKET_OR_IPC_FAILED", null), "a worker that exits or stalls is replaced; a malformed reply is not retried");

        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("NETWORK_ERROR")));
            platform.Tick = current => { if (current.Delays.Last() == 2) cancel.Cancel(); return Task.CompletedTask; };
            await supervisor.Run(material, cancel.Token);
            Check(supervisor.Status == ("off", null, null, null) && platform.Workers.Count == 1, "Disconnect during a pause ends the session without an error");
        }
        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            cancel.Cancel();
            await supervisor.Run(material, cancel.Token);
            Check(supervisor.Status == ("off", null, null, null) && platform.Calls.Count == 0, "a cancelled session touches nothing");
        }
        // A computer that sleeps or changes Wi-Fi has no uplink for a while. An established
        // session waits for it without spending its attempts.
        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(Healthy);
            platform.Scripts.Enqueue(Healthy);
            bool linked = true;
            int checks = 0;
            platform.Alive = () => linked;
            platform.Tick = current =>
            {
                if (current.Workers.Count == 1 && supervisor.Status.State == "on") { linked = false; current.PrepareFault = new MeshFailure("UNDERLAY_UNAVAILABLE"); }
                else if (current.Workers.Count == 1 && supervisor.Status.Detail == "UNDERLAY_UNAVAILABLE" && ++checks == 8) { linked = true; current.PrepareFault = null; }
                else if (current.Workers.Count == 2 && supervisor.Status.State == "on") cancel.Cancel();
                return Task.CompletedTask;
            };
            await supervisor.Run(material, cancel.Token);
            var pauses = platform.Delays.Where(delay => delay != 1).ToArray();
            Check(platform.Workers.Count == 2 && supervisor.Status == ("off", null, null, null) && pauses.SequenceEqual(new double[] { 2, 2, 4, 8, 16, 30, 30, 30, 30 }) &&
                platform.Calls.Count(call => call == "prepare") == 10, "an established session waits for the network to return: " + string.Join(",", pauses));
        }
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(Healthy);
        {
            bool linked = true;
            platform.Alive = () => linked;
            platform.Tick = current =>
            {
                if (supervisor.Status.State == "on") { linked = false; current.PrepareFault = new MeshFailure("UNDERLAY_UNAVAILABLE"); }
                return Task.CompletedTask;
            };
            var started = platform.Clock;
            await supervisor.Run(material, default);
            var waited = platform.Delays.Where(delay => delay != 1).Skip(1).Sum();
            Check(supervisor.Status == ("off", "mesh-recovery-exhausted", "UNDERLAY_UNAVAILABLE", null) && platform.Workers.Count == 1 && waited >= 300 && waited < 360,
                "a computer that stays without a network for five minutes ends the session: " + waited);
        }
        (platform, native, supervisor) = Session();
        platform.PrepareFault = new MeshFailure("UNDERLAY_UNAVAILABLE");
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-recovery-exhausted", "UNDERLAY_UNAVAILABLE", null) && platform.Delays.SequenceEqual(new double[] { 2, 4, 8, 16 }) && platform.Workers.Count == 0,
            "a first connection without a network is not waited for beyond the usual attempts");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Failed("NETWORK_TIMEOUT")); worker.CloseFault = new IOException("alive"); });
        await supervisor.Run(material, default);
        supervisor.Cleaned();
        Check(supervisor.Status == ("off", null, null, null), "a later successful cleanup ends a session that could not be cleaned");
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("FAMILY_REJECTED")));
        await supervisor.Run(material, default);
        supervisor.Cleaned();
        Check(supervisor.Status == ("off", "mesh-access-denied", "FAMILY_REJECTED", null), "a cleanup report changes nothing else");

        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("NETWORK_ERROR")));
        platform.Tick = current => current.Delays.Last() == 2 ? throw new InvalidOperationException("unexpected") : Task.CompletedTask;
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("pending", "mesh-cleanup-required", "PACKET_OR_IPC_FAILED", null), "an unexpected fault never leaves the session reported as cleanly off");

        // The network drops between the uplink check and the worker's start.
        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(new(false, "DISCONNECTED", "UNDERLAY_UNAVAILABLE", null, null)));
            platform.Scripts.Enqueue(Healthy);
            platform.Tick = _ => { if (supervisor.Status.State == "on") cancel.Cancel(); return Task.CompletedTask; };
            await supervisor.Run(material, cancel.Token);
            Check(platform.Workers.Count == 2 && platform.Delays[0] == 2 && supervisor.Status == ("off", null, null, null), "an uplink lost before the worker starts is retried");
        }
        // The transport ends while the routes are being set: the next status names the reason.
        foreach (var (reason, retried) in new[] { ("REMOTE_RESET", true), ("FAMILY_REJECTED", false) })
        {
            (platform, native, supervisor) = Session();
            platform.Scripts.Enqueue(worker =>
            {
                foreach (var reply in new[] { Connecting, Packet, new(false, "FAILED", "ROUTE_ACK_REJECTED", null, null), Failed(reason) }) worker.Replies.Enqueue(reply);
            });
            platform.Scripts.Enqueue(worker => worker.Replies.Enqueue(Failed("RELIABLE_PROTOCOL")));
            await supervisor.Run(material, default);
            Check(platform.Workers.Count == (retried ? 2 : 1) && supervisor.Status.Detail == (retried ? "RELIABLE_PROTOCOL" : reason), "a transport lost during route setup keeps its own reason: " + reason);
        }
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Packet); worker.Replies.Enqueue(Packet with { Ok = false, Error = "ROUTE_ACK_REJECTED" }); });
        await supervisor.Run(material, default);
        Check(supervisor.Status.Detail == "WORKER_PROTOCOL_REJECTED" && platform.Workers.Count == 1, "a live worker that refuses its routes is still a protocol violation");

        // What the accepted worker answers when a session ends between its packet path and CONNECTED
        // (clients/mesh/worker/server.go): UNKNOWN, whether the transport closed after the routes were
        // acknowledged or its own 30 seconds for the routes ran out and it refused the acknowledgement.
        var interrupted = new (string Name, MeshWorkerReply[] Replies)[]
        {
            ("the transport closes while the routes are confirmed", new[] { Connecting, Packet, Confirming, Failed("UNKNOWN") }),
            ("the worker stops waiting for the routes", new[] { Connecting, Packet, new(false, "FAILED", "ROUTE_ACK_REJECTED", null, null), Failed("UNKNOWN") })
        };
        foreach (var (name, replies) in interrupted)
        {
            (platform, native, supervisor) = Session();
            using var cancel = new CancellationTokenSource();
            platform.Scripts.Enqueue(worker => { foreach (var reply in replies) worker.Replies.Enqueue(reply); });
            platform.Scripts.Enqueue(Healthy);
            (string State, string? Error, string? Detail, string? Notice) paused = default;
            platform.Tick = current =>
            {
                if (current.Workers.Count == 1 && current.Delays.Last() == 2) paused = supervisor.Status;
                if (supervisor.Status.State == "on") cancel.Cancel();
                return Task.CompletedTask;
            };
            await supervisor.Run(material, cancel.Token);
            Check(platform.Workers.Count == 2 && paused == ("pending", "mesh-retrying", "ROUTING_INTERRUPTED", null) && supervisor.Status == ("off", null, null, null),
                "a session lost during route setup is retried: " + name);
        }
        (platform, native, supervisor) = Session();
        for (int index = 0; index < MeshSupervisor.Attempts; index++)
            platform.Scripts.Enqueue(worker => { foreach (var reply in new[] { Connecting, Packet, Confirming, Failed("UNKNOWN") }) worker.Replies.Enqueue(reply); });
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-recovery-exhausted", "ROUTING_INTERRUPTED", null) && platform.Workers.Count == MeshSupervisor.Attempts &&
            platform.Delays.Where(delay => delay != 1).SequenceEqual(new double[] { 2, 4, 8, 16 }), "route setup that keeps losing the session ends after the usual attempts");
        // Outside that window an unnamed failure may be a refusal, and is not retried.
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { worker.Replies.Enqueue(Connecting); worker.Replies.Enqueue(Failed("UNKNOWN")); });
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-session-failed", "AUTH_OR_STARTUP_FAILED", null) && platform.Workers.Count == 1, "an unnamed failure before the packet path is not retried");
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { Healthy(worker); worker.Replies.Enqueue(Failed("UNKNOWN")); });
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-session-failed", "AUTH_OR_STARTUP_FAILED", null) && platform.Workers.Count == 1, "an unnamed failure of a connected session is not retried");
        (platform, native, supervisor) = Session();
        platform.Scripts.Enqueue(worker => { foreach (var reply in new[] { Connecting, Packet, Confirming, Failed("FAMILY_REJECTED") }) worker.Replies.Enqueue(reply); });
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-access-denied", "FAMILY_REJECTED", null) && platform.Workers.Count == 1, "a refusal during route setup is still a refusal");

        // The worker keeps a cooldown even for a failed fetch and answers MISSING when a refresh is not required.
        (platform, native, supervisor) = Session();
        native.Answers["refresh"] = request => request.GetProperty("required").GetBoolean() ? Reply(1, "CHALLENGE_TEMPORARY_SERVER_FAILURE", ok: false) : Reply(1, "MISSING", ok: false);
        await supervisor.Run(material, default);
        Check(supervisor.Status == ("off", "mesh-recovery-exhausted", "CHALLENGE_TEMPORARY_SERVER_FAILURE", null) && platform.Delays.SequenceEqual(new double[] { 2, 4, 8, 16 }),
            "a gateway that cannot be reached is asked in all five attempts and its reason is kept");

        // The clock runs on while the computer sleeps. The sleep is not time spent waiting.
        (platform, native, supervisor) = Session();
        using (var cancel = new CancellationTokenSource())
        {
            platform.Scripts.Enqueue(Healthy);
            platform.Scripts.Enqueue(Healthy);
            bool linked = true;
            int checks = 0;
            platform.Alive = () => linked;
            platform.Tick = current =>
            {
                if (current.Workers.Count == 1 && supervisor.Status.State == "on") { linked = false; current.PrepareFault = new MeshFailure("UNDERLAY_UNAVAILABLE"); }
                else if (current.Workers.Count == 1 && supervisor.Status.Detail == "UNDERLAY_UNAVAILABLE")
                {
                    checks++;
                    if (checks == 9) current.Clock += TimeSpan.FromHours(1);
                    if (checks == 12) { linked = true; current.PrepareFault = null; }
                }
                else if (current.Workers.Count == 2 && supervisor.Status.State == "on") cancel.Cancel();
                return Task.CompletedTask;
            };
            await supervisor.Run(material, cancel.Token);
            var pauses = platform.Delays.Where(delay => delay != 1).Skip(1).ToArray();
            Check(platform.Workers.Count == 2 && supervisor.Status == ("off", null, null, null) && pauses.SequenceEqual(new double[] { 2, 4, 8, 16, 30, 30, 30, 30, 30, 2, 4, 8 }),
                "a session that slept for an hour gets its waiting time again: " + string.Join(",", pauses));
        }

        Check(MeshSupervisor.IsTransient("WORKER_EXITED") && MeshSupervisor.IsTransient("ROUTING_INTERRUPTED") && !MeshSupervisor.IsTransient("AUTHORIZATION_REJECTED") &&
            !MeshSupervisor.IsTransient("AUTH_OR_STARTUP_FAILED") && !MeshSupervisor.IsTransient("UNKNOWN"), "transient classification");
    }

    // The real worker: only actions that need no network and change nothing on the computer.
    static async Task Conformance(string executable)
    {
        using var material = Material();
        Process Launch(string mode) => Process.Start(MeshProcess.StartInfo(executable, mode)) ?? throw new IOException("worker start");
        Task<byte[]> Ask(byte[] frame) => MeshProcess.Exchange(Launch("--materials-stdio"), null, frame, TimeSpan.FromSeconds(20), default);

        using (var version = Process.Start(new ProcessStartInfo(executable, "--version") { RedirectStandardOutput = true, UseShellExecute = false })!)
        {
            using var document = JsonDocument.Parse(await version.StandardOutput.ReadToEndAsync());
            await version.WaitForExitAsync();
            var root = document.RootElement;
            Check(version.ExitCode == 0 && root.GetProperty("bridge_protocol").GetInt32() == 1 && root.GetProperty("materials_protocol").GetInt32() == 1 &&
                root.GetProperty("profiles").EnumerateArray().Select(item => item.GetString()).SequenceEqual(new[] { "P0", "P1" }), "worker speaks protocol 1 with P0 and P1");
            Console.WriteLine($"MESH worker under test: {root.GetProperty("os").GetString()}/{root.GetProperty("arch").GetString()}, source {root.GetProperty("source_manifest").GetString()}");
        }

        var publicKey = new byte[64];
        new Org.BouncyCastle.Crypto.Parameters.X25519PrivateKeyParameters(Private, 0).GeneratePublicKey().GetEncoded().CopyTo(publicKey, 0);
        new Org.BouncyCastle.Crypto.Parameters.Ed25519PrivateKeyParameters(Private, 32).GeneratePublicKey().GetEncoded().CopyTo(publicKey, 32);
        string publicText = Convert.ToBase64String(publicKey);

        var inspected = MeshWire.MaterialsReply(await Ask(MeshWire.Inspect(publicText, Anchor, Utf8("{}"))), 2);
        Check(inspected.Ok && !inspected.Validated && inspected.Code != "READY" && inspected.Public == publicText && inspected.Proposal is null, "worker inspects an empty cache without accepting it: " + inspected.Code);
        var receipt = MeshWire.MaterialsReply(await Ask(MeshWire.Receipt(material, null, Challenge, Fetch, "restart", "windows-0.2.18", 2018, "")), 3);
        Check(receipt.Ok && receipt.Code == "RECEIPT_READY" && receipt.Receipt is not null && receipt.Public == publicText, "worker derives this identity and builds a receipt this client accepts");
        var failure = MeshWire.MaterialsReply(await Ask(MeshWire.Receipt(material, null, Challenge, Fetch, "import", "windows-0.2.18", 2018, "FETCH_FAILED")), 3);
        using (var document = JsonDocument.Parse(failure.Receipt!))
            Check(failure.Code == "RECEIPT_READY" && document.RootElement.GetProperty("result").GetString() == "FETCH_FAILED" && document.RootElement.GetProperty("app_version").GetString() == "windows-0.2.18", "worker builds a failure receipt");
        const int absent = 2147483000;
        var refresh = MeshWire.MaterialsReply(await Ask(MeshWire.Refresh(material, null, absent, 1000, true, Challenge, Fetch)), 1);
        Check(!refresh.Ok && refresh.Code == "UNDERLAY_UNAVAILABLE" && refresh.Public == publicText, "worker accepts the refresh command and refuses a missing uplink");
        var acknowledged = MeshWire.MaterialsReply(await Ask(MeshWire.Acknowledge(material, receipt.Receipt!, absent, 1000)), 4);
        Check(!acknowledged.Ok && acknowledged.Code == "UNDERLAY_UNAVAILABLE", "worker accepts the acknowledgement command and refuses a missing uplink");
        Check(await Fails(async () => MeshWire.MaterialsReply(await Ask(MeshWire.Frame(Utf8("{\"schema\":1,\"id\":1,\"action\":\"refresh\",\"anchor\":\"AA==\"}"), MeshWire.MaxRequest)), 1), "invalid command") == "MATERIALS_PROTOCOL_REJECTED",
            "an invalid command is answered without an identity and rejected here");
        Check(await Fails(() => Ask(MeshWire.Frame(Utf8("{\"schema\":1,\"id\":1,\"action\":\"refresh\",\"unknown\":1}"), MeshWire.MaxRequest)), "unknown field") == "MATERIALS_WORKER_FAILED", "worker refuses unknown fields");
        var readiness = Utf8("{\"version\":1}");

        using (var worker = new MeshProcess(Launch("--stdio")))
        {
            var status = await worker.Call("status");
            Check(status.Ok && status.State == "DISCONNECTED" && status.Interface is null && status.Meetings is null or "{}", "idle worker is disconnected");
            Console.WriteLine("MESH worker keeps meetings: " + (status.Meetings is null ? "no, its engine is older" : "yes"));
            var routed = await worker.Call("routed");
            Check(!routed.Ok && routed.Error == "ROUTE_ACK_REJECTED" && routed.State == "DISCONNECTED", "routes cannot be asserted before the packet path exists");
            var start = await worker.Start(material, readiness, status.Meetings, 1, 5000, absent);
            Check(!start.Ok && start.Error == "UNDERLAY_UNAVAILABLE" && start.State == "DISCONNECTED", "worker accepts the start command and refuses a missing uplink");
            await worker.Close();
        }

        int underlying = NetworkInterface.GetAllNetworkInterfaces().Where(nic => nic.OperationalStatus == OperationalStatus.Up &&
            nic.NetworkInterfaceType != NetworkInterfaceType.Loopback && nic.Supports(NetworkInterfaceComponent.IPv4) &&
            nic.GetIPProperties().UnicastAddresses.Any(address => address.Address.AddressFamily == AddressFamily.InterNetwork))
            .Select(nic => nic.GetIPProperties().GetIPv4Properties().Index).FirstOrDefault();
        if (underlying > 0)
        {
            using var worker = new MeshProcess(Launch("--stdio"));
            var start = await worker.Start(material, readiness, null, 1, 5000, underlying);
            Check(start.Ok && start.State is "CONNECTING" or "FAILED", "worker starts an attempt on a real uplink: " + start.State + "/" + start.Error);
            MeshWorkerReply status = start;
            bool exited = false;
            try
            {
                for (int index = 0; index < 100 && status.State != "FAILED"; index++)
                {
                    await Task.Delay(100);
                    status = await worker.Call("status");
                }
            }
            catch (IOException) { exited = true; }
            if (exited)
            {
                // The accepted worker closes a nil connection after a failed dial and exits
                // instead of reporting FAILED. The session treats that as WORKER_EXITED.
                Console.WriteLine("MESH worker ended the refused attempt by exiting, not by reporting FAILED.");
            }
            else
            {
                Check(status.Ok && status.State == "FAILED" && MeshWire.IsCode(status.Error) && status.Interface is null, "readiness that is not signed for this device ends the attempt before any adapter exists: " + status.State + "/" + status.Error);
                Console.WriteLine("MESH worker refused unsigned readiness: " + status.Error);
                var second = await worker.Start(material, readiness, null, 2, 5000, underlying);
                Check(!second.Ok && second.Error == "START_REJECTED", "one process serves one attempt");
            }
            await worker.Close();
        }
        else Console.WriteLine("MESH worker start on a real uplink skipped: no IPv4 interface is up");

        using (var worker = new MeshProcess(Launch("--stdio")))
        {
            Check((await worker.Call("status")).Ok, "worker answers before close");
            var timer = Stopwatch.StartNew();
            await worker.Close();
            await worker.Close();
            Check(timer.Elapsed < TimeSpan.FromSeconds(4), "stop is acknowledged and the process exits");
        }
        Console.WriteLine("MESH worker wire conformance passed.");
    }

    sealed class StandInPlatform(string executable, Func<TimeSpan> clock) : IMeshPlatform
    {
        // Why the service could not confirm that a worker was gone, if that happened.
        internal string? CloseFault;
        public TimeSpan Now => clock();
        // The pauses between attempts are the product's; here only their order matters.
        public Task Delay(TimeSpan time, CancellationToken token) => Task.Delay(time / 4, token);
        public Task<int> Prepare(CancellationToken token) => Task.FromResult(1);
        public bool Usable(int underlying) => true;
        public IMeshWorker Launch() => new Watched(
            new MeshProcess(Process.Start(MeshProcess.StartInfo(executable, "--stdio")) ?? throw new IOException("stand-in start")), this);
        public Task Attach(CancellationToken token) => Task.CompletedTask;
        public Task Detach() => Task.CompletedTask;

        sealed class Watched(IMeshWorker worker, StandInPlatform owner) : IMeshWorker
        {
            public Task<MeshWorkerReply> Start(MeshIdentity materials, byte[] readiness, string? meetings, long attempt, long budget, int underlying) =>
                worker.Start(materials, readiness, meetings, attempt, budget, underlying);
            public Task<MeshWorkerReply> Call(string action) => worker.Call(action);
            public async Task Close()
            {
                try { await worker.Close(); }
                catch (Exception fault) { owner.CloseFault = fault.GetType().Name + ": " + fault.Message; throw; }
            }
        }
    }

    // Windows PowerShell in a process of its own, started the way the service starts its network script.
    static string Windows(string script)
    {
        var info = new ProcessStartInfo(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "WindowsPowerShell", "v1.0", "powershell.exe"))
        {
            UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true
        };
        // With its error stream redirected Windows PowerShell also writes progress records there,
        // so progress is switched off and that stream only counts when the script fails.
        string command = "$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue';" + script;
        foreach (var argument in new[] { "-NoProfile", "-NonInteractive", "-EncodedCommand", Convert.ToBase64String(Encoding.Unicode.GetBytes(command)) })
            info.ArgumentList.Add(argument);
        // A PowerShell 7 parent leaves its module path in the environment; Windows PowerShell needs its own.
        info.Environment.Remove("PSModulePath");
        using var process = Process.Start(info) ?? throw new IOException("powershell start");
        var failure = process.StandardError.ReadToEndAsync();
        string output = process.StandardOutput.ReadToEnd().Trim();
        process.WaitForExit();
        return process.ExitCode == 0 ? output : $"failed with {process.ExitCode}: {output} {failure.Result.Trim()}";
    }

    // The "cleanup" of MeshNetwork.ps1 with the Windows network cmdlets replaced by functions, so
    // that an adapter which Windows removes in the middle of it can be played out. The script is
    // started the way the service starts it: one encoded command, the request on its input.
    static async Task Cleanup()
    {
        string? shell = OperatingSystem.IsWindows()
            ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "WindowsPowerShell", "v1.0", "powershell.exe")
            : Environment.GetEnvironmentVariable("FC_TEST_POWERSHELL");
        if (string.IsNullOrEmpty(shell))
        {
            Console.WriteLine("SKIP MESH network cleanup script (no PowerShell on this host; FC_TEST_POWERSHELL names one).");
            return;
        }
        string script = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "MeshNetwork.ps1"));
        // found: how many lookups still list the adapter (-1: it stays). fault: the cmdlet that fails
        // the way a cmdlet does when its interface is gone. rules: the DNS rule under the client's name.
        async Task<(int Exit, string Output, string[] Calls, string Errors)> Play(int found, string fault, string rules)
        {
            string replaced = "$ProgressPreference='SilentlyContinue';$global:found=" + found + ";$global:fault='" + fault + "';$global:rules='" + rules + "';$global:looked=0\n" + """
                function Note($text){[Console]::Error.WriteLine('CALL '+$text)}
                function Get-NetAdapter{$global:looked++;if($global:found -lt 0 -or $global:looked -le $global:found){[pscustomobject]@{Name='fcmesh0';ifIndex=77}}}
                function Get-DnsClientNrptRule{
                 if($global:rules -eq 'own'){[pscustomobject]@{Name='{own}';DisplayName='FamilyConnect MESH fcmesh0';Namespace=@('.fcmesh-ci.invalid');NameServers=@('198.18.0.1')}}
                 if($global:rules -eq 'foreign'){[pscustomobject]@{Name='{foreign}';DisplayName='FamilyConnect MESH fcmesh0';Namespace=@('.');NameServers=@('198.18.0.1')}}
                 [pscustomobject]@{Name='{other}';DisplayName='Another product';Namespace=@('.corp');NameServers=@('10.0.0.1')}
                }
                function Remove-DnsClientNrptRule{param($Name) Note ('Remove-DnsClientNrptRule '+$Name)}
                function Get-NetRoute{param($InterfaceIndex,$DestinationPrefix) [pscustomobject]@{InterfaceIndex=$InterfaceIndex;DestinationPrefix=$DestinationPrefix}}
                function Remove-NetRoute{process{Note ('Remove-NetRoute '+$_.InterfaceIndex+' '+$_.DestinationPrefix);if($global:fault -eq 'Remove-NetRoute'){Write-Error 'REPLACEDFAULT'}}}
                function Get-NetIPAddress{param($InterfaceIndex) foreach($address in '10.79.1.2','fd79:fc:1::2','fe80::77'){[pscustomobject]@{InterfaceIndex=$InterfaceIndex;IPAddress=$address}}}
                function Remove-NetIPAddress{process{Note ('Remove-NetIPAddress '+$_.IPAddress);if($global:fault -eq 'Remove-NetIPAddress'){Write-Error 'REPLACEDFAULT'}}}
                function Set-DnsClientServerAddress{param($InterfaceIndex,[switch]$ResetServerAddresses) Note ('Set-DnsClientServerAddress '+$InterfaceIndex+' '+$ResetServerAddresses);if($global:fault -eq 'Set-DnsClientServerAddress'){Write-Error 'REPLACEDFAULT'}}

                """;
            var info = new ProcessStartInfo(shell)
            {
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true
            };
            foreach (var argument in new[] { "-NoProfile", "-NonInteractive", "-EncodedCommand", Convert.ToBase64String(Encoding.Unicode.GetBytes(replaced + script)) })
                info.ArgumentList.Add(argument);
            // A PowerShell 7 parent leaves its module path in the environment; Windows PowerShell needs its own.
            if (OperatingSystem.IsWindows()) info.Environment.Remove("PSModulePath");
            using var process = Process.Start(info) ?? throw new IOException("powershell start");
            try
            {
                var output = process.StandardOutput.ReadToEndAsync();
                var errors = process.StandardError.ReadToEndAsync();
                await process.StandardInput.WriteAsync("{\"operation\":\"cleanup\",\"test\":true}");
                process.StandardInput.Close();
                using var limit = new CancellationTokenSource(TimeSpan.FromSeconds(90));
                await process.WaitForExitAsync(limit.Token);
                string text = await errors;
                var calls = text.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Where(line => line.StartsWith("CALL ", StringComparison.Ordinal)).Select(line => line[5..]).ToArray();
                return (process.ExitCode, (await output).Trim(), calls, text);
            }
            finally
            {
                if (!process.HasExited) { process.Kill(true); process.WaitForExit(10000); }
            }
        }
        const string Rule = "Remove-DnsClientNrptRule {own}", Route4 = "Remove-NetRoute 77 198.18.0.1/32", Route6 = "Remove-NetRoute 77 fd79:fc:1::1/128",
            Address4 = "Remove-NetIPAddress 10.79.1.2", Address6 = "Remove-NetIPAddress fd79:fc:1::2", Dns = "Set-DnsClientServerAddress 77 True", Clean = "{\"clean\":true}";
        // Two of these wait out the script's 15 seconds for the adapter, so they all run at once.
        var gone = Play(0, "", "none");
        var leaves = Play(3, "", "own");
        var route = Play(1, "Remove-NetRoute", "own");
        var address = Play(1, "Remove-NetIPAddress", "own");
        var servers = Play(1, "Set-DnsClientServerAddress", "own");
        var stuck = Play(-1, "Remove-NetRoute", "own");
        var stays = Play(-1, "", "own");
        var foreign = Play(0, "", "foreign");
        int before = checks;
        string Seen((int Exit, string Output, string[] Calls, string Errors) result) => $"exit {result.Exit}, output [{result.Output}], calls [{string.Join("; ", result.Calls)}], errors [{result.Errors.Trim()}]";
        var played = await gone;
        Check(played.Exit == 0 && played.Output == Clean && played.Calls.Length == 0, "nothing to clean is clean: " + Seen(played));
        played = await leaves;
        Check(played.Exit == 0 && played.Output == Clean && played.Calls.SequenceEqual(new[] { Rule, Route4, Route6, Address4, Address6, Dns }),
            "an adapter that leaves once the worker has stopped is cleaned of exactly the client's settings: " + Seen(played));
        played = await route;
        Check(played.Exit == 0 && played.Output == Clean && played.Calls.SequenceEqual(new[] { Rule, Route4 }), "an adapter that disappears while a route is removed is clean: " + Seen(played));
        played = await address;
        Check(played.Exit == 0 && played.Output == Clean && played.Calls.SequenceEqual(new[] { Rule, Route4, Route6, Address4 }), "an adapter that disappears while an address is removed is clean: " + Seen(played));
        played = await servers;
        Check(played.Exit == 0 && played.Output == Clean && played.Calls.SequenceEqual(new[] { Rule, Route4, Route6, Address4, Address6, Dns }),
            "an adapter that disappears before its DNS servers are reset is clean: " + Seen(played));
        played = await stuck;
        // The script ends with the failed step's own error, not with the general "adapter remains".
        Check(played.Exit != 0 && !played.Output.Contains("clean", StringComparison.Ordinal) && played.Errors.Contains("REPLACEDFAULT", StringComparison.Ordinal) &&
            played.Calls.SequenceEqual(new[] { Rule, Route4 }), "a step that fails on an adapter that stays is reported under its own error: " + Seen(played));
        played = await stays;
        Check(played.Exit != 0 && !played.Output.Contains("clean", StringComparison.Ordinal) && played.Errors.Contains("adapter remains", StringComparison.Ordinal) &&
            played.Calls.SequenceEqual(new[] { Rule, Route4, Route6, Address4, Address6, Dns }), "an adapter that stays is not reported as clean: " + Seen(played));
        played = await foreign;
        Check(played.Exit != 0 && !played.Output.Contains("clean", StringComparison.Ordinal) && played.Errors.Contains("ownership conflict", StringComparison.Ordinal) && played.Calls.Length == 0,
            "a DNS rule under the client's name that is not its own is left alone and reported: " + Seen(played));
        Console.WriteLine($"MESH network cleanup script: {checks - before} checks with replaced cmdlets passed.");
    }

    // The Windows session pilot replaces the worker by a stand-in (pilot/windows-mesh/worker).
    // This runs the access-material owner, the pipes and the supervisor of the service against
    // it, so a failure of that pilot can be told apart from a stand-in that answers wrongly.
    // It checks a conversation, not a MESH transport. The stand-in keeps its plan and its log
    // next to its executable, so that folder must be a scratch one.
    static async Task StandIn(string executable)
    {
        string folder = Path.GetDirectoryName(Path.GetFullPath(executable))!;
        string planPath = Path.Combine(folder, "stand-in-plan.json"), logPath = Path.Combine(folder, "stand-in-log.jsonl");
        void Plan(string json) { File.WriteAllText(planPath, json); File.Delete(logPath); }
        List<JsonElement> Log()
        {
            var entries = new List<JsonElement>();
            foreach (var line in Lines(logPath))
            {
                if (line.Length == 0) continue;
                using var document = JsonDocument.Parse(line);
                entries.Add(document.RootElement.Clone());
            }
            return entries;
        }
        // Read without keeping the stand-in or its engine from appending: on Windows a plain read would.
        static string[] Lines(string path)
        {
            if (!File.Exists(path)) return [];
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            using var reader = new StreamReader(stream);
            return reader.ReadToEnd().Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        }
        string Asked() => string.Join(' ', Log().Where(entry => entry.GetProperty("mode").GetString() == "materials" && !entry.TryGetProperty("event", out _))
            .Select(entry => entry.GetProperty("action").GetString() + (entry.TryGetProperty("phase", out var phase) ? ":" + phase.GetString() : "")));
        List<JsonElement> Events(string name) => Log().Where(entry => entry.TryGetProperty("event", out var value) && value.GetString() == name).ToList();
        int before = checks;
        try
        {
            using var material = Material();
            var clock = Stopwatch.StartNew();
            Task<byte[]> Exchange(byte[] frame, TimeSpan budget, CancellationToken token) =>
                MeshProcess.Exchange(Process.Start(MeshProcess.StartInfo(executable, "--materials-stdio")) ?? throw new IOException("stand-in start"), null, frame, budget, token);
            Memory cache = new(), receipts = new(), meetings = new();
            MeshMaterials Owner() => new(Exchange, cache, receipts, () => clock.Elapsed, "windows-0.2.18", 2018, new MeshMeetings(meetings));
            TimeSpan Limit() => clock.Elapsed + TimeSpan.FromSeconds(30);
            string Nonce(byte[] readiness) { using var document = JsonDocument.Parse(readiness); return document.RootElement.GetProperty("stand_in_readiness").GetString()!; }

            Plan("{}");
            var owner = Owner();
            var first = await owner.Resolve(material, 1, Limit(), true, default);
            Check(Asked() == "receipt:restart refresh inspect receipt:import ack", "a first connection reconciles, fetches, inspects what it stored and reports the import: " + Asked());
            Check(cache.Value is not null && receipts.Value is not null && owner.AcknowledgementState == "ACK_RECEIVED", "the stand-in's material and its acknowledged receipt are stored");
            Check(Log().All(entry => !entry.TryGetProperty("input_closed", out var closed) || closed.GetBoolean()), "every access-material command ends its input");
            Plan("{}");
            var second = await owner.Resolve(material, 1, Limit(), false, default);
            Check(first.AsSpan().SequenceEqual(second) && Asked() == "refresh inspect", "the same service process reuses the stored material without a new report: " + Asked());
            Plan("{}");
            var restarted = await Owner().Resolve(material, 1, Limit(), true, default);
            Check(Nonce(restarted) == Nonce(first) && Asked() == "receipt:restart refresh inspect", "a new service process reconciles once and reuses the stored material: " + Asked());
            Plan("{\"materials\":\"AUTHORIZATION_REJECTED\"}");
            Check(await Fails(() => owner.Resolve(material, 1, Limit(), true, default), "refused access") == "AUTHORIZATION_REJECTED" && Asked() == "refresh receipt:import ack",
                "a refusal reaches the service under its own code and is reported: " + Asked());
            Plan("{\"materials\":\"FETCH_NETWORK_FAILURE\"}");
            Check(await Fails(() => owner.Resolve(material, 1, Limit(), true, default), "unreachable gateway") == "FETCH_NETWORK_FAILURE" && Asked() == "refresh",
                "a failure that is not an import result is not reported as one: " + Asked());

            Process Launch() => Process.Start(MeshProcess.StartInfo(executable, "--stdio")) ?? throw new IOException("stand-in start");
            Plan("{}");
            using (var worker = new MeshProcess(Launch()))
            {
                var idle = await worker.Call("status");
                Check(idle.Ok && idle.State == "DISCONNECTED" && idle.Interface is null, "an idle stand-in is disconnected, like the worker");
                var early = await worker.Call("routed");
                Check(!early.Ok && early.Error == "ROUTE_ACK_REJECTED" && early.State == "DISCONNECTED", "routes cannot be asserted before the packet path exists, as with the worker");
                var timer = Stopwatch.StartNew();
                await worker.Close();
                Check(timer.Elapsed < TimeSpan.FromSeconds(4) && Events("stop").Count == 1, "stop is acknowledged and the process exits");
            }

            // Three attempts of one Connect: the process ends, the attempt fails, access is refused.
            Plan("{\"attempts\":[\"exit\",\"fail:NETWORK_TIMEOUT\",\"fail:FAMILY_REJECTED\"]}");
            var supervisor = new MeshSupervisor(new StandInPlatform(executable, () => clock.Elapsed), owner);
            var seen = new List<string>();
            var run = supervisor.Run(material, default);
            while (true)
            {
                var status = supervisor.Status;
                string mark = status.State + "/" + status.Error + "/" + status.Detail;
                if (seen.Count == 0 || seen[^1] != mark) seen.Add(mark);
                if (run.IsCompleted) break;
                await Task.Delay(20);
            }
            await run;
            string trail = string.Join(' ', seen.Where(mark => mark != "pending//"));
            Check(trail == "pending/mesh-retrying/WORKER_EXITED pending/mesh-retrying/NETWORK_TIMEOUT off/mesh-access-denied/FAMILY_REJECTED", "the service names each failed attempt and stops at a refusal: " + trail);
            var starts = Events("start");
            Check(starts.Count == 3 && starts.Select(entry => entry.GetProperty("attempt").GetInt64()).SequenceEqual(new long[] { 1, 2, 3 }) &&
                starts.All(entry => entry.GetProperty("nonce").GetString() == Nonce(first) && entry.GetProperty("readiness_owner").GetBoolean() &&
                    entry.GetProperty("profile").GetString() == "P0" && entry.GetProperty("underlying_index").GetInt32() == 1 &&
                    entry.GetProperty("identity_bytes").GetInt32() == 64 && entry.GetProperty("anchor_bytes").GetInt32() == 32 && entry.GetProperty("meetings").GetInt32() == 0) &&
                meetings.Value is null,
                "every attempt starts a fresh process with the stored readiness and this device's material");
            Check(Events("stop").Count == 2 && Events("exit").Count == 1 && Events("rejected").Count == 0, "a failed attempt is closed by a stop command; an ended process needs none");

            Plan("{\"attempts\":[\"hold\"]}");
            supervisor = new MeshSupervisor(new StandInPlatform(executable, () => clock.Elapsed), owner);
            using (var cancel = new CancellationTokenSource())
            {
                run = supervisor.Run(material, cancel.Token);
                for (int index = 0; index < 500 && Events("start").Count == 0; index++) await Task.Delay(20);
                Check(Events("start").Count == 1 && supervisor.Status is { State: "pending", Error: null, Notice: "mesh-transport" }, "a connection that is not established yet says which stage it is in");
                cancel.Cancel();
                await run;
                Check(supervisor.Status is { State: "off", Error: null, Detail: null, Notice: null } && Events("stop").Count == 1, "Disconnect while connecting stops the stand-in and leaves no error");
            }

            // With its engine next to it the stand-in creates the adapter itself. This needs the
            // rights to create one, so it runs where the pilot has laid the folder out.
            if (File.Exists(Path.Combine(folder, "xray.exe")))
            {
                bool Adapter() => NetworkInterface.GetAllNetworkInterfaces().Any(nic => nic.Name == MeshWire.Interface);
                // The service asks Windows with Get-NetAdapter from a fresh process (MeshNetwork.ps1),
                // so on Windows this check asks the same way.
                string Count() => OperatingSystem.IsWindows()
                    ? Windows("@(Get-NetAdapter -Name " + MeshWire.Interface + " -IncludeHidden -ErrorAction SilentlyContinue).Count")
                    : Adapter() ? "1" : "0";
                bool Listed() => Count() != "0";
                string Own() => string.Join(",", NetworkInterface.GetAllNetworkInterfaces().Where(nic => nic.Name == MeshWire.Interface)
                    .Select(nic => nic.OperationalStatus + "/" + nic.NetworkInterfaceType + "/" + nic.Id));
                string initially = Count();
                Check(!Adapter() && initially == "0", "no MESH adapter exists before the stand-in creates one: " + initially);
                Plan("{\"attempts\":[\"ok\"]}");
                var platform = new StandInPlatform(executable, () => clock.Elapsed);
                supervisor = new MeshSupervisor(platform, owner);
                using var cancel = new CancellationTokenSource();
                var asked = clock.Elapsed;
                run = supervisor.Run(material, cancel.Token);
                var limit = clock.Elapsed + TimeSpan.FromSeconds(90);
                while (supervisor.Status.State != "on" && !run.IsCompleted && clock.Elapsed < limit) await Task.Delay(50);
                var reached = supervisor.Status;
                var established = clock.Elapsed - asked;
                Check(reached.State == "on" && Adapter() && Events("packet-ready").Count == 1 && Events("routed").Count == 1 && Events("connected").Count == 1,
                    "the stand-in's engine creates the adapter and the session is established: " + reached.State + "/" + reached.Error + "/" + reached.Detail);
                Check(meetings.Value is byte[] told && Encoding.UTF8.GetString(told) == "{\"stand_in_count\":1}", "what the stand-in tells of its meetings is stored");
                string during = Own();
                asked = clock.Elapsed;
                cancel.Cancel();
                await run;
                var returned = clock.Elapsed;
                var ended = supervisor.Status;
                // The service's own cleanup waits 15 seconds for Windows to remove the adapter of a
                // worker that has stopped. The wait here is longer only to measure.
                limit = returned + TimeSpan.FromSeconds(60);
                while (Listed() && clock.Elapsed < limit) await Task.Delay(100);
                var removal = clock.Elapsed - returned;
                bool left = Listed();
                // A process that listed the adapter while it existed can keep listing it as Down long
                // after Windows removed it (measured on Windows Server: for 30 and for 90 seconds),
                // while a process started later does not list it. So neither this check nor the
                // service takes a process's own interface list as proof that the adapter is gone.
                string own = Own();
                string fresh = OperatingSystem.IsWindows()
                    ? Windows("@([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {$_.Name -eq '" + MeshWire.Interface +
                        "'} | ForEach-Object {$_.OperationalStatus.ToString()+'/'+$_.NetworkInterfaceType+'/'+$_.Id}) -join ','")
                    : own;
                string views = $"this process listed it as [{during}] while connected and as [{own}] once it was reported gone; a process started then listed [{fresh}]";
                int engines;
                try { engines = Process.GetProcesses().Count(process => process.ProcessName.StartsWith("xray", StringComparison.OrdinalIgnoreCase)); }
                catch (Exception) { engines = -1; }
                string outcome = $"state {ended.State}/{ended.Error}/{ended.Detail}; established in {established.TotalMilliseconds:F0} ms; Disconnect returned after {(returned - asked).TotalMilliseconds:F0} ms; " +
                    $"adapter {(left ? "still present" : "gone")} {removal.TotalMilliseconds:F0} ms later; {views}; worker close: {platform.CloseFault ?? "confirmed"}; engine processes: {engines}; " +
                    $"stand-in log: {string.Join(" | ", Lines(logPath))}; engine log: {string.Join(" | ", Lines(Path.Combine(folder, "stand-in-engine.log")).TakeLast(12))}";
                Check(ended is { State: "off", Error: null } && platform.CloseFault is null && Events("stop").Count == 1, "Disconnect stops the stand-in and the service confirms it: " + outcome);
                Check(!left && removal <= TimeSpan.FromSeconds(15), "after Disconnect the adapter is gone within the time the service's cleanup allows: " + outcome);
                Console.WriteLine($"MESH stand-in worker: its engine created the adapter on this computer in {established.TotalMilliseconds:F0} ms; " +
                    $"Disconnect returned after {(returned - asked).TotalMilliseconds:F0} ms and the adapter was gone when asked {removal.TotalMilliseconds:F0} ms later.");
                Console.WriteLine("MESH stand-in worker: " + views + ".");
            }
            else Console.WriteLine("MESH stand-in worker: packet path skipped, no engine next to it.");
        }
        finally
        {
            File.Delete(planPath);
            File.Delete(logPath);
        }
        Console.WriteLine($"MESH stand-in worker: {checks - before} checks of its conversation with the service passed.");
    }

    internal static async Task Run()
    {
        Wire();
        int wire = checks;
        await Materials();
        int materials = checks - wire;
        await Supervisor();
        await Meetings();
        Console.WriteLine($"MESH: {wire} wire, {materials} access-material and {checks - wire - materials} session checks passed.");
        var executable = Environment.GetEnvironmentVariable("FC_MESH_WORKER");
        if (!string.IsNullOrEmpty(executable)) await Conformance(executable);
        else Console.WriteLine("MESH worker wire conformance skipped: FC_MESH_WORKER is not set.");
        await Cleanup();
        var standIn = Environment.GetEnvironmentVariable("FC_MESH_STAND_IN");
        if (!string.IsNullOrEmpty(standIn)) await StandIn(standIn);
    }
}
